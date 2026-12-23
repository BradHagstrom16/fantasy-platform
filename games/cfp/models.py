"""
CFP Confidence Pool — Database Models
=====================================
Six tables and no results table: standings are derived from picks and
final scores on every read (services/standings.py). CfpSheetReceipt only
tracks which sheet receipts are owed (services/receipts.py); CfpPreviewLine
holds early lines (services/preview.py) and CfpDraftPick the drafts made on
them, which never count (services/draft.py).

Every datetime column stores naive UTC (the Docket's D6 contract).
"""
from datetime import UTC, datetime

from extensions import db
from games.docket.utils import to_naive_utc


def _utc_now():
    """Audit timestamps: the real wall clock, never the fake-now seam."""
    return to_naive_utc(datetime.now(UTC))


class CfpEnrollment(db.Model):
    """A member's entry in one season's pool."""
    __tablename__ = 'cfp_enrollment'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    season_year = db.Column(db.Integer, nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    has_paid = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    user = db.relationship('User', backref='cfp_enrollments')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'season_year',
                            name='uq_cfp_enrollment_user_season'),
    )

    def get_display_name(self):
        return self.user.get_display_name()

    def __repr__(self):
        return f'<CfpEnrollment user={self.user_id} season={self.season_year}>'


class CfpGame(db.Model):
    """One playoff game with both its lines.

    Lines are required: a round is imported whole, with every line in hand,
    and nothing rewrites one afterwards. ``home_spread`` is from the stored
    home team's side (negative = home favored). ``is_final`` is written by
    the scores pass or the admin and never overwritten by the feed.
    """
    __tablename__ = 'cfp_game'

    id = db.Column(db.Integer, primary_key=True)
    season_year = db.Column(db.Integer, nullable=False)
    round_number = db.Column(db.Integer, nullable=False)
    api_event_id = db.Column(db.String(64), unique=True, nullable=False)
    home_team = db.Column(db.String(100), nullable=False)
    away_team = db.Column(db.String(100), nullable=False)
    kickoff = db.Column(db.DateTime, nullable=False)

    home_spread = db.Column(db.Float, nullable=False)
    spread_book = db.Column(db.String(40), nullable=False)
    total_points = db.Column(db.Float, nullable=False)
    total_book = db.Column(db.String(40), nullable=False)

    home_score = db.Column(db.Integer, nullable=True)
    away_score = db.Column(db.Integer, nullable=True)
    is_final = db.Column(db.Boolean, nullable=False, default=False)
    no_contest = db.Column(db.Boolean, nullable=False, default=False)
    nc_reason = db.Column(db.String(200), nullable=True)

    # The closest reminder already mailed for this game's day. Written only on
    # the day's first game (services/reminders.py).
    last_reminder_tier = db.Column(db.String(10), nullable=True)

    # When the members were told this game's round is open. Written on every
    # game of the round at once (services/notifications.py).
    announced_at = db.Column(db.DateTime, nullable=True)

    # When the members were sent their record for this game's round. Written
    # on every game of the round at once (services/record.py).
    record_sent_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    __table_args__ = (
        db.Index('ix_cfp_game_season_round', 'season_year', 'round_number'),
        db.CheckConstraint('round_number >= 1 AND round_number <= 4',
                           name='ck_cfp_game_round_range'),
        db.CheckConstraint(
            'NOT is_final OR (home_score IS NOT NULL AND away_score IS NOT NULL)',
            name='ck_cfp_game_final_has_scores'),
    )

    @property
    def is_settled(self):
        return self.is_final or self.no_contest

    def __repr__(self):
        return f'<CfpGame R{self.round_number} {self.away_team} @ {self.home_team}>'


class CfpPreviewLine(db.Model):
    """One matchup of a round that has not posted, at the market's early lines
    (services/preview.py). Nothing grades or mails from it, only a draft can be
    made on it, and unlike a ``CfpGame`` it is rewritten every morning. ``slot``
    is the game's place in ``rounds.matchup_slots``. A market with no line is
    NULL.
    """
    __tablename__ = 'cfp_preview_line'

    id = db.Column(db.Integer, primary_key=True)
    season_year = db.Column(db.Integer, nullable=False)
    round_number = db.Column(db.Integer, nullable=False)
    slot = db.Column(db.Integer, nullable=False)
    home_team = db.Column(db.String(100), nullable=False)
    away_team = db.Column(db.String(100), nullable=False)
    kickoff = db.Column(db.DateTime, nullable=False)
    home_spread = db.Column(db.Float, nullable=True)
    total_points = db.Column(db.Float, nullable=True)
    refreshed_at = db.Column(db.DateTime, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('season_year', 'round_number', 'slot',
                            name='uq_cfp_preview_line_slot'),
    )

    def __repr__(self):
        return f'<CfpPreviewLine R{self.round_number} {self.away_team} @ {self.home_team}>'


