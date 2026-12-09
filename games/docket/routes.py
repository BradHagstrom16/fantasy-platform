"""The Docket routes — the room: join, the pick sheet, the ledger, the rules.

The pick sheet stays the room's index; the season ledger has its own route.
The weekly obligation is what members land here for between Tuesday and
Sunday, and the ledger is where they go to see what it bought them.
Every mutation is a plain POST form (PRG + flash, fully functional without
JS); a client sending ``Accept: application/json`` gets the authoritative
sheet state back instead of a redirect, which is what the sheet's
enhancement script repaints from. All rule enforcement lives in
games/docket/services/picks.py; these handlers stay declarative.
"""
from collections import Counter
from datetime import UTC

from flask import (
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from extensions import db

# Display-only conference lookup for the sheet's filter chips (design review
# 2026-08-19): the CFB master list is keyed by the exact Odds-API participant
# names DocketGame stores. Game identity stays api_event_id (D22 — this is
# render-time classification, never matching); an unmapped name fails open.
from games.cfb.constants import TEAM_CONFERENCES, TEAM_NAME_MAP
from games.common import enrollment_required, game_must_be_open
from games.docket.blueprint import docket_bp
from games.docket.models import DocketEnrollment, DocketGame, DocketWeek
from games.docket.services import picks as picks_service
from games.docket.services import receipts as receipts_service
from games.docket.services import week_reads
from games.docket.services.bridge_sheet import SPORT_LABELS
from games.docket.services.brief import build_brief
from games.docket.services.enrollment import get_enrollment
from games.docket.services.grading.engine import slot_points
from games.docket.services.grading.snapshots import BACKUP_SLOT, SCORING_SLOTS, Outcome
from games.docket.services.history import pick_history
from games.docket.services.importer import BOOKMAKER_LABELS, BOOKMAKER_PRIORITY
from games.docket.services.payment import payment_nudge_for
from games.docket.services.picks import PickError
from games.docket.services.purse import season_purse
from games.docket.services.season_pass import season_ledger, week_standings
from games.docket.services.sheets import (
    RESULT_WORDS,
    all_sheets,
    viewer_sheet,
)
from games.docket.services.weeks import (
    CT,
    SEASON_YEAR,
    TOTAL_WEEKS,
    WEEK_1_BOUNDARY_LOCAL,
)


def _kickoff_ct(dt):
    """Render seam: naive-UTC column value -> aware America/Chicago.

    Deliberately NOT utils.time.to_ct: that module transitively imports the
    frozen worldcup package, which re-enters utils.time when the docket
    package loads first (the models/__init__.py re-export) — an import
    cycle. The Jinja ``ct`` filter is unaffected (registered at app boot).
    """
    return dt.replace(tzinfo=UTC).astimezone(CT)


_NCAAF = 'americanfootball_ncaaf'

# The find field's haystack words for a sport: the label plus the plain
# words a member types ("pros" was the ask that prompted the field).
_SPORT_SEARCH_WORDS = {
    _NCAAF: 'CFB college NCAA',
    'americanfootball_nfl': 'NFL pro pros',
}
FIND_QUERY_MAX = 60


def _game_conferences(game) -> set[str]:
    """The conferences a CFB case belongs to, by either side's mapped name.

    Display-only (the filter chips); NFL cases classify to nothing and are
    never filtered. An FCS visitor with no mapping classifies by its mapped
    opponent, so a case never vanishes just because one side is obscure."""
    if game.sport != _NCAAF:
        return set()
    confs = set()
    for name in (game.home_team, game.away_team):
        conf = TEAM_CONFERENCES.get(TEAM_NAME_MAP.get(name, ''))
        if conf:
            confs.add(conf)
    return confs


def _conf_slug(name: str) -> str:
    return name.lower().replace(' ', '-')


def _find_query(raw: str | None) -> str:
    """Normalize the find field: collapse whitespace, cap the length."""
    return ' '.join((raw or '').split())[:FIND_QUERY_MAX].strip()


def _case_matches(game, tokens: list[str]) -> bool:
    """Every typed word appears somewhere on the case: either team, the
    sport's search words, a conference name (display-only, D22), or the
    CT day's name ("sunday" is the pro slate in one word)."""
    haystack = ' '.join([
        game.away_team,
        game.home_team,
        _SPORT_SEARCH_WORDS.get(game.sport, SPORT_LABELS.get(game.sport, '')),
        _kickoff_ct(game.kickoff).strftime('%A'),
        *sorted(_game_conferences(game)),
    ]).casefold()
    return all(token in haystack for token in tokens)


def _group_by_day(games: list) -> list[dict]:
    """Bucket kickoff-sorted games by CT calendar day, each day carrying
    its session waves. In the route, never Jinja sort/group."""
    days: list[dict] = []
    for game in games:
        kickoff_ct = _kickoff_ct(game.kickoff)
        key = kickoff_ct.date().isoformat()
        if not days or days[-1]['key'] != key:
            days.append({
                'key': key,
                'label': kickoff_ct.strftime('%A, %B %-d'),
                'tab_label': kickoff_ct.strftime('%a %-m/%-d'),
                'games': [],
                'sessions': [],
            })
        days[-1]['games'].append(game)
    for day in days:
        day['sessions'] = _sessions_for(day['games'])
    return days


def _sessions_for(games: list) -> list[tuple[str, list]]:
    """Court sessions: kickoff waves inside a day (morning < noon CT,
    afternoon < 5 PM, evening after). Keeps the 60-case Saturday orderly;
    a day with a single session renders no sub-heads."""
    sessions: list[tuple[str, list]] = []
    for game in games:
        hour = _kickoff_ct(game.kickoff).hour
        if hour < 12:
            label = 'Morning session'
        elif hour < 17:
            label = 'Afternoon session'
        else:
            label = 'Evening session'
        if not sessions or sessions[-1][0] != label:
            sessions.append((label, []))
        sessions[-1][1].append(game)
    return sessions


def _ordinal(n):
    """1 -> '1st'. The teens are the exception every naive version gets
    wrong: 11th, 12th, 13th, not 11st/12nd/13rd."""
    if 10 <= n % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f'{n}{suffix}'


@docket_bp.context_processor
def inject_docket_globals():
    docket_enrollment = None
    if current_user.is_authenticated:
        docket_enrollment = get_enrollment(current_user.id)
    return {
        'body_class': 'game-docket',
        'docket_enrollment': docket_enrollment,
        'docket_season_year': SEASON_YEAR,
        'docket_entry_fee': current_app.config.get('DOCKET_ENTRY_FEE', 60),
        'docket_sport_labels': SPORT_LABELS,
        # "Settle the Tab": available to every Docket template but only
        # renders where templates/_settle_tab.html is included (sheet, ledger).
        'payment_nudge': payment_nudge_for(
            docket_enrollment, getattr(current_user, 'is_admin', False)),
    }


@docket_bp.before_request
def before_request():
    """Blueprint-pattern hook; The Docket has no request-time refresh work
    (line import and grading run via CLI/timers, T8+)."""


# --------------------------------------------------------------------------
# Enrollment
# --------------------------------------------------------------------------

@docket_bp.route('/join', methods=['GET', 'POST'])
@login_required
@game_must_be_open('docket')
def join():
    """Enrollment page for The Docket."""
    existing = get_enrollment(current_user.id)
    if existing:
        flash('You are already on the docket.', 'info')
        return redirect(url_for('docket.index'))

    if request.method == 'POST':
        # No per-pool name: the member stands under their one platform
        # display name (ADR-057), edited on /profile.
        enrollment = DocketEnrollment(
            user_id=current_user.id,
            season_year=SEASON_YEAR,
        )
        db.session.add(enrollment)
        try:
            db.session.commit()
        except IntegrityError:
            # Concurrent double-submit: the unique (user, season) constraint
            # is the backstop — the first POST won, this one is a no-op.
            # Anything else (no row appeared) is a real failure: re-raise.
            db.session.rollback()
            if get_enrollment(current_user.id) is None:
                raise
        flash('Welcome to The Docket. Court is in session.', 'success')
        return redirect(url_for('docket.index'))

    return render_template('docket/join.html')


# --------------------------------------------------------------------------
# The pick sheet
# --------------------------------------------------------------------------

def _current_or_preview_week():
    """The week the room shows, and whether it is only a preview.

    The current week when court is in session; otherwise the next imported
    week as a read-only preview (pre-season posted-docket ruling,
    2026-08-19): members read the frozen board before court convenes.
    Display only — every mutation resolves through current_week() and
    _require_open_week, both still closed. One helper, so My Sheet and All
    Sheets can never disagree about "this week".
    """
    week = picks_service.current_week()
    if week is not None:
        return week, False
    week = picks_service.upcoming_week()
    return week, week is not None


@docket_bp.route('/')
@enrollment_required('docket')
def index():
    """The weekly pick sheet — the room's index.

    The slate is a court calendar: one day of cases at a time, navigated by
    day-tab links (``?day=YYYY-MM-DD``, the CT calendar date). Server-side
    tabs keep the no-JS spine intact; the sheet rail persists across days.
    """
    week, preview = _current_or_preview_week()

    games = []
    if week is not None:
        games = db.session.scalars(
            select(DocketGame).filter_by(week_id=week.id)
            .order_by(DocketGame.kickoff, DocketGame.api_event_id)).all()

    if week is None or (preview and not games):
        # Pre-season (or between-season) empty state; the date derives from
        # the week math, never hardcoded prose. An imported-but-empty future
        # week reads the same as no docket at all.
        season_opens_label = WEEK_1_BOUNDARY_LOCAL.strftime('%B %-d')
        return render_template(
            'docket/sheet.html',
            week=None,
            days=[],
            active_day=None,
            sheet=None,
            held={},
            designated=None,
            season_opens_label=season_opens_label,
            preview=False,
            find_query='',
            sheet_return={},
            results={},
            viewer_record=None,
            result_words=RESULT_WORDS,
        )
    sheet = picks_service.sheet_state(current_user.id, week)
    # Verdicts once cases go final (DESIGN.md 7.3 final state): the viewer's
    # own record and a per-(game_id, market) result map for the case rows and
    # the rail slots, both through the engine gate All Sheets uses so no two
    # docket surfaces disagree. Preview weeks have nothing decided.
    viewer_record, results = (
        viewer_sheet(current_user.id, week, picks_service.now_naive())
        if not preview else (None, {}))
    viewer_points = _viewer_week_points(week, viewer_record)
    held = {(p['game_id'], p['market']): p for p in sheet['picks']}
    slot_map = {p['slot']: p for p in sheet['picks']}
    locked_ids = set(sheet['locked_game_ids'])

    days = _group_by_day(games)
    find_query = _find_query(request.args.get('q'))

    # Active day: the requested tab if it exists, else the first day still
    # holding an unlocked case, else the last day.
    requested = request.args.get('day')
    active_day = None
    if requested:
        active_day = next((d for d in days if d['key'] == requested), None)
    if active_day is None:
        active_day = next(
            (d for d in days
             if any(g.id not in locked_ids for g in d['games'])),
            days[-1] if days else None,
        )

    # The index (design review 2026-09-02): the find field is week-wide,
    # so a member who knows the team but not the day still finds the case.
    # A plain GET (?q=) on the no-JS spine, navigation never mutation, like
    # the chips; the day param is only the way back ("All cases"). While a
    # query is in force the day-scoped aids (chips, session jumps) step
    # aside and no day tab is current.
    find_days: list[dict] = []
    find_total = 0
    return_day = None
    if find_query:
        tokens = find_query.casefold().split()
        find_days = _group_by_day(
            [g for g in games if _case_matches(g, tokens)])
        find_total = sum(len(d['games']) for d in find_days)
        if requested and any(d['key'] == requested for d in days):
            return_day = requested

    # Conference chips (design review 2026-08-19): day-scoped, so a chip
    # always yields at least one case and the empty filtered view is
    # unreachable. Chips are plain GET links (?conf=), never forms — the
    # filter is navigation, so it works identically in preview, open,
    # locked, and closed states. Day-tab links drop the param (switching
    # day resets the filter); an unknown slug falls back to unfiltered.
    conf_counts: Counter[str] = Counter()
    if active_day is not None and not find_query:
        for game in active_day['games']:
            conf_counts.update(_game_conferences(game))
    conferences = [
        {'name': name, 'slug': _conf_slug(name), 'count': count}
        for name, count in sorted(
            conf_counts.items(), key=lambda kv: (-kv[1], kv[0])
        )
    ]
    active_conf = None
    requested_conf = request.args.get('conf')
    if requested_conf and active_day is not None:
        active_conf = next(
            (c for c in conferences if c['slug'] == requested_conf), None)
    day_case_total = len(active_day['games']) if active_day else 0
    if active_conf is not None:
        filtered = [
            g for g in active_day['games']
            if g.sport != _NCAAF
            or active_conf['name'] in _game_conferences(g)
        ]
        active_day = {
            **active_day,
            'games': filtered,
            'sessions': _sessions_for(filtered),
        }

    designated = week.tiebreaker_game
    tb_locked = bool(
        designated is not None
        and (designated.id in locked_ids or sheet['deadline_passed'])
    )

    # The return fields: the view every mutation form was submitted from,
    # carried as hidden inputs so the PRG redirect lands back on it
    # (_back_to_sheet reads the same keys).
    if find_query:
        sheet_return = {'day': return_day, 'q': find_query}
    else:
        sheet_return = {
            'day': active_day['key'] if active_day else None,
            'conf': active_conf['slug'] if active_conf else None,
        }

    return render_template(
        'docket/sheet.html',
        week=week,
        days=days,
        active_day=active_day,
        sheet=sheet,
        held=held,
        slot_map=slot_map,
        backup_slot=BACKUP_SLOT,
        games_by_id={g.id: g for g in games},
        designated=designated,
        tb_locked=tb_locked,
        season_opens_label=None,
        preview=preview,
        conferences=conferences,
        active_conf=active_conf,
        day_case_total=day_case_total,
        find_query=find_query,
        find_days=find_days,
        find_total=find_total,
        week_case_total=len(games),
        sheet_return=sheet_return,
        results=results,
        viewer_record=viewer_record,
        viewer_points=viewer_points,
        result_words=RESULT_WORDS,
    )


def _viewer_week_points(week, viewer_record):
    """The viewer's points for the week on My Sheet's filed card (Brad,
    2026-12-09): the week grade's official figure once it posts, else the
    points so far from their final sides, the number All Sheets prints on
    the same member's row. None before any side of theirs is final.

    The official figure is read first: a week whose every scoring side is a
    No Contest grades with points but leaves no live tally. ``week_standings``
    is None for a graded week with no rollup (an empty roster at grade)."""
    if week.default_error_tenths is not None:          # graded
        standings = week_standings(week.week_number)
        row = None if standings is None else next(
            (r for r in standings.rows
             if r.enrollment.user_id == current_user.id), None)
        if row is not None:
            return {'points': row.points, 'provisional': False}
    if viewer_record is None or viewer_record.tally is None:
        return None
    return {'points': viewer_record.points_so_far or 0.0, 'provisional': True}


# --------------------------------------------------------------------------
# Sheet mutations (POST-only; PRG for forms, sheet-state JSON for fetch)
# --------------------------------------------------------------------------

def _wants_json() -> bool:
    return 'application/json' in request.headers.get('Accept', '')


def _back_to_sheet():
    """PRG target preserving the view the form was submitted from: the
    day tab, its conference filter, and the find query (the return fields
    every mutation form carries via docket/_return_fields.html)."""
    view = {key: request.form.get(key) or None for key in ('day', 'conf', 'q')}
    return redirect(url_for('docket.index', **view))


def _sheet_error(err: PickError):
    if _wants_json():
        payload = {'ok': False, 'error': err.code, 'message': err.message}
        return jsonify(payload), err.status
    flash(err.message, 'error' if err.status == 400 else 'warning')
    return _back_to_sheet()


def _sheet_success(week, action):
    """Confirm a mutation in words: what just happened plus what the sheet
    asks for next (one message for the flash and the JSON toast, built from
    the same sheet state the client repaints from)."""
    state = picks_service.sheet_state(current_user.id, week)
    message = f"{action} {state['next_step']['ask']}".strip()
    if _wants_json():
        return jsonify({'ok': True, 'message': message, 'sheet': state})
    flash(message, 'success')
    return _back_to_sheet()


def _sheet_changed(week, action):
    """Every member mutation ends here: stamp the sheet for its receipt
    (services/receipts.py; the desk mails the sheet once the sitting is
    over, never the route), then confirm in words."""
    receipts_service.touch(current_user.id, week)
    return _sheet_success(week, action)


@docket_bp.route('/picks/set', methods=['POST'])
@enrollment_required('docket')
def set_pick():
    """Add a pick, or move a held market to its other side."""
    week = picks_service.current_week()
    try:
        pick = picks_service.set_pick(
            current_user.id,
            week,
            game_id=request.form.get('game_id', type=int),
            market=request.form.get('market', ''),
            side=request.form.get('side', ''),
            backup=request.form.get('backup') == '1',
        )
    except PickError as err:
        return _sheet_error(err)
    # One pick is "held"; only the whole sheet is ever "filed" (the ask
    # ladder and the filed card own that word).
    if pick.slot == BACKUP_SLOT:
        action = ('Held as your reserve. It only plays if a case is '
                  'thrown out.')
    else:
        action = f'Held, slot {pick.slot}.'
    return _sheet_changed(week, action)


@docket_bp.route('/picks/remove', methods=['POST'])
@enrollment_required('docket')
def remove_pick():
    """Withdraw an unlocked pick; its slot stays open in place."""
    week = picks_service.current_week()
    try:
        picks_service.remove_pick(
            current_user.id,
            week,
            game_id=request.form.get('game_id', type=int),
            market=request.form.get('market', ''),
        )
    except PickError as err:
        return _sheet_error(err)
    return _sheet_changed(week, 'Pick removed.')


@docket_bp.route('/best', methods=['POST'])
@enrollment_required('docket')
def set_best():
    """Set, move, or clear the headliner designation."""
    week = picks_service.current_week()
    try:
        if request.form.get('clear') == '1':
            picks_service.clear_best(current_user.id, week)
            action = 'x2 cleared.'
        else:
            row = picks_service.set_best(
                current_user.id,
                week,
                game_id=request.form.get('game_id', type=int),
                market=request.form.get('market', ''),
            )
            action = f'x2 set: {picks_service.describe_pick(row)}.'
    except PickError as err:
        return _sheet_error(err)
    return _sheet_changed(week, action)


@docket_bp.route('/tiebreaker', methods=['POST'])
@enrollment_required('docket')
def set_tiebreaker():
    """Submit (or clear, on empty input) the combined-score prediction."""
    week = picks_service.current_week()
    try:
        row = picks_service.set_tiebreaker(
            current_user.id, week, request.form.get('prediction', ''))
    except PickError as err:
        return _sheet_error(err)
    if row is not None:
        action = (f'Number saved: '
                  f'{picks_service.format_tenths(row.prediction_tenths)}.')
    else:
        action = 'Number cleared.'
    return _sheet_changed(week, action)


# --------------------------------------------------------------------------
# All Sheets
# --------------------------------------------------------------------------

def _posted_week_numbers() -> list[int]:
    """This season's week numbers holding at least one imported game,
    ascending — the weeks All Sheets can navigate between. A week with no
    games has no sheets to show, so it is never a nav stop."""
    return week_reads.posted_week_numbers()


def _week_by_number(week_number: int) -> DocketWeek | None:
    return week_reads.week_by_number(week_number)


def _sheets_week_nav(week, posted, current_week):
    """Prev/next among posted weeks, and the way back to this week. Real
    hrefs only (the room's no-JS spine); bounds render as disabled, never
    as a jump to an unposted week."""
    if week is None or not posted:
        return None
    n = week.week_number
    lower = [w for w in posted if w < n]
    higher = [w for w in posted if w > n]
    return {
        'prev': lower[-1] if lower else None,
        'next': higher[0] if higher else None,
        'current': current_week.week_number if current_week else None,
        'is_current': current_week is not None and current_week.week_number == n,
    }


# The All Sheets sort keys (Brad, 2026-09-08; points added 2026-12-09):
# points, record and name. Points is the default on every week — the graded
# standing once the week grades, the points so far before it — and its key
# needs the request's standings, so the route supplies it (``points_key``);
# None here marks that. Sorting never re-derives a rank: the rank shown is
# the standing's, in every order.
SHEETS_SORTS = {
    'points': ('points', None, 'desc'),
    'name': ('name', lambda m: m.enrollment.get_display_name().casefold(), 'asc'),
    # Record is a composite read under one direction flag (like the ledger's
    # single-value keys): wins, then fewer losses, then more sides held. The
    # -losses term keeps "fewer losses ranks better" aligned with wins so the
    # reverse flag alone flips the whole order. A member with no final yet
    # sorts to the bottom of the desc order (0 wins).
    'record': ('record', lambda m: (
        m.tally.wins if m.tally else 0,
        -(m.tally.losses if m.tally else 0),
        m.held_count,
    ), 'desc'),
}


def _sheets_order(members, sort_key, direction, points_key):
    """Members in the requested order, stably over the default name order."""
    if sort_key not in SHEETS_SORTS:
        return list(members), None, None
    _label, key_fn, default_direction = SHEETS_SORTS[sort_key]
    key_fn = key_fn or points_key
    if direction not in _FLIP:
        direction = default_direction
    return (sorted(members, key=key_fn, reverse=direction == 'desc'),
            sort_key, direction)


def _sheets_sort_links(sort_key, direction, find_query, week_param):
    """Per sort key: the link and its aria-sort state. ``week_param`` keeps
    an addressed week (?week=N) on the link; None reads this week."""
    links = {}
    for key, (_label, _fn, default_direction) in SHEETS_SORTS.items():
        active = key == sort_key
        next_direction = _FLIP[direction] if active else default_direction
        links[key] = {
            'href': url_for('docket.sheets', week=week_param, sort=key,
                            dir=next_direction, q=find_query or None),
            'aria': _ARIA_SORT[direction] if active else None,
            'active': active,
        }
    return links


def _sheets_standings(members, standings, any_final):
    """Each member's row on the week's leaderboard, keyed by user id:
    ``{rank, tied, points, provisional, absent}`` plus the sort ``key``.

    A graded week reads the season pass's standing (points, wins, off by;
    the official rank). An ungraded week with a final side ranks by the
    points so far, then wins (Brad, 2026-12-09) — competition rank, ties
    share and gap; off by waits for the grade. Before any side is final
    there is no leaderboard yet: an empty map, and the rows show no rank and
    no points. Ranked over the whole roster, before find narrows the list."""
    if standings is not None:
        counts = Counter(r.rank for r in standings.rows)
        return {r.enrollment.user_id: {
            'rank': r.rank, 'tied': counts[r.rank] > 1, 'points': r.points,
            'provisional': False, 'absent': not r.submitted,
            'key': (r.points, r.wins, -r.error_tenths),
        } for r in standings.rows}
    if not any_final:
        return {}
    keys = {m.user_id: m.live_key() for m in members}
    rows = {}
    for m in members:
        key = keys[m.user_id]
        rank = 1 + sum(1 for other in keys.values() if other > key)
        rows[m.user_id] = {
            'rank': rank, 'points': m.points_so_far or 0.0,
            'provisional': True, 'absent': False,
            'key': m.live_order(),
        }
    counts = Counter(row['rank'] for row in rows.values())
    for row in rows.values():
        row['tied'] = counts[row['rank']] > 1
    return rows


@docket_bp.route('/sheets')
@enrollment_required('docket')
def sheets():
    """All Sheets: everyone's picks for one week, revealed case by case at
    kickoff, with week navigation and — once a week grades — that week's
    standings (Brad, 2026-09-09).

    A read-only page (a find field, no mutation): the reveal rule and every
    fact on it come from services/sheets.py, which reuses the sheet's own
    kickoff lock and the grading engine's per-pick rule; the week standings
    come from the season pass on the same three keys the ledger ranks by.
    Presentation is derived here, never in Jinja (the room's rule).

    Find, sort (Brad, 2026-09-08): same pattern as the ledger (8.9).
    """
    season_opens_label = WEEK_1_BOUNDARY_LOCAL.strftime('%B %-d')
    default_week, default_preview = _current_or_preview_week()
    posted = _posted_week_numbers()

    # ?week=N addresses any posted week (a finished week reads fully revealed;
    # a future imported week reads as a preview). An absent or unposted week
    # falls back to this week rather than 404ing the reader out of the room.
    # The page's own controls (sort, find, their resets) carry the addressed
    # week as week_param, so a past week's leaderboard sorts and finds in
    # place; None leaves them on this week.
    requested = request.args.get('week', type=int)
    week_param = None
    if requested is not None and requested in posted:
        week = _week_by_number(requested)
        preview = week is not None and picks_service.now_naive() < week.start_at
        week_param = requested
    else:
        week, preview = default_week, default_preview

    if week is None:
        state = 'no_week'
    elif not db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)):
        state = 'no_games'
    elif preview:
        state = 'preview'
    else:
        state = 'open'

    board = joined_late = standings = None
    members = []
    roster_total = 0
    if state == 'open':
        board = all_sheets(week, picks_service.now_naive(),
                           viewer_id=current_user.id)
        # A member who joined after this docket closed has no dealt sheet
        # (ADR-048): say so rather than leave them looking for their row.
        joined_late = (board.deadline_passed and current_user.id
                       not in {m.user_id for m in board.members})
        # The week's official standings, once it grades; an ungraded week
        # returns None here and ranks by the points so far (7.13).
        standings = week_standings(week.week_number)
        members = list(board.members)
        roster_total = len(members)

    # The week's leaderboard (Brad, 2026-12-09): the page is the week's
    # standings, so every drawer carries its rank and points — the graded
    # standing once the week grades (folded in 2026-09-09), the points so far
    # before it, nothing before any side is final.
    standing_by_user = _sheets_standings(
        members, standings, board is not None and board.any_final)

    def points_key(m):
        # No standing (a roster member missing from the graded rows, or no
        # final side anywhere yet) sorts last in the natural order.
        row = standing_by_user.get(m.user_id)
        return (1, row['key']) if row else (0,)

    # Sort first, then find: matches keep the chosen order. Your row
    # always leads when a query is active, matching or not — the ask is
    # "me against the ones I typed" (ledger precedent, 8.9).
    sort_key = sort_dir = sort_label = None
    find_query = _find_query(request.args.get('q'))
    find_total = None
    sort_links = {}
    # Points is the default on every week (Brad, 2026-12-09; it was record on
    # an active week). Its stable sort falls to the all_sheets name order, so
    # equal standings read alphabetically. sort_explicit tracks a member-chosen
    # sort so the "Default order" reset caption shows only when there is a
    # non-default order to reset from; a missing OR unrecognized ?sort falls
    # to points and stays implicit.
    requested_sort = request.args.get('sort')
    sort_explicit = requested_sort in SHEETS_SORTS
    if not sort_explicit:
        requested_sort = 'points'
    your_member = None
    if members:
        your_member = next(
            (m for m in members if m.user_id == current_user.id), None)
        members, sort_key, sort_dir = _sheets_order(
            members, requested_sort, request.args.get('dir'), points_key)
        tokens = find_query.casefold().split()
        if tokens:
            matches = [m for m in members if all(
                token in m.enrollment.get_display_name().casefold()
                for token in tokens)]
            find_total = len(matches)
            members = matches if your_member is None else (
                [your_member] + [m for m in matches if m is not your_member])
        sort_links = _sheets_sort_links(sort_key, sort_dir, find_query,
                                        week_param)
        sort_label = SHEETS_SORTS[sort_key][0] if sort_key else None
    return render_template(
        'docket/sheets.html',
        week=week,
        state=state,
        board=board,
        joined_late=joined_late,
        standings=standings,
        nav=_sheets_week_nav(week, posted, default_week),
        your_user_id=current_user.id,
        result_words=RESULT_WORDS,
        season_opens_label=season_opens_label,
        members=members,
        find_query=find_query,
        find_total=find_total,
        roster_total=roster_total,
        sort_key=sort_key,
        sort_dir=sort_dir,
        sort_label=sort_label,
        sort_explicit=sort_explicit,
        sort_links=sort_links,
        week_param=week_param,
        standing_by_user=standing_by_user,
    )


