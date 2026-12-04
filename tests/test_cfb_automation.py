"""
CFB Survivor automation/ops regression locks (pre-launch audit 2026-06-10, PR 2).

Covers audit §5/§6 driven by §8 items 13-16: ADMIN_EMAIL alert routing
(Top-5 #5), run_setup orphan-week retry, the Thu→Wed import window,
silent-drop logging + team-name coverage validation, bookmaker
fallback/NULL-spread surfacing, the DQ-6 manual-spread lock, the
stuck-week alert in run_scores, ScoreFetcher matching, and the
week short-label map.

All Odds-API traffic now flows through one client (games.cfb.services.odds_api),
so it is mocked at that single boundary (games.cfb.services.odds_api.requests.get)
regardless of which caller (automation or score_fetcher) issued the request.
"""
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

import pytest

from extensions import db
from games.cfb.models import CfbGame, CfbWeek
from tests._cfb_fixtures import (
    make_enrollment,
    make_game,
    make_team,
    make_user,
    make_week,
)

# A week that has not locked (naive pool wall clock; make_week's default
# deadline is in the past). Pinned, never derived from the real clock.
FUTURE_DEADLINE = datetime(2099, 9, 5, 11, 0)


def _api_response(payload, status_code=200, headers=None):
    """Build a mock requests.Response carrying a JSON payload."""
    resp = Mock()
    resp.status_code = status_code
    resp.json.return_value = payload
    resp.headers = headers or {}
    return resp


# ── Top-5 #5 — admin alerts route to a real inbox ────────────────────────

def test_admin_email_config_key_is_plumbed(app):
    """ADMIN_EMAIL must have an os.environ.get() line in config.py's base
    Config — the MAIL_FROM_ADDRESS gotcha: current_app.config.get() of an
    unplumbed key is silently None in prod."""
    assert 'ADMIN_EMAIL' in app.config


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
def test_admin_alerts_prefer_admin_email(mock_send, app):
    """With ADMIN_EMAIL set, alerts go there — not to the SMTP login."""
    from games.cfb.services.automation import _send_admin_email
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    app.config['EMAIL_ADDRESS'] = 'ad34xxxxx@smtp-brevo.com'

    assert _send_admin_email('Test Alert', 'body') is True

    recipient = mock_send.call_args[0][0]
    assert recipient == 'commish@cccfantasy.com'


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
def test_admin_alerts_fall_back_to_email_address(mock_send, app):
    """Without ADMIN_EMAIL (dev), alerts fall back to EMAIL_ADDRESS."""
    from games.cfb.services.automation import _send_admin_email
    app.config['ADMIN_EMAIL'] = ''
    app.config['EMAIL_ADDRESS'] = 'dev@example.com'

    assert _send_admin_email('Test Alert', 'body') is True

    recipient = mock_send.call_args[0][0]
    assert recipient == 'dev@example.com'


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
def test_admin_alert_skipped_when_no_recipient_configured(mock_send, app):
    """Neither ADMIN_EMAIL nor EMAIL_ADDRESS set → skip, don't crash."""
    from games.cfb.services.automation import _send_admin_email
    app.config['ADMIN_EMAIL'] = ''
    app.config['EMAIL_ADDRESS'] = ''

    assert _send_admin_email('Test Alert', 'body') is False
    mock_send.assert_not_called()


# ── §5/§8.13 — run_setup orphan-week retry + import hardening ────────────

def _setup_event(home_api='Alabama Crimson Tide', away_api='Georgia Bulldogs',
                 event_id='ev1', commence='2026-09-05T17:00:00Z'):
    """One Odds-API /events entry between two teams (API full names)."""
    return {
        'id': event_id,
        'home_team': home_api,
        'away_team': away_api,
        'commence_time': commence,
    }


