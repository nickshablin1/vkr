from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SProductivityBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SProductivity(SProductivityBase):
    id: Optional[int]
    line_id: int
    casting_productivity: Optional[int]
    molding_productivity: Optional[int]
    packing_productivity: Optional[int]
    multihead_productivity: Optional[int]
    total_productivity: Optional[int]
    created_at: Optional[datetime]
    is_active: bool


class SProductivityCreate(SProductivityBase):
    line_id: int
    casting_productivity: Optional[int] = None
    molding_productivity: Optional[int] = None
    packing_productivity: Optional[int] = None
    multihead_productivity: Optional[int] = None
    total_productivity: Optional[int] = None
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


class SProductivityUpdate(SProductivityBase):
    line_id: Optional[int] = None
    casting_productivity: Optional[int] = None
    molding_productivity: Optional[int] = None
    packing_productivity: Optional[int] = None
    multihead_productivity: Optional[int] = None
    total_productivity: Optional[int] = None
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


class SProductivityOut(SProductivity):
    """Полное представление продуктивности"""
    model_config = ConfigDict(from_attributes=True) 