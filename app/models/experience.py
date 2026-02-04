"""Interview Experience and Round models."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, Integer, DateTime, Text, ForeignKey, Enum as SQLEnum, UniqueConstraint, Index, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class PlacementType(str, enum.Enum):
    """Placement type enum."""
    ON_CAMPUS = "on_campus"
    OFF_CAMPUS = "off_campus"


class DifficultyLevel(str, enum.Enum):
    """Difficulty level enum."""
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class InterviewResult(str, enum.Enum):
    """Interview result enum."""
    SELECTED = "selected"
    REJECTED = "rejected"
    WAITING = "waiting"


class RoundType(str, enum.Enum):
    """Interview round type enum."""
    APTITUDE = "aptitude"
    SCREENING = "screening"
    TECHNICAL = "technical"
    CODING = "coding"
    MANAGER = "manager"
    HR = "hr"
    GROUP_DISCUSSION = "group_discussion"
    OTHER = "other"


class InterviewExperience(Base):
    """Interview experience shared by students."""
    
    __tablename__ = "interview_experiences"
    __table_args__ = (
        Index('idx_experiences_company_role', 'company_name', 'job_role'),
    )
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # Company Info
    company_name = Column(String(200), nullable=False, index=True)
    job_role = Column(String(200), nullable=False, index=True)
    interview_year = Column(Integer, nullable=False, index=True)
    placement_type = Column(SQLEnum(PlacementType), nullable=False)
    
    # Interview Details
    num_rounds = Column(Integer, nullable=False)
    difficulty = Column(SQLEnum(DifficultyLevel), nullable=False)
    preparation_tips = Column(Text, nullable=True)
    common_mistakes = Column(Text, nullable=True)
    overall_experience = Column(Text, nullable=True)
    view_count = Column(Integer, default=0, nullable=False, index=True)
    result = Column(SQLEnum(InterviewResult), nullable=False)
    
    # Privacy & Moderation
    is_anonymous = Column(Boolean, default=False)
    allow_comments = Column(Boolean, default=True, nullable=False, server_default=text('true'))
    is_flagged = Column(Boolean, default=False)
    
    # Engagement Counts
    upvote_count = Column(Integer, default=0)
    comment_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    author = relationship("User", back_populates="experiences")
    rounds = relationship("ExperienceRound", back_populates="experience", cascade="all, delete-orphan", order_by="ExperienceRound.round_number")
    comments = relationship("Comment", back_populates="experience", cascade="all, delete-orphan", lazy="dynamic")
    upvotes = relationship("Upvote", back_populates="experience", cascade="all, delete-orphan", lazy="dynamic")
    views = relationship("ExperienceView", back_populates="experience", cascade="all, delete-orphan", lazy="dynamic")
    saved_by = relationship("SavedExperience", back_populates="experience", cascade="all, delete-orphan", lazy="dynamic")
    
    @property
    def helpfulness_score(self) -> int:
        """Calculate helpfulness score for sorting."""
        return self.upvote_count + self.comment_count
    
    def __repr__(self):
        return f"<InterviewExperience {self.company_name} - {self.job_role}>"


class ExperienceRound(Base):
    """Individual interview round details."""
    
    __tablename__ = "experience_rounds"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("interview_experiences.id"), nullable=False)
    
    round_number = Column(Integer, nullable=False)
    round_type = Column(SQLEnum(RoundType), nullable=False)
    round_name = Column(String(100), nullable=True)
    description = Column(Text, nullable=False)
    questions_count = Column(Integer, nullable=True)
    duration_minutes = Column(Integer, nullable=True)
    focus_area = Column(Text, nullable=True)
    difficulty = Column(SQLEnum(DifficultyLevel), nullable=True)
    
    # Relationship
    experience = relationship("InterviewExperience", back_populates="rounds")
    
    def __repr__(self):
        return f"<ExperienceRound {self.round_number} - {self.round_type}>"



class Upvote(Base):
    """Upvote on interview experience."""
    
    __tablename__ = "upvotes"
    __table_args__ = (UniqueConstraint('user_id', 'experience_id', name='_user_experience_uc'),)
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("interview_experiences.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="upvotes")
    experience = relationship("InterviewExperience", back_populates="upvotes")
    
    def __repr__(self):
        return f"<Upvote {self.user_id} -> {self.experience_id}>"


class ExperienceView(Base):
    """Track unique views per user for experiences."""
    
    __tablename__ = "experience_views"
    __table_args__ = (UniqueConstraint('experience_id', 'user_id', name='_experience_user_view_uc'),)
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("interview_experiences.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    experience = relationship("InterviewExperience", back_populates="views")

    def __repr__(self):
        return f"<ExperienceView {self.experience_id} -> {self.user_id}>"


class SavedExperience(Base):
    """Saved/bookmarked experiences by users."""
    
    __tablename__ = "saved_experiences"
    __table_args__ = (UniqueConstraint('user_id', 'experience_id', name='_user_saved_experience_uc'),)
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("interview_experiences.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="saved_experiences")
    experience = relationship("InterviewExperience", back_populates="saved_by")

    def __repr__(self):
        return f"<SavedExperience {self.user_id} -> {self.experience_id}>"
