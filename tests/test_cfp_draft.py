"""CFP Confidence Pool: the quarterfinals draft (ADR-085). Picks on the early
lines, which never count until the member saves them at the final ones."""
import re
from datetime import datetime, timedelta

import pytest
from flask import g
from sqlalchemy import func, select

from extensions import db
from games.cfp.models import (
    CfpDraftPick,
    CfpPick,
    CfpPreviewLine,
    CfpSheetReceipt,
)
from games.cfp.services.draft import save_draft
from games.cfp.services.lounge import build_lounge_context
from games.cfp.services.rounds import matchup_slots
from games.cfp.services.sheet import has_sheet, sheet_rows
from games.cfp.services.standings import standings
from tests._cfp_fixtures import login, make_game, make_member, set_now
from tests.test_cfp_autopilot import DEC_29, morning, pool, posted  # noqa: F401
from tests.test_cfp_feed import (
    IRISH,
    QUARTERFINALS,
    UTAH,
    docket_board,
    live_odds,  # noqa: F401 (fixture)
)
from tests.test_cfp_reminders import FIESTA, TWO_HOURS, fire

DEC_23 = '2026-12-23T15:00:00'
MIAMI = 'Miami Hurricanes'
TENNESSEE = 'Tennessee Volunteers'
TOO_LATE = 'If a game kicks off first, its picks score 0, even if you drafted them.'


def slot_of(*teams):
    return next(i for i, (one, other) in enumerate(matchup_slots(2))
                if one | other >= set(teams))


@pytest.fixture
def early(app, pool, monkeypatch):  # noqa: F811
    """The pool on Dec 23: every quarterfinal at -3.5 and 47.5."""
    set_now(monkeypatch, DEC_23)
    lines = [CfpPreviewLine(
        season_year=2026, round_number=2, slot=slot_of(away, home),
        home_team=home, away_team=away, kickoff=kickoff,
        home_spread=-3.5, total_points=47.5, refreshed_at=datetime(2026, 12, 23, 13, 30))
        for away, home, kickoff in QUARTERFINALS]
    db.session.add_all(lines)
    db.session.commit()
    return lines


def text(response):
    return re.sub(r'\s+', ' ', response.get_data(as_text=True))


def form(lines, *, sides=None, ranks=None):
    """A whole ladder: home and over on everything, 8 down to 1, unless told."""
    data = {}
    keys = [(line, market) for line in lines for market in ('spread', 'total')]
    for i, (line, market) in enumerate(keys):
        data[f'num_{line.id}-{market}'] = str((ranks or range(8, 0, -1))[i])
        side = (sides or {}).get((line.id, market), 'home' if market == 'spread' else 'over')
        if isinstance(line, CfpPreviewLine):     # a draft posts the team's name
            side = {'home': line.home_team, 'away': line.away_team}.get(side, side)
        if side:
            data[f'side_{line.id}-{market}'] = side
    return data


def drafter(client, lines, name='drafter', **kw):
    user = make_member(name)
    login(client, user)
    response = client.post('/cfp/draft', data=form(lines, **kw), follow_redirects=True)
    assert 'Draft saved' in text(response)
    return user


def count(model):
    return db.session.scalar(select(func.count()).select_from(model))


def post_round(monkeypatch, now=DEC_29, **lines):
    """The real round, at ``lines`` by home team or the early ones."""
    set_now(monkeypatch, now)
    return [make_game(f'ev-q{i}', round_number=2, away=away, home=home, kickoff=kickoff,
                      **dict(zip(('home_spread', 'total'),
                                 lines.get(home.split()[0], (-3.5, 47.5)), strict=True)))
            for i, (away, home, kickoff) in enumerate(QUARTERFINALS)]


def as_shown(page):
    """The ladder's open rows: {(matchup's away team, kind): (number, side)}."""
    rows = {}
    for row in re.findall(r'<li class="cfp-row.*?</li>', page):
        kind = re.search(r'<span class="cfp-when">(?:Early )?(\w+)', row).group(1).lower()
        away = re.search(r'<legend class="cfp-case">(.*?) at ', row).group(1)
        side = re.search(r'value="([^"]+)" checked', row)
        rows[away, kind] = (int(re.search(r'value="(\d)" selected', row).group(1)),
                            side.group(1) if side else None)
    return rows


