"""The sheet's terms: a league's entry fee and its line on the join page.

Both live on the ``golf_league`` row and change from The Tab, by the platform
admin only, one league at a time. No deploy and no shell.
"""
import pytest

from extensions import db
from games.golf.models import GolfEnrollment
from games.golf.services.leagues import league_by_slug
from models.user import User
from tests._registry_helpers import set_status


def _user(username, is_admin=False):
    user = User(username=username, email=f'{username}@test.com', is_admin=is_admin)
    user.set_password('pw')
    db.session.add(user)
    db.session.commit()
    return user


def _login(client, user):
    with client.session_transaction() as sess:
        sess['_user_id'] = user.auth_id
        sess['_fresh'] = True


def _terms(slug='pollyanna'):
    db.session.expire_all()
    league = league_by_slug(slug)
    return league.entry_fee, league.blurb


SEEDED = {'handicap': (25, "Brad's pool."), 'pollyanna': (25, "Tom T's pool.")}
TERMS = '/golf/pollyanna/admin/terms'


def test_each_league_is_seeded_with_its_own_line(app, golf_leagues):
    assert {slug: _terms(slug) for slug in SEEDED} == SEEDED


def test_the_admin_changes_one_leagues_terms(app, client, golf_leagues):
    _login(client, _user('padmin', is_admin=True))

    resp = client.post(TERMS, data={'entry_fee': '40', 'blurb': '  The Splash crowd.  '},
                       follow_redirects=True)

    assert resp.status_code == 200
    assert _terms() == (40, 'The Splash crowd.')
    assert _terms('handicap') == SEEDED['handicap']
    page = resp.get_data(as_text=True)
    assert '$40 a line' in page                       # back on The Tab, at the new fee
    assert 'name="entry_fee"' in page and 'value="40"' in page
    assert 'value="The Splash crowd."' in page


@pytest.mark.parametrize('bad', [
    {'entry_fee': '-5', 'blurb': 'Fine.'},
    {'entry_fee': '12.50', 'blurb': 'Fine.'},
    {'entry_fee': '', 'blurb': 'Fine.'},
    {'entry_fee': '99999999999', 'blurb': 'Fine.'},   # past the column, on Postgres
    {'entry_fee': '40', 'blurb': '   '},
    {'entry_fee': '40', 'blurb': 'x' * 121},
], ids=['negative', 'cents', 'no fee', 'too big', 'blank line', 'long line'])
def test_bad_terms_change_nothing(app, client, golf_leagues, bad):
    _login(client, _user('padmin', is_admin=True))

    resp = client.post(TERMS, data=bad, follow_redirects=True)

    assert resp.status_code == 200
    assert 'Nothing was changed.' in resp.get_data(as_text=True)
    assert _terms() == SEEDED['pollyanna']


def test_a_league_commissioner_neither_sees_nor_changes_the_terms(app, client, golf_leagues):
    commish = _user('polly_commish')
    db.session.add(GolfEnrollment(
        user_id=commish.id, league_id=golf_leagues['pollyanna'].id,
        season_year=app.config['SEASON_YEAR'], is_admin=True))
    db.session.commit()
    _login(client, commish)

    tab = client.get('/golf/pollyanna/admin/payments')
    assert tab.status_code == 200
    assert 'name="entry_fee"' not in tab.get_data(as_text=True)
    client.post(TERMS, data={'entry_fee': '1', 'blurb': 'Mine.'})
    assert _terms() == SEEDED['pollyanna']


def test_the_join_page_reads_the_leagues_own_line(app, client, golf_leagues, monkeypatch):
    set_status(monkeypatch, 'golf', 'open')
    golf_leagues['pollyanna'].blurb = 'A line from the row.'
    db.session.commit()
    _login(client, _user('joiner'))

    page = client.get('/golf/join').get_data(as_text=True)

    assert 'A line from the row.' in page
    assert 'Brad&#39;s pool.' in page
