from typing import Optional, List, Any, Dict, Literal
from enum import Enum

import aiofiles
import asyncio
import logging
import uuid
from datetime import datetime, time

from fastapi import APIRouter, Form, UploadFile, File, Request, Query

from repository.tasks import TaskRepository
from services.tasks import TaskService
from schemas.tasks import STaskClose, STask, STaskCreateDesktop, STaskCreateMobile, STaskCreateComplete, STaskOut, TaskUpdate, TaskCorrectionOut
from config import settings


class FilterCondition(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    EQUAL = "equal"


class FilterOperator(str, Enum):
    EQ = "eq"  # равно
    NE = "ne"  # не равно
    GT = "gt"  # больше
    LT = "lt"  # меньше
    GE = "ge"  # больше или равно
    LE = "le"  # меньше или равно
    IN = "in"  # в списке
    NOT_IN = "not_in"  # не в списке
    IS_NULL = "is_null"  # NULL
    IS_NOT_NULL = "is_not_null"  # не NULL


router = APIRouter(
    prefix="/v1/tasks",
    tags=["tasks"]
)

logger = logging.getLogger(__name__)

@router.post(
    path="/create",
    name="Create Task"
)
async def create_task(
    request: Request,
    task_creation_datetime: datetime = Form(...),
    supervisor_id: int = Form(...),
    line_id: int = Form(...),
    sku_id: int = Form(...),
    audio_file: UploadFile = File(...),
    priority: bool = Form(False),
):
    task_uuid = str(uuid.uuid4())
    audio_uuid = f"{uuid.uuid4()}.wav"

    temp_dir = settings.paths.TEMP_DIR
    temp_dir.mkdir(parents=True, exist_ok=True)
    audiofile_path = temp_dir / audio_uuid

    content = await audio_file.read()
    async with aiofiles.open(audiofile_path, "wb") as afp:
        await afp.write(content)


    task_data = STaskCreateMobile(
        UUID=task_uuid,
        task_creation_datetime=task_creation_datetime,
        supervisor_id=supervisor_id,
        line_id=line_id,
        sku_id=sku_id,
        audio_name=audio_uuid,
    )
    task = await TaskRepository.add_task(task_data)

    # 5. Кладём задачу в соответствующую очередь
    job = {
        "task_uuid": task_uuid,
        "audio_uuid": audio_uuid,
        # Берём нормализованное значение, которое валидировал Pydantic (наивный UTC)
        "task_creation_datetime": task_data.task_creation_datetime,
    }

    if priority:
        await request.app.state.priority_queue.put(job)
    else:
        await request.app.state.default_queue.put(job)

    return {"status": "ok", "task_id": task.UUID, "queued": True, "priority": priority}


@router.post(
    path="/create_desktop",
    name="Create Task Desktop"
)
async def create_task_desktop(
    task_creation_datetime: datetime = Form(...),
    supervisor_id: int = Form(...),
    line_id: int = Form(...),
    sku_id: int = Form(...),
    equipment_failure_time: datetime = Form(...),
    equipment_failure_info: str = Form(...),
    equipment_failure_reason: str = Form(...)
):
    task_uuid = str(uuid.uuid4())
    task_data = STaskCreateDesktop(
        UUID = task_uuid,
        task_creation_datetime = task_creation_datetime,
        supervisor_id = supervisor_id,
        line_id = line_id,
        sku_id = sku_id,
        equipment_failure_time = equipment_failure_time,
        equipment_failure_info = equipment_failure_info,
        equipment_failure_reason = equipment_failure_reason,
    )
    await TaskRepository.add_task(task_data)
    return {"success": True, "data": task_data.model_dump()}


@router.post(
    path="/create_complete",
    name="Create Complete Task"
)
async def create_complete_task(
    task_creation_datetime: datetime = Form(...),
    task_close_datetime: datetime = Form(...),
    supervisor_id: int = Form(...),
    line_id: int = Form(...),
    sku_id: int = Form(...),
    equipment_failure_time: Optional[datetime] = Form(None),
    equipment_failure_info: Optional[str] = Form(None),
    equipment_failure_reason: Optional[str] = Form(None)
):
    """Создать завершенную задачу с указанием времени закрытия"""
    task_uuid = str(uuid.uuid4())
    task_data = STaskCreateComplete(
        UUID = task_uuid,
        task_creation_datetime = task_creation_datetime,
        task_close_datetime = task_close_datetime,
        supervisor_id = supervisor_id,
        line_id = line_id,
        sku_id = sku_id,
        equipment_failure_time = equipment_failure_time,
        equipment_failure_info = equipment_failure_info,
        equipment_failure_reason = equipment_failure_reason,
    )
    await TaskRepository.add_task(task_data)
    return {"success": True, "data": task_data.model_dump()}


@router.patch(
    path="/close",
    name="Close Task"
)
async def close_task(
        task_close_data: STaskClose
):
    updated_task = await TaskRepository.close_task(task_close_data)
    return {"success": True, "msg": f"Task {updated_task.UUID} has been closed"}

@router.get(
    path="/all",
    name="Get Tasks",
    response_model=list[STaskOut]
)
async def get_tasks() -> List[STask]:
    tasks = await TaskRepository.get_tasks()
    return TaskService.to_out(tasks)

@router.get(
    path="/reasons",
    name="Get Task Failure Reasons",
    response_model=list[str]
)
async def get_task_failure_reasons() -> list[str]:
    reasons = await TaskRepository.get_failure_reasons()
    return reasons

@router.get(
    path="/statuses",
    name="Get Task Statuses",
    response_model=list[str]
)
async def get_task_statuses() -> list[str]:
    statuses = await TaskRepository.get_statuses()
    return statuses

@router.get(
    path="",
    name="Get Task by UUID"
)
async def get_task(
        UUID: str
) -> STaskOut:
    task = await TaskRepository.get_task_by_uuid(UUID)
    return task

@router.get(
    path="/filtered",
    response_model=list[STaskOut],
    name="Filtered Tasks",
)
async def get_filtered_tasks(
    status: Optional[str] = Query(None, description="Статус задачи"),
    status_operator: Optional[FilterOperator] = Query(None, description="Оператор для статуса"),
    line_id: Optional[int] = Query(None, description="ID линии"),
    line_operator: Optional[FilterOperator] = Query(None, description="Оператор для линии"),
    supervisor_id: Optional[int] = Query(None, description="ID супервайзера"),
    supervisor_operator: Optional[FilterOperator] = Query(None, description="Оператор для супервайзера"),
    sku_id: Optional[int] = Query(None, description="ID продукта SKU"),
    sku_operator: Optional[FilterOperator] = Query(None, description="Оператор для продукта SKU"),
    source: Optional[str] = Query(None, description="Источник задачи"),
    source_operator: Optional[FilterOperator] = Query(None, description="Оператор для источника"),
):
    """
    Получить задачи с расширенной фильтрацией.
    
    Для каждого поля можно указать оператор сравнения:
    - eq: равно (==) (по умолчанию)
    - ne: не равно (!=)
    - gt: больше (>)
    - lt: меньше (<)
    - ge: больше или равно (>=)
    - le: меньше или равно (<=)
    - in: в списке значений
    - not_in: не в списке значений
    - is_null: значение NULL
    - is_not_null: значение не NULL
    
    Примеры запросов:
    - Задачи со статусом не ERROR: ?status=ERROR&status_operator=ne
    - Задачи с ID линии больше 5: ?line_id=5&line_operator=gt
    - Задачи с установленным супервайзером: ?supervisor_operator=is_not_null
    - Задачи с продуктом SKU 1: ?sku_id=1&sku_operator=eq
    """
    filters: dict[str, Dict[str, Any]] = {}

    if status is not None or status_operator:
        filters["status"] = {"value": status, "operator": status_operator or "eq"}
    
    if line_id is not None or line_operator:
        filters["line_id"] = {"value": line_id, "operator": line_operator or "eq"}
    
    if supervisor_id is not None or supervisor_operator:
        filters["supervisor_id"] = {"value": supervisor_id, "operator": supervisor_operator or "eq"}
    
    if sku_id is not None or sku_operator:
        filters["sku_id"] = {"value": sku_id, "operator": sku_operator or "eq"}
    
    if source is not None or source_operator:
        filters["source"] = {"value": source, "operator": source_operator or "eq"}

    tasks_orm = await TaskRepository.get_tasks(
        filters=filters or None,
    )
    return TaskService.to_out(tasks_orm)

@router.patch(
    path="/update",
    name="Update Task",
    response_model=STaskOut
)
async def update_task(
    task_update: TaskUpdate
) -> STaskOut:
    """
    Обновить задачу. В теле запроса должны быть указаны:
    - UUID задачи
    - corrector (обязательное поле)
    
    Опциональные поля для обновления:
    - task_close_datetime
    - equipment_failure_time
    - equipment_failure_info
    - equipment_failure_reason
    - supervisor_id
    - line_id
    """
    updated_task = await TaskRepository.update_task_by_uuid(task_update.UUID, task_update)
    return updated_task

@router.get(
    path="/corrections",
    response_model=list[TaskCorrectionOut],
    name="Get Task Corrections",
)
async def get_task_corrections(
    task_uuid: Optional[str] = Query(None, description="UUID задачи для фильтрации"),
    corrector: Optional[str] = Query(None, description="Имя корректора для фильтрации"),
    from_date: Optional[datetime] = Query(None, description="Начальная дата (включительно)"),
    to_date: Optional[datetime] = Query(None, description="Конечная дата (включительно)"),
) -> List[TaskCorrectionOut]:
    """
    Получить список корректировок с возможностью фильтрации по:
    - UUID задачи
    - корректору
    - диапазону дат
    
    Все параметры фильтрации опциональны. Если параметр не указан, фильтрация по нему не производится.
    Результаты сортируются по дате коррекции в обратном порядке (сначала новые).
    """
    corrections = await TaskRepository.get_task_corrections(
        task_uuid=task_uuid,
        corrector=corrector,
        from_date=from_date,
        to_date=to_date
    )
    return corrections
