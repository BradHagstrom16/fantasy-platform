"""The pool's half of the Club Desk (ADR-065, `games/club_desk.py`).

Reminders and sheet receipts. The desk's "week" is a game day
(``reminders.next_game_day``), so each day of a round anchors its own letters.
Once every day of the round has begun it is the round's last day
(``reminders.last_game_day``), which never has a tier due: the desk answers
for it only to drain the receipts of saves made after that day's first
kickoff. The pool never rides another game's letter. Nothing here reads a
clock.
"""
from datetime import UTC

from games.cfp.services.receipts import compose_receipts, mark_receipt_sent
from games.cfp.services.reminders import (
    active_tier,
    last_game_day,
    mark_sent,
    next_game_day,
    owed_sentence,
    push_nag,
    reminder_letter,
    reminder_recipients,
    sheet_url,
    tier_sent,
)
from games.club_desk import ReminderConsumer
from games.docket.utils import to_naive_utc
from utils.email_layout import Section

SLUG = 'cfp'


def _deadline(day):
    return day.locks_at.replace(tzinfo=UTC)


def _anchor_tier(day, now):
    tier = active_tier(day, to_naive_utc(now))
    return None if tier is None or tier_sent(day, tier) else tier


def _section(owed, day, now):
    return Section(
        slug=SLUG, title=f'CFP Confidence · {day.round.name}',
        lines=[owed_sentence(owed, day)], deadline=_deadline(day),
        deadline_label='The first game locks', button='Open Your Sheet',
        url=sheet_url(day))


def _week(now):
    now = to_naive_utc(now)
    return next_game_day(now) or last_game_day(now)


REMINDER = ReminderConsumer(
    slug=SLUG,
    week=_week,
    deadline=_deadline,
    anchor_tier=_anchor_tier,
    covers=lambda slot, day, now: None,
    recipients=lambda day, tier, now: reminder_recipients(day, to_naive_utc(now)),
    user=lambda owed: owed.user,
    section=_section,
    context=lambda day, now: {'day': day},
    letter=lambda owed, context, tier: reminder_letter(owed, context['day'], tier),
    tier_sent=tier_sent,
    mark_sent=mark_sent,
    push=lambda day, tier, now, user_ids: push_nag(day, tier, to_naive_utc(now), user_ids),
    receipts=lambda day, now: compose_receipts(day.round, to_naive_utc(now)),
    receipt_sent=lambda row, now: mark_receipt_sent(row, to_naive_utc(now)),
)
