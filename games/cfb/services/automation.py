"""
CFB Survivor Pool — Automation Service
========================================
Orchestrates weekly operations: setup, spread updates, score fetching,
and admin notifications.
"""

import logging
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from flask import current_app

from extensions import db
from games.cfb.constants import (
    API_BASE_URL,
    SHORT_TO_API,
    TEAM_NAME_MAP,
    next_pool_week,
    season_schedule,
)
from games.cfb.models import CfbEnrollment, CfbGame, CfbPick, CfbWeek
from games.cfb.services import weeks as week_reads
from games.cfb.services.cfp_field import cfp_field
from games.cfb.services.score_fetcher import ScoreFetcher
from games.cfb.services.season_state import decided_stand_down, season_decided
from games.cfb.utils import (
    deadline_has_passed,
    get_current_time,
    get_utc_time,
    make_aware,
)
from utils.email import send_platform_email
from utils.odds_api import OddsApiError, odds_api_get

logger = logging.getLogger(__name__)

CHICAGO_TZ = ZoneInfo('America/Chicago')

# A week still incomplete this long past its LAST KICKOFF (or its deadline,
# whichever is later) has fallen out of the scores API's daysFrom=3 window
# (or needs a manual ruling) — escalate it in the admin summary instead of
# re-reporting 'partial' forever (§5.1). Measured from the last kickoff, not
# the deadline alone, because a Labor-Day Monday or November MACtion week is
# legitimately partial on Tuesday and Wednesday mornings (2026-09-07).
STUCK_WEEK_ALERT_DAYS = 2


def _stuck_anchor(week, deadline):
    """The instant a week's staleness is measured from: its last kickoff,
    or its deadline when that is later (or when it has no timed games)."""
    latest = max((g.game_time for g in CfbGame.query.filter_by(week_id=week.id)
                  if g.game_time is not None), default=None)
    if latest is None:
        return deadline
    return max(deadline, make_aware(latest))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _send_admin_email(subject: str, body: str) -> bool:
    """Send a plain-text admin notification to a real admin inbox.

    Prefers ADMIN_EMAIL; falls back to EMAIL_ADDRESS for dev setups where
    that is a real account (in prod it's the Brevo SMTP login, not an inbox).
    """
    recipient = (current_app.config.get('ADMIN_EMAIL', '')
                 or current_app.config.get('EMAIL_ADDRESS', ''))
    if not recipient:
        logger.warning("Neither ADMIN_EMAIL nor EMAIL_ADDRESS configured; "
                       "skipping admin email.")
        return False
    return send_platform_email(
        recipient,
        f'[CFB Survivor] {subject}',
        body,
    )


def _calculate_week_dates(week_number):
    """Compute start_date and deadline for a given week number of the
    configured season.

    Returns (start_date, deadline) as timezone-aware Chicago datetimes.
    """
    schedule = season_schedule(week_reads.current_season())
    week_1_start = datetime.strptime(schedule['week_1_start'], '%Y-%m-%d')
    start_date = week_1_start + timedelta(weeks=week_number - 1)

    # Deadline: Saturday at configured hour
    deadline_hour = schedule['default_deadline_hour']
    deadline_minute = schedule['default_deadline_minute']

    # Find the Saturday of the week starting on Thursday
    days_until_saturday = (5 - start_date.weekday()) % 7
    saturday = start_date + timedelta(days=days_until_saturday)
    deadline = saturday.replace(hour=deadline_hour, minute=deadline_minute, second=0, microsecond=0)

    start_aware = start_date.replace(tzinfo=CHICAGO_TZ)
    deadline_aware = deadline.replace(tzinfo=CHICAGO_TZ)

    return start_aware, deadline_aware


def _lowest_orphan_week():
    """Lowest-numbered incomplete week with 0 games — a prior setup run's
    failed import that must be retried before advancing (audit §5.2)."""
    for week in week_reads.incomplete_weeks():
        if CfbGame.query.filter_by(week_id=week.id).count() == 0:
            return week
    return None


