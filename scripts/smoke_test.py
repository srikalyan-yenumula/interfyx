"""Post-deploy smoke tests for staging/production release gates."""
from __future__ import annotations

import os
import sys
import time

import httpx


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value.rstrip("/")


def wait_for_health(client: httpx.Client, base_url: str, attempts: int = 20, delay_seconds: int = 6) -> None:
    health_url = f"{base_url}/health"
    last_error = None
    for _ in range(attempts):
        try:
            response = client.get(health_url, timeout=10.0)
            if response.status_code == 200:
                payload = response.json()
                if payload.get("status") == "ok":
                    return
        except Exception as exc:  # noqa: BLE001
            last_error = exc
        time.sleep(delay_seconds)
    raise RuntimeError(f"Health check did not become ready at {health_url}. Last error: {last_error}")


def run() -> int:
    base_url = require_env("SMOKE_BASE_URL")
    with httpx.Client(follow_redirects=False) as client:
        wait_for_health(client, base_url)

        experiences = client.get(f"{base_url}/api/experiences", timeout=10.0)
        if experiences.status_code != 200:
            raise RuntimeError(f"/api/experiences expected 200, got {experiences.status_code}")

        auth_me = client.get(f"{base_url}/api/auth/me", timeout=10.0)
        if auth_me.status_code not in {401, 403}:
            raise RuntimeError(f"/api/auth/me expected 401/403 for anonymous call, got {auth_me.status_code}")

        login_google = client.get(f"{base_url}/api/auth/login/google", timeout=10.0)
        if login_google.status_code not in {302, 307}:
            raise RuntimeError(f"/api/auth/login/google expected redirect, got {login_google.status_code}")

    print("Smoke tests passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except Exception as exc:  # noqa: BLE001
        print(f"Smoke tests failed: {exc}")
        raise SystemExit(1)
