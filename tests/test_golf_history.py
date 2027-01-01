"""`flask golf history`: a past season held for someone with no account, and
the link to the account they make later (ADR-088).

Locked: a parked record cannot sign in and holds no username, email or name
against a sign-up; the season's pages keep the name; a link moves every row
and leaves nothing behind; both commands are all or nothing.
"""
import secrets
from datetime import datetime

import pytest
from sqlalchemy import func, select

from extensions import db
from games.docket.models import DocketEnrollment
from games.golf.models import (
    GolfEnrollment,
    GolfPick,
    GolfPlayer,
    GolfSeasonPlayerUsage,
    GolfTournament,
)
from games.golf.services.history import HistoryError, link, park, parked_records
from games.golf.services.legacy_import import run_import
from models.records import SeasonFinish
from models.user import User
from tests._golf_helpers import _viewer
from tests._golf_legacy_fixtures import build_legacy_db
from utils.display_name import normalize_display_name

PW = secrets.token_urlsafe(16)
STAMP = datetime(2026, 4, 9, 7, 0)


def _account(username, display_name=None, *, email=None):
    user = User(username=username, email=email or f'{username}@example.com',
                display_name=display_name)
    user.set_password(PW)
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def casey(app, golf_leagues):
    """An imported champion: a line, a pick, a used golfer and place 1."""
    league = golf_leagues['handicap']
    user = _account('CaseyOld', 'Casey')
    golfers = [GolfPlayer(api_player_id=f'g{i}', first_name='G', last_name=str(i)) for i in (1, 2)]
    event = GolfTournament(
        api_tourn_id='T1', name='Masters', season_year=2026, week_number=1,
        start_date=STAMP, end_date=datetime(2026, 4, 12), pick_deadline=STAMP,
        status='complete', results_finalized=True)
    db.session.add_all([*golfers, event])
    db.session.flush()
    db.session.add_all([
        GolfEnrollment(user_id=user.id, league_id=league.id, season_year=2026, total_points=5),
        GolfPick(user_id=user.id, league_id=league.id, tournament_id=event.id,
                 primary_player_id=golfers[0].id, backup_player_id=golfers[1].id,
                 updated_at=STAMP),
        GolfSeasonPlayerUsage(user_id=user.id, league_id=league.id, season_year=2026,
                              player_id=golfers[0].id),
        SeasonFinish(user_id=user.id, game='golf', season_year=2026, division='handicap',
                     division_name='Handicap Pay Sheet', name='Casey', place=1, field_size=1),
    ])
    db.session.commit()
    return user


def _run(app, *args):
    return app.test_cli_runner().invoke(args=['golf', 'history', *args])


def _rows(user_id):
    return [db.session.scalar(select(func.count()).select_from(m).where(m.user_id == user_id))
            for m in (GolfEnrollment, GolfPick, GolfSeasonPlayerUsage, SeasonFinish)]


# == park ===================================================================

def test_a_parked_record_cannot_sign_in(app, client, casey):
    assert casey.check_password(PW)
    park(['caseyold'], season=2026)
    db.session.commit()
    assert casey.is_history_only and not casey.is_active
    for login in ('CaseyOld', 'caseyold@example.com', casey.username, casey.email):
        body = client.post('/login', data={'username': login, 'password': PW},
                           follow_redirects=True).get_data(as_text=True)
        assert 'Invalid login or password.' in body, login
    # Even a right password would not open it.
    casey.set_password(PW)
    db.session.commit()
    client.post('/login', data={'username': casey.username, 'password': PW})
    with client.session_transaction() as sess:
        assert '_user_id' not in sess


def test_a_live_session_ends_when_the_account_is_parked(app, casey):
    user_id = casey.id
    with _viewer(app, user_id) as browser:
        assert browser.get('/profile').status_code == 200
        park(['CaseyOld'], season=2026)
        db.session.commit()
    with app.app_context():
        assert browser.get('/profile').status_code == 302


def test_the_person_signs_up_with_everything_they_had(app, client, casey):
    park(['CaseyOld'], season=2026)
    db.session.commit()
    resp = client.post('/register', data={
        'username': 'CaseyOld', 'email': 'caseyold@example.com', 'display_name': 'Casey',
        'password': PW, 'confirm_password': PW})
    assert resp.status_code == 302
    made = db.session.scalars(select(User).where(User.username == 'CaseyOld')).one()
    assert made.id != casey.id and made.display_name == 'Casey'
    assert normalize_display_name('casey')[1]     # held by the new account now


def test_the_season_still_reads_by_name(app, client, casey):
    park(['CaseyOld'], season=2026)
    db.session.commit()
    assert 'Casey' in client.get('/records').get_data(as_text=True)
    body = client.get('/golf/handicap/stats?season=2026').get_data(as_text=True)
    assert 'Casey' in body and 'history:' not in body


def test_admin_lists_leave_parked_records_out(app, casey):
    admin = _account('boss')
    admin.is_admin = True
    db.session.commit()
    admin_id = admin.id
    park(['CaseyOld'], season=2026)
    db.session.commit()
    for page in ('/admin/users', '/admin/enrollments', '/admin/'):
        with _viewer(app, admin_id) as browser:
            resp = browser.get(page)
            assert resp.status_code == 200, page
            assert 'history:' not in resp.get_data(as_text=True), page


