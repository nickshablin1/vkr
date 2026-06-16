from dataclasses import dataclass
from datetime import date, datetime, time


@dataclass(frozen=True)
class ShiftDef:
    id: int
    name: str
    starts_at: time
    ends_at: time
    is_active: bool

    @property
    def crosses_midnight(self) -> bool:
        return self.ends_at <= self.starts_at


@dataclass(frozen=True)
class ShiftInterval:
    shift_id: int
    shift_date: date
    starts_at: datetime
    ends_at: datetime