# --------------------------------------------------------------------------
# The season ledger
# --------------------------------------------------------------------------

# The ledger's sort keys (Brad, 2026-09-07): each with its own natural
# direction. Sorting reorders rows; it never re-derives a rank, which is
# the engine's (8.1) and prints on every row in every order.
LEDGER_SORTS = {
    'name': ('name', lambda row: row.enrollment.get_display_name().casefold(), 'asc'),
    'points': ('points', lambda row: row.standing.total_points, 'desc'),
    'wins': ('wins', lambda row: row.standing.wins, 'desc'),
    'error': ('the error account', lambda row: row.standing.error_tenths, 'asc'),
}
_FLIP = {'asc': 'desc', 'desc': 'asc'}
_ARIA_SORT = {'asc': 'ascending', 'desc': 'descending'}


def _ledger_order(rows, sort_key, direction):
    """The rows in the requested order: a known key sorted stably over the
    official order (ties keep their rank order), else the official order."""
    if sort_key not in LEDGER_SORTS:
        return list(rows), None, None
    _label, key_fn, default_direction = LEDGER_SORTS[sort_key]
    if direction not in _FLIP:
        direction = default_direction
    return (sorted(rows, key=key_fn, reverse=direction == 'desc'),
            sort_key, direction)


def _ledger_sort_links(sort_key, direction, find_query):
    """Per column: the header link (the next direction for the active key,
    the natural direction otherwise) and its aria-sort state."""
    links = {}
    for key, (_label, _fn, default_direction) in LEDGER_SORTS.items():
        active = key == sort_key
        next_direction = _FLIP[direction] if active else default_direction
        links[key] = {
            'href': url_for('docket.ledger', sort=key, dir=next_direction,
                            q=find_query or None),
            'aria': _ARIA_SORT[direction] if active else None,
            'active': active,
        }
    return links


