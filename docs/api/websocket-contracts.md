# WebSocket Event Contracts

## Endpoints

- Notifications: `/ws/notifications?token=<jwt>`
- Chat: `/ws/chat?token=<jwt>`

`token` must be a valid JWT for an active, non-suspended user.

## Common Error Payload

```json
{
  "type": "error",
  "message": "human readable error"
}
```

## Notifications WS

### Server -> Client

1. Initial unread count on connect:
```json
{
  "type": "unread_count",
  "data": { "count": 3 }
}
```

2. Notification event:
```json
{
  "type": "notification",
  "data": {
    "id": "uuid",
    "user_id": "uuid",
    "type": "message",
    "content": "New message",
    "related_id": "uuid-or-null",
    "is_read": false,
    "created_at": "ISO-8601"
  }
}
```

3. Ping/pong:
- Client may send plain text `ping`
- Server responds:
```json
{ "type": "pong" }
```

## Chat WS

### Client -> Server

Supported client event:
```json
{
  "type": "send_message",
  "to_user_id": "uuid",
  "content": "message body",
  "client_id": "optional-client-id"
}
```

Constraints:
- `content` length: `1..5000`
- Payload max size enforced by config
- Event rate throttled (min interval + per-minute cap)

### Server -> Client

1. Delivered message:
```json
{
  "type": "message",
  "data": {
    "id": "uuid",
    "sender_id": "uuid",
    "receiver_id": "uuid",
    "content": "text",
    "is_read": false,
    "created_at": "ISO-8601"
  }
}
```

2. Sender acknowledgment:
```json
{
  "type": "message_ack",
  "data": {
    "id": "uuid",
    "sender_id": "uuid",
    "receiver_id": "uuid",
    "content": "text",
    "is_read": false,
    "created_at": "ISO-8601",
    "client_id": "optional-client-id"
  }
}
```

3. Chat request update:
```json
{
  "type": "chat_request",
  "data": { "...": "chat request payload" }
}
```
