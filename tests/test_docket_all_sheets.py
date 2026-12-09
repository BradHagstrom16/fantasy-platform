"""All Sheets: everyone's picks, revealed case by case at kickoff.

Brad's ruling 2026-09-04 (a member asked to see the master sheet on
Thursday): once a pick locks it releases visibility for everyone. The page
is by member; unrevealed picks show as a sealed count in words, never a
side; the tiebreaker number shows at its own lock; a closed week reads the
as-of-deadline roster (ADR-048); result marks come from the grading engine
behind the same final gate the week grade uses. The page is the week's
leaderboard (Brad, 2026-12-09): ranked by points, the official standing once
the week grades and the points so far (revealed finals only, the engine's
slot_points) before it.
"""
import re
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from extensions import db
from games.docket.models import DocketWeekResult
from games.docket.services import picks as picks_service
from games.docket.services import sheets as sheets_service
from games.docket.services.grading.engine import grade_pick_outcome
from games.docket.services.grading.snapshots import GameSnapshot, Market, Side
from tests._docket_fixtures import (
    IN_WEEK1,
    at,
    login,
    make_enrollment,
    make_game,
    make_user,
    make_week,
)
from tests._registry_helpers import open_join_window

KICK_THU = datetime(2026, 9, 4, 0, 15)      # Thu 7:15 PM CT
KICK_SAT = datetime(2026, 9, 5, 23, 30)     # Sat 6:30 PM CT
KICK_SUN = datetime(2026, 9, 6, 17, 0)      # Sun noon CT
DEADLINE = datetime(2026, 9, 6, 17, 0)      # Sun 12:00 PM CT
FRIDAY = datetime(2026, 9, 4, 12, 0)        # Thursday's cases locked
JSON = {'Accept': 'application/json'}


def _member(name, **kwargs):
    user = make_user(name)
    make_enrollment(user, **kwargs)
    return user


def _hold(user, week, game, market='spread', side='home', backup=False):
    return picks_service.set_pick(user.id, week, game.id, market, side,
                                  backup=backup)


def _final(game, home, away):
    game.home_score, game.away_score, game.is_final = home, away, True


def _board(week, now):
    db.session.commit()
    return sheets_service.all_sheets(week, now)


def _sheet(board, user):
    return next(m for m in board.members if m.user_id == user.id)


# ── the reveal rule ───────────────────────────────────────────────────────

def test_pick_seals_before_kickoff_and_reveals_at_it(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu)
    sealed = _sheet(_board(week, KICK_THU - timedelta(seconds=1)), user)
    assert sealed.lines == () and sealed.sealed_count == 1
    shown = _sheet(_board(week, KICK_THU), user)
    assert [line.pick for line in shown.lines] == ['Utah Utes -3.5']
    assert shown.lines[0].caption == 'Idaho Vandals at Utah Utes'
    assert shown.sealed_count == 0


def test_sealed_facts_are_words_never_sides(app, monkeypatch):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT, home=f'Home {i}',
                       away=f'Away {i}') for i in range(3)]
    sun = make_game(week, kickoff=KICK_SUN, home='Chiefs', away='Browns')
    week.tiebreaker_game_id = sun.id
    db.session.flush()
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    for g in games[:2]:
        _hold(user, week, g)
    picks_service.set_best(user.id, week, games[0].id, 'spread')
    _hold(user, week, games[2], backup=True)
    picks_service.set_tiebreaker(user.id, week, '53.7')
    sheet = _sheet(_board(week, FRIDAY), user)
    assert sheet.lines == ()
    assert sheet.sealed_count == 2
    assert sheet.x2_sealed and sheet.number_in
    # The reserve is noise until it substitutes (Brad, 2026-09-12): no case is
    # thrown out here, so it is hidden and never named in the sealed facts.
    assert not sheet.sealed_reserve
    assert sheet.number is None
    assert sheet.sealed_sentence == ('2 sides sealed until kickoff · x2 named '
                                     '· number in.')
    assert 'reserve' not in sheet.sealed_sentence
    assert 'Home' not in sheet.sealed_sentence


def test_deadline_reveals_every_pick(app, monkeypatch):
    week = make_week(1)
    sun = make_game(week, kickoff=KICK_SUN, home='Chiefs', away='Browns')
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, sun, 'total', 'over')
    assert _sheet(_board(week, DEADLINE - timedelta(seconds=1)), user).lines == ()
    shown = _sheet(_board(week, DEADLINE), user)
    assert [line.pick for line in shown.lines] == ['Over 51.5']
    assert _board(week, DEADLINE).deadline_passed is True


def test_lines_are_in_kickoff_order(app, monkeypatch):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT, home='Sat Home', away='Sat Away')
    thu = make_game(week, kickoff=KICK_THU, home='Thu Home', away='Thu Away')
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, sat)          # slot 1, but kicks off later
    _hold(user, week, thu)          # slot 2
    shown = _sheet(_board(week, DEADLINE), user)
    assert [line.caption for line in shown.lines] == [
        'Thu Away at Thu Home', 'Sat Away at Sat Home']


def test_autopick_and_auto_best_marks_carry_through(app, monkeypatch):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    pick = _hold(user, week, sat)
    pick.is_autopick, pick.is_best, pick.is_auto_best = True, True, True
    shown = _sheet(_board(week, DEADLINE), user)
    line = shown.lines[0]
    assert line.is_autopick and line.is_best and line.is_auto_best


