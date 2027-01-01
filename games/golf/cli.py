"""
The Pay Sheet — CLI Commands
===============================
Flask CLI commands for API sync, data processing, and maintenance.
All commands are namespaced under the 'golf' AppGroup to avoid
collision with other game commands.

Usage:
    flask golf seed-schedule
    flask golf force-schedule-sync
    flask golf sync-run --mode field
    flask golf sync-run --mode results
    flask golf check-wd
    flask golf remind
    flask golf league list
    flask golf league set pollyanna --entry-fee 30
    flask golf history list
    flask golf history link "Old Name=newusername" --dry-run
"""
import os
import sys
from datetime import UTC, datetime, timedelta

import click
from flask import current_app
from flask.cli import AppGroup

from extensions import db
from games.golf.models import GolfTournament, GolfTournamentField
from games.golf.services.sync import (
    SlashGolfAPI,
    TournamentSync,
    get_active_tournaments,
    get_recently_completed_tournaments,
    get_tournaments_pending_finalization,
    get_upcoming_tournament,
    get_upcoming_tournaments_window,
    seed_schedule,
)
from games.golf.utils import get_current_time, league_wall_clock
from utils.sync_runs import mark_run, record_run

# Create a CLI group so commands are: flask golf sync-run, flask golf check-wd, etc.
golf_cli = AppGroup('golf', help="The Pay Sheet management commands.")


def _make_api_and_sync():
    """Build SlashGolfAPI + TournamentSync from current app config."""
    api_key = current_app.config.get('SLASHGOLF_API_KEY')
    if not api_key:
        click.echo("Error: SLASHGOLF_API_KEY not set")
        sys.exit(1)
    sync_mode = current_app.config.get('SYNC_MODE', 'standard').lower()
    fallback_deadline_hour = current_app.config.get('FIXED_DEADLINE_HOUR_CT', 7)
    api = SlashGolfAPI(api_key, sync_mode=sync_mode)
    sync = TournamentSync(api, sync_mode=sync_mode, fallback_deadline_hour=fallback_deadline_hour)
    return api, sync


@golf_cli.command('sync-run')
@click.option('--mode', type=click.Choice([
    'schedule', 'field', 'live', 'live-with-wd',
    'withdrawals', 'results', 'earnings', 'remind', 'all'
]), required=True)
def sync_run_cmd(mode):
    """Unified automation entrypoint for scheduled tasks."""
    with record_run(SYNC_RUN_JOBS.get(mode)):
        _sync_run(mode)


# The golf-* unit each timer-fired mode records under (utils/sync_runs.py);
# the unit names are not all the mode's name. withdrawals, earnings and all
# have no unit and record nothing.
SYNC_RUN_JOBS = {
    'schedule': 'golf-schedule',
    'field': 'golf-field',
    'live': 'golf-live',
    'live-with-wd': 'golf-live-wd',
    'results': 'golf-results',
    'remind': 'golf-remind',
}


