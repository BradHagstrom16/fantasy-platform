"""The Docket sheet's first-timer flow (impeccable critique 2026-09-01, live
Week 1 at 375px).

Locks the contracts of the 2026-09-01 sheet pass:

  - ``picks.next_step``: one ask per sheet state, by priority (sides ->
    x2 -> number -> reserve -> complete), with preview / closed / urgent
    rungs; embedded in ``sheet_state`` so template, JSON, and toast agree
  - every successful mutation returns a message (JSON) and flashes it (PRG)
  - x2 is settable on the held pill itself; never on a locked or reserve pill
  - the bar speaks in words (Reserve, x2, Number), never bare letters
  - the number card states its default and its button says "Save number"
  - the sheet_full refusal and the prediction sanity cap say what to do
  - drawer buttons clear the 44px floor
"""
import re
from datetime import datetime
from pathlib import Path

import pytest

from extensions import db
from games.docket.models import DocketWeekResult
from games.docket.services import picks as picks_service
from games.docket.services.picks import PickError
from tests._docket_fixtures import (
    IN_WEEK1,
    at,
    login,
    make_enrollment,
    make_game,
    make_user,
    make_week,
)

KICK_THU = datetime(2026, 9, 4, 0, 15)
KICK_SAT = datetime(2026, 9, 5, 23, 30)
JSON = {'Accept': 'application/json'}
CSS = (Path(__file__).resolve().parent.parent / 'static' / 'css'
       / 'style.css').read_text()


@pytest.fixture()
def member(app, client):
    user = make_user('member')
    make_enrollment(user)
    db.session.commit()
    login(client, user)
    return user


def _state(n=0, best=None, prediction=None, backup=None):
    return {'scoring_count': n, 'best': best, 'prediction': prediction,
            'backup': backup}


def _file(client, game, market='spread', side='home', **extra):
    data = {'game_id': game.id, 'market': market, 'side': side,
            'csrf_token': 'x', **extra}
    return client.post('/docket/picks/set', data=data, headers=JSON)


def _rule(selector):
    # Anchor at the start of a rule so a bare selector can't match the tail of a
    # scoped one (e.g. '.docket-verdict' vs '.docket-verdict-list .docket-verdict').
    m = re.search('^' + selector.lstrip('^') + r'\s*\{([^}]*)\}', CSS, re.M)
    assert m, f'CSS rule not found: {selector}'
    return m.group(1)


# ── next_step: the ask ladder ──────────────────────────────────────────────

