import os
from typing import List
from dotenv import load_dotenv

load_dotenv()

try:
    from pydantic_settings import BaseSettings as _BaseSettings
except ImportError:
    from pydantic import BaseModel as _BaseSettings


def _parse_bool(val: str, default: bool = False) -> bool:
    if val is None or val == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(raw: str) -> List[str]:
    if not raw or raw.strip() == "*":
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class Settings(_BaseSettings):
    APP_NAME: str = "Alladin"
    API_V1_STR: str = "/api"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    ALLOWED_ORIGINS: List[str] = _parse_origins(os.getenv("ALLOWED_ORIGINS", "*"))
    SSL_VERIFY: bool = _parse_bool(os.getenv("SSL_VERIFY", "false"), default=False)
    CACHE_MAX_ITEMS: int = int(os.getenv("CACHE_MAX_ITEMS", "256"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info")

    DEFAULT_INDIA_BENCHMARK: str = "^NSEI"
    DEFAULT_US_BENCHMARK: str = "^GSPC"
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "fallback")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")


settings = Settings()
