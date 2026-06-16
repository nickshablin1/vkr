"""remove sku_id from productivity

Revision ID: q2w3e4r5t6y7
Revises: p1q2r3s4t5u6
Create Date: 2025-03-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'q2w3e4r5t6y7'
down_revision: Union[str, None] = 'p1q2r3s4t5u6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - remove sku_id column from PRODUCTION.productivity."""

    # 1) Drop FK constraint if exists
    op.drop_constraint(
        'fk_productivity_sku_id',
        'productivity',
        schema='PRODUCTION',
        type_='foreignkey'
    )

    # 2) Drop index on sku_id
    op.drop_index(
        op.f('ix_PRODUCTION_productivity_sku_id'),
        table_name='productivity',
        schema='PRODUCTION'
    )

    # 3) Drop column sku_id
    op.drop_column('productivity', 'sku_id', schema='PRODUCTION')


def downgrade() -> None:
    """Downgrade schema - restore sku_id column to PRODUCTION.productivity."""

    # 1) Add column back (nullable to safely restore without data backfill)
    op.add_column(
        'productivity',
        sa.Column('sku_id', sa.Integer(), nullable=True),
        schema='PRODUCTION'
    )

    # 2) Recreate index
    op.create_index(
        op.f('ix_PRODUCTION_productivity_sku_id'),
        'productivity',
        ['sku_id'],
        unique=False,
        schema='PRODUCTION'
    )

    # 3) Recreate FK constraint
    op.create_foreign_key(
        'fk_productivity_sku_id',
        'productivity',
        'product_sku',
        ['sku_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='PRODUCTION'
    )


