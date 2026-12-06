from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Library Loan Management"
    app_description: str = "REST API for managing books, members and loans"
    app_version: str = "0.1.0"
    debug: bool = False

    database_url: str = "sqlite+aiosqlite:///./app.db"
    cors_origins: list[str] = []

    redis_url: str | None = None
    cache_ttl_seconds: int = 30


settings = Settings()
