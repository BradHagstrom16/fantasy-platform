"""cfp draft pick

One new table, no change to an existing one: a member's quarterfinals draft on
the early lines, which never counts until they save the real sheet
(games/cfp/services/draft.py).

Revision ID: c4e02d9a6b31
Revises: b3d91c7e4f20
Create Date: 2026-12-23 09:30:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'c4e02d9a6b31'
down_revision = 'b3d91c7e4f20'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cfp_draft_pick',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('season_year', sa.Integer(), nullable=False),
        sa.Column('round_number', sa.Integer(), nullable=False),
        sa.Column('slot', sa.Integer(), nullable=False),
        sa.Column('market', sa.String(length=10), nullable=False),
        sa.Column('choice', sa.String(length=100), nullable=True),
        sa.Column('line', sa.Float(), nullable=True),
        sa.Column('rank', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint('rank >= 1', name='ck_cfp_draft_pick_rank_positive'),
        sa.CheckConstraint('(choice IS NULL) = (line IS NULL)',
                           name='ck_cfp_draft_pick_choice_has_line'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'season_year', 'round_number', 'slot', 'market',
                            name='uq_cfp_draft_pick_user_market'),
        sa.UniqueConstraint('user_id', 'season_year', 'round_number', 'rank',
                            name='uq_cfp_draft_pick_user_round_rank'),
    )


def downgrade():
    op.drop_table('cfp_draft_pick')
