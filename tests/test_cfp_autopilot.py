"""CFP Confidence Pool: the morning run (`flask cfp sync`)."""
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpGame
from games.cfp.services import autopilot, importer
from games.cfp.services.importer import import_round
from games.cfp.services.rounds import ROUNDS
from models.sync_run import SyncRun
from tests._cfp_fixtures import make_first_round, make_game, make_member, set_now
from tests._club_desk_fixtures import capture
from tests.test_cfp_feed import (
    GEORGIA,
    IRISH,
    QUARTERFINALS,
    UTAH,
    WAKE,
    docket_board,
    event,
    feed_game,
    live_odds,  # noqa: F401 (fixture)
)

SEND = 'games.cfp.services.notifications.send_platform_email'
PUSH = 'games.cfp.services.notifications.send_push'

# 7:30 AM CT, the unit's slot.
DEC_19 = '2026-12-19T13:30:00'
DEC_28 = '2026-12-28T13:30:00'
DEC_29 = '2026-12-29T13:30:00'
JAN_2 = '2027-01-02T13:30:00'
JAN_5 = '2027-01-05T13:30:00'


def settle(games):
    """Every game final, the round announced and its record sent, as the pool
    leaves it."""
    for game in games:
        game.home_score, game.away_score, game.is_final = 24, 17, True
        game.announced_at = datetime(2026, 12, 17, 18, 0)
        game.record_sent_at = datetime(2026, 12, 20, 13, 30)
    db.session.commit()


def quarterfinals(**kw):
    return [make_game(f'ev-q{i}', round_number=2, away=away, home=home,
                      kickoff=kickoff, **kw)
            for i, (away, home, kickoff) in enumerate(QUARTERFINALS)]


def morning(app, *, accept=None, scores=()):
    """One firing: (result, letters, pushes, scores fetches)."""
    sent, mail = capture(SEND, accept=accept)
    with mail, patch(PUSH) as push, \
            patch.object(autopilot, 'fetch_scores', return_value=list(scores)) as fetch:
        result = app.test_cli_runner().invoke(args=['cfp', 'sync'])
    db.session.expire_all()
    return result, sent, push.call_args_list, fetch.call_args_list


def posted(number):
    return db.session.scalars(
        select(CfpGame).filter_by(round_number=number).order_by(CfpGame.kickoff)).all()


def last_run():
    return db.session.scalar(select(SyncRun).order_by(SyncRun.id.desc()).limit(1))


@pytest.fixture
def pool(app, live_odds, monkeypatch):  # noqa: F811
    """The first round played out, two members, and an answerable odds feed."""
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    app.config['PAYMENT_VENMO_HANDLE'] = 'ccc'
    app.config['PAYMENT_ZELLE_PHONE'] = '(312) 555-0100'
    live_odds([])   # the preview reads the feed on any morning before the 29th
    with app.app_context():
        settle(make_first_round())
        make_member('owes')
        make_member('paid', has_paid=True)
        make_member('stranger', enrolled=False)
        yield live_odds


# --- Posting and announcing --------------------------------------------------

def test_the_quarterfinals_post_and_go_out_on_the_29th(app, pool, monkeypatch):
    calls = pool([])
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS, home_spread=-6.5, total=55.5)
    result, sent, pushes, fetches = morning(app)

    assert result.exit_code == 0, result.output
    assert len(posted(2)) == 4 and calls == [] and fetches == []
    assert sorted(m['to'] for m in sent) == ['owes@example.com', 'paid@example.com']
    owes = next(m for m in sent if m['to'] == 'owes@example.com')
    paid = next(m for m in sent if m['to'] == 'paid@example.com')
    assert owes['subject'] == 'Picks are open: CFP, Quarterfinals'
    plain = owes['plain']
    assert 'Deadline: Wednesday, Dec 30 · 6:30 PM CT' in plain
    assert ('Put 16 points on the pick you trust most and '
            '2 on the one you trust least.') in plain
    assert 'same ones on the Docket this week' in plain
    assert ('- Miami Hurricanes at Utah Utes, Wed, Dec 30, 6:30 PM CT: '
            'Utah Utes -6.5, over/under 55.5') in plain
    assert 'https://cccfantasy.com/cfp/?round=2' in plain
    assert 'Settle the tab. CFP Confidence: the $10 entry is due' in plain
    assert 'Settle the tab' not in paid['plain']

    assert len(pushes) == 1 and len(pushes[0].args[0]) == 2
    assert pushes[0].kwargs['title'] == 'CFP picks are open: Quarterfinals'
    assert 'Wednesday, Dec 30 · 6:30 PM CT' in pushes[0].kwargs['body']
    assert len(pushes[0].kwargs['topic']) <= 32
    assert (last_run().job, last_run().outcome) == ('cfp-sync', 'ok')

    # The next morning says nothing.
    set_now(monkeypatch, '2026-12-30T13:30:00')
    result, sent, pushes, _ = morning(app)
    assert (result.exit_code, sent, pushes) == (0, [], [])
    assert last_run().outcome == 'idle'