def _live_week_board():
    """The current week's provisional standing for the ledger (Brad,
    2026-09-09): each member's record so far, ranked by wins then fewest
    losses. Marks only, never points — no points before a week grades
    (7.13) — and never a sealed side (Tally is counts). None when there is
    no open, ungraded, posted week to show; a graded current week is already
    in the season table below, so it is skipped here.
    """
    week = picks_service.current_week()
    if week is None or week.default_error_tenths is not None:
        return None
    if not db.session.scalar(
            select(func.count(DocketGame.id)).filter_by(week_id=week.id)):
        return None
    board = all_sheets(week, picks_service.now_naive(),
                       viewer_id=current_user.id)

    def key(member):
        tally = member.tally
        return (-(tally.wins if tally else 0),
                tally.losses if tally else 0,
                member.enrollment.get_display_name().lower())

    return {'week': week, 'board': board,
            'members': sorted(board.members, key=key)}


@docket_bp.route('/ledger')
@enrollment_required('docket')
def ledger():
    """The season ledger: where every filed sheet ends up.

    Reads the persisted rollup through the season pass (D14-eng) and renders
    it. Nothing is computed here: rank, the drop, and every charged week come
    from the pure engine, so the page and `flask docket recalc` can never tell
    different stories. Find, sort and the drawer sheets (Brad, 2026-09-07)
    are presentation over that rollup, derived here and never in Jinja.
    """
    ledger = season_ledger()
    # Presentation derived in the route, never in Jinja (the room's rule).
    # A shared rank is stated out loud: competition rank otherwise shows two
    # players as "2" with nothing saying why.
    counts = Counter(row.standing.rank for row in ledger.rows)
    shared_ranks = {rank for rank, n in counts.items() if n > 1}
    your_row = None
    if current_user.is_authenticated:
        your_row = next((row for row in ledger.rows
                         if row.enrollment.user_id == current_user.id), None)

    # Sort first, then find: the matches keep the chosen order. With a query
    # in force your own line always leads, matching or not — the ask behind
    # the field is "me against the ones I typed", and the You tag and the
    # official rank on the pinned line say what it is.
    rows, sort_key, sort_dir = _ledger_order(
        ledger.rows, request.args.get('sort'), request.args.get('dir'))
    find_query = _find_query(request.args.get('q'))
    tokens = find_query.casefold().split()
    find_total = None
    if tokens:
        matches = [row for row in rows if all(
            token in row.enrollment.get_display_name().casefold()
            for token in tokens)]
        find_total = len(matches)
        rows = matches if your_row is None else (
            [your_row] + [row for row in matches if row is not your_row])

    # The one leaderboard (Brad, 2026-09-09): each ranked line expands to that
    # member's CURRENT-week selections, and the row carries a live "this week"
    # record. Both come from one all_sheets(current week) read, keyed by user
    # id and joined onto the season rows — the reveal rule and the record are
    # the sheet's own (7.13), so nothing sealed can appear and the record is
    # marks only. The past-week drill-down that used to hang here now lives on
    # the member page alone (§8.10). None off-season / once the week grades.
    live = _live_week_board()
    current_by_user = ({m.user_id: m for m in live['board'].members}
                       if live else {})
    return render_template(
        'docket/ledger.html',
        ledger=ledger,
        rows=rows,
        shared_ranks=shared_ranks,
        your_row=your_row,
        your_rank_label=_ordinal(your_row.standing.rank) if your_row else None,
        season_opens_label=WEEK_1_BOUNDARY_LOCAL.strftime('%B %-d'),
        # The purse follows the roster the ledger already loaded (one row per
        # enrollment, graded or not); the split weeks mark the drawer receipt.
        purse=season_purse(len(ledger.rows)),
        split_weeks={v.week_number for v in ledger.verdicts if v.split},
        find_query=find_query,
        find_total=find_total,
        roster_total=len(ledger.rows),
        sort_key=sort_key,
        sort_dir=sort_dir,
        sort_label=LEDGER_SORTS[sort_key][0] if sort_key else None,
        sort_links=_ledger_sort_links(sort_key, sort_dir, find_query),
        result_words=RESULT_WORDS,
        live=live,
        current_by_user=current_by_user,
    )