# --- What the draft page says -------------------------------------------------

def test_the_draft_says_the_lines_change_everywhere_it_matters(client, early):
    login(client, make_member('reader'))
    sheet = text(client.get('/cfp/'))
    assert 'Start Your Draft' in sheet and 'href="/cfp/draft"' in sheet

    page = text(client.get('/cfp/draft'))
    assert 'This is a draft, and it does not count yet.' in page
    assert 'These lines change Tuesday, Dec 29' in page
    assert ('press Save Sheet before the first game kicks off, Wednesday, Dec 30 at '
            '6:30 PM CT.') in page
    assert ('If a game kicks off before you save your sheet, its picks score 0, even if '
            'you drafted them.') in page
    assert '<span class="cfp-savebar-warning">Lines change Tue, Dec 29</span>' in page
    assert page.count('Early spread ·') == page.count('Early total ·') == 4
    assert 'Save Draft' in page and 'Save Sheet</button>' not in page
    assert '0 of 8 picks drafted' in page
    assert 'Early lines as of Wed, Dec 23 at 7:30 AM CT.' in page


def test_the_draft_says_which_end_is_which(client, early):
    """ADR-087: members ranked this page upside down. It asked them to rank,
    showed 8 to 1, and never said which end paid."""
    user = make_member('reader')
    login(client, user)
    page = text(client.get('/cfp/draft'))
    assert ('Put <strong>16 points</strong> on the pick you trust most and '
            '<strong>2</strong> on the one you trust least.') in page
    assert 'Your picks start in kickoff order' in page
    assert 'Surest pick on top' in page
    # The control shows what the pick pays and still posts its rung.
    assert page.count('<option value="8" selected>16</option>') == 1
    assert page.count('<option value="1" selected>2</option>') == 1
    assert page.count('data-unit aria-hidden="true">points</span>') == 8

    client.post('/cfp/draft', data=form(early))
    assert 'kickoff order' not in text(client.get('/cfp/draft'))


def test_a_late_round_stops_naming_the_day(client, early, monkeypatch):
    set_now(monkeypatch, '2026-12-30T07:00:00')
    login(client, make_member('reader'))
    page = text(client.get('/cfp/draft'))
    assert 'These lines will change' in page and 'running late' in page
    assert 'Dec 29' not in page
    response = client.post('/cfp/draft', data=form(early), follow_redirects=True)
    assert 'Once the final lines post, come back to check' in text(response)


# --- Saving one ---------------------------------------------------------------

def test_a_draft_is_kept_and_counts_for_nothing(client, early):
    user = drafter(client, early, ranks=[1, 8, 2, 7, 3, 6, 4, 5],
                   sides={(early[0].id, 'spread'): 'away'})
    page = text(client.get('/cfp/draft'))
    assert as_shown(page)[MIAMI, 'spread'] == (1, MIAMI)
    assert as_shown(page)[MIAMI, 'total'] == (8, 'over')
    assert 'Edit Your Draft' in text(client.get('/cfp/'))

    drafted = db.session.scalar(select(CfpDraftPick).filter_by(rank=1))
    assert (drafted.choice, drafted.line) == (MIAMI, 3.5)
    assert (count(CfpPick), count(CfpSheetReceipt)) == (0, 0)
    assert posted(2) == [] and not has_sheet(user.id, 2)
    assert client.get('/cfp/?round=2').status_code == 404


def test_the_flash_names_the_day(client, early):
    login(client, make_member('reader'))
    page = text(client.post('/cfp/draft', data=form(early), follow_redirects=True))
    said = re.search(r'Draft saved\. Most points: (.+?) \(16\)\. Fewest: (.+?) \(2\)\. '
                     r'This draft does not count yet\. Come back Tuesday, Dec 29 to check the final '
                     r'lines, and save your sheet before the first game kicks off, Wednesday, '
                     r'Dec 30 at 6:30 PM CT\.', page)
    assert said and said.group(1).startswith(UTAH) and said.group(2).startswith('Over ')