def test_blank_sheet_asks_for_eight_sides(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(_state(0), week)
    assert step['stage'] == 'blank'
    assert step['ask'] == 'Tap 8 sides to fill your sheet.'
    assert step['remaining'] == 8


def test_partial_sheet_counts_down(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, IN_WEEK1)
    assert picks_service.next_step(_state(3), week)['ask'] == \
        '5 more sides to pick.'
    assert picks_service.next_step(_state(7), week)['ask'] == \
        '1 more side to pick.'


def test_eight_held_asks_for_the_x2_first(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(_state(8), week)
    assert step['stage'] == 'x2'
    assert step['ask'] == 'All 8 held. Now pick your x2: it scores double.'


def test_then_the_number(app, monkeypatch):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    week.tiebreaker_game_id = game.id
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(_state(8, best={'slot': 1}), week)
    assert step['stage'] == 'number'
    assert step['ask'] == 'Now your number: predict the tiebreaker score.'


def test_number_rung_skipped_when_no_case_is_designated(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(_state(8, best={'slot': 1}), week)
    assert step['stage'] == 'reserve'


def test_then_the_reserve_is_optional(app, monkeypatch):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    week.tiebreaker_game_id = game.id
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(
        _state(8, best={'slot': 1}, prediction='51.5'), week)
    assert step['stage'] == 'reserve'
    # The reserve is optional, so the rung leads with the confirmation: a
    # member with 8 sides, an x2 and a number is done, not still asked.
    assert step['ask'] == ('Sheet filed. A reserve is optional: tap a side of '
                           "a case you haven't picked to hold one.")


def test_complete_sheet_has_a_closing_line(app, monkeypatch):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    week.tiebreaker_game_id = game.id
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    step = picks_service.next_step(
        _state(8, best={'slot': 1}, prediction='51.5', backup={'slot': 9}),
        week)
    assert step['stage'] == 'complete'
    assert step['ask'] == \
        'Sheet filed. Change anything until Sunday 12:00 PM CT.'


def test_preview_and_closed_rungs(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, '2026-08-30T12:00:00')          # before the boundary
    step = picks_service.next_step(_state(0), week)
    assert step['stage'] == 'preview'
    assert step['ask'] == 'Picks open Tuesday, September 1.'
    at(monkeypatch, '2026-09-06T17:00:00')          # 12:00 PM CT exactly
    step = picks_service.next_step(_state(3), week)
    assert step['stage'] == 'closed'
    assert step['ask'] == 'The docket is closed. Verdicts to follow.'


def test_urgent_prefix_inside_six_hours(app, monkeypatch):
    week = make_week(1)
    at(monkeypatch, '2026-09-06T14:00:00')          # 3h before 17:00 UTC
    step = picks_service.next_step(_state(6), week)
    assert step['urgent'] is True
    assert step['ask'] == 'Closes in 3h 0m. 2 more sides to pick.'
    at(monkeypatch, '2026-09-04T12:00:00')
    assert picks_service.next_step(_state(6), week)['urgent'] is False


def test_filed_sheet_is_never_urgent(app, monkeypatch):
    """Inside six hours a sheet that only lacks the optional reserve is
    filed, not late: no countdown prefix on the reserve rung either."""
    week = make_week(1)
    at(monkeypatch, '2026-09-06T14:00:00')
    step = picks_service.next_step(
        _state(8, best={'slot': 1}, prediction='51.5'), week)
    assert step['stage'] == 'reserve'
    assert step['urgent'] is False
    assert step['ask'].startswith('Sheet filed.')


def test_sheet_state_embeds_next_step(app, monkeypatch):
    user = make_user('u')
    week = make_week(1)
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    state = picks_service.sheet_state(user.id, week)
    assert state['next_step']['stage'] == 'blank'


# ── Success is confirmed: message in the JSON and the flash ───────────────

def test_set_pick_json_carries_a_message_with_the_ask(
        monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    payload = _file(client, game).get_json()
    assert payload['ok'] is True
    assert payload['message'] == 'Held, slot 1. 7 more sides to pick.'


def test_eighth_pick_message_turns_to_the_x2(monkeypatch, client, member):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    for g in games[:7]:
        _file(client, g)
    payload = _file(client, games[7]).get_json()
    assert payload['message'] == \
        'Held, slot 8. All 8 held. Now pick your x2: it scores double.'


def test_reserve_message_says_what_a_reserve_is(monkeypatch, client, member):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(9)]
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    for g in games[:8]:
        _file(client, g)
    payload = _file(client, games[8], backup='1').get_json()
    assert payload['message'].startswith(
        'Held as your reserve. It only plays if a case is thrown out.')


def test_x2_and_number_messages(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT, home='Utah Utes',
                     away='Idaho Vandals')
    week.tiebreaker_game_id = game.id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, game, 'total', 'over')
    resp = client.post('/docket/best',
                       data={'game_id': game.id, 'market': 'total',
                             'csrf_token': 'x'}, headers=JSON)
    assert resp.get_json()['message'].startswith('x2 set: Over 51.5.')
    resp = client.post('/docket/tiebreaker',
                       data={'prediction': '53.7', 'csrf_token': 'x'},
                       headers=JSON)
    assert resp.get_json()['message'].startswith('Number saved: 53.7.')


def test_form_post_flashes_the_same_message(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    resp = client.post('/docket/picks/set',
                       data={'game_id': game.id, 'market': 'spread',
                             'side': 'home', 'csrf_token': 'x'},
                       follow_redirects=True)
    assert 'Held, slot 1. 7 more sides to pick.' in resp.data.decode()


# ── Refusals say what to do ───────────────────────────────────────────────

def test_sheet_full_copy_names_the_way_out(monkeypatch, app):
    user = make_user('u')
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(10)]
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    for g in games[:8]:
        picks_service.set_pick(user.id, week, g.id, 'spread', 'home')
    picks_service.set_pick(user.id, week, games[8].id, 'spread', 'home',
                           backup=True)
    with pytest.raises(PickError) as err:
        picks_service.set_pick(user.id, week, games[9].id, 'spread', 'home')
    assert err.value.message == (
        'Your sheet is full: eight sides plus a reserve. Remove a pick to '
        'swap this one in.')


def test_sheet_full_without_reserve_offers_reserve(monkeypatch, app):
    """When all 8 scoring slots are full but the reserve is empty, the error
    message mentions the reserve as an option, not as something already held."""
    user = make_user('u')
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(10)]
    db.session.flush()
    at(monkeypatch, IN_WEEK1)
    for g in games[:8]:
        picks_service.set_pick(user.id, week, g.id, 'spread', 'home')
    with pytest.raises(PickError) as err:
        picks_service.set_pick(user.id, week, games[8].id, 'spread', 'home')
    assert err.value.message == (
        'All eight scoring slots are filled. Remove a pick, '
        'or file this one as your reserve.')
    assert 'plus a reserve' not in err.value.message


def test_prediction_cap_catches_a_dropped_decimal():
    with pytest.raises(PickError) as err:
        picks_service.parse_prediction_tenths('515')
    assert err.value.status == 400
    assert err.value.message == (
        'That looks high for a combined score. Enter it like 51.5.')


# ── The rendered sheet ────────────────────────────────────────────────────

def test_blank_sheet_renders_orientation_and_the_ask(
        monkeypatch, client, member):
    week = make_week(1)
    make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/').data.decode()
    assert 'docket-orient' in html
    assert 'How the sheet works' in html
    assert html.count('Tap 8 sides to fill your sheet.') == 3   # bar, drawer, rail
    # The first-visit card answers "is there a submit button?" before it is
    # asked: the only save is the tap itself.
    assert ('There is no submit button: every tap is saved the moment you '
            'make it.') in html
    # Before 8 scoring picks, the bar shows neutral labels (not "open")
    assert 'x2 open' not in html and 'Reserve open' not in html
    assert '>x2<' in html and '>Reserve<' in html and 'No number' in html
    assert 'R open' not in html and 'no x2' not in html
    assert 'docket-rail-bar-handle' in html


def test_orientation_leaves_after_the_first_pick(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, game)
    html = client.get('/docket/').data.decode()
    assert 'docket-orient' not in html
    assert '7 more sides to pick.' in html
    # In progress: no status card at all. The rail and the bar carry
    # "1 of 8" and the ask; the slate's center of gravity is the docket.
    assert 'docket-filed' not in html and 'docket-prompt' not in html
    # One pick is "held"; only the whole sheet is ever "filed".
    assert 'Held · Slot 1' in html
    assert 'Filed · Slot' not in html


def test_held_pill_carries_the_x2_button(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, game)
    html = client.get('/docket/').data.decode()
    pill = re.search(r'<div class="docket-side is-picked[^"]*">.*?</div>\s*</div>',
                     html, re.S)
    assert pill, 'the held pill must be a div (it nests the x2 form)'
    assert 'data-docket-action="set-best"' in pill.group(0)
    assert 'docket-x2-btn' in pill.group(0)


def test_locked_and_reserve_pills_carry_no_x2_button(
        monkeypatch, client, member):
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, thu)
    for g in games[:7]:
        _file(client, g)
    _file(client, games[7], backup='1')
    at(monkeypatch, '2026-09-04T01:00:00')          # Thursday kicked off
    html = client.get('/docket/?day=2026-09-03').data.decode()
    locked = re.search(r'<div class="docket-side is-picked is-locked[^"]*">.*?</div>\s*</div>',
                       html, re.S)
    assert locked and 'set-best' not in locked.group(0)
    html = client.get('/docket/?day=2026-09-05').data.decode()
    reserve = re.search(r'<div class="docket-side is-picked[^"]*">(?:(?!</article>).)*?Reserve</span>',
                        html, re.S)
    assert reserve and 'set-best' not in reserve.group(0)