def _week_to_open():
    """The week the spreads pass works on (ADR-062): the lowest-numbered
    week that is not complete, has at least one game, and has not reached
    its deadline. It may already be active — Friday's run gap-fills the open
    week — or not yet: then the first line that lands opens it.

    Lowest-numbered, not "the week after the latest complete one": on a
    Monday-game week N is still pending on Tuesday while N+1 must open.
    Never a 0-game orphan (Monday's setup retries those) and never a week
    that has locked. If two weeks qualify (an admin created N+2 early), N+1
    wins until its deadline passes.
    """
    for week in week_reads.incomplete_weeks():
        if deadline_has_passed(week.deadline):
            continue
        if CfbGame.query.filter_by(week_id=week.id).count() == 0:
            continue
        return week
    return None


def _unresolvable_team_names():
    """The season's CfbTeam names that no Odds API name maps to
    (master-list drift).

    A team whose name is absent from SHORT_TO_API can never be matched to
    an API event, so its games are silently never imported or scored.
    """
    return sorted(
        t.name for t in week_reads.season_teams() if t.name not in SHORT_TO_API
    )


def _extract_home_spread(event):
    """Pick the home-team spread from an /odds event's bookmakers.

    Prefers DraftKings, else the first bookmaker that actually carries a
    spreads market with a usable home point (§5.5 — selection used to happen
    before market inspection, dropping spreads other bookmakers carried).
    A missing 'point' is skipped, never coerced to 0.0.
    Returns (point, bookmaker_key) or (None, None).
    """
    bookmakers = event.get('bookmakers', [])
    ordered = sorted(bookmakers, key=lambda bm: bm.get('key') != 'draftkings')
    for bm in ordered:
        for market in bm.get('markets', []):
            if market.get('key') != 'spreads':
                continue
            for outcome in market.get('outcomes', []):
                if outcome.get('name') == event.get('home_team'):
                    point = outcome.get('point')
                    if point is None:
                        continue
                    try:
                        return float(point), bm.get('key')
                    except (ValueError, TypeError):
                        continue
    return None, None


def _get_special_week_info(week_number):
    """Return special week info if applicable.

    Returns dict with 'is_playoff' and 'round_name', or None for regular weeks.
    """
    special = season_schedule(week_reads.current_season())['special_weeks'].get(week_number)
    if special:
        return {
            'is_playoff': special.get('is_playoff', False),
            'round_name': special.get('name'),
        }
    return None


def _import_games_for_week(week, start_date, end_date):
    """Fetch events from The Odds API and create CfbGame records.

    Returns the number of games imported.
    """
    api_key = current_app.config.get('ODDS_API_KEY', '')
    if not api_key:
        logger.warning("ODDS_API_KEY not configured; cannot import games.")
        return 0

    start_utc = start_date.astimezone(UTC)
    end_utc = end_date.astimezone(UTC)

    params = {
        'apiKey': api_key,
        'commenceTimeFrom': start_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'commenceTimeTo': end_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
    }

    try:
        url = f"{API_BASE_URL}/events"
        response = odds_api_get(url, params=params)
        if response.status_code != 200:
            logger.error("Events API returned status %d", response.status_code)
            return 0
        events = response.json()
    except OddsApiError as e:
        logger.error("Events API request failed (network): %s", e)
        return 0
    except ValueError as e:
        logger.error("Events API returned a malformed body: %s", e)
        return 0

    # Build team lookup: the week's own season's pool
    teams_by_name = {t.name: t for t in week_reads.season_teams(week.season_year)}
    # A playoff week holds the CFP and nothing else: a bowl game in the
    # window would otherwise put a pickable bowl team on the board.
    field = set(cfp_field(week.season_year)) if week.is_playoff_week else None

    imported = 0
    skipped_untracked = []
    skipped_off_field = []
    for event in events:
        api_home = event.get('home_team', '')
        api_away = event.get('away_team', '')
        event_id = event.get('id', '')
        commence_time = event.get('commence_time', '')

        # Map API names to short names
        home_short = TEAM_NAME_MAP.get(api_home, api_home)
        away_short = TEAM_NAME_MAP.get(api_away, api_away)

        # Look up team records
        home_team = teams_by_name.get(home_short)
        away_team = teams_by_name.get(away_short)

        # Skip if neither team is tracked
        if not home_team and not away_team:
            skipped_untracked.append(f'{away_short} @ {home_short}')
            continue

        if field is not None and not (home_short in field and away_short in field):
            skipped_off_field.append(f'{away_short} @ {home_short}')
            continue

        # Skip duplicates
        if event_id:
            existing = CfbGame.query.filter_by(
                week_id=week.id, api_event_id=event_id
            ).first()
            if existing:
                continue

        # Parse game time
        game_time = None
        if commence_time:
            try:
                game_time = datetime.fromisoformat(commence_time.replace('Z', '+00:00'))
                game_time = game_time.astimezone(CHICAGO_TZ).replace(tzinfo=None)
            except (ValueError, TypeError):
                pass

        game = CfbGame(
            week_id=week.id,
            home_team_id=home_team.id if home_team else None,
            away_team_id=away_team.id if away_team else None,
            home_team_name=home_short if not home_team else None,
            away_team_name=away_short if not away_team else None,
            api_event_id=event_id or None,
            game_time=game_time,
        )
        db.session.add(game)
        imported += 1

    if skipped_untracked:
        # Visibility for §5.4 silent drops: a tracked team falling through
        # TEAM_NAME_MAP shows up here as an "untracked" skip.
        logger.info("Skipped %d event(s) with no tracked team: %s",
                    len(skipped_untracked), '; '.join(skipped_untracked))

    if skipped_off_field:
        logger.info("Skipped %d event(s) outside the CFP field: %s",
                    len(skipped_off_field), '; '.join(skipped_off_field))

    if imported:
        db.session.commit()

    return imported


