from typing import Optional
from datetime import datetime, timezone, date
from pydantic import BaseModel, ConfigDict, field_validator


class SProductSkuBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SProductSku(SProductSkuBase):
    id: Optional[int]
    name: str
    created_at: Optional[datetime]
    is_active: bool
    line_id: int
    section_id: int


class SProductSkuShort(SProductSkuBase):
    """Короткое представление продукта SKU для встраивания в другие схемы"""
    id: int
    name: str
    is_active: bool
    line_id: int
    section_id: int


class SProductSkuCreate(SProductSkuBase):
    name: str
    is_active: bool
    line_id: int
    section_id: int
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


class SProductSkuUpdate(SProductSkuBase):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    line_id: Optional[int] = None
    section_id: Optional[int] = None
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


class SProductSkuOut(SProductSku):
    """Полное представление продукта"""
    model_config = ConfigDict(from_attributes=True)


# Схемы для ProductRelease
class SProductReleaseBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SProductRelease(SProductReleaseBase):
    id: int
    sku_id: int
    line_id: int
    supervisor_id: Optional[int]
    quantity: float

    shift: int
    type: str
    release_date: Optional[date]


class SProductReleaseCreate(SProductReleaseBase):
    sku_id: int
    line_id: int
    supervisor_id: Optional[int] = None
    quantity: float
    shift: int
    type: str
    created_at: Optional[datetime] = None
    release_date: Optional[date] = None
    
    # shift теперь целочисленный идентификатор смены
    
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


class SProductReleaseUpdate(SProductReleaseBase):
    sku_id: Optional[int] = None
    line_id: Optional[int] = None
    supervisor_id: Optional[int] = None
    quantity: Optional[float] = None
    shift: Optional[int] = None
    type: Optional[str] = None
    created_at: Optional[datetime] = None
    release_date: Optional[date] = None
    
    # shift теперь целочисленный идентификатор смены
            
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


class SProductReleaseOut(SProductRelease):
    """Полное представление релиза продукта"""
    model_config = ConfigDict(from_attributes=True)


class SProductReleaseDeleteBulk(SProductReleaseBase):
    """Схема для массового удаления выработки продукции"""
    release_ids: list[int]


class SProductSkuUpdateItem(BaseModel):
    """Элемент массового обновления SKU"""
    model_config = ConfigDict(extra="forbid")
    id: int
    data: SProductSkuUpdate


class SProductSkuUpdateBulk(BaseModel):
    """Схема для массового обновления продуктов SKU"""
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "updates": [
                    {
                        "id": 1,
                        "data": {
                            "name": "Новое имя SKU 1",
                            "is_active": True,
                            "line_id": 2,
                            "section_id": 3
                        }
                    },
                    {
                        "id": 2,
                        "data": {
                            "name": "Новое имя SKU 2",
                            "is_active": False,
                            "section_id": 1
                        }
                    }
                ]
            }
        }
    )
    updates: list[SProductSkuUpdateItem] 