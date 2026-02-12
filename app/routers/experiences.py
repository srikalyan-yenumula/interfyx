"""Interview experiences router with CRUD, filtering, and upvotes."""
from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.database import get_db
from app.models.user import User
from app.models.experience import InterviewExperience, ExperienceRound, Upvote, DifficultyLevel, InterviewResult, ExperienceView, SavedExperience
from app.models.comment import Comment
from app.models.message import ChatRequest, ChatRequestStatus
from sqlalchemy import or_, and_
from app.schemas.experience import (
    ExperienceCreate,
    ExperienceUpdate,
    ExperienceListItem,
    ExperienceDetail,
    RoundResponse
)
from app.utils.security import get_current_user, get_optional_current_user
from app.utils.content_filter import check_content_safety, sanitize_content

router = APIRouter(prefix="/api/experiences", tags=["Experiences"])
GUEST_EXPLORE_LIMIT = 2


def latest_visible_experiences_query(db: Session):
    """Query latest, non-flagged experiences for guest explore mode."""
    return db.query(InterviewExperience).filter(
        InterviewExperience.is_flagged == False
    ).order_by(
        desc(InterviewExperience.created_at),
        desc(InterviewExperience.id)
    )


def latest_visible_experience_ids(db: Session, limit: int = GUEST_EXPLORE_LIMIT) -> set[UUID]:
    """Fetch the latest visible experience IDs for guest access checks."""
    rows = latest_visible_experiences_query(db).with_entities(
        InterviewExperience.id
    ).limit(limit).all()
    return {exp_id for (exp_id,) in rows}


def build_experience_response(experience: InterviewExperience, current_user_id: Optional[UUID] = None, db: Session = None) -> dict:
    """Build experience response with author info and upvote status."""
    # Check if current user has upvoted
    user_has_upvoted = False
    if current_user_id:
        upvote = experience.upvotes.filter(Upvote.user_id == current_user_id).first()
        user_has_upvoted = upvote is not None
    
    # Author info (hidden if anonymous)
    author_id = None
    author_name = None
    author_branch = None
    author_college = None
    friend_request_status = 'none'
    
    if not experience.is_anonymous:
        author_id = experience.author.id
        author_name = experience.author.name
        author_branch = experience.author.branch
        author_college = experience.author.college.name if experience.author.college else None
    else:
        # Anonymous: Return ID for chat linking, but hide details
        # Frontend must NOT render this ID in DOM attributes to prevent scraping
        author_id = experience.author.id
        author_name = None
        author_branch = None
        author_college = None

    # Check friend request status
    if current_user_id and db and current_user_id != experience.user_id:
        chat_req = db.query(ChatRequest).filter(
            or_(
                and_(ChatRequest.sender_id == current_user_id, ChatRequest.receiver_id == experience.user_id),
                and_(ChatRequest.sender_id == experience.user_id, ChatRequest.receiver_id == current_user_id)
            )
        ).first()

        if chat_req:
            if chat_req.status == ChatRequestStatus.ACCEPTED:
                friend_request_status = 'accepted'
            elif chat_req.status == ChatRequestStatus.PENDING:
                friend_request_status = 'pending'
            elif chat_req.status == ChatRequestStatus.REJECTED:
                friend_request_status = 'rejected'
    elif current_user_id == experience.user_id:
        friend_request_status = 'self'
    
    return {
        "id": experience.id,
        "company_name": experience.company_name,
        "job_role": experience.job_role,
        "interview_year": experience.interview_year,
        "placement_type": experience.placement_type,
        "difficulty": experience.difficulty,
        "result": experience.result,
        "is_anonymous": experience.is_anonymous,
        "allow_comments": experience.allow_comments,
        "upvote_count": experience.upvote_count,
        "view_count": experience.view_count,
        "comment_count": experience.comment_count,
        "helpfulness_score": experience.upvote_count + experience.comment_count,
        "created_at": experience.created_at,
        "author_id": author_id,
        "author_name": author_name,
        "friend_request_status": friend_request_status,
        "author_branch": author_branch,
        "author_college": author_college,
        "num_rounds": experience.num_rounds,
        "preparation_tips": experience.preparation_tips,

        "common_mistakes": experience.common_mistakes,
        "overall_experience": experience.overall_experience,
        "is_flagged": experience.is_flagged,
        "rounds": [RoundResponse.model_validate(r) for r in experience.rounds],
        "user_has_upvoted": user_has_upvoted,
        "is_author": current_user_id == experience.user_id if current_user_id else False
    }