# ---------------------------------------------------------------------------
# Main automation functions
# ---------------------------------------------------------------------------

def _no_field_error(display_name, week_number):
    """Setup's refusal to create or import a playoff week before the CFP
    field is entered: the import would have nothing to keep it to."""
    details = (f'{display_name} was not created: the CFP field is not entered, '
               'so there is no way to tell CFP games from bowl games.')
    logger.error(details)
    _send_admin_email(
        f'Week setup waiting on the CFP field: {display_name}',
        f'{details}\n\nEnter the 12 teams in seed order on the droplet:\n\n'
        '  flask cfb cfp-field "Seed 1" "Seed 2" ... "Seed 12"\n\n'
        'then run setup again: sudo systemctl start cfb-setup.service',
    )
    return {
        'status': 'error',
        'details': details,
        'week_number': week_number,
        'game_count': 0,
    }


def run_setup():
    """Create (or retry) the next week and import its games. Never activates.

    A week opens — is_active flips, the picks-open letter goes out — on the
    spreads run that lands its first line (ADR-062, ``run_spread_update``),
    so members never see an active week they cannot pick in. The
    lowest-numbered incomplete week with 0 games — a prior run whose import
    failed — is retried before advancing to a new week number, so a
    transient API failure can't permanently orphan a week (audit §5.2).
    A decided season (one survivor left, ``season_state.season_decided``)
    creates nothing: the champion is never handed a week to lose.
    Returns a status dict.
    """
    stood_down = decided_stand_down()
    if stood_down:
        return stood_down
    week = _lowest_orphan_week()
    if week:
        if week.is_playoff_week and not cfp_field(week.season_year):
            return _no_field_error(week.round_name or f'Week {week.week_number}',
                                   week.week_number)
        next_week_num = week.week_number
        # Stored as naive pool-tz wall clock; make_aware also tolerates the
        # aware round-trip SQLite gives back for automation-created weeks.
        start_date = make_aware(week.start_date)
        logger.info("Retrying game import for orphaned Week %d", next_week_num)
    else:
        season_year = week_reads.current_season()
        last_week = week_reads.latest_week(season_year)
        # Steps over a no-pick week (Army-Navy, ADR-071).
        next_week_num = (next_pool_week(season_year, last_week.week_number)
                         if last_week else 1)

        schedule = season_schedule(season_year)
        max_weeks = schedule['regular_season_weeks']
        special_weeks = schedule['special_weeks']
        max_week = max(max_weeks, max(special_weeks.keys()) if special_weeks else max_weeks)

        if next_week_num > max_week:
            return {'status': 'skipped', 'details': f'Season complete (max week {max_week})'}

        special = _get_special_week_info(next_week_num)
        if special and special['is_playoff'] and not cfp_field(season_year):
            return _no_field_error(special['round_name'], next_week_num)

        start_date, deadline = _calculate_week_dates(next_week_num)
        week = CfbWeek(
            season_year=season_year,
            week_number=next_week_num,
            start_date=start_date,
            deadline=deadline,
            is_active=False,
            is_playoff_week=special['is_playoff'] if special else False,
            round_name=special['round_name'] if special else None,
        )
        db.session.add(week)
        db.session.commit()
        logger.info("Created Week %d", next_week_num)

    display_name = week.round_name or f'Week {next_week_num}'

    # Surface master-list drift before importing: a CfbTeam name absent
    # from SHORT_TO_API can never match an API event (§5.4).
    unresolvable = _unresolvable_team_names()
    if unresolvable:
        logger.error("CfbTeam name(s) resolve to no Odds API name: %s",
                     ', '.join(unresolvable))
        _send_admin_email(
            'Team name coverage problem',
            'These CfbTeam names match no Odds API team name, so their games '
            'can never be imported or scored:\n\n  '
            + '\n  '.join(unresolvable)
            + '\n\nFix the names on Manage Teams or update FBS_MASTER_TEAMS.',
        )

    # Import games across the full Thu→Wed week; minus 1s so the boundary
    # instant can't import into two weeks (event dedupe is week-scoped).
    end_date = start_date + timedelta(days=7) - timedelta(seconds=1)
    _import_games_for_week(week, start_date, end_date)

    game_count = CfbGame.query.filter_by(week_id=week.id).count()

    if game_count == 0:
        logger.error("Week %d created but has 0 games", next_week_num)
        _send_admin_email(
            f'Week setup failed — {display_name} has no games',
            f'{display_name} exists but no games were imported, so the '
            'spreads run has nothing to open. The next setup run retries '
            'this week automatically; to recover sooner, re-run '
            '`flask cfb sync --mode setup` or add games via Manage Games.',
        )
        return {
            'status': 'error',
            'details': f'{display_name} created but no games were imported.',
            'week_number': next_week_num,
            'game_count': 0,
            'unresolvable_teams': unresolvable,
        }

    return {
        'status': 'created',
        'details': (f'{display_name} created with {game_count} games; '
                    'opens with the next spreads run'),
        'week_number': next_week_num,
        'game_count': game_count,
        'unresolvable_teams': unresolvable,
    }


