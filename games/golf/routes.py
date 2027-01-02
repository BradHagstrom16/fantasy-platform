"""
The Pay Sheet — Routes
========================
All route handlers for the The Pay Sheet game.
Mounted at /golf/ via blueprint url_prefix.

The league lives in the URL (ADR-075): league pages are ``/golf/<league>/...``
and the shared pages (``/golf/``, ``/golf/join``, ``/golf/schedule``,
``/golf/leaderboard``) carry none. ``_pull_league`` resolves the league into
``g.golf_league`` before any view runs (the URL's, else the viewer's), and
``_push_league`` hands it back to every ``url_for`` inside the room, so a
link built in a room page stays in its league. Outside the room nothing fills
it in and a league page's ``url_for`` without ``league=`` raises.
"""
import logging
from datetime import UTC, datetime
from functools import wraps

from flask import (
    abort,
    current_app,
    flash,
    g,
    has_request_context,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import contains_eager, joinedload

from extensions import db
from games.common import enrollment_required, game_must_be_open
from games.golf import golf_bp
from games.golf.models import (
    GolfEnrollment,
    GolfLeague,
    GolfPick,
    GolfPlayer,
    GolfSeasonPlayerUsage,
    GolfTournament,
    GolfTournamentField,
    GolfTournamentResult,
)
from games.golf.services.api_usage import read_api_usage
from games.golf.services.enrollment import enrollments_for, get_enrollment
from games.golf.services.field import build_field, search_key, top_unspent_ids
from games.golf.services.leagues import house_league, league_by_slug, leagues
from games.golf.services.payment import payment_nudge_for
from games.golf.services.reads import (
    next_tournament as _next_tournament,
)
from games.golf.services.reads import (
    season_enrollments,
    season_final,
    season_tournaments,
    tournament_picks,
    tournament_results,
)
from games.golf.services.scorecard import build_scorecard, revealed
from games.golf.services.sheet import (
    build_board,
    build_sheet,
    event_clock,
    live_event,
    week_lines,
)
from games.golf.services.stats import (
    burn_list,
    field_form,
    override_tally,
    race_chart_geometry,
    remaining_pct_map,
    season_progress,
    season_race,
    spent_weeks,
    superlatives,
    ytd_earnings,
)
from games.golf.utils import (
    format_lock,
    format_score_to_par,
    get_current_time,
    the_event,
)
from models.records import finishes_for
from models.user import User

logger = logging.getLogger(__name__)


# ============================================================================
# The league: resolved from the URL, handed back to url_for, remembered
# ============================================================================

LEAGUE_COOKIE = 'golf_league'
LEAGUE_COOKIE_MAX_AGE = 180 * 24 * 60 * 60  # 180 days


def _viewer_lines() -> list[GolfEnrollment]:
    """The viewer's lines this season, house league first ([] when anonymous).

    One query a request: the resolver, the context processor and the cookie
    hook all read this list (``_pull_league`` drops it at each request's start).
    """
    if 'golf_lines' not in g:
        g.golf_lines = (enrollments_for(current_user.id)
                        if current_user.is_authenticated else [])
    return g.golf_lines


def _viewer_line() -> GolfEnrollment | None:
    """The viewer's line in the league on the page, or None."""
    return next(
        (line for line in _viewer_lines() if line.league_id == g.golf_league.id), None)


def viewer_league() -> GolfLeague:
    """The league a page without one in its URL is about.

    Anonymous or no line: the house league. One line: its league. More: the
    league the ``golf_league`` cookie remembers when it is one of theirs,
    else the lowest ordinal.
    """
    lines = _viewer_lines()
    if not lines:
        return house_league()
    remembered = request.cookies.get(LEAGUE_COOKIE)
    return next((line.league for line in lines if line.league.slug == remembered),
                lines[0].league)


@golf_bp.url_value_preprocessor
def _pull_league(endpoint, values):
    """Resolve ``g.golf_league`` before the view: the path's league, else a
    ``?league=`` query (an unknown value is ignored), else the viewer's. An
    unknown path slug is the club's 404, with ``g.golf_league`` None (the one
    boundary the sub-nav and the context processor tolerate)."""
    g.pop('golf_lines', None)
    slug = values.pop('league', None)
    if slug is None:
        # The shared schedule stays in the league the viewer stepped off (every
        # in-room link carries it, ``_push_league``); else the viewer's own.
        asked = request.args.get('league')
        g.golf_league = (league_by_slug(asked) if asked else None) or viewer_league()
        return
    g.golf_league = league_by_slug(slug)
    if g.golf_league is None:
        abort(404)


@golf_bp.url_defaults
def _push_league(endpoint, values):
    """Inside the room, a league page's url_for stays in the page's league; a
    link to the shared schedule carries it as a query arg (``_pull_league``)."""
    if ('league' not in values and has_request_context() and request.blueprint == 'golf'
            and g.get('golf_league') is not None
            and (endpoint == 'golf.schedule'
                 or current_app.url_map.is_endpoint_expecting(endpoint, 'league'))):
        values['league'] = g.golf_league.slug


@golf_bp.after_request
def _remember_league(response):
    """A member of more than one league comes back to the last one visited."""
    rule = request.url_rule
    league = g.get('golf_league')
    if (league is not None and rule is not None and 'league' in rule.arguments
            and request.cookies.get(LEAGUE_COOKIE) != league.slug):
        lines = _viewer_lines()
        if len(lines) > 1 and any(line.league_id == league.id for line in lines):
            response.set_cookie(LEAGUE_COOKIE, league.slug,
                                max_age=LEAGUE_COOKIE_MAX_AGE, samesite='Lax',
                                httponly=True,
                                secure=current_app.config.get('SESSION_COOKIE_SECURE', False))
    return response


# ============================================================================
# Decorators
# ============================================================================

def golf_admin_required(f):
    """Decorator requiring Golf admin access in the page's league.

    Two-tier check: platform admin (User.is_admin) always passes. Otherwise
    the viewer's line in ``g.golf_league`` this season must carry is_admin
    (the league's commissioner).
    """
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.is_admin:
            return f(*args, **kwargs)
        enrollment = _viewer_line()
        if not enrollment or not enrollment.is_admin:
            flash('Golf admin access required.', 'error')
            return redirect(url_for('golf.index'))
        return f(*args, **kwargs)
    return decorated_function


def golf_platform_admin_required(f):
    """Platform admin only (Brad's ruling 10): settling the book is his, never
    a league commissioner's. Stacked under ``golf_admin_required``, so anyone
    reaching it already holds the league's admin."""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Platform admin only.', 'error')
            return redirect(url_for('golf.admin_dashboard'))
        return f(*args, **kwargs)
    return decorated_function


def golf_league_member_required(f):
    """A line in the page's league: a member of one league cannot pick on the
    other's sheet, and is sent to their own, never to sign a second one.
    Stacked under ``enrollment_required('golf')``, which lets a platform admin
    with no line at all through before the game opens: the join page's case."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if _viewer_line() is None:
            if not _viewer_lines():
                return redirect(url_for('golf.join'))
            own = _viewer_lines()[0].league
            flash(f'Your line is on the {own.name}, so you pick there.', 'info')
            return redirect(url_for('golf.index', league=own.slug))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================================
# Context Processor — inject golf-specific globals into golf templates
# ============================================================================

@golf_bp.context_processor
def inject_golf_globals():
    """Inject golf-specific variables into all golf templates.

    ``golf_league`` is None only on the 404 for an unknown league, where the
    sub-nav shows its label alone and the viewer has no line.
    """
    league = g.get('golf_league')
    lines = _viewer_lines()
    line = _viewer_line() if league is not None else None
    return {
        'body_class': 'game-golf',
        'golf_league': league,
        'golf_lines': lines,
        # Admin pill: platform admin, or this league's commissioner.
        'golf_is_admin': current_user.is_authenticated and bool(
            current_user.is_admin or (line and line.is_admin)),
        # My Scorecard pill: only a member with a line in this league has one.
        'golf_has_line': line is not None,
        'golf_current_time': get_current_time(),
        'season_year': current_app.config['SEASON_YEAR'],
        'entry_fee': league.entry_fee if league is not None else None,
        'penalty_per_incident': league.penalty_per_incident if league is not None else None,
        'format_score_to_par': format_score_to_par,
        'format_lock': format_lock,
        'the_event': the_event,
    }


# ============================================================================
# Before Request — Auto-refresh tournament statuses
# ============================================================================

@golf_bp.before_request
def refresh_tournament_states():
    """Ensure tournament statuses reflect current time."""
    if not request.endpoint or request.endpoint == 'static':
        return

    now = get_current_time()
    refresh_interval = current_app.config.get('STATUS_REFRESH_INTERVAL_SECONDS', 300)
    last_refresh = current_app.config.get('_GOLF_LAST_STATUS_REFRESH')

    if last_refresh and (now - last_refresh).total_seconds() < refresh_interval:
        return

    tournaments = GolfTournament.query.filter(
        GolfTournament.season_year == current_app.config['SEASON_YEAR'],
        GolfTournament.status.in_(['upcoming', 'active'])
    ).all()
    updated = False
    for tournament in tournaments:
        previous = tournament.status
        if tournament.update_status_from_time(now) != previous:
            updated = True
            logger.info("Auto-updated tournament %s: %s -> %s",
                       tournament.name, previous, tournament.status)
    if updated:
        db.session.commit()
    current_app.config['_GOLF_LAST_STATUS_REFRESH'] = now


# ============================================================================
# Helpers
# ============================================================================

def _champions(season_year, fallback, division):
    """The league's champion(s) for the fold, once every event is banked.

    From the club's record when the Commish has closed the season (this
    league's place-1 rows, ``division`` its slug, one query), else
    ``fallback``: the page's own leaders, with ``on_record`` False so the
    fold says the record is still open. Each champion is {user, name, figure}.
    """
    on_record = [row for row in finishes_for('golf', season_year, division=division)
                 if row.place == 1]
    if on_record:
        return [{'user': row.user, 'name': row.name, 'figure': row.detail}
                for row in on_record], True
    return fallback, False


def _champion_line(on_record, season_year, division, open_text, open_url, open_link):
    """The fold's pencil sentence and its link (to this league's board)."""
    if on_record:
        return ('On the club’s record.',
                url_for('records.index') + f'#board-golf-{season_year}-{division}',
                'The Record')
    return open_text, open_url, open_link


def _selected_season():
    """The season a season-aware page is showing: ``?season=``, else this one."""
    raw = request.args.get('season')
    if raw is None:
        return current_app.config['SEASON_YEAR']
    if not raw.isdecimal():
        abort(404)
    return int(raw)


def _may_sign_another():
    """Whether the signed-in viewer may sign a sheet they are not on yet: one
    sheet to a member, and the platform admin plays both (ADR-075)."""
    return current_user.is_admin or not _viewer_lines()


def _room_names(enrollments):
    """{user_id: display name} for a season's enrollees: the room, named once."""
    return {e.user_id: e.user.get_display_name() for e in enrollments}


