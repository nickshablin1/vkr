"""create sessions table in USERS schema

Revision ID: e1f2g3h4i5j6
Revises: d3e4f5g6h7i8
Create Date: 2025-09-06 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e1f2g3h4i5j6'
down_revision: Union[str, None] = 'd3e4f5g6h7i8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: create USERS.sessions table."""
    # На случай отсутствия схемы USERS
    op.execute('CREATE SCHEMA IF NOT EXISTS "USERS"')

    op.create_table(
        'sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('token', sa.String(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('line_id', sa.Integer(), nullable=False),
        sa.Column('shift_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['USERS.users.id']),
        sa.ForeignKeyConstraint(['line_id'], ['LINES.lines.id']),
        sa.ForeignKeyConstraint(['shift_id'], ['USERS.shifts.id']),
        sa.PrimaryKeyConstraint('id'),
        schema='USERS'
    )


def downgrade() -> None:
    """Downgrade schema: drop USERS.sessions table."""
    op.drop_table('sessions', schema='USERS')