@pytest.mark.parametrize('case, message', [
    ('admin', 'platform admin'), ('this_season', 'golf seasons'), ('elsewhere', 'push_subscription'),
    ('stranger', 'no member named')])
def test_park_refuses_an_account_that_is_somebodys(app, golf_leagues, casey, case, message):
    from models.push import PushSubscription
    name = 'CaseyOld'
    if case == 'admin':
        casey.is_admin = True
    elif case == 'this_season':
        db.session.add(GolfEnrollment(
            user_id=casey.id, league_id=golf_leagues['handicap'].id, season_year=2027))
    elif case == 'elsewhere':
        db.session.add(PushSubscription(
            user_id=casey.id, endpoint='https://push.test/1', p256dh='p', auth='a'))
    else:
        name = 'nobody'
    db.session.commit()
    with pytest.raises(HistoryError, match=message):
        park([name], season=2026)


def test_park_is_all_or_nothing_and_a_dry_run_is_nothing(app, casey):
    result = _run(app, 'park', 'CaseyOld', 'nobody')
    assert result.exit_code == 1 and "no member named 'nobody'" in result.output
    result = _run(app, 'park', 'CaseyOld', '--dry-run')
    assert result.exit_code == 0 and 'DRY RUN' in result.output
    db.session.expire_all()
    assert casey.username == 'CaseyOld' and not casey.is_history_only
    result = _run(app, 'park', 'CaseyOld')
    assert result.exit_code == 0 and '1 accounts' in result.output
    db.session.expire_all()
    assert casey.is_history_only


# == list ===================================================================

def test_list_names_a_likely_match_and_changes_nothing(app, casey):
    assert 'No history is waiting' in _run(app, 'list').output
    assert _run(app, 'park', 'CaseyOld').exit_code == 0
    assert 'Casey (was CaseyOld), 2026. Possible match: nobody yet' in _run(app, 'list').output
    _account('cj2027', 'CJ', email='CASEYOLD@example.com')
    assert 'Possible match: cj2027' in _run(app, 'list').output
    assert len(parked_records()) == 1


# == link ===================================================================

def test_a_link_moves_the_season_and_the_trophy(app, golf_leagues, casey):
    park(['CaseyOld'], season=2026)
    member = _account('cj2027', 'CJ')
    db.session.add(GolfEnrollment(
        user_id=member.id, league_id=golf_leagues['handicap'].id, season_year=2027))
    db.session.commit()
    old_id, member_id = casey.id, member.id

    dry = _run(app, 'link', 'Casey=cj2027', '--dry-run')
    assert dry.exit_code == 0 and 'Casey -> cj2027: 2026, 1 picks' in dry.output
    db.session.expire_all()
    assert _rows(old_id) == [1, 1, 1, 1]

    result = _run(app, 'link', 'CaseyOld=cj2027')
    assert result.exit_code == 0, result.output
    db.session.expire_all()
    assert db.session.get(User, old_id) is None
    assert _rows(old_id) == [0, 0, 0, 0] and _rows(member_id) == [2, 1, 1, 1]
    # The pick was made in April 2026, and still says so.
    assert db.session.scalars(select(GolfPick)).one().updated_at == STAMP
    with app.test_request_context():
        assert db.session.get(User, member_id).get_avatar() == '\U0001f3c6'


def test_a_link_never_gives_one_member_two_lines(app, golf_leagues, casey):
    park(['CaseyOld'], season=2026)
    member = _account('played')
    db.session.add(GolfEnrollment(
        user_id=member.id, league_id=golf_leagues['handicap'].id, season_year=2026))
    db.session.commit()
    with pytest.raises(HistoryError, match='already has a season'):
        link([('Casey', 'played')])
    for pair in ('Casey=nobody', 'Nobody=played', 'Casey'):
        result = _run(app, 'link', pair)
        assert result.exit_code == 1 and 'Nothing was changed' in result.output, pair


def test_a_bad_second_pair_undoes_the_first(app, casey):
    park(['CaseyOld'], season=2026)
    member_id = _account('cj2027').id
    old_id = casey.id
    result = _run(app, 'link', 'Casey=cj2027', 'Stranger=cj2027')
    assert result.exit_code == 1 and 'Nothing was changed' in result.output
    db.session.expire_all()
    assert db.session.get(User, old_id).is_history_only
    assert _rows(old_id) == [1, 1, 1, 1] and _rows(member_id) == [0, 0, 0, 0]


def test_an_admin_cannot_seat_a_parked_record(app, casey):
    """A form opened before the park still carries the record's id."""
    admin = _account('boss')
    admin.is_admin = True
    park(['CaseyOld'], season=2026)
    db.session.commit()
    casey_id = casey.id
    with _viewer(app, admin.id) as browser:
        body = browser.post('/admin/enrollments', data={'user_id': casey_id, 'game_slug': 'docket'},
                            follow_redirects=True).get_data(as_text=True)
    assert 'User not found.' in body
    assert db.session.scalar(select(func.count()).select_from(DocketEnrollment)) == 0


# == the import =============================================================

def test_the_import_is_closed_once_the_season_is_on_the_record(app, casey, tmp_path):
    """A second run would match by email, miss the parked records, and make
    the thirteen accounts again."""
    report = run_import(str(build_legacy_db(tmp_path / 'legacy.db')), season=2026)
    assert report.outcome == 'blocked'
    assert 'golf 2026 (handicap) is already on the record' in report.render()
