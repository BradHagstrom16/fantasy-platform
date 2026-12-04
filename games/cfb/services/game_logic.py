"""
CFB Survivor Pool — Game Logic Service
========================================
Core business logic: result processing, auto-picks, team eligibility,
cumulative spread calculation.
"""

import logging
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import contains_eager, joinedload

from extensions import db
from games.cfb.models import (
    CfbEnrollment,
    CfbGame,
    CfbPick,
    CfbWeek,
    CfbWeekOutcome,
)
from games.cfb.services.season_state import season_decided
from games.cfb.services.weeks import current_season, incomplete_weeks, season_teams
from games.cfb.utils import (
    deadline_has_passed,
    get_cfp_eliminated_teams,
    get_current_time,
    get_utc_time,
    is_week_playoff,
    make_aware,
)
from models import User

logger = logging.getLogger(__name__)


def _get_season_year():
    """Get the configured CFB season year."""
    return current_season()


# ---------------------------------------------------------------------------
# Team eligibility
# ---------------------------------------------------------------------------

def get_game_for_team(week_id, team_id):
    """Return the CfbGame in this week that involves the given team."""
    return CfbGame.query.filter_by(week_id=week_id).filter(
        db.or_(CfbGame.home_team_id == team_id, CfbGame.away_team_id == team_id)
    ).first()


def get_used_team_ids(user_id, week, *, exclude_current=True):
    """Return set of team IDs the user has already picked in the current
    phase of ``week``'s season."""
    q = (db.session.query(CfbPick.team_id).join(CfbWeek)
         .filter(CfbWeek.season_year == week.season_year))

    if is_week_playoff(week):
        q = q.filter(CfbWeek.is_playoff_week.is_(True))
    else:
        q = q.filter(CfbWeek.is_playoff_week.is_(False))

    q = q.filter(CfbPick.user_id == user_id)
    if exclude_current:
        q = q.filter(CfbPick.week_id != week.id)

    return {t[0] for t in q.all()}


# ---------------------------------------------------------------------------
# Team pool (display)
# ---------------------------------------------------------------------------

def pool_teams_by_conference():
    """The eligible team pool grouped by conference, for display.

    Pool membership is row existence in cfb_team for the configured
    season (there is no boolean flag). Teams group by
    CfbTeam.get_conference() -- the master-list conference, falling back
    to the stored row value then 'Unknown', so an
    admin-added team off the master list still lands in its real
    conference. Groups are ordered by size DESC then conference name ASC;
    teams within a group keep the name order the query returns.

    Returns (groups, total, conference_count) where groups is a list of
    (conference_name, [CfbTeam], count). Pure/no per-user state -- the
    viewer's spent-team set is applied at the call site so this stays
    cacheable and directly testable.
    """
    teams = season_teams()

    by_conf = {}
    for team in teams:
        conf = team.get_conference()
        by_conf.setdefault(conf, []).append(team)

    groups = sorted(
        ((conf, tms, len(tms)) for conf, tms in by_conf.items()),
        key=lambda g: (-g[2], g[0]),
    )
    return groups, len(teams), len(groups)


# ---------------------------------------------------------------------------
# Official standings order
# ---------------------------------------------------------------------------

def get_official_standings(season_year):
    """Active enrollments in the official standings order, plus ranks.

    Official order is lives DESC, cumulative spread DESC -- the single
    displayed-order implementation consumed by the room landing, the
    lounge, and the recap email (DESIGN.md 10.5/10.8: official ordering
    implemented once, centrally; the surfaces must never disagree).

    Spread DESC because the total is the signed spread from the picked
    team's side: an underdog's plus counts for you, a favorite's minus
    against you, so the higher total is the harder road. Rows tied on
    the full key come back in display-name order so the table never
    reshuffles between requests (Postgres gives tied rows no order).

    Returns (ordered_enrollments, ranks) where ranks maps enrollment id
    to competition rank: ties on the full (lives, spread) key share a
    rank and the next distinct key gaps by the tie size (1, 1, 3) -- the
    platform convention for tied leaderboards.
    """
    enrollments = (
        CfbEnrollment.query
        .filter_by(season_year=season_year, is_eliminated=False)
        .options(joinedload(CfbEnrollment.user))
        .all()
    )
    enrollments.sort(key=lambda e: (
        -e.lives_remaining,
        -(e.cumulative_spread or 0.0),
        e.get_display_name().lower(),
        e.id,
    ))
    ranks = {}
    prev_key = None
    prev_rank = 0
    for position, enrollment in enumerate(enrollments, start=1):
        key = (enrollment.lives_remaining, enrollment.cumulative_spread or 0.0)
        rank = prev_rank if key == prev_key else position
        ranks[enrollment.id] = rank
        prev_key, prev_rank = key, rank
    return enrollments, ranks