def _sync_run(mode):
    # Reminders never touch the API — short-circuit before building the client
    # so 'remind' works with no SLASHGOLF_API_KEY set (it's the golf-remind timer
    # entrypoint; the standalone `flask golf remind` stays as an alias).
    if mode == 'remind':
        from games.golf.services.reminders import run_reminder_check
        run_reminder_check()
        return

    # '--mode all' chains schedule/field/live/withdrawals/results/earnings with
    # only partial weekday gates — a broad recurring job that over-calls the API
    # and can fire emails at unintended times. It stays a dev/manual convenience;
    # production schedules the individual modes via the golf-* systemd timers.
    if mode == 'all' and os.environ.get('ENVIRONMENT', '').lower() == 'production':
        click.echo(
            "'--mode all' is disabled in production — schedule the individual "
            "modes via the golf-* systemd timers instead."
        )
        sys.exit(1)

    api, sync = _make_api_and_sync()
    sync_mode = current_app.config.get('SYNC_MODE', 'standard').lower()
    year = current_app.config.get('SEASON_YEAR', datetime.now(UTC).year)
    exit_code = 0

    free_tier_blocked = set()  # withdrawal sync now permitted on free tier
    if sync_mode == 'free' and mode in free_tier_blocked:
        click.echo(f"Free tier mode: '{mode}' sync disabled to stay within RapidAPI limits")
        sys.exit(0)

    try:
        if mode in ('schedule', 'all'):
            # Only sync schedule on Mondays to conserve API calls
            if get_current_time().weekday() != 0:  # 0 = Monday
                click.echo("Schedule sync runs Mondays only (skipping today)")
            else:
                imported = sync.sync_schedule(year)
                click.echo(f"Schedule sync complete ({imported} imported/updated)")

        if mode in ('field', 'all'):
            # Allow field syncs on Tuesday (1) and Wednesday (2)
            weekday = get_current_time().weekday()
            if sync_mode == 'free' and weekday not in (1, 2):
                click.echo("Free tier: field sync limited to Tue/Wed to control API usage")
            else:
                upcoming = get_upcoming_tournaments_window()
                if not upcoming:
                    click.echo("No upcoming tournaments to sync field for")
                now = league_wall_clock()
                for tournament in upcoming:
                    # The last pass before play: 5 PM CT or later the day before.
                    is_eve = now.hour >= 17 and (tournament.start_date.date() - now.date()).days == 1
                    new_players, _ = sync.sync_tournament_field(tournament, is_eve=is_eve)
                    total_field = GolfTournamentField.query.filter_by(tournament_id=tournament.id).count()
                    if new_players > 0:
                        click.echo(f"Synced {new_players} new players for {tournament.name} (total: {total_field})")
                    else:
                        click.echo(f"Field up-to-date for {tournament.name} (total: {total_field} players)")

        if mode in ('live', 'all'):
            active = get_active_tournaments()
            if not active:
                click.echo("No active tournaments for live sync")
            for tournament in active:
                updated = sync.sync_live_leaderboard(tournament)
                if updated:
                    click.echo(f"Updated {updated} leaderboard entries with projected earnings for {tournament.name}")

        if mode == 'live-with-wd':
            # Combined live update + withdrawal check (for Friday 8 PM critical timing)
            active = get_active_tournaments()
            if not active:
                click.echo("No active tournaments for live+WD sync")
            for tournament in active:
                # First update leaderboard
                updated = sync.sync_live_leaderboard(tournament)
                if updated:
                    click.echo(f"Updated {updated} leaderboard entries for {tournament.name}")

                # Then check for withdrawals (force=True to bypass free tier guard)
                withdrawals = sync.check_withdrawals(tournament, force=True)
                if withdrawals:
                    click.echo(f"Withdrawals detected for {tournament.name}: {len(withdrawals)}")
                    # Log critical R2 withdrawals
                    for wd in withdrawals:
                        if wd['wd_before_r2']:
                            click.echo(f"  WARNING: {wd['name']} - WD before R2 complete (backup activation possible)")

        if mode in ('withdrawals', 'all'):
            active = get_active_tournaments()
            if not active:
                click.echo("No active tournaments for withdrawal checks")
            for tournament in active:
                withdrawals = sync.check_withdrawals(tournament, force=True)
                if withdrawals:
                    click.echo(f"Withdrawals detected for {tournament.name}: {len(withdrawals)}")

        if mode in ('results', 'all'):
            if sync_mode == 'free' and get_current_time().weekday() not in (0, 6):
                click.echo("Free tier: results sync runs Sunday night or Monday morning only")
            else:
                recent = get_recently_completed_tournaments()
                if not recent:
                    click.echo("No recently completed tournaments to process")
                for tournament in recent:
                    results_count = sync.sync_tournament_results(tournament)
                    if results_count:
                        sync.process_tournament_picks(tournament)

        if mode in ('earnings', 'all'):
            # Specifically for finalizing earnings on Monday
            pending = get_tournaments_pending_finalization()

            # Safety net: also catch "active" tournaments that are past their
            # end date but were never transitioned to "complete" by a results
            # sync.  This prevents tournaments from getting stuck as "active"
            # indefinitely if the results sync didn't run or failed.
            stale_active = GolfTournament.query.filter(
                GolfTournament.status == "active",
                GolfTournament.end_date < league_wall_clock() - timedelta(hours=12),
                GolfTournament.results_finalized.is_(False)
            ).order_by(GolfTournament.end_date.desc()).all()

            if stale_active:
                click.echo(f"Found {len(stale_active)} stale active tournament(s) past end date — attempting finalization")
                for tournament in stale_active:
                    click.echo(f"Finalizing stale tournament {tournament.name}...")
                    results_count = sync.sync_tournament_results(tournament)
                    if results_count:
                        sync.process_tournament_picks(tournament)
                        click.echo(f"  Finalized {results_count} results for {tournament.name}")
                    else:
                        click.echo(f"  {tournament.name} not ready (API status not Complete/Official yet)")

            if not pending and not stale_active:
                click.echo("No tournaments pending earnings finalization")
            for tournament in pending:
                click.echo(f"Finalizing earnings for {tournament.name}...")
                results_count = sync.sync_tournament_results(tournament)
                if results_count:
                    sync.process_tournament_picks(tournament)
                    click.echo(f"  Finalized {results_count} results")
                else:
                    click.echo("  Not ready (API status not Complete/Official yet)")

    except Exception as exc:
        import logging
        logging.getLogger(__name__).exception("sync-run failed")
        mark_run('error', f'{type(exc).__name__}: {exc}')
        exit_code = 1

    sys.exit(exit_code)


