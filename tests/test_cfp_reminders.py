"""CFP Confidence Pool: the lock reminders, as the Club Desk sends them."""
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.reminders import next_game_day
from games.cfp.services.sheet import save_sheet
from games.club_desk import run_desk
from tests._cfp_fixtures import (
    entries_for,
    make_first_round,
    make_game,
    make_member,
    set_now,
)
from tests._club_desk_fixtures import capture

FIESTA = datetime(2026, 12, 31, 0, 30)      # Wed Dec 30, 6:30 PM CT
COTTON = datetime(2027, 1, 1, 17, 0)        # Fri Jan 1, 11:00 AM CT
PEACH = datetime(2027, 1, 1, 21, 0)
ROSE = datetime(2027, 1, 2, 1, 0)           # still Jan 1 in Central time
POSTED = datetime(2026, 12, 29, 13, 0)
DAY, TWO_HOURS = timedelta(hours=24), timedelta(hours=2)


@pytest.fixture
def quarterfinals(app, monkeypatch):
    """Round 2 on the board, the pool's own clock at the Tuesday it posted."""
    set_now(monkeypatch, POSTED.isoformat())
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    with app.app_context():
        yield [make_game(event, round_number=2, home=home, away=away, kickoff=kickoff)
               for event, away, home, kickoff in (
                   ('ev-fiesta', 'Miami Hurricanes', 'Utah Utes', FIESTA),
                   ('ev-cotton', 'Tennessee Volunteers', 'Notre Dame Fighting Irish', COTTON),
                   ('ev-peach', 'BYU Cougars', 'Georgia Bulldogs', PEACH),
                   ('ev-rose', 'Texas Longhorns', 'Wake Forest Demon Deacons', ROSE))]


def fire(at, *, accept=None, **kwargs):
    """One desk firing at naive-UTC ``at``: (letters, run, pushes)."""
    sent, mail = capture(accept=accept)
    with mail, patch('games.cfp.services.reminders.send_push') as push:
        run = run_desk(at.replace(tzinfo=UTC), anchors=('cfp',), scheduled=True, **kwargs)
    return sent, run, push.call_args_list


def flag(game):
    return db.session.get(CfpGame, game.id).last_reminder_tier


def test_both_tiers_go_to_a_member_with_no_sheet(quarterfinals):
    user = make_member('blank')
    fiesta = quarterfinals[0]

    sent, run, pushes = fire(FIESTA - DAY)
    assert [m['subject'] for m in sent] == ['Locks tomorrow: CFP, Quarterfinals']
    plain = sent[0]['plain']
    assert 'You have not saved a Quarterfinals sheet yet.' in plain
    assert 'Deadline: Wednesday, Dec 30 · 6:30 PM CT' in plain
    assert '- Miami Hurricanes at Utah Utes, 6:30 PM CT: spread and total' in plain
    assert 'Georgia' not in plain            # Friday's games have their own letter
    assert 'https://cccfantasy.com/cfp/?round=2' in plain
    assert run.latched == {'cfp': '24h'} and flag(fiesta) == '24h'
    assert pushes[0].args == ([user.id],)
    assert pushes[0].kwargs['title'] == 'CFP picks lock Wed 6:30 PM CT'

    sent, _run, pushes = fire(FIESTA - TWO_HOURS)
    assert [m['subject'] for m in sent] == ['Two hours left: CFP, Quarterfinals']
    assert pushes[0].kwargs['title'] == 'CFP picks lock in 2 hrs'
    assert flag(fiesta) == '2h'


def test_each_game_day_gets_its_own_pair(quarterfinals):
    """Friday's three games share one reminder, keyed to the first kickoff."""
    make_member('blank')
    assert next_game_day(FIESTA - DAY).games == quarterfinals[:1]
    friday = next_game_day(FIESTA)
    assert friday.games == quarterfinals[1:]
    assert next_game_day(COTTON) is None     # the day is under way, nothing follows

    fire(FIESTA - TWO_HOURS)
    sent, _run, _pushes = fire(COTTON - DAY)
    assert 'Deadline: Friday, Jan 1 · 11:00 AM CT' in sent[0]['plain']
    assert '- Texas Longhorns at Wake Forest Demon Deacons, 7:00 PM CT' in sent[0]['plain']
    assert flag(quarterfinals[1]) == '24h'
    # No second nag before the 3:00 PM game.
    assert fire(PEACH - TWO_HOURS)[0] == []


