"""Application configuration using Pydantic Settings."""
from functools import lru_cache
from typing import Literal, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_DATABASE_URL = "sqlite:///./app.db"
DEV_JWT_SECRET = "dev-jwt-secret-change-this-before-deploying"
DEV_SESSION_SECRET = "dev-session-secret-change-this-before-deploying"
DEV_GOOGLE_CLIENT_ID = "dev-google-client-id"
DEV_GOOGLE_CLIENT_SECRET = "dev-google-client-secret"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
        enable_decoding=False,
    )

    # Environment
    env: Literal["development", "staging", "production"] = "development"

    # Core app secrets
    database_url: str = DEV_DATABASE_URL
    jwt_secret_key: str = DEV_JWT_SECRET
    secret_key: str = DEV_SESSION_SECRET

    # Auth/session
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    allowed_email_domain: str = ""
    google_client_id: str = DEV_GOOGLE_CLIENT_ID
    google_client_secret: str = DEV_GOOGLE_CLIENT_SECRET

    # HTTP security and platform
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8000", "http://127.0.0.1:8000"])
    allowed_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1"])
    static_asset_version: str = "dev"

    # DB runtime tuning
    sqlalchemy_pool_size: int = 10
    sqlalchemy_max_overflow: int = 20
    sqlalchemy_pool_timeout: int = 30
    db_statement_timeout_ms: int = 8000

    # WebSocket safety
    websocket_max_message_bytes: int = 16384
    websocket_min_send_interval_seconds: float = 0.2
    websocket_max_events_per_minute: int = 180

    # Product/admin
    email_from: str = "noreply@college.edu"
    admin_email: str = Field(default="admin@college.edu", validation_alias="ADMIN_EMAIL")

    # Observability
    sentry_dsn_backend: Optional[str] = None
    sentry_dsn_frontend: Optional[str] = None

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def is_runtime_hardened(self) -> bool:
        return self.env in {"staging", "production"}

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            if not value.strip():
                return []
            normalized = value.strip()
            if normalized.startswith("[") and normalized.endswith("]"):
                normalized = normalized[1:-1]
            normalized = normalized.replace('"', "").replace("'", "")
            value = normalized
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def parse_allowed_hosts(cls, value):
        if isinstance(value, str):
            if not value.strip():
                return []
            normalized = value.strip()
            if normalized.startswith("[") and normalized.endswith("]"):
                normalized = normalized[1:-1]
            normalized = normalized.replace('"', "").replace("'", "")
            value = normalized
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_runtime_safety(self):
        if self.is_runtime_hardened:
            if self.database_url == DEV_DATABASE_URL or self.database_url.startswith("sqlite"):
                raise ValueError("A managed PostgreSQL DATABASE_URL is required in staging/production")
            if self.jwt_secret_key in {DEV_JWT_SECRET, "", "changeme"} or len(self.jwt_secret_key) < 32:
                raise ValueError("A strong JWT_SECRET_KEY (>=32 chars) is required in staging/production")
            if self.secret_key in {DEV_SESSION_SECRET, "", "changeme"} or len(self.secret_key) < 32:
                raise ValueError("A strong SECRET_KEY (>=32 chars) is required in staging/production")
            if self.google_client_id in {DEV_GOOGLE_CLIENT_ID, ""}:
                raise ValueError("GOOGLE_CLIENT_ID is required in staging/production")
            if self.google_client_secret in {DEV_GOOGLE_CLIENT_SECRET, ""}:
                raise ValueError("GOOGLE_CLIENT_SECRET is required in staging/production")
            if "*" in self.cors_origins:
                raise ValueError("CORS wildcard is not allowed in staging/production")
            if not self.cors_origins:
                raise ValueError("At least one CORS origin is required in staging/production")
            if "*" in self.allowed_hosts or not self.allowed_hosts:
                raise ValueError("Explicit allowed_hosts are required in staging/production")
        return self


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