@golf_cli.command('seed-schedule')
def seed_schedule_cmd():
    """Seed the locked season schedule (no API call).

    Creates the league's tournaments for the configured season so a fresh
    platform season isn't empty (sync_schedule only *updates* existing rows).
    Idempotent — safe to re-run; a real API purse already written is preserved.

    Seeded rows carry a placeholder api_tourn_id (``YYYY_NN``) and purse 0
    (displayed via effective_purse until the API provides the official number).
    Run ``flask golf force-schedule-sync`` next: it links each seeded row to its
    real SlashGolf tourn id by name. Any event whose API name differs from our
    locked name won't auto-link and needs a one-off manual id fix.
    """
    year = current_app.config.get('SEASON_YEAR', 2026)
    try:
        created, updated = seed_schedule(year)
    except ValueError as exc:
        click.echo(f"Error: {exc}")
        sys.exit(1)
    click.echo(f"Seeded golf schedule for {year}: {created} created, {updated} updated")


@golf_cli.command('force-schedule-sync')
def force_schedule_sync_cmd():
    """Run sync_schedule() now, bypassing the Monday-only gate in sync-run.

    Use to pick up a purse/format announced mid-week (e.g. a major purse going
    live during tournament week), and to link seeded placeholder rows to their
    real SlashGolf tourn ids by name after ``seed-schedule``.
    """
    _, sync = _make_api_and_sync()
    year = current_app.config.get('SEASON_YEAR', 2026)
    updated = sync.sync_schedule(year)
    click.echo(f"Force schedule sync complete ({updated} tournaments updated)")


@golf_cli.command('sync-schedule')
def sync_schedule_cmd():
    """Import season schedule from API."""
    _, sync = _make_api_and_sync()
    year = current_app.config.get('SEASON_YEAR', 2026)
    sync.sync_schedule(year)


@golf_cli.command('sync-field')
def sync_field_cmd():
    """Sync field for upcoming tournament."""
    _, sync = _make_api_and_sync()
    tournament = get_upcoming_tournament()
    if not tournament:
        click.echo("No upcoming tournament found")
        return
    sync.sync_tournament_field(tournament)


@golf_cli.command('sync-results')
def sync_results_cmd():
    """Sync results for just-completed tournament."""
    _, sync = _make_api_and_sync()
    tournament = GolfTournament.query.filter_by(status="active").first()
    if not tournament:
        click.echo("No active tournament to process")
        return
    sync.sync_tournament_results(tournament)
    sync.process_tournament_picks(tournament)


