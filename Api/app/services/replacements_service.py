import json
import os
from pathlib import Path
from typing import Dict, Optional
from config import settings


class ReplacementsService:
    """Сервис для управления словарем замен"""
    
    _instance: Optional['ReplacementsService'] = None
    _replacements: Dict[str, str] = {}
    _loaded: bool = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    async def initialize(cls) -> 'ReplacementsService':
        """Инициализация сервиса с загрузкой словаря"""
        instance = cls()
        if not instance._loaded:
            await instance._load_replacements()
        return instance
    
    async def _load_replacements(self) -> None:
        """Загрузка словаря замен из JSON файла"""
        try:
            replacements_path = settings.paths.VOICE_MODELS_DIR / "replacements.json"
            
            if replacements_path.exists():
                with open(replacements_path, "r", encoding="utf-8") as f:
                    self._replacements = json.load(f)
                print(f"Словарь замен загружен: {len(self._replacements)} правил")
            else:
                print(f"Файл словаря замен не найден: {replacements_path}")
                self._replacements = {}
                
            self._loaded = True
            
        except Exception as e:
            print(f"Ошибка загрузки словаря замен: {str(e)}")
            self._replacements = {}
            self._loaded = True
    
    def get_replacements(self) -> Dict[str, str]:
        """Получение словаря замен"""
        if not self._loaded:
            raise RuntimeError("Сервис замен не инициализирован. Вызовите initialize() сначала.")
        return self._replacements.copy()
    
    def reload_replacements(self) -> None:
        """Перезагрузка словаря замен"""
        self._loaded = False
        import asyncio
        asyncio.create_task(self._load_replacements())
    
    def get_replacement_count(self) -> int:
        """Количество правил замены"""
        return len(self._replacements)
    
    def is_loaded(self) -> bool:
        """Проверка, загружен ли словарь"""
        return self._loaded


# Создаем глобальный экземпляр
replacements_service = ReplacementsService() 