@docket_bp.route('/ledger/<int:enrollment_id>')
@enrollment_required('docket')
def member(enrollment_id):
    """One member's season on its own page (Brad, 2026-09-09), reached by
    clicking a line on the ledger.

    The season table's per-line drawer stays for the in-place peek; this page
    is the whole record laid open: the standing, the weekly account, and every
    graded week's sheet. Graded weeks only (``pick_history``), so nothing
    sealed can appear and a pick never reads differently here than on the
    ledger drawer or All Sheets. Derived in the route, never in Jinja.
    """
    enrollment = db.first_or_404(
        select(DocketEnrollment).filter_by(
            id=enrollment_id, season_year=SEASON_YEAR))
    ledger = season_ledger()
    row = next((r for r in ledger.rows
                if r.enrollment.user_id == enrollment.user_id), None)

    neighbors = None
    if row is not None and ledger.is_graded:
        rows = ledger.rows
        idx = rows.index(row)
        leader_points = ledger.leader.standing.total_points
        points = row.standing.total_points
        # A tie is said honestly (the ledger prints "tied"): the names that
        # share this rank, and the line level on points but split from this
        # one by wins or off by: the leader first, then the line just above
        # (a shared rank has none of its own), then the next line down. The
        # next line down is the first ranked below this one, so a shared
        # rank never reads as "0.0 ahead".
        shares_rank = [r.enrollment.get_display_name() for r in rows
                       if r is not row and r.standing.rank == row.standing.rank]
        below = next((r for r in rows[idx + 1:]
                      if r.standing.rank != row.standing.rank), None)
        level_with = None
        level_side = None          # 'ahead' | 'behind' of level_with
        split_from = None          # the standing the split is measured on
        if row.standing.rank > 1 and leader_points == points:
            split_from = ledger.leader.standing
        elif not shares_rank and idx > 0 \
                and rows[idx - 1].standing.total_points == points:
            split_from = rows[idx - 1].standing
            level_with = rows[idx - 1].enrollment.get_display_name()
            level_side = 'behind'
        elif below is not None and below.standing.total_points == points:
            split_from = below.standing
            level_with = below.enrollment.get_display_name()
            level_side = 'ahead'
        decided_by = (None if split_from is None
                      else 'wins' if split_from.wins != row.standing.wins
                      else 'off by')
        neighbors = {
            'is_leader': row is ledger.leader,
            'rank_label': _ordinal(row.standing.rank),
            'field_size': len(rows),
            'behind_leader': round(leader_points - points, 1),
            'ahead_of_next': (round(points - below.standing.total_points, 1)
                              if below is not None else None),
            'shares_rank': shares_rank,
            'level_with': level_with,
            'level_side': level_side,
            'decided_by': decided_by,
        }

    history = {}
    if row is not None and ledger.is_graded:
        history = pick_history(ledger.week_numbers, [enrollment.user_id])

    is_you = (current_user.is_authenticated
              and enrollment.user_id == current_user.id)
    return render_template(
        'docket/member.html',
        enrollment=enrollment,
        row=row,
        neighbors=neighbors,
        history=history,
        is_you=is_you,
        ledger=ledger,
        purse=season_purse(len(ledger.rows)),
        split_weeks={v.week_number for v in ledger.verdicts if v.split},
        result_words=RESULT_WORDS,
    )


