"""Chat-related models: ChatRequest, Message, BlockedUser."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, Enum as SQLEnum, UniqueConstraint, Index, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


def get_utc_now():
    return datetime.now(timezone.utc)


class ChatRequestStatus(str, enum.Enum):
    """Chat request status enum."""
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class ChatRequest(Base):
    """Chat request between users."""
    
    __tablename__ = "chat_requests"
    __table_args__ = (
        UniqueConstraint('sender_id', 'receiver_id', name='uq_chat_requests_sender_receiver'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sender_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    receiver_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status = Column(SQLEnum(ChatRequestStatus), default=ChatRequestStatus.PENDING)
    is_anonymous = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)
    
    # Relationships
    sender = relationship("User", foreign_keys=[sender_id])
    receiver = relationship("User", foreign_keys=[receiver_id])
    
    def __repr__(self):
        return f"<ChatRequest {self.sender_id} -> {self.receiver_id}>"


class Message(Base):
    """Direct message between users."""
    
    __tablename__ = "messages"
    __table_args__ = (
        Index('idx_messages_sender_created', 'sender_id', text('created_at DESC')),
        Index('idx_messages_sender_receiver', 'sender_id', 'receiver_id'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sender_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    receiver_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    
    # Relationships
    sender = relationship("User", foreign_keys=[sender_id])
    receiver = relationship("User", foreign_keys=[receiver_id])
    
    def __repr__(self):
        return f"<Message {self.sender_id} -> {self.receiver_id}>"


class BlockedUser(Base):
    """Blocked/muted user relationship."""
    
    __tablename__ = "blocked_users"
    __table_args__ = (
        UniqueConstraint('blocker_id', 'blocked_id', name='uq_blocked_users_blocker_blocked'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    blocker_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    blocked_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_muted = Column(Boolean, default=False)  # Muted only vs fully blocked
    
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    
    # Relationships
    blocker = relationship("User", foreign_keys=[blocker_id])
    blocked = relationship("User", foreign_keys=[blocked_id])
    
    def __repr__(self):
        return f"<BlockedUser {self.blocker_id} blocked {self.blocked_id}>"
