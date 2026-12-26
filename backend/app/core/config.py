from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    session_secret: SecretStr
    clerk_jwks_url: str
    clerk_issuer: str
    database_url: SecretStr
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_echo: bool = False
    db_command_timeout_seconds: float = Field(default=3.0, gt=0)
    health_check_timeout_seconds: float = Field(default=5.0, gt=0)
    allowed_origins: str = "http://localhost:3000"
    env: Literal["development", "production", "test"] = "development"
    ws_ping_interval_seconds: float = Field(default=20.0, gt=0)
    ws_idle_timeout_seconds: float = Field(default=45.0, gt=0)
    max_live_rooms: int = Field(default=200, gt=0)
    room_empty_delete_seconds: float = Field(default=120.0, gt=0)

    @field_validator("session_secret")
    @classmethod
    def _reject_empty_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("SESSION_SECRET must not be empty")
        return value

    @field_validator("database_url")
    @classmethod
    def _reject_empty_database_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("DATABASE_URL must not be empty")
        return value

    @property
    def allowed_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def cookie_secure(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
