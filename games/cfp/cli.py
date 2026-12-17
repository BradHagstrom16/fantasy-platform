"""CFP Confidence Pool — CLI commands (`flask cfp …`). Hand-run only: the
scores arrive on the shared `flask scores game-day` timer."""
import click
from flask import current_app
from flask.cli import AppGroup

from games.cfp.services import gameday, importer
from games.cfp.services.importer import ImportRefused
from games.cfp.services.rounds import ROUNDS
from games.cfp.services.sheet import side_label
from games.docket.services.grading.snapshots import Side
from games.gameday import fetch_scores
from utils.odds_api import OddsApiError
from utils.time import to_ct

cfp_cli = AppGroup('cfp', help='CFP Confidence Pool commands.')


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
    """Fetch finals now (2 API credits). The fallback when the game-day
    timer missed one: the feed looks back three days."""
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
