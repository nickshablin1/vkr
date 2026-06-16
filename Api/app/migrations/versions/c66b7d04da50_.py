"""empty message

Revision ID: c66b7d04da50
Revises: 18558474f682
Create Date: 2025-05-25 19:50:55.268654

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c66b7d04da50'
down_revision: Union[str, None] = '18558474f682'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.execute('CREATE SCHEMA IF NOT EXISTS "LINES"')

    op.create_table('lines',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('line_name', sa.String(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    schema='LINES'
    )



def downgrade() -> None:
    """Downgrade schema."""

    op.drop_table('lines', schema='LINES')

    op.execute('DROP SCHEMA IF EXISTS "LINES" CASCADE')
