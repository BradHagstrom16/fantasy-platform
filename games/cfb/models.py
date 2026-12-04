"""
CFB Survivor Pool — Database Models
======================================
Models for enrollment, teams, weeks, games, and picks.

All tables use the ``cfb_`` prefix to avoid collision with other games.
Game-specific user data lives in CfbEnrollment, NOT on the shared User model.

Datetime column contract (all columns are stored naive; pick the right
converter per column — see games/cfb/utils.py):

- ``CfbWeek.start_date``, ``CfbWeek.deadline``, ``CfbGame.game_time``
  hold naive **pool-timezone wall clock** (admin-entered / schedule
  times). Read with ``make_aware()`` (assumes pool tz).
- ``created_at`` audit columns and ``CfbGame.spread_locked_at`` hold
  naive **UTC**. Read with ``to_pool_time()`` (assumes UTC). Using
  ``make_aware()`` on these shifts them +5/6h — the recap-autopick
  mislabel bug (audit §7, locked by tests/test_cfb_reminders.py).
- The wall-clock columns are enforced on assignment: an aware value is
  converted to pool-tz wall clock and stripped (``_pool_wall_clock``).
  Postgres casts an aware bind in the SESSION zone (GMT on the droplet),
  which is how Week 2 2026's 11:00 AM CT deadline was stored as 16:00;
  SQLite keeps the digits, so CI never saw it
  (tests/test_cfb_week_datetime_contract.py).
"""
from datetime import UTC, datetime

from sqlalchemy.orm import validates

from extensions import db
from games.cfb.constants import TEAM_CONFERENCES
from games.cfb.utils import _get_pool_tz


def _pool_wall_clock(value):
    """Aware datetime -> naive pool-tz wall clock; naive and None pass through."""
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(_get_pool_tz()).replace(tzinfo=None)


class CfbEnrollment(db.Model):
    """Game-specific user data for CFB Survivor Pool.

    Linked to the shared User model via user_id FK.
    Holds lives, elimination status, payment, cumulative spread, display name.
    """
    __tablename__ = 'cfb_enrollment'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    season_year = db.Column(db.Integer, nullable=False)
    lives_remaining = db.Column(db.Integer, default=2)
    is_eliminated = db.Column(db.Boolean, default=False)
    is_admin = db.Column(db.Boolean, default=False)
    has_paid = db.Column(db.Boolean, default=False)
    cumulative_spread = db.Column(db.Float, default=0.0)
    # The week whose elimination this member has watched end their run (the
    # Observer's Seat, games/cfb/services/moments.py, ADR-078): a week, not a
    # flag, so a revival or a re-grade that undoes it lets a later one play.
    elimination_seen_week = db.Column(db.Integer, nullable=True)
    # Whether this member has watched the CFP reset clear their card (the
    # Clean Sheet, games/cfb/services/moments.py). A flag: the enrollment is
    # the season's, and the reset comes once a season.
    cfp_reset_seen = db.Column(db.Boolean, nullable=False, default=False,
                               server_default=db.false())

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    user = db.relationship('User', backref='cfb_enrollments')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'season_year', name='unique_cfb_enrollment'),
    )

    def get_display_name(self):
        """The member's one platform display name (ADR-057).

        Kept as a method so every standings, email, memo and sort-key call
        site reads the same way; the per-pool name it used to hold was
        retired because nothing could edit it after the join.
        """
        return self.user.get_display_name() if self.user else 'Unknown'

    def __repr__(self):
        return f'<CfbEnrollment user={self.user_id} season={self.season_year}>'