def _spread_update_error(week, details):
    """The error dict for a failed spreads run — and an admin alert, because
    the CLI exits 0 either way and a failed OPEN would otherwise stay
    invisible until Friday's run (ADR-062)."""
    logger.error("Spread update failed for Week %d: %s", week.week_number, details)
    if week.is_active:
        outlook = 'The week is already open; its remaining gaps'
    else:
        outlook = 'The week is NOT open yet (no lines, no picks); it'
    _send_admin_email(
        f'Spread update failed — Week {week.week_number}',
        f'{details}\n\n{outlook} will be retried on the next scores run '
        '(Sun–Thu 08:00 CT), the Tuesday Paper (club-paper, 06:15 CT) and '
        'the Friday spreads run (06:00 CT).',
    )
    return {
        'status': 'error',
        'details': details,
        'week_number': week.week_number,
        'opened': False,
    }


def _fetch_and_lock_lines(week, games):
    """Fetch odds for ``games`` and lock a line on every game that has none.

    Spreads lock at the first successful fetch (DQ-6); a game already locked
    is never touched. Returns ``(updated, credits_remaining)`` or, on an API
    failure, the error dict from ``_spread_update_error``.
    """
    api_key = current_app.config.get('ODDS_API_KEY', '')

    # Build date range from the week's games. No kickoff times means no odds
    # window to ask for — but a hand-entered line is still a line members
    # can pick in, so the caller's open step and letter must still run:
    # report "nothing fetched", never the early-exit dict.
    game_times = [g.game_time for g in games if g.game_time]
    if not game_times:
        logger.warning("Week %d has no kickoff times; skipping the odds fetch",
                       week.week_number)
        return 0, 'unknown'

    earliest = min(game_times)
    latest = max(game_times)

    # Ensure timezone-aware for API
    if earliest.tzinfo is None:
        earliest = earliest.replace(tzinfo=CHICAGO_TZ)
    if latest.tzinfo is None:
        latest = latest.replace(tzinfo=CHICAGO_TZ)

    start_utc = earliest.astimezone(UTC) - timedelta(hours=6)
    end_utc = latest.astimezone(UTC) + timedelta(hours=6)

    params = {
        'apiKey': api_key,
        'regions': 'us',
        'markets': 'spreads',
        'oddsFormat': 'american',
        'commenceTimeFrom': start_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'commenceTimeTo': end_utc.strftime('%Y-%m-%dT%H:%M:%SZ'),
    }

    try:
        url = f"{API_BASE_URL}/odds"
        response = odds_api_get(url, params=params)
        if response.status_code != 200:
            return _spread_update_error(
                week, f'API returned status {response.status_code}')
        api_events = response.json()
        credits_remaining = response.headers.get('x-requests-remaining', 'unknown')
    except OddsApiError as e:
        return _spread_update_error(week, f'API request failed (network): {e}')
    except ValueError as e:
        return _spread_update_error(week, f'Malformed API response: {e}')

    if not isinstance(api_events, list):
        return _spread_update_error(
            week, 'API response is not a list')

    # Build event lookup
    events_by_id = {e.get('id'): e for e in api_events}
    events_by_teams = {}
    for e in api_events:
        home_short = TEAM_NAME_MAP.get(e.get('home_team', ''), e.get('home_team', ''))
        away_short = TEAM_NAME_MAP.get(e.get('away_team', ''), e.get('away_team', ''))
        events_by_teams[(home_short, away_short)] = e

    updated = 0
    now = get_utc_time()

    for game in games:
        if game.spread_locked_at:
            continue

        # Match API event
        event = None
        if game.api_event_id:
            event = events_by_id.get(game.api_event_id)

        if not event:
            home_name = game.get_home_team_display()
            away_name = game.get_away_team_display()
            event = events_by_teams.get((home_name, away_name))

        if not event:
            continue

        new_spread, bm_key = _extract_home_spread(event)
        if new_spread is None:
            logger.warning(
                "No usable spreads market for %s @ %s",
                game.get_away_team_display(), game.get_home_team_display())
            continue
        if bm_key != 'draftkings':
            logger.info(
                "Using fallback bookmaker '%s' for %s @ %s", bm_key,
                game.get_away_team_display(), game.get_home_team_display())
        game.home_team_spread = new_spread
        game.spread_locked_at = now
        updated += 1

    db.session.commit()
    return updated, credits_remaining


