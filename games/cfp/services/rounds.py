"""The four rounds: their names, sizes, multipliers, and the fixed dates.

Every number the rules page, the sheet and the standings print comes from
here, never from prose.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from extensions import db
from games.cfp.models import CfpGame

# The season being played (the year it kicks off in, like every CCC game).
SEASON_YEAR = 2026

# Self-serve joining closes at the last first-round kickoff: Sat Dec 19 2026,
# 6:30 PM CT. Naive UTC, like every cfp_* column.
JOIN_CLOSES_AT = datetime(2026, 12, 20, 0, 30)

# The final standings keep the lounge seat for a week after the record closes
# (Tue Jan 26 2027); then the pool moves to the second bill: Tue Feb 2, 6:00 AM
# CT, the same hour the Docket's seat ends. Naive UTC.
LOUNGE_SEAT_ENDS_AT = datetime(2027, 2, 2, 12, 0)


@dataclass(frozen=True, slots=True)
class Round:
    number: int
    name: str
    dates: str
    games: int
    multiplier: int

    @property
    def picks(self) -> int:
        """A spread and a total on every game."""
        return self.games * 2

    @property
    def top_points(self) -> int:
        return self.picks * self.multiplier

    @property
    def total_points(self) -> int:
        return self.picks * (self.picks + 1) // 2 * self.multiplier


ROUNDS = {r.number: r for r in (
    Round(1, 'First Round', 'Dec 18-19', 4, 1),
    Round(2, 'Quarterfinals', 'Dec 30 and Jan 1', 4, 2),
    Round(3, 'Semifinals', 'Jan 14-15', 2, 4),
    Round(4, 'National Championship', 'Jan 25', 1, 8),
)}

POOL_POINTS = sum(r.total_points for r in ROUNDS.values())

# The 2026 bracket by The Odds API's participant names: each team with a bye,
# and the first-round game whose winner it plays. The order is the bracket's
# (it never reseeds): the first two quarterfinals meet in one semifinal, the
# last two in the other.
BRACKET = (
    (frozenset({'Georgia Bulldogs'}), frozenset({'Indiana Hoosiers', 'BYU Cougars'})),
    (frozenset({'Wake Forest Demon Deacons'}),
     frozenset({'Boise State Broncos', 'Texas Longhorns'})),
    (frozenset({'Utah Utes'}), frozenset({'Texas Tech Red Raiders', 'Miami Hurricanes'})),
    (frozenset({'Notre Dame Fighting Irish'}),
     frozenset({'Iowa Hawkeyes', 'Tennessee Volunteers'})),
)


def matchup_slots(round_number: int) -> list[tuple[frozenset, frozenset]]:
    """Each game of a round as the two sets of teams that can meet in it. Who
    advanced is never read from our own finals: a forfeit can send the other
    team through, and the board being imported already names the right one."""
    if round_number == 1:
        return [tuple(frozenset({team}) for team in sorted(pair)) for _bye, pair in BRACKET]
    slots = list(BRACKET)
    for _ in range(round_number - 2):
        survivors = [one | other for one, other in slots]
        slots = list(zip(survivors[::2], survivors[1::2], strict=True))
    return slots


def round_games(round_number: int, season_year: int = SEASON_YEAR) -> list[CfpGame]:
    """One round's games in kickoff order; empty until the round is imported."""
    return db.session.scalars(
        select(CfpGame)
        .filter_by(season_year=season_year, round_number=round_number)
        .order_by(CfpGame.kickoff, CfpGame.id)).all()


def current_round(season_year: int = SEASON_YEAR) -> Round | None:
    """The latest round whose lines are posted, or None before the first."""
    number = db.session.scalar(
        select(func.max(CfpGame.round_number)).filter_by(season_year=season_year))
    return ROUNDS[number] if number is not None else None