class CfbTeam(db.Model):
    """A college football team available in the pool.

    Teams are added/removed by the admin via the Manage Teams page.
    A row belongs to one season's pool (``season_year``); the same school
    in a later season is a new row, so a past season's picks keep pointing
    at the pool they were made from (ADR-069). Read the live pool through
    games/cfb/services/weeks.py, never the whole table.
    The full FBS universe lives in constants.FBS_MASTER_TEAMS.
    """
    __tablename__ = 'cfb_team'

    id = db.Column(db.Integer, primary_key=True)
    # The season whose pool this row is (ADR-069); unique with the name.
    season_year = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    conference = db.Column(db.String(50))
    national_title_odds = db.Column(db.String(16), nullable=True)
    # The team's CFP seed (1-12) once the commissioner enters the season's
    # field (`flask cfb cfp-field`); None for every team outside it. The
    # field is the season's seeded rows (games/cfb/services/cfp_field.py).
    cfp_seed = db.Column(db.SmallInteger, nullable=True)

    __table_args__ = (
        db.UniqueConstraint('season_year', 'name', name='uq_cfb_team_season_name'),
    )

    def get_conference(self):
        """Look up conference from master list (in case DB value is stale)."""
        return TEAM_CONFERENCES.get(self.name, self.conference or 'Unknown')

    def __repr__(self):
        return f'<CfbTeam {self.name}>'


class CfbWeek(db.Model):
    """A week in the CFB Survivor season.

    Week N is the Nth Thursday-to-Wednesday week of the season calendar
    (games/cfb/constants.py). 2026: weeks 1-13 regular season, Week 14
    Conference Championship, no Week 15 (Army-Navy, ADR-071), weeks 16-19
    CFP rounds. Only one week is active at a time.
    Week numbers restart every season (``season_year``, ADR-069): read weeks
    through games/cfb/services/weeks.py, never the whole table.
    """
    __tablename__ = 'cfb_week'

    id = db.Column(db.Integer, primary_key=True)
    # The season this week belongs to (ADR-069); unique with week_number.
    season_year = db.Column(db.Integer, nullable=False)
    week_number = db.Column(db.Integer, nullable=False)
    start_date = db.Column(db.DateTime, nullable=False)
    deadline = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=False)
    is_complete = db.Column(db.Boolean, default=False)
    is_playoff_week = db.Column(db.Boolean, default=False)
    round_name = db.Column(db.String(100), nullable=True)
    recap_email_sent = db.Column(db.Boolean, default=False, nullable=False)
    # Set once the season-open "Picks Are Open" announcement has been mailed
    # for this week (games/cfb/services/reminders.send_picks_open_email);
    # latched by run_spread_update when spreads first land on the active week.
    # De-dup lives in this flag, never in a timer cadence.
    picks_open_notified = db.Column(db.Boolean, default=False, nullable=False)
    # Closest reminder window already mailed for this week ('warning'/'final').
    # Written only by the Club Desk (games/cfb/services/desk.py::_mark_sent)
    # once >=1 letter carrying this week's section was delivered; the de-dup
    # guarantee lives in this flag, not in any timer cadence (D24-eng shape).
    last_reminder_type = db.Column(db.String(10), nullable=True)

    __table_args__ = (
        db.UniqueConstraint('season_year', 'week_number',
                            name='uq_cfb_week_season_number'),
    )

    @validates('start_date', 'deadline')
    def _wall_clock(self, _key, value):
        return _pool_wall_clock(value)

    def __repr__(self):
        return f'<CfbWeek {self.week_number}>'


