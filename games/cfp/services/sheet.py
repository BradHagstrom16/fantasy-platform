"""The sheet: one member's ranked picks for one round. The only pick writer.

A round of G games is 2G markets (a spread and a total each) and the numbers
1 to 2G, each used once. That number is storage: a member is only ever shown
the points it pays, the number times the round's multiplier (ADR-087). The
rules this module owns:

- A market freezes at its game's kickoff: its side and its number can never
  change again, and ``save_sheet`` never touches the row.
- The whole round is saved at once, so a saved sheet always holds every
  number exactly once.
- On a member's first save, games already kicked off take the lowest numbers.
- A side left open at kickoff is a missed pick: 0 points, its number spent.
- A game that kicks off between page load and save keeps what was on file;
  the rest of the sheet still saves, in the order the member submitted.
"""
from dataclasses import dataclass

from sqlalchemy import delete, select

from extensions import db
from games.cfp.models import CfpEnrollment, CfpGame, CfpPick
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR, round_games
from games.cfp.utils import now_naive
from games.docket.services.grading.snapshots import Market, Side

SIDES_FOR_MARKET = {
    Market.SPREAD: (Side.AWAY, Side.HOME),
    Market.TOTAL: (Side.OVER, Side.UNDER),
}
SHARED_POINTS = 'Two picks have the same points. Give each pick its own.'


class SheetError(Exception):
    """A refused save, in the member's terms."""


@dataclass(frozen=True, slots=True)
class SheetRow:
    """One market as the sheet shows it, stored or not."""
    game: CfpGame
    market: Market
    side: Side | None
    rank: int
    locked: bool

    @property
    def key(self) -> str:
        return f'{self.game.id}-{self.market.value}'

    @property
    def sides(self) -> list[tuple[str, str]]:
        """(side, label) for each choice on this market."""
        return [(side.value, side_label(self.game, side))
                for side in SIDES_FOR_MARKET[self.market]]


def is_locked(game: CfpGame, now) -> bool:
    return now >= game.kickoff


def side_line(game: CfpGame, side: Side) -> float:
    """The number a side is taken at: its own spread, or the total."""
    if side in (Side.OVER, Side.UNDER):
        return game.total_points
    return game.home_spread if side is Side.HOME else -game.home_spread


def line_text(market: Market, line: float) -> str:
    """'-19.5', 'PK' or '43'."""
    if market is Market.TOTAL:
        return f'{line:g}'
    return 'PK' if line == 0 else f'{line:+g}'


def side_label(game: CfpGame, side: Side) -> str:
    """'Texas Longhorns -19.5' / 'Over 43'."""
    line = side_line(game, side)
    if side in (Side.OVER, Side.UNDER):
        return f'{side.value.capitalize()} {line_text(Market.TOTAL, line)}'
    team = game.home_team if side is Side.HOME else game.away_team
    return f'{team} {line_text(Market.SPREAD, line)}'


def ends_text(rows: list[SheetRow], round_number: int) -> str:
    """'Most points: Utah Utes +1.5 (16). Fewest: Over 51.5 (2).' for a sheet
    or a draft, highest first: said back at every save, so a member who ranked
    it upside down reads it there. '' while either end has no side."""
    top, bottom = rows[0], rows[-1]
    if top.side is None or bottom.side is None:
        return ''
    pays = ROUNDS[round_number].multiplier
    return (f'Most points: {side_label(top.game, top.side)} ({top.rank * pays}). '
            f'Fewest: {side_label(bottom.game, bottom.side)} ({bottom.rank * pays}).')


def _markets(games) -> list[tuple[CfpGame, Market]]:
    return [(game, market) for game in games
            for market in (Market.SPREAD, Market.TOTAL)]


def _stored(user_id: int, round_number: int) -> dict[tuple[int, str], CfpPick]:
    picks = db.session.scalars(
        select(CfpPick).filter_by(
            user_id=user_id, season_year=SEASON_YEAR,
            round_number=round_number)
        .execution_options(populate_existing=True)).all()
    return {(p.game_id, p.market): p for p in picks}


