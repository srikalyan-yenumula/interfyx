"""Message and chat schemas."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.message import ChatRequestStatus


# --- Chat Request Schemas ---

class ChatRequestResponse(BaseModel):
    """Schema for chat request response."""
    id: UUID
    sender_id: UUID
    receiver_id: UUID
    status: ChatRequestStatus
    created_at: datetime
    
    # Sender/receiver info
    sender_name: Optional[str] = None
    receiver_name: Optional[str] = None
    receiver_name: Optional[str] = None
    last_message: Optional[str] = None
    is_anonymous: bool = False
    
    class Config:
        from_attributes = True


    class Config:
        from_attributes = True


class ChatRequestCreate(BaseModel):
    """Schema for creating a chat request."""
    source_experience_id: Optional[UUID] = None


class ChatRequestUpdate(BaseModel):
    """Schema for updating chat request status."""
    status: ChatRequestStatus


# --- Message Schemas ---

class MessageCreate(BaseModel):
    """Schema for sending a message."""
    content: str = Field(..., min_length=1, max_length=5000)


class MessageResponse(BaseModel):
    """Schema for message response."""
    id: UUID
    sender_id: UUID
    receiver_id: UUID
    content: str
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# --- Conversation Schema ---

class ConversationResponse(BaseModel):
    """Schema for conversation list item."""
    user_id: UUID
    user_name: Optional[str] = None
    user_branch: Optional[str] = None
    last_message: Optional[str] = None
    last_message_at: Optional[datetime] = None
    unread_count: int = 0
    is_muted: bool = False


# --- Block Schema ---

class BlockUserRequest(BaseModel):
    """Schema for blocking/muting a user."""
    is_muted: bool = False  # True = mute only, False = full block


class BlockedUserResponse(BaseModel):
    """Schema for blocked user response."""
    id: UUID
    blocked_id: UUID
    blocked_name: Optional[str] = None
    is_muted: bool
    created_at: datetime
    
    class Config:
        from_attributes = True
