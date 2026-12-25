"""
The Docket — CLI Commands
=========================
Flask CLI commands namespaced under the ``docket`` AppGroup. These are the
runners for logic that already exists: the two-sport importer (T2), the pure
grading engine + adapter (T4), and the D5 autopick package. The D24 deadline
reminders are the Club Desk's (``flask club desk``, unit deploy/club-remind.*,
ADR-065 step 9); the ``remind`` mode that lived here was retired with the
docket-remind unit. ``--mode setup`` is the Tuesday open, which club-paper
runs inside the Paper since step 5 (docket-setup's unit was retired at step
9); typed by hand it is the Week-1 import and the gap-fill.

``deploy/docket-*.timer`` runs the lines, deadline and scores modes on the D12
cadence. The units pass ``--scheduled``, which turns the two "nothing to do
yet" states (out of season, week not imported) into a clean exit 0 so a red
docket timer keeps meaning something. Typed by hand, without that flag, the
same states refuse loudly. Installing a unit does not enable it (ADR-041):
enable by explicit name.

Season runbook
--------------
**Tue Sep 1, ~06:00 CT — the Week 1 line freeze.** Amended 2026-08-19: the
tables are no longer empty — a preview Week 1 (games + lines, locked at
import) was deliberately imported 2026-08-19 so members could read the board
pre-season. **Locked lines are never overwritten** (the importer's gap-fill
contract), so the real Tuesday numbers land only if the preview week is wiped
first; without the wipe, ``--mode setup`` gap-fills and the two-week-old
preview lines ship as the frozen Week 1 numbers. The wipe (flask shell;
picks are zero pre-season, and the tiebreaker FK must clear before its game
rows can go)::

    from sqlalchemy import delete
    from extensions import db
    from games.docket.models import DocketGame
    from games.docket.services.week_reads import week_by_number
    w = week_by_number(1)
    w.tiebreaker_game_id = None; db.session.flush()
    db.session.execute(delete(DocketGame).where(DocketGame.week_id == w.id))
    db.session.delete(w); db.session.commit()

Then the import is two lines — the tiebreaker designates itself (the
league's 2026-08-22 rule, ``services/tiebreaker_rule.py``: the last game on
the docket, which in Week 1 is SMU @ Florida State on Labor Day)::

    flask docket sync --mode setup      # week 1 + both slates + first-posted lines + the rule's tiebreaker
    flask docket sync --mode status     # verify: games in, lines locked, tiebreaker: SMU Mustangs @ Florida State Seminoles
    flask docket set-tiebreaker 1 "SMU @ Florida State"   # ONLY if status shows NONE or "waiting" (or /docket/admin/week/1/tiebreaker)

**Tue-Fri — gap fill.** Fills markets that weren't posted Tuesday and
refreshes live kickoffs off the free /events endpoint (D19). Also applies the
default-tiebreaker rule when the week has none on file (it waits for the
rule's game to carry a locked total rather than sliding to another game, and
it never moves a designation already on file), and reports a missing or
unsound designation days before it would matter::

    flask docket sync --mode lines

**Sun 12:00 PM CT — the deadline pass.** Freezes each game's kickoff (the D7
substitution-ordering input) and deals the D5 autopick package to every
enrolled player::

    flask docket sync --mode deadline

**Tue ~05:15, then Wed through Mon at 08:00 — scores** (daily through the
December window; /scores looks back at most 3 days, which is why midweek runs
exist; Fri and Sat joined 2026-09-04 so All Sheets shows Thursday's and
Friday's finals the next morning). Writes scores, grades the week as soon
as it is complete, and then mails the weekly record letter for any graded
week that has not had it (``services/record.py``, latched on
``DocketWeek.record_notified``; this run is its only sender)::

    flask docket sync --mode scores

**Hourly — deadline reminders** (D24) are the Club Desk's: three tiers before
the Sunday close (48h/24h/2h), to unfinished sheets only, from
``club-remind.timer`` (``flask club desk``; the 48h and 24h tiers ride
Survivor's Friday and Saturday letters as a footnote). Hourly is safe because
``DocketWeek.last_reminder_tier`` de-dups; the cadence is not what prevents a
double send. Costs no API credits. Rehearse with::

    flask club desk --dry-run --now 2026-09-04T12:00 --anchor docket

**Any time — re-grade.** Idempotent; the fix after a corrected score. A No
Contest ruling made through the admin desk already re-grades its own week
(D14), so this is the manual counterpart, not a required follow-up::

    flask docket recalc          # every past-deadline week
    flask docket recalc 1        # one week

**The admin desk** (`/docket/admin/`, T9) owns the two rulings the sync runs
must never make — throwing a case out (No Contest) and correcting a bad line
pre-deadline (D18, audited) — plus the tiebreaker *override*: the default
designation is rule-derived (the latest-kickoff NFL game = Monday Night
Football, or Sunday night when no Monday game exists; Week 1 = the latest
game on the slate) and applied by the setup/lines runs, which never move a
designation on file; the desk and ``set-tiebreaker`` move it, pre-deadline
only, clearing predictions and mailing the roster. The commands here stay as
the fallback.

Credit budget: /events is free, /odds costs 2 per sport per run (skipped
once a sport's markets are all locked), /scores costs 2 per sport per run.
Every call logs the account's remaining credits via utils/odds_api.py.
"""
import json
from datetime import UTC, datetime

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, or_, select

