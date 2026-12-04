"""
CFB Survivor Pool — CLI Commands
===================================
Flask CLI commands for CFB management.
Commands are namespaced under the 'cfb' AppGroup.

Usage:
    flask cfb populate-teams          # Seed the configured season's team pool (one-shot)
    flask cfb sync --mode setup       # Create next week + import games
    flask cfb sync --mode spreads     # Update spreads from API
    flask cfb sync --mode scores      # Fetch scores + auto-process
    flask cfb sync --mode autopick    # Process missed-deadline auto-picks
    flask cfb sync --mode status      # Print season summary
    flask cfb recalc-spreads          # Recompute every cumulative spread under the current rule
    flask cfb repair-week-dates --week N   # Re-derive a regular-season week's start/deadline from the season calendar
    flask cfb cfp-field [NAMES x12] [--dry-run] [--force]   # Enter (or print) the season's CFP field, seed 1 first

Pick reminders are the Club Desk's (``flask club desk``, games/club_desk_cli.py;
unit deploy/club-remind.*, ADR-065 step 9): the ``remind`` mode that lived
here was retired with the cfb-remind unit. Hand-fire ON THE DROPLET with
``sudo systemctl start club-remind.service``, never the bare command —
systemd merges a manual start with an in-flight timer firing of the same
oneshot unit, which is what keeps the sent-flag de-dup race-free; there is
deliberately no lock in code (PR #169).
"""
import click
from flask.cli import AppGroup

from extensions import db
from games.cfb.constants import DEV_SEED_TEAMS, TEAM_CONFERENCES
from games.cfb.models import CfbEnrollment, CfbTeam
from games.cfb.services import weeks as week_reads
from utils.sync_runs import mark_run, record_run

cfb_cli = AppGroup('cfb', help="CFB Survivor Pool management commands.")


@cfb_cli.command('populate-teams')
def populate_teams_cmd():
    """Seed the configured season's pool with the 49 teams (ADR-069).

    One-shot initial seed for a fresh season (refuses if the season already
    has teams; a past season's pool is its own rows and never counts) —
    used both for dev/test databases and the deliberate first prod seed.
    Later corrections go through the admin Manage Teams page.
    """
    season_year = week_reads.current_season()
    existing = week_reads.team_query(season_year).count()
    if existing > 0:
        click.echo(f'The {season_year} pool already has {existing} teams. Skipping.')
        return

    added = 0
    for name in DEV_SEED_TEAMS:
        conference = TEAM_CONFERENCES.get(name, 'Unknown')
        team = CfbTeam(name=name, conference=conference, season_year=season_year)
        db.session.add(team)
        added += 1

    db.session.commit()
    click.echo(f'Added {added} teams to the {season_year} pool.')


# The sync result's status, as the admin dashboard's run outcome. The CLI
# exits 0 on every status (a failed open emails the admin itself), so the
# run row is where an 'error' shows up.
_RUN_OUTCOMES = {'error': 'error', 'skipped': 'idle', 'stood_down': 'stood_down'}


def _scores_outcome(result):
    """The scores run's outcome and summary. Its status only counts graded
    weeks, and the row keeps one line, so a STUCK week or the ADR-062 open
    retry (the only work on many mornings) leads the summary instead."""
    stuck = [r['week_number'] for r in result['week_results'] if r.get('stuck')]
    open_line = result['open_line']
    failed_open = open_line is not None and not result['opened']
    head = []
    if stuck:
        head.append('STUCK: Week ' + ', '.join(map(str, stuck)))
    if open_line:
        head.append(open_line)
    if stuck or failed_open:
        outcome = 'error'
    elif result['opened']:
        outcome = 'ok'
    else:
        outcome = _RUN_OUTCOMES.get(result['status'], 'ok')
    summary = result['details']
    if head:
        summary = '; '.join(head) + '\n' + summary
    return outcome, summary


