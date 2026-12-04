"""The season's College Football Playoff field (12 teams, seeds 1-12).

The commissioner enters it after Selection Day with ``flask cfb cfp-field``
(games/cfb/cli.py). It lives on the team rows: ``CfbTeam.cfp_seed`` marks
each field team in the season's pool, so the field is the season's seeded
rows in seed order. A field team outside the pool gets a pool row when the
field is entered, because a pick needs a team row and the CFP reset makes
every one of the 12 pickable.

Two readers: a playoff week's game import keeps only games between two
field teams (bowl games never reach a CFP board), and the player card's
CFP board lists the field.
"""
import difflib
from dataclasses import dataclass, field

from extensions import db
from games.cfb.constants import FBS_MASTER_TEAMS, TEAM_CONFERENCES
from games.cfb.models import CfbGame, CfbTeam, CfbWeek
from games.cfb.services import weeks as week_reads

FIELD_SIZE = 12

_MASTER_SHORT_NAMES = [short for short, *_ in FBS_MASTER_TEAMS]
_BY_FOLDED = {name.casefold(): name for name in _MASTER_SHORT_NAMES}


class FieldError(ValueError):
    """An entry the field cannot take; the message says what to fix."""


@dataclass
class FieldReport:
    season_year: int
    field: list[str]
    added: list[str] = field(default_factory=list)
    cleared: list[str] = field(default_factory=list)


def cfp_field(season_year=None) -> list[str]:
    """The season's field in seed order, empty until it is entered."""
    teams = (week_reads.team_query(season_year)
             .filter(CfbTeam.cfp_seed.is_not(None))
             .order_by(CfbTeam.cfp_seed).all())
    return [t.name for t in teams]


def _canonical(name: str) -> str:
    found = _BY_FOLDED.get(name.strip().casefold())
    if found:
        return found
    close = difflib.get_close_matches(name.strip(), _MASTER_SHORT_NAMES, n=3, cutoff=0.6)
    hint = f" Did you mean: {', '.join(close)}?" if close else ''
    raise FieldError(f'"{name}" is not a team on the FBS master list.{hint}')


def validate_field(names) -> list[str]:
    """The entry as master-list short names, seed order kept, or FieldError."""
    if len(names) != FIELD_SIZE:
        raise FieldError(f'The field is {FIELD_SIZE} teams in seed order; got {len(names)}.')
    canonical = [_canonical(n) for n in names]
    repeated = sorted({n for n in canonical if canonical.count(n) > 1})
    if repeated:
        raise FieldError(f"Entered more than once: {', '.join(repeated)}.")
    return canonical


def playoff_week_with_games(season_year=None) -> int | None:
    """The lowest playoff week of the season that already has games: its
    import ran under the field as it stood then."""
    year = week_reads.current_season() if season_year is None else season_year
    row = (db.session.query(CfbWeek.week_number)
           .join(CfbGame, CfbGame.week_id == CfbWeek.id)
           .filter(CfbWeek.season_year == year, CfbWeek.is_playoff_week.is_(True))
           .order_by(CfbWeek.week_number).first())
    return row[0] if row else None


def set_cfp_field(names, season_year=None, *, dry_run=False) -> FieldReport:
    """Seed the season's field 1-12 in the order given.

    Adds a pool row for a field team the pool lacks, clears the seed of a
    team no longer in the field, and commits unless ``dry_run``. The caller
    decides whether a playoff week already imported blocks the change.
    """
    year = week_reads.current_season() if season_year is None else season_year
    entry = validate_field(names)
    pool = {t.name: t for t in week_reads.season_teams(year)}
    report = FieldReport(season_year=year, field=entry)

    for team in pool.values():
        if team.cfp_seed is not None and team.name not in entry:
            report.cleared.append(team.name)
            if not dry_run:
                team.cfp_seed = None

    for seed, name in enumerate(entry, 1):
        team = pool.get(name)
        if team is None:
            report.added.append(name)
            if dry_run:
                continue
            team = CfbTeam(name=name, conference=TEAM_CONFERENCES[name], season_year=year)
            db.session.add(team)
        if not dry_run:
            team.cfp_seed = seed

    if not dry_run:
        db.session.commit()
    return report
