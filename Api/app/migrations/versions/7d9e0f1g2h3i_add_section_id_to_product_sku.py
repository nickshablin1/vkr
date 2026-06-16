"""add section_id to product_sku

Revision ID: 7d9e0f1g2h3i
Revises: 6c8d9e0f1g2h
Create Date: 2025-01-08 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d9e0f1g2h3i'
down_revision: Union[str, None] = '6c8d9e0f1g2h'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Добавляем столбец section_id в таблицу product_sku
    # Сначала добавляем как nullable для существующих записей
    op.add_column('product_sku', sa.Column('section_id', sa.Integer(), nullable=True), schema='PRODUCTION')
    
    # Устанавливаем дефолтное значение для существующих записей
    # Используем id=1, который был создан в предыдущей миграции
    op.execute('UPDATE "PRODUCTION"."product_sku" SET section_id = 1 WHERE section_id IS NULL')
    
    # Делаем столбец NOT NULL
    op.alter_column('product_sku', 'section_id', nullable=False, schema='PRODUCTION')
    
    # Создаем индекс для внешнего ключа section_id
    op.create_index(
        op.f('ix_PRODUCTION_product_sku_section_id'), 
        'product_sku', 
        ['section_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    
    # Создаем внешний ключ между product_sku и section
    op.create_foreign_key(
        'fk_product_sku_section_id',
        'product_sku',
        'section',
        ['section_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешний ключ product_sku -> section
    op.drop_constraint('fk_product_sku_section_id', 'product_sku', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индекс для section_id в product_sku
    op.drop_index(op.f('ix_PRODUCTION_product_sku_section_id'), table_name='product_sku', schema='PRODUCTION')
    
    # Удаляем столбец section_id из product_sku
    op.drop_column('product_sku', 'section_id', schema='PRODUCTION') 