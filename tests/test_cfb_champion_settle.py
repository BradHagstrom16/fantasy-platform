"""No champion until the week settles (games/cfb/services/season_state.py).

Per-game grading puts a loser out the hour their game goes final, but the
whole-pool revival waits for the week to complete. Championship Saturday
2026: one member's team had lost, the only other member's game had not been
played, and the room and the lounge named that member champion. Had their
team lost too, the pool was wiped and both came back. Every champion surface
(the lounge's 'post' state, the room's championship page, the player card)
waits for the week, like the jobs and the record already did.
"""
from datetime import datetime

from extensions import db
from games.cfb.models import CfbEnrollment, CfbGame
from games.cfb.services.game_logic import process_week_results
from games.cfb.services.lounge import cfb_lounge_state
from games.cfb.services.season_state import champion_decided, season_decided
from models.user import User
from tests._cfb_fixtures import (
    make_enrollment,
    make_game,
    make_pick,
    make_team,
    make_user,
    make_week,
)
from tests._registry_helpers import pin_fall_bill

WEEK13_DEADLINE = datetime(2026, 11, 28, 11, 0)   # naive pool wall clock
WEEK14_DEADLINE = datetime(2026, 12, 5, 11, 0)
SATURDAY_NIGHT = '2026-12-06T02:00:00'            # Sat Dec 5, 8:00 PM CT


def _saturday_night(monkeypatch):
    monkeypatch.setenv('CFB_FAKE_NOW', SATURDAY_NIGHT)
    monkeypatch.setenv('DOCKET_FAKE_NOW', SATURDAY_NIGHT)


def _championship_week():
    """Two members left on one life each. Week 14: Liberty has lost (the
    first member's pick), Georgia has not played (the second member's).

    Returns ``(week14 id, Georgia's game id, {name: enrollment id})``.
    """
    week13 = make_week(13, deadline=WEEK13_DEADLINE, is_complete=True)
    liberty, kennesaw = make_team('Liberty'), make_team('Kennesaw State')
    georgia, alabama = make_team('Georgia'), make_team('Alabama')
    make_game(week13, georgia, liberty, spread=-3.0, winner='home')
    first = make_enrollment(make_user('first'), lives=1, display_name='First Member')
    second = make_enrollment(make_user('second'), lives=1, display_name='Second Member')
    week14 = make_week(14, deadline=WEEK14_DEADLINE, is_active=True)
    make_game(week14, liberty, kennesaw, spread=-3.0, winner='away')
    pending = make_game(week14, georgia, alabama, spread=-3.0)
    make_pick(first.user, week14, liberty)
    make_pick(second.user, week14, georgia)
    db.session.commit()
    ids = (week14.id, pending.id, {'first': first.id, 'second': second.id})
    assert process_week_results(week14.id)['completed'] is False
    return ids


def _settle(week_id, game_id, *, georgia_won):
    db.session.get(CfbGame, game_id).home_team_won = georgia_won
    db.session.commit()
    assert process_week_results(week_id)['completed'] is True


def _get(app, path, username=None):
    """GET ``path`` in its own app context (Flask-Login caches the viewer on
    ``g``), as ``username`` when given."""
    with app.app_context():
        client = app.test_client()
        if username:
            user = db.session.scalar(db.select(User).filter_by(username=username))
            with client.session_transaction() as sess:
                sess['_user_id'] = user.auth_id
                sess['_fresh'] = True
        resp = client.get(path)
        assert resp.status_code == 200
        return resp.get_data(as_text=True)


def _alive():
    return CfbEnrollment.query.filter_by(is_eliminated=False).count()


def test_the_only_member_left_is_not_champion_while_their_game_is_unplayed(app, monkeypatch):
    _saturday_night(monkeypatch)
    _, _, members = _championship_week()
    assert _alive() == 1                       # per-game grading put First out
    assert not champion_decided() and not season_decided()
    assert cfb_lounge_state() == 'live'

    room = _get(app, '/cfb/')
    assert 'championship-hero' not in room
    assert 'CFB Survivor Pool Champion' not in room
    assert 'Last One Standing' not in _get(app, f"/cfb/player/{members['second']}")
    assert 'Sole Survivor' not in _get(app, '/', 'second')


def test_the_week_completing_with_one_left_names_the_champion(app, monkeypatch):
    _saturday_night(monkeypatch)
    pin_fall_bill(monkeypatch)
    week_id, game_id, members = _championship_week()
    _settle(week_id, game_id, georgia_won=True)
    assert champion_decided() and season_decided()
    assert cfb_lounge_state() == 'post'

    room = _get(app, '/cfb/')
    assert 'championship-hero' in room
    assert 'Second Member' in room
    assert 'Last One Standing' in _get(app, f"/cfb/player/{members['second']}")
    assert 'Last One Standing' not in _get(app, f"/cfb/player/{members['first']}")
    assert 'Sole Survivor' in _get(app, '/', 'second')


def test_the_last_game_lost_revives_both_and_names_nobody(app, monkeypatch):
    _saturday_night(monkeypatch)
    week_id, game_id, members = _championship_week()
    _settle(week_id, game_id, georgia_won=False)
    assert _alive() == 2                       # the whole-pool wipe, revived
    assert not champion_decided() and not season_decided()
    assert cfb_lounge_state() == 'live'

    assert 'championship-hero' not in _get(app, '/cfb/')
    for name in ('first', 'second'):
        assert 'Last One Standing' not in _get(app, f'/cfb/player/{members[name]}')


def test_a_sole_survivor_with_every_week_complete_is_champion(app):
    """The control: nothing mid-grading, so one left is the champion."""
    make_enrollment(make_user('champ'), lives=1)
    make_enrollment(make_user('out'), lives=0, eliminated=True)
    make_week(13, deadline=WEEK13_DEADLINE, is_complete=True)
    db.session.commit()
    assert champion_decided()


def test_a_tiebreak_finish_has_no_sole_champion(app):
    """Two standing after the final week: the season is decided, but the
    room's championship page is the sole survivor's alone."""
    from games.cfb.services.season_state import final_week_number
    make_enrollment(make_user('a'), lives=1)
    make_enrollment(make_user('b'), lives=1)
    make_week(final_week_number(), is_playoff=True, is_complete=True)
    db.session.commit()
    assert season_decided() and not champion_decided()
