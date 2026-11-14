import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

# ВАЖНО: вне класса
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Interior Planner"
    VERSION: str = "0.3.0"
    DEBUG: bool = False

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    DATABASE_URL: str = "sqlite:///./storage/database.db"

    yolo_model_path: str = "app/parsing/yolo_seg_best.pt"

    STORAGE_PATH: str = str(BASE_DIR / "storage")
    MAX_UPLOAD_SIZE_MB: int = 50

    AI_PROVIDER: str = "openai"
    AI_API_KEY: str = ""
    AI_API_BASE: str = "https://neuroapi.host/v1"
    AI_MODEL: str = "gpt-4o"
    # ИИ-судья детекции при парсинге (платный запрос к VLM). Работает только на
    # запасном пути — когда стены не удалось снять с изображения и план собран
    # по стенам YOLO; при геометрии по изображению он не вызывается.
    AI_REVIEW_ENABLED: bool = False

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        extra="ignore",
    )


settings = Settings()
os.makedirs(settings.STORAGE_PATH, exist_ok=True)