def test_full_sheet_renders_the_prompt_card(monkeypatch, client, member):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[0].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    for g in games:
        _file(client, g)
    html = client.get('/docket/').data.decode()
    assert 'docket-prompt' in html
    assert 'All 8 held. Here is what is left' in html
    assert 'Tap x2 on any held pick' in html
    assert "Your next tap on a case you haven't picked is held as your reserve" in html
    assert 'data-docket-open-sheet' in html
    assert 'docket-filed' not in html


# ── The sheet says when it is filed (clarity pass 2026-09-04) ─────────────

FILED_CARD = re.compile(r'class="docket-filed(?:\s[^"]*)?"')


def _file_eight_with_x2_and_number(client, week, games):
    for g in games:
        _file(client, g)
    client.post('/docket/best',
                data={'game_id': games[0].id, 'market': 'spread',
                      'csrf_token': 'x'}, headers=JSON)
    client.post('/docket/tiebreaker',
                data={'prediction': '53.7', 'csrf_token': 'x'}, headers=JSON)


def test_reserve_stage_renders_the_filed_card_once(monkeypatch, client, member):
    """8 sides, an x2 and a number, no reserve: the member is done. The
    slate says so in a standing card (the toast is gone in 3.5 s), the bar
    takes the complete tint, and the prompt card is gone."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT, home=f'Home {i}',
                       away=f'Away {i}') for i in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    html = client.get('/docket/').data.decode()
    assert len(FILED_CARD.findall(html)) == 1
    assert 'Sheet filed' in html
    assert 'Your Week 1 sheet is in.' in html
    assert ('Nothing to submit: every tap was saved as you made it. '
            'Change anything until Sunday 12:00 PM CT.') in html
    assert '8 sides held' in html
    assert 'x2 on Home 0 -3.5' in html
    assert 'No reserve' in html and 'Number 53.7' in html
    assert "A reserve is optional: your next tap on a case you haven't picked holds one." in html
    assert 'docket-prompt' not in html
    assert 'docket-rail-bar is-complete' in html


def test_complete_sheet_renders_the_filed_card_with_the_reserve(
        monkeypatch, client, member):
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(9)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games[:8])
    _file(client, games[8], backup='1')
    html = client.get('/docket/').data.decode()
    assert len(FILED_CARD.findall(html)) == 1
    assert 'Reserve held' in html
    assert 'A reserve is optional' not in html
    assert 'is-closed' not in html


def test_closed_sheet_renders_the_closed_card_and_no_forms(
        monkeypatch, client, member):
    """After the deadline the same card answers the question in its closed
    state; it carries no form, like everything else on a closed sheet."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    at(monkeypatch, '2026-09-06T18:00:00')          # 1 PM CT Sunday
    html = client.get('/docket/').data.decode()
    cards = FILED_CARD.findall(html)
    assert len(cards) == 1 and 'is-closed' in cards[0]
    assert 'Sheet closed' in html
    assert 'Your Week 1 sheet is on the record.' in html
    assert 'The docket closed Sunday 12:00 PM CT. Verdicts to follow.' in html
    assert 'data-docket-action="' not in html


