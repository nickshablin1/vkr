import os
import json
import librosa
import asyncio
import torch
import re
import warnings
import logging
from pathlib import Path
from typing import Optional
from transformers import pipeline
from collections import OrderedDict
from services.replacements_service import replacements_service

# Подавляем все предупреждения и логи
warnings.filterwarnings("ignore")
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("torch").setLevel(logging.ERROR)
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

class WhisperTranscriber:
    def __init__(self, whisper_pipeline):
        self.pipeline = whisper_pipeline
        self.sample_rate = 16000
        
    async def transcribe_async(self, audio_path: Path) -> str:
        """Асинхронная транскрибация аудио с помощью Whisper"""
        if not self.pipeline:
            raise RuntimeError("Модель Whisper не инициализирована")

        loop = asyncio.get_event_loop()
        try:
            return await loop.run_in_executor(None, self._transcribe_sync, audio_path)
        except Exception as e:
            await self.close()
            raise RuntimeError(f"Ошибка транскрибации: {str(e)}")

    def _transcribe_sync(self, audio_path: Path) -> str:
        """Синхронная транскрибация с помощью Whisper"""
        if not audio_path.exists():
            raise FileNotFoundError(f"Аудио файл не найден: {audio_path}")

        try:
            # Загружаем аудио с помощью librosa
            audio, sampling_rate = librosa.load(
                str(audio_path),
                sr=self.sample_rate,
                mono=True
            )
            
            # Транскрипция аудио с помощью Whisper
            # Принуждаем модель к распознаванию русского языка
            result = self.pipeline(
                {"raw": audio, "sampling_rate": sampling_rate},
                generate_kwargs={"language": "russian", "task": "transcribe"}
            )
            text = result.get("text", "")
            
            # Применяем форматирование времени и замены
            formatted_text = self._format_time_in_text(text)
            
            return formatted_text
            
        except Exception as e:
            raise RuntimeError(f"Ошибка транскрибации аудио: {str(e)}")

    def _format_time_in_text(self, text: str) -> str:
        """
        Форматирует временные метки в тексте:
        1. Ищет 4 цифры в любом месте текста (с разделителями)
        2. Если не находит, ищет 3 цифры
        3. Если не находит, использует словарь замен
        """
        # Преобразуем текст в нижний регистр для корректной обработки
        text = text.lower()

        # Получаем словарь замен из сервиса
        replacements_dict = self._get_replacements()

        # Шаг 1: Ищем 4 цифры в любом месте текста с разделителями
        # Захватываем только цифры и разделители, не окружающий текст
        match = re.search(r'(\d)\D?(\d)\D?(\d)\D?(\d)', text)
        if match:
            # Получаем полную найденную последовательность
            full_match = match.group(0)
            digits = [match.group(1), match.group(2), match.group(3), match.group(4)]
            # Формируем время из 4 цифр
            hour = int(digits[0] + digits[1])
            minute = int(digits[2] + digits[3])
            # Корректировка невалидных значений
            hour = hour % 24
            minute = minute % 60
            # Форматируем время
            formatted_time = f"{hour:02d}:{minute:02d}"
            # Заменяем только найденную последовательность цифр на отформатированное время
            return text.replace(full_match, formatted_time, 1).strip()

        # Шаг 2: Ищем 3 цифры в любом месте текста с разделителями
        # Захватываем только цифры и разделители, не окружающий текст
        match = re.search(r'(\d)\D?(\d)\D?(\d)', text)
        if match:
            # Получаем полную найденную последовательность
            full_match = match.group(0)
            digits = [match.group(1), match.group(2), match.group(3)]
            # Формируем время с ведущим нулем
            hour = int(digits[0])
            minute = int(digits[1] + digits[2])
            # Корректировка невалидных значений
            hour = hour % 24
            minute = minute % 60
            # Форматируем время
            formatted_time = f"{hour:02d}:{minute:02d}"
            # Заменяем только найденную последовательность цифр на отформатированное время
            return text.replace(full_match, formatted_time, 1).strip()

        # Шаг 3: Если цифры не найдены - используем словарь замен
        for phrase, replacement in replacements_dict.items():
            if phrase in text:
                # Заменяем первое вхождение фразы
                return text.replace(phrase, replacement, 1).strip()

        return text.strip()

    def _get_replacements(self) -> OrderedDict:
        """Получает словарь замен из сервиса с дефолтными значениями"""
        default_replacements = OrderedDict([
            ("ноль ноль ноль ноль", "00:00"),
            ("полночь", "00:00"),
            ("полдень", "12:00"),
            ("двенадцать ноль ноль", "12:00"),
        ])
        
        try:
            # Получаем словарь замен из глобального сервиса
            service_replacements = replacements_service.get_replacements()
            
            if service_replacements:
                # Объединяем, сохраняя порядок (сначала сервисные, потом дефолтные)
                combined = OrderedDict()
                # Приводим к нужному формату если нужно
                for wrong, correct in service_replacements.items():
                    replacement = correct[0] if isinstance(correct, list) else correct
                    combined[wrong] = str(replacement)
                combined.update(default_replacements)
                return combined
            else:
                return default_replacements
                
        except Exception:
            return default_replacements

    async def close(self):
        """Очистка ресурсов"""
        if self.pipeline:
            del self.pipeline
            self.pipeline = None
            # Очистка GPU памяти если доступна
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


