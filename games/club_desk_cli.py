"""
`flask club desk` / `flask club paper` — the Club Desk's two passes (ADR-065)
===========================================================================
Runners for games/club_desk.py. Rollout state lives on the unit's
``ExecStart`` line, never in ``.env``: ``--anchor`` names the games the
desk may lead for, ``--ride`` the slots (F, S, D) that may carry a rider.

``--dry-run`` composes everything, prints what would go and what would
latch, and sends nothing and writes nothing. ``--now ISO`` is the one clock
the run reads (naive means America/Chicago), which is what makes a dry run
at a stated instant truthful in production, where the ``*_FAKE_NOW`` seams
are off. ``--scheduled`` is the TIMER-ONLY flag: out of season and
week-not-imported become a logged exit 0; nothing else is softened.
"""
from datetime import UTC, datetime

import click
from flask.cli import AppGroup

from utils.sync_runs import mark_run, record_run
from utils.time import PLATFORM_TZ

club_cli = AppGroup('club', help='The Club Desk: cross-game member mail.')


def _parse_now(raw):
    if raw is None:
        return datetime.now(UTC)
    try:
        parsed = datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        click.secho(f'ERROR: --now must be ISO 8601, got {raw!r}', fg='red',
                    err=True)
        raise SystemExit(1) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=PLATFORM_TZ)
    return parsed.astimezone(UTC)


def _csv(raw):
    return tuple(part.strip() for part in raw.split(',') if part.strip())


def _echo_now(now):
    click.echo(f'  now: {now.isoformat()} '
               f'({now.astimezone(PLATFORM_TZ):%a %b %-d %-I:%M %p} CT)')


def _who(user, dry_run):
    """The address only under ``--dry-run``, read at a terminal; a live run
    writes to the journal, which names members by id like the warnings do."""
    return f'<{user.email}>' if dry_run else f'#{user.id}'


def _echo_letters(composed, dry_run):
    for item in composed:
        user = item.user
        rider = f' + rider {item.rider}' if item.rider else ''
        click.echo(f'  -> {user.get_display_name()} {_who(user, dry_run)}: '
                   f'"{item.letter.subject}" [{item.anchor}{rider}]')


def _echo_receipts(receipts, dry_run):
    for item in receipts:
        user = item.user
        click.echo(f'  receipt -> {user.get_display_name()} '
                   f'{_who(user, dry_run)}: "{item.letter.subject}" '
                   f'[{item.consumer.slug}]')


@club_cli.command('desk')
@click.option('--dry-run', is_flag=True,
              help='Compose and print; send nothing, write nothing.')
@click.option('--now', 'now_raw', default=None, metavar='ISO',
              help='The instant to run at (naive = America/Chicago). '
                   'Default: the real clock.')
@click.option('--anchor', 'anchors', default='cfb,docket,cfp', show_default=True,
              help='Games the desk may lead for (comma-separated slugs).')
@click.option('--ride', 'rides', default='', show_default=True,
              help='Slots that may carry a rider: F, S (comma-separated).')
@click.option('--scheduled', is_flag=True,
              help='Timer mode: exit 0 when nothing named has a week.')
def desk_cmd(dry_run, now_raw, anchors, rides, scheduled):
    """One firing of the reminder desk."""
    with record_run(None if dry_run else 'club-remind'):
        _desk(dry_run, now_raw, anchors, rides, scheduled)


