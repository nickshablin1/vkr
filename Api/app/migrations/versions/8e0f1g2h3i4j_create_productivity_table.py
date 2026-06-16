"""create productivity table

Revision ID: 8e0f1g2h3i4j
Revises: 7d9e0f1g2h3i
Create Date: 2025-01-08 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8e0f1g2h3i4j'
down_revision: Union[str, None] = '7d9e0f1g2h3i'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем таблицу productivity в схеме PRODUCTION
    op.create_table(
        'productivity',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sku_id', sa.Integer(), nullable=False),
        sa.Column('line_id', sa.Integer(), nullable=False),
        sa.Column('casting_productivity', sa.Integer(), nullable=True),
        sa.Column('molding_productivity', sa.Integer(), nullable=True),
        sa.Column('packing_productivity', sa.Integer(), nullable=True),
        sa.Column('multihead_productivity', sa.Integer(), nullable=True),
        sa.Column('total_productivity', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )
    
    # Создаем индексы для внешних ключей
    op.create_index(
        op.f('ix_PRODUCTION_productivity_sku_id'), 
        'productivity', 
        ['sku_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    op.create_index(
        op.f('ix_PRODUCTION_productivity_line_id'), 
        'productivity', 
        ['line_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    
    # Создаем внешние ключи
    op.create_foreign_key(
        'fk_productivity_sku_id',
        'productivity',
        'product_sku',
        ['sku_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='PRODUCTION'
    )
    op.create_foreign_key(
        'fk_productivity_line_id',
        'productivity',
        'lines',
        ['line_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='LINES'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешние ключи
    op.drop_constraint('fk_productivity_line_id', 'productivity', schema='PRODUCTION', type_='foreignkey')
    op.drop_constraint('fk_productivity_sku_id', 'productivity', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индексы
    op.drop_index(op.f('ix_PRODUCTION_productivity_line_id'), table_name='productivity', schema='PRODUCTION')
    op.drop_index(op.f('ix_PRODUCTION_productivity_sku_id'), table_name='productivity', schema='PRODUCTION')
    
    # Удаляем таблицу
    op.drop_table('productivity', schema='PRODUCTION') 