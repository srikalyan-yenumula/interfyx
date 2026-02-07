# Campus Interview Platform

Production-hardened FastAPI application for campus interview experiences, messaging, moderation, and notifications.

## Auth Model

- Google OAuth is the only login path.
- JWT bearer tokens protect API/WebSocket routes.
- Staging/production config rejects insecure defaults.

## Stack

- Backend: FastAPI, SQLAlchemy, Alembic, PostgreSQL
- Frontend: Jinja templates + Tailwind (pinned build artifact)
- Realtime: WebSocket notifications + chat with REST fallback
- Observability: Structured logs + optional Sentry

## Local Setup

1. Create env file:
```bash
copy .env.example .env
```

2. Install backend deps:
```bash
pip install -r requirements.txt
```

3. Install frontend build deps:
```bash
npm ci
npm run build:css
```

4. Run migrations:
```bash
python -m alembic upgrade head
```

5. Start server:
```bash
uvicorn app.main:app --reload
```

## Deterministic Quality Gates

```bash
python -m pytest
python -m compileall app
python verify_production.py
```

## Deployment Model (Render)

- `staging`: auto deploy from `main` after predeploy verification.
- `production`: manual workflow dispatch + environment approval + smoke tests.
- Predeploy command: `python -m alembic upgrade head && python verify_production.py`.

## Realtime Interfaces

- Notifications WS: `/ws/notifications?token=...`
- Chat WS: `/ws/chat?token=...`
- REST fallback remains available for chat/notifications UX continuity.

## Ops Docs

- Release checklist: `docs/operations/release-checklist.md`
- Rollback playbook: `docs/operations/rollback-playbook.md`
- On-call runbook: `docs/operations/oncall-runbook.md`
- Backup/restore: `docs/operations/backup-restore.md`
- WebSocket event contracts: `docs/api/websocket-contracts.md`