def _prep_setup(app, *teams):
    """Common run_setup test prep: API key, alert inbox, tracked teams."""
    app.config['ODDS_API_KEY'] = 'test-key'
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    made = [make_team(n) for n in (teams or ('Alabama', 'Georgia'))]
    db.session.commit()
    return made


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_retries_lowest_orphan_week_before_advancing(
        mock_get, mock_send, app):
    """A 0-game week from a failed import is retried, not orphaned forever
    behind week N+1 (audit §5.2: the documented retry was unreachable)."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    orphan = make_week(1)
    db.session.commit()
    mock_get.return_value = _api_response([_setup_event()])

    result = run_setup()

    assert result['week_number'] == 1
    assert result['game_count'] == 1
    assert CfbGame.query.filter_by(week_id=orphan.id).count() == 1
    assert db.session.get(CfbWeek, orphan.id).is_active is False   # ADR-062
    assert CfbWeek.query.filter_by(week_number=2).first() is None


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_failed_orphan_retry_does_not_advance(
        mock_get, mock_send, app):
    """When the retry import also fails, the orphan stays the next target —
    week N+1 must not be created over it."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    orphan = make_week(1)
    db.session.commit()
    mock_get.return_value = _api_response([])

    result = run_setup()

    assert result['status'] == 'error'
    assert db.session.get(CfbWeek, orphan.id).is_active is False
    assert CfbWeek.query.filter_by(week_number=2).first() is None


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_zero_game_week_alerts_admin_and_never_activates(
        mock_get, mock_send, app):
    """§8.14: a 0-game week is never activated; the failure now also emails
    the admin (journal-only errors were invisible — Top-5 #5 theme)."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_response([])

    result = run_setup()

    assert result['status'] == 'error'
    week = CfbWeek.query.filter_by(week_number=1).first()
    assert week is not None
    assert week.is_active is False
    assert mock_send.called
    subject = mock_send.call_args[0][1]
    assert 'setup' in subject.lower()


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_import_window_covers_thursday_through_wednesday(
        mock_get, mock_send, app):
    """§5.3: the import window must span the full Thu→Wed week (7 days),
    not cut off Monday 00:00 — Labor-Day Monday and Tue/Wed MACtion games
    were silently missed at +4 days."""
    from datetime import datetime, timedelta

    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_response([_setup_event()])

    run_setup()

    params = mock_get.call_args.kwargs['params']
    t_from = datetime.strptime(params['commenceTimeFrom'], '%Y-%m-%dT%H:%M:%SZ')
    t_to = datetime.strptime(params['commenceTimeTo'], '%Y-%m-%dT%H:%M:%SZ')
    # 7 days minus 1s so the boundary instant can't import into two weeks
    # (event dedupe is week-scoped).
    assert t_to - t_from == timedelta(days=7) - timedelta(seconds=1)


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_stores_the_deadline_as_naive_pool_wall_clock(
        mock_get, mock_send, app):
    """2026-09-07 incident: _calculate_week_dates returns aware Chicago
    datetimes and run_setup handed them to naive columns. On Postgres (session
    TimeZone GMT) Week 2's 11:00 AM CT deadline was stored as 16:00 and read
    back as 4:00 PM CT — picks open past kickoff, autopick never fired. The
    ORM attribute must already be the naive wall clock before the flush;
    SQLite cannot reproduce the cast, so the round-trip is not the assertion."""
    from datetime import datetime

    from games.cfb.services.automation import run_setup
    alabama, georgia = _prep_setup(app)
    week_1 = make_week(1, deadline=datetime(2026, 9, 5, 11, 0))
    make_game(week_1, alabama, georgia)  # populated, so setup advances
    db.session.commit()
    mock_get.return_value = _api_response([_setup_event(
        commence='2026-09-12T17:00:00Z')])

    result = run_setup()

    assert result['week_number'] == 2
    week = CfbWeek.query.filter_by(week_number=2).first()
    assert week.deadline.tzinfo is None
    assert week.deadline == datetime(2026, 9, 12, 11, 0)
    assert week.start_date.tzinfo is None
    assert week.start_date == datetime(2026, 9, 10, 0, 0)


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_import_logs_skipped_untracked_events(mock_get, mock_send, app, caplog):
    """§5.4: events where neither team resolves are skipped WITH a log line
    (they were silently dropped)."""
    import logging

    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_response([
        _setup_event(),
        _setup_event(home_api='Podunk State Hornets',
                     away_api='Nowhere A&M Aggies', event_id='ev2'),
    ])

    with caplog.at_level(logging.INFO, logger='games.cfb.services.automation'):
        result = run_setup()

    assert result['game_count'] == 1
    assert 'Podunk State Hornets' in caplog.text


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_alerts_on_unresolvable_team_names(mock_get, mock_send, app):
    """§5.4: a CfbTeam whose name no API event can resolve to (master-list
    drift / rename) is reported to the admin at sync time instead of going
    silently unpickable all season."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app, 'Alabama', 'Georgia', 'Fake Tech U')
    mock_get.return_value = _api_response([_setup_event()])

    result = run_setup()

    assert result['unresolvable_teams'] == ['Fake Tech U']
    bodies = ' '.join(str(c.args) for c in mock_send.call_args_list)
    assert 'Fake Tech U' in bodies


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_applies_special_week_names_and_flags(
        mock_get, mock_send, app):
    """§8.14: special weeks get the season calendar's round names + playoff flags
    (week 14 CCW stays regular-season per DQ-3)."""
    from games.cfb.services.automation import run_setup
    alabama, georgia = _prep_setup(app)
    for n in range(1, 14):
        w = make_week(n)
        make_game(w, alabama, georgia)
    db.session.commit()
    mock_get.return_value = _api_response([_setup_event()])

    result = run_setup()

    assert result['week_number'] == 14
    week14 = CfbWeek.query.filter_by(week_number=14).first()
    assert week14.round_name == 'Conference Championship Week'
    assert week14.is_playoff_week is False


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_steps_over_army_navy_week(mock_get, mock_send, app):
    """ADR-071: the Mondays after Week 13 create championship weekend (14),
    then CFP First Round (16) on its own Thu-Wed week, never a Week 15:
    Army-Navy week has no pick (Brad, 2026-10-02). Setup reads no clock, so
    three runs in a row are the Mon Nov 30, Dec 7 and Dec 14 firings."""
    from games.cfb.services import weeks as week_reads
    from games.cfb.services.automation import run_setup
    alabama, georgia = _prep_setup(app)
    for n in range(1, 14):
        make_game(make_week(n), alabama, georgia)
    # A playoff week is set up only once the CFP field is entered, and
    # imports only games inside it.
    alabama.cfp_seed, georgia.cfp_seed = 1, 2
    db.session.commit()
    mock_get.return_value = _api_response([_setup_event()])

    created = [run_setup()['week_number'] for _ in range(3)]

    assert created == [14, 16, 17]
    assert week_reads.week_by_number(15) is None
    import_starts = [c.kwargs['params']['commenceTimeFrom']
                     for c in mock_get.call_args_list]
    assert import_starts == ['2026-12-03T06:00:00Z', '2026-12-17T06:00:00Z',
                             '2026-12-24T06:00:00Z']
    rows = {n: week_reads.week_by_number(n) for n in created}
    assert [(rows[n].round_name, rows[n].is_playoff_week) for n in created] == [
        ('Conference Championship Week', False),
        ('CFP First Round', True),
        ('CFP Quarterfinals', True),
    ]
    assert [rows[n].deadline.replace(tzinfo=None) for n in created] == [
        datetime(2026, 12, 5, 11, 0),
        datetime(2026, 12, 19, 11, 0),
        datetime(2026, 12, 26, 11, 0),
    ]