def test_reserve_hidden_until_it_substitutes(app, monkeypatch):
    """The reserve is noise ~99% of weeks (Brad, 2026-09-12): it stays off the
    sheet until a case is thrown out and it comes into use, then it shows,
    marked substituted, last."""
    week = make_week(1)
    a = make_game(week, kickoff=KICK_SAT, home='A Home', away='A Away')
    b = make_game(week, kickoff=KICK_THU, home='B Home', away='B Away')
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, a)
    _hold(user, week, b, backup=True)          # earlier kickoff, would be last
    # No case thrown out: the reserve is hidden entirely.
    shown = _sheet(_board(week, DEADLINE), user)
    assert [line.is_reserve for line in shown.lines] == [False]
    assert not shown.sealed_reserve
    # The scoring case is thrown out and the reserve is alive: it comes into
    # use, and now shows last, marked substituted.
    a.no_contest = True
    shown = _sheet(_board(week, DEADLINE), user)
    assert [line.is_reserve for line in shown.lines] == [False, True]
    assert shown.lines[-1].is_substituted


# ── result marks: the engine's rule, behind the week grade's final gate ──

@pytest.mark.parametrize('market,side,home,away,expected', [
    ('spread', 'home', 31, 17, 'win'),       # home -3.5, covers by 14
    ('spread', 'home', 20, 17, 'loss'),      # home -3.5, wins by 3
    ('spread', 'away', 20, 17, 'win'),
    ('total', 'over', 28, 27, 'win'),        # 55 > 51.5
    ('total', 'under', 28, 27, 'loss'),
    ('total', 'over', 24, 24, 'loss'),       # 48 < 51.5
])
def test_result_marks_equal_the_engine_rule(app, monkeypatch, market, side,
                                            home, away, expected):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu, market, side)
    _final(thu, home, away)
    line = _sheet(_board(week, FRIDAY), user).lines[0]
    assert line.result == expected
    snap = GameSnapshot(api_event_id=thu.api_event_id, sport=thu.sport,
                        home_team=thu.home_team, away_team=thu.away_team,
                        kickoff_at_deadline=thu.kickoff,
                        home_spread=thu.home_spread, total=thu.total_points,
                        home_score=home, away_score=away)
    assert line.result == grade_pick_outcome(snap, Market(market),
                                             Side(side)).value
    assert line.final_score == f'{away}-{home}'


def test_a_push_is_a_mistrial_mark(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home_spread=-4.0)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu)
    _final(thu, 24, 20)
    assert _sheet(_board(week, FRIDAY), user).lines[0].result == 'push'


def test_no_contest_marks_and_stays_out_of_the_tally(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu)
    _final(thu, 31, 17)
    thu.no_contest = True
    sheet = _sheet(_board(week, FRIDAY), user)
    assert sheet.lines[0].result == 'no_contest'
    assert sheet.lines[0].final_score is None
    assert sheet.tally is None


def test_unfinal_scores_show_no_result(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu)
    thu.home_score, thu.away_score = 14, 7       # in progress, not final
    line = _sheet(_board(week, FRIDAY), user).lines[0]
    assert line.result is None and line.final_score is None


def test_tally_counts_final_scoring_lines_only(app, monkeypatch):
    week = make_week(1)
    thu = [make_game(week, kickoff=KICK_THU) for _ in range(4)]
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    for g in thu[:3]:
        _hold(user, week, g)
    _hold(user, week, thu[3], backup=True)
    _final(thu[0], 31, 17)                       # win
    _final(thu[1], 20, 17)                       # loss
    _final(thu[3], 31, 17)                       # the reserve: not counted
    sheet = _sheet(_board(week, FRIDAY), user)
    assert sheet.tally.wins == 1 and sheet.tally.losses == 1
    assert sheet.tally.pushes == 0 and sheet.tally.pending == 1
    assert sheet.summary == '1-1 · 1 to play'


def test_points_so_far_score_the_revealed_finals(app, monkeypatch):
    """Provisional points (Brad, 2026-12-09) are the engine's slot_points
    over the revealed final scoring sides: a win 1, the x2 win 2, a mistrial
    a half, a loss 0. A No Contest waits for the grade, an unfinal side adds
    nothing, and a sealed side never counts (nothing sealed leaks)."""
    week = make_week(1)
    win, x2, loss, nc, live = (make_game(week, kickoff=KICK_THU)
                               for _ in range(5))
    push = make_game(week, kickoff=KICK_THU, home_spread=-4.0)
    sealed = make_game(week, kickoff=KICK_SAT)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    for g in (win, x2, push, loss, nc, live, sealed):
        _hold(user, week, g)
    picks_service.set_best(user.id, week, x2.id, 'spread')
    _final(win, 31, 17)
    _final(x2, 31, 17)
    _final(push, 24, 20)
    _final(loss, 20, 17)
    _final(nc, 31, 17)
    nc.no_contest = True
    _final(sealed, 31, 17)                       # final yet unrevealed: a guard
    board = _board(week, FRIDAY)
    assert _sheet(board, user).points_so_far == 3.5
    assert board.any_final is True


