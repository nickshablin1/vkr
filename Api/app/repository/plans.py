from typing import Optional, List
from sqlalchemy import select, update, delete
from datetime import datetime

from db.database import new_session
from models.plans import PlansOrm, ProductivityOrm, PlansCorrectionsOrm
from schemas.plans import SPlansCreate, SPlansUpdate, SPlansCreateBulk, SPlansUpdateBulk
from schemas.productivity import SProductivityCreate, SProductivityUpdate


class PlansRepository:
    @classmethod
    async def create_plan(cls, data: SPlansCreate) -> PlansOrm:
        async with new_session() as session:
            plan_dict = data.model_dump()
            if plan_dict.get('created_at') is None:
                # Используем naive datetime как в других репозиториях
                plan_dict['created_at'] = datetime.now()
            
            plan = PlansOrm(**plan_dict)
            session.add(plan)
            await session.flush()
            await session.commit()
            return plan

    @classmethod
    async def create_plans_bulk(cls, data: SPlansCreateBulk) -> List[PlansOrm]:
        """Массовое создание планов"""
        async with new_session() as session:
            created_plans = []
            current_time = datetime.now()
            
            for plan_data in data.plans:
                plan_dict = plan_data.model_dump()
                if plan_dict.get('created_at') is None:
                    plan_dict['created_at'] = current_time
                
                plan = PlansOrm(**plan_dict)
                session.add(plan)
                created_plans.append(plan)
            
            await session.flush()
            await session.commit()
            return created_plans

    @classmethod
    async def get_plan_by_id(cls, plan_id: int) -> Optional[PlansOrm]:
        async with new_session() as session:
            query = select(PlansOrm).where(PlansOrm.id == plan_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def get_all_plans(
        cls, 
        sku_id: Optional[int] = None,
        shift: Optional[int] = None,
        month: Optional[int] = None,
        year: Optional[int] = None,
        plan_datetime_from: Optional[datetime] = None,
        plan_datetime_to: Optional[datetime] = None,
    ) -> List[PlansOrm]:
        async with new_session() as session:
            query = select(PlansOrm)
            if sku_id is not None:
                query = query.where(PlansOrm.sku_id == sku_id)
            if shift is not None:
                query = query.where(PlansOrm.shift == shift)
            if month is not None:
                from sqlalchemy import extract
                query = query.where(extract('month', PlansOrm.plan_datetime) == month)
            if year is not None:
                from sqlalchemy import extract
                query = query.where(extract('year', PlansOrm.plan_datetime) == year)
            if plan_datetime_from is not None:
                query = query.where(PlansOrm.plan_datetime >= plan_datetime_from)
            if plan_datetime_to is not None:
                query = query.where(PlansOrm.plan_datetime <= plan_datetime_to)
            
            # Сортируем по дате плана
            query = query.order_by(PlansOrm.plan_datetime.desc())
            
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def update_plan(cls, plan_id: int, data: SPlansUpdate) -> Optional[PlansOrm]:
        async with new_session() as session:
            async with session.begin():
                # Получаем текущий план
                current_plan = await session.execute(
                    select(PlansOrm)
                    .where(PlansOrm.id == plan_id)
                    .with_for_update()
                )
                current_plan = current_plan.scalar_one_or_none()

                if not current_plan:
                    return None

                # Обновляем только предоставленные поля
                update_data = data.model_dump(exclude_unset=True)
                corrector = update_data.pop('corrector')

                # Создаем записи об изменениях
                for field_name, new_value in update_data.items():
                    old_value = getattr(current_plan, field_name)
                    if old_value != new_value:
                        correction = PlansCorrectionsOrm(
                            plan_id=current_plan.id,
                            field_name=field_name,
                            old_value=str(old_value) if old_value is not None else None,
                            new_value=str(new_value) if new_value is not None else None,
                            corrector=corrector,
                            correction_datetime=datetime.now()
                        )
                        session.add(correction)
                        setattr(current_plan, field_name, new_value)

                await session.commit()
                return current_plan

    @classmethod
    async def update_plans_bulk(cls, data: SPlansUpdateBulk) -> List[PlansOrm]:
        """Массовое обновление планов с корректировками"""
        async with new_session() as session:
            async with session.begin():
                updated_plans = []
                current_time = datetime.now()
                
                for plan_update in data.plans:
                    # Получаем текущий план
                    current_plan = await session.execute(
                        select(PlansOrm)
                        .where(PlansOrm.id == plan_update.plan_id)
                        .with_for_update()
                    )
                    current_plan = current_plan.scalar_one_or_none()

                    if current_plan:
                        # Обновляем только предоставленные поля
                        update_data = plan_update.model_dump(exclude_unset=True)
                        update_data.pop('plan_id')  # Убираем plan_id из данных для обновления

                        # Создаем записи об изменениях
                        for field_name, new_value in update_data.items():
                            old_value = getattr(current_plan, field_name)
                            if old_value != new_value:
                                correction = PlansCorrectionsOrm(
                                    plan_id=current_plan.id,
                                    field_name=field_name,
                                    old_value=str(old_value) if old_value is not None else None,
                                    new_value=str(new_value) if new_value is not None else None,
                                    corrector=data.corrector,
                                    correction_datetime=current_time
                                )
                                session.add(correction)
                                setattr(current_plan, field_name, new_value)
                        
                        updated_plans.append(current_plan)

                await session.commit()
                return updated_plans

    @classmethod
    async def get_plan_corrections(
        cls,
        plan_id: Optional[int] = None,
        corrector: Optional[str] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> List[PlansCorrectionsOrm]:
        async with new_session() as session:
            query = select(PlansCorrectionsOrm)
            
            if plan_id is not None:
                query = query.where(PlansCorrectionsOrm.plan_id == plan_id)
            if corrector is not None:
                query = query.where(PlansCorrectionsOrm.corrector == corrector)
            if from_date is not None:
                query = query.where(PlansCorrectionsOrm.correction_datetime >= from_date)
            if to_date is not None:
                query = query.where(PlansCorrectionsOrm.correction_datetime <= to_date)
            
            # Сортируем по дате коррекции в обратном порядке
            query = query.order_by(PlansCorrectionsOrm.correction_datetime.desc())
            
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def delete_plan(cls, plan_id: int) -> bool:
        async with new_session() as session:
            query = delete(PlansOrm).where(PlansOrm.id == plan_id)
            result = await session.execute(query)
            await session.commit()
            return result.rowcount > 0


class ProductivityRepository:
    @classmethod
    async def create_productivity(cls, data: SProductivityCreate) -> ProductivityOrm:
        async with new_session() as session:
            productivity_dict = data.model_dump()
            if productivity_dict.get('created_at') is None:
                # Используем naive datetime как в других репозиториях
                productivity_dict['created_at'] = datetime.now()
            
            productivity = ProductivityOrm(**productivity_dict)
            session.add(productivity)
            await session.flush()
            await session.commit()
            return productivity

    @classmethod
    async def get_productivity_by_id(cls, productivity_id: int) -> Optional[ProductivityOrm]:
        async with new_session() as session:
            query = select(ProductivityOrm).where(ProductivityOrm.id == productivity_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def get_all_productivity(
        cls, 
        line_id: Optional[int] = None,
        is_active: Optional[bool] = None
    ) -> List[ProductivityOrm]:
        async with new_session() as session:
            query = select(ProductivityOrm)
            if line_id is not None:
                query = query.where(ProductivityOrm.line_id == line_id)
            if is_active is not None:
                query = query.where(ProductivityOrm.is_active == is_active)
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def update_productivity(cls, productivity_id: int, data: SProductivityUpdate) -> Optional[ProductivityOrm]:
        async with new_session() as session:
            update_data = data.model_dump(exclude_unset=True)
            if update_data:
                query = (
                    update(ProductivityOrm)
                    .where(ProductivityOrm.id == productivity_id)
                    .values(**update_data)
                    .returning(ProductivityOrm)
                )
                result = await session.execute(query)
                await session.commit()
                return result.scalar_one_or_none()
            return None

    @classmethod
    async def delete_productivity(cls, productivity_id: int) -> bool:
        async with new_session() as session:
            query = delete(ProductivityOrm).where(ProductivityOrm.id == productivity_id)
            result = await session.execute(query)
            await session.commit()
            return result.rowcount > 0 
