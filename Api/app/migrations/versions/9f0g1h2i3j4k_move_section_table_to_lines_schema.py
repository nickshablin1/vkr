"""move section table to lines schema

Revision ID: 9f0g1h2i3j4k
Revises: 8e0f1g2h3i4j
Create Date: 2025-01-27 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9f0g1h2i3j4k'
down_revision: Union[str, None] = '8e0f1g2h3i4j'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - move section table to LINES schema."""
    
    # 1. Создаем новую таблицу section в схеме LINES
    op.create_table(
        'section',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('line_id', sa.Integer(), nullable=False),
        sa.Column('section_name', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='LINES'
    )
    
    # 2. Создаем индекс на line_id
    op.create_index(
        op.f('ix_LINES_section_line_id'), 
        'section', 
        ['line_id'], 
        unique=False, 
        schema='LINES'
    )
    
    # 3. Создаем foreign key constraint для line_id в новой таблице
    op.create_foreign_key(
        'fk_section_line_id', 
        'section', 
        'lines', 
        ['line_id'], 
        ['id'], 
        source_schema='LINES', 
        referent_schema='LINES'
    )
    
    # 4. Копируем данные из PRODUCTION.section в LINES.section
    op.execute("""
        INSERT INTO "LINES"."section" (id, line_id, section_name, created_at, is_active)
        SELECT id, line_id, section_name, created_at, is_active
        FROM "PRODUCTION"."section"
    """)
    
    # 5. Обновляем foreign key constraint в product_sku
    # Сначала удаляем старый constraint
    op.drop_constraint(
        'fk_product_sku_section_id', 
        'product_sku', 
        schema='PRODUCTION', 
        type_='foreignkey'
    )
    
    # Создаем новый constraint, ссылающийся на LINES.section
    op.create_foreign_key(
        'fk_product_sku_section_id', 
        'product_sku', 
        'section', 
        ['section_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='LINES'
    )
    
    # 6. Удаляем старую таблицу PRODUCTION.section
    # Сначала удаляем foreign key constraint
    op.drop_constraint(
        'fk_section_line_id', 
        'section', 
        schema='PRODUCTION', 
        type_='foreignkey'
    )
    
    # Удаляем индекс
    op.drop_index(
        op.f('ix_PRODUCTION_section_line_id'), 
        table_name='section', 
        schema='PRODUCTION'
    )
    
    # Удаляем саму таблицу
    op.drop_table('section', schema='PRODUCTION')


def downgrade() -> None:
    """Downgrade schema - move section table back to PRODUCTION schema."""
    
    # 1. Создаем таблицу section обратно в схеме PRODUCTION
    op.create_table(
        'section',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('line_id', sa.Integer(), nullable=False),
        sa.Column('section_name', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='PRODUCTION'
    )
    
    # 2. Создаем индекс на line_id
    op.create_index(
        op.f('ix_PRODUCTION_section_line_id'), 
        'section', 
        ['line_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    
    # 3. Создаем foreign key constraint для line_id
    op.create_foreign_key(
        'fk_section_line_id', 
        'section', 
        'lines', 
        ['line_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='LINES'
    )
    
    # 4. Копируем данные из LINES.section обратно в PRODUCTION.section
    op.execute("""
        INSERT INTO "PRODUCTION"."section" (id, line_id, section_name, created_at, is_active)
        SELECT id, line_id, section_name, created_at, is_active
        FROM "LINES"."section"
    """)
    
    # 5. Обновляем foreign key constraint в product_sku обратно
    # Удаляем constraint, ссылающийся на LINES.section
    op.drop_constraint(
        'fk_product_sku_section_id', 
        'product_sku', 
        schema='PRODUCTION', 
        type_='foreignkey'
    )
    
    # Создаем constraint, ссылающийся на PRODUCTION.section
    op.create_foreign_key(
        'fk_product_sku_section_id', 
        'product_sku', 
        'section', 
        ['section_id'], 
        ['id'], 
        source_schema='PRODUCTION', 
        referent_schema='PRODUCTION'
    )
    
    # 6. Удаляем таблицу LINES.section
    # Удаляем foreign key constraint
    op.drop_constraint(
        'fk_section_line_id', 
        'section', 
        schema='LINES', 
        type_='foreignkey'
    )
    
    # Удаляем индекс
    op.drop_index(
        op.f('ix_LINES_section_line_id'), 
        table_name='section', 
        schema='LINES'
    )
    
    # Удаляем таблицу
    op.drop_table('section', schema='LINES') 