def test_points_so_far_wait_for_a_final(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    _hold(user, week, thu)
    board = _board(week, FRIDAY)                 # revealed, not final
    assert _sheet(board, user).points_so_far is None
    assert board.any_final is False


# ── the number, the roster, the empty member ─────────────────────────────

def test_number_reveals_at_its_own_lock(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Chiefs', away='Browns')
    week.tiebreaker_game_id = thu.id            # designated early, by hand
    db.session.flush()
    user = _member('ann')
    at(monkeypatch, IN_WEEK1)
    picks_service.set_tiebreaker(user.id, week, '53.7')
    before = _board(week, KICK_THU - timedelta(seconds=1))
    assert before.number_revealed is False
    assert _sheet(before, user).number is None
    after = _board(week, KICK_THU)
    assert after.number_revealed is True
    assert after.number_lock_at == KICK_THU
    assert _sheet(after, user).number == '53.7'


def test_roster_is_live_before_the_deadline_and_as_of_after(app, monkeypatch):
    week = make_week(1)
    make_game(week, kickoff=KICK_SAT)
    _member('early')
    late = _member('late', created_at=DEADLINE + timedelta(hours=1))
    db.session.commit()
    before = _board(week, DEADLINE - timedelta(hours=1))
    assert {m.user_id for m in before.members} >= {late.id}
    after = _board(week, DEADLINE + timedelta(hours=2))
    assert late.id not in {m.user_id for m in after.members}


def test_member_with_nothing_held_still_appears(app, monkeypatch):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    ann = _member('ann')
    _member('bob')
    at(monkeypatch, IN_WEEK1)
    _hold(ann, week, thu)
    board = _board(week, FRIDAY)
    names = [m.enrollment.get_display_name() for m in board.members]
    assert names == ['ann', 'bob']
    bob = board.members[1]
    assert bob.lines == () and bob.sealed_count == 0
    assert bob.sealed_sentence == 'Nothing held yet.'
    assert bob.summary == '0 of 8 held'


def test_board_facts(app, monkeypatch):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    make_game(week, kickoff=KICK_SAT)
    _member('ann')
    board = _board(week, KICK_THU - timedelta(hours=1))
    assert board.week_number == 1
    assert board.any_revealed is False
    assert board.first_kickoff == KICK_THU and board.next_lock == KICK_THU
    later = _board(week, FRIDAY)
    assert later.any_revealed is True and later.next_lock == KICK_SAT
    assert later.locked_cases == 1 and later.total_cases == 2


def test_no_n_plus_one(app, monkeypatch):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_THU) for _ in range(4)]
    members = [_member(f'm{i}') for i in range(3)]
    at(monkeypatch, IN_WEEK1)
    for user in members:
        for g in games:
            _hold(user, week, g)
    db.session.commit()
    db.session.expire_all()
    # The week is the caller's: its fields are read before the listener so
    # the count below is the service's own five statements (the roster ids,
    # enrollments with their users, games, picks, predictions) plus the one
    # champion read every avatar shares (ADR-068: derived once per request,
    # never per member), no more.
    _ = (week.id, week.deadline_at, week.tiebreaker_game_id, week.week_number)
    statements = []

    def count(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db.engine, 'before_cursor_execute', count)
    try:
        board = sheets_service.all_sheets(week, FRIDAY)
        # Touch everything the template will read.
        touched = []
        for m in board.members:
            touched.append(m.enrollment.get_display_name())
            touched.append(m.enrollment.user.get_avatar())
            touched.extend((line.pick, line.caption, line.result)
                           for line in m.lines)
    finally:
        event.remove(db.engine, 'before_cursor_execute', count)
    assert len(board.members) == 3
    assert len(statements) == 6, statements


# ── the page ──────────────────────────────────────────────────────────────

@pytest.fixture()
def member(app, client):
    user = make_user('member')
    make_enrollment(user)
    db.session.commit()
    login(client, user)
    return user


def _page(client):
    resp = client.get('/docket/sheets')
    assert resp.status_code == 200
    return resp.data.decode()


def test_sheets_requires_enrollment(app, client):
    user = make_user('wanderer')
    db.session.commit()
    login(client, user)
    resp = client.get('/docket/sheets')
    assert resp.status_code == 302
    assert '/docket/join' in resp.headers['Location']


def test_sheets_carries_no_mutation_forms(monkeypatch, client, member):
    """The page is read-only: no POST forms, no mutation hooks, no CSRF.
    The GET search form (role=search) is navigation, not mutation."""
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, thu)
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')      # closed (past Sun 12:00 PM CT)
    # The page's own content only: the navbar's "Step Out" is a POST form
    # with a CSRF token on every signed-in page (logout is POST-only).
    html = _page(client).split('<main id="main-content">', 1)[1].split('</main>', 1)[0]
    assert 'method="post"' not in html.lower()
    assert 'data-docket-action="' not in html
    assert 'csrf_token' not in html
    # The find field is a GET form — navigation, never mutation
    assert 'role="search"' in html


