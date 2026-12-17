"""CFP Confidence Pool: the first-round import and the finals feed."""
from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from extensions import db
from games import gameday as shared
from games.cfp.models import CfpGame
from games.cfp.services import gameday, importer
from games.cfp.services.importer import ImportRefused, import_first_round
from tests._cfp_fixtures import FIRST_ROUND, FRIDAY_NIGHT, THURSDAY, make_game, set_now


def book(key, home, away, spread=None, total=None):
    """One bookmaker's entry in an /odds event."""
    markets = []
    if spread is not None:
        markets.append({'key': 'spreads', 'outcomes': [
            {'name': away, 'point': -spread}, {'name': home, 'point': spread}]})
    if total is not None:
        markets.append({'key': 'totals', 'outcomes': [
            {'name': 'Over', 'point': total}, {'name': 'Under', 'point': total}]})
    return {'key': key, 'markets': markets}


def odds(*, skip=None, **tenn):
    """The live /odds board: the first round, a bowl that is not ours, and an
    earlier meeting of the same two teams. FanDuel alone has the totals.
    ``tenn`` overrides the Tennessee game's spread or total."""
    slate = [*FIRST_ROUND,
             ('ev-bowl', 'Ohio Bobcats', 'Toledo Rockets',
              datetime(2026, 12, 19, 18, 0), -2.5, 49.5),
             ('ev-old', 'Indiana Hoosiers', 'BYU Cougars',
              datetime(2026, 12, 12, 18, 0), 9.5, 40.5)]
    events = []
    for event_id, away, home, kickoff, spread, total in slate:
        if event_id == skip:
            continue
        line = {'spread': spread, 'total': total}
        if event_id == 'ev-tenn':
            line |= tenn
        events.append({
            'id': event_id, 'home_team': home, 'away_team': away,
            'commence_time': f'{kickoff:%Y-%m-%dT%H:%M:%SZ}',
            'bookmakers': [
                book('fanduel', home, away, spread=99.5, total=line['total']),
                book('draftkings', home, away, spread=line['spread']),
            ] if line['spread'] is not None else [
                book('fanduel', home, away, total=line['total'])]})
    return events


@pytest.fixture
def live_odds(monkeypatch):
    """Answer the importer's one call with ``payload``; returns the calls."""
    set_now(monkeypatch, THURSDAY)
    calls = []

    def answer(payload, status=200):
        def get(url, params=None):
            calls.append((url, params))
            return SimpleNamespace(status_code=status, json=lambda: payload)
        monkeypatch.setattr(importer, 'odds_api_get', get)
        return calls
    return answer


def board():
    return db.session.scalars(select(CfpGame).order_by(CfpGame.kickoff)).all()


def test_import_posts_the_four_games_at_the_live_lines(app, live_odds):
    with app.app_context():
        calls = live_odds(odds())
        assert len(import_first_round(dry_run=True)) == 4
        assert board() == []
        import_first_round()
        assert [(g.api_event_id, g.away_team, g.home_team, g.kickoff,
                 g.home_spread, g.total_points) for g in board()] == list(FIRST_ROUND)
        assert {(g.round_number, g.spread_book, g.total_book) for g in board()} == {
            (1, 'draftkings', 'fanduel')}
        assert len(calls) == 2
        assert calls[0][0].endswith('/americanfootball_ncaaf/odds')


@pytest.mark.parametrize('kw', [
    {'skip': 'ev-tenn'}, {'spread': None}, {'total': None}])
def test_import_is_all_or_nothing(app, live_odds, kw):
    with app.app_context():
        live_odds(odds(**kw))
        with pytest.raises(ImportRefused, match='Iowa Hawkeyes vs Tennessee'):
            import_first_round()
        assert board() == []


def test_import_refuses_once_a_game_is_under_way(app, live_odds, monkeypatch):
    """The feed prices a game in play: that is never a line to post, even when
    the kickoff passes while the feed is answering."""
    with app.app_context():
        live_odds(odds())
        answer = importer.odds_api_get

        def slow(*args, **kwargs):
            set_now(monkeypatch, FRIDAY_NIGHT)
            return answer(*args, **kwargs)
        monkeypatch.setattr(importer, 'odds_api_get', slow)
        with pytest.raises(ImportRefused, match='BYU Cougars vs Indiana.*kicked off'):
            import_first_round()
        assert board() == []


def test_import_never_runs_twice(app, live_odds):
    with app.app_context():
        calls = live_odds(odds())
        import_first_round()
        with pytest.raises(ImportRefused, match='already'):
            import_first_round()
        assert len(board()) == 4
        assert len(calls) == 1   # refused before spending a credit


@pytest.mark.parametrize(('payload', 'status', 'says'), [
    ([], 200, 'need 1'), ({'message': 'bad key'}, 401, 'HTTP 401')])
