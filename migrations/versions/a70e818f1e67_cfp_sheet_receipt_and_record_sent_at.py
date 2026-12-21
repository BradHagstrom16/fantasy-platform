"""cfp sheet receipt and record_sent_at

Two additions for the pool's letters. ``cfp_sheet_receipt`` is the receipt owed
per member per round (the Docket's ADR-070 pattern). ``cfp_game.record_sent_at``
is the once-per-round latch on the record letter. It is deliberately NOT
backfilled: the first round is already played and owes its record letter.

Revision ID: a70e818f1e67
Revises: c81e5f0a7d36
Create Date: 2026-12-20 12:30:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = 'a70e818f1e67'
down_revision = 'c81e5f0a7d36'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'cfp_sheet_receipt',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('season_year', sa.Integer(), nullable=False),
        sa.Column('round_number', sa.Integer(), nullable=False),
        sa.Column('touched_at', sa.DateTime(), nullable=False),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'season_year', 'round_number',
                            name='uq_cfp_sheet_receipt_user_round'),
    )
    with op.batch_alter_table('cfp_sheet_receipt', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_cfp_sheet_receipt_user_id'),
                              ['user_id'], unique=False)

    with op.batch_alter_table('cfp_game', schema=None) as batch_op:
        batch_op.add_column(sa.Column('record_sent_at', sa.DateTime(), nullable=True))


def downgrade():
    with op.batch_alter_table('cfp_game', schema=None) as batch_op:
        batch_op.drop_column('record_sent_at')

    with op.batch_alter_table('cfp_sheet_receipt', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_cfp_sheet_receipt_user_id'))
    op.drop_table('cfp_sheet_receipt')
