"""The pool's half of the game-day scores pass (ADR-063).

Finals only, and one-way: once a game is final the feed never rewrites it.
There is money on these numbers, and the ruling is that the score on the
field stands whatever is declared afterwards (a forfeit posted as 1-0 would
otherwise regrade the round). A correction is the admin's, by hand.
"""
import logging

from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.utils import now_naive
from games.docket.services.importer import same_matchup
from games.docket.services.scores import _event_scores
from games.gameday import GAME_COULD_HAVE_ENDED, GAME_DAY_WINDOW, GameDayConsumer

logger = logging.getLogger(__name__)

SPORT = 'americanfootball_ncaaf'


def wants(sport):
    if sport != SPORT:
        return False
    now = now_naive()
    return db.session.scalar(
        select(CfpGame.id).where(
            CfpGame.is_final.is_(False), CfpGame.no_contest.is_(False),
            CfpGame.kickoff <= now - GAME_COULD_HAVE_ENDED,
            CfpGame.kickoff >= now - GAME_DAY_WINDOW).limit(1)) is not None


def apply(events_by_sport):
    """Write the finals in the payload. A refused matchup is raised after the
    healthy games commit, so the shared pass reports it."""
    events = {e.get('id'): e for e in events_by_sport.get(SPORT, [])}
    # Locked, so a hand-run `flask cfp scores` and the timer take turns: the
    # second one reads the final the first one wrote.
    games = db.session.scalars(
        select(CfpGame).where(CfpGame.api_event_id.in_(list(events)))
        .order_by(CfpGame.id).with_for_update()).all()
    finalized, refused = [], []
    for game in games:
        event = events[game.api_event_id]
        if not same_matchup(event, game):
            refused.append(
                f'{game.api_event_id} now names {event.get("away_team")} @ '
                f'{event.get("home_team")}, not {game.away_team} @ {game.home_team}')
            continue
        home, away = _event_scores(event, game.home_team, game.away_team)
        if home is None or not event.get('completed'):
            continue
        if game.is_final:
            if (game.home_score, game.away_score) != (home, away):
                logger.warning(
                    'CFP: the feed now says %s %s, %s %s; the final on file '
                    '(%s-%s) stands', game.away_team, away, game.home_team,
                    home, game.away_score, game.home_score)
            continue
        game.home_score, game.away_score, game.is_final = home, away, True
        finalized.append(f'{game.away_team} {away}, {game.home_team} {home}')
    db.session.commit()
    if refused:
        raise RuntimeError('; '.join(refused))
    return {'status': 'ok', 'finalized': finalized}


CONSUMER = GameDayConsumer(slug='cfp', wants=wants, apply=apply)
