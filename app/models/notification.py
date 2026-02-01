import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base

def get_utc_now():
    return datetime.now(timezone.utc)

class Notification(Base):
    """Notification for a user."""
    
    __tablename__ = "notifications"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # type: 'message', 'chat_request', 'system', etc.
    type = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    
    # ID of the related object (e.g., chat request ID, message ID, or sender ID)
    related_id = Column(UUID(as_uuid=True), nullable=True)
    
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id], backref="notifications")
    
    def __repr__(self):
        return f"<Notification {self.id} for {self.user_id}>"
