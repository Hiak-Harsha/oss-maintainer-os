"""Application configuration using Pydantic Settings."""

from functools import lru_cache

from cryptography.fernet import Fernet
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for OSS Maintainer OS."""

    model_config = SettingsConfigDict(
        env_prefix="OSSM_",
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OSS Maintainer OS"
    env: str = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./oss_maintainer_os.db"

    encryption_key: str = ""
    admin_api_key: str = "dev-local-admin-key"
    github_webhook_secret: str = ""

    github_token: str = ""
    github_api_url: str = "https://api.github.com"

    ai_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:latest"
    ai_timeout_seconds: int = 15

    pulse_base_url: str = "http://localhost:8001"
    pulse_api_key: str = ""
    outbound_webhook_secret: str = ""

    discord_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    scheduler_enabled: bool = True
    scheduler_interval_seconds: int = 900

    @field_validator("encryption_key", mode="before")
    @classmethod
    def ensure_encryption_key(cls, value: str) -> str:
        """Generate an ephemeral Fernet key in development if none is configured."""
        if value and value.strip():
            return value.strip()
        return Fernet.generate_key().decode("utf-8")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
