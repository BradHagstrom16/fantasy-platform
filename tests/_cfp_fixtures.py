"""Seed helpers for the CFP Confidence Pool tests."""
from datetime import datetime

from extensions import db
from games.cfp.models import CfpEnrollment, CfpGame, CfpPick
from games.cfp.services.rounds import ROUNDS, SEASON_YEAR
from models.user import User

# Before any kickoff; after the Friday game's; after every first-round one.
THURSDAY = '2026-12-18T02:00:00'
FRIDAY_NIGHT = '2026-12-19T02:00:00'
SUNDAY = '2026-12-20T15:00:00'

# The real first round: (event id, away, home, kickoff, home spread, total).
FIRST_ROUND = (
    ('ev-byu', 'Indiana Hoosiers', 'BYU Cougars', datetime(2026, 12, 19, 1, 0), 6.5, 48.5),
    ('ev-tenn', 'Iowa Hawkeyes', 'Tennessee Volunteers', datetime(2026, 12, 19, 17, 0), -7.5, 41.5),
    ('ev-texas', 'Boise State Broncos', 'Texas Longhorns', datetime(2026, 12, 19, 20, 30), -13.0, 52.0),
    ('ev-miami', 'Texas Tech Red Raiders', 'Miami Hurricanes', datetime(2026, 12, 20, 0, 30), 1.5, 50.5),
)


def set_now(monkeypatch, iso):
    """Pin the pool's clock (naive ISO = UTC)."""
    monkeypatch.setenv('ENVIRONMENT', 'testing')
    monkeypatch.setenv('CFP_FAKE_NOW', iso)


def make_member(username, *, enrolled=True, **kw):
    user = User(username=username, email=f'{username}@example.com',
                display_name=username.title(), is_admin=kw.pop('platform_admin', False))
    user.set_password('password123')
    db.session.add(user)
    db.session.flush()
    if enrolled:
        db.session.add(CfpEnrollment(
            user_id=user.id, season_year=SEASON_YEAR, **kw))
    db.session.commit()
    return user


def make_game(event_id='ev', *, round_number=1, home='Home U', away='Away U',
              kickoff=datetime(2026, 12, 19, 1, 0), home_spread=-3.0, total=50.0,
              final=None, **kw):
    """``final`` is (away, home), the way a score is read out."""
    game = CfpGame(
        season_year=SEASON_YEAR, round_number=round_number, api_event_id=event_id,
        home_team=home, away_team=away, kickoff=kickoff, home_spread=home_spread,
        spread_book='DraftKings', total_points=total, total_book='DraftKings', **kw)
    if final:
        game.away_score, game.home_score = final
        game.is_final = True
    db.session.add(game)
    db.session.commit()
    return game


def make_first_round():
    return [make_game(event, home=home, away=away, kickoff=kickoff,
                      home_spread=spread, total=total)
            for event, away, home, kickoff, spread, total in FIRST_ROUND]


def make_pick(user, game, market, side, rank):
    pick = CfpPick(
        user_id=user.id, season_year=SEASON_YEAR, round_number=game.round_number,
        game_id=game.id, market=market, side=side, rank=rank)
    db.session.add(pick)
    db.session.commit()
    return pick


def entries_for(games, *, side=('home', 'over'), ranks=None):
    """A full form for ``games``: {(game id, market): (side, number)}."""
    keys = [(g.id, m) for g in games for m in ('spread', 'total')]
    ranks = ranks or range(len(keys), 0, -1)
    return {key: (side[0] if key[1] == 'spread' else side[1], str(rank))
            for key, rank in zip(keys, ranks, strict=True)}


def login(client, user):
    with client.session_transaction() as sess:
        sess['_user_id'] = user.auth_id
        sess['_fresh'] = True


ROUND_SIZES = {n: r.games for n, r in ROUNDS.items()}
