"""
Game Registry
==============
Single source of truth for game metadata, status, and per-user enrollment lookup.

Consumed by:
- core/main/routes.py (homepage sections)
- core/context.py (navbar)
- core/admin/enrollments.py (admin add-user form)
- games/common.py (decorators)
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from games.cfb.services import enrollment as _cfb_enrollment
from games.cfb.services import lounge as _cfb_lounge
from games.cfb.services import records as _cfb_records
from games.cfb.services import wire_preview as _cfb_wire
from games.cfp.services import enrollment as _cfp_enrollment
from games.cfp.services import lounge as _cfp_lounge
from games.cfp.services import records as _cfp_records
from games.docket.services import enrollment as _docket_enrollment
from games.docket.services import lounge as _docket_lounge
from games.docket.services import records as _docket_records
from games.docket.services import wire_preview as _docket_wire
from games.golf.services import enrollment as _golf_enrollment
from games.golf.services import lounge as _golf_lounge
from games.golf.services import records as _golf_records
from games.worldcup.services import enrollment as _worldcup_enrollment
from games.worldcup.services import lounge as _worldcup_lounge
from games.worldcup.services import records as _worldcup_records
from games.worldcup.services import state as _worldcup_state
from models.records import FinishDraft

GameStatus = Literal['coming_soon', 'open', 'closed', 'completed']


@dataclass(frozen=True)
class GameRegistryEntry:
    slug: str
    display_name: str
    description: str
    emoji: str
    status: GameStatus
    is_featured: bool
    blueprint_index: str
    blueprint_join: str
    get_enrollment: Callable[[int], Any | None]
    admin_enroll: Callable[[int], Any]
    # Display metadata for compact tile / coming-soon variants. Defaults keep
    # the partial slug-agnostic when an entry omits them.
    short_name: str = ''
    launch_label: str = ''
    # The format line a room introduces itself with when its display name
    # alone does not say what the game is ("Golf One & Done" under "The Pay
    # Sheet", ADR-072). Empty for games whose name carries the format.
    format_label: str = ''
    # Lounge panel header billing (2026-08-18 design review): the full game
    # name a cold visitor can parse, worn only by the headliner panels.
    # Empty falls back to short_name (navbar/tiles keep their own labels).
    lounge_label: str = ''
    # Static weekly rhythm for the second-bill strip (D21-eng). Prose only —
    # no dates, no computed times — so the strip stays true all season and
    # the lounge never grows a countdown. Empty means the strip omits the line.
    lounge_cadence: str = ''
    # Lounge state resolver (transition plan §5, C2 slice 1): returns the
    # lounge state for an authenticated viewer ('pre' | 'live' | 'post').
    # Required for a game to own the lounge (see lounge_game()); None for
    # games that never dispatch the lounge in their current status.
    lounge_state: Callable[[], str] | None = None
    # Lounge context builder (C2 slice 2): per-state data assembly for the
    # lounge render — (user, state) -> template context dict, state=None for
    # the logged-out surface. Like lounge_state, required for a game to own
    # the lounge; None for games whose lounge builders haven't shipped.
    lounge_context: Callable[[Any, str | None], dict] | None = None
    # How this game renders when it is a lounge headliner (multi-featured
    # seam). 'panel' games contribute per-state panel partials to the
    # composite shell ('<slug>/lounge/_panel_<state>.html' + '_conv_card').
    # 'page' is the archival full-page tree ('_home_<state>.html' owning the
    # whole lounge) — the World Cup's frozen shape, served only when a page
    # game is the SOLE headliner. New games are panel games; do not add
    # another 'page' entry.
    lounge_mode: Literal['page', 'panel'] = 'panel'
    # Whether self-serve joining is currently open, judged on the game's own
    # clock seam. None means the join window follows status alone (open =
    # joinable). Wired for games with a ruled enrollment deadline (2026-08-18:
    # both fall-'26 games close at the shared Week 1 deadline, Sat Sep 5
    # 11:00 AM CT); late membership is granted via admin enrollment only.
    join_open: Callable[[], bool] | None = None
    # When a finished season gives up its lounge seat, judged on the game's
    # own clock (ADR-089): False takes a featured game off the bill and onto
    # the second-bill strip, for its own members, under `final_cadence`. None
    # means is_featured alone decides.
    lounge_seated: Callable[[], bool] | None = None
    # The strip's line once the seat is given up: lounge_cadence speaks of a
    # season still being played.
    final_cadence: str = ''
    # The club's permanent record (ADR-068): (season_year) -> the finished
    # season's board as models.records.FinishDraft rows, place 1 first, or
    # raise models.records.SeasonNotClosed while the season still runs
    # (InvalidBoard for a source the record cannot trust, the 2025 link map).
    # `flask records close` is its only caller; core/records/ reaches a game
    # through this and never imports one. None for a game whose board has
    # not shipped (golf until Phase U7).
    season_finishes: Callable[[int], list[FinishDraft]] | None = None
    # The Wire's live preview (ADR-074, PR B): (user_id, now) -> the one
    # push this member would get next from this game as {title, body,
    # when}, built by the sender's own copy functions, or None when the
    # game has nothing to promise (not enrolled, no open week, the pick
    # already graded). `/app` reads it only through wire_preview_for();
    # core/push never imports a game. None for a game with no push feed.
    wire_preview: Callable[[int, datetime], dict | None] | None = None
    # The platform's enrollments page (ADR-075): the already-seated check
    # that pairs with admin_enroll when it is narrower than get_enrollment
    # (golf's admin_enroll seats the house league, so a member of the other
    # league alone is not yet seated), and the one line the page says beside
    # the game. None falls back to get_enrollment; '' says nothing.
    admin_enrolled: Callable[[int], Any | None] | None = None
    admin_enroll_note: str = ''

    @property
    def is_seated(self) -> bool:
        """Featured, and not yet past the end of its seat."""
        return self.is_featured and (self.lounge_seated is None or self.lounge_seated())

    @property
    def strip_cadence(self) -> str:
        """The second-bill strip's line: the season's rhythm, or its end."""
        if self.lounge_seated is not None and not self.lounge_seated():
            return self.final_cadence
        return self.lounge_cadence


# Populated in Tasks 3, 5, 8. Intentionally empty at file-creation time so
# helpers remain testable against mock lists via monkeypatch.
GAMES: list[GameRegistryEntry] = [
    GameRegistryEntry(
        slug='worldcup',
        display_name='2026 FIFA World Cup',
        description=(
            'Pick 9 national teams across 5 tiers. Points accumulate as your teams '
            'win and advance through the bracket.'
        ),
        emoji='⚽',
        status='completed',
        is_featured=False,
        blueprint_index='worldcup.index',
        blueprint_join='worldcup.join',
        get_enrollment=_worldcup_enrollment.get_enrollment,
        admin_enroll=_worldcup_enrollment.admin_enroll,
        short_name='World Cup',
        launch_label='Jun 11',
        lounge_state=_worldcup_state.worldcup_state,
        lounge_context=_worldcup_lounge.build_lounge_context,
        # Archival full-page lounge tree, kept intact for the frozen-WC
        # regression net and a possible revival. See lounge_mode's docstring.
        lounge_mode='page',
        season_finishes=_worldcup_records.season_finishes,
    ),
    GameRegistryEntry(
        slug='cfp',
        display_name='CFP Confidence Pool',
        description=(
            'Pick every College Football Playoff spread and total, with the most '
            'points on the ones you trust most. After the first round, a pick '
            'pays up to 16 points.'
        ),
        emoji='🎯',
        status='open',
        # Took Survivor's seat on the bill once that pool was decided
        # (Brad, 2026-12-17, ADR-082). First in GAMES, so it leads.
        is_featured=True,
        blueprint_index='cfp.index',
        blueprint_join='cfp.join',
        get_enrollment=_cfp_enrollment.get_enrollment,
        admin_enroll=_cfp_enrollment.admin_enroll,
        short_name='CFP',
        launch_label='Dec 18',
        lounge_label='CFP Confidence',
        lounge_cadence='Every game locks at its own kickoff.',
        lounge_state=_cfp_lounge.cfp_lounge_state,
        lounge_context=_cfp_lounge.build_lounge_context,
        join_open=_cfp_enrollment.join_window_open,
        lounge_seated=_cfp_lounge.seat_open,
        final_cadence='The 2026 pool is decided. The final standings and every pick are inside.',
        season_finishes=_cfp_records.season_finishes,
    ),
    GameRegistryEntry(
        slug='cfb',
        display_name='CFB Survivor Pool',
        description=(
            'Weekly college football picks to win outright. Two lives. '
            'Last survivor wins.'
        ),
        emoji='🏈',
        status='open',
        # Off the bill since the 2026 pool was decided (ADR-082): the room,
        # its nav link and its second-bill strip stay for its members. Flip
        # back to True for the next season's opener.
        is_featured=False,
        blueprint_index='cfb.index',
        blueprint_join='cfb.join',
        get_enrollment=_cfb_enrollment.get_enrollment,
        admin_enroll=_cfb_enrollment.admin_enroll,
        short_name='Survivor',
        launch_label='Sep 3',
        lounge_label='CFB Survivor',
        lounge_cadence='The 2026 pool is decided. The champion and every pick are inside.',
        lounge_state=_cfb_lounge.cfb_lounge_state,
        lounge_context=_cfb_lounge.build_lounge_context,
        join_open=_cfb_lounge.join_window_open,
        season_finishes=_cfb_records.season_finishes,
        wire_preview=_cfb_wire.wire_preview,
    ),
    GameRegistryEntry(
        slug='docket',
        display_name='The Docket',
        description=(
            'Weekly pick sheet across college football and the NFL. Eight '
            'picks against frozen lines, one headliner worth double.'
        ),
        emoji='⚖️',
        status='open',
        # Co-headliner through the composite shell (ADR-049).
        is_featured=True,
        blueprint_index='docket.index',
        blueprint_join='docket.join',
        get_enrollment=_docket_enrollment.get_enrollment,
        admin_enroll=_docket_enrollment.admin_enroll,
        short_name='Docket',
        launch_label='Sep 1',
        lounge_label='The Docket · Pick ’Em',
        lounge_cadence='Sheets post Tuesday. Court adjourns Saturday, 11:00 AM CT.',
        lounge_state=_docket_lounge.docket_lounge_state,
        lounge_context=_docket_lounge.build_lounge_context,
        join_open=_docket_lounge.join_window_open,
        lounge_seated=_docket_lounge.seat_open,
        final_cadence='The 2026 season is decided. The final ledger and every sheet are inside.',
        season_finishes=_docket_records.season_finishes,
        wire_preview=_docket_wire.wire_preview,
    ),
    GameRegistryEntry(
        slug='golf',
        display_name="The Pay Sheet",
        description=(
            'Golf One & Done. Pick a golfer, bank their earnings, spend them '
            'once. Season-long PGA Tour; points are prize money.'
        ),
        emoji='⛳',
        status='open',
        is_featured=True,
        blueprint_index='golf.room',
        blueprint_join='golf.join',
        get_enrollment=_golf_enrollment.get_enrollment,
        admin_enroll=_golf_enrollment.admin_enroll,
        admin_enrolled=_golf_enrollment.house_enrollment,
        admin_enroll_note='Seats the Handicap Pay Sheet',
        season_finishes=_golf_records.season_finishes,
        short_name='Golf',
        launch_label='2027',
        format_label='Golf One & Done',
        lounge_label='The Pay Sheet',
        lounge_cadence='The field posts Tuesday. Picks lock at the first tee.',
        # No join_open: the seat stays open all season while the game is open
        # (Brad, 2026-10-06), so status alone decides.
        lounge_state=_golf_lounge.golf_lounge_state,
        lounge_context=_golf_lounge.build_lounge_context,
    ),
]


def get_entry(slug: str) -> GameRegistryEntry:
    """Return the registry entry for the given slug. Raises KeyError if absent."""
    for entry in GAMES:
        if entry.slug == slug:
            return entry
    raise KeyError(f"Unknown game slug: {slug}")


def _is_authenticated(user) -> bool:
    return bool(getattr(user, 'is_authenticated', False))


def games_for_user(user) -> list[tuple[GameRegistryEntry, Any | None]]:
    """Return every game paired with this user's current-season enrollment (or None)."""
    if not _is_authenticated(user):
        return [(entry, None) for entry in GAMES]
    return [(entry, entry.get_enrollment(user.id)) for entry in GAMES]