# ── §5/§8.15 — spread updates: bookmaker selection + NULL surfacing ──────

def _bm(key, point=-7.5, home_api='Alabama Crimson Tide',
        away_api='Georgia Bulldogs', with_spreads=True):
    """One bookmaker entry; with_spreads=False carries only an h2h market."""
    if not with_spreads:
        return {'key': key, 'markets': [{'key': 'h2h', 'outcomes': []}]}
    return {'key': key, 'markets': [{
        'key': 'spreads',
        'outcomes': [
            {'name': home_api, 'point': point},
            {'name': away_api, 'point': -point if point is not None else None},
        ],
    }]}


def _odds_event(bookmakers, event_id='ev1', home_api='Alabama Crimson Tide',
                away_api='Georgia Bulldogs'):
    """One Odds-API /odds entry."""
    return {
        'id': event_id,
        'home_team': home_api,
        'away_team': away_api,
        'bookmakers': bookmakers,
    }


def _seed_active_week_game(app, *, locked_at=None, spread=None):
    """Open (active, unlocked) week + one Alabama/Georgia game wired to API
    event ev1. The deadline must be in the future: the spreads pass works on
    the lowest week that has not locked (ADR-062), never on a past week."""
    app.config['ODDS_API_KEY'] = 'test-key'
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    week = make_week(1, is_active=True, deadline=FUTURE_DEADLINE)
    home = make_team('Alabama')
    away = make_team('Georgia')
    game = make_game(week, home, away, spread=spread)
    game.api_event_id = 'ev1'
    game.spread_locked_at = locked_at
    db.session.commit()
    return week, game


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_prefers_draftkings(mock_get, mock_send, app):
    """DraftKings wins over an earlier-listed bookmaker."""
    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('bovada', point=-3.0), _bm('draftkings', point=-7.5)]),
    ])

    result = run_spread_update()

    assert result['updated'] == 1
    assert game.home_team_spread == -7.5
    assert game.spread_locked_at is not None


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_falls_back_to_bookmaker_with_spreads_market(
        mock_get, mock_send, app, caplog):
    """§5.5: when the first bookmaker has no spreads market, one that does
    carry spreads must be used (selection used to happen before market
    inspection) — and the fallback is logged."""
    import logging

    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('bovada', with_spreads=False),
                     _bm('fanduel', point=-4.5)]),
    ])

    with caplog.at_level(logging.INFO, logger='games.cfb.services.automation'):
        result = run_spread_update()

    assert result['updated'] == 1
    assert game.home_team_spread == -4.5
    assert 'fanduel' in caplog.text


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_skips_locked_games(mock_get, mock_send, app):
    """A locked spread is never overwritten by the cron (DQ-6 inverse)."""
    from datetime import datetime

    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(
        app, locked_at=datetime(2026, 8, 30, 12, 0), spread=-2.5)
    mock_get.return_value = _api_response([
        _odds_event([_bm('draftkings', point=-10.0)]),
    ])

    result = run_spread_update()

    assert result['locked'] == 1
    assert game.home_team_spread == -2.5
    mock_get.assert_not_called()   # every line locked → no odds call (ADR-062)


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_reports_and_alerts_null_spread_games(
        mock_get, mock_send, app):
    """§5.5: a game left with no spread (no bookmaker carries one) is
    reported in the result and emailed to the admin — NULL-spread teams are
    unpickable, which was previously silent."""
    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('bovada', with_spreads=False)]),
    ])

    result = run_spread_update()

    assert result['games_without_spread'] == ['Georgia @ Alabama']
    assert game.spread_locked_at is None
    assert mock_send.called
    body = mock_send.call_args[0][2]
    assert 'Georgia @ Alabama' in body


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_missing_point_is_not_locked_as_zero(
        mock_get, mock_send, app):
    """§5: an outcome without a 'point' must not become a locked 0.0
    spread — treat it as no spread."""
    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('draftkings', point=None)]),
    ])

    result = run_spread_update()

    assert game.home_team_spread is None
    assert game.spread_locked_at is None
    assert result['games_without_spread'] == ['Georgia @ Alabama']


def test_admin_added_game_spread_is_locked_per_dq6(app, client):
    """DQ-6: a manually entered spread sets spread_locked_at so the spread
    cron can't overwrite the admin's entry."""
    from tests.test_cfb_results import _login_admin
    week = make_week(1, is_active=True)
    home = make_team('Alabama')
    away = make_team('Georgia')
    db.session.commit()
    _login_admin(app, client)

    resp = client.post(f'/cfb/admin/week/{week.id}/games', data={
        'home_team_id': str(home.id),
        'away_team_id': str(away.id),
        'home_spread': '-6.5',
        'game_time': '2026-01-02T18:00',
        'csrf_token': 'x',
    })

    assert resp.status_code == 302
    game = CfbGame.query.filter_by(week_id=week.id).first()
    assert game is not None
    assert game.home_team_spread == -6.5
    assert game.spread_locked_at is not None


