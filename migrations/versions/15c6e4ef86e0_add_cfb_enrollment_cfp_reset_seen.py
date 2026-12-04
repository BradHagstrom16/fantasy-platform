"""cfb_enrollment: whether the member has watched the CFP reset

Revision ID: 15c6e4ef86e0
Revises: dd25135382a6
Create Date: 2026-12-04

``cfp_reset_seen`` records that the Clean Sheet (games/cfb/DESIGN.md 6.14)
played for this member, so it plays once. False for every existing row: the
moment plays only in the configured season's first playoff week, which had
not opened when this shipped. The server default fills them in one
statement.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '15c6e4ef86e0'
down_revision = 'dd25135382a6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('cfb_enrollment', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cfp_reset_seen', sa.Boolean(),
                                      server_default=sa.text('false'), nullable=False))


def downgrade():
    with op.batch_alter_table('cfb_enrollment', schema=None) as batch_op:
        batch_op.drop_column('cfp_reset_seen')
