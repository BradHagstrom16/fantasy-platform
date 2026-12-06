"""
CFB Survivor Pool — Routes
==============================
All route handlers for the CFB Survivor Pool game.
Mounted at /cfb/ via blueprint url_prefix.
"""
import logging
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    abort,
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
from sqlalchemy.orm import contains_eager, joinedload

from extensions import db
from games.cfb import cfb_bp
from games.cfb.constants import (
    FBS_MASTER_TEAMS,
    next_pool_week,
    pool_week_name,
    season_schedule,
)
from games.cfb.models import CfbEnrollment, CfbGame, CfbPick, CfbTeam, CfbWeek
from games.cfb.services import board as board_service
from games.cfb.services import weeks as week_reads
from games.cfb.services.card import build_player_card, build_season_ledger
from games.cfb.services.enrollment import get_enrollment
from games.cfb.services.field import build_field
from games.cfb.services.game_logic import (
    calculate_cumulative_spread,
    get_elimination_weeks,
    get_game_for_team,
    get_official_standings,
    get_used_team_ids,
    get_week_user_statuses,
    pick_distribution,
    pool_teams_by_conference,
    process_autopicks,
    process_week_results,
    reverse_game_grade,
)
from games.cfb.services.history import get_season_2025
from games.cfb.services.moments import (
    cfp_reset_card,
    cfp_reset_moment_due,
    elimination_moment_due,
    mark_cfp_reset_seen,
    mark_elimination_seen,
    reset_week,
    run_end_line,
    run_end_week,
)
from games.cfb.services.payment import payment_nudge_for
from games.cfb.services.receipts import send_pick_receipt
from games.cfb.services.reminders import push_survivor_verdicts
from games.cfb.services.score_fetcher import ScoreFetcher
from games.cfb.services.season_state import champion_decided
from games.cfb.services.slate import build_slate
from games.cfb.services.week_state import (
    LOCKED,
    OVERLAP,
    VERDICT,
    pick_week,
    room_weeks,
)
from games.cfb.utils import (
    deadline_has_passed,
    format_deadline,
    format_deadline_short,
    format_relative,
    get_cfp_eliminated_teams,
    get_current_time,
    get_display_helpers,
    get_utc_time,
    get_week_display_name,
    is_autopick,
    is_week_playoff,
    make_aware,
    parse_form_datetime,
    safe_is_after,
    to_pool_time,
)
from games.common import enrollment_required, game_must_be_open
from models import User

logger = logging.getLogger(__name__)


# ============================================================================
# Decorators
# ============================================================================

def cfb_admin_required(f):
    """Decorator requiring CFB admin access.

    Two-tier check: platform admin (User.is_admin) always passes.
    Otherwise requires CfbEnrollment.is_admin for the current season.
    """
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.is_admin:
            return f(*args, **kwargs)
        season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
        enrollment = CfbEnrollment.query.filter_by(
            user_id=current_user.id, season_year=season_year
        ).first()
        if not enrollment or not enrollment.is_admin:
            flash('CFB admin access required.', 'error')
            return redirect(url_for('cfb.index'))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================================
# Context Processor
# ============================================================================