@golf_cli.command('sync-earnings')
def sync_earnings_cmd():
    """Finalize earnings for completed tournaments that haven't been finalized yet."""
    _, sync = _make_api_and_sync()
    pending = get_tournaments_pending_finalization()

    # Safety net: also catch "active" tournaments that are past their
    # end date but were never transitioned to "complete" by a results
    # sync.  This prevents tournaments from getting stuck as "active"
    # indefinitely if the results sync didn't run or failed.
    stale_active = GolfTournament.query.filter(
        GolfTournament.status == "active",
        GolfTournament.end_date < league_wall_clock() - timedelta(hours=12),
        GolfTournament.results_finalized.is_(False)
    ).order_by(GolfTournament.end_date.desc()).all()

    if stale_active:
        click.echo(f"Found {len(stale_active)} stale active tournament(s) past end date — attempting finalization")
        for tournament in stale_active:
            click.echo(f"Attempting to finalize stale tournament {tournament.name}...")
            results_count = sync.sync_tournament_results(tournament)
            if results_count > 0:
                sync.process_tournament_picks(tournament)
                click.echo(f"  Finalized {results_count} results for {tournament.name}")
            else:
                click.echo(f"  {tournament.name} not ready or failed (API may not have official results yet)")

    if not pending and not stale_active:
        click.echo("No tournaments pending earnings finalization")
        return

    for tournament in pending:
        click.echo(f"Attempting to finalize earnings for {tournament.name}...")
        results_count = sync.sync_tournament_results(tournament)
        if results_count > 0:
            sync.process_tournament_picks(tournament)
            click.echo(f"  Finalized {results_count} results")
        else:
            click.echo("  Not ready or failed (API may not have official results yet)")


@golf_cli.command('check-wd')
def check_wd_cmd():
    """Check for withdrawals in active tournament."""
    _, sync = _make_api_and_sync()
    tournament = GolfTournament.query.filter_by(status="active").first()
    if not tournament:
        click.echo("No active tournament")
        return

    withdrawals = sync.check_withdrawals(tournament)

    if withdrawals:
        click.echo(f"\nWithdrawals in {tournament.name}:")
        for wd in withdrawals:
            status = "BEFORE R2" if wd["wd_before_r2"] else f"after R{wd['rounds_completed']}"
            click.echo(f"  - {wd['name']}: WD {status}")
    else:
        click.echo("No withdrawals")


@golf_cli.command('refresh-live-penalties')
def refresh_live_penalties_cmd():
    """Re-evaluate GolfPick.penalty_triggered for active/complete majors.

    Useful for local testing before the live sync has run, or to backfill after
    a fresh DB drop. The live-leaderboard sync already refreshes penalties for
    active majors on its own cadence; this is the manual equivalent (ADR-034).
    """
    from games.golf.services.sync import refresh_tournament_penalties
    year = current_app.config.get('SEASON_YEAR', 2026)
    tournaments = (
        GolfTournament.query
        .filter_by(is_major=True, season_year=year)
        .filter(GolfTournament.status.in_(['active', 'complete']))
        .all()
    )
    total = sum(refresh_tournament_penalties(t) for t in tournaments)
    db.session.commit()
    click.echo(f"Refreshed penalties across {len(tournaments)} majors. {total} picks flagged.")


@golf_cli.command('remind')
def remind_cmd():
    """Run reminder check for upcoming tournaments."""
    from games.golf.services.reminders import run_reminder_check
    run_reminder_check()


def _parse_pairs(values, option):
    pairs = {}
    for raw in values:
        if '=' not in raw:
            raise ValueError(f"{option} expects LEGACY=TARGET, got {raw!r}")
        legacy, target = raw.split('=', 1)
        if not legacy or not target:
            raise ValueError(f"{option} expects LEGACY=TARGET, got {raw!r}")
        if legacy in pairs:
            raise ValueError(f"{option} specifies {legacy!r} more than once")
        pairs[legacy] = target
    return pairs


@golf_cli.command('import-legacy')
@click.argument('path', type=click.Path(exists=True, dir_okay=False))
@click.option('--season', type=int, default=2026, show_default=True,
              help='Season to import from the file (the standalone only ever held 2026).')
@click.option('--league', 'league', default='handicap', show_default=True, metavar='SLUG',
              help='The league every imported enrollment, pick and usage row lands in.')
@click.option('--dry-run', is_flag=True, help='Run the whole import + oracle, then roll everything back.')
@click.option('--link', 'links', multiple=True, metavar='LEGACY=PLATFORM',
              help='Attach a colliding legacy username to an existing platform username (same person).')
