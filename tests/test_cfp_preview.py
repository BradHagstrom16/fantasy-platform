"""CFP Confidence Pool: the quarterfinals preview. Early lines to look at, which
must never open a sheet, mail anyone, or get in the real round's way."""
import re
from datetime import datetime

import pytest
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpPreviewLine
from games.cfp.services.rounds import current_round
from tests._cfp_fixtures import login, make_first_round, make_member, set_now
from tests.test_cfp_autopilot import (  # noqa: F401
    DEC_28,
    DEC_29,
    last_run,
    morning,
    pool,
    posted,
)
from tests.test_cfp_feed import (
    IRISH,
    QUARTERFINALS,
    UTAH,
    docket_board,
    feed_game,
    live_odds,  # noqa: F401 (fixture)
)

DEC_22 = '2026-12-22T13:30:00'
DEC_23 = '2026-12-23T13:30:00'


def early(*games, spread=-3.5, total=47.5):
    events = [feed_game(*game) for game in games or QUARTERFINALS]
    for event in events:
        markets = []
        for market in event['bookmakers'][0]['markets']:
            point = spread if market['key'] == 'spreads' else total
            if point is None:
                continue
            for outcome in market['outcomes']:
                away = outcome['name'] == event['away_team']
                outcome['point'] = -point if away else point
            markets.append(market)
        event['bookmakers'][0]['markets'] = markets
    return events


def stored():
    return db.session.scalars(
        select(CfpPreviewLine).order_by(CfpPreviewLine.kickoff)).all()


def sheet(client):
    return re.sub(r'\s+', ' ', client.get('/cfp/').get_data(as_text=True))


def test_the_morning_run_shows_early_lines_and_opens_nothing(
        app, client, pool, monkeypatch):  # noqa: F811
    calls = pool(early())
    set_now(monkeypatch, DEC_22)
    result, sent, pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert 'preview: early lines on 4 of 4 games' in result.output
    assert (sent, pushes, len(calls)) == ([], [], 1)
    assert posted(2) == [] and current_round().number == 1

    login(client, make_member('reader'))
    page = sheet(client)
    assert 'Quarterfinals preview' in page
    assert 'Final lines post Tuesday, Dec 29, and picks open then.' in page
    assert 'Lines as of Tue, Dec 22 at 7:30 AM CT.' in page
    section = page.split('class="cfp-preview"')[1].split('</section>')[0]
    assert 'Miami Hurricanes at Utah Utes' in section
    assert 'Wed, Dec 30, 6:30 PM CT' in section
    assert 'Utah Utes -3.5' in section and 'Over/under 47.5' in section
    assert not re.search('<(input|select|button|form)', section)
    assert client.get('/cfp/?round=2').status_code == 404
    assert client.post('/cfp/sheet/2').status_code == 404


def test_the_lines_move_each_morning(app, pool, monkeypatch):  # noqa: F811
    pool(early())
    set_now(monkeypatch, DEC_22)
    morning(app)
    pool(early(spread=2.5, total=None))
    set_now(monkeypatch, DEC_23)
    morning(app)
    assert {(g.home_spread, g.total_points) for g in stored()} == {(2.5, None)}
    assert len(stored()) == 4


def test_a_favored_visitor_and_a_missing_total_read_right(
        app, client, pool, monkeypatch):  # noqa: F811
    pool(early(spread=2.5, total=None))
    set_now(monkeypatch, DEC_22)
    morning(app)
    login(client, make_member('reader'))
    page = sheet(client)
    assert 'Miami Hurricanes -2.5' in page and 'No total yet' in page


def test_a_game_the_feed_drops_keeps_its_lines_and_their_date(
        app, client, pool, monkeypatch):  # noqa: F811
    pool(early())
    set_now(monkeypatch, DEC_22)
    morning(app)
    pool(early(*QUARTERFINALS[1:]))
    set_now(monkeypatch, DEC_23)
    morning(app)
    assert [g.refreshed_at.day for g in stored()] == [22, 23, 23, 23]
    login(client, make_member('reader'))
    assert 'Lines as of Tue, Dec 22' in sheet(client)


def test_the_other_team_going_through_replaces_the_matchup(
        app, pool, monkeypatch):  # noqa: F811
    pool(early())
    set_now(monkeypatch, DEC_22)
    morning(app)
    pool(early(('Texas Tech Red Raiders', UTAH, QUARTERFINALS[0][2]), *QUARTERFINALS[1:]))
    set_now(monkeypatch, DEC_23)
    morning(app)
    assert [g.away_team for g in stored()][0] == 'Texas Tech Red Raiders'
    assert len(stored()) == 4


def test_a_dead_feed_never_fails_the_run(app, pool, monkeypatch):  # noqa: F811
    pool({'message': 'bad key'}, 401)
    set_now(monkeypatch, DEC_22)
    result, _sent, _pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert 'preview not refreshed' in result.output
    assert last_run().outcome == 'idle'


def test_the_real_round_replaces_the_preview(app, client, pool, monkeypatch):  # noqa: F811
    calls = pool(early())
    set_now(monkeypatch, DEC_28)
    morning(app)
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS, home_spread=-6.5, total=55.5)
    result, sent, _pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert {g.home_spread for g in posted(2)} == {-6.5}
    assert len(sent) == 2 and len(calls) == 1   # no credit on the 29th
    login(client, make_member('reader'))
    assert 'Quarterfinals preview' not in sheet(client)
    assert 'preview' not in client.get('/cfp/?round=1').get_data(as_text=True)


def test_a_malformed_event_is_a_dead_feed(app, pool, monkeypatch):  # noqa: F811
    events = early()
    del events[0]['home_team']
    pool(events)
    set_now(monkeypatch, DEC_22)
    result, _sent, _pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert 'without its id or teams' in result.output
    assert stored() == []


def test_a_game_in_play_is_never_an_early_line(app, pool, monkeypatch):  # noqa: F811
    pool(early())
    set_now(monkeypatch, '2026-12-31T13:30:00')   # Wednesday's has been played
    morning(app)
    assert len(stored()) == 3


@pytest.mark.parametrize(('now', 'shown', 'says'), [
    ('2026-12-20T00:29:00', False, ''),   # the last first-round game is ahead
    ('2026-12-20T00:30:00', True, 'Final lines post Tuesday, Dec 29'),
    ('2026-12-30T05:59:00', True, 'Final lines post Tuesday, Dec 29'),   # 11:59 PM CT
    ('2026-12-30T06:00:00', True, 'Final lines are running late.'),
    ('2027-01-01T17:00:00', False, ''),   # its own kickoff
])
def test_the_preview_runs_from_the_last_kickoff_until_the_round_posts(
        app, client, monkeypatch, now, shown, says):
    set_now(monkeypatch, now)
    make_first_round()
    db.session.add(CfpPreviewLine(
        season_year=2026, round_number=2, slot=0, home_team=IRISH,
        away_team='Tennessee Volunteers', kickoff=QUARTERFINALS[1][2],
        home_spread=0, refreshed_at=datetime(2026, 12, 20, 0, 30)))
    db.session.commit()
    login(client, make_member('reader'))
    page = sheet(client)
    assert ('Quarterfinals preview' in page) is shown
    assert (f'{IRISH} PK' in page) is shown
    assert says in page
