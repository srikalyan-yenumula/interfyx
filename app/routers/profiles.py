"""User profiles router."""
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import User
from app.models.experience import InterviewExperience
from app.schemas.user import UserProfileResponse, UserProfileUpdate
from app.utils.security import get_current_user

router = APIRouter(prefix="/api/profiles", tags=["Profiles"])


@router.get("/{user_id}")
async def get_user_profile(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> UserProfileResponse:
    """
    Get user profile with visibility enforcement.
    
    - Public: Full details
    - Limited: Hides Name, but shows stats/branch
    - Owner: Always sees full details
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Build Response Data
    experiences = db.query(InterviewExperience).filter(
        InterviewExperience.user_id == user_id,
        InterviewExperience.is_anonymous == False
    ).all()
    experiences_count = len(experiences)
    total_upvotes = sum(exp.upvote_count for exp in experiences)
    companies_interviewed = list(set(exp.company_name for exp in experiences))
    
    # Enforce Visibility Logic
    from app.models.user import ProfileVisibility
    from app.schemas.user import UserProfilePublic, UserProfileLimited
    
    is_owner = current_user.id == user.id
    is_public = user.profile_visibility == ProfileVisibility.PUBLIC
    
    if is_owner or is_public:
        # Return Full Profile
        return UserProfilePublic(
            id=user.id,
            name=user.name,
            branch=user.branch,
            college=user.college,
            roll_number=user.roll_number if is_owner else None,
            batch_year=user.batch_year,
            role=user.role,
            profile_visibility=user.profile_visibility,
            experiences_count=experiences_count,
            total_upvotes=total_upvotes,
            companies_interviewed=companies_interviewed
        )
    else:
        # Return Limited Profile (Redacted)
        return UserProfileLimited(
            id=user.id,
            # name is defaulted to "Anonymous User" in schema and NOT passed here
            branch=user.branch,
            college=user.college,
            roll_number=None,
            batch_year=user.batch_year,
            role=user.role,
            profile_visibility=user.profile_visibility,
            experiences_count=experiences_count,
            total_upvotes=total_upvotes,
            companies_interviewed=companies_interviewed
        )


@router.put("/me", response_model=UserProfileResponse)
async def update_own_profile(
    data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update own profile."""
    if data.name is not None:
        current_user.name = data.name
    if data.profile_visibility is not None:
        current_user.profile_visibility = data.profile_visibility
    
    db.commit()
    db.refresh(current_user)
    
    # Calculate stats
    experiences = db.query(InterviewExperience).filter(
        InterviewExperience.user_id == current_user.id,
        InterviewExperience.is_anonymous == False
    ).all()
    
    return {
        "id": current_user.id,
        "name": current_user.name,
        "branch": current_user.branch,
        "college": current_user.college,
        "roll_number": current_user.roll_number,
        "batch_year": current_user.batch_year,
        "role": current_user.role,
        "profile_visibility": current_user.profile_visibility,
        "experiences_count": len(experiences),
        "total_upvotes": sum(exp.upvote_count for exp in experiences),
        "companies_interviewed": list(set(exp.company_name for exp in experiences))
    }
