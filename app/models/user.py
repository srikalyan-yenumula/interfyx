"""User model for Google OAuth authenticated users."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, Integer, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    """Student year role."""
    FIRST_YEAR = "1st_year"
    SECOND_YEAR = "2nd_year"
    THIRD_YEAR = "3rd_year"
    FOURTH_YEAR = "4th_year"
    ALUMNI = "alumni"


class ProfileVisibility(str, enum.Enum):
    """Profile visibility settings."""
    PUBLIC = "public"
    LIMITED = "limited"


def get_utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    """User model for campus students."""
    
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    
    # Legacy OTP fields retained for backward schema compatibility.
    email_verified = Column(Boolean, default=False)
    otp_hash = Column(String(255), nullable=True)
    otp_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Legacy OTP rate limiting fields retained for compatibility.
    last_otp_request_at = Column(DateTime(timezone=True), nullable=True)
    otp_request_count = Column(Integer, default=0)
    
    # Profile Info
    name = Column(String(100), nullable=True)
    branch = Column(String(100), nullable=True)
    college_id = Column(UUID(as_uuid=True), ForeignKey("colleges.id"), nullable=True, index=True)
    roll_number = Column(String(50), nullable=True, unique=True)
    batch_year = Column(Integer, nullable=True)
    role = Column(SQLEnum(UserRole), nullable=True)
    profile_visibility = Column(SQLEnum(ProfileVisibility), default=ProfileVisibility.PUBLIC, nullable=False)
    
    # Status
    is_admin = Column(Boolean, default=False, index=True)
    is_suspended = Column(Boolean, default=False, index=True)
    onboarding_completed = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)
    

    # Relationships
    college = relationship("College", back_populates="users")
    college_requests = relationship("CollegeRequest", back_populates="requested_by_user", lazy="dynamic")
    experiences = relationship("InterviewExperience", back_populates="author", lazy="dynamic")
    comments = relationship("Comment", back_populates="author", lazy="dynamic")
    upvotes = relationship("Upvote", back_populates="user", lazy="dynamic")
    saved_experiences = relationship("SavedExperience", back_populates="user", lazy="dynamic")
    comment_upvotes = relationship("CommentUpvote", back_populates="user", lazy="dynamic")


    def __repr__(self):
        return f"<User {self.email}>"
