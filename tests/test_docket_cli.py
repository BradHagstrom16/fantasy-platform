"""The `flask docket` CLI namespace.

Locks the operator contract rather than re-testing the services underneath:
week resolution, the non-zero exit codes T11's timers will alert on, the
recalc population (the full enrolled roster, not just submitters), and the
scores mode's grade-when-ready behavior.
"""
import json
from datetime import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import select

from extensions import db
from games.docket.models import DocketGame, DocketPick, DocketWeekResult
from tests._docket_fixtures import (
    at,
    make_enrollment,
    make_game,
    make_user,
    make_week,
)

AFTER_DEADLINE = '2026-09-06T17:30:00'
BEFORE_DEADLINE = '2026-09-02T12:00:00'
KICK = datetime(2026, 9, 6, 18, 0)      # Sun 1:00 PM CT — after the deadline


@pytest.fixture()
def runner(app):
    return app.test_cli_runner()


def _seed(*, designate=True, final=True, games=9):
    week = make_week(1)
    rows = [
        make_game(week, kickoff=KICK, home=f'Home {i}', away=f'Away {i}',
                  home_spread=-(3.5 + i), total=40.5 + i)
        for i in range(games)
    ]
    if final:
        for game in rows:
            game.home_score, game.away_score = 31, 17
            game.is_final = True
    if designate:
        week.tiebreaker_game_id = rows[0].id
    db.session.commit()
    return week, rows


def _invoke(runner, *args):
    from games.docket.cli import docket_cli

    return runner.invoke(docket_cli, list(args))


def test_out_of_season_without_week_refuses(app, runner, monkeypatch):
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-06-01T12:00:00')
    result = _invoke(runner, 'sync', '--mode', 'lines')
    assert result.exit_code == 1
    assert 'outside the docket season' in result.output


def test_lines_before_setup_refuses_and_names_the_fix(app, runner,
                                                      monkeypatch):
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-09-02T12:00:00')
    result = _invoke(runner, 'sync', '--mode', 'lines')
    assert result.exit_code == 1
    assert '--mode setup' in result.output


@pytest.mark.parametrize('mode',
                         ['setup', 'lines', 'scores', 'deadline'])
def test_scheduled_stands_down_out_of_season(app, runner, monkeypatch, mode):
    """The docket season covers 19 of 52 weeks. A timer firing in the other
    33 has nothing to do, and must say so with exit 0 — otherwise a red
    docket timer is the normal state and stops carrying information."""
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-06-01T12:00:00')
    result = _invoke(runner, 'sync', '--mode', mode, '--scheduled')
    assert result.exit_code == 0, result.output
    assert 'Standing down' in result.output


@pytest.mark.parametrize('mode', ['lines', 'scores', 'deadline'])
def test_scheduled_stands_down_before_the_week_is_imported(app, runner,
                                                           monkeypatch, mode):
    """Production docket tables stay empty until the deliberate Week-1
    import at the line freeze, so every timer enabled before then fires
    against nothing."""
    monkeypatch.setenv('DOCKET_FAKE_NOW', BEFORE_DEADLINE)
    result = _invoke(runner, 'sync', '--mode', mode, '--scheduled')
    assert result.exit_code == 0, result.output
    assert 'Standing down' in result.output


def test_scheduled_does_not_soften_a_real_failure(app, runner, monkeypatch):
    """--scheduled reclassifies exactly two benign states. A week that
    reached its deadline with no sound designation is not one of them: that
    is the alert the Sunday timer exists to raise."""
    _seed(designate=False)
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)

    result = _invoke(runner, 'sync', '--mode', 'deadline', '--scheduled')

    assert result.exit_code == 1
    assert 'AUTOPICK WAS SKIPPED' in result.output


def test_scheduled_does_not_soften_a_bad_week_number(app, runner, monkeypatch):
    """An out-of-range --week is a typo, not a benign state."""
    monkeypatch.setenv('DOCKET_FAKE_NOW', BEFORE_DEADLINE)
    result = _invoke(runner, 'sync', '--mode', 'lines', '--week', '99',
                     '--scheduled')
    assert result.exit_code == 1
    assert 'week must be 1-' in result.output


def test_remind_mode_is_gone(app, runner):
    """The reminders are the Club Desk's (`flask club desk`, ADR-065 step 9);
    a `--mode remind` that still parsed would be a second sender on the
    same sent flag."""
    result = _invoke(runner, 'sync', '--mode', 'remind')
    assert result.exit_code == 2
    assert 'remind' in result.output


def test_deadline_mode_reports_the_freeze_and_the_deal(app, runner,
                                                       monkeypatch):
    week, games = _seed()
    user = make_user('player')
    make_enrollment(user)
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)

    result = _invoke(runner, 'sync', '--mode', 'deadline')

    assert result.exit_code == 0, result.output
    assert 'stamped: 9' in result.output
    assert 'picks_added: 8' in result.output
    assert all(g.kickoff_at_deadline == KICK for g in games)


