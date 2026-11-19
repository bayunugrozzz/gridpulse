from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        frozen=True,
    )

    environment: Literal["development", "testing", "production"] = Field(
        validation_alias="GRIDPULSE_ENV"
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        validation_alias="GRIDPULSE_LOG_LEVEL"
    )

    ember_api_key: SecretStr | None = None

    minio_endpoint: AnyHttpUrl
    minio_access_key: str = Field(min_length=1)
    minio_secret_key: SecretStr
    minio_bucket_bronze: str = Field(min_length=1)

    duckdb_path: Path


@lru_cache
def get_settings() -> Settings:
    return Settings()
