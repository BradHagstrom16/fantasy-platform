"""A decided Survivor season stops the machinery (games/cfb/services/season_state.py).

The rule is the lounge's 'post' rule (a sole survivor, or the final week
complete with more than one alive) plus the record's settle check (no week
mid-grading). On it, every job stands down with a recorded, exit-0
``stood_down`` run: setup creates no week, the opener (every caller, the
Paper's included) opens nothing, auto-picks pick nothing, the scores pass
neither retries the open nor calls a never-opened week STUCK, and the Club
Desk reminds nobody. A champion is never handed a week to lose.
"""
from unittest.mock import patch

from sqlalchemy import select

from extensions import db
from games.cfb.models import CfbPick, CfbWeek
from games.cfb.services import weeks as week_reads
from games.cfb.services.lounge import cfb_lounge_state
from games.cfb.services.season_state import (
    final_week_number,
    season_concluded,
    season_decided,
)
from models.sync_run import SyncRun
from tests._cfb_fixtures import (
    make_enrollment,
    make_game,
    make_pick,
    make_team,
    make_user,
    make_week,
)
from tests._club_desk_fixtures import S_AT, add_member, capture, paper_openers, seed
from tests.test_cfb_automation import FUTURE_DEADLINE

ODDS = 'games.cfb.services.automation.odds_api_get'


def _field(alive=1, out=1):
    """``alive`` members still in, ``out`` eliminated; returns the users."""
    users = []
    for i in range(alive):
        user = make_user(f'alive{i}')
        make_enrollment(user, lives=1)
        users.append(user)
    for i in range(out):
        make_enrollment(make_user(f'out{i}'), lives=0, eliminated=True)
    db.session.commit()
    return users


def _regular_season_done():
    """Weeks 1-14 complete, each with a graded game (Week 16 is next)."""
    home, away = make_team('Alabama'), make_team('Georgia')
    for n in range(1, 15):
        make_game(make_week(n, is_complete=True), home, away, spread=-3.0, winner='home')
    db.session.commit()
    return home, away


def _cli(app, *args):
    return app.test_cli_runner().invoke(args=['cfb', 'sync', *args])


def _run(job):
    return db.session.scalars(
        select(SyncRun).where(SyncRun.job == job).order_by(SyncRun.id.desc())).first()


# ── the rule ────────────────────────────────────────────────────────────────

def test_a_sole_survivor_decides_the_season(app):
    _field(alive=1, out=2)
    assert season_decided()
    assert cfb_lounge_state() == 'post'


def test_two_alive_is_not_decided(app):
    _field(alive=2, out=1)
    assert not season_concluded() and not season_decided()


def test_everyone_out_is_not_decided(app):
    _field(alive=0, out=3)
    assert not season_concluded() and not season_decided()


def test_a_sole_survivor_mid_grading_is_concluded_but_not_decided(app):
    """Saturday's loser is out the moment their game goes final, but the
    week's revival rule waits for it to complete: the lounge may say 'post',
    the jobs may not stand down yet."""
    (champ,) = _field(alive=1, out=1)
    team = make_team('Alabama')
    week = make_week(14)
    make_pick(champ, week, team, is_correct=True)
    db.session.commit()
    assert season_concluded() and cfb_lounge_state() == 'post'
    assert not season_decided()


def test_the_final_week_complete_with_two_alive_is_decided(app):
    _field(alive=2, out=0)
    make_week(final_week_number(), is_playoff=True, is_complete=True)
    db.session.commit()
    assert season_decided()


# ── the CLI paths ───────────────────────────────────────────────────────────

def test_setup_creates_no_week_on_a_decided_season(app):
    app.config['ODDS_API_KEY'] = 'test-key'
    _regular_season_done()
    _field(alive=1, out=1)
    with patch(ODDS) as odds:
        result = _cli(app, '--mode', 'setup')
    assert result.exit_code == 0
    odds.assert_not_called()
    assert week_reads.week_by_number(16) is None
    run = _run('cfb-setup')
    assert (run.outcome, run.exit_code) == ('stood_down', 0)
    assert run.summary.startswith('Season decided')