def test_deadline_mode_without_a_designation_exits_non_zero(app, runner,
                                                            monkeypatch):
    """Ruled behavior: freeze anyway, refuse the deal, and point at the fix."""
    week, games = _seed(designate=False)
    user = make_user('player')
    make_enrollment(user)
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)

    result = _invoke(runner, 'sync', '--mode', 'deadline')

    assert result.exit_code == 1
    assert 'AUTOPICK WAS SKIPPED' in result.output
    assert 'set-tiebreaker' in result.output
    assert all(g.kickoff_at_deadline == KICK for g in games)
    assert db.session.scalars(select(DocketPick)).all() == []


def test_recalc_grades_the_whole_roster_not_just_submitters(app, runner,
                                                             monkeypatch):
    week, _games = _seed()
    submitter = make_user('submitter')
    quiet = make_user('quiet')
    make_enrollment(submitter)
    make_enrollment(quiet)
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    assert _invoke(runner, 'sync', '--mode', 'deadline').exit_code == 0

    result = _invoke(runner, 'recalc', '1')

    assert result.exit_code == 0, result.output
    assert '2 players graded' in result.output
    rows = db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()
    assert {r.user_id for r in rows} == {submitter.id, quiet.id}


def test_recalc_is_idempotent(app, runner, monkeypatch):
    week, _games = _seed()
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')

    _invoke(runner, 'recalc', '1')
    first = [(r.user_id, r.points, r.wins, r.error_tenths, r.is_dropped)
             for r in db.session.scalars(select(DocketWeekResult))]
    _invoke(runner, 'recalc', '1')
    second = [(r.user_id, r.points, r.wins, r.error_tenths, r.is_dropped)
              for r in db.session.scalars(select(DocketWeekResult))]

    assert first == second
    assert all(not row[4] for row in second), \
        'is_dropped belongs to the season rollup, not the week pass'


def test_recalc_reports_a_week_that_is_not_ready_yet(app, runner,
                                                     monkeypatch):
    """No deadline pass has run, so nothing is frozen — that is a wait, not
    a crash."""
    _seed()
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)

    result = _invoke(runner, 'recalc', '1')

    assert result.exit_code == 0
    assert 'not ready' in result.output
    assert 'kickoff_at_deadline' in result.output


def test_recalc_with_no_argument_covers_every_past_deadline_week(app, runner,
                                                                 monkeypatch):
    _seed()
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')

    result = _invoke(runner, 'recalc')

    assert result.exit_code == 0
    assert 'week 1: 1 players graded' in result.output


def test_scores_mode_writes_then_grades_when_the_week_is_complete(
        app, runner, monkeypatch):
    week, games = _seed(final=False)
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    app.config['ODDS_API_KEY'] = 'test-key'

    events = [{'id': g.api_event_id, 'home_team': g.home_team,
               'away_team': g.away_team, 'completed': True,
               'scores': [{'name': g.home_team, 'score': '31'},
                          {'name': g.away_team, 'score': '17'}]}
              for g in games]

    class _R:
        status_code = 200
        headers = {}  # noqa: RUF012 - throwaway stub

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    with patch('games.docket.services.scores.odds_api_get',
               side_effect=[_R(events), _R([])]):
        result = _invoke(runner, 'sync', '--mode', 'scores')

    assert result.exit_code == 0, result.output
    assert 'finalized: 9' in result.output
    assert '1 players graded' in result.output
    assert db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()


def test_scores_mode_midweek_writes_finals_without_grading(
        app, runner, monkeypatch):
    """The Friday and Saturday runs (All Sheets cadence, 2026-09-04): a
    Thursday final lands, the grade step is the WeekNotReady no-op (no
    kickoff_at_deadline stamped yet), the run exits 0, and the sheet stays
    open for the Saturday cases."""
    week, games = _seed(final=False)
    thu = games[1]
    thu.kickoff = datetime(2026, 9, 4, 0, 15)
    user = make_user('player')
    make_enrollment(user)
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-09-04T13:00:00')
    app.config['ODDS_API_KEY'] = 'test-key'

    events = [{'id': thu.api_event_id, 'home_team': thu.home_team,
               'away_team': thu.away_team, 'completed': True,
               'scores': [{'name': thu.home_team, 'score': '31'},
                          {'name': thu.away_team, 'score': '17'}]}]

    class _R:
        status_code = 200
        headers = {}  # noqa: RUF012 - throwaway stub

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    with patch('games.docket.services.scores.odds_api_get',
               side_effect=[_R(events), _R([])]):
        result = _invoke(runner, 'sync', '--mode', 'scores')

    assert result.exit_code == 0, result.output
    assert 'finalized: 1' in result.output
    assert 'grading: not ready' in result.output
    assert 'kickoff_at_deadline is not stamped' in result.output
    assert not db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()
    db.session.refresh(thu)
    assert thu.is_final and (thu.home_score, thu.away_score) == (31, 17)

    from games.docket.services import picks as picks_service
    at(monkeypatch, '2026-09-04T13:00:00')
    pick = picks_service.set_pick(user.id, week, games[2].id, 'spread', 'home')
    assert pick.slot == 1


