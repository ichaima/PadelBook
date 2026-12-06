"""Online payment enforcement, promo codes, club reviews, and match chat

Revision ID: 0c4e9a2b1d55
Revises: 0b3c7d1a8f22
Create Date: 2026-12-05 22:45:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '0c4e9a2b1d55'
down_revision = '0b3c7d1a8f22'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('payments', schema=None) as batch_op:
        batch_op.add_column(sa.Column('discount_amount', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0.00'))
        batch_op.add_column(sa.Column('promo_code', sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column('card_brand', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('card_last4', sa.String(length=4), nullable=True))

    op.create_table(
        'club_reviews',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('club_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('comment', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint('score >= 1 AND score <= 5', name='ck_club_reviews_score'),
        sa.ForeignKeyConstraint(['club_id'], ['clubs.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('club_id', 'user_id', name='uq_club_reviews_once'),
    )
    with op.batch_alter_table('club_reviews', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_club_reviews_club_id'), ['club_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_club_reviews_user_id'), ['user_id'], unique=False)

    op.create_table(
        'match_comments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('match_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('content', sa.String(length=300), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['match_id'], ['matches.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('match_comments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_match_comments_match_id'), ['match_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_match_comments_user_id'), ['user_id'], unique=False)


def downgrade():
    with op.batch_alter_table('match_comments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_match_comments_user_id'))
        batch_op.drop_index(batch_op.f('ix_match_comments_match_id'))
    op.drop_table('match_comments')

    with op.batch_alter_table('club_reviews', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_club_reviews_user_id'))
        batch_op.drop_index(batch_op.f('ix_club_reviews_club_id'))
    op.drop_table('club_reviews')

    with op.batch_alter_table('payments', schema=None) as batch_op:
        batch_op.drop_column('card_last4')
        batch_op.drop_column('card_brand')
        batch_op.drop_column('promo_code')
        batch_op.drop_column('discount_amount')
