"""The Pay Sheet's board for the club's permanent record (ADR-068).

The registry's ``season_finishes`` seam, the one thing ``flask records close
golf YEAR`` calls: the season's enrollees ranked by the money on their line
(the stored season total, the sheet's own truth), in competition rank (ties
share and gap, ``services/sheet.py::competition_ranks``), the champion(s) at
place 1. A season is closed once it has a schedule and every event on it is
banked (``results_finalized``); until then the seam says what is still open.

Each league is its own board (ADR-075): one close of a golf year writes a
board per league with a line on it, each ranked on its own and tagged with
the league's slug and name (``FinishDraft.division`` / ``division_name``), so
both league champions reign. A league nobody joined that year is skipped and
named.

Like the Docket's seam and unlike Survivor's, the builder takes any year: the
2026 season closes from a box whose configured season is 2027. Handicap's
2026 was imported with an account for every member, so its rows are all
linked.

Pollyanna played 2026 on Splash Sports, which left final standings and nothing
else, so that one board is a frozen file (``ARCHIVED_BOARDS``) with a hand-kept
link map beside it (entry name -> username), the shape Survivor 2025 has. An
entry with no account yet stays a name; add it to the map when they join and
close again with ``--force``.

A re-close keeps the name a member already has on record: the record holds
the name the season knew, and a later rename is the page's to print.
"""
import json
from pathlib import Path

import click

from games.golf.services.leagues import leagues
from games.golf.services.reads import season_enrollments, season_tournaments
from games.golf.services.sheet import competition_ranks
from models.records import FinishDraft, SeasonNotClosed, finishes_for, link_accounts

# The boards played before the league came to the Club: (league slug, season)
# -> its frozen standings. Every other league and season reads its live lines.
ARCHIVED_BOARDS = {
    ('pollyanna', 2026): Path(__file__).resolve().parent.parent / 'data' / 'pollyanna_2026.json',
}


def links_path(archive: Path) -> Path:
    """An archived board's link map: the file beside it."""
    return archive.with_name(f'{archive.stem}_links.json')


def season_finishes(season_year: int) -> list[FinishDraft]:
    tournaments = season_tournaments(season_year)
    if not tournaments:
        raise SeasonNotClosed(f'The Pay Sheet has no schedule for {season_year}')
    open_events = [t for t in tournaments if not t.results_finalized]
    if open_events:
        names = ', '.join(t.name for t in open_events)
        raise SeasonNotClosed(
            f'The Pay Sheet {season_year}: {len(open_events)} of {len(tournaments)} '
            f'events not yet banked ({names})')

    drafts = []
    for league in leagues():
        archive = ARCHIVED_BOARDS.get((league.slug, season_year))
        if archive is not None:
            drafts.extend(_archived_board(league, archive))
            continue
        enrollments = season_enrollments(season_year, league.id)
        if not enrollments:
            # `flask records close` is this seam's only caller
            # (games/registry.py), and the record may not import a game, so
            # the seam itself names the league it leaves off the record.
            click.echo(f'{league.name}: nobody on the sheet in {season_year}, skipped',
                       err=True)
            continue
        drafts.extend(_league_board(league, season_year, enrollments))
    return drafts


def _archived_board(league, archive: Path) -> list[FinishDraft]:
    """A league's board from before the Club, as its frozen file has it."""
    standings = json.loads(archive.read_text(encoding='utf-8'))['standings']
    links = json.loads(links_path(archive).read_text(encoding='utf-8'))
    user_ids = link_accounts(links, {row['name'] for row in standings}, archive.name)
    return [
        FinishDraft(
            user_id=user_ids.get(row['name']),
            name=row['name'],
            place=row['place'],
            outcome='champion' if row['place'] == 1 else None,
            detail=f"${row['winnings']:,}",
            division=league.slug,
            division_name=league.name,
        )
        for row in standings
    ]


def _league_board(league, season_year, enrollments) -> list[FinishDraft]:
    """One league's board: its lines by money, in its own competition rank."""
    recorded = {row.user_id: row.name
                for row in finishes_for('golf', season_year, division=league.slug)}
    lines = sorted(
        enrollments,
        key=lambda e: (-(e.total_points or 0), e.user.get_display_name().casefold()),
    )
    ranks = competition_ranks([e.total_points or 0 for e in lines])
    return [
        FinishDraft(
            user_id=e.user_id,
            name=recorded.get(e.user_id) or e.user.get_display_name(),
            place=rank,
            outcome='champion' if rank == 1 else None,
            detail=f'${e.total_points or 0:,}',
            division=league.slug,
            division_name=league.name,
        )
        for e, (rank, _label) in zip(lines, ranks, strict=True)
    ]