def test_a_partial_sync_exits_non_zero(app, runner, monkeypatch):
    """One sport dark for a week must not read as a green timer run — the
    healthy sport's work still lands, and the command still fails."""
    week, games = _seed(final=False)
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    app.config['ODDS_API_KEY'] = 'test-key'

    class _R:
        headers = {}  # noqa: RUF012 - throwaway stub

        def __init__(self, payload, status=200):
            self._payload = payload
            self.status_code = status

        def json(self):
            return self._payload

    ok = [{'id': games[0].api_event_id, 'home_team': games[0].home_team,
           'away_team': games[0].away_team, 'completed': True,
           'scores': [{'name': games[0].home_team, 'score': '31'},
                      {'name': games[0].away_team, 'score': '17'}]}]
    # NCAAF 500s after retries; NFL succeeds. (SPORTS order is ncaaf, nfl.)
    with patch('games.docket.services.scores.odds_api_get',
               side_effect=[_R([], 500), _R(ok)]):
        result = _invoke(runner, 'sync', '--mode', 'scores')

    assert result.exit_code == 1
    assert 'partially failed' in result.output
    assert games[0].is_final is True, \
        'the sport that succeeded keeps its update'


def test_set_tiebreaker_designates_and_validates(app, runner, monkeypatch):
    week, games = _seed(designate=False)
    at(monkeypatch, BEFORE_DEADLINE)  # designation is pre-deadline only

    result = _invoke(runner, 'set-tiebreaker', '1', 'Away 3 @ Home 3')

    assert result.exit_code == 0, result.output
    assert week.tiebreaker_game_id == games[3].id


def test_set_tiebreaker_refuses_an_unsound_designation(app, runner,
                                                       monkeypatch):
    """A designated game with no locked total cannot supply key 3's default
    prediction — the command says so instead of leaving it to Sunday."""
    week, games = _seed(designate=False)
    games[3].total_points = None
    db.session.commit()
    at(monkeypatch, BEFORE_DEADLINE)

    result = _invoke(runner, 'set-tiebreaker', '1', 'Away 3 @ Home 3')

    assert result.exit_code == 1
    assert 'no locked total' in result.output
    assert week.tiebreaker_game_id is None, \
        'an unsound designation rolls back rather than sticking'


def test_status_summarizes_the_season(app, runner, monkeypatch):
    _seed()
    make_enrollment(make_user('player'))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)

    result = _invoke(runner, 'sync', '--mode', 'status')

    assert result.exit_code == 0, result.output
    assert 'enrolled players: 1' in result.output
    assert 'week  1:   9 games' in result.output
    assert 'tiebreaker: Away 0 @ Home 0' in result.output


def test_recalc_does_not_back_grade_a_late_joiner(app, runner, monkeypatch):
    """A full recalc grades each week against the roster AS OF ITS DEADLINE.

    Grading a closed week against the LIVE roster hands a later joiner an
    empty input, which the engine completes into a full 8-slot autopick
    package worth real points. That would make a player's season total depend
    on whether an operator ever typed `flask docket recalc`.
    """
    week, _games = _seed()
    early = make_user('early')
    make_enrollment(early, created_at=datetime.fromisoformat(BEFORE_DEADLINE))
    late = make_user('late')
    make_enrollment(late,
                    created_at=datetime(2026, 9, 20, 12, 0))
    db.session.commit()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')

    _invoke(runner, 'recalc')

    graded = {r.user_id: r for r in db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id))}
    assert early.id in graded, 'a member enrolled before the deadline grades'
    assert graded[early.id].points > 0, 'the autopick package scored'
    assert late.id not in graded, (
        'a member who joined after the deadline must not be back-graded into '
        'a week they never played')


def test_roster_as_of_counts_a_null_created_at_as_enrolled(app):
    """A NULL created_at cannot prove a late join, and wrongly excluding a
    real member from a graded week is the worse error."""
    from games.docket.services.enrollment import roster_user_ids_as_of

    unknown = make_user('unknown')
    enrollment = make_enrollment(unknown)
    # created_at=None on the constructor is not NULL: SQLAlchemy fires the
    # column default (real wall clock) on INSERT, which put this member
    # AFTER the fixture deadline once the calendar reached 2026-09-02.
    # Null the column after the insert so the test exercises NULL itself.
    enrollment.created_at = None
    db.session.commit()

    assert unknown.id in roster_user_ids_as_of(
        datetime.fromisoformat(BEFORE_DEADLINE))


