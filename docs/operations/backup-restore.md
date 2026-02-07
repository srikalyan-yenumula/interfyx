# Backup and Restore Procedure (Managed Postgres)

## Backup Policy

1. Enable daily automated backups in provider settings.
2. Keep point-in-time recovery (PITR) enabled where available.
3. Retain at least 7 days of snapshots for MVP.

## Before High-risk Changes

1. Create manual snapshot immediately before schema-affecting release.
2. Record snapshot ID in release notes.

## Restore Drill (Staging)

1. Restore from latest snapshot into a temporary staging DB.
2. Point staging `DATABASE_URL` to restored DB.
3. Run:
   - `alembic current`
   - `python verify_production.py`
   - smoke tests
4. Validate key tables (`users`, `interview_experiences`, `messages`, `notifications`).

## Production Restore

1. Declare incident and freeze writes.
2. Restore target snapshot/PITR timestamp.
3. Rebind service `DATABASE_URL`.
4. Run `python -m alembic upgrade head` only if required by restored state.
5. Validate `/health` and smoke tests.
