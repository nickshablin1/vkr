from __future__ import annotations

from .builders import (
    build_shifts_for_oee,
    build_production_tables,
    build_plan_for_oee,
    build_tasks_for_oee,
    build_productivity_map,
)
from .oee_calc import _build_oee_dataframe
from .shift_time import _build_shift_defs
from .utils_json import _dump_json
from .extractors import _classify_reason

from datetime import date, datetime

from repository.lines import LinesRepository
from repository.plans import PlansRepository, ProductivityRepository
from repository.products import ProductReleaseRepository, ProductSkuRepository
from repository.sessions import SessionsRepository
from repository.tasks import TaskRepository
from repository.users import ShiftsRepository


def _to_date(value: datetime | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return value


def _build_abc_data(tasks, line_name_map: dict[int, str]) -> list[dict]:
    events: list[dict] = []
    for task in tasks:
        if task.line_id is None:
            continue
        start_dt = getattr(task, "equipment_failure_time", None)
        end_dt = getattr(task, "task_close_datetime", None)
        if start_dt is None or end_dt is None or end_dt <= start_dt:
            continue
        category = _classify_reason(getattr(task, "equipment_failure_reason", None)) or "Другие причины"
        events.append(
            {
                "line_id": task.line_id,
                "line_name": line_name_map.get(task.line_id),
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
                "category": category,
                "equipment_failure_info": getattr(task, "equipment_failure_info", None),
                "equipment_failure_reason": getattr(task, "equipment_failure_reason", None),
                "uuid": getattr(task, "UUID", None),
            }
        )
    return events


async def run_calculations(
    start_dt: datetime | None = None,
    end_dt: datetime | None = None,
) -> dict:
    start_date = _to_date(start_dt)
    end_date = _to_date(end_dt)

    sessions = await SessionsRepository.get(
        created_at_from=start_dt,
        created_at_to=end_dt,
    )
    shifts = await ShiftsRepository.get_shifts()
    lines = await LinesRepository.get_lines()
    skus = await ProductSkuRepository.get_all_product_skus()
    releases = await ProductReleaseRepository.get_all_product_releases(
        release_date_from=start_date,
        release_date_to=end_date,
    )
    plans = await PlansRepository.get_all_plans(
        plan_datetime_from=start_dt,
        plan_datetime_to=end_dt,
    )
    tasks = await TaskRepository.get_tasks(
        filters={"status": "DONE"},
        equipment_failure_time_from=start_dt,
        equipment_failure_time_to=end_dt,
    )
    productivity_records = await ProductivityRepository.get_all_productivity(is_active=True)

    shifts_by_id = {shift.id: shift for shift in shifts}
    shift_defs = _build_shift_defs(shifts)
    shift_defs_active = [shift for shift in shift_defs if shift.is_active]
    shift_defs_for_time = shift_defs_active or shift_defs
    shift_defs_for_time.sort(key=lambda item: item.id)

    sku_to_line = {sku.id: sku.line_id for sku in skus}
    sku_name_map = {sku.id: sku.name for sku in skus}
    line_name_map = {line.id: line.line_name for line in lines}

    shifts_for_oee = await build_shifts_for_oee(sessions, shifts_by_id)
    production_table, rejection_table = await build_production_tables(
        releases,
        shift_defs_for_time,
        line_name_map,
        sku_name_map,
    )
    plan_for_oee = await build_plan_for_oee(plans, sku_to_line, shift_defs_for_time)
    tasks_for_oee = await build_tasks_for_oee(tasks, shift_defs_for_time)
    productivity_map = await build_productivity_map(productivity_records)

    oee_dataframe = _build_oee_dataframe(
        shifts_for_oee,
        plan_for_oee,
        production_table,
        rejection_table,
        tasks_for_oee,
        line_name_map,
        productivity_map,
    )
    abc_data = _build_abc_data(tasks, line_name_map)

    # _dump_json(shifts_for_oee, "shifts_for_oee.json")
    # _dump_json(production_table, "production_table.json")
    # _dump_json(rejection_table, "rejection_table.json")
    # _dump_json(plan_for_oee, "plan_for_oee.json")
    # _dump_json(tasks_for_oee, "tasks_for_oee.json")
    # _dump_json(productivity_map, "productivity_map.json")
    # _dump_json(oee_dataframe, "oee_dataframe.json")

    return {
        "oeeData": oee_dataframe,
        "abcData": abc_data,
    }
