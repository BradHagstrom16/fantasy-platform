"""The round importer. A round arrives whole, with every line, or not at all.

The first round copies the Docket's locked lines, so the club never posts two
numbers on one game and the import spends no API credits. The later rounds
come straight from The Odds API and ship before the quarterfinals (the design
doc's step 2).
"""
from datetime import datetime

from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.rounds import FIRST_ROUND_MATCHUPS, SEASON_YEAR, round_games
from games.docket.models import DocketGame

# Dec 18 2026 00:00 CT to Dec 20 2026 06:00 CT, in naive UTC: both days of the
# first round, so a regular-season meeting of the same two teams never matches.
FIRST_ROUND_WINDOW = (datetime(2026, 12, 18, 6, 0), datetime(2026, 12, 20, 12, 0))


class ImportRefused(Exception):
    """The round cannot be imported; nothing was written."""


def import_first_round(*, dry_run: bool = False) -> list[CfpGame]:
    """Copy the four first-round games off the Docket. Returns the games
    (unsaved on a dry run); raises ImportRefused and writes nothing otherwise.
    """
    if round_games(1):
        raise ImportRefused('The first round is already on the board, and posted '
                            'lines never move.')
    start, end = FIRST_ROUND_WINDOW
    slate = db.session.scalars(
        select(DocketGame).where(
            DocketGame.sport == 'americanfootball_ncaaf',
            DocketGame.kickoff >= start, DocketGame.kickoff < end)).all()
    games, problems = [], []
    for teams in FIRST_ROUND_MATCHUPS:
        name = ' vs '.join(sorted(teams))
        found = [g for g in slate if {g.home_team, g.away_team} == teams]
        if len(found) != 1:
            problems.append(f'{name}: found {len(found)} games on the Docket, need 1')
            continue
        source = found[0]
        if source.spread_locked_at is None or source.total_locked_at is None:
            problems.append(f'{name}: the Docket has not locked both lines')
            continue
        games.append(CfpGame(
            season_year=SEASON_YEAR, round_number=1,
            api_event_id=source.api_event_id,
            home_team=source.home_team, away_team=source.away_team,
            kickoff=source.kickoff,
            home_spread=source.home_spread, spread_book=source.spread_book,
            total_points=source.total_points, total_book=source.total_book))
    if problems:
        raise ImportRefused('; '.join(problems))
    games.sort(key=lambda g: g.kickoff)
    if not dry_run:
        db.session.add_all(games)
        db.session.commit()
    return games
