"""The Slate (DESIGN.md 9.16): the open week's board, read only, for anyone.

The pick page is the only other place the week's games and eligibility
show, and it is a player's own: their used teams, their pick, their
controls. The slate is the pool's: every game with its locked line, each
pool team's state under the same rule the pick page applies
(``board.open_pool_teams`` with no used set), and beside each pool team the
still-standing players who still hold it.

Holdings follow the room's one visibility rule (9.9): only weeks whose
deadline has passed are read, so the open week's picks, the only ones that
could say who is taking what, never enter a holder list. They follow the
phase the week is in, as ``game_logic.get_used_team_ids`` does: regular
weeks before the playoff, playoff weeks inside it (the CFP reset, 1.10).

A record, never a decision surface: no controls, no countdown, no
recommendation, no inventory strength (1.5, 10.13).
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import joinedload

from games.cfb.models import CfbEnrollment, CfbGame, CfbPick, CfbTeam, CfbWeek
from games.cfb.services import board as board_service
from games.cfb.services import weeks as week_reads
from games.cfb.services.field import SpentBy
from games.cfb.utils import (
    deadline_has_passed,
    get_cfp_eliminated_teams,
    get_week_display_name,
    is_week_playoff,
    make_aware,
)

# Up to this many still standing, each pool team names them; above it the
# line is a count ("Open to 9 of 14 still standing"). Names are the late
# field's register (1.9): early, a wall of names answers nothing.
SLATE_NAMES_MAX = 6


@dataclass(frozen=True, slots=True)
class TeamHolding:
    holders: tuple[CfbEnrollment, ...]   # survivors who still hold it, by name
    spent_by: tuple[SpentBy, ...]        # survivors who spent it, week order


@dataclass(frozen=True, slots=True)
class Slate:
    week: CfbWeek
    games: list[CfbGame]                 # kickoff order, None-safe
    open_games: list[CfbGame]
    hidden_games: list[CfbGame]
    board_states: dict
    team_spreads: dict
    open_teams: list[CfbTeam]
    holdings: dict[int, TeamHolding]
    legend_states: list[str]
    hidden_sentence: str
    lines_pending: bool
    survivors: int
    total: int
    names: bool                          # name the holders, or count them
    pool_size: int
    # (survivor, open teams they still hold), by name: the page's one-line
    # answer to "what can each of them still pick". Counted, never graded.
    survivor_open: tuple[tuple[CfbEnrollment, int], ...]


def _holdings(week, enrollments, teams) -> dict[int, TeamHolding]:
    """{team_id: TeamHolding} over the week's phase, revealed weeks only."""
    playoff = is_week_playoff(week)
    phase_weeks = [w for w in week_reads.season_weeks(week.season_year)
                   if w.id != week.id
                   and is_week_playoff(w) == playoff
                   and deadline_has_passed(w.deadline)]
    survivors = sorted((e for e in enrollments if not e.is_eliminated),
                       key=lambda e: e.get_display_name().casefold())
    by_user = {e.user_id: e for e in survivors}
    labels = {w.id: get_week_display_name(w) for w in phase_weeks}
    numbers = {w.id: w.week_number for w in phase_weeks}
    picks = []
    if phase_weeks and survivors:
        picks = (CfbPick.query
                 .filter(CfbPick.week_id.in_(numbers.keys()),
                         CfbPick.user_id.in_(by_user.keys()))
                 .all())
    spent = defaultdict(list)
    for pick in sorted(picks, key=lambda p: numbers[p.week_id]):
        spent[pick.team_id].append(SpentBy(
            enrollment=by_user[pick.user_id],
            week_number=numbers[pick.week_id],
            week_label=labels[pick.week_id]))
    holdings = {}
    for team in teams:
        burned = {s.enrollment.user_id for s in spent.get(team.id, ())}
        holdings[team.id] = TeamHolding(
            holders=tuple(e for e in survivors if e.user_id not in burned),
            spent_by=tuple(spent.get(team.id, ())))
    return holdings


def build_slate(week, current_time) -> Slate:
    """The read-only board for ``week`` (the open pick week)."""
    games = CfbGame.query.filter_by(week_id=week.id).all()
    games.sort(key=lambda g: g.game_time or datetime.max)
    for game in games:
        game._aware_time = make_aware(game.game_time)

    lines_pending = bool(games) and all(
        g.home_team_spread is None for g in games)
    playoff = is_week_playoff(week)
    cfp_out = get_cfp_eliminated_teams() if playoff else set()

    team_spreads = {}
    for game in games:
        if game.home_team_spread is None:
            continue
        for team_id in (game.home_team_id, game.away_team_id):
            if team_id:
                team_spreads[team_id] = game.get_spread_for_team(team_id)

    open_teams = board_service.open_pool_teams(
        games, used_ids=set(), cfp_out_names=cfp_out,
        current_time=current_time)
    states = board_service.board_states(
        games, preview=lines_pending, used_ids=set(),
        eligible_ids={t.id for t in open_teams}, cfp_out_names=cfp_out,
        current_time=current_time, team_spreads=team_spreads)
    open_games, hidden_games = board_service.partition_board(games, states)

    enrollments = (CfbEnrollment.query.filter_by(season_year=week.season_year)
                   .options(joinedload(CfbEnrollment.user)).all())
    teams = week_reads.season_teams(week.season_year)
    on_slate = [t for g in games for t in (g.home_team, g.away_team)
                if t is not None]
    holdings = _holdings(week, enrollments, on_slate)
    open_count = defaultdict(int)
    for team in open_teams:
        for enrollment in holdings[team.id].holders:
            open_count[enrollment.id] += 1
    standing = sorted((e for e in enrollments if not e.is_eliminated),
                      key=lambda e: e.get_display_name().casefold())
    survivors = len(standing)

    return Slate(
        week=week,
        games=games,
        open_games=open_games,
        hidden_games=hidden_games,
        board_states=states,
        team_spreads=team_spreads,
        open_teams=open_teams,
        holdings=holdings,
        legend_states=board_service.legend_census(states, ledger_reasons=set()),
        hidden_sentence=board_service.hidden_games_sentence(hidden_games, states),
        lines_pending=lines_pending,
        survivors=survivors,
        total=len(enrollments),
        names=survivors <= SLATE_NAMES_MAX,
        pool_size=len(teams),
        survivor_open=tuple((e, open_count[e.id]) for e in standing),
    )