def run_spread_update(announce=True):
    """Open the next week with its lines, or gap-fill the open week (ADR-062).

    Works on ``_week_to_open()`` — the lowest week that has games and has
    not locked — never on "the active week". Spreads lock at the first
    successful fetch (DQ-6); later runs fill gaps only, and a run over a
    fully locked week makes no odds call at all. The first line that lands
    on a week that is not yet active OPENS it: every other week is
    deactivated, this one becomes active, and the picks-open letter goes
    out in the same run, so members never see an active week they cannot
    pick in (Brad, 2026-09-08). Returns a status dict.

    ``announce=False`` opens without the letter and leaves
    ``picks_open_notified`` untouched: the Club Desk's Tuesday Paper
    (docs/designs/unified-email.md step 5) announces both games itself and
    latches after its own send. Every timer path keeps the default.

    A decided season opens nothing (no odds call, no activation, no
    letter); this one guard covers every caller: the spreads timer, the
    Paper and the scores pass's open retry.
    """
    stood_down = decided_stand_down()
    if stood_down:
        return stood_down
    week = _week_to_open()
    if not week:
        return {'status': 'skipped', 'details': 'No week to open or gap-fill'}

    games = CfbGame.query.filter_by(week_id=week.id).all()

    updated = 0
    credits_remaining = 'unknown'
    if any(g.spread_locked_at is None for g in games):
        fetched = _fetch_and_lock_lines(week, games)
        if isinstance(fetched, dict):
            return fetched
        updated, credits_remaining = fetched
    locked = sum(1 for g in games if g.spread_locked_at) - updated

    # Open the week: the first line that lands is the moment members can
    # pick, so it is the moment is_active moves here (ADR-062).
    opened = False
    if not week.is_active and any(g.home_team_spread is not None for g in games):
        week_reads.deactivate_all()
        week.is_active = True
        db.session.commit()
        opened = True
        logger.info("Opened Week %d: first line landed, is_active moved here",
                    week.week_number)

    # Announce that picks are open — once, in the run that opens the week.
    # Latched on the week so a later gap-fill run stays silent; the latch is
    # consumed only on a successful send, so a mail outage retries on the
    # next run rather than swallowing the announcement. The refresh reads
    # the latch as committed, in case a concurrent unit (a boot replay of
    # both timers) opened the week first.
    db.session.refresh(week)
    if announce and not week.picks_open_notified and any(
            g.home_team_spread is not None for g in games):
        from games.cfb.services.reminders import send_picks_open_email
        if send_picks_open_email(week.id) > 0:
            week.picks_open_notified = True
            db.session.commit()

    # Surface games still without a spread — both teams are unpickable
    # until one arrives, which was previously silent (§5.5/§1).
    games_without_spread = [
        f'{g.get_away_team_display()} @ {g.get_home_team_display()}'
        for g in games if g.home_team_spread is None
    ]
    if games_without_spread:
        listing = '\n  '.join(games_without_spread)
        logger.warning("Games without spreads after update: %s",
                       '; '.join(games_without_spread))
        _send_admin_email(
            f'Games without spreads — Week {week.week_number}',
            'These games still have no spread, so BOTH teams are unpickable '
            'until one arrives (the next spread run fills gaps, or enter one '
            'via Manage Games):\n\n  ' + listing,
        )

    details = (f'{updated} spreads updated, {locked} already locked, '
               f'{len(games_without_spread)} without spreads')
    if opened:
        details += f'; opened Week {week.week_number}'
    return {
        'status': 'updated',
        'details': details,
        'api_credits_remaining': credits_remaining,
        'updated': updated,
        'locked': locked,
        'games_without_spread': games_without_spread,
        'opened': opened,
        'week_number': week.week_number,
    }


