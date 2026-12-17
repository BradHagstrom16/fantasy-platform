"""Tests for the platform-admin announce (mass email) tool."""
from unittest.mock import patch

from extensions import db
from games.cfb.models import CfbEnrollment
from games.golf.models import GolfEnrollment
from games.worldcup.constants import SEASON_YEAR
from games.worldcup.models import WorldCupEnrollment
from models.user import User


def _make_user(app, username='u1', is_admin=False):
    """Create a committed user inside an app context; returns the id."""
    with app.app_context():
        u = User(username=username, email=f'{username}@test.com', is_admin=is_admin)
        u.set_password('pw')
        db.session.add(u)
        db.session.commit()
        return u.id


def _login(client, user_id):
    """Seed the session with the user's auth_id (never str(id))."""
    auth_id = db.session.get(User, user_id).auth_id
    with client.session_transaction() as sess:
        sess['_user_id'] = auth_id
        sess['_fresh'] = True


def _enroll_wc(user_id, picks_submitted=True, season=SEASON_YEAR):
    """Enroll a user in the World Cup pool (picks submitted by default)."""
    e = WorldCupEnrollment(
        user_id=user_id, season_year=season, picks_submitted=picks_submitted,
    )
    db.session.add(e)
    db.session.commit()
    return e


def _enroll_cfb(user_id, eliminated=False, season=2026):
    """Enroll a user in CFB Survivor for the given season."""
    e = CfbEnrollment(
        user_id=user_id, season_year=season, is_eliminated=eliminated,
    )
    db.session.add(e)
    db.session.commit()
    return e


def _enroll_golf(user_id, season=2026, *, league_id):
    """Enroll a user in The Pay Sheet for the given season."""
    e = GolfEnrollment(user_id=user_id, league_id=league_id, season_year=season)
    db.session.add(e)
    db.session.commit()
    return e


ALL_GAMES = ['worldcup', 'cfp', 'cfb', 'docket', 'golf']


def _compose(action='preview', audiences=('worldcup',), recipient_filter='all',
             subject='Big news', body_text='Hello everyone.', **extra):
    """Build announce-form POST data with sensible defaults."""
    return {
        'action': action,
        'audiences': list(audiences),
        **extra,
        'recipient_filter': recipient_filter,
        'subject': subject,
        'body_text': body_text,
        'csrf_token': 'x',
    }


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------

def test_announce_redirects_anonymous(client):
    """Anonymous GET bounces to the login page."""
    resp = client.get('/admin/announce', follow_redirects=False)
    assert resp.status_code == 302
    assert '/login' in resp.location


