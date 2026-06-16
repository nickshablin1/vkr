from datetime import datetime
import re
from typing import Any, Optional, List, Dict, Literal

from sqlalchemy import select, update, or_, and_, not_, func, String, cast
from sqlalchemy.orm import selectinload

from models.tasks import TaskOrm, TasksCorrectionOrm
from models.lines import LinesOrm
from models.products import ProductSkuOrm
from models.users import UserOrm
from db.database import new_session
from schemas.tasks import STaskCreateMobile, STaskClose, STaskAddAudio, STaskAudioError, STaskCreateDesktop, STaskCreateComplete, TaskUpdate


class TaskRepository:
    @classmethod
    async def add_task(cls, data: STaskCreateMobile|STaskCreateDesktop|STaskCreateComplete) -> TaskOrm:
        async with new_session() as session:
            task_dict = data.model_dump()
            task = TaskOrm(**task_dict)
            session.add(task)
            await session.flush()
            await session.commit()
            return task

    @classmethod
    async def add_audio_data_task(cls, data: STaskAddAudio) -> None:
        async with new_session() as session:
            task_dict = data.model_dump()
            query = (
                update(TaskOrm)
                .where(TaskOrm.UUID == data.UUID)
                .values(**task_dict)
                .returning(TaskOrm)
            )
            await session.execute(query)
            await session.commit()

    @classmethod
    async def close_task(cls, data: STaskClose) -> TaskOrm:
        async with new_session() as session:
            async with session.begin():
                current_task = await session.execute(
                    select(TaskOrm)
                    .where(TaskOrm.UUID == data.UUID)
                    .with_for_update()
                )
                current_task = current_task.scalar_one_or_none()

                if not current_task:
                    raise ValueError(f"Task {data.UUID} not found")

                task_dict = data.model_dump(exclude_unset=True)
                if current_task.status == "ERROR":
                    task_dict.pop("status", None)

                for key, value in task_dict.items():
                    setattr(current_task, key, value)

                await session.commit()
                return current_task

    @classmethod
    async def update_task_status(cls, data: STaskAudioError) -> TaskOrm:
        async with new_session() as session:
            task_dict = data.model_dump()
            query = (
                update(TaskOrm)
                .where(TaskOrm.UUID == data.UUID)
                .values(**task_dict)
                .returning(TaskOrm)
            )

            result = await session.execute(query)
            updated_task = result.scalar_one_or_none()
            await session.commit()
            return updated_task

    @classmethod
    async def get_tasks(
        cls,
        filters: dict[str, Dict[str, Any]] | None = None,
        equipment_failure_time_from: Optional[datetime] = None,
        equipment_failure_time_to: Optional[datetime] = None,
        task_creation_datetime_from: Optional[datetime] = None,
        task_creation_datetime_to: Optional[datetime] = None,
        task_close_datetime_from: Optional[datetime] = None,
        task_close_datetime_to: Optional[datetime] = None,
    ) -> list[TaskOrm]:
        """
        Получение списка задач с расширенной фильтрацией.
        
        Формат filters:
        {
            "field_name": {
                "value": значение,
                "operator": "eq" | "ne" | "gt" | "lt" | "ge" | "le" | "in" | "not_in" | "is_null" | "is_not_null"
            }
        }
        
        Операторы:
        - eq: равно (==)
        - ne: не равно (!=)
        - gt: больше (>)
        - lt: меньше (<)
        - ge: больше или равно (>=)
        - le: меньше или равно (<=)
        - in: в списке значений
        - not_in: не в списке значений
        - is_null: значение NULL
        - is_not_null: значение не NULL
        """
        async with new_session() as session:
            stmt = select(TaskOrm).options(
                selectinload(TaskOrm.supervisor),
                selectinload(TaskOrm.line),
                selectinload(TaskOrm.sku)
            )

            conditions: list[Any] = []

            if filters:
                for field_name, filter_data in filters.items():
                    if not isinstance(filter_data, dict):
                        # Для обратной совместимости
                        conditions.append(getattr(TaskOrm, field_name) == filter_data)
                        continue

                    value = filter_data.get("value")
                    operator = filter_data.get("operator", "eq")
                    column = getattr(TaskOrm, field_name)

                    if operator == "eq":
                        conditions.append(column == value)
                    elif operator == "ne":
                        conditions.append(column != value)
                    elif operator == "gt":
                        conditions.append(column > value)
                    elif operator == "lt":
                        conditions.append(column < value)
                    elif operator == "ge":
                        conditions.append(column >= value)
                    elif operator == "le":
                        conditions.append(column <= value)
                    elif operator == "in" and isinstance(value, (list, tuple)):
                        conditions.append(column.in_(value))
                    elif operator == "not_in" and isinstance(value, (list, tuple)):
                        conditions.append(column.notin_(value))
                    elif operator == "is_null":
                        conditions.append(column.is_(None))
                    elif operator == "is_not_null":
                        conditions.append(column.isnot(None))

            if equipment_failure_time_from is not None:
                conditions.append(TaskOrm.equipment_failure_time >= equipment_failure_time_from)
            if equipment_failure_time_to is not None:
                conditions.append(TaskOrm.equipment_failure_time <= equipment_failure_time_to)

            if task_creation_datetime_from is not None:
                conditions.append(TaskOrm.task_creation_datetime >= task_creation_datetime_from)
            if task_creation_datetime_to is not None:
                conditions.append(TaskOrm.task_creation_datetime <= task_creation_datetime_to)

            if task_close_datetime_from is not None:
                conditions.append(TaskOrm.task_close_datetime >= task_close_datetime_from)
            if task_close_datetime_to is not None:
                conditions.append(TaskOrm.task_close_datetime <= task_close_datetime_to)

            if conditions:
                stmt = stmt.where(and_(*conditions))

            res = await session.execute(stmt)
            return res.scalars().all()

    @classmethod
    async def get_task_by_uuid(cls, uuid: str) -> TaskOrm:
        async with new_session() as session:
            stmt = (
                select(TaskOrm)
                .options(
                    selectinload(TaskOrm.supervisor),
                    selectinload(TaskOrm.line),
                    selectinload(TaskOrm.sku)
                )
                .where(TaskOrm.UUID == uuid)
            )
            res = await session.execute(stmt)
            return res.scalar_one_or_none()

    @classmethod
    async def get_tasks_page(
        cls,
        page: int = 1,
        page_size: int = 50,
        order_by: Optional[str] = None,
        order_desc: bool = False,
        filters: dict[str, Dict[str, Any]] | None = None,
        text_filters: dict[str, str] | None = None,
        equipment_failure_time_from: Optional[datetime] = None,
        equipment_failure_time_to: Optional[datetime] = None,
        task_creation_datetime_from: Optional[datetime] = None,
        task_creation_datetime_to: Optional[datetime] = None,
        task_close_datetime_from: Optional[datetime] = None,
        task_close_datetime_to: Optional[datetime] = None,
    ) -> tuple[list[TaskOrm], int]:
        async with new_session() as session:
            stmt = select(TaskOrm).options(
                selectinload(TaskOrm.supervisor),
                selectinload(TaskOrm.line),
                selectinload(TaskOrm.sku)
            )

            conditions: list[Any] = []
            normalized_text_filters: dict[str, str] = {}
            if text_filters:
                for key, value in text_filters.items():
                    if value is None:
                        continue
                    text_value = str(value).strip()
                    if text_value:
                        normalized_text_filters[key] = text_value

            def build_datetime_condition(column, raw_value: str):
                patterns = {f"%{raw_value}%"}
                match = re.search(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?", raw_value)
                if match:
                    day = int(match.group(1))
                    month = int(match.group(2))
                    year = match.group(3)
                    if year:
                        if len(year) == 2:
                            year = f"20{year}"
                        iso = f"{int(year):04d}-{month:02d}-{day:02d}"
                        patterns.add(f"%{iso}%")
                    else:
                        patterns.add(f"%-{month:02d}-{day:02d}%")
                return or_(*[cast(column, String).ilike(pat) for pat in patterns])

            needs_line_join = "line" in normalized_text_filters or "q" in normalized_text_filters or order_by == "line_name"
            needs_sku_join = "sku" in normalized_text_filters or "q" in normalized_text_filters or order_by == "sku_name"
            needs_supervisor_join = "supervisor" in normalized_text_filters or "q" in normalized_text_filters or order_by == "supervisor_name"

            if needs_line_join:
                stmt = stmt.outerjoin(LinesOrm, TaskOrm.line_id == LinesOrm.id)
            if needs_sku_join:
                stmt = stmt.outerjoin(ProductSkuOrm, TaskOrm.sku_id == ProductSkuOrm.id)
            if needs_supervisor_join:
                stmt = stmt.outerjoin(UserOrm, TaskOrm.supervisor_id == UserOrm.id)

            if filters:
                for field_name, filter_data in filters.items():
                    if not isinstance(filter_data, dict):
                        conditions.append(getattr(TaskOrm, field_name) == filter_data)
                        continue

                    value = filter_data.get("value")
                    operator = filter_data.get("operator", "eq")
                    column = getattr(TaskOrm, field_name)

                    if operator == "eq":
                        conditions.append(column == value)
                    elif operator == "ne":
                        conditions.append(column != value)
                    elif operator == "gt":
                        conditions.append(column > value)
                    elif operator == "lt":
                        conditions.append(column < value)
                    elif operator == "ge":
                        conditions.append(column >= value)
                    elif operator == "le":
                        conditions.append(column <= value)
                    elif operator == "in" and isinstance(value, (list, tuple)):
                        conditions.append(column.in_(value))
                    elif operator == "not_in" and isinstance(value, (list, tuple)):
                        conditions.append(column.notin_(value))
                    elif operator == "is_null":
                        conditions.append(column.is_(None))
                    elif operator == "is_not_null":
                        conditions.append(column.isnot(None))

            if normalized_text_filters:
                for key, value in normalized_text_filters.items():
                    pattern = f"%{value}%"
                    if key == "uuid":
                        conditions.append(TaskOrm.UUID.ilike(pattern))
                    elif key == "created":
                        conditions.append(build_datetime_condition(TaskOrm.task_creation_datetime, value))
                    elif key == "failure":
                        conditions.append(build_datetime_condition(TaskOrm.equipment_failure_time, value))
                    elif key == "closed":
                        conditions.append(build_datetime_condition(TaskOrm.task_close_datetime, value))
                    elif key == "reason":
                        conditions.append(TaskOrm.equipment_failure_reason.ilike(pattern))
                    elif key == "info":
                        conditions.append(TaskOrm.equipment_failure_info.ilike(pattern))
                    elif key == "line":
                        conditions.append(
                            or_(
                                LinesOrm.line_name.ilike(pattern),
                                cast(TaskOrm.line_id, String).ilike(pattern)
                            )
                        )
                    elif key == "sku":
                        conditions.append(
                            or_(
                                ProductSkuOrm.name.ilike(pattern),
                                cast(TaskOrm.sku_id, String).ilike(pattern)
                            )
                        )
                    elif key == "supervisor":
                        conditions.append(
                            or_(
                                UserOrm.full_name.ilike(pattern),
                                UserOrm.login.ilike(pattern),
                                cast(TaskOrm.supervisor_id, String).ilike(pattern)
                            )
                        )
                    elif key == "status":
                        conditions.append(TaskOrm.status.ilike(pattern))
                    elif key == "q":
                        conditions.append(
                            or_(
                                TaskOrm.UUID.ilike(pattern),
                                cast(TaskOrm.task_creation_datetime, String).ilike(pattern),
                                cast(TaskOrm.equipment_failure_time, String).ilike(pattern),
                                cast(TaskOrm.task_close_datetime, String).ilike(pattern),
                                TaskOrm.equipment_failure_reason.ilike(pattern),
                                TaskOrm.equipment_failure_info.ilike(pattern),
                                TaskOrm.status.ilike(pattern),
                                LinesOrm.line_name.ilike(pattern) if needs_line_join else False,
                                ProductSkuOrm.name.ilike(pattern) if needs_sku_join else False,
                                UserOrm.full_name.ilike(pattern) if needs_supervisor_join else False,
                                UserOrm.login.ilike(pattern) if needs_supervisor_join else False,
                            )
                        )

            if equipment_failure_time_from is not None:
                conditions.append(TaskOrm.equipment_failure_time >= equipment_failure_time_from)
            if equipment_failure_time_to is not None:
                conditions.append(TaskOrm.equipment_failure_time <= equipment_failure_time_to)

            if task_creation_datetime_from is not None:
                conditions.append(TaskOrm.task_creation_datetime >= task_creation_datetime_from)
            if task_creation_datetime_to is not None:
                conditions.append(TaskOrm.task_creation_datetime <= task_creation_datetime_to)

            if task_close_datetime_from is not None:
                conditions.append(TaskOrm.task_close_datetime >= task_close_datetime_from)
            if task_close_datetime_to is not None:
                conditions.append(TaskOrm.task_close_datetime <= task_close_datetime_to)

            if conditions:
                stmt = stmt.where(and_(*conditions))

            if page < 1:
                page = 1
            if page_size < 1:
                page_size = 1

            order_column = None
            if order_by:
                if order_by == "line_name":
                    order_column = LinesOrm.line_name
                elif order_by == "sku_name":
                    order_column = ProductSkuOrm.name
                elif order_by == "supervisor_name":
                    order_column = UserOrm.full_name
                else:
                    order_column = getattr(TaskOrm, order_by, None)
            if order_column is None:
                order_column = TaskOrm.id
            stmt = stmt.order_by(order_column.desc() if order_desc else order_column.asc())

            stmt = stmt.offset((page - 1) * page_size).limit(page_size)

            total_stmt = select(func.count(func.distinct(TaskOrm.id))).select_from(TaskOrm)
            if needs_line_join:
                total_stmt = total_stmt.outerjoin(LinesOrm, TaskOrm.line_id == LinesOrm.id)
            if needs_sku_join:
                total_stmt = total_stmt.outerjoin(ProductSkuOrm, TaskOrm.sku_id == ProductSkuOrm.id)
            if needs_supervisor_join:
                total_stmt = total_stmt.outerjoin(UserOrm, TaskOrm.supervisor_id == UserOrm.id)
            if conditions:
                total_stmt = total_stmt.where(and_(*conditions))

            total_res = await session.execute(total_stmt)
            total = total_res.scalar_one() or 0

            res = await session.execute(stmt)
            return res.scalars().all(), total

    @classmethod
    async def get_failure_reasons(cls) -> list[str]:
        async with new_session() as session:
            query = (
                select(TaskOrm.equipment_failure_reason)
                .where(TaskOrm.equipment_failure_reason.isnot(None))
                .where(TaskOrm.equipment_failure_reason != "")
                .distinct()
                .order_by(TaskOrm.equipment_failure_reason)
            )
            result = await session.execute(query)
            reasons: list[str] = []
            for row in result.fetchall():
                value = row[0]
                if value is None:
                    continue
                value = str(value).strip()
                if not value:
                    continue
                reasons.append(value)
            return reasons

    @classmethod
    async def get_statuses(cls) -> list[str]:
        async with new_session() as session:
            query = (
                select(TaskOrm.status)
                .where(TaskOrm.status.isnot(None))
                .where(TaskOrm.status != "")
                .where(TaskOrm.status != "PARSED")
                .distinct()
                .order_by(TaskOrm.status)
            )
            result = await session.execute(query)
            statuses: list[str] = []
            for row in result.fetchall():
                value = row[0]
                if value is None:
                    continue
                value = str(value).strip()
                if not value:
                    continue
                if value == "PARSED":
                    continue
                statuses.append(value)
            return statuses

    @classmethod
    async def update_task_by_uuid(cls, uuid: str, data: TaskUpdate) -> TaskOrm:
        async with new_session() as session:
            async with session.begin():
                # Получаем текущую задачу
                current_task = await session.execute(
                    select(TaskOrm)
                    .where(TaskOrm.UUID == uuid)
                    .with_for_update()
                )
                current_task = current_task.scalar_one_or_none()

                if not current_task:
                    raise ValueError(f"Task {uuid} not found")

                # Обновляем только предоставленные поля
                update_data = data.model_dump(exclude_unset=True)
                corrector = update_data.pop('corrector')

                # Создаем записи об изменениях
                for field_name, new_value in update_data.items():
                    old_value = getattr(current_task, field_name)
                    if old_value != new_value:
                        correction = TasksCorrectionOrm(
                            task_uuid=current_task.UUID,
                            field_name=field_name,
                            old_value=str(old_value) if old_value is not None else None,
                            new_value=str(new_value) if new_value is not None else None,
                            corrector=corrector,
                            correction_datetime=datetime.now()
                        )
                        session.add(correction)
                        setattr(current_task, field_name, new_value)

                await session.commit()
                return current_task

    @classmethod
    async def get_task_corrections(
        cls,
        task_uuid: Optional[str] = None,
        corrector: Optional[str] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> List[TasksCorrectionOrm]:
        """
        Получить список корректировок с возможностью фильтрации по:
        - UUID задачи
        - корректору
        - диапазону дат
        """
        async with new_session() as session:
            query = select(TasksCorrectionOrm)

            # Применяем фильтры
            if task_uuid:
                query = query.where(TasksCorrectionOrm.task_uuid == task_uuid)
            if corrector:
                query = query.where(TasksCorrectionOrm.corrector == corrector)
            if from_date:
                query = query.where(TasksCorrectionOrm.correction_datetime >= from_date)
            if to_date:
                query = query.where(TasksCorrectionOrm.correction_datetime <= to_date)

            # Сортируем по дате коррекции (сначала новые)
            query = query.order_by(TasksCorrectionOrm.correction_datetime.desc())

            result = await session.execute(query)
            return result.scalars().all()
