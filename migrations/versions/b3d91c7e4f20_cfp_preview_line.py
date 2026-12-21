"""cfp preview line

One new table, no change to an existing one: the quarterfinals' early lines,
shown to look at and never picked on (games/cfp/services/preview.py).

Revision ID: b3d91c7e4f20
Revises: a70e818f1e67
Create Date: 2026-12-21 14:45:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'b3d91c7e4f20'
down_revision = 'a70e818f1e67'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cfp_preview_line',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('season_year', sa.Integer(), nullable=False),
        sa.Column('round_number', sa.Integer(), nullable=False),
        sa.Column('slot', sa.Integer(), nullable=False),
        sa.Column('home_team', sa.String(length=100), nullable=False),
        sa.Column('away_team', sa.String(length=100), nullable=False),
        sa.Column('kickoff', sa.DateTime(), nullable=False),
        sa.Column('home_spread', sa.Float(), nullable=True),
        sa.Column('total_points', sa.Float(), nullable=True),
        sa.Column('refreshed_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('season_year', 'round_number', 'slot',
                            name='uq_cfp_preview_line_slot'),
    )


def downgrade():
    op.drop_table('cfp_preview_line')
