"""CFP Confidence Pool: the record letter, and the final standings."""
from datetime import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services import autopilot
from games.cfp.services.record import (
    owed_rounds,
    record_text,
    round_lines,
    send_round_record,
)
from games.cfp.services.rounds import POOL_POINTS, ROUNDS
from games.docket.services.purse import podium_dollars
from models.user import User
from tests._cfp_fixtures import (
    make_first_round,
    make_game,
    make_member,
    make_pick,
    set_now,
)
from tests._club_desk_fixtures import capture

SEND = 'games.cfp.services.record.send_platform_email'
SUNDAY_MORNING = datetime(2026, 12, 20, 13, 30)
# (away, home): Indiana covers -6.5 and the over; Tennessee covers -7.5 and the
# under hits; Texas lands exactly on -13 and the under hits; Miami is ruled out.
FINALS = {'ev-byu': (31, 20), 'ev-tenn': (10, 24), 'ev-texas': (17, 30)}


@pytest.fixture
def first_round(app, monkeypatch):
    set_now(monkeypatch, SUNDAY_MORNING.isoformat())
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    with app.app_context():
        games = {g.api_event_id: g for g in make_first_round()}
        for event_id, (away, home) in FINALS.items():
            games[event_id].away_score, games[event_id].home_score = away, home
            games[event_id].is_final = True
        games['ev-miami'].no_contest, games['ev-miami'].nc_reason = True, 'Forfeit'
        db.session.commit()

        alice, bob = make_member('alice'), make_member('bob', has_paid=True)
        make_member('carl', has_paid=True)            # never saved a sheet
        for user, picks in (
            (alice, [('ev-byu', 'spread', 'away', 8), ('ev-byu', 'total', 'over', 7),
                     ('ev-tenn', 'spread', 'home', 6), ('ev-tenn', 'total', 'over', 5),
                     ('ev-texas', 'spread', 'home', 4), ('ev-texas', 'total', None, 3),
                     ('ev-miami', 'spread', 'home', 2), ('ev-miami', 'total', 'over', 1)]),
            (bob, [('ev-byu', 'spread', 'home', 8), ('ev-byu', 'total', 'over', 7),
                   ('ev-tenn', 'spread', 'home', 6), ('ev-tenn', 'total', 'under', 5),
                   ('ev-texas', 'spread', 'home', 4), ('ev-texas', 'total', 'under', 3),
                   ('ev-miami', 'spread', 'home', 2), ('ev-miami', 'total', 'over', 1)]),
        ):
            for event_id, market, side, rank in picks:
                make_pick(user, games[event_id], market, side, rank)
        yield games


def send(rnd=1, *, accept=None, now=SUNDAY_MORNING):
    sent, mail = capture(SEND, accept=accept)
    with mail:
        count = send_round_record(ROUNDS[rnd], now)
    db.session.expire_all()
    return count, {m['to'].split('@')[0]: m for m in sent}


def test_the_round_counts_like_the_standings(first_round):
    lines = {line.enrollment.user.username: line
             for line in round_lines(ROUNDS[1], SUNDAY_MORNING)}
    alice, bob, carl = lines['alice'], lines['bob'], lines['carl']
    # 8 + 7 + 6 + 0 + 2 (push) + 0 (missed) + 1 + 0.5 (No Contest pays half)
    assert (alice.round_points, alice.record, alice.missed) == (24.5, '3-1-3', 1)
    assert (bob.round_points, bob.record, bob.missed) == (24.5, '4-1-3', 0)
    assert (carl.round_points, carl.missed) == (0, 8)
    # Level on points: more correct picks ranks first; rank is competition rank.
    assert [bob.round_rank, alice.round_rank, carl.round_rank] == [1, 2, 3]


def test_the_record_folds_pushes_and_no_contests_together():
    """One formatter for the letters and the lounge panel; a missed pick is
    neither a win nor a loss."""
    assert record_text({'win': 2, 'loss': 1}) == '2-1'
    assert record_text({'win': 2, 'loss': 1, 'push': 1, 'no_contest': 1, 'missed': 3}) == '2-1-2'
    assert record_text({}) == '0-0'


