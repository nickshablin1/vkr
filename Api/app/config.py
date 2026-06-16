import sys
from pathlib import Path
from typing import ClassVar

from pydantic_settings import BaseSettings, SettingsConfigDict


class PathConfig:
    def __init__(self):
        self.BASE_DIR = Path(__file__).resolve().parent.parent
        self.APP_DIR = self.BASE_DIR / "app"
        self.TEMP_DIR = self.APP_DIR / "temp"
        self.TEMPLATES_DIR = self.APP_DIR / "templates"
        self.STATIC_DIR = self.APP_DIR / "static"
        self.VOICE_MODELS_DIR = self.APP_DIR / "utils" / "neiro" / "models"

        if str(self.BASE_DIR) not in sys.path:
            sys.path.append(str(self.BASE_DIR))


class LogConfig:
    """Класс для настроек логирования"""
    
    @staticmethod
    def get_config() -> dict:
        """Возвращает конфигурацию логирования"""
        return {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(asctime)s | %(levelname)s | %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                },
            },
            "handlers": {
                "default": {
                    "formatter": "default",
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout",
                },
            },
            "root": {
                "level": "INFO",
                "handlers": ["default"],
            },
            "loggers": {
                "uvicorn": {
                    "level": "INFO",
                    "handlers": ["default"],
                    "propagate": False,
                },
                "uvicorn.error": {
                    "level": "INFO",
                    "handlers": ["default"],
                    "propagate": False,
                },
                "uvicorn.access": {
                    "level": "INFO",
                    "handlers": ["default"],
                    "propagate": False,
                },
            },
        }


class Settings(BaseSettings):
    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASS: str
    DB_NAME: str

    KC_URL: str
    KC_PUBLIC_URL: str | None = None
    KC_REALM: str
    KC_CLIENT_ID: str
    KC_CLIENT_SECRET: str
    KC_REDIRECT_URI: str
    KC_POST_LOGOUT_URI: str
    SESSION_SECRET_KEY: str

    paths: ClassVar[PathConfig] = PathConfig()

    @property
    def DB_URL(self):
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    model_config = SettingsConfigDict(env_file=(paths.APP_DIR / ".env.template", paths.APP_DIR / ".env"))


settings = Settings()

# Конфигурация логирования через класс
LOG_CONFIG = LogConfig.get_config()
