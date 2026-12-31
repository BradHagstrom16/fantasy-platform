"""The lock reminders: who still owes a pick, and the letter that says so.

Games lock one at a time, so the unit is the game day, not the round: every
Central-time day of the current round gets its own pair of reminders, 24 hours
and 2 hours before that day's first kickoff. Only a member with an open pick on
that day's games is written to. The sent flag is ``last_reminder_tier`` on the
day's first game; the send loop is the Club Desk's (``services/desk.py``).

Nothing here reads a clock: every function takes the desk's ``now``, naive UTC.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import groupby

from sqlalchemy import select, update
from sqlalchemy.orm import joinedload

from extensions import db
from games.cfp.models import CfpEnrollment, CfpGame
from games.cfp.services.draft import has_unsaved_draft
from games.cfp.services.rounds import SEASON_YEAR, Round, current_round, round_games
from games.cfp.services.sheet import has_sheet, sheet_rows
from models.user import User
from utils.email_layout import Letter, items_block, site_url
from utils.push import send_push
from utils.reminders import tier_already_sent
from utils.time import (
    format_ct,
    format_deadline_compact,
    format_deadline_short,
    format_time_left_compact,
    to_ct,
)

# Hours before the day's first kickoff, farthest first.
TIER_HOURS = {'24h': 24, '2h': 2}
REMINDER_ORDER = {tier: i for i, tier in enumerate(TIER_HOURS)}
# Half-width of a tier's window: wide enough that the hourly desk always lands
# in it. The sent flag is what prevents a second send.
TOLERANCE = timedelta(minutes=35)

SUBJECTS = {'24h': 'Locks tomorrow: CFP, {round}', '2h': 'Two hours left: CFP, {round}'}
COUNTDOWNS = {'24h': 'One day to go.', '2h': 'Two hours to go.'}


@dataclass(frozen=True)
class GameDay:
    """One Central-time day of a round, its games in kickoff order.
    ``locks_at`` is the first kickoff as it was read, naive UTC."""
    round: Round
    games: list[CfpGame]
    locks_at: datetime

    @property
    def opener(self) -> CfpGame:
        return self.games[0]


@dataclass(frozen=True)
class Owed:
    """One member and what they have left open: each game, in kickoff order,
    with its open markets. ``has_draft``: a draft they never saved as a sheet,
    which counts for nothing."""
    user: User
    open_games: list[tuple[CfpGame, list[str]]]
    has_sheet: bool
    has_draft: bool

    @property
    def items(self) -> list[str]:
        return [_item(game, markets) for game, markets in self.open_games]

    @property
    def open_picks(self) -> int:
        return sum(len(markets) for _game, markets in self.open_games)


def next_game_day(now) -> GameDay | None:
    """The day the desk answers for: of the current round's days with no
    kickoff behind them yet, the one with a tier due and unsent, else the
    nearest. A Saturday morning game's 24-hour mark comes before Friday
    night's kickoff, so the nearest day alone would skip it."""
    days = [day for day in _round_days() if day.locks_at > now]
    for day in days:
        tier = active_tier(day, now)
        if tier is not None and not tier_sent(day, tier):
            return day
    return days[0] if days else None


def last_game_day(now) -> GameDay | None:
    """The current round's last day once every day has begun, else None. The
    desk answers for it only to drain sheet receipts: games later that day
    can still be saved, and no reminder tier is ever due on a day begun."""
    days = _round_days()
    return days[-1] if days and days[-1].locks_at <= now else None


def _round_days() -> list[GameDay]:
    rnd = current_round()
    if rnd is None:
        return []
    by_date = groupby(round_games(rnd.number), key=lambda g: to_ct(g.kickoff).date())
    return [_game_day(rnd, games) for _date, games in by_date]


def _game_day(rnd: Round, games) -> GameDay:
    games = list(games)
    return GameDay(round=rnd, games=games, locks_at=games[0].kickoff)


def active_tier(day: GameDay, now) -> str | None:
    return next((tier for tier, hours in TIER_HOURS.items()
                 if abs(day.locks_at - timedelta(hours=hours) - now) <= TOLERANCE),
                None)


def tier_sent(day: GameDay, tier: str) -> bool:
    return tier_already_sent(day.opener.last_reminder_tier, tier, REMINDER_ORDER)