def test_the_semifinals_post_the_morning_after(app, pool, monkeypatch):
    settle(quarterfinals())
    pool([feed_game(WAKE, GEORGIA, datetime(2027, 1, 15, 0, 30)),
          feed_game(IRISH, UTAH, datetime(2027, 1, 16, 0, 30))])
    set_now(monkeypatch, JAN_2)
    result, sent, _pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert len(posted(3)) == 2 and len(sent) == 2
    assert 'same ones on the Docket' not in sent[0]['plain']


def test_nothing_is_tried_while_the_round_is_still_to_play(app, pool, monkeypatch):
    calls = pool([])
    quarterfinals(announced_at=datetime(2026, 12, 29, 13, 30))
    set_now(monkeypatch, '2026-12-31T13:30:00')   # Friday's three are ahead
    with patch.object(autopilot, 'import_round') as tried:
        result, sent, _pushes, _ = morning(app, scores=[event(
            'Utah Utes', 'Miami Hurricanes', event_id='ev-q0')])
    assert result.exit_code == 0, result.output
    tried.assert_not_called()
    assert calls == [] and sent == []


@pytest.mark.parametrize(('now', 'code', 'outcome'), [
    (DEC_28, 0, 'idle'), (DEC_29, 1, 'error')])
def test_a_missing_board_waits_until_the_round_is_due(
        app, pool, monkeypatch, now, code, outcome):
    set_now(monkeypatch, now)
    result, sent, _pushes, _ = morning(app)
    assert result.exit_code == code, result.output
    assert 'found 0 games on the Docket' in result.output
    assert posted(2) == [] and sent == []
    assert last_run().outcome == outcome


def test_a_line_missing_past_the_due_date_alerts(app, pool, monkeypatch):
    settle(quarterfinals())
    pool([])
    set_now(monkeypatch, '2027-01-04T13:30:00')
    assert morning(app)[0].exit_code == 0
    set_now(monkeypatch, JAN_5)
    assert morning(app)[0].exit_code == 1


def test_every_later_round_has_a_due_date_before_its_games():
    assert set(importer.DUE) == set(ROUNDS) - {1}
    for number, due in importer.DUE.items():
        assert due < importer.WINDOWS[number][0].date()


def test_a_round_imported_by_hand_is_still_announced_once(app, pool, monkeypatch):
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS)
    import_round(2)
    assert len(morning(app)[1]) == 2
    assert morning(app)[1] == []


def test_a_mail_outage_fails_the_run_and_retries(app, pool, monkeypatch):
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS)
    result, sent, pushes, _ = morning(app, accept=lambda to: False)
    assert result.exit_code == 1 and len(sent) == 2 and pushes == []
    assert len(posted(2)) == 4                     # the board stays up
    assert posted(2)[0].announced_at is None
    # One accepted letter is enough to latch.
    result, sent, pushes, _ = morning(app, accept=lambda to: to.startswith('paid'))
    assert result.exit_code == 0 and len(pushes) == 1
    assert all(g.announced_at for g in posted(2))


def test_a_run_cut_off_mid_send_never_mails_anyone_twice(app, pool, monkeypatch):
    """The latch lands with the first accepted letter, not after the last."""
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS)

    def accept(to):
        if to.startswith('paid'):
            raise RuntimeError('cut off')
        return True
    result, sent, _pushes, _ = morning(app, accept=accept)
    assert result.exit_code == 1 and len(sent) == 2
    assert morning(app)[1] == []


