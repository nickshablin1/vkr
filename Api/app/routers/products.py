from typing import Optional, List
from datetime import date
from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Query

from repository.products import ProductSkuRepository, ProductReleaseRepository
from repository.plans import PlansRepository, ProductivityRepository
from schemas.products import (
    SProductSkuCreate, SProductSkuUpdate, SProductSkuOut, SProductSkuUpdateBulk,
    SProductReleaseCreate, SProductReleaseUpdate, SProductReleaseOut, SProductReleaseDeleteBulk
)
from schemas.plans import (
    SPlansCreate, SPlansUpdate, SPlansOut, SPlansCreateBulk, SPlansUpdateBulk
)
from schemas.productivity import (
    SProductivityCreate, SProductivityUpdate, SProductivityOut
)



router = APIRouter(
    prefix="/v1/products",
    tags=["products"],
)


# Product SKU endpoints

@router.post(
    path="/sku",
    name="Create Product SKU",
    response_model=SProductSkuOut,
)
async def create_product_sku(
        data: SProductSkuCreate
):
    """
    Создать новый продукт SKU.
    
    Создает новую запись продукта SKU в системе с указанными параметрами:
    - name: Название продукта SKU
    - is_active: Статус активности (True/False)
    - line_id: ID производственной линии
    - section_id: ID секции производства
    - created_at: Дата создания (опционально, по умолчанию текущее время)
    """
    product = await ProductSkuRepository.create_product_sku(data)
    return product


@router.get(
    path="/sku/{product_id}",
    name="Get Product SKU by ID",
    response_model=SProductSkuOut,
)
async def get_product_sku(
        product_id: int
):
    """
    Получить продукт SKU по ID.
    
    Возвращает детальную информацию о продукте SKU по его уникальному идентификатору.
    
    Args:
        product_id: Уникальный идентификатор продукта SKU
        
    Returns:
        SProductSkuOut: Полная информация о продукте SKU
        
    Raises:
        HTTPException 404: Если продукт SKU с указанным ID не найден
    """
    product = await ProductSkuRepository.get_product_sku_by_id(product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product SKU not found"
        )
    return product


@router.get(
    path="/sku",
    name="Get All Product SKUs",
    response_model=List[SProductSkuOut],
)
async def get_all_product_skus(
        is_active: Optional[bool] = None,
        line_id: Optional[int] = None,
        section_id: Optional[int] = None
):
    """
    Получить все продукты SKU с возможностью фильтрации.
    
    Возвращает список всех продуктов SKU в системе с опциональной фильтрацией
    по статусу активности, производственной линии и секции.
    
    Args:
        is_active: Фильтр по статусу активности (True/False/None)
        line_id: Фильтр по ID производственной линии (опционально)
        section_id: Фильтр по ID секции производства (опционально)
        
    Returns:
        List[SProductSkuOut]: Список продуктов SKU, соответствующих фильтрам
    """
    products = await ProductSkuRepository.get_all_product_skus(is_active=is_active, line_id=line_id, section_id=section_id)
    return products


@router.patch(
    path="/sku/bulk",
    name="Update Product SKUs Bulk",
    response_model=List[SProductSkuOut],
)
async def update_product_skus_bulk(
        data: SProductSkuUpdateBulk
):
    """
    Массовое обновление продуктов SKU.
    
    Обновляет несколько продуктов SKU за один запрос. Каждый элемент массива
    содержит ID продукта и данные для обновления. Поддерживает частичное обновление
    любых полей:
    - name: Название продукта SKU
    - is_active: Статус активности
    - line_id: ID производственной линии
    - section_id: ID секции производства
    - created_at: Дата создания
    
    Args:
        data: Объект с массивом обновлений в формате:
              {"updates": [{"id": int, "data": {поля для обновления}}]}
              
    Returns:
        List[SProductSkuOut]: Список успешно обновленных продуктов SKU
        
    Raises:
        HTTPException 400: Если не предоставлены обновления или ни один продукт не был обновлен
        
    Note:
        Операция выполняется в рамках одной транзакции. Ошибки в отдельных элементах
        не прерывают обработку остальных.
    """
    if not data.updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No updates provided"
        )
    
    updated_products = await ProductSkuRepository.update_product_skus_bulk(data)
    
    if not updated_products:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No products were updated. Check product IDs and update data."
        )
    
    return updated_products


