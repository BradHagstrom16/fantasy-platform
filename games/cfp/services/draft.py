"""The quarterfinals draft: picks and numbers on the early lines, which never
count (Brad, 2026-12-23, ADR-085).

A member ranks the previewed games before the round posts. The draft lives in
``cfp_draft_pick`` and this module is its only writer. It is not a sheet:
nothing grades it, mails a receipt for it, or stops a reminder because of it.
When the round posts, the member's sheet opens filled in from the draft at the
final lines (``carried``), and only saving that sheet makes a pick.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, select

from extensions import db
from games.cfp.models import CfpDraftPick, CfpEnrollment, CfpGame, CfpPreviewLine
from games.cfp.services.importer import _fits
from games.cfp.services.preview import _stored as _early_lines
from games.cfp.services.preview import due_round
from games.cfp.services.rounds import SEASON_YEAR, Round, matchup_slots
from games.cfp.services.sheet import (
    SheetError,
    SheetRow,
    _markets,
    _parse_entry,
    has_sheet,
    line_text,
    side_line,
)
from games.docket.services.grading.snapshots import Market, Side


@dataclass(frozen=True, slots=True)
class Carry:
    """What a draft puts on one open row of the real sheet. ``moved`` names
    the drafted line when the final one is different."""
    side: Side | None
    rank: int
    moved: str | None


def draft_board(now: datetime) -> list[CfpPreviewLine] | None:
    """The early lines a draft can be made on: the whole round, both lines on
    every game, none kicked off. Otherwise None, and the preview is only read."""
    rnd = due_round(now)
    if rnd is None:
        return None
    lines = _early_lines(rnd)
    whole = len(lines) == rnd.games and all(
        line.kickoff > now and line.home_spread is not None
        and line.total_points is not None for line in lines)
    return lines if whole else None


def _drafted(user_id: int, round_number: int) -> dict[tuple[int, str], CfpDraftPick]:
    picks = db.session.scalars(
        select(CfpDraftPick).filter_by(
            user_id=user_id, season_year=SEASON_YEAR, round_number=round_number)).all()
    return {(pick.slot, pick.market): pick for pick in picks}


def has_draft(user_id: int, round_number: int) -> bool:
    return db.session.scalar(
        select(CfpDraftPick.id).filter_by(
            user_id=user_id, season_year=SEASON_YEAR,
            round_number=round_number).limit(1)) is not None


def has_unsaved_draft(user_id: int, round_number: int) -> bool:
    """A draft the member has not turned into a sheet."""
    return (has_draft(user_id, round_number)
            and not has_sheet(user_id, round_number))


def _choice(game: CfpGame | CfpPreviewLine, side: Side) -> str:
    """How a draft stores a side: by team name, never by home or away."""
    return {Side.HOME: game.home_team, Side.AWAY: game.away_team}.get(side, side.value)


def _side(game: CfpGame | CfpPreviewLine, market: Market, choice: str | None) -> Side | None:
    """The drafted side on this game, or None when that team is not in it."""
    if choice is None:
        return None
    if market is Market.TOTAL:
        return Side(choice)
    return {game.home_team: Side.HOME, game.away_team: Side.AWAY}.get(choice)


def draft_rows(user_id: int, board: list[CfpPreviewLine]) -> list[SheetRow]:
    """The member's draft at today's early lines, highest number first."""
    drafted = _drafted(user_id, board[0].round_number)
    markets = _markets(board)
    rows = []
    for i, (line, market) in enumerate(markets):
        pick = drafted.get((line.slot, market.value))
        rows.append(SheetRow(
            game=line, market=market,
            side=_side(line, market, pick.choice) if pick else None,
            rank=pick.rank if pick else len(markets) - i, locked=False))
    return sorted(rows, key=lambda r: -r.rank)


def save_draft(user_id: int, board: list[CfpPreviewLine], entries: dict) -> None:
    """Save a whole draft. ``entries`` maps (preview line id, market value) to
    the raw (side, number) the form sent, under a sheet's own rules."""
    # One draft, one writer: a second tab waits here.
    db.session.scalar(
        select(CfpEnrollment.id)
        .filter_by(user_id=user_id, season_year=SEASON_YEAR)
        .with_for_update())
    markets = _markets(board)
    round_number = board[0].round_number
    picks = []
    for line, market in markets:
        if (line.id, market.value) not in entries:
            raise SheetError('That draft is missing a pick. Reload and try again.')
        side, rank = _parse_entry(
            market, *entries[line.id, market.value], len(markets))
        picks.append(CfpDraftPick(
            user_id=user_id, season_year=SEASON_YEAR, round_number=round_number,
            slot=line.slot, market=market.value, rank=rank,
            choice=_choice(line, side) if side else None,
            line=side_line(line, side) if side else None))
    if len({pick.rank for pick in picks}) != len(picks):
        raise SheetError('Two picks share a number. Use each number once.')
    db.session.execute(
        delete(CfpDraftPick).filter_by(
            user_id=user_id, season_year=SEASON_YEAR, round_number=round_number))
    db.session.add_all(picks)
    db.session.commit()


def carried(user_id: int, rnd: Round, rows: list[SheetRow]) -> dict[str, Carry] | None:
    """The member's draft laid on an unsaved sheet, by row key, or None when
    there is nothing to carry. Kicked-off rows are never in it.

    The open rows' own numbers are dealt out in the draft's order, so the
    sheet holds each number once even after a game has locked.
    """
    open_rows = [row for row in rows if not row.locked]
    drafted = _drafted(user_id, rnd.number)
    if not drafted or not open_rows or has_sheet(user_id, rnd.number):
        return None
    slots = matchup_slots(rnd.number)

    def pick_for(row):
        slot = next(i for i, slot in enumerate(slots) if _fits(row.game, slot))
        return drafted[slot, row.market.value]

    ordered = sorted(open_rows, key=lambda row: -pick_for(row).rank)
    numbers = sorted((row.rank for row in open_rows), reverse=True)
    carry = {}
    for row, rank in zip(ordered, numbers, strict=True):
        pick = pick_for(row)
        side = _side(row.game, row.market, pick.choice)
        moved = None
        if side and side_line(row.game, side) != pick.line:
            what = pick.choice if row.market is Market.SPREAD else 'Total'
            moved = f'{what} was {line_text(row.market, pick.line)} in your draft'
        carry[row.key] = Carry(side=side, rank=rank, moved=moved)
    return carry