def test_a_kickoff_moved_past_the_next_due_date_still_alerts(app, pool, monkeypatch):
    game = posted(1)[3]
    game.kickoff, game.is_final = datetime(2026, 12, 31, 0, 30), False
    db.session.commit()
    set_now(monkeypatch, DEC_28)
    assert morning(app)[0].exit_code == 0
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS)
    result, _sent, _pushes, _ = morning(app)
    assert result.exit_code == 1 and posted(2) == []
    assert 'Quarterfinals not posted. First Round: still to play' in result.output


def test_a_late_announcement_names_the_next_lock(app, pool, monkeypatch):
    """Wednesday's game has started: the letter is about Friday's three."""
    quarterfinals()
    set_now(monkeypatch, '2026-12-31T13:30:00')
    _result, sent, _pushes, _ = morning(app)
    assert 'Deadline: Friday, Jan 1 · 11:00 AM CT' in sent[0]['plain']
    assert 'Miami' not in sent[0]['plain']


def test_a_round_that_has_all_started_is_never_announced(app, pool, monkeypatch):
    for game in posted(1):
        game.announced_at = None
    db.session.commit()
    set_now(monkeypatch, DEC_28)
    assert morning(app)[1] == []


# --- Finals ------------------------------------------------------------------

def test_a_final_the_game_day_pass_missed_lands_in_the_morning(app, monkeypatch):
    with app.app_context():
        friday = make_first_round()[0]
        set_now(monkeypatch, DEC_19)
        with patch.object(autopilot, 'announce_round', return_value=None):
            result, _sent, _pushes, fetches = morning(app, scores=[event()])
        assert result.exit_code == 0, result.output
        assert len(fetches) == 1
        assert (friday.away_score, friday.home_score) == (31, 20)
        assert 'Final: Indiana Hoosiers 31, BYU Cougars 20' in result.output


@pytest.mark.parametrize('ruled', [False, True])
def test_a_game_with_no_final_alerts_until_it_is_ruled(app, pool, monkeypatch, ruled):
    game = posted(1)[3]                            # Saturday night's
    game.is_final, game.no_contest = False, ruled
    db.session.commit()
    set_now(monkeypatch, '2026-12-20T13:30:00')
    result, _sent, _pushes, fetches = morning(app)
    assert result.exit_code == (0 if ruled else 1), result.output
    assert len(fetches) == (0 if ruled else 1)
    if not ruled:
        assert 'Texas Tech Red Raiders at Miami Hurricanes' in last_run().summary
        # Past the feed's three days it still alerts, and spends nothing.
        set_now(monkeypatch, '2026-12-24T13:30:00')
        result, _sent, _pushes, fetches = morning(app)
        assert result.exit_code == 1 and fetches == []


# --- The run itself ----------------------------------------------------------

def test_one_failed_step_never_stops_the_others(app, pool, monkeypatch):
    posted(1)[3].is_final = False
    db.session.commit()
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS)
    with patch.object(autopilot, '_finals', side_effect=RuntimeError('feed down')):
        result, sent, _pushes, _ = morning(app)
    assert result.exit_code == 1 and 'feed down' in result.output
    assert len(posted(2)) == 4 and len(sent) == 2


def test_the_first_round_is_never_posted_by_the_run(app, live_odds, monkeypatch):  # noqa: F811
    calls = live_odds([])
    with app.app_context():
        result, sent, _pushes, fetches = morning(app)
        assert result.exit_code == 0 and calls == sent == fetches == []
        assert last_run().outcome == 'stood_down'


def test_the_run_stands_down_once_the_title_game_is_settled(app, pool, monkeypatch):
    settle(quarterfinals())
    kickoff = datetime(2027, 1, 26, 0, 30)
    settle([make_game('ev-title', round_number=4, kickoff=kickoff)])
    set_now(monkeypatch, (kickoff + timedelta(hours=13)).isoformat())
    result, sent, _pushes, fetches = morning(app)
    assert (result.exit_code, sent, fetches) == (0, [], [])
    assert last_run().outcome == 'stood_down'
    assert 'records close cfp 2026' in result.output