def _run_mode(mode):
    """Execute a sync mode, print results, and record the run (not status)."""
    with record_run(None if mode == 'status' else f'cfb-{mode}'):
        result = _dispatch_mode(mode)
        if result is None:
            return
        if mode == 'scores':
            mark_run(*_scores_outcome(result))
        else:
            mark_run(_RUN_OUTCOMES.get(result.get('status'), 'ok'),
                     result.get('details'))

    click.echo(f"\n[cfb sync --mode {mode}]")
    click.echo(result.get('details', str(result)))


def _dispatch_mode(mode):
    if mode == 'setup':
        from games.cfb.services.automation import run_setup
        result = run_setup()
    elif mode == 'spreads':
        from games.cfb.services.automation import run_spread_update
        result = run_spread_update()
    elif mode == 'scores':
        from games.cfb.services.automation import run_scores
        result = run_scores()
    elif mode == 'autopick':
        from games.cfb.services.game_logic import check_and_process_autopicks
        from games.cfb.services.season_state import decided_stand_down
        result = decided_stand_down()
        if result is None:
            results = check_and_process_autopicks()
            result = {
                'status': 'processed' if results else 'skipped',
                'details': '\n'.join(results) if results else 'No auto-picks needed',
            }
    elif mode == 'status':
        from games.cfb.services.automation import run_status
        result = run_status()
    else:
        click.echo(f"Unknown mode: {mode}")
        return None
    return result


@cfb_cli.command('sync')
@click.option('--mode', required=True,
              type=click.Choice(['setup', 'spreads', 'scores', 'autopick', 'status']),
              help='Sync mode to run.')
def sync_cmd(mode):
    """Unified CFB automation CLI -- run weekly tasks by mode."""
    _run_mode(mode)


@cfb_cli.command('setup')
def setup_cmd():
    """Create next week and import games (never activates — ADR-062)."""
    _run_mode('setup')


@cfb_cli.command('scores')
def scores_cmd():
    """Fetch scores, auto-process completed weeks, retry the open."""
    _run_mode('scores')


@cfb_cli.command('spreads')
def spreads_cmd():
    """Open the next week with its lines, or gap-fill the open week."""
    _run_mode('spreads')


@cfb_cli.command('autopick')
def autopick_cmd():
    """Process auto-picks for users who missed the deadline."""
    _run_mode('autopick')


@cfb_cli.command('status')
def status_cmd():
    """Print season summary."""
    _run_mode('status')


@cfb_cli.command('recalc-spreads')
def recalc_spreads_cmd():
    """Recompute every enrollment's cumulative spread from its picks.

    Idempotent operator repair (the 2026-09-01 rule fix: a pick's spread
    counts only once its week deadline passes, and higher is better).
    Prints old -> new per member and commits.
    """
    from games.cfb.services.game_logic import settle_cumulative_spreads

    before = {e.id: (e.cumulative_spread or 0.0) for e in CfbEnrollment.query.all()}
    settled = settle_cumulative_spreads()
    changed = 0
    for enrollment in sorted(settled, key=lambda e: e.get_display_name().lower()):
        old, new = before.get(enrollment.id, 0.0), enrollment.cumulative_spread
        moved = old != new
        changed += moved
        click.echo(f"  {enrollment.get_display_name()}: {old:.1f} -> {new:.1f}"
                   f"{'  (changed)' if moved else ''}")
    click.echo(f"\n[cfb recalc-spreads] {len(settled)} enrollments recalculated, "
               f"{changed} changed")


@cfb_cli.command('repair-week-dates')
@click.option('--week', 'week_number', required=True, type=int,
              help='Regular-season week number to re-derive.')
