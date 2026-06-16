"""empty message

Revision ID: 95eec66270d3
Revises: 
Create Date: 2025-04-03 17:29:24.649685

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa



revision: str = '95eec66270d3'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.execute('CREATE SCHEMA IF NOT EXISTS "TASKS"')
    op.execute('CREATE SCHEMA IF NOT EXISTS "USERS"')

    op.create_table('tasks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('UUID', sa.String(), nullable=False),
    sa.Column('task_creation_datetime', sa.DateTime(), nullable=True),
    sa.Column('task_close_datetime', sa.DateTime(), nullable=True),
    sa.Column('equipment_failure_time', sa.Time(), nullable=True),
    sa.Column('equipment_failure_info', sa.String(), nullable=True),
    sa.Column('equipment_failure_reason', sa.String(), nullable=True),
    sa.Column('audio_name', sa.String(), nullable=True),
    sa.Column('supervisor_id', sa.Integer(), nullable=True),
    sa.Column('line_id', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('UUID'),
    schema='TASKS'
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('full_name', sa.String(), nullable=False),
    sa.Column('login', sa.String(), nullable=False),
    sa.Column('password', sa.String(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('role', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('login'),
    schema='USERS'
    )
    op.create_table('tokens',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('token', sa.String(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expired_at', sa.DateTime(), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['USERS.users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    schema='USERS'
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_table('tokens', schema='USERS')
    op.drop_table('users', schema='USERS')
    op.drop_table('tasks', schema='TASKS')

    op.execute('DROP SCHEMA IF EXISTS "TASKS" CASCADE')
    op.execute('DROP SCHEMA IF EXISTS "USERS" CASCADE')
