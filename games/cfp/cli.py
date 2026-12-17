"""CFP Confidence Pool — CLI commands (`flask cfp …`). `sync` is the timer's
(deploy/cfp-sync.*); the other two are its hand-run fallbacks."""
import click
from flask import current_app
from flask.cli import AppGroup

from games.cfp.services import autopilot, gameday, importer
from games.cfp.services.importer import ImportRefused
from games.cfp.services.rounds import ROUNDS
from games.cfp.services.sheet import side_label
from games.cfp.utils import now_naive
from games.docket.services.grading.snapshots import Side
from games.gameday import fetch_scores
from utils.odds_api import OddsApiError
from utils.sync_runs import mark_run, record_run
from utils.time import to_ct

cfp_cli = AppGroup('cfp', help='CFP Confidence Pool commands.')


@cfp_cli.command('sync')
def sync():
    """The morning run: late finals, the next round, its announcement. MAILS
    THE MEMBERS. Exits 1 when something needs a person."""
    with record_run('cfp-sync'):
        report = autopilot.run(now_naive())
        for line in report.done:
            click.echo(line)
        for line in report.waiting:
            click.echo(f'Waiting: {line}')
        for line in report.problems:
            click.secho(f'ERROR: {line}', fg='red', err=True)
        if report.problems:
            mark_run('error', '; '.join(report.problems))
            raise SystemExit(1)
        if report.stood_down:
            click.echo(f'Standing down: {report.stood_down}')
            mark_run('stood_down', report.stood_down)
        elif report.done:
            mark_run('ok', '; '.join(report.done))
        else:
            mark_run('idle', '; '.join(report.waiting) or 'nothing due')


@cfp_cli.command('import-round')
@click.argument('round_number', type=click.IntRange(min(ROUNDS), max(ROUNDS)))
@click.option('--dry-run', is_flag=True, help='Print the board; write nothing.')
def import_round(round_number, dry_run):
    """Post a round's games. The quarterfinals (2) copy the Docket's locked
    lines; the others read the current ones (2 API credits a run)."""
    try:
        games = importer.import_round(round_number, dry_run=dry_run)
    except (ImportRefused, OddsApiError) as exc:
        raise click.ClickException(str(exc)) from exc
    for game in games:
        click.echo(f'{to_ct(game.kickoff):%a %b %-d %-I:%M %p CT}  '
                   f'{game.away_team} @ {game.home_team}: '
                   f'{side_label(game, Side.HOME)} ({game.spread_book}), '
                   f'O/U {game.total_points:g} ({game.total_book})')
    click.echo(f'{len(games)} games, {len(games) * 2} lines. '
               + ('Dry run: nothing written.' if dry_run else 'Posted.'))


@cfp_cli.command('scores')
def scores():
    """Fetch finals now (2 API credits) instead of waiting for the next
    timer. The feed looks back three days."""
    try:
        events = fetch_scores(gameday.SPORT, current_app.config['ODDS_API_KEY'])
        summary = gameday.apply({gameday.SPORT: events})
    except (OddsApiError, RuntimeError) as exc:
        raise click.ClickException(str(exc)) from exc
    for line in summary['finalized']:
        click.echo(f'Final: {line}')
    click.echo(f'{len(summary["finalized"])} new finals.')


def register_cfp_cli(app):
    app.cli.add_command(cfp_cli)