def joined_games(user) -> list[GameRegistryEntry]:
    """Games this user has a current-season enrollment for. Powers nav."""
    if not _is_authenticated(user):
        return []
    return [entry for entry, enr in games_for_user(user) if enr is not None]


def available_games(user) -> list[GameRegistryEntry]:
    """Open games the user has NOT joined. For anonymous users, all open games."""
    if not _is_authenticated(user):
        return [entry for entry in GAMES if entry.status == 'open']
    return [
        entry for entry, enr in games_for_user(user)
        if entry.status == 'open' and enr is None
    ]


def coming_soon_games() -> list[GameRegistryEntry]:
    """Games flagged coming_soon, regardless of user."""
    return [entry for entry in GAMES if entry.status == 'coming_soon']


def second_bill_games(user) -> list[tuple[GameRegistryEntry, Any | None]]:
    """Open games that are NOT lounge headliners, paired with the viewer's
    enrollment.

    The strip asks a non-member to join, so a game whose join window has
    closed is listed for its own members only (Survivor since ADR-082: the
    pool is decided, its room stays open to the people who played it).

    Pairing the enrollment here (via `games_for_user`, as D21-eng names) is
    what lets the strip resolve a join-vs-enter CTA without a per-user data
    path: anonymous viewers get None enrollments and fall through to join.
    """
    headliners = lounge_games()
    return [
        (entry, enr) for entry, enr in games_for_user(user)
        if entry.status == 'open'
        and all(entry is not lead for lead in headliners)
        and (enr is not None or entry.join_open is None or entry.join_open())
    ]


