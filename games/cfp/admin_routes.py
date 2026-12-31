"""CFP Confidence Pool — the Commish's desk: rulings and entry fees.

Standings are derived on read, so a ruling here needs no regrade.
"""
from datetime import datetime
from functools import wraps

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

from extensions import db
from games.cfp.blueprint import cfp_bp
from games.cfp.models import CfpEnrollment, CfpGame, CfpPick
from games.cfp.services.enrollment import get_enrollment
from games.cfp.services.reminders import round_owed
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR
from games.cfp.utils import now_naive
from games.docket.utils import to_naive_utc
from models.user import User
from utils.time import PLATFORM_TZ, format_deadline_short

MAX_SCORE = 150
KICKOFF_FIELD = '%Y-%m-%dT%H:%M'   # what a datetime-local input sends


def cfp_admin_required(f):
    """Platform admin always passes; otherwise the enrollment's is_admin."""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            enrollment = get_enrollment(current_user.id)
            if not enrollment or not enrollment.is_admin:
                flash('CFP pool admin access required.', 'error')
                return redirect(url_for('cfp.index'))
        return f(*args, **kwargs)
    return decorated_function


@cfp_bp.route('/admin/')
@cfp_admin_required
def admin_dashboard():
    games = db.session.scalars(
        select(CfpGame).filter_by(season_year=SEASON_YEAR)
        .order_by(CfpGame.round_number.desc(), CfpGame.kickoff)).all()
    sheets = dict(db.session.execute(
        select(CfpPick.round_number, func.count(CfpPick.user_id.distinct()))
        .filter_by(season_year=SEASON_YEAR)
        .group_by(CfpPick.round_number)).all())
    now = now_naive()
    open_games, owed = round_owed(now)
    return render_template(
        'cfp/admin/dashboard.html', games=games, rounds=ROUNDS, sheets=sheets,
        open_games=open_games, owed=owed,
        members=db.session.scalar(
            select(func.count(CfpEnrollment.id)).filter_by(season_year=SEASON_YEAR)),
        now=now)


def _score(name):
    value = request.form.get(name, type=int)
    return value if value is not None and 0 <= value <= MAX_SCORE else None


def _move_refusal(game, kickoff, now):
    """Why this game can't move to ``kickoff``, or None. A game that has
    kicked off never moves: everyone can already see the picks on it."""
    if now >= game.kickoff:
        return 'has already kicked off, so its picks stay locked.'
    if game.is_settled:
        return 'is already ruled on. Clear the result first.'
    if kickoff == game.kickoff:
        return 'is already set to that time.'   # a stray submit must not re-arm the reminder
    if kickoff <= now:
        return 'can only move to a time that has not already passed.'
    return None


def _kickoff():
    """The form's kickoff, Central wall clock, as naive UTC; None if unreadable."""
    try:
        local = datetime.strptime(request.form.get('kickoff', ''), KICKOFF_FIELD)
    except ValueError:
        return None
    return to_naive_utc(local.replace(tzinfo=PLATFORM_TZ))


@cfp_bp.route('/admin/game/<int:game_id>', methods=['POST'])
@cfp_admin_required
def admin_rule_game(game_id):
    """One ruling on one game: a final score, a No Contest, clearing either,
    or a new kickoff."""
    game = db.get_or_404(CfpGame, game_id)
    name = f'{game.away_team} at {game.home_team}'
    action = request.form.get('action')

    if action == 'clear':
        game.home_score = game.away_score = game.nc_reason = None
        game.is_final = game.no_contest = False
        message = f'{name} is open again.'
    elif action == 'no_contest':
        reason = (request.form.get('reason') or '').strip()
        if not reason or len(reason) > 200:
            flash('A No Contest needs a reason of 200 characters or fewer.', 'error')
            return redirect(url_for('cfp.admin_dashboard'))
        game.no_contest, game.nc_reason = True, reason
        message = f'{name} is No Contest. Every pick on it pays half.'
    elif action == 'score':
        home, away = _score('home_score'), _score('away_score')
        if home is None or away is None:
            flash(f'Enter both scores, 0 to {MAX_SCORE}.', 'error')
            return redirect(url_for('cfp.admin_dashboard'))
        if now_naive() < game.kickoff:
            flash(f'{name} has not kicked off yet.', 'error')
            return redirect(url_for('cfp.admin_dashboard'))
        game.home_score, game.away_score, game.is_final = home, away, True
        game.no_contest, game.nc_reason = False, None
        message = f'Final: {game.away_team} {away}, {game.home_team} {home}.'
    elif action == 'move':
        # The lock, the reveal and the automatic final all read this column.
        kickoff = _kickoff()
        if kickoff is None:
            flash('Enter the new kickoff date and time.', 'error')
            return redirect(url_for('cfp.admin_dashboard'))
        refusal = _move_refusal(game, kickoff, now_naive())
        if refusal:
            flash(f'{name} {refusal}', 'error')
            return redirect(url_for('cfp.admin_dashboard'))
        game.kickoff = kickoff
        # Read only if the game opens its new day; otherwise that day's own
        # reminders list it.
        game.last_reminder_tier = None
        message = f'{name} now kicks off {format_deadline_short(kickoff)}.'
    else:
        flash('Unknown ruling.', 'error')
        return redirect(url_for('cfp.admin_dashboard'))

    db.session.commit()
    flash(message, 'success')
    return redirect(url_for('cfp.admin_dashboard'))


@cfp_bp.route('/admin/payments')
@cfp_admin_required
def admin_payments():
    fee = current_app.config['CFP_ENTRY_FEE']
    enrollments = db.session.scalars(
        select(CfpEnrollment).filter_by(season_year=SEASON_YEAR)
        .join(User).order_by(func.lower(User.username))).all()
    paid = sum(1 for e in enrollments if e.has_paid)
    return render_template(
        'cfp/admin/payments.html', enrollments=enrollments, entry_fee=fee,
        paid_count=paid, total_collected=paid * fee)


@cfp_bp.route('/admin/update-payment/<int:user_id>', methods=['POST'])
@cfp_admin_required
def admin_update_payment(user_id):
    """Mark an entry paid or unpaid (AJAX; the Docket's endpoint shape)."""
    enrollment = get_enrollment(user_id)
    if enrollment is None:
        return jsonify({'success': False, 'error': 'Enrollment not found'}), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('has_paid'), bool):
        return jsonify({'success': False, 'error': 'Invalid request body'}), 400
    enrollment.has_paid = data['has_paid']
    db.session.commit()
    return jsonify({'success': True, 'has_paid': enrollment.has_paid})