@click.option('--rename', 'renames', multiple=True, metavar='LEGACY=NEW',
              help='Create a colliding legacy username under a new platform username.')
@click.option('--no-verify', is_flag=True, help='Skip the parity oracle.')
@click.option('--force', is_flag=True, help='Commit even if the oracle reports diffs.')
def import_legacy_cmd(path, season, league, dry_run, links, renames, no_verify, force):
    """Import the retired standalone app's season from its SQLite file (Phase I, ADR-055).

    Matches legacy members to platform accounts by email, creates the rest with
    their existing password hashes, upserts every golf_* table by natural key,
    then, unless --no-verify is set, re-scores the season with resolve_pick()
    inside a rolled-back SAVEPOINT and commits only if that oracle is clean.
    Exit 1 (nothing written) on an unresolved username collision or a
    non-finalized season; a real run exits 1 on oracle diffs unless --force is
    set. A --dry-run always rolls back and exits 0. An unknown --league exits 1.
    """
    from games.golf.services.legacy_import import league_for, run_import
    try:
        league_for(league)
        link_map = _parse_pairs(links, '--link')
        rename_map = _parse_pairs(renames, '--rename')
        both = sorted(set(link_map) & set(rename_map))
        if both:
            raise ValueError(f"{', '.join(both)} given to both --link and --rename")
    except ValueError as exc:
        click.echo(f"Error: {exc}")
        sys.exit(1)
    report = run_import(path, season=season, league=league, dry_run=dry_run, links=link_map,
                        renames=rename_map, verify=not no_verify, force=force)
    click.echo(report.render())
    sys.exit(0 if report.outcome in ('dry-run', 'committed') else 1)


@golf_cli.command('verify-legacy')
@click.argument('path', required=False, type=click.Path(exists=True, dir_okay=False))
@click.option('--season', type=int, default=2026, show_default=True)
@click.option('--league', 'league', default='handicap', show_default=True, metavar='SLUG',
              help="The league whose rows are checked.")
def verify_legacy_cmd(path, season, league):
    """Read-only parity oracle over an imported season (exit 1 on any diff).

    Re-runs resolve_pick() + calculate_total_points() inside a SAVEPOINT that is
    always rolled back and diffs the result against the stored rows. With PATH,
    every stored column is also compared against the legacy file first. Reads
    one league's rows; an unknown --league exits 1.
    """
    from games.golf.services.legacy_import import league_for, verify_scoring
    try:
        league_for(league)
    except ValueError as exc:
        click.echo(f"Error: {exc}")
        sys.exit(1)
    parity = verify_scoring(season, league=league, legacy_path=path)
    click.echo(parity.render())
    sys.exit(0 if parity.diff_count == 0 else 1)


# ── the leagues (ADR-075) ─────────────────────────────────────────────────

@golf_cli.group('league')
def league_cli():
    """The Pay Sheet's leagues: list them, or change a name, fee or penalty."""


@league_cli.command('list')
@click.option('--season', type=int, default=None,
              help='Season whose lines are counted (default: SEASON_YEAR).')
def league_list_cmd(season):
    """One line per league: slug, name, entry fee, penalty, ordinal, and the
    season's line count (the check before `records close golf`)."""
    from sqlalchemy import func, select

    from games.golf.models import GolfEnrollment
    from games.golf.services.leagues import leagues
    season = season or current_app.config['SEASON_YEAR']
    counts = dict(db.session.execute(
        select(GolfEnrollment.league_id, func.count())
        .filter_by(season_year=season).group_by(GolfEnrollment.league_id)).all())
    for league in leagues():
        click.echo(f"{league.slug:<10} {league.name:<24} fee ${league.entry_fee:<4} "
                   f"penalty ${league.penalty_per_incident:<4} ordinal {league.ordinal}  "
                   f"lines {season} {counts.get(league.id, 0)}")