def test_each_member_gets_their_own_round(first_round):
    count, letters = send()
    assert count == 3 and set(letters) == {'alice', 'bob', 'carl'}
    alice = letters['alice']
    assert alice['subject'] == 'Your record: CFP, First Round'
    plain = alice['plain']
    assert 'CFP Confidence, First Round: 3-1-3, 24.5 points' in plain
    assert 'Hi Alice,' in plain
    assert 'Every First Round game is final.' in plain
    assert '1 pick was left open and scored 0.' in plain
    assert 'First Round: 3-1-3 · 24.5 points · 2nd of 3' in plain
    # After one round the pool is the round: it is said once.
    assert 'Pool' not in plain
    assert f'Still in play: {POOL_POINTS - ROUNDS[1].total_points} points' in plain
    assert ('- 8 points: Indiana Hoosiers -6.5 (Indiana Hoosiers at BYU Cougars) · '
            'Final 31-20 · Won, 8 points') in plain
    assert ('- 4 points: Texas Longhorns -13 (Boise State Broncos at Texas Longhorns) · '
            'Final 17-30 · Push, 2 points') in plain
    assert ('- 3 points: No pick on the total (Boise State Broncos at Texas Longhorns) · '
            'Final 17-30 · Missed, 0 points') in plain
    assert ('- 1 point: Over 50.5 (Texas Tech Red Raiders at Miami Hurricanes) · '
            'No Contest, 0.5 points') in plain
    assert 'Best sheet: Bob, 24.5 points' in plain
    assert 'Best call: You: Indiana Hoosiers -6.5, 8 points' in plain
    assert ('In the Quarterfinals, the pick you trust most is worth 16 points '
            'and the one you trust least 2.') in plain
    assert 'https://cccfantasy.com/cfp/standings' in plain

    assert 'Best sheet: You, 24.5 points' in letters['bob']['plain']
    assert 'Best call: Alice: Indiana Hoosiers -6.5, 8 points' in letters['bob']['plain']
    assert '8 picks were left open and scored 0.' in letters['carl']['plain']


def test_the_letter_is_sent_once_and_latched(first_round):
    assert owed_rounds(SUNDAY_MORNING) == [ROUNDS[1]]
    send()
    assert all(game.record_sent_at == SUNDAY_MORNING for game in first_round.values())
    assert owed_rounds(SUNDAY_MORNING) == []


def test_a_mail_outage_leaves_the_round_owed(first_round):
    count, _letters = send(accept=lambda to: False)
    assert count == 0 and owed_rounds(SUNDAY_MORNING) == [ROUNDS[1]]
    count, _letters = send(accept=lambda to: to.startswith('bob'))
    assert count == 1 and owed_rounds(SUNDAY_MORNING) == []


def test_nothing_goes_out_while_a_game_is_unsettled(first_round):
    first_round['ev-miami'].no_contest = False
    db.session.commit()
    assert owed_rounds(SUNDAY_MORNING) == []


def test_an_earlier_game_awaiting_a_ruling_holds_every_later_round(first_round):
    """The final standings count every round: they wait for the last ruling."""
    first_round['ev-miami'].no_contest = False
    title = make_game('ev-title', round_number=4, kickoff=datetime(2027, 1, 26, 0, 30),
                      final=(20, 27))
    after = datetime(2027, 1, 27, 13, 30)
    assert owed_rounds(after) == []
    first_round['ev-miami'].no_contest = True
    db.session.commit()
    assert owed_rounds(after) == [ROUNDS[1], ROUNDS[4]]
    assert title.record_sent_at is None


def test_the_morning_run_sends_the_record(first_round, monkeypatch):
    def morning(app):
        sent, mail = capture(SEND)
        with mail, patch.object(autopilot, 'fetch_scores', return_value=[]):
            result = app.test_cli_runner().invoke(args=['cfp', 'sync'])
        return result, sent

    from flask import current_app
    app = current_app._get_current_object()
    for game in first_round.values():
        game.announced_at = datetime(2026, 12, 17, 18, 0)
    db.session.commit()
    result, sent = morning(app)
    assert result.exit_code == 0, result.output
    assert len(sent) == 3 and 'First Round record: 3 letters' in result.output
    assert morning(app)[1] == []