# ============================================================================
# Public Routes
# ============================================================================

@golf_bp.route('/')
def room():
    """The room's door: on to the viewer's league (``viewer_league``)."""
    return redirect(url_for('golf.index'))


@golf_bp.route('/<league>/')
def index():
    """The Sheet: the league's season standings."""
    season_year = current_app.config['SEASON_YEAR']
    league = g.golf_league
    viewer_id = current_user.id if current_user.is_authenticated else None

    # Standings are golf-enrollment-scoped (ADR-036): only this league's
    # current-season enrollees have a line. Never padded with platform users.
    enrollments = season_enrollments(season_year, league.id)
    tournaments = season_tournaments(season_year)

    # The week turns over at the lock (the pick form's own test), never at a
    # status. The event the sheet is pencilling, on the course or played and
    # not yet final, is past its lock; its picks and results load once and
    # every row reads from them.
    event = live_event([t for t in tournaments if t.is_deadline_passed()])
    lines = clock = None
    if event:
        results = tournament_results(event.id)
        lines = week_lines(event, tournament_picks(event.id, league.id), results)
        clock = event_clock(event, results, get_current_time())
    sheet = build_sheet(enrollments, viewer_id, lines)

    next_tournament = _next_tournament(tournaments)
    field_open = bool(next_tournament and next_tournament.has_sufficient_field())
    next_pick = None
    if next_tournament and sheet.mine:
        next_pick = db.session.scalar(
            select(GolfPick)
            .options(
                joinedload(GolfPick.primary_player),
                joinedload(GolfPick.backup_player),
            )
            .filter_by(user_id=viewer_id, league_id=league.id,
                       tournament_id=next_tournament.id)
        )

    # A signed-in visitor with no line on any sheet is asked to sign while the
    # room takes names; a member of the other league is pointed to their own.
    # (Imported here like games/common.py does: the registry imports every game.)
    from games.registry import get_entry
    entry = get_entry('golf')
    can_join = (
        current_user.is_authenticated
        and sheet.mine is None
        and _may_sign_another()
        and entry.status == 'open'
        and (entry.join_open is None or entry.join_open())
    )
    own_league = (_viewer_lines()[0].league
                  if sheet.mine is None and _viewer_lines() else None)

    banked_boards = [t for t in tournaments if t.results_finalized]

    # Final (DESIGN.md §4.3): every event banked, the champion leads the sheet.
    final = season_final(tournaments)
    champions, on_record = (_champions(season_year, [
        {'user': row.user, 'name': row.user.get_display_name(), 'figure': f'${row.total:,.0f}'}
        for row in sheet.rows if row.rank == 1
    ], league.slug) if final and sheet.rows else ([], False))
    champion_line = _champion_line(
        on_record, season_year, league.slug, 'The season is banked.',
        url_for('golf.record_room'), 'The Record Room')

    # Prize pool: the league's entry fees (season-scoped enrollments) + its
    # major cut/DQ side pot (ADR-034): flagged picks x the league's penalty.
    entry_total = len(enrollments) * league.entry_fee
    penalty_pick_count = (
        db.session.query(func.count(GolfPick.id))
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .filter(
            GolfPick.penalty_triggered.is_(True),
            GolfPick.league_id == league.id,
            GolfTournament.season_year == season_year,
        )
        .scalar()
    ) or 0
    total_penalty_pot = penalty_pick_count * league.penalty_per_incident

    return render_template('golf/index.html',
        sheet=sheet,
        clock=clock,
        # Settle the Tab (ADR-056): this league's line, this league's fee.
        payment_nudge=payment_nudge_for(_viewer_line(), getattr(current_user, 'is_admin', False)),
        next_tournament=next_tournament,
        next_lock=format_lock(next_tournament.pick_deadline) if next_tournament else None,
        field_open=field_open,
        next_pick=next_pick,
        last_board=banked_boards[-1] if banked_boards else None,
        schedule_posted=bool(tournaments),
        season_final=final,
        champions=champions,
        champion_line=champion_line,
        can_join=can_join,
        own_league=own_league,
        entry_total=entry_total,
        total_penalty_pot=total_penalty_pot,
    )


