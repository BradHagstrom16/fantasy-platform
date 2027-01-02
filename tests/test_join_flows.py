"""Tests for /join flows across all games."""
import pytest

from extensions import db
from games.worldcup.models import WorldCupEnrollment
from models.user import User
from tests._registry_helpers import open_join_window
from tests._registry_helpers import set_status as _set_status


def _make_user(app, username='u1'):
    with app.app_context():
        u = User(username=username, email=f'{username}@test.com')
        u.set_password('pw')
        db.session.add(u)
        db.session.commit()
        return u.id


def _login(client, user_id):
    from models.user import User
    auth_id = db.session.get(User, user_id).auth_id
    with client.session_transaction() as sess:
        sess['_user_id'] = auth_id
        sess['_fresh'] = True


# ── World Cup /join ──────────────────────────────────────────────────────

def test_wc_join_anonymous_redirects_to_login(client):
    resp = client.get('/worldcup/join', follow_redirects=False)
    assert resp.status_code == 302
    assert '/login' in resp.location


def test_wc_join_logged_in_open_renders_form(app, client, monkeypatch):
    """WC-era pinned (real status is 'completed' post-changeover)."""
    _set_status(monkeypatch, 'worldcup', 'open')
    uid = _make_user(app, 'wc1')
    _login(client, uid)
    resp = client.get('/worldcup/join')
    assert resp.status_code == 200
    assert b'Join' in resp.data


def test_wc_join_post_creates_enrollment(app, client, monkeypatch):
    """WC-era pinned (real status is 'completed' post-changeover)."""
    _set_status(monkeypatch, 'worldcup', 'open')
    uid = _make_user(app, 'wc2')
    _login(client, uid)
    resp = client.post('/worldcup/join',
                       data={'display_name': '', 'csrf_token': 'x'},
                       follow_redirects=False)
    assert resp.status_code == 302
    with app.app_context():
        enr = WorldCupEnrollment.query.filter_by(user_id=uid).first()
        assert enr is not None
        assert enr.season_year == 2026


def test_wc_join_duplicate_redirects_to_dashboard(app, client, monkeypatch):
    """WC-era pinned (real status is 'completed' post-changeover)."""
    _set_status(monkeypatch, 'worldcup', 'open')
    uid = _make_user(app, 'wc3')
    _login(client, uid)
    with app.app_context():
        db.session.add(WorldCupEnrollment(user_id=uid, season_year=2026))
        db.session.commit()
    resp = client.get('/worldcup/join', follow_redirects=False)
    assert resp.status_code == 302
    assert '/worldcup' in resp.location


