"""Observability integrations."""
from __future__ import annotations

from app.config import Settings


def configure_observability(settings: Settings) -> None:
    """Initialize optional observability integrations."""
    if settings.sentry_dsn_backend:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration

        sentry_sdk.init(
            dsn=settings.sentry_dsn_backend,
            environment=settings.env,
            release=settings.static_asset_version,
            integrations=[FastApiIntegration()],
            traces_sample_rate=0.05,
        )