def test_a_second_save_replaces_the_first(client, early):
    drafter(client, early)
    response = client.post('/cfp/draft', follow_redirects=True, data=form(
        early, ranks=range(1, 9), sides={(early[0].id, 'spread'): None}))
    page = text(response)
    assert 'Draft saved, with 1 pick still open.' in page
    assert count(CfpDraftPick) == 8
    assert as_shown(page)[MIAMI, 'spread'] == (1, None)


@pytest.mark.parametrize(('change', 'says'), [
    ({'num': '7'}, 'Two picks have the same points.'),
    ({'num': '9'}, 'Every pick needs its own points.'),
    ({'num': None}, 'That draft is missing a pick.'),
    ({'side': 'over'}, 'That side is not on this board.'),
    ({'side': 'home'}, 'That side is not on this board.'),
    ({'side': 'Texas Tech Red Raiders'}, 'That side is not on this board.'),
])
def test_a_bad_draft_is_refused_and_nothing_is_kept(client, early, change, says):
    login(client, make_member('reader'))
    data = form(early)
    for field, value in change.items():
        data[f'{field}_{early[0].id}-spread'] = value
    response = client.post(
        '/cfp/draft', data={k: v for k, v in data.items() if v is not None})
    assert response.status_code == 409
    assert says in text(response)
    assert count(CfpDraftPick) == 0


def test_a_swap_while_the_page_is_open_keeps_the_team(client, early):
    """The morning run can swap home and away under an open form."""
    data = form(early)     # Utah, at home when the page loaded
    early[0].home_team, early[0].away_team = MIAMI, UTAH
    early[0].home_spread = 4.0
    db.session.commit()
    login(client, make_member('reader'))
    client.post('/cfp/draft', data=data)
    drafted = db.session.scalar(select(CfpDraftPick).filter_by(rank=8))
    assert (drafted.choice, drafted.line) == (UTAH, -4.0)


def test_the_round_posting_mid_save_is_not_an_error(client, early, monkeypatch):
    """The import lands after the board is read: the draft saves, and the
    member goes on to a sheet filled in from it."""
    login(client, make_member('reader'))

    def save_then_post(*args):
        save_draft(*args)
        post_round(monkeypatch)
    monkeypatch.setattr('games.cfp.routes.save_draft', save_then_post)
    response = client.post('/cfp/draft', data=form(early), follow_redirects=True)
    assert response.status_code == 200
    assert 'Draft saved.' in text(response) and 'Your draft is not saved yet' in text(response)


def test_only_members_draft(client, early):
    login(client, make_member('outsider', enrolled=False))
    assert '/cfp/join' in client.post('/cfp/draft', data=form(early)).location
    assert count(CfpDraftPick) == 0


@pytest.mark.parametrize('gap', ['spread', 'total', 'game', 'kickoff'])
def test_a_gap_in_the_early_board_leaves_it_to_read_only(
        client, early, monkeypatch, gap):
    data = form(early)
    if gap == 'spread':
        early[0].home_spread = None
    elif gap == 'total':
        early[0].total_points = None
    elif gap == 'game':
        db.session.delete(early[0])
    else:
        set_now(monkeypatch, FIESTA.isoformat())
    db.session.commit()
    login(client, make_member('reader'))
    page = text(client.get('/cfp/'))
    assert 'Quarterfinals preview' in page and 'Your Draft' not in page
    assert client.get('/cfp/draft').location == '/cfp/'
    response = client.post('/cfp/draft', data=data, follow_redirects=True)
    assert 'was not saved' in text(response)
    assert count(CfpDraftPick) == 0


# --- The round posts ----------------------------------------------------------