# ---------------------------------------------------------------------------
# Pick distribution
# ---------------------------------------------------------------------------

def pick_distribution(picks, games):
    """Who the field backed in a week: one row per picked team,
    ``{'name', 'spread', 'result', 'count'}`` with ``result`` in
    ``'W' | 'L' | 'NC' | None`` (None while the game is pending).

    Ordered by count, then team name; never by spread, which would read as
    a recommendation (DESIGN.md §1.4). ``picks`` are the week's CfbPicks
    (team loaded), ``games`` its CfbGames. The Results page and the
    announcement's pick-split board both read this one ordering.
    """
    game_of = {}
    for game in games:
        for team_id in (game.home_team_id, game.away_team_id):
            if team_id:
                game_of[team_id] = game
    rows = []
    for team_id, count in Counter(p.team_id for p in picks).items():
        sample = next(p for p in picks if p.team_id == team_id)
        game = game_of.get(team_id)
        if game is not None and game.is_no_contest:
            result = 'NC'
        elif sample.is_correct is True:
            result = 'W'
        elif sample.is_correct is False:
            result = 'L'
        else:
            result = None
        rows.append({
            'name': sample.team.name,
            'spread': game.get_spread_for_team(team_id) if game else None,
            'result': result,
            'count': count,
        })
    rows.sort(key=lambda row: (-row['count'], row['name'].casefold()))
    return rows


# ---------------------------------------------------------------------------
# Cumulative spread
# ---------------------------------------------------------------------------

def calculate_cumulative_spread(enrollment):
    """Recalculate cumulative spread for an enrollment.

    Cumulative spread = sum of each pick's signed spread from the picked
    team's side (favorite negative, underdog positive) across the user's
    picks whose WEEK DEADLINE has passed. Higher is better: it is the
    lifetime tiebreaker behind lives, and it taxes the safest picks.

    A pick's spread never enters the total before its week's deadline,
    even when that game has already kicked off (a Thursday kickoff locks
    the pick, it does not settle the spread) -- the standings must not
    leak a hidden pick through its spread. Lifetime means the enrollment's
    season (ADR-069), with no CFP reset.
    """
    picks = (
        CfbPick.query
        .filter_by(user_id=enrollment.user_id)
        .join(CfbWeek)
        .filter(CfbWeek.season_year == enrollment.season_year)
        .options(contains_eager(CfbPick.week))
        .all()
    )
    total = 0.0

    for pick in picks:
        if not deadline_has_passed(pick.week.deadline):
            continue
        game = get_game_for_team(pick.week_id, pick.team_id)
        # No Contest games are a push — their spread is excluded (DQ-4).
        if game and not game.is_no_contest and game.home_team_spread is not None:
            spread = game.get_spread_for_team(pick.team_id)
            if spread is not None:
                total += spread

    enrollment.cumulative_spread = total


# ---------------------------------------------------------------------------
# Result processing
# ---------------------------------------------------------------------------

def _eliminated_in_another_week(user_id, week_id):
    """True when a completed week of the same season, other than
    ``week_id``, eliminated the player — its outcome snapshot carries the
    elimination WITH the lost life (a later week's snapshot only inherits
    ``is_eliminated``)."""
    season_year = db.session.get(CfbWeek, week_id).season_year
    outcomes = CfbWeekOutcome.query.join(CfbWeek).filter(
        CfbWeekOutcome.user_id == user_id,
        CfbWeekOutcome.week_id != week_id,
        CfbWeek.season_year == season_year,
    ).all()
    return any(o.eliminated_this_week for o in outcomes)


