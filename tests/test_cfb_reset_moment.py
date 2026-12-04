"""The Clean Sheet: the CFP reset (games/cfb/DESIGN.md 6.14).

In the season's first playoff round the room carries the reset card: the
Playoff field in seed order, each team the member spent in the regular
season restored and marked. The first time a member still standing opens it
(landing or pick page), their regular-season card gives way to the field
under one crimson rule, once.

Four locks:

1. **The rule** (games/cfb/services/moments.py). Due for a member still
   standing while the room is in the first playoff week with its field
   entered, until it has played. Never for a member who is out, never in a
   later round, never for another season's enrollment.
2. **The record.** One POST; it writes only while the moment is due, and a
   GET writes nothing.
3. **The pages.** The landing and the pick page carry the card and play it
   while due; Your Card carries it still. The old Bootstrap playoff card and
   alert are gone; the rounds after carry one line.
4. **The CSS and the script.** The parts run only with script and without a
   reduced-motion preference, wait for The Door, confirm with a fade under
   reduced motion, and move nothing but transform, opacity, clip-path and
   color.
"""
import re
from datetime import datetime
from pathlib import Path

from extensions import db
from games.cfb.models import CfbEnrollment
from games.cfb.services.moments import (
    cfp_reset_card,
    cfp_reset_moment_due,
    mark_cfp_reset_seen,
    reset_week,
)
from tests._cfb_fixtures import (
    make_enrollment,
    make_game,
    make_pick,
    make_team,
    make_user,
    make_week,
)

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'static/css/style.css').read_text(encoding='utf-8')
SCRIPT = (ROOT / 'static/js/cfb-moment.js').read_text(encoding='utf-8')
SEEN = '/cfb/moment/cfp-reset/seen'
OPEN_DEADLINE = datetime(2099, 12, 12, 11, 0)   # pool wall clock, ahead of any run
FIELD = ['Oregon', 'Ohio State', 'Georgia', 'Texas', 'Miami', 'Penn State',
         'Notre Dame', 'Indiana', 'Ole Miss', 'Tulane', 'SMU', 'Boise State']


# ── Seeding ───────────────────────────────────────────────────────────────

def _season(*, round_two=False, field=True):
    """Weeks 1-3 played; the field seeded; Week 16 (the first round) open
    with seeds 5-12 playing, or with ``round_two`` Week 16 complete and
    Week 17 open. Ana is still standing on one life: Georgia (Wk 1),
    Utah (Wk 2) and Oregon (Wk 3, lost) on her card. Cy stands too (so the
    room is no champion's). Ben is out."""
    teams = {name: make_team(name) for name in FIELD + ['Utah', 'Iowa']}
    if field:
        for seed, name in enumerate(FIELD, start=1):
            teams[name].cfp_seed = seed
    weeks = [make_week(n, is_complete=True) for n in (1, 2, 3)]
    for week in weeks:
        make_game(week, teams['Utah'], teams['Iowa'], spread=-7.5, winner='home')

    ana, ben = make_user('ana'), make_user('ben')
    ana_e = make_enrollment(ana, lives=1)
    make_enrollment(ben, lives=0, eliminated=True)
    make_enrollment(make_user('cy'))
    make_pick(ana, weeks[0], teams['Georgia'], is_correct=True)
    make_pick(ana, weeks[1], teams['Utah'], is_correct=True)
    make_pick(ana, weeks[2], teams['Oregon'], is_correct=False)

    first = make_week(16, is_playoff=True, is_active=not round_two,
                      is_complete=round_two,
                      deadline=None if round_two else OPEN_DEADLINE)
    for home, away in ((5, 12), (6, 11), (7, 10), (8, 9)):
        make_game(first, teams[FIELD[home - 1]], teams[FIELD[away - 1]],
                  spread=-3.5, winner='home' if round_two else None)
    if round_two:
        second = make_week(17, is_playoff=True, is_active=True,
                           deadline=OPEN_DEADLINE)
        make_game(second, teams['Oregon'], teams['Ohio State'], spread=-2.5)
    db.session.commit()
    return ana, ben, ana_e, first


def _login(client, user):
    with client.session_transaction() as sess:
        sess['_user_id'] = user.auth_id
        sess['_fresh'] = True


# ── 1. The rule ───────────────────────────────────────────────────────────

def test_the_card_restores_the_members_spent_field_teams(app):
    with app.app_context():
        _ana, _ben, ana_e, first = _season()
        assert reset_week().id == first.id
        card = cfp_reset_card(first, ana_e)
        assert [t['name'] for t in card['field']] == FIELD
        assert [t['seed'] for t in card['field']] == list(range(1, 13))
        restored = {t['name']: t['spent'] for t in card['field'] if t['spent']}
        # A lost pick spent its team too.
        assert restored == {'Oregon': 'Wk 3', 'Georgia': 'Wk 1'}
        assert card['restored_count'] == 2
        # The warm-up runs in seed order: Oregon (1) before Georgia (3).
        assert [t['order'] for t in card['field'] if t['spent']] == [0, 1]
        assert [(s['name'], s['label'], s['in_field']) for s in card['spent']] == [
            ('Georgia', 'Wk 1', True), ('Utah', 'Wk 2', False), ('Oregon', 'Wk 3', True)]
        assert card['personal'] and card['bye_count'] == 4


