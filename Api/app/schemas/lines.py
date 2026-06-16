from typing import Optional, Union
from datetime import datetime, time, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SLinesBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

class SLines(SLinesBase):
    id: int
    line_name: str
    created_at: datetime
    is_active: bool

class SLineCreate(SLinesBase):
    line_name: str
    created_at: datetime
    is_active: bool = True

    @field_validator('created_at', mode='before')
    def ensure_naive_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SLineUpdate(SLinesBase):
    line_name: Optional[str] = None
    created_at: Optional[datetime] = None
    is_active: Optional[bool] = None

    @field_validator('created_at', mode='before')
    def ensure_naive_datetime(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SLinesOut(SLinesBase):
    id: int
    line_name: str


class SLineShort(SLinesBase):
    """Короткое представление линии для встраивания в другие схемы"""
    id: int
    line_name: str


# Section schemas
class SSectionBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SSection(SSectionBase):
    id: Optional[int]
    line_id: int
    section_name: str
    created_at: Optional[datetime]
    is_active: bool


class SSectionShort(SSectionBase):
    """Короткое представление секции для встраивания в другие схемы"""
    id: int
    section_name: str
    line_id: int
    is_active: bool


class SSectionCreate(SSectionBase):
    line_id: int
    section_name: str
    is_active: bool
    created_at: Optional[datetime] = None
    
    @field_validator('created_at', mode='before')
    def ensure_naive_created_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SSectionUpdate(SSectionBase):
    line_id: Optional[int] = None
    section_name: Optional[str] = None
    is_active: Optional[bool] = None
    created_at: Optional[datetime] = None
    
    @field_validator('created_at', mode='before')
    def ensure_naive_created_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class SSectionOut(SSection):
    """Полное представление секции"""
    model_config = ConfigDict(from_attributes=True)
