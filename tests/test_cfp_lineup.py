"""The live lounge lineup since 2026-12-17 (ADR-082): the CFP pool in
Survivor's seat beside the Docket, and Survivor for its own members only."""
import pytest

from extensions import db
from games.cfb.models import CfbEnrollment
from tests._cfp_fixtures import THURSDAY, login, make_first_round, make_member, set_now


@pytest.fixture(autouse=True)
def _thursday(monkeypatch):
    set_now(monkeypatch, THURSDAY)
    monkeypatch.setenv('DOCKET_FAKE_NOW', THURSDAY)
    monkeypatch.setenv('CFB_FAKE_NOW', '2026-12-17T20:00:00')


def test_a_visitor_meets_the_pool_and_never_the_finished_survivor(app, client):
    body = client.get('/').get_data(as_text=True)
    assert 'join--cfp' in body
    assert 'join--docket' in body
    assert '/cfb/join' not in body
    assert 'CFB Survivor Pool' not in body


def test_the_visitors_join_link_returns_to_the_pool(app, client):
    body = client.get('/').get_data(as_text=True)
    assert 'next=/cfp/join' in body or 'next=%2Fcfp%2Fjoin' in body


def test_a_survivor_member_keeps_a_way_back_to_the_room(app, client):
    with app.app_context():
        user = make_member('survivor', enrolled=False)
        db.session.add(CfbEnrollment(user_id=user.id, season_year=2026))
        db.session.commit()
        login(client, user)
        body = client.get('/').get_data(as_text=True)
    assert 'class="second-bill' in body
    assert 'href="/cfb/"' in body
    assert 'hl-panel--cfp' in body          # joining is still open


def test_a_docket_only_member_is_not_shown_survivor(app, client):
    from games.docket.services.enrollment import admin_enroll
    with app.app_context():
        make_first_round()
        user = make_member('docketeer', enrolled=False)
        admin_enroll(user.id)
        login(client, user)
        body = client.get('/').get_data(as_text=True)
    assert 'hl-panel--docket' in body
    assert 'Join the Pool' in body
    assert 'CFB Survivor Pool' not in body
