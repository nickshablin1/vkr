from fastapi import APIRouter, Request, Query, HTTPException
from typing import Any
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func, and_, or_, cast, String
import re

from config import settings
from utils.dashboard_helpers import _current_month_range, _parse_date_param
from utils.oee_calc.main import run_calculations
from repository.tasks import TaskRepository
from db.database import new_session
from models.products import ProductReleaseOrm, ProductSkuOrm
from models.users import SessionOrm, ShiftOrm, UserOrm
from models.lines import LinesOrm
from models.plans import ProductivityOrm

router = APIRouter()
templates = Jinja2Templates(directory=settings.paths.TEMPLATES_DIR)

DATA_TABLES = {
    "product_release": {
        "model": ProductReleaseOrm,
        "fields": [
            "sku_id",
            "line_id",
            "supervisor_id",
            "quantity",
            "created_at",
            "release_date",
            "shift",
            "type",
        ],
        "extra_fields": ["id"],
        "columns": {
            "sku_id": ProductReleaseOrm.sku_id,
            "line_id": ProductReleaseOrm.line_id,
            "supervisor_id": ProductReleaseOrm.supervisor_id,
            "quantity": ProductReleaseOrm.quantity,
            "created_at": ProductReleaseOrm.created_at,
            "release_date": ProductReleaseOrm.release_date,
            "shift": ProductReleaseOrm.shift,
            "type": ProductReleaseOrm.type,
        },
        "default_order": "created_at",
    },
    "sessions": {
        "model": SessionOrm,
        "fields": [
            "user_id",
            "line_id",
            "shift_id",
            "created_at",
            "is_active",
        ],
        "extra_fields": ["id", "token"],
        "columns": {
            "user_id": SessionOrm.user_id,
            "line_id": SessionOrm.line_id,
            "shift_id": SessionOrm.shift_id,
            "created_at": SessionOrm.created_at,
            "is_active": SessionOrm.is_active,
        },
        "default_order": "created_at",
    },
    "product_sku": {
        "model": ProductSkuOrm,
        "fields": [
            "name",
            "created_at",
            "is_active",
            "line_id",
            "section_id",
        ],
        "extra_fields": ["id"],
        "columns": {
            "name": ProductSkuOrm.name,
            "created_at": ProductSkuOrm.created_at,
            "is_active": ProductSkuOrm.is_active,
            "line_id": ProductSkuOrm.line_id,
            "section_id": ProductSkuOrm.section_id,
        },
        "default_order": "created_at",
    },
    "shifts": {
        "model": ShiftOrm,
        "fields": [
            "name",
            "starts_at",
            "ends_at",
            "is_active",
        ],
        "extra_fields": ["id"],
        "columns": {
            "name": ShiftOrm.name,
            "starts_at": ShiftOrm.starts_at,
            "ends_at": ShiftOrm.ends_at,
            "is_active": ShiftOrm.is_active,
        },
        "default_order": "name",
    },
    "users": {
        "model": UserOrm,
        "fields": [
            "full_name",
            "login",
            "is_active",
            "role",
        ],
        "extra_fields": ["id"],
        "columns": {
            "full_name": UserOrm.full_name,
            "login": UserOrm.login,
            "is_active": UserOrm.is_active,
            "role": UserOrm.role,
        },
        "default_order": "full_name",
        "base_conditions": [UserOrm.role != "admin"],
    },
    "lines": {
        "model": LinesOrm,
        "fields": [
            "line_name",
            "is_active",
        ],
        "extra_fields": ["id"],
        "columns": {
            "line_name": LinesOrm.line_name,
            "is_active": LinesOrm.is_active,
        },
        "default_order": "line_name",
    },
    "productivity": {
        "model": ProductivityOrm,
        "fields": [
            "line_id",
            "casting_productivity",
            "molding_productivity",
            "packing_productivity",
            "multihead_productivity",
            "total_productivity",
            "is_active",
        ],
        "extra_fields": ["id"],
        "columns": {
            "line_id": ProductivityOrm.line_id,
            "casting_productivity": ProductivityOrm.casting_productivity,
            "molding_productivity": ProductivityOrm.molding_productivity,
            "packing_productivity": ProductivityOrm.packing_productivity,
            "multihead_productivity": ProductivityOrm.multihead_productivity,
            "total_productivity": ProductivityOrm.total_productivity,
            "is_active": ProductivityOrm.is_active,
        },
        "default_order": "line_id",
    },
}


