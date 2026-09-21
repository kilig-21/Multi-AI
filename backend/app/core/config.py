from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_prefix="APP_",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://multi_agent:change-me@127.0.0.1:5432/multi_agent"
    session_secret: str = Field(default="development-only-change-me-please-1234", min_length=32)
    model_execution_mode: Literal["mock", "real"] = "mock"
    model_api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
