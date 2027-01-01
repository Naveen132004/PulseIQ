"""Application settings. Every value comes from the environment; secrets have no defaults."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = []

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: SecretStr
    redis_db: int = 0

    jwt_secret: SecretStr = Field(min_length=32)
    field_encryption_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 14

    s3_endpoint_url: str
    s3_access_key: str
    s3_secret_key: SecretStr
    s3_bucket: str = "pulseiq-private"
    s3_region: str = "us-east-1"

    # The assistant is switched off until a key is set. Never put a key in the code.
    # Two providers are supported. If both keys are set, Anthropic is used.
    anthropic_api_key: SecretStr | None = None
    assistant_model: str = "claude-opus-5-5"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    # Any mail server that accepts a login. Without one, development keeps emails to read locally.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str = "PulseIQ <no-reply@pulseiq.example>"

    # Optional: an Overpass server for hospitals outside PulseIQ. Off when empty.
    places_url: str | None = None
    # Optional: a Nominatim server that turns a town's name into a position. Off when empty.
    geocode_url: str | None = None

    @field_validator(
        "anthropic_api_key",
        "gemini_api_key",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "places_url",
        "geocode_url",
        mode="before",
    )
    @classmethod
    def _blank_means_unset(cls, value: object) -> object:
        return value or None

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def redis_url(self) -> str:
        password = self.redis_password.get_secret_value()
        return f"redis://:{password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
