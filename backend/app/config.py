"""Settings loaded from the repo-root `.env` file (and real environment variables)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> repo root is two levels above `backend/`
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    # LLM, OpenAI-compatible. Groq is the default provider; set base URL and model in .env.
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""
    LLM_REASONING_EFFORT: str = "low"  # empty = do not send it (for models without it)
    LLM_CACHE: bool = True  # reuse stored replies for identical requests (backend/.cache/llm/)

    # Real LLM extraction calls allowed per calendar day, for everyone together. 0 = none.
    # Replies from the cache are free.
    EXTRACT_DAILY_CAP: int = 40

    # Signs the login session. Required, at least 32 characters, never committed.
    SESSION_SECRET: str = ""

    # Which day it is, for due visits and saved dates, wherever the server runs.
    APP_TIMEZONE: str = "Asia/Kolkata"

    # How many form questions are offered first after a visit (the rows marked Demo in the
    # format file come first). 0 = ask them all.
    FORM_QUESTION_LIMIT: int = 5

    DATABASE_URL: str = "sqlite:///./asha.db"
    CORS_ORIGINS: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        """CORS_ORIGINS split on commas, blanks removed."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
