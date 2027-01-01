"""The golf week against the clock: every job finds its event when it fires.

Golf's dates are naive league wall clock (``end_date`` is midnight on the last
day). Production's Postgres session runs in UTC, so comparing one with an aware
"now" moved it five or six hours: the Monday 6 PM results run missed every
event, and The Sentry 2027 (Wednesday to Saturday) was missed by all three.
Run on Postgres (TEST_DATABASE_URL) these tests see that cast; SQLite drops the
offset and cannot.
"""
from datetime import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import select, update

from extensions import db
from games.golf.models import (
    GolfPlayer,
    GolfTournament,
    GolfTournamentField,
    GolfTournamentResult,
)
from games.golf.services.reminders import get_upcoming_tournament_for_reminders
from games.golf.services.sync import (
    TournamentSync,
    get_active_tournaments,
    get_recently_completed_tournaments,
)

SEASON = 2027

# name, first day, last day, first tee (all league wall clock)
AMEX = ('The American Express', datetime(2027, 1, 21), datetime(2027, 1, 24),
        datetime(2027, 1, 21, 10, 30))
SENTRY = ('The Sentry', datetime(2027, 1, 27), datetime(2027, 1, 30),
          datetime(2027, 1, 27, 11, 0))
PEBBLE = ('AT&T Pebble Beach Pro-Am', datetime(2027, 2, 4), datetime(2027, 2, 7),
          datetime(2027, 2, 4, 10, 45))


@pytest.fixture(autouse=True)
def _season(app):
    app.config['SEASON_YEAR'] = SEASON
    app.config['SYNC_MODE'] = 'free'
    app.config['SLASHGOLF_API_KEY'] = 'test-key'


@pytest.fixture()
def at(monkeypatch):
    """Set the golf clock to a league wall-clock time ('2027-01-25 18:00')."""
    monkeypatch.setenv('ENVIRONMENT', 'testing')

    def _at(wall):
        # January and February are CST, UTC-6.
        monkeypatch.setenv('GOLF_FAKE_NOW', f"{wall.replace(' ', 'T')}:05-06:00")
    return _at


def _event(spec, *, status='active', deadline=True, **extra):
    name, start, end, tee = spec
    event = GolfTournament(
        api_tourn_id=f'T-{name}'[:20], name=name, season_year=SEASON,
        start_date=start, end_date=end, pick_deadline=tee if deadline else None,
        purse=9_000_000, status=status, **extra)
    db.session.add(event)
    db.session.commit()
    return event


def _seat_field(event, size=50):
    players = [GolfPlayer(api_player_id=f'F{n}', first_name='F', last_name=str(n))
               for n in range(size)]
    db.session.add_all(players)
    db.session.flush()
    db.session.add_all([GolfTournamentField(tournament_id=event.id, player_id=p.id)
                        for p in players])
    db.session.commit()


class _API:
    """Counts leaderboard calls and answers with one canned payload."""

    def __init__(self, leaderboard=None):
        self.leaderboard, self.calls = leaderboard, 0

    def get_leaderboard(self, tourn_id, year):
        self.calls += 1
        return self.leaderboard


# ── Results: every scheduled run finds an unsettled event ────────────────────

@pytest.mark.parametrize(('spec', 'run'), [
    (AMEX, '2027-01-24 20:30'),
    (AMEX, '2027-01-25 08:00'),
    (AMEX, '2027-01-25 18:00'),
    (AMEX, '2027-01-31 20:30'),     # still unsettled a week on: tried again
    (SENTRY, '2027-01-31 20:30'),
    (SENTRY, '2027-02-01 08:00'),
    (SENTRY, '2027-02-01 18:00'),
], ids=lambda v: v[0] if isinstance(v, tuple) else v)
def test_results_run_finds_the_unsettled_event(app, at, spec, run):
    _event(spec)
    at(run)
    assert [t.name for t in get_recently_completed_tournaments()] == [spec[0]]


def test_results_run_leaves_a_settled_event_alone(app, at):
    _event(AMEX, status='complete', results_finalized=True)
    at('2027-01-25 18:00')
    assert get_recently_completed_tournaments() == []


def test_results_run_waits_for_the_last_day(app, at):
    _event(AMEX)
    at('2027-01-23 20:30')
    assert get_recently_completed_tournaments() == []


# ── Live: the clock opens the event, not a page view ─────────────────────────

def test_live_run_finds_an_event_no_page_view_has_marked_active(app, at):
    _event(SENTRY, status='upcoming')
    at('2027-01-27 12:00')
    assert [t.name for t in get_active_tournaments()] == ['The Sentry']


def test_live_run_ignores_an_event_before_its_lock(app, at):
    _event(SENTRY, status='upcoming')
    at('2027-01-27 08:00')
    assert get_active_tournaments() == []


