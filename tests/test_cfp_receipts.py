"""CFP Confidence Pool: the sheet receipt, as the Club Desk sends it (ADR-070)."""
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpSheetReceipt
from games.cfp.services.receipts import touch
from games.cfp.services.reminders import last_game_day, next_game_day
from games.cfp.services.sheet import save_sheet
from games.club_desk import run_desk
from tests._cfp_fixtures import (
    THURSDAY,
    entries_for,
    login,
    make_first_round,
    make_game,
    make_member,
    set_now,
)
from tests._club_desk_fixtures import capture
from tests.test_cfp_routes import form_for

FIESTA = datetime(2026, 12, 31, 0, 30)      # Wed Dec 30, 6:30 PM CT
COTTON = datetime(2027, 1, 1, 17, 0)        # Fri Jan 1, 11:00 AM CT
PEACH = datetime(2027, 1, 1, 21, 0)
ROSE = datetime(2027, 1, 2, 1, 0)           # still Jan 1 in Central time
POSTED = datetime(2026, 12, 29, 13, 0)
MINUTE = timedelta(minutes=1)


@pytest.fixture
def quarterfinals(app, monkeypatch):
    set_now(monkeypatch, POSTED.isoformat())
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    with app.app_context():
        yield [make_game(event, round_number=2, home=home, away=away, kickoff=kickoff)
               for event, away, home, kickoff in (
                   ('ev-fiesta', 'Miami Hurricanes', 'Utah Utes', FIESTA),
                   ('ev-cotton', 'Tennessee Volunteers', 'Notre Dame Fighting Irish', COTTON),
                   ('ev-peach', 'BYU Cougars', 'Georgia Bulldogs', PEACH),
                   ('ev-rose', 'Texas Longhorns', 'Wake Forest Demon Deacons', ROSE))]


def fire(at, *, accept=None):
    """One desk firing at naive-UTC ``at``: (letters, run)."""
    sent, mail = capture(accept=accept)
    with mail, patch('games.cfp.services.reminders.send_push'):
        run = run_desk(at.replace(tzinfo=UTC), anchors=('cfp',), scheduled=True)
    return sent, run


def saved(user, games, at, **kwargs):
    save_sheet(user.id, 2, entries_for(games, **kwargs))
    touch(user.id, 2, now=at)


def row(user):
    return db.session.scalar(select(CfpSheetReceipt).filter_by(user_id=user.id))


def test_a_saved_sheet_is_mailed_once_after_the_sitting(quarterfinals):
    user = make_member('filer')
    saved(user, quarterfinals, POSTED)

    assert fire(POSTED + 5 * MINUTE)[0] == []          # still at it
    sent, _run = fire(POSTED + timedelta(hours=1))
    assert [m['subject'] for m in sent] == ['Sheet saved: CFP, Quarterfinals']
    plain = sent[0]['plain']
    assert 'CFP Confidence, Quarterfinals: your sheet is saved' in plain
    assert 'Next lock: Wednesday, Dec 30 · 6:30 PM CT' in plain
    # Both ends, so a sheet ranked upside down shows it (ADR-087).
    assert 'Most points: Utah Utes -3, 16 points' in plain
    assert 'Fewest points: Over 50, 2 points' in plain
    assert '- 16 points: Utah Utes -3 (Miami Hurricanes at Utah Utes)' in plain
    assert '- 14 points: Over 50 (Miami Hurricanes at Utah Utes)' in plain
    assert 'https://cccfantasy.com/cfp/?round=2' in plain
    assert row(user).sent_at == POSTED + timedelta(hours=1)

    assert fire(POSTED + timedelta(hours=2))[0] == []  # once


def test_a_change_after_the_receipt_says_updated(quarterfinals):
    user = make_member('tinker')
    saved(user, quarterfinals, POSTED)
    fire(POSTED + timedelta(hours=1))
    touch(user.id, 2, now=POSTED + timedelta(hours=3))
    sent, _run = fire(POSTED + timedelta(hours=4))
    assert [m['subject'] for m in sent] == ['Sheet updated: CFP, Quarterfinals']
    assert 'your sheet is updated' in sent[0]['plain']


def test_a_sheet_saved_with_an_open_pick_gets_no_receipt(quarterfinals):
    user = make_member('halfway')
    entries = entries_for(quarterfinals)
    key = next(iter(entries))
    entries[key] = (None, entries[key][1])
    save_sheet(user.id, 2, entries)
    touch(user.id, 2, now=POSTED)
    assert fire(POSTED + timedelta(hours=1))[0] == []
    assert row(user).sent_at is None


