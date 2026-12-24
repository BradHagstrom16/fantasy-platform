"""CFP Confidence Pool: the sheet's one writer, and its locks."""
import pytest
from sqlalchemy import select

from extensions import db
from games.cfp.models import CfpPick
from games.cfp.services.sheet import SheetError, save_sheet, sheet_rows
from tests._cfp_fixtures import (
    FRIDAY_NIGHT,
    SUNDAY,
    THURSDAY,
    entries_for,
    make_first_round,
    make_member,
    set_now,
)


@pytest.fixture
def board(app, monkeypatch):
    """(user, games) on Thursday night with the first round posted."""
    with app.app_context():
        set_now(monkeypatch, THURSDAY)
        yield make_member('picker'), make_first_round()


def stored(user):
    return {(p.game_id, p.market): (p.side, p.rank) for p in db.session.scalars(
        select(CfpPick).filter_by(user_id=user.id))}


def test_a_full_sheet_saves_and_saves_again(board):
    user, games = board
    entries = entries_for(games)
    assert save_sheet(user.id, 1, entries) is False
    assert sorted(rank for _side, rank in stored(user).values()) == list(range(1, 9))
    # Two rows trade numbers: the unique constraint must not see the swap.
    a, b = (games[0].id, 'spread'), (games[3].id, 'total')
    entries[a], entries[b] = ('away', entries[b][1]), ('under', entries[a][1])
    save_sheet(user.id, 1, entries)
    assert stored(user)[a] == ('away', 1)
    assert stored(user)[b] == ('under', 8)
    assert len(stored(user)) == 8


def test_an_open_pick_still_holds_its_number(board):
    user, games = board
    entries = entries_for(games)
    entries[games[1].id, 'total'] = (None, '5')
    save_sheet(user.id, 1, entries)
    assert stored(user)[games[1].id, 'total'] == (None, 5)


@pytest.mark.parametrize(('change', 'message'), [
    (('home', '7'), 'have the same points'),
    (('home', '9'), 'needs its own points'),
    (('home', '0'), 'needs its own points'),
    (('home', ''), 'needs its own points'),
    (('over', '8'), 'not on this board'),
])
def test_bad_sheets_are_refused_whole(board, change, message):
    user, games = board
    entries = entries_for(games)
    entries[games[0].id, 'spread'] = change
    with pytest.raises(SheetError, match=message):
        save_sheet(user.id, 1, entries)
    db.session.rollback()
    assert stored(user) == {}


def test_a_missing_pick_is_refused(board):
    user, games = board
    entries = entries_for(games)
    del entries[games[2].id, 'total']
    with pytest.raises(SheetError, match='missing a pick'):
        save_sheet(user.id, 1, entries)


def test_a_kicked_off_game_keeps_its_picks_and_numbers(board, monkeypatch):
    user, games = board
    save_sheet(user.id, 1, entries_for(games))
    before = stored(user)
    set_now(monkeypatch, FRIDAY_NIGHT)
    later = entries_for(games[1:], side=('away', 'under'), ranks=[1, 2, 3, 4, 5, 6])
    assert save_sheet(user.id, 1, later) is False
    after = stored(user)
    for market in ('spread', 'total'):
        assert after[games[0].id, market] == before[games[0].id, market]
    assert after[games[1].id, 'spread'] == ('away', 1)
    assert after[games[3].id, 'total'] == ('under', 6)


def test_a_locked_number_cannot_be_taken(board, monkeypatch):
    user, games = board
    save_sheet(user.id, 1, entries_for(games))      # Friday holds 8 and 7
    set_now(monkeypatch, FRIDAY_NIGHT)
    with pytest.raises(SheetError, match='a pick that has locked'):
        save_sheet(user.id, 1, entries_for(games[1:], ranks=[8, 5, 4, 3, 2, 1]))


def test_a_game_that_kicks_off_mid_edit_is_left_out(board, monkeypatch):
    """The page was loaded Thursday and saved Friday night: the stale rows are
    dropped and the rest saves in the order submitted."""
    user, games = board
    save_sheet(user.id, 1, entries_for(games))
    set_now(monkeypatch, FRIDAY_NIGHT)
    stale = entries_for(games, side=('away', 'under'), ranks=range(1, 9))
    assert save_sheet(user.id, 1, stale) is True
    after = stored(user)
    assert after[games[0].id, 'spread'] == ('home', 8)
    assert after[games[0].id, 'total'] == ('over', 7)
    assert after[games[1].id, 'spread'] == ('away', 1)
    assert after[games[3].id, 'total'] == ('under', 6)
    assert sorted(rank for _side, rank in after.values()) == list(range(1, 9))


def test_a_late_first_sheet_loses_its_lowest_numbers(board, monkeypatch):
    user, games = board
    set_now(monkeypatch, FRIDAY_NIGHT)
    rows = {r.key: r for r in sheet_rows(user.id, 1)}
    assert {rows[f'{games[0].id}-{m}'].rank for m in ('spread', 'total')} == {1, 2}
    save_sheet(user.id, 1, entries_for(games[1:], ranks=[8, 7, 6, 5, 4, 3]))
    after = stored(user)
    assert {after[games[0].id, m] for m in ('spread', 'total')} == {(None, 1), (None, 2)}


def test_nothing_saves_once_every_game_is_off(board, monkeypatch):
    user, games = board
    set_now(monkeypatch, SUNDAY)
    with pytest.raises(SheetError, match='kicked off'):
        save_sheet(user.id, 1, entries_for(games))


def test_an_unposted_round_is_refused(board):
    user, _games = board
    with pytest.raises(SheetError, match='not posted'):
        save_sheet(user.id, 2, {})