# ── the rule-derived default tiebreaker (league vote 2026-08-22) ────────────
# setup and lines both apply it through _run_import; the exit code is the
# import's, never the designation's (only the deadline pass exits 1 on that).

IN_WEEK2 = '2026-09-09T12:00:00'
SNF = datetime(2026, 9, 14, 0, 20)
MNF = datetime(2026, 9, 15, 0, 15)
OK_SUMMARY = {'status': 'ok', 'week_number': 2, 'created': 0,
              'spreads_locked': 0, 'totals_locked': 0, 'errors': []}


def _seed_nfl_week(*, mnf_total=47.5, designate=None):
    from games.docket.services.tiebreaker_rule import NFL

    week = make_week(2)
    snf = make_game(week, sport=NFL, kickoff=SNF, home='Sunday Home',
                    away='Sunday Away')
    mnf = make_game(week, sport=NFL, kickoff=MNF, home='Monday Home',
                    away='Monday Away', total=mnf_total)
    if designate == 'snf':
        week.tiebreaker_game_id = snf.id
    db.session.commit()
    return week, snf, mnf


def test_lines_mode_designates_by_rule_and_exits_zero(app, runner, monkeypatch):
    week, _snf, mnf = _seed_nfl_week()
    at(monkeypatch, IN_WEEK2)

    with patch('games.docket.cli.import_week', return_value=dict(OK_SUMMARY)):
        result = _invoke(runner, 'sync', '--mode', 'lines')

    assert result.exit_code == 0, result.output
    assert 'designated by rule' in result.output
    assert 'Monday Away @ Monday Home' in result.output
    assert 'WARNING' not in result.output
    db.session.expire_all()
    assert week.tiebreaker_game_id == mnf.id


def test_setup_mode_on_a_fresh_week_designates(app, runner, monkeypatch):
    """setup creates the week inside import_week; the rule runs right after,
    so the Tuesday run leaves the week designated in one pass."""
    from games.docket.models import DocketWeek

    at(monkeypatch, IN_WEEK2)

    def fake_import(week_number, force_odds=False):
        _seed_nfl_week()
        return dict(OK_SUMMARY)

    with patch('games.docket.cli.import_week', side_effect=fake_import):
        result = _invoke(runner, 'sync', '--mode', 'setup')

    assert result.exit_code == 0, result.output
    assert 'designated by rule' in result.output
    week = db.session.scalar(select(DocketWeek).filter_by(week_number=2))
    assert week.tiebreaker_game.away_team == 'Monday Away'


def test_lines_mode_keeps_a_hand_designation(app, runner, monkeypatch):
    week, snf, _mnf = _seed_nfl_week(designate='snf')
    at(monkeypatch, IN_WEEK2)

    with patch('games.docket.cli.import_week', return_value=dict(OK_SUMMARY)):
        result = _invoke(runner, 'sync', '--mode', 'lines')

    assert result.exit_code == 0, result.output
    assert 'tiebreaker: kept' in result.output
    assert 'note: the rule now names Monday Away @ Monday Home' in result.output
    db.session.expire_all()
    assert week.tiebreaker_game_id == snf.id


def test_lines_mode_waiting_keeps_exit_zero_and_still_warns(app, runner,
                                                            monkeypatch):
    week, _snf, _mnf = _seed_nfl_week(mnf_total=None)
    at(monkeypatch, IN_WEEK2)

    with patch('games.docket.cli.import_week', return_value=dict(OK_SUMMARY)):
        result = _invoke(runner, 'sync', '--mode', 'lines')

    assert result.exit_code == 0, result.output
    assert 'tiebreaker: waiting' in result.output
    assert 'WARNING' in result.output
    assert 'set-tiebreaker' in result.output
    db.session.expire_all()
    assert week.tiebreaker_game_id is None


def test_status_prints_the_rule_default(app, runner, monkeypatch):
    _seed_nfl_week(designate='snf')
    at(monkeypatch, IN_WEEK2)

    result = _invoke(runner, 'sync', '--mode', 'status')

    assert result.exit_code == 0, result.output
    assert 'tiebreaker: Sunday Away @ Sunday Home' in result.output
    assert 'rule: Monday Away @ Monday Home' in result.output


# ── the previous week never stays ungraded (D12-eng amendment 2026-09-07) ─

class _Resp:
    status_code = 200
    headers = {}  # noqa: RUF012 - throwaway stub

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def _closed_week_1(*, final=True):
    """Week 1 past its deadline: the deadline pass has stamped kickoffs and
    dealt the autopick package; every case is final unless ``final=False``
    leaves the designated game open. Returns the week."""
    week, games = _seed(final=False)
    player = make_user('player')
    make_enrollment(player, created_at=datetime.fromisoformat(BEFORE_DEADLINE))
    db.session.commit()
    return week, games, player