def run_scores(prefetched=None, notify=True, retry_open=True):
    """Find incomplete weeks past deadline and auto-process scores; then run
    the opener for a week that has games but has not opened (ADR-062).

    The game-day pass (ADR-063) calls this with ``prefetched`` (an
    already-decoded `/scores` payload handed to every eligible week),
    ``notify=False`` (no "Score Sync Results" mail — this function mails on
    EVERY run that processes a week, which hourly would be spam) and
    ``retry_open=False`` (the open retry belongs to the daily unit: on a
    Monday-game week an hourly opener would spend /odds credits, mail
    "games without spreads" and open the next week Monday night instead of
    Tuesday 06:00). The defaults are the daily pass, unchanged.

    Returns a status dict with results for each week processed.
    """
    weeks = week_reads.incomplete_weeks()
    results = []
    stuck_weeks = []

    for week in weeks:
        deadline = make_aware(week.deadline)
        if not deadline_has_passed(deadline):
            continue

        # A week whose games never got a line was never openable — nobody
        # could pick — so grading it would only charge the whole pool the
        # DQ-2 no-pick penalty. Skip it and escalate instead (ADR-062).
        games = CfbGame.query.filter_by(week_id=week.id).all()
        if games and all(g.home_team_spread is None for g in games):
            # A decided season opens nothing, so a week created before it was
            # decided never gets a line: that is the stand-down working, not
            # STUCK. Read here: grading an earlier week in this run may have
            # just decided the season.
            if season_decided():
                logger.info("Week %d never opened: the season is decided",
                            week.week_number)
                continue
            results.append({
                'week_number': week.week_number,
                'status': 'never_opened',
                'details': 'passed its deadline without lines; not graded',
                'stuck': 'never_opened',
            })
            stuck_weeks.append(week.week_number)
            continue

        fetcher = ScoreFetcher()
        result = fetcher.auto_process_week(week.id, events=prefetched)
        entry = {
            'week_number': week.week_number,
            **result,
        }
        overdue = (get_current_time() - _stuck_anchor(week, deadline)
                   > timedelta(days=STUCK_WEEK_ALERT_DAYS))
        if result.get('status') not in ('completed', 'already_complete') and overdue:
            entry['stuck'] = True
            stuck_weeks.append(week.week_number)
        results.append(entry)

        # Send weekly recap email (once per week)
        week = db.session.get(CfbWeek, week.id)
        if week and week.is_complete and not week.recap_email_sent:
            try:
                from games.cfb.services.reminders import send_weekly_recap_email
                emails_sent = send_weekly_recap_email(week.id)
                if emails_sent > 0:
                    week.recap_email_sent = True
                    db.session.commit()
                    logger.info("Sent weekly recap to %s users for Week %s",
                                emails_sent, week.week_number)
            # Deliberately broad: recap mail is a side effect of score
            # processing — no mail failure of any kind may kill the sync.
            except Exception as e:
                logger.error("Failed to send recap for Week %s: %s",
                             week.week_number, e)

    # The open retry (ADR-062): a week with games that has not opened — or
    # opened but its letter never went out — gets the opener now, so a
    # failed Tuesday run (or an admin flipping the old week back by hand)
    # costs members one 08:00 CT run, not the wait for Friday. An open,
    # announced week costs nothing: the opener is not even called.
    opened = False
    open_line = None
    # Re-read: this run's grading may have just decided the season.
    candidate = (_week_to_open()
                 if retry_open and not season_decided() else None)
    if candidate and (not candidate.is_active
                      or not candidate.picks_open_notified):
        try:
            outcome = run_spread_update()
            opened = bool(outcome.get('opened'))
            if opened:
                open_line = f'Opened Week {candidate.week_number}'
            else:
                open_line = (f'Open attempt for Week {candidate.week_number}: '
                             f"{outcome.get('details')}")
        # Deliberately broad: the open is a side effect of the scores sync —
        # nothing it raises may kill the run that grades picks.
        except Exception as e:
            logger.exception("Open attempt for Week %s failed",
                             candidate.week_number)
            open_line = (f'Open attempt for Week {candidate.week_number} '
                         f'failed: {e}')

    if not results:
        summary = 'No incomplete weeks past deadline'
    else:
        lines = []
        for r in results:
            lines.append(f"Week {r['week_number']}: {r['status']} - {r['details']}")
            if r.get('stuck') == 'never_opened':
                lines.append(
                    "  STUCK: no game in this week ever got a line, so "
                    "nobody could pick and the week never opened. Enter "
                    "lines via Manage Games (the next scores run then grades "
                    "it) or mark results by hand."
                )
            elif r.get('stuck'):
                lines.append(
                    f"  STUCK: more than {STUCK_WEEK_ALERT_DAYS} days past "
                    "its last kickoff without completing — the scores API "
                    "window (daysFrom=3) may have passed. Mark results or "
                    "enter scores via the admin pages."
                )
        summary = '\n'.join(lines)
    if open_line:
        summary += f'\n{open_line}'

    # Send admin email with summary (the daily pass only, never hourly)
    if notify and (results or open_line):
        subject = 'Score Sync Results'
        if stuck_weeks:
            subject += f' — {len(stuck_weeks)} week(s) STUCK'
        try:
            _send_admin_email(
                subject,
                f'Score sync completed at {datetime.now(CHICAGO_TZ).strftime("%Y-%m-%d %I:%M %p CT")}\n\n{summary}',
            )
        # Deliberately broad: the summary email must never fail the sync
        # it reports on.
        except Exception as e:
            logger.warning("Failed to send admin email: %s", e)

    return {
        'status': 'processed' if results else 'skipped',
        'details': summary,
        'week_results': results,
        'opened': opened,
        'open_line': open_line,
    }