@router.patch(
    path="/sku/{product_id}",
    name="Update Product SKU",
    response_model=SProductSkuOut,
)
async def update_product_sku(
        product_id: int,
        data: SProductSkuUpdate
):
    """
    Обновить продукт SKU.
    
    Обновляет один продукт SKU по его ID. Можно частично обновить любые поля:
    - name: Название продукта SKU
    - is_active: Статус активности
    - line_id: ID производственной линии
    - section_id: ID секции производства
    - created_at: Дата создания
    
    Args:
        product_id: Уникальный идентификатор продукта SKU для обновления
        data: Объект с данными для обновления (только заполненные поля будут изменены)
        
    Returns:
        SProductSkuOut: Обновленная информация о продукте SKU
        
    Raises:
        HTTPException 404: Если продукт SKU с указанным ID не найден
    """
    product = await ProductSkuRepository.update_product_sku(product_id, data)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product SKU not found"
        )
    return product



@router.delete(
    path="/sku/{product_id}",
    name="Delete Product SKU",
)
async def delete_product_sku(
        product_id: int
):
    """
    Удалить продукт SKU.
    
    Удаляет продукт SKU из системы по его уникальному идентификатору.
    
    Args:
        product_id: Уникальный идентификатор продукта SKU для удаления
        
    Returns:
        dict: Сообщение об успешном удалении
        
    Raises:
        HTTPException 404: Если продукт SKU с указанным ID не найден
        
    Warning:
        Операция необратима. Удаленный продукт SKU нельзя восстановить.
    """
    deleted = await ProductSkuRepository.delete_product_sku(product_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product SKU not found"
        )
    return {"message": "Product SKU deleted successfully"}


# Product Release endpoints
@router.post(
    path="/release",
    name="Create Product Release",
    response_model=SProductReleaseOut,
)
async def create_product_release(
        data: SProductReleaseCreate
):
    """Создать новый релиз продукта"""
    release = await ProductReleaseRepository.create_product_release(data)
    return release


@router.get(
    path="/release/{release_id}",
    name="Get Product Release by ID",
    response_model=SProductReleaseOut,
)
async def get_product_release(
        release_id: int
):
    """Получить релиз продукта по ID"""
    release = await ProductReleaseRepository.get_product_release_by_id(release_id)
    if not release:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product Release not found"
        )
    return release


@router.get(
    path="/release",
    name="Get All Product Releases",
    response_model=List[SProductReleaseOut],
)
async def get_all_product_releases(
        sku_id: Optional[int] = None,
        line_id: Optional[int] = None,
        supervisor_id: Optional[int] = None,
        type_filter: Optional[str] = None,
        release_date: Optional[date] = Query(None, description="Дата выпуска (YYYY-MM-DD)")
):
    """Получить все релизы продуктов с возможностью фильтрации"""
    releases = await ProductReleaseRepository.get_all_product_releases(
        sku_id=sku_id,
        line_id=line_id,
        supervisor_id=supervisor_id,
        type_filter=type_filter,
        release_date=release_date,
    )
    return releases


@router.patch(
    path="/release/{release_id}",
    name="Update Product Release",
    response_model=SProductReleaseOut,
)
async def update_product_release(
        release_id: int,
        data: SProductReleaseUpdate
):
    """Обновить релиз продукта"""
    release = await ProductReleaseRepository.update_product_release(release_id, data)
    if not release:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product Release not found"
        )
    return release


@router.delete(
    path="/release/bulk",
    name="Delete Product Releases Bulk",
)
async def delete_product_releases_bulk(
        data: SProductReleaseDeleteBulk
):
    """Массовое удаление выработки продукции"""
    deleted_count = await ProductReleaseRepository.delete_product_releases_bulk(data.release_ids)
    return {
        "message": f"Successfully deleted {deleted_count} product releases",
        "deleted_count": deleted_count,
        "requested_count": len(data.release_ids)
    }