def _desk(dry_run, now_raw, anchors, rides, scheduled):
    from games.club_desk import ANCHOR_SLUGS, SLOTS, run_desk

    now = _parse_now(now_raw)
    anchor_slugs, ride_slots = _csv(anchors), _csv(rides)
    # Both flags live on a unit's ExecStart line: a typo there must fail
    # the run, not quietly drop the game it misnamed.
    unknown = [s for s in anchor_slugs if s not in ANCHOR_SLUGS]
    if unknown:
        click.secho(f'ERROR: unknown game(s) {unknown}; known: '
                    f'{", ".join(ANCHOR_SLUGS)}', fg='red', err=True)
        raise SystemExit(1)
    bad = [s for s in ride_slots if s not in SLOTS]
    if bad:
        click.secho(f'ERROR: unknown slot(s) {bad}; known: '
                    f'{", ".join(SLOTS)}', fg='red', err=True)
        raise SystemExit(1)

    click.echo(f'\n[club desk{" (dry run)" if dry_run else ""}]')
    _echo_now(now)
    click.echo(f'  anchor: {", ".join(anchor_slugs)}   '
               f'ride: {", ".join(ride_slots) or "(none)"}')
    run = run_desk(now, anchors=anchor_slugs, rides=ride_slots,
                   dry_run=dry_run, scheduled=scheduled)

    for slug, why in run.skipped.items():
        click.echo(f'  {slug}: {why}')
    if not run.anchors and run.exit_code:
        message = ('nothing to do: no game named in --anchor has a week '
                   '(out of season or not imported)')
        click.secho(f'ERROR: {message}', fg='red', err=True)
        mark_run('error', message)
        raise SystemExit(1)
    if not run.anchors:
        click.echo('  no tier is due right now')
    for anchor in run.anchors:
        rider = (f' + rider {anchor.rider.consumer.slug}/{anchor.rider.tier}'
                 if anchor.rider else '')
        click.echo(f'  anchor: {anchor.consumer.slug}/{anchor.tier} '
                   f'(slot {anchor.slot or "-"}, deadline '
                   f'{anchor.deadline.astimezone(PLATFORM_TZ):%a %-I:%M %p} CT)'
                   f'{rider}')
    _echo_letters(run.composed, dry_run)
    _echo_receipts(run.receipts, dry_run)
    for error in run.errors:
        click.secho(f'  ERROR: {error}', fg='red', err=True)
    if dry_run:
        latch = ', '.join(f'{k}={v}' for k, v in run.latched.items()) or 'nothing'
        click.echo(f'  would send {len(run.composed)} letter(s) and '
                   f'{len(run.receipts)} receipt(s); would latch: {latch}')
        return
    receipts = sum(run.delivered_receipts.values())
    click.echo(f'  delivered: {run.delivered or "nothing"}; receipts: '
               f'{receipts}; latched: {run.latched or "nothing"}')
    if not run.anchors and not receipts:
        if all(slug in run.skipped for slug in anchor_slugs):
            mark_run('stood_down', '; '.join(
                f'{slug}: {why}' for slug, why in run.skipped.items()))
        else:
            mark_run('idle', 'no tier is due')
        return
    anchors_line = (', '.join(f'{a.consumer.slug}/{a.tier}'
                              for a in run.anchors) or 'no tier due')
    if run.exit_code:
        click.secho('ERROR: an active reminder tier reached nobody',
                    fg='red', err=True)
        mark_run('error', f'{anchors_line}: an active reminder tier reached nobody')
        raise SystemExit(run.exit_code)
    mark_run('ok', f'{anchors_line}: {len(run.composed)} letter(s), '
                   f'{receipts} receipt(s)')


@club_cli.command('paper')
@click.option('--dry-run', is_flag=True,
              help='Compose from whatever is open now and print; open '
                   'nothing, send nothing, write nothing.')
@click.option('--now', 'now_raw', default=None, metavar='ISO',
              help='The instant to run at (naive = America/Chicago).')
@click.option('--scheduled', is_flag=True,
              help='Timer mode: exit 0 when nothing is open.')
def paper_cmd(dry_run, now_raw, scheduled):
    """The Tuesday Paper: open both games, then one letter per member."""
    with record_run(None if dry_run else 'club-paper'):
        _paper(dry_run, now_raw, scheduled)


def _paper(dry_run, now_raw, scheduled):
    from games.club_desk import run_paper

    now = _parse_now(now_raw)
    click.echo(f'\n[club paper{" (dry run)" if dry_run else ""}]')
    _echo_now(now)
    run = run_paper(now, dry_run=dry_run, scheduled=scheduled)

    for error in run.errors:
        click.secho(f'  ERROR: {error}', fg='red', err=True)
    if not run.opened:
        if run.exit_code:
            click.secho('ERROR: nothing is open', fg='red', err=True)
            mark_run('error', '; '.join(run.errors) or 'nothing is open')
            raise SystemExit(1)
        click.echo('  nothing is open right now')
        if run.errors:
            mark_run('error', '; '.join(run.errors))
        else:
            mark_run('stood_down', 'nothing is open')
        return
    for slug, week in run.opened.items():
        note = ' (already announced)' if run.announced.get(slug) else ''
        click.echo(f'  open: {slug} week {week.week_number}{note}')
    if run.record_week is not None:
        graded = run.record_week.default_error_tenths is not None
        if run.record_was_sent:
            sent = ', already sent'
        elif 'docket-record' in run.latched:
            sent = ', carried in this Paper'
        else:
            sent = ''
        click.echo(f'  record: docket week {run.record_week.week_number} '
                   f'({"graded" if graded else "not graded yet"}{sent})')
    for item in run.composed:
        user = item.user
        click.echo(f'  -> {user.get_display_name()} {_who(user, dry_run)}: '
                   f'"{item.letter.subject}" [{", ".join(item.games)}]')
    if dry_run:
        click.echo(f'  would send {len(run.composed)} letter(s)')
        return
    click.echo(f'  delivered sections: {run.delivered or "nothing"}; '
               f'latched: {run.latched or "nothing"}')
    opened = ', '.join(f'{slug} week {week.week_number}'
                       for slug, week in run.opened.items())
    if run.exit_code:
        mark_run('error', f'{opened}: {"; ".join(run.errors) or "a send failed"}')
        raise SystemExit(run.exit_code)
    mark_run('ok', f'{opened}: {len(run.composed)} letter(s)')


def register_club_cli(app):
    """Register the Club Desk commands with the Flask app."""
    app.cli.add_command(club_cli)
