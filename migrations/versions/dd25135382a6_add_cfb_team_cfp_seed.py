"""cfb_team: the season's CFP field as a seed on the team row

Revision ID: dd25135382a6
Revises: 934d2939fc9b
Create Date: 2026-12-04

``cfp_seed`` (1-12) marks the season's College Football Playoff field,
entered by the commissioner after Selection Day with ``flask cfb
cfp-field``. Nullable with no backfill: NULL is every team outside the
field, which is every team until the field is entered.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'dd25135382a6'
down_revision = '934d2939fc9b'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('cfb_team', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cfp_seed', sa.SmallInteger(), nullable=True))


def downgrade():
    with op.batch_alter_table('cfb_team', schema=None) as batch_op:
        batch_op.drop_column('cfp_seed')