def reverse_game_grade(game, season_year=None):
    """Undo the per-pick effects of a settled game's grade so a corrected
    ruling can re-grade it (ADR-061 corrections, pre-completion only).

    Every graded pick on the game returns to ungraded (``is_correct`` =
    None) and a wrong pick gets back the life the grade charged, so the
    next ``process_week_results`` grades the game again under the new
    result. Before a week completes these are the only effects a grade has
    had — no-pick penalties, revival and the outcome snapshot fire in the
    completing run, and both admin routes refuse a complete week.

    "Charged" mirrors the grader's own gate: an enrollment that is active
    now was active when the pick graded, so its life comes back; one that
    is eliminated now was charged only if THIS pick eliminated it — a
    player eliminated by an earlier week (that week's ``CfbWeekOutcome``
    says so) was skipped by the grader and keeps its state.

    Returns the number of picks reversed.
    """
    team_ids = [tid for tid in (game.home_team_id, game.away_team_id) if tid]
    if not team_ids:
        return 0
    picks = CfbPick.query.filter(
        CfbPick.week_id == game.week_id,
        CfbPick.team_id.in_(team_ids),
        CfbPick.is_correct.is_not(None),
    ).all()
    if not picks:
        return 0

    if season_year is None:
        season_year = _get_season_year()
    enrollments = CfbEnrollment.query.filter(
        CfbEnrollment.season_year == season_year,
        CfbEnrollment.user_id.in_([p.user_id for p in picks]),
    ).all()
    enrollment_by_user = {e.user_id: e for e in enrollments}

    for pick in picks:
        if pick.is_correct is False:
            enrollment = enrollment_by_user.get(pick.user_id)
            if enrollment and (
                    not enrollment.is_eliminated
                    or not _eliminated_in_another_week(
                        pick.user_id, game.week_id)):
                enrollment.lives_remaining += 1
                enrollment.is_eliminated = False
        pick.is_correct = None

    logger.info(
        "reverse_game_grade: game %s (week %s) — %d pick(s) returned to "
        "ungraded ahead of a corrected ruling",
        game.id, game.week_id, len(picks),
    )
    return len(picks)


