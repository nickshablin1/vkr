from typing import Optional
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SPlansBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SPlans(SPlansBase):
    id: Optional[int]
    sku_id: int
    value: int
    created_at: Optional[datetime]
    plan_datetime: datetime
    shift: int


class SPlansCreate(SPlansBase):
    sku_id: int
    value: int
    plan_datetime: datetime
    shift: int
    created_at: Optional[datetime] = None
    
    @field_validator('plan_datetime', mode='before')
    def ensure_naive_plan_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    
    # shift теперь int (id смены)
    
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


class SPlansUpdate(SPlansBase):
    sku_id: Optional[int] = None
    value: Optional[int] = None
    plan_datetime: Optional[datetime] = None
    shift: Optional[int] = None
    corrector: str
    
    @field_validator('plan_datetime', mode='before')
    def ensure_naive_plan_datetime(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    
    # shift теперь int (id смены)


class SPlansOut(SPlans):
    """Полное представление плана"""
    model_config = ConfigDict(from_attributes=True)


class PlanCorrectionOut(SPlansBase):
    """Схема для отображения корректировок планов"""
    id: int
    plan_id: int
    field_name: str
    old_value: Optional[str]
    new_value: Optional[str]
    corrector: str
    correction_datetime: datetime
    model_config = ConfigDict(from_attributes=True)


class SPlansCreateBulk(SPlansBase):
    """Схема для массового создания планов"""
    plans: list[SPlansCreate]


class SPlansBulkUpdate(SPlansBase):
    """Схема для массового обновления планов"""
    plan_id: int
    sku_id: Optional[int] = None
    value: Optional[int] = None
    plan_datetime: Optional[datetime] = None
    shift: Optional[int] = None
    
    @field_validator('plan_datetime', mode='before')
    def ensure_naive_plan_datetime(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    
    # shift теперь int (id смены)


class SPlansUpdateBulk(SPlansBase):
    """Схема для массового обновления планов"""
    plans: list[SPlansBulkUpdate]
    corrector: str 