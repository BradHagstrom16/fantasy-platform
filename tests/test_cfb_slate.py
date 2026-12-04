"""The Slate (games/cfb/services/slate.py, /cfb/slate; DESIGN.md 9.16): the
open week's board read only, for anyone. Pool states are the pick board's
one rule with no used set; beside each open pool team, the still-standing
who still hold it, read from locked weeks only (9.9) and from the week's
phase (the CFP reset). No picker hooks, no form."""
from datetime import datetime, timedelta

import pytest

from extensions import db
from games.cfb.models import CfbGame
from games.cfb.services import board as board_service
from games.cfb.services.slate import SLATE_NAMES_MAX, build_slate
from games.cfb.utils import get_current_time, make_aware
from tests._cfb_fixtures import (
    PAST_DEADLINE,
    make_enrollment,
    make_game,
    make_pick,
    make_team,
    make_user,
    make_week,
)

FUTURE_DEADLINE = datetime(2099, 9, 5, 11, 0)


def _login(client, user):
    with client.session_transaction() as sess:
        sess['_user_id'] = user.auth_id
        sess['_fresh'] = True


@pytest.fixture
def season(app):
    """Two survivors (Ann, Bob) and one out (Cy).

    Week 1 (locked): Ann took Georgia, Bob took Iowa, Cy took Utah.
    Week 2 (open): Georgia (-7) v Iowa; Utah (-20) v Ohio State; Texas v a
    non-pool opponent; Oregon v Miami already kicked off. Ann has picked
    Iowa this week, hidden.
    """
    with app.app_context():
        ann, bob, cy = (make_user(n) for n in ('ann', 'bob', 'cy'))
        make_enrollment(ann, display_name='Ann')
        make_enrollment(bob, lives=1, display_name='Bob')
        make_enrollment(cy, lives=0, eliminated=True, display_name='Cy')
        teams = {n: make_team(n) for n in (
            'Georgia', 'Iowa', 'Utah', 'Ohio State', 'Texas', 'Oregon', 'Miami')}
        w1 = make_week(1, deadline=PAST_DEADLINE, is_complete=True)
        w2 = make_week(2, deadline=FUTURE_DEADLINE, is_active=True)
        make_game(w1, teams['Georgia'], teams['Iowa'], spread=-3.0, winner='home')
        make_pick(ann, w1, teams['Georgia'], is_correct=True)
        make_pick(bob, w1, teams['Iowa'], is_correct=False)
        make_pick(cy, w1, teams['Utah'], is_correct=False)
        make_game(w2, teams['Georgia'], teams['Iowa'], spread=-7.0)
        make_game(w2, teams['Utah'], teams['Ohio State'], spread=-20.0)
        db.session.add(CfbGame(week_id=w2.id, home_team_id=teams['Texas'].id,
                               away_team_id=None, away_team_name='Sam Houston',
                               home_team_spread=-10.0, game_time=FUTURE_DEADLINE))
        started = make_game(w2, teams['Oregon'], teams['Miami'], spread=-2.0)
        started.game_time = datetime(2026, 1, 1, 12, 0)
        make_pick(ann, w2, teams['Iowa'])            # open week: never read
        db.session.commit()
        return {'w2': w2.id, 'ann': ann.id, 'cy': cy.id,
                **{n: t.id for n, t in teams.items()}}


def _slate(app, season):
    from games.cfb.models import CfbWeek
    with app.app_context():
        return build_slate(db.session.get(CfbWeek, season['w2']), get_current_time())


def _names(holding):
    return [e.get_display_name() for e in holding.holders]


def test_states_follow_the_pick_boards_one_rule(app, season):
    with app.app_context():
        s = _slate(app, season)
        by_team = {}
        for game in s.games:
            for side, team_id in (('home', game.home_team_id), ('away', game.away_team_id)):
                by_team[team_id or game.away_team_name] = s.board_states[game.id][side]
    assert by_team[season['Georgia']] == 'open'
    assert by_team[season['Iowa']] == 'open'
    assert by_team[season['Utah']] == 'too_favored'
    assert by_team[season['Ohio State']] == 'open'
    assert by_team[season['Texas']] == 'open'
    assert by_team['Sam Houston'] == 'not_in_pool'
    assert by_team[season['Oregon']] == 'started'
    assert by_team[season['Miami']] == 'started'


def test_holders_read_locked_weeks_only(app, season):
    """Ann's open Week 2 Iowa pick never enters a holder list (9.9)."""
    with app.app_context():
        s = _slate(app, season)
        assert _names(s.holdings[season['Georgia']]) == ['Bob']
        assert [x.enrollment.get_display_name() for x in s.holdings[season['Georgia']].spent_by] == ['Ann']
        assert _names(s.holdings[season['Iowa']]) == ['Ann']          # Bob spent it in Week 1
        assert _names(s.holdings[season['Ohio State']]) == ['Ann', 'Bob']
        # Cy is out: never a holder, never a spender, his Utah counts for nothing.
        assert _names(s.holdings[season['Utah']]) == ['Ann', 'Bob']
        assert (s.survivors, s.total, s.names) == (2, 3, True)
        # Open teams each survivor still holds: Ann Iowa/Ohio State/Texas, Bob Georgia/Ohio State/Texas.
        assert [(e.get_display_name(), n) for e, n in s.survivor_open] == [('Ann', 3), ('Bob', 3)]


