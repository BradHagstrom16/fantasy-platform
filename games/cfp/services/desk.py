"""The pool's half of the Club Desk (ADR-065, `games/club_desk.py`).

Reminders only: the desk's "week" is the next game day
(``reminders.next_game_day``), so each day of a round anchors its own letters.
The pool never rides another game's letter. Nothing here reads a clock.
"""
from datetime import UTC

from games.cfp.services.reminders import (
    REMINDER_ORDER,
    active_tier,
    next_game_day,
    owed_sentence,
    push_nag,
    reminder_letter,
    reminder_recipients,
    sheet_url,
)
from games.club_desk import ReminderConsumer
from games.docket.utils import to_naive_utc
from utils.email_layout import Section
from utils.reminders import tier_already_sent

SLUG = 'cfp'


def _tier_sent(day, tier):
    return tier_already_sent(day.opener.last_reminder_tier, tier, REMINDER_ORDER)


def _deadline(day):
    return day.opener.kickoff.replace(tzinfo=UTC)


def _anchor_tier(day, now):
    tier = active_tier(day, to_naive_utc(now))
    return None if tier is None or _tier_sent(day, tier) else tier


def _mark_sent(day, tier):
    """Monotonic: a later tier never regresses to an earlier one."""
    if not _tier_sent(day, tier):
        day.opener.last_reminder_tier = tier


def _section(owed, day, now):
    return Section(
        slug=SLUG, title=f'CFP Confidence · {day.round.name}',
        lines=[owed_sentence(owed, day)], deadline=_deadline(day),
        deadline_label='The first game locks', button='Open Your Sheet',
        url=sheet_url(day))


REMINDER = ReminderConsumer(
    slug=SLUG,
    week=lambda now: next_game_day(to_naive_utc(now)),
    deadline=_deadline,
    anchor_tier=_anchor_tier,
    covers=lambda slot, day, now: None,
    recipients=lambda day, tier, now: reminder_recipients(day, to_naive_utc(now)),
    user=lambda owed: owed.user,
    section=_section,
    context=lambda day, now: {'day': day},
    letter=lambda owed, context, tier: reminder_letter(owed, context['day'], tier),
    tier_sent=_tier_sent,
    mark_sent=_mark_sent,
    push=lambda day, tier, now, user_ids: push_nag(day, tier, to_naive_utc(now), user_ids),
)