def test_spreads_opens_nothing_on_a_decided_season(app):
    app.config['ODDS_API_KEY'] = 'test-key'
    home, away = _regular_season_done()
    week16 = make_week(16, deadline=FUTURE_DEADLINE, is_playoff=True)
    make_game(week16, home, away)
    _field(alive=1, out=1)
    with patch(ODDS) as odds, \
            patch('games.cfb.services.automation.send_platform_email') as admin_mail, \
            patch('games.cfb.services.reminders.send_platform_email') as member_mail:
        result = _cli(app, '--mode', 'spreads')
    assert result.exit_code == 0
    odds.assert_not_called()
    admin_mail.assert_not_called()
    member_mail.assert_not_called()
    week16 = db.session.get(CfbWeek, week16.id)
    assert week16.is_active is False and week16.picks_open_notified is False
    assert _run('cfb-spreads').outcome == 'stood_down'


def test_autopick_picks_nothing_for_the_champion(app):
    home, away = _regular_season_done()
    week16 = make_week(16, is_playoff=True, is_active=True)   # deadline passed
    # Kickoff still ahead: without the stand-down the champion would be
    # auto-picked onto Alabama.
    make_game(week16, home, away, spread=-3.0).game_time = FUTURE_DEADLINE
    _field(alive=1, out=1)
    result = _cli(app, '--mode', 'autopick')
    assert result.exit_code == 0
    assert CfbPick.query.filter_by(week_id=week16.id).count() == 0
    assert _run('cfb-autopick').outcome == 'stood_down'


def test_process_autopicks_refuses_a_decided_season(app):
    """The admin route's hand trigger reads the same refusal."""
    from games.cfb.services.game_logic import process_autopicks
    home, away = _regular_season_done()
    week16 = make_week(16, is_playoff=True, is_active=True)
    make_game(week16, home, away, spread=-3.0).game_time = FUTURE_DEADLINE
    _field(alive=1, out=1)
    assert process_autopicks(week16.id) == {'processed': False, 'reason': 'Season decided'}


def test_scores_neither_retries_the_open_nor_calls_an_unopened_week_stuck(app):
    """Week 16 was created before Week 14 settled, then the season was
    decided: it never gets a line, and that is the stand-down working."""
    home, away = _regular_season_done()
    week16 = make_week(16, is_playoff=True)          # past deadline, no lines
    make_game(week16, home, away)
    week17 = make_week(17, deadline=FUTURE_DEADLINE, is_playoff=True)
    make_game(week17, home, away)                    # would be the open candidate
    _field(alive=1, out=1)
    with patch('games.cfb.services.automation.run_spread_update') as opener, \
            patch('games.cfb.services.automation.send_platform_email') as admin_mail:
        result = _cli(app, '--mode', 'scores')
    assert result.exit_code == 0
    opener.assert_not_called()
    admin_mail.assert_not_called()
    run = _run('cfb-scores')
    assert run.outcome != 'error'
    assert 'STUCK' not in (run.summary or '')


def test_scores_rereads_the_decision_after_grading_an_earlier_week(app):
    """The run that completes Week 14 is the run that decides the season:
    the never-opened Week 16 after it in the same loop is not STUCK."""
    (champ,) = _field(alive=1, out=1)
    home, away = make_team('Alabama'), make_team('Georgia')
    week14 = make_week(14)
    make_game(week14, home, away, spread=-3.0, winner='home')
    make_pick(champ, week14, home, is_correct=True)   # mid-grading: not decided yet
    week16 = make_week(16, is_playoff=True)           # past deadline, no lines
    make_game(week16, home, away)
    db.session.commit()
    assert not season_decided()

    def complete_week(self, week_id, events=None):
        db.session.get(CfbWeek, week_id).is_complete = True
        db.session.commit()
        return {'status': 'completed', 'details': 'graded'}

    with patch('games.cfb.services.automation.ScoreFetcher.auto_process_week',
               complete_week), \
            patch('games.cfb.services.automation.run_spread_update'), \
            patch('games.cfb.services.automation.send_platform_email'), \
            patch('games.cfb.services.reminders.send_weekly_recap_email', return_value=0):
        result = _cli(app, '--mode', 'scores')
    assert result.exit_code == 0
    assert season_decided()
    assert 'STUCK' not in (_run('cfb-scores').summary or '')