class CfpDraftPick(db.Model):
    """One market of a member's draft on the early lines (services/draft.py).
    It never counts: the real sheet opens filled in from it, and only a save
    there writes a ``CfpPick``.

    ``choice`` is the team's name on a spread, else 'over' or 'under', and
    NULL while open. Never 'home' or 'away': the early board and the final one
    can disagree on who is home. ``line`` is the choice's own number when the
    draft was saved.
    """
    __tablename__ = 'cfp_draft_pick'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.id'), nullable=False)
    season_year = db.Column(db.Integer, nullable=False)
    round_number = db.Column(db.Integer, nullable=False)
    slot = db.Column(db.Integer, nullable=False)
    market = db.Column(db.String(10), nullable=False)   # 'spread' | 'total'
    choice = db.Column(db.String(100), nullable=True)
    line = db.Column(db.Float, nullable=True)
    rank = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    user = db.relationship('User', foreign_keys=[user_id])

    __table_args__ = (
        db.UniqueConstraint('user_id', 'season_year', 'round_number', 'slot', 'market',
                            name='uq_cfp_draft_pick_user_market'),
        db.UniqueConstraint('user_id', 'season_year', 'round_number', 'rank',
                            name='uq_cfp_draft_pick_user_round_rank'),
        db.CheckConstraint('rank >= 1', name='ck_cfp_draft_pick_rank_positive'),
        db.CheckConstraint('(choice IS NULL) = (line IS NULL)',
                           name='ck_cfp_draft_pick_choice_has_line'),
    )

    def __repr__(self):
        return (f'<CfpDraftPick u{self.user_id} R{self.round_number} '
                f'#{self.rank} {self.market}/{self.choice}>')


class CfpPick(db.Model):
    """One market on one member's sheet: the number on it, and the side.

    A saved sheet always holds a row for every market of its round, so the
    numbers are a full run from 1 to N. ``side`` is NULL until the member
    takes one; a row still NULL at kickoff is a missed pick, and its number
    is spent.
    """
    __tablename__ = 'cfp_pick'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.id'), nullable=False)
    season_year = db.Column(db.Integer, nullable=False)
    round_number = db.Column(db.Integer, nullable=False)
    game_id = db.Column(
        db.Integer, db.ForeignKey('cfp_game.id'), nullable=False, index=True)
    market = db.Column(db.String(10), nullable=False)   # 'spread' | 'total'
    side = db.Column(db.String(10), nullable=True)
    rank = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    user = db.relationship('User', foreign_keys=[user_id])
    game = db.relationship('CfpGame', foreign_keys=[game_id])

    __table_args__ = (
        db.UniqueConstraint('user_id', 'game_id', 'market',
                            name='uq_cfp_pick_user_market'),
        db.UniqueConstraint('user_id', 'season_year', 'round_number', 'rank',
                            name='uq_cfp_pick_user_round_rank'),
        db.CheckConstraint('rank >= 1', name='ck_cfp_pick_rank_positive'),
    )

    def __repr__(self):
        return (f'<CfpPick u{self.user_id} R{self.round_number} '
                f'#{self.rank} {self.market}/{self.side}>')


class CfpSheetReceipt(db.Model):
    """The receipt owed for one member's sheet in one round (the Docket's
    ADR-070, services/receipts.py).

    ``touched_at`` is the member's last save of the round's sheet;
    ``sent_at`` is when the Club Desk last mailed it. The receipt is OWED
    while ``sent_at`` is null or behind ``touched_at``.
    """
    __tablename__ = 'cfp_sheet_receipt'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    season_year = db.Column(db.Integer, nullable=False)
    round_number = db.Column(db.Integer, nullable=False)
    touched_at = db.Column(db.DateTime, nullable=False)
    sent_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)

    user = db.relationship('User', foreign_keys=[user_id])

    __table_args__ = (
        db.UniqueConstraint('user_id', 'season_year', 'round_number',
                            name='uq_cfp_sheet_receipt_user_round'),
    )

    def __repr__(self):
        return f'<CfpSheetReceipt u{self.user_id} R{self.round_number}>'
