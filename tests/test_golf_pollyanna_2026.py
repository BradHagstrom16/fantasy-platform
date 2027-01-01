"""Pollyanna's 2026 season on the club's record (ADR-075, amended 2027-01-01).

The league played 2026 on Splash Sports, which left final standings and
nothing else. ``games/golf/data/pollyanna_2026.json`` is that board, frozen;
``pollyanna_2026_links.json`` names the entries who have an account here.
``flask records close golf 2026`` writes it beside Handicap's live board, and
no other league or year reads a file.
"""
import json
from datetime import UTC, datetime, timedelta

import pytest

from extensions import db
from games.golf.models import GolfEnrollment, GolfTournament
from games.golf.services import records as golf_records
from models.records import InvalidBoard, finishes_for, reigning_champion_user_ids
from models.user import User
from utils.identifier import normalize_identifier

ARCHIVE = golf_records.ARCHIVED_BOARDS['pollyanna', 2026]
LINKS = golf_records.links_path(ARCHIVE)


def _user(username, display_name=None):
    u = User(username=username, email=f'{username.replace(" ", ".")}@test.com',
             display_name=display_name)
    u.set_password('pw')
    db.session.add(u)
    db.session.commit()
    return u


def _handicap_2026(golf_leagues):
    """A banked 2026 with one Handicap line."""
    start = datetime(2026, 1, 15, tzinfo=UTC)
    db.session.add(GolfTournament(
        api_tourn_id='T1', name='Sony Open in Hawaii', season_year=2026, week_number=1,
        start_date=start, end_date=start + timedelta(days=3), pick_deadline=start,
        purse=9_000_000, status='complete', results_finalized=True))
    cox = _user('cox', display_name='Cox')
    db.session.add(GolfEnrollment(user_id=cox.id, league_id=golf_leagues['handicap'].id,
                                  season_year=2026, total_points=21_711_422))
    db.session.commit()
    return cox


def _linked_members():
    links = json.loads(LINKS.read_text(encoding='utf-8'))
    return {name: _user(username) for name, username in links.items()}


def test_the_close_writes_pollyannas_board_beside_handicaps(app, golf_leagues):
    from core.records.cli import records_cli
    cox = _handicap_2026(golf_leagues)
    members = _linked_members()

    result = app.test_cli_runner().invoke(records_cli, ['close', 'golf', '2026'])

    assert result.exit_code == 0, result.output
    assert 'Pollyanna Pay Sheet: 17 finishers on record' in result.output
    assert 'nobody on the sheet' not in result.stderr
    handicap = finishes_for('golf', 2026, division='handicap')
    assert [(r.name, r.detail, r.user_id) for r in handicap] == [('Cox', '$21,711,422', cox.id)]
    board = finishes_for('golf', 2026, division='pollyanna')
    assert [r.place for r in board] == list(range(1, 18))
    assert {(r.division_name, r.field_size) for r in board} == {('Pollyanna Pay Sheet', 17)}
    assert (board[0].name, board[0].detail, board[0].outcome, board[0].user_id) == (
        'STATEVILLE', '$18,412,108', 'champion', None)
    assert (board[16].name, board[16].detail, board[16].outcome) == ('JTPECO', '$5,726,315', None)
    assert {r.name: r.user_id for r in board if r.user_id} == {
        name: user.id for name, user in members.items()}
    # The winner has no account yet: only Handicap's champion wears the trophy.
    assert reigning_champion_user_ids() == frozenset({cox.id})
    assert '8 names without an account: STATEVILLE' in result.output


def test_force_adds_the_board_to_a_season_already_on_record(app, golf_leagues, monkeypatch):
    """Production's path: 2026 was closed with Handicap alone."""
    from core.records.cli import records_cli
    _handicap_2026(golf_leagues)
    runner = app.test_cli_runner()
    with monkeypatch.context() as m:
        m.setattr(golf_records, 'ARCHIVED_BOARDS', {})
        assert runner.invoke(records_cli, ['close', 'golf', '2026']).exit_code == 0
    assert {r.division for r in finishes_for('golf', 2026)} == {'handicap'}
    _linked_members()

    assert runner.invoke(records_cli, ['close', 'golf', '2026', '--force']).exit_code == 0

    assert len(finishes_for('golf', 2026, division='handicap')) == 1
    assert len(finishes_for('golf', 2026, division='pollyanna')) == 17