from extensions import db
from games.docket.models import (
    DocketGame,
    DocketPick,
    DocketTiebreakerPrediction,
    DocketWeekResult,
)
from games.docket.services import edge, week_reads
from games.docket.services.bridge_sheet import set_tiebreaker
from games.docket.services.deadline_pass import (
    DeadlinePassError,
    check_designation,
    run_deadline_pass,
)
from games.docket.services.enrollment import (
    roster_user_ids,
    roster_user_ids_as_of,
)
from games.docket.services.grading.engine import slot_points
from games.docket.services.grading.snapshots import BACKUP_SLOT, Outcome
from games.docket.services.grading_pass import try_grade_week
from games.docket.services.importer import import_week
from games.docket.services.notifications import push_docket_verdicts
from games.docket.services.opener import open_week
from games.docket.services.picks import describe_pick, format_tenths
from games.docket.services.record import run_record_pass
from games.docket.services.scores import sync_scores
from games.docket.services.sheets import _result, _snapshot
from games.docket.services.tiebreaker_rule import default_tiebreaker_game
from games.docket.services.weeks import (
    CT,
    FIRST_NFL_WEEK,
    SEASON_YEAR,
    TOTAL_WEEKS,
    deadline_utc,
    week_number_for,
)
from games.docket.utils import now_utc, to_naive_utc
from models.user import User
from utils.sync_runs import mark_run, record_run

docket_cli = AppGroup('docket', help="The Docket (NFL+CFB pick'em) commands.")

SYNC_MODES = ('setup', 'lines', 'scores', 'deadline', 'status')


def _fail(message):
    """Report an operator-facing refusal and exit non-zero.

    Non-zero matters: the timers alert on it, and `deploy.sh`-style
    "it printed something" is not a success signal.
    """
    click.secho(f'ERROR: {message}', fg='red', err=True)
    mark_run('error', message)
    raise SystemExit(1)


def _no_work(message, scheduled):
    """Disposition for the two states that mean "nothing to do YET".

    The docket season covers 19 of the year's 52 weeks, and its tables are
    empty until the deliberate Week-1 import at the line freeze. Out of
    season, and before that first import, every mode below has genuinely
    nothing to do. That is a refusal worth shouting at a human who just
    typed the command and a non-event for a timer, so the two callers get
    different exit codes for the same condition.

    Timers alone pass --scheduled. Keeping the benign set to exactly these
    two conditions is the point: a red docket timer has to stay rare enough
    to be worth reading, and everything else here still exits non-zero.
    """
    if scheduled:
        click.echo(f'Standing down: {message}')
        mark_run('stood_down', message)
        raise SystemExit(0)
    _fail(message)


def _resolve_week_number(week, scheduled=False):
    """The explicit --week, else the week containing now (pure math, so it
    resolves before the row exists — which is exactly the setup case).

    An out-of-range explicit --week is a typo, not a benign state, so it
    fails loudly even under --scheduled.
    """
    if week is not None:
        if not 1 <= week <= TOTAL_WEEKS:
            _fail(f'week must be 1-{TOTAL_WEEKS}, got {week}')
        return week
    resolved = week_number_for(now_utc())
    if resolved is None:
        _no_work('the current time is outside the docket season '
                 '(pass --week to target one)', scheduled)
    return resolved


def _get_week(week_number):
    return week_reads.week_by_number(week_number)


def _require_week(week_number, scheduled):
    """The week row, or the right disposition when it does not exist yet."""
    week = _get_week(week_number)
    if week is None:
        _no_work(f'no docket week {week_number} yet — run `flask docket sync '
                 f'--mode setup --week {week_number}`', scheduled)
    return week


def _echo_summary(title, summary):
    click.echo(f'\n[{title}]')
    for key, value in summary.items():
        if isinstance(value, list):
            value = ', '.join(str(v) for v in value) or '(none)'
        click.echo(f'  {key}: {value}')


def _report_designation(week, problems=None):
    """Print designation problems; True when the week is sound.

    ``problems`` are the lines ``check_designation`` already produced when
    the caller ran the opener (``OpenResult.problems``); the other callers
    let this compute them.
    """
    if problems is None:
        problems = check_designation(week)
    for problem in problems:
        click.secho(f'  WARNING: {problem}', fg='yellow')
    if problems:
        click.secho(
            '  Fix with: flask docket set-tiebreaker '
            f'{week.week_number} "Away @ Home" (overrides the rule\'s default)',
            fg='yellow')
    return not problems


def _matchup(game):
    return f'{game.away_team} @ {game.home_team}'


def _echo_rule_outcome(week, outcome):
    """One line for what the default-tiebreaker rule did on this run.

    ``kept`` gets a second, yellow line when the rule would name a different
    game today: the designation on file stands (the rule never moves one),
    but an operator reading the journal should see the disagreement.
    """
    status, game, rule_game = (outcome['status'], outcome['game'],
                               outcome['rule_game'])
    if status == 'designated':
        click.secho(f'  tiebreaker: designated by rule — {_matchup(game)} '
                    f'(total {game.total_points})', fg='green')
    elif status == 'kept':
        click.echo(f'  tiebreaker: kept — {_matchup(game)}')
        if rule_game is not None and rule_game.id != game.id:
            click.secho(
                f'  note: the rule now names {_matchup(rule_game)}; the '
                f'designation on file stands (override: '
                f'/docket/admin/week/{week.week_number}/tiebreaker)',
                fg='yellow')
    elif status == 'waiting':
        click.secho(f'  tiebreaker: waiting — {outcome["reason"]}; the next '
                    f'lines run retries', fg='yellow')
    elif status == 'closed':
        click.echo(f'  tiebreaker: docket closed — {outcome["reason"]}')
    else:
        click.secho(f'  tiebreaker: none — {outcome["reason"]}', fg='yellow')


