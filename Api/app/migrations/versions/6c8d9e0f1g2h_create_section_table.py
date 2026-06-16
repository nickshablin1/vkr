"""create section table

Revision ID: 6c8d9e0f1g2h
Revises: 5b7c8d9e0f1g
Create Date: 2025-01-08 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6c8d9e0f1g2h'
down_revision: Union[str, None] = '5b7c8d9e0f1g'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Создаем таблицу section в схеме PRODUCTION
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
    
    # Создаем индекс для внешнего ключа line_id
    op.create_index(
        op.f('ix_PRODUCTION_section_line_id'), 
        'section', 
        ['line_id'], 
        unique=False, 
        schema='PRODUCTION'
    )
    
    # Создаем внешний ключ на таблицу lines
    op.create_foreign_key(
        'fk_section_line_id',
        'section',
        'lines',
        ['line_id'],
        ['id'],
        source_schema='PRODUCTION',
        referent_schema='LINES'
    )
    
    # Создаем базовую запись в таблице section для будущего использования
    op.execute("""
        INSERT INTO "PRODUCTION"."section" (id, line_id, section_name, created_at, is_active)
        VALUES (1, 1, 'Default Section', NOW(), true)
        ON CONFLICT (id) DO NOTHING;
    """)


def downgrade() -> None:
    """Downgrade schema."""
    # Удаляем внешний ключ section -> lines
    op.drop_constraint('fk_section_line_id', 'section', schema='PRODUCTION', type_='foreignkey')
    
    # Удаляем индекс для line_id в section
    op.drop_index(op.f('ix_PRODUCTION_section_line_id'), table_name='section', schema='PRODUCTION')
    
    # Удаляем таблицу section
    op.drop_table('section', schema='PRODUCTION') 