"""The lounge as the 2026 seasons end (ADR-089): three seats, then two, then
golf alone, each on its own date with no deploy.

The Docket's seat ends Tue Jan 19 2027 and the CFP pool's Tue Feb 2, both at
6:00 AM CT, a week after the final standings settle. A game past its seat
moves to the second bill, for its own members. Whoever the page is for, the
games still taking entries lead it, and the line above the bill counts only
those.
"""
import re
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from extensions import db
from games import registry
from games.docket.services.enrollment import admin_enroll as docket_enroll
from games.golf.services.enrollment import admin_enroll as golf_enroll
from tests._cfp_fixtures import login, make_member, set_now
from tests._registry_helpers import set_status


@pytest.fixture(autouse=True)
def _golf_2027(monkeypatch, app):
    monkeypatch.setitem(app.config, 'SEASON_YEAR', 2027)


def _at(monkeypatch, iso):
    set_now(monkeypatch, iso)
    for seam in ('DOCKET_FAKE_NOW', 'CFB_FAKE_NOW', 'GOLF_FAKE_NOW'):
        monkeypatch.setenv(seam, iso)


def _home(client):
    return client.get('/').get_data(as_text=True)


def _panels(body):
    return re.findall(r'<section class="hl-panel hl-panel--([a-z]+)', body)


def _rows(body):
    return re.findall(r'class="hl-duo hl-duo--(\w+)"', body)


def _cards(body):
    return re.findall(r'class="join hl-conv join--([a-z]+)', body)


def _strips(body):
    return re.findall(r'id="second-bill-([a-z]+)"', body)


@pytest.mark.parametrize('iso, seated', [
    ('2027-01-05T18:00:00', ['cfp', 'docket', 'golf']),
    ('2027-01-19T11:59:59', ['cfp', 'docket', 'golf']),
    ('2027-01-19T12:00:00', ['cfp', 'golf']),
    ('2027-02-02T11:59:59', ['cfp', 'golf']),
    ('2027-02-02T12:00:00', ['golf']),
    ('2027-08-01T12:00:00', ['golf']),
])
def test_each_seat_ends_on_its_date(app, monkeypatch, iso, seated):
    _at(monkeypatch, iso)
    assert [e.slug for e in registry.lounge_games()] == seated


def test_the_docket_keeps_its_seat_for_a_week_past_its_season():
    from games.docket.services import lounge, weeks
    season_end = weeks.boundary_utc(weeks.TOTAL_WEEKS + 1)
    assert season_end == datetime(2027, 1, 12, 12, 0, tzinfo=UTC)
    assert (lounge.SEAT_ENDS_UTC - season_end).days == 7


# == a visitor ==============================================================

