# Observability and Alert Baseline

## Required Monitors

1. Uptime check: `GET /health` every 1 minute.
2. Auth callback check: `GET /api/auth/login/google` expecting redirect.
3. Core API check: `GET /api/experiences` expecting 200.

## Alert Rules

1. Error rate spike:
   - condition: 5xx rate > 2% for 5 minutes
   - severity: high
2. Sustained 5xx:
   - condition: >= 20 responses with 5xx in 5 minutes
   - severity: critical
3. Auth failures:
   - condition: Google callback failures above baseline for 10 minutes
   - severity: high
4. DB connectivity:
   - condition: `/health` reports DB disconnected or migration mismatch
   - severity: critical

## Logging Fields (Structured)

- `request_id`
- `method`
- `path`
- `status_code`
- `latency_ms`
- `user_id` (when JWT is valid)
