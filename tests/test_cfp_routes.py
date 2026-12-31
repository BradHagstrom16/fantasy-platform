"""CFP Confidence Pool: pages, the join cutoff, privacy, and the admin desk."""
import re
from dataclasses import replace
from datetime import datetime

import pytest

from extensions import db
from games.cfp.models import CfpDraftPick, CfpEnrollment, CfpGame
from games.cfp.services.enrollment import get_enrollment
from games.cfp.services.lounge import (
    ROSTER_COUNT_FLOOR,
    build_lounge_context,
    cfp_lounge_state,
)
from games.cfp.services.rounds import ROUNDS
from games.cfp.services.sheet import save_sheet
from tests._cfp_fixtures import (
    FRIDAY_NIGHT,
    SUNDAY,
    THURSDAY,
    entries_for,
    login,
    make_first_round,
    make_game,
    make_member,
    set_now,
)


def form_for(entries):
    form = {}
    for (game_id, market), (side, rank) in entries.items():
        form[f'num_{game_id}-{market}'] = rank
        if side:
            form[f'side_{game_id}-{market}'] = side
    return form


def test_join_then_land_on_the_sheet(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    user = make_member('newbie', enrolled=False)
    login(client, user)
    assert b'join-current-name' in client.get('/cfp/join').data
    resp = client.post('/cfp/join')
    assert resp.headers['Location'].endswith('/cfp/')
    assert get_enrollment(user.id) is not None
    client.post('/cfp/join')
    assert db.session.query(CfpEnrollment).count() == 1


@pytest.mark.parametrize(('now', 'seated'), [
    ('2026-12-20T00:29:59', True), ('2026-12-20T00:30:00', False)])
def test_joining_closes_at_the_last_first_round_kickoff(
        app, client, monkeypatch, now, seated):
    set_now(monkeypatch, now)
    user = make_member('late', enrolled=False)
    login(client, user)
    client.post('/cfp/join')
    assert (get_enrollment(user.id) is not None) is seated


@pytest.mark.parametrize('path', ['/cfp/', '/cfp/standings'])
def test_interior_pages_need_an_entry(app, client, monkeypatch, path):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('outsider', enrolled=False))
    resp = client.get(path)
    assert resp.status_code == 302
    assert '/cfp/join' in resp.headers['Location']


def test_every_page_renders_before_the_lines_post(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('early', is_admin=True))
    for path in ('/cfp/', '/cfp/standings', '/cfp/rules', '/cfp/admin/',
                 '/cfp/admin/payments'):
        assert client.get(path).status_code == 200, path
    assert client.get('/cfp/?round=1').status_code == 404


def test_rules_are_public(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    body = client.get('/cfp/rules').get_data(as_text=True)
    assert '172 points' in body
    assert '65% to first, 25% to second, 10% to third.' in re.sub(r'\s+', ' ', body)


def test_save_round_trip(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('saver'))
    games = make_first_round()
    page = client.get('/cfp/').get_data(as_text=True)
    assert page.count('<select class="cfp-num-select"') == 8
    assert 'Nothing is saved yet' in page
    resp = client.post('/cfp/sheet/1', data=form_for(entries_for(games)),
                       follow_redirects=True)
    body = resp.get_data(as_text=True)
    assert 'Sheet saved' in body
    assert body.count(' checked>') == 8


def test_a_refused_sheet_comes_back_as_the_member_left_it(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('clasher'))
    games = make_first_round()
    entries = entries_for(games, ranks=[8, 8, 6, 5, 4, 3, 2, 1])
    resp = client.post('/cfp/sheet/1', data=form_for(entries))
    body = resp.get_data(as_text=True)
    assert resp.status_code == 409
    assert 'Two picks have the same points.' in body
    assert body.count('<option value="8" selected>') == 2
    assert body.count(' checked>') == 8


def test_a_number_python_cannot_read_is_refused_not_a_crash(app, client, monkeypatch):
    """'²'.isdigit() is True and int('²') raises."""
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('superscript'))
    games = make_first_round()
    entries = entries_for(games, ranks=['²', 7, 6, 5, 4, 3, 2, 1])
    resp = client.post('/cfp/sheet/1', data=form_for(entries))
    assert resp.status_code == 409
    assert 'needs its own points' in resp.get_data(as_text=True)


