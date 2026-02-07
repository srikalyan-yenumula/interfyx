# Campus Interview Platform - Product and Runtime Notes

**Version:** 2.0 Hardened MVP  
**Date:** February 7, 2026

## Product Scope

- Interview experience publishing and discovery
- Moderated comments and reporting
- Request-based one-to-one chat
- Notification center with realtime push + unread sync
- Admin moderation and audit actions

## Authentication and Access

- Google OAuth only (`/api/auth/login/google`, `/api/auth/google/callback`)
- Domain restriction enforced by `ALLOWED_EMAIL_DOMAIN`
- JWT bearer auth for APIs and WebSockets
- Suspended users are blocked from authenticated access

## Runtime Contracts

- Health endpoint: `/health` (DB + migration state)
- Notifications API: `/api/notifications?limit=&offset=&unread_only=`
- WebSockets:
  - `/ws/notifications?token=...`
  - `/ws/chat?token=...`

## Reliability and Safety

- Startup fails fast when DB is down or migrations mismatch
- SQLAlchemy pre-ping, statement timeout, and pool tuning enabled
- Production/staging config rejects:
  - wildcard CORS
  - missing or weak secrets
  - sqlite database URLs
- WS payload validation, size limits, and abuse throttling enabled

## Deployment

- Render staging + production services defined in `render.yaml`
- CI checks run tests, migrations, startup verification, dependency audit, and CSS build
- Deploy workflow enforces predeploy verification and smoke tests

## Operations

- Runbooks and release procedures:
  - `docs/operations/release-checklist.md`
  - `docs/operations/rollback-playbook.md`
  - `docs/operations/oncall-runbook.md`
  - `docs/operations/backup-restore.md`
