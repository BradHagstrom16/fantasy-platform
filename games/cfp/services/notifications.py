"""The "picks are open" announcement: one letter and one push per round.

Sent by the morning run (``services/autopilot.py``) to every member, whoever
posted the round. The latch is ``CfpGame.announced_at`` on all of the round's
games, so a moved kickoff can't lose it. It is committed with the first accepted
letter: a mail outage retries the next morning, and neither a bad address nor a
run cut off partway ever mails anyone twice.
"""
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from extensions import db
from games.cfp.models import CfpEnrollment, CfpGame
from games.cfp.services.draft import has_unsaved_draft
from games.cfp.services.importer import DOCKET_ROUND
from games.cfp.services.payment import payment_nudge_for
from games.cfp.services.rounds import SEASON_YEAR, Round, round_games
from games.cfp.services.sheet import side_label
from games.docket.services.grading.snapshots import Side
from utils.email import send_platform_email
from utils.email_layout import Letter, items_block, render_letter, site_url, tab_block
from utils.push import send_push
from utils.time import format_ct, format_deadline_short

logger = logging.getLogger(__name__)


def announce_round(rnd: Round, now: datetime) -> int | None:
    """Tell every member the round is open. Returns how many letters were
    accepted, or None when there is nothing to say: already announced, every
    game under way, or no members."""
    games = round_games(rnd.number)
    if any(game.announced_at for game in games):
        return None
    ahead = [game for game in games if game.kickoff > now]
    enrollments = db.session.scalars(
        select(CfpEnrollment).filter_by(season_year=SEASON_YEAR)
        .options(joinedload(CfpEnrollment.user)).order_by(CfpEnrollment.user_id)).all()
    if not ahead or not enrollments:
        return None
    user_ids = [enrollment.user_id for enrollment in enrollments]
    locks = format_deadline_short(ahead[0].kickoff)
    ttl = int((ahead[0].kickoff - now).total_seconds())

    # Every letter is composed before the first goes out, so a fault in one
    # stops the run with nobody mailed.
    letters = []
    for enrollment in enrollments:
        user = enrollment.user
        letter = open_letter(
            rnd, ahead, payment_nudge_for(enrollment, bool(user.is_admin)),
            drafted=has_unsaved_draft(user.id, rnd.number))
        letters.append((user.id, user.email, letter.subject, *render_letter(letter)))

    sent = 0
    for user_id, address, subject, plain, html in letters:
        if not send_platform_email(address, subject, plain, html):
            logger.warning('CFP round letter to user %s was not accepted', user_id)
            continue
        sent += 1
        if sent == 1:
            for game in games:
                game.announced_at = now
            db.session.commit()
    if not sent:
        return 0

    send_push(user_ids, title=f'CFP picks are open: {rnd.name}',
              body=f'The first game locks {locks}.', url='/cfp/',
              tag=f'cfp-r{rnd.number}-open', topic=f'cfp-r{rnd.number}-open',
              ttl=ttl, urgency='normal')
    return sent


def _line(game: CfpGame) -> str:
    """'Miami Hurricanes at Utah Utes, Wed, Dec 30, 6:30 PM CT: Utah Utes
    -6.5, over/under 55.5'."""
    kickoff = format_ct(game.kickoff, '%a, %b %-d, %-I:%M %p CT')
    return (f'{game.away_team} at {game.home_team}, {kickoff}: '
            f'{side_label(game, Side.HOME)}, over/under {game.total_points:g}')


def open_letter(rnd: Round, ahead: list[CfpGame], nudge, *, drafted=False) -> Letter:
    """``drafted``: the member's sheet is filled in from a draft they have not
    saved, so the letter leads with what they still have to do."""
    locks = format_deadline_short(ahead[0].kickoff)
    source = ('The lines are the same ones on the Docket this week.'
              if rnd.number == DOCKET_ROUND else
              "The lines are the sportsbooks' from when the round posted. They never move.")
    lede = [f'Put {rnd.top_points} points on the pick you trust most and '
            f'{rnd.multiplier} on the one you trust least. {source}']
    fresh = 'Every round starts with a new sheet. '
    if drafted:
        lede.insert(0, 'Your draft is filled in on your sheet at the final lines, but it '
                       'does not count until you save it. Check the lines, then press '
                       'Save Sheet. If a game kicks off first, its picks score 0, even if '
                       'you drafted them.')
        fresh = ''
    return Letter(
        subject=f'Picks are open: CFP, {rnd.name}',
        headline=f'CFP Confidence, {rnd.name}: your sheet is open',
        game_slug='cfp',
        season=SEASON_YEAR,
        preheader=f'The first game locks {locks}.',
        lede=lede,
        facts=[('Deadline', locks)],
        extras=[items_block([_line(game) for game in ahead], title='On the board')],
        cta=('Open Your Sheet', f'{site_url()}/cfp/?round={rnd.number}'),
        supporting=[f'{fresh}Each game locks at its own kickoff, and a pick left open '
                    'then scores 0.'],
        notes=[tab_block(nudge, 'cfp')],
    )
