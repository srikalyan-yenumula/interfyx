# Realtime Scaling Assumptions (Current Cycle)

## Current Assumption

- WebSocket connection state is in-process memory.
- Deployment target is single application instance for hardened MVP.

## Impact

- No cross-instance fanout; events are only delivered by the process holding client sockets.
- Horizontal scaling requires a shared pub/sub backbone (Redis/NATS/etc.).

## Safe Behavior Today

- If WS disconnects, frontend falls back to REST polling.
- Reconnect uses bounded exponential backoff.
- Chat and notifications remain functionally available through REST endpoints.