@router.post("", response_model=ExperienceDetail, status_code=status.HTTP_201_CREATED)
async def create_experience(
    data: ExperienceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new interview experience."""
    if not current_user.onboarding_completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please complete onboarding first"
        )
    
    # Validate rounds
    if len(data.rounds) != data.num_rounds:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Expected {data.num_rounds} rounds, got {len(data.rounds)}"
        )
    
    # Check content safety for all text fields
    all_content = (data.preparation_tips or "") + " " + (data.common_mistakes or "")
    for round_data in data.rounds:
        all_content += " " + round_data.description
        if round_data.round_name:
            all_content += " " + round_data.round_name
    
    is_flagged, reasons = check_content_safety(all_content)
    
    # Create experience
    experience = InterviewExperience(
        user_id=current_user.id,
        company_name=sanitize_content(data.company_name),
        job_role=sanitize_content(data.job_role),
        interview_year=data.interview_year,
        placement_type=data.placement_type,
        num_rounds=data.num_rounds,
        difficulty=data.difficulty,
        preparation_tips=sanitize_content(data.preparation_tips) if data.preparation_tips else None,
        common_mistakes=sanitize_content(data.common_mistakes) if data.common_mistakes else None,
        overall_experience=sanitize_content(data.overall_experience) if data.overall_experience else None,
        result=data.result,
        is_anonymous=data.is_anonymous,
        allow_comments=data.allow_comments,
        is_flagged=is_flagged
    )
    
    db.add(experience)
    db.flush()  # Get experience ID
    
    # Create rounds
    for round_data in data.rounds:
        round_obj = ExperienceRound(
            experience_id=experience.id,
            round_number=round_data.round_number,
            round_type=round_data.round_type,
            round_name=sanitize_content(round_data.round_name) if round_data.round_name else None,
            description=sanitize_content(round_data.description),
            questions_count=round_data.questions_count,
            duration_minutes=round_data.duration_minutes,
            focus_area=sanitize_content(round_data.focus_area) if round_data.focus_area else None,
            difficulty=round_data.difficulty
        )
        db.add(round_obj)
    
    db.commit()
    db.refresh(experience)
    
    return build_experience_response(experience, current_user.id, db)


@router.get("", response_model=List[ExperienceListItem])
async def list_experiences(
    response: Response,
    search: Optional[str] = Query(None, description="Search by company name"),
    role: Optional[str] = Query(None, description="Filter by job role"),
    year: Optional[int] = Query(None, description="Filter by interview year"),
    branch: Optional[str] = Query(None, description="Filter by author branch"),
    difficulty: Optional[DifficultyLevel] = Query(None),
    result: Optional[InterviewResult] = Query(None),
    college_id: Optional[UUID] = Query(None, description="Filter by author college"),
    sort_by: str = Query("latest", description="Sort: 'latest' or 'helpful'"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """List interview experiences with filters and sorting."""
    if current_user is None:
        guest_items = latest_visible_experiences_query(db).limit(GUEST_EXPLORE_LIMIT + 1).all()
        has_more = len(guest_items) > GUEST_EXPLORE_LIMIT
        response.headers["X-Explore-Has-More"] = "1" if has_more else "0"
        experiences = guest_items[:GUEST_EXPLORE_LIMIT]
    else:
        query = db.query(InterviewExperience).filter(InterviewExperience.is_flagged == False)

        # Apply filters
        if search:
            query = query.filter(InterviewExperience.company_name.ilike(f"%{search}%"))
        if role:
            query = query.filter(InterviewExperience.job_role.ilike(f"%{role}%"))
        if year:
            query = query.filter(InterviewExperience.interview_year == year)
        if difficulty:
            query = query.filter(InterviewExperience.difficulty == difficulty)
        if result:
            query = query.filter(InterviewExperience.result == result)
        if college_id or branch:
            query = query.join(User)
        if college_id:
            query = query.filter(User.college_id == college_id)
        if branch:
            query = query.filter(User.branch == branch)

        # Apply sorting
        if sort_by == "helpful":
            # Sort by helpfulness_score = upvote_count + comment_count
            query = query.order_by(
                desc(InterviewExperience.upvote_count + InterviewExperience.comment_count),
                desc(InterviewExperience.created_at)
            )
        elif sort_by in {"most_viewed", "most_viewed_same_college"}:
            # Sort by view_count DESC, then created_at DESC
            query = query.order_by(
                desc(InterviewExperience.view_count),
                desc(InterviewExperience.created_at)
            )
        else:  # latest
            query = query.order_by(desc(InterviewExperience.created_at))

        # Pagination
        offset = (page - 1) * limit
        experiences = query.offset(offset).limit(limit).all()
    
    # Build response
    result_list = []
    for exp in experiences:
        # Check if current user has upvoted
        user_has_upvoted = False
        if current_user:
            upvote = exp.upvotes.filter(Upvote.user_id == current_user.id).first()
            user_has_upvoted = upvote is not None
        
        item = {
            "id": exp.id,
            "company_name": exp.company_name,
            "job_role": exp.job_role,
            "interview_year": exp.interview_year,
            "placement_type": exp.placement_type,
            "difficulty": exp.difficulty,
            "result": exp.result,
            "is_anonymous": exp.is_anonymous,
            "allow_comments": exp.allow_comments,
            "upvote_count": exp.upvote_count,
            "view_count": exp.view_count,
            "comment_count": exp.comment_count,
            "helpfulness_score": exp.upvote_count + exp.comment_count,
            "created_at": exp.created_at,
            "author_id": None if exp.is_anonymous else exp.author.id,
            "author_name": None if exp.is_anonymous else exp.author.name,
            "author_branch": None if exp.is_anonymous else exp.author.branch,
            "author_college": None if exp.is_anonymous else (exp.author.college.name if exp.author.college else None),
            "author_college_id": None if exp.is_anonymous else exp.author.college_id,

            "common_mistakes": exp.common_mistakes,
            "overall_experience": exp.overall_experience,
            "num_rounds": exp.num_rounds,
            "user_has_upvoted": user_has_upvoted,
        }
        result_list.append(item)
    
    return result_list


@router.get("/{experience_id}", response_model=ExperienceDetail)
async def get_experience(
    experience_id: UUID,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Get single experience with full details."""
    if current_user is None:
        guest_allowed_ids = latest_visible_experience_ids(db)
        if experience_id not in guest_allowed_ids:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Login required to view this experience"
            )

    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    




    # Exact 1 view per user per experience logic
    if current_user:
        # 1. Author exclusion
        if current_user.id != experience.user_id:
            # 2. Check if already viewed
            existing_view = db.query(ExperienceView).filter(
                ExperienceView.experience_id == experience_id,
                ExperienceView.user_id == current_user.id
            ).first()
            
            if not existing_view:
                try:
                    # 3. Create view record
                    new_view = ExperienceView(
                        experience_id=experience_id,
                        user_id=current_user.id
                    )
                    db.add(new_view)
                    
                    # 4. Atomic increment
                    experience.view_count = InterviewExperience.view_count + 1
                    
                    db.commit()
                    db.refresh(experience)
                except Exception:
                    # Handle potential race condition (UniqueConstraint)
                    db.rollback()
    
    user_id = current_user.id if current_user else None
    return build_experience_response(experience, user_id, db)


