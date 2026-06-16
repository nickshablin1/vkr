from fastapi import APIRouter, HTTPException
from services.replacements_service import replacements_service
from typing import Dict, Any

router = APIRouter(
    prefix="/v1/replacements",
    tags=["replacements"],
)

@router.get(
    path="/status",
    name="Get Replacements Status"
)
async def get_replacements_status() -> Dict[str, Any]:
    """Получить статус сервиса замен"""
    try:
        return {
            "loaded": replacements_service.is_loaded(),
            "count": replacements_service.get_replacement_count(),
            "status": "active" if replacements_service.is_loaded() else "not_loaded"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения статуса: {str(e)}")

@router.post(
    path="/reload",
    name="Reload Replacements"
)
async def reload_replacements() -> Dict[str, Any]:
    """Перезагрузить словарь замен"""
    try:
        old_count = replacements_service.get_replacement_count()
        replacements_service.reload_replacements()
        
        # Ждем немного, чтобы перезагрузка завершилась
        import asyncio
        await asyncio.sleep(1)
        
        new_count = replacements_service.get_replacement_count()
        
        return {
            "success": True,
            "message": "Словарь замен перезагружен",
            "old_count": old_count,
            "new_count": new_count
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка перезагрузки: {str(e)}")

@router.get(
    path="/sample",
    name="Get Sample Replacements"
)
async def get_sample_replacements(limit: int = 10) -> Dict[str, Any]:
    """Получить несколько примеров из словаря замен"""
    try:
        replacements = replacements_service.get_replacements()
        
        # Берем первые несколько записей как примеры
        sample = dict(list(replacements.items())[:limit])
        
        return {
            "total_count": len(replacements),
            "sample_count": len(sample),
            "sample": sample
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения примеров: {str(e)}") 