def _run_week_2_scores(runner, monkeypatch, *, api_calls, create_week=True):
    """Invoke --mode scores with the clock inside Week 2 and a scores API
    that returns nothing; ``api_calls`` is the list the stub records."""
    if create_week:
        make_week(2)
        db.session.commit()
    at(monkeypatch, IN_WEEK2)

    def _get(url, params=None, **_kwargs):
        api_calls.append(url)
        return _Resp([])

    with patch('games.docket.services.scores.odds_api_get', side_effect=_get):
        return _invoke(runner, 'sync', '--mode', 'scores')


def test_scores_mode_catches_up_the_previous_ungraded_week(
        app, runner, monkeypatch):
    """Week 1 2026: its last game was Monday night, and the Tue 05:15 run is
    the ONLY firing that resolves Week 1 — every run after the 06:00 CT
    boundary resolves Week 2 and would have left Week 1 ungraded for good
    had the API lagged by an hour. A scores run now also syncs and grades
    week N-1 while it has no result rows."""
    week, games, player = _closed_week_1()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    for game in games:                       # finals landed after the deadline
        game.home_score, game.away_score, game.is_final = 31, 17, True
    db.session.commit()
    app.config['ODDS_API_KEY'] = 'test-key'
    api_calls = []

    result = _run_week_2_scores(runner, monkeypatch, api_calls=api_calls)

    assert result.exit_code == 0, result.output
    assert 'catch-up' in result.output and 'week 1' in result.output
    assert '1 players graded' in result.output
    assert len(api_calls) == 4              # two sports, two weeks
    rows = db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()
    assert [row.user_id for row in rows] == [player.id]


def test_scores_mode_leaves_a_graded_previous_week_alone(
        app, runner, monkeypatch):
    """Once week N-1 carries result rows the catch-up costs nothing: no
    second /scores call per sport, no re-grade."""
    week, games, player = _closed_week_1()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    for game in games:
        game.home_score, game.away_score, game.is_final = 31, 17, True
    db.session.commit()
    _invoke(runner, 'recalc', '1')
    assert db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()
    app.config['ODDS_API_KEY'] = 'test-key'
    api_calls = []

    result = _run_week_2_scores(runner, monkeypatch, api_calls=api_calls)

    assert result.exit_code == 0, result.output
    assert 'catch-up' not in result.output
    assert len(api_calls) == 2              # the current week only


def test_scores_mode_catch_up_that_is_not_ready_stays_exit_zero(
        app, runner, monkeypatch):
    """A previous week still waiting on its designated game is a wait, not
    a failure: reported, exit 0, retried by the next run."""
    week, games, player = _closed_week_1()
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    for game in games[1:]:                   # the designated game stays open
        game.home_score, game.away_score, game.is_final = 31, 17, True
    db.session.commit()
    app.config['ODDS_API_KEY'] = 'test-key'
    api_calls = []

    result = _run_week_2_scores(runner, monkeypatch, api_calls=api_calls)

    assert result.exit_code == 0, result.output
    assert 'catch-up' in result.output
    assert 'not ready' in result.output
    assert not db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()


def test_scores_mode_catch_up_stops_after_an_empty_roster_grades(
        app, runner, monkeypatch):
    """A week with nobody enrolled at its deadline grades to zero result
    rows but still stamps default_error_tenths (ADR-047). That marker, not
    a row count, is what ends the catch-up — a row count would re-sync
    week N-1 for 2 credits a sport on every later run, forever."""
    week, games = _seed(final=False)         # no enrollment at all
    monkeypatch.setenv('DOCKET_FAKE_NOW', AFTER_DEADLINE)
    _invoke(runner, 'sync', '--mode', 'deadline')
    for game in games:
        game.home_score, game.away_score, game.is_final = 31, 17, True
    db.session.commit()
    app.config['ODDS_API_KEY'] = 'test-key'
    api_calls = []

    first = _run_week_2_scores(runner, monkeypatch, api_calls=api_calls)

    assert first.exit_code == 0, first.output
    assert 'catch-up' in first.output
    assert '0 players graded' in first.output
    assert week.default_error_tenths is not None
    assert not db.session.scalars(
        select(DocketWeekResult).filter_by(week_id=week.id)).all()

    api_calls.clear()
    second = _run_week_2_scores(runner, monkeypatch, api_calls=api_calls,
                                create_week=False)

    assert second.exit_code == 0, second.output
    assert 'catch-up' not in second.output
    assert len(api_calls) == 2              # the current week only


# ── repair-deadline (the 2026-09-09 Sat 11 AM -> Sun 12 PM move) ────────────

def test_repair_deadline_corrects_a_stale_future_week(app, runner, monkeypatch):
    """A week imported under the old rule keeps its Saturday deadline; the
    command re-derives it to the current Sunday math when it is still ahead."""
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-09-09T12:00:00')
    week = make_week(2)
    week.deadline_at = datetime(2026, 9, 12, 16, 0)   # old Sat 11 AM CT
    db.session.commit()
    result = _invoke(runner, 'repair-deadline', '2')
    assert result.exit_code == 0, result.output
    assert '1 week(s) updated' in result.output
    assert week.deadline_at == datetime(2026, 9, 13, 17, 0)  # Sun 12 PM CT


