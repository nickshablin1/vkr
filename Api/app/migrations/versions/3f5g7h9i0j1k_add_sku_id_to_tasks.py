"""add sku_id to tasks table

Revision ID: 3f5g7h9i0j1k
Revises: 2e4f6g8h9j0k
Create Date: 2025-01-07 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f5g7h9i0j1k'
down_revision: Union[str, None] = '2e4f6g8h9j0k'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Сначала создаем продукт SKU по умолчанию, если он не существует
    op.execute("""
        INSERT INTO "PRODUCTION".product_sku (name, is_active, created_at)
        SELECT 'Default Product', true, NOW()
        WHERE NOT EXISTS (SELECT 1 FROM "PRODUCTION".product_sku WHERE id = 1);
    """)
    
    # Добавляем поле sku_id как nullable сначала
    op.add_column('tasks', sa.Column('sku_id', sa.Integer(), nullable=True), schema='TASKS')
    
    # Заполняем существующие записи значением по умолчанию (ID = 1)
    op.execute('UPDATE "TASKS".tasks SET sku_id = 1 WHERE sku_id IS NULL')
    
    # Теперь делаем поле NOT NULL
    op.alter_column('tasks', 'sku_id', nullable=False, schema='TASKS')
    
    # Создаем индекс для внешнего ключа
    op.create_index(op.f('ix_TASKS_tasks_sku_id'), 'tasks', ['sku_id'], unique=False, schema='TASKS')
    
    # Создаем внешний ключ к таблице product_sku
    op.create_foreign_key(
        'fk_tasks_sku_id', 
        'tasks', 
        'product_sku', 
        ['sku_id'], 
        ['id'], 
        source_schema='TASKS', 
        referent_schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешний ключ
    op.drop_constraint('fk_tasks_sku_id', 'tasks', schema='TASKS', type_='foreignkey')
    
    # Удаляем индекс
    op.drop_index(op.f('ix_TASKS_tasks_sku_id'), table_name='tasks', schema='TASKS')
    
    # Удаляем поле
    op.drop_column('tasks', 'sku_id', schema='TASKS') 