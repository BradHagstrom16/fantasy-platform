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
from games.cfp.services.draft import (
    carried,
    choice_for,
    draft_board,
    draft_rows,
    has_draft,
    save_draft,
)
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
    SIDES_FOR_MARKET,
    SheetError,
    ends_text,
    has_sheet,
    save_sheet,
    sheet_rows,
    side_label,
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
from utils.time import format_ct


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
        flash('You are in. Now make your picks.', 'success')
        return redirect(url_for('cfp.index'))

    return render_template('cfp/join.html', rounds=ROUNDS.values(),
                           join_closes_at=JOIN_CLOSES_AT)


def _ladder(rnd, sheet, *, submitted=None, carry=None,
            form_value=lambda _game, side: side.value):
    """What the shared ladder (cfp/_ladder.html) draws. ``submitted`` is a
    refused form, put back as the member left it; ``carry`` is a draft laid on
    a sheet that has not been saved; ``form_value`` is what a side posts as."""
    rows = []
    for row in sheet:
        held, rank, moved = row.side, row.rank, None
        if carry and not row.locked:
            drafted = carry[row.key]
            held, rank, moved = drafted.side, drafted.rank, drafted.moved
        side = form_value(row.game, held) if held else None
        if submitted and not row.locked:
            raw_side, raw_rank = submitted.get((row.game.id, row.market.value), (None, None))
            side = raw_side or None
            with suppress(TypeError, ValueError):   # unreadable: keep the number on file
                rank = int(raw_rank)
        rows.append({
            'row': row, 'side': side, 'rank': rank, 'moved': moved,
            'sides': [(form_value(row.game, s), side_label(row.game, s))
                      for s in SIDES_FOR_MARKET[row.market]],
            'result': None, 'points': None, 'value': rank * rnd.multiplier,
        })
    rows.sort(key=lambda r: -r['rank'])
    open_rows = [r for r in rows if not r['row'].locked]
    return {
        'rnd': rnd, 'rows': rows,
        'open_numbers': sorted((r['row'].rank for r in open_rows), reverse=True),
        'unpicked': sum(1 for r in open_rows if r['side'] is None),
        'next_lock': min((r['row'].game.kickoff for r in open_rows), default=None),
    }


def _render_sheet(rnd, submitted=None):
    if rnd is None:
        return render_template('cfp/sheet.html', rnd=None)
    now = now_naive()
    early = preview(now)
    drafting = draft_board(early) is not None
    sheet = sheet_rows(current_user.id, rnd.number, now)
    carry = carried(current_user.id, rnd, sheet)
    ladder = _ladder(rnd, sheet, submitted=submitted, carry=carry)
    for r in ladder['rows']:
        row = r['row']
        r['result'] = result_for(row.game, row.market.value, row.side, now)
        if r['result']:
            r['points'] = points_for(r['result'], row.rank, rnd.number)
    return render_template(
        'cfp/sheet.html', **ladder, posted_rounds=_posted_rounds(),
        preview=early, drafting=drafting,
        drafted=drafting and has_draft(current_user.id, early['round'].number),
        carry=carry, moved=sum(1 for r in ladder['rows'] if r['moved']),
        saved=has_sheet(current_user.id, rnd.number),
        round_points=sum(r['points'] or 0 for r in ladder['rows']),
        any_settled=any(r['result'] for r in ladder['rows']))


def _render_draft(early, board, submitted=None):
    return render_template(
        'cfp/draft.html', preview=early,
        drafted=has_draft(current_user.id, early['round'].number),
        **_ladder(early['round'], draft_rows(current_user.id, board),
                  submitted=submitted, form_value=choice_for))


def _entries(games):
    """The posted ladder: {(game id, market): (side, number)}, both raw."""
    return {
        (game.id, market): (request.form.get(f'side_{game.id}-{market}'),
                            request.form.get(f'num_{game.id}-{market}'))
        for game in games
        for market in ('spread', 'total')
        if f'num_{game.id}-{market}' in request.form
    }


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
    entries = _entries(round_games(round_number))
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
              'were. The rest of your sheet is saved. Check the points on each '
              'pick.', 'warning')
    else:
        unpicked = sum(1 for side, _num in entries.values() if not side)
        ends = ends_text(sheet_rows(current_user.id, round_number), round_number)
        if unpicked:
            flash(f'Saved, with {unpicked} pick{"" if unpicked == 1 else "s"} '
                  f'still open. {ends}'.strip(), 'warning')
        else:
            flash(' '.join(filter(None, (
                'Sheet saved.', ends,
                'You can change any pick until its game kicks off.'))), 'success')
    return redirect(url_for('cfp.index', round=round_number))


@cfp_bp.route('/draft', methods=['GET', 'POST'])
@enrollment_required('cfp')
def draft():
    """The quarterfinals on the early lines. Nothing saved here counts."""
    early = preview(now_naive())
    board = draft_board(early)
    if board is None:
        if request.method == 'POST':
            if early:
                flash('One of the early lines is down, so that change to your draft '
                      'was not saved. Try again tomorrow morning.', 'warning')
            else:
                flash('The final lines are up, so that change to your draft was not '
                      'saved. Check your sheet, then press Save Sheet.', 'warning')
        return redirect(url_for('cfp.index'))
    if request.method == 'GET':
        return _render_draft(early, board)

    entries = _entries(board)
    try:
        save_draft(current_user.id, board, entries)
    except SheetError as exc:
        db.session.rollback()
        flash(str(exc), 'error')
        return _render_draft(early, board, submitted=entries), 409
    unpicked = sum(1 for side, _num in entries.values() if not side)
    still_open = (f', with {unpicked} pick{"" if unpicked == 1 else "s"} still open'
                  if unpicked else '')
    when = ('Once the final lines post, come back' if early['late'] else
            f'Come back {early["posts_on"]:%A, %b %-d}')
    locks = format_ct(board[0].kickoff, '%A, %b %-d at %-I:%M %p CT')
    flash(' '.join(filter(None, (
        f'Draft saved{still_open}.',
        ends_text(draft_rows(current_user.id, board), early['round'].number),
        f'This draft does not count yet. {when} to check the final lines, and save your sheet '
        f'before the first game kicks off, {locks}.'))),
          'warning' if unpicked else 'success')
    return redirect(url_for('cfp.draft'))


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