@golf_bp.route('/join', methods=['GET', 'POST'])
@login_required
@game_must_be_open('golf')
def join():
    """The Pay Sheet's one join page: every league, the member signs one.

    One sheet to a member (Brad, 2027-01-01): once they hold a line the page
    shows that sheet alone and a POST for the other is refused. Only the
    platform admin signs both. A wrong sheet is fixed from The Roster
    (``admin_move_line``).
    """
    season_year = current_app.config['SEASON_YEAR']
    all_leagues = leagues()
    if request.method == 'POST':
        # One sheet to a member holds across two quick taps, one per league:
        # the unique key is per league, so the member's row is locked until the
        # commit, and the lines the resolver already read are read again under it.
        db.session.execute(select(User.id).where(User.id == current_user.id).with_for_update())
        g.pop('golf_lines', None)
    joined = {line.league_id for line in _viewer_lines()}

    if request.method == 'POST':
        league = next((lg for lg in all_leagues if lg.slug == request.form.get('league')), None)
        if league is None:
            abort(400)
        if league.id in joined:
            flash('You are already on that sheet.', 'info')
        elif not _may_sign_another():
            league = _viewer_lines()[0].league
            flash(f"You're on the {league.name}, and each member signs one sheet. "
                  'If it is the wrong one, ask the Commish to move you before your first pick.',
                  'error')
        else:
            db.session.add(GolfEnrollment(
                user_id=current_user.id, league_id=league.id, season_year=season_year,
            ))
            try:
                db.session.commit()
            except IntegrityError:
                # Concurrent double-submit: the unique (user, league, season)
                # key is the backstop, the first POST won. Anything else (no
                # line appeared) is a real failure: re-raise.
                db.session.rollback()
                if get_enrollment(current_user.id, league) is None:
                    raise
                flash('You are already on that sheet.', 'info')
            else:
                flash(f"Signed. You're on the {league.name}.", 'success')
        return redirect(url_for('golf.index', league=league.slug))

    return render_template(
        'golf/join.html', joined=joined,
        leagues=[lg for lg in all_leagues if _may_sign_another() or lg.id in joined])


@golf_bp.route('/leaderboard')
def leaderboard():
    """Redirect to standings page."""
    return redirect(url_for('golf.index'))


@golf_bp.route('/schedule')
def schedule():
    """Season schedule page."""
    season_year = current_app.config['SEASON_YEAR']

    tournaments = (
        GolfTournament.query
        .filter_by(season_year=season_year)
        .order_by(GolfTournament.start_date)
        .all()
    )

    return render_template('golf/schedule.html', tournaments=tournaments)


@golf_bp.route('/<league>/tournament/<int:tournament_id>')
def tournament_detail(tournament_id):
    """The Board: one tournament's picks on the league's sheet and what each is worth."""
    tournament = db.get_or_404(GolfTournament, tournament_id)
    league = g.golf_league
    viewer_id = current_user.id if current_user.is_authenticated else None

    picks = tournament_picks(tournament_id, league.id)
    my_pick = next((p for p in picks if p.user_id == viewer_id), None)

    # Picks open to the room at the lock, the pick form's own test, never at a
    # status (a sync writes 'active' from Thursday midnight, before the first
    # tee). Until then the template is handed the viewer's own pick and a
    # count, never another member's golfer.
    locked = tournament.is_deadline_passed()
    board = clock = None
    can_pick = False
    if locked:
        results = tournament_results(tournament_id)
        board = build_board(
            week_lines(tournament, picks, results),
            season_enrollments(tournament.season_year, league.id),
            viewer_id,
        )
        if not tournament.results_finalized:
            clock = event_clock(tournament, results, get_current_time())
    else:
        can_pick = tournament.has_sufficient_field()

    # The board is one leaf of the Season Book: its neighbours ride the pager.
    season = db.session.scalars(
        select(GolfTournament)
        .filter_by(season_year=tournament.season_year)
        .order_by(GolfTournament.start_date)
    ).all()
    at = season.index(tournament)

    return render_template('golf/tournament_detail.html',
        tournament=tournament,
        previous_week=season[at - 1] if at else None,
        next_week=season[at + 1] if at + 1 < len(season) else None,
        weeks=max(t.week_number or 0 for t in season),
        board=board,
        clock=clock,
        my_pick=my_pick,
        lines_in=len(picks),
        can_pick=can_pick,
        lock=format_lock(tournament.pick_deadline),
    )