def test_a_later_round_counts_the_pool_through_that_round(first_round):
    alice, carl = (db.session.scalars(select(User).filter_by(username=name)).one()
                   for name in ('alice', 'carl'))
    for game in first_round.values():
        game.record_sent_at = SUNDAY_MORNING
    quarter = make_game('ev-q1', round_number=2, home='Utah Utes',
                        away='Miami Hurricanes', kickoff=datetime(2026, 12, 31, 0, 30),
                        home_spread=-3.0, total=50.0, final=(20, 27))
    make_pick(carl, quarter, 'spread', 'home', 2)            # Utah by 7: 2 x 2
    make_pick(carl, quarter, 'total', 'under', 1)            # 47: 1 x 2
    make_pick(alice, quarter, 'spread', 'away', 2)
    make_pick(alice, quarter, 'total', 'over', 1)
    jan_1 = datetime(2027, 1, 1, 13, 30)
    assert owed_rounds(jan_1) == [ROUNDS[2]]
    _count, letters = send(2, now=jan_1)
    plain = letters['carl']['plain']
    assert 'CFP Confidence, Quarterfinals: 2-0, 6 points' in plain
    assert 'Quarterfinals: 2-0 · 6 points · 1st of 3' in plain
    assert 'Pool: 3rd · 6 points' in plain
    assert 'Pool leader: Bob, 24.5 points' in plain
    assert ('In the Semifinals, the pick you trust most is worth 16 points '
            'and the one you trust least 4.') in plain


# --- The title game ------------------------------------------------------------

@pytest.fixture
def title_game(app, monkeypatch):
    set_now(monkeypatch, '2027-01-27T13:30:00')
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    with app.app_context():
        game = make_game('ev-title', round_number=4, home='Georgia Bulldogs',
                         away='Utah Utes', kickoff=datetime(2027, 1, 26, 0, 30),
                         home_spread=-3.0, total=50.0, final=(20, 27))
        yield game


def test_the_title_game_sends_the_final_standings(title_game):
    alice, bob = make_member('alice'), make_member('bob')
    make_member('carl')
    make_pick(alice, title_game, 'spread', 'home', 2)       # won: 2 x 8
    make_pick(alice, title_game, 'total', 'over', 1)        # 47 is under: lost
    make_pick(bob, title_game, 'spread', 'away', 2)
    make_pick(bob, title_game, 'total', 'under', 1)         # won: 1 x 8
    _count, letters = send(4, now=datetime(2027, 1, 27, 13, 30))
    plain = letters['alice']['plain']
    assert letters['alice']['subject'] == 'Final standings: CFP Confidence'
    assert 'CFP Confidence, final: 1st of 3' in plain
    assert 'The National Championship is final, and so is the pool.' in plain
    assert f'Points: 16 of {POOL_POINTS}' in plain
    dollars = podium_dollars(30, (65, 25, 10))
    assert f'1st: You, 16 points · ${dollars[0]}' in plain
    assert f'2nd: Bob, 8 points · ${dollars[1]}' in plain
    assert f'3rd: Carl, 0 points · ${dollars[2]}' in plain
    assert 'The champion goes on The Record when the pool closes.' in plain
    assert 'Still in play' not in plain


def test_a_tie_on_the_podium_names_no_dollars(title_game):
    alice = make_member('alice')
    make_member('bob')
    make_member('carl')
    make_pick(alice, title_game, 'spread', 'home', 2)
    make_pick(alice, title_game, 'total', 'under', 1)
    _count, letters = send(4, now=datetime(2027, 1, 27, 13, 30))
    plain = letters['bob']['plain']
    assert 'CFP Confidence, final: 2nd of 3' in plain
    assert '2nd: You and Carl, 0 points; tied, the Commish settles the split' in plain
    assert '1st: Alice, 24 points · $' in plain
    assert '3rd:' not in plain


def test_the_title_game_record_waits_for_its_final(title_game):
    title_game.is_final = False
    db.session.commit()
    assert owed_rounds(datetime(2027, 1, 27, 13, 30)) == []
    assert db.session.get(CfpGame, title_game.id).record_sent_at is None
