"""The pool's board for the club's permanent record (ADR-068).

The registry's ``season_finishes`` seam: the standings page's own rows and
places, once every game of every round is settled.
"""
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR
from games.cfp.services.standings import standings
from games.cfp.utils import now_naive
from models.records import FinishDraft, SeasonNotClosed


def season_finishes(season_year: int) -> list[FinishDraft]:
    # The standings read one season, so the operator's year must be that one.
    if season_year != SEASON_YEAR:
        raise SeasonNotClosed(f'The CFP pool has no {season_year} season')
    now = now_naive()
    total = sum(rnd.games for rnd in ROUNDS.values())
    # A game ruled No Contest early settles nothing until its kickoff.
    settled = sum(1 for game in db.session.scalars(
        select(CfpGame).filter_by(season_year=season_year))
        if game.is_settled and now >= game.kickoff)
    if settled < total:
        raise SeasonNotClosed(
            f'The CFP pool {season_year}: {settled} of {total} games settled')
    return [
        FinishDraft(
            user_id=row.enrollment.user_id,
            name=row.enrollment.get_display_name(),
            place=row.rank,
            outcome=None,
            detail=f'{row.points:g} points · {row.correct} correct',
        )
        for row in standings(now)
    ]