def test_sheets_marks_you_once_and_lists_every_member(
        monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    _member('zed', display_name='Zed')
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = _page(client)
    assert html.count('docket-you-tag') == 1
    assert 'is-you' in html
    assert html.index('member') < html.index('Zed')


def test_sheets_pre_first_lock_states_the_reason(monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = _page(client)
    assert 'Nothing has locked yet.' in html
    assert 'Sheets open here case by case at kickoff' in html
    assert 'Thursday 7:15 PM CT' in html          # the first case
    assert 'The Week 1 Sheets' in html


def test_sheets_seals_sides_in_words(monkeypatch, client, member):
    # Another member's sheet, so the seal (not the owner-reveal) is under test.
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT, home='Utah Utes',
                    away='Idaho Vandals')
    other = _member('bo')
    at(monkeypatch, IN_WEEK1)
    _hold(other, week, sat)
    db.session.commit()
    html = _page(client)
    assert 'Utah Utes' not in html
    assert '1 side sealed until kickoff.' in html
    assert '1 of 8 held' in html


def test_sheets_reveals_at_kickoff_with_the_result(
        monkeypatch, client, member):
    # A non-owner's sheet: the Thursday case reveals at kickoff for everyone,
    # the Saturday case stays sealed (the owner-reveal is tested separately).
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    sat = make_game(week, kickoff=KICK_SAT, home='Sat Home', away='Sat Away')
    other = _member('bo')
    at(monkeypatch, IN_WEEK1)
    _hold(other, week, thu)
    _hold(other, week, sat)
    _final(thu, 31, 17)
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')      # Friday morning
    html = _page(client)
    assert 'Utah Utes -3.5' in html
    assert 'Idaho Vandals at Utah Utes' in html
    assert 'docket-sheet-result is-win' in html and '>Win<' in html
    assert 'Final 17-31' in html
    assert 'Sat Home' not in html
    assert '1 side sealed until kickoff.' in html
    # The mid-week running lede is retired (Brad, 2026-09-12): no case count,
    # no "next to open", no "number sealed until" line against the sheets.
    assert 'cases locked' not in html
    assert 'Next to open' not in html
    assert 'The number is sealed until' not in html


def test_sheets_record_figure_carries_the_summary_as_its_label(
        monkeypatch, client, member):
    """The record (bolder pass 2026-09-12): once a side is final the summary
    row states it as a two-tone figure whose text equivalent is the
    service's own summary string, with the mark strip beneath in the order
    the lines print (finals filled, the playing side hollow, the sealed
    side cold, the open slots dotted, the reserve round and last)."""
    week = make_week(1)
    thu = [make_game(week, kickoff=KICK_THU) for _ in range(3)]
    sat = make_game(week, kickoff=KICK_SAT)
    # The reserve sits on a case the member holds no side of (DESIGN.md 1.5);
    # it stays hidden here anyway (no case thrown out).
    res = make_game(week, kickoff=KICK_SAT)
    at(monkeypatch, IN_WEEK1)
    for g in thu:
        _hold(member, week, g)
    _hold(member, week, sat)
    _hold(member, week, res, market='total', side='over', backup=True)
    _final(thu[0], 31, 17)                       # win
    _final(thu[1], 20, 17)                       # loss
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')      # Friday: Thursday revealed
    html = _page(client)
    assert 'class="docket-record" role="img" aria-label="1-1 · 2 to play"' in html
    assert '<b class="docket-record-w">1</b>' in html
    assert '<b class="docket-record-l">1</b>' in html
    assert 'docket-record-p' not in html         # no pushes, no third figure
    assert '<span class="docket-record-tail">2 to play</span>' in html
    strip = re.search(r'<span class="docket-marks" aria-hidden="true">(.*?)</span>', html).group(1)
    kinds = re.findall(r'<i class="docket-mark ([^"]+)"></i>', strip)
    # The reserve is hidden (no case thrown out): eight scoring squares, no
    # reserve square (Brad, 2026-09-12).
    assert kinds == ['is-win', 'is-loss', 'is-pending', 'is-sealed',
                     'is-open', 'is-open', 'is-open', 'is-open']
    assert 'docket-entry-count' not in html      # the quiet string is retired


def test_sheets_record_before_any_final_is_the_count_with_the_strip(
        monkeypatch, client, member):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT)
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, sat)
    db.session.commit()
    html = _page(client)
    assert '<span class="docket-record-text">1 of 8 held</span>' in html
    assert 'docket-record-fig' not in html
    kinds = re.findall(r'<i class="docket-mark ([^"]+)"></i>', html)
    assert kinds == ['is-sealed'] + ['is-open'] * 7    # no reserve square unheld


def test_sheets_closed_shows_the_clerks_marks(monkeypatch, client, member):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT)
    at(monkeypatch, IN_WEEK1)
    pick = _hold(member, week, sat)
    pick.is_autopick, pick.is_best, pick.is_auto_best = True, True, True
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    html = _page(client)
    assert 'docket-sheet-line is-autopick' in html
    assert 'docket-auto-tag' in html
    assert 'docket-headliner-chip is-auto' in html
    assert 'Every sheet is on the record.' in html
    # The points sentence lives in the ranked note now (Brad, 2026-12-09).
    assert 'Points post to the ledger with the week' not in html


# ── The owner always reads their own sheet (before or after kickoff) ──────

def test_owner_sees_own_sealed_sides_before_kickoff(
        monkeypatch, client, member):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT, home='Utah Utes',
                    away='Idaho Vandals')
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, sat)
    db.session.commit()
    html = _page(client)
    # The owner reads their own side though the case has not kicked off.
    assert 'Utah Utes -3.5' in html
    assert 'Only you can see this until each case kicks off.' in html
    assert 'sealed until kickoff' not in html


