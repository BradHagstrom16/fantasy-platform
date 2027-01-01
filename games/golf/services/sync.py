"""
The Pay Sheet — API Sync Module
=================================
Sync tournament data from SlashGolf API.

Data Flow:
1. sync_tournament_field() - Tue/Wed: Get players + tee times (4 syncs: Tue AM/PM, Wed AM/PM)
2. sync_live_leaderboard() - Thu-Sun 8 PM: Update positions + projected earnings
3. sync_tournament_results() - Monday after tournament: Get actual earnings from API
4. process_tournament_picks() - After results synced: Calculate points

API Endpoints Used:
- /leaderboard - Field, tee times, player status, rounds completed
- /earnings - Prize money per player (after tournament complete)
- /schedule - Season schedule (one-time import)
- /tournament - Tournament details + full field

Email Notifications:
- "Picks Are Open" - Sent when field syncs with >=50 players
- Admin Alert - Sent the evening before play if field still has <50 players
"""

import logging
import os
import random
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from logging.handlers import RotatingFileHandler
from typing import Any
from zoneinfo import ZoneInfo

import requests
from flask import current_app, has_app_context
from sqlalchemy import select

from extensions import db
from games.golf.constants import (
    DEFAULT_PURSE,
    EXCLUDED_TOURNAMENTS,
    MIN_FIELD_SIZE,
    SEASON_CUTOFFS,
    SEASON_SCHEDULES,
)
from games.golf.models import (
    GolfEnrollment,
    GolfPick,
    GolfPlayer,
    GolfSeasonPlayerUsage,
    GolfTournament,
    GolfTournamentField,
    GolfTournamentResult,
)
from games.golf.services.api_usage import api_log_dir
from games.golf.utils import (
    GOLF_LEAGUE_TZ,
    calculate_projected_earnings,
    get_current_time,
    league_wall_clock,
    normalize_position,
    parse_score_to_par,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Dedicated API call logger for auditing RapidAPI usage. The file handler is
# attached LAZILY on the first API call (see _ensure_api_call_logging) rather
# than at import time: creating the log directory at import can break app
# startup on a read-only deploy or a path without write permission (audit §3).
API_CALL_LOGGER = logging.getLogger("api_calls")
API_CALL_LOGGER.setLevel(logging.INFO)
_api_call_logging_configured = False


def _ensure_api_call_logging() -> None:
    """Attach the rotating file handler once, on first use, tolerating failure.

    The log directory is configurable via ``GOLF_API_LOG_DIR`` (else the
    package-local ``logs/``). If it can't be created/opened — e.g. a read-only
    deploy — file logging is silently disabled rather than crashing the sync.
    """
    global _api_call_logging_configured
    if _api_call_logging_configured:
        return
    _api_call_logging_configured = True  # set first: a failure must not retry every call
    if API_CALL_LOGGER.handlers:
        return
    log_dir = api_log_dir()
    try:
        os.makedirs(log_dir, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(log_dir, "api_calls.log"),
            maxBytes=500_000,  # ~500KB per file
            backupCount=3,
        )
        # Stamped in UTC whatever the box's clock: the admin meter
        # (services/api_usage.py) reads asctime as UTC.
        formatter = logging.Formatter("%(asctime)s\t%(message)s")
        formatter.converter = time.gmtime
        handler.setFormatter(formatter)
        API_CALL_LOGGER.addHandler(handler)
    except OSError as exc:
        logger.warning("API call file logging disabled (could not open %s: %s)", log_dir, exc)


class SlashGolfAPI:
    """Client for SlashGolf API."""

    # RapidAPI configuration
    BASE_URL = "https://live-golf-data.p.rapidapi.com"

    def __init__(self, api_key: str, api_host: str = "live-golf-data.p.rapidapi.com", sync_mode: str = "standard"):
        """
        Initialize API client.

        Args:
            api_key: Your RapidAPI key
            api_host: RapidAPI host (default for SlashGolf)
            sync_mode: 'standard' or 'free' tier mode
        """
        self.api_key = api_key
        self.headers = {
            "X-RapidAPI-Key": api_key,
            "X-RapidAPI-Host": api_host,
            "Accept": "application/json",
        }
        self.org_id = "1"  # PGA Tour
        self.sync_mode = (sync_mode or "standard").lower()
        self._call_counter = 0

    def _log_api_call(self, endpoint: str, params: dict, status: int, duration: float, attempt: int) -> None:
        """Record API call details for auditing."""
        _ensure_api_call_logging()
        self._call_counter += 1
        API_CALL_LOGGER.info(
            "count=%s\tmode=%s\tendpoint=%s\tstatus=%s\tattempt=%s\tduration=%.2fs\tparams=%s",
            self._call_counter,
            self.sync_mode,
            endpoint,
            status,
            attempt,
            duration,
            params,
        )

    def _make_request(self, endpoint: str, params: dict | None = None, retries: int = 5) -> dict | None:
        """Make API request with exponential backoff, jitter, and structured logging."""
        url = f"{self.BASE_URL}/{endpoint}"

        if params is None:
            params = {}
        params["orgId"] = self.org_id

        backoff = 1.5
        for attempt in range(1, retries + 1):
            start_time = time.time()
            try:
                response = requests.get(url, headers=self.headers, params=params, timeout=15)

                duration = time.time() - start_time
                self._log_api_call(endpoint, params, response.status_code, duration, attempt)

                if response.status_code == 200:
                    return response.json()

                is_retryable = response.status_code in (429, 500, 502, 503, 504)
                logger.warning(
                    "API error %s on %s params=%s (attempt %s/%s, retryable=%s)",
                    response.status_code,
                    endpoint,
                    params,
                    attempt,
                    retries,
                    is_retryable,
                )

                if not is_retryable:
                    break

            except requests.RequestException:
                logger.exception(
                    "Request failed for %s params=%s (attempt %s/%s)",
                    endpoint,
                    params,
                    attempt,
                    retries,
                )
                duration = time.time() - start_time
                self._log_api_call(endpoint, params, 0, duration, attempt)

            if attempt < retries:
                sleep_for = min(60, backoff * (2 ** (attempt - 1)))
                sleep_for = sleep_for * (1 + random.uniform(-0.25, 0.25))
                time.sleep(max(0.5, sleep_for))

        logger.error("Exhausted retries for endpoint %s params=%s", endpoint, params)
        return None

    def get_schedule(self, year: str) -> dict | None:
        """Get full season schedule."""
        return self._make_request("schedule", {"year": year})

    def get_leaderboard(self, tourn_id: str, year: str) -> dict | None:
        """Get leaderboard with tee times, status, rounds."""
        return self._make_request("leaderboard", {"tournId": tourn_id, "year": year})

    def get_earnings(self, tourn_id: str, year: str) -> dict | None:
        """Get earnings/prize money for completed tournament."""
        return self._make_request("earnings", {"tournId": tourn_id, "year": year})


class TournamentSync:
    """Sync tournament data from API to database."""

    def __init__(self, api: SlashGolfAPI, sync_mode: str = "standard", fallback_deadline_hour: int = 7):
        self.api = api
        self.sync_mode = (sync_mode or "standard").lower()
        self.fallback_deadline_hour = fallback_deadline_hour

    @property
    def is_free_mode(self) -> bool:
        return self.sync_mode == "free"

    @staticmethod
    def _get_event_timezone(leaderboard_data: dict) -> ZoneInfo:
        tz_name = leaderboard_data.get("timeZone") or leaderboard_data.get("timezone") or leaderboard_data.get("tz")
        if tz_name:
            try:
                return ZoneInfo(tz_name)
            except Exception:
                logger.warning("Unknown timezone '%s', falling back to league TZ", tz_name)
        return GOLF_LEAGUE_TZ

    @staticmethod
    def _iso_to_utc(iso_str: str) -> datetime:
        """Parse an ISO 8601 string to a UTC-aware datetime (naive treated as UTC)."""
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt

    @staticmethod
    def _parse_tee_time_timestamp(tee_time_ts) -> datetime | None:
        """
        Parse teeTimeTimestamp from API (preferred method - timezone-safe).

        Handles the formats the endpoint has used across its Mongo→ISO migration:
        1. Canonical EJSON: {"$date": {"$numberLong": "1768497660000"}}
        2. Relaxed EJSON:   {"$date": "2026-04-09T13:19:00Z"}  (ISO string in $date)
        3. ISO 8601 string: "2026-04-09T13:19:00"  (naive treated as UTC)
        4. Raw integer:     milliseconds since epoch

        Also used for schedule `date.start`, which arrives in the same shapes.
        """
        if not tee_time_ts:
            return None

        try:
            # Handle MongoDB-style timestamp format
            if isinstance(tee_time_ts, dict):
                if '$date' in tee_time_ts:
                    date_val = tee_time_ts['$date']
                    if isinstance(date_val, dict) and '$numberLong' in date_val:
                        ts_ms = int(date_val['$numberLong'])
                    elif isinstance(date_val, str):
                        # Relaxed EJSON: $date carries an ISO string, not epoch-ms.
                        return TournamentSync._iso_to_utc(date_val)
                    else:
                        ts_ms = int(date_val)
                elif '$numberLong' in tee_time_ts:
                    ts_ms = int(tee_time_ts['$numberLong'])
                else:
                    return None
                ts_sec = ts_ms / 1000
                return datetime.fromtimestamp(ts_sec, tz=UTC)

            # Handle ISO 8601 string (current API format)
            if isinstance(tee_time_ts, str) and "T" in tee_time_ts:
                return TournamentSync._iso_to_utc(tee_time_ts)

            # Handle raw millisecond integer
            ts_ms = int(tee_time_ts)
            ts_sec = ts_ms / 1000
            return datetime.fromtimestamp(ts_sec, tz=UTC)
        except Exception as e:
            logger.warning("Unable to parse tee time timestamp '%s': %s", tee_time_ts, e)
            return None

    @staticmethod
    def _iter_player_rows(leaderboard_rows: list[dict[str, Any]] | None) -> Iterator[dict[str, Any]]:
        """
        Yield one per-player dict for each pickable player.

        Normal PGA events: each row already has `playerId` — passed through
        unchanged. Team events (Zurich Classic): each row represents a team with
        a nested `players` list. We merge the team-level fields (position /
        status / rounds / total / teeTime* / earnings) into each nested player's
        identity so every downstream loop can treat every yielded row as a
        single-player row. Each teammate inherits the team's earnings — full
        team payout per ADR-033.
        """
        for row in leaderboard_rows or []:
            if row.get("playerId"):
                yield row
                continue

            members = row.get("players") or []
            if not members:
                continue

            for member in members:
                pid = member.get("playerId")
                if not pid:
                    continue
                merged = {k: v for k, v in row.items() if k != "players"}
                merged["playerId"] = pid
                merged["firstName"] = member.get("firstName", "")
                merged["lastName"] = member.get("lastName", "")
                merged["isAmateur"] = member.get("isAmateur", False)
                yield merged

    @staticmethod
    def _parse_tee_time(tee_time_str: str | None, tournament_date: datetime, event_tz: ZoneInfo) -> datetime | None:
        """
        Parse tee time from string (fallback method - requires timezone context).

        WARNING: This method is less reliable because tee time strings like "7:21am"
        don't include timezone info. Use _parse_tee_time_timestamp when available.
        """
        if not tee_time_str or tee_time_str == "N/A":
            return None

        try:
            if "T" in tee_time_str:
                dt = datetime.fromisoformat(tee_time_str.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=event_tz)
                return dt

            tee_time_parsed = datetime.strptime(tee_time_str, "%I:%M%p")
            tee_datetime = datetime.combine(tournament_date.date(), tee_time_parsed.time())
            return tee_datetime.replace(tzinfo=event_tz)
        except Exception:
            logger.warning("Unable to parse tee time '%s'", tee_time_str)
            return None

    def _derive_status(self, tournament: GolfTournament, leaderboard_data: dict | None = None) -> str:
        status_hint = (leaderboard_data or {}).get("status", "").lower()
        now = get_current_time()
        start = tournament.start_date if tournament.start_date.tzinfo else tournament.start_date.replace(tzinfo=GOLF_LEAGUE_TZ)
        end = tournament.end_date if tournament.end_date.tzinfo else tournament.end_date.replace(tzinfo=GOLF_LEAGUE_TZ)

        if "complete" in status_hint or "official" in status_hint:
            tournament.status = "complete"
        elif now >= end:
            # Don't auto-set to 'complete' — only API confirmation should do that.
            # Keep as 'active' until sync_tournament_results() verifies completion.
            if tournament.status != 'active':
                tournament.status = 'active'
        elif "progress" in status_hint or "live" in status_hint or now >= start:
            tournament.status = "active"
        else:
            tournament.status = "upcoming"
        return tournament.status

    def _apply_fixed_deadline(self, tournament: GolfTournament) -> datetime:
        """Set a deterministic pick deadline when tee times aren't available."""
        start_localized = tournament.start_date
        if start_localized.tzinfo is None:
            start_localized = start_localized.replace(tzinfo=GOLF_LEAGUE_TZ)

        fixed_deadline = start_localized.replace(
            hour=self.fallback_deadline_hour,
            minute=0,
            second=0,
            microsecond=0,
        )
        tournament.pick_deadline = fixed_deadline
        return fixed_deadline

    @staticmethod
    def _parse_api_number(value):
        """Parse MongoDB-style number format from API."""
        if isinstance(value, dict):
            if '$numberInt' in value:
                return int(value['$numberInt'])
            if '$numberLong' in value:
                return int(value['$numberLong'])
            if '$numberDouble' in value:
                return int(float(value['$numberDouble']))
        return int(value) if value else 0

    def sync_schedule(self, year: int, tournament_names: list[str] | None = None) -> int:
        """
        Update season schedule from API.

        Only updates tournaments that already exist in the database.
        Will NOT create new tournaments — our season schedule is locked.
        Skips events in EXCLUDED_TOURNAMENTS and events starting on or after
        the season's own SEASON_CUTOFFS date.

        Args:
            year: Season year (e.g., 2026)
            tournament_names: Optional list of tournament names to include.
                            If None, processes all non-excluded events.

        Returns:
            Number of tournaments updated
        """
        cutoff = SEASON_CUTOFFS[year]       # before the call: it costs budget
        data = self.api.get_schedule(str(year))
        if not data or "schedule" not in data:
            print("Failed to fetch schedule")
            return 0

        updated = 0

        for event in data["schedule"]:
            name = event.get("name", "")

            # Skip if we have a filter and this tournament isn't in it
            if tournament_names and name not in tournament_names:
                continue

            # Skip excluded tournaments (opposite-field, playoffs finale, special events)
            if name in EXCLUDED_TOURNAMENTS:
                continue

            # Skip events that start on or after the season cutoff date.
            # date.start arrives as epoch-ms, EJSON, or ISO 8601 — the shared
            # timestamp parser handles all three (the endpoint migrated to ISO).
            start_date = self._parse_tee_time_timestamp(event.get("date", {}).get("start"))
            if start_date is None or start_date >= cutoff:
                continue

            # Only update existing tournaments — never create new ones. Match on
            # the real API id first; fall back to (name, season) to reconcile a
            # seeded row whose api_tourn_id is still the `YYYY_NN` placeholder,
            # linking it to the real SlashGolf id so field/live/results syncs and
            # purse backfill (which key on api_tourn_id) work. Only placeholder
            # rows are relinked — a real id is never overwritten — and events
            # whose API name differs from our locked name simply aren't matched
            # (they stay a manual launch-time mapping, never a wrong write).
            existing = GolfTournament.query.filter_by(
                api_tourn_id=event["tournId"],
                season_year=year
            ).first()

            if not existing:
                seeded = GolfTournament.query.filter_by(name=name, season_year=year).first()
                if seeded and (seeded.api_tourn_id or "").startswith(f"{year}_"):
                    seeded.api_tourn_id = event["tournId"]
                    existing = seeded

            if not existing:
                # Tournament not in our league — skip it
                continue

            # Update existing tournament data (name intentionally NOT overwritten —
            # league names are locked and cleaned of sponsor suffixes)
            api_purse = self._parse_api_number(event.get("purse", 0))
            if api_purse > 0:
                existing.purse = api_purse
            existing.is_team_event = event.get("format") == "team"
            updated += 1

        db.session.commit()
        print(f"Updated {updated} tournaments for {year}")
        return updated

    def sync_tournament_field(self, tournament: GolfTournament, is_eve: bool = False) -> tuple[int, datetime | None]:
        """
        Sync tournament field and get first tee time.
        Call this Tuesday/Wednesday before the tournament.

        A passed lock is final: once it goes by, this makes no call and changes
        nothing. The field job also runs on Wednesday, the day The Sentry
        starts, when the feed already lists later rounds' tee times.

        Args:
            tournament: GolfTournament object to sync
            is_eve: True on the last pass, the evening before the event starts
                (a field still missing then alerts the admin)

        Returns:
            Tuple of (new_players_synced, first_tee_time)
        """
        if tournament.is_deadline_passed():
            logger.info("Picks are locked for %s; field sync skipped", tournament.name)
            return 0, None

        # Get leaderboard data (has field + tee times)
        data = self.api.get_leaderboard(tournament.api_tourn_id, str(tournament.season_year))

        if not data or "leaderboardRows" not in data:
            # The feed answers nothing for an event until its field posts.
            logger.error("Failed to fetch leaderboard for %s", tournament.name)
            if is_eve:
                self._alert_missing_field(tournament.id)
            return 0, None

        if tournament.is_deadline_passed():
            logger.info("Picks locked for %s during the field read; nothing written", tournament.name)
            return 0, None

        new_players_synced = 0
        existing_players = 0
        first_tee_time = None
        event_tz = self._get_event_timezone(data)

        try:
            for player_data in self._iter_player_rows(data["leaderboardRows"]):
                if player_data.get("isAmateur", False):
                    continue

                player = GolfPlayer.query.filter_by(
                    api_player_id=player_data["playerId"]
                ).first()

                if not player:
                    player = GolfPlayer(
                        api_player_id=player_data["playerId"],
                        first_name=player_data.get("firstName", ""),
                        last_name=player_data.get("lastName", ""),
                        is_amateur=player_data.get("isAmateur", False)
                    )
                    db.session.add(player)
                    db.session.flush()

                field_entry = GolfTournamentField.query.filter_by(
                    tournament_id=tournament.id,
                    player_id=player.id
                ).first()

                if not field_entry:
                    field_entry = GolfTournamentField(
                        tournament_id=tournament.id,
                        player_id=player.id
                    )
                    db.session.add(field_entry)
                    new_players_synced += 1
                else:
                    existing_players += 1

                # Prefer timestamp (timezone-safe) over string (ambiguous)
                tee_time = self._parse_tee_time_timestamp(player_data.get("teeTimeTimestamp"))
                if not tee_time:
                    # Fallback to string parsing if timestamp not available
                    tee_time = (
                        self._parse_tee_time(player_data.get("teeTime"), tournament.start_date, event_tz)
                        or self._parse_tee_time(player_data.get("teeTimeLocal"), tournament.start_date, event_tz)
                    )
                if tee_time and (first_tee_time is None or tee_time < first_tee_time):
                    first_tee_time = tee_time

            if first_tee_time:
                # Convert to Central Time before storing (SQLite loses timezone info)
                if first_tee_time.tzinfo:
                    first_tee_time_ct = first_tee_time.astimezone(GOLF_LEAGUE_TZ)
                    tournament.pick_deadline = first_tee_time_ct.replace(tzinfo=None)
                else:
                    tournament.pick_deadline = first_tee_time
                logger.info("Set deadline for %s: %s CT", tournament.name, tournament.pick_deadline)

            self._derive_status(tournament, data)

            if not first_tee_time and self.is_free_mode:
                fallback_deadline = self._apply_fixed_deadline(tournament)
                logger.info(
                    "Free tier: using fixed pick deadline %s for %s (tee times unavailable)",
                    fallback_deadline,
                    tournament.name,
                )
            elif not tournament.pick_deadline:
                fallback_deadline = self._apply_fixed_deadline(tournament)
                logger.info(
                    "Applied fallback pick deadline %s for %s",
                    fallback_deadline,
                    tournament.name,
                )
            db.session.commit()

            # Get total field count after commit
            total_field_count = GolfTournamentField.query.filter_by(tournament_id=tournament.id).count()

            # Improved logging message
            if new_players_synced > 0:
                logger.info("Synced %s new players for %s (total field: %s)",
                           new_players_synced, tournament.name, total_field_count)
            else:
                logger.info("Field already synced for %s (total: %s players, no new additions)",
                           tournament.name, total_field_count)

        except Exception:
            db.session.rollback()
            logger.exception("Failed syncing field for %s", tournament.name)
            return 0, None

        # =================================================================
        # EMAIL NOTIFICATIONS (after successful sync)
        # Store tournament_id before any session issues
        # =================================================================
        tournament_id = tournament.id
        field_count = GolfTournamentField.query.filter_by(tournament_id=tournament_id).count()

        # Check if field is sufficient and we haven't sent the "picks open" email yet
        if field_count >= MIN_FIELD_SIZE and not tournament.picks_open_notified:
            try:
                from games.golf.services.reminders import send_picks_open_email
                # Pass tournament_id instead of tournament object to avoid session issues
                emails_sent = send_picks_open_email(tournament_id)
                # gstack-shortcut(dec-6e3392bc): per-tournament latch, upgrade when a duplicate letter lands
                # The sender mails every league in one call and returns the total,
                # so the flag latches once any letter in any league went out; a
                # league whose every send failed is logged by the sender, not retried.
                if emails_sent > 0:
                    # Re-query tournament to update flag
                    tournament = db.session.get(GolfTournament, tournament_id)
                    tournament.picks_open_notified = True
                    db.session.commit()
                    logger.info("Sent 'picks open' email to %s users for %s", emails_sent, tournament.name)
            except Exception:
                logger.exception("Failed to send 'picks open' email for tournament %s", tournament_id)

        if is_eve:
            self._alert_missing_field(tournament_id)

        return new_players_synced, first_tee_time

    def _alert_missing_field(self, tournament_id: int) -> None:
        """Tell the admin, once per event, that the eve's last pass left the
        field too thin for picks to open."""
        field_count = GolfTournamentField.query.filter_by(tournament_id=tournament_id).count()
        tournament = db.session.get(GolfTournament, tournament_id)
        if field_count >= MIN_FIELD_SIZE or tournament.field_alert_sent:
            return
        try:
            from games.golf.services.reminders import send_admin_field_alert
            if send_admin_field_alert(tournament_id, field_count):
                tournament.field_alert_sent = True
                db.session.commit()
                logger.warning("Sent admin alert for tournament %s - only %s players in field",
                               tournament_id, field_count)
        except Exception:
            logger.exception("Failed to send admin alert for tournament %s", tournament_id)

    def _backfill_purse_from_schedule(self, tournament: GolfTournament) -> int | None:
        """Write the official purse from the schedule endpoint when it was never
        captured. Majors announce their purse week-of, and the leaderboard/
        earnings endpoints carry no purse field — so a completed major can
        otherwise stay stuck showing the season estimate. Returns the purse
        written, or None."""
        data = self.api.get_schedule(str(tournament.season_year))
        if not data or "schedule" not in data:
            logger.warning("Purse backfill: schedule fetch failed for %s", tournament.name)
            return None

        for event in data["schedule"]:
            if str(event.get("tournId")) == str(tournament.api_tourn_id):
                # Backfill is cosmetic — a malformed purse must never abort the
                # authoritative results finalization that calls this.
                try:
                    purse = self._parse_api_number(event.get("purse", 0))
                except (ValueError, TypeError) as exc:
                    logger.warning(
                        "Purse backfill: unparseable purse %r for %s: %s",
                        event.get("purse"), tournament.name, exc,
                    )
                    return None
                if purse > 0:
                    tournament.purse = purse
                    logger.info("Backfilled official purse $%s for %s", f"{purse:,}", tournament.name)
                    return purse
                return None

        logger.warning("Purse backfill: tournId %s not found in schedule", tournament.api_tourn_id)
        return None

    def sync_tournament_results(self, tournament: GolfTournament, force: bool = False) -> int:
        """
        Sync tournament results and ACTUAL earnings after completion.
        Call this Monday after tournament ends.

        Only proceeds if the API reports tournament status as "Complete" or "Official".
        Sets tournament.results_finalized = True on success.

        Args:
            tournament: GolfTournament object to sync
            force: Re-run even if the tournament is already finalized (manual
                correction path). By default an already-finalized tournament is
                skipped to avoid a needless API round-trip + reprocessing.

        Returns:
            Number of results synced (0 if not ready, failed, or already finalized)
        """
        # Already finalized: skip the API round-trip and reprocessing unless a
        # forced re-run is explicitly requested (audit §4).
        if tournament.results_finalized and not force:
            logger.info(
                "Tournament %s already finalized; skipping results sync (pass force=True to re-run)",
                tournament.name,
            )
            return 0

        # First check if tournament is actually complete via API
        leaderboard_data = self.api.get_leaderboard(tournament.api_tourn_id, str(tournament.season_year))

        if not leaderboard_data:
            logger.error("Failed to fetch leaderboard for %s", tournament.name)
            return 0

        api_status = leaderboard_data.get("status", "").lower()
        if api_status not in ("complete", "official"):
            logger.info(
                "Tournament %s not ready for finalization (API status: %s)",
                tournament.name,
                leaderboard_data.get("status", "unknown")
            )
            return 0

        # Now fetch actual earnings
        earnings_data = self.api.get_earnings(tournament.api_tourn_id, str(tournament.season_year))

        if not earnings_data or "leaderboard" not in earnings_data:
            logger.error("Failed to fetch earnings for %s", tournament.name)
            return 0

        # Safety net: if the API returned team-shaped rows (nested "players"),
        # flag is_team_event so the TEAM badge shows even if schedule sync
        # missed/stale-set it. Scoring is unaffected (full payout, ADR-033).
        raw_rows = leaderboard_data.get("leaderboardRows", [])
        if not tournament.is_team_event and any(r.get("players") for r in raw_rows):
            tournament.is_team_event = True

        # Build lookup from leaderboard for status/rounds/score info. Flatten
        # team rows so each teammate resolves to the team's leaderboard entry.
        leaderboard_lookup = {}
        for p in self._iter_player_rows(raw_rows):
            leaderboard_lookup[p["playerId"]] = p

        results_synced = 0

        try:
            for player_data in self._iter_player_rows(earnings_data["leaderboard"]):
                player_id = player_data["playerId"]

                player = GolfPlayer.query.filter_by(api_player_id=player_id).first()
                if not player:
                    continue

                lb_info = leaderboard_lookup.get(player_id, {})
                rounds_completed = len(lb_info.get("rounds", []))
                status = lb_info.get("status", "complete")

                result = GolfTournamentResult.query.filter_by(
                    tournament_id=tournament.id,
                    player_id=player.id
                ).first()

                if not result:
                    result = GolfTournamentResult(
                        tournament_id=tournament.id,
                        player_id=player.id
                    )
                    db.session.add(result)

                # Parse actual earnings from API
                result.earnings = self._parse_api_number(player_data.get("earnings", 0))

                result.status = status
                result.rounds_completed = rounds_completed
                result.final_position = normalize_position(lb_info.get("position"))

                # Parse score to par from leaderboard "total" field
                result.score_to_par = parse_score_to_par(lb_info.get("total"))

                results_synced += 1

            # Capture the official purse if it was never set (e.g. a major whose
            # purse was announced after the last schedule sync) so the finalized
            # tournament shows the real purse instead of the season estimate.
            if not tournament.purse or tournament.purse <= 0:
                self._backfill_purse_from_schedule(tournament)

            tournament.status = "complete"
            tournament.results_finalized = True
            db.session.commit()

            logger.info("Finalized %s results for %s (actual earnings from API)", results_synced, tournament.name)
        except Exception:
            db.session.rollback()
            logger.exception("Failed syncing results for %s", tournament.name)
            return 0
        return results_synced

    def process_tournament_picks(self, tournament: GolfTournament) -> int:
        """
        Process all picks for a completed tournament.
        Calculates points and updates enrollment totals.

        Args:
            tournament: Completed tournament to process

        Returns:
            Number of picks processed
        """
        if tournament.status != "complete":
            logger.warning("Tournament %s is not complete", tournament.name)
            return 0

        picks = GolfPick.query.filter_by(tournament_id=tournament.id).all()
        processed = 0
        skipped = 0

        for pick in picks:
            try:
                # Per-pick SAVEPOINT: a pick that fails to resolve rolls back
                # cleanly so no partial clear (points/usage) can persist while
                # the final commit succeeds for the other picks.
                with db.session.begin_nested():
                    # Clean up season usage for primary, backup, AND old active
                    # player (active may differ from primary/backup after an admin
                    # override) before re-resolving.
                    cleanup_ids = {pick.primary_player_id, pick.backup_player_id}
                    if pick.active_player_id:
                        cleanup_ids.add(pick.active_player_id)
                    GolfSeasonPlayerUsage.query.filter(
                        GolfSeasonPlayerUsage.user_id == pick.user_id,
                        GolfSeasonPlayerUsage.league_id == pick.league_id,
                        GolfSeasonPlayerUsage.season_year == tournament.season_year,
                        GolfSeasonPlayerUsage.player_id.in_(cleanup_ids),
                    ).delete(synchronize_session=False)

                    if not pick.resolve_pick():
                        raise RuntimeError("Pick resolution incomplete")

                    # Every pick sits on a line in its own league; a pick
                    # without one is corrupt data, rolled back and logged below.
                    db.session.scalars(select(GolfEnrollment).filter_by(
                        user_id=pick.user_id,
                        league_id=pick.league_id,
                        season_year=tournament.season_year,
                    )).one().calculate_total_points()

                processed += 1
            except Exception as exc:  # noqa: BLE001 - roll back this pick, continue
                skipped += 1
                # The savepoint rolled back resolve_pick()'s own reset, so clear
                # any stale (live-refreshed) penalty flag here — outside the
                # savepoint — so an unresolved pick can't linger in the pot.
                pick.penalty_triggered = False
                logger.warning(
                    "Skipped pick %s for %s: %s",
                    pick.id,
                    tournament.id,
                    exc,
                )

        db.session.commit()

        logger.info(
            "Processed %s picks for %s (skipped %s)",
            processed,
            tournament.name,
            skipped,
        )

        # Send results recap email (once per tournament)
        if processed > 0 and not tournament.recap_email_sent:
            try:
                from games.golf.services.reminders import send_results_recap_email
                tournament_id = tournament.id
                emails_sent = send_results_recap_email(tournament_id)
                # gstack-shortcut(dec-6e3392bc): per-tournament latch, upgrade when a duplicate letter lands
                # The sender mails every league in one call and returns the total,
                # so the flag latches once any letter in any league went out; a
                # league whose every send failed is logged by the sender, not retried.
                if emails_sent > 0:
                    tournament = db.session.get(GolfTournament, tournament_id)
                    tournament.recap_email_sent = True
                    db.session.commit()
                    logger.info("Sent results recap to %s users for %s", emails_sent, tournament.name)
            except Exception:
                logger.exception("Failed to send results recap for tournament %s", tournament.id)

        return processed

    def check_withdrawals(self, tournament: GolfTournament, force: bool = False) -> list[dict]:
        """
        Check for withdrawals during a tournament.
        Useful for monitoring mid-tournament.

        Args:
            tournament: Active tournament to check
            force: If True, bypass free tier restriction (used by live-with-wd)

        Returns:
            List of withdrawal info dicts
        """
        if self.is_free_mode and not force:
            logger.info("Free tier: skipping withdrawal check for %s", tournament.name)
            return []

        data = self.api.get_leaderboard(tournament.api_tourn_id, str(tournament.season_year))

        if not data or "leaderboardRows" not in data:
            return []

        withdrawals = []

        try:
            for player_data in self._iter_player_rows(data["leaderboardRows"]):
                if player_data.get("status") != "wd":
                    continue

                rounds = player_data.get("rounds", [])
                rounds_completed = len(rounds)

                player = GolfPlayer.query.filter_by(api_player_id=player_data["playerId"]).first()
                if not player:
                    continue

                result = GolfTournamentResult.query.filter_by(
                    tournament_id=tournament.id,
                    player_id=player.id
                ).first()

                if not result:
                    result = GolfTournamentResult(
                        tournament_id=tournament.id,
                        player_id=player.id
                    )
                    db.session.add(result)

                result.status = "wd"
                result.rounds_completed = rounds_completed
                result.final_position = normalize_position(player_data.get("position"))
                result.score_to_par = parse_score_to_par(player_data.get("total"))

                withdrawals.append({
                    "player_id": player_data["playerId"],
                    "name": f"{player_data.get('firstName', '')} {player_data.get('lastName', '')}",
                    "rounds_completed": rounds_completed,
                    "wd_before_r2": rounds_completed < 2
                })

            db.session.commit()
        except Exception:
            db.session.rollback()
            logger.exception("Failed checking withdrawals for %s", tournament.name)

        return withdrawals

    def sync_live_leaderboard(self, tournament: GolfTournament) -> int:
        """
        Update live leaderboard data and PROJECTED earnings for an active tournament.
        Call this Thu-Sun at 8 PM CT after each round.

        Calculates projected earnings based on current position and tournament purse
        using standard PGA Tour payout percentages.

        Args:
            tournament: Active tournament to sync

        Returns:
            Number of players updated
        """
        data = self.api.get_leaderboard(tournament.api_tourn_id, str(tournament.season_year))
        if not data or "leaderboardRows" not in data:
            logger.error("Failed to fetch leaderboard for %s", tournament.name)
            return 0

        # A results run can settle the event while the feed is answering. Its
        # earnings are final, and no later run would repair a projection.
        db.session.refresh(tournament)
        if tournament.results_finalized:
            logger.info("%s settled during the live read; nothing written", tournament.name)
            return 0

        updated = 0
        leaderboard_rows = data.get("leaderboardRows", [])

        # Safety net: flag team events from row shape if schedule sync missed it.
        if not tournament.is_team_event and any(r.get("players") for r in leaderboard_rows):
            tournament.is_team_event = True

        # Collect positions for tie calculation from RAW rows — on team events
        # each team is one payout slot, so we must not double-count teammates.
        all_positions = [p.get("position", "") for p in leaderboard_rows]

        # Use the effective purse (API purse, else season estimate) so an active
        # major projects sensibly before its purse is announced/synced.
        purse = tournament.effective_purse or DEFAULT_PURSE
        if tournament.purse_is_estimate:
            logger.info("Using purse estimate $%s for %s (API purse not yet available)",
                        f"{purse:,}", tournament.name)

        try:
            self._derive_status(tournament, data)

            for player_data in self._iter_player_rows(leaderboard_rows):
                player = GolfPlayer.query.filter_by(api_player_id=player_data.get("playerId")).first()
                if not player:
                    continue

                result = GolfTournamentResult.query.filter_by(
                    tournament_id=tournament.id,
                    player_id=player.id
                ).first()

                if not result:
                    result = GolfTournamentResult(
                        tournament_id=tournament.id,
                        player_id=player.id
                    )
                    db.session.add(result)

                result.status = player_data.get("status", result.status or "active")
                result.rounds_completed = len(player_data.get("rounds", []))
                # Keep the last-known position if this row omits one; never store None.
                result.final_position = (
                    normalize_position(player_data.get("position"))
                    or result.final_position
                    or ""
                )

                # Parse score to par from "total" field
                result.score_to_par = parse_score_to_par(player_data.get("total"))

                # Calculate projected earnings based on current position
                position = player_data.get("position", "")
                projected_earnings = calculate_projected_earnings(
                    position_str=position,
                    purse=purse,
                    all_positions=all_positions,
                    is_major=tournament.is_major,
                )
                result.earnings = projected_earnings

                updated += 1

            db.session.commit()
            logger.info(
                "Updated live leaderboard for %s (%s entries, projected earnings calculated)",
                tournament.name,
                updated
            )
        except Exception:
            db.session.rollback()
            logger.exception("Failed updating live leaderboard for %s", tournament.name)
            return 0

        # Live-refresh the major cut/DQ side pot so the admin's penalty totals
        # track the weekend before results are finalized (ADR-034). Isolated from
        # the leaderboard sync's try/except: the leaderboard is already committed
        # above, so a penalty-refresh failure must not roll it back or make this
        # method report failure (return 0) for an already-successful sync.
        if tournament.is_major:
            try:
                refresh_tournament_penalties(tournament)
                db.session.commit()
            except Exception:
                db.session.rollback()
                logger.exception(
                    "Failed refreshing live penalties for %s (leaderboard already committed)",
                    tournament.name,
                )

        return updated


def refresh_tournament_penalties(tournament: GolfTournament) -> int:
    """Re-derive ``GolfPick.penalty_triggered`` for one tournament's picks (ADR-034).

    Returns the number of picks now flagged. The caller is responsible for the
    commit. Shared by the live-leaderboard sync and ``flask golf
    refresh-live-penalties`` so the refresh/count logic lives in one place.
    """
    flagged = 0
    for pick in GolfPick.query.filter_by(tournament_id=tournament.id).all():
        pick.refresh_live_penalty()
        if pick.penalty_triggered:
            flagged += 1
    return flagged


def get_upcoming_tournament(days_ahead: int = 7) -> GolfTournament | None:
    """Get the next upcoming tournament within specified days."""
    now = league_wall_clock()
    cutoff = now + timedelta(days=days_ahead)

    return GolfTournament.query.filter(
        GolfTournament.status == "upcoming",
        GolfTournament.start_date <= cutoff,
        GolfTournament.start_date >= now
    ).order_by(GolfTournament.start_date).first()


def _refresh_statuses(tournaments):
    now = get_current_time()
    changed = False
    for tournament in tournaments:
        previous = tournament.status
        tournament.update_status_from_time(now)
        if tournament.status != previous:
            changed = True
    if changed:
        db.session.commit()


def _resolve_season_year(season_year: int | None = None) -> int:
    """The season the automation queries should scope to.

    Explicit arg wins (tests / one-off backfills); otherwise the configured
    SEASON_YEAR when inside an app context, else the current calendar year.
    Season-scoping keeps a prior cup's tournaments from being re-synced or
    re-processed once a new season's rows land in the same table (audit §3).
    """
    if season_year is not None:
        return season_year
    if has_app_context():
        configured = current_app.config.get("SEASON_YEAR")
        if configured:
            return int(configured)
    return get_current_time().year


def get_upcoming_tournaments_window(days_ahead: int = 10,
                                    season_year: int | None = None) -> list[GolfTournament]:
    season_year = _resolve_season_year(season_year)
    now = league_wall_clock()
    cutoff = now + timedelta(days=days_ahead)
    tournaments = GolfTournament.query.filter(
        GolfTournament.season_year == season_year,
        GolfTournament.start_date <= cutoff,
        GolfTournament.end_date >= now,
        GolfTournament.status != "complete",
    ).order_by(GolfTournament.start_date).all()
    _refresh_statuses(tournaments)
    return tournaments


def get_active_tournaments(season_year: int | None = None) -> list[GolfTournament]:
    """Return all tournaments currently in 'active' status for the season.

    Statuses are brought up to the clock first: otherwise an event only turns
    active when someone opens a golf page, and the live read after a quiet
    morning finds nothing to read.
    """
    season_year = _resolve_season_year(season_year)
    _refresh_statuses(GolfTournament.query.filter(
        GolfTournament.season_year == season_year,
        GolfTournament.status == "upcoming",
        GolfTournament.start_date <= league_wall_clock(),
    ).all())
    return GolfTournament.query.filter(
        GolfTournament.season_year == season_year,
        GolfTournament.status == "active",
    ).order_by(GolfTournament.start_date).all()


def get_recently_completed_tournaments(days_back: int = 10,
                                       season_year: int | None = None) -> list[GolfTournament]:
    """Events past their last day's start that no results run has settled.

    The window reaches the following week's runs, so an event that settles late
    (a Monday finish, a Saturday one, a feed outage) is tried again. A settled
    event is left out, so the reach costs no API call.
    """
    season_year = _resolve_season_year(season_year)
    now = league_wall_clock()
    since = now - timedelta(days=days_back)
    tournaments = GolfTournament.query.filter(
        GolfTournament.season_year == season_year,
        GolfTournament.end_date >= since,
        GolfTournament.end_date <= now,
        GolfTournament.results_finalized.is_(False),
    ).order_by(GolfTournament.end_date.desc()).all()
    _refresh_statuses(tournaments)
    return tournaments


def get_tournaments_pending_finalization(season_year: int | None = None) -> list[GolfTournament]:
    """Get tournaments that are complete but haven't had earnings finalized from API."""
    season_year = _resolve_season_year(season_year)
    return GolfTournament.query.filter(
        GolfTournament.season_year == season_year,
        GolfTournament.status == "complete",
        GolfTournament.results_finalized.is_(False)
    ).order_by(GolfTournament.end_date.desc()).all()


def seed_schedule(year: int) -> tuple[int, int]:
    """Seed (or refresh) the season's locked schedule (``SEASON_SCHEDULES``).

    Idempotent upsert keyed on (name, season_year) — mirrors the standalone
    ``import_tournaments.py`` and additionally sets ``is_major`` so the x1.5
    multiplier and major penalty apply from the moment the season is seeded.
    ``sync_schedule()`` only *updates* existing tournaments, so a fresh season
    needs this to create rows first.

    Purse is intentionally left at 0: ``effective_purse`` surfaces the
    ``PURSE_ESTIMATES`` figure for display/projection until the API provides the
    official number (``sync_schedule`` for non-majors, ``_backfill_purse_from_schedule``
    for majors — both keyed on ``purse == 0``). Persisting the estimate into the
    column would make it indistinguishable from a real purse and permanently
    suppress that backfill. A real API purse is therefore never touched here.

    Rows are created with a ``YYYY_NN`` placeholder ``api_tourn_id``; the first
    ``sync_schedule`` run links each to its real SlashGolf id by name.

    Returns:
        (created, updated) counts.

    Raises:
        ValueError: for a year with no schedule — seeding another season's
        dates under it would persist the wrong schedule. A future season needs
        its own ``TOURNAMENTS_<year>``.
    """
    if year not in SEASON_SCHEDULES:
        raise ValueError(
            f"no locked schedule for {year}; add a TOURNAMENTS_{year} list and "
            "its SEASON_CUTOFFS date before seeding the season."
        )

    created = 0
    updated = 0

    for week_num, (date_str, name, is_team, is_major) in enumerate(SEASON_SCHEDULES[year], start=1):
        start_date = datetime.strptime(date_str, "%m/%d/%Y")
        end_date = start_date + timedelta(days=3)  # four rounds, usually Thu–Sun

        existing = GolfTournament.query.filter_by(name=name, season_year=year).first()
        if existing:
            existing.start_date = start_date
            existing.end_date = end_date
            existing.is_team_event = is_team
            existing.is_major = is_major
            existing.week_number = week_num
            # `purse` is deliberately left untouched — see the docstring: 0 keeps
            # the estimate/backfill path alive; a real API purse is preserved.
            updated += 1
        else:
            db.session.add(GolfTournament(
                api_tourn_id=f"{year}_{week_num:02d}",  # placeholder; linked by name at first schedule sync
                name=name,
                season_year=year,
                start_date=start_date,
                end_date=end_date,
                purse=0,  # displayed via effective_purse (PURSE_ESTIMATES) until API sync
                is_team_event=is_team,
                is_major=is_major,
                week_number=week_num,
                status="upcoming",
            ))
            created += 1

    db.session.commit()
    logger.info("Seeded golf schedule for %s: %s created, %s updated", year, created, updated)
    return created, updated
