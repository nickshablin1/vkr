from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from .models import ShiftDef, ShiftInterval


def _iso_date(value: date) -> str:
    return value.isoformat()


def _build_shift_defs(shifts) -> list[ShiftDef]:
    defs: list[ShiftDef] = []
    for shift in shifts:
        if shift.starts_at is None or shift.ends_at is None:
            continue
        defs.append(
            ShiftDef(
                id=shift.id,
                name=shift.name,
                starts_at=shift.starts_at,
                ends_at=shift.ends_at,
                is_active=shift.is_active,
            )
        )
    return defs


def _available_minutes(shift) -> Optional[int]:
    if shift.starts_at is None or shift.ends_at is None:
        return None
    start_dt = datetime.combine(date(2000, 1, 1), shift.starts_at)
    end_dt = datetime.combine(date(2000, 1, 1), shift.ends_at)
    if shift.ends_at <= shift.starts_at:
        end_dt += timedelta(days=1)
    return int((end_dt - start_dt).total_seconds() // 60)


def _find_shift_id(dt: datetime, shift_defs: list[ShiftDef]) -> Optional[int]:
    if not shift_defs:
        return None
    point = dt.time()
    for shift in shift_defs:
        if shift.starts_at <= shift.ends_at:
            if shift.starts_at <= point < shift.ends_at:
                return shift.id
        else:
            if point >= shift.starts_at or point < shift.ends_at:
                return shift.id
    return None


def _date_range(start_date: date, end_date: date) -> Iterable[date]:
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def _shift_intervals(
    range_start: datetime,
    range_end: datetime,
    shift_defs: list[ShiftDef],
) -> Iterable[ShiftInterval]:
    start_date = range_start.date() - timedelta(days=1)
    end_date = range_end.date()
    for day in _date_range(start_date, end_date):
        for shift in shift_defs:
            interval_start = datetime.combine(day, shift.starts_at)
            if shift.crosses_midnight:
                interval_end = datetime.combine(day + timedelta(days=1), shift.ends_at)
            else:
                interval_end = datetime.combine(day, shift.ends_at)
            yield ShiftInterval(
                shift_id=shift.id,
                shift_date=day,
                starts_at=interval_start,
                ends_at=interval_end,
            )


def _split_interval_by_shift(
    start_dt: datetime,
    end_dt: datetime,
    shift_defs: list[ShiftDef],
) -> Iterable[tuple[int, date, datetime, datetime]]:
    if start_dt >= end_dt:
        return []
    pieces: list[tuple[int, date, datetime, datetime]] = []
    for interval in _shift_intervals(start_dt, end_dt, shift_defs):
        overlap_start = max(start_dt, interval.starts_at)
        overlap_end = min(end_dt, interval.ends_at)
        if overlap_end > overlap_start:
            pieces.append(
                (interval.shift_id, interval.shift_date, overlap_start, overlap_end)
            )
    return pieces


def _merge_intervals(
    intervals: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    if not intervals:
        return []
    intervals.sort(key=lambda item: item[0])
    merged: list[tuple[datetime, datetime]] = [intervals[0]]
    for start_dt, end_dt in intervals[1:]:
        last_start, last_end = merged[-1]
        if start_dt > last_end:
            merged.append((start_dt, end_dt))
        else:
            merged[-1] = (last_start, max(last_end, end_dt))
    return merged
