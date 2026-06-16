"""create plans corrections table

Revision ID: k9l8m7n6o5p4
Revises: a0g1h2i3j4k5
Create Date: 2025-01-11 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'k9l8m7n6o5p4'
down_revision: Union[str, None] = 'a0g1h2i3j4k5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем таблицу plans_corrections в схеме PRODUCTION
    op.create_table(
        'plans_corrections',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('plan_id', sa.Integer(), nullable=False),
        sa.Column('field_name', sa.String(), nullable=False),
        sa.Column('old_value', sa.String(), nullable=True),
        sa.Column('new_value', sa.String(), nullable=True),
        sa.Column('corrector', sa.String(), nullable=False),
        sa.Column('correction_datetime', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['plan_id'], ['PRODUCTION.plans.id'], ),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('plans_corrections', schema='PRODUCTION') 