"""CFP Confidence Pool: what a pick pays, and the order of the standings."""
from datetime import datetime, timedelta

import pytest

from extensions import db
from games.cfp.services.payment import pot
from games.cfp.services.rounds import POOL_POINTS, ROUNDS
from games.cfp.services.standings import result_for, revealed_board, standings
from tests._cfp_fixtures import (
    FRIDAY_NIGHT,
    SUNDAY,
    THURSDAY,
    make_first_round,
    make_game,
    make_member,
    make_pick,
    set_now,
)

AFTER = datetime(2027, 2, 1)


def test_the_published_rounds():
    assert [(r.picks, r.multiplier, r.top_points, r.total_points)
            for r in ROUNDS.values()] == [
        (8, 1, 8, 36), (8, 2, 16, 72), (4, 4, 16, 40), (2, 8, 16, 24)]
    assert POOL_POINTS == 172


def test_a_perfect_pool_scores_every_point(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, AFTER.isoformat())
        user = make_member('perfect')
        for rnd in ROUNDS.values():
            rank = rnd.picks
            for i in range(rnd.games):
                # Home favored by 3 wins by 10, 55 total points over 50.
                game = make_game(f'ev-{rnd.number}-{i}', round_number=rnd.number,
                                 final=(20, 35))
                make_pick(user, game, 'spread', 'home', rank)
                make_pick(user, game, 'total', 'over', rank - 1)
                rank -= 2
        row, = standings()
        assert (row.points, row.correct) == (172, 22)
        assert row.by_round == {1: 36, 2: 72, 3: 40, 4: 24}
        assert row.to_play == 0


@pytest.mark.parametrize(('market', 'side', 'final', 'expected'), [
    ('spread', 'home', (20, 24), 'win'),
    ('spread', 'away', (20, 24), 'loss'),
    ('spread', 'home', (20, 23), 'push'),
    ('spread', 'away', (20, 23), 'push'),
    ('spread', 'away', (20, 22), 'win'),
    ('total', 'over', (30, 21), 'win'),
    ('total', 'under', (30, 21), 'loss'),
    ('total', 'under', (25, 25), 'push'),
    ('total', None, (25, 25), 'missed'),
])
def test_results(app, market, side, final, expected):
    with app.app_context():
        game = make_game(home_spread=-3.0, total=50.0, final=final)
        assert result_for(game, market, side, AFTER) == expected


def test_push_and_no_contest_pay_half_and_a_miss_pays_nothing(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, AFTER.isoformat())
        user = make_member('halves')
        push = make_game('ev-1', round_number=2, final=(20, 23))
        dead = make_game('ev-2', round_number=2, no_contest=True, nc_reason='Fog')
        make_pick(user, push, 'spread', 'home', 8)    # 8 x2 / 2
        make_pick(user, push, 'total', None, 7)       # missed
        make_pick(user, dead, 'spread', 'away', 3)    # 3 x2 / 2
        make_pick(user, dead, 'total', None, 1)       # missed, even here
        row, = standings()
        assert (row.points, row.correct) == (11, 0)


def test_a_no_contest_ruled_early_settles_nothing_until_kickoff(app):
    """Its number can still move, and the standings must not show a sealed pick."""
    with app.app_context():
        game = make_game(no_contest=True, nc_reason='Called off')
        assert result_for(game, 'spread', 'home', game.kickoff - timedelta(hours=1)) is None
        assert result_for(game, 'spread', 'home', game.kickoff) == 'no_contest'


def test_competition_rank_breaks_on_correct_picks_then_shares(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, AFTER.isoformat())
        a = make_game('ev-a', final=(20, 35))
        b = make_game('ev-b', final=(20, 35))
        # 5 points each way: one win on 5, or two wins on 4 and 1.
        for name, picks in {
            'one': [(a, 'spread', 5)],
            'two': [(a, 'spread', 4), (b, 'spread', 1)],
            'twin': [(a, 'spread', 1), (b, 'spread', 4)],
            'none': [],
        }.items():
            user = make_member(name)
            for game, market, rank in picks:
                make_pick(user, game, market, 'home', rank)
        assert [(r.rank, r.enrollment.user.username, r.points) for r in standings()] == [
            (1, 'twin', 5), (1, 'two', 5), (3, 'one', 5), (4, 'none', 0)]


def test_still_to_play(app, monkeypatch):
    with app.app_context():
        games = make_first_round()
        sheeted = make_member('sheeted')
        make_member('blank')
        for i, game in enumerate(games):
            make_pick(sheeted, game, 'spread', 'home', 8 - 2 * i)
            make_pick(sheeted, game, 'total', 'over', 7 - 2 * i)
        left = lambda: {r.enrollment.user.username: r.to_play for r in standings()}  # noqa: E731
        set_now(monkeypatch, THURSDAY)
        assert left() == {'sheeted': 36, 'blank': 36}
        # Friday is in play: the sheet's numbers are live, the blank one's
        # two lowest are gone.
        set_now(monkeypatch, FRIDAY_NIGHT)
        assert left() == {'sheeted': 36, 'blank': 33}
        games[0].home_score, games[0].away_score, games[0].is_final = 10, 20, True
        db.session.commit()
        assert left() == {'sheeted': 21, 'blank': 33}


def test_the_reveal_opens_a_game_at_its_kickoff(app, monkeypatch):
    with app.app_context():
        games = make_first_round()
        user = make_member('sealed')
        for i, game in enumerate(games):
            make_pick(user, game, 'spread', 'home', 8 - i)
        kickoff = games[0].kickoff
        assert revealed_board(1, kickoff - timedelta(seconds=1)) == []
        entry, = revealed_board(1, kickoff)
        assert entry['game'].id == games[0].id
        assert entry['members'][0]['picks']['spread']['rank'] == 8
        assert len(revealed_board(1, datetime.fromisoformat(SUNDAY))) == 4


def test_the_pot_splits_whole_and_exactly(app):
    with app.app_context():
        money = pot(17)
        assert (money['entry_fee'], money['gross']) == (10, 170)
        assert sum(p['dollars'] for p in money['podium']) == 170
        assert [p['percent'] for p in money['podium']] == [65, 25, 10]
        assert pot(0)['gross'] == 0
