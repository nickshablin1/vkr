"""create prodaction schema

Revision ID: a1b2c3d4e5f6
Revises: 1d3e79ccd246
Create Date: 2025-01-04 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '1d3e79ccd246'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем схему PRODUCTION
    op.execute("CREATE SCHEMA IF NOT EXISTS \"PRODUCTION\"")
    
    # Создаем таблицу product_sku в схеме PRODUCTION
    op.create_table(
        'product_sku',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем таблицу product_sku
    op.drop_table('product_sku', schema='PRODUCTION')
    
    # Удаляем схему PRODUCTION
    op.execute("DROP SCHEMA IF EXISTS \"PRODUCTION\" CASCADE") 