@league_cli.command('set')
@click.argument('slug')
@click.option('--name', default=None, help="The league's full name.")
@click.option('--entry-fee', 'entry_fee', type=click.IntRange(min=0), default=None, help='Entry fee in dollars.')
@click.option('--penalty', type=click.IntRange(min=0), default=None, help='Dollars per penalty incident.')
def league_set_cmd(slug, name, entry_fee, penalty):
    """Change a league's name, entry fee or penalty; only the options given change.

    Exit 1 on an unknown slug.
    """
    from games.golf.models import GolfLeague
    from games.golf.services.leagues import league_by_slug
    league = league_by_slug(slug)
    if league is None:
        click.echo(f"Error: no golf league {slug!r} (see flask golf league list)")
        sys.exit(1)
    if name is not None:
        name = name.strip()
        if not name:
            click.echo('Error: --name cannot be blank')
            sys.exit(1)
        limit = GolfLeague.name.type.length
        if len(name) > limit:
            click.echo(f'Error: --name is {len(name)} characters; the most is {limit}')
            sys.exit(1)
        league.name = name
    if entry_fee is not None:
        league.entry_fee = entry_fee
    if penalty is not None:
        league.penalty_per_incident = penalty
    db.session.commit()
    click.echo(f"{league.slug}: {league.name}, fee ${league.entry_fee}, "
               f"penalty ${league.penalty_per_incident}")


# ── past seasons for people who have not signed up (ADR-088) ──────────────

@golf_cli.group('history')
def history_cli():
    """A past season held for someone with no account, and the link to the
    account they make later."""


def _settle(dry_run):
    """Commit, or roll a practice run back and say so."""
    if dry_run:
        db.session.rollback()
        click.echo('DRY RUN: nothing was changed.')
    else:
        db.session.commit()
        click.echo('Done.')


@history_cli.command('park')
@click.argument('usernames', nargs=-1, required=True)
@click.option('--season', type=int, default=2026, show_default=True,
              help='The one season these accounts may hold.')
@click.option('--dry-run', is_flag=True, help='Check everything, then change nothing.')
def history_park_cmd(usernames, season, dry_run):
    """Turn imported accounts into history-only records: no sign-in, and the
    username, email and display name are free to sign up with again.

    All or nothing. Exit 1 on an unknown name, an admin, or an account with
    anything on it besides that golf season.
    """
    from games.golf.services.history import HistoryError, park
    try:
        parked = park(usernames, season=season)
    except HistoryError as exc:
        db.session.rollback()
        click.echo(f'Error: {exc}. Nothing was changed.')
        sys.exit(1)
    for user in parked:
        click.echo(f'{user.display_name}: history only')
    click.echo(f'{len(parked)} accounts')
    _settle(dry_run)


@history_cli.command('list')
def history_list_cmd():
    """Every history-only record, and any member who signed up with its old
    email or name. Changes nothing."""
    from games.golf.services.history import parked_records
    records = parked_records()
    if not records:
        click.echo('No history is waiting for an account.')
        return
    for record in records:
        seasons = ', '.join(str(year) for year in record.seasons)
        who = ', '.join(user.username for user in record.matches) or 'nobody yet'
        click.echo(f'{record.user.display_name} (was {record.old_username}), {seasons}. '
                   f'Possible match: {who}')


@history_cli.command('link')
@click.argument('pairs', nargs=-1, required=True, metavar='"OLD NAME=USERNAME"...')
@click.option('--dry-run', is_flag=True, help='Check everything, then change nothing.')
def history_link_cmd(pairs, dry_run):
    """Move a history-only record's seasons, picks and place on the record to
    the member it belongs to, then delete the record.

    All or nothing. Exit 1 on an unknown name, or a member who already has a
    line in the same league and season.
    """
    from games.golf.services.history import link
    try:
        linked = link(_parse_pairs(pairs, 'history link').items())
    except ValueError as exc:  # a malformed pair, or link's own HistoryError
        db.session.rollback()
        click.echo(f'Error: {exc}. Nothing was changed.')
        sys.exit(1)
    for name, username, seasons, picks in linked:
        years = ', '.join(str(year) for year in seasons)
        click.echo(f'{name} -> {username}: {years}, {picks} picks')
    _settle(dry_run)


def register_golf_cli(app):
    """Register golf CLI commands with the Flask app."""
    app.cli.add_command(golf_cli)