def _check_sync_status(summary, what):
    """Turn a sync summary into an exit code.

    'partial' means one sport failed while the other succeeded — the work
    that landed is kept, but the run did NOT do its job and must exit
    non-zero, or a sport can stay dark for a week with every timer green.
    Called after the useful work, so a failing sport never costs the
    healthy one its result.
    """
    status = summary.get('status')
    if status in ('error', 'partial'):
        _fail(f'{what} {"failed" if status == "error" else "partially failed"}'
              f': {"; ".join(summary.get("errors", []))}')


def _run_import(week_number, force_odds, title):
    """Open the week through the service and print what it did.

    The open itself (import, rule, designation check, announcement) lives in
    ``games/docket/services/opener.py`` since Club Desk step 3; this wrapper
    owns every printed line and the exit code. ``import_week`` is passed by
    this module's own name on purpose: the existing tests patch
    ``games.docket.cli.import_week``, and the injection keeps that seam where
    they patch it.
    """
    result = open_week(week_number, force_odds=force_odds, announce=True,
                       importer=import_week)
    _echo_summary(title, result.summary)
    if result.week is not None:
        _echo_rule_outcome(result.week, result.rule_outcome)
        _report_designation(result.week, result.problems)
    _check_sync_status(result.summary, 'import')


def _grade(week):
    """Grade one closed week and print the outcome.

    The roster as of this week's deadline, never the live one: grading is
    always post-deadline, and a later joiner must not be dealt an autopick
    package for a week they were not enrolled for.
    """
    graded = try_grade_week(
        week.id, user_ids=roster_user_ids_as_of(week.deadline_at))
    if graded['status'] == 'not_ready':
        click.echo(f'  grading: not ready — {graded["reason"]}')
    else:
        click.secho(f'  grading: {graded["graded"]} players graded',
                    fg='green')


def _is_graded(week):
    """ADR-047's marker: run_grading_pass stamps default_error_tenths on
    every grade, roster or no roster — result rows are per user, so an
    empty roster grades to zero rows and a row count would keep paying
    for the catch-up every run."""
    return week.default_error_tenths is not None


def _catch_up_previous_week(week_number, days_from):
    """Sync and grade week N-1 while it is ungraded (no default_error_tenths).

    The mode resolves its week from the clock, so after the Tuesday 06:00 CT
    boundary every run targets the fresh week. Week 1 2026 ended with a
    Monday-night game, and the Tue 05:15 run was the only firing that would
    ever grade it — an hour's lag in the scores feed would have left the
    week ungraded until an operator noticed (D12-eng amendment 2026-09-07).
    Costs 2 credits a sport only while the previous week is ungraded;
    ordinary weeks pay nothing. Its sync status rides the same exit code as
    the current week's, so a dark sport still turns the timer red.
    """
    if week_number <= 1:
        return None
    previous = _get_week(week_number - 1)
    if previous is None or _is_graded(previous):
        return None
    summary = sync_scores(previous.week_number, days_from=days_from)
    _echo_summary(f'docket sync --mode scores (week {previous.week_number}, '
                  'catch-up)', summary)
    if summary.get('status') != 'error':
        # A Monday-night final graded Tuesday must buzz too (PR 4).
        push_docket_verdicts(summary.get('verdict_games') or [])
        _grade(previous)
    return summary


def _send_records():
    """Mail the weekly record for every graded week that has not had it
    (Club Desk step 1). The daily scores run is the ONLY caller: the
    game-day pass sends no mail (ADR-063) and a regrade issues no
    correction. Runs before the sync exit checks so a dark sport never
    withholds a record already earned; a mail outage is reported here and
    left for the next daily run (the latch stays open), never turned into
    the sync's exit code.
    """
    for outcome in run_record_pass():
        line = (f'  record: week {outcome["week_number"]} sent to '
                f'{outcome["sent"]}/{outcome["recipients"]} sheets')
        if outcome['latched']:
            click.secho(line, fg='green')
        else:
            click.secho(f'{line}; not latched', fg='red')


def _run_scores(week_number, days_from):
    summary = sync_scores(week_number, days_from=days_from)
    _echo_summary(f'docket sync --mode scores (week {week_number})', summary)
    if summary.get('status') == 'error':
        # A dark sport must not withhold a record an earlier week already
        # earned: the daily scores run is the only sender (see _send_records).
        _send_records()
        _fail(f'score sync failed: {"; ".join(summary.get("errors", []))}')

    push_docket_verdicts(summary.get('verdict_games') or [])
    _grade(_get_week(week_number))
    previous = _catch_up_previous_week(week_number, days_from)
    _send_records()
    _check_sync_status(summary, 'score sync')
    if previous is not None:
        _check_sync_status(previous, 'previous-week score sync')