def _default_ranks(markets, now) -> dict[tuple[int, str], int]:
    """The starting order of an unsaved sheet: open games first, in kickoff
    order, so anything already kicked off sits on the lowest numbers."""
    ordered = sorted(markets, key=lambda m: is_locked(m[0], now))
    return {(game.id, market.value): len(ordered) - i
            for i, (game, market) in enumerate(ordered)}


def sheet_rows(user_id: int, round_number: int, now=None) -> list[SheetRow]:
    """The member's sheet for a round, highest number first."""
    now = now or now_naive()
    markets = _markets(round_games(round_number))
    stored = _stored(user_id, round_number)
    defaults = _default_ranks(markets, now)
    rows = []
    for game, market in markets:
        key = (game.id, market.value)
        pick = stored.get(key)
        rows.append(SheetRow(
            game=game, market=market,
            side=Side(pick.side) if pick and pick.side else None,
            rank=pick.rank if pick else defaults[key],
            locked=is_locked(game, now)))
    return sorted(rows, key=lambda r: -r.rank)


def has_sheet(user_id: int, round_number: int) -> bool:
    return db.session.scalar(
        select(CfpPick.id).filter_by(
            user_id=user_id, season_year=SEASON_YEAR,
            round_number=round_number).limit(1)) is not None


def _parse_entry(market: Market, raw_side, raw_rank, size: int):
    try:
        rank = int(raw_rank)
    except (TypeError, ValueError):
        rank = 0
    if not 1 <= rank <= size:
        raise SheetError('Every pick needs its own points. Reload and try again.')
    if not raw_side:
        return None, rank
    if raw_side not in {s.value for s in SIDES_FOR_MARKET[market]}:
        raise SheetError('That side is not on this board.')
    return Side(raw_side), rank


def save_sheet(user_id: int, round_number: int, entries: dict) -> bool:
    """Save a round. ``entries`` maps (game_id, market value) to the raw
    (side, number) the form sent. Returns True when a game kicked off after
    the page loaded, so its submitted change was left out.
    """
    if round_number not in ROUNDS:
        raise SheetError('There is no such round.')
    # One sheet, one writer: a second tab waits here, then reads fresh rows.
    db.session.scalar(
        select(CfpEnrollment.id)
        .filter_by(user_id=user_id, season_year=SEASON_YEAR)
        .with_for_update())
    now = now_naive()
    markets = _markets(round_games(round_number))
    if not markets:
        raise SheetError('The lines for that round are not posted yet.')
    size = len(markets)
    stored = _stored(user_id, round_number)
    defaults = _default_ranks(markets, now)

    frozen, open_entries, late = {}, [], False
    for game, market in markets:
        key = (game.id, market.value)
        if is_locked(game, now):
            frozen[key] = stored[key].rank if key in stored else defaults[key]
            # The form offers no controls on a locked row, so an entry for
            # one means the page was loaded before its kickoff.
            late = late or key in entries
            continue
        if key not in entries:
            raise SheetError('That sheet is missing a pick. Reload and try again.')
        open_entries.append((key, *_parse_entry(market, *entries[key], size)))

    if not open_entries:
        raise SheetError('Every game in this round has kicked off.')
    submitted = [rank for _key, _side, rank in open_entries]
    available = sorted(set(range(1, size + 1)) - set(frozen.values()), reverse=True)
    if len(set(submitted)) != len(submitted):
        raise SheetError(SHARED_POINTS)
    if not late and set(submitted) != set(available):
        raise SheetError('Some of those points are on a pick that has locked. '
                         'Reload and try again.')

    # Delete and insert rather than update in place: two rows trading
    # numbers would collide on the one-number-per-round constraint.
    open_keys = {key for key, _side, _rank in open_entries}
    db.session.execute(
        delete(CfpPick).where(
            CfpPick.id.in_([p.id for k, p in stored.items() if k in open_keys])))
    db.session.flush()

    def add(key, side, rank):
        db.session.add(CfpPick(
            user_id=user_id, season_year=SEASON_YEAR,
            round_number=round_number, game_id=key[0], market=key[1],
            side=side.value if side else None, rank=rank))

    open_entries.sort(key=lambda e: -e[2])
    for (key, side, _rank), rank in zip(open_entries, available, strict=True):
        add(key, side, rank)
    for key, rank in frozen.items():
        if key not in stored:
            add(key, None, rank)
    db.session.commit()
    return late