def test_a_rivals_sides_stay_sealed_while_the_owner_reads_theirs(
        monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_SAT, home='My Team', away='My Foe')
    make_game(week, kickoff=KICK_SAT, home='Their Team', away='Their Foe')
    mine, theirs = week.games[0], week.games[1]
    rival = _member('rival')
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, mine)
    _hold(rival, week, theirs)
    db.session.commit()
    html = _page(client)
    assert 'My Team' in html            # the owner's own side, revealed to them
    assert 'Their Team' not in html     # the rival's side stays sealed
    assert 'sealed until kickoff' in html


def test_owner_reserve_stays_hidden_before_kickoff(
        monkeypatch, client, member):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT, home=f'Team{i}',
                       away=f'Foe{i}') for i in range(8)]
    res = make_game(week, kickoff=KICK_SAT, home='ReserveTeam',
                    away='ReserveFoe')
    at(monkeypatch, IN_WEEK1)
    for g in games:
        _hold(member, week, g)
    _hold(member, week, res, market='total', side='over', backup=True)
    db.session.commit()
    html = _page(client)
    assert 'Team0' in html              # a scoring side, revealed to the owner
    assert 'ReserveTeam' not in html    # the reserve waits until it substitutes


def test_owner_sees_substituted_reserve_while_its_case_is_sealed(
        app, monkeypatch):
    """A reserve that has come into use is part of the owner's own sheet, even
    while its own case is still sealed. In a mixed state — one scoring case
    revealed, another sealed, and the reserve substituted on a case that has
    not kicked off — the owner reads the reserve in their drawer while the
    collapsed row (everyone's view) still withholds it."""
    week = make_week(1)
    make_game(week, kickoff=KICK_THU, home='Thu Home', away='Thu Away')
    make_game(week, kickoff=KICK_THU, home='NC Home', away='NC Away')
    make_game(week, kickoff=KICK_SAT, home='Sat Home', away='Sat Away')
    make_game(week, kickoff=KICK_SAT, home='ReserveTeam', away='ReserveFoe')
    thu, nc, sat, res = week.games
    owner, rival = _member('owner'), _member('rival')
    at(monkeypatch, IN_WEEK1)
    for user in (owner, rival):
        _hold(user, week, thu)
        _hold(user, week, nc)
        _hold(user, week, sat)
        _hold(user, week, res, backup=True)
    nc.no_contest = True                 # the reserve comes into use
    db.session.commit()
    # FRIDAY: thu/nc have kicked off (revealed); sat and the reserve are sealed.
    board = sheets_service.all_sheets(week, FRIDAY, viewer_id=owner.id)
    owner_sheet = _sheet(board, owner)
    # The collapsed row never carries the still-sealed reserve.
    assert not any(line.is_reserve for line in owner_sheet.lines)
    # The owner's own drawer carries the whole sheet: the reserve is last,
    # marked substituted.
    assert owner_sheet.own_lines[-1].is_reserve
    assert owner_sheet.own_lines[-1].is_substituted
    assert 'ReserveTeam' in owner_sheet.own_lines[-1].pick
    # A rival gets no owner preview and never sees another member's reserve.
    rival_sheet = _sheet(board, rival)
    assert rival_sheet.own_lines == ()
    assert not any(line.is_reserve for line in rival_sheet.lines)


def test_owner_sees_substituted_reserve_when_only_it_is_sealed(
        app, monkeypatch):
    """The owner preview fires on a sealed substituted reserve alone: even
    when every scoring case has revealed, the reserve still reaches the
    drawer (the sealed-scoring gate on its own would drop it)."""
    week = make_week(1)
    make_game(week, kickoff=KICK_THU, home='Thu Home', away='Thu Away')
    make_game(week, kickoff=KICK_THU, home='NC Home', away='NC Away')
    make_game(week, kickoff=KICK_SAT, home='ReserveTeam', away='ReserveFoe')
    thu, nc, res = week.games
    owner = _member('owner')
    at(monkeypatch, IN_WEEK1)
    _hold(owner, week, thu)
    _hold(owner, week, nc)
    _hold(owner, week, res, backup=True)
    nc.no_contest = True
    db.session.commit()
    sheet = _sheet(sheets_service.all_sheets(week, FRIDAY, viewer_id=owner.id),
                   owner)
    assert sheet.sealed_count == 0           # every scoring case revealed
    assert sheet.sealed_reserve              # only the reserve stays sealed
    assert sheet.own_lines                   # the drawer is still populated
    assert sheet.own_lines[-1].is_reserve
    assert sheet.own_lines[-1].is_substituted


def test_owner_sees_own_number_before_its_lock(monkeypatch, client, member):
    week = make_week(1)
    sat = make_game(week, kickoff=KICK_SAT)
    week.tiebreaker_game_id = sat.id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, sat)
    picks_service.set_tiebreaker(member.id, week, '52.3')
    db.session.commit()
    html = _page(client)
    assert 'Number 52.3' in html


