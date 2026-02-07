"""Chat service helpers shared across REST and WebSocket flows."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc

from app.models.user import User
from app.models.message import ChatRequest, ChatRequestStatus, Message, BlockedUser
from app.models.notification import Notification

logger = logging.getLogger(__name__)


def is_blocked(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    block = db.query(BlockedUser).filter(
        or_(
            and_(BlockedUser.blocker_id == user1_id, BlockedUser.blocked_id == user2_id),
            and_(BlockedUser.blocker_id == user2_id, BlockedUser.blocked_id == user1_id)
        )
    ).first()
    return block is not None and not block.is_muted


def has_accepted_chat(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    request = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user1_id, ChatRequest.receiver_id == user2_id),
            and_(ChatRequest.sender_id == user2_id, ChatRequest.receiver_id == user1_id)
        ),
        ChatRequest.status == ChatRequestStatus.ACCEPTED
    ).first()
    return request is not None


def can_view_chat(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    request = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user1_id, ChatRequest.receiver_id == user2_id),
            and_(ChatRequest.sender_id == user2_id, ChatRequest.receiver_id == user1_id)
        ),
        ChatRequest.status.in_([ChatRequestStatus.ACCEPTED, ChatRequestStatus.PENDING])
    ).first()
    return request is not None


def check_rate_limit(db: Session, user_id: UUID) -> None:
    last_msg = db.query(Message.created_at).filter(
        Message.sender_id == user_id
    ).order_by(desc(Message.created_at)).first()

    if last_msg:
        last_created_at = last_msg.created_at
        now = datetime.now(timezone.utc)

        if last_created_at.tzinfo is None:
            last_created_at = last_created_at.replace(tzinfo=timezone.utc)

        time_diff = (now - last_created_at).total_seconds()

        if time_diff < 1.0:
            logger.warning("Rate limit exceeded for user %s", user_id)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait a second."
            )


def create_message(
    db: Session,
    sender: User,
    receiver_id: UUID,
    content: str
) -> Tuple[Message, Optional[Notification]]:
    """Create a message with all validations and notification creation."""
    content = (content or "").strip()
    if not content or len(content) > 5000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content is invalid or too long"
        )

    check_rate_limit(db, sender.id)

    if receiver_id == sender.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send message to yourself"
        )

    if not has_accepted_chat(db, sender.id, receiver_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No accepted chat with this user. Send a chat request first."
        )

    if is_blocked(db, sender.id, receiver_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot send message to this user"
        )

    message = Message(
        sender_id=sender.id,
        receiver_id=receiver_id,
        content=content
    )
    db.add(message)
    db.flush()

    notification = None
    mute_check = db.query(BlockedUser).filter(
        BlockedUser.blocker_id == receiver_id,
        BlockedUser.blocked_id == sender.id,
        BlockedUser.is_muted == True
    ).first()

    if not mute_check:
        notification = Notification(
            user_id=receiver_id,
            type="message",
            content=f"New message from {sender.name}",
            related_id=sender.id  # Use sender ID so clicking redirects to chat with them
        )
        db.add(notification)

    db.commit()
    db.refresh(message)

    return message, notification