def process_week_results(week_id, season_year=None):
    """Grade picks and settle lives for a week. Safe to re-run.

    Idempotency contract (audit Top-5 #1/#2):
      - per-pick effects fire only when ``is_correct`` transitions from None;
      - week-level effects (no-pick penalties, revival, ``is_complete``)
        fire only in the run that completes the week, and this function is
        the sole owner of ``CfbWeek.is_complete`` on the processing path;
      - an already-complete week short-circuits to a no-op.

    Week-level rules (DQ-1/DQ-2/DQ-4): once every game is settled
    (decided or No Contest), active players with no pick lose a life;
    No Contest picks push (no grade, no life loss, player survived);
    revival fires only on a whole-pool wipe (zero active players left
    AND >1 eliminated this week) and revives only those who picked —
    a wipe with nobody eligible to revive is surfaced via pool_empty.

    Returns dict: success, already_complete, processed (picks graded this
    run), completed, no_pick_penalties, revived, pool_empty, plus the push
    feed graded [(user_id, game_id, team_id, is_correct)] and
    eliminated_user_ids (this-run False->True diff, post-revival).
    """
    week = db.session.get(CfbWeek, week_id)
    if not week:
        logger.error("process_week_results: Week %s not found", week_id)
        return {"success": False, "error": f"Week {week_id} not found"}

    result = {
        "success": True, "already_complete": False, "processed": 0,
        "completed": False, "no_pick_penalties": 0, "revived": 0,
        "pool_empty": False,
        # Push feed (PR 3): per-pick grading results and the this-run
        # False->True elimination diff, consumed by push_survivor_verdicts.
        # Presentation-only — never gates grading. Empty on every early return.
        "graded": [], "eliminated_user_ids": [],
    }
    if week.is_complete:
        return {**result, "already_complete": True}

    if season_year is None:
        season_year = _get_season_year()

    try:
        # Serialize concurrent runs (scores cron racing an admin submit):
        # row-lock the week, then re-check is_complete under the lock so a
        # second worker blocks and short-circuits instead of double-grading.
        # SQLite ignores FOR UPDATE (harmless in tests); Postgres enforces it.
        db.session.refresh(week, with_for_update=True)
        if week.is_complete:
            db.session.rollback()  # read-only so far — release the row lock
            return {**result, "already_complete": True}

        picks = CfbPick.query.filter_by(week_id=week_id).all()
        pick_by_user = {p.user_id: p for p in picks}

        season_enrollments = CfbEnrollment.query.filter_by(
            season_year=season_year
        ).all()
        enrollment_by_user = {e.user_id: e for e in season_enrollments}
        # Snapshot elimination BEFORE any mutation, for the this-run
        # False->True diff (a Week-3 casualty is never re-buzzed in Week 4).
        was_eliminated = {e.user_id: e.is_eliminated for e in season_enrollments}

        # Team-keyed lookup of gradeable games (decided, not No Contest)
        games = CfbGame.query.filter_by(week_id=week_id).all()
        games_by_team = {}
        for game in games:
            if game.home_team_won is not None and not game.is_no_contest:
                if game.home_team_id:
                    games_by_team[game.home_team_id] = game
                if game.away_team_id:
                    games_by_team[game.away_team_id] = game

        graded = 0
        graded_details = []
        for pick in picks:
            if pick.is_correct is not None:
                continue  # graded on a previous run — never re-grade
            game = games_by_team.get(pick.team_id)
            if not game:
                continue  # undecided (pending) or No Contest (permanent push)

            pick.is_correct = (
                game.home_team_won if pick.team_id == game.home_team_id
                else not game.home_team_won
            )
            graded += 1
            graded_details.append(
                (pick.user_id, game.id, pick.team_id, pick.is_correct))

            if not pick.is_correct:
                enrollment = enrollment_by_user.get(pick.user_id)
                if enrollment and not enrollment.is_eliminated:
                    enrollment.lives_remaining -= 1
                    if enrollment.lives_remaining <= 0:
                        enrollment.lives_remaining = 0
                        enrollment.is_eliminated = True
        result["processed"] = graded

        for user_id in pick_by_user:
            enrollment = enrollment_by_user.get(user_id)
            if enrollment:
                calculate_cumulative_spread(enrollment)

        # Week-level effects only in the run that completes the week.
        # A 0-game week (orphaned import) must never complete — it would
        # no-pick-penalize the entire pool.
        all_settled = bool(games) and all(g.is_settled for g in games)
        if all_settled:
            # Players an earlier week put out, per its outcome snapshot.
            # One can still hold a pick here, made after this week opened
            # (the Tuesday Paper) but before their late game in that
            # earlier week (a Monday night) was graded; it grades, but its
            # loss is no lost life, no cut and no revival.
            out_before = set(get_elimination_weeks(
                list(enrollment_by_user), week.week_number, week.season_year))

            # DQ-2: active players with no pick lose a life
            no_pick_eliminated = 0
            no_pick_user_ids = set()
            for enrollment in season_enrollments:
                if enrollment.is_eliminated or enrollment.user_id in pick_by_user:
                    continue
                enrollment.lives_remaining -= 1
                no_pick_user_ids.add(enrollment.user_id)
                result["no_pick_penalties"] += 1
                if enrollment.lives_remaining <= 0:
                    enrollment.lives_remaining = 0
                    enrollment.is_eliminated = True
                    no_pick_eliminated += 1

            week.is_complete = True
            result["completed"] = True

            # DQ-1 revival: whole-pool wipe only. Eliminated-this-week
            # pickers are derived from this week's pick rows so the set
            # survives partial runs; a player an earlier week put out is
            # never one of them.
            active_remaining = [
                e for e in season_enrollments if not e.is_eliminated
            ]
            revived_user_ids = set()
            if not active_remaining:
                wiped_pickers = []
                for enrollment in season_enrollments:
                    pick = pick_by_user.get(enrollment.user_id)
                    if (enrollment.is_eliminated and pick is not None
                            and pick.is_correct is False
                            and enrollment.user_id not in out_before):
                        wiped_pickers.append(enrollment)

                eliminated_this_week = len(wiped_pickers) + no_pick_eliminated
                if eliminated_this_week > 1 and wiped_pickers:
                    for enrollment in wiped_pickers:
                        enrollment.lives_remaining = 1
                        enrollment.is_eliminated = False
                        revived_user_ids.add(enrollment.user_id)
                    result["revived"] = len(wiped_pickers)
                    logger.info(
                        "REVIVAL RULE ACTIVATED: Week %s — whole-pool wipe, "
                        "%d players revived",
                        week.week_number, result["revived"],
                    )
                else:
                    result["pool_empty"] = True
                    logger.warning(
                        "Week %s completed with zero active players and no "
                        "revival-eligible picks — pool is empty; admin "
                        "review required",
                        week.week_number,
                    )

            # Snapshot every season enrollment's end-of-week state
            # (post-revival) — SSoT for historical lives display and
            # recap elimination detection. Delete-then-write keeps the
            # snapshot idempotent against any future re-completion path.
            CfbWeekOutcome.query.filter_by(week_id=week_id).delete()
            for enrollment in season_enrollments:
                pick = pick_by_user.get(enrollment.user_id)
                db.session.add(CfbWeekOutcome(
                    week_id=week_id,
                    user_id=enrollment.user_id,
                    lives_remaining=enrollment.lives_remaining,
                    is_eliminated=enrollment.is_eliminated,
                    lost_life=(
                        (pick is not None and pick.is_correct is False
                         and enrollment.user_id not in out_before)
                        or enrollment.user_id in no_pick_user_ids
                    ),
                    no_pick=enrollment.user_id in no_pick_user_ids,
                    revived=enrollment.user_id in revived_user_ids,
                ))

        # Push feed: what to buzz this run. The elimination diff is computed
        # AFTER all mutations incl. the DQ-1 revival (revived users flip back to
        # not-eliminated, so they never buzz the ceremony).
        # Carry only picks that should still produce a game-verdict push:
        # drop any whose enrollment is eliminated post-revival (they get the
        # ceremony instead), so `graded` is self-consistent for the consumer.
        result["graded"] = [
            detail for detail in graded_details
            if not (
                enrollment_by_user.get(detail[0]) is not None
                and enrollment_by_user[detail[0]].is_eliminated
            )
        ]
        result["eliminated_user_ids"] = [
            uid for uid, e in enrollment_by_user.items()
            if e.is_eliminated and not was_eliminated.get(uid, False)
        ]

        db.session.commit()
        return result

    except Exception:
        db.session.rollback()
        logger.exception("process_week_results failed for week %s", week_id)
        return {"success": False, "error": "Database error during result processing"}