# --------------------------------------------------------------------------
# The Brief (DESIGN.md 8.13): the analyst layer, argued from graded weeks
# --------------------------------------------------------------------------

# How each member plays sorts like the ledger (8.9): a known key, stably over the
# ledger order, each with its natural first direction; the rank column keeps
# the official order whatever the sort. A key of None is a blank (the dash
# the page prints): blanks follow every measured row in both directions.
BRIEF_SORTS = {
    'name': ('name', lambda r: r.enrollment.get_display_name().casefold(), 'asc'),
    'contrarian': ('against the field', lambda r: r.contrarian_share, 'desc'),
    'favorites': ('favorites', lambda r: r.favorites, 'desc'),
    'underdogs': ('underdogs', lambda r: r.underdogs, 'desc'),
    'overs': ('overs', lambda r: r.overs, 'desc'),
    'unders': ('unders', lambda r: r.unders, 'desc'),
    'best': ('best week', lambda r: r.best_points if r.best_week else None, 'desc'),
}


def _brief_order(rows, sort_key, direction):
    if sort_key not in BRIEF_SORTS:
        return list(rows), None, None
    _label, key_fn, default_direction = BRIEF_SORTS[sort_key]
    if direction not in _FLIP:
        direction = default_direction
    measured = [r for r in rows if key_fn(r) is not None]
    blanks = [r for r in rows if key_fn(r) is None]
    return (sorted(measured, key=key_fn, reverse=direction == 'desc') + blanks,
            sort_key, direction)