def _build_like_patterns(raw_value: str) -> list[str]:
    patterns = [f"%{raw_value}%"]
    match = re.search(r"(\\d{1,2})\\.(\\d{1,2})(?:\\.(\\d{2,4}))?", raw_value)
    if match:
        day = int(match.group(1))
        month = int(match.group(2))
        year = match.group(3)
        if year:
            if len(year) == 2:
                year = f"20{year}"
            iso = f"{int(year):04d}-{month:02d}-{day:02d}"
            patterns.append(f"%{iso}%")
        else:
            patterns.append(f"%-{month:02d}-{day:02d}%")
    return patterns


def _build_text_conditions(filters: dict[str, str], columns: dict[str, Any]) -> list[Any]:
    conditions: list[Any] = []
    if not filters:
        return conditions

    q_value = filters.get("q")
    for key, value in filters.items():
        if key == "q":
            continue
        column = columns.get(key)
        if column is None:
            continue
        patterns = _build_like_patterns(value)
        conditions.append(or_(*[cast(column, String).ilike(pattern) for pattern in patterns]))

    if q_value:
        patterns = _build_like_patterns(q_value)
        or_conditions: list[Any] = []
        for column in columns.values():
            or_conditions.extend([cast(column, String).ilike(pattern) for pattern in patterns])
        if or_conditions:
            conditions.append(or_(*or_conditions))

    return conditions


async def _get_table_page(
    config: dict[str, Any],
    filters: dict[str, str],
    page: int,
    page_size: int,
    order_by: str | None,
    order_dir: str | None,
) -> tuple[list[Any], int]:
    model = config["model"]
    columns = config["columns"]
    base_conditions = config.get("base_conditions") or []
    text_conditions = _build_text_conditions(filters, columns)
    conditions = [*base_conditions, *text_conditions]

    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 1

    order_key = order_by if order_by in columns else None
    if order_key is None:
        order_key = config.get("default_order")
    order_column = columns.get(order_key) if order_key else None

    async with new_session() as session:
        stmt = select(model)
        if conditions:
            stmt = stmt.where(and_(*conditions))

        if order_column is not None:
            if (order_dir or "").lower() == "desc":
                stmt = stmt.order_by(order_column.desc())
            else:
                stmt = stmt.order_by(order_column.asc())

        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        total_stmt = select(func.count()).select_from(model)
        if conditions:
            total_stmt = total_stmt.where(and_(*conditions))

        total_res = await session.execute(total_stmt)
        total = total_res.scalar_one() or 0

        res = await session.execute(stmt)
        return res.scalars().all(), total


@router.get('/', include_in_schema=False, name="base")
def base(request: Request):
    return templates.TemplateResponse(request, 'dashboard.html')

@router.get('/data-list', include_in_schema=False, name="data_list")
def data_list_page(request: Request):
    return templates.TemplateResponse(request, 'data-list.html')

@router.get('/login', include_in_schema=False, name="login")
def login_page(request: Request):
    # Legacy /login path: redirect to Keycloak OIDC flow.
    # Old auth cookies are cleared for backward compatibility with API devices.
    response = RedirectResponse(url="/auth/login")
    response.delete_cookie("auth_user")
    response.delete_cookie("auth_role")
    return response


@router.get('/api/dashboard-data', include_in_schema=False)
async def dashboard_data(start: str | None = None, end: str | None = None):
    start_dt = _parse_date_param(start, end_of_day=False)
    end_dt = _parse_date_param(end, end_of_day=True)
    default_start, default_end = _current_month_range()
    start_dt = start_dt or default_start
    end_dt = end_dt or default_end
    if end_dt < start_dt:
        start_dt, end_dt = end_dt, start_dt

    try:
        data = await run_calculations(start_dt=start_dt, end_dt=end_dt)
    except Exception as exc:
        return JSONResponse(
            {
                "error": "Ошибка при расчёте данных дашборда",
                "detail": str(exc)
            },
            status_code=500
        )
    return JSONResponse(data)


