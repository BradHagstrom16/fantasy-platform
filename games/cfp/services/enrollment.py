"""CFP Confidence Pool enrollment — the registry integration point."""
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpEnrollment
from games.cfp.services.rounds import JOIN_CLOSES_AT, SEASON_YEAR
from games.cfp.utils import now_naive


def get_enrollment(user_id: int) -> CfpEnrollment | None:
    """The member's current-season entry, or None."""
    return db.session.scalar(
        select(CfpEnrollment).filter_by(
            user_id=user_id, season_year=SEASON_YEAR))


def admin_enroll(user_id: int) -> CfpEnrollment:
    """Idempotently seat a member in the current season."""
    existing = get_enrollment(user_id)
    if existing is not None:
        return existing
    enrollment = CfpEnrollment(user_id=user_id, season_year=SEASON_YEAR)
    db.session.add(enrollment)
    db.session.commit()
    return enrollment


def join_window_open() -> bool:
    """Self-serve joining closes at the last first-round kickoff; a later seat
    is the Commish's to grant through /admin/enrollments."""
    return now_naive() < JOIN_CLOSES_AT