def lounge_games() -> list[GameRegistryEntry]:
    """Every lounge headliner, in GAMES order.

    The multi-featured seam: each featured-open entry carrying BOTH lounge
    callables co-owns the lounge. The callables are required per entry — a
    game that cannot resolve a state or build per-state context cannot
    render a panel, so a featured+open entry missing either is skipped
    (launch safety: the flags alone never seat a game whose lounge code
    hasn't shipped). GAMES order is billing order; the shell renders
    headliners in this sequence.
    """
    return [
        entry for entry in GAMES
        if entry.is_seated
        and entry.status == 'open'
        and entry.lounge_state is not None
        and entry.lounge_context is not None
    ]


def in_member_order(entries: list[GameRegistryEntry], user) -> list[GameRegistryEntry]:
    """`entries` in the member's own order (`User.lounge_order`).

    Saved slugs lead, in the order saved; every entry the member never
    placed follows in its given order, so a game that joins the bill later
    lands after the member's own. A saved slug that matches no entry (a game
    since retired from the bill) is skipped. Anonymous viewers and members
    with no saved order get `entries` unchanged.
    """
    saved = getattr(user, 'lounge_order', None) if _is_authenticated(user) else None
    if not saved:
        return list(entries)
    by_slug = {entry.slug: entry for entry in entries}
    lead = [by_slug[slug] for slug in dict.fromkeys(saved.split(',')) if slug in by_slug]
    return lead + [entry for entry in entries if entry not in lead]


def wire_preview_for(user_id: int, now: datetime) -> dict | None:
    """The one push a member would get next, from the first game in billing
    order that has something to promise (ADR-074, PR B): Survivor locks on
    Saturday and the Docket on Sunday, so the earlier promise leads. None
    when no game has one; `/app` then shows the real test dispatch."""
    for entry in GAMES:
        if entry.wire_preview is None:
            continue
        preview = entry.wire_preview(user_id, now)
        if preview is not None:
            return preview
    return None


def lounge_game() -> GameRegistryEntry | None:
    """The first lounge headliner, or None.

    Kept for the single-game consumers: the archival page-mode branch (a
    sole 'page' headliner renders its full lounge tree) and the legacy
    single-overlay path in build_home_context. Under the multi-featured
    seam "the" lounge game means the first billing, nothing more.
    """
    games = lounge_games()
    return games[0] if games else None
