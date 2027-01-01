"""users is_history_only

One new column on users: a record that holds a past season for a person who
has not signed up (ADR-088). Nobody can sign in to it, and its name is free
for the person to take. Every existing account is a member, so the backfill
is the server default.

A downgrade loses which accounts are records. Their password stays unusable,
and ``flask golf history park`` left each one a ``history:`` username to find
it by.

Revision ID: b7d3e5f9a214
Revises: 8f2b6d41c7e5
Create Date: 2027-01-01 17:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'b7d3e5f9a214'
down_revision = '8f2b6d41c7e5'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_history_only', sa.Boolean(), nullable=False,
                                      server_default=sa.false()))


def downgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('is_history_only')
