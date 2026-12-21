"""Scoring and standings. Pure reads: nothing here is stored, so there is no
grading job to run and an admin ruling shows on the next page load.

A pick is worth its number times the round's multiplier: all of it for a
win, half for a push or a No Contest, nothing for a loss or a missed pick.
The win/loss/push call is the Docket's grading engine, so the two rooms can
never grade one line two ways.
"""
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import contains_eager, joinedload

from extensions import db
from games.cfp.models import CfpEnrollment, CfpGame, CfpPick
from games.cfp.services.rounds import (
    ROUNDS,
    SEASON_YEAR,
    Round,
    current_round,
    round_games,
)
from games.cfp.services.sheet import side_label
from games.cfp.utils import now_naive
from games.docket.services.grading.engine import grade_pick_outcome
from games.docket.services.grading.snapshots import (
    GameSnapshot,
    Market,
    Outcome,
    Side,
)

SHARE = {'win': 1.0, 'push': 0.5, 'no_contest': 0.5, 'loss': 0.0, 'missed': 0.0}
# The word a result is printed as, on every page and in every letter.
RESULT_WORDS = {
    'win': 'Won', 'loss': 'Lost', 'push': 'Push',
    'no_contest': 'No Contest', 'missed': 'Missed',
}


def result_for(game: CfpGame, market: str, side: str | None, now) -> str | None:
    """'win' | 'loss' | 'push' | 'no_contest' | 'missed', or None while the
    pick is still undecided. Nothing settles before kickoff, not even a game
    already ruled No Contest: until then its number can still move, and a
    standings line that counted it would show a sealed pick."""
    if now < game.kickoff:
        return None
    if side is None:
        return 'missed'
    if game.no_contest:
        return 'no_contest'
    if not game.is_final:
        return None
    outcome = grade_pick_outcome(
        GameSnapshot(
            api_event_id=game.api_event_id, sport='americanfootball_ncaaf',
            home_team=game.home_team, away_team=game.away_team,
            kickoff_at_deadline=game.kickoff, home_spread=game.home_spread,
            total=game.total_points, home_score=game.home_score,
            away_score=game.away_score),
        Market(market), Side(side))
    return {Outcome.WIN: 'win', Outcome.LOSS: 'loss', Outcome.PUSH: 'push'}[outcome]


def points_for(result: str, rank: int, round_number: int) -> float:
    return SHARE[result] * rank * ROUNDS[round_number].multiplier


@dataclass
class Standing:
    enrollment: CfpEnrollment
    points: float = 0.0
    correct: int = 0
    by_round: dict[int, float] = field(default_factory=dict)
    # What the current round can still pay this member.
    to_play: int = 0
    rank: int = 0

    @property
    def key(self):
        """Points, then most correct picks; level on both is a shared place."""
        return (self.points, self.correct)


def member_count() -> int:
    return db.session.scalar(
        select(func.count(CfpEnrollment.id)).filter_by(season_year=SEASON_YEAR))


def standings(now=None) -> list[Standing]:
    """Every entry, best first, in competition rank (1, 1, 3)."""
    now = now or now_naive()
    rows = {e.user_id: Standing(enrollment=e) for e in db.session.scalars(
        select(CfpEnrollment).filter_by(season_year=SEASON_YEAR)
        .options(joinedload(CfpEnrollment.user)))}
    live = current_round()
    spent = dict.fromkeys(rows, 0)
    has_sheet = set()
    picks = db.session.scalars(
        select(CfpPick).join(CfpPick.game)
        .filter(CfpPick.season_year == SEASON_YEAR)
        .options(contains_eager(CfpPick.game)))
    for pick in picks:
        row = rows.get(pick.user_id)
        if row is None:
            continue
        is_live_round = live is not None and pick.round_number == live.number
        if is_live_round:
            has_sheet.add(pick.user_id)
        result = result_for(pick.game, pick.market, pick.side, now)
        if result is None:
            continue
        points = points_for(result, pick.rank, pick.round_number)
        row.points += points
        row.correct += result == 'win'
        row.by_round[pick.round_number] = row.by_round.get(pick.round_number, 0.0) + points
        if is_live_round:
            spent[pick.user_id] += pick.rank * live.multiplier
    if live is not None:
        _set_to_play(rows, live, spent, has_sheet, now)
    ordered = sorted(
        rows.values(),
        key=lambda r: (-r.points, -r.correct, r.enrollment.get_display_name().casefold()))
    for row in ordered:
        row.rank = 1 + sum(1 for other in ordered if other.key > row.key)
    return ordered


def _set_to_play(rows, live: Round, spent, has_sheet, now):
    """The numbers not yet decided. A member with no sheet can still rank the
    open games, whose numbers sit above the ones already gone."""
    gone = 2 * sum(1 for g in round_games(live.number) if now >= g.kickoff)
    missed = gone * (gone + 1) // 2 * live.multiplier
    for user_id, row in rows.items():
        row.to_play = live.total_points - (
            spent[user_id] if user_id in has_sheet else missed)


def _pick_view(pick: CfpPick, now) -> dict:
    """One pick as the standings page prints it."""
    result = result_for(pick.game, pick.market, pick.side, now)
    return {
        'game': pick.game,
        'market': pick.market,
        'label': side_label(pick.game, Side(pick.side)) if pick.side else 'No pick',
        'rank': pick.rank,
        'value': pick.rank * ROUNDS[pick.round_number].multiplier,
        'result': result,
        'points': points_for(result, pick.rank, pick.round_number) if result else None,
        'sealed': now < pick.game.kickoff,
    }


def picks_by_member(board: list[dict]) -> dict[int, list[dict]]:
    """The revealed board turned around: each member's picks, highest number
    first, keyed by user id."""
    by_member = {}
    for entry in board:
        for member in entry['members']:
            by_member.setdefault(member['user'].id, []).extend(member['picks'].values())
    for picks in by_member.values():
        picks.sort(key=lambda p: -p['rank'])
    return by_member


def own_sealed_picks(user_id: int, round_number: int, now=None) -> list[dict]:
    """The viewer's own picks on games not yet kicked off. Only ever called
    with the signed-in member's own id: nobody else's sealed pick is loaded."""
    now = now or now_naive()
    picks = db.session.scalars(
        select(CfpPick).join(CfpPick.game)
        .filter(CfpPick.season_year == SEASON_YEAR,
                CfpPick.round_number == round_number,
                CfpPick.user_id == user_id,
                CfpGame.kickoff > now)
        .options(contains_eager(CfpPick.game)))
    return [_pick_view(pick, now) for pick in picks]


def revealed_board(round_number: int, now=None) -> list[dict]:
    """Everyone's picks on the games that have kicked off, latest kickoff
    last. The kickoff test is in the query: a sealed pick is never loaded."""
    now = now or now_naive()
    board = {}
    picks = db.session.scalars(
        select(CfpPick).join(CfpPick.game)
        .filter(CfpPick.season_year == SEASON_YEAR,
                CfpPick.round_number == round_number,
                CfpGame.kickoff <= now)
        .options(contains_eager(CfpPick.game), joinedload(CfpPick.user))
        .order_by(CfpGame.kickoff, CfpGame.id))
    for pick in picks:
        game = board.setdefault(pick.game_id, {'game': pick.game, 'members': {}})
        member = game['members'].setdefault(
            pick.user_id, {'user': pick.user, 'picks': {}})
        member['picks'][pick.market] = _pick_view(pick, now)
    return [
        {'game': entry['game'],
         'members': sorted(entry['members'].values(),
                           key=lambda m: m['user'].get_display_name().casefold())}
        for entry in board.values()
    ]
