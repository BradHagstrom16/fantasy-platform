"""The sheet receipt: one letter per sitting, through the hourly desk (the
Docket's ADR-070, Brad 2026-10-02).

Every save of a round's sheet STAMPS the member's ``CfpSheetReceipt`` row
(``touch``, called by the save route; nothing mails from a route). The Club
Desk's hourly firing (``club-remind``, ``services/desk.py``) mails each OWED,
FILED sheet once, as it stands, and stamps ``sent_at``:

- owed: ``sent_at`` is null or behind ``touched_at``;
- filed: at the save, every pick on a game still ahead had a side. A sheet
  saved with a pick open is the reminders' job, not a receipt's;
- the sitting is over: ``RECEIPT_QUIET`` since the last save, so a firing at
  the top of the hour never mails a sheet the member is still changing. Once
  every game of the round has kicked off nothing can change, so the wait is
  waived and the letter says the round is locked.

A change after a sent receipt resends once, as "Sheet updated". A reminder in
the same firing satisfies the receipt (the desk marks it). A refused send
leaves the row owed for the next firing.
"""
import logging
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from extensions import db
from games.cfp.models import CfpPick, CfpSheetReceipt
from games.cfp.services.enrollment import get_enrollment
from games.cfp.services.payment import payment_nudge_for
from games.cfp.services.record import pick_line
from games.cfp.services.rounds import SEASON_YEAR, Round, round_games
from games.cfp.services.sheet import sheet_rows, side_label
from games.cfp.utils import now_naive
from games.docket.services.record import points_text
from models.user import User
from utils.email_layout import Letter, items_block, site_url, tab_block
from utils.time import format_deadline_short

logger = logging.getLogger(__name__)

# How long a sheet must sit unsaved before a firing mails it.
RECEIPT_QUIET = timedelta(minutes=10)


# ---------------------------------------------------------------------------
# The touch (the save route)
# ---------------------------------------------------------------------------

def _row(user_id, round_number):
    return db.session.scalar(
        select(CfpSheetReceipt).filter_by(
            user_id=user_id, season_year=SEASON_YEAR, round_number=round_number))


def _advance(user_id, round_number, now) -> bool:
    """Move ``touched_at`` forward to ``now``, never back, in one statement: a
    touch that read the clock before another save's touch can't land after it
    and hide the newer save. True when a row exists (moved or already newer)."""
    db.session.execute(
        update(CfpSheetReceipt)
        .where(CfpSheetReceipt.user_id == user_id,
               CfpSheetReceipt.season_year == SEASON_YEAR,
               CfpSheetReceipt.round_number == round_number,
               CfpSheetReceipt.touched_at < now)
        .values(touched_at=now)
        .execution_options(synchronize_session=False))
    db.session.commit()
    return _row(user_id, round_number) is not None


def _stamp(user_id, round_number, now):
    if _advance(user_id, round_number, now):
        return
    db.session.add(CfpSheetReceipt(
        user_id=user_id, season_year=SEASON_YEAR, round_number=round_number,
        touched_at=now))
    try:
        db.session.commit()
    except IntegrityError:
        # Two saves raced to insert the member's row; the other one won.
        db.session.rollback()
        _advance(user_id, round_number, now)


def touch(user_id, round_number, now=None):
    """Stamp the member's last save of a round's sheet (naive UTC; the route
    leaves ``now`` None and reads the seam-aware clock). Never gates the save
    the route just committed: a failed stamp is logged and rolled back."""
    if now is None:
        now = now_naive()
    try:
        _stamp(user_id, round_number, now)
    except Exception:
        db.session.rollback()
        logger.exception('CFP sheet stamp failed for user %s, round %s',
                         user_id, round_number)


# ---------------------------------------------------------------------------
# The drain (the Club Desk)
# ---------------------------------------------------------------------------

def _filed(row: CfpSheetReceipt) -> bool:
    """Every pick on a game still ahead at the save had a side."""
    picks = db.session.scalars(
        select(CfpPick).filter_by(
            user_id=row.user_id, season_year=SEASON_YEAR,
            round_number=row.round_number)).all()
    return bool(picks) and all(
        pick.side for pick in picks if pick.game.kickoff > row.touched_at)


