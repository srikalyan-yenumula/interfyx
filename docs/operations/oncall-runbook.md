# On-call Runbook

## Alert Priorities

1. `P1` sustained 5xx on API/health
2. `P1` DB unavailable / migration mismatch
3. `P2` auth callback failure spike
4. `P2` websocket reconnect storm / chat delivery failures

## First 10 Minutes

1. Check `/health`.
2. Review latest structured logs (`request_id`, `path`, `status_code`, `latency_ms`, `user_id`).
3. Check Sentry for grouped exceptions and release correlation.
4. Confirm latest deploy timestamp and release SHA.

## Known Failure Signatures

- `Migration Mismatch` at startup:
  - service won’t become healthy
  - action: run `python -m alembic upgrade head` in deploy context
- `Google Login failed` spikes:
  - check OAuth env vars and callback URL config
- WS `Rate limit exceeded` spikes:
  - probable abusive client or retry storm
  - verify REST fallback still serving chat/messages

## Recovery Actions

1. If release-caused: follow rollback playbook.
2. If DB transient: restart service after DB health restores.
3. If auth misconfig: fix env vars, redeploy, run smoke tests.
4. If rate abuse: block offending clients and keep fallback polling active.
