from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    ANTHROPIC_API_KEY: str = ""
    SD_API_URL: str = "http://localhost:7860"
    SD_MODEL: str = "v1-5-pruned-emaonly"
    UPLOAD_DIR: str = "static/uploads"
    NOVELS_DIR: str = "static/novels"
    DATABASE_URL: str = "sqlite+aiosqlite:///./novels.db"
    SECRET_KEY: str = "change-me"
    MAX_LECTURE_SIZE_MB: int = 50

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

BASE_DIR = Path(__file__).parent.parent
UPLOAD_PATH = BASE_DIR / settings.UPLOAD_DIR
NOVELS_PATH = BASE_DIR / settings.NOVELS_DIR

UPLOAD_PATH.mkdir(parents=True, exist_ok=True)
NOVELS_PATH.mkdir(parents=True, exist_ok=True)
