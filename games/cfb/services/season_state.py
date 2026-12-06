"""Whether the Survivor season is over: one rule, every reader.

``season_concluded`` is the shape of an ending (C1 spec section 2.1): a
sole survivor (one active enrollment with at least one eliminated), or the
final week complete with more than one still alive (the season ended by
the cumulative-spread tiebreak). It is true the moment the live flags say
so, which is too early to act on: nothing reads it alone.

``season_decided`` adds the settle check: no week is mid-grading. Per-game
grading marks a loser eliminated the moment their game goes final, but the
week's outcome rows (and the whole-pool revival rule) wait for the week to
complete, so a Saturday-night sole survivor can be revived away by Monday
night. Every reader waits for it. The lounge says 'post' and the record
closes on ``season_decided``; the room's championship page and the player
card's champion standing read ``champion_decided``, the sole-survivor half
of the same rule. The jobs stand down on it: setup creates no week, the
opener (every caller, the Paper's included) opens nothing, auto-picks pick
nothing and the Club Desk reminds nobody, so a champion is never handed a
week to lose.
"""
import logging

from sqlalchemy import select

from extensions import db
from games.cfb.constants import season_schedule
from games.cfb.models import CfbEnrollment, CfbPick, CfbWeek
from games.cfb.services import weeks as week_reads

logger = logging.getLogger(__name__)

STAND_DOWN_DETAILS = 'Season decided: one survivor left, so there is nothing to open, remind or auto-pick'


def final_week_number(season_year=None) -> int:
    """The championship week: the highest special week in the season's
    calendar (week 19, CFP National Championship in 2026)."""
    year = week_reads.current_season() if season_year is None else season_year
    return max(season_schedule(year)['special_weeks'])


def sole_survivor(season_year=None) -> bool:
    """One active enrollment, with at least one eliminated."""
    year = week_reads.current_season() if season_year is None else season_year
    active = CfbEnrollment.query.filter_by(season_year=year, is_eliminated=False).count()
    if active != 1:
        return False
    return CfbEnrollment.query.filter_by(season_year=year, is_eliminated=True).count() > 0


def season_concluded(season_year=None) -> bool:
    """A sole survivor, or the final week complete with more than one alive,
    by the live flags. Not yet final: see ``season_decided``."""
    year = week_reads.current_season() if season_year is None else season_year
    if sole_survivor(year):
        return True
    final_week_complete = week_reads.week_query(year).filter(
        CfbWeek.week_number >= final_week_number(year),
        CfbWeek.is_complete.is_(True),
    ).first() is not None
    if not final_week_complete:
        return False
    return CfbEnrollment.query.filter_by(season_year=year, is_eliminated=False).count() > 1


def week_mid_grading(season_year=None) -> int | None:
    """The lowest incomplete week that already has a graded pick, if any."""
    year = week_reads.current_season() if season_year is None else season_year
    return db.session.scalar(
        select(CfbWeek.week_number)
        .join(CfbPick, CfbPick.week_id == CfbWeek.id)
        .where(CfbWeek.season_year == year,
               CfbWeek.is_complete.is_(False), CfbPick.is_correct.is_not(None))
        .order_by(CfbWeek.week_number).limit(1))


def season_decided(season_year=None) -> bool:
    """Concluded, and no week left to settle: the lounge's 'post' rule and
    the jobs' stand-down rule."""
    return season_concluded(season_year) and week_mid_grading(season_year) is None


def champion_decided(season_year=None) -> bool:
    """A sole survivor, and no week left to settle: the gate of the room's
    championship page and the player card's champion standing. A tiebreak
    finish (several alive after the final week) is decided without one."""
    return sole_survivor(season_year) and week_mid_grading(season_year) is None


def decided_stand_down() -> dict | None:
    """The result every Survivor job returns on a decided season (the CLI
    records it as ``stood_down``, exit 0), or None to carry on."""
    if not season_decided():
        return None
    logger.info(STAND_DOWN_DETAILS)
    return {'status': 'stood_down', 'details': STAND_DOWN_DETAILS}