# ── verdicts: how each pick did, as cases go final (DESIGN.md 7.3) ──────────

def _final(game, *, home, away):
    game.home_score = home
    game.away_score = away
    game.is_final = True


def test_decided_held_side_carries_the_verdict_and_final_score(
        monkeypatch, client, member):
    """The state 7.3 named and the sheet never rendered: once a case is final
    the held side wears a Win/Loss stamp and the case head prints the final
    score. All eight sides are home -3.5 (the _file default)."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT, home=f'Home {i}',
                       away=f'Away {i}') for i in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    _final(games[0], home=30, away=20)      # home covers -3.5 -> Win
    _final(games[1], home=20, away=30)      # home loses -> Loss
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')  # closed, Sunday 1 PM CT
    html = client.get('/docket/').data.decode()
    assert 'docket-verdict is-win' in html and '>Win<' in html
    assert 'docket-verdict is-loss' in html and '>Loss<' in html
    assert 'Final 20-30' in html            # away-home (win case)
    assert 'Final 30-20' in html            # away-home (loss case)


def test_verdict_uses_the_platform_semantic_layer_not_garnet(monkeypatch):
    """The 7.13 grammar reused (6.5: garnet means yours, never an outcome):
    Win is the success fill, Loss the danger fill, both bone; push/no-contest
    are hollow. No --game-* colour on the stamp."""
    win = _rule(r'\.docket-verdict\.is-win')
    loss = _rule(r'\.docket-verdict\.is-loss')
    assert 'var(--success)' in win and 'var(--bone)' in win
    assert 'var(--danger)' in loss and 'var(--bone)' in loss
    base = _rule(r'\.docket-verdict')
    assert '--game-' not in base and '--game-' not in win and '--game-' not in loss


def test_the_filed_card_and_rail_carry_the_running_record(
        monkeypatch, client, member):
    """Bolder: the record leads the standing card and the rail head, the same
    figure All Sheets and the ledger print, and the closed note stops
    promising verdicts once they are landing."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    _final(games[0], home=30, away=20)      # win
    _final(games[1], home=20, away=30)      # loss
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    html = client.get('/docket/').data.decode()
    assert 'docket-filed-record' in html and 'docket-rail-record' in html
    assert 'docket-record-w' in html and 'docket-record-l' in html
    # The standing card's note and the hero stop promising verdicts once the
    # live marks are landing (the next_step ask still refers to the pending
    # week grade, which genuinely follows: no ledger points before it).
    assert 'Cases score here as they finish.' in html
    assert 'The docket closed Sunday 12:00 PM CT. Verdicts to follow.' not in html
    assert 'The docket is closed. Verdicts are landing.' in html


