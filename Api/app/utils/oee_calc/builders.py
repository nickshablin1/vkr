from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from .constants import CATEGORIES
from .extractors import _classify_reason, _extract_release_date, _extract_shift
from .models import ShiftDef
from .shift_time import _available_minutes, _iso_date, _find_shift_id, _split_interval_by_shift, _merge_intervals


async def build_shifts_for_oee(sessions, shifts_by_id) -> list[dict]:
    rows: dict[tuple[date, int, int], dict] = {}
    for session in sessions:
        if session.created_at is None or session.line_id is None:
            continue
        shift = shifts_by_id.get(session.shift_id)
        if shift is None:
            continue
        available_time = _available_minutes(shift)
        if available_time is None:
            continue
        row_date = session.created_at.date()
        key = (row_date, session.line_id, session.shift_id)
        if key not in rows:
            rows[key] = {
                "date": _iso_date(row_date),
                "line_id": session.line_id,
                "shift": session.shift_id,
                "available_time": available_time,
            }
    return list(rows.values())


async def build_production_tables(
    releases,
    shift_defs,
    line_name_map: dict[int, str],
    sku_name_map: dict[int, str],
) -> tuple[list[dict], list[dict]]:
    production: dict[tuple[int, date, int], float] = {}
    rejection: dict[tuple[int, date, int], float] = {}

    for release in releases:
        row_date = _extract_release_date(release)
        if row_date is None or release.line_id is None:
            continue
        if release.line_id not in line_name_map:
            continue
        if release.sku_id not in sku_name_map:
            continue
        shift_id = _extract_shift(release, shift_defs)
        if shift_id is None:
            continue
        quantity = float(getattr(release, "quantity", 0) or 0)
        record_type = (release.type or "").lower()
        key = (release.line_id, row_date, shift_id)
        if record_type == "production":
            production[key] = production.get(key, 0) + quantity
        elif record_type == "rejection":
            rejection[key] = rejection.get(key, 0) + quantity

    def _to_rows(source: dict[tuple[int, date, int], float], value_key: str) -> list[dict]:
        rows: list[dict] = []
        for (line_id, row_date, shift_id), value in source.items():
            rows.append(
                {
                    "line_id": line_id,
                    "date": _iso_date(row_date),
                    "shift": shift_id,
                    value_key: value,
                }
            )
        return rows

    return _to_rows(production, "production"), _to_rows(rejection, "rejection")


async def build_plan_for_oee(plans, sku_to_line, shift_defs) -> list[dict]:
    aggregated: dict[tuple[int, date, int], float] = {}
    for plan in plans:
        if plan.plan_datetime is None:
            continue
        line_id = sku_to_line.get(plan.sku_id)
        if line_id is None:
            continue
        shift_id = _find_shift_id(plan.plan_datetime, shift_defs)
        if shift_id is None:
            try:
                shift_id = int(plan.shift)
            except (TypeError, ValueError):
                shift_id = None
        if shift_id is None:
            continue
        row_date = plan.plan_datetime.date()
        key = (line_id, row_date, shift_id)
        aggregated[key] = aggregated.get(key, 0) + float(getattr(plan, "value", 0) or 0)

    rows: list[dict] = []
    for (line_id, row_date, shift_id), value in aggregated.items():
        rows.append(
            {
                "line_id": line_id,
                "date": _iso_date(row_date),
                "shift": shift_id,
                "plan_production": value,
            }
        )
    return rows


async def build_tasks_for_oee(tasks, shift_defs: list[ShiftDef]) -> list[dict]:
    intervals_by_key: dict[tuple[int, date, int, str], list[tuple[datetime, datetime]]] = {}

    for task in tasks:
        if task.line_id is None:
            continue
        start_dt = task.equipment_failure_time
        end_dt = task.task_close_datetime
        if start_dt is None or end_dt is None or end_dt <= start_dt:
            continue
        category = _classify_reason(task.equipment_failure_reason) or "Другие причины"
        for shift_id, shift_date, piece_start, piece_end in _split_interval_by_shift(
            start_dt,
            end_dt,
            shift_defs,
        ):
            key = (task.line_id, shift_date, shift_id, category)
            intervals_by_key.setdefault(key, []).append((piece_start, piece_end))

    minutes_by_key: dict[tuple[int, date, int, str], float] = {}
    for key, intervals in intervals_by_key.items():
        merged = _merge_intervals(intervals)
        minutes = sum(
            (segment_end - segment_start).total_seconds() / 60
            for segment_start, segment_end in merged
        )
        minutes_by_key[key] = minutes

    rows: dict[tuple[int, date, int], dict] = {}
    for (line_id, row_date, shift_id, category), minutes in minutes_by_key.items():
        key = (line_id, row_date, shift_id)
        if key not in rows:
            rows[key] = {
                "line_id": line_id,
                "date": _iso_date(row_date),
                "shift": shift_id,
            }
        rows[key][category] = minutes

    result: list[dict] = []
    for row in rows.values():
        for category in CATEGORIES:
            row.setdefault(category, 0)
        planned = row["Плановые простои"] + row["Переналадка"]
        unplanned = (
            row["Технические простои"]
            + row["Организационные простои"]
            + row["Другие причины"]
        )
        row["Плановые простои (факт)"] = planned
        row["Внеплановые простои (факт)"] = unplanned
        row["Всего простои (факт)"] = planned + unplanned
        result.append(row)
    return result


async def build_productivity_map(productivity_records) -> dict[int, int]:
    productivity: dict[int, int] = {}
    for record in productivity_records:
        if record.line_id is None:
            continue
        values = [
            record.casting_productivity,
            record.molding_productivity,
            record.packing_productivity,
            record.multihead_productivity,
            record.total_productivity,
        ]
        numeric = [value for value in values if value is not None]
        if not numeric:
            continue
        max_value = max(numeric)
        current = productivity.get(record.line_id)
        if current is None or max_value > current:
            productivity[record.line_id] = max_value
    return productivity
