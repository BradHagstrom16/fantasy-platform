"""
Fantasy Sports Platform - Admin Routes
========================================
Platform-level admin: user management, overview.
"""
from functools import wraps

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select

from core.admin import admin_bp
from core.admin.health import job_rows, latest_credits
from extensions import db
from games.cfb.models import CfbEnrollment
from games.cfp.models import CfpEnrollment
from games.docket.models import DocketEnrollment
from games.golf.models import GolfEnrollment
from games.golf.services.leagues import leagues as golf_leagues
from games.worldcup.models import WorldCupEnrollment
from models.user import User
from utils.display_name import normalize_display_name


def admin_required(f):
    """Decorator to require admin access."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in first.', 'error')
            return redirect(url_for('auth.login'))
        if not current_user.is_admin:
            flash('Admin access required.', 'error')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/')
@admin_required
def dashboard():
    total_users = db.session.scalar(
        select(func.count()).select_from(User).where(User.is_history_only.is_(False)))

    # The Pay Sheet is one game of two leagues (ADR-075): one row per league,
    # each counting its own seats this season, each opening its own Back Office.
    golf_season = current_app.config['SEASON_YEAR']
    golf_rows = [
        {
            'name': f'The Pay Sheet · {league.name}',
            'emoji': '⛳',
            'slug': 'golf',
            'admin_url': url_for('golf.admin_dashboard', league=league.slug),
            'payments_url': url_for('golf.admin_payments', league=league.slug),
            'enrolled': db.session.scalar(
                select(func.count()).select_from(GolfEnrollment)
                .filter(GolfEnrollment.league_id == league.id,
                        GolfEnrollment.season_year == golf_season)),
            'paid': db.session.scalar(
                select(func.count()).select_from(GolfEnrollment)
                .filter(GolfEnrollment.league_id == league.id,
                        GolfEnrollment.season_year == golf_season,
                        GolfEnrollment.has_paid.is_(True))),
        }
        for league in golf_leagues()
    ]

    # Live games first; the archived World Cup last.
    games = [
        {
            'name': 'CFP Confidence Pool',
            'emoji': '🎯',
            'slug': 'cfp',
            'admin_url': url_for('cfp.admin_dashboard'),
            'payments_url': url_for('cfp.admin_payments'),
            'enrolled': db.session.scalar(
                select(func.count()).select_from(CfpEnrollment)),
            'paid': db.session.scalar(
                select(func.count()).select_from(CfpEnrollment)
                .filter(CfpEnrollment.has_paid.is_(True))),
        },
        {
            'name': 'CFB Survivor Pool',
            'emoji': '🏈',
            'slug': 'cfb',
            'admin_url': url_for('cfb.admin_dashboard'),
            'payments_url': url_for('cfb.admin_payments'),
            'enrolled': CfbEnrollment.query.count(),
            'paid': CfbEnrollment.query.filter_by(has_paid=True).count(),
        },
        {
            'name': 'The Docket',
            'emoji': '⚖️',
            'slug': 'docket',
            'admin_url': url_for('docket.admin_dashboard'),
            'payments_url': url_for('docket.admin_payments'),
            'enrolled': db.session.scalar(
                select(func.count()).select_from(DocketEnrollment)),
            'paid': db.session.scalar(
                select(func.count()).select_from(DocketEnrollment)
                .filter(DocketEnrollment.has_paid.is_(True))),
        },
        *golf_rows,
        {
            'name': 'World Cup Fantasy',
            'emoji': '🌍',
            'slug': 'worldcup',
            'admin_url': url_for('worldcup.admin_dashboard'),
            'payments_url': url_for('worldcup.admin_payments'),
            'enrolled': WorldCupEnrollment.query.count(),
            'paid': WorldCupEnrollment.query.filter_by(has_paid=True).count(),
        },
    ]

    active_games = len({g['slug'] for g in games if g['enrolled'] > 0})
    paid_users = sum(g['paid'] for g in games)

    return render_template(
        'admin/dashboard.html',
        total_users=total_users,
        games=games,
        active_games=active_games,
        paid_users=paid_users,
        job_rows=job_rows(),
        credits=latest_credits(),
    )


@admin_bp.route('/users')
@admin_required
def users():
    all_users = db.session.scalars(
        select(User).where(User.is_history_only.is_(False))
        .order_by(User.created_at.desc())).all()
    return render_template('admin/users.html', users=all_users)


@admin_bp.route('/users/<int:user_id>/toggle-admin', methods=['POST'])
@admin_required
def toggle_admin(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash('You cannot change your own admin status.', 'error')
    else:
        user.is_admin = not user.is_admin
        db.session.commit()
        status = 'admin' if user.is_admin else 'regular user'
        flash(f'{user.get_display_name()} is now a {status}.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/<int:user_id>/display-name', methods=['POST'])
@admin_required
def rename_user(user_id):
    """Set (or blank) a member's one platform display name (ADR-057).

    The Commish's answer to "change my name in the pool": the same validator
    the member's own /profile runs, so the two edit points can't drift.
    """
    user = db.get_or_404(User, user_id)
    display_name, error = normalize_display_name(
        request.form.get('display_name', ''), exclude_user_id=user.id)
    if error:
        flash(error, 'error')
    else:
        user.display_name = display_name
        db.session.commit()
        flash(f'{user.username} now appears as {user.get_display_name()}.',
              'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/<int:user_id>/reset-password', methods=['POST'])
@admin_required
def reset_password(user_id):
    user = db.get_or_404(User, user_id)
    temp_password = 'changeme123'
    user.set_password(temp_password)
    user.rotate_auth_id()
    db.session.commit()
    flash(f'Password for {user.get_display_name()} reset to: {temp_password}', 'warning')
    return redirect(url_for('admin.users'))
