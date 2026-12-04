"""The season's CFP field (games/cfb/services/cfp_field.py).

Entered after Selection Day with ``flask cfb cfp-field`` (12 names, seed 1
first), stored as ``CfbTeam.cfp_seed``. A field team outside the pool gets
a pool row so it can be picked. A playoff week's import keeps only games
between two field teams, so a bowl team never reaches a CFP board; setup
refuses a playoff week before the field exists; the player card's CFP board
lists the field.
"""
from unittest.mock import patch

from extensions import db
from games.cfb.models import CfbGame, CfbTeam
from games.cfb.services import weeks as week_reads
from games.cfb.services.cfp_field import cfp_field
from tests._cfb_fixtures import (
    make_enrollment,
    make_game,
    make_team,
    make_user,
    make_week,
)
from tests.test_cfb_automation import FUTURE_DEADLINE, _api_response, _setup_event

FIELD = ['Indiana', 'Ohio State', 'Georgia', 'Texas Tech', 'Oregon', 'Ole Miss',
         'Texas A&M', 'Oklahoma', 'Alabama', 'Miami', 'Tulane', 'James Madison']
ODDS = 'games.cfb.services.automation.odds_api_get'


def _cli(app, *args):
    return app.test_cli_runner().invoke(args=['cfb', 'cfp-field', *args])


def _pool(*names):
    teams = [make_team(n) for n in names]
    db.session.commit()
    return teams


# ── entering the field ──────────────────────────────────────────────────────

def test_the_field_is_entered_in_seed_order_and_fills_the_pool(app):
    _pool('Indiana', 'Ohio State', 'Georgia', 'Alabama')
    result = _cli(app, *[n.lower() for n in FIELD])     # case does not matter
    assert result.exit_code == 0, result.output
    assert cfp_field() == FIELD
    added = CfbTeam.query.filter_by(season_year=2026, name='James Madison').one()
    assert (added.conference, added.cfp_seed) == ('Sun Belt', 12)
    assert '(added to the pool)' in result.output
    assert len(week_reads.season_teams()) == 12


def test_no_names_prints_the_field(app):
    assert 'no 2026 field entered yet' in _cli(app).output
    _cli(app, *FIELD)
    output = _cli(app).output
    assert ' 1. Indiana' in output and '12. James Madison' in output


def test_a_wrong_count_a_repeat_or_an_unknown_name_writes_nothing(app):
    eleven = _cli(app, *FIELD[:11])
    assert eleven.exit_code == 1 and 'got 11' in eleven.output
    repeat = _cli(app, *FIELD[:11], 'Indiana')
    assert repeat.exit_code == 1 and 'Entered more than once: Indiana' in repeat.output
    unknown = _cli(app, *FIELD[:11], 'Ohio St')
    assert unknown.exit_code == 1
    assert '"Ohio St" is not a team' in unknown.output and 'Ohio State' in unknown.output
    assert cfp_field() == [] and week_reads.season_teams() == []


def test_a_dry_run_writes_nothing(app):
    result = _cli(app, '--dry-run', *FIELD)
    assert result.exit_code == 0 and 'nothing written' in result.output
    assert cfp_field() == [] and week_reads.season_teams() == []


def test_a_re_entry_reseeds_and_clears_the_team_it_drops(app):
    _cli(app, *FIELD)
    corrected = [*FIELD[:11], 'BYU']
    result = _cli(app, *corrected)
    assert result.exit_code == 0
    assert cfp_field() == corrected
    assert 'no longer seeded: James Madison' in result.output


def test_a_re_entry_after_a_playoff_import_needs_force(app):
    _cli(app, *FIELD)
    indiana, ohio = (CfbTeam.query.filter_by(season_year=2026, name=n).one()
                     for n in ('Indiana', 'Ohio State'))
    make_game(make_week(16, is_playoff=True), indiana, ohio)
    db.session.commit()
    corrected = [*FIELD[:11], 'BYU']
    refused = _cli(app, *corrected)
    assert refused.exit_code == 1 and 'Week 16 already imported' in refused.output
    assert cfp_field() == FIELD
    assert _cli(app, '--force', *corrected).exit_code == 0
    assert cfp_field() == corrected


