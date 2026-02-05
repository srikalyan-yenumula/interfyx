"""College models for verified selection and requests."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum
from app.database import Base


class CollegeRequestStatus(str, enum.Enum):
    """College request status enum."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


def get_utc_now():
    return datetime.now(timezone.utc)


class College(Base):
    """Verified college list."""
    
    __tablename__ = "colleges"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False, index=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    website = Column(String(255), nullable=True)
    roll_number_regex = Column(String(255), nullable=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    
    users = relationship("User", back_populates="college")


class CollegeRequest(Base):
    """User-submitted college request."""
    
    __tablename__ = "college_requests"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requested_name = Column(String(255), nullable=False)
    requested_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status = Column(SQLEnum(CollegeRequestStatus), default=CollegeRequestStatus.PENDING, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    
    requested_by_user = relationship("User", back_populates="college_requests")
