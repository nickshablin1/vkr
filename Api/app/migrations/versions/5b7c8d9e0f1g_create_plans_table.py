"""create plans table

Revision ID: 5b7c8d9e0f1g
Revises: 4a6b8c9d0e1f
Create Date: 2025-01-08 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5b7c8d9e0f1g'
down_revision: Union[str, None] = '4a6b8c9d0e1f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем таблицу plans в схеме PRODUCTION
    op.create_table(
        'plans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sku_id', sa.Integer(), nullable=False),
        sa.Column('value', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('plan_datetime', sa.DateTime(), nullable=False),
        sa.Column('shift', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )
    
    # Создаем индекс для внешнего ключа sku_id
    op.create_index(
        op.f('ix_PRODUCTION_plans_sku_id'), 
        'plans', 
        ['sku_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    
    # Создаем внешний ключ на таблицу product_sku
    op.create_foreign_key(
        'fk_plans_sku_id',
        'plans',
        'product_sku',
        ['sku_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешний ключ
    op.drop_constraint('fk_plans_sku_id', 'plans', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индекс
    op.drop_index(op.f('ix_PRODUCTION_plans_sku_id'), table_name='plans', schema='PRODUCTION')
    
    # Удаляем таблицу
    op.drop_table('plans', schema='PRODUCTION') 