def test_sheets_empty_states(monkeypatch, client, member):
    at(monkeypatch, IN_WEEK1)
    html = _page(client)
    assert 'Court convenes' in html
    week = make_week(1)
    db.session.commit()
    at(monkeypatch, '2026-08-30T12:00:00')      # posted, court not convened
    html = _page(client)
    assert 'not been posted yet' in html
    # The hero agrees with the body: no "sheets open at kickoff" promise
    # above a docket that has no cases yet.
    lead = re.search(r'<p class="lead mb-0">(.*?)</p>', html, re.S).group(1)
    assert 'case by case' not in lead
    assert 'has not been posted yet' in lead
    assert html.count('has not been posted yet') == 2      # hero + body
    make_game(week, kickoff=KICK_THU)
    db.session.commit()
    html = _page(client)
    assert 'The docket is posted for reading.' in html
    assert 'Sheets open here case by case at kickoff' in html


def test_rules_and_join_state_the_visibility_rule(app, client, monkeypatch):
    open_join_window(monkeypatch)
    user = make_user('newcomer')                 # not yet enrolled
    db.session.commit()
    login(client, user)
    rules = client.get('/docket/rules').data.decode()
    assert 'All Sheets' in rules and 'sealed until' in rules
    join = client.get('/docket/join').data.decode()
    assert 'All Sheets' in join


def test_subnav_carries_all_sheets_after_my_sheet(
        monkeypatch, client, member):
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/').data.decode()
    assert html.index('My Sheet') < html.index('All Sheets') < html.index('Ledger')
    sheets = _page(client)
    assert 'subnav-pill active' in sheets


# ── week navigation and a finished week's standings (Brad, 2026-09-09) ──────

WEEK2_CLOCK = '2026-09-10T12:00:00'      # inside Week 2
WEEK3_CLOCK = '2026-09-17T12:00:00'      # inside Week 3


def _week_with_game(week_number):
    week = make_week(week_number)
    make_game(week, kickoff=week.start_at + timedelta(days=2))
    return week


def test_sheets_nav_steps_between_posted_weeks(monkeypatch, client, member):
    for n in (1, 2, 3):
        _week_with_game(n)
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)                 # this week is Week 2
    html = _page(client)
    assert 'docket-week-nav' in html
    assert '/docket/sheets?week=1' in html       # prev
    assert '/docket/sheets?week=3' in html       # next
    assert 'The Week 2 Sheets' in html
    assert 'docket-week-nav-here is-current' in html   # here, not a link


def test_sheets_week_param_reads_a_finished_week(monkeypatch, client, member):
    for n in (1, 2, 3):
        _week_with_game(n)
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)
    html = client.get('/docket/sheets?week=1').data.decode()
    assert 'The Week 1 Sheets' in html
    assert 'The docket is closed. Every sheet is on the record.' in html
    assert 'is-prev is-disabled' in html          # earliest, prev disabled
    assert '/docket/sheets"' in html              # "This week" links back


def test_sheets_nav_disables_the_latest(monkeypatch, client, member):
    for n in (1, 2, 3):
        _week_with_game(n)
    db.session.commit()
    at(monkeypatch, WEEK3_CLOCK)
    html = client.get('/docket/sheets?week=3').data.decode()
    assert 'is-next is-disabled' in html


def test_sheets_unposted_week_falls_back_to_this_week(
        monkeypatch, client, member):
    _week_with_game(1)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/sheets?week=9').data.decode()
    assert 'The Week 1 Sheets' in html            # not a 404


def test_sheets_finished_week_ranks_the_drawers(monkeypatch, client, member):
    """Once a week grades, its standings ARE the sheet list (Brad,
    2026-09-09): the separate standings table is gone and each sheet drawer
    carries its rank and this-week points, ranked by them."""
    week = _week_with_game(1)
    week.default_error_tenths = 0
    alice = _member('alice', display_name='Alice')
    _result(week, member, 7.0, 6, 20)             # the viewer, rank 2
    _result(week, alice, 9.0, 8, 5)               # rank 1
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)                   # Week 1 is finished
    html = client.get('/docket/sheets?week=1').data.decode()
    # the separate standings table is gone
    assert 'docket-week-standings' not in html
    assert 'Week 1 standings' not in html
    # each drawer is a ranked row: rank badge + this-week points
    assert 'docket-sheet-rank' in html
    assert 'docket-sheet-points' in html
    assert re.search(r'docket-sheet-points-fig">9\.0</b> '
                     r'<span class="docket-sheet-points-unit">'
                     r'<span aria-hidden="true">pts</span>'
                     r'<span class="visually-hidden">points</span>', html)
    assert 'pts so far' not in html               # graded: the official number
    # ranked by points: Alice (9.0, rank 1) leads the viewer (7.0, rank 2),
    # whose own drawer carries the You tag
    assert html.index('Alice') < html.index('You')


def _result(week, user, points, wins, error_tenths=0):
    db.session.add(DocketWeekResult(
        user_id=user.id, week_id=week.id, points=points, wins=wins,
        error_tenths=error_tenths,
        graded_at=datetime(2026, 9, 6, 4, 0)))


def test_sheets_open_week_leaves_the_drawers_unranked(monkeypatch, client, member):
    """Before any case is final there is no leaderboard yet: selections
    only, no rank, no points (not everyone tied at 1 on 0.0)."""
    _week_with_game(1)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)                       # not graded
    html = _page(client)
    assert 'docket-week-standings' not in html
    assert 'docket-sheet-rank' not in html
    assert 'docket-sheet-points' not in html
    assert 'Points so far' not in html