def test_repair_deadline_refuses_a_passed_deadline(app, runner, monkeypatch):
    """A graded week's deadline is historical (roster-as-of reads it), so a
    deadline already in the past is never moved."""
    monkeypatch.setenv('DOCKET_FAKE_NOW', '2026-09-09T12:00:00')
    week = make_week(1)
    week.deadline_at = datetime(2026, 9, 5, 16, 0)    # old Sat, already passed
    db.session.commit()
    result = _invoke(runner, 'repair-deadline', '1')
    assert result.exit_code == 0, result.output
    assert 'SKIP' in result.output and '0 week(s) updated' in result.output
    assert week.deadline_at == datetime(2026, 9, 5, 16, 0)  # unchanged


# ── edge (frozen-line value analyzer) ───────────────────────────────────────

def _edge_consensus(games, exclude=()):
    """A fetch_current_lines return keyed by each game's api_event_id, seeded
    at frozen == consensus (a coin flip) so a test can move exactly the lines
    it cares about. Games in ``exclude`` are omitted (they read as unmatched)."""
    return {
        g.api_event_id: {
            'home_team': g.home_team, 'away_team': g.away_team,
            'cons_spread': g.home_spread, 'cons_total': g.total_points,
            'spreads': [g.home_spread], 'totals': [g.total_points],
        }
        for g in games if g not in exclude
    }


def _move_total(consensus, game, total):
    consensus[game.api_event_id].update(cons_total=total, totals=[total])


def _patch_fetch(monkeypatch, consensus, errors=(), keys=None):
    def fake(api_key, sports):
        if keys is not None:
            keys.append(api_key)
        return consensus, list(errors), '400'
    monkeypatch.setattr('games.docket.services.edge.fetch_current_lines', fake)


def test_edge_ranks_the_moved_line_and_recommends_a_sheet(app, runner,
                                                          monkeypatch):
    at(monkeypatch, BEFORE_DEADLINE)
    app.config['ODDS_API_KEY'] = 'test-key'
    week = make_week(1)
    kick = datetime(2026, 9, 6, 18, 0)  # after IN_WEEK1 -> pickable
    games = [make_game(week, kickoff=kick, home=f'H{i}', away=f'A{i}',
                       home_spread=-3.0, total=45.0) for i in range(9)]
    week.tiebreaker_game_id = games[0].id
    db.session.commit()

    # One total jumps 6 points -> a strong Over edge that must headline; one
    # game is left out of the feed and must be reported unmatched.
    consensus = _edge_consensus(games, exclude=[games[8]])
    _move_total(consensus, games[3], 51.0)
    _patch_fetch(monkeypatch, consensus)

    result = _invoke(runner, 'edge', '--week', '1')

    assert result.exit_code == 0, result.output
    assert 'docket edge — week 1' in result.output
    assert 'HEADLINER' in result.output
    assert 'Over 45' in result.output              # the moved total surfaced
    assert 'Expected points:' in result.output
    assert 'Tiebreaker (A0 @ H0)' in result.output
    assert 'Unmatched games' in result.output      # games[8]


def _nfl_week2(monkeypatch):
    """Week 2 (NFL week 1) with Bills-Chargers on Sunday afternoon and the
    clock mid-week, so the game is pickable."""
    at(monkeypatch, '2026-09-10T12:00:00')
    week = make_week(2)
    game = make_game(week, kickoff=datetime(2026, 9, 13, 18, 0),
                     sport='americanfootball_nfl', home='Buffalo Bills',
                     away='Los Angeles Chargers', home_spread=-7.0, total=50.5)
    week.tiebreaker_game_id = game.id
    db.session.commit()
    return week, game


def test_edge_blends_projections_piped_on_stdin(app, runner, monkeypatch):
    from games.docket.cli import docket_cli
    app.config['ODDS_API_KEY'] = 'k'
    _, game = _nfl_week2(monkeypatch)
    _patch_fetch(monkeypatch, _edge_consensus([game]))
    capture = json.dumps({'nfl_week': 1, 'captured_at': 'fri',
                          'team_points': {'Bills': 30.4, 'Chargers': 19.7}})

    result = runner.invoke(docket_cli, ['edge', '--week', '2', '--projections',
                                        '-', '--sva-weight', '0.5'],
                           input=capture)

    assert result.exit_code == 0, result.output
    assert 'projections: NFL week 1, weight 50% (captured fri)' in result.output
    assert 'sva -10.7' in result.output and 'sva 50.1' in result.output
    assert 'Buffalo Bills -7' in result.output     # the model leans Bills
    assert 'predict 50.3' in result.output         # (50.5 + 50.1) / 2