def test_the_page_is_public_and_never_a_picker(app, client, season):
    resp = client.get('/cfb/slate')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'The Week 2 Slate' in html
    assert 'Still open to' in html and 'Sam Houston' in html
    # Ohio State and Texas are still held by both: one line, not the roll again.
    assert html.count('Open to everyone still standing.') == 2
    # Georgia: Bob still has it, Ann spent it in Week 1.
    assert 'No survivor still has it.' not in html
    for hook in ('role="button"', 'data-team-id', '<form', 'pickConfirmBar', 'csrf_token'):
        assert hook not in html.split('<main')[-1], hook
    # The open week's picks are never read: nothing reads as spent in Week 2.
    assert 'spent it <span class="cfb-field-when">Week 2' not in html
    assert 'spent it <span class="cfb-field-when">Week 1' in html


@pytest.mark.parametrize('who', ['ann', 'cy'])
def test_members_see_it_too(app, client, season, who):
    from models import User
    with app.app_context():
        user = db.session.get(User, season[who])
        _login(client, user)
    assert client.get('/cfb/slate').status_code == 200


def test_no_open_week_is_an_empty_state(app, client):
    with app.app_context():
        make_week(1, deadline=PAST_DEADLINE, is_active=True)
        db.session.commit()
    resp = client.get('/cfb/slate')
    assert resp.status_code == 200
    assert 'No slate is open right now.' in resp.get_data(as_text=True)


def test_a_large_field_counts_instead_of_naming(app, season):
    with app.app_context():
        for i in range(SLATE_NAMES_MAX):
            make_enrollment(make_user(f'extra{i}'), display_name=f'Extra {i}')
        db.session.commit()
        s = _slate(app, season)
    assert s.survivors == SLATE_NAMES_MAX + 2 and s.names is False


def test_count_mode_renders_a_count(app, client, season):
    with app.app_context():
        for i in range(SLATE_NAMES_MAX):
            make_enrollment(make_user(f'extra{i}'), display_name=f'Extra {i}')
        db.session.commit()
    html = client.get('/cfb/slate').get_data(as_text=True)
    assert f'of {SLATE_NAMES_MAX + 2} still standing' in html
    assert 'Still open to' not in html


def test_playoff_week_reads_playoff_picks_only(app):
    """The CFP reset (1.10): a regular-season spend does not follow a team
    into the playoff; a revealed playoff round does, and its loser is out."""
    with app.app_context():
        ann = make_user('ann')
        make_enrollment(ann, display_name='Ann')
        georgia, texas, ohio, oregon = (make_team(n) for n in ('Georgia', 'Texas', 'Ohio State', 'Oregon'))
        w1 = make_week(1, deadline=PAST_DEADLINE, is_complete=True)
        make_game(w1, georgia, texas, spread=-3.0, winner='home')
        make_pick(ann, w1, georgia, is_correct=True)
        r1 = make_week(16, deadline=PAST_DEADLINE + timedelta(days=1), is_playoff=True, is_complete=True)
        make_game(r1, texas, oregon, spread=-1.0, winner='home')
        make_pick(ann, r1, texas, is_correct=True)
        r2 = make_week(17, deadline=FUTURE_DEADLINE, is_playoff=True, is_active=True)
        make_game(r2, georgia, texas, spread=-2.0)
        make_game(r2, ohio, oregon, spread=-4.0)
        db.session.commit()
        s = build_slate(r2, get_current_time())
        assert _names(s.holdings[georgia.id]) == ['Ann']      # regular-season spend reset
        assert _names(s.holdings[texas.id]) == []              # spent in the first round
        states = {g.home_team_id: s.board_states[g.id] for g in s.games}
        assert states[ohio.id]['away'] == 'cfp_out'            # Oregon lost in round one


def test_open_pool_teams_is_the_pick_pages_rule(app, season):
    """One rule for both pages: a used team drops out for the player only."""
    from games.cfb.models import CfbWeek
    with app.app_context():
        week = db.session.get(CfbWeek, season['w2'])
        games = CfbGame.query.filter_by(week_id=week.id).all()
        for g in games:
            g._aware_time = make_aware(g.game_time)
        now = get_current_time()
        pool = {t.name for t in board_service.open_pool_teams(
            games, used_ids=set(), cfp_out_names=set(), current_time=now)}
        mine = {t.name for t in board_service.open_pool_teams(
            games, used_ids={season['Georgia']}, cfp_out_names=set(), current_time=now)}
    assert pool == {'Georgia', 'Iowa', 'Ohio State', 'Texas'}
    assert mine == pool - {'Georgia'}


@pytest.mark.parametrize('who, pill, not_pill', [
    (None, 'The Slate', 'Pick'),     # a visitor
    ('cy', 'The Slate', 'Pick'),     # out of the pool
    ('ann', 'Pick', 'The Slate'),    # still standing: her own board, never both
])
def test_subnav_offers_the_slate_to_everyone_but_an_active_player(
        app, client, season, who, pill, not_pill):
    """One request per test: Flask-Login caches the user on ``g`` for the
    life of the fixture's app context."""
    from models import User
    if who:
        with app.app_context():
            _login(client, db.session.get(User, season[who]))
    html = client.get('/cfb/field').get_data(as_text=True)
    assert f'>{pill}</a>' in html
    assert f'>{not_pill}</a>' not in html