def _round_locked(rnd: Round, now) -> bool:
    return all(game.kickoff <= now for game in round_games(rnd.number))


def owed_receipts(rnd: Round, now) -> list[CfpSheetReceipt]:
    """The round's owed rows whose sheet was filed and whose sitting is over
    at ``now`` (naive UTC)."""
    locked = _round_locked(rnd, now)
    rows = db.session.scalars(
        select(CfpSheetReceipt)
        .filter_by(season_year=SEASON_YEAR, round_number=rnd.number)
        .filter(or_(CfpSheetReceipt.sent_at.is_(None),
                    CfpSheetReceipt.touched_at > CfpSheetReceipt.sent_at))
        .order_by(CfpSheetReceipt.user_id)).all()
    return [row for row in rows
            if (locked or now - row.touched_at >= RECEIPT_QUIET) and _filed(row)]


def compose_receipts(rnd: Round, now) -> list[tuple]:
    """``[(user, letter, row)]`` for every owed, filed sheet of ``rnd``: the
    desk sends each and, on acceptance, marks its row."""
    locked = _round_locked(rnd, now)
    composed = []
    for row in owed_receipts(rnd, now):
        user = db.session.get(User, row.user_id)
        nudge = payment_nudge_for(get_enrollment(user.id), bool(user.is_admin))
        letter = receipt_letter(rnd, sheet_rows(user.id, rnd.number, now), now,
                                nudge, changed=row.sent_at is not None,
                                locked=locked)
        composed.append((user, letter, row))
    return composed


def mark_receipt_sent(row: CfpSheetReceipt, now) -> None:
    """Stage ``sent_at`` (no commit: the desk commits once per firing)."""
    row.sent_at = now


# ---------------------------------------------------------------------------
# The letter
# ---------------------------------------------------------------------------

def _end(row, rnd: Round) -> str:
    """'Texas Longhorns -13, 16 points': the pick at one end of the sheet.
    The letter names both, so a sheet ranked upside down shows it."""
    side = side_label(row.game, row.side) if row.side else 'No pick'
    return f'{side}, {points_text(row.rank * rnd.multiplier)}'


def receipt_letter(rnd: Round, rows, now, nudge, *, changed=False,
                   locked=False) -> Letter:
    """The receipt as a Club Letter: the sheet is the content the CTA acts on.
    ``rows`` is the member's sheet, highest number first. ``changed`` says a
    receipt went before; ``locked`` words it for a round with every game gone."""
    ahead = sorted(row.game.kickoff for row in rows if row.game.kickoff > now)
    what = 'Sheet updated' if changed else 'Sheet saved'
    if locked:
        headline = 'your sheet is in'
        preheader = f'Every {rnd.name} game has kicked off.'
        lede = [f'Every {rnd.name} game has kicked off. This is the sheet you saved.']
        when = ('Locked', 'Every game has kicked off')
    else:
        lock = format_deadline_short(ahead[0])
        headline = 'your sheet is updated' if changed else 'your sheet is saved'
        # Not "every pick has a side": a first save after a kickoff keeps that
        # game's picks open, and missed.
        preheader = f'Your sheet is saved. The next game locks {lock}.'
        lede = ['This is your sheet as it stands after your latest save. '
                'Change any pick until its game kicks off.' if changed else
                'This is your saved sheet. Change any pick until its game '
                'kicks off.']
        when = ('Next lock', lock)
    return Letter(
        subject=f'{what}: CFP, {rnd.name}',
        headline=f'CFP Confidence, {rnd.name}: {headline}',
        game_slug='cfp',
        season=SEASON_YEAR,
        preheader=preheader,
        lede=lede,
        facts=[when, ('Most points', _end(rows[0], rnd)),
               ('Fewest points', _end(rows[-1], rnd))],
        extras=[items_block([pick_line(row, rnd.number, now) for row in rows],
                            title='Your sheet')],
        cta=('Open Your Sheet', f'{site_url()}/cfp/?round={rnd.number}'),
        supporting=['Each game locks at its own kickoff. A pick on a locked game '
                    'stands.'],
        notes=[tab_block(nudge, 'cfp')],
    )
