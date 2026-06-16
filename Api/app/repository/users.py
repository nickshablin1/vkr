from sqlalchemy import select, update, and_
from typing import List, Optional
from datetime import datetime, timezone

from db.database import new_session
from models.users import UserOrm, UsersCorrectionOrm, ShiftOrm
from schemas.users import SUser, SUserCreate, SUserLogin, SUserUpdate, SUserUpdateBulk, SShiftCreate, SShiftUpdate, SShiftsCreateBulk, SShiftsUpdateBulk, SShiftsDeleteBulk


class UserRepository:
    @classmethod
    async def create_user(cls, data: SUserCreate) -> UserOrm:
        async with new_session() as session:
            user_dict = data.model_dump()
            user = UserOrm(**user_dict)
            session.add(user)
            await session.flush()
            await session.commit()
            return user

    @classmethod
    async def user_login(cls, data: SUserLogin) -> UserOrm:
        async with new_session() as session:
            query = select(UserOrm).where(UserOrm.login == data.login, UserOrm.password == data.password)
            result = await session.execute(query)
            user = result.scalar_one_or_none()
            return user

    @classmethod
    async def get_all_users(cls) -> List[UserOrm]:
        """Получить всех пользователей"""
        async with new_session() as session:
            query = select(UserOrm).order_by(UserOrm.created_at.desc())
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def get_user_by_id(cls, user_id: int) -> Optional[UserOrm]:
        """Получить пользователя по ID"""
        async with new_session() as session:
            query = select(UserOrm).where(UserOrm.id == user_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def update_user(cls, user_id: int, data: SUserUpdate, corrector: str) -> Optional[UserOrm]:
        """Обновить одного пользователя с сохранением истории изменений"""
        async with new_session() as session:
            async with session.begin():
                # Получаем текущего пользователя
                current_user = await session.execute(
                    select(UserOrm)
                    .where(UserOrm.id == user_id)
                    .with_for_update()
                )
                current_user = current_user.scalar_one_or_none()

                if not current_user:
                    return None

                # Обновляем только предоставленные поля
                update_data = data.model_dump(exclude_unset=True, exclude={'user_id'})
                
                # Создаем записи об изменениях
                for field_name, new_value in update_data.items():
                    old_value = getattr(current_user, field_name)
                    if old_value != new_value:
                        correction = UsersCorrectionOrm(
                            user_id=current_user.id,
                            field_name=field_name,
                            old_value=str(old_value) if old_value is not None else None,
                            new_value=str(new_value) if new_value is not None else None,
                            corrector=corrector,
                            correction_datetime=datetime.now(timezone.utc).replace(tzinfo=None)
                        )
                        session.add(correction)
                        setattr(current_user, field_name, new_value)

                # Обновляем время последнего изменения
                if update_data:
                    current_user.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

                await session.commit()
                return current_user

    @classmethod
    async def update_users_bulk(cls, data: SUserUpdateBulk) -> List[UserOrm]:
        """Массовое обновление пользователей с корректировками"""
        async with new_session() as session:
            async with session.begin():
                updated_users = []
                current_time = datetime.now(timezone.utc).replace(tzinfo=None)

                for user_update in data.users:
                    # Получаем текущего пользователя
                    current_user = await session.execute(
                        select(UserOrm)
                        .where(UserOrm.id == user_update.user_id)
                        .with_for_update()
                    )
                    current_user = current_user.scalar_one_or_none()

                    if not current_user:
                        continue  # Пропускаем несуществующих пользователей

                    # Обновляем только предоставленные поля
                    update_data = user_update.model_dump(exclude_unset=True, exclude={'user_id'})
                    
                    # Создаем записи об изменениях
                    for field_name, new_value in update_data.items():
                        old_value = getattr(current_user, field_name)
                        if old_value != new_value:
                            correction = UsersCorrectionOrm(
                                user_id=current_user.id,
                                field_name=field_name,
                                old_value=str(old_value) if old_value is not None else None,
                                new_value=str(new_value) if new_value is not None else None,
                                corrector=data.corrector,
                                correction_datetime=current_time
                            )
                            session.add(correction)
                            setattr(current_user, field_name, new_value)

                    # Обновляем время последнего изменения если были изменения
                    if update_data:
                        current_user.updated_at = current_time

                    updated_users.append(current_user)

                await session.commit()
                return updated_users

    @classmethod
    async def get_user_corrections(
        cls,
        user_id: Optional[int] = None,
        corrector: Optional[str] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> List[UsersCorrectionOrm]:
        """
        Получить список корректировок пользователей с возможностью фильтрации
        """
        async with new_session() as session:
            query = select(UsersCorrectionOrm)

            # Применяем фильтры
            if user_id:
                query = query.where(UsersCorrectionOrm.user_id == user_id)
            if corrector:
                query = query.where(UsersCorrectionOrm.corrector == corrector)
            if from_date:
                query = query.where(UsersCorrectionOrm.correction_datetime >= from_date)
            if to_date:
                query = query.where(UsersCorrectionOrm.correction_datetime <= to_date)

            # Сортируем по дате коррекции (сначала новые)
            query = query.order_by(UsersCorrectionOrm.correction_datetime.desc())

            result = await session.execute(query)
            return result.scalars().all()


class ShiftsRepository:
    @classmethod
    async def create_shift(cls, data: SShiftCreate) -> ShiftOrm:
        async with new_session() as session:
            shift_dict = data.model_dump()
            shift = ShiftOrm(**shift_dict)
            session.add(shift)
            await session.flush()
            await session.commit()
            return shift

    @classmethod
    async def create_shifts_bulk(cls, data: SShiftsCreateBulk) -> List[ShiftOrm]:
        async with new_session() as session:
            created: List[ShiftOrm] = []
            for item in data.shifts:
                shift = ShiftOrm(**item.model_dump())
                session.add(shift)
                created.append(shift)
            await session.flush()
            await session.commit()
            return created

    @classmethod
    async def update_shift(cls, shift_id: int, data: SShiftUpdate) -> Optional[ShiftOrm]:
        async with new_session() as session:
            current = await session.execute(
                select(ShiftOrm).where(ShiftOrm.id == shift_id).with_for_update()
            )
            current = current.scalar_one_or_none()
            if not current:
                return None
            update_data = data.model_dump(exclude_unset=True)
            for field_name, new_value in update_data.items():
                setattr(current, field_name, new_value)
            await session.commit()
            return current

    @classmethod
    async def update_shifts_bulk(cls, data: SShiftsUpdateBulk) -> List[ShiftOrm]:
        async with new_session() as session:
            updated: List[ShiftOrm] = []
            async with session.begin():
                for upd in data.shifts:
                    current = await session.execute(
                        select(ShiftOrm).where(ShiftOrm.id == upd.shift_id).with_for_update()
                    )
                    current = current.scalar_one_or_none()
                    if not current:
                        continue
                    update_data = upd.model_dump(exclude_unset=True)
                    update_data.pop('shift_id', None)
                    for field_name, new_value in update_data.items():
                        setattr(current, field_name, new_value)
                    updated.append(current)
            return updated

    @classmethod
    async def delete_shift(cls, shift_id: int) -> bool:
        async with new_session() as session:
            from sqlalchemy import delete
            result = await session.execute(delete(ShiftOrm).where(ShiftOrm.id == shift_id))
            await session.commit()
            return result.rowcount > 0

    @classmethod
    async def delete_shifts_bulk(cls, data: SShiftsDeleteBulk) -> int:
        async with new_session() as session:
            from sqlalchemy import delete
            result = await session.execute(
                delete(ShiftOrm).where(ShiftOrm.id.in_(data.shift_ids))
            )
            await session.commit()
            return result.rowcount or 0

    @classmethod
    async def get_shifts(
        cls,
        id: Optional[int] = None,
        name: Optional[str] = None,
        created_at: Optional[datetime] = None,
        starts_at: Optional[datetime] = None,
        ends_at: Optional[datetime] = None,
        is_active: Optional[bool] = None,
    ) -> List[ShiftOrm]:
        async with new_session() as session:
            query = select(ShiftOrm)
            if id is not None:
                query = query.where(ShiftOrm.id == id)
            if name is not None:
                query = query.where(ShiftOrm.name == name)
            if created_at is not None:
                query = query.where(ShiftOrm.created_at == created_at)
            if starts_at is not None:
                if isinstance(starts_at, datetime):
                    query = query.where(ShiftOrm.starts_at == starts_at.time())
                else:
                    query = query.where(ShiftOrm.starts_at == starts_at)
            if ends_at is not None:
                if isinstance(ends_at, datetime):
                    query = query.where(ShiftOrm.ends_at == ends_at.time())
                else:
                    query = query.where(ShiftOrm.ends_at == ends_at)
            if is_active is not None:
                query = query.where(ShiftOrm.is_active == is_active)
            result = await session.execute(query)
            return result.scalars().all()
