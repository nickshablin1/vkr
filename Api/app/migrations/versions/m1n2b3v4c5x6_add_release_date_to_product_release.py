"""add release_date to product_release

Revision ID: m1n2b3v4c5x6
Revises: f7g8h9i0j1k2
Create Date: 2025-09-11 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'm1n2b3v4c5x6'
down_revision: Union[str, None] = 'f7g8h9i0j1k2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: add release_date column to PRODUCTION.product_release."""
    op.add_column(
        'product_release',
        sa.Column('release_date', sa.Date(), nullable=True),
        schema='PRODUCTION'
    )


def downgrade() -> None:
    """Downgrade schema: drop release_date column from PRODUCTION.product_release."""
    op.drop_column('product_release', 'release_date', schema='PRODUCTION')


