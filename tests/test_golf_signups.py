"""Golf open for sign-ups without a lounge seat (Phase L, 2027-01-01): the
home page's second-bill strip carries the ask until golf headlines."""
import re

import pytest

from extensions import db
from games.golf.models import GolfEnrollment
from games.golf.services.enrollment import admin_enroll
from tests._cfp_fixtures import login, make_member, set_now
from tests._registry_helpers import set_is_featured

NEW_YEARS_DAY = '2027-01-01T20:00:00'


@pytest.fixture(autouse=True)
def _new_year(monkeypatch, app, golf_leagues):
    set_now(monkeypatch, NEW_YEARS_DAY)
    for seam in ('DOCKET_FAKE_NOW', 'CFB_FAKE_NOW', 'GOLF_FAKE_NOW'):
        monkeypatch.setenv(seam, NEW_YEARS_DAY)
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2027)
    # The strip is for a game with no seat; the lounge seat comes later.
    set_is_featured(monkeypatch, 'golf', False)


def _golf_strip(client):
    body = client.get('/').get_data(as_text=True)
    strips = re.findall(r'<section class="second-bill".*?</section>', body, re.S)
    golf = [s for s in strips if 'id="second-bill-golf"' in s]
    assert len(golf) == 1
    return golf[0]


def test_golf_is_open():
    from games.registry import get_entry
    assert get_entry('golf').status == 'open'


def test_a_visitor_is_sent_through_registration_to_the_join_page(client):
    strip = _golf_strip(client)
    assert 'Join The Pay Sheet' in strip
    assert re.search(r'href="/register\?next=(/|%2F)golf(/|%2F)join"', strip)


def test_a_signed_in_member_goes_straight_to_the_join_page(app, client):
    login(client, make_member('newgolfer', enrolled=False))
    assert 'href="/golf/join"' in _golf_strip(client)
    page = client.get('/golf/join')
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert 'Handicap Pay Sheet' in body and 'Pollyanna Pay Sheet' in body


@pytest.mark.parametrize('slug', ['handicap', 'pollyanna'])
def test_joining_seats_2027_and_the_strip_turns_into_the_way_in(app, client, golf_leagues, slug):
    user = make_member('joiner', enrolled=False)
    login(client, user)
    resp = client.post('/golf/join', data={'league': slug})
    assert resp.status_code == 302 and resp.location.endswith(f'/golf/{slug}/')
    line = db.session.query(GolfEnrollment).filter_by(user_id=user.id).one()
    assert (line.season_year, line.league_id) == (2027, golf_leagues[slug].id)
    strip = _golf_strip(client)
    assert 'Enter The Pay Sheet' in strip and 'Join' not in strip


def test_a_2026_player_still_has_to_join_2027(app, client, monkeypatch):
    user = make_member('imported', enrolled=False)
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2026)
    admin_enroll(user.id)
    db.session.commit()
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2027)
    login(client, user)
    assert 'href="/golf/join"' in _golf_strip(client)
