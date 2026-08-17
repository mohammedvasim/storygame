from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    API_PREFIX: str = "/api"
    DEBUG: bool = True

    DATABASE_URL: Optional[str] = None

    ALLOWED_ORIGINS: List[str] = Field(default_factory=list)

    GROQ_API_KEY: str
    SERVICE_URL: Optional[str] = None

    class Config:
        env_file = PROJECT_ROOT / ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()
