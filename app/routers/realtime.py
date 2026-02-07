"""WebSocket routes for notifications and chat."""
from __future__ import annotations

import json
import logging
from typing import Optional, Literal
from uuid import UUID
from time import monotonic

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, ValidationError, ConfigDict

from app.database import get_db
from app.utils.security import get_user_from_token
from app.core.realtime import notifications_manager, chat_manager
from app.models.notification import Notification
from app.schemas.notification import NotificationResponse
from app.schemas.message import MessageResponse
from app.services.chat_service import create_message
from app.config import get_settings

router = APIRouter()
logger = logging.getLogger(__name__)
settings = get_settings()


class ChatSendEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["send_message"]
    to_user_id: UUID
    content: str = Field(..., min_length=1, max_length=5000)
    client_id: Optional[str] = Field(default=None, max_length=128)


async def push_unread_count(db: Session, user_id: UUID) -> None:
    count = db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == False
    ).count()
    await notifications_manager.send_to_user(user_id, {
        "type": "unread_count",
        "data": {"count": count}
    })


@router.websocket("/ws/notifications")
async def notifications_ws(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    user = get_user_from_token(token or "", db)
    if not user:
        await websocket.close(code=1008)
        return

    await notifications_manager.connect(user.id, websocket)
    await push_unread_count(db, user.id)

    try:
        while True:
            payload = await websocket.receive_text()
            if len(payload.encode("utf-8")) > settings.websocket_max_message_bytes:
                await websocket.send_json({"type": "error", "message": "Payload too large"})
                await websocket.close(code=1009)
                break
            if payload.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await notifications_manager.disconnect(user.id, websocket)


@router.websocket("/ws/chat")
async def chat_ws(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    user = get_user_from_token(token or "", db)
    if not user:
        await websocket.close(code=1008)
        return

    await chat_manager.connect(user.id, websocket)
    last_send_at = 0.0
    window_started = monotonic()
    events_in_window = 0
    abuse_events = 0

    try:
        while True:
            raw_payload = await websocket.receive_text()
            payload_size = len(raw_payload.encode("utf-8"))
            if payload_size > settings.websocket_max_message_bytes:
                await websocket.send_json({"type": "error", "message": "Payload too large"})
                await websocket.close(code=1009)
                break

            now = monotonic()
            if now - window_started >= 60:
                window_started = now
                events_in_window = 0

            events_in_window += 1
            if events_in_window > settings.websocket_max_events_per_minute:
                abuse_events += 1
                await websocket.send_json({"type": "error", "message": "Rate limit exceeded. Try again later."})
                if abuse_events >= 3:
                    await websocket.close(code=1008)
                    break
                continue

            try:
                payload = json.loads(raw_payload)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON payload"})
                continue

            now = monotonic()
            if now - last_send_at < settings.websocket_min_send_interval_seconds:
                abuse_events += 1
                await websocket.send_json({"type": "error", "message": "Too many events. Slow down."})
                if abuse_events >= 5:
                    await websocket.close(code=1008)
                    break
                continue
            last_send_at = now

            try:
                event = ChatSendEvent.model_validate(payload)
                message, notification = create_message(db, user, event.to_user_id, event.content)
                message_data = MessageResponse.model_validate(message).model_dump(mode="json")

                # Deliver to receiver
                await chat_manager.send_to_user(event.to_user_id, {"type": "message", "data": message_data})

                # ACK to sender
                ack_data = dict(message_data)
                if event.client_id:
                    ack_data["client_id"] = event.client_id
                await chat_manager.send_to_user(user.id, {"type": "message_ack", "data": ack_data})

                # Push notification + unread count
                if notification:
                    notif_data = NotificationResponse.model_validate(notification).model_dump(mode="json")
                    await notifications_manager.send_to_user(event.to_user_id, {"type": "notification", "data": notif_data})
                    await push_unread_count(db, event.to_user_id)

            except HTTPException as exc:
                await websocket.send_json({"type": "error", "message": exc.detail})
            except ValidationError:
                await websocket.send_json({"type": "error", "message": "Invalid event payload"})
            except Exception as exc:
                logger.exception("chat_ws_unexpected_error", extra={"user_id": str(user.id)})
                await websocket.send_json({"type": "error", "message": "Failed to send message"})

    except WebSocketDisconnect:
        pass
    finally:
        await chat_manager.disconnect(user.id, websocket)