def _brief_sort_links(sort_key, direction):
    links = {}
    for key, (_label, _fn, default_direction) in BRIEF_SORTS.items():
        active = key == sort_key
        next_direction = _FLIP[direction] if active else default_direction
        links[key] = {
            'href': url_for('docket.brief', sort=key, dir=next_direction),
            'aria': _ARIA_SORT[direction] if active else None,
            'active': active,
        }
    return links


def _weeks_counted(week_numbers) -> str:
    """'Weeks 1 to 3' / 'Week 1': the graded weeks the Brief argues from."""
    if not week_numbers:
        return ''
    if len(week_numbers) == 1:
        return f'Week {week_numbers[0]}'
    return f'Weeks {week_numbers[0]} to {week_numbers[-1]}'


@docket_bp.route('/brief')
@enrollment_required('docket')
def brief():
    """The Brief: the field's habits, the consensus and the lone wolf, the
    x2 ledger, the number, and how each member plays, from graded weeks only.
    Presentation (the sort) is derived here, never in Jinja."""
    ledger = season_ledger()
    the_brief = build_brief(ledger)
    members, sort_key, sort_dir = _brief_order(
        the_brief.members, request.args.get('sort'), request.args.get('dir'))
    return render_template(
        'docket/brief.html',
        brief=the_brief,
        ledger=ledger,
        members=members,
        sort_key=sort_key,
        sort_dir=sort_dir,
        sort_label=BRIEF_SORTS[sort_key][0] if sort_key else None,
        sort_links=_brief_sort_links(sort_key, sort_dir),
        result_words=RESULT_WORDS,
        weeks_counted=_weeks_counted(the_brief.week_numbers),
    )