@golf_bp.route('/<league>/results')
def results():
    """Redirect to most recent completed tournament."""
    season_year = current_app.config['SEASON_YEAR']

    tournament = (
        GolfTournament.query
        .filter_by(season_year=season_year, status='complete')
        .order_by(GolfTournament.end_date.desc())
        .first()
    )

    if tournament:
        return redirect(url_for('golf.tournament_detail', tournament_id=tournament.id))

    flash('No completed tournaments yet.', 'info')
    return redirect(url_for('golf.index'))


# ============================================================================
# Season surfaces: the scorecard and the Record Room (DESIGN.md §8)
# ============================================================================

@golf_bp.route('/<league>/member')
def member_lookup():
    """The member switcher's landing: ``?user_id=`` on to the scorecard's own URL."""
    raw = request.args.get('user_id', '')
    season = request.args.get('season', '')
    # isdecimal(), not isdigit(): isdigit() passes characters int() refuses.
    if raw.isdecimal():
        return redirect(url_for(
            'golf.member_scorecard', user_id=int(raw),
            season=int(season) if season.isdecimal() else None,
        ))
    if _viewer_line():
        return redirect(url_for('golf.member_scorecard', user_id=current_user.id))
    return redirect(url_for('golf.index'))


@golf_bp.route('/<league>/member/<int:user_id>')
def member_scorecard(user_id):
    """A member's scorecard in the league: their season, the newest week first.

    Public like the sheet and the board. Secrecy is the lock's: until a week
    is revealed, nobody but the member is handed its pick. A member with no
    line in this league that season has no scorecard here.
    """
    season_year = _selected_season()
    league = g.golf_league
    member = db.get_or_404(User, user_id)
    seasons = sorted(db.session.scalars(
        select(GolfEnrollment.season_year).filter_by(user_id=user_id, league_id=league.id)
    ), reverse=True)
    if season_year not in seasons:
        abort(404)
    viewer_id = current_user.id if current_user.is_authenticated else None
    this_season = season_year == current_app.config['SEASON_YEAR']

    enrollments = season_enrollments(season_year, league.id)
    enrollment = next(e for e in enrollments if e.user_id == user_id)
    tournaments = season_tournaments(season_year)

    # The sheet's own event and lines, so the rank, the total and the week in
    # pencil are the ones the sheet is showing.
    event = live_event([t for t in tournaments if t.is_deadline_passed()])
    lines = None
    if event:
        lines = week_lines(event, tournament_picks(event.id, league.id),
                           tournament_results(event.id))
    sheet = build_sheet(enrollments, viewer_id, lines)

    picks = db.session.scalars(
        select(GolfPick)
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .options(
            contains_eager(GolfPick.tournament),
            joinedload(GolfPick.primary_player),
            joinedload(GolfPick.backup_player),
        )
        .where(GolfPick.user_id == user_id, GolfPick.league_id == league.id,
               GolfTournament.season_year == season_year)
    ).all()
    results = db.session.scalars(
        select(GolfTournamentResult)
        .join(GolfPick, and_(
            GolfPick.tournament_id == GolfTournamentResult.tournament_id,
            GolfTournamentResult.player_id.in_(
                [GolfPick.primary_player_id, GolfPick.backup_player_id]),
        ))
        .join(GolfTournament, GolfTournament.id == GolfPick.tournament_id)
        .where(GolfPick.user_id == user_id, GolfPick.league_id == league.id,
               GolfTournament.season_year == season_year)
    ).all()
    usage = {
        row.player_id: row.player for row in db.session.scalars(
            select(GolfSeasonPlayerUsage)
            .options(joinedload(GolfSeasonPlayerUsage.player))
            .filter_by(user_id=user_id, league_id=league.id, season_year=season_year)
        )
    }
    ledger = override_tally(
        season_year, league.id, [t.id for t in tournaments if revealed(t)],
        _room_names(enrollments),
    )

    next_tournament = _next_tournament(tournaments) if this_season else None
    card = build_scorecard(
        member, viewer_id, sheet, tournaments, picks, results, usage, ledger,
        enrollment.penalty_paid, league.penalty_per_incident, live=event, live_lines=lines,
        next_tournament=next_tournament,
    )
    return render_template('golf/member_scorecard.html',
        card=card,
        room={e.user_id: e.user for e in enrollments},
        selected_season=season_year,
        this_season=this_season,
        seasons=seasons,
        members=sorted(
            (e.user for e in enrollments), key=lambda user: user.get_display_name().casefold(),
        ),
        banked_weeks=sum(1 for t in tournaments if t.results_finalized),
        season_weeks=len(tournaments),
        next_lock=format_lock(next_tournament.pick_deadline) if next_tournament else None,
        field_open=bool(card.is_me and next_tournament and next_tournament.has_sufficient_field()),
    )


@golf_bp.route('/<league>/stats')
def record_room():
    """The Record Room: the league's season race, its lines, and the golfers' ledgers."""
    season_year = _selected_season()
    league = g.golf_league
    # The league's own seasons: a year it held a line in, and the configured one.
    seasons = sorted(
        set(db.session.scalars(select(GolfEnrollment.season_year)
                               .where(GolfEnrollment.league_id == league.id).distinct()))
        | {current_app.config['SEASON_YEAR']},
        reverse=True,
    )
    if season_year not in seasons:
        abort(404)
    viewer_id = current_user.id if current_user.is_authenticated else None

    enrollments = season_enrollments(season_year, league.id)
    names = _room_names(enrollments)
    race = season_race(season_year, league.id, names)
    room = {e.user_id: e.user for e in enrollments}
    progress = season_progress(season_year)

    # Final: every event banked, the champion fold leads the room.
    final = progress.total > 0 and progress.banked == progress.total
    champions, on_record = (_champions(season_year, [
        {'user': room[s['user_id']], 'name': s['name'], 'figure': f"${s['final']:,}"}
        for s in race['series'] if s['is_leader']
    ], league.slug) if final and race['series'] else ([], False))
    champion_line = _champion_line(
        on_record, season_year, league.slug,
        'The season is banked and not on the club’s record yet; the Commish closes it.',
        url_for('golf.index'), 'The Sheet')
    return render_template('golf/record_room.html',
        room=room,
        champions=champions,
        champion_line=champion_line,
        # A season with banked events and no money in them has no race to draw.
        has_race=race['max_value'] > 0,
        selected_season=season_year,
        this_season=season_year == current_app.config['SEASON_YEAR'],
        seasons=seasons,
        progress=progress,
        race=race,
        chart=race_chart_geometry(race, viewer_id=viewer_id if viewer_id in names else None),
        viewer_id=viewer_id,
        lines=superlatives(season_year, league.id, names),
        form=field_form(season_year, league.id),
        burn=burn_list(season_year, league.id),
        search_key=search_key,
    )