def test_anyone_but_a_member_standing_reads_the_field_only(app):
    with app.app_context():
        _ana, ben, _ana_e, first = _season()
        for enrollment in (None, CfbEnrollment.query.filter_by(user_id=ben.id).one()):
            card = cfp_reset_card(first, enrollment)
            assert not card['personal'] and card['spent'] == []
            assert not any(t['spent'] for t in card['field'])


def test_due_once_for_a_member_still_standing(app):
    with app.app_context():
        _ana, ben, ana_e, _first = _season()
        assert cfp_reset_moment_due(ana_e)
        assert not cfp_reset_moment_due(None)
        assert not cfp_reset_moment_due(
            CfbEnrollment.query.filter_by(user_id=ben.id).one())
        mark_cfp_reset_seen(ana_e)
        assert ana_e.cfp_reset_seen and not cfp_reset_moment_due(ana_e)


def test_never_due_in_the_rounds_after(app):
    with app.app_context():
        _ana, _ben, ana_e, _first = _season(round_two=True)
        assert reset_week() is None
        assert not cfp_reset_moment_due(ana_e)
        mark_cfp_reset_seen(ana_e)
        assert not ana_e.cfp_reset_seen


def test_never_due_before_the_field_is_entered(app):
    with app.app_context():
        _ana, _ben, ana_e, first = _season(field=False)
        assert cfp_reset_card(first, ana_e) is None
        assert not cfp_reset_moment_due(ana_e)


def test_never_due_in_a_regular_week(app):
    with app.app_context():
        make_week(4, is_active=True, deadline=OPEN_DEADLINE)
        enrollment = make_enrollment(make_user('ana'))
        db.session.commit()
        assert reset_week() is None and not cfp_reset_moment_due(enrollment)


def test_another_seasons_enrollment_is_never_due(app):
    with app.app_context():
        ana, _ben, _ana_e, _first = _season()
        old = make_enrollment(ana, season=2025)
        db.session.commit()
        assert not cfp_reset_moment_due(old)


# ── 2. The record ─────────────────────────────────────────────────────────

def test_the_post_records_while_due_and_a_get_writes_nothing(app, client):
    with app.app_context():
        ana, ben, _ana_e, _first = _season()
        _login(client, ana)
        assert client.get(SEEN).status_code == 405
        assert not CfbEnrollment.query.filter_by(user_id=ana.id).one().cfp_reset_seen
        assert client.post(SEEN).status_code == 204
        assert client.post(SEEN).status_code == 204   # a repeat writes nothing new
        assert CfbEnrollment.query.filter_by(user_id=ana.id).one().cfp_reset_seen
        _login(client, ben)
        assert client.post(SEEN).status_code == 204
        assert not CfbEnrollment.query.filter_by(user_id=ben.id).one().cfp_reset_seen


# ── 3. The pages ──────────────────────────────────────────────────────────

def _card(html):
    m = re.search(r'<section class="cfb-reset[^"]*"[^>]*>', html)
    return m.group(0) if m else None


def test_the_landing_plays_it_once_then_holds_still(app, client):
    with app.app_context():
        ana, _ben, _ana_e, _first = _season()
        _login(client, ana)
        html = client.get('/cfb/').get_data(as_text=True)
        assert 'data-moment="cfp-reset"' in _card(html)
        assert 'class="cfb-reset-before" aria-hidden="true"' in html
        assert 'js/cfb-moment.js?v=' in html
        assert 'The board resets.' in html and 'Spent Wk 3' in html
        assert 'the 2 you used in the regular season are yours again' in html
        assert '4 have a first-round bye' in html
        # The old Bootstrap playoff card is gone.
        assert 'card border-primary' not in html and 'All teams reset' not in html

        client.post(SEEN)
        html = client.get('/cfb/').get_data(as_text=True)
        assert 'data-moment' not in _card(html)
        assert 'cfb-reset-before' not in html and 'cfb-moment.js' not in html
        assert 'Spent Wk 1' in html   # the still state keeps the restored marks


def test_the_pick_page_plays_it_above_the_board(app, client):
    with app.app_context():
        ana, _ben, _ana_e, _first = _season()
        _login(client, ana)
        html = client.get('/cfb/pick/16').get_data(as_text=True)
        assert 'data-moment="cfp-reset"' in _card(html)
        assert html.index('cfb-reset') < html.index('data-game-card')
        assert 'js/cfb-moment.js?v=' in html


def test_your_card_holds_it_still(app, client):
    with app.app_context():
        ana, _ben, _ana_e, _first = _season()
        _login(client, ana)
        html = client.get('/cfb/my-picks').get_data(as_text=True)
        assert _card(html) is not None and 'data-moment' not in _card(html)
        assert 'cfb-moment.js' not in html and 'Spent Wk 3' in html
        assert 'alert-info' not in html and 'The Playoff Phase' not in html
        assert not CfbEnrollment.query.filter_by(user_id=ana.id).one().cfp_reset_seen


