"""The record letter: how each member's round went, once every game is settled.

Sent by the morning run (``services/autopilot.py``), one letter per member, the
morning after a round's last game is final or ruled No Contest. After the title
game it is the pool's final letter, with the podium.

Every number comes from the standings' own rules (``result_for``,
``points_for``) over the member's sheet, counted through the letter's round
only, so a letter sent late never counts a later round. The latch is
``CfpGame.record_sent_at`` on all of the round's games, set with the first
accepted letter, like the announcement's: a mail outage retries the next
morning, and a run cut off partway never mails anyone twice. A ruling changed
after the send issues no correction; the standings page is the truth.
"""
import logging
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from extensions import db
from games.cfp.models import CfpEnrollment
from games.cfp.services.payment import payment_nudge_for, pot
from games.cfp.services.rounds import (
    POOL_POINTS,
    ROUNDS,
    SEASON_YEAR,
    Round,
    current_round,
    round_games,
)
from games.cfp.services.sheet import SheetRow, sheet_rows, side_label
from games.cfp.services.standings import RESULT_WORDS, points_for, result_for
from games.docket.services.record import ordinal, points_text
from utils.email import send_platform_email
from utils.email_layout import (
    Letter,
    items_block,
    render_letter,
    result_block,
    site_url,
    tab_block,
)

logger = logging.getLogger(__name__)

STANDINGS_PATH = '/cfp/standings'
FINAL_ROUND = max(ROUNDS)


# ---------------------------------------------------------------------------
# One pick as a letter prints it (the receipt shares this)
# ---------------------------------------------------------------------------

def pts(value: float) -> str:
    """12.0 -> '12', 4.5 -> '4.5' (the room's ``pts`` filter)."""
    return f'{value:g}'


def record_text(by_result: dict) -> str:
    """'5-2' / '5-2-1': won, lost, then pushes and No Contests (both pay half).
    The letters and the lounge panel both print it from here."""
    wins = by_result.get('win', 0)
    losses = by_result.get('loss', 0)
    halves = by_result.get('push', 0) + by_result.get('no_contest', 0)
    return f'{wins}-{losses}' + (f'-{halves}' if halves else '')


def row_result(row: SheetRow, now) -> str | None:
    return result_for(row.game, row.market.value,
                      row.side.value if row.side else None, now)


def pick_line(row: SheetRow, round_number: int, now) -> str:
    """'8. Texas Longhorns -13 (Boise State Broncos at Texas Longhorns)', and
    once the game is under way '· Locked', or its verdict: '· Final 17-24 ·
    Won, 8 points'. A pick never taken reads 'No pick on the total'."""
    game = row.game
    side = (side_label(game, row.side) if row.side
            else f'No pick on the {row.market.value}')
    line = f'{row.rank}. {side} ({game.away_team} at {game.home_team})'
    result = row_result(row, now)
    if result is None:
        return f'{line} · Locked' if row.locked else line
    if game.is_final:
        line += f' · Final {game.away_score}-{game.home_score}'
    earned = points_for(result, row.rank, round_number)
    return f'{line} · {RESULT_WORDS[result]}, {points_text(earned)}'


def names(enrollments, viewer_id=None) -> str:
    """'Alice', 'Alice and Bob', 'You, Alice and Bob': the viewer first, as You."""
    ordered = sorted(enrollments, key=lambda e: (e.user_id != viewer_id,
                                                 e.get_display_name().casefold()))
    words = ['You' if e.user_id == viewer_id else e.get_display_name() for e in ordered]
    return words[0] if len(words) == 1 else f'{", ".join(words[:-1])} and {words[-1]}'


# ---------------------------------------------------------------------------
# The round as it stands (pure reads)
# ---------------------------------------------------------------------------

@dataclass
class Line:
    """One member through the letter's round."""
    enrollment: CfpEnrollment
    rows: list[SheetRow]                     # the round's sheet, highest first
    results: list[str]                       # one per row, same order
    round_points: float = 0.0
    round_correct: int = 0
    pool_points: float = 0.0
    pool_correct: int = 0
    round_rank: int = 0
    pool_rank: int = 0
    by_result: dict = field(default_factory=dict)

    @property
    def record(self) -> str:
        return record_text(self.by_result)

    @property
    def missed(self) -> int:
        return self.by_result.get('missed', 0)


def _rank(lines, key):
    """Competition rank (1, 1, 3) on ``key``."""
    for line in lines:
        setattr(line, f'{key}_rank', 1 + sum(
            1 for other in lines
            if (getattr(other, f'{key}_points'), getattr(other, f'{key}_correct'))
            > (getattr(line, f'{key}_points'), getattr(line, f'{key}_correct'))))