def test_the_round_still_posts_and_tells_a_drafter_to_save(
        app, client, early, monkeypatch):
    drafter(client, early)
    set_now(monkeypatch, DEC_29)
    docket_board(*QUARTERFINALS, home_spread=-6.5, total=47.5)
    result, sent, _pushes, _ = morning(app)
    assert result.exit_code == 0, result.output
    assert len(posted(2)) == 4 and len(sent) == 3
    says = 'it does not count until you save it'
    letters = {m['to'].split('@')[0]: re.sub(r'\s+', ' ', m['plain']) for m in sent}
    assert says in letters['drafter'] and TOO_LATE in letters['drafter']
    assert 'starts with a new sheet' not in letters['drafter']
    assert says not in letters['owes'] and 'starts with a new sheet' in letters['owes']


def test_the_sheet_opens_filled_in_and_marks_what_moved(client, early, monkeypatch):
    user = drafter(client, early, ranks=[1, 8, 2, 7, 3, 6, 4, 5],
                   sides={(early[0].id, 'spread'): 'away'})
    post_round(monkeypatch, Utah=(2.5, 47.5), Notre=(-3.5, 51.0))
    page = text(client.get('/cfp/'))
    assert 'Your draft is not saved yet' in page
    assert '2 of your picks have a new line' in page
    assert 'press Save Sheet before Wednesday, Dec 30 at 6:30 PM CT.' in page
    assert f'Until you save, nothing here counts. {TOO_LATE}' in page
    assert '8 of 8 open picks made. Not saved yet' in page and ' data-unsaved' in page
    assert re.findall(r'<span class="cfp-moved">(.*?)</span>', page) == [
        'Total was 47.5 in your draft', f'{MIAMI} was +3.5 in your draft']
    shown = as_shown(page)
    assert shown[MIAMI, 'spread'] == (1, 'away') and shown[MIAMI, 'total'] == (8, 'over')
    assert not has_sheet(user.id, 2) and count(CfpPick) == 0


def test_saving_the_filled_in_sheet_is_what_counts(client, early, monkeypatch):
    user = drafter(client, early)
    games = post_round(monkeypatch)
    page = text(client.get('/cfp/'))
    assert 'none of your drafted lines moved' in page
    page = text(client.post('/cfp/sheet/2', data=form(games), follow_redirects=True))
    assert 'Sheet saved.' in page and 'Your draft is not saved yet' not in page
    assert has_sheet(user.id, 2) and count(CfpSheetReceipt) == 1
    assert ' data-unsaved' not in page


def test_a_refused_first_save_comes_back_as_it_was_sent(client, early, monkeypatch):
    drafter(client, early)
    games = post_round(monkeypatch)
    response = client.post('/cfp/sheet/2', data=form(
        games, ranks=[7, 7, 6, 5, 4, 3, 2, 1], sides={(games[0].id, 'spread'): 'away'}))
    assert response.status_code == 409
    page = text(response)
    assert as_shown(page)[MIAMI, 'spread'] == (7, 'away')
    assert 'Your draft is not saved yet' in page


def test_the_board_can_swap_home_and_away_and_the_pick_holds(client, early, monkeypatch):
    """A neutral site: the feed and the Docket may disagree on who is home."""
    drafter(client, early)     # Utah -3.5, at home on the early board
    games = post_round(monkeypatch)
    games[0].home_team, games[0].away_team = MIAMI, UTAH
    games[0].home_spread = 3.5
    db.session.commit()
    page = text(client.get('/cfp/'))
    assert as_shown(page)[UTAH, 'spread'] == (8, 'away')
    assert 'cfp-moved' not in page


def test_a_team_that_is_not_in_the_game_leaves_the_pick_open(client, early, monkeypatch):
    drafter(client, early, sides={(early[0].id, 'spread'): 'away'})
    games = post_round(monkeypatch)
    games[0].away_team = 'Texas Tech Red Raiders'
    db.session.commit()
    page = text(client.get('/cfp/'))
    assert as_shown(page)['Texas Tech Red Raiders', 'spread'] == (8, None)
    assert '7 of 8 open picks made' in page