@cfb_bp.context_processor
def inject_cfb_globals():
    """Inject CFB-specific variables into all CFB templates."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    entry_fee = current_app.config.get('CFB_ENTRY_FEE', 25)

    cfb_enrollment = None
    if current_user.is_authenticated:
        cfb_enrollment = CfbEnrollment.query.filter_by(
            user_id=current_user.id, season_year=season_year
        ).first()

    # The sub-nav "Pick" pill target: the pick week (the active week while
    # its deadline is ahead — one definition, games/cfb/services/week_state),
    # but only when the viewer can actually act on it (enrolled, not
    # eliminated). Resolved here because the week is otherwise not exposed
    # to base.html; a None target hides the pill so it never links to a
    # route that would just redirect.
    cfb_pick_target = None
    if cfb_enrollment and not cfb_enrollment.is_eliminated:
        cfb_pick_target = pick_week()
    # Everyone else (a visitor, a member out of the pool, a non-member) gets
    # the read-only slate in the same slot (DESIGN.md 9.16), never both.
    cfb_slate_target = None if cfb_pick_target else pick_week()

    helpers = get_display_helpers()

    return {
        'body_class': 'game-cfb',
        'cfb_season_year': season_year,
        'cfb_entry_fee': entry_fee,
        'cfb_enrollment': cfb_enrollment,
        # "Settle the Tab": available to every CFB template but only renders
        # where templates/_settle_tab.html is included (index, pick, my-picks).
        # No extra query — cfb_enrollment is already in hand.
        'payment_nudge': payment_nudge_for(
            cfb_enrollment, getattr(current_user, 'is_admin', False)),
        'cfb_current_time': get_current_time(),
        'cfb_pick_target': cfb_pick_target,
        'cfb_slate_target': cfb_slate_target,
        **helpers,
        'format_deadline': format_deadline,
        'to_pool_time': to_pool_time,
    }


# ============================================================================
# Before Request
# ============================================================================

@cfb_bp.before_request
def cfb_before_request():
    """CFB before-request hook. Pass-through for now.

    Formerly stashed the active week on ``g`` for templates, but nothing
    ever read it (audit §7/§9); removed the dead query + bare-except.
    """
    pass


# ============================================================================
# Public Routes
# ============================================================================

def _games_by_team(week_id):
    """{team_id: game} for one week (both sides of every game)."""
    by_team = {}
    for game in CfbGame.query.filter_by(week_id=week_id).all():
        if game.home_team_id:
            by_team[game.home_team_id] = game
        if game.away_team_id:
            by_team[game.away_team_id] = game
    return by_team


def _pick_state(pick, game):
    """The per-pick state the standings chips and the lead panel share:
    survived / lost / no_contest / pending (DESIGN.md 4.1, per game)."""
    if pick.is_correct is True:
        return 'survived'
    if pick.is_correct is False:
        return 'lost'
    if game is not None and game.is_no_contest:
        return 'no_contest'
    return 'pending'


def _matchup(game):
    return f'{game.get_away_team_display()} at {game.get_home_team_display()}'


def _lead_card(room, games_by_team, viewer_pick, enrollment, run_end=None):
    """The room's lead panel (DESIGN.md 4.1, 9.2; ruled 2026-09-08): the
    reveal week while it is unfinished (LOCKED, or the overlap with the
    next week's call) or its verdict while nothing newer is open. Headline
    (the week and its verdict or what is left) → supporting line opening
    on the week's state word → the viewer's own line; no eyebrow above the
    headline (ADR-066). Copy is factual, stoic, and never guesses a time it
    does not have.

    ``run_end`` is the week the viewer's run ended, once final
    (``moments.run_end_week``). On that week's card the viewer's own line
    closes with ``run_end_line`` (the weekly call's eliminated note says it
    in the overlap); on its verdict the card itself is ``ended``, a step
    down the ramp with an ash rule (the Observer's Seat, §6.14)."""
    lead = room.lead
    label = get_week_display_name(lead)
    card = {
        'tone': 'pending',
        'pick': None,
        'no_pick_line': None,
        'next_line': None,
        'run_end_line': None,
        'ended': False,
        # Lives ride the aside only when no weekly call follows (the call's
        # status row already carries them in the overlap).
        'show_lives': enrollment is not None and room.state != OVERLAP,
    }
    if run_end is not None and run_end.id == lead.id and room.state != OVERLAP:
        card['run_end_line'] = run_end_line(lead.week_number)
    game = games_by_team.get(viewer_pick.team_id) if viewer_pick else None
    state = _pick_state(viewer_pick, game) if viewer_pick else None
    if viewer_pick is not None:
        pick_label = viewer_pick.team.name
        if game is not None and game.get_spread_for_team(viewer_pick.team_id) is not None:
            spread = game.get_spread_for_team(viewer_pick.team_id)
            pick_label = f'{viewer_pick.team.name} ({spread:+.1f})'
        card['pick'] = {'label': pick_label, 'state': state}

    if room.state == VERDICT:
        card['state'] = 'Final'
        team = viewer_pick.team.name if viewer_pick else None
        opponent = None
        score = ''
        if game is not None and viewer_pick is not None:
            mine_home = game.home_team_id == viewer_pick.team_id
            opponent = (game.get_away_team_display() if mine_home
                        else game.get_home_team_display())
            if game.home_score is not None and game.away_score is not None:
                mine = game.home_score if mine_home else game.away_score
                theirs = game.away_score if mine_home else game.home_score
                score = f', {mine}–{theirs}'
        if enrollment is None:
            card['headline'] = 'In the books.'
            card['derivation'] = None
            card['tone'] = 'neutral'
        elif viewer_pick is None:
            card['headline'] = 'No pick.'
            card['derivation'] = 'No pick was filed.'
            card['tone'] = 'lost'
        elif state == 'survived':
            card['headline'] = 'Survived.'
            card['derivation'] = f'{team} beat {opponent}{score}.' if opponent else f'{team} won.'
            card['tone'] = 'survived'
        elif state == 'lost':
            card['headline'] = 'Eliminated.' if enrollment.is_eliminated else 'Lost a life.'
            card['derivation'] = f'{team} fell to {opponent}{score}.' if opponent else f'{team} lost.'
            card['tone'] = 'lost'
        elif state == 'no_contest':
            card['headline'] = 'No contest.'
            card['derivation'] = f"{team}'s game was ruled a no contest."
        else:
            card['headline'] = 'In the books.'
            card['derivation'] = None
        # The next pool week, past a no-pick week (Army-Navy, ADR-071).
        season_year = week_reads.current_season()
        following_number = next_pool_week(season_year, lead.week_number)
        following = week_reads.week_by_number(following_number)
        if card['run_end_line']:
            # The pool's next week is no longer the viewer's to open.
            card['ended'] = True
        elif following is not None and CfbGame.query.filter_by(week_id=following.id).count():
            card['next_line'] = f'{get_week_display_name(following)} opens with its lines.'
        else:
            card['next_line'] = (f'{pool_week_name(season_year, following_number)} '
                                 'is not on the board yet.')
        card['headline'] = f"{label}: {card['headline']}"
        return card

    pending = room.pending
    n = len(pending)
    card['state'] = 'Locked'
    if 0 < n <= 3:
        card['headline'] = f"{label}: {' · '.join(_matchup(g) for g in pending)}"
    elif n > 3:
        card['headline'] = f'{label}: {n} games to go'
    else:
        card['headline'] = f'{label}: Awaiting the verdict'
    timed = [g for g in pending if g.game_time is not None]
    if n == 1 and timed:
        when = format_deadline_short(timed[0].game_time)
        if make_aware(timed[0].game_time) > get_current_time():
            card['derivation'] = f'Kickoff {when}.'
        else:
            card['derivation'] = f'Kicked off {when}. Verdict pending.'
    elif timed:
        last = max(g.game_time for g in timed)
        card['derivation'] = f'Last kickoff {format_deadline_short(last)}.'
    else:
        card['derivation'] = 'Verdict pending.'
    if enrollment is not None and viewer_pick is None:
        # Same fact the lounge states ("The Commish is assigning your pick
        # under the missed-pick rule"), in the room's terser register.
        card['no_pick_line'] = 'No pick on the board. The missed-pick rule applies.'
    return card


@cfb_bp.route('/')
def index():
    """Season standings page."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)

    # One definition of "which week" for the room and the lounge
    # (games/cfb/services/week_state, DESIGN.md 10.5). The weekly call
    # follows the pick week (the active week while it is open); the lead
    # panel and the standings follow the reveal week (Brad's rulings
    # 2026-09-07 / 2026-09-08).
    room = room_weeks()
    call_week = room.pick
    active_week = week_reads.active_week()

    viewer_enrollment = None
    if current_user.is_authenticated:
        viewer_enrollment = CfbEnrollment.query.filter_by(
            user_id=current_user.id, season_year=season_year
        ).first()

    user_pick = None
    user_pick_spread = None
    games_by_team = _games_by_team(call_week.id) if call_week else {}

    if call_week and current_user.is_authenticated:
        user_pick = CfbPick.query.filter_by(
            user_id=current_user.id, week_id=call_week.id
        ).first()
        if user_pick:
            game = games_by_team.get(user_pick.team_id)
            if game:
                user_pick_spread = game.get_spread_for_team(user_pick.team_id)

    # The reveal week's picks stay on the board with their own state
    # (LOCKED = pending, VERDICT = survived / lost, DESIGN.md 4.1) until the
    # next week locks.
    reveal_week = room.reveal
    week_picks = {}
    show_picks = reveal_week is not None
    reveal_games_by_team = {}
    viewer_reveal_pick = None
    if reveal_week:
        reveal_games_by_team = (
            games_by_team if call_week and reveal_week.id == call_week.id
            else _games_by_team(reveal_week.id)
        )
        all_picks = (
            CfbPick.query.filter_by(week_id=reveal_week.id)
            .options(joinedload(CfbPick.team))
            .all()
        )
        for pick in all_picks:
            game = reveal_games_by_team.get(pick.team_id)
            label = pick.team.name
            if game and game.get_spread_for_team(pick.team_id) is not None:
                label = f"{pick.team.name} ({game.get_spread_for_team(pick.team_id):+.1f})"
            week_picks[pick.user_id] = {
                'label': label, 'state': _pick_state(pick, game)}
            if current_user.is_authenticated and pick.user_id == current_user.id:
                viewer_reveal_pick = pick
    reveal_note = room.note

    # The Observer's Seat (§6.14, ADR-078): the lead card carries it while
    # it is the week the viewer's run ended, and plays it once.
    lead_card = None
    if room.state in (LOCKED, OVERLAP, VERDICT):
        run_end = run_end_week(viewer_enrollment)
        lead_card = _lead_card(
            room, reveal_games_by_team, viewer_reveal_pick, viewer_enrollment,
            run_end=run_end)
        lead_card['moment'] = bool(
            lead_card['run_end_line']
            and elimination_moment_due(viewer_enrollment, run_end=run_end))

    # The Clean Sheet (6.14): the reset card while the room is in the first
    # playoff week, which plays the reset once for a member still standing.
    reset = reset_week()
    reset_card = cfp_reset_card(reset, viewer_enrollment) if reset else None
    reset_moment = bool(reset_card) and cfp_reset_moment_due(viewer_enrollment, reset)

    # Official standings order + competition ranks via the central helper
    # (shared with the lounge -- DESIGN.md 10.5 room/lounge consistency).
    enrollments, standings_ranks = get_official_standings(season_year)

    eliminated_enrollments = sorted(
        CfbEnrollment.query
        .filter_by(season_year=season_year, is_eliminated=True)
        .options(joinedload(CfbEnrollment.user))
        .all(),
        key=lambda e: e.get_display_name().lower(),
    )

    # Current user's standing among active survivors (competition rank --
    # exact (lives, spread) ties share; surfaced in the weekly-call status
    # row). None when the viewer is anonymous or eliminated.
    current_user_rank = None
    if current_user.is_authenticated:
        for e in enrollments:
            if e.user_id == current_user.id:
                current_user_rank = standings_ranks[e.id]
                break

    # The championship page: a sole survivor, once the week has settled
    # (until then the whole-pool revival can still bring the field back).
    # The page names enrollments[0], so the standings read above must hold
    # that one survivor too: a grading commit can land between the reads.
    is_champion_page = len(enrollments) == 1 and champion_decided(season_year)
    champion_picks = []
    champion_correct = 0
    weeks_played = 0

    if is_champion_page:
        champion = enrollments[0]
        champion_picks = (
            CfbPick.query.filter_by(user_id=champion.user_id)
            .join(CfbWeek)
            .filter(CfbWeek.season_year == season_year)
            .options(contains_eager(CfbPick.week), joinedload(CfbPick.team))
            .order_by(CfbWeek.week_number)
            .all()
        )
        champion_correct = sum(1 for p in champion_picks if p.is_correct is True)
        weeks_played = len(week_reads.complete_weeks(season_year))

        champion_week_ids = {p.week_id for p in champion_picks}
        champion_games_by_team = {}
        for game in CfbGame.query.filter(CfbGame.week_id.in_(champion_week_ids)).all():
            if game.home_team_id:
                champion_games_by_team[(game.week_id, game.home_team_id)] = game
            if game.away_team_id:
                champion_games_by_team[(game.week_id, game.away_team_id)] = game

        for pick in champion_picks:
            game = champion_games_by_team.get((pick.week_id, pick.team_id))
            pick.spread = game.get_spread_for_team(pick.team_id) if game else None

    total_participants = CfbEnrollment.query.filter_by(season_year=season_year).count()
    entry_fee = current_app.config.get('CFB_ENTRY_FEE', 25)
    prize_pool = total_participants * entry_fee

    # The eligible pool, grouped by conference (the "which teams can I pick
    # from?" answer for a first-time visitor). Viewer-aware: an enrolled
    # member's spent teams are struck through -- reuse the phase-aware used-set
    # helper (exclude_current=False mirrors My Picks' season-used semantics and
    # auto-handles the CFP reset).
    pool_by_conference, pool_total, pool_conference_count = pool_teams_by_conference()
    viewer_used_team_ids = set()
    if active_week is not None and current_user.is_authenticated:
        viewer_used_team_ids = get_used_team_ids(
            current_user.id, active_week, exclude_current=False
        )

    return render_template(
        'cfb/index.html',
        call_week=call_week,
        lead_week=room.lead,
        lead_card=lead_card,
        reset_card=reset_card,
        reset_moment=reset_moment,
        user_pick=user_pick,
        user_pick_spread=user_pick_spread,
        enrollments=enrollments,
        standings_ranks=standings_ranks,
        eliminated_enrollments=eliminated_enrollments,
        current_user_rank=current_user_rank,
        week_picks=week_picks,
        show_picks=show_picks,
        reveal_week=reveal_week,
        reveal_note=reveal_note,
        is_champion_page=is_champion_page,
        champion_picks=champion_picks,
        champion_correct=champion_correct,
        weeks_played=weeks_played,
        total_participants=total_participants,
        prize_pool=prize_pool,
        pool_by_conference=pool_by_conference,
        pool_total=pool_total,
        pool_conference_count=pool_conference_count,
        viewer_used_team_ids=viewer_used_team_ids,
    )


@cfb_bp.route('/join', methods=['GET', 'POST'])
@login_required
@game_must_be_open('cfb')
def join():
    """Enrollment page for CFB Survivor."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    existing = CfbEnrollment.query.filter_by(
        user_id=current_user.id, season_year=season_year
    ).first()
    if existing:
        flash('You are already enrolled in the CFB Survivor Pool!', 'info')
        return redirect(url_for('cfb.index'))

    if request.method == 'POST':
        # No per-pool name: the member stands under their one platform
        # display name (ADR-057), edited on /profile.
        enrollment = CfbEnrollment(
            user_id=current_user.id,
            season_year=season_year,
        )
        db.session.add(enrollment)
        db.session.commit()
        flash('Welcome to the CFB Survivor Pool!', 'success')
        return redirect(url_for('cfb.index'))

    return render_template('cfb/join.html')


@cfb_bp.route('/results')
@cfb_bp.route('/results/<int:week_number>')
def weekly_results(week_number=None):
    """Weekly results page with week navigation."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    current_time = get_current_time()

    all_weeks = week_reads.season_weeks(season_year)
    viewable_weeks = []
    for w in all_weeks:
        deadline = make_aware(w.deadline)
        if deadline_has_passed(deadline):
            viewable_weeks.append(w)

    if week_number is None:
        if viewable_weeks:
            week_number = viewable_weeks[-1].week_number
        else:
            flash('No weekly results available yet. Check back after the first week deadline.', 'info')
            return redirect(url_for('cfb.index'))

    week = week_reads.week_by_number(week_number, season_year)
    if week is None:
        abort(404)
    deadline = make_aware(week.deadline)

    if current_time <= deadline:
        flash(
            f'Week {week_number} results will be available after the deadline.',
            'warning',
        )
        return redirect(url_for('cfb.index'))

    picks = (
        CfbPick.query.filter_by(week_id=week.id)
        .join(User)
        .options(contains_eager(CfbPick.user), joinedload(CfbPick.team))
        .order_by(func.lower(User.username))
        .all()
    )
    for pick in picks:
        pick.is_autopick = is_autopick(pick, week)

    games = CfbGame.query.filter_by(week_id=week.id).all()
    game_results = {}
    for game in games:
        if game.home_team:
            game_results[game.home_team_id] = {
                'opponent': game.get_away_team_display(),
                'won': game.home_team_won,
                'was_home': True,
                'spread': game.get_spread_for_team(game.home_team_id),
                'home_score': game.home_score,
                'away_score': game.away_score,
                'no_contest': bool(game.is_no_contest),
            }
        if game.away_team:
            game_results[game.away_team_id] = {
                'opponent': game.get_home_team_display(),
                'won': not game.home_team_won if game.home_team_won is not None else None,
                'was_home': False,
                'spread': game.get_spread_for_team(game.away_team_id),
                'home_score': game.home_score,
                'away_score': game.away_score,
                'no_contest': bool(game.is_no_contest),
            }

    # All enrollments for this season
    all_enrollments = (
        CfbEnrollment.query
        .filter_by(season_year=season_year)
        .join(User)
        .options(contains_eager(CfbEnrollment.user))
        .order_by(func.lower(User.username))
        .all()
    )
    users_who_picked = {pick.user_id for pick in picks}
    enrollments_no_pick = [e for e in all_enrollments if e.user_id not in users_who_picked]

    # Avatar + display-name conformance: the table renders the
    # enrollment display name, never User.username (transient attr).
    enrollment_by_user = {e.user_id: e for e in all_enrollments}
    for pick in picks:
        enrollment = enrollment_by_user.get(pick.user_id)
        pick.display_name = (
            enrollment.get_display_name() if enrollment
            else pick.user.username
        )
        pick.enrollment_id = enrollment.id if enrollment else None

    # A No Contest pick is a permanent push: never graded (is_correct
    # stays None), counts as survived, and must not read as pending.
    for pick in picks:
        game = game_results.get(pick.team_id)
        pick.is_no_contest = bool(game and game['no_contest'])

    correct_picks_list = [
        p for p in picks if p.is_correct is True or p.is_no_contest
    ]
    incorrect_picks_list = [p for p in picks if p.is_correct is False]
    pending_picks_list = [
        p for p in picks if p.is_correct is None and not p.is_no_contest
    ]

    # Per-week lives from CfbWeekOutcome snapshots (enrollment-state
    # fallback for in-progress weeks) — never recomputed from pick
    # history, which cannot see no-pick penalties or revivals (§8.19).
    user_statuses = get_week_user_statuses(week, all_enrollments, picks)
    default_status = {
        'lives': 2, 'is_eliminated': False, 'eliminated_this_week': False,
        'lost_life': False, 'no_pick': False,
    }

    for pick in picks:
        status = user_statuses.get(pick.user_id, default_status)
        pick.lives_after = status['lives']
        pick.was_eliminated = status['is_eliminated']

    # The Field is this week's story. A player already out before this
    # week has no call to make, so they leave the Field for the quiet
    # "Already Out" list; a player who missed THIS week's pick (and paid
    # the no-pick penalty for it) stays in the Field.
    field_no_pick = []
    already_out = []
    for enrollment in enrollments_no_pick:
        status = user_statuses.get(enrollment.user_id, default_status)
        enrollment.lives_after = status['lives']
        enrollment.was_eliminated = status['is_eliminated']
        enrollment.nopick_penalty = status['no_pick']
        if status['is_eliminated'] and not status['eliminated_this_week']:
            already_out.append(enrollment)
        else:
            field_no_pick.append(enrollment)

    out_weeks = get_elimination_weeks(
        [e.user_id for e in already_out], week.week_number
    )
    for enrollment in already_out:
        enrollment.out_week = out_weeks.get(enrollment.user_id)

    # Rows render display names, so they sort by display name (the DB
    # orders by the never-shown username, which reads as random).
    picks.sort(key=lambda p: p.display_name.casefold())
    field_no_pick.sort(key=lambda e: e.get_display_name().casefold())
    already_out.sort(key=lambda e: e.get_display_name().casefold())

    # From the statuses, not the losing picks: a player an earlier week put
    # out can still hold a losing pick here, and it costs no life. A row
    # written before the grader learned that still reads lost_life, so a
    # player with an earlier elimination is left out here too.
    lost_pickers = [
        p.user_id for p in picks
        if user_statuses.get(p.user_id, default_status)['lost_life']
    ]
    out_earlier = get_elimination_weeks(lost_pickers, week.week_number)
    lost_life_count = sum(
        1 for uid in lost_pickers if uid not in out_earlier
    ) + sum(1 for e in field_no_pick if e.nopick_penalty)
    field_alive = sum(1 for p in picks if not p.was_eliminated) + sum(
        1 for e in field_no_pick if not e.was_eliminated
    )

    eliminated_this_week = [
        e for e in all_enrollments
        if user_statuses.get(e.user_id, {}).get('eliminated_this_week')
    ]

    current_user_pick = None
    current_user_nopick = None
    current_user_out = None
    if current_user.is_authenticated:
        current_user_pick = next(
            (p for p in picks if p.user_id == current_user.id), None
        )
        # A no-pick enrollment still carries the player's survivor state
        # (lives_after / was_eliminated) -- surface it so the "Your Verdict"
        # lead answers "am I alive?" even when the user missed the slate.
        # A player already out gets the observer card instead (§9.12).
        if current_user_pick is None:
            current_user_nopick = next(
                (e for e in field_no_pick if e.user_id == current_user.id),
                None,
            )
            current_user_out = next(
                (e for e in already_out if e.user_id == current_user.id),
                None,
            )

    # The Observer's Seat (§6.14, ADR-078): on the week the viewer's run
    # ended, their verdict closes with the closing line a step down the ramp,
    # and plays the moment once.
    run_end_text = None
    run_moment = False
    if current_user.is_authenticated:
        viewer_enrollment = enrollment_by_user.get(current_user.id)
        run_end = run_end_week(viewer_enrollment)
        if run_end is not None and run_end.id == week.id:
            run_end_text = run_end_line(week.week_number)
            run_moment = elimination_moment_due(
                viewer_enrollment, run_end=run_end) is not None

    distribution = pick_distribution(picks, games)

    return render_template(
        'cfb/weekly_results.html',
        week=week,
        picks=picks,
        viewable_weeks=viewable_weeks,
        correct_picks=correct_picks_list,
        incorrect_picks=incorrect_picks_list,
        pending_picks=pending_picks_list,
        game_results=game_results,
        field_no_pick=field_no_pick,
        already_out=already_out,
        eliminated_this_week=eliminated_this_week,
        lost_life_count=lost_life_count,
        field_alive=field_alive,
        field_total=len(picks) + len(enrollments_no_pick),
        current_user_pick=current_user_pick,
        current_user_nopick=current_user_nopick,
        current_user_out=current_user_out,
        run_end_line=run_end_text,
        run_moment=run_moment,
        distribution=distribution,
    )


@cfb_bp.route('/history')
def history():
    """The First Season: read-only 2025 archive (public, like standings).

    Spec: docs/superpowers/specs/2026-07-30-cfb-2025-history-ledger-design.md.
    Standings arrive pre-sorted in the snapshot; nothing here sorts or writes.
    """
    season = get_season_2025()
    return render_template(
        'cfb/history.html',
        season=season['season'],
        champion=season['champion'],
        standings=season['standings'],
        attrition=season['attrition'],
    )


@cfb_bp.route('/field')
def field():
    """The Field (DESIGN.md 9.15): the spent board, the cut week by week,
    and most backed, from weeks past their deadline only (9.9). Public, like
    standings and results. Everything is built in services/field.py."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    field_board = build_field(season_year)
    # The viewer's own spent lines carry the You tag (7.2's current-user
    # crimson). The board lists survivors only, so an eliminated viewer, like
    # a visitor, gets none.
    viewer_user_id = current_user.id if current_user.is_authenticated else None
    viewer_team_ids = {
        line.team.id
        for conf in field_board.board for line in conf.lines
        if any(s.enrollment.user_id == viewer_user_id for s in line.spent_by)
    } if viewer_user_id else set()
    return render_template('cfb/field.html', field=field_board,
                           viewer_user_id=viewer_user_id,
                           viewer_team_ids=viewer_team_ids)


@cfb_bp.route('/slate')
def slate():
    """The Slate (DESIGN.md 9.16): the open week's board, read only. Public,
    like The Field. Holdings read weeks past their deadline only (9.9); with
    no open week the page says so. Everything is built in services/slate.py."""
    week = pick_week()
    board = build_slate(week, get_current_time()) if week else None
    return render_template(
        'cfb/slate.html', slate=board,
        deadline_short=format_deadline_short(week.deadline) if week else None,
        state_labels=board_service.STATE_LABELS)


# ============================================================================
# Authenticated Routes
# ============================================================================

@cfb_bp.route('/pick/<int:week_number>', methods=['GET', 'POST'])
@login_required
@enrollment_required('cfb')
def make_pick(week_number):
    """Submit or change a weekly pick."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    current_time = get_current_time()

    enrollment = CfbEnrollment.query.filter_by(
        user_id=current_user.id, season_year=season_year
    ).first()

    if not enrollment or enrollment.is_eliminated:
        flash('Your season ended. Here is this week\'s slate, read only.', 'info')
        return redirect(url_for('cfb.slate'))

    week = week_reads.week_by_number(week_number, season_year)
    if week is None:
        abort(404)

    if deadline_has_passed(week.deadline):
        flash('The deadline for this week has passed.', 'error')
        return redirect(url_for('cfb.index'))

    existing_pick = CfbPick.query.filter_by(
        user_id=current_user.id, week_id=week.id
    ).first()

    pick_locked = False
    if existing_pick:
        existing_game = get_game_for_team(week.id, existing_pick.team_id)
        if existing_game and existing_game.game_time and safe_is_after(current_time, existing_game.game_time):
            pick_locked = True

    cfp_eliminated_names = set()
    if is_week_playoff(week):
        cfp_eliminated_names = get_cfp_eliminated_teams()

    if request.method == 'POST':
        if pick_locked:
            flash('Your pick is locked - that game has already started.', 'error')
        else:
            try:
                team_id = int(request.form.get('team_id', ''))
            except (ValueError, TypeError):
                flash('Invalid team selection.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            team = db.session.get(CfbTeam, team_id)
            if not team or team.season_year != week.season_year:
                flash('Invalid team selection.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            new_team_game = get_game_for_team(week.id, team_id)

            if new_team_game and new_team_game.game_time and safe_is_after(current_time, new_team_game.game_time):
                flash('Cannot pick this team - their game has already started.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            if is_week_playoff(week) and team.name in cfp_eliminated_names:
                flash('Cannot pick this team - they have been eliminated from the playoffs.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            used_team_ids = get_used_team_ids(current_user.id, week)

            if team_id in used_team_ids:
                phase_name = "playoff rounds" if is_week_playoff(week) else "previous weeks"
                flash(f'You have already used this team in {phase_name}.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            # Spread cap: teams favored by 16.5+ points are ineligible
            if not new_team_game or new_team_game.home_team_spread is None:
                flash('Cannot pick this team - no spread available yet.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))
            team_spread = new_team_game.get_spread_for_team(team_id)
            if team_spread is not None and team_spread <= -16.5:
                flash('Cannot pick this team - favored by 16.5+ points.', 'error')
                return redirect(url_for('cfb.make_pick', week_number=week_number))

            utc_now = get_utc_time()
            # Decided before the write below overwrites team_id: the pick
            # page's "Keep" posts the standing team again, and that is not
            # a change (no receipt, and never a "Pick changed" one).
            same_team = (existing_pick is not None
                         and existing_pick.team_id == team_id)
            if existing_pick:
                existing_pick.team_id = team_id
                existing_pick.created_at = utc_now
                success_msg = 'Pick updated successfully!'
            else:
                new_pick = CfbPick(
                    user_id=current_user.id,
                    week_id=week.id,
                    team_id=team_id,
                    created_at=utc_now,
                )
                db.session.add(new_pick)
                success_msg = 'Pick submitted successfully!'

            try:
                # calculate_cumulative_spread issues a SELECT, so autoflush
                # writes the pending new_pick INSERT here — a racing duplicate
                # trips the constraint before commit() is reached. Keep both
                # inside the guard.
                calculate_cumulative_spread(enrollment)
                db.session.commit()
            except IntegrityError:
                # Concurrent double-submit: a parallel request already recorded
                # a pick for this (user, week) and the unique_cfb_user_week_pick
                # constraint rejected this duplicate INSERT. Roll back and treat
                # the existing row as authoritative rather than 500ing the race.
                db.session.rollback()
                flash('Your pick for this week was already recorded.', 'info')
                return redirect(url_for('cfb.index'))

            # Flash only after a clean commit so a failed write can't leave a
            # stale "success" message queued in the session.
            flash(success_msg, 'success')
            # The receipt rides after the commit and never gates it: a
            # refused send is a log line (services/receipts.py).
            if not same_team:
                send_pick_receipt(current_user, enrollment, week, team,
                                  new_team_game,
                                  changed=existing_pick is not None)
            return redirect(url_for('cfb.index'))

    # GET: build eligible teams
    games = CfbGame.query.filter_by(week_id=week.id).all()
    # Sort here (not in Jinja): a NULL game_time from an import parse failure
    # makes `|sort(attribute='game_time')` raise and 500 the whole page.
    # None-safe key sends time-less games to the end (audit §9 HIGH).
    games.sort(key=lambda g: g.game_time or datetime.max)
    for game in games:
        game._aware_time = make_aware(game.game_time)

    # Pre-spread-lock slate (2026-08-19 ruling): games import days before
    # the Tuesday spread lock, so a week whose every game is still lineless
    # renders the full board read-only instead of the misleading
    # exhausted-state copy. A single posted spread ends the state.
    lines_pending = bool(games) and all(
        g.home_team_spread is None for g in games)
    lines_post_label = ''
    if lines_pending:
        # Weeks start Thursday; the spread lock is that week's Tuesday.
        lines_post_label = (
            make_aware(week.start_date) - timedelta(days=2)
        ).strftime('%A, %B %-d')

    used_team_ids = get_used_team_ids(current_user.id, week)

    # One rule, shared with the read-only slate (services/board.py).
    eligible_teams = board_service.open_pool_teams(
        games, used_ids=used_team_ids,
        cfp_out_names=cfp_eliminated_names, current_time=current_time)

    # Build team->spread lookup
    team_spreads = {}
    for game in games:
        if game.home_team_id and game.home_team_spread is not None:
            team_spreads[game.home_team_id] = game.get_spread_for_team(game.home_team_id)
        if game.away_team_id and game.home_team_spread is not None:
            team_spreads[game.away_team_id] = game.get_spread_for_team(game.away_team_id)

    # Full-pool accounting: the board is game-centric, so a pool team with no
    # game this week would otherwise be invisible. Map every rostered team to
    # its game, then the pool_ledger is the remainder — every CfbTeam NOT on the
    # board — each tagged 'used' (survivor carryover) or 'not_playing' (bye /
    # off-slate). Board teams + ledger teams == the full roster, no overlap.
    team_game = {}
    for game in games:
        if game.home_team_id:
            team_game[game.home_team_id] = game
        if game.away_team_id:
            team_game[game.away_team_id] = game

    playoff = is_week_playoff(week)
    pool_ledger = []
    all_teams = week_reads.season_teams(week.season_year)
    for team in all_teams:
        if team.id in team_game:
            continue  # playing this week -> shown on the board with its state
        if team.id in used_team_ids:
            reason = 'used'
        elif playoff and team.name in cfp_eliminated_names:
            reason = 'cfp_out'  # match the board's out-reason for eliminated teams
        else:
            reason = 'not_playing'
        pool_ledger.append({'team': team, 'reason': reason})

    # The board (impeccable critique 2026-09-01): one state per side, computed
    # once here and rendered as-is. A game shows by default iff a side is
    # pickable (or it holds the member's pick); the rest collapse behind a
    # disclosure so the answer set is the page, not a needle in 42 cards. The
    # legend is a census of what actually rendered, never a phase list.
    board_states = board_service.board_states(
        games,
        preview=lines_pending,
        used_ids=used_team_ids,
        eligible_ids={t.id for t in eligible_teams},
        cfp_out_names=cfp_eliminated_names if playoff else set(),
        current_time=current_time,
        team_spreads=team_spreads,
    )
    open_games, hidden_games = board_service.partition_board(
        games, board_states,
        held_team_id=existing_pick.team_id if existing_pick else None,
    )
    legend_states = board_service.legend_census(
        board_states, ledger_reasons={e['reason'] for e in pool_ledger})
    hidden_sentence = board_service.hidden_games_sentence(
        hidden_games, board_states)

    # The status strip's clock: relative + short absolute, the same pair the
    # lounge summons renders (games/cfb/DESIGN.md §6.14). The deadline column
    # is pool-tz wall clock; current_time is the CFB_FAKE_NOW seam.
    deadline_relative = format_relative(make_aware(week.deadline) - current_time)
    # Inside the last day the strip escalates the clock by hierarchy (6.14).
    deadline_soon = make_aware(week.deadline) - current_time <= timedelta(hours=24)

    # The Clean Sheet (6.14): above the first playoff round's board.
    reset = reset_week()
    reset_card = None
    if reset is not None and reset.id == week.id:
        reset_card = cfp_reset_card(week, enrollment)
    reset_moment = bool(reset_card) and cfp_reset_moment_due(enrollment, reset)

    return render_template(
        'cfb/pick.html',
        week=week,
        reset_card=reset_card,
        reset_moment=reset_moment,
        deadline_relative=deadline_relative,
        deadline_soon=deadline_soon,
        deadline_short=format_deadline_short(week.deadline),
        games=games,
        open_games=open_games,
        hidden_games=hidden_games,
        board_states=board_states,
        state_labels=board_service.STATE_LABELS,
        hidden_sentence=hidden_sentence,
        pool_size=len(all_teams),
        eligible_teams=eligible_teams,
        existing_pick=existing_pick,
        current_time=current_time,
        pick_locked=pick_locked,
        team_spreads=team_spreads,
        used_team_ids=used_team_ids,
        lines_pending=lines_pending,
        lines_post_label=lines_post_label,
        pool_ledger=pool_ledger,
        legend_states=legend_states,
        cfp_eliminated_names=cfp_eliminated_names,
    )


@cfb_bp.route('/moment/elimination/seen', methods=['POST'])
@login_required
@enrollment_required('cfb')
def elimination_moment_seen():
    """The Observer's Seat started on the member's screen (ADR-078): record
    it so it never plays again. The card's URL carries the week it showed,
    and the server records it only while that is the week due."""
    mark_elimination_seen(
        get_enrollment(current_user.id), request.args.get('week', type=int))
    return '', 204


@cfb_bp.route('/moment/cfp-reset/seen', methods=['POST'])
@login_required
@enrollment_required('cfb')
def cfp_reset_moment_seen():
    """The Clean Sheet started on the member's screen (6.14): record it so
    it never plays again. The server records it only while it is due."""
    mark_cfp_reset_seen(get_enrollment(current_user.id))
    return '', 204


@cfb_bp.route('/my-picks')
@login_required
@enrollment_required('cfb')
def my_picks():
    """User's pick history and available teams."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    enrollment = CfbEnrollment.query.filter_by(
        user_id=current_user.id, season_year=season_year
    ).first()

    # The reset card, still (6.14): the moment plays on the landing or the
    # pick page, never here.
    reset = reset_week()
    return render_template(
        'cfb/my_picks.html',
        reset_card=cfp_reset_card(reset, enrollment) if reset else None,
        **build_player_card(current_user.id, enrollment))


