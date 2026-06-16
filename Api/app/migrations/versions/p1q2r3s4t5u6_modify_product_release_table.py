"""modify product_release table

Revision ID: p1q2r3s4t5u6
Revises: k9l8m7n6o5p4
Create Date: 2025-01-11 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'p1q2r3s4t5u6'
down_revision: Union[str, None] = 'k9l8m7n6o5p4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Изменяем supervisor_id - делаем nullable
    op.alter_column(
        'product_release',
        'supervisor_id',
        existing_type=sa.Integer(),
        nullable=True,
        schema='PRODUCTION'
    )
    
    # Изменяем quantity - меняем тип на Float
    op.alter_column(
        'product_release',
        'quantity',
        existing_type=sa.Integer(),
        type_=sa.Float(),
        existing_nullable=False,
        schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Возвращаем supervisor_id обратно к not null
    op.alter_column(
        'product_release',
        'supervisor_id',
        existing_type=sa.Integer(),
        nullable=False,
        schema='PRODUCTION'
    )
    
    # Возвращаем quantity обратно к Integer
    op.alter_column(
        'product_release',
        'quantity',
        existing_type=sa.Float(),
        type_=sa.Integer(),
        existing_nullable=False,
        schema='PRODUCTION'
    ) 