def test_announce_redirects_non_admin(app, client):
    """Authenticated non-admins are redirected home, matching @admin_required."""
    uid = _make_user(app, 'regular')
    _login(client, uid)
    resp = client.get('/admin/announce', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.location.endswith('/')


# ---------------------------------------------------------------------------
# GET — fresh compose form
# ---------------------------------------------------------------------------

def test_announce_get_renders_form(app, client):
    """Admin GET renders a checkbox per game plus the compose fields."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    resp = client.get('/admin/announce')
    assert resp.status_code == 200
    data = resp.data.decode()
    for slug in ALL_GAMES:
        assert f'name="audiences" value="{slug}"' in data
    for name in ('headline', 'preheader', 'cta'):
        assert f'name="{name}"' in data
    assert 'name="subject"' in data
    assert 'name="body_text"' in data
    assert 'value="preview"' in data


def test_announce_get_has_no_send_buttons(app, client):
    """Fresh load offers Preview only; send/test appear post-preview."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    data = client.get('/admin/announce').data.decode()
    assert 'value="send"' not in data
    assert 'value="test"' not in data


# ---------------------------------------------------------------------------
# resolve_recipients — unit tests
# ---------------------------------------------------------------------------

def test_resolve_worldcup_active_filters_picks_submitted(app):
    """WC active filter keeps only picks_submitted enrollments."""
    with app.app_context():
        from core.admin.announce import resolve_recipients
        u1 = _make_user_inline('locked')
        u2 = _make_user_inline('drafting')
        _enroll_wc(u1.id, picks_submitted=True)
        _enroll_wc(u2.id, picks_submitted=False)

        active = resolve_recipients(['worldcup'], active_only=True)
        assert [r.email for r in active] == ['locked@test.com']

        everyone = resolve_recipients(['worldcup'], active_only=False)
        assert sorted(r.email for r in everyone) == [
            'drafting@test.com', 'locked@test.com',
        ]


def test_resolve_cfb_active_excludes_eliminated_and_other_seasons(app):
    """CFB active drops eliminated players; season scoping is unconditional."""
    with app.app_context():
        from core.admin.announce import resolve_recipients
        alive = _make_user_inline('alive')
        out = _make_user_inline('out')
        old = _make_user_inline('old')
        _enroll_cfb(alive.id, eliminated=False)
        _enroll_cfb(out.id, eliminated=True)
        _enroll_cfb(old.id, eliminated=False, season=2025)

        active = resolve_recipients(['cfb'], active_only=True)
        assert [r.email for r in active] == ['alive@test.com']

        everyone = resolve_recipients(['cfb'], active_only=False)
        assert sorted(r.email for r in everyone) == [
            'alive@test.com', 'out@test.com',
        ]


def test_resolve_golf_active_equals_all(app, golf_leagues):
    """Golf has no inactive concept: active == enrolled, empty table is fine."""
    with app.app_context():
        from core.admin.announce import resolve_recipients
        assert resolve_recipients(['golf'], active_only=True) == []

        u = _make_user_inline('golfer')
        _enroll_golf(u.id, league_id=golf_leagues['handicap'].id)
        active = resolve_recipients(['golf'], active_only=True)
        everyone = resolve_recipients(['golf'], active_only=False)
        assert active == everyone
        assert [r.email for r in active] == ['golfer@test.com']


def test_resolve_all_dedupes_by_email_case_insensitive(app):
    """Several games union and dedupe by lowercased email."""
    with app.app_context():
        from core.admin.announce import resolve_recipients
        both = _make_user_inline('both')
        wc_only = _make_user_inline('wconly')
        _enroll_wc(both.id)
        _enroll_cfb(both.id)
        _enroll_wc(wc_only.id)
        # Same mailbox, different casing, enrolled in a second game.
        shouty = User(username='shouty', email='BOTH@TEST.COM')
        shouty.set_password('pw')
        db.session.add(shouty)
        db.session.commit()
        _enroll_cfb(shouty.id)

        recipients = resolve_recipients(ALL_GAMES, active_only=False)
        emails = [r.email.lower() for r in recipients]
        assert sorted(emails) == ['both@test.com', 'wconly@test.com']


def test_resolve_skips_falsy_email(app):
    """Enrollments whose user has no email are skipped, never sent to."""
    with app.app_context():
        from core.admin.announce import resolve_recipients
        u = _make_user_inline('ghost')
        _enroll_wc(u.id)
        u.email = ''
        db.session.commit()
        assert resolve_recipients(['worldcup'], active_only=False) == []


def _make_user_inline(username, is_admin=False):
    """Create a committed user from inside an existing app context."""
    u = User(username=username, email=f'{username}@test.com', is_admin=is_admin)
    u.set_password('pw')
    db.session.add(u)
    db.session.commit()
    return u


# ---------------------------------------------------------------------------
# render_announcement — escaping is load-bearing (.j2 templates do NOT
# autoescape in Flask)
# ---------------------------------------------------------------------------

def test_render_announcement_escapes_admin_html(app):
    """Body HTML is escaped in the .j2 render (no autoescape there); plain text stays raw."""
    with app.test_request_context():
        from core.admin.announce import render_announcement
        plain, html = render_announcement(
            'Hi <b>', 'line one\n\n<script>alert(1)</script>',
        )
        assert '<script>' not in html
        assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
        assert 'Hi &lt;b&gt;' in html
        assert '<script>alert(1)</script>' in plain  # plain text untouched


def test_render_announcement_paragraphs_and_br(app):
    """Blank lines split paragraphs; single newlines become <br>."""
    with app.test_request_context():
        from core.admin.announce import render_announcement
        _, html = render_announcement(
            'Subject', 'para one\nstill one\n\npara two',
        )
        assert 'para one<br>still one' in html
        assert html.count('para one') == 1
        assert '<p' in html and 'para two' in html


# ---------------------------------------------------------------------------
# Preview action
# ---------------------------------------------------------------------------

@patch('core.admin.announce.send_platform_email', return_value=True)
def test_preview_shows_count_and_send_buttons(mock_send, app, client):
    """Preview reports the count, repopulates fields, reveals send/test, sends nothing."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        for name in ('p1', 'p2', 'p3'):
            u = _make_user_inline(name)
            _enroll_wc(u.id)
    _login(client, aid)

    resp = client.post('/admin/announce', data=_compose())
    assert resp.status_code == 200
    data = resp.data.decode()
    assert 'class="announce-count">3 members</span>' in data
    assert 'value="send"' in data
    assert 'value="test"' in data
    assert '<iframe' in data and 'srcdoc=' in data
    assert 'Big news' in data            # subject repopulated
    assert 'Hello everyone.' in data     # body repopulated
    mock_send.assert_not_called()


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_preview_rejects_blank_subject_or_body(mock_send, app, client):
    """Blank subject or body blocks the preview state; nothing sends."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)

    for field in ('subject', 'body_text'):
        resp = client.post('/admin/announce', data=_compose(**{field: '   '}))
        assert resp.status_code == 200
        data = resp.data.decode()
        assert 'value="send"' not in data
    mock_send.assert_not_called()


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_preview_rejects_invalid_audience_or_filter(mock_send, app, client):
    """Unknown audience or filter values never reach the preview state."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)

    for overrides in ({'audiences': ['bogus']}, {'audiences': []},
                      {'recipient_filter': 'bogus'}, {'cta': 'bogus'}):
        resp = client.post('/admin/announce', data=_compose(**overrides))
        assert resp.status_code == 200
        assert 'value="send"' not in resp.data.decode()
    mock_send.assert_not_called()


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_preview_zero_recipients_hides_send_button(mock_send, app, client):
    """Zero matches keeps the send button hidden but still offers a test send."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    resp = client.post('/admin/announce', data=_compose())
    assert resp.status_code == 200
    data = resp.data.decode()
    assert 'value="send"' not in data
    assert 'value="test"' in data  # test-to-self still offered
    mock_send.assert_not_called()


# ---------------------------------------------------------------------------
# Test send (to the composing admin only)
# ---------------------------------------------------------------------------

@patch('core.admin.announce.send_platform_email', return_value=True)
def test_action_test_sends_one_email_to_admin_only(mock_send, app, client):
    """A test send goes only to the composing admin with a '[TEST] ' subject prefix."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        for name in ('m1', 'm2', 'm3', 'm4', 'm5'):
            u = _make_user_inline(name)
            _enroll_wc(u.id)
    _login(client, aid)

    resp = client.post('/admin/announce', data=_compose(action='test'))
    assert resp.status_code == 200
    mock_send.assert_called_once()
    to_addr, subject = mock_send.call_args[0][0], mock_send.call_args[0][1]
    assert to_addr == 'admin@test.com'
    assert subject.startswith('[TEST] ')
    # Still in preview state with the real recipient count.
    data = resp.data.decode()
    assert 'value="send"' in data
    assert 'class="announce-count">5 members</span>' in data


# ---------------------------------------------------------------------------
# Mass send
# ---------------------------------------------------------------------------

@patch('core.admin.announce.send_platform_email', return_value=True)
def test_action_send_loops_all_recipients_prg(mock_send, app, client):
    """Mass send hits every recipient once, then redirects (PRG) with a count flash."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        for name in ('s1', 's2', 's3'):
            u = _make_user_inline(name)
            _enroll_wc(u.id)
    _login(client, aid)

    resp = client.post('/admin/announce', data=_compose(action='send'),
                       follow_redirects=False)
    assert resp.status_code == 302
    assert '/admin/announce' in resp.location
    assert mock_send.call_count == 3
    sent_to = sorted(c.args[0] for c in mock_send.call_args_list)
    assert sent_to == ['s1@test.com', 's2@test.com', 's3@test.com']

    follow = client.get(resp.location)
    assert 'Sent 3 of 3' in follow.data.decode()


@patch('core.admin.announce.send_platform_email')
def test_action_send_counts_failures(mock_send, app, client):
    """Per-recipient failures are counted and reported, not swallowed."""
    mock_send.side_effect = [True, False, True]
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        for name in ('f1', 'f2', 'f3'):
            u = _make_user_inline(name)
            _enroll_wc(u.id)
    _login(client, aid)

    resp = client.post('/admin/announce', data=_compose(action='send'),
                       follow_redirects=True)
    data = resp.data.decode()
    assert 'Sent 2 of 3' in data
    assert '1 failed' in data


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_action_send_validation_failure_sends_nothing(mock_send, app, client):
    """A send with invalid fields re-renders the form and sends zero emails."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        u = _make_user_inline('v1')
        _enroll_wc(u.id)
    _login(client, aid)

    resp = client.post('/admin/announce',
                       data=_compose(action='send', subject='  '))
    assert resp.status_code == 200
    mock_send.assert_not_called()


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_action_send_zero_recipients_warns_without_sending(mock_send, app, client):
    """A send with no matching recipients warns and sends nothing."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    resp = client.post('/admin/announce', data=_compose(action='send'))
    assert resp.status_code == 200
    assert 'No recipients matched that audience.' in resp.data.decode()
    mock_send.assert_not_called()


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_action_send_dedupes_all_audience(mock_send, app, client):
    """Two games send once per distinct mailbox, even for dual enrollees."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        u = _make_user_inline('dual')
        _enroll_wc(u.id)
        _enroll_cfb(u.id)
    _login(client, aid)

    client.post('/admin/announce', data=_compose(action='send', audiences=ALL_GAMES))
    mock_send.assert_called_once()
    assert mock_send.call_args[0][0] == 'dual@test.com'


# ---------------------------------------------------------------------------
# Dashboard entry point
# ---------------------------------------------------------------------------

def test_dashboard_shows_announce_card(app, client, golf_leagues):
    """The admin dashboard links to /admin/announce via the megaphone card."""
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    resp = client.get('/admin/')
    data = resp.data.decode()
    assert '/admin/announce' in data
    assert 'bi-megaphone-fill' in data


# ---------------------------------------------------------------------------
# Formatting + the live preview endpoint
# ---------------------------------------------------------------------------

def test_render_announcement_formats_markup(app):
    """The body's markup reaches the letter as its blocks."""
    from core.admin.announce import render_announcement
    with app.app_context():
        plain, html = render_announcement(
            'Week 3', '## Carnage\n\n**Two** gone.\n\n[[stat 30 | Survivors left]]')
    assert '<h2' in html and '<strong' in html
    assert 'CARNAGE' in plain and 'Survivors left: 30' in plain


def test_render_endpoint_redirects_anonymous(client):
    resp = client.post('/admin/announce/render', data={'body_text': 'x'})
    assert resp.status_code == 302 and '/login' in resp.location


def test_render_endpoint_redirects_non_admin(app, client):
    _login(client, _make_user(app, 'plain'))
    resp = client.post('/admin/announce/render', data={'body_text': 'x'})
    assert resp.status_code == 302 and '/login' not in resp.location


def test_render_endpoint_returns_the_letter(app, client):
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    resp = client.post('/admin/announce/render',
                       data={'subject': 'Week 3', 'body_text': '**Bold** move.'})
    data = resp.get_json()
    assert resp.status_code == 200 and data['errors'] == []
    assert '<strong' in data['html'] and 'Week 3' in data['html']
    assert data['plain'].startswith('Week 3\n')      # opens on the headline (ADR-066)


def test_render_endpoint_blank_subject_uses_a_stand_in(app, client):
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    data = client.post('/admin/announce/render', data={'body_text': ''}).get_json()
    assert 'Your headline here' in data['html']


def test_render_endpoint_reports_markup_errors(app, client):
    aid = _make_user(app, 'admin', is_admin=True)
    _login(client, aid)
    data = client.post('/admin/announce/render', data={
        'subject': 's', 'body_text': '[x](javascript:alert(1))'}).get_json()
    assert data['html'] is None
    assert data['errors'] and data['errors'][0].startswith('Line 1')


@patch('core.admin.announce.send_platform_email', return_value=True)
def test_markup_error_blocks_preview_and_send(mock_send, app, client):
    """A body with a mistake flashes it and never reaches the send state."""
    aid = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        _enroll_wc(_make_user_inline('p1').id)
    _login(client, aid)
    for action in ('preview', 'send', 'test'):
        resp = client.post('/admin/announce', data=_compose(
            action=action, body_text='[[nope]]'))
        data = resp.data.decode()
        assert resp.status_code == 200
        assert 'no board called [[nope]]' in data
        assert 'value="send"' not in data
    mock_send.assert_not_called()


def test_announce_golf_audiences_are_per_league_or_all(app, client, golf_leagues):
    """`golf` is every league; `golf:<slug>` is one league's members."""
    from core.admin.announce import resolve_recipients
    from core.audiences import audience_choices
    from core.tribune.routes import _audience_line
    from models.content import Announcement

    with app.app_context():
        hc, pol = golf_leagues['handicap'].id, golf_leagues['pollyanna'].id
        only_hc = _make_user_inline('onlyhc')
        only_pol = _make_user_inline('onlypol')
        both = _make_user_inline('both')
        _enroll_golf(only_hc.id, league_id=hc)
        _enroll_golf(only_pol.id, league_id=pol)
        _enroll_golf(both.id, league_id=hc)
        _enroll_golf(both.id, league_id=pol)

        def emails(audiences):
            return sorted(r.email for r in resolve_recipients(audiences, False))

        assert emails(['golf:pollyanna']) == ['both@test.com', 'onlypol@test.com']
        assert emails(['golf:handicap']) == ['both@test.com', 'onlyhc@test.com']
        everyone = ['both@test.com', 'onlyhc@test.com', 'onlypol@test.com']
        assert emails(['golf']) == everyone
        assert emails(['golf:handicap', 'golf:pollyanna']) == everyone
        admin_id = _make_user(app, 'admin', is_admin=True)

    _login(client, admin_id)
    resp = client.post('/admin/announce', data=_compose(
        'save', audiences=['golf:handicap']))
    assert resp.status_code == 302
    with app.app_context():
        row = db.session.scalars(db.select(Announcement)).one()
        assert row.audiences == 'golf:handicap'
        assert _audience_line(row, audience_choices()) == 'To Handicap Pay Sheet members'
        page = client.get(resp.location).get_data(as_text=True)
        assert 'value="golf:handicap" id="audience-golf-handicap"\n' in page
        assert 'Handicap Pay Sheet' in page
        # The box that reaches every league says so, on this page only.
        assert 'for="audience-golf">The Pay Sheet (both leagues)</label>' in page
        assert _audience_line(Announcement(audiences='golf'), audience_choices()) == \
            'To The Pay Sheet members'
        checked = page.split('id="audience-golf-handicap"')[1].split('>')[0]
        assert 'checked' in checked

    for bad in (['golf:nowhere'], ['golf:']):
        resp = client.post('/admin/announce', data=_compose(audiences=bad))
        assert 'Pick a valid audience.' in resp.get_data(as_text=True)


def test_announce_page_survives_a_stored_audience_no_longer_offered(app, client):
    """A stored key that left the catalogue prints raw; the desk still opens."""
    from models.content import Announcement
    admin_id = _make_user(app, 'admin', is_admin=True)
    with app.app_context():
        db.session.add(Announcement(
            created_by_id=admin_id, audiences='golf:gone', subject='s', body='b'))
        db.session.commit()
    _login(client, admin_id)
    resp = client.get('/admin/announce')
    assert resp.status_code == 200
    assert 'golf:gone' in resp.get_data(as_text=True)


def test_the_tribune_prints_a_stored_audience_no_longer_offered_raw(app):
    """The Tribune follows the desk's rule: a key that left the catalogue
    prints raw, never falls through to 'To the club'."""
    from core.audiences import audience_choices
    from core.tribune.routes import _audience_line
    from models.content import Announcement
    with app.app_context():
        choices = audience_choices()
        assert _audience_line(Announcement(audiences='golf:gone'), choices) == 'To golf:gone members'
        assert (_audience_line(Announcement(audiences='cfb,golf:gone'), choices)
                == 'To CFB Survivor Pool and golf:gone members')
        assert _audience_line(Announcement(audiences=''), choices) == 'To the club'


def test_announce_refuses_audiences_that_overflow_the_column(app, client, golf_leagues, monkeypatch):
    """The stored keys must fit Announcement.audiences (String(64)): Postgres
    refuses a longer value at commit, a 500 with the draft lost."""
    from core.admin import announce
    from models.content import Announcement
    every = ['worldcup', 'cfp', 'cfb', 'docket', 'golf', 'golf:handicap', 'golf:pollyanna']
    assert announce._AUDIENCES_LENGTH == 64 >= len(','.join(every))
    monkeypatch.setattr(announce, '_AUDIENCES_LENGTH', len(','.join(every)) - 1)
    admin_id = _make_user(app, 'admin', is_admin=True)
    _login(client, admin_id)
    resp = client.post('/admin/announce', data=_compose('save', audiences=every))
    assert resp.status_code == 200
    assert 'Too many audiences to store' in resp.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalars(db.select(Announcement)).first() is None
    fits = client.post('/admin/announce', data=_compose('save', audiences=every[:4]))
    assert fits.status_code == 302