def mark_sent(day: GameDay, tier: str) -> None:
    """Latch the tier (never back to an earlier one). Only while the game still
    has the kickoff the letters carried: an admin can move it during the send,
    and the new time must keep its cleared flag."""
    if not tier_sent(day, tier):
        db.session.execute(
            update(CfpGame)
            .where(CfpGame.id == day.opener.id, CfpGame.kickoff == day.locks_at)
            .values(last_reminder_tier=tier))


def reminder_recipients(day: GameDay, now) -> list[Owed]:
    """Every member with an open pick on the day's games."""
    return _owed(day.round, day.games, now)


def round_owed(now) -> tuple[list[CfpGame], list[Owed]]:
    """The admin page's list: the current round's games still to kick off, and
    every member with an open pick on one. Whoever is open on the next game to
    lock comes first."""
    rnd = current_round()
    games = [game for game in round_games(rnd.number) if game.kickoff > now] if rnd else []
    if not games:
        return [], []
    return games, sorted(_owed(rnd, games, now), key=lambda owed: (
        owed.open_games[0][0].kickoff, owed.user.get_display_name().casefold()))


def _owed(rnd: Round, games: list[CfpGame], now) -> list[Owed]:
    enrollments = db.session.scalars(
        select(CfpEnrollment).filter_by(season_year=SEASON_YEAR)
        .options(joinedload(CfpEnrollment.user)).order_by(CfpEnrollment.user_id)).all()
    owed = []
    for enrollment in enrollments:
        unpicked = {}
        for row in sheet_rows(enrollment.user_id, rnd.number, now):
            if row.side is None:
                unpicked.setdefault(row.game.id, set()).add(row.market.value)
        open_games = [(game, sorted(unpicked[game.id]))
                      for game in games if game.id in unpicked]
        if open_games:
            owed.append(Owed(
                user=enrollment.user, open_games=open_games,
                has_sheet=has_sheet(enrollment.user_id, rnd.number),
                has_draft=has_unsaved_draft(enrollment.user_id, rnd.number)))
    return owed


def _item(game: CfpGame, markets) -> str:
    """'Miami Hurricanes at Utah Utes, 6:30 PM CT: spread and total'."""
    return (f'{game.away_team} at {game.home_team}, '
            f'{format_ct(game.kickoff, "%-I:%M %p CT")}: {" and ".join(markets)}')


def sheet_url(day: GameDay) -> str:
    return f'{site_url()}/cfp/?round={day.round.number}'


def owed_sentence(owed: Owed, day: GameDay) -> str:
    if owed.has_draft:
        return (f'Your {day.round.name} draft is filled in on your sheet, but it does '
                'not count until you save it. If a game kicks off first, its picks '
                'score 0, even if you drafted them.')
    if not owed.has_sheet:
        return f'You have not saved a {day.round.name} sheet yet.'
    return f'Your {day.round.name} sheet still has an open pick.'


def reminder_letter(owed: Owed, day: GameDay, tier: str) -> Letter:
    deadline = format_deadline_short(day.locks_at)
    return Letter(
        subject=SUBJECTS[tier].format(round=day.round.name),
        headline=f'CFP Confidence, {day.round.name}: your sheet is not finished',
        game_slug='cfp',
        season=SEASON_YEAR,
        preheader=f'The first game locks {deadline}.',
        lede=[f'{COUNTDOWNS[tier]} {owed_sentence(owed, day)}'],
        facts=[('Deadline', deadline)],
        extras=[items_block(owed.items, title='Still open on your sheet')],
        cta=('Open Your Sheet', sheet_url(day)),
        supporting=['Each game locks at its own kickoff. A pick left open then scores 0, '
                    "and its points can't move to another pick."],
    )


def nag_push_copy(day: GameDay, tier: str, now) -> tuple[str, str]:
    """``(title, body)``: the title is one line on a phone and carries the lock."""
    if tier == '2h':
        title = f'CFP picks lock in {format_time_left_compact(day.locks_at, now)}'
    else:
        title = f'CFP picks lock {format_deadline_compact(day.locks_at)}'
    return title, f'{day.round.name}: your sheet still has an open pick.'


def push_nag(day: GameDay, tier: str, now, user_ids) -> None:
    """The reminder as a push, its email's twin. Never raises."""
    title, body = nag_push_copy(day, tier, now)
    send_push(user_ids, title=title, body=body, url='/cfp/',
              tag=f'cfp-r{day.round.number}-nag', topic=f'cfp-r{day.round.number}',
              ttl=max(int((day.locks_at - now).total_seconds()), 0),
              urgency='normal', app_badge=1)
