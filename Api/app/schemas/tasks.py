from typing import Optional
from datetime import datetime, time, timezone
from pydantic import BaseModel, ConfigDict, Field, validator, field_validator

from schemas.users import SUserShort
from schemas.lines import SLineShort
from schemas.products import SProductSkuShort


class STaskBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

class STask(STaskBase):
    id: Optional[int]
    UUID: Optional[str]
    task_creation_datetime: Optional[datetime]
    task_close_datetime: Optional[datetime]
    equipment_failure_time: Optional[datetime]
    equipment_failure_info: Optional[str]
    equipment_failure_reason: Optional[str]
    equipment_failure_raw_text: Optional[str]
    equipment_failure_corrected_text: Optional[str]
    audio_name: Optional[str]
    supervisor_id: Optional[int]
    line_id: Optional[int]
    sku_id: Optional[int]
    status: Optional[str]
    source: Optional[str]


class STaskCreateMobile(STaskBase):
    task_creation_datetime: datetime
    supervisor_id: int
    line_id: int
    sku_id: int
    audio_name: str
    UUID: Optional[str] = None
    status: Optional[str] = "CREATED"
    source: Optional[str] = "MOBILE"

    @field_validator('task_creation_datetime', mode='before')
    def ensure_naive_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class STaskCreateDesktop(STaskBase):
    task_creation_datetime: datetime
    supervisor_id: int
    line_id: int
    sku_id: int
    equipment_failure_time: Optional[datetime]
    equipment_failure_info: Optional[str]
    equipment_failure_reason: Optional[str]
    UUID: Optional[str] = None
    status: Optional[str] = "CREATED"
    source: Optional[str] = "DESKTOP"

    @field_validator('task_creation_datetime', mode='before')
    def ensure_naive_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class STaskCreateComplete(STaskBase):
    task_creation_datetime: datetime
    task_close_datetime: datetime
    supervisor_id: int
    line_id: int
    sku_id: int
    equipment_failure_time: Optional[datetime]
    equipment_failure_info: Optional[str]
    equipment_failure_reason: Optional[str]
    UUID: Optional[str] = None
    status: Optional[str] = "DONE"
    source: Optional[str] = "DESKTOP"

    @field_validator('task_creation_datetime', mode='before')
    def ensure_naive_task_creation_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    @field_validator('task_close_datetime', mode='before')
    def ensure_naive_task_close_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    @field_validator('equipment_failure_time', mode='before')
    def ensure_naive_equipment_failure_time(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

class STaskAddAudio(STaskBase):
    UUID: str
    equipment_failure_time: datetime
    equipment_failure_info: str
    equipment_failure_reason: str
    equipment_failure_raw_text: str
    equipment_failure_corrected_text: str
    status: str = "PARSED"


class STaskAudioError(STaskBase):
    UUID: str
    equipment_failure_info: str
    equipment_failure_reason: str
    equipment_failure_raw_text: str
    equipment_failure_corrected_text: str
    status: str = "ERROR"

class STaskClose(STaskBase):
    UUID: str
    task_close_datetime: datetime
    status: str = "DONE"

    @field_validator('task_close_datetime', mode='before')
    def ensure_naive_datetime(cls, value: datetime) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if value.tzinfo is not None:
            # Конвертируем aware datetime в наивный UTC
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class STaskOut(STask):
    """Полное представление задачи со всеми связанными данными"""
    supervisor: Optional[SUserShort] = None
    line: Optional[SLineShort] = None
    sku: Optional[SProductSkuShort] = None
    model_config = ConfigDict(from_attributes=True)

class TaskUpdate(STaskBase):
    UUID: str
    task_close_datetime: Optional[datetime] = None
    equipment_failure_time: Optional[datetime] = None
    equipment_failure_info: Optional[str] = None
    equipment_failure_reason: Optional[str] = None
    status: Optional[str] = None
    supervisor_id: Optional[int] = None
    line_id: Optional[int] = None
    sku_id: Optional[int] = None
    corrector: str


class TaskCorrectionOut(STaskBase):
    id: int
    task_uuid: str
    field_name: str
    old_value: Optional[str]
    new_value: Optional[str]
    corrector: str
    correction_datetime: datetime
    model_config = ConfigDict(from_attributes=True)