def get_week_user_statuses(week, enrollments, picks):
    """Per-user end-of-week status for a week's results display.

    Completed weeks read CfbWeekOutcome snapshots — exact, including
    DQ-2 no-pick penalties and DQ-1 revivals, which pick history cannot
    see (audit §2/§8.19). Weeks without snapshot rows (still in
    progress) fall back to current enrollment state, which
    process_week_results keeps live-accurate while grading; there a
    graded losing pick attributes a mid-week elimination to this week,
    unless an earlier week's snapshot already put the player out.

    Returns {user_id: {'lives', 'is_eliminated', 'eliminated_this_week',
    'lost_life', 'no_pick'}}. ``no_pick`` (the DQ-2 no-pick penalty) is
    only ever True from a snapshot: the penalty lands at completion.
    """
    outcome_by_user = {
        o.user_id: o
        for o in CfbWeekOutcome.query.filter_by(week_id=week.id).all()
    }
    pick_by_user = {p.user_id: p for p in picks}
    out_before = set()
    if len(outcome_by_user) < len(enrollments):
        out_before = set(get_elimination_weeks(
            [e.user_id for e in enrollments
             if e.user_id not in outcome_by_user and e.is_eliminated],
            week.week_number, week.season_year))

    statuses = {}
    for enrollment in enrollments:
        outcome = outcome_by_user.get(enrollment.user_id)
        if outcome is not None:
            statuses[enrollment.user_id] = {
                'lives': outcome.lives_remaining,
                'is_eliminated': outcome.is_eliminated,
                'eliminated_this_week': outcome.eliminated_this_week,
                'lost_life': outcome.lost_life,
                'no_pick': outcome.no_pick,
            }
        else:
            pick = pick_by_user.get(enrollment.user_id)
            lost_here = (pick is not None and pick.is_correct is False
                         and enrollment.user_id not in out_before)
            statuses[enrollment.user_id] = {
                'lives': enrollment.lives_remaining,
                'is_eliminated': enrollment.is_eliminated,
                'eliminated_this_week': enrollment.is_eliminated and lost_here,
                'lost_life': lost_here,
                'no_pick': False,
            }
    return statuses


