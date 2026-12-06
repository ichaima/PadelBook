"""Match requests, notifications context, and player ratings

Revision ID: 0b3c7d1a8f22
Revises: 0a2b3639b399
Create Date: 2026-12-05 22:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = '0b3c7d1a8f22'
down_revision = '0a2b3639b399'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('rating_count', sa.Integer(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('rating_sum', sa.Integer(), nullable=False, server_default='0'))

    with op.batch_alter_table('matches', schema=None) as batch_op:
        batch_op.add_column(sa.Column('description', sa.String(length=300), nullable=True))

    with op.batch_alter_table('match_participants', schema=None) as batch_op:
        batch_op.add_column(sa.Column('status', sa.String(length=15), nullable=False, server_default='accepted'))
        batch_op.add_column(sa.Column('message', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('responded_at', sa.DateTime(), nullable=True))
        batch_op.create_check_constraint(
            'ck_match_participants_status',
            "status IN ('pending', 'accepted', 'rejected')",
        )

    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('link', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('related_match_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('related_user_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            'fk_notifications_match', 'matches', ['related_match_id'], ['id'], ondelete='SET NULL'
        )
        batch_op.create_foreign_key(
            'fk_notifications_related_user', 'users', ['related_user_id'], ['id'], ondelete='SET NULL'
        )

    op.create_table(
        'match_ratings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('match_id', sa.Integer(), nullable=False),
        sa.Column('rater_id', sa.Integer(), nullable=False),
        sa.Column('ratee_id', sa.Integer(), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('impression', sa.String(length=30), nullable=False),
        sa.Column('comment', sa.String(length=280), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint('score >= 1 AND score <= 5', name='ck_match_ratings_score'),
        sa.CheckConstraint(
            "impression IN ('fair_play', 'great_partner', 'competitive', 'punctual', 'learning')",
            name='ck_match_ratings_impression',
        ),
        sa.ForeignKeyConstraint(['match_id'], ['matches.id']),
        sa.ForeignKeyConstraint(['ratee_id'], ['users.id']),
        sa.ForeignKeyConstraint(['rater_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('match_id', 'rater_id', 'ratee_id', name='uq_match_ratings_once'),
    )
    with op.batch_alter_table('match_ratings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_match_ratings_match_id'), ['match_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_match_ratings_ratee_id'), ['ratee_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_match_ratings_rater_id'), ['rater_id'], unique=False)


def downgrade():
    with op.batch_alter_table('match_ratings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_match_ratings_rater_id'))
        batch_op.drop_index(batch_op.f('ix_match_ratings_ratee_id'))
        batch_op.drop_index(batch_op.f('ix_match_ratings_match_id'))
    op.drop_table('match_ratings')

    with op.batch_alter_table('notifications', schema=None) as batch_op:
        batch_op.drop_constraint('fk_notifications_related_user', type_='foreignkey')
        batch_op.drop_constraint('fk_notifications_match', type_='foreignkey')
        batch_op.drop_column('related_user_id')
        batch_op.drop_column('related_match_id')
        batch_op.drop_column('link')

    with op.batch_alter_table('match_participants', schema=None) as batch_op:
        batch_op.drop_constraint('ck_match_participants_status', type_='check')
        batch_op.drop_column('responded_at')
        batch_op.drop_column('message')
        batch_op.drop_column('status')

    with op.batch_alter_table('matches', schema=None) as batch_op:
        batch_op.drop_column('description')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('rating_sum')
        batch_op.drop_column('rating_count')