# Plans endpoints
@router.post(
    path="/plans",
    name="Create Plan",
    response_model=SPlansOut,
)
async def create_plan(
        data: SPlansCreate
):
    """Создать новый план"""
    plan = await PlansRepository.create_plan(data)
    return plan


@router.post(
    path="/plans/bulk",
    name="Create Plans Bulk",
    response_model=List[SPlansOut],
)
async def create_plans_bulk(
        data: SPlansCreateBulk
):
    """Массовое создание планов"""
    plans = await PlansRepository.create_plans_bulk(data)
    return plans


@router.get(
    path="/plans/{plan_id}",
    name="Get Plan by ID",
    response_model=SPlansOut,
)
async def get_plan(
        plan_id: int
):
    """Получить план по ID"""
    plan = await PlansRepository.get_plan_by_id(plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found"
        )
    return plan


@router.get(
    path="/plans",
    name="Get All Plans",
    response_model=List[SPlansOut],
)
async def get_all_plans(
        sku_id: Optional[int] = Query(None, description="ID продукта SKU"),
        shift: Optional[int] = Query(None, description="ID смены"),
        month: Optional[int] = Query(None, ge=1, le=12, description="Месяц (1-12)"),
        year: Optional[int] = Query(None, ge=2020, le=2050, description="Год")
):
    """Получить все планы с возможностью фильтрации по SKU ID, смене, месяцу и году"""
    plans = await PlansRepository.get_all_plans(
        sku_id=sku_id, 
        shift=shift, 
        month=month, 
        year=year
    )
    return plans


@router.patch(
    path="/plans/bulk",
    name="Update Plans Bulk",
    response_model=List[SPlansOut],
)
async def update_plans_bulk(
        data: SPlansUpdateBulk
):
    """Массовое обновление планов с корректировками"""
    plans = await PlansRepository.update_plans_bulk(data)
    return plans


@router.delete(
    path="/plans/{plan_id}",
    name="Delete Plan",
)
async def delete_plan(
        plan_id: int
):
    """Удалить план"""
    deleted = await PlansRepository.delete_plan(plan_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found"
        )
    return {"message": "Plan deleted successfully"}


# Productivity endpoints
@router.post(
    path="/productivity",
    name="Create Productivity",
    response_model=SProductivityOut,
)
async def create_productivity(
        data: SProductivityCreate
):
    """Создать новую запись продуктивности"""
    productivity = await ProductivityRepository.create_productivity(data)
    return productivity


@router.get(
    path="/productivity/{productivity_id}",
    name="Get Productivity by ID",
    response_model=SProductivityOut,
)
async def get_productivity(
        productivity_id: int
):
    """Получить продуктивность по ID"""
    productivity = await ProductivityRepository.get_productivity_by_id(productivity_id)
    if not productivity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Productivity not found"
        )
    return productivity


@router.get(
    path="/productivity",
    name="Get All Productivity",
    response_model=List[SProductivityOut],
)
async def get_all_productivity(
        line_id: Optional[int] = Query(None, description="ID линии"),
        is_active: Optional[bool] = Query(None, description="Статус активности")
):
    """Получить все записи продуктивности с возможностью фильтрации"""
    productivity = await ProductivityRepository.get_all_productivity(line_id=line_id, is_active=is_active)
    return productivity


@router.patch(
    path="/productivity/{productivity_id}",
    name="Update Productivity",
    response_model=SProductivityOut,
)
async def update_productivity(
        productivity_id: int,
        data: SProductivityUpdate
):
    """Обновить продуктивность"""
    productivity = await ProductivityRepository.update_productivity(productivity_id, data)
    if not productivity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Productivity not found"
        )
    return productivity


@router.delete(
    path="/productivity/{productivity_id}",
    name="Delete Productivity",
)
async def delete_productivity(
        productivity_id: int
):
    """Удалить продуктивность"""
    deleted = await ProductivityRepository.delete_productivity(productivity_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Productivity not found"
        )
    return {"message": "Productivity deleted successfully"}