def test_a_locked_row_has_no_controls(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    user = make_member('locked')
    login(client, user)
    games = make_first_round()
    save_sheet(user.id, 1, entries_for(games))
    set_now(monkeypatch, FRIDAY_NIGHT)
    page = client.get('/cfp/').get_data(as_text=True)
    assert f'num_{games[0].id}-spread' not in page
    assert page.count('<select class="cfp-num-select"') == 6
    set_now(monkeypatch, SUNDAY)
    page = client.get('/cfp/').get_data(as_text=True)
    assert 'Save Sheet' not in page


def test_nobody_sees_a_pick_before_its_kickoff(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    rival = make_member('rival')
    login(client, make_member('snoop'))
    games = make_first_round()
    save_sheet(rival.id, 1, entries_for(games))
    page = client.get('/cfp/standings').get_data(as_text=True)
    assert 'sealed until' in page
    assert 'BYU Cougars' not in page
    set_now(monkeypatch, FRIDAY_NIGHT)
    page = client.get('/cfp/standings').get_data(as_text=True)
    assert 'BYU Cougars +6.5' in page
    for hidden in ('Tennessee', 'Texas', 'Miami'):
        assert hidden not in page


def test_a_members_line_opens_on_their_picks(app, client, monkeypatch):
    """The leaderboard folds open per member. Before a kickoff the viewer's
    own line shows their own sheet and nobody else's; after it, everyone's
    picks on that game show and the rest are counted, never named."""
    set_now(monkeypatch, THURSDAY)
    rival = make_member('rival')
    me = make_member('me')
    login(client, me)
    games = make_first_round()
    save_sheet(me.id, 1, entries_for(games))
    save_sheet(rival.id, 1, entries_for(games, side=('away', 'under')))
    page = client.get('/cfp/standings').get_data(as_text=True)
    assert page.count('<details class="cfp-lb-row') == 2
    assert 'Tennessee Volunteers -7.5' in page          # my own, sealed
    assert 'Only you can see a pick until its game kicks off.' in page
    assert 'Iowa Hawkeyes +7.5' not in page              # the rival's, sealed
    assert 'Indiana Hoosiers -6.5' not in page

    set_now(monkeypatch, FRIDAY_NIGHT)
    page = client.get('/cfp/standings').get_data(as_text=True)
    assert 'Indiana Hoosiers -6.5' in page               # the rival's, revealed
    assert 'Iowa Hawkeyes +7.5' not in page
    assert 'The other 6 picks show as their games kick off.' in page
    assert '<details class="cfp-reveal" open>' in page


def test_a_game_nobody_picked_is_not_called_sealed(app, client, monkeypatch):
    """Sealed is read off the kickoff, not off revealed rows: with no sheets
    and every game kicked off, nothing is sealed."""
    set_now(monkeypatch, SUNDAY)
    make_member('rival')
    login(client, make_member('me'))
    make_first_round()
    page = client.get('/cfp/standings').get_data(as_text=True)
    assert 'sealed until' not in page
    assert 'No sheet saved this round.' in page
    assert 'Nobody has a pick on the games played so far.' in page


def _page(client, path):
    return re.sub(r'\s+', ' ', client.get(path).get_data(as_text=True))


def test_the_sheet_says_which_end_is_which(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('reader'))
    games = make_first_round()
    page = _page(client, '/cfp/')
    how = ('Put <strong>8 points</strong> on the pick you trust most and '
           '<strong>1</strong> on the one you trust least.')
    assert how in page
    assert 'Your picks start in kickoff order, so move your surest ones up.' in page
    assert 'aria-label="Points on Iowa Hawkeyes at Tennessee Volunteers, spread"' in page
    assert page.count('data-unit aria-hidden="true">point</span>') == 1    # the 1

    # Saving says both ends back, and the order is the member's from then on.
    page = re.sub(r'\s+', ' ', client.post(
        '/cfp/sheet/1', data=form_for(entries_for(games)),
        follow_redirects=True).get_data(as_text=True))
    assert ('Sheet saved. Most points: BYU Cougars +6.5 (8). Fewest: Over 50.5 (1). '
            'You can change any pick until its game kicks off.') in page
    assert how in page and 'kickoff order' not in page

    # Nothing left to set: the finished sheet gives no instruction.
    set_now(monkeypatch, SUNDAY)
    page = _page(client, '/cfp/')
    assert 'trust most' not in page and '8 picks, 36 points in all.' in page


def test_a_save_with_an_end_open_says_no_ends(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('halfway'))
    games = make_first_round()
    entries = entries_for(games)
    entries[games[0].id, 'spread'] = (None, '8')
    page = re.sub(r'\s+', ' ', client.post(
        '/cfp/sheet/1', data=form_for(entries),
        follow_redirects=True).get_data(as_text=True))
    assert 'Saved, with 1 pick still open.' in page and 'Most points:' not in page


def test_a_later_round_shows_points_and_posts_the_rung(app, client, monkeypatch):
    """The doubling is done for the member: a locked and an open row both show
    what they pay, on the sheet and in the standings (ADR-087)."""
    set_now(monkeypatch, '2026-12-30T12:00:00')
    user = make_member('viewer')
    login(client, user)
    early = make_game('ev-1', round_number=2, kickoff=datetime(2026, 12, 31, 0, 30))
    late = make_game('ev-2', round_number=2, kickoff=datetime(2027, 1, 1, 17, 0))
    save_sheet(user.id, 2, entries_for([early, late]))
    page = _page(client, '/cfp/')
    assert '<option value="4" selected>8</option>' in page

    set_now(monkeypatch, '2026-12-31T02:00:00')
    page = _page(client, '/cfp/')
    assert 'data-rung="4"' in page and '<span class="cfp-num-fixed">8</span>' in page
    assert 'Put <strong>4 points</strong> on the open pick you trust most' in page
    board = _page(client, '/cfp/standings')
    assert '<span class="cfp-line-num">8<span class="cfp-num-unit"> pts</span>' in board
    assert '<span class="cfp-pick-num">8<span class="cfp-num-unit"> pts</span>' in board
    assert 'pts left' in board and 'still to play' not in board.lower()


@pytest.mark.parametrize('path', ['/', '/cfp/', '/cfp/rules', '/cfp/join'])
@pytest.mark.parametrize('enrolled', [True, False])
def test_no_page_asks_a_member_to_rank(app, client, monkeypatch, path, enrolled):
    """To rank is to put a 1 on the best, the opposite of this pool. Standings
    alone keep the word, for a place. Nor does a page say the points double:
    the top pick pays 16 in the quarterfinals, the semifinals and the final."""
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('reader', enrolled=enrolled))
    make_first_round()
    page = client.get(path, follow_redirects=True).get_data(as_text=True)
    if path == '/':
        page = re.search(r'<section class="hl-panel hl-panel--cfp".*?</section>',
                         page, re.S).group(0)
    words = re.sub(r'<(script|style).*?</\1>|<[^>]+>', ' ', page, flags=re.S)
    assert not re.search(r'\b(rank(s|ed|ing)?|points double|pay more each round)\b', words, re.I)


def test_after_the_first_round_a_pick_pays_up_to_16(app, client, monkeypatch):
    """The pages say this one figure in words, so it has to hold for every round."""
    assert {r.top_points for r in ROUNDS.values() if r.number > 1} == {16}
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('newcomer', enrolled=False))
    page = _page(client, '/cfp/join')
    assert 'After the first round, a pick pays up to 16 points.' in page
    assert 'is worth 1, 2, 4, then 8 points as the rounds go on.' in page