def test_a_visitor_meets_the_game_they_can_join_first(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-05T18:00:00')
    body = _home(client)
    assert _cards(body) == ['golf', 'cfp', 'docket']
    assert body.count('class="hl-cta"') == 1
    assert 'The Pay Sheet is open to new players.' in body
    assert 'games on the card' not in body
    assert 'First docket posts' not in body


def test_a_visitor_sees_a_decided_season_named_as_one(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-14T18:00:00')
    body = _home(client)
    docket = body[body.index('join--docket'):body.index('hl-signin')]
    assert 'Season Final &middot; The Docket' in docket
    assert 'The season is decided.' in docket
    assert 'The court is in session' not in docket


def test_the_pool_card_names_its_end(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-27T18:00:00')
    monkeypatch.setattr('games.cfp.services.lounge.cfp_lounge_state', lambda: 'post')
    body = _home(client)
    assert _cards(body) == ['golf', 'cfp']
    # Only golf can be joined, so the seal offers no choice.
    assert '<span class="hl-seal-core">CCC</span>' in body
    pool = body[body.index('join--cfp'):body.index('hl-signin')]
    assert 'Season Final &middot; CFP' in pool and 'The pool is decided.' in pool


def test_golf_alone_takes_the_whole_bill(app, client, monkeypatch):
    _at(monkeypatch, '2027-02-03T18:00:00')
    body = _home(client)
    assert _cards(body) == ['golf']
    assert 'hl-duo hl-duo--solo"' in body and 'hl-seal' not in body
    assert _strips(body) == []          # a closed game is never offered to a stranger
    assert 'The Pay Sheet is open to new players.' in body


def test_two_open_games_beside_a_closed_one(app, client, monkeypatch):
    """Counts the games taking entries, not the panels."""
    _at(monkeypatch, '2026-12-18T02:00:00')
    body = _home(client)
    assert _cards(body) == ['cfp', 'golf', 'docket']
    assert 'Two games are open to new players. Play one, or play both.' in body


# == a member ===============================================================

def test_a_member_of_nothing_is_offered_golf_first(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-05T18:00:00')
    login(client, make_member('newcomer', enrolled=False))
    body = _home(client)
    assert _panels(body) == ['golf', 'cfp', 'docket']
    assert re.search(r'Sign Your\s*<span class="home-metal-text">Name</span>', body)
    assert 'The Pay Sheet is open to new players.' in body


def test_a_newcomers_own_order_is_kept(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-05T18:00:00')
    user = make_member('sorted', enrolled=False)
    user.lounge_order = 'docket,cfp,golf'
    db.session.commit()
    login(client, user)
    assert _panels(_home(client)) == ['docket', 'cfp', 'golf']


def test_a_member_of_all_three_walks_through_the_winter(app, client, monkeypatch):
    user = make_member('threeseats')
    docket_enroll(user.id)
    golf_enroll(user.id)
    db.session.commit()
    login(client, user)

    _at(monkeypatch, '2027-01-05T18:00:00')
    body = _home(client)
    assert _panels(body) == ['cfp', 'docket', 'golf']
    assert _rows(body) == ['paired', 'wide']

    _at(monkeypatch, '2027-01-20T18:00:00')
    body = _home(client)
    assert _panels(body) == ['cfp', 'golf'] and _rows(body) == ['paired']
    assert _strips(body) == ['docket']
    assert 'The 2026 season is decided.' in body

    _at(monkeypatch, '2027-02-03T18:00:00')
    body = _home(client)
    assert _panels(body) == ['golf'] and _rows(body) == ['wide']
    # One game on the bill: no tile repeats it, and a member's strips for the
    # two finished games carry no sales pitch.
    assert 'court-games' not in body
    assert body.count('second-bill--member') == 2 and 'second-bill-sub' not in body
    assert _strips(body) == ['cfp', 'docket']
    assert 'The 2026 pool is decided.' in body


def test_a_docket_only_member_is_never_shown_the_closed_pool(app, client, monkeypatch):
    """Their own game leaving its seat does not make them a newcomer."""
    user = make_member('docketonly', enrolled=False)
    docket_enroll(user.id)
    db.session.commit()
    login(client, user)
    for iso, panels in (('2027-01-05T18:00:00', ['docket', 'golf']),
                        ('2027-01-20T18:00:00', ['golf'])):
        _at(monkeypatch, iso)
        assert _panels(_home(client)) == panels
    assert _strips(_home(client)) == ['docket']


def test_a_member_with_nothing_left_to_see_keeps_the_clubs_face(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-20T18:00:00')
    set_status(monkeypatch, 'golf', 'completed')
    user = make_member('docketlast', enrolled=False)
    docket_enroll(user.id)
    db.session.commit()
    login(client, user)
    assert _panels(_home(client)) == ['cfp']


def test_a_golf_only_member_sees_golf_alone_from_the_first_day(app, client, monkeypatch):
    _at(monkeypatch, '2027-01-05T18:00:00')
    user = make_member('golfonly', enrolled=False)
    golf_enroll(user.id)
    db.session.commit()
    login(client, user)
    body = _home(client)
    assert _panels(body) == ['golf'] and _strips(body) == []


# == the registry ===========================================================

def test_a_game_with_no_seat_date_is_seated_by_its_flag_alone():
    golf = registry.get_entry('golf')
    assert golf.lounge_seated is None and golf.is_seated
    assert golf.strip_cadence == golf.lounge_cadence
    assert not replace(golf, is_featured=False).is_seated


def test_every_seat_that_can_end_has_its_closing_line():
    for entry in registry.GAMES:
        assert bool(entry.lounge_seated) == bool(entry.final_cadence), entry.slug


def test_the_footer_year_is_the_current_year(client):
    assert f'&copy; {datetime.now(UTC).year} Corrupt' in _home(client)
