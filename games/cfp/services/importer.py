"""The round importer. A round arrives whole, with every line, or not at all.

The first round posts the market's lines at the moment it is imported, read
straight from The Odds API (2 credits a run, a dry run included). They differ
from the Docket's, which locked that Tuesday: Brad's ruling, 2026-12-17. Book
order and parsing are the Docket importer's. The later rounds ship before the
quarterfinals (the design doc's step 2).
"""
from datetime import datetime

from flask import current_app

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services.rounds import FIRST_ROUND_MATCHUPS, SEASON_YEAR, round_games
from games.cfp.utils import now_naive
from games.docket.services.importer import (
    _parse_kickoff,
    _select_market,
    decode_payload,
)
from utils.odds_api import OddsApiError, odds_api_get, sport_base_url

# Dec 18 2026 00:00 CT to Dec 20 2026 06:00 CT, in naive UTC: both days of the
# first round, so a regular-season meeting of the same two teams never matches.
FIRST_ROUND_WINDOW = (datetime(2026, 12, 18, 6, 0), datetime(2026, 12, 20, 12, 0))


class ImportRefused(Exception):
    """The round cannot be imported; nothing was written."""


def _live_odds(start: datetime, end: datetime) -> list[dict]:
    """The college board's spreads and totals for one window (2 credits)."""
    resp = odds_api_get(f'{sport_base_url("americanfootball_ncaaf")}/odds', params={
        'apiKey': current_app.config['ODDS_API_KEY'],
        'regions': 'us',
        'markets': 'spreads,totals',
        'oddsFormat': 'american',
        'commenceTimeFrom': f'{start:%Y-%m-%dT%H:%M:%SZ}',
        'commenceTimeTo': f'{end:%Y-%m-%dT%H:%M:%SZ}',
    })
    if resp.status_code != 200:
        raise OddsApiError(f'/odds returned HTTP {resp.status_code}')
    return decode_payload(resp, '/odds')


def import_first_round(*, dry_run: bool = False) -> list[CfpGame]:
    """Post the four first-round games at the current lines. Returns the games
    (unsaved on a dry run); raises ImportRefused, or OddsApiError when the feed
    is down, and writes nothing otherwise.
    """
    if round_games(1):
        raise ImportRefused('The first round is already on the board, and posted '
                            'lines never move.')
    start, end = FIRST_ROUND_WINDOW
    events = _live_odds(start, end)
    now = now_naive()   # after the answer: a kickoff can pass while it loads
    slate = []
    for event in events:
        kickoff = _parse_kickoff(event.get('commence_time'))
        if kickoff is not None and start <= kickoff < end:
            slate.append((event, kickoff))
    games, problems = [], []
    for teams in FIRST_ROUND_MATCHUPS:
        name = ' vs '.join(sorted(teams))
        found = [(e, k) for e, k in slate
                 if {e.get('home_team'), e.get('away_team')} == teams]
        if len(found) != 1:
            problems.append(f'{name}: found {len(found)} games on the feed, need 1')
            continue
        event, kickoff = found[0]
        if kickoff <= now:
            # The feed prices a game in play; that is never a line to post.
            problems.append(f'{name}: it has already kicked off')
            continue
        spread, spread_book = _select_market(event, 'spreads', event['home_team'])
        total, total_book = _select_market(event, 'totals', 'Over')
        if spread is None or total is None:
            problems.append(f'{name}: no book has posted both lines')
            continue
        games.append(CfpGame(
            season_year=SEASON_YEAR, round_number=1, api_event_id=event['id'],
            home_team=event['home_team'], away_team=event['away_team'],
            kickoff=kickoff, home_spread=spread, spread_book=spread_book,
            total_points=total, total_book=total_book))
    if problems:
        raise ImportRefused('; '.join(problems))
    games.sort(key=lambda g: g.kickoff)
    if not dry_run:
        db.session.add_all(games)
        db.session.commit()
    return games
