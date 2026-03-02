from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    bot_token: str
    database_url: str = "sqlite+aiosqlite:///./dev.db"
    openai_api_key: str
    openai_base_url: str | None = None
    openai_model: str = "gpt-5.2"
    proxy_url: str | None = None
    smartvend_base_url: str = "https://api.smartvend.ru"
    log_level: str = "INFO"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