def test_only_an_open_pick_that_day_is_nagged(quarterfinals):
    done, partial = make_member('done'), make_member('partial')
    make_member('stranger', enrolled=False)
    save_sheet(done.id, 2, entries_for(quarterfinals))
    entries = entries_for(quarterfinals)
    entries[quarterfinals[0].id, 'total'] = (None, entries[quarterfinals[0].id, 'total'][1])
    save_sheet(partial.id, 2, entries)

    sent, _run, _pushes = fire(FIESTA - DAY)
    assert [m['to'] for m in sent] == ['partial@example.com']
    assert 'You have not saved' not in sent[0]['plain']
    assert 'Utah Utes, 6:30 PM CT: total' in sent[0]['plain']
    # Wednesday's hole says nothing about Friday, where that sheet is full.
    assert fire(COTTON - DAY)[0] == []
    assert flag(quarterfinals[1]) is None    # nobody needed it, so it stays open


def test_a_tier_sends_once_and_a_failed_send_retries(quarterfinals):
    make_member('blank')
    sent, run, _pushes = fire(FIESTA - DAY - timedelta(minutes=30), accept=lambda to: False)
    assert len(sent) == 1 and run.exit_code == 1 and flag(quarterfinals[0]) is None
    assert len(fire(FIESTA - DAY + timedelta(minutes=30))[0]) == 1
    assert fire(FIESTA - DAY + timedelta(minutes=30))[0] == []


def test_a_dry_run_writes_nothing(quarterfinals):
    make_member('blank')
    sent, run, pushes = fire(FIESTA - DAY, dry_run=True)
    assert (sent, pushes) == ([], [])
    assert run.latched == {'cfp': '24h'} and flag(quarterfinals[0]) is None


def test_quiet_between_tiers_and_before_a_round(app):
    with app.app_context():
        assert next_game_day(POSTED) is None
        _sent, run, _pushes = fire(POSTED)
        assert run.skipped == {'cfp': 'no week to answer for'} and run.exit_code == 0


def test_the_desk_clock_is_the_only_one_read(quarterfinals):
    """`--dry-run --now` is only truthful in production if nothing else looks."""
    make_member('blank')
    reads = [patch(f'games.cfp.{where}', side_effect=AssertionError(where))
             for where in ('utils.now_utc', 'services.sheet.now_naive')]
    for p in reads:
        p.start()
    try:
        assert len(fire(FIESTA - DAY)[0]) == 1
    finally:
        for p in reads:
            p.stop()


def test_a_saturday_morning_game_gets_its_24h_letter_while_friday_is_still_ahead(
        app, monkeypatch):
    """Round 1: Saturday's 24-hour mark (Fri 11:00 AM) comes before Friday's
    7:00 PM kickoff, so the desk answers for the day whose tier is due."""
    set_now(monkeypatch, '2026-12-17T18:00:00')
    with app.app_context():
        friday, saturday, *_rest = make_first_round()
        make_member('blank')
        sent, _run, _pushes = fire(saturday.kickoff - DAY)
        assert 'Deadline: Saturday, Dec 19 · 11:00 AM CT' in sent[0]['plain']
        assert (flag(friday), flag(saturday)) == (None, '24h')
        # Friday's own last call is untouched by it.
        sent, _run, _pushes = fire(friday.kickoff - TWO_HOURS)
        assert 'Deadline: Friday, Dec 18 · 7:00 PM CT' in sent[0]['plain']
        assert (flag(friday), flag(saturday)) == ('2h', '24h')


def test_a_kickoff_moved_mid_send_keeps_its_cleared_flag(quarterfinals):
    """The admin's move commits while the letters go out: the old time's tier
    must not land on the new time."""
    make_member('blank')
    fiesta = quarterfinals[0]

    def move_then_accept(_to):
        db.session.execute(db.update(CfpGame).where(CfpGame.id == fiesta.id).values(
            kickoff=FIESTA + DAY, last_reminder_tier=None))
        return True

    sent, _run, _pushes = fire(FIESTA - DAY, accept=move_then_accept)
    assert len(sent) == 1
    db.session.expire_all()
    assert flag(fiesta) is None
