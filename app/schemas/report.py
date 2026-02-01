"""Report and admin moderation schemas."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.report import TargetType, ReportStatus, AdminActionType


# --- Report Schemas ---

class ReportCreate(BaseModel):
    """Schema for creating a report."""
    target_type: TargetType
    target_id: UUID
    reason: str = Field(..., min_length=10, max_length=1000)


class ReportResponse(BaseModel):
    """Schema for report response."""
    id: UUID
    reporter_id: UUID
    target_type: TargetType
    target_id: UUID
    reason: str
    status: ReportStatus
    created_at: datetime
    
    # Reporter info
    reporter_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class ReportUpdate(BaseModel):
    """Schema for updating report status."""
    status: ReportStatus


# --- Admin Action Schemas ---

class AdminActionResponse(BaseModel):
    """Schema for admin action audit log."""
    id: UUID
    admin_id: UUID
    action_type: AdminActionType
    target_type: TargetType
    target_id: UUID
    created_at: datetime
    
    # Admin info
    admin_name: Optional[str] = None
    
    class Config:
        from_attributes = True


# --- Flagged Content Schema ---

class FlaggedContentResponse(BaseModel):
    """Schema for flagged content list."""
    id: UUID
    content_type: str  # "experience" or "comment"
    content_preview: str
    flagged_reasons: List[str]
    created_at: datetime
    author_id: Optional[UUID] = None
    author_name: Optional[str] = None