def _run_deadline(week_number, force):
    try:
        summary = run_deadline_pass(week_number, force=force)
    except DeadlinePassError as exc:
        _fail(str(exc))
    problems = summary.pop('problems', [])
    _echo_summary(f'docket sync --mode deadline (week {week_number})',
                  summary)
    if problems:
        click.secho('\n  Kickoffs are frozen, but AUTOPICK WAS SKIPPED:',
                    fg='red')
        for problem in problems:
            click.secho(f'    - {problem}', fg='red')
        _fail(
            f'designate the tiebreaker (flask docket set-tiebreaker '
            f'{week_number} "Away @ Home"), then re-run this pass — it is '
            f'idempotent, and picks are already frozen by the deadline')


def _run_status():
    click.echo(f'\n[docket status — season {SEASON_YEAR}]')
    now = to_naive_utc(now_utc())
    current = week_number_for(now_utc())
    click.echo(f'  now (UTC): {now}')
    click.echo(f'  current week: {current if current else "out of season"}')
    click.echo(f'  enrolled players: {len(roster_user_ids())}')

    weeks = week_reads.season_weeks()
    if not weeks:
        click.echo('  no weeks imported yet')
        return
    for week in weeks:
        games = db.session.scalar(select(func.count(DocketGame.id))
                                  .filter_by(week_id=week.id))
        spreads = db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)
            .filter(DocketGame.spread_locked_at.is_not(None)))
        totals = db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)
            .filter(DocketGame.total_locked_at.is_not(None)))
        finals = db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)
            .filter(DocketGame.is_final.is_(True)))
        stamped = db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)
            .filter(DocketGame.kickoff_at_deadline.is_not(None)))
        picks = db.session.scalar(select(func.count(DocketPick.id))
                                  .filter_by(week_id=week.id))
        results = db.session.scalar(select(func.count(DocketWeekResult.id))
                                    .filter_by(week_id=week.id))
        designated = (week.tiebreaker_game.away_team + ' @ '
                      + week.tiebreaker_game.home_team
                      if week.tiebreaker_game else 'NONE')
        click.echo(
            f'  week {week.week_number:>2}: {games:>3} games '
            f'({spreads} spreads, {totals} totals locked, {stamped} frozen, '
            f'{finals} final) | {picks} picks | {results} graded | '
            f'deadline {week.deadline_at} UTC | tiebreaker: {designated}')
        rule_game, reason = default_tiebreaker_game(week)
        click.echo(f'    rule: {_matchup(rule_game) if rule_game else reason}')
        _report_designation(week)


@docket_cli.command('sync')
@click.option('--mode', required=True, type=click.Choice(SYNC_MODES),
              help='Sync mode to run.')
@click.option('--week', type=int, default=None,
              help='Docket week number (default: the week containing now).')
@click.option('--force', is_flag=True,
              help='deadline: run before the deadline (development only).')
@click.option('--force-odds', is_flag=True,
              help='setup/lines: fetch /odds even when every market is locked.')
@click.option('--days-from', type=int, default=3, show_default=True,
              help='scores: lookback window in days (API caps at 3).')
@click.option('--scheduled', is_flag=True,
              help='Timer mode: exit 0 (not 1) when the season has not '
                   'started or the week has not been imported yet.')
def sync_cmd(mode, week, force, force_odds, days_from, scheduled):
    """Unified Docket automation CLI — run weekly tasks by mode."""
    if mode == 'status':
        _run_status()
        return
    with record_run(f'docket-{mode}'):
        _sync(mode, week, force, force_odds, days_from, scheduled)


def _sync(mode, week, force, force_odds, days_from, scheduled):
    week_number = _resolve_week_number(week, scheduled)
    if mode == 'setup':
        # No _require_week: setup is the mode that creates it.
        _run_import(week_number, force_odds,
                    f'docket sync --mode setup (week {week_number})')
    elif mode == 'lines':
        _require_week(week_number, scheduled)
        _run_import(week_number, force_odds,
                    f'docket sync --mode lines (week {week_number})')
    elif mode == 'scores':
        _require_week(week_number, scheduled)
        _run_scores(week_number, days_from)
    elif mode == 'deadline':
        _require_week(week_number, scheduled)
        _run_deadline(week_number, force)
    mark_run('ok', f'week {week_number}')


@docket_cli.command('recalc')
@click.argument('week', type=int, required=False)
def recalc_cmd(week):
    """Re-grade WEEK (or every past-deadline week) idempotently.

    The population is each week's roster AS OF ITS DEADLINE, per the grading
    pass's contract: a player who submitted nothing still gets a week result
    (0 points, 0 wins, the week's default tiebreaker error) rather than being
    skipped, but a player who joined afterwards is not back-graded into a week
    they never played. Without that, a full recalc would hand a late joiner
    eight autopicks per past week and their season total would depend on
    whether this command was ever run. ``is_dropped`` is derived by the season
    pass and is left alone.
    """
    if week is not None:
        target = _get_week(week)
        if target is None:
            _fail(f'no docket week {week}')
        weeks = [target]
    else:
        now = to_naive_utc(now_utc())
        weeks = [w for w in week_reads.season_weeks() if w.deadline_at <= now]
        if not weeks:
            click.echo('No week has reached its deadline yet.')
            return

    # The live roster is context, not the population: each week grades the
    # roster as of its own deadline, so print that per week rather than one
    # season-wide number a historical recalc would overstate.
    click.echo(f'\n[docket recalc] {len(roster_user_ids())} enrolled today; '
               f'each week grades its roster as of its deadline')
    for target in weeks:
        roster = roster_user_ids_as_of(target.deadline_at)
        result = try_grade_week(target.id, user_ids=roster)
        if result['status'] == 'not_ready':
            click.echo(f'  week {target.week_number}: not ready — '
                       f'{result["reason"]}')
        else:
            click.secho(f'  week {target.week_number}: '
                        f'{result["graded"]} players graded', fg='green')


