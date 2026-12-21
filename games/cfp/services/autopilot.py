"""The morning run: what keeps the pool going with nobody at the keyboard.

Fired daily at 7:30 AM CT (``deploy/cfp-sync.*``), after the Docket's 7:00 line
run whose lines the quarterfinals copy. Five steps, in this order:

1. Finals the game-day pass missed. That pass gives up on a game 12 hours after
   kickoff, so without this one a late final would wait for a person.
2. The record letter, for a settled round nobody has been sent
   (``services/record.py``; after the title game, the final standings).
3. The next round, once every game of the posted one has kicked off.
4. The announcement, for a posted round nobody has been told about.
5. The quarterfinals preview's early lines, until that round posts
   (``services/preview.py``). Look-only, so a dead feed is a wait, not a problem.

Each step runs whatever happened to the one before. A round that can't post yet
is a wait until its due date (``importer.DUE``) and a problem after it; any
problem fails the run, which is what emails the Commish.

The first round of a season is posted by hand.
"""
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from flask import current_app
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services import gameday, preview
from games.cfp.services.importer import DUE, ImportRefused, import_round
from games.cfp.services.notifications import announce_round
from games.cfp.services.record import owed_rounds, send_round_record
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR, current_round, round_games
from games.gameday import DAYS_FROM, GAME_COULD_HAVE_ENDED, fetch_scores
from utils.odds_api import OddsApiError
from utils.time import to_ct

logger = logging.getLogger(__name__)

# Kicked off this long ago and still no final: a person has to look.
STUCK_AFTER = timedelta(hours=8)


@dataclass
class Report:
    done: list[str] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    stood_down: str | None = None


def run(now: datetime) -> Report:
    """One firing at ``now`` (naive UTC). Never raises for a step's failure."""
    report = Report()
    if current_round() is None:
        report.stood_down = 'no round is posted yet; the first is posted by hand'
        return report
    for step in (_finals, _record, _next_round, _announce, _preview):
        # Deliberately broad: a dead odds feed must not keep the members from
        # hearing about a round, nor a mail failure keep a final from landing.
        try:
            step(now, report)
        except Exception as exc:
            db.session.rollback()
            logger.exception('CFP morning run: a step failed')
            report.problems.append(str(exc))
    if not (report.problems or report.done) and _season_over(now):
        report.stood_down = (f'every game is settled; next is '
                             f'`flask records close cfp {SEASON_YEAR}`')
    return report


def _open_games(now):
    """Games that could have ended and have no result."""
    return db.session.scalars(
        select(CfpGame).where(
            CfpGame.season_year == SEASON_YEAR,
            CfpGame.is_final.is_(False), CfpGame.no_contest.is_(False),
            CfpGame.kickoff <= now - GAME_COULD_HAVE_ENDED)
        .order_by(CfpGame.kickoff)).all()


def _finals(now, report):
    # The feed looks back DAYS_FROM days: past that, asking again buys nothing.
    if any(game.kickoff >= now - timedelta(days=DAYS_FROM) for game in _open_games(now)):
        events = fetch_scores(gameday.SPORT, current_app.config['ODDS_API_KEY'])
        summary = gameday.apply({gameday.SPORT: events})
        report.done += [f'Final: {line}' for line in summary['finalized']]
    report.problems += [
        f'{game.away_team} at {game.home_team} has no final. Enter the score or '
        'rule it No Contest at /cfp/admin/'
        for game in _open_games(now) if game.kickoff <= now - STUCK_AFTER]


def _record(now, report):
    for rnd in owed_rounds(now):
        sent = send_round_record(rnd, now)
        if sent:
            report.done.append(f'{rnd.name} record: {sent} letters')
        elif sent == 0:
            report.problems.append(f'{rnd.name}: the record letter reached nobody')


def _next_round(now, report):
    current = current_round()
    if current.number == max(ROUNDS):
        return
    rnd = ROUNDS[current.number + 1]
    try:
        if any(game.kickoff > now for game in round_games(current.number)):
            raise ImportRefused(f'{current.name}: still to play')
        games = import_round(rnd.number)
    except ImportRefused as exc:
        overdue = to_ct(now).date() >= DUE[rnd.number]
        (report.problems if overdue else report.waiting).append(
            f'{rnd.name} not posted. {exc}')
        return
    report.done.append(f'{rnd.name} posted: {len(games)} games')


def _announce(now, report):
    rnd = current_round()
    sent = announce_round(rnd, now)
    if sent:
        report.done.append(f'{rnd.name} announced: {sent} letters')
    elif sent == 0:
        report.problems.append(f'{rnd.name}: the announcement reached nobody')


def _preview(now, report):
    rnd = preview.due_round(now)
    if rnd is None:
        return
    try:
        seen = preview.refresh(rnd, now)
    except OddsApiError as exc:
        report.waiting.append(f'{rnd.name} preview not refreshed. {exc}')
        return
    if seen:
        report.done.append(f'{rnd.name} preview: early lines on {seen} of {rnd.games} games')
    else:
        report.waiting.append(f'{rnd.name} preview: the feed has none of its games')


def _season_over(now) -> bool:
    rnd = current_round()
    return rnd.number == max(ROUNDS) and all(
        game.is_settled and game.kickoff <= now for game in round_games(rnd.number))
