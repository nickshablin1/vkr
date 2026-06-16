"""create shifts table in USERS schema

Revision ID: b2c3d4e5f6g7
Revises: z1a2b3c4d5e6
Create Date: 2025-06-10 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6g7'
down_revision: Union[str, None] = 'z1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # На случай отсутствия схемы USERS в окружении
    op.execute('CREATE SCHEMA IF NOT EXISTS "USERS"')

    # Создаем таблицу shifts
    op.create_table(
        'shifts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('starts_at', sa.Time(), nullable=True),
        sa.Column('ends_at', sa.Time(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='USERS'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('shifts', schema='USERS')


