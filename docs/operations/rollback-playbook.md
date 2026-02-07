# Rollback Playbook

## Trigger Conditions

- sustained 5xx increase after release
- auth callback failures above baseline
- migration-caused runtime errors
- critical regression in chat/notifications

## Immediate Actions

1. Announce incident in team channel.
2. Freeze further deploys.
3. Capture failing request IDs and key logs.

## Rollback Steps (Render)

1. Open Render service release history.
2. Redeploy previous known-good release.
3. Confirm `/health` is green.
4. Run smoke tests against rolled-back service.

## Migration Policy

- Prefer forward-fix migrations.
- Only run Alembic downgrade if explicitly validated in staging.
- If downgrade is unsafe, keep schema and rollback app code to compatible version.

## Communication Template

```
Incident: Production rollback initiated
Reason: <symptom>
Start time: <UTC timestamp>
Action: Reverted to release <id>
Impact: <scope>
Next update: <time>
```