def run_status():
    """Print season summary info.

    Returns a status dict with season overview.
    """
    season_year = week_reads.current_season()
    weeks = week_reads.season_weeks(season_year)
    active_week = week_reads.active_week(season_year)

    total_enrollments = CfbEnrollment.query.filter_by(season_year=season_year).count()
    active_enrollments = CfbEnrollment.query.filter_by(
        is_eliminated=False, season_year=season_year
    ).count()

    total_games = CfbGame.query.join(CfbWeek).filter(
        CfbWeek.season_year == season_year).count()
    total_picks = CfbPick.query.join(CfbWeek).filter(
        CfbWeek.season_year == season_year).count()
    complete_weeks = sum(1 for w in weeks if w.is_complete)

    lines = [
        f"Season Overview ({season_year})",
        f"  Weeks created: {len(weeks)}",
        f"  Weeks complete: {complete_weeks}",
        f"  Active week: {active_week.week_number if active_week else 'None'}",
        f"  Total games: {total_games}",
        f"  Total picks: {total_picks}",
        f"  Total enrollments: {total_enrollments} ({active_enrollments} active)",
    ]

    return {
        'status': 'ok',
        'details': '\n'.join(lines),
        'active_week': active_week.week_number if active_week else None,
        'total_weeks': len(weeks),
        'complete_weeks': complete_weeks,
        'total_enrollments': total_enrollments,
        'active_enrollments': active_enrollments,
        'total_games': total_games,
    }