def _filed_points(html):
    card = html[html.index('docket-filed-record'):]
    m = re.search(r'docket-sheet-points-fig">([\d.]+)</b> <span class="docket-sheet-points-unit">'
                  r'<span aria-hidden="true">([^<]+)</span>', card)
    return m.group(1), m.group(2)


def test_the_filed_card_carries_the_points_so_far(monkeypatch, client, member):
    """Beside the record, the week's points so far (Brad, 2026-12-09): the x2
    win counts 2, the loss 0, the number All Sheets prints on this row."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)   # x2 on games[0]
    _final(games[0], home=30, away=20)      # x2 win: 2.0
    _final(games[1], home=20, away=30)      # loss: 0
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    assert _filed_points(client.get('/docket/').data.decode()) == ('2.0', 'pts so far')
    sheets = client.get('/docket/sheets').data.decode()
    assert re.search(r'docket-sheet-points-fig">2\.0<', sheets)


def test_the_filed_card_reads_the_official_points_once_graded(
        monkeypatch, client, member):
    """Once the week grades the card prints the grade's figure, plain "pts"."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    _final(games[0], home=30, away=20)
    week.default_error_tenths = 0
    db.session.add(DocketWeekResult(
        user_id=member.id, week_id=week.id, points=2.5, wins=2,
        error_tenths=0, graded_at=datetime(2026, 9, 8, 4, 0)))
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    assert _filed_points(client.get('/docket/').data.decode()) == ('2.5', 'pts')


def test_the_filed_card_of_an_all_no_contest_week_reads_eight_pushes(
        monkeypatch, client, member):
    """Every scoring side a No Contest: the grade scores eight pushes, so the
    record says eight (Brad, 2026-12-17) beside the official figure, the
    same one All Sheets prints (PR #292 review)."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    for g in games:
        g.no_contest = True
    week.default_error_tenths = 0
    db.session.add(DocketWeekResult(
        user_id=member.id, week_id=week.id, points=4.5, wins=0,
        error_tenths=0, graded_at=datetime(2026, 9, 8, 4, 0)))
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    html = client.get('/docket/').data.decode()
    assert _filed_points(html) == ('4.5', 'pts')
    filed = html[html.index('docket-filed-record'):
                 html.index('docket-filed-facts')]
    assert re.findall(r'docket-record-[wlp]">(\d+)<', filed) == ['0', '0', '8']


def test_the_filed_card_survives_a_graded_week_with_no_standings(
        monkeypatch, client, member):
    """A week graded on an empty roster has no standings; a member whose
    sides then go final still gets My Sheet, the figure read live."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(8)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games)
    _final(games[0], home=30, away=20)      # x2 win: 2.0
    week.default_error_tenths = 0           # graded, no result rows
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    resp = client.get('/docket/')
    assert resp.status_code == 200
    assert _filed_points(resp.data.decode()) == ('2.0', 'pts so far')