def test_edge_refuses_a_stale_projection_week(app, runner, monkeypatch):
    from games.docket.cli import docket_cli
    app.config['ODDS_API_KEY'] = 'k'
    _, game = _nfl_week2(monkeypatch)
    _patch_fetch(monkeypatch, _edge_consensus([game]))
    capture = json.dumps({'nfl_week': 0, 'team_points': {'Bills': 30.4}})

    result = runner.invoke(docket_cli, ['edge', '--week', '2', '--projections',
                                        '-'], input=capture)

    assert result.exit_code == 1
    assert 'has not rolled over' in result.output


def test_edge_warns_for_an_unprojected_nfl_game(app, runner, monkeypatch):
    from games.docket.cli import docket_cli
    app.config['ODDS_API_KEY'] = 'k'
    _, game = _nfl_week2(monkeypatch)
    _patch_fetch(monkeypatch, _edge_consensus([game]))
    capture = json.dumps({'nfl_week': 1, 'team_points': {'Bills': 30.4}})

    result = runner.invoke(docket_cli, ['edge', '--week', '2', '--projections',
                                        '-'], input=capture)

    assert result.exit_code == 0, result.output
    assert 'no projection for Los Angeles Chargers @ Buffalo Bills' in result.output


def test_edge_requires_an_api_key(app, runner, monkeypatch):
    at(monkeypatch, BEFORE_DEADLINE)
    app.config['ODDS_API_KEY'] = ''
    make_week(1)
    db.session.commit()

    result = _invoke(runner, 'edge', '--week', '1')

    assert result.exit_code == 1
    assert 'ODDS_API_KEY' in result.output


def test_edge_prefers_its_own_key_over_the_club_key(app, runner, monkeypatch):
    # the commissioner's scans must not spend the key the scores passes run on
    at(monkeypatch, BEFORE_DEADLINE)
    app.config['ODDS_API_KEY'] = 'club-key'
    app.config['DOCKET_EDGE_ODDS_API_KEY'] = 'edge-key'
    week = make_week(1)
    games = [make_game(week, kickoff=datetime(2026, 9, 6, 18, 0))]
    db.session.commit()
    keys = []
    _patch_fetch(monkeypatch, _edge_consensus(games), keys=keys)

    result = _invoke(runner, 'edge', '--week', '1')

    assert result.exit_code == 0, result.output
    assert keys == ['edge-key']
    assert '400 left on DOCKET_EDGE_ODDS_API_KEY' in result.output


def test_edge_reports_when_nothing_is_pickable(app, runner, monkeypatch):
    # submit-time after every week-1 kickoff -> all games have started
    at(monkeypatch, '2026-09-07T12:00:00')
    app.config['ODDS_API_KEY'] = 'k'
    week = make_week(1)
    games = [make_game(week, kickoff=datetime(2026, 9, 6, 18, 0))
             for _ in range(2)]
    db.session.commit()
    _patch_fetch(monkeypatch, _edge_consensus(games))

    result = _invoke(runner, 'edge', '--week', '1')

    assert result.exit_code == 0, result.output
    assert 'no pickable sides' in result.output


def test_edge_submit_time_flag_reopens_earlier_games(app, runner, monkeypatch):
    # clock is past kickoff, but an explicit earlier --submit-time makes the
    # games pickable again (the "what if I had locked Friday" rerun).
    at(monkeypatch, '2026-09-07T12:00:00')
    app.config['ODDS_API_KEY'] = 'k'
    week = make_week(1)
    games = [make_game(week, kickoff=datetime(2026, 9, 6, 18, 0),
                       home=f'H{i}', away=f'A{i}', total=45.0)
             for i in range(3)]
    week.tiebreaker_game_id = games[0].id
    db.session.commit()
    consensus = _edge_consensus(games)
    _move_total(consensus, games[1], 50.0)
    _patch_fetch(monkeypatch, consensus)

    result = _invoke(runner, 'edge', '--week', '1',
                     '--submit-time', '2026-09-05T12:00:00Z')

    assert result.exit_code == 0, result.output
    assert 'Recommended sheet' in result.output
    assert 'Over 45' in result.output