def test_sheets_live_week_ranks_by_points_so_far(monkeypatch, client, member):
    """The live week is a leaderboard (Brad, 2026-12-09): each drawer carries
    its rank and points so far, ordered by points then wins with no ?sort,
    ties sharing a competition rank; the Points link reads active."""
    week = make_week(1)
    g1 = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                   away='Idaho Vandals')
    g2 = make_game(week, kickoff=KICK_THU, home='Ohio Bobcats',
                   away='Kent State')
    champ = _member('champ', display_name='Champ')
    rival = _member('rival', display_name='Rival')
    at(monkeypatch, IN_WEEK1)
    _hold(champ, week, g1, side='home')           # the x2 win: 2.0
    picks_service.set_best(champ.id, week, g1.id, 'spread')
    _hold(member, week, g1, side='away')          # a loss
    _hold(member, week, g2, side='home')          # a win: 1.0, 1-1
    _hold(rival, week, g2, side='home')           # a win: 1.0, 1-0
    _final(g1, 31, 17)
    _final(g2, 31, 17)
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')        # Friday, the Thu cases final
    html = _page(client)
    # Points, then wins (a shared rank), then fewer losses within the tie.
    assert _name_order(html) == ['Champ', 'Rival', 'member']
    assert 'visually-hidden">Rank </span>1</span>' in html     # Champ, alone
    assert 'visually-hidden">Rank </span>2 <span class="docket-ledger-tied">' in html
    assert 'points so far' in html                # the reader's words
    assert html.count('<span class="docket-ledger-tied">tied</span>') == 2
    assert re.search(r'docket-sheet-points-fig">2\.0</b>', html)
    assert 'pts so far' in html
    assert 'Points so far count finished cases' in html
    assert re.search(r'docket-sheets-sort-link is-active[^>]*>Points', html)
    assert 'Sorted by' not in html and 'Default order' not in html


# ── collapsible drawers, find, sort (Brad, 2026-09-08) ─────────────────────

def test_sheets_render_as_collapsed_drawers(monkeypatch, client, member):
    """Each member is a <details> drawer, default collapsed (no `open`)."""
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    _member('zed', display_name='Zed')
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = _page(client)
    assert '<details class="docket-sheet' in html
    assert '<summary class="docket-sheet-head"' in html
    # Default collapsed: no member drawer carries the `open` attribute.
    assert re.search(r'<details class="docket-sheet[^"]*" id="[^"]*" open',
                     html) is None


