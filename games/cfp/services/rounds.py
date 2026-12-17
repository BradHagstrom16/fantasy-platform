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

# The first round's matchups by The Odds API's participant names; the importer
# copies these four and nothing else off the Docket's December slate.
FIRST_ROUND_MATCHUPS = (
    frozenset({'Indiana Hoosiers', 'BYU Cougars'}),
    frozenset({'Iowa Hawkeyes', 'Tennessee Volunteers'}),
    frozenset({'Boise State Broncos', 'Texas Longhorns'}),
    frozenset({'Texas Tech Red Raiders', 'Miami Hurricanes'}),
)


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