@docket_cli.command('set-tiebreaker')
@click.argument('week', type=int)
@click.argument('matchup')
def set_tiebreaker_cmd(week, matchup):
    """Designate WEEK's tiebreaker game from an 'Away @ Home' MATCHUP.

    The override of the rule-derived default (services/tiebreaker_rule.py,
    applied by the setup/lines runs) and the fallback for T9's admin screen at
    /docket/admin/week/N/tiebreaker; all three write through the same
    service, so the rules cannot drift. Only the 'Away @ Home' matching lives
    here. Designation must satisfy the Grading
    Clarifications contract — a locked whole-tenth O/U total and a kickoff at
    or after the deadline — and is pre-deadline only. An unsound designation
    rolls back rather than sticking.
    """
    target = _get_week(week)
    if target is None:
        _fail(f'no docket week {week}')
    try:
        game = set_tiebreaker(target, matchup)
    except ValueError as exc:
        _fail(str(exc))
    click.secho(f'Week {week} tiebreaker: {game.away_team} @ {game.home_team} '
                f'(total {game.total_points})', fg='green')
    if not _report_designation(target):
        _fail('the designated game does not satisfy the designation contract')


@docket_cli.command('repair-deadline')
@click.argument('week', type=int, required=False)
def repair_deadline_cmd(week):
    """Re-derive deadline_at for WEEK (or every not-yet-closed week) from the
    current week math.

    The 2026-09-09 move of the weekly deadline (Sat 11:00 AM CT -> Sun 12:00
    PM CT) only changes NEW week creation; a week already imported under the
    old rule keeps its stored deadline. This backfills those. Idempotent, and
    it refuses to move a deadline that has already passed: a graded week's
    deadline is historical (roster_user_ids_as_of and every past grade read
    it), so only a week whose deadline is still in the future is repaired.
    The write goes through the ORM with a naive-UTC value (games/docket/
    utils.to_naive_utc), never a Core update, so the Postgres aware-cast
    gotcha cannot bite.
    """
    now = to_naive_utc(now_utc())
    if week is not None:
        target = _get_week(week)
        if target is None:
            _fail(f'no docket week {week}')
        weeks = [target]
    else:
        weeks = week_reads.season_weeks()
        if not weeks:
            click.echo('No docket weeks exist yet.')
            return

    changed = 0
    for target in weeks:
        correct = to_naive_utc(deadline_utc(target.week_number))
        if target.deadline_at == correct:
            click.echo(f'  week {target.week_number}: already correct '
                       f'({correct} UTC)')
            continue
        if target.deadline_at <= now:
            click.secho(f'  week {target.week_number}: SKIP — its deadline '
                        f'({target.deadline_at} UTC) has already passed; '
                        f'not moving a historical deadline', fg='yellow')
            continue
        old = target.deadline_at
        target.deadline_at = correct
        changed += 1
        click.secho(f'  week {target.week_number}: {old} -> {correct} UTC',
                    fg='green')
    if changed:
        db.session.commit()
    click.echo(f'\n[docket repair-deadline] {changed} week(s) updated.')


def _aware_utc(dt):
    """A stored naive-UTC column value as aware UTC (for display/compare)."""
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _parse_submit_time(raw):
    try:
        dt = datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        _fail(f'--submit-time must be ISO 8601, got {raw!r}')
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _fmt_edge_row(row, deadline, index=None):
    pre = f'  {index:>2}. ' if index is not None else '      '
    keys = (' *crosses ' + '/'.join(map(str, row['key_cross'])) + '*'
            if row['key_cross'] else '')
    if row['market'] == 'spread':
        frozen, current = f"{row['frozen']:+g}", f"{row['current']:+.1f}"
    else:
        frozen, current = f"{row['frozen']:g}", f"{row['current']:.1f}"
    lo, hi = row['range']
    books = (f"{row['n_books']} books {lo:g}" if lo == hi
             else f"{row['n_books']} books {lo:g}..{hi:g}")
    if row['model'] is not None:
        current += (f" sva {row['model']:+.1f}" if row['market'] == 'spread'
                    else f" sva {row['model']:.1f}")
    lock = ''
    if (row['kickoff'] is not None and deadline is not None
            and row['kickoff'] < deadline):
        lock = f'  (locks {row["kickoff"]:%a %H:%M} UTC)'
    return (f'{pre}{row["prob"] * 100:5.1f}%  {row["sport"]} '
            f'{row["side"]:<26} [{row["market"]}]  frozen {frozen} -> mkt '
            f'{current:<6} (move {row["move"]:+.1f}){keys}{lock}\n'
            f'        {row["matchup"]}  [{books}]')