# ── ADR-062 — a week opens with its lines ────────────────────────────────

def _seed_open_candidates(app):
    """Week 1 active and complete (last Saturday); Week 2 not yet open: one
    Alabama/Georgia game wired to API event ev1, no line posted yet."""
    app.config['ODDS_API_KEY'] = 'test-key'
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    done = make_week(1, is_active=True, is_complete=True)
    make_game(done, make_team('Texas'), make_team('Oklahoma'),
              spread=-3.0, winner='home')
    week = make_week(2, deadline=FUTURE_DEADLINE)
    game = make_game(week, make_team('Alabama'), make_team('Georgia'))
    game.api_event_id = 'ev1'
    make_enrollment(make_user('p1'))
    db.session.commit()
    return done, week, game


@patch('games.cfb.services.reminders.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_opens_the_week_when_a_line_lands(
        mock_get, mock_admin, mock_letter, app):
    """ADR-062: the spreads run targets the lowest unlocked week with games,
    not the active week, and the first line that lands OPENS it: is_active
    leaves the old week and lands on this one in the same run as the
    picks-open letter, so members never see an active week without lines."""
    from games.cfb.services.automation import run_spread_update
    done, week, game = _seed_open_candidates(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('draftkings', point=-7.5)]),
    ])

    result = run_spread_update()

    assert result['opened'] is True
    assert result['week_number'] == 2
    assert 'opened Week 2' in result['details']
    assert db.session.get(CfbWeek, week.id).is_active is True
    assert db.session.get(CfbWeek, done.id).is_active is False
    assert game.home_team_spread == -7.5
    assert week.picks_open_notified is True
    assert mock_letter.call_count == 1


@patch('games.cfb.services.reminders.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_does_not_open_without_a_line(
        mock_get, mock_admin, mock_letter, app):
    """No line landed → the week stays closed (never an active week without
    spreads), no letter, and the games-without-spreads alert still reaches
    the admin."""
    from games.cfb.services.automation import run_spread_update
    done, week, game = _seed_open_candidates(app)
    mock_get.return_value = _api_response([])

    result = run_spread_update()

    assert result['opened'] is False
    assert db.session.get(CfbWeek, week.id).is_active is False
    assert db.session.get(CfbWeek, done.id).is_active is True
    mock_letter.assert_not_called()
    assert mock_admin.called
    assert 'Georgia @ Alabama' in mock_admin.call_args[0][2]


@patch('games.cfb.services.reminders.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_skips_api_when_every_line_is_locked(
        mock_get, mock_admin, mock_letter, app):
    """Friday's gap-fill over a fully locked week costs no credit: no odds
    call, the week stays open, and the letter already sent is not repeated."""
    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(
        app, locked_at=datetime(2026, 9, 8, 11, 0), spread=-2.5)
    week.picks_open_notified = True
    db.session.commit()

    result = run_spread_update()

    mock_get.assert_not_called()
    assert result['status'] == 'updated'
    assert result['locked'] == 1 and result['updated'] == 0
    assert result['opened'] is False
    assert week.is_active is True
    mock_letter.assert_not_called()


@patch('games.cfb.services.reminders.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_opens_on_a_hand_entered_line_when_no_kickoff_is_known(
        mock_get, mock_admin, mock_letter, app):
    """A week whose games carry no kickoff time cannot be fetched (the odds
    window is built from kickoffs), but a hand-entered line is still a line
    members can pick in: the open and the letter must not be skipped along
    with the fetch (CodeRabbit, PR #201)."""
    from games.cfb.services.automation import run_spread_update
    app.config['ODDS_API_KEY'] = 'test-key'
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    week = make_week(2, deadline=FUTURE_DEADLINE)
    lined = make_game(week, make_team('Alabama'), make_team('Georgia'),
                      spread=-3.0)
    lined.spread_locked_at = datetime(2026, 9, 8, 11, 0)   # admin entry
    lined.game_time = None
    bare = make_game(week, make_team('Texas'), make_team('Oklahoma'))
    bare.game_time = None
    make_enrollment(make_user('p1'))
    db.session.commit()

    result = run_spread_update()

    mock_get.assert_not_called()
    assert result['opened'] is True
    assert db.session.get(CfbWeek, week.id).is_active is True
    assert mock_letter.call_count == 1
    assert 'Oklahoma @ Texas' in mock_admin.call_args[0][2]   # still alerted


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.odds_api_get')
def test_spread_update_emails_admin_on_api_error(mock_api, mock_send, app):
    """A failed open is no longer silent (the CLI exits 0 either way): the
    admin hears about it, the week stays closed, and the next scores run
    retries."""
    from games.cfb.services.automation import run_spread_update
    from games.cfb.services.odds_api import OddsApiError
    done, week, game = _seed_open_candidates(app)
    mock_api.side_effect = OddsApiError('Odds API unreachable')

    result = run_spread_update()

    assert result['status'] == 'error'
    assert db.session.get(CfbWeek, week.id).is_active is False
    assert mock_send.called
    subject = mock_send.call_args[0][1]
    assert 'Spread update failed' in subject and 'Week 2' in subject


