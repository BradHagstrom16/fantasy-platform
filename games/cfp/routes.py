"""CFP Confidence Pool routes: join, the sheet, the standings, the rules.

Handlers stay declarative. Every sheet rule lives in services/sheet.py and
every point in services/standings.py.
"""
from contextlib import suppress

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from extensions import db
from games.cfp.blueprint import cfp_bp
from games.cfp.models import CfpEnrollment
from games.cfp.services.enrollment import get_enrollment, join_window_open
from games.cfp.services.payment import payment_nudge_for, pot
from games.cfp.services.preview import preview
from games.cfp.services.receipts import touch
from games.cfp.services.rounds import (
    JOIN_CLOSES_AT,
    POOL_POINTS,
    ROUNDS,
    SEASON_YEAR,
    current_round,
    round_games,
)
from games.cfp.services.sheet import (
    SheetError,
    has_sheet,
    save_sheet,
    sheet_rows,
)
from games.cfp.services.standings import (
    RESULT_WORDS,
    SHARE,
    member_count,
    own_sealed_picks,
    picks_by_member,
    points_for,
    result_for,
    revealed_board,
    standings,
)
from games.cfp.utils import now_naive
from games.common import enrollment_required, game_must_be_open


@cfp_bp.context_processor
def inject_cfp_globals():
    enrollment = (get_enrollment(current_user.id)
                  if current_user.is_authenticated else None)
    return {
        'body_class': 'game-cfp',
        'cfp_enrollment': enrollment,
        'cfp_season_year': SEASON_YEAR,
        'cfp_entry_fee': current_app.config['CFP_ENTRY_FEE'],
        'result_words': RESULT_WORDS,
        'payment_nudge': payment_nudge_for(
            enrollment, getattr(current_user, 'is_admin', False)),
    }


@cfp_bp.app_template_filter('pts')
def format_points(value):
    """12.0 -> '12', 4.5 -> '4.5': half points show, whole ones stay whole."""
    return f'{value:g}'


def _posted_rounds():
    latest = current_round()
    return [r for r in ROUNDS.values() if latest and r.number <= latest.number]


def _requested_round():
    """The ``?round=`` the page asked for, else the current one; 404 for a
    round that is not posted. None before the first."""
    number = request.args.get('round', type=int)
    if number is None:
        return current_round()
    return next((r for r in _posted_rounds() if r.number == number), None) or abort(404)


@cfp_bp.route('/join', methods=['GET', 'POST'])
@login_required
@game_must_be_open('cfp')
def join():
    if get_enrollment(current_user.id):
        flash('You are already in the pool.', 'info')
        return redirect(url_for('cfp.index'))

    if request.method == 'POST':
        db.session.add(CfpEnrollment(
            user_id=current_user.id, season_year=SEASON_YEAR))
        try:
            db.session.commit()
        except IntegrityError:
            # A double submit: the first POST won. Anything else re-raises.
            db.session.rollback()
            if get_enrollment(current_user.id) is None:
                raise
        flash('You are in. Now rank your picks.', 'success')
        return redirect(url_for('cfp.index'))

    return render_template('cfp/join.html', rounds=ROUNDS.values(),
                           join_closes_at=JOIN_CLOSES_AT)


def _render_sheet(rnd, submitted=None):
    """The sheet page. ``submitted`` is a refused form, put back as the
    member left it."""
    now = now_naive()
    rows = []
    for row in sheet_rows(current_user.id, rnd.number, now) if rnd else []:
        side, rank = (row.side.value if row.side else None), row.rank
        if submitted and not row.locked:
            raw_side, raw_rank = submitted.get((row.game.id, row.market.value), (None, None))
            side = raw_side or None
            with suppress(TypeError, ValueError):   # unreadable: keep the number on file
                rank = int(raw_rank)
        result = result_for(row.game, row.market.value, row.side, now)
        rows.append({
            'row': row, 'side': side, 'rank': rank, 'result': result,
            'value': rank * rnd.multiplier,
            'points': points_for(result, row.rank, rnd.number) if result else None,
        })
    rows.sort(key=lambda r: -r['rank'])
    open_rows = [r for r in rows if not r['row'].locked]
    return render_template(
        'cfp/sheet.html', rnd=rnd, rows=rows, posted_rounds=_posted_rounds(),
        preview=preview(now),
        open_numbers=sorted((r['row'].rank for r in open_rows), reverse=True),
        unpicked=sum(1 for r in open_rows if r['side'] is None),
        saved=bool(rnd) and has_sheet(current_user.id, rnd.number),
        next_lock=min((r['row'].game.kickoff for r in open_rows), default=None),
        round_points=sum(r['points'] or 0 for r in rows),
        any_settled=any(r['result'] for r in rows))


@cfp_bp.route('/')
@enrollment_required('cfp')
def index():
    """The member's sheet for a round."""
    return _render_sheet(_requested_round())


@cfp_bp.route('/sheet/<int:round_number>', methods=['POST'])
@enrollment_required('cfp')
def save(round_number):
    rnd = next((r for r in _posted_rounds() if r.number == round_number), None)
    if rnd is None:
        abort(404)
    entries = {
        (game.id, market): (request.form.get(f'side_{game.id}-{market}'),
                            request.form.get(f'num_{game.id}-{market}'))
        for game in round_games(round_number)
        for market in ('spread', 'total')
        if f'num_{game.id}-{market}' in request.form
    }
    try:
        late = save_sheet(current_user.id, round_number, entries)
    except SheetError as exc:
        db.session.rollback()
        flash(str(exc), 'error')
        return _render_sheet(rnd, submitted=entries), 409
    # The receipt goes out from the hourly desk, never from here.
    touch(current_user.id, round_number)
    if late:
        flash('A game kicked off before you saved, so its picks stayed as they '
              'were. The rest of your sheet is saved. Check your numbers.', 'warning')
    else:
        unpicked = sum(1 for side, _num in entries.values() if not side)
        if unpicked:
            flash(f'Saved, with {unpicked} pick{"" if unpicked == 1 else "s"} '
                  'still open.', 'warning')
        else:
            flash('Sheet saved. You can change any pick until its game '
                  'kicks off.', 'success')
    return redirect(url_for('cfp.index', round=round_number))


@cfp_bp.route('/standings')
@enrollment_required('cfp')
def board():
    """The standings, and every pick on a game that has kicked off."""
    now = now_naive()
    rnd = _requested_round()
    games = revealed_board(rnd.number, now) if rnd else []
    by_member = picks_by_member(games)
    round_list = round_games(rnd.number) if rnd else []
    if rnd:
        # The member's own sheet opens in their line before kickoff too;
        # nobody else's sealed pick is ever loaded.
        mine = by_member.setdefault(current_user.id, [])
        mine.extend(own_sealed_picks(current_user.id, rnd.number, now))
        mine.sort(key=lambda p: -p['rank'])
    return render_template(
        'cfp/standings.html', rnd=rnd, rows=standings(now),
        posted_rounds=_posted_rounds(), games=games, by_member=by_member,
        # By kickoff, not by revealed rows: a game nobody picked has none.
        sealed_games=sum(1 for g in round_list if now < g.kickoff),
        round_game_count=len(round_list),
        pot=pot(member_count()))


@cfp_bp.route('/rules')
def rules():
    return render_template(
        'cfp/rules.html', rounds=ROUNDS.values(), pool_points=POOL_POINTS,
        share=SHARE, pot=pot(member_count()), join_closes_at=JOIN_CLOSES_AT,
        join_open=join_window_open())
