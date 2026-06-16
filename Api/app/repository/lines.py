from typing import Optional, List
from sqlalchemy import select, update, delete
from datetime import datetime

from db.database import new_session
from models.lines import LinesOrm, SectionOrm
from schemas.lines import SLineCreate, SLineUpdate, SSectionCreate, SSectionUpdate


class LinesRepository:
    @classmethod
    async def create_line(cls, data: SLineCreate) -> LinesOrm:
        async with new_session() as session:
            line_dict = data.model_dump()
            line = LinesOrm(**line_dict)
            session.add(line)
            await session.flush()
            await session.commit()
            return line

    @classmethod
    async def get_lines(cls) -> list[LinesOrm]:
        async with new_session() as session:
            query = select(LinesOrm)
            result = await session.execute(query)
            lines_models = result.scalars().all()
            return lines_models

    @classmethod
    async def update_line(cls, line_id: int, data: SLineUpdate) -> Optional[LinesOrm]:
        async with new_session() as session:
            update_data = data.model_dump(exclude_unset=True)
            if not update_data:
                return None
            query = (
                update(LinesOrm)
                .where(LinesOrm.id == line_id)
                .values(**update_data)
                .returning(LinesOrm)
            )
            result = await session.execute(query)
            await session.commit()
            return result.scalar_one_or_none()


class SectionRepository:
    @classmethod
    async def create_section(cls, data: SSectionCreate) -> SectionOrm:
        async with new_session() as session:
            section_dict = data.model_dump()
            if section_dict.get('created_at') is None:
                # Используем naive datetime как в других репозиториях
                section_dict['created_at'] = datetime.now()
            
            section = SectionOrm(**section_dict)
            session.add(section)
            await session.flush()
            await session.commit()
            return section

    @classmethod
    async def get_section_by_id(cls, section_id: int) -> Optional[SectionOrm]:
        async with new_session() as session:
            query = select(SectionOrm).where(SectionOrm.id == section_id)
            result = await session.execute(query)
            return result.scalar_one_or_none()

    @classmethod
    async def get_all_sections(
        cls, 
        line_id: Optional[int] = None,
        is_active: Optional[bool] = None
    ) -> List[SectionOrm]:
        async with new_session() as session:
            query = select(SectionOrm)
            if line_id is not None:
                query = query.where(SectionOrm.line_id == line_id)
            if is_active is not None:
                query = query.where(SectionOrm.is_active == is_active)
            result = await session.execute(query)
            return result.scalars().all()

    @classmethod
    async def update_section(cls, section_id: int, data: SSectionUpdate) -> Optional[SectionOrm]:
        async with new_session() as session:
            update_data = data.model_dump(exclude_unset=True)
            if update_data:
                query = (
                    update(SectionOrm)
                    .where(SectionOrm.id == section_id)
                    .values(**update_data)
                    .returning(SectionOrm)
                )
                result = await session.execute(query)
                await session.commit()
                return result.scalar_one_or_none()
            return None

    @classmethod
    async def delete_section(cls, section_id: int) -> bool:
        async with new_session() as session:
            query = delete(SectionOrm).where(SectionOrm.id == section_id)
            result = await session.execute(query)
            await session.commit()
            return result.rowcount > 0
