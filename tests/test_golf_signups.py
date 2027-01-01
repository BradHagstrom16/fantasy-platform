"""Golf open for 2027 sign-ups, seated in the lounge (Phase L, ADR-089): the
home page carries the ask for a visitor, a member without a seat, and a 2026
player, and the seat turns it into the way in."""
import re
from pathlib import Path

import pytest

from extensions import db
from games.golf.models import GolfEnrollment
from games.golf.services.enrollment import admin_enroll
from tests._cfp_fixtures import login, make_member, set_now

NEW_YEARS_DAY = '2027-01-01T20:00:00'


@pytest.fixture(autouse=True)
def _new_year(monkeypatch, app, golf_leagues):
    set_now(monkeypatch, NEW_YEARS_DAY)
    for seam in ('DOCKET_FAKE_NOW', 'CFB_FAKE_NOW', 'GOLF_FAKE_NOW'):
        monkeypatch.setenv(seam, NEW_YEARS_DAY)
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2027)


def _golf_panel(client):
    body = client.get('/').get_data(as_text=True)
    assert 'id="second-bill-golf"' not in body
    return re.search(r'<section class="hl-panel hl-panel--golf.*?</section>', body, re.S).group()


def test_golf_is_open_and_seated():
    from games.registry import get_entry
    golf = get_entry('golf')
    assert golf.status == 'open' and golf.is_seated


def test_a_member_signs_a_line_and_never_takes_a_seat():
    """ADR-090: golf's pages say sign and line. Jinja comments are not copy."""
    root = Path(__file__).resolve().parent.parent / 'games' / 'golf' / 'templates'
    for page in sorted(root.rglob('*.html')):
        copy = re.sub(r'\{#.*?#\}', '', page.read_text(), flags=re.S)
        assert not re.search(r'\bseats?\b', copy, re.I), page.name


def test_signing_confirms_in_the_same_words(client):
    login(client, make_member('inked', enrolled=False))
    page = client.get('/golf/join').get_data(as_text=True)
    assert re.search(r'You sign as\s*<strong class="golf-join-ink">', page)
    signed = client.post('/golf/join', data={'league': 'handicap'}, follow_redirects=True)
    assert 'Signed. You&#39;re on the Handicap Pay Sheet.' in signed.get_data(as_text=True)


def test_a_visitor_is_sent_through_registration_to_the_join_page(client):
    body = client.get('/').get_data(as_text=True)
    card = body[body.index('join--golf'):]
    assert re.search(r'href="/register\?next=(/|%2F)golf(/|%2F)join"', card)


def test_a_signed_in_member_goes_straight_to_the_join_page(app, client):
    login(client, make_member('newgolfer', enrolled=False))
    assert 'class="hl-cta" href="/golf/join">Sign the Sheet</a>' in _golf_panel(client)
    page = client.get('/golf/join')
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert 'Handicap Pay Sheet' in body and 'Pollyanna Pay Sheet' in body


@pytest.mark.parametrize('slug', ['handicap', 'pollyanna'])
def test_joining_seats_2027_and_the_panel_turns_into_the_way_in(app, client, golf_leagues, slug):
    user = make_member('joiner', enrolled=False)
    login(client, user)
    resp = client.post('/golf/join', data={'league': slug})
    assert resp.status_code == 302 and resp.location.endswith(f'/golf/{slug}/')
    line = db.session.query(GolfEnrollment).filter_by(user_id=user.id).one()
    assert (line.season_year, line.league_id) == (2027, golf_leagues[slug].id)
    panel = _golf_panel(client)
    assert 'Enter the Room' in panel and '/golf/join' not in panel


def test_a_2026_player_still_has_to_join_2027(app, client, monkeypatch):
    user = make_member('imported', enrolled=False)
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2026)
    admin_enroll(user.id)
    db.session.commit()
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2027)
    login(client, user)
    assert 'href="/golf/join"' in _golf_panel(client)