class CfbGame(db.Model):
    """A game within a specific week.

    Stores matchup, spread, scores, and result. The home_team_spread is from
    the home team's perspective (negative = home team favored).

    IMPORTANT: The pick mechanic is outright wins — NOT against the spread.
    The spread is only used as a tiebreaker (cumulative_spread) and
    eligibility filter (16.5+ point favorites are ineligible).
    """
    __tablename__ = 'cfb_game'

    id = db.Column(db.Integer, primary_key=True)
    week_id = db.Column(db.Integer, db.ForeignKey('cfb_week.id'), nullable=False)
    home_team_id = db.Column(db.Integer, db.ForeignKey('cfb_team.id'), nullable=True)
    away_team_id = db.Column(db.Integer, db.ForeignKey('cfb_team.id'), nullable=True)
    # Fallback team names for games involving non-tracked teams
    home_team_name = db.Column(db.String(100), nullable=True)
    away_team_name = db.Column(db.String(100), nullable=True)
    home_team_spread = db.Column(db.Float)
    game_time = db.Column(db.DateTime)
    home_team_won = db.Column(db.Boolean, default=None)
    # No Contest = canceled/postponed-out-of-week; picks on it push (DQ-4).
    is_no_contest = db.Column(db.Boolean, nullable=True, default=False)
    api_event_id = db.Column(db.String(64), nullable=True, index=True)
    home_score = db.Column(db.Integer, nullable=True)
    away_score = db.Column(db.Integer, nullable=True)
    spread_locked_at = db.Column(db.DateTime, nullable=True)

    week = db.relationship('CfbWeek', backref='games')
    home_team = db.relationship('CfbTeam', foreign_keys=[home_team_id], backref='home_games')
    away_team = db.relationship('CfbTeam', foreign_keys=[away_team_id], backref='away_games')

    @validates('game_time')
    def _wall_clock(self, _key, value):
        return _pool_wall_clock(value)

    def get_home_team_display(self):
        """Return display name for the home team."""
        return self.home_team.name if self.home_team else (self.home_team_name or 'TBD')

    def get_away_team_display(self):
        """Return display name for the away team."""
        return self.away_team.name if self.away_team else (self.away_team_name or 'TBD')

    @property
    def is_settled(self):
        """True when the game can no longer affect grading — a winner is
        decided or the game was ruled No Contest. Week-completion checks
        must use this, never ``home_team_won is not None`` alone (DQ-4)."""
        return self.home_team_won is not None or bool(self.is_no_contest)

    def get_spread_for_team(self, team_id):
        """Return spread from team's perspective (negative = favored)."""
        if self.home_team_spread is None:
            return None
        if team_id == self.home_team_id:
            return self.home_team_spread
        return -self.home_team_spread

    def __repr__(self):
        return f'<CfbGame {self.get_away_team_display()} @ {self.get_home_team_display()}>'


class CfbWeekOutcome(db.Model):
    """Per-user outcome snapshot, written when a week completes.

    One row per season enrollment, written by process_week_results in the
    run that completes the week (after revival resolution), inside the
    same transaction that sets ``CfbWeek.is_complete``. SSoT for
    historical lives display (weekly_results) and recap-email recipient /
    elimination logic — per-week lives must never be recomputed from pick
    history, which cannot see no-pick penalties (DQ-2) or revivals (DQ-1).
    """
    __tablename__ = 'cfb_week_outcome'

    id = db.Column(db.Integer, primary_key=True)
    week_id = db.Column(db.Integer, db.ForeignKey('cfb_week.id'),
                        nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'),
                        nullable=False, index=True)
    # State at end of week (post-revival)
    lives_remaining = db.Column(db.Integer, nullable=False)
    is_eliminated = db.Column(db.Boolean, nullable=False, default=False)
    # What this week did to the player
    lost_life = db.Column(db.Boolean, nullable=False, default=False)
    no_pick = db.Column(db.Boolean, nullable=False, default=False)
    revived = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    week = db.relationship('CfbWeek', backref='outcomes')
    user = db.relationship('User')

    __table_args__ = (
        db.UniqueConstraint('week_id', 'user_id', name='unique_cfb_week_outcome'),
    )

    @property
    def eliminated_this_week(self):
        """True when this week's loss was the elimination.

        Prior-week eliminations carry is_eliminated without lost_life;
        revived players carry lost_life without is_eliminated.
        """
        return self.is_eliminated and self.lost_life

    def __repr__(self):
        return f'<CfbWeekOutcome week={self.week_id} user={self.user_id}>'


class CfbPick(db.Model):
    """A user's pick for a specific week.

    One pick per user per week. The user picks a team to win outright.
    is_correct is set after results are processed.
    """
    __tablename__ = 'cfb_pick'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    week_id = db.Column(db.Integer, db.ForeignKey('cfb_week.id'), nullable=False, index=True)
    team_id = db.Column(db.Integer, db.ForeignKey('cfb_team.id'), nullable=False)
    is_correct = db.Column(db.Boolean, default=None)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))

    user = db.relationship('User', backref='cfb_picks')
    week = db.relationship('CfbWeek', backref='picks')
    team = db.relationship('CfbTeam', backref='picks')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'week_id', name='unique_cfb_user_week_pick'),
    )

    def __repr__(self):
        return f'<CfbPick user={self.user_id} week={self.week_id}>'
