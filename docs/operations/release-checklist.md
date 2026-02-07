# Release Checklist

## Pre-merge

1. `python -m pytest` passes.
2. `python -m compileall app` passes.
3. `python -m alembic upgrade head` succeeds on clean DB.
4. `python verify_production.py` passes with release env values.
5. `npm run build:css` succeeds and `static/css/tailwind-built.css` is updated.
6. `pip-audit --strict --desc` reports no known vulnerabilities.

## Staging Gate

1. Push to `main` triggers CI and deploy workflow.
2. Render staging deploy hook succeeds.
3. Smoke tests pass:
   - `/health` returns `status=ok`
   - `/api/experiences` returns 200
   - `/api/auth/me` anonymous returns 401/403
   - `/api/auth/login/google` redirects
4. Review staging logs for 5xx/auth spikes.

## Production Gate

1. Manual workflow dispatch with target `production`.
2. Environment approval granted in GitHub.
3. Render production deploy hook succeeds.
4. Production smoke test passes.
5. Monitor 30-minute soak:
   - error rate
   - auth failures
   - DB connectivity alerts
