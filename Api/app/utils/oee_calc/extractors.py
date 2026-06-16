from __future__ import annotations

from datetime import date
from typing import Optional

from .models import ShiftDef
from .shift_time import _find_shift_id


def _classify_reason(reason: Optional[str]) -> Optional[str]:
    if reason is None:
        return None
    cleaned = reason.strip()
    return cleaned or None


def _extract_release_date(record) -> Optional[date]:
    if getattr(record, "release_date", None) is not None:
        return record.release_date
    if getattr(record, "created_at", None) is not None:
        return record.created_at.date()
    if getattr(record, "release_datetime", None) is not None:
        return record.release_datetime.date()
    return None


def _extract_shift(record, shift_defs: list[ShiftDef]) -> Optional[int]:
    value = getattr(record, "shift", None)
    if value is not None:
        try:
            value = int(value)
            if value > 0:
                return value
        except (TypeError, ValueError):
            pass
    timestamp = getattr(record, "created_at", None) or getattr(record, "release_datetime", None)
    if timestamp is not None:
        return _find_shift_id(timestamp, shift_defs)
    return None
