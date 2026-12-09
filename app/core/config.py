from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ShelfWatch"
    debug: bool = False
    database_url: str = "postgresql+psycopg://shelfwatch:shelfwatch@localhost:5432/shelfwatch"
    secret_key: str = "change-me-in-local-env"
    file_service_url: str = "http://localhost:8001"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
