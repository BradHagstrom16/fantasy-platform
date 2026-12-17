"""cfp game announced_at

The once-per-round latch on the "picks are open" letter. Every game already on
the board belongs to a round announced by hand (the first round, 2026-12-17),
so the backfill latches it: the morning run must not announce it again.

Revision ID: c81e5f0a7d36
Revises: 014d85c334d9
Create Date: 2026-12-17 14:20:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'c81e5f0a7d36'
down_revision = '014d85c334d9'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('cfp_game', schema=None) as batch_op:
        batch_op.add_column(sa.Column('announced_at', sa.DateTime(), nullable=True))

    cfp_game = sa.table('cfp_game', sa.column('announced_at', sa.DateTime()),
                        sa.column('created_at', sa.DateTime()))
    op.execute(cfp_game.update().values(announced_at=cfp_game.c.created_at))


def downgrade():
    with op.batch_alter_table('cfp_game', schema=None) as batch_op:
        batch_op.drop_column('announced_at')
