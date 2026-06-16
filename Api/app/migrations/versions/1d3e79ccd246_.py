"""change equipment_failure_time to datetime

Revision ID: 1d3e79ccd246
Revises: 6a04201b1b80
Create Date: 2025-06-06 10:34:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1d3e79ccd246'
down_revision: Union[str, None] = '6a04201b1b80'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Сначала создаем временную колонку
    op.add_column('tasks', sa.Column('equipment_failure_time_new', sa.DateTime(), nullable=True), schema='TASKS')
    
    # Копируем данные, преобразуя time в datetime с учетом task_creation_datetime и task_close_datetime
    op.execute("""
        UPDATE "TASKS".tasks 
        SET equipment_failure_time_new = (
            CASE
                -- Когда есть task_close_datetime, используем его как ориентир
                WHEN task_close_datetime IS NOT NULL THEN
                    CASE
                        -- Если время отказа между временем создания и закрытия в тот же день
                        WHEN task_creation_datetime::time <= equipment_failure_time 
                             AND equipment_failure_time <= task_close_datetime::time
                             AND task_creation_datetime::date = task_close_datetime::date
                        THEN task_creation_datetime::date + equipment_failure_time
                        
                        -- Если время отказа меньше времени создания, и задача закрыта в тот же день
                        WHEN equipment_failure_time < task_creation_datetime::time
                             AND task_creation_datetime::date = task_close_datetime::date
                        THEN task_creation_datetime::date + equipment_failure_time
                        
                        -- Если время отказа больше времени закрытия, и есть разница в датах
                        WHEN equipment_failure_time > task_close_datetime::time
                             AND task_creation_datetime::date < task_close_datetime::date
                        THEN task_creation_datetime::date + equipment_failure_time
                        
                        -- В остальных случаях используем дату создания + 1 день
                        ELSE task_creation_datetime::date + interval '1 day' + equipment_failure_time
                    END
                
                -- Когда нет task_close_datetime, ориентируемся только на task_creation_datetime
                ELSE
                    CASE
                        -- Если время отказа меньше времени создания, добавляем день
                        WHEN equipment_failure_time < task_creation_datetime::time
                        THEN task_creation_datetime::date + interval '1 day' + equipment_failure_time
                        
                        -- Иначе используем текущую дату
                        ELSE task_creation_datetime::date + equipment_failure_time
                    END
            END
        )
        WHERE equipment_failure_time IS NOT NULL 
        AND task_creation_datetime IS NOT NULL
    """)
    
    # Удаляем старую колонку
    op.drop_column('tasks', 'equipment_failure_time', schema='TASKS')
    
    # Переименовываем новую колонку
    op.alter_column('tasks', 'equipment_failure_time_new', new_column_name='equipment_failure_time', schema='TASKS')


def downgrade() -> None:
    # При откате преобразуем datetime обратно в time
    op.add_column('tasks', sa.Column('equipment_failure_time_old', sa.Time(), nullable=True), schema='TASKS')
    
    op.execute("""
        UPDATE "TASKS".tasks 
        SET equipment_failure_time_old = equipment_failure_time::time
        WHERE equipment_failure_time IS NOT NULL
    """)
    
    op.drop_column('tasks', 'equipment_failure_time', schema='TASKS')
    op.alter_column('tasks', 'equipment_failure_time_old', new_column_name='equipment_failure_time', schema='TASKS')
