from typing import Optional, List
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SSessionBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SSession(SSessionBase):
    id: int
    token: str
    user_id: int
    line_id: int
    shift_id: int
    created_at: datetime
    is_active: bool


class SSessionCreateItem(SSessionBase):
    user_id: int
    line_id: int
    shift_id: int
    created_at: Optional[datetime] = None
    is_active: bool

    @field_validator('created_at', mode='before')
    def ensure_naive_created_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SSessionCreateBulk(SSessionBase):
    sessions: List[SSessionCreateItem]


class SSessionUpdateItem(SSessionBase):
    token: str
    user_id: Optional[int] = None
    line_id: Optional[int] = None
    shift_id: Optional[int] = None
    created_at: Optional[datetime] = None
    is_active: Optional[bool] = None

    @field_validator('created_at', mode='before')
    def ensure_naive_created_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SSessionUpdateBulk(SSessionBase):
    sessions: List[SSessionUpdateItem]


class SSessionDeleteBulk(SSessionBase):
    ids: List[int]


class SSessionOut(SSessionBase):
    id: int
    token: str
    user_id: int
    line_id: int
    shift_id: int
    created_at: datetime
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


