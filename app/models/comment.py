"""Comment model with single-level nesting."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Comment(Base):
    """Comment on interview experience with 1-level nesting."""
    
    __tablename__ = "comments"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experience_id = Column(UUID(as_uuid=True), ForeignKey("interview_experiences.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    parent_id = Column(UUID(as_uuid=True), ForeignKey("comments.id"), nullable=True, index=True)
    
    content = Column(Text, nullable=False)
    is_flagged = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    author = relationship("User", back_populates="comments")
    experience = relationship("InterviewExperience", back_populates="comments")
    parent = relationship("Comment", remote_side=[id], backref="replies")
    upvotes = relationship("CommentUpvote", back_populates="comment", cascade="all, delete-orphan", lazy="dynamic")
    
    # Validation / Logic properties
    upvote_count = Column(Integer, default=0)

    def __repr__(self):
        return f"<Comment {self.id}>"


class CommentUpvote(Base):
    """Upvote on a comment."""
    
    __tablename__ = "comment_upvotes"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    comment_id = Column(UUID(as_uuid=True), ForeignKey("comments.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    comment = relationship("Comment", back_populates="upvotes")
    user = relationship("User", back_populates="comment_upvotes")
    
    def __repr__(self):
        return f"<CommentUpvote {self.user_id} -> {self.comment_id}>"