def test_the_field_is_the_configured_seasons(app):
    make_team('Indiana', season_year=2025).cfp_seed = 1
    db.session.commit()
    assert cfp_field() == []


# ── the playoff import ──────────────────────────────────────────────────────

def _import(app, week, events):
    from games.cfb.services.automation import _import_games_for_week
    app.config['ODDS_API_KEY'] = 'test-key'
    with patch(ODDS, return_value=_api_response(events)):
        return _import_games_for_week(week, week.start_date, week.deadline)


def _matchups(week):
    return sorted((g.get_away_team_display(), g.get_home_team_display())
                  for g in CfbGame.query.filter_by(week_id=week.id))


def test_a_playoff_week_imports_only_games_between_two_field_teams(app):
    _pool('Texas', 'Clemson')                                 # pool, not field
    _cli(app, *FIELD)
    week16 = make_week(16, is_playoff=True, deadline=FUTURE_DEADLINE)
    imported = _import(app, week16, [
        _setup_event('Oregon Ducks', 'James Madison Dukes', 'cfp1'),     # CFP
        _setup_event('Ole Miss Rebels', 'Tulane Green Wave', 'cfp2'),    # CFP
        _setup_event('Texas Longhorns', 'Alabama Crimson Tide', 'b1'),   # field v pool
        _setup_event('Clemson Tigers', 'Texas Longhorns', 'b2'),         # pool v pool
        _setup_event('Oklahoma Sooners', 'Navy Midshipmen', 'b3'),       # field v outsider
    ])
    assert imported == 2
    assert _matchups(week16) == [('James Madison', 'Oregon'), ('Tulane', 'Ole Miss')]
    assert all(g.home_team_id and g.away_team_id
               for g in CfbGame.query.filter_by(week_id=week16.id))


def test_a_regular_week_import_is_unchanged(app):
    _pool('Texas', 'Clemson')
    _cli(app, *FIELD)
    week13 = make_week(13, deadline=FUTURE_DEADLINE)
    imported = _import(app, week13, [
        _setup_event('Clemson Tigers', 'Texas Longhorns', 'r1'),
        _setup_event('Oklahoma Sooners', 'Navy Midshipmen', 'r2'),
    ])
    assert imported == 2


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
def test_setup_refuses_a_playoff_week_before_the_field(mock_send, app):
    from games.cfb.services.automation import run_setup
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    alabama, georgia = _pool('Alabama', 'Georgia')
    for n in range(1, 15):
        make_game(make_week(n, is_complete=True), alabama, georgia)
    db.session.commit()
    with patch(ODDS) as odds:
        result = run_setup()
    odds.assert_not_called()
    assert result['status'] == 'error' and result['week_number'] == 16
    assert week_reads.week_by_number(16) is None
    (call,) = mock_send.call_args_list
    assert 'CFP field' in call.args[1] and 'flask cfb cfp-field' in call.args[2]


@patch('games.cfb.services.automation.send_platform_email', return_value=True)
def test_an_orphaned_playoff_week_is_not_retried_before_the_field(mock_send, app):
    from games.cfb.services.automation import run_setup
    app.config['ADMIN_EMAIL'] = 'commish@cccfantasy.com'
    make_week(16, is_playoff=True, deadline=FUTURE_DEADLINE)
    db.session.commit()
    with patch(ODDS) as odds:
        result = run_setup()
    odds.assert_not_called()
    assert result['status'] == 'error' and result['week_number'] == 16


# ── the player card ─────────────────────────────────────────────────────────

def test_the_cards_cfp_board_lists_the_field(app):
    from games.cfb.services.card import build_player_card
    _pool('Texas')
    _cli(app, *FIELD)
    teams = {t.name: t for t in week_reads.season_teams()}
    week16 = make_week(16, is_playoff=True, is_active=True, deadline=FUTURE_DEADLINE)
    make_game(week16, teams['Oregon'], teams['James Madison'], spread=-14.0)
    user = make_user('member')
    enrollment = make_enrollment(user)
    db.session.commit()
    card = build_player_card(user.id, enrollment)
    assert card['in_cfp']
    assert sorted(t.name for t in card['available_teams']) == ['James Madison', 'Oregon']
    assert sorted(t.name for t in card['cfp_teams_on_bye']) == sorted(
        set(FIELD) - {'Oregon', 'James Madison'})