def test_live_run_never_writes_over_results_settled_while_it_read(app, at):
    """A results run, or the Commish, settles the event while the live read is
    out at the feed. Nothing would ever replace the projections again."""
    at('2027-01-24 20:00')
    event = _event(AMEX)
    player = GolfPlayer(api_player_id='P1', first_name='A', last_name='B')
    db.session.add(player)
    db.session.flush()
    db.session.add(GolfTournamentResult(tournament_id=event.id, player_id=player.id,
                                        status='complete', final_position='1', earnings=1_728_000))
    db.session.commit()

    class _SettledMeanwhile(_API):
        def get_leaderboard(self, tourn_id, year):
            db.session.execute(
                update(GolfTournament).values(status='complete', results_finalized=True),
                execution_options={'synchronize_session': False})
            return super().get_leaderboard(tourn_id, year)

    api = _SettledMeanwhile({'status': 'Official', 'leaderboardRows': [
        {'playerId': 'P1', 'position': '2', 'status': 'active', 'rounds': [{}] * 4, 'total': '-20'}]})
    assert event.results_finalized is False      # loaded before the results landed
    assert TournamentSync(api).sync_live_leaderboard(event) == 0
    assert db.session.scalar(select(GolfTournamentResult.earnings)) == 1_728_000
    assert event.status == 'complete'


# ── Field: a passed lock is final ────────────────────────────────────────────

def test_field_sync_never_reopens_a_passed_lock(app, at):
    """The field job also runs Wednesday, and The Sentry starts on one: the
    feed then lists Thursday's tee times, and writing one would reopen picks
    after a round was played."""
    event = _event(SENTRY)
    at('2027-01-27 18:00')
    api = _API({'leaderboardRows': [
        {'playerId': 'P1', 'firstName': 'A', 'lastName': 'B',
         'teeTimeTimestamp': '2027-01-28T17:00:00Z'}]})

    TournamentSync(api, sync_mode='free').sync_tournament_field(event)

    db.session.refresh(event)
    assert event.pick_deadline == SENTRY[3]
    assert api.calls == 0


def test_field_sync_keeps_a_lock_that_passes_while_the_feed_answers(app, at):
    """A read begun just before the first tee comes back after it."""
    event = _event(SENTRY)
    at('2027-01-27 10:59')

    class _Slow(_API):
        def get_leaderboard(self, tourn_id, year):
            at('2027-01-27 11:01')
            return super().get_leaderboard(tourn_id, year)

    api = _Slow({'leaderboardRows': [
        {'playerId': 'P1', 'firstName': 'A', 'lastName': 'B',
         'teeTimeTimestamp': '2027-01-28T17:00:00Z'}]})
    TournamentSync(api, sync_mode='free').sync_tournament_field(event)

    db.session.refresh(event)
    assert event.pick_deadline == SENTRY[3]
    assert api.calls == 1


# ── The thin-field alert: the evening before, whatever the weekday ───────────

def _run_field_job(app, leaderboard):
    with patch('games.golf.cli.SlashGolfAPI', return_value=_API(leaderboard)), \
         patch('games.golf.services.reminders.send_admin_field_alert',
               return_value=True) as alert:
        result = app.test_cli_runner().invoke(args=['golf', 'sync-run', '--mode', 'field'])
    assert result.exit_code == 0, result.output
    return [db.session.get(GolfTournament, call.args[0]).name for call in alert.call_args_list]


@pytest.mark.parametrize('leaderboard', [None, {'leaderboardRows': []}],
                         ids=['no answer', 'no rows'])
@pytest.mark.parametrize(('spec', 'later', 'eve'), [
    (SENTRY, PEBBLE, '2027-01-26 18:00'),     # a Tuesday
    (AMEX, SENTRY, '2027-01-20 18:00'),       # a Wednesday
], ids=['Sentry', 'AmEx'])
def test_missing_field_alerts_the_evening_before(app, at, spec, later, eve, leaderboard):
    """The feed answers nothing at all until a field posts, which is the case
    the alert exists for. Next week's event, also in the window, stays quiet."""
    _event(spec, status='upcoming', deadline=False)
    _event(later, status='upcoming', deadline=False)
    at(eve)
    assert _run_field_job(app, leaderboard) == [spec[0]]
    assert _run_field_job(app, leaderboard) == []       # once per event


def test_missing_field_is_quiet_before_the_eve(app, at):
    _event(AMEX, status='upcoming', deadline=False)
    for run in ('2027-01-19 18:00', '2027-01-20 08:00'):
        at(run)
        assert _run_field_job(app, None) == []


def test_a_field_already_on_file_needs_no_alert(app, at):
    _seat_field(_event(AMEX, status='upcoming'))
    at('2027-01-20 18:00')
    assert _run_field_job(app, None) == []


# ── Reminders: last week's unsettled event does not silence this week's ──────

def test_reminders_look_past_an_unsettled_event(app, at):
    _event(SENTRY)
    event = _event(PEBBLE, status='upcoming')
    _seat_field(event)
    at('2027-02-03 11:00')
    found, _deadline = get_upcoming_tournament_for_reminders()
    assert found is not None and found.name == PEBBLE[0]


def test_final_reminder_still_sees_the_lock_an_hour_out(app, at):
    """The lock is league wall clock: an hour out it is still ahead, on a UTC
    session too."""
    event = _event(PEBBLE, status='upcoming')
    _seat_field(event)
    at('2027-02-04 09:45')
    found, _deadline = get_upcoming_tournament_for_reminders()
    assert found is not None and found.id == event.id