def test_the_command_exits_one_on_a_refusal(app, live_odds, payload, status, says):
    live_odds(payload, status)
    result = app.test_cli_runner().invoke(args=['cfp', 'import-round', '1'])
    assert result.exit_code == 1
    assert says in result.output


def event(home='BYU Cougars', away='Indiana Hoosiers', home_score=20,
          away_score=31, *, completed=True, event_id='ev-byu'):
    return {'id': event_id, 'home_team': home, 'away_team': away,
            'completed': completed,
            'scores': [{'name': home, 'score': str(home_score)},
                       {'name': away, 'score': str(away_score)}]}


def seed_friday():
    return make_game('ev-byu', home='BYU Cougars', away='Indiana Hoosiers',
                     home_spread=6.5, total=48.5)


def feed(*events):
    return gameday.apply({gameday.SPORT: list(events)})


def test_the_pool_rides_the_shared_pass():
    assert [c.slug for c in shared._consumers()] == ['cfb', 'docket', 'cfp']


@pytest.mark.parametrize(('now', 'wanted'), [
    ('2026-12-19T03:59:00', False),   # 2h59 after kickoff
    ('2026-12-19T04:00:00', True),
    ('2026-12-19T13:00:00', True),
    ('2026-12-19T13:01:00', False),
])
def test_wants_only_a_game_that_could_have_ended(app, monkeypatch, now, wanted):
    with app.app_context():
        set_now(monkeypatch, now)
        game = seed_friday()
        assert gameday.wants(gameday.SPORT) is wanted
        assert gameday.wants('americanfootball_nfl') is False
        game.no_contest = True
        db.session.commit()
        assert gameday.wants(gameday.SPORT) is False


def test_a_final_lands_on_the_stored_teams(app):
    with app.app_context():
        game = seed_friday()
        # The feed's home/away labels are flipped from ours.
        assert feed(event(home='Indiana Hoosiers', away='BYU Cougars',
                          home_score=31, away_score=20))['finalized']
        db.session.refresh(game)
        assert (game.away_score, game.home_score, game.is_final) == (31, 20, True)


def test_a_game_in_progress_writes_nothing(app):
    with app.app_context():
        game = seed_friday()
        feed(event(completed=False))
        db.session.refresh(game)
        assert (game.home_score, game.is_final) == (None, False)


def test_a_final_is_never_overwritten(app, caplog):
    """A forfeit posted later as 1-0 must not regrade the round."""
    with app.app_context():
        game = seed_friday()
        feed(event())
        with caplog.at_level('WARNING'):
            assert feed(event(home_score=1, away_score=0))['finalized'] == []
        db.session.refresh(game)
        assert (game.away_score, game.home_score) == (31, 20)
        assert 'stands' in caplog.text


@pytest.mark.postgres
def test_a_final_landing_mid_pass_is_not_overwritten(app):
    """`flask cfp scores` by hand while the timer runs: the second writer
    waits on the row, then reads the final the first one committed."""
    from threading import Thread
    from time import monotonic, sleep

    with app.app_context():
        game_id = seed_friday().id
        db.session.remove()   # hold nothing the thread waits on

        first = db.engine.connect()
        held = first.begin()
        first.execute(
            db.update(CfpGame.__table__).where(CfpGame.__table__.c.id == game_id)
            .values(away_score=31, home_score=20, is_final=True))

        outcome = {}

        def second():
            with app.app_context():
                outcome['finalized'] = feed(event(away_score=99))['finalized']
                db.session.remove()

        writer = Thread(target=second)
        writer.start()
        blocked = db.text(
            "SELECT count(*) FROM pg_stat_activity WHERE datname = "
            "current_database() AND wait_event_type = 'Lock'")
        with db.engine.connect().execution_options(
                isolation_level='AUTOCOMMIT') as watch:
            deadline = monotonic() + 10
            while not watch.scalar(blocked) and monotonic() < deadline:
                sleep(0.02)
            waited = watch.scalar(blocked)
        held.commit()
        first.close()
        writer.join(timeout=10)

        assert waited and not writer.is_alive()
        game = db.session.get(CfpGame, game_id)
        assert (game.away_score, game.home_score) == (31, 20)
        assert outcome['finalized'] == []


def test_a_different_matchup_is_refused_and_the_rest_still_lands(app):
    with app.app_context():
        wrong = seed_friday()
        right = make_game('ev-tenn', home='Tennessee Volunteers', away='Iowa Hawkeyes')
        with pytest.raises(RuntimeError, match='ev-byu now names'):
            feed(event(home='Ohio Bobcats', away='Toledo Rockets'),
                 event(home='Tennessee Volunteers', away='Iowa Hawkeyes',
                       event_id='ev-tenn'))
        db.session.refresh(wrong)
        db.session.refresh(right)
        assert (wrong.is_final, right.is_final) == (False, True)