def get_elimination_weeks(user_ids, before_week_number, season_year=None):
    """The week each player was knocked out, for the season's weeks before
    this one (``before_week_number`` None = every week of the season;
    ``season_year`` None = the configured season).

    Reads the CfbWeekOutcome snapshots (the column form of
    ``eliminated_this_week``: is_eliminated AND lost_life). Each player
    carries at most one such row: a revival week's snapshot records
    is_eliminated False, and a later week's loss by a player already out
    records no lost life. Rows written before that second rule could
    carry a stale later loss as a second elimination, so the earliest
    week wins (prod held none on 2026-09-24, nor a revival after an
    earlier elimination). A player whose elimination week carries no
    snapshot is simply absent.

    Returns {user_id: CfbWeek}.
    """
    if not user_ids:
        return {}
    if season_year is None:
        season_year = _get_season_year()
    query = (
        select(CfbWeekOutcome.user_id, CfbWeek)
        .join(CfbWeek, CfbWeekOutcome.week_id == CfbWeek.id)
        .where(
            CfbWeekOutcome.user_id.in_(user_ids),
            CfbWeekOutcome.is_eliminated.is_(True),
            CfbWeekOutcome.lost_life.is_(True),
            CfbWeek.season_year == season_year,
        )
    )
    if before_week_number is not None:
        query = query.where(CfbWeek.week_number < before_week_number)
    rows = db.session.execute(query).all()
    weeks = {}
    for user_id, week in rows:
        held = weeks.get(user_id)
        if held is None or week.week_number < held.week_number:
            weeks[user_id] = week
    return weeks


# ---------------------------------------------------------------------------
# Auto-picks
# ---------------------------------------------------------------------------

def process_autopicks(week_id, season_year=None):
    """Process auto-picks for users who missed the deadline.

    A decided season picks nothing: a champion's auto-pick could only cost
    them their last life (``season_state.season_decided``).
    """
    week = db.session.get(CfbWeek, week_id)
    if not week:
        return {"processed": False, "reason": f"Week {week_id} not found"}
    if season_decided(week.season_year):
        return {"processed": False, "reason": "Season decided"}

    deadline = make_aware(week.deadline)
    if not deadline_has_passed(deadline):
        return {"processed": False, "reason": "Deadline not yet passed"}

    if season_year is None:
        season_year = _get_season_year()

    active_enrollments = CfbEnrollment.query.filter_by(
        is_eliminated=False, season_year=season_year
    ).all()
    enrollment_by_user = {e.user_id: e for e in active_enrollments}

    # Pre-load user objects for logging
    user_objects = {
        u.id: u for u in User.query.filter(
            User.id.in_(enrollment_by_user.keys())
        ).all()
    } if enrollment_by_user else {}

    existing_picks = CfbPick.query.filter_by(week_id=week_id).all()
    users_with_picks = {pick.user_id for pick in existing_picks}

    enrollments_needing_autopick = [
        e for e in active_enrollments if e.user_id not in users_with_picks
    ]

    if not enrollments_needing_autopick:
        return {"processed": True, "autopicks": 0, "reason": "All active users have picks"}

    autopicks_made = []
    autopicks_failed = []

    current_time = get_current_time()
    games = [
        g for g in CfbGame.query.filter_by(week_id=week_id).all()
        if not g.game_time or make_aware(g.game_time) > current_time
    ]

    cfp_eliminated_names = set()
    if is_week_playoff(week):
        cfp_eliminated_names = get_cfp_eliminated_teams()

    for enrollment in enrollments_needing_autopick:
        user = user_objects.get(enrollment.user_id)
        username = user.username if user else f"user_{enrollment.user_id}"
        used_team_ids = get_used_team_ids(enrollment.user_id, week)

        best_team = None
        best_spread = None
        best_favoritism = -999

        for game in games:
            # Check home team
            if (game.home_team and game.home_team_id not in used_team_ids
                    and game.home_team_spread is not None):
                if is_week_playoff(week) and game.home_team.name in cfp_eliminated_names:
                    continue
                home_favoritism = -game.home_team_spread
                if 0 < home_favoritism <= 16 and home_favoritism > best_favoritism:
                    best_favoritism = home_favoritism
                    best_spread = game.home_team_spread
                    best_team = game.home_team

            # Check away team
            if (game.away_team and game.away_team_id not in used_team_ids
                    and game.home_team_spread is not None):
                if is_week_playoff(week) and game.away_team.name in cfp_eliminated_names:
                    continue
                away_favoritism = game.home_team_spread
                if 0 < away_favoritism <= 16 and away_favoritism > best_favoritism:
                    best_favoritism = away_favoritism
                    best_spread = -game.home_team_spread
                    best_team = game.away_team

        # Fallback: pick the smallest underdog
        if not best_team:
            smallest_underdog = None
            smallest_underdog_points = 999

            for game in games:
                if (game.home_team and game.home_team_id not in used_team_ids
                        and game.home_team_spread is not None):
                    if is_week_playoff(week) and game.home_team.name in cfp_eliminated_names:
                        continue
                    if game.home_team_spread > 0 and game.home_team_spread < smallest_underdog_points:
                        smallest_underdog_points = game.home_team_spread
                        smallest_underdog = game.home_team
                        best_spread = game.home_team_spread

                if (game.away_team and game.away_team_id not in used_team_ids
                        and game.home_team_spread is not None):
                    if is_week_playoff(week) and game.away_team.name in cfp_eliminated_names:
                        continue
                    away_spread = -game.home_team_spread
                    if away_spread > 0 and away_spread < smallest_underdog_points:
                        smallest_underdog_points = away_spread
                        smallest_underdog = game.away_team
                        best_spread = away_spread

            best_team = smallest_underdog

        if best_team:
            auto_pick = CfbPick(
                user_id=enrollment.user_id,
                week_id=week_id,
                team_id=best_team.id,
                created_at=get_utc_time(),
            )
            db.session.add(auto_pick)
            calculate_cumulative_spread(enrollment)

            if best_spread and best_spread < 0:
                favoritism_text = f"favored by {-best_spread} points"
            elif best_spread and best_spread > 0:
                favoritism_text = f"underdog by {best_spread} points"
            else:
                favoritism_text = "pick'em"

            autopicks_made.append({
                "user": username,
                "team": best_team.name,
                "spread": best_spread,
                "description": favoritism_text,
            })
            logger.info("Auto-pick: %s -> %s (%s)", username, best_team.name, favoritism_text)
        else:
            autopicks_failed.append({
                "user": username,
                "reason": "No eligible teams available",
            })
            logger.warning("Auto-pick failed: %s - No eligible teams", username)

    if autopicks_made:
        db.session.commit()

    return {
        "processed": True,
        "autopicks": len(autopicks_made),
        "failed": len(autopicks_failed),
        "details": autopicks_made,
        "failures": autopicks_failed,
    }