@cfb_bp.route('/player/<int:enrollment_id>')
def player(enrollment_id):
    """One member's card, readable by anyone (public, like standings).

    Only weeks whose deadline has passed show a pick (DESIGN.md 9.9);
    the open pick week is a hidden row for an active player, the owner
    included. An id from another season is a 404, never a stale page.
    """
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    enrollment = db.first_or_404(
        select(CfbEnrollment).filter_by(id=enrollment_id, season_year=season_year)
    )
    is_you = current_user.is_authenticated and enrollment.user_id == current_user.id
    card = build_player_card(enrollment.user_id, enrollment, revealed_only=True)
    ledger = build_season_ledger(enrollment, card)
    return render_template('cfb/player.html', is_you=is_you, **card, **ledger)


# ============================================================================
# Admin Routes
# ============================================================================

@cfb_bp.route('/admin/')
@cfb_admin_required
def admin_dashboard():
    """Admin dashboard — weeks overview."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    weeks = week_reads.season_weeks(season_year)
    total_users = CfbEnrollment.query.filter_by(season_year=season_year).count()
    active_users = CfbEnrollment.query.filter_by(
        season_year=season_year, is_eliminated=False
    ).count()
    current_time = get_current_time()

    for week in weeks:
        week._aware_deadline = make_aware(week.deadline)

    return render_template(
        'cfb/admin/dashboard.html',
        weeks=weeks,
        total_users=total_users,
        active_users=active_users,
        current_time=current_time,
    )


@cfb_bp.route('/admin/week/new', methods=['GET', 'POST'])
@cfb_admin_required
def admin_create_week():
    """Create a new week."""
    if request.method == 'POST':
        try:
            week_number = int(request.form.get('week_number', ''))
        except (ValueError, TypeError):
            flash('Invalid week number.', 'error')
            return redirect(url_for('cfb.admin_create_week'))

        try:
            start_date = parse_form_datetime(request.form.get('start_date'))
            deadline = parse_form_datetime(request.form.get('deadline'))
        except (ValueError, TypeError):
            flash('Invalid date format.', 'error')
            return redirect(url_for('cfb.admin_create_week'))

        season_year = week_reads.current_season()
        existing = week_reads.week_by_number(week_number, season_year)
        if existing:
            flash(f'Week {week_number} already exists!', 'error')
            return redirect(url_for('cfb.admin_create_week'))

        is_playoff = request.form.get('is_playoff_week') == 'on'
        round_name = request.form.get('round_name', '').strip() or None

        new_week = CfbWeek(
            season_year=season_year,
            week_number=week_number,
            start_date=start_date,
            deadline=deadline,
            is_active=False,
            is_playoff_week=is_playoff,
            round_name=round_name,
        )
        db.session.add(new_week)
        db.session.commit()

        display_name = round_name if round_name else f"Week {week_number}"
        flash(f'{display_name} created successfully!', 'success')
        return redirect(url_for('cfb.admin_dashboard'))

    # The week-number reference, read from the season calendar.
    season_year = week_reads.current_season()
    schedule = season_schedule(season_year)
    reference = [(f"Weeks 1-{schedule['regular_season_weeks']}", 'Regular Season')]
    for number in sorted({*schedule['special_weeks'], *schedule['no_pick_weeks']}):
        name = ('No pool week (no pick)' if number in schedule['no_pick_weeks']
                else pool_week_name(season_year, number))
        reference.append((f'Week {number}', name))
    return render_template('cfb/admin/create_week.html', reference=reference)


@cfb_bp.route('/admin/week/<int:week_id>/activate', methods=['POST'])
@cfb_admin_required
def admin_activate_week(week_id):
    """Hand override of the opener (ADR-062): set a week active, deactivate
    every other. Refused while no game carries a line — a week nobody can
    pick in is never active. The next scores run re-opens the lowest week
    still waiting, so skipping a week means completing it."""
    week = db.get_or_404(CfbWeek, week_id)
    if not any(g.home_team_spread is not None
               for g in CfbGame.query.filter_by(week_id=week.id)):
        flash(f'Week {week.week_number} has no lines yet. Run the spreads '
              'sync or enter one on Manage Games first.', 'warning')
        return redirect(url_for('cfb.admin_dashboard'))
    week_reads.deactivate_all()
    week.is_active = True
    db.session.commit()
    flash(f'Week {week.week_number} is now active. The next scores run '
          're-opens the lowest week still waiting, so to skip a week, '
          'complete it.', 'success')
    return redirect(url_for('cfb.admin_dashboard'))


@cfb_bp.route('/admin/week/<int:week_id>/complete', methods=['POST'])
@cfb_admin_required
def admin_complete_week(week_id):
    """Mark a week as complete."""
    week = db.get_or_404(CfbWeek, week_id)
    week.is_complete = True
    week.is_active = False
    db.session.commit()
    flash(f'Week {week.week_number} marked as complete.', 'success')
    return redirect(url_for('cfb.admin_dashboard'))


@cfb_bp.route('/admin/week/<int:week_id>/games', methods=['GET', 'POST'])
@cfb_admin_required
def admin_manage_games(week_id):
    """Add/manage games for a week."""
    week = db.get_or_404(CfbWeek, week_id)

    if request.method == 'POST':
        try:
            home_team_id = int(request.form.get('home_team_id', ''))
            away_team_id = int(request.form.get('away_team_id', ''))
            home_spread = float(request.form.get('home_spread', ''))
            game_time = datetime.strptime(request.form.get('game_time'), '%Y-%m-%dT%H:%M')
        except (ValueError, TypeError):
            flash('Invalid game data. Check all fields.', 'error')
            return redirect(url_for('cfb.admin_manage_games', week_id=week_id))

        if home_team_id == away_team_id:
            flash('Home team and away team cannot be the same.', 'error')
            return redirect(url_for('cfb.admin_manage_games', week_id=week_id))

        game = CfbGame(
            week_id=week_id,
            home_team_id=home_team_id,
            away_team_id=away_team_id,
            home_team_spread=home_spread,
            game_time=game_time,
            # DQ-6: manual entries lock immediately so the spread cron
            # can't overwrite the admin's number.
            spread_locked_at=get_utc_time(),
        )
        db.session.add(game)
        db.session.commit()

        flash('Game added successfully!', 'success')
        return redirect(url_for('cfb.admin_manage_games', week_id=week_id))

    teams = week_reads.season_teams(week.season_year)
    games = CfbGame.query.filter_by(week_id=week_id).all()

    return render_template('cfb/admin/manage_games.html', week=week, teams=teams, games=games)


@cfb_bp.route('/admin/week/<int:week_id>/games/<int:game_id>/delete', methods=['POST'])
@cfb_admin_required
def admin_delete_game(week_id, game_id):
    """Delete a game from a week."""
    game = db.get_or_404(CfbGame, game_id)
    if game.week_id != week_id:
        flash('Game does not belong to this week.', 'error')
        return redirect(url_for('cfb.admin_manage_games', week_id=week_id))
    # Refuse if a player already picked one of this game's teams this week —
    # deleting strands that pick ungradeable and shrinks cumulative spreads
    # on the next recalc (audit §9).
    team_ids = [t for t in (game.home_team_id, game.away_team_id) if t is not None]
    if team_ids and CfbPick.query.filter_by(week_id=game.week_id).filter(
        CfbPick.team_id.in_(team_ids)
    ).first():
        flash(
            'Cannot delete this game — a player has already picked one of its '
            'teams this week.', 'error'
        )
        return redirect(url_for('cfb.admin_manage_games', week_id=week_id))
    db.session.delete(game)
    db.session.commit()
    flash('Game deleted.', 'success')
    return redirect(url_for('cfb.admin_manage_games', week_id=week_id))


def _flash_processing_outcomes(result):
    """Surface week-level processing outcomes (DQ-1/DQ-2) to the admin."""
    if result.get('no_pick_penalties'):
        flash(
            f'{result["no_pick_penalties"]} active player(s) had no pick '
            'and lost a life.', 'info'
        )
    if result.get('revived'):
        flash(
            f'Revival rule activated — whole-pool wipe: {result["revived"]} '
            'player(s) revived with 1 life.', 'info'
        )
    if result.get('pool_empty'):
        flash(
            'The pool has no active players remaining and nobody was '
            'eligible for revival — review final standings.', 'warning'
        )


_RULINGS = {
    # posted value -> (home_team_won, is_no_contest)
    'home': (True, False),
    'away': (False, False),
    'no_contest': (None, True),
}


def _apply_ruling(game, ruling):
    """Apply a posted ruling ('home' | 'away' | 'no_contest') to a game.

    A settled game whose ruling changes is a correction (ADR-061): its
    graded picks are reversed first — the charged lives come back,
    ``is_correct`` clears — so the ``process_week_results`` call that
    follows re-grades them under the new result. An unchanged ruling on a
    settled game touches nothing. Returns (corrected, picks_reversed).
    """
    target = _RULINGS[ruling]
    if (game.home_team_won, bool(game.is_no_contest)) == target:
        return False, 0
    corrected = game.is_settled
    picks_reversed = reverse_game_grade(game) if corrected else 0
    game.home_team_won, game.is_no_contest = target
    return corrected, picks_reversed


def _flash_corrections(corrected_games, picks_reversed):
    if corrected_games:
        flash(
            f'Corrected {corrected_games} settled game'
            f'{"" if corrected_games == 1 else "s"}; {picks_reversed} pick'
            f'{"" if picks_reversed == 1 else "s"} re-graded under the new '
            'result.', 'info'
        )


@cfb_bp.route('/admin/week/<int:week_id>/mark-results', methods=['GET', 'POST'])
@cfb_admin_required
def admin_mark_results(week_id):
    """Mark game winners (or No Contest) for a week."""
    week = db.get_or_404(CfbWeek, week_id)
    games = CfbGame.query.filter_by(week_id=week_id).all()

    if request.method == 'POST':
        if week.is_complete:
            flash(
                f'Week {week.week_number} is already complete — results are '
                'locked and lives were not re-processed.', 'warning'
            )
            return redirect(url_for('cfb.admin_dashboard'))

        missing = []
        corrected_games = 0
        picks_reversed = 0
        for game in games:
            result = request.form.get(f'game_{game.id}')
            if result in _RULINGS:
                corrected, reversed_here = _apply_ruling(game, result)
                corrected_games += int(corrected)
                picks_reversed += reversed_here
            else:
                home = game.get_home_team_display()
                away = game.get_away_team_display()
                missing.append(f'{away} @ {home}')

        if missing:
            db.session.rollback()
            flash(f'Missing results for: {", ".join(missing)}', 'error')
            return render_template('cfb/admin/mark_results.html', week=week, games=games)

        db.session.commit()

        result = process_week_results(week_id)
        if result.get("success"):
            push_survivor_verdicts(week, result)
            flash(f'Results for Week {week.week_number} have been recorded!', 'success')
            _flash_corrections(corrected_games, picks_reversed)
            _flash_processing_outcomes(result)
        else:
            flash(f'Results saved but processing failed: {result.get("error")}', 'error')
        return redirect(url_for('cfb.admin_dashboard'))

    return render_template('cfb/admin/mark_results.html', week=week, games=games)


@cfb_bp.route('/admin/week/<int:week_id>/fetch-scores')
@cfb_admin_required
def admin_fetch_scores(week_id):
    """Fetch scores from API and show review page."""
    fetcher = ScoreFetcher()
    results = fetcher.fetch_scores_for_week(week_id)

    week = db.get_or_404(CfbWeek, week_id)

    if results.get('error'):
        flash(results['error'], 'error')
        return redirect(url_for('cfb.admin_dashboard'))

    return render_template(
        'cfb/admin/review_scores.html',
        week=week,
        results=results,
    )


@cfb_bp.route('/admin/week/<int:week_id>/apply-scores', methods=['POST'])
@cfb_admin_required
def admin_apply_scores(week_id):
    """Apply admin-reviewed scores and process results if all games settled."""
    week = db.get_or_404(CfbWeek, week_id)
    if week.is_complete:
        flash(
            f'Week {week.week_number} is already complete — scores are '
            'locked and lives were not re-processed.', 'warning'
        )
        return redirect(url_for('cfb.admin_dashboard'))

    games = CfbGame.query.filter_by(week_id=week_id).all()

    updated = 0
    corrected_games = 0
    picks_reversed = 0
    parse_errors = []
    for game in games:
        home_score_key = f'home_score_{game.id}'
        away_score_key = f'away_score_{game.id}'
        winner_key = f'winner_{game.id}'

        winner = request.form.get(winner_key)

        for field, form_key, label in [
            ('home_score', home_score_key, game.get_home_team_display()),
            ('away_score', away_score_key, game.get_away_team_display()),
        ]:
            value = request.form.get(form_key, '').strip()
            if value:
                try:
                    setattr(game, field, int(value))
                except ValueError:
                    parse_errors.append(f'Invalid score "{value}" for {label}')

        if winner in _RULINGS:
            corrected, reversed_here = _apply_ruling(game, winner)
            corrected_games += int(corrected)
            picks_reversed += reversed_here
            updated += 1

    if parse_errors:
        db.session.rollback()
        for err in parse_errors:
            flash(err, 'error')
        return redirect(url_for('cfb.admin_fetch_scores', week_id=week_id))

    db.session.commit()

    # Grade every decided pick now (per-game grading, ADR-061). The engine
    # owns is_complete — never set the flag here (Top-5 #1/#2) — and only
    # completes the week once every game is settled. A corrected ruling
    # had its picks reversed above, so they grade again here.
    result = process_week_results(week_id)
    if result.get("success"):
        push_survivor_verdicts(week, result)
    if not result.get("success"):
        flash(f'Scores saved but result processing failed: {result.get("error")}', 'error')
    elif result.get("completed"):
        flash(f'All {updated} game scores confirmed and results processed!', 'success')
        _flash_corrections(corrected_games, picks_reversed)
        _flash_processing_outcomes(result)
    else:
        _flash_corrections(corrected_games, picks_reversed)
        pending = sum(1 for g in games if not g.is_settled)
        flash(
            f'{updated} game scores confirmed and results processed '
            f'({result.get("processed", 0)} picks graded). '
            f'{pending} game{"" if pending == 1 else "s"} still pending.',
            'warning',
        )

    return redirect(url_for('cfb.admin_dashboard'))


@cfb_bp.route('/admin/process-autopicks/<int:week_id>', methods=['POST'])
@cfb_admin_required
def admin_process_autopicks(week_id):
    """Trigger auto-picks for a week."""
    result = process_autopicks(week_id)

    if result["processed"]:
        if result["autopicks"] > 0:
            flash(f'Auto-picks processed: {result["autopicks"]} picks made', 'success')
            for detail in result["details"]:
                flash(f'  {detail["user"]} -> {detail["team"]} ({detail["description"]})', 'info')
        else:
            flash('No auto-picks needed - all users have picks', 'info')

        if result.get("failed", 0) > 0:
            for failure in result["failures"]:
                flash(f'  {failure["user"]}: {failure["reason"]}', 'warning')
    else:
        flash(f'Auto-picks not processed: {result.get("reason", "Unknown reason")}', 'warning')

    return redirect(url_for('cfb.admin_dashboard'))


@cfb_bp.route('/admin/users')
@cfb_admin_required
def admin_users():
    """User management — list enrollments."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    enrollments = (
        CfbEnrollment.query
        .filter_by(season_year=season_year)
        .join(User)
        .order_by(func.lower(User.username))
        .all()
    )

    # Active-week pick status for the commish: who has (and hasn't) a pick in.
    # Always the raw is_active week, so the column keeps its audit value after
    # the deadline (a lingering "No pick" then means autopick missed someone).
    active_week = week_reads.active_week(season_year)
    picks_by_user = {}
    picked_count = active_total = 0
    if active_week is not None:
        picks = (
            CfbPick.query.filter_by(week_id=active_week.id)
            .options(joinedload(CfbPick.team))
            .all()
        )
        for pick in picks:
            # Transient autopick flag, mirroring the weekly_results route.
            pick.is_autopick = is_autopick(pick, active_week)
            picks_by_user[pick.user_id] = pick
        # Eliminated players aren't expected to pick — count only live ones.
        active_enrollments = [e for e in enrollments if not e.is_eliminated]
        active_total = len(active_enrollments)
        picked_count = sum(
            1 for e in active_enrollments if e.user_id in picks_by_user
        )

    return render_template(
        'cfb/admin/users.html',
        enrollments=enrollments,
        active_week=active_week,
        picks_by_user=picks_by_user,
        picked_count=picked_count,
        active_total=active_total,
        missing_count=active_total - picked_count,
    )