# --------------------------------------------------------------------------
# The published rules
# --------------------------------------------------------------------------

@docket_bp.route('/rules')
def rules():
    """The rulebook. Public, so a prospective member can read the terms
    before joining (the worldcup.rules shape).

    Every number comes from the engine, the week math, or config — never a
    literal in the template. A rules page that restates the scoring as prose
    is a rules page that will eventually be wrong. D17-eng (bookmaker
    provenance) and D23-eng (overtime and NFL ties) both say "on the rules
    page" in as many words; they are requirements, not decoration.
    """
    scoring = [
        ('A verdict (win)', slot_points(Outcome.WIN, doubled=False),
         slot_points(Outcome.WIN, doubled=True)),
        ('A mistrial (push)', slot_points(Outcome.PUSH, doubled=False),
         slot_points(Outcome.PUSH, doubled=True)),
        ('A loss', slot_points(Outcome.LOSS, doubled=False),
         slot_points(Outcome.LOSS, doubled=True)),
    ]
    # The perfect week, derived: seven ordinary wins plus the doubled one.
    max_week = ((SCORING_SLOTS - 1) * slot_points(Outcome.WIN, doubled=False)
                + slot_points(Outcome.WIN, doubled=True))
    member_count = db.session.scalar(
        select(func.count()).select_from(DocketEnrollment)
        .filter_by(season_year=SEASON_YEAR)) or 0
    return render_template(
        'docket/rules.html',
        scoring=scoring,
        max_week=max_week,
        purse=season_purse(member_count),
        scoring_slots=SCORING_SLOTS,
        backup_slot=BACKUP_SLOT,
        total_weeks=TOTAL_WEEKS,
        bookmakers=[BOOKMAKER_LABELS.get(key, key)
                    for key in BOOKMAKER_PRIORITY],
    )


# The admin desk (the gate included) lives in games/docket/admin_routes.py.
