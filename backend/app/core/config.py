"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CodePilot AI"
    APP_ENV: str = "development"
    APP_VERSION: str = "1.0.0"
    LOG_LEVEL: str = "INFO"
    PORT: int = Field(default=8000, ge=1, le=65535)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    DATABASE_URL: str = "sqlite:///./codepilot.db"

    # LLM Provider
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str = ""
    LLM_TIMEOUT_SECONDS: int = Field(default=30, ge=5, le=120)
    LLM_MAX_RETRIES: int = Field(default=2, ge=0, le=5)

    # Docker Sandbox
    SANDBOX_IMAGE: str = "codepilot-python-sandbox:latest"
    SANDBOX_TIMEOUT_SECONDS: int = Field(default=5, ge=1, le=30)
    SANDBOX_MEMORY_LIMIT: str = "128m"
    SANDBOX_CPU_LIMIT: str = "0.5"
    SANDBOX_PIDS_LIMIT: int = 64
    SANDBOX_MAX_CODE_BYTES: int = Field(default=65536, ge=1024, le=524288)
    SANDBOX_MAX_OUTPUT_BYTES: int = Field(default=32768, ge=1024, le=262144)

    # Agent Orchestration
    MAX_FIX_ATTEMPTS: int = 3

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def has_llm_credentials(self) -> bool:
        return bool(self.LLM_API_KEY and self.LLM_API_KEY.strip()) and self.LLM_PROVIDER.lower() != "none"


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
