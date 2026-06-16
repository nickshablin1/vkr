"""add unique index to USERS.sessions.token

Revision ID: f7g8h9i0j1k2
Revises: e1f2g3h4i5j6
Create Date: 2025-09-06 00:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7g8h9i0j1k2'
down_revision: Union[str, None] = 'e1f2g3h4i5j6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        constraint_name='uq_USERS_sessions_token',
        table_name='sessions',
        columns=['token'],
        schema='USERS'
    )


def downgrade() -> None:
    op.drop_constraint(
        constraint_name='uq_USERS_sessions_token',
        table_name='sessions',
        type_='unique',
        schema='USERS'
    )


