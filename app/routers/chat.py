import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc, func

from app.database import get_db
from app.models.user import User
from app.models.message import ChatRequest, Message, BlockedUser, ChatRequestStatus
from app.models.notification import Notification
from app.models.experience import InterviewExperience
from app.schemas.message import (
    ChatRequestResponse,
    ChatRequestUpdate,
    ChatRequestCreate,
    MessageCreate,
    MessageResponse,
    ConversationResponse,
    BlockUserRequest,
    BlockedUserResponse
)
from app.utils.security import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Chat"])


class ContactAdminRequest(BaseModel):
    reason: str


@router.post("/contact-admin")
async def contact_admin(
    data: ContactAdminRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Request support from the admin."""
    if not data.reason.strip():
        raise HTTPException(status_code=400, detail="Reason cannot be empty")

    # 1. Deterministic Admin Selection
    admin_email = "okaticheppali@gmail.com"
    admin = db.query(User).filter(User.email == admin_email).first()
    
    if not admin:
        # Fallback to any admin if specific one not found (safety net)
        admin = db.query(User).filter(User.is_admin == True).order_by(User.created_at.asc()).first()
        
    if not admin:
        raise HTTPException(status_code=404, detail="No admin available at the moment")

    if admin.id == current_user.id:
         raise HTTPException(status_code=400, detail="You are the admin!")

    # 2. Check for existing active request
    existing = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == current_user.id, ChatRequest.receiver_id == admin.id),
            and_(ChatRequest.sender_id == admin.id, ChatRequest.receiver_id == current_user.id)
        ),
        ChatRequest.status.in_([ChatRequestStatus.PENDING, ChatRequestStatus.ACCEPTED])
    ).first()

    if existing:
        return {
            "detail": "Already requested", 
            "chat_request_id": existing.id,
            "receiver_id": admin.id
        }

    # 3. Handle Chat Request (Create or Reactivate)
    try:
        # Check for previously rejected request from THIS user to reactivate
        previously_rejected = db.query(ChatRequest).filter(
            ChatRequest.sender_id == current_user.id,
            ChatRequest.receiver_id == admin.id,
            ChatRequest.status == ChatRequestStatus.REJECTED
        ).first()

        if previously_rejected:
            chat_req = previously_rejected
            chat_req.status = ChatRequestStatus.PENDING
            chat_req.created_at = datetime.now(timezone.utc)
            chat_req.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(chat_req)
        else:
            chat_req = ChatRequest(
                sender_id=current_user.id,
                receiver_id=admin.id,
                status=ChatRequestStatus.PENDING 
            )
            db.add(chat_req)
            db.commit()
            db.refresh(chat_req)

        # 4. Create First Message
        msg_content = f"Support request: {data.reason}"
        message = Message(
            sender_id=current_user.id,
            receiver_id=admin.id,
            content=msg_content
        )
        db.add(message)
        db.commit()

        # No Generic Notification as requested
        
        return {
            "detail": "Request sent successfully", 
            "chat_request_id": chat_req.id,
            "receiver_id": admin.id
        }

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to contact admin: {e}")
        raise HTTPException(status_code=500, detail="Failed to send request")


def is_blocked(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    """Check if either user has blocked the other."""
    block = db.query(BlockedUser).filter(
        or_(
            and_(BlockedUser.blocker_id == user1_id, BlockedUser.blocked_id == user2_id),
            and_(BlockedUser.blocker_id == user2_id, BlockedUser.blocked_id == user1_id)
        )
    ).first()
    return block is not None and not block.is_muted


def has_accepted_chat(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    """Check if there's an accepted chat request between users."""
    request = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user1_id, ChatRequest.receiver_id == user2_id),
            and_(ChatRequest.sender_id == user2_id, ChatRequest.receiver_id == user1_id)
        ),
        ChatRequest.status == ChatRequestStatus.ACCEPTED
    ).first()
    return request is not None


def can_view_chat(db: Session, user1_id: UUID, user2_id: UUID) -> bool:
    """Check if user can view chat (Accepted OR Pending)."""
    request = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user1_id, ChatRequest.receiver_id == user2_id),
            and_(ChatRequest.sender_id == user2_id, ChatRequest.receiver_id == user1_id)
        ),
        ChatRequest.status.in_([ChatRequestStatus.ACCEPTED, ChatRequestStatus.PENDING])
    ).first()
    return request is not None


