"""add line_id to product_sku table

Revision ID: 4a6b8c9d0e1f
Revises: 3f5g7h9i0j1k
Create Date: 2025-01-08 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a6b8c9d0e1f'
down_revision: Union[str, None] = '3f5g7h9i0j1k'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Сначала убеждаемся, что есть хотя бы одна запись в таблице lines для значения по умолчанию
    op.execute("""
        INSERT INTO "LINES".lines (id, line_name, is_active, created_at)
        SELECT 1, 'Default Line', true, NOW()
        WHERE NOT EXISTS (SELECT 1 FROM "LINES".lines WHERE id = 1);
    """)
    
    # Добавляем поле line_id как nullable сначала
    op.add_column('product_sku', sa.Column('line_id', sa.Integer(), nullable=True), schema='PRODUCTION')
    
    # Заполняем существующие записи значением по умолчанию (ID = 1)
    op.execute('UPDATE "PRODUCTION".product_sku SET line_id = 1 WHERE line_id IS NULL')
    
    # Теперь делаем поле NOT NULL
    op.alter_column('product_sku', 'line_id', nullable=False, schema='PRODUCTION')
    
    # Создаем индекс для внешнего ключа
    op.create_index(op.f('ix_PRODUCTION_product_sku_line_id'), 'product_sku', ['line_id'], unique=False, schema='PRODUCTION')
    
    # Создаем внешний ключ к таблице lines
    op.create_foreign_key(
        'fk_product_sku_line_id', 
        'product_sku', 
        'lines', 
        ['line_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='LINES'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешний ключ
    op.drop_constraint('fk_product_sku_line_id', 'product_sku', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индекс
    op.drop_index(op.f('ix_PRODUCTION_product_sku_line_id'), table_name='product_sku', schema='PRODUCTION')
    
    # Удаляем поле
    op.drop_column('product_sku', 'line_id', schema='PRODUCTION') 