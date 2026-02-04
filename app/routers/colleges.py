"""Colleges router for verified selection and requests."""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.college import College, CollegeRequest, CollegeRequestStatus
from app.schemas.college import CollegeResponse, CollegeRequestCreate
from app.utils.security import get_current_user
from app.utils.content_filter import sanitize_content

router = APIRouter(prefix="/api/colleges", tags=["Colleges"])


@router.get("", response_model=List[CollegeResponse])
async def list_colleges(
    search: Optional[str] = Query(None, description="Search colleges by name"),
    db: Session = Depends(get_db)
):
    """List verified colleges with optional search."""
    query = db.query(College).filter(College.is_verified == True)
    if search:
        query = query.filter(College.name.ilike(f"%{search.strip()}%"))
    return query.order_by(College.name.asc()).all()


@router.post("/request", status_code=status.HTTP_201_CREATED)
async def request_college(
    data: CollegeRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit a new college request."""
    requested_name = sanitize_content(data.requested_name).strip()
    if len(requested_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="College name must be at least 2 characters"
        )

    existing_college = db.query(College).filter(
        College.name.ilike(requested_name)
    ).first()
    if existing_college:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="College already exists"
        )

    existing_request = db.query(CollegeRequest).filter(
        CollegeRequest.requested_name.ilike(requested_name),
        CollegeRequest.status == CollegeRequestStatus.PENDING
    ).first()
    if existing_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A request for this college is already pending review"
        )

    request = CollegeRequest(
        requested_name=requested_name,
        requested_by_user_id=current_user.id,
        status=CollegeRequestStatus.PENDING
    )
    db.add(request)
    db.commit()

    return {"message": "College request submitted for review"}