def _member_week(monkeypatch):
    """Week 1 on Saturday night: one final game (the member's headliner won),
    one live game (a plain pick), and nine open games, two of whose totals
    moved. The member also holds an open coin-flip pick the plan won't keep."""
    at(monkeypatch, '2026-09-05T20:00:00')
    week = make_week(1)
    final = make_game(week, kickoff=datetime(2026, 9, 5, 16, 0), home='FH',
                      away='FA', home_spread=-3.0, total=45.0)
    final.is_final, final.home_score, final.away_score = True, 27, 17
    live = make_game(week, kickoff=datetime(2026, 9, 5, 19, 0), home='LH',
                     away='LA', home_spread=-3.0, total=45.0)
    opens = [make_game(week, kickoff=datetime(2026, 9, 6, 16, 0),
                       home=f'H{i}', away=f'A{i}', home_spread=-3.0,
                       total=45.0) for i in range(9)]
    week.tiebreaker_game_id = opens[0].id
    user = make_user('planner')
    for game, market, side, slot, best in (
            (final, 'spread', 'home', 1, True),
            (live, 'total', 'over', 2, False),
            (opens[8], 'spread', 'away', 3, False)):
        db.session.add(DocketPick(
            user_id=user.id, week_id=week.id, game_id=game.id, market=market,
            side=side, slot=slot, is_best=best,
            line_value=game.home_spread if market == 'spread'
            else game.total_points, book='draftkings'))
    db.session.commit()
    consensus = _edge_consensus([final, live, *opens])
    _move_total(consensus, opens[1], 52.0)
    _move_total(consensus, opens[2], 50.0)
    _patch_fetch(monkeypatch, consensus)
    return week


def test_edge_user_plans_around_held_picks(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    result = _invoke(runner, 'edge', '--week', '1', '--user', 'PLANNER@test.com')

    assert result.exit_code == 0, result.output
    out = result.output
    assert 'Your sheet (planner):' in out
    assert 'FH -3' in out and 'W +2.0' in out and 'HEADLINER' in out
    assert 'live' in out                       # the started, unfinished total
    assert 'open 50.0%' in out                 # the coin-flip pick, priced
    assert 'around your 2 held pick(s)' in out
    assert 'Remove     A8 +3' in out           # the coin flip goes
    assert 'Add        Over 45' in out         # the moved totals come in
    assert 'Headliner' not in out.split('Changes to make')[1]  # spent already
    assert 'Banked 2.0 from 1 graded pick(s), 1 not graded yet' in out
    assert 'locks Sun 11:00 AM CT' in out
    assert '(yours: none on file)' in out


def test_edge_snapshot_prints_one_json_line(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    plain = _invoke(runner, 'edge', '--week', '1', '--user', 'planner')
    result = _invoke(runner, 'edge', '--week', '1', '--user', 'planner',
                     '--snapshot')

    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    tagged = [ln for ln in lines if ln.startswith('EDGE_SNAPSHOT ')]
    assert len(tagged) == 1 and 'EDGE_SNAPSHOT' not in plain.output
    snap = json.loads(tagged[0].split(' ', 1)[1])
    assert snap['week'] == 1 and len(snap['games']) == 11
    assert [p['open'] for p in snap['sheet']] == [False, False, True]
    assert {c['action'] for c in snap['changes']} >= {'remove', 'add'}
    # the readable report is the same with or without it
    assert [ln for ln in lines if ln not in tagged] == plain.output.splitlines()


def test_edge_user_refuses_an_unknown_member(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    result = _invoke(runner, 'edge', '--week', '1', '--user', 'nobody')

    assert result.exit_code == 1
    assert 'no member with that username or email' in result.output


def test_edge_without_user_keeps_the_blank_sheet(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    result = _invoke(runner, 'edge', '--week', '1')

    assert result.exit_code == 0, result.output
    assert 'Your sheet' not in result.output
    assert 'Recommended sheet (top 9 by expected points)' in result.output
    assert 'Expected points:' in result.output


def test_edge_user_refuses_a_blank_name(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    result = _invoke(runner, 'edge', '--week', '1', '--user', '  ')

    assert result.exit_code == 1
    assert '--user needs a username or email' in result.output


def test_edge_user_keeps_the_outlook_when_nothing_is_pickable(
        app, runner, monkeypatch):
    # Sunday night, every kickoff gone: no sides to rank, but the member
    # still gets where their sheet stands and an empty change list
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)

    result = _invoke(runner, 'edge', '--week', '1', '--user', 'planner',
                     '--submit-time', '2026-09-07T12:00:00Z')

    assert result.exit_code == 0, result.output
    out = result.output
    assert 'no pickable sides' in out
    assert 'around your 3 held pick(s)' in out
    assert 'none: your sheet already matches the plan' in out
    assert 'Banked 2.0 from 1 graded pick(s), 2 not graded yet' in out


def test_edge_user_counts_a_thrown_out_case_apart(app, runner, monkeypatch):
    app.config['ODDS_API_KEY'] = 'k'
    _member_week(monkeypatch)
    live = db.session.scalars(
        select(DocketGame).filter_by(home_team='LH')).one()
    live.no_contest = True
    db.session.commit()

    result = _invoke(runner, 'edge', '--week', '1', '--user', 'planner')

    assert result.exit_code == 0, result.output
    assert 'no contest' in result.output        # the pick's own status
    assert ('Banked 2.0 from 1 graded pick(s), 0 not graded yet, '
            '1 thrown out (No Contest)') in result.output