# ============================================================================
# Authenticated Routes
# ============================================================================

@golf_bp.route('/<league>/pick/<int:tournament_id>', methods=['GET', 'POST'])
@login_required
@enrollment_required('golf')
@golf_league_member_required
def make_pick(tournament_id):
    """Spend a Golfer: the week's primary and backup on the league's sheet."""
    tournament = db.get_or_404(GolfTournament, tournament_id)
    season_year = current_app.config['SEASON_YEAR']
    league = g.golf_league
    lock = format_lock(tournament.pick_deadline)

    # The week turns over at the lock (DESIGN.md §9): past it the pick is
    # closed and that week's board is open.
    if tournament.is_deadline_passed():
        flash(f'Picks for the {tournament.name} locked {lock}.', 'error')
        return redirect(url_for('golf.tournament_detail', tournament_id=tournament.id))

    field_open = tournament.has_sufficient_field()
    existing_pick = db.session.scalar(
        select(GolfPick).filter_by(user_id=current_user.id, league_id=league.id,
                                   tournament_id=tournament_id)
    )

    if request.method == 'POST':
        primary_id = request.form.get('primary_player_id', type=int)
        backup_id = request.form.get('backup_player_id', type=int)

        if not field_open:
            flash("That field isn't published yet. Picks open Tuesday.", 'error')
        elif not primary_id or not backup_id:
            flash('Name both a primary and a backup.', 'error')
        elif primary_id == backup_id:
            flash('Your primary and your backup must be two different golfers.', 'error')
        else:
            if existing_pick:
                existing_pick.primary_player_id = primary_id
                existing_pick.backup_player_id = backup_id
                existing_pick.updated_at = datetime.now(UTC)
                pick = existing_pick
            else:
                pick = GolfPick(
                    user_id=current_user.id,
                    league_id=league.id,
                    tournament_id=tournament_id,
                    primary_player_id=primary_id,
                    backup_player_id=backup_id,
                )
                db.session.add(pick)

            # Validate availability
            errors = pick.validate_availability(season_year)
            if errors:
                for error in errors:
                    flash(error, 'error')
                # Discard the invalid insert/mutation so it can't autoflush and
                # the re-rendered form shows persisted (valid) state (audit §2).
                db.session.rollback()
            else:
                db.session.commit()
                primary_player = db.session.get(GolfPlayer, primary_id)
                backup_player = db.session.get(GolfPlayer, backup_id)
                flash(
                    f'{primary_player.full_name()} is your pick for the {tournament.name}, '
                    f'with {backup_player.full_name()} as your backup. '
                    f'You can change it until {lock}.',
                    'success'
                )
                return redirect(url_for('golf.index'))

    # Every golfer the member has spent this season: struck in the field,
    # never filtered out of it (DESIGN.md §2.3).
    used = {
        usage.player_id: usage.player
        for usage in db.session.scalars(
            select(GolfSeasonPlayerUsage)
            .options(joinedload(GolfSeasonPlayerUsage.player))
            .filter_by(user_id=current_user.id, league_id=league.id, season_year=season_year)
        )
    }

    field = None
    if field_open:
        players = db.session.scalars(
            select(GolfPlayer)
            .join(GolfTournamentField, GolfTournamentField.player_id == GolfPlayer.id)
            .where(GolfTournamentField.tournament_id == tournament_id)
        ).all()
        ytd = ytd_earnings(season_year)
        top_ids = top_unspent_ids(ytd, used)
        top = {
            player.id: player
            for player in db.session.scalars(select(GolfPlayer).where(GolfPlayer.id.in_(top_ids)))
        } if top_ids else {}
        field = build_field(
            players,
            used,
            ytd,
            remaining_pct_map(season_year, league.id, [player.id for player in players]),
            spent_weeks(current_user.id, league.id, season_year),
            [top[player_id] for player_id in top_ids],
        )

    # The other sheet (ADR-075): a member of more than one league is told, on
    # each league's pick page, what this week holds on each other one. One
    # query per other line, never per golfer.
    other_sheets = [
        {
            'league': line.league,
            'pick': db.session.scalar(select(GolfPick).where(
                GolfPick.user_id == current_user.id,
                GolfPick.league_id == line.league_id,
                GolfPick.tournament_id == tournament.id,
            )),
            'url': url_for('golf.make_pick', league=line.league.slug, tournament_id=tournament.id),
        }
        for line in _viewer_lines() if line.league_id != league.id
    ]

    return render_template('golf/make_pick.html',
        tournament=tournament,
        lock=lock,
        field=field,
        used_count=len(used),
        existing_pick=existing_pick,
        other_sheets=other_sheets,
    )


@golf_bp.route('/<league>/my-picks')
@login_required
@enrollment_required('golf')
@golf_league_member_required
def my_picks():
    """The old pick-history address: the page is the member's scorecard now."""
    return redirect(url_for('golf.member_scorecard', user_id=current_user.id))


# ============================================================================
# Admin Routes
# ============================================================================

def _penalty_counts(season_year, league_id):
    """{user_id: flagged picks} on a league's sheet this season, one grouped
    query (ADR-034)."""
    return dict(
        db.session.query(GolfPick.user_id, func.count(GolfPick.id))
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .filter(
            GolfPick.penalty_triggered.is_(True),
            GolfPick.league_id == league_id,
            GolfTournament.season_year == season_year,
        )
        .group_by(GolfPick.user_id)
        .all()
    )


def _penalty_summary(enrollments, season_year, league):
    """owed / paid / outstanding per enrollee, from the derived count at the
    league's rate."""
    counts = _penalty_counts(season_year, league.id)
    summary = {}
    for e in enrollments:
        owed = counts.get(e.user_id, 0) * league.penalty_per_incident
        paid = e.penalty_paid or 0
        summary[e.user_id] = {'owed': owed, 'paid': paid, 'outstanding': max(0, owed - paid)}
    return summary