def settle_cumulative_spreads(season_year=None):
    """Recalculate the cumulative spread of every enrollment in the season.

    Runs from the post-deadline autopick sweep so the standings carry a
    week's spreads minutes after its deadline (the spreads were hidden with
    the picks until then) rather than after result processing, and from
    the operator's ``flask cfb recalc-spreads``. Idempotent; commits.
    Returns the recalculated enrollments.
    """
    if season_year is None:
        season_year = _get_season_year()
    enrollments = (
        CfbEnrollment.query
        .filter_by(season_year=season_year)
        .options(joinedload(CfbEnrollment.user))
        .all()
    )
    for enrollment in enrollments:
        calculate_cumulative_spread(enrollment)
    db.session.commit()
    return enrollments


def check_and_process_autopicks():
    """Check all active weeks and process autopicks if past deadline.

    Aggregates per-week failures (active players left pickless because no
    eligible team was available) and emails the admin — a silent no-pick
    becomes a DQ-2 life loss at processing, so it needs a human in the loop
    (audit §4). The CLI path previously dropped these.
    """
    weeks = incomplete_weeks()
    results = []
    failures = []  # (week_number, username, reason)
    for week in weeks:
        deadline = make_aware(week.deadline)
        if deadline_has_passed(deadline):
            result = process_autopicks(week.id)
            settle_cumulative_spreads()
            if not result.get("processed"):
                continue
            if result.get("autopicks"):
                results.append(
                    f"Week {week.week_number}: {result['autopicks']} auto-picks made"
                )
            for failure in result.get("failures", []):
                failures.append(
                    (week.week_number, failure.get("user"), failure.get("reason"))
                )

    if failures:
        _alert_autopick_failures(failures)
    return results


def _alert_autopick_failures(failures):
    """Email the admin a roster of players autopick couldn't place."""
    # Lazy import: automation -> score_fetcher -> game_logic, so importing
    # automation at module scope would close the cycle.
    from games.cfb.services.automation import _send_admin_email

    lines = [
        f"Week {week_number}: {username} — {reason}"
        for week_number, username, reason in failures
    ]
    body = (
        "Auto-pick could not place a pick for the following active "
        "player(s). Each loses a life at week processing unless an admin "
        "intervenes:\n\n" + "\n".join(lines)
    )
    _send_admin_email(
        f"{len(failures)} auto-pick failure(s) need attention", body
    )