def test_wc_join_completed_rejects_post_changeover(app, client):
    """Real-config lock: the 2026-08-11 changeover set WC 'completed', so
    /worldcup/join bounces to the lounge and creates nothing."""
    uid = _make_user(app, 'wc5')
    _login(client, uid)
    resp = client.get('/worldcup/join', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.location.endswith('/')
    resp = client.post('/worldcup/join',
                       data={'display_name': '', 'csrf_token': 'x'},
                       follow_redirects=False)
    assert resp.status_code == 302
    with app.app_context():
        assert WorldCupEnrollment.query.filter_by(user_id=uid).count() == 0


def test_wc_join_rejected_when_status_not_open(app, client, monkeypatch):
    uid = _make_user(app, 'wc4')
    _login(client, uid)
    _set_status(monkeypatch, 'worldcup', 'closed')
    resp = client.get('/worldcup/join', follow_redirects=False)
    assert resp.status_code == 302
    # redirected to homepage
    assert resp.location.endswith('/')


# ── CFB /join ────────────────────────────────────────────────────────────

def test_cfb_join_anonymous_redirects_to_login(client):
    resp = client.get('/cfb/join', follow_redirects=False)
    assert resp.status_code == 302
    assert '/login' in resp.location


def test_cfb_join_coming_soon_rejects_logged_in(app, client, monkeypatch):
    """coming_soon /join rejects even logged-in users (era pinned — the
    real CFB status is 'open' since the 2026-08-11 changeover)."""
    _set_status(monkeypatch, 'cfb', 'coming_soon')
    uid = _make_user(app, 'cfb1')
    _login(client, uid)
    resp = client.get('/cfb/join', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.location.endswith('/')


def test_cfb_join_open_renders_form(app, client, monkeypatch):
    _set_status(monkeypatch, 'cfb', 'open')
    open_join_window(monkeypatch)
    uid = _make_user(app, 'cfb2')
    _login(client, uid)
    resp = client.get('/cfb/join')
    assert resp.status_code == 200
    assert b'CFB Survivor' in resp.data


def test_cfb_join_post_creates_enrollment(app, client, monkeypatch):
    _set_status(monkeypatch, 'cfb', 'open')
    open_join_window(monkeypatch)
    uid = _make_user(app, 'cfb3')
    _login(client, uid)
    resp = client.post('/cfb/join',
                       data={'display_name': '', 'csrf_token': 'x'},
                       follow_redirects=False)
    assert resp.status_code == 302
    from games.cfb.models import CfbEnrollment
    with app.app_context():
        enr = CfbEnrollment.query.filter_by(user_id=uid).first()
        assert enr is not None
        assert enr.season_year == 2026


def test_cfb_join_duplicate_redirects_to_dashboard(app, client, monkeypatch):
    _set_status(monkeypatch, 'cfb', 'open')
    uid = _make_user(app, 'cfb4')
    _login(client, uid)
    from games.cfb.models import CfbEnrollment
    with app.app_context():
        db.session.add(CfbEnrollment(user_id=uid, season_year=2026))
        db.session.commit()
    resp = client.get('/cfb/join', follow_redirects=False)
    assert resp.status_code == 302
    assert '/cfb' in resp.location


@pytest.mark.parametrize('path', ['/cfb/my-picks', '/cfb/pick/1'])
def test_cfb_pick_route_redirects_non_enrolled_to_join(app, client, monkeypatch, path):
    """Regression: an unenrolled logged-in user hitting a CFB pick route
    is redirected to /cfb/join?next=..., NOT silently auto-enrolled."""
    _set_status(monkeypatch, 'cfb', 'open')
    uid = _make_user(app, f'cfb_pick_{path.replace("/", "_")}')
    _login(client, uid)
    resp = client.get(path, follow_redirects=False)
    if resp.status_code == 404:
        pytest.skip(f"{path} not present; adjust URL when adding")
    assert resp.status_code == 302
    assert '/cfb/join' in resp.location


# ── Golf /join ───────────────────────────────────────────────────────────

def test_golf_join_anonymous_redirects_to_login(client, golf_leagues):
    resp = client.get('/golf/join', follow_redirects=False)
    assert resp.status_code == 302
    assert '/login' in resp.location


def test_golf_join_coming_soon_rejects(app, client, monkeypatch, golf_leagues):
    _set_status(monkeypatch, 'golf', 'coming_soon')
    uid = _make_user(app, 'g1')
    _login(client, uid)
    resp = client.get('/golf/join', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.location.endswith('/')


def test_golf_join_open_renders_form(app, client, monkeypatch, golf_leagues):
    _set_status(monkeypatch, 'golf', 'open')
    uid = _make_user(app, 'g2')
    _login(client, uid)
    resp = client.get('/golf/join')
    assert resp.status_code == 200
    assert b"Pick 'Em" in resp.data or b"Golf" in resp.data


def test_golf_join_post_creates_enrollment(app, client, monkeypatch, golf_leagues):
    _set_status(monkeypatch, 'golf', 'open')
    uid = _make_user(app, 'g3')
    _login(client, uid)
    resp = client.post('/golf/join', data={'csrf_token': 'x', 'league': 'handicap'},
                       follow_redirects=False)
    assert resp.status_code == 302
    from games.golf.models import GolfEnrollment
    with app.app_context():
        enr = GolfEnrollment.query.filter_by(user_id=uid).first()
        assert enr is not None
        assert enr.season_year == 2026


def test_golf_join_page_marks_held_sheet_and_duplicate_post_writes_nothing(app, client, monkeypatch, golf_leagues):
    _set_status(monkeypatch, 'golf', 'open')
    uid = _make_user(app, 'g4')
    _login(client, uid)
    from games.golf.models import GolfEnrollment
    with app.app_context():
        db.session.add(GolfEnrollment(user_id=uid, league_id=golf_leagues['handicap'].id, season_year=2026))
        db.session.commit()
    # One sheet to a member (ADR-075, amended 2027-01-01): the page still
    # renders, the held sheet marked signed and neither one offered.
    resp = client.get('/golf/join', follow_redirects=False)
    assert resp.status_code == 200
    page = resp.get_data(as_text=True)
    assert 're on this sheet' in page and 'href="/golf/handicap/"' in page
    assert 'value="handicap"' not in page and 'value="pollyanna"' not in page
    # Joining the held sheet again is refused with a flash and sent to it.
    resp = client.post('/golf/join', data={'csrf_token': 'x', 'league': 'handicap'},
                       follow_redirects=False)
    assert resp.status_code == 302
    assert '/golf' in resp.location
    with client.session_transaction() as sess:
        assert any('already on that sheet' in message for _, message in sess['_flashes'])
    with app.app_context():
        assert GolfEnrollment.query.filter_by(user_id=uid).count() == 1


def test_golf_join_double_submit_race_flashes_held_not_500(app, client, monkeypatch, golf_leagues):
    """Two POSTs for one sheet: the second passes the held check before the
    first commits, and the unique key turns it into the held flash, not a 500."""
    _set_status(monkeypatch, 'golf', 'open')
    uid = _make_user(app, 'g5')
    _login(client, uid)
    from games.golf.models import GolfEnrollment
    with app.app_context():
        db.session.add(GolfEnrollment(user_id=uid, league_id=golf_leagues['handicap'].id, season_year=2026))
        db.session.commit()
    # The race: this request read its lines before the other one's row landed.
    monkeypatch.setattr('games.golf.routes._viewer_lines', lambda: [])
    resp = client.post('/golf/join', data={'csrf_token': 'x', 'league': 'handicap'},
                       follow_redirects=False)
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        messages = [message for _, message in sess['_flashes']]
    assert any('already on that sheet' in m for m in messages)
    assert not any('Welcome' in m for m in messages)
    with app.app_context():
        assert GolfEnrollment.query.filter_by(user_id=uid).count() == 1