@golf_bp.route('/<league>/admin/')
@golf_admin_required
def admin_dashboard():
    """Golf admin overview for the league."""
    season_year = current_app.config['SEASON_YEAR']
    league = g.golf_league

    tournaments = GolfTournament.query.filter_by(season_year=season_year).all()
    upcoming_count = sum(1 for t in tournaments if t.status == 'upcoming')
    active_count = sum(1 for t in tournaments if t.status == 'active')
    complete_count = sum(1 for t in tournaments if t.status == 'complete')
    pending_finalization = [t for t in tournaments if t.status == 'complete' and not t.results_finalized]

    enrollments = season_enrollments(season_year, league.id)
    total_enrolled = len(enrollments)
    total_paid = sum(1 for e in enrollments if e.has_paid)
    banked_count = sum(1 for t in tournaments if t.results_finalized)
    penalties = _penalty_summary(enrollments, season_year, league)

    # The month's reads are platform admin's (Brad's ruling 10).
    now = get_current_time()
    return render_template('golf/admin/dashboard.html',
        tournaments=sorted(tournaments, key=lambda t: t.start_date),
        upcoming_count=upcoming_count,
        active_count=active_count,
        complete_count=complete_count,
        banked_count=banked_count,
        pending_finalization=sorted(pending_finalization, key=lambda t: t.start_date),
        total_enrolled=total_enrolled,
        total_paid=total_paid,
        penalty_pot=sum(p['owed'] for p in penalties.values()),
        penalty_outstanding=sum(p['outstanding'] for p in penalties.values()),
        # The API-usage meter: the month so far against the free tier.
        api_usage=read_api_usage(now) if current_user.is_admin else None,
        reads_month=now.strftime('%B %Y'),
    )


@golf_bp.route('/<league>/admin/tournaments')
@golf_admin_required
@golf_platform_admin_required
def admin_tournaments():
    """Tournament management page."""
    season_year = current_app.config['SEASON_YEAR']

    tournaments = season_tournaments(season_year)
    # One grouped query for the field sizes: no count per row.
    field_counts = dict(
        db.session.query(GolfTournamentField.tournament_id, func.count(GolfTournamentField.id))
        .join(GolfTournament, GolfTournamentField.tournament_id == GolfTournament.id)
        .filter(GolfTournament.season_year == season_year)
        .group_by(GolfTournamentField.tournament_id)
        .all()
    )

    return render_template('golf/admin/tournaments.html',
        tournaments=tournaments,
        field_counts=field_counts,
        banked_count=sum(1 for t in tournaments if t.results_finalized),
        to_settle=sum(1 for t in tournaments
                      if t.status == 'complete' and not t.results_finalized),
    )


@golf_bp.route('/<league>/admin/users')
@golf_admin_required
def admin_users():
    """Golf user management page: the league's roster."""
    season_year = current_app.config['SEASON_YEAR']

    # This league's season enrollees, the roster: never every platform user.
    enrollments = sorted(season_enrollments(season_year, g.golf_league.id),
                         key=lambda e: e.user.get_display_name().casefold())

    return render_template('golf/admin/users.html',
        enrollments=enrollments,
        total_paid=sum(1 for e in enrollments if e.has_paid),
        other_league=_other_league(g.golf_league),
    )


def _other_league(league):
    """The other sheet (two leagues exist, ADR-075): ``leagues()`` minus this one."""
    return next(other for other in leagues() if other.id != league.id)


@golf_bp.route('/<league>/admin/commissioner/<int:user_id>', methods=['POST'])
@golf_admin_required
@golf_platform_admin_required
def admin_commissioner(user_id):
    """The Roster's commissioner toggle (Brad's ruling 11): platform admin
    makes or removes a league commissioner on that league's line."""
    action = request.form.get('action')
    if action not in ('make', 'remove'):
        abort(400)
    line = get_enrollment(user_id, g.golf_league)
    if line is None:
        abort(404)
    line.is_admin = action == 'make'
    db.session.commit()
    name = line.user.get_display_name()
    if line.is_admin:
        flash(f'{name} holds the {g.golf_league.name} pen now.', 'success')
    else:
        flash(f'{name} no longer holds the {g.golf_league.name} pen.', 'success')
    return redirect(url_for('golf.admin_users'))


@golf_bp.route('/<league>/admin/move/<int:user_id>', methods=['POST'])
@golf_admin_required
@golf_platform_admin_required
def admin_move_line(user_id):
    """Fix a mis-join (platform admin only): move the member's line to the
    other league, while no pick is on it and the other sheet has no line of
    theirs. Past that, Brad hand-fixes in the shell."""
    league = g.golf_league
    line = get_enrollment(user_id, league)
    if line is None:
        abort(404)
    other = _other_league(league)
    name = line.user.get_display_name()
    season_year = current_app.config['SEASON_YEAR']
    has_pick = db.session.scalar(
        select(GolfPick.id)
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .where(GolfPick.user_id == user_id, GolfPick.league_id == league.id,
               GolfTournament.season_year == season_year)
        .limit(1))
    if has_pick is not None:
        flash(f'{name} already has a pick on the {league.name} this season, so the line '
              f'stays. A move past the first pick is a shell job.', 'error')
    elif get_enrollment(user_id, other) is not None:
        flash(f'{name} is already on the {other.name}; there is nothing to move.', 'error')
    else:
        # The pen is a sheet's appointment and does not travel with the line;
        # the paid mark travels only when the other sheet charges the same fee.
        dropped_paid = line.has_paid and other.entry_fee != league.entry_fee
        line.league_id = other.id
        line.is_admin = False
        if dropped_paid:
            line.has_paid = False
        db.session.commit()
        note = (f' Marked unpaid: the {other.name} fee is ${other.entry_fee}.'
                if dropped_paid else '')
        flash(f'Moved {name} to the {other.name}.{note}', 'success')
    return redirect(url_for('golf.admin_users'))


@golf_bp.route('/<league>/admin/payments')
@golf_admin_required
def admin_payments():
    """Payment tracking page: the league's tab, at the league's fee."""
    season_year = current_app.config['SEASON_YEAR']
    league = g.golf_league

    enrollments = sorted(season_enrollments(season_year, league.id),
                         key=lambda e: e.user.get_display_name().casefold())

    total_paid = sum(1 for e in enrollments if e.has_paid)
    total_unpaid = sum(1 for e in enrollments if not e.has_paid)
    total_collected = total_paid * league.entry_fee

    # Major cut/DQ side pot (ADR-034): owed/paid/outstanding per enrollment
    # from one grouped query, then the pot totals.
    penalty_summary = _penalty_summary(enrollments, season_year, league)
    total_penalty_pot = sum(s['owed'] for s in penalty_summary.values())
    total_penalty_collected = sum(s['paid'] for s in penalty_summary.values())

    return render_template('golf/admin/payments.html',
        enrollments=enrollments,
        total_paid=total_paid,
        total_unpaid=total_unpaid,
        total_collected=total_collected,
        penalty_summary=penalty_summary,
        total_penalty_pot=total_penalty_pot,
        total_penalty_collected=total_penalty_collected,
        penalty_per_incident=league.penalty_per_incident,
        blurb_limit=GolfLeague.blurb.type.length,
        fee_limit=ENTRY_FEE_LIMIT,
    )


