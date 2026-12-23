"""The quarterfinals preview: early lines to look at and to draft on
(``services/draft.py``), never to pick on.

The quarterfinals post on the Docket's locked lines, ten days after the first
round ends. Until then the room shows the matchups at the market's current
lines, refreshed by the morning run (2 credits each).

They live in their own table and never in ``cfp_game``: a row there opens the
sheets, sends the announcement, and refuses the real import.
"""
from datetime import datetime

from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpPreviewLine
from games.cfp.services.importer import (
    DOCKET_ROUND,
    DUE,
    WINDOWS,
    _fits,
    _live_board,
)
from games.cfp.services.rounds import (
    ROUNDS,
    SEASON_YEAR,
    Round,
    current_round,
    matchup_slots,
    round_games,
)
from games.cfp.services.sheet import side_label
from games.docket.services.grading.snapshots import Side
from utils.time import to_ct


def due_round(now: datetime) -> Round | None:
    """The quarterfinals, from the last first-round kickoff until they post;
    otherwise None."""
    current = current_round()
    if current is None or current.number != DOCKET_ROUND - 1:
        return None
    if any(game.kickoff > now for game in round_games(current.number)):
        return None
    return ROUNDS[DOCKET_ROUND]


def _stored(rnd: Round) -> list[CfpPreviewLine]:
    return db.session.scalars(
        select(CfpPreviewLine)
        .filter_by(season_year=SEASON_YEAR, round_number=rnd.number)
        .order_by(CfpPreviewLine.kickoff, CfpPreviewLine.slot)).all()


def refresh(rnd: Round, now: datetime) -> int:
    """Read the round's current lines. Returns how many games the feed had. A
    game it left out keeps its last lines, and the time they were read."""
    board = _live_board(*WINDOWS[rnd.number])
    stored = {line.slot: line for line in _stored(rnd)}
    seen = 0
    for number, slot in enumerate(matchup_slots(rnd.number)):
        # The feed prices a game in play; that is not an early line.
        found = [game for game in board if game.kickoff > now and _fits(game, slot)]
        if len(found) != 1:
            continue
        game, line = found[0], stored.get(number)
        if line is None:
            line = CfpPreviewLine(
                season_year=SEASON_YEAR, round_number=rnd.number, slot=number)
            db.session.add(line)
        line.home_team, line.away_team = game.home_team, game.away_team
        line.kickoff = game.kickoff
        # A line the books took down is shown as down, not as yesterday's.
        line.home_spread, line.total_points = game.home_spread, game.total_points
        line.refreshed_at = now
        seen += 1
    db.session.commit()
    return seen


def _favorite(line: CfpPreviewLine) -> str | None:
    """'Utah Utes -6.5', or None while no book has a spread."""
    if line.home_spread is None:
        return None
    return side_label(line, Side.HOME if line.home_spread <= 0 else Side.AWAY)


def preview(now: datetime) -> dict | None:
    """What the sheet page shows, or None when there is nothing to preview."""
    rnd = due_round(now)
    lines = [line for line in _stored(rnd) if line.kickoff > now] if rnd else []
    if not lines:
        return None
    return {
        'round': rnd,
        'games': [{'line': line, 'spread': _favorite(line)} for line in lines],
        'posts_on': DUE[rnd.number],
        # The day passed with no round up: the page stops naming it.
        'late': to_ct(now).date() > DUE[rnd.number],
        # The oldest read: the page never calls a line fresher than it is.
        'as_of': min(line.refreshed_at for line in lines),
    }