def _resolve_member(ident):
    """The member ``--user`` names: a username or an email, any case."""
    needle = ident.strip().lower()
    if not needle:
        _fail('--user needs a username or email')
    user = db.session.scalars(
        select(User).where(or_(func.lower(User.username) == needle,
                               func.lower(User.email) == needle))).first()
    if user is None:
        _fail(f'--user {ident!r}: no member with that username or email')
    return user


_RESULT_MARK = {'win': 'W', 'loss': 'L', 'push': 'P'}


def _member_sheet(user, week, games_by_id, rows, submit, deadline):
    """The member's picks split for the planner: (held, current).

    ``current`` is the picks they can still change, each priced at its
    frozen line (``prob``; a market's other side is worth 1 - prob).
    ``held`` is the rest: the game started, is final, the deadline passed, or
    there is no current line to price an alternative against, so the plan
    builds around them. A graded held pick carries ``points`` (sheets'
    _result, the rule All Sheets shows; the headliner doubles; the reserve
    never scores here); one on a case thrown out carries ``no_contest``.
    Every pick gets a printable ``status``."""
    picks = db.session.scalars(
        select(DocketPick).filter_by(user_id=user.id, week_id=week.id)
        .order_by(DocketPick.slot)).all()
    by_market = {(r['game_id'], r['market']): r for r in rows}
    held, current = [], []
    for pick in picks:
        game = games_by_id[pick.game_id]
        entry = {
            'game_id': pick.game_id, 'market': pick.market,
            'side': pick.side, 'slot': pick.slot, 'is_best': pick.is_best,
            'label': describe_pick(pick), 'matchup': _matchup(game),
            'kickoff': _aware_utc(game.kickoff), 'prob': None,
            'points': None, 'no_contest': False,
        }
        row = by_market.get((pick.game_id, pick.market))
        pickable = edge.is_pickable(game, submit, deadline)
        if pickable and row is not None:
            entry['prob'] = (row['prob'] if row['side_key'] == pick.side
                             else 1.0 - row['prob'])
            entry['status'] = f'open {entry["prob"] * 100:.1f}%'
            current.append(entry)
            continue
        result = _result(pick, game, _snapshot(game))
        if result in _RESULT_MARK and pick.slot == BACKUP_SLOT:
            entry['status'] = f'{_RESULT_MARK[result]} (reserve)'
        elif result in _RESULT_MARK:
            entry['points'] = slot_points(Outcome(result), pick.is_best)
            entry['status'] = f'{_RESULT_MARK[result]} +{entry["points"]:.1f}'
        elif result == 'no_contest':
            entry['no_contest'] = True
            entry['status'] = 'no contest'
        elif entry['kickoff'] <= submit:
            entry['status'] = 'live'
        elif pickable:
            entry['status'] = 'open, no line'
        else:
            entry['status'] = 'closed'
        held.append(entry)
    return held, current


def _ct(dt):
    """'Sat 1:00 PM CT' for an aware UTC kickoff."""
    local = dt.astimezone(CT)
    return f'{local:%a} {local.hour % 12 or 12}:{local:%M %p} CT'


def _fmt_member_pick(pick):
    slot = 'R' if pick['slot'] == BACKUP_SLOT else str(pick['slot'])
    tag = '  HEADLINER (x2)' if pick['is_best'] else ''
    return (f'    {slot:>2}. {pick["label"]:<30} {pick["status"]:<15} '
            f'{pick["matchup"]}{tag}')


_CHANGE_VERB = {'remove': 'Remove', 'flip': 'Flip to', 'reserve': 'Reserve',
                'add': 'Add', 'headliner': 'Headliner'}


def _fmt_change(change):
    prob = f'  {change["prob"] * 100:.1f}%' if change['prob'] is not None else ''
    was = ''
    if change['was']:
        was = (f'  (was {change["was"]})' if change['action'] != 'reserve'
               else f'  (replaces {change["was"]})')
    return (f'    {_CHANGE_VERB[change["action"]]:<10} {change["label"]:<30}'
            f'{prob}  {change["matchup"]}, locks {_ct(change["kickoff"])}{was}')


def _echo_member_plan(plan, current, deadline, top):
    """The plan around the member's held picks, the edits that get there,
    and where the sheet stands."""
    click.echo(f'\n  Recommended sheet around your {len(plan["locked"])} '
               f'held pick(s) (top {top} by expected points):')
    for pick in plan['locked']:
        tag = '  <<< HEADLINER (x2)' if pick['is_best'] else ''
        click.echo(f'   held {pick["label"]:<30} {pick["status"]:<15} '
                   f'{pick["matchup"]}{tag}')
    for i, row in enumerate(plan['open'], len(plan['locked']) + 1):
        tag = ('  <<< HEADLINER (x2)'
               if row is plan['headliner'] else '')
        click.echo(_fmt_edge_row(row, deadline, index=i) + tag)
    if plan['reserve'] is not None:
        reserve = plan['reserve']
        if plan['reserve_locked']:
            click.echo(f'   held {reserve["label"]:<30} {reserve["status"]:<15} '
                       f'{reserve["matchup"]}  (reserve, slot 9)')
        else:
            click.echo(_fmt_edge_row(reserve, deadline, index=9)
                       + '  (reserve, slot 9)')

    changes = edge.sheet_changes(current, plan)
    edits = [c for c in changes if c['action'] != 'keep']
    click.echo('\n  Changes to make (in this order):')
    if not edits:
        click.echo('    none: your sheet already matches the plan')
    for change in edits:
        click.echo(_fmt_change(change))
    keeps = [c['label'] for c in changes if c['action'] == 'keep']
    if keeps:
        click.echo(f'    Keep       {", ".join(keeps)}')

    outlook = edge.sheet_outlook(plan)
    thrown_out = (f', {outlook["no_contest"]} thrown out (No Contest)'
                  if outlook['no_contest'] else '')
    click.secho(f'\n  Banked {outlook["banked"]:.1f} from {outlook["graded"]} '
                f'graded pick(s), {outlook["pending"]} not graded yet'
                f'{thrown_out}; open picks {outlook["open_ev"]:.2f}; '
                f'projected {outlook["projected"]:.2f} / 9.0', fg='green')


