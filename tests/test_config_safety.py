"""Configuration hardening tests for staging/production safety checks."""
import pytest

from app.config import Settings


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValueError):
        Settings(
            env="production",
            database_url="postgresql://user:pass@localhost:5432/test",
            jwt_secret_key="x" * 32,
            secret_key="y" * 32,
            google_client_id="valid-client-id",
            google_client_secret="valid-client-secret",
            cors_origins=["*"],
            allowed_hosts=["example.com"],
        )


def test_staging_requires_non_sqlite_database():
    with pytest.raises(ValueError):
        Settings(
            env="staging",
            database_url="sqlite:///./not-allowed.db",
            jwt_secret_key="x" * 32,
            secret_key="y" * 32,
            google_client_id="valid-client-id",
            google_client_secret="valid-client-secret",
            cors_origins=["https://staging.example.com"],
            allowed_hosts=["staging.example.com"],
        )
