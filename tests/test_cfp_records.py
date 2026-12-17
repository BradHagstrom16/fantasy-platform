"""CFP Confidence Pool: the finished board for the club's permanent record."""
from datetime import datetime, timedelta

import pytest

from extensions import db
from games.cfp.services.records import season_finishes
from games.cfp.services.rounds import ROUNDS
from games.registry import get_entry
from models.records import SeasonNotClosed, record_season
from tests._cfp_fixtures import make_game, make_member, make_pick, set_now

TITLE_KICKOFF = datetime(2027, 1, 26, 0, 30)
JAN_26 = '2027-01-26T12:00:00'


def play_the_season():
    """All eleven games, home by 20 on every one; the title game comes last."""
    return [make_game(f'ev-{rnd.number}-{i}', round_number=rnd.number, final=(10, 30),
                      kickoff=TITLE_KICKOFF - timedelta(days=7 * (4 - rnd.number), hours=i))
            for rnd in ROUNDS.values() for i in range(rnd.games)]


def test_the_board_goes_on_record(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, JAN_26)
        title = play_the_season()[-1]
        first, second, tied, blank = (
            make_member(n) for n in ('first', 'second', 'tied', 'blank'))
        make_pick(first, title, 'spread', 'home', 2)      # 16
        make_pick(second, title, 'spread', 'home', 1)     # 8
        make_pick(tied, title, 'spread', 'home', 1)       # 8
        rows = record_season('cfp', 2026, get_entry('cfp').season_finishes(2026))
        assert [(r.place, r.user_id, r.detail) for r in rows] == [
            (1, first.id, '16 points · 1 correct'),
            (2, second.id, '8 points · 1 correct'),
            (2, tied.id, '8 points · 1 correct'),
            (4, blank.id, '0 points · 0 correct')]
        assert first.is_reigning_champion


def test_refused_until_every_game_is_settled(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, JAN_26)
        make_member('solo')
        with pytest.raises(SeasonNotClosed, match='0 of 11 games settled'):
            season_finishes(2026)
        title = play_the_season()[-1]
        title.is_final = False
        db.session.commit()
        with pytest.raises(SeasonNotClosed, match='10 of 11 games settled'):
            season_finishes(2026)
        # Ruled No Contest early: its picks stay open until the kickoff.
        title.no_contest, title.nc_reason = True, 'Called off'
        db.session.commit()
        set_now(monkeypatch, '2027-01-25T12:00:00')
        with pytest.raises(SeasonNotClosed, match='10 of 11'):
            season_finishes(2026)
        set_now(monkeypatch, JAN_26)
        assert len(season_finishes(2026)) == 1


def test_a_year_the_pool_never_ran_is_refused(app):
    with app.app_context(), pytest.raises(SeasonNotClosed, match='no 2025 season'):
        season_finishes(2025)