def test_sheets_find_pins_you_first(monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    _member('amy', display_name='Amy Adams')
    _member('bob', display_name='Bob Adams')
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/sheets?q=adams').data.decode()
    assert 'Matching sheets' in html and 'yours first' in html
    # You lead even though "member" does not match "adams".
    assert html.index('>You<') < html.index('Amy Adams') < html.index('Bob Adams')


def test_sheets_find_zero_matches_states_query(monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/sheets?q=nobodyhere').data.decode()
    assert 'No sheet matches' in html and 'nobodyhere' in html
    assert 'value="nobodyhere"' in html          # the field keeps the text
    assert 'Try part of a name' in html


def _name_order(html):
    """Display names in render order, scoped to the sheets list (the word
    'member' also appears in page chrome, so a bare .index is unreliable)."""
    body = html[html.find('<ol class="docket-sheets">'):]
    return re.findall(r'<span class="docket-entry-name">([^<]+)</span>', body)


def test_sheets_sort_by_name_reverses(monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    _member('zed', display_name='Zed')
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    asc = client.get('/docket/sheets?sort=name&dir=asc').data.decode()
    assert _name_order(asc) == ['member', 'Zed']
    desc = client.get('/docket/sheets?sort=name&dir=desc').data.decode()
    assert _name_order(desc) == ['Zed', 'member']
    assert 'Sorted by name' in desc


def test_sheets_sort_by_record(monkeypatch, client, member):
    """Record sort ranks by wins (desc): the winner leads the loser."""
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    champ = _member('champ', display_name='Champ')
    at(monkeypatch, IN_WEEK1)
    _hold(member, week, thu, side='away')        # away does not cover: a loss
    _hold(champ, week, thu, side='home')         # home covers -3.5: a win
    _final(thu, 31, 17)
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')       # Friday, the Thu case revealed
    html = client.get('/docket/sheets?sort=record&dir=desc').data.decode()
    order = _name_order(html)
    assert order.index('Champ') < order.index('member')
    assert 'Sorted by record' in html


def test_sheets_default_sort_is_points_then_name(monkeypatch, client, member):
    """Active-week default (Brad, 2026-12-09; record before it): points so
    far, then name. No ?sort, so the reset caption stays hidden and Points
    reads active."""
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    champ = _member('champ', display_name='Champ')
    _member('amy', display_name='Amy')
    _member('zeb', display_name='Zeb')
    at(monkeypatch, IN_WEEK1)
    _hold(champ, week, thu, side='home')          # home covers -3.5: a win
    _final(thu, 31, 17)
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')        # Friday, the Thu case revealed
    html = client.get('/docket/sheets').data.decode()
    order = _name_order(html)
    assert order[0] == 'Champ'                    # points lead with no ?sort
    assert order.index('Amy') < order.index('Zeb')  # ties fall to name asc
    # The default: no reset caption, but Points reads active with its caret.
    assert 'Sorted by' not in html and 'Default order' not in html
    assert re.search(r'docket-sheets-sort-link is-active[^>]*>Points', html)


def test_sheets_unrecognized_sort_falls_to_points(
        monkeypatch, client, member):
    """An unrecognized ?sort falls to the points default, not to bare name
    order with no active control — and stays implicit (no reset)."""
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    champ = _member('champ', display_name='Champ')
    _member('amy', display_name='Amy')
    _member('zeb', display_name='Zeb')
    at(monkeypatch, IN_WEEK1)
    _hold(champ, week, thu, side='home')          # home covers -3.5: a win
    _final(thu, 31, 17)
    db.session.commit()
    at(monkeypatch, '2026-09-04T12:00:00')
    html = client.get('/docket/sheets?sort=bogus').data.decode()
    assert _name_order(html)[0] == 'Champ'        # points lead, not alphabetical
    assert 'Sorted by' not in html and 'Default order' not in html
    assert re.search(r'docket-sheets-sort-link is-active[^>]*>Points', html)


def test_sheets_graded_week_default_stays_rank(monkeypatch, client, member):
    """A graded week's default is its official points rank (points, then
    wins, then off by), never record; the Points link reads active."""
    week = _week_with_game(1)
    week.default_error_tenths = 0
    alice = _member('alice', display_name='Alice')
    _result(week, member, 9.0, 4, 5)              # more points, fewer wins: rank 1
    _result(week, alice, 7.0, 8, 5)               # more wins, fewer points: rank 2
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)                   # Week 1 finished
    html = client.get('/docket/sheets?week=1').data.decode()
    # Points rank (member 9.0) leads, not the record sort (Alice's 8 wins).
    assert html.index('You') < html.index('Alice')
    assert 'Sorted by' not in html                # the default: no caption
    assert re.search(r'docket-sheets-sort-link is-active[^>]*>Points', html)


def test_sheets_points_sort_reverses(monkeypatch, client, member):
    """?sort=points&dir=asc flips the leaderboard; the rank stays the
    standing's own on every row."""
    week = _week_with_game(1)
    week.default_error_tenths = 0
    alice = _member('alice', display_name='Alice')
    _result(week, member, 9.0, 4, 5)              # rank 1
    _result(week, alice, 7.0, 8, 5)               # rank 2
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)
    html = client.get('/docket/sheets?week=1&sort=points&dir=asc').data.decode()
    assert _name_order(html) == ['Alice', 'member']
    assert 'Sorted by points, ascending' in html
    assert html.index('Rank </span>2<') < html.index('Rank </span>1<')


def _sort_href(html, label):
    m = re.search(r'class="docket-sheets-sort-link[^"]*"\s+href="([^"]+)"[^>]*>'
                  + label, html)
    return m.group(1).replace('&amp;', '&')


def test_sheets_controls_keep_an_addressed_week(monkeypatch, client, member):
    """From ?week=1 during Week 2, every sort link, the find form and both
    resets stay on Week 1 (CodeRabbit on #291: they fell to this week)."""
    for n in (1, 2):
        _week_with_game(n)
    _member('alice', display_name='Alice Adams')
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)                   # this week is Week 2
    html = client.get('/docket/sheets?week=1').data.decode()
    for label in ('Points', 'Record', 'Name'):
        href = _sort_href(html, label)
        assert 'week=1' in href, href
        assert 'The Week 1 Sheets' in client.get(href).data.decode()
    assert 'name="week" value="1"' in html         # the find form
    found = client.get(
        '/docket/sheets?week=1&sort=name&dir=desc&q=adams').data.decode()
    assert 'The Week 1 Sheets' in found
    all_sheets = re.search(r'href="([^"]+)">All sheets', found).group(1)
    default = re.search(r'href="([^"]+)">Default order', found).group(1)
    assert 'week=1' in all_sheets and 'week=1' in default


def test_sheets_controls_stay_unpinned_on_this_week(
        monkeypatch, client, member):
    """With no ?week, the controls read this week and never pin a number."""
    for n in (1, 2):
        _week_with_game(n)
    db.session.commit()
    at(monkeypatch, WEEK2_CLOCK)
    html = _page(client)
    for label in ('Points', 'Record', 'Name'):
        assert 'week=' not in _sort_href(html, label)
    assert 'name="week"' not in html


def test_sheets_sort_and_find_compose(monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_THU)
    _member('amy', display_name='Amy Adams')
    _member('bob', display_name='Bob Adams')
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/sheets?sort=name&dir=desc&q=adams').data.decode()
    # The find form carries the active sort so the two compose.
    assert 'name="sort" value="name"' in html
    assert 'name="dir" value="desc"' in html
    assert 'Matching sheets' in html


def test_sheets_page_is_one_column_on_a_wide_screen():
    """2026-12-09: a leaderboard line keeps its figures near its name, so the
    page's column (nav, note, find, sort, list) caps at one measure; the
    empty-state card keeps its own centered width."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / 'static' / 'css'
           / 'style.css').read_text()
    assert '.docket-sheets-page > :not(.docket-empty) { max-width: 46rem; }' in css