@router.get('/api/dashboard-downtimes')
async def dashboard_downtimes(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    order_by: str | None = Query(None, description="Поле сортировки"),
    order_dir: str | None = Query(None, description="Направление сортировки (asc/desc)"),
    uuid: str | None = Query(None, description="Фильтр по UUID"),
    created: str | None = Query(None, description="Фильтр по дате создания"),
    failure: str | None = Query(None, description="Фильтр по началу простоя"),
    closed: str | None = Query(None, description="Фильтр по закрытию"),
    reason: str | None = Query(None, description="Фильтр по причине"),
    info: str | None = Query(None, description="Фильтр по описанию"),
    line: str | None = Query(None, description="Фильтр по линии"),
    sku: str | None = Query(None, description="Фильтр по SKU"),
    supervisor: str | None = Query(None, description="Фильтр по супервизору"),
    status: str | None = Query(None, description="Фильтр по статусу"),
    q: str | None = Query(None, description="Глобальный текстовый поиск"),
):
    text_filters = {
        "uuid": uuid,
        "created": created,
        "failure": failure,
        "closed": closed,
        "reason": reason,
        "info": info,
        "line": line,
        "sku": sku,
        "supervisor": supervisor,
        "status": status,
        "q": q,
    }
    text_filters = {key: value for key, value in text_filters.items() if value}
    allowed_order_fields = {
        "UUID": "UUID",
        "task_creation_datetime": "task_creation_datetime",
        "equipment_failure_time": "equipment_failure_time",
        "task_close_datetime": "task_close_datetime",
        "equipment_failure_reason": "equipment_failure_reason",
        "equipment_failure_info": "equipment_failure_info",
        "line_name": "line_name",
        "sku_name": "sku_name",
        "supervisor_name": "supervisor_name",
        "status": "status",
    }
    safe_order_by = allowed_order_fields.get(order_by or "")
    safe_order_desc = (order_dir or "").lower() == "desc"
    try:
        tasks, total = await TaskRepository.get_tasks_page(
            page=page,
            page_size=page_size,
            order_by=safe_order_by or "task_creation_datetime",
            order_desc=safe_order_desc if safe_order_by else True,
            text_filters=text_filters or None,
        )
    except Exception as exc:
        return JSONResponse(
            {
                "error": "Ошибка при получении данных по простоям",
                "detail": str(exc)
            },
            status_code=500
        )

    rows = []
    for task in tasks:
        supervisor = getattr(task, "supervisor", None)
        line = getattr(task, "line", None)
        sku = getattr(task, "sku", None)
        rows.append(
            {
                "UUID": task.UUID,
                "task_creation_datetime": task.task_creation_datetime,
                "equipment_failure_time": task.equipment_failure_time,
                "task_close_datetime": task.task_close_datetime,
                "equipment_failure_reason": task.equipment_failure_reason,
                "equipment_failure_info": task.equipment_failure_info,
                "supervisor_id": task.supervisor_id,
                "supervisor_name": supervisor.full_name if supervisor else None,
                "line_id": task.line_id,
                "line_name": line.line_name if line else None,
                "sku_id": task.sku_id,
                "sku_name": sku.name if sku else None,
                "status": task.status,
            }
        )

    total_pages = (total + page_size - 1) // page_size if page_size else 1
    payload = {
        "items": rows,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }
    return JSONResponse(jsonable_encoder(payload))


@router.get('/api/data-table/{table_name}')
async def data_table(
    table_name: str,
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    order_by: str | None = Query(None),
    order_dir: str | None = Query(None),
):
    config = DATA_TABLES.get(table_name)
    if not config:
        raise HTTPException(status_code=404, detail="Table not found")

    filters = dict(request.query_params)
    for key in ("page", "page_size", "order_by", "order_dir"):
        filters.pop(key, None)
    filters = {key: value for key, value in filters.items() if value}

    try:
        rows, total = await _get_table_page(
            config=config,
            filters=filters,
            page=page,
            page_size=page_size,
            order_by=order_by,
            order_dir=order_dir,
        )
    except Exception as exc:
        return JSONResponse(
            {"error": "Ошибка при получении данных", "detail": str(exc)},
            status_code=500,
        )

    fields = list(config["fields"])
    extra_fields = config.get("extra_fields") or []
    for field in extra_fields:
        if field not in fields:
            fields.append(field)

    items = []
    for row in rows:
        item = {field: getattr(row, field) for field in fields}
        items.append(item)

    total_pages = (total + page_size - 1) // page_size if page_size else 1
    payload = {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }
    return JSONResponse(jsonable_encoder(payload))


@router.get('/settings', include_in_schema=False, name="settings")
async def settings_page(request: Request):
    kc_user = getattr(request.state, "current_user", None)
    user_name = None
    user_email = None
    if kc_user:
        user_name = kc_user.get("name") or kc_user.get("preferred_username")
        user_email = kc_user.get("email")

    return templates.TemplateResponse(
        request,
        'settings.html',
        {
            "user_name": user_name,
            "user_email": user_email,
        },
    )
