import asyncio
import logging
from datetime import datetime, time, timedelta, timezone
from typing import TypedDict

from models.tasks import TaskOrm
from utils.neiro import process_audio
from schemas.tasks import STaskAddAudio, STaskAudioError, STaskOut
from repository.tasks import TaskRepository

class TaskService:
    @classmethod
    async def add_audio(cls, task_id, audiofile_name, whisper_model, task_creation_datetime, queue_name: str | None = None):
        audio_data = await process_audio(audiofile_name, whisper_model)
        
        # Проверяем, что audio_data получен и имеет корректную структуру
        if not audio_data or audio_data.get("status") != "completed":
            # Обработка ошибки или неуспешного результата
            audio_info = STaskAudioError(
                UUID=task_id,
                equipment_failure_info=audio_data.get("results", {}).get("info", "") if audio_data else "",
                equipment_failure_reason=audio_data.get("results", {}).get("reason", "") if audio_data else "",
                equipment_failure_raw_text=audio_data.get("results", {}).get("raw_text", "") if audio_data else "",
                equipment_failure_corrected_text=audio_data.get("results", {}).get("corrected_text", "") if audio_data else "",
            )
            await TaskRepository.update_task_status(audio_info)
            return
            
        try:
            time_str = audio_data["results"]["times"][0]
            hours, minutes = map(int, time_str.split(":"))
            # Приводим дату создания задачи к наивному UTC для корректного сравнения
            if task_creation_datetime.tzinfo is not None:
                task_creation_datetime = task_creation_datetime.astimezone(timezone.utc).replace(tzinfo=None)

            # Логика построения времени отказа:
            # - default очередь: дата из task_creation_datetime, время из аудио
            # - priority очередь: прежнее поведение (UTC now с корректировкой 20 мин)
            if queue_name and queue_name.startswith("default"):
                base_date = task_creation_datetime.date()
                failure_time = datetime.combine(base_date, time(hour=hours, minute=minutes))
            else:
                # Используем timezone-aware UTC, затем приводим к наивному UTC,
                # чтобы типы были совместимы с task_creation_datetime
                current_date = datetime.now(timezone.utc).replace(tzinfo=None)
                failure_time = current_date.replace(hour=hours, minute=minutes, second=0, microsecond=0)
                # Корректировка времени отказа относительно времени создания задачи
                if failure_time - task_creation_datetime >= timedelta(minutes=20):
                    failure_time = failure_time - timedelta(days=1)
            audio_info = STaskAddAudio(
                UUID=task_id,
                equipment_failure_time=failure_time,
                equipment_failure_info=audio_data["results"]["info"],
                equipment_failure_reason=audio_data["results"]["reason"],
                equipment_failure_raw_text=audio_data["results"]["raw_text"],
                equipment_failure_corrected_text=audio_data["results"]["corrected_text"]
            )
            await TaskRepository.add_audio_data_task(audio_info)

        except (IndexError, KeyError, ValueError):
            audio_info = STaskAudioError(
                UUID=task_id,
                equipment_failure_info=audio_data["results"]["info"],
                equipment_failure_reason=audio_data["results"]["reason"],
                equipment_failure_raw_text=audio_data["results"]["raw_text"],
                equipment_failure_corrected_text=audio_data["results"]["corrected_text"],
            )
            await TaskRepository.update_task_status(audio_info)


    @staticmethod
    def to_out(tasks: list[TaskOrm]) -> list[STaskOut]:
        return [
            STaskOut.model_validate(task, from_attributes=True)
            for task in tasks
        ]


class AudioJob(TypedDict):
    task_uuid: str
    audio_uuid: str
    task_creation_datetime: datetime


async def consume_audio_queue(app, queue: asyncio.Queue, name: str) -> None:
    """Фоновый воркер: берёт задания из очереди и обрабатывает аудио."""
    whisper_model = app.state.whisper_model
    logger = logging.getLogger(__name__)
    try:
        while True:
            job: AudioJob = await queue.get()
            try:
                await TaskService.add_audio(
                    task_id=job["task_uuid"],
                    audiofile_name=job["audio_uuid"],
                    whisper_model=whisper_model,
                    task_creation_datetime=job["task_creation_datetime"],
                    queue_name=name,
                )
            except Exception:
                # Логируем и продолжаем обработку очереди, чтобы воркер не прекращал работу
                logger.exception("Ошибка обработки аудио в воркере %s для задания %s", name, job.get("task_uuid"))
            finally:
                queue.task_done()
    except asyncio.CancelledError:
        # Корректное завершение воркера при остановке приложения
        return