def test_a_game_already_gone_takes_the_lowest_numbers(client, early, monkeypatch):
    """Utah's two were the draft's 8 and 7. Missed, they cost 2 and 1, and the
    rest keep the draft's order on what is left."""
    user = drafter(client, early)
    games = post_round(monkeypatch, now=(FIESTA + timedelta(hours=1)).isoformat())
    page = text(client.get('/cfp/'))
    assert page.count('No pick made') == 2
    assert re.findall(r'value="(\d)" selected', page) == list('876543')
    assert f'{IRISH}' in page and '6 of 6 open picks made' in page
    data = {k: v for k, v in form(games, ranks=[2, 1, 8, 7, 6, 5, 4, 3]).items()
            if not k.split('_')[1].startswith(f'{games[0].id}-')}
    assert 'Sheet saved.' in text(
        client.post('/cfp/sheet/2', data=data, follow_redirects=True))
    assert [r.rank for r in sheet_rows(user.id, 2) if r.side is None] == [2, 1]


def test_a_draft_never_saved_scores_nothing(client, early, monkeypatch):
    user = drafter(client, early)
    games = post_round(monkeypatch)
    set_now(monkeypatch, '2027-01-03T13:30:00')
    for game in games:
        game.home_score, game.away_score, game.is_final = 40, 10, True
    db.session.commit()
    assert next(r for r in standings() if r.enrollment.user_id == user.id).points == 0
    page = text(client.get('/cfp/'))
    assert 'cfp-notice' not in page and page.count('No pick made') == 8


def test_a_draft_change_sent_after_the_round_posts_is_not_kept(
        client, early, monkeypatch):
    drafter(client, early)
    post_round(monkeypatch)
    page = text(client.post('/cfp/draft', data=form(early, ranks=range(1, 9)),
                            follow_redirects=True))
    assert 'The final lines are up, so that change to your draft was not saved.' in page
    assert as_shown(page)[MIAMI, 'spread'][0] == 8
    assert count(CfpPick) == 0


# --- The rest of the club -----------------------------------------------------

def test_a_drafter_is_still_reminded(client, early, monkeypatch):
    drafter(client, early)
    post_round(monkeypatch)
    db.session.commit()
    sent, _run, _pushes = fire(FIESTA - TWO_HOURS)
    letters = {m['to'].split('@')[0]: re.sub(r'\s+', ' ', m['plain']) for m in sent}
    assert ('Your Quarterfinals draft is filled in on your sheet, but it does not count '
            f'until you save it. {TOO_LATE}') in letters['drafter']
    assert 'You have not saved a Quarterfinals sheet yet.' in letters['owes']


def test_the_lounge_says_the_draft_is_not_saved(client, early, monkeypatch):
    user = drafter(client, early)
    assert 'Your draft is not saved.' not in text(client.get('/'))   # nothing to save yet
    post_round(monkeypatch)
    assert build_lounge_context(user, 'live')['sheet']['drafted'] is True
    assert 'Your draft is not saved.' in text(client.get('/'))

    # Game 1 goes by, missed: three games are still open, so it still says so.
    set_now(monkeypatch, (FIESTA + timedelta(hours=1)).isoformat())
    page = text(client.get('/'))
    assert 'Your draft is not saved.' in page
    assert 'Next lock: Friday at 11:00 AM CT' in page and 'class="hl-points"' not in page
    # Every game gone: nothing left to save, so the result takes over.
    set_now(monkeypatch, '2027-01-02T02:00:00')
    page = text(client.get('/'))
    assert 'Your draft is not saved.' not in page and 'class="hl-points"' in page


def test_nobody_else_sees_a_draft(client, early):
    drafter(client, early, sides={(early[1].id, 'spread'): 'away'})
    g.pop('_login_user', None)    # the fixture's app context outlives a request
    login(client, make_member('nosy'))
    assert '0 of 8 picks drafted' in text(client.get('/cfp/draft'))
    assert f'{TENNESSEE} +3.5' not in text(client.get('/cfp/standings'))


def test_a_draft_does_not_need_the_early_lines_to_survive(client, early, monkeypatch):
    """The draft keeps its own number, whatever the feed did afterwards."""
    drafter(client, early)
    db.session.execute(db.delete(CfpPreviewLine))
    post_round(monkeypatch, Utah=(-6.5, 47.5))
    assert f'{UTAH} was -3.5 in your draft' in text(client.get('/cfp/'))
