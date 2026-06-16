"""add line_id to tokens

Revision ID: a0g1h2i3j4k5
Revises: 9f0g1h2i3j4k
Create Date: 2025-01-27 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a0g1h2i3j4k5'
down_revision: Union[str, None] = '9f0g1h2i3j4k'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - add line_id to tokens table."""
    
    # Добавляем столбец line_id в таблицу tokens
    op.add_column(
        'tokens', 
        sa.Column('line_id', sa.Integer(), nullable=True), 
        schema='USERS'
    )
    
    # Устанавливаем значение по умолчанию line_id = 1 для существующих записей
    op.execute('UPDATE "USERS"."tokens" SET line_id = 1 WHERE line_id IS NULL')
    
    # Делаем столбец NOT NULL
    op.alter_column(
        'tokens', 
        'line_id', 
        nullable=False, 
        schema='USERS'
    )
    
    # Создаем индекс на line_id
    op.create_index(
        op.f('ix_USERS_tokens_line_id'), 
        'tokens', 
        ['line_id'], 
        unique=False, 
        schema='USERS'
    )
    
    # Создаем foreign key constraint
    op.create_foreign_key(
        'fk_tokens_line_id', 
        'tokens', 
        'lines', 
        ['line_id'], 
        ['id'], 
        source_schema='USERS', 
        referent_schema='LINES'
    )


def downgrade() -> None:
    """Downgrade schema - remove line_id from tokens table."""
    
    # Удаляем foreign key constraint
    op.drop_constraint(
        'fk_tokens_line_id', 
        'tokens', 
        schema='USERS', 
        type_='foreignkey'
    )
    
    # Удаляем индекс
    op.drop_index(
        op.f('ix_USERS_tokens_line_id'), 
        table_name='tokens', 
        schema='USERS'
    )
    
    # Удаляем столбец
    op.drop_column('tokens', 'line_id', schema='USERS') 