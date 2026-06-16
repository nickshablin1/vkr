from typing import Optional, Union
from datetime import datetime, time, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class SUserBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

class SUser(SUserBase):
    id: int
    full_name: str
    login: str
    password: str
    created_at: datetime
    updated_at: datetime
    is_active: bool
    role: str

class SUserCreate(SUserBase):
    full_name: str
    login: str
    password: str
    created_at: datetime
    is_active: bool = True
    role: str

    @field_validator('created_at', mode='before')
    def convert_aware_to_naive(cls, value: Union[str, datetime]) -> datetime:
        # Если значение — строка, парсим её в datetime
        if isinstance(value, str):
            # Заменяем 'Z' на '+00:00' для корректного парсинга
            value = value.replace('Z', '+03:00')
            parsed_datetime = datetime.fromisoformat(value)
        else:
            parsed_datetime = value

        # Проверяем, содержит ли datetime временную зону
        if parsed_datetime.tzinfo is not None:
            # Конвертируем в UTC и делаем наивным
            return parsed_datetime.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed_datetime

class SUserLogin(SUserBase):
    login: str
    password: str

class SUserShort(SUserBase):
    """Короткое представление пользователя, пригодно для встраивания."""
    id: int
    full_name: str

class SUserOut(SUserBase):
    """Безопасное представление пользователя для вывода (без пароля)"""
    id: int
    full_name: str
    login: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_active: bool
    role: str
    
    model_config = ConfigDict(from_attributes=True)


class SUserUpdate(SUserBase):
    """Схема для обновления отдельного пользователя"""
    user_id: int
    full_name: Optional[str] = None
    login: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = None
    role: Optional[str] = None


class SUserUpdateBulk(SUserBase):
    """Схема для массового обновления пользователей"""
    users: list[SUserUpdate]
    corrector: str  # Кто производит изменения


class SUserCorrectionOut(SUserBase):
    """Схема для вывода корректировок пользователей"""
    id: int
    user_id: int
    field_name: str
    old_value: Optional[str]
    new_value: Optional[str]
    corrector: str
    correction_datetime: datetime
    model_config = ConfigDict(from_attributes=True)


class SShiftBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SShiftCreate(SShiftBase):
    name: str
    created_at: Optional[datetime] = None
    starts_at: Optional[time] = None
    ends_at: Optional[time] = None
    is_active: bool

    @field_validator('created_at', mode='before')
    def convert_aware_to_naive(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if isinstance(value, str):
            value = value.replace('Z', '+00:00')
            parsed = datetime.fromisoformat(value)
        else:
            parsed = value
        if parsed.tzinfo is not None:
            from datetime import timezone as _tz
            return parsed.astimezone(_tz.utc).replace(tzinfo=None)
        return parsed


class SShiftUpdate(SShiftBase):
    name: Optional[str] = None
    created_at: Optional[datetime] = None
    starts_at: Optional[time] = None
    ends_at: Optional[time] = None
    is_active: Optional[bool] = None


class SShiftOut(SShiftBase):
    id: int
    name: str
    created_at: Optional[datetime] = None
    starts_at: Optional[time] = None
    ends_at: Optional[time] = None
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class SShiftsCreateBulk(SShiftBase):
    shifts: list[SShiftCreate]


class SShiftUpdateItem(SShiftBase):
    shift_id: int
    name: Optional[str] = None
    created_at: Optional[datetime] = None
    starts_at: Optional[time] = None
    ends_at: Optional[time] = None
    is_active: Optional[bool] = None


class SShiftsUpdateBulk(SShiftBase):
    shifts: list[SShiftUpdateItem]


class SShiftsDeleteBulk(SShiftBase):
    shift_ids: list[int]