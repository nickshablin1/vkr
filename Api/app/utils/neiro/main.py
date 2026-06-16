import re
import time
import json
from typing import Dict, Any, List, Tuple

import asyncio
from fastapi import FastAPI

# Локальные модули
from utils.neiro.whisper_transcriber import WhisperTranscriber, WhisperService
from utils.neiro.classification_model_test import ClassificationTester
from config import settings


class TimeProcessor:
    @staticmethod
    def text_to_digits(text: str) -> str:
        replacements = {
            'ноль': '0', 'один': '1', 'два': '2', 'три': '3', 'четыре': '4',
            'пять': '5', 'шесть': '6', 'семь': '7', 'восемь': '8',
            'девять': '9', 'десять': '10', 'одиннадцать': '11',
            'двенадцать': '12', 'тринадцать': '13', 'четырнадцать': '14',
            'пятнадцать': '15', 'шестнадцать': '16', 'семнадцать': '17',
            'восемнадцать': '18', 'девятнадцать': '19', 'двадцать': '20',
            'тридцать': '30', 'сорок': '40', 'пятьдесят': '50',
            'час': '1', 'часа': '1', 'часов': '1', 'минут': '',
            'половина': '30', 'пол': '30', 'четверть': '15', 'без четверти': '45',
            'утра': '', 'дня': '', 'вечера': '', 'ночи': ''
        }

        text = re.sub(r'\bбез четверти\b', '45', text, flags=re.IGNORECASE)
        text = re.sub(r'\bполовина\b', '30', text, flags=re.IGNORECASE)
        text = re.sub(r'\bчетверть\b', '15', text, flags=re.IGNORECASE)
        text = re.sub(r'\b(\d+)\s+ноль\s+ноль\b', r'\1:00', text)

        for word, num in replacements.items():
            text = re.sub(rf'\b{word}\b', str(num), text, flags=re.IGNORECASE)

        return text

    @staticmethod
    def normalize_time(text: str) -> str:
        patterns = [
            (r'\b(\d{1,2})\s*[:.,-]\s*(\d{1,2})\b', r'\1:\2'),
            (r'\b(\d{1,2})\s+(\d{1,2})\b', r'\1:\2'),
            (r'\b(\d{1,2})\s*час[а-я]*\s*(\d{1,2})\s*мин[а-я]*\b', r'\1:\2'),
            (r'\b(\d{1,2})\s*ч\s*(\d{1,2})\s*м\b', r'\1:\2'),
            (r'\b(\d{1,2})\s*(\d{2})\b', r'\1:\2'),
        ]

        for pattern, replacement in patterns:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

        def fix_time_format(match):
            hours, minutes = match.groups()
            h, m = int(hours), int(minutes)
            h = h % 24
            m = m % 60
            return f"{h:02d}:{m:02d}"

        text = re.sub(r'\b(\d{1,2}):(\d{1,2})\b', fix_time_format, text)
        return text


class EnhancedTranscriptionClassifier:
    def __init__(self, whisper_model, classifier_model: str):
        self.whisper_model = whisper_model
        self.classifier_model_path = classifier_model

        self.transcriber: WhisperTranscriber = None
        self.classifier: ClassificationTester = None
        self.time_processor = TimeProcessor()
        self._initialized = False

    async def initialize(self):
        """Асинхронная инициализация всех компонентов"""
        try:
            self.transcriber = WhisperTranscriber(self.whisper_model)

            self.classifier = ClassificationTester(self.classifier_model_path)
            await self.classifier.initialize()

            self._initialized = True
        except Exception as e:
            raise RuntimeError(f"Ошибка инициализации: {str(e)}")

    async def process_audio_task(self, audio_filename: str) -> Dict[str, Any]:
        if not self._initialized:
            raise RuntimeError("Сначала вызовите await initialize()!")

        result_template = {
            "audio_filename": audio_filename,
            "status": "processing",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "results": {
                "raw_text": "",
                "corrected_text": "",
                "times": [],
                "info": "",
                "reason": ""
            },
            "error": None,
            "processing_time": None
        }

        try:
            start_time = time.time()
            audio_path = settings.paths.TEMP_DIR / audio_filename

            if not audio_path.exists():
                raise FileNotFoundError(f"Аудио файл {audio_filename} не найден")

            # Асинхронная транскрибация с помощью Whisper (уже включает коррекцию и форматирование)
            transcribed_text = await self.transcriber.transcribe_async(audio_path)
            result_template["results"]["raw_text"] = transcribed_text
            result_template["results"]["corrected_text"] = transcribed_text

            # Извлечение информации (сохраняем все цифры)
            result_template["results"]["info"] = self._extract_info(transcribed_text)

            # Классификация
            classification = await self.classifier.predict(transcribed_text)
            result_template["results"]["reason"] = classification.get('reason')

            # Временные метки берем из результатов классификации
            result_template["results"]["times"] = classification.get('time').split(', ') or []

            result_template["processing_time"] = time.time() - start_time
            result_template["status"] = "completed"

        except Exception as e:
            result_template["status"] = "error"
            result_template["error"] = {
                "type": type(e).__name__,
                "message": str(e),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            }
            # Очистка ресурсов при ошибке
            await self._cleanup()

        return result_template

    async def _cleanup(self):
        """Очистка ресурсов"""
        if self.transcriber:
            await self.transcriber.close()

    def _extract_info(self, text: str) -> str:
        # Удаляем временные метки и стоп-слова, СОХРАНЯЯ ЦИФРЫ
        text = re.sub(
            r'\b\d{1,2}[:\.ч]\d{2}\b|'
            r'\b(?:сегодня|вчера|завтра|дня|вечера|ночи|часа|часов|минут)\b',
            '',
            text,
            flags=re.IGNORECASE
        )
        # Удаляем пунктуацию, но сохраняем цифры
        text = re.sub(r'[^а-яА-ЯёЁ0-9\s]', '', text)
        # Удаляем лишние пробелы
        return re.sub(r'\s+', ' ', text).strip()[:300]


async def process_audio(audio_filename: str, whisper_model):
    models_dir = settings.paths.VOICE_MODELS_DIR

    try:
        processor = EnhancedTranscriptionClassifier(
            whisper_model=whisper_model,
            classifier_model=str(models_dir / "lgbm_classifier.pkl")
        )

        await processor.initialize()
        result = await processor.process_audio_task(audio_filename)
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=False))
        return result

    except Exception as e:
        error_result = {
            "audio_filename": audio_filename,
            "status": "critical_error",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "results": {
                "raw_text": "",
                "corrected_text": "",
                "times": [],
                "info": "",
                "reason": ""
            },
            "error": {
                "type": type(e).__name__,
                "message": str(e),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            },
            "processing_time": None
        }
        print(json.dumps(error_result, ensure_ascii=False, indent=2, sort_keys=False))
        return error_result
