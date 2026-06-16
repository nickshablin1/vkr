from typing import List, Optional
from datetime import datetime
import uuid

from sqlalchemy import select, update, delete, and_

from db.database import new_session
from models.users import SessionOrm
from schemas.sessions import (
    SSessionCreateBulk,
    SSessionUpdateBulk,
    SSessionDeleteBulk,
)


class SessionConflictError(Exception):
    def __init__(self, tokens: List[str]):
        self.tokens = tokens
        super().__init__("Sessions already have the same values: " + ", ".join(tokens))


class SessionsRepository:
    @classmethod
    async def create_bulk(cls, data: SSessionCreateBulk) -> List[SessionOrm]:
        async with new_session() as session:
            created: List[SessionOrm] = []
            for item in data.sessions:
                values = item.model_dump()
                if values.get("created_at") is None:
                    values["created_at"] = datetime.now()
                # Генерация UUID-токена и явное исключение поля token из входных данных
                values.pop("token", None)
                session_obj = SessionOrm(token=str(uuid.uuid4()), **values)
                session.add(session_obj)
                created.append(session_obj)
            await session.flush()
            await session.commit()
            return created

    @classmethod
    async def update_bulk(cls, data: SSessionUpdateBulk) -> List[SessionOrm]:
        async with new_session() as session:
            updated: List[SessionOrm] = []
            conflict_tokens: List[str] = []
            async with session.begin():
                for upd in data.sessions:
                    current = await session.execute(
                        select(SessionOrm).where(SessionOrm.token == upd.token).with_for_update()
                    )
                    current = current.scalar_one_or_none()
                    if not current:
                        continue
                    update_data = upd.model_dump(exclude_unset=True)
                    # Запрещаем изменение идентификаторов
                    update_data.pop("id", None)
                    update_data.pop("token", None)

                    # Если ничего не передано к изменению — конфликт
                    if not update_data:
                        conflict_tokens.append(upd.token)
                        continue

                    # Проверяем, что все переданные поля уже совпадают
                    all_equal = True
                    for field_name, new_value in update_data.items():
                        if getattr(current, field_name) != new_value:
                            all_equal = False
                            break
                    if all_equal:
                        conflict_tokens.append(upd.token)
                        continue

                    # Применяем изменения
                    for field_name, new_value in update_data.items():
                        setattr(current, field_name, new_value)
                    updated.append(current)

                # Если обнаружены конфликты — откатываем транзакцию исключением
                if conflict_tokens:
                    raise SessionConflictError(conflict_tokens)

            return updated

    @classmethod
    async def delete_bulk(cls, data: SSessionDeleteBulk) -> int:
        async with new_session() as session:
            result = await session.execute(
                delete(SessionOrm).where(SessionOrm.id.in_(data.ids))
            )
            await session.commit()
            return result.rowcount or 0

    @classmethod
    async def get(
        cls,
        id: Optional[int] = None,
        token: Optional[str] = None,
        user_id: Optional[int] = None,
        line_id: Optional[int] = None,
        shift_id: Optional[int] = None,
        created_at: Optional[datetime] = None,
        created_at_from: Optional[datetime] = None,
        created_at_to: Optional[datetime] = None,
        is_active: Optional[bool] = None,
    ) -> List[SessionOrm]:
        async with new_session() as session:
            query = select(SessionOrm)
            if id is not None:
                query = query.where(SessionOrm.id == id)
            if token is not None:
                query = query.where(SessionOrm.token == token)
            if user_id is not None:
                query = query.where(SessionOrm.user_id == user_id)
            if line_id is not None:
                query = query.where(SessionOrm.line_id == line_id)
            if shift_id is not None:
                query = query.where(SessionOrm.shift_id == shift_id)
            if created_at is not None:
                query = query.where(SessionOrm.created_at == created_at)
            if created_at_from is not None:
                query = query.where(SessionOrm.created_at >= created_at_from)
            if created_at_to is not None:
                query = query.where(SessionOrm.created_at <= created_at_to)
            if is_active is not None:
                query = query.where(SessionOrm.is_active == is_active)

            result = await session.execute(query)
            return result.scalars().all()