def round_lines(rnd: Round, now) -> list[Line]:
    """Every member's line through ``rnd``, in round order (best first)."""
    enrollments = db.session.scalars(
        select(CfpEnrollment).filter_by(season_year=SEASON_YEAR)
        .options(joinedload(CfpEnrollment.user)).order_by(CfpEnrollment.user_id)).all()
    lines = []
    for enrollment in enrollments:
        pool_points, pool_correct = 0.0, 0
        for number in range(1, rnd.number + 1):
            rows = sheet_rows(enrollment.user_id, number, now)
            results = [row_result(row, now) for row in rows]
            points = sum(points_for(result, row.rank, number)
                         for row, result in zip(rows, results, strict=True) if result)
            pool_points += points
            pool_correct += results.count('win')
        line = Line(enrollment=enrollment, rows=rows, results=results,
                    round_points=points, round_correct=results.count('win'),
                    pool_points=pool_points, pool_correct=pool_correct)
        for result in results:
            line.by_result[result] = line.by_result.get(result, 0) + 1
        lines.append(line)
    _rank(lines, 'round')
    _rank(lines, 'pool')
    return sorted(lines, key=lambda line: (line.round_rank,
                                           line.enrollment.get_display_name().casefold()))


def _best_call(rnd: Round, lines) -> tuple[str, list] | None:
    """The highest number that won this round, and the members who won it."""
    best, who = 0, []
    for line in lines:
        for row, result in zip(line.rows, line.results, strict=True):
            if result != 'win' or row.rank < best:
                continue
            if row.rank > best:
                best, who = row.rank, []
            who.append((line.enrollment, side_label(row.game, row.side)))
    return (best, who) if best else None


def around_the_pool(rnd: Round, lines, viewer_id) -> list[tuple]:
    """The round around the pool as fact rows."""
    top = [line for line in lines if line.round_rank == 1]
    rows = [('Best sheet', f'{names([t.enrollment for t in top], viewer_id)}, '
                           f'{points_text(top[0].round_points)}')]
    if rnd.number > 1:      # after one round, the pool is the round
        leaders = [line for line in lines if line.pool_rank == 1]
        rows.append(('Pool leader', f'{names([t.enrollment for t in leaders], viewer_id)}, '
                                    f'{points_text(leaders[0].pool_points)}'))
    call = _best_call(rnd, lines)
    if call is not None:
        number, who = call
        worth = points_text(number * rnd.multiplier)
        if len(who) == 1:
            enrollment, side = who[0]
            rows.append(('Best call', f'{names([enrollment], viewer_id)}: '
                                      f'{number} on {side}, {worth}'))
        else:
            rows.append(('Best call', f'{len(who)} sheets won their {number}, '
                                      f'{worth} each'))
    return rows


def podium(lines, gross_podium, viewer_id) -> list[tuple]:
    """1st to 3rd by competition rank, with the pot's share where nobody ties.
    A tie on the podium is the Commish's to split: no rule for it has been
    ruled, so the letter names no dollars for a tied place."""
    rows = []
    for place in (1, 2, 3):
        tied = [line for line in lines if line.pool_rank == place]
        if not tied:
            continue
        who = f'{names([t.enrollment for t in tied], viewer_id)}, {points_text(tied[0].pool_points)}'
        if len(tied) == 1:
            who += f' · ${gross_podium[place - 1]["dollars"]}'
        else:
            who += '; tied, the Commish settles the split'
        rows.append((ordinal(place), who))
    return rows


# ---------------------------------------------------------------------------
# The letters
# ---------------------------------------------------------------------------

def _sheet_block(line: Line, rnd: Round, now):
    return items_block([pick_line(row, rnd.number, now) for row in line.rows],
                       title='Your sheet')


def _missed_sentence(line: Line) -> list[str]:
    if not line.missed:
        return []
    picks = 'pick was' if line.missed == 1 else 'picks were'
    return [f'{line.missed} {picks} left open and scored 0.']