# A typo guard on The Tab's fee field, in dollars; well inside the column.
ENTRY_FEE_LIMIT = 10_000


@golf_bp.route('/<league>/admin/terms', methods=['POST'])
@golf_admin_required
@golf_platform_admin_required
def admin_league_terms():
    """The Tab's terms form (platform admin only): the league's entry fee and
    its line on the join page. Paid marks stay as they are; a new fee reprices
    every line, paid and unpaid."""
    league = g.golf_league
    fee = request.form.get('entry_fee', type=int)
    blurb = request.form.get('blurb', '').strip()
    limit = GolfLeague.blurb.type.length
    if fee is None or not 0 <= fee <= ENTRY_FEE_LIMIT:
        flash(f'The entry fee is a whole number of dollars, 0 to {ENTRY_FEE_LIMIT:,}. '
              'Nothing was changed.', 'error')
    elif not 0 < len(blurb) <= limit:
        flash(f'The join page line is 1 to {limit} characters. Nothing was changed.', 'error')
    else:
        league.entry_fee, league.blurb = fee, blurb
        db.session.commit()
        flash(f'{league.name}: ${fee} a line, and the join page says "{blurb}"', 'success')
    return redirect(url_for('golf.admin_payments'))


@golf_bp.route('/<league>/admin/update-payment/<int:user_id>', methods=['POST'])
@golf_admin_required
def admin_update_payment(user_id):
    """Toggle golf payment status (AJAX) on the member's line in this league."""
    enrollment = get_enrollment(user_id, g.golf_league)
    if not enrollment:
        return jsonify({
            'success': False,
            'error': f'That member has no line on the {g.golf_league.name}.',
        }), 400

    data = request.get_json() or {}

    def _parse_non_negative_int(value):
        """Whole non-negative dollars only; reject floats/non-numeric — no silent
        truncation of a JSON float like 12.75 into 12. Negatives clamp to 0."""
        if isinstance(value, bool):
            raise ValueError
        if isinstance(value, int):
            return max(0, value)
        if isinstance(value, str):
            return max(0, int(value.strip()))  # int() rejects '12.5'/'abc'
        raise ValueError

    # Penalty-paid update (ADR-034) — handled independently of has_paid so a
    # penalty-only save never resets the entry fee.
    if 'penalty_paid' in data:
        try:
            enrollment.penalty_paid = _parse_non_negative_int(data['penalty_paid'])
        except (TypeError, ValueError):
            return jsonify({
                'success': False,
                'error': 'penalty_paid must be a non-negative integer',
            }), 400
    if 'has_paid' in data:
        enrollment.has_paid = bool(data['has_paid'])
    db.session.commit()
    return jsonify({
        'success': True,
        'has_paid': enrollment.has_paid,
        'penalty_paid': enrollment.penalty_paid,
    })


