from typing import Optional, List
from fastapi import APIRouter, HTTPException, status, Query

from repository.lines import LinesRepository, SectionRepository
from schemas.lines import SLines, SLineCreate, SLineUpdate, SLinesOut, SSectionCreate, SSectionUpdate, SSectionOut
from services.lines import LinesService

router = APIRouter(
    prefix="/v1/lines",
    tags=["lines"],
)

@router.post(
    path="/create",
    name="Create Line",
    response_model=SLines
)
async def create_line(
        data: SLineCreate
):
    line = await LinesRepository.create_line(data)
    return line


@router.get(
    path="/all",
    name="Get Lines",
    response_model=list[SLines]
)
async def get_tasks():
    lines = await LinesRepository.get_lines()
    return lines


@router.patch(
    path="/{line_id}",
    name="Update Line",
    response_model=SLines
)
async def update_line(
        line_id: int,
        data: SLineUpdate
):
    line = await LinesRepository.update_line(line_id, data)
    if not line:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Line not found"
        )
    return line


@router.get(
    path="/all_mobile",
    name="Get Lines For Mobile",
    response_model=list[SLinesOut]
)
async def get_tasks():
    lines = await LinesRepository.get_lines()
    return LinesService.to_out(lines)


# Sections endpoints
@router.post(
    path="/sections",
    name="Create Section",
    response_model=SSectionOut,
)
async def create_section(
        data: SSectionCreate
):
    """Создать новую секцию"""
    section = await SectionRepository.create_section(data)
    return section


@router.get(
    path="/sections/{section_id}",
    name="Get Section by ID",
    response_model=SSectionOut,
)
async def get_section(
        section_id: int
):
    """Получить секцию по ID"""
    section = await SectionRepository.get_section_by_id(section_id)
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found"
        )
    return section


@router.get(
    path="/sections",
    name="Get All Sections",
    response_model=List[SSectionOut],
)
async def get_all_sections(
        line_id: Optional[int] = Query(None, description="ID линии"),
        is_active: Optional[bool] = Query(None, description="Статус активности")
):
    """Получить все секции с возможностью фильтрации по линии и статусу"""
    sections = await SectionRepository.get_all_sections(line_id=line_id, is_active=is_active)
    return sections


@router.patch(
    path="/sections/{section_id}",
    name="Update Section",
    response_model=SSectionOut,
)
async def update_section(
        section_id: int,
        data: SSectionUpdate
):
    """Обновить секцию"""
    section = await SectionRepository.update_section(section_id, data)
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found"
        )
    return section


@router.delete(
    path="/sections/{section_id}",
    name="Delete Section",
)
async def delete_section(
        section_id: int
):
    """Удалить секцию"""
    deleted = await SectionRepository.delete_section(section_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found"
        )
    return {"message": "Section deleted successfully"}