class WhisperService:
    """
    Класс-обёртка для асинхронной загрузки и выгрузки модели Whisper.
    """
    model_subdir = "whisper"

    @classmethod
    async def load_model(cls, app):
        """
        Асинхронно загрузить модель Whisper в app.state.whisper_model.
        Вызывать в lifespan перед yield.
        """
        from config import settings
        
        # Получаем полный путь к модели из настроек
        model_path = settings.paths.VOICE_MODELS_DIR / cls.model_subdir

        # Диагностика системы
        print("Диагностика системы:")
        print(f"PyTorch версия: {torch.__version__}")
        
        # Проверяем доступность CUDA
        cuda_available = torch.cuda.is_available()
        print(f"CUDA доступна: {cuda_available}")
        
        if cuda_available:
            print(f"CUDA версия: {torch.version.cuda}")
            print(f"Количество GPU: {torch.cuda.device_count()}")
            if torch.cuda.device_count() > 0:
                print(f"Название GPU: {torch.cuda.get_device_name(0)}")
                print(f"Доступно VRAM: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
        
        # Определяем устройство для работы
        if cuda_available:
            device = 0  # GPU
            torch_dtype = torch.float16  # FP16 для экономии памяти на GPU
            print("Используется GPU для обработки")
        else:
            device = -1  # CPU 
            torch_dtype = torch.float32  # FP32 для CPU
            print("CUDA недоступна, используется CPU (будет медленнее)")
            print("Для ускорения установите PyTorch с поддержкой CUDA")

        # Запускаем загрузку модели во внешнем потоке
        loop = asyncio.get_running_loop()
        
        def load_whisper_pipeline():
            try:
                return pipeline(
                    task="automatic-speech-recognition",
                    model=str(model_path),
                    tokenizer=str(model_path),
                    feature_extractor=str(model_path),
                    device=device,
                    torch_dtype=torch_dtype,
                    return_timestamps=False
                )
            except Exception as e:
                print(f"Ошибка загрузки модели: {e}")
                raise
        
        print("Загрузка модели Whisper...")
        whisper_pipeline = await loop.run_in_executor(None, load_whisper_pipeline)

        # Храним модель в состоянии приложения
        app.state.whisper_model = whisper_pipeline
        print("Whisper model successfully loaded")

    @classmethod
    async def unload_model(cls, app):
        """
        Удалить модель из состояния и освободить ресурсы.
        Вызывать в lifespan после yield.
        """
        if hasattr(app.state, "whisper_model"):
            del app.state.whisper_model
            # Очистка GPU памяти если доступна
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            print("Whisper model successfully unloaded")

    @classmethod
    def clear_gpu_memory(cls):
        """Очищает память GPU для оптимизации производительности."""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize() 