def check_rate_limit(db: Session, user_id: UUID):
    """Enforce 1 message per second rate limit."""
    last_msg = db.query(Message.created_at).filter(
        Message.sender_id == user_id
    ).order_by(desc(Message.created_at)).first()
    
    if last_msg:
        # DB stores timezone-aware now, but if using SQLite it might be naive.
        # We ensure 'now' is compatible with whatever the DB gave us if possible,
        # OR we treat everything as UTC.
        
        last_created_at = last_msg.created_at
        now = datetime.now(timezone.utc)
        
        if last_created_at.tzinfo is None:
            # If DB returned naive, assume it was UTC (as per our previous default=utcnow)
            # Make it aware for comparison
            last_created_at = last_created_at.replace(tzinfo=timezone.utc)
            
        time_diff = (now - last_created_at).total_seconds()
        
        if time_diff < 1.0:
            logger.warning(f"Rate limit exceeded for user {user_id}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait a second."
            )


# --- Chat Requests ---

@router.post("/request/{user_id}", response_model=ChatRequestResponse)
async def send_chat_request(
    user_id: UUID,
    data: Optional[ChatRequestCreate] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a chat request to another user."""
    logger.info(f"Chat request attempt: {current_user.id} -> {user_id}")
    
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send chat request to yourself"
        )
    
    # Check if target user exists
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if blocked
    if is_blocked(db, current_user.id, user_id):
        logger.info(f"Chat request blocked: {current_user.id} -> {user_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot send request to this user"
        )
    
    # Transactional check for existing request (ACTIVE ONLY)
    existing = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == current_user.id, ChatRequest.receiver_id == user_id),
            and_(ChatRequest.sender_id == user_id, ChatRequest.receiver_id == current_user.id)
        ),
        ChatRequest.status.in_([ChatRequestStatus.PENDING, ChatRequestStatus.ACCEPTED])
    ).first()
    
    if existing:
        msg = f"Active chat request already exists ({existing.status.value})"
        logger.info(f"{msg}: {current_user.id} -> {user_id}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=msg
        )
    
    # Check for previously rejected request from THIS user to reactivate
    previously_rejected = db.query(ChatRequest).filter(
        ChatRequest.sender_id == current_user.id,
        ChatRequest.receiver_id == user_id,
        ChatRequest.status == ChatRequestStatus.REJECTED
    ).first()

    chat_request = None

    if previously_rejected:
        # Reactivate it
        previously_rejected.status = ChatRequestStatus.PENDING
        previously_rejected.created_at = datetime.now(timezone.utc)
        previously_rejected.updated_at = datetime.now(timezone.utc)
        
        chat_request = previously_rejected
    else:
        # Create new request
        try:
            chat_request = ChatRequest(
                sender_id=current_user.id,
                receiver_id=user_id
            )
            db.add(chat_request)
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create chat request: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not create request"
            )
            
    # Handle Anonymity Source of Truth
    if data and data.source_experience_id:
        experience = db.query(InterviewExperience).filter(
            InterviewExperience.id == data.source_experience_id
        ).first()
        
        # Verify that the target user is indeed the author of this experience
        if experience and experience.user_id == user_id:
            chat_request.is_anonymous = experience.is_anonymous
            
    db.commit()
    db.refresh(chat_request)
    logger.info(f"Chat request processed: {chat_request.id} (Anonymous: {chat_request.is_anonymous})")
    
    # Common: Create notification
    try:
        notif = Notification(
            user_id=user_id,
            type="chat_request",
            content=f"{current_user.name} sent you a chat request",
            related_id=chat_request.id
        )
        db.add(notif)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to send notification: {e}")
    
    receiver_name = target_user.name
    if chat_request.is_anonymous:
        receiver_name = "Anonymous User"

    return {
        "id": chat_request.id,
        "sender_id": chat_request.sender_id,
        "receiver_id": chat_request.receiver_id,
        "status": chat_request.status,
        "created_at": chat_request.created_at,
        "sender_name": current_user.name,
        "receiver_name": receiver_name
    }


@router.get("/requests", response_model=List[ChatRequestResponse])
async def list_chat_requests(
    status_filter: Optional[ChatRequestStatus] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List pending chat requests received."""
    query = db.query(ChatRequest).filter(
        ChatRequest.receiver_id == current_user.id
    )
    
    if status_filter:
        query = query.filter(ChatRequest.status == status_filter)
    else:
        query = query.filter(ChatRequest.status == ChatRequestStatus.PENDING)
    
    requests = query.order_by(desc(ChatRequest.created_at)).all()
    
    result = []
    for req in requests:
        # Fetch last message shared between these users
        last_msg = db.query(Message).filter(
            or_(
                and_(Message.sender_id == req.sender_id, Message.receiver_id == req.receiver_id),
                and_(Message.sender_id == req.receiver_id, Message.receiver_id == req.sender_id)
            )
        ).order_by(desc(Message.created_at)).first()

        sender_name = req.sender.name if req.sender else None
        if req.is_anonymous and req.status == ChatRequestStatus.PENDING:
            sender_name = "Anonymous User"

        result.append({
            "id": req.id,
            "sender_id": req.sender_id,
            "receiver_id": req.receiver_id,
            "status": req.status,
            "created_at": req.created_at,
            "sender_name": sender_name,
            "receiver_name": req.receiver.name if req.receiver else None,
            "last_message": last_msg.content if last_msg else None,
            "is_anonymous": req.is_anonymous
        })
    
    return result


@router.put("/requests/{request_id}", response_model=ChatRequestResponse)
async def update_chat_request(
    request_id: UUID,
    data: ChatRequestUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Accept or reject a chat request."""
    chat_request = db.query(ChatRequest).filter(
        ChatRequest.id == request_id,
        ChatRequest.receiver_id == current_user.id
    ).first()
    
    if not chat_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat request not found"
        )
    
    if chat_request.status != ChatRequestStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only update pending requests"
        )
    
    if data.status not in [ChatRequestStatus.ACCEPTED, ChatRequestStatus.REJECTED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be 'accepted' or 'rejected'"
        )
    
    chat_request.status = data.status
    db.commit()
    db.refresh(chat_request)
    
    return {
        "id": chat_request.id,
        "sender_id": chat_request.sender_id,
        "receiver_id": chat_request.receiver_id,
        "status": chat_request.status,
        "created_at": chat_request.created_at,
        "sender_name": chat_request.sender.name if chat_request.sender else None,
        "receiver_name": chat_request.receiver.name if chat_request.receiver else None
    }


# --- Conversations ---

@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List active conversations (accepted chat requests)."""
    # Get accepted requests where user is sender or receiver
    accepted = db.query(ChatRequest).filter(
        or_(
            ChatRequest.sender_id == current_user.id,
            ChatRequest.receiver_id == current_user.id
        ),
        ChatRequest.status == ChatRequestStatus.ACCEPTED
    ).all()
    
    conversations = []
    for req in accepted:
        # Get the other user
        other_user_id = req.receiver_id if req.sender_id == current_user.id else req.sender_id
        other_user = db.query(User).filter(User.id == other_user_id).first()
        
        if not other_user:
            continue
        
        # Get last message
        last_msg = db.query(Message).filter(
            or_(
                and_(Message.sender_id == current_user.id, Message.receiver_id == other_user_id),
                and_(Message.sender_id == other_user_id, Message.receiver_id == current_user.id)
            )
        ).order_by(desc(Message.created_at)).first()
        
        # Count unread
        unread_count = db.query(Message).filter(
            Message.sender_id == other_user_id,
            Message.receiver_id == current_user.id,
            Message.is_read == False
        ).count()
        
        # Check if muted
        block = db.query(BlockedUser).filter(
            BlockedUser.blocker_id == current_user.id,
            BlockedUser.blocked_id == other_user_id
        ).first()
        is_muted = block.is_muted if block else False

        conversations.append({
            "user_id": other_user.id,
            "user_name": other_user.name,
            "user_branch": other_user.branch,
            "last_message": last_msg.content[:50] if last_msg else None,
            "last_message_at": last_msg.created_at if last_msg else None,
            "unread_count": unread_count,
            "is_muted": is_muted
        })
    
    # Sort by last message time
    conversations.sort(key=lambda x: x["last_message_at"] or req.created_at, reverse=True)
    
    return conversations


# --- Messages ---

@router.get("/messages/{user_id}", response_model=List[MessageResponse])
async def get_messages(
    user_id: UUID,
    limit: int = Query(50, ge=1, le=100),
    before_id: Optional[UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get message history with a user."""
    # Check if chat is accepted or pending
    if not can_view_chat(db, current_user.id, user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No accepted or pending chat with this user"
        )
    
    query = db.query(Message).filter(
        or_(
            and_(Message.sender_id == current_user.id, Message.receiver_id == user_id),
            and_(Message.sender_id == user_id, Message.receiver_id == current_user.id)
        )
    )
    
    if before_id:
        before_msg = db.query(Message).filter(Message.id == before_id).first()
        if before_msg:
            query = query.filter(Message.created_at < before_msg.created_at)
    
    messages = query.order_by(desc(Message.created_at)).limit(limit).all()
    
    # Mark messages as read
    db.query(Message).filter(
        Message.sender_id == user_id,
        Message.receiver_id == current_user.id,
        Message.is_read == False
    ).update({"is_read": True})
    
    # Mark related notifications as read
    # Find notifications for THIS user, type 'message', linked to messages from SENDER
    subquery = db.query(Message.id).filter(Message.sender_id == user_id)
    
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.type == "message",
        Notification.is_read == False,
        Notification.related_id.in_(subquery)
    ).update({"is_read": True}, synchronize_session=False)

    db.commit()
    
    return list(reversed(messages))


@router.post("/messages/{user_id}", response_model=MessageResponse)
async def send_message(
    user_id: UUID,
    data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a message to a user."""
    # 1. Rate Limiting
    check_rate_limit(db, current_user.id)
    
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send message to yourself"
        )
    
    # 2. Strict Relationship Checks
    if not has_accepted_chat(db, current_user.id, user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No accepted chat with this user. Send a chat request first."
        )
    
    # 3. Block Check
    if is_blocked(db, current_user.id, user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot send message to this user"
        )
    
    # 4. Create Message
    message = Message(
        sender_id=current_user.id,
        receiver_id=user_id,
        content=data.content
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    
    # Create notification (if not muted)
    # Check if receiver has muted sender
    mute_check = db.query(BlockedUser).filter(
        BlockedUser.blocker_id == user_id,
        BlockedUser.blocked_id == current_user.id,
        BlockedUser.is_muted == True
    ).first()
    
    if not mute_check:
        notif = Notification(
            user_id=user_id,
            type="message",
            content=f"New message from {current_user.name}",
            related_id=message.id
        )
        db.add(notif)
        db.commit()
    
    logger.info(f"Message sent: {message.id} (user {current_user.id} -> {user_id})")
    
    return message


# --- Block/Mute ---

@router.post("/block/{user_id}", response_model=BlockedUserResponse)
async def block_user(
    user_id: UUID,
    data: BlockUserRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Block or mute a user."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot block yourself"
        )
    
    # Check if already blocked
    existing = db.query(BlockedUser).filter(
        BlockedUser.blocker_id == current_user.id,
        BlockedUser.blocked_id == user_id
    ).first()
    
    if existing:
        # Update mute status
        existing.is_muted = data.is_muted
        db.commit()
        db.refresh(existing)
        blocked_user = db.query(User).filter(User.id == user_id).first()
        return {
            "id": existing.id,
            "blocked_id": existing.blocked_id,
            "blocked_name": blocked_user.name if blocked_user else None,
            "is_muted": existing.is_muted,
            "created_at": existing.created_at
        }
    
    blocked_user = db.query(User).filter(User.id == user_id).first()
    if not blocked_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    block = BlockedUser(
        blocker_id=current_user.id,
        blocked_id=user_id,
        is_muted=data.is_muted
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    
    return {
        "id": block.id,
        "blocked_id": block.blocked_id,
        "blocked_name": blocked_user.name,
        "is_muted": block.is_muted,
        "created_at": block.created_at
    }


@router.delete("/block/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Unblock a user."""
    block = db.query(BlockedUser).filter(
        BlockedUser.blocker_id == current_user.id,
        BlockedUser.blocked_id == user_id
    ).first()
    
    if not block:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Block not found"
        )
    
    db.delete(block)
    db.commit()


@router.post("/unfriend/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unfriend_user(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Unfriend a user (delete chat request)."""
    # Find accepted chat request
    chat_request = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == current_user.id, ChatRequest.receiver_id == user_id),
            and_(ChatRequest.sender_id == user_id, ChatRequest.receiver_id == current_user.id)
        ),
        ChatRequest.status == ChatRequestStatus.ACCEPTED
    ).first()
    
    if not chat_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Friendship not found"
        )
    
    db.delete(chat_request)
    db.commit()