def test_verdict_lands_case_by_case_before_the_deadline(
        monkeypatch, client, member):
    """As games are decided the sheet updates: a Thursday case that has gone
    final shows its verdict while the rest of the week is still open."""
    week = make_week(1)
    thu = make_game(week, kickoff=KICK_THU, home='Utah Utes',
                    away='Idaho Vandals')
    sat = [make_game(week, kickoff=KICK_SAT) for _ in range(7)]
    week.tiebreaker_game_id = sat[-1].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, thu)                      # Utah Utes -3.5
    for g in sat:
        _file(client, g)
    _final(thu, home=40, away=10)           # Utah covers -> Win
    db.session.commit()
    at(monkeypatch, '2026-09-04T02:00:00')  # after Thu kickoff, before Sunday
    html = client.get('/docket/').data.decode()
    # The rail carries every slot regardless of the day in view, so the
    # decided Thursday case updates the margin (verdict + running record)
    # while the rest of the week is still open (the day view is Saturday).
    assert 'docket-verdict is-win' in html
    assert 'docket-rail-record' in html
    assert 'Docket closes' in html          # still open, not closed
    # The case-row final score is on the Thursday tab; the rest is unlocked.
    thu_day = client.get('/docket/?day=2026-09-03').data.decode()
    assert 'Final 10-40' in thu_day


def test_the_reserve_never_carries_a_verdict(monkeypatch, client, member):
    """The reserve scores only on a substitution, so its decided case shows a
    final score but never a win or loss on My Sheet."""
    week = make_week(1)
    games = [make_game(week, kickoff=KICK_SAT) for _ in range(9)]
    week.tiebreaker_game_id = games[7].id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file_eight_with_x2_and_number(client, week, games[:8])
    _file(client, games[8], backup='1')     # the reserve
    _final(games[8], home=30, away=20)       # the reserve's case is final
    db.session.commit()
    at(monkeypatch, '2026-09-06T18:00:00')
    html = client.get('/docket/').data.decode()
    assert 'Final 20-30' in html             # the case is decided
    assert 'docket-verdict' not in html      # but the reserve gets no verdict


def test_the_filed_card_carries_no_form():
    """A refresh region that is only ever read: no mutation form may ride
    in it (the closed sheet's no-forms lock would otherwise be one include
    away from breaking)."""
    src = (Path(__file__).resolve().parent.parent / 'games' / 'docket'
           / 'templates' / 'docket' / '_sheet_standing.html').read_text()
    assert '<form' not in src and 'data-docket-action' not in src


def test_number_card_states_its_default_and_saves(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    week.tiebreaker_game_id = game.id
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    html = client.get('/docket/').data.decode()
    assert 'Save number' in html
    # The number card's button is 'Save number', never the old 'Record'
    # (the navbar's club link says Record, so read the page body only).
    assert '>Record<' not in html[html.index('<main'):]
    assert 'Your prediction' in html
    assert 'Skip it and the line stands in as your number.' in html
    client.post('/docket/tiebreaker',
                data={'prediction': '53.7', 'csrf_token': 'x'})
    html = client.get('/docket/').data.decode()
    assert 'Saved: 53.7. Change it until Sunday 12:00 PM CT.' in html


def test_rail_speaks_reserve_and_remove(monkeypatch, client, member):
    week = make_week(1)
    game = make_game(week, kickoff=KICK_SAT)
    db.session.commit()
    at(monkeypatch, IN_WEEK1)
    _file(client, game)
    html = client.get('/docket/').data.decode()
    assert '>Remove<' in html and '>Withdraw<' not in html
    assert '>Make this x2<' in html
    assert 'docket-slot-num-reserve' in html
    assert 'Held in reserve.' not in html


def test_drawer_controls_clear_the_touch_floor():
    assert re.search(r'min-height:\s*44px',
                     _rule(r'^\.docket-rail-drawer \.docket-slot-btn'))
    assert re.search(r'min-height:\s*44px', _rule(r'^\.docket-x2-btn'))
    notice = _rule(r'^\.docket-notice')
    m = re.search(r'(?<![-\w])bottom:\s*(\d+)px', notice)
    assert m and int(m.group(1)) >= 84