@cfb_bp.route('/admin/users/<int:user_id>/toggle-admin', methods=['POST'])
@cfb_admin_required
def admin_toggle_admin(user_id):
    """Toggle CFB admin status for a user."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    enrollment = CfbEnrollment.query.filter_by(
        user_id=user_id, season_year=season_year
    ).first_or_404()
    enrollment.is_admin = not enrollment.is_admin
    db.session.commit()
    action = 'granted' if enrollment.is_admin else 'revoked'
    flash(f'CFB admin {action} for {enrollment.get_display_name()}.', 'success')
    return redirect(url_for('cfb.admin_users'))


@cfb_bp.route('/admin/payments')
@cfb_admin_required
def admin_payments():
    """Payment tracking."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    entry_fee = current_app.config.get('CFB_ENTRY_FEE', 25)

    enrollments = (
        CfbEnrollment.query
        .filter_by(season_year=season_year)
        .join(User)
        .order_by(func.lower(User.username))
        .all()
    )

    paid_count = sum(1 for e in enrollments if e.has_paid)
    unpaid_count = len(enrollments) - paid_count
    total_collected = paid_count * entry_fee

    return render_template(
        'cfb/admin/payments.html',
        enrollments=enrollments,
        paid_count=paid_count,
        unpaid_count=unpaid_count,
        total_users=len(enrollments),
        total_collected=total_collected,
        entry_fee=entry_fee,
    )