@patch('games.cfb.services.reminders.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_retries_an_unopened_week(
        mock_fetcher_cls, mock_get, mock_admin, mock_letter, app):
    """Tuesday's open failed, or an admin flipped the old week back by hand:
    the next scores run finds a week with games that has not opened and runs
    the opener itself, so members are never more than one 08:00 CT run away
    from picks — and the admin summary says so."""
    from games.cfb.services.automation import run_scores
    done, week, game = _seed_open_candidates(app)
    mock_get.return_value = _api_response([
        _odds_event([_bm('draftkings', point=-7.5)]),
    ])

    result = run_scores()

    assert result['opened'] is True
    assert db.session.get(CfbWeek, week.id).is_active is True
    assert db.session.get(CfbWeek, done.id).is_active is False
    assert 'Opened Week 2' in result['details']
    assert mock_letter.call_count == 1
    assert mock_admin.called
    assert 'Opened Week 2' in mock_admin.call_args[0][2]


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.run_spread_update')
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_makes_no_odds_call_when_candidate_is_active(
        mock_fetcher_cls, mock_open, mock_send, app):
    """An open, announced week is left alone: the daily scores run must not
    spend a credit re-checking a week that already opened."""
    from games.cfb.services.automation import run_scores
    week, game = _seed_active_week_game(
        app, locked_at=datetime(2026, 9, 8, 11, 0), spread=-2.5)
    week.picks_open_notified = True
    db.session.commit()

    result = run_scores()

    mock_open.assert_not_called()
    assert result['opened'] is False


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.run_spread_update',
       side_effect=RuntimeError('boom'))
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_survives_open_failure(
        mock_fetcher_cls, mock_open, mock_send, app):
    """The open is a side effect of the scores sync: whatever it raises is
    logged and reported, never allowed to kill the run that grades picks."""
    from games.cfb.services.automation import run_scores
    _seed_open_candidates(app)

    result = run_scores()

    assert result['opened'] is False
    assert 'boom' in result['details']
    assert mock_send.called                    # the summary still goes out


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_skips_a_week_that_never_got_lines(
        mock_fetcher_cls, mock_send, app):
    """A week past its deadline whose games never got a line was never
    openable — nobody could pick — so grading it would only charge the whole
    pool a no-pick penalty (DQ-2). It is skipped and escalated as STUCK."""
    from games.cfb.services.automation import run_scores
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    week = make_week(1)                                        # past deadline
    make_game(week, make_team('Alabama'), make_team('Georgia'))  # no line

    db.session.commit()

    result = run_scores()

    mock_fetcher_cls.return_value.auto_process_week.assert_not_called()
    assert 'without lines' in result['details']
    assert 'STUCK' in mock_send.call_args[0][1]


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_creates_week_without_activating(mock_get, mock_send, app):
    """ADR-062: Monday's setup creates the week and imports its games but
    never flips is_active — a week opens on the spreads run that lands its
    first line, so members never see an active week they cannot pick in
    (Brad, 2026-09-08)."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_response([_setup_event()])

    result = run_setup()

    assert result['status'] == 'created'
    assert result['game_count'] == 1
    assert CfbWeek.query.filter_by(week_number=1).first().is_active is False
    assert 'opens with the next spreads run' in result['details']


def test_week_to_open_prefers_lowest_incomplete_week_with_games_and_future_deadline(app):
    """The opener's target is the lowest-numbered week that is not complete,
    has at least one game, and has not locked — whether or not it is already
    active (Friday's gap-fill run must find the open week again)."""
    from games.cfb.services.automation import _week_to_open
    home, away = make_team('Alabama'), make_team('Georgia')
    done = make_week(1, is_complete=True, deadline=FUTURE_DEADLINE)
    make_game(done, home, away)
    later = make_week(3, deadline=FUTURE_DEADLINE + timedelta(days=14))
    make_game(later, home, away)
    target = make_week(2, is_active=True,
                       deadline=FUTURE_DEADLINE + timedelta(days=7))
    make_game(target, home, away)
    db.session.commit()

    assert _week_to_open().id == target.id


def test_week_to_open_ignores_zero_game_and_past_deadline_weeks(app):
    """A 0-game orphan (Monday's setup retries it) and a week whose deadline
    has passed (nothing left to open) are never the target; no candidate
    means None, never an exception."""
    from games.cfb.services.automation import _week_to_open
    home, away = make_team('Alabama'), make_team('Georgia')
    locked = make_week(1)                        # PAST_DEADLINE
    make_game(locked, home, away)
    make_week(2, deadline=FUTURE_DEADLINE)       # orphan: no games
    db.session.commit()

    assert _week_to_open() is None


# ── §5.1 — run_scores stuck-week alert ───────────────────────────────────

@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_alerts_when_week_stuck_partial(
        mock_fetcher_cls, mock_send, app):
    """§5.1: a week still incomplete >2 days past deadline (score window
    missed — e.g. the Monday-night CFP final vs daysFrom=3) escalates in the
    admin summary instead of silently re-reporting 'partial' forever."""
    from games.cfb.services.automation import run_scores
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    make_week(1)  # PAST_DEADLINE — months past, well over the threshold
    db.session.commit()
    mock_fetcher_cls.return_value.auto_process_week.return_value = {
        'status': 'partial', 'details': '0 games updated, 1 still pending'}

    run_scores()

    assert mock_send.called
    subject = mock_send.call_args[0][1]
    body = mock_send.call_args[0][2]
    assert 'STUCK' in subject
    assert 'STUCK' in body


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_fresh_partial_is_not_flagged_stuck(
        mock_fetcher_cls, mock_send, app):
    """A week partial within the threshold (normal Sunday-after-Saturday
    state) gets the plain summary, no STUCK escalation."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from games.cfb.services.automation import run_scores
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    recent = (datetime.now(ZoneInfo('America/Chicago')).replace(tzinfo=None)
              - timedelta(hours=12))
    make_week(1, deadline=recent)
    db.session.commit()
    mock_fetcher_cls.return_value.auto_process_week.return_value = {
        'status': 'partial', 'details': '3 games updated, 1 still pending'}

    run_scores()

    assert mock_send.called
    subject = mock_send.call_args[0][1]
    body = mock_send.call_args[0][2]
    assert 'STUCK' not in subject
    assert 'STUCK' not in body


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.ScoreFetcher')
def test_run_scores_measures_stuck_from_the_last_kickoff_not_the_deadline(
        mock_fetcher_cls, mock_send, app):
    """The scores timer runs Sun-Thu (2026-09-07), so a week whose last game
    is Monday night or a Wednesday MACtion game is legitimately still
    partial on Tuesday and Wednesday mornings — days past its Saturday
    deadline. STUCK measures from the week's last kickoff: a week is stuck
    only when its LAST game has been over long enough to fall out of the
    scores window, not merely when its deadline is old."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    from games.cfb.services.automation import run_scores
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    now = datetime.now(ZoneInfo('America/Chicago')).replace(tzinfo=None)
    week = make_week(1, deadline=now - timedelta(days=4))  # last Saturday
    home, away = make_team('MAC East'), make_team('MAC West')
    game = make_game(week, home, away, spread=-3.0)   # a week that opened
    game.game_time = now - timedelta(hours=12)  # last night's kickoff
    db.session.commit()
    mock_fetcher_cls.return_value.auto_process_week.return_value = {
        'status': 'partial', 'details': '0 games updated, 1 still pending'}

    run_scores()

    assert mock_send.called
    subject = mock_send.call_args[0][1]
    assert 'STUCK' not in subject


# ── §8.16 — ScoreFetcher matching locks ──────────────────────────────────

def _score_event(event_id='ev1', home_api='Alabama Crimson Tide',
                 away_api='Georgia Bulldogs', home_score=28, away_score=10,
                 completed=True):
    """One Odds-API /scores entry."""
    return {
        'id': event_id,
        'home_team': home_api,
        'away_team': away_api,
        'completed': completed,
        'scores': [
            {'name': home_api, 'score': str(home_score)},
            {'name': away_api, 'score': str(away_score)},
        ],
    }


def _seed_score_week(app, *, event_id='ev1'):
    """Past-deadline week + one undecided Alabama/Georgia game."""
    app.config['ODDS_API_KEY'] = 'test-key'
    week = make_week(1)
    home = make_team('Alabama')
    away = make_team('Georgia')
    game = make_game(week, home, away, spread=-7.0)
    game.api_event_id = event_id
    db.session.commit()
    return week, game


@patch('games.cfb.services.odds_api.requests.get')
def test_fetch_scores_matches_by_event_id(mock_get, app):
    """Primary match path: api_event_id, week-scoped."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    mock_get.return_value = _api_response([_score_event()])

    fetched = ScoreFetcher().fetch_scores_for_week(week.id)

    assert fetched['error'] is None
    assert len(fetched['matched_completed']) == 1
    match = fetched['matched_completed'][0]
    assert match['game_id'] == game.id
    assert match['match_method'] == 'event_id'
    assert match['home_score'] == 28


@patch('games.cfb.services.odds_api.requests.get')
def test_fetch_scores_team_name_fallback_backfills_event_id(mock_get, app):
    """Fallback match path: API full names → short names; applying the
    result saves the event id for future runs."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app, event_id=None)
    mock_get.return_value = _api_response([_score_event(event_id='ev9')])

    fetcher = ScoreFetcher()
    fetched = fetcher.fetch_scores_for_week(week.id)

    assert len(fetched['matched_completed']) == 1
    assert fetched['matched_completed'][0]['match_method'] == 'team_name'

    fetcher.apply_scores_to_games(week.id, fetched['matched_completed'])
    assert game.api_event_id == 'ev9'
    assert game.home_team_won is True


def test_apply_scores_tie_flags_manual_review(app):
    """A tie sets no winner and is surfaced for manual review."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)

    result = ScoreFetcher().apply_scores_to_games(week.id, [
        {'game_id': game.id, 'home_score': 21, 'away_score': 21},
    ])

    assert game.home_team_won is None
    assert result['updated_count'] == 0
    assert len(result['tie_games']) == 1
    assert result['tie_games'][0]['game_id'] == game.id


def test_apply_scores_skips_decided_and_no_contest_games(app):
    """Already-decided games and admin No Contest rulings are never
    overturned by a late API score (DQ-4)."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    app.config['ODDS_API_KEY'] = 'test-key'
    week = make_week(1)
    t1, t2, t3, t4 = (make_team(n) for n in ('Alabama', 'Georgia',
                                             'Ohio State', 'Michigan'))
    decided = make_game(week, t1, t2, winner='home')
    no_contest = make_game(week, t3, t4, no_contest=True)
    db.session.commit()

    result = ScoreFetcher().apply_scores_to_games(week.id, [
        {'game_id': decided.id, 'home_score': 3, 'away_score': 45},
        {'game_id': no_contest.id, 'home_score': 30, 'away_score': 7},
    ])

    assert result['skipped_count'] == 2
    assert decided.home_team_won is True
    assert no_contest.home_team_won is None
    assert no_contest.home_score is None


# ── §8.14 — short-label map matches the calendar's round names ───────────

def test_week_short_labels_match_season_schedule_round_names(app):
    """§3: get_week_short_label's map must key on the round names automation
    actually writes (the season calendar) — weeks 16/19 rendered 'W16'/'W19'
    because the map expected 'CFP Round 1'/'CFP Championship'."""
    from games.cfb.constants import season_schedule
    from games.cfb.utils import get_week_short_label
    expected = {14: 'CCW', 16: 'R1', 17: 'QF', 18: 'SF', 19: 'F'}

    for number, info in season_schedule(2026)['special_weeks'].items():
        week = make_week(number)
        week.round_name = info['name']
        assert get_week_short_label(week) == expected[number], info['name']


def test_week_1_start_is_a_thursday_in_the_current_season(app):
    """week_1_start anchors every computed week date + Saturday-11am deadline
    in _calculate_week_dates. A stale prior-season value makes the entire
    schedule a year off (audit §9 HIGH), so lock both invariants: it must
    fall in the configured CFB season year and on a Thursday."""
    from datetime import datetime

    from games.cfb.constants import season_schedule

    season_year = app.config['CFB_SEASON_YEAR']
    anchor = datetime.strptime(season_schedule(season_year)['week_1_start'], '%Y-%m-%d')

    assert anchor.year == season_year      # not a leftover prior-season date
    assert anchor.weekday() == 3           # Thursday (the cadence assumption)


# ── §5 — Odds API error states (test hardening) ──────────────────────────
#
# The unified client (odds_api_get) already retries transient blips and raises
# OddsApiError only on a *sustained* outage (tests/test_cfb_odds_api.py). These
# lock the CALL SITES: a 200 with unparseable JSON, a sustained outage
# (OddsApiError), a malformed event/score entry, and an empty payload must all
# degrade gracefully — return 0 / error / partial and alert — never 500 a run.
# (Spread-market gaps — no spreads market, missing 'point' — are already locked
# by test_spread_update_reports_and_alerts_null_spread_games and
# test_spread_update_missing_point_is_not_locked_as_zero.)


def _api_json_raises(status_code=200):
    """A 200 (or given status) whose .json() raises — the API handed back a
    body that isn't valid JSON. Mirrors requests' ValueError on bad JSON."""
    resp = Mock()
    resp.status_code = status_code
    resp.json.side_effect = ValueError('No JSON object could be decoded')
    resp.headers = {}
    return resp


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_run_setup_survives_malformed_events_json(mock_get, mock_send, app):
    """A 200 with unparseable events JSON imports 0 games — the week is created
    but never activated, and the admin is alerted (not a 500)."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_json_raises()

    result = run_setup()

    assert result['status'] == 'error'
    week = CfbWeek.query.filter_by(week_number=1).first()
    assert week is not None and week.is_active is False
    assert mock_send.called


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_spread_update_returns_error_on_malformed_json(mock_get, mock_send, app):
    """Unparseable odds JSON → error status; no spread is written or locked."""
    from games.cfb.services.automation import run_spread_update
    week, game = _seed_active_week_game(app)
    mock_get.return_value = _api_json_raises()

    result = run_spread_update()

    assert result['status'] == 'error'
    assert game.home_team_spread is None
    assert game.spread_locked_at is None


@patch('games.cfb.services.odds_api.requests.get')
def test_fetch_scores_returns_error_on_malformed_json(mock_get, app):
    """Unparseable scores JSON → an error dict the pipeline can branch on,
    never an unhandled exception."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    mock_get.return_value = _api_json_raises()

    fetched = ScoreFetcher().fetch_scores_for_week(week.id)

    assert fetched.get('error')
    assert 'matched_completed' not in fetched   # error short-circuits the parse


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.odds_api_get')
def test_run_setup_zero_games_when_odds_api_down(mock_api, mock_send, app):
    """A sustained outage (OddsApiError after the client exhausts retries) is
    caught at the import call site: 0 games, week not activated, admin alerted."""
    from games.cfb.services.automation import run_setup
    from games.cfb.services.odds_api import OddsApiError
    _prep_setup(app)
    mock_api.side_effect = OddsApiError('Odds API unreachable')

    result = run_setup()

    assert result['status'] == 'error'
    assert CfbWeek.query.filter_by(week_number=1).first().is_active is False
    assert mock_send.called


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.odds_api_get')
def test_spread_update_error_when_odds_api_down(mock_api, mock_send, app):
    """A sustained outage during a spread run is reported as error, leaving
    every spread unlocked for the next run to fill."""
    from games.cfb.services.automation import run_spread_update
    from games.cfb.services.odds_api import OddsApiError
    week, game = _seed_active_week_game(app)
    mock_api.side_effect = OddsApiError('Odds API unreachable')

    result = run_spread_update()

    assert result['status'] == 'error'
    assert game.spread_locked_at is None


@patch('games.cfb.services.score_fetcher.odds_api_get')
def test_fetch_scores_error_when_odds_api_down(mock_api, app):
    """A sustained outage during a scores run returns an error dict — the week
    stays incomplete and retryable, never falsely processed."""
    from games.cfb.services.odds_api import OddsApiError
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    mock_api.side_effect = OddsApiError('Odds API unreachable')

    fetched = ScoreFetcher().fetch_scores_for_week(week.id)

    assert fetched.get('error')


# The three fetch call sites catch OddsApiError + ValueError specifically
# (backlog 2.3): a 10pm game-Saturday debug session needs the alert to say
# WHICH failure happened, and anything genuinely unexpected must propagate
# loudly (a red timer) instead of masquerading as "API request failed".

@patch('games.cfb.services.score_fetcher.odds_api_get')
def test_fetch_scores_error_names_the_failure_kind(mock_api, app):
    """Network outage and malformed body produce distinct error text."""
    from games.cfb.services.odds_api import OddsApiError
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)

    mock_api.side_effect = OddsApiError('Odds API unreachable')
    down = ScoreFetcher().fetch_scores_for_week(week.id)
    assert '(network)' in down['error']

    mock_api.side_effect = None
    mock_api.return_value = _api_json_raises()
    garbled = ScoreFetcher().fetch_scores_for_week(week.id)
    assert 'Malformed' in garbled['error']
    assert garbled['error'] != down['error']


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.odds_api_get')
def test_spread_update_error_names_the_failure_kind(mock_api, mock_send, app):
    """Same distinction on the odds fetch: the admin summary can say whether
    the API was unreachable or handed back garbage."""
    from games.cfb.services.automation import run_spread_update
    from games.cfb.services.odds_api import OddsApiError
    _seed_active_week_game(app)

    mock_api.side_effect = OddsApiError('Odds API unreachable')
    down = run_spread_update()
    assert '(network)' in down['details']

    mock_api.side_effect = None
    mock_api.return_value = _api_json_raises()
    garbled = run_spread_update()
    assert 'Malformed' in garbled['details']
    assert garbled['details'] != down['details']


