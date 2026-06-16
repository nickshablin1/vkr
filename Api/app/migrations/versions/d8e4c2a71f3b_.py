"""empty message

Revision ID: d8e4c2a71f3b
Revises: c66b7d04da50
Create Date: 2024-03-19 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8e4c2a71f3b'
down_revision: Union[str, None] = 'c66b7d04da50'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('tasks_correction',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('task_uuid', sa.String(), nullable=False),
        sa.Column('field_name', sa.String(), nullable=False),
        sa.Column('old_value', sa.String(), nullable=True),
        sa.Column('new_value', sa.String(), nullable=True),
        sa.Column('corrector', sa.String(), nullable=False),
        sa.Column('correction_datetime', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['task_uuid'], ['TASKS.tasks.UUID'], ),
        sa.PrimaryKeyConstraint('id'),
        schema='TASKS'
    )


def downgrade() -> None:
    op.drop_table('tasks_correction', schema='TASKS') 