def record_letter(rnd: Round, line: Line, lines, now, nudge) -> Letter:
    """Rounds 1 to 3: the member's round, the pool, and what is still to play."""
    roster = len(lines)
    still = POOL_POINTS - sum(ROUNDS[n].total_points for n in range(1, rnd.number + 1))
    after = ROUNDS[rnd.number + 1]
    verb = 'pay' if after.name.endswith('s') else 'pays'
    article = 'an' if after.picks in (8, 11, 18) else 'a'
    return Letter(
        subject=f'Your record: CFP, {rnd.name}',
        headline=f'CFP Confidence, {rnd.name}: {line.record}, '
                 f'{points_text(line.round_points)}',
        game_slug='cfp',
        season=SEASON_YEAR,
        preheader=f'{rnd.name}: {points_text(line.round_points)}, '
                  f'{ordinal(line.round_rank)} of {roster}.',
        greeting=line.enrollment.get_display_name(),
        lede=[f'Every {rnd.name} game is final.', *_missed_sentence(line)],
        facts=[
            (rnd.name, f'{line.record} · {points_text(line.round_points)} · '
                       f'{ordinal(line.round_rank)} of {roster}'),
            # After one round the pool is the round: say it once.
            *([('Pool', f'{ordinal(line.pool_rank)} · {points_text(line.pool_points)}')]
              if rnd.number > 1 else []),
            ('Still in play', points_text(still)),
        ],
        extras=[_sheet_block(line, rnd, now),
                result_block('Around the pool', around_the_pool(
                    rnd, lines, line.enrollment.user_id))],
        cta=('See the standings', f'{site_url()}{STANDINGS_PATH}'),
        supporting=[f'The {after.name} {verb} x{after.multiplier}, so {article} '
                    f'{after.picks} is worth {after.picks * after.multiplier}.'],
        notes=[tab_block(nudge, 'cfp')],
    )


def final_letter(rnd: Round, line: Line, lines, now, nudge) -> Letter:
    """The title game: the final place, the pool's points, and the podium."""
    roster = len(lines)
    return Letter(
        subject='Final standings: CFP Confidence',
        headline=f'CFP Confidence, final: {ordinal(line.pool_rank)} of {roster}',
        game_slug='cfp',
        season=SEASON_YEAR,
        preheader=f'{ordinal(line.pool_rank)} of {roster}, '
                  f'{points_text(line.pool_points)}.',
        greeting=line.enrollment.get_display_name(),
        lede=[f'The {rnd.name} is final, and so is the pool.', *_missed_sentence(line)],
        facts=[
            ('Final place', f'{ordinal(line.pool_rank)} of {roster}'),
            ('Points', f'{pts(line.pool_points)} of {POOL_POINTS}'),
            (rnd.name, f'{line.record} · {points_text(line.round_points)}'),
        ],
        extras=[_sheet_block(line, rnd, now),
                result_block('The podium', podium(
                    lines, pot(roster)['podium'], line.enrollment.user_id))],
        cta=('See the standings', f'{site_url()}{STANDINGS_PATH}'),
        supporting=['The champion goes on The Record when the pool closes.'],
        notes=[tab_block(nudge, 'cfp')],
    )


def letter_for(rnd: Round, line: Line, lines, now, nudge) -> Letter:
    build = final_letter if rnd.number == FINAL_ROUND else record_letter
    return build(rnd, line, lines, now, nudge)


# ---------------------------------------------------------------------------
# The send (the morning run)
# ---------------------------------------------------------------------------

def owed_rounds(now) -> list[Round]:
    """Posted rounds whose record has not gone out and whose every game, and
    every earlier round's, has kicked off and is settled, in order. A game
    still waiting for a ruling holds its round and every later one: the pool
    line and the podium count the earlier rounds too, and a letter, once
    latched, is never corrected."""
    latest = current_round()
    if latest is None:
        return []
    owed = []
    for number in range(1, latest.number + 1):
        games = round_games(number)
        if not all(game.is_settled and game.kickoff <= now for game in games):
            break
        if not games:
            continue
        if not any(game.record_sent_at for game in games):
            owed.append(ROUNDS[number])
    return owed


def send_round_record(rnd: Round, now: datetime) -> int | None:
    """Mail every member their record for ``rnd``. Returns how many letters were
    accepted, or None with no members to write to."""
    lines = round_lines(rnd, now)
    if not lines:
        return None
    # Every letter is composed before the first goes out, so a fault in one
    # stops the run with nobody mailed.
    letters = []
    for line in lines:
        user = line.enrollment.user
        letter = letter_for(rnd, line, lines, now,
                            payment_nudge_for(line.enrollment, bool(user.is_admin)))
        letters.append((user.id, user.email, letter.subject, *render_letter(letter)))

    games = round_games(rnd.number)
    sent = 0
    for user_id, address, subject, plain, html in letters:
        if not send_platform_email(address, subject, plain, html):
            logger.warning('CFP record letter to user %s was not accepted', user_id)
            continue
        sent += 1
        if sent == 1:
            for game in games:
                game.record_sent_at = now
            db.session.commit()
    return sent