@patch('games.cfb.services.score_fetcher.odds_api_get')
def test_fetch_scores_unexpected_exception_propagates(mock_api, app):
    """The narrowed excepts must not swallow a genuine bug: anything that is
    neither OddsApiError nor ValueError crashes the run (visible red unit)."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    mock_api.side_effect = RuntimeError('a real bug, not an API failure')

    with pytest.raises(RuntimeError):
        ScoreFetcher().fetch_scores_for_week(week.id)


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.automation.odds_api_get')
def test_spread_update_unexpected_exception_propagates(mock_api, mock_send, app):
    from games.cfb.services.automation import run_spread_update
    _seed_active_week_game(app)
    mock_api.side_effect = RuntimeError('a real bug, not an API failure')

    with pytest.raises(RuntimeError):
        run_spread_update()


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
@patch('games.cfb.services.odds_api.requests.get')
def test_import_skips_event_missing_required_fields(mock_get, mock_send, app):
    """An event with no home/away/commence fields is skipped; a valid event in
    the same payload still imports — one bad row can't sink the batch."""
    from games.cfb.services.automation import run_setup
    _prep_setup(app)
    mock_get.return_value = _api_response([
        _setup_event(),          # valid Alabama/Georgia event
        {'id': 'ev2'},           # no home_team / away_team / commence_time
    ])

    result = run_setup()

    assert result['game_count'] == 1   # malformed event skipped, valid imported