@router.put("/{experience_id}", response_model=ExperienceDetail)
async def update_experience(
    experience_id: UUID,
    data: ExperienceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update own experience (limited fields)."""
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id,
        InterviewExperience.user_id == current_user.id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found or you don't have permission to edit"
        )
    
    # Update allowed fields
    if data.company_name is not None:
        experience.company_name = sanitize_content(data.company_name)
    if data.job_role is not None:
        experience.job_role = sanitize_content(data.job_role)
    if data.interview_year is not None:
        experience.interview_year = data.interview_year
    if data.placement_type is not None:
        experience.placement_type = data.placement_type
    if data.difficulty is not None:
        experience.difficulty = data.difficulty
    if data.result is not None:
        experience.result = data.result
    
    # Text fields
    if data.preparation_tips is not None:
        experience.preparation_tips = sanitize_content(data.preparation_tips)
    if data.common_mistakes is not None:
        experience.common_mistakes = sanitize_content(data.common_mistakes)
    if data.overall_experience is not None:
        experience.overall_experience = sanitize_content(data.overall_experience)

    if data.is_anonymous is not None:
        experience.is_anonymous = data.is_anonymous

    if data.allow_comments is not None:
        experience.allow_comments = data.allow_comments

    # Handle Rounds Update
    if data.rounds is not None:
        # Validate num_rounds consistency
        target_num_rounds = data.num_rounds if data.num_rounds is not None else len(data.rounds)
        
        if len(data.rounds) != target_num_rounds:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Expected {target_num_rounds} rounds, got {len(data.rounds)}"
            )
        
        experience.num_rounds = target_num_rounds

        # Re-check content safety including new rounds
        # For simplicity, we check all new content combined
        all_content = (experience.preparation_tips or "") + " " + (experience.common_mistakes or "") + " " + (experience.overall_experience or "")
        for r in data.rounds:
            all_content += " " + r.description
            if r.round_name:
                all_content += " " + r.round_name
        
        is_flagged, _ = check_content_safety(all_content)
        experience.is_flagged = is_flagged

        # Delete existing rounds
        db.query(ExperienceRound).filter(ExperienceRound.experience_id == experience.id).delete()
        
        # Create new rounds
        for round_data in data.rounds:
            round_obj = ExperienceRound(
                experience_id=experience.id,
                round_number=round_data.round_number,
                round_type=round_data.round_type,
                round_name=sanitize_content(round_data.round_name) if round_data.round_name else None,
                description=sanitize_content(round_data.description),
                questions_count=round_data.questions_count,
                duration_minutes=round_data.duration_minutes,
                focus_area=sanitize_content(round_data.focus_area) if round_data.focus_area else None,
                difficulty=round_data.difficulty
            )
            db.add(round_obj)
    
    # If rounds not updated but text fields changed, check safety (fallback)
    elif data.preparation_tips is not None or data.common_mistakes is not None or data.overall_experience is not None:
         # Need to fetch existing rounds text
        rounds_text = " ".join([r.description for r in experience.rounds])
        all_content = f"{experience.preparation_tips or ''} {experience.common_mistakes or ''} {experience.overall_experience or ''} {rounds_text}"
        is_flagged, _ = check_content_safety(all_content)
        experience.is_flagged = is_flagged

    
    db.commit()
    db.refresh(experience)
    
    return build_experience_response(experience, current_user.id, db)


@router.delete("/{experience_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_experience(
    experience_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete own experience."""
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id,
        InterviewExperience.user_id == current_user.id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found or you don't have permission to delete"
        )
    
    db.delete(experience)
    db.commit()