EDGE_SNAPSHOT_TAG = 'EDGE_SNAPSHOT'


def _echo_edge_snapshot(week_number, submit, captured, weight, games, consensus,
                        proj, errors, member, sheet, plan):
    """The run as one tagged JSON line (``edge --snapshot``)."""
    def pick(p):
        return {k: p.get(k) for k in ('game_id', 'market', 'side', 'side_key',
                                      'slot', 'is_best', 'label', 'prob',
                                      'points', 'status')}

    changes = (edge.sheet_changes([p for p in sheet if p['open']], plan)
               if member is not None else [])
    click.echo(EDGE_SNAPSHOT_TAG + ' ' + json.dumps({
        'version': 1, 'week': week_number,
        'run_at': datetime.now(UTC).isoformat(),
        'submit_time': submit.isoformat(),
        'projections_captured_at': captured,
        'weight': weight if proj is not None else None,
        'fetch_errors': errors,
        'games': edge.snapshot(games, consensus, proj, weight),
        'sheet': [{**pick(p), 'open': p['open']} for p in sheet],
        'plan': {
            'open': [pick(r) for r in plan['open']],
            'headliner': pick(plan['headliner']) if plan['headliner'] else None,
            'reserve': pick(plan['reserve']) if plan['reserve'] else None,
        },
        'changes': [{k: c[k] for k in ('action', 'label', 'matchup', 'prob', 'was')}
                    for c in changes],
    }, separators=(',', ':')))


@docket_cli.command('edge')
@click.option('--week', type=int, default=None,
              help='Docket week to analyze (default: the week containing now).')
@click.option('--submit-time', 'submit_time', default=None, metavar='ISO',
              help='Instant you would lock picks; a game kicked off by then is '
                   'shown but flagged unpickable (default: now).')
@click.option('--top', type=click.IntRange(min=1, max=9), default=9,
              show_default=True,
              help='Best sides to recommend (a full sheet is 8 scoring + 1 '
                   'reserve).')
@click.option('--projections', type=click.File('r'), default=None,
              metavar='FILE',
              help='NFL team-score projections to blend into the market '
                   '(JSON {"nfl_week": N, "team_points": {...}}; "-" reads '
                   'stdin, so a private capture can be piped in over ssh).')
@click.option('--sva-weight', 'sva_weight', type=click.FloatRange(0, 1),
              default=edge.SVA_WEIGHT, show_default=True,
              help='Weight of the projections against the market line.')
@click.option('--user', 'user_ident', default=None, metavar='NAME|EMAIL',
              help="Read this member's sheet: show it graded, plan the "
                   'open slots around the picks already locked, and list '
                   'the changes to make.')
@click.option('--snapshot', is_flag=True,
              help=f'Also print one "{EDGE_SNAPSHOT_TAG}" JSON line with '
                   "everything the run saw (every book's lines, frozen lines, "
                   'both probabilities, the sheet and its changes), for the '
                   'caller to save.')