@patch('games.cfb.services.odds_api.requests.get')
def test_fetch_scores_tolerates_non_numeric_score(mock_get, app):
    """A non-numeric score string coerces to None (apply skips it) rather than
    raising — a garbled score never crashes the fetch."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    event = _score_event()
    event['scores'][0]['score'] = 'TBD'   # home score arrives non-numeric
    mock_get.return_value = _api_response([event])

    fetched = ScoreFetcher().fetch_scores_for_week(week.id)

    assert fetched['error'] is None
    match = fetched['matched_completed'][0]
    assert match['home_score'] is None    # non-numeric → None, not an exception
    assert match['away_score'] == 10


@patch('games.cfb.services.odds_api.requests.get')
def test_fetch_scores_tolerates_score_entry_missing_name(mock_get, app):
    """A score entry missing its 'name' matches no team and is ignored; the
    other team's score still parses."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    event = _score_event()
    del event['scores'][0]['name']        # entry can't match home or away
    mock_get.return_value = _api_response([event])

    fetched = ScoreFetcher().fetch_scores_for_week(week.id)

    assert fetched['error'] is None
    match = fetched['matched_completed'][0]
    assert match['home_score'] is None
    assert match['away_score'] == 10


@patch('games.cfb.services.odds_api.requests.get')
def test_auto_process_week_partial_on_empty_scores(mock_get, app):
    """An empty scores payload yields no completed games → 'partial', so the
    week stays open and retryable instead of being marked complete."""
    from games.cfb.services.score_fetcher import ScoreFetcher
    week, game = _seed_score_week(app)
    mock_get.return_value = _api_response([])

    result = ScoreFetcher().auto_process_week(week.id)

    assert result['status'] == 'partial'
