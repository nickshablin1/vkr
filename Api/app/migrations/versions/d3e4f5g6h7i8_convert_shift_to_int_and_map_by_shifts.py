"""convert shift datetime to int using USERS.shifts ranges

Revision ID: d3e4f5g6h7i8
Revises: b2c3d4e5f6g7
Create Date: 2025-06-10 15:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd3e4f5g6h7i8'
down_revision: Union[str, None] = 'b2c3d4e5f6g7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: shift datetime -> int and backfill by USERS.shifts ranges."""
    # 0) Гарантируем, что в USERS.shifts есть хотя бы одна запись, чтобы фоллбэк мог сработать
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM "USERS"."shifts") THEN
                INSERT INTO "USERS"."shifts" (id, name, created_at, starts_at, ends_at, is_active)
                VALUES (1, 'Auto shift', NOW(), TIME '00:00', TIME '00:00', TRUE);
            END IF;
        END
        $$;
        """
    )
    # 1) Добавляем временные int-колонки
    with op.batch_alter_table('product_release', schema='PRODUCTION') as batch_op:
        batch_op.add_column(sa.Column('shift_tmp', sa.Integer(), nullable=True))
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.add_column(sa.Column('shift_tmp', sa.Integer(), nullable=True))

    # 2) Заполняем shift_tmp на основе USERS.shifts
    # Логика выбора смены:
    # - Нормальный диапазон (starts_at <= ends_at): t::time BETWEEN starts_at AND ends_at
    # - Переливающийся (starts_at > ends_at): t::time >= starts_at OR t::time < ends_at
    op.execute(
        """
        WITH chosen AS (
            SELECT pr.id,
                   s.id AS shift_id,
                   ROW_NUMBER() OVER (
                       PARTITION BY pr.id
                       ORDER BY CASE
                           WHEN s.starts_at <= s.ends_at
                                AND pr.shift::time >= s.starts_at AND pr.shift::time <= s.ends_at THEN 1
                           WHEN s.starts_at > s.ends_at
                                AND (pr.shift::time >= s.starts_at OR pr.shift::time < s.ends_at) THEN 1
                           ELSE 2
                       END
                   ) AS rn
            FROM "PRODUCTION"."product_release" pr
            CROSS JOIN "USERS"."shifts" s
            WHERE pr.shift IS NOT NULL
        )
        UPDATE "PRODUCTION"."product_release" pr
        SET shift_tmp = c.shift_id
        FROM chosen c
        WHERE pr.id = c.id AND c.rn = 1;
        """
    )

    op.execute(
        """
        WITH chosen AS (
            SELECT p.id,
                   s.id AS shift_id,
                   ROW_NUMBER() OVER (
                       PARTITION BY p.id
                       ORDER BY CASE
                           WHEN s.starts_at <= s.ends_at
                                AND p.shift::time >= s.starts_at AND p.shift::time <= s.ends_at THEN 1
                           WHEN s.starts_at > s.ends_at
                                AND (p.shift::time >= s.starts_at OR p.shift::time < s.ends_at) THEN 1
                           ELSE 2
                       END
                   ) AS rn
            FROM "PRODUCTION"."plans" p
            CROSS JOIN "USERS"."shifts" s
            WHERE p.shift IS NOT NULL
        )
        UPDATE "PRODUCTION"."plans" p
        SET shift_tmp = c.shift_id
        FROM chosen c
        WHERE p.id = c.id AND c.rn = 1;
        """
    )

    # 2.1) Добивка: если не удалось сопоставить по полю shift, пробуем по created_at/plan_datetime
    op.execute(
        """
        WITH chosen AS (
            SELECT pr.id,
                   s.id AS shift_id,
                   ROW_NUMBER() OVER (
                       PARTITION BY pr.id
                       ORDER BY CASE
                           WHEN s.starts_at <= s.ends_at
                                AND pr.created_at::time >= s.starts_at AND pr.created_at::time <= s.ends_at THEN 1
                           WHEN s.starts_at > s.ends_at
                                AND (pr.created_at::time >= s.starts_at OR pr.created_at::time < s.ends_at) THEN 1
                           ELSE 2
                       END
                   ) AS rn
            FROM "PRODUCTION"."product_release" pr
            CROSS JOIN "USERS"."shifts" s
            WHERE pr.created_at IS NOT NULL AND pr.shift_tmp IS NULL
        )
        UPDATE "PRODUCTION"."product_release" pr
        SET shift_tmp = c.shift_id
        FROM chosen c
        WHERE pr.id = c.id AND c.rn = 1;
        """
    )

    op.execute(
        """
        WITH chosen AS (
            SELECT p.id,
                   s.id AS shift_id,
                   ROW_NUMBER() OVER (
                       PARTITION BY p.id
                       ORDER BY CASE
                           WHEN s.starts_at <= s.ends_at
                                AND p.plan_datetime::time >= s.starts_at AND p.plan_datetime::time <= s.ends_at THEN 1
                           WHEN s.starts_at > s.ends_at
                                AND (p.plan_datetime::time >= s.starts_at OR p.plan_datetime::time < s.ends_at) THEN 1
                           ELSE 2
                       END
                   ) AS rn
            FROM "PRODUCTION"."plans" p
            CROSS JOIN "USERS"."shifts" s
            WHERE p.plan_datetime IS NOT NULL AND p.shift_tmp IS NULL
        )
        UPDATE "PRODUCTION"."plans" p
        SET shift_tmp = c.shift_id
        FROM chosen c
        WHERE p.id = c.id AND c.rn = 1;
        """
    )

    # 2.2) Фоллбэк: ставим дефолтную смену, если всё ещё NULL
    op.execute(
        """
        UPDATE "PRODUCTION"."product_release" pr
        SET shift_tmp = (
            SELECT id FROM "USERS"."shifts"
            ORDER BY is_active DESC, starts_at NULLS LAST, id
            LIMIT 1
        )
        WHERE pr.shift_tmp IS NULL;
        """
    )
    op.execute(
        """
        UPDATE "PRODUCTION"."plans" p
        SET shift_tmp = (
            SELECT id FROM "USERS"."shifts"
            ORDER BY is_active DESC, starts_at NULLS LAST, id
            LIMIT 1
        )
        WHERE p.shift_tmp IS NULL;
        """
    )

    # 3) Удаляем старые столбцы shift (datetime)
    with op.batch_alter_table('product_release', schema='PRODUCTION') as batch_op:
        batch_op.drop_column('shift')
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.drop_column('shift')

    # 4) Переименовываем shift_tmp -> shift и делаем NOT NULL там, где нужно
    with op.batch_alter_table('product_release', schema='PRODUCTION') as batch_op:
        batch_op.alter_column('shift_tmp', new_column_name='shift', existing_type=sa.Integer(), nullable=False)
    # Для plans сначала делаем nullable=True, затем заполняем NULL и только потом ставим NOT NULL
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.alter_column('shift_tmp', new_column_name='shift', existing_type=sa.Integer(), nullable=True)

    # Заполняем остаточные NULL в plans.shift после переименования
    op.execute(
        """
        UPDATE "PRODUCTION"."plans" p
        SET shift = (
            SELECT id FROM "USERS"."shifts"
            ORDER BY is_active DESC, starts_at NULLS LAST, id
            LIMIT 1
        )
        WHERE p.shift IS NULL;
        """
    )

    # Теперь можем запретить NULL
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.alter_column('shift', existing_type=sa.Integer(), nullable=False)

    # 5) Индексы и внешние ключи на USERS.shifts(id)
    op.create_index(
        op.f('ix_PRODUCTION_product_release_shift'),
        'product_release',
        ['shift'],
        unique=False,
        schema='PRODUCTION'
    )
    op.create_index(
        op.f('ix_PRODUCTION_plans_shift'),
        'plans',
        ['shift'],
        unique=False,
        schema='PRODUCTION'
    )

    op.create_foreign_key(
        'fk_product_release_shift',
        source_table='product_release',
        referent_table='shifts',
        local_cols=['shift'],
        remote_cols=['id'],
        source_schema='PRODUCTION',
        referent_schema='USERS'
    )
    op.create_foreign_key(
        'fk_plans_shift',
        source_table='plans',
        referent_table='shifts',
        local_cols=['shift'],
        remote_cols=['id'],
        source_schema='PRODUCTION',
        referent_schema='USERS'
    )


def downgrade() -> None:
    """Downgrade schema: revert shift back to datetime (values restored as created_at::date + starts_at)."""
    # 1) Добавляем временный datetime столбец
    with op.batch_alter_table('product_release', schema='PRODUCTION') as batch_op:
        batch_op.add_column(sa.Column('shift_tmp_dt', sa.DateTime(), nullable=True))
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.add_column(sa.Column('shift_tmp_dt', sa.DateTime(), nullable=True))

    # 2) Восстанавливаем приблизительное datetime: дата создания + starts_at смены
    op.execute(
        """
        UPDATE "PRODUCTION"."product_release" pr
        SET shift_tmp_dt = (pr.created_at::date)::timestamp + COALESCE(s.starts_at, TIME '00:00')
        FROM "USERS"."shifts" s
        WHERE pr.shift = s.id
        """
    )
    op.execute(
        """
        UPDATE "PRODUCTION"."plans" p
        SET shift_tmp_dt = (p.plan_datetime::date)::timestamp + COALESCE(s.starts_at, TIME '00:00')
        FROM "USERS"."shifts" s
        WHERE p.shift = s.id
        """
    )

    # 3) Снимаем внешние ключи и индексы, затем удаляем int shift и возвращаем datetime shift
    # Используем IF EXISTS, чтобы избежать ошибок, если объекты отсутствуют
    op.execute('ALTER TABLE "PRODUCTION"."product_release" DROP CONSTRAINT IF EXISTS fk_product_release_shift')
    op.execute('ALTER TABLE "PRODUCTION"."plans" DROP CONSTRAINT IF EXISTS fk_plans_shift')
    op.execute('DROP INDEX IF EXISTS "PRODUCTION"."ix_PRODUCTION_product_release_shift"')
    op.execute('DROP INDEX IF EXISTS "PRODUCTION"."ix_PRODUCTION_plans_shift"')
    with op.batch_alter_table('product_release', schema='PRODUCTION') as batch_op:
        batch_op.drop_column('shift')
        batch_op.alter_column('shift_tmp_dt', new_column_name='shift', existing_type=sa.DateTime(), nullable=False)
    with op.batch_alter_table('plans', schema='PRODUCTION') as batch_op:
        batch_op.drop_column('shift')
        batch_op.alter_column('shift_tmp_dt', new_column_name='shift', existing_type=sa.DateTime(), nullable=False)


