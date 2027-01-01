"""golf league blurb

One new column on golf_league: the line that says whose sheet it is on the join
page. It was a constant in code; on the row, The Tab can change it. Both
leagues' lines are written here as literals, so this migration never changes
with games/golf/constants.py.

Revision ID: 8f2b6d41c7e5
Revises: c4e02d9a6b31
Create Date: 2027-01-01 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = '8f2b6d41c7e5'
down_revision = 'c4e02d9a6b31'
branch_labels = None
depends_on = None

BLURBS = {'handicap': "Brad's pool.", 'pollyanna': "Tom T's pool."}


def upgrade():
    with op.batch_alter_table('golf_league', schema=None) as batch_op:
        batch_op.add_column(sa.Column('blurb', sa.String(length=120), nullable=True))

    league = sa.table('golf_league', sa.column('slug'), sa.column('blurb'))
    for slug, blurb in BLURBS.items():
        op.execute(league.update().where(league.c.slug == slug).values(blurb=blurb))

    with op.batch_alter_table('golf_league', schema=None) as batch_op:
        batch_op.alter_column('blurb', existing_type=sa.String(length=120), nullable=False)


def downgrade():
    with op.batch_alter_table('golf_league', schema=None) as batch_op:
        batch_op.drop_column('blurb')
