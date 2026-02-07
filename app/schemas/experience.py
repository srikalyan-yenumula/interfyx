"""Interview experience schemas."""
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, Field, field_validator

from app.models.experience import PlacementType, DifficultyLevel, InterviewResult, RoundType


# --- Round Schemas ---

class RoundCreate(BaseModel):
    """Schema for creating an interview round."""
    round_number: int = Field(..., ge=1)
    round_type: RoundType
    round_name: Optional[str] = Field(None, max_length=100)
    description: str = Field(..., min_length=10, max_length=5000)
    questions_count: Optional[int] = Field(None, ge=1, le=100)
    duration_minutes: Optional[int] = Field(None, ge=5, le=480)
    focus_area: Optional[str] = Field(None, max_length=1000)
    difficulty: Optional[DifficultyLevel] = None


class RoundResponse(BaseModel):
    """Schema for round response."""
    id: UUID
    round_number: int
    round_type: RoundType
    round_name: Optional[str] = None
    description: str
    questions_count: Optional[int] = None
    duration_minutes: Optional[int] = None
    focus_area: Optional[str] = None
    difficulty: Optional[DifficultyLevel] = None
    
    class Config:
        from_attributes = True


# --- Experience Schemas ---

class ExperienceCreate(BaseModel):
    """Schema for creating interview experience."""
    company_name: str = Field(..., min_length=2, max_length=200)
    job_role: str = Field(..., min_length=2, max_length=200)
    interview_year: int = Field(..., ge=2010, le=2030)
    placement_type: PlacementType
    num_rounds: int = Field(..., ge=1, le=20)
    difficulty: DifficultyLevel
    preparation_tips: Optional[str] = Field(None, max_length=5000)
    common_mistakes: Optional[str] = Field(None, max_length=5000)
    overall_experience: Optional[str] = Field(None, max_length=5000)
    result: InterviewResult
    is_anonymous: bool = False
    allow_comments: bool = True
    rounds: List[RoundCreate]

    @field_validator('preparation_tips', 'common_mistakes', 'overall_experience')
    @classmethod
    def clean_text_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v if v else None


class ExperienceUpdate(BaseModel):
    """Schema for updating interview experience."""
    company_name: Optional[str] = Field(None, min_length=2, max_length=200)
    job_role: Optional[str] = Field(None, min_length=2, max_length=200)
    interview_year: Optional[int] = Field(None, ge=2010, le=2030)
    placement_type: Optional[PlacementType] = None
    num_rounds: Optional[int] = Field(None, ge=1, le=20)
    difficulty: Optional[DifficultyLevel] = None
    preparation_tips: Optional[str] = Field(None, max_length=5000)
    common_mistakes: Optional[str] = Field(None, max_length=5000)
    overall_experience: Optional[str] = Field(None, max_length=5000)
    result: Optional[InterviewResult] = None
    is_anonymous: Optional[bool] = None
    allow_comments: Optional[bool] = None
    rounds: Optional[List[RoundCreate]] = None

    @field_validator('preparation_tips', 'common_mistakes', 'overall_experience')
    @classmethod
    def clean_text_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v if v else None


class ExperienceListItem(BaseModel):
    """Schema for experience in feed list."""
    id: UUID
    company_name: str
    job_role: str
    interview_year: int
    placement_type: PlacementType
    difficulty: DifficultyLevel
    result: InterviewResult
    is_anonymous: bool
    allow_comments: bool
    upvote_count: int
    view_count: int
    comment_count: int
    helpfulness_score: int
    created_at: datetime

    @field_validator('upvote_count', 'view_count', 'comment_count', 'helpfulness_score', mode='before')
    @classmethod
    def set_default_zero(cls, v):
        return v or 0
    common_mistakes: Optional[str] = None
    overall_experience: Optional[str] = None
    num_rounds: int = 1
    
    # Author info (hidden if anonymous)
    author_id: Optional[UUID] = None
    author_name: Optional[str] = None
    author_branch: Optional[str] = None
    author_college: Optional[str] = None
    author_college_id: Optional[UUID] = None
    
    # User interaction state
    author_branch: Optional[str] = None
    
    # User interaction state
    user_has_upvoted: bool = False
    is_author: bool = False
    
    class Config:
        from_attributes = True


class ExperienceDetail(ExperienceListItem):
    """Schema for full experience detail."""
    num_rounds: int
    preparation_tips: Optional[str] = None
    common_mistakes: Optional[str] = None
    overall_experience: Optional[str] = None
    is_flagged: bool
    rounds: List[RoundResponse] = []
    user_has_upvoted: bool = False
    friend_request_status: Optional[str] = None  # 'none', 'pending', 'accepted', 'rejected', 'self'
    
    class Config:
        from_attributes = True


# --- Filter Schema ---

class ExperienceFilters(BaseModel):
    """Query parameters for filtering experiences."""
    search: Optional[str] = None  # Company name search
    role: Optional[str] = None
    year: Optional[int] = None
    difficulty: Optional[DifficultyLevel] = None
    result: Optional[InterviewResult] = None
    sort_by: str = "latest"  # "latest" or "helpful"
    page: int = 1
    limit: int = 20