@router.post("/{experience_id}/upvote")
async def toggle_upvote(
    experience_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Toggle upvote on an experience."""
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    
    # Check if already upvoted
    existing_upvote = db.query(Upvote).filter(
        Upvote.user_id == current_user.id,
        Upvote.experience_id == experience_id
    ).first()
    
    if existing_upvote:
        # Remove upvote
        db.delete(existing_upvote)
        # Use SQL-level decrement for atomic update
        experience.upvote_count = InterviewExperience.upvote_count - 1
        action = "removed"
    else:
        # Add upvote
        upvote = Upvote(user_id=current_user.id, experience_id=experience_id)
        db.add(upvote)
        # Use SQL-level increment for atomic update
        experience.upvote_count = InterviewExperience.upvote_count + 1
        action = "added"
    
    db.commit()
    db.refresh(experience)
    
    return {
        "action": action,
        "upvote_count": experience.upvote_count
    }


@router.post("/{experience_id}/save")
async def toggle_save(
    experience_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Toggle save/bookmark on an experience."""
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    
    # Check if already saved
    existing_save = db.query(SavedExperience).filter(
        SavedExperience.user_id == current_user.id,
        SavedExperience.experience_id == experience_id
    ).first()
    
    if existing_save:
        # Remove save
        db.delete(existing_save)
        action = "removed"
    else:
        # Add save
        save = SavedExperience(user_id=current_user.id, experience_id=experience_id)
        db.add(save)
        action = "added"
    
    db.commit()

    return {"action": action}


@router.get("/my/list", response_model=List[ExperienceListItem])
async def list_my_experiences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List experiences created by the current user."""
    experiences = db.query(InterviewExperience).filter(
        InterviewExperience.user_id == current_user.id
    ).order_by(desc(InterviewExperience.created_at)).all()
    
    result_list = []
    for exp in experiences:
        # Check specific user upvote if needed, though mostly for display consistency
        upvote = exp.upvotes.filter(Upvote.user_id == current_user.id).first()
        user_has_upvoted = upvote is not None
        
        item = {
            "id": exp.id,
            "company_name": exp.company_name,
            "job_role": exp.job_role,
            "interview_year": exp.interview_year,
            "placement_type": exp.placement_type,
            "difficulty": exp.difficulty,
            "result": exp.result,
            "is_anonymous": exp.is_anonymous,
            "allow_comments": exp.allow_comments,
            "upvote_count": exp.upvote_count,
            "view_count": exp.view_count,
            "comment_count": exp.comment_count,
            "helpfulness_score": exp.upvote_count + exp.comment_count,
            "created_at": exp.created_at,
            "author_id": None if exp.is_anonymous else exp.author.id,
            "author_name": None if exp.is_anonymous else exp.author.name,
            "author_branch": None if exp.is_anonymous else exp.author.branch,
            "author_college": None if exp.is_anonymous else (exp.author.college.name if exp.author.college else None),
            "author_college_id": None if exp.is_anonymous else exp.author.college_id,
            "common_mistakes": exp.common_mistakes,
            "overall_experience": exp.overall_experience,
            "num_rounds": exp.num_rounds,
            "user_has_upvoted": user_has_upvoted,
        }
        result_list.append(item)
    
    return result_list


@router.get("/saved/list")
async def get_saved_experiences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's saved experiences."""
    saved = db.query(SavedExperience).filter(
        SavedExperience.user_id == current_user.id
    ).order_by(desc(SavedExperience.created_at)).all()
    
    result = []
    for save in saved:
        exp = save.experience
        result.append({
            "id": exp.id,
            "company_name": exp.company_name,
            "job_role": exp.job_role,
            "interview_year": exp.interview_year,
            "placement_type": exp.placement_type,
            "difficulty": exp.difficulty,
            "result": exp.result,
            "is_anonymous": exp.is_anonymous,
            "upvote_count": exp.upvote_count,
            "view_count": exp.view_count,
            "comment_count": exp.comment_count,
            "helpfulness_score": exp.upvote_count + exp.comment_count,
            "created_at": exp.created_at,
            "author_id": None if exp.is_anonymous else exp.author.id,
            "author_name": None if exp.is_anonymous else exp.author.name,
            "author_branch": None if exp.is_anonymous else exp.author.branch,
            "author_college": None if exp.is_anonymous else (exp.author.college.name if exp.author.college else None),
            "author_college_id": None if exp.is_anonymous else exp.author.college_id,
            "common_mistakes": exp.common_mistakes,
            "overall_experience": exp.overall_experience,
            "num_rounds": exp.num_rounds,
            "saved_at": save.created_at,
        })
    
    return result


@router.get("/{experience_id}/is-saved")
async def check_if_saved(
    experience_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check if an experience is saved by the current user."""
    existing_save = db.query(SavedExperience).filter(
        SavedExperience.user_id == current_user.id,
        SavedExperience.experience_id == experience_id
    ).first()
    
    return {"is_saved": existing_save is not None}