@golf_bp.route('/<league>/admin/override-pick', methods=['GET', 'POST'])
@golf_admin_required
def admin_override_pick():
    """Admin pick override page: picks on the league's sheet."""
    season_year = current_app.config['SEASON_YEAR']
    league = g.golf_league

    tournaments = (
        GolfTournament.query
        .filter_by(season_year=season_year)
        .filter(GolfTournament.status.in_(['upcoming', 'active', 'complete']))
        .order_by(GolfTournament.start_date)
        .all()
    )

    # The member select is this league's season enrollees: an override can only be
    # written for a member with a line (validated again on POST).
    users = sorted((e.user for e in season_enrollments(season_year, league.id)),
                   key=lambda u: u.get_display_name().casefold())

    selected_tournament = None
    selected_user = None
    field_players = []
    existing_pick = None
    used_player_ids = []
    pending_confirm = False
    consequence = None

    if request.method == 'POST':
        tournament_id = request.form.get('tournament_id', type=int)
        user_id = request.form.get('user_id', type=int)
        primary_id = request.form.get('primary_player_id', type=int)
        backup_id = request.form.get('backup_player_id', type=int)
        override_note = request.form.get('override_note', '').strip()

        if tournament_id and user_id and primary_id and backup_id:
            selected_tournament = db.session.get(GolfTournament, tournament_id)
            selected_user = db.session.get(User, user_id)

            if not (selected_tournament and selected_user):
                flash('Tournament or user not found.', 'error')
                return redirect(url_for('golf.admin_override_pick'))

            # Re-scope the POSTed tournament to the same season + statuses the
            # selectable list is built from — a crafted tournament_id must not
            # write a pick for another season while validating against this
            # season's enrollment/usage.
            if (selected_tournament.season_year != season_year
                    or selected_tournament.status not in ('upcoming', 'active', 'complete')):
                flash('Tournament is not eligible for admin overrides.', 'error')
                return redirect(url_for('golf.admin_override_pick'))

            existing_pick = db.session.scalar(select(GolfPick).filter_by(
                user_id=user_id, league_id=league.id, tournament_id=tournament_id))
            enrollment = get_enrollment(user_id, league)

            # Server-side eligibility validation (audit §2 HIGH): never trust the
            # disabled-option UI. Check field membership + season usage BEFORE
            # mutating anything, excluding the pick's own current players
            # (re-selecting them is legal). A failure mutates nothing.
            field_player_ids = {
                entry.player_id for entry in
                GolfTournamentField.query.filter_by(tournament_id=tournament_id)
            }
            used_player_ids = set(enrollment.get_used_player_ids()) if enrollment else set()
            if existing_pick:
                used_player_ids.discard(existing_pick.primary_player_id)
                used_player_ids.discard(existing_pick.backup_player_id)

            errors = []
            if primary_id == backup_id:
                errors.append('Primary and backup players must be different.')
            if primary_id not in field_player_ids:
                errors.append('Primary player is not in the tournament field.')
            if backup_id not in field_player_ids:
                errors.append('Backup player is not in the tournament field.')
            if primary_id in used_player_ids:
                errors.append('Primary player has already been used this season.')
            if backup_id in used_player_ids:
                errors.append('Backup player has already been used this season.')
            if not enrollment:
                # Never create enrollment rows from admin paths — admins add
                # users via Platform Admin → Enrollments first.
                errors.append(
                    f'That member has no line on the {g.golf_league.name}, so there is '
                    'nothing to override. They join it at /golf/join.'
                )

            if errors:
                for error in errors:
                    flash(error, 'error')
                # Discard any autoflush-pending state; re-render the form clean.
                db.session.rollback()
                return redirect(url_for(
                    'golf.admin_override_pick',
                    tournament_id=tournament_id, user_id=user_id,
                ))

            if selected_tournament.status == 'complete' and request.form.get('confirm') != '1':
                # The gate (U6): re-resolving a complete tournament rewrites the
                # member's money for the week and the season total, and at a
                # major the x1.5 and the missed-cut penalty re-fire. The first
                # POST says so and commits nothing; the confirm form below
                # re-posts the same selections with confirm=1.
                new_primary = db.session.get(GolfPlayer, primary_id)
                new_backup = db.session.get(GolfPlayer, backup_id)
                pending_confirm = True
                consequence = {
                    'member': selected_user.get_display_name(),
                    'event': selected_tournament.name,
                    'is_major': selected_tournament.is_major,
                    'current_total': enrollment.total_points or 0,
                    'current_points': existing_pick.points_earned if existing_pick else None,
                    'old_primary': existing_pick.primary_player.full_name() if existing_pick else None,
                    'old_backup': existing_pick.backup_player.full_name() if existing_pick else None,
                    'new_primary': new_primary.full_name(),
                    'new_backup': new_backup.full_name(),
                    'new_primary_id': primary_id,
                    'new_backup_id': backup_id,
                    'note': override_note,
                }
            else:
                # Validated — safe to mutate.
                if existing_pick:
                    # Clear old resolution for completed tournaments
                    if selected_tournament.status == 'complete':
                        existing_pick.clear_resolution(season_year)
                    existing_pick.primary_player_id = primary_id
                    existing_pick.backup_player_id = backup_id
                    existing_pick.admin_override = True
                    existing_pick.admin_override_note = override_note or 'Admin override'
                    existing_pick.updated_at = datetime.now(UTC)
                    pick = existing_pick
                else:
                    pick = GolfPick(
                        user_id=user_id,
                        league_id=league.id,
                        tournament_id=tournament_id,
                        primary_player_id=primary_id,
                        backup_player_id=backup_id,
                        admin_override=True,
                        admin_override_note=override_note or 'Admin override',
                    )
                    db.session.add(pick)

                # Re-resolve for completed tournaments (enrollment guaranteed above).
                # A failed resolve leaves cleared resolution + stale totals — roll the
                # whole override back rather than persist that inconsistent state.
                if selected_tournament.status == 'complete':
                    db.session.flush()
                    if not pick.resolve_pick():
                        db.session.rollback()
                        flash(
                            'Override could not be resolved — result data is missing '
                            'for the selected players.',
                            'error',
                        )
                        return redirect(url_for(
                            'golf.admin_override_pick',
                            tournament_id=tournament_id, user_id=user_id,
                        ))
                    enrollment.calculate_total_points()

                db.session.commit()

                primary_player = db.session.get(GolfPlayer, primary_id)
                backup_player = db.session.get(GolfPlayer, backup_id)
                flash(
                    f'Override saved for {selected_user.username}: '
                    f'{primary_player.full_name()} / {backup_player.full_name()}',
                    'success'
                )
                return redirect(url_for('golf.admin_override_pick'))

    # For GET or when loading form data (a pending confirm re-renders the
    # form around the POSTed selection).
    if pending_confirm:
        tournament_id, user_id = selected_tournament.id, selected_user.id
    else:
        tournament_id = request.args.get('tournament_id', type=int)
        user_id = request.args.get('user_id', type=int)

    if tournament_id:
        selected_tournament = db.session.get(GolfTournament, tournament_id)
        if selected_tournament:
            field_entries = (
                GolfTournamentField.query
                .filter_by(tournament_id=tournament_id)
                .join(GolfPlayer)
                .order_by(GolfPlayer.last_name)
                .all()
            )
            field_players = [entry.player for entry in field_entries]

    if user_id:
        selected_user = db.session.get(User, user_id)
        if selected_user:
            enrollment = get_enrollment(user_id, league)
            used_player_ids = enrollment.get_used_player_ids() if enrollment else []

            if tournament_id:
                existing_pick = db.session.scalar(select(GolfPick).filter_by(
                    user_id=user_id, league_id=league.id, tournament_id=tournament_id))
                # The pick's own players aren't "used" for its own edit — drop
                # them so the form doesn't render them disabled (audit §2).
                if existing_pick:
                    used_player_ids = [
                        pid for pid in used_player_ids
                        if pid not in (existing_pick.primary_player_id,
                                       existing_pick.backup_player_id)
                    ]

    # Recent overrides, with the member, the event and both golfers loaded.
    recent_overrides = db.session.scalars(
        select(GolfPick)
        .options(
            joinedload(GolfPick.user),
            joinedload(GolfPick.tournament),
            joinedload(GolfPick.primary_player),
            joinedload(GolfPick.backup_player),
        )
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .filter(GolfPick.admin_override.is_(True), GolfPick.league_id == league.id,
                GolfTournament.season_year == season_year)
        .order_by(GolfPick.updated_at.desc())
        .limit(10)
    ).all()
    override_count = db.session.scalar(
        select(func.count(GolfPick.id))
        .join(GolfTournament, GolfPick.tournament_id == GolfTournament.id)
        .filter(GolfPick.admin_override.is_(True), GolfPick.league_id == league.id,
                GolfTournament.season_year == season_year)
    )

    return render_template('golf/admin/override_pick.html',
        tournaments=tournaments,
        users=users,
        selected_tournament=selected_tournament,
        selected_user=selected_user,
        field_players=field_players,
        existing_pick=existing_pick,
        used_player_ids=used_player_ids,
        recent_overrides=recent_overrides,
        override_count=override_count,
        pending_confirm=pending_confirm,
        consequence=consequence,
    )


@golf_bp.route('/<league>/admin/process-results/<int:tournament_id>', methods=['POST'])
@golf_admin_required
@golf_platform_admin_required
def admin_process_results(tournament_id):
    """Manually process results for a completed tournament (every league's picks)."""
    from games.golf.services.sync import SlashGolfAPI, TournamentSync

    tournament = db.get_or_404(GolfTournament, tournament_id)
    if tournament.status != 'complete':
        flash('Tournament must be complete before processing results.', 'error')
        return redirect(url_for('golf.admin_tournaments'))

    api_key = current_app.config.get('SLASHGOLF_API_KEY', '')
    sync_mode = current_app.config.get('SYNC_MODE', 'standard')
    api = SlashGolfAPI(api_key, sync_mode=sync_mode)
    sync = TournamentSync(api, sync_mode=sync_mode)
    processed = sync.process_tournament_picks(tournament)

    flash(f'Processed results for {processed} picks.', 'success')
    return redirect(url_for('golf.admin_tournaments'))
