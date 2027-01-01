"""Past golf seasons held for people who have not signed up (ADR-088).

The 2026 import had to hang every pick on an account, so a player with no
account got one. ``park`` turns such an account into a history-only record:
nobody can sign in to it, and its username, email and display name are free
again. The person signs up like anyone else, whenever they like, and ``link``
moves the season to the account they made.

    park   username -> 'history:<username>', email -> '<email>.history.invalid'
           (an undeliverable address the old one can be read back from), the
           password unusable; the display name stays for the season's pages
    link   enrollment, picks, usage and the record's row move to the member,
           then the history-only record is deleted

Each is all or nothing: the first problem raises ``HistoryError`` and the
caller rolls back.
"""
from dataclasses import dataclass

from sqlalchemy import func, or_, select, update

from extensions import db
from games.golf.models import (
    GolfEnrollment,
    GolfPick,
    GolfSeasonPlayerUsage,
    GolfTournament,
)
from models.records import SeasonFinish
from models.user import User
from utils.identifier import normalize_identifier

USERNAME_PREFIX = 'history:'
EMAIL_SUFFIX = '.history.invalid'
# Not a Werkzeug hash, so no password matches it.
NO_PASSWORD = '!'
# The tables a parked season lives in; a row anywhere else means the account
# is somebody's.
SEASON_TABLES = {
    'golf_enrollment', 'golf_pick', 'golf_season_player_usage', 'season_finishes'}


class HistoryError(ValueError):
    """The park or link asked for cannot be done as asked."""


@dataclass(frozen=True)
class Parked:
    """One history-only record and who it may belong to."""
    user: User
    old_username: str
    seasons: list[int]
    # Members who signed up with the old email, or under the old username or
    # the season's name. A hint for the Commish, never a link by itself.
    matches: list[User]


def _find(name, *, history):
    """The one account a name means: by username, else by display name. A
    parked record also answers to the username it had."""
    folded = normalize_identifier(name)
    usernames = [folded, USERNAME_PREFIX + folded] if history else [folded]
    found = db.session.scalars(select(User).where(
        User.is_history_only.is_(history),
        func.lower(User.username).in_(usernames))).all()
    if not found:
        found = db.session.scalars(select(User).where(
            User.is_history_only.is_(history),
            func.lower(User.display_name) == folded)).all()
    kind = 'history-only record' if history else 'member'
    if not found:
        raise HistoryError(f'no {kind} named {name!r}')
    if len(found) > 1:
        raise HistoryError(f'{len(found)} {kind}s are named {name!r}; use the username')
    return found[0]


def _rows_elsewhere(user):
    """The tables outside a golf season that hold a row for this account."""
    held = []
    for table in db.metadata.sorted_tables:
        if table.name in SEASON_TABLES:
            continue
        for column in table.columns:
            if any(fk.column.table.name == 'users' for fk in column.foreign_keys) \
                    and db.session.scalar(
                        select(func.count()).select_from(table).where(column == user.id)):
                held.append(table.name)
    return held


def _seasons(user):
    return sorted(db.session.scalars(
        select(GolfEnrollment.season_year).filter_by(user_id=user.id).distinct()))


def park(usernames, *, season):
    """Turn imported accounts into history-only records; returns them."""
    parked = []
    for name in usernames:
        user = _find(name, history=False)
        if user.is_admin:
            raise HistoryError(f'{user.username} is a platform admin')
        if _seasons(user) != [season]:
            raise HistoryError(
                f'{user.username} has golf seasons {_seasons(user)}, not {season} alone')
        others = db.session.scalar(select(func.count()).select_from(SeasonFinish).where(
            SeasonFinish.user_id == user.id,
            or_(SeasonFinish.game != 'golf', SeasonFinish.season_year != season)))
        held = _rows_elsewhere(user) + (['season_finishes'] if others else [])
        if held:
            raise HistoryError(
                f'{user.username} has rows outside golf {season}: {", ".join(held)}')
        user.display_name = user.get_display_name()
        user.username = USERNAME_PREFIX + user.username
        user.email += EMAIL_SUFFIX
        user.password_hash = NO_PASSWORD
        user.is_history_only = True
        user.rotate_auth_id()
        db.session.flush()
        parked.append(user)
    return parked


def parked_records() -> list[Parked]:
    """Every history-only record by name, with the members who may be them."""
    records = []
    for user in db.session.scalars(
            select(User).where(User.is_history_only.is_(True))
            .order_by(func.lower(User.display_name))):
        old_username = user.username.removeprefix(USERNAME_PREFIX)
        names = {normalize_identifier(old_username), normalize_identifier(user.display_name)}
        matches = db.session.scalars(select(User).where(
            User.is_history_only.is_(False),
            or_(func.lower(User.email) == normalize_identifier(
                    user.email.removesuffix(EMAIL_SUFFIX)),
                func.lower(User.username).in_(names),
                func.lower(User.display_name).in_(names))).order_by(User.id)).all()
        records.append(Parked(user, old_username, _seasons(user), matches))
    return records


def _refuse_overlap(history, member):
    """One person has one line per league per season, and one place per board."""
    for model, *key in (
            (GolfEnrollment, GolfEnrollment.league_id, GolfEnrollment.season_year),
            (SeasonFinish, SeasonFinish.game, SeasonFinish.season_year, SeasonFinish.division)):
        mine = {tuple(row) for row in db.session.execute(
            select(*key).where(model.user_id == history.id))}
        theirs = {tuple(row) for row in db.session.execute(
            select(*key).where(model.user_id == member.id))}
        if mine & theirs:
            raise HistoryError(
                f'{member.username} already has a season that {history.display_name} holds')


def link(pairs):
    """Move each history-only record's season to a member, then delete the
    record. ``pairs`` is (the record's name, the member's username)."""
    linked = []
    for history_name, member_name in pairs:
        history = _find(history_name, history=True)
        member = _find(member_name, history=False)
        _refuse_overlap(history, member)
        picks = db.session.scalar(
            select(func.count()).select_from(GolfPick)
            .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
            .where(GolfPick.user_id == history.id))
        seasons = _seasons(history)
        for model in (GolfEnrollment, GolfSeasonPlayerUsage, SeasonFinish):
            db.session.execute(update(model).where(model.user_id == history.id)
                               .values(user_id=member.id))
        # updated_at is named so its onupdate leaves the season's stamp alone.
        db.session.execute(update(GolfPick).where(GolfPick.user_id == history.id)
                           .values(user_id=member.id, updated_at=GolfPick.updated_at))
        linked.append((history.display_name, member.username, seasons, picks))
        db.session.delete(history)
        db.session.flush()
    return linked
