from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from contextlib import asynccontextmanager
import logging
from logging.config import dictConfig
import sys
import asyncio

from network import MDNSService
from utils.neiro import WhisperService
from db import close_db_connections
from routers import routers
from services.replacements_service import replacements_service
from config import LOG_CONFIG, settings
from services.tasks import consume_audio_queue
from middleware.auth import register_auth_middleware


dictConfig(LOG_CONFIG)

logger = logging.getLogger(__name__)

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    logger.info("Политика событий установлена")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    
    try:
        await WhisperService.load_model(app)
        await MDNSService.register_mdns()
        await replacements_service.initialize()

        app.state.priority_queue = asyncio.Queue()
        app.state.default_queue = asyncio.Queue()
        priority_workers = 2
        default_workers = 2
        app.state.queue_workers = []
        for i in range(priority_workers):
            app.state.queue_workers.append(
                asyncio.create_task(consume_audio_queue(app, app.state.priority_queue, f"priority-{i}"))
            )
        for i in range(default_workers):
            app.state.queue_workers.append(
                asyncio.create_task(consume_audio_queue(app, app.state.default_queue, f"default-{i}"))
            )
        logger.info("Все сервисы запущены успешно")
        
    except Exception as e:
        logger.exception("Ошибка инициализации сервисов")
        raise

    yield

    try:
        if getattr(app.state, "queue_workers", None):
            for worker in app.state.queue_workers:
                worker.cancel()
            await asyncio.gather(*app.state.queue_workers, return_exceptions=True)
        
        await WhisperService.unload_model(app)
        await MDNSService.unregister_mdns()
        await close_db_connections()
        logger.info("Все сервисы остановлены корректно")
        
    except Exception as e:
        logger.exception("Ошибка при завершении работы сервисов")


app = FastAPI(
    title="Voice API",
    version="1.0.0",
    lifespan=lifespan
)

register_auth_middleware(app)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SESSION_SECRET_KEY,
    session_cookie="kc_session",
    max_age=60 * 60 * 8,  # 8 hours
    https_only=False,      # set True in production (HTTPS)
    same_site="lax",
)

app.mount(
    "/static",
    StaticFiles(directory=settings.paths.STATIC_DIR),
    name="static",
)

for router in routers:
    app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    try:
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=8000,
            reload=False,
            log_config=LOG_CONFIG,
            loop="asyncio"
        )
    except OSError as e:
        if e.winerror == 64:
            logger.error("Сетевая ошибка Windows: %s", e)
            logger.warning("Попробуйте перезапустить приложение")
        else:
            logger.error("Ошибка сети: %s", e)
    except Exception as e:
        logger.exception("Критическая ошибка")
