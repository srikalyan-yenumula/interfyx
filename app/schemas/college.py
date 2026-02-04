"""College schemas for response and requests."""
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, field_validator



class CollegeBase(BaseModel):
    """Base college schema."""
    id: UUID
    name: str
    city: Optional[str] = None
    state: Optional[str] = None
    website: Optional[str] = None
    is_verified: bool = False
    
    class Config:
        from_attributes = True


class CollegeResponse(CollegeBase):
    """College response schema."""
    pass


class CollegeRequestCreate(BaseModel):
    """Schema for college request submission."""
    requested_name: str = Field(..., min_length=2, max_length=255)

    @field_validator("requested_name")
    @classmethod
    def normalize_requested_name(cls, v: str) -> str:
        return v.strip()