@cfb_bp.route('/admin/update-payment/<int:user_id>', methods=['POST'])
@cfb_admin_required
def admin_update_payment(user_id):
    """Toggle payment status (AJAX)."""
    season_year = current_app.config.get('CFB_SEASON_YEAR', 2026)
    enrollment = CfbEnrollment.query.filter_by(
        user_id=user_id, season_year=season_year
    ).first()
    if not enrollment:
        return jsonify({'success': False, 'error': 'Enrollment not found'}), 404
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'success': False, 'error': 'Invalid request body'}), 400
    has_paid = data.get('has_paid', False)
    enrollment.has_paid = has_paid
    db.session.commit()
    return jsonify({'success': True, 'has_paid': has_paid})


@cfb_bp.route('/admin/manage-teams', methods=['GET', 'POST'])
@cfb_admin_required
def admin_manage_teams():
    """Add/remove teams from this season's pool using the FBS master list."""
    season_year = week_reads.current_season()
    existing_teams = {t.name: t for t in week_reads.season_teams(season_year)}

    # A team can't be removed if it's still referenced anywhere — by a pick
    # (would strand it) or by a scheduled game (a bare delete FK-500s on
    # Postgres, audit §9). Both collapse into one "locked" set.
    picked_team_ids = {
        row[0]
        for row in db.session.query(CfbPick.team_id)
        .filter(CfbPick.team_id != None)  # noqa: E711
        .distinct()
        .all()
    }
    gamed_team_ids = set()
    for home_id, away_id in db.session.query(
        CfbGame.home_team_id, CfbGame.away_team_id
    ).all():
        gamed_team_ids.update(t for t in (home_id, away_id) if t is not None)
    referenced_team_ids = picked_team_ids | gamed_team_ids
    teams_with_picks = {
        name for name, team in existing_teams.items()
        if team.id in referenced_team_ids
    }

    if request.method == 'POST':
        selected_names = set(request.form.getlist('teams'))

        # Always include locked teams
        selected_names |= teams_with_picks

        # Add new teams
        added = 0
        for short_name, _api_name, _api_id, conference, _is_incoming in FBS_MASTER_TEAMS:
            if short_name in selected_names and short_name not in existing_teams:
                new_team = CfbTeam(name=short_name, conference=conference,
                                   season_year=season_year)
                db.session.add(new_team)
                added += 1

        # Remove deselected teams (that aren't locked)
        removed = 0
        for team_name, team in existing_teams.items():
            if team_name not in selected_names and team_name not in teams_with_picks:
                db.session.delete(team)
                removed += 1

        db.session.commit()
        flash(f'Teams updated: {added} added, {removed} removed.', 'success')
        return redirect(url_for('cfb.admin_manage_teams'))

    # GET: group teams by conference
    teams_by_conference = {}
    for short_name, _api_name, _api_id, conference, is_incoming in FBS_MASTER_TEAMS:
        if conference not in teams_by_conference:
            teams_by_conference[conference] = []
        teams_by_conference[conference].append({
            'name': short_name,
            'selected': short_name in existing_teams,
            'locked': short_name in teams_with_picks,
            'is_incoming': is_incoming,
        })

    sorted_conferences = sorted(teams_by_conference.keys())
    for conf in sorted_conferences:
        teams_by_conference[conf].sort(key=lambda t: t['name'])

    total_master = len(FBS_MASTER_TEAMS)
    total_selected = len(existing_teams)

    return render_template(
        'cfb/admin/manage_teams.html',
        teams_by_conference=teams_by_conference,
        sorted_conferences=sorted_conferences,
        total_master=total_master,
        total_selected=total_selected,
        teams_with_picks=teams_with_picks,
    )