def test_settle_the_tab_shows_until_paid(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    app.config.update(PAYMENT_VENMO_HANDLE='commish', PAYMENT_ZELLE_PHONE='2125550123')
    user = make_member('owes')
    login(client, user)
    assert b'Pay $10 on Venmo' in client.get('/cfp/').data
    get_enrollment(user.id).has_paid = True
    db.session.commit()
    assert b'on Venmo' not in client.get('/cfp/').data


# --- The admin desk ---------------------------------------------------------

def test_the_desk_is_admin_only(app, client, monkeypatch):
    set_now(monkeypatch, SUNDAY)
    game_id = make_game().id
    login(client, make_member('member'))
    for method, path in (('get', '/cfp/admin/'), ('get', '/cfp/admin/payments'),
                         ('post', f'/cfp/admin/game/{game_id}'),
                         ('post', '/cfp/admin/update-payment/1')):
        assert getattr(client, method)(path).status_code == 302, path
    assert db.session.get(CfpGame, game_id).is_final is False


def test_platform_admin_passes_without_an_entry(app, client, monkeypatch):
    set_now(monkeypatch, SUNDAY)
    login(client, make_member('boss', enrolled=False, platform_admin=True))
    assert client.get('/cfp/admin/').status_code == 200


def _owed_rows(client):
    page = client.get('/cfp/admin/').get_data(as_text=True)
    rows = re.findall(r'<li class="cfp-owed-row">(.*?)</li>', page, re.S)
    return page, [' '.join(re.sub(r'<[^>]+>', ' ', row).split()) for row in rows]


def test_the_desk_names_who_still_owes_picks(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    games = make_first_round()
    boss = make_member('boss', enrolled=False, platform_admin=True)
    done, partial, nosheet = (make_member(n) for n in ('done', 'partial', 'absent'))
    nosheet.phone = '(212) 555-0123'
    db.session.commit()
    save_sheet(done.id, 1, entries_for(games))
    entries = entries_for(games)
    entries[games[3].id, 'total'] = ('', entries[games[3].id, 'total'][1])
    save_sheet(partial.id, 1, entries)
    login(client, boss)

    page, rows = _owed_rows(client)
    assert '2 of 3 members have a pick open in the First Round.' in page
    # Open on the next game to lock comes first, whatever the name.
    assert rows == [
        'Absent No sheet saved Text (212) 555-0123',
        'Partial Sheet saved, 1 pick open Texas Tech Red Raiders at Miami Hurricanes: '
        'total No phone. Email partial@example.com']
    assert 'href="sms:+12125550123"' in page
    assert 'Next to lock: Indiana Hoosiers at BYU Cougars' in page

    # A game that has kicked off can't be saved any more, so it is not chased.
    set_now(monkeypatch, FRIDAY_NIGHT)
    assert 'Next to lock: Iowa Hawkeyes at Tennessee Volunteers' in _owed_rows(client)[0]
    set_now(monkeypatch, SUNDAY)
    page, rows = _owed_rows(client)
    assert rows == [] and 'Who Still Owes Picks' not in page


def test_the_desk_says_when_every_pick_is_in(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    games = make_first_round()
    member = make_member('done', is_admin=True)
    save_sheet(member.id, 1, entries_for(games))
    login(client, member)
    page, rows = _owed_rows(client)
    assert rows == [] and 'Every pick is in for the First Round games' in page


def test_the_desk_tells_an_unsaved_draft_from_no_sheet(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    make_first_round()
    member = make_member('drafter', is_admin=True)
    db.session.add(CfpDraftPick(
        user_id=member.id, season_year=2026, round_number=1, slot=0,
        market='total', choice='over', line=48.5, rank=1))
    db.session.commit()
    login(client, member)
    _page_text, rows = _owed_rows(client)
    assert len(rows) == 1 and 'Made a draft but never saved it' in rows[0]


def test_rulings(app, client, monkeypatch):
    set_now(monkeypatch, SUNDAY)
    game_id = make_game().id
    login(client, make_member('clerk', is_admin=True))

    def rule(**data):
        assert client.post(f'/cfp/admin/game/{game_id}', data=data).status_code == 302
        db.session.expire_all()
        g = db.session.get(CfpGame, game_id)
        return (g.away_score, g.home_score, g.is_final, g.no_contest, g.nc_reason)

    untouched = (None, None, False, False, None)
    assert rule(action='score', away_score='20', home_score='') == untouched
    assert rule(action='no_contest', reason=' ') == untouched
    assert rule(action='bogus') == untouched
    assert rule(action='score', away_score='20', home_score='24') == (20, 24, True, False, None)
    assert rule(action='no_contest', reason='Never finished') == (
        20, 24, True, True, 'Never finished')
    assert rule(action='clear') == untouched


def test_no_final_before_kickoff(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    game_id = make_game().id
    login(client, make_member('eager', is_admin=True))
    client.post(f'/cfp/admin/game/{game_id}',
                data={'action': 'score', 'away_score': '1', 'home_score': '0'})
    assert db.session.get(CfpGame, game_id).is_final is False


def test_move_a_kickoff(app, client, monkeypatch):
    """The lock, the reveal and the reminder all follow the one column."""
    set_now(monkeypatch, THURSDAY)
    game = make_game()                       # Fri Dec 18, 7:00 PM CT
    game.last_reminder_tier = '24h'
    db.session.commit()
    game_id, posted = game.id, game.kickoff
    login(client, make_member('clerk', is_admin=True))
    page = client.get('/cfp/admin/').get_data(as_text=True)
    assert 'Move Kickoff' in page and 'value="2026-12-18T19:00"' in page

    def move(when):
        resp = client.post(f'/cfp/admin/game/{game_id}', follow_redirects=True,
                           data={'action': 'move', 'kickoff': when})
        db.session.expire_all()
        return db.session.get(CfpGame, game_id), resp.get_data(as_text=True)

    for refused, says in (('', 'Enter the new kickoff'), ('soon', 'Enter the new kickoff'),
                          ('2026-12-17T19:00', 'already passed'),
                          ('2026-12-18T19:00', 'already set to that time')):
        game, body = move(refused)
        assert game.kickoff == posted and says in body, refused
        assert game.last_reminder_tier == '24h'

    game, body = move('2026-12-18T12:00')    # earlier
    assert game.kickoff == datetime(2026, 12, 18, 18, 0)
    assert game.last_reminder_tier is None   # the new time earns its own reminder
    assert 'now kicks off Friday, Dec 18 · 12:00 PM CT' in body
    game, _body = move('2026-12-21T19:00')   # later
    assert game.kickoff == datetime(2026, 12, 22, 1, 0)


@pytest.mark.parametrize('state', ['kicked off', 'ruled'])
def test_a_locked_or_settled_game_never_moves(app, client, monkeypatch, state):
    """Once a game has kicked off its picks are public, so it can't reopen."""
    set_now(monkeypatch, FRIDAY_NIGHT if state == 'kicked off' else THURSDAY)
    game = make_game()
    if state == 'ruled':
        game.no_contest, game.nc_reason = True, 'Called off'
        db.session.commit()
    game_id, posted = game.id, game.kickoff
    login(client, make_member('clerk', is_admin=True))
    assert 'Move Kickoff' not in client.get('/cfp/admin/').get_data(as_text=True)
    client.post(f'/cfp/admin/game/{game_id}',
                data={'action': 'move', 'kickoff': '2026-12-21T19:00'})
    db.session.expire_all()
    assert db.session.get(CfpGame, game_id).kickoff == posted


def test_mark_paid(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    admin = make_member('treasurer', is_admin=True)
    login(client, admin)
    url = f'/cfp/admin/update-payment/{admin.id}'
    assert client.post(url, json={'has_paid': 'yes'}).status_code == 400
    assert client.post(url, json={'has_paid': True}).get_json()['success'] is True
    db.session.expire_all()
    assert get_enrollment(admin.id).has_paid is True
    assert client.post('/cfp/admin/update-payment/9999',
                       json={'has_paid': True}).status_code == 404


# --- The lounge panel -------------------------------------------------------

def test_the_lounge_floor_matches_the_other_games():
    from games.cfb.services.lounge import ROSTER_COUNT_FLOOR as cfb
    from games.docket.services.lounge import ROSTER_COUNT_FLOOR as docket
    assert ROSTER_COUNT_FLOOR == cfb == docket == 6


def test_lounge_states(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, THURSDAY)
        assert cfp_lounge_state() == 'pre'
        make_first_round()
        assert cfp_lounge_state() == 'live'
        title = make_game('ev-title', round_number=4)
        assert cfp_lounge_state() == 'live'
        # Ruled No Contest early: its picks stay open until the kickoff.
        title.no_contest, title.nc_reason = True, 'Called off'
        db.session.commit()
        assert cfp_lounge_state() == 'live'
        set_now(monkeypatch, title.kickoff.isoformat())
        assert cfp_lounge_state() == 'post'
        title.no_contest, title.nc_reason = False, None
        db.session.commit()
        assert cfp_lounge_state() == 'live'
        title.home_score, title.away_score, title.is_final = 1, 2, True
        db.session.commit()
        assert cfp_lounge_state() == 'post'


def test_the_panel_before_the_lines_names_the_round_from_the_catalogue(
        app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    login(client, make_member('viewer'))
    assert '◇ First Round, December 18' in client.get('/').get_data(as_text=True)
    monkeypatch.setitem(ROUNDS, 1, replace(ROUNDS[1], name='Opening Round'))
    assert '◇ Opening Round, December 18' in client.get('/').get_data(as_text=True)


def test_the_panel_tells_the_member_where_they_stand(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    user = make_member('viewer')
    login(client, user)

    def panel():
        body = client.get('/').get_data(as_text=True)
        return re.search(r'<section class="hl-panel hl-panel--cfp".*?</section>',
                         body, re.S).group(0)

    assert 'Eight picks. Most points on your surest.' in panel()
    games = make_first_round()
    assert 'Your sheet is blank.' in panel()
    entries = entries_for(games)
    entries[games[0].id, 'spread'] = (None, '8')
    save_sheet(user.id, 1, entries)
    assert '1 pick still open.' in panel()
    save_sheet(user.id, 1, entries_for(games))
    assert 'Your sheet is full.' in panel()
    set_now(monkeypatch, SUNDAY)
    games[0].home_score, games[0].away_score, games[0].is_final = 30, 0, True
    db.session.commit()
    html = panel()
    assert 'is-win' in html and 'is-live' in html
    assert 'The Standings' in html


def _cfp_panel(client):
    body = client.get('/').get_data(as_text=True)
    return re.search(r'<section class="hl-panel hl-panel--cfp".*?</section>',
                     body, re.S).group(0)


def _slip(html, rank):
    start = html.index(f'<div class="hl-slip" id="hl-slip-cfp-{rank}" hidden>')
    return ' '.join(html[start:html.index('</div>\n', html.index('hl-slip-points', start))].split())


def test_the_board_is_a_ladder_that_reads_back_each_pick(app, client, monkeypatch):
    """Every tile is a slip button standing as tall as its number, with the
    points it pays under it; once a pick settles, the round's points and
    record take the sentence's place."""
    set_now(monkeypatch, THURSDAY)
    user = make_member('viewer')
    login(client, user)
    games = make_first_round()
    save_sheet(user.id, 1, entries_for(games))
    set_now(monkeypatch, SUNDAY)
    # BYU (+6.5 at home) wins 30-0: the spread on 8 wins, the over on 7 loses.
    games[0].home_score, games[0].away_score, games[0].is_final = 30, 0, True
    db.session.commit()
    html = _cfp_panel(client)

    assert ('<button type="button" class="hl-tile is-win" style="--rung: 1.000" inert '
            'data-slip="hl-slip-cfp-8" aria-label="8, W: BYU Cougars +6.5. Won, 8 points">'
            'W<span class="hl-tile-worth">8</span></button>') in html
    assert 'class="hl-tile is-loss" style="--rung: 0.875"' in html
    assert 'class="hl-tile is-live" style="--rung: 0.125"' in html
    assert _slip(html, 8) == (
        '<div class="hl-slip" id="hl-slip-cfp-8" hidden> <div class="hl-slip-head"> '
        '<span class="hl-slip-pick">BYU Cougars&nbsp;+6.5</span> '
        '<span class="hl-slip-state">Final 0-30</span> </div> '
        '<div class="hl-slip-case">Indiana Hoosiers at BYU Cougars</div> '
        '<div class="hl-slip-points">Won, 8 points')
    assert 'Over&nbsp;48.5' in _slip(html, 7) and 'Lost, 0 points' in _slip(html, 7)
    assert 'Worth 1 point' in _slip(html, 1)

    # The points and the record replace "Every game has kicked off."
    assert '◇ First Round &middot; 1-1' in html
    assert 'aria-label="8 of 36 points"' in html
    assert 'Every game has kicked off.' not in html
    assert '<span class="num">6</span> to play' in html
    assert '<span class="num">21</span> points still live' in html
    assert html.count('js/hl-board.js') == 1


def test_an_open_pick_still_opens_its_slip(app, client, monkeypatch):
    set_now(monkeypatch, THURSDAY)
    user = make_member('viewer')
    login(client, user)
    games = make_first_round()
    entries = entries_for(games)
    entries[games[0].id, 'spread'] = (None, '8')
    save_sheet(user.id, 1, entries)
    html = _cfp_panel(client)
    assert 'class="hl-tile is-open" style="--rung: 1.000" inert data-slip="hl-slip-cfp-8"' in html
    slip = _slip(html, 8)
    assert 'No pick on the&nbsp;spread' in slip
    assert 'Locks Fri 7:00 PM CT' in slip and 'Worth 8 points' in slip
    assert 'class="hl-tile is-held"' in html
    # Nothing has settled: the sentence stays and there is no points numeral.
    assert '1 pick still open.' in html and 'hl-points' not in html


def test_a_later_round_pays_its_multiplier_under_the_tile(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, THURSDAY)
        user = make_member('viewer')
        make_first_round()
        game = make_game('ev-qf', round_number=2, kickoff=datetime(2026, 12, 31, 1, 0))
        save_sheet(user.id, 2, entries_for([game], ranks=[2, 1]))
        tiles = build_lounge_context(user, 'live')['sheet']['tiles']
        assert [(t['rank'], t['worth'], t['points_line']) for t in tiles] == [
            (2, 4, 'Worth 4 points'), (1, 2, 'Worth 2 points')]


def test_no_leaderboard_before_a_pick_settles(app, monkeypatch):
    with app.app_context():
        set_now(monkeypatch, THURSDAY)
        user = make_member('viewer')
        make_first_round()
        assert build_lounge_context(user, 'live')['leaderboard'] is None