def test_a_first_save_after_a_kickoff_never_claims_every_pick(quarterfinals, monkeypatch):
    """The game already gone takes the lowest numbers with no side: missed."""
    user = make_member('latecomer')
    set_now(monkeypatch, (FIESTA + MINUTE).isoformat())
    games = quarterfinals[1:]
    save_sheet(user.id, 2, entries_for(games, ranks=range(8, 2, -1)))
    touch(user.id, 2, now=FIESTA + MINUTE)
    sent, _run = fire(FIESTA + timedelta(hours=1))
    plain = sent[0]['plain']
    assert 'Every pick has a side' not in plain
    assert 'This is your saved sheet. Change any pick until its game kicks off.' in plain
    assert ('- 4 points: No pick on the spread (Miami Hurricanes at Utah Utes) · '
            'Missed, 0 points') in plain


def test_a_refused_receipt_stays_owed(quarterfinals):
    user = make_member('bounced')
    saved(user, quarterfinals, POSTED)
    sent, _run = fire(POSTED + timedelta(hours=1), accept=lambda to: False)
    assert len(sent) == 1 and row(user).sent_at is None
    assert len(fire(POSTED + timedelta(hours=2))[0]) == 1


def test_a_save_after_the_last_day_begins_is_still_mailed(quarterfinals):
    """Friday's first kickoff begins the round's last day: the desk keeps
    answering for that day, only to drain receipts, and anchors nothing."""
    user = make_member('late')
    saved(user, quarterfinals, POSTED)
    fire(POSTED + timedelta(hours=1))

    after_cotton = COTTON + 10 * MINUTE
    assert next_game_day(after_cotton) is None
    assert last_game_day(after_cotton).locks_at == COTTON
    assert last_game_day(COTTON - MINUTE) is None

    touch(user.id, 2, now=PEACH - 5 * MINUTE)
    assert fire(PEACH)[0] == []                        # still at it
    sent, run = fire(PEACH + timedelta(hours=1))
    assert run.anchors == []
    assert [m['subject'] for m in sent] == ['Sheet updated: CFP, Quarterfinals']
    plain = sent[0]['plain']
    assert 'Next lock: Friday, Jan 1 · 7:00 PM CT' in plain
    assert '(Miami Hurricanes at Utah Utes) · Locked' in plain


def test_a_save_just_before_the_last_kickoff_reads_as_locked(quarterfinals):
    user = make_member('buzzer')
    saved(user, quarterfinals, POSTED)
    touch(user.id, 2, now=ROSE - 2 * MINUTE)
    sent, run = fire(ROSE)                             # no quiet wait once locked
    assert run.anchors == []
    plain = sent[0]['plain']
    assert 'CFP Confidence, Quarterfinals: your sheet is in' in plain
    assert 'Every Quarterfinals game has kicked off. This is the sheet you saved.' in plain
    assert 'Locked: Every game has kicked off' in plain


def test_a_dry_run_marks_nothing(quarterfinals):
    user = make_member('dry')
    saved(user, quarterfinals, POSTED)
    sent, mail = capture()
    with mail:
        run_desk((POSTED + timedelta(hours=1)).replace(tzinfo=UTC),
                 anchors=('cfp',), scheduled=True, dry_run=True)
    assert sent == [] and row(user).sent_at is None


def test_saving_the_sheet_stamps_the_receipt_and_mails_nothing(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    user = make_member('router')
    login(client, user)
    games = make_first_round()
    sent, mail = capture()
    with mail:
        client.post('/cfp/sheet/1', data=form_for(entries_for(games)))
    assert sent == []
    stamp = row(user)
    assert (stamp.round_number, stamp.sent_at) == (1, None)
    assert stamp.touched_at == datetime.fromisoformat(THURSDAY)


def test_touch_upserts_one_row(quarterfinals):
    user = make_member('twice')
    touch(user.id, 2, now=POSTED)
    touch(user.id, 2, now=POSTED + MINUTE)
    rows = db.session.scalars(select(CfpSheetReceipt)).all()
    assert len(rows) == 1 and rows[0].touched_at == POSTED + MINUTE


def test_a_late_landing_older_touch_never_moves_the_stamp_back(quarterfinals):
    """A touch that read the clock first but wrote second (two tabs saving at
    once) must not hide the newer save from the receipt."""
    user = make_member('two_tabs')
    saved(user, quarterfinals, POSTED)
    fire(POSTED + timedelta(hours=1))                  # receipt sent
    newer = POSTED + timedelta(hours=2)
    touch(user.id, 2, now=newer)
    touch(user.id, 2, now=newer - MINUTE)              # the paused one lands last
    db.session.expire_all()
    assert row(user).touched_at == newer
    sent, _run = fire(newer + timedelta(hours=1))
    assert [m['subject'] for m in sent] == ['Sheet updated: CFP, Quarterfinals']