def edge_cmd(week, submit_time, top, projections, sva_weight, user_ident,
             snapshot):
    """Rank this week's FROZEN lines by how far the market has moved off them.

    Every Docket pick grades against Tuesday's frozen number. This compares
    each frozen line to the current market (median point across ten books
    incl. Pinnacle), blended for NFL games with --projections when given, and
    scores each still-pickable side by its cover probability at the frozen
    number (== expected points for the slot: win 1.0 / push 0.5 / loss 0.0,
    headliner doubled; NFL spreads on the key-number margin model). Prints
    the most-vulnerable frozen lines, the top recommended sheet with a
    headliner, and a tiebreaker number. With --user, the plan keeps that
    member's locked picks (and a locked headliner or reserve) and fills only
    the open slots, then lists the edits that get their sheet there.

    Read-only. Spends 2 Odds API credits per sport on the /odds fetch, from
    DOCKET_EDGE_ODDS_API_KEY when set (else the club's ODDS_API_KEY).
    """
    week_number = _resolve_week_number(week)
    wk = _require_week(week_number, scheduled=False)
    member = _resolve_member(user_ident) if user_ident is not None else None

    api_key = (current_app.config.get('DOCKET_EDGE_ODDS_API_KEY')
               or current_app.config.get('ODDS_API_KEY'))
    if not api_key:
        _fail('neither DOCKET_EDGE_ODDS_API_KEY nor ODDS_API_KEY is configured')
    key_name = ('DOCKET_EDGE_ODDS_API_KEY'
                if current_app.config.get('DOCKET_EDGE_ODDS_API_KEY')
                else 'ODDS_API_KEY')

    submit = (_parse_submit_time(submit_time) if submit_time
              else edge.default_submit_time())

    proj = captured = None
    if projections is not None:
        if week_number < FIRST_NFL_WEEK:
            _fail(f'docket week {week_number} has no NFL games to project')
        nfl_week = week_number - FIRST_NFL_WEEK + 1
        try:
            data = json.load(projections)
            proj = edge.parse_projections(data, nfl_week)
        except ValueError as exc:  # a JSON decode error is a ValueError too
            _fail(f'--projections: {exc}')
        captured = data.get('captured_at')

    games = db.session.scalars(
        select(DocketGame).filter_by(week_id=wk.id)
        .order_by(DocketGame.kickoff)).all()
    if not games:
        _fail(f'docket week {week_number} has no games imported yet')

    sports = sorted({g.sport for g in games})
    consensus, errors, remaining = edge.fetch_current_lines(api_key, sports)
    for err in errors:
        click.secho(f'  WARNING: {err}', fg='yellow')

    deadline = _aware_utc(wk.deadline_at)
    rows, unmatched = edge.analyze(games, consensus, submit, deadline,
                                   proj, sva_weight)
    pickable = [r for r in rows if r['pickable']]

    click.echo(f'\n[docket edge — week {week_number}]')
    click.echo(f'  submit-time: {submit.isoformat()}')
    click.echo(f'  deadline:    {deadline} (UTC)')
    click.echo(f'  games: {len(games)}   sports: {", ".join(sports)}   '
               f'unmatched: {len(unmatched)}   pickable sides: {len(pickable)}')
    click.echo(f'  credits:     {remaining} left on {key_name}')
    if proj is not None:
        click.echo(f'  projections: NFL week {week_number - FIRST_NFL_WEEK + 1},'
                   f' weight {sva_weight:.0%} (captured {captured})')
        for game in games:
            if (game.sport == edge.NFL
                    and edge.model_lines(game, proj) is None):
                click.secho(f'  WARNING: no projection for {_matchup(game)} '
                            f'— market only', fg='yellow')

    if member is not None:
        held, current = _member_sheet(member, wk, {g.id: g for g in games},
                                      rows, submit, deadline)
        click.echo(f'\n  Your sheet ({member.username}):')
        for pick in sorted(held + current, key=lambda p: p['slot']):
            click.echo(_fmt_member_pick(pick))
        if not held and not current:
            click.echo('    no picks yet')

    if snapshot:
        sheet = ([{**p, 'open': False} for p in held]
                 + [{**p, 'open': True} for p in current]
                 if member is not None else [])
        _echo_edge_snapshot(
            week_number, submit, captured, sva_weight, games, consensus, proj,
            errors, member, sheet,
            edge.plan_sheet(pickable, held if member is not None else (), top))

    if not pickable:
        if errors:
            _fail('no pickable sides and the current-line fetch failed')
        click.secho('  no pickable sides — every game has started or lacks a '
                    'current line', fg='yellow')
        if member is not None:
            # nothing left to change, but where the sheet stands still reads
            _echo_member_plan(edge.plan_sheet(pickable, held, top), current,
                              deadline, top)
        return

    click.echo('\n  Most vulnerable frozen lines (biggest favorable drift):')
    for row in sorted(pickable, key=lambda r: abs(r['move']), reverse=True)[:10]:
        click.echo(_fmt_edge_row(row, deadline))

    if member is not None:
        _echo_member_plan(edge.plan_sheet(pickable, held, top), current,
                          deadline, top)
    else:
        click.echo(f'\n  Recommended sheet (top {top} by expected points):')
        sheet = edge.build_sheet(pickable, top)
        for i, row in enumerate(sheet, 1):
            tag = ''
            if i == 1:
                tag = '  <<< HEADLINER (x2)'
            elif i == 9:
                tag = '  (reserve — slot 9)'
            click.echo(_fmt_edge_row(row, deadline, index=i) + tag)

        click.secho(f'\n  Expected points: {edge.expected_points(sheet):.2f}'
                    ' / 9.0', fg='green')

    tb_game, tb_total = edge.tiebreaker_total(wk, games, consensus, proj,
                                              sva_weight)
    if tb_game is not None and tb_total is not None:
        yours = ''
        if member is not None:
            pred = db.session.scalars(
                select(DocketTiebreakerPrediction).filter_by(
                    user_id=member.id, week_id=wk.id)).first()
            yours = (f'  (yours: {format_tenths(pred.prediction_tenths)})'
                     if pred is not None else '  (yours: none on file)')
        click.echo(f'  Tiebreaker ({_matchup(tb_game)}): predict '
                   f'{tb_total:.1f}{yours}')

    if unmatched:
        click.echo('\n  Unmatched games (no current line — excluded):')
        for game in unmatched:
            click.echo(f'    {edge.SPORT_LABEL[game.sport]} {_matchup(game)} '
                       f'(final={game.is_final})')


def register_docket_cli(app):
    """Register The Docket's CLI commands with the Flask app."""
    app.cli.add_command(docket_cli)