def repair_week_dates_cmd(week_number):
    """Re-derive one week's start_date/deadline from the season calendar.

    Operator repair for the 2026-09-07 incident: run_setup handed aware
    Chicago datetimes to naive columns and Postgres cast them in its GMT
    session, so Week 2's 11:00 AM CT deadline was stored as 16:00. The model
    now normalizes on assignment; this rewrites a row that was stored before
    that fix. Prints old -> new per column and commits. Idempotent.

    Refuses (exit 1, no write) a playoff or named-round week — those are
    hand-scheduled, and the calendar's rigid Saturday cadence is wrong for
    them — and a completed week, whose dates are history.
    """
    from games.cfb.services.automation import _calculate_week_dates

    week = week_reads.week_by_number(week_number)
    if week is None:
        click.echo(f"[cfb repair-week-dates] no Week {week_number} exists")
        raise SystemExit(1)
    label = week.round_name or f'Week {week_number}'
    if week.is_playoff_week or week.round_name:
        click.echo(f"[cfb repair-week-dates] {label} is hand-scheduled "
                   "(playoff / named round); not rewriting it from the schedule")
        raise SystemExit(1)
    if week.is_complete:
        click.echo(f"[cfb repair-week-dates] {label} is complete; its dates are history")
        raise SystemExit(1)

    start_date, deadline = _calculate_week_dates(week_number)
    changed = 0
    for column, new_value in (('start_date', start_date), ('deadline', deadline)):
        old_value = getattr(week, column)
        setattr(week, column, new_value)  # the model strips the aware value
        new_value = getattr(week, column)
        moved = old_value != new_value
        changed += moved
        click.echo(f"  {column}: {old_value:%Y-%m-%d %H:%M} -> {new_value:%Y-%m-%d %H:%M}"
                   f"{'  (changed)' if moved else ''}")
    db.session.commit()
    click.echo(f"\n[cfb repair-week-dates] {label}: "
               f"{'unchanged' if not changed else f'{changed} column(s) rewritten'}")


@cfb_cli.command('cfp-field')
@click.argument('names', nargs=-1)
@click.option('--dry-run', is_flag=True, help='Validate and print what would change; write nothing.')
@click.option('--force', is_flag=True,
              help='Change the field even though a playoff week already imported its games.')
def cfp_field_cmd(names, dry_run, force):
    """Enter the season's CFP field: 12 team names, seed 1 first.

    With no names, prints the field as it stands. Names are the FBS master
    list's short names (the Manage Teams names; case does not matter). A
    field team outside the pool gets a pool row so it can be picked.
    Refuses (exit 1, no write) once a playoff week has imported its games,
    unless --force: that import already ran under the old field and is not
    redone.
    """
    from games.cfb.services.cfp_field import (
        FieldError,
        cfp_field,
        playoff_week_with_games,
        set_cfp_field,
    )

    season_year = week_reads.current_season()
    if not names:
        current = cfp_field(season_year)
        if not current:
            click.echo(f'[cfb cfp-field] no {season_year} field entered yet')
            return
        click.echo(f'[cfb cfp-field] the {season_year} field:')
        for seed, name in enumerate(current, 1):
            click.echo(f'  {seed:>2}. {name}')
        return

    imported = playoff_week_with_games(season_year)
    if imported is not None and not force and not dry_run:
        click.echo(f'[cfb cfp-field] Week {imported} already imported its games under '
                   'the current field, and changing the field does not redo that '
                   'import. Re-run with --force to change it anyway.')
        raise SystemExit(1)

    try:
        report = set_cfp_field(list(names), season_year, dry_run=dry_run)
    except FieldError as e:
        click.echo(f'[cfb cfp-field] {e}')
        raise SystemExit(1) from None

    verb = 'would be' if dry_run else 'is'
    click.echo(f'[cfb cfp-field] the {season_year} field {verb}:')
    for seed, name in enumerate(report.field, 1):
        click.echo(f'  {seed:>2}. {name}{"  (added to the pool)" if name in report.added else ""}')
    if report.cleared:
        click.echo(f"  no longer seeded: {', '.join(report.cleared)}")
    if dry_run:
        click.echo('\n(dry run: nothing written)')


def register_cfb_cli(app):
    """Register CFB CLI commands with the Flask app."""
    app.cli.add_command(cfb_cli)
