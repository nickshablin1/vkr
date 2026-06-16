import math
from typing import Optional


def _left_join(
    base_rows: list[dict],
    join_rows: list[dict],
    key_fields: list[str],
) -> list[dict]:
    index: dict[tuple, dict] = {}
    for row in join_rows:
        key = tuple(row.get(field) for field in key_fields)
        index[key] = row
    for row in base_rows:
        key = tuple(row.get(field) for field in key_fields)
        match = index.get(key)
        if not match:
            continue
        for field, value in match.items():
            if field in key_fields:
                continue
            if field not in row:
                row[field] = value
    return base_rows


def _safe_number(value: Optional[float]) -> float:
    if value is None:
        return 0.0
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(numeric):
        return 0.0
    return numeric


def _clamp_01(value: float) -> float:
    if not math.isfinite(value):
        return 0.0
    if value < 0:
        return 0.0
    if value > 1:
        return 1.0
    return value
