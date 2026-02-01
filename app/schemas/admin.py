"""Admin specific schemas."""
from typing import List, Optional
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel
from app.schemas.user import UserResponse
from app.schemas.experience import ExperienceListItem
from app.schemas.comment import CommentResponse

class AdminChatMsg(BaseModel):
    """Admin view of a chat message."""
    id: UUID
    sender_id: UUID
    receiver_id: UUID
    content: str
    created_at: datetime
    sender_name: Optional[str] = None
    receiver_name: Optional[str] = None

    class Config:
        from_attributes = True

class AdminConversationSummary(BaseModel):
    """Summary of a conversation with another user."""
    other_user_id: UUID
    other_user_name: str
    last_message: str
    last_message_at: datetime
    message_count: int

class AdminUserDetailResponse(BaseModel):
    """Comprehensive user details for admin."""
    user: UserResponse
    experiences: List[ExperienceListItem]
    comments: List[CommentResponse]
    saved_experiences: List[ExperienceListItem]
    chats: List[AdminChatMsg]