def test_an_undecided_season_still_sets_up_the_next_week(app):
    """The control: two alive, the same Monday creates Week 16."""
    app.config['ODDS_API_KEY'] = 'test-key'
    home, away = _regular_season_done()
    home.cfp_seed, away.cfp_seed = 1, 2
    _field(alive=2, out=1)
    response = type('R', (), {'status_code': 200, 'headers': {},
                              'json': lambda self: []})()
    with patch(ODDS, return_value=response), \
            patch('games.cfb.services.automation.send_platform_email'):
        _cli(app, '--mode', 'setup')
    assert week_reads.week_by_number(16) is not None


# ── the Club Desk ───────────────────────────────────────────────────────────

def test_the_desk_reminds_no_champion(app):
    """The sole survivor owes a pick on an open week inside the final
    window: no Survivor letter, no Survivor push, no flag moved."""
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    seeded = seed('owes', 'none')
    add_member(seeded, 'fallen', survivor='eliminated', docket_state='none')
    from games.club_desk import run_desk
    sent, patcher = capture()
    with patcher, patch('games.cfb.services.reminders.send_push') as push, \
            patch('games.docket.services.reminders.send_push'):
        run = run_desk(S_AT, anchors=('cfb', 'docket'), rides=('F', 'S'))
    assert not any('CFB Survivor' in m['plain'] for m in sent)
    push.assert_not_called()
    assert 'cfb' not in run.latched
    assert db.session.get(CfbWeek, seeded.cfb.week4.id).last_reminder_type is None


def test_the_desk_still_reminds_while_two_are_alive(app):
    """The control for the test above: the same firing anchors Survivor."""
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    seeded = seed('owes', 'none')
    add_member(seeded, 'rival', survivor='owes', docket_state='none')
    from games.club_desk import run_desk
    sent, patcher = capture()
    with patcher, patch('games.cfb.services.reminders.send_push'), \
            patch('games.docket.services.reminders.send_push'):
        run = run_desk(S_AT, anchors=('cfb', 'docket'), rides=('F', 'S'))
    assert run.latched.get('cfb') == 'final'
    assert any('CFB Survivor' in m['plain'] for m in sent)


def test_the_paper_carries_no_survivor_section_but_the_docket_opens(app):
    app.config['SITE_URL'] = 'https://cccfantasy.com'
    seeded = seed('owes', 'incomplete')
    add_member(seeded, 'fallen', survivor='eliminated', docket_state='none')
    from games.club_desk import run_paper
    from tests._club_desk_fixtures import PAPER_AT
    cfb_open, docket_open = paper_openers(seeded)
    sent, patcher = capture()
    with patcher, cfb_open, docket_open:
        run = run_paper(PAPER_AT)
    assert set(run.opened) == {'docket'}
    assert sent and not any('CFB Survivor' in m['plain'] for m in sent)
    assert db.session.get(CfbWeek, seeded.cfb.week4.id).picks_open_notified is False


def test_the_papers_real_opener_stands_down(app):
    """No patch on the CFB opener: run_spread_update(announce=False) itself
    returns the stand-down, and no odds call is made."""
    from games.cfb.services.automation import run_spread_update
    home, away = _regular_season_done()
    week16 = make_week(16, deadline=FUTURE_DEADLINE, is_playoff=True)
    make_game(week16, home, away)
    _field(alive=1, out=1)
    with patch(ODDS) as odds:
        result = run_spread_update(announce=False)
    odds.assert_not_called()
    assert result['status'] == 'stood_down'