def test_a_visitor_reads_the_field_without_marks(app, client):
    with app.app_context():
        _season()
        html = client.get('/cfb/').get_data(as_text=True)
        assert _card(html) is not None and 'data-moment' not in _card(html)
        assert 'Spent Wk' not in html
        assert 'whoever used it in the regular season' in html


def test_the_rounds_after_carry_one_line(app, client):
    with app.app_context():
        ana, _ben, _ana_e, _first = _season(round_two=True)
        _login(client, ana)
        for path in ('/cfb/', '/cfb/my-picks'):
            html = client.get(path).get_data(as_text=True)
            assert _card(html) is None
            assert 'class="cfb-reset-note' in html
            assert 'a team picked in one round is spent for the rounds after' in html


# ── 4. The CSS and the script ─────────────────────────────────────────────

MOTION = '@media (scripting: enabled) and (prefers-reduced-motion: no-preference)'
REDUCED = '@media (scripting: enabled) and (prefers-reduced-motion: reduce)'


def _blocks(prelude):
    """(offset, body) of every ``prelude`` media block that holds the reset."""
    found, start = [], 0
    while (start := CSS.find(prelude, start)) != -1:
        i = CSS.index('{', start)
        depth = 0
        for j in range(i, len(CSS)):
            depth += {'{': 1, '}': -1}.get(CSS[j], 0)
            if depth == 0:
                break
        if 'cfp-reset' in CSS[i:j]:
            found.append((start, CSS[i + 1:j]))
        start = j
    assert len(found) == 1, prelude
    return found[0]


def test_the_sheet_shows_only_in_the_moment():
    base = re.search(r'\n\.cfb-reset-before \{([^}]*display: none[^}]*)\}', CSS).group(1)
    assert 'display: none' in base and 'position: absolute' in base
    _at, motion = _blocks(MOTION)
    assert '[data-moment="cfp-reset"] .cfb-reset-before { display: block; }' in motion


def test_the_parts_run_only_with_script_and_motion_on_the_moments_curve():
    _at, motion = _blocks(MOTION)
    for name in ('cfb-reset-sweep', 'cfb-reset-fade', 'cfb-reset-uncover',
                 'cfb-reset-cover', 'cfb-reset-warm', 'cfb-reset-count'):
        assert re.search(r'\b' + name + r' (var\(|\d+ms )', motion), name
    assert 'var(--ease-moment)' in motion and 'var(--ease-door)' not in motion
    # The rule and both clips are one duration on one curve from one start.
    lockstep = 'var(--cfb-reset-wipe) var(--ease-moment) calc(var(--cfb-reset-start) + 250ms)'
    for name in ('cfb-reset-sweep', 'cfb-reset-uncover', 'cfb-reset-cover'):
        assert f'{name} {lockstep}' in motion, name
    assert 'html:active-view-transition [data-moment="cfp-reset"]' in motion
    assert 'animation-play-state: paused' in motion


def test_reduced_motion_confirms_with_the_fade_below_the_moment():
    reduced_at, reduced = _blocks(REDUCED)
    assert reduced_at > _blocks(MOTION)[0]
    assert 'animation: cfb-reset-settle var(--motion-feedback)' in reduced
    settle = re.search(r'@keyframes cfb-reset-settle\s*\{([^}]*\}[^}]*)\}', CSS).group(1)
    assert set(re.findall(r'([a-z-]+)\s*:', settle)) == {'opacity'}


def test_the_moment_moves_no_layout_and_wears_no_gold():
    frames = ''.join(re.findall(r'@keyframes cfb-reset-[\w-]+\s*\{(.*?\})\s*\}', CSS, flags=re.S))
    props = set(re.findall(r'([a-z-]+)\s*:', frames))
    assert props <= {'opacity', 'transform', 'clip-path', 'color'}, props
    start = CSS.index('/* -- The Clean Sheet')
    block = CSS[start:CSS.index('/* Conference accordion', start)]
    assert 'gold' not in block.lower() and '--game-' not in block


def test_the_offscreen_hold_is_the_scripts_and_the_reset_is_its_own():
    bare = re.sub(r'/\*.*?\*/', '', CSS, flags=re.S)
    held = [sels for sels in re.findall(
        r'([^{}]+)\{\s*animation-play-state:\s*paused;\s*\}', bare)
        if '[data-moment="cfp-reset"][data-moment-held]' in sels]
    assert len(held) == 1
    selectors = [s.strip() for s in held[0].split(',')]
    assert all(re.match(r'(\.cfb-reset)?\[data-moment="cfp-reset"\]\[data-moment-held\]', s)
               for s in selectors), selectors
    assert "'cfp-reset': 'cfb-reset-'" in SCRIPT
    assert "querySelectorAll('[data-moment]')" in SCRIPT
