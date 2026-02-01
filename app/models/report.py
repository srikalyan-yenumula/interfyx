"""Report and AdminAction models for moderation."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class TargetType(str, enum.Enum):
    """Target type for reports and admin actions."""
    EXPERIENCE = "experience"
    COMMENT = "comment"
    USER = "user"
    MESSAGE = "message"


class ReportStatus(str, enum.Enum):
    """Report status enum."""
    PENDING = "pending"
    REVIEWED = "reviewed"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class AdminActionType(str, enum.Enum):
    """Admin action type enum."""
    REMOVE_EXPERIENCE = "remove_experience"
    REMOVE_COMMENT = "remove_comment"
    SUSPEND_USER = "suspend_user"
    UNSUSPEND_USER = "unsuspend_user"
    DISMISS_REPORT = "dismiss_report"
    RESOLVE_REPORT = "resolve_report"
    UNFLAG_CONTENT = "unflag_content"
    VIEW_USER_DETAILS = "view_user_details"
    VIEW_CHAT_HISTORY = "view_chat_history"


class Report(Base):
    """User report on content or users."""
    
    __tablename__ = "reports"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reporter_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    target_type = Column(SQLEnum(TargetType), nullable=False, index=True)
    target_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    reason = Column(Text, nullable=False)
    status = Column(SQLEnum(ReportStatus), default=ReportStatus.PENDING, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    reporter = relationship("User", foreign_keys=[reporter_id])
    
    def __repr__(self):
        return f"<Report {self.target_type} {self.target_id}>"


class AdminAction(Base):
    """Audit trail for admin moderation actions."""
    
    __tablename__ = "admin_actions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admin_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    action_type = Column(SQLEnum(AdminActionType), nullable=False)
    target_type = Column(SQLEnum(TargetType), nullable=False)
    target_id = Column(UUID(as_uuid=True), nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    admin = relationship("User", foreign_keys=[admin_id])
    
    def __repr__(self):
        return f"<AdminAction {self.action_type} on {self.target_type}>"
