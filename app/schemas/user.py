"""User schemas for request/response validation."""
from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, field_validator


from app.models.user import UserRole, ProfileVisibility
from app.config import get_settings

settings = get_settings()


# --- Auth Schemas ---

class RequestLoginSchema(BaseModel):
    """Schema for requesting OTP login."""
    email: EmailStr
    
    @field_validator('email')
    @classmethod
    def validate_email_lower(cls, v: str) -> str:
        return v.lower()


class VerifyOTPSchema(BaseModel):
    """Schema for verifying OTP."""
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    requires_onboarding: bool = False


# --- Onboarding Schemas ---

class OnboardingSchema(BaseModel):
    """Schema for completing user onboarding."""
    name: str = Field(..., min_length=2, max_length=100)
    branch: str = Field(..., min_length=2, max_length=100)
    roll_number: str = Field(..., min_length=2, max_length=50)
    batch_year: int = Field(..., ge=2010, le=2030)
    role: UserRole


# --- User Response Schemas ---

class UserBase(BaseModel):
    """Base user schema."""
    id: UUID
    email: str
    name: Optional[str] = None
    branch: Optional[str] = None
    roll_number: Optional[str] = None
    batch_year: Optional[int] = None
    role: Optional[UserRole] = None
    profile_visibility: ProfileVisibility = ProfileVisibility.PUBLIC


class UserResponse(UserBase):
    """Full user response schema."""
    email_verified: bool
    is_admin: bool
    is_suspended: bool = False
    onboarding_completed: bool
    created_at: datetime
    
    class Config:
        from_attributes = True



class UserProfilePublic(BaseModel):
    """Public profile response (Full details)."""
    id: UUID
    name: Optional[str] = None
    branch: Optional[str] = None
    batch_year: Optional[int] = None
    role: Optional[UserRole] = None
    profile_visibility: ProfileVisibility = ProfileVisibility.PUBLIC
    experiences_count: int = 0
    total_upvotes: int = 0
    companies_interviewed: list[str] = []
    
    class Config:
        from_attributes = True


class UserProfileLimited(BaseModel):
    """Limited profile response (Redacted)."""
    id: UUID
    name: str = "Anonymous User"  # Override
    branch: Optional[str] = None
    batch_year: Optional[int] = None
    role: Optional[UserRole] = None
    profile_visibility: ProfileVisibility = ProfileVisibility.LIMITED
    experiences_count: int = 0
    total_upvotes: int = 0
    companies_interviewed: list[str] = []
    
    class Config:
        from_attributes = True


# Union type for response model
UserProfileResponse = UserProfilePublic | UserProfileLimited


class UserProfileUpdate(BaseModel):
    """Schema for updating user profile."""
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    branch: Optional[str] = Field(None, min_length=2, max_length=100)
    profile_visibility: Optional[ProfileVisibility] = None
