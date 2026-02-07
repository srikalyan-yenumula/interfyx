"""Comment schemas."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class CommentCreate(BaseModel):
    """Schema for creating a comment."""
    content: str = Field(..., min_length=1, max_length=2000)
    parent_id: Optional[UUID] = None  # For replies


class CommentResponse(BaseModel):
    """Schema for comment response."""
    id: UUID
    experience_id: UUID
    user_id: UUID
    parent_id: Optional[UUID] = None
    content: str
    is_flagged: bool
    created_at: datetime
    
    # Upvotes
    upvote_count: int = 0
    user_has_upvoted: bool = False
    
    @field_validator('upvote_count', mode='before')
    @classmethod
    def set_default_zero(cls, v):
        return v or 0
    
    # Author info
    author_name: Optional[str] = None
    author_branch: Optional[str] = None
    
    # Replies (only 1-level deep)
    replies: List["CommentResponse"] = []
    
    class Config:
        from_attributes = True


# Enable self-reference for nested replies
CommentResponse.model_rebuild()
