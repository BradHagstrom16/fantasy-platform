"""The round importer. A round arrives whole, with every line, or not at all.

Where the lines come from (Brad, 2026-12-17):

- The first round, the semifinals and the final post the market's lines at the
  moment of the import, read straight from The Odds API (2 credits a run, a dry
  run included). The Docket's season ends before the semifinals.
- The quarterfinals copy the Docket's locked lines, so the club shows one
  number on each game. No credits.

Which games belong to a round comes from the bracket (``rounds.matchup_slots``).
Book order and feed parsing are the Docket importer's.
"""
from datetime import date, datetime

from flask import current_app
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR, matchup_slots, round_games
from games.cfp.utils import now_naive
from games.docket.models import DocketGame
from games.docket.services.importer import (
    _parse_kickoff,
    _select_market,
    decode_payload,
)
from utils.odds_api import OddsApiError, odds_api_get, sport_base_url

SPORT = 'americanfootball_ncaaf'

# The round that shares the Docket's numbers.
DOCKET_ROUND = 2

# Each round's days, midnight CT to 6:00 AM CT, in naive UTC: an earlier
# meeting of the same two teams never matches.
WINDOWS = {
    1: (datetime(2026, 12, 18, 6, 0), datetime(2026, 12, 20, 12, 0)),
    2: (datetime(2026, 12, 30, 6, 0), datetime(2027, 1, 2, 12, 0)),
    3: (datetime(2027, 1, 14, 6, 0), datetime(2027, 1, 16, 12, 0)),
    4: (datetime(2027, 1, 25, 6, 0), datetime(2027, 1, 26, 12, 0)),
}

# The morning (CT) each later round should be up by. Until then the morning run
# waits for a missing line; from then on it fails, which emails the Commish.
DUE = {2: date(2026, 12, 29), 3: date(2027, 1, 5), 4: date(2027, 1, 19)}


class ImportRefused(Exception):
    """The round cannot be imported; nothing was written."""


def _live_board(start: datetime, end: datetime) -> list[CfpGame]:
    """The college board for one window at the current lines (2 credits)."""
    resp = odds_api_get(f'{sport_base_url(SPORT)}/odds', params={
        'apiKey': current_app.config['ODDS_API_KEY'],
        'regions': 'us',
        'markets': 'spreads,totals',
        'oddsFormat': 'american',
        'commenceTimeFrom': f'{start:%Y-%m-%dT%H:%M:%SZ}',
        'commenceTimeTo': f'{end:%Y-%m-%dT%H:%M:%SZ}',
    })
    if resp.status_code != 200:
        raise OddsApiError(f'/odds returned HTTP {resp.status_code}')
    games = []
    for event in decode_payload(resp, '/odds'):
        kickoff = _parse_kickoff(event.get('commence_time'))
        if kickoff is None or not start <= kickoff < end:
            continue
        if not all(event.get(key) for key in ('id', 'home_team', 'away_team')):
            raise OddsApiError('/odds returned an event without its id or teams')
        spread, spread_book = _select_market(event, 'spreads', event['home_team'])
        total, total_book = _select_market(event, 'totals', 'Over')
        games.append(CfpGame(
            api_event_id=event['id'], home_team=event['home_team'],
            away_team=event['away_team'], kickoff=kickoff,
            home_spread=spread, spread_book=spread_book,
            total_points=total, total_book=total_book))
    return games


def _docket_board(start: datetime, end: datetime) -> list[CfpGame]:
    """The Docket's college games for one window at its locked lines."""
    return [
        CfpGame(
            api_event_id=source.api_event_id, home_team=source.home_team,
            away_team=source.away_team, kickoff=source.kickoff,
            home_spread=source.home_spread, spread_book=source.spread_book,
            total_points=source.total_points, total_book=source.total_book)
        for source in db.session.scalars(
            select(DocketGame).where(
                DocketGame.sport == SPORT,
                DocketGame.kickoff >= start, DocketGame.kickoff < end))
    ]


def _fits(game: CfpGame, slot) -> bool:
    """One team from each side of the slot."""
    one, other = slot
    return ((game.home_team in one and game.away_team in other)
            or (game.away_team in one and game.home_team in other))


def import_round(round_number: int, *, dry_run: bool = False) -> list[CfpGame]:
    """Post one round's games. Returns them (unsaved on a dry run); raises
    ImportRefused, or OddsApiError when the feed is down, and writes nothing
    otherwise.
    """
    if round_games(round_number):
        raise ImportRefused(f'{ROUNDS[round_number].name}: already on the board, and '
                            'posted lines never move.')
    if round_number == DOCKET_ROUND:
        read, source, unposted = (
            _docket_board, 'the Docket', 'the Docket has not locked both lines')
    else:
        read, source, unposted = _live_board, 'the feed', 'no book has posted both lines'
    board = read(*WINDOWS[round_number])
    now = now_naive()   # after the answer: a kickoff can pass while it loads
    games, problems = [], []
    for slot in matchup_slots(round_number):
        name = ' vs '.join(' or '.join(sorted(side)) for side in slot)
        found = [game for game in board if _fits(game, slot)]
        if len(found) != 1:
            problems.append(f'{name}: found {len(found)} games on {source}, need 1')
            continue
        game = found[0]
        if game.kickoff <= now:
            # The feed prices a game in play; that is never a line to post.
            problems.append(f'{name}: it has already kicked off')
        elif game.home_spread is None or game.total_points is None:
            problems.append(f'{name}: {unposted}')
        else:
            game.season_year, game.round_number = SEASON_YEAR, round_number
            games.append(game)
    if problems:
        raise ImportRefused('; '.join(problems))
    games.sort(key=lambda g: g.kickoff)
    if not dry_run:
        db.session.add_all(games)
        db.session.commit()
    return games