def test_the_winner_wears_the_trophy_once_linked(app, golf_leagues, tmp_path, monkeypatch):
    from core.records.cli import records_cli
    cox = _handicap_2026(golf_leagues)
    winner = _user('stateville')
    board = tmp_path / ARCHIVE.name
    board.write_text(ARCHIVE.read_text(encoding='utf-8'), encoding='utf-8')
    golf_records.links_path(board).write_text('{"STATEVILLE": "Stateville"}', encoding='utf-8')
    monkeypatch.setattr(golf_records, 'ARCHIVED_BOARDS', {('pollyanna', 2026): board})

    assert app.test_cli_runner().invoke(records_cli, ['close', 'golf', '2026']).exit_code == 0

    assert reigning_champion_user_ids() == frozenset({cox.id, winner.id})


def test_a_linked_username_nobody_has_refuses_the_close(app, golf_leagues):
    _handicap_2026(golf_leagues)
    with pytest.raises(InvalidBoard, match='not a member'):
        golf_records.season_finishes(2026)


def test_the_record_page_prints_the_board(app, client, golf_leagues):
    from core.records.cli import records_cli
    _handicap_2026(golf_leagues)
    _linked_members()
    assert app.test_cli_runner().invoke(records_cli, ['close', 'golf', '2026']).exit_code == 0
    page = client.get('/records').get_data(as_text=True)
    board = page[page.index('id="board-golf-2026-pollyanna"'):]
    board = board[:board.index('</details>')]
    assert 'Golf 2026 · Pollyanna Pay Sheet' in board and '17 finishers' in board
    assert 'STATEVILLE' in board and '$18,412,108' in board
    # The room holds no page for a season it never ran.
    assert 'records-archive-link' not in board


def test_the_frozen_board_agrees_with_itself():
    data = json.loads(ARCHIVE.read_text(encoding='utf-8'))
    rows = data['standings']
    assert data['season'] == {'year': 2026, 'host': 'Splash Sports', 'entrants': 17}
    assert len(rows) == 17 == len({r['name'] for r in rows})
    money = [r['winnings'] for r in rows]
    assert money == sorted(money, reverse=True)
    assert [r['place'] for r in rows] == [1 + sum(m > r['winnings'] for m in money) for r in rows]
    assert all(r['back'] == money[0] - r['winnings'] for r in rows)
    assert all(0 < r['cuts_made'] <= r['starts'] <= 28 for r in rows)


def test_neither_file_carries_an_identity():
    """The repo and the page are public: entry names and usernames only. One
    Splash entry was named by an email address and is recorded without it."""
    raw = LINKS.read_text(encoding='utf-8')
    pairs = json.loads(raw, object_pairs_hook=list)
    links = dict(pairs)
    assert len(links) == len(pairs), 'a name appears twice in the link map'
    assert len({normalize_identifier(v) for v in links.values()}) == len(links), (
        'one username linked to two names')
    names = {r['name'] for r in json.loads(ARCHIVE.read_text(encoding='utf-8'))['standings']}
    assert set(links) <= names
    assert '@' not in raw + ARCHIVE.read_text(encoding='utf-8')


def test_a_forced_close_keeps_the_names_already_on_record(app, golf_leagues):
    """Linking a late joiner re-closes the season: a Handicap member who has
    renamed since keeps the name the season recorded."""
    from core.records.cli import records_cli
    cox = _handicap_2026(golf_leagues)
    _linked_members()
    runner = app.test_cli_runner()
    assert runner.invoke(records_cli, ['close', 'golf', '2026']).exit_code == 0
    cox.display_name = 'Cox Reloaded'
    db.session.commit()

    assert runner.invoke(records_cli, ['close', 'golf', '2026', '--force']).exit_code == 0

    assert [r.name for r in finishes_for('golf', 2026, division='handicap')] == ['Cox']
