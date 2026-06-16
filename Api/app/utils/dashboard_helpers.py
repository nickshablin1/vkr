import json
from datetime import date, datetime, time

from config import settings


def _load_sample_json(filename: str):
    path = settings.paths.TEMP_DIR / filename
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_date_param(value: str | None, end_of_day: bool = False) -> datetime | None:
    if not value:
        return None
    try:
        if "T" in value:
            return datetime.fromisoformat(value)
        parsed = date.fromisoformat(value)
        return datetime.combine(parsed, time.max if end_of_day else time.min)
    except ValueError:
        return None


def _current_month_range() -> tuple[datetime, datetime]:
    now = datetime.now()
    start = datetime(now.year, now.month, 1)
    end = datetime(now.year, now.month, now.day, 23, 59, 59, 999999)
    return start, end


def _filter_oee_data(data: list[dict], start_dt: datetime | None, end_dt: datetime | None) -> list[dict]:
    if not start_dt or not end_dt:
        return data
    start_date = start_dt.date()
    end_date = end_dt.date()
    filtered = []
    for row in data:
        row_date = row.get("date")
        if not row_date:
            continue
        try:
            value = date.fromisoformat(row_date)
        except ValueError:
            continue
        if start_date <= value <= end_date:
            filtered.append(row)
    return filtered


def _filter_abc_data(data: list[dict], start_dt: datetime | None, end_dt: datetime | None) -> list[dict]:
    if not start_dt or not end_dt:
        return data
    filtered = []
    for row in data:
        start_value = row.get("start") or row.get("equipment_failure_time")
        end_value = row.get("end") or row.get("task_close_datetime")
        if not start_value or not end_value:
            continue
        try:
            start_ts = datetime.fromisoformat(start_value)
            end_ts = datetime.fromisoformat(end_value)
        except ValueError:
            continue
        if end_ts >= start_dt and start_ts <= end_dt:
            filtered.append(row)
    return filtered
