"""create product_release table

Revision ID: 2e4f6g8h9j0k
Revises: a1b2c3d4e5f6
Create Date: 2025-01-07 21:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2e4f6g8h9j0k'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем схему PRODUCTION если не существует
    op.execute('CREATE SCHEMA IF NOT EXISTS "PRODUCTION"')
    
    # Создаем таблицу product_release
    op.create_table('product_release',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('sku_id', sa.Integer(), nullable=False),
        sa.Column('line_id', sa.Integer(), nullable=False),
        sa.Column('supervisor_id', sa.Integer(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('shift', sa.DateTime(), nullable=False),
        sa.Column('type', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )
    
    # Создаем индексы для внешних ключей
    op.create_index(op.f('ix_PRODUCTION_product_release_sku_id'), 'product_release', ['sku_id'], unique=False, schema='PRODUCTION')
    op.create_index(op.f('ix_PRODUCTION_product_release_line_id'), 'product_release', ['line_id'], unique=False, schema='PRODUCTION')
    op.create_index(op.f('ix_PRODUCTION_product_release_supervisor_id'), 'product_release', ['supervisor_id'], unique=False, schema='PRODUCTION')
    
    # Создаем внешние ключи
    op.create_foreign_key(
        'fk_product_release_sku_id', 
        'product_release', 
        'product_sku', 
        ['sku_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='PRODUCTION'
    )
    op.create_foreign_key(
        'fk_product_release_line_id', 
        'product_release', 
        'lines', 
        ['line_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='LINES'
    )
    op.create_foreign_key(
        'fk_product_release_supervisor_id', 
        'product_release', 
        'users', 
        ['supervisor_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='USERS'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешние ключи
    op.drop_constraint('fk_product_release_supervisor_id', 'product_release', schema='PRODUCTION', type_='foreignkey')
    op.drop_constraint('fk_product_release_line_id', 'product_release', schema='PRODUCTION', type_='foreignkey')
    op.drop_constraint('fk_product_release_sku_id', 'product_release', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индексы
    op.drop_index(op.f('ix_PRODUCTION_product_release_supervisor_id'), table_name='product_release', schema='PRODUCTION')
    op.drop_index(op.f('ix_PRODUCTION_product_release_line_id'), table_name='product_release', schema='PRODUCTION')
    op.drop_index(op.f('ix_PRODUCTION_product_release_sku_id'), table_name='product_release', schema='PRODUCTION')
    
    # Удаляем таблицу
    op.drop_table('product_release', schema='PRODUCTION') 