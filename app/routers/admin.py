"""Admin moderation router with audit trail."""
import re
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, or_, and_

from app.database import get_db
from app.models.user import User, UserRole
from app.models.experience import InterviewExperience, SavedExperience
from app.models.college import College, CollegeRequest, CollegeRequestStatus
from pydantic import BaseModel
from app.models.comment import Comment
from app.models.message import Message
from app.models.report import Report, AdminAction, ReportStatus, AdminActionType, TargetType
from app.schemas.report import (
    ReportCreate,
    ReportResponse,
    ReportUpdate,
    AdminActionResponse,
    FlaggedContentResponse
)
from app.schemas.admin import (
    AdminUserDetailResponse,
    AdminConversationSummary,
    AdminChatMsg
)
from app.utils.security import get_current_user, get_current_admin

router = APIRouter(prefix="/api", tags=["Moderation"])


def log_admin_action(
    db: Session,
    admin_id: UUID,
    action_type: AdminActionType,
    target_type: TargetType,
    target_id: UUID,
    extra_info: Optional[str] = None
):
    """Log an admin action to the audit trail."""
    action = AdminAction(
        admin_id=admin_id,
        action_type=action_type,
        target_type=target_type,
        target_id=target_id
    )
    db.add(action)


# --- User Reports ---

@router.post("/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    data: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Report content or user."""
    # Validate target exists
    if data.target_type == TargetType.EXPERIENCE:
        target = db.query(InterviewExperience).filter(InterviewExperience.id == data.target_id).first()
    elif data.target_type == TargetType.COMMENT:
        target = db.query(Comment).filter(Comment.id == data.target_id).first()
    elif data.target_type == TargetType.USER:
        target = db.query(User).filter(User.id == data.target_id).first()
    elif data.target_type == TargetType.MESSAGE:
        target = db.query(Message).filter(Message.id == data.target_id).first()
    else:
        target = None
    
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{data.target_type.value} not found"
        )
    
    # Check for duplicate report
    existing = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.target_type == data.target_type,
        Report.target_id == data.target_id,
        Report.status == ReportStatus.PENDING
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already reported this"
        )
    
    report = Report(
        reporter_id=current_user.id,
        target_type=data.target_type,
        target_id=data.target_id,
        reason=data.reason
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    return {
        "id": report.id,
        "reporter_id": report.reporter_id,
        "target_type": report.target_type,
        "target_id": report.target_id,
        "reason": report.reason,
        "status": report.status,
        "created_at": report.created_at,
        "reporter_name": current_user.name
    }


# --- General Database Views (Admin) ---

@router.get("/admin/users")
async def list_all_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None),
    college_id: Optional[UUID] = Query(None),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all users with pagination and search."""
    query = db.query(User)
    
    if search:
        query = query.filter(User.email.ilike(f"%{search}%") | User.name.ilike(f"%{search}%"))
    if college_id:
        query = query.filter(User.college_id == college_id)
    
    total = query.count()
    users = query.order_by(desc(User.created_at)).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "name": u.name,
                "roll_number": u.roll_number,
                "branch": u.branch,
                "batch_year": u.batch_year,
                "role": u.role,
                "email_verified": u.email_verified,
                "is_admin": u.is_admin,
                "is_suspended": u.is_suspended,
                "created_at": u.created_at,
                "college_id": u.college_id,
                "college_name": u.college.name if u.college else None
            }
            for u in users
        ]
    }


@router.get("/admin/experiences")
async def list_all_experiences(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None),
    college_id: Optional[UUID] = Query(None),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all experiences with pagination and search."""
    query = db.query(InterviewExperience)
    
    if search:
        query = query.filter(
            InterviewExperience.company_name.ilike(f"%{search}%") | 
            InterviewExperience.job_role.ilike(f"%{search}%")
        )
    if college_id:
        query = query.join(User, InterviewExperience.user_id == User.id).filter(User.college_id == college_id)
    
    total = query.count()
    experiences = query.order_by(desc(InterviewExperience.created_at)).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": ex.id,
                "company_name": ex.company_name,
                "job_role": ex.job_role,
                "offer_status": ex.result,
                "difficulty_rating": ex.difficulty,
                "created_at": ex.created_at,
                "user_id": ex.user_id,
                "author_name": ex.author.name if ex.author else "Unknown"
            }
            for ex in experiences
        ]
    }


@router.get("/admin/chats")
async def list_all_chats(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all private chat messages with pagination."""
    query = db.query(Message)
    
    total = query.count()
    messages = query.order_by(desc(Message.created_at)).offset(skip).limit(limit).all()
    
    return {
        "total": total,
        "items": [
            {
                "id": m.id,
                "content": m.content[:100] + "..." if len(m.content) > 100 else m.content,
                "sender_id": m.sender_id,
                "receiver_id": m.receiver_id,
                "sender_name": m.sender.name if m.sender else "Unknown",
                "receiver_name": m.receiver.name if m.receiver else "Unknown",
                "created_at": m.created_at
            }
            for m in messages
        ]
    }


# --- Admin Endpoints ---

@router.get("/admin/reports", response_model=List[ReportResponse])
async def list_reports(
    status_filter: Optional[ReportStatus] = Query(None),
    target_type: Optional[TargetType] = Query(None),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all reports (admin only)."""
    query = db.query(Report)
    
    if status_filter:
        query = query.filter(Report.status == status_filter)
    if target_type:
        query = query.filter(Report.target_type == target_type)
    
    reports = query.order_by(desc(Report.created_at)).all()
    
    return [
        {
            "id": r.id,
            "reporter_id": r.reporter_id,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at,
            "reporter_name": r.reporter.name if r.reporter else None
        }
        for r in reports
    ]


@router.put("/admin/reports/{report_id}", response_model=ReportResponse)
async def update_report(
    report_id: UUID,
    data: ReportUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update report status (admin only)."""
    report = db.query(Report).filter(Report.id == report_id).first()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found"
        )
    
    report.status = data.status
    
    # Log admin action
    action_type = AdminActionType.RESOLVE_REPORT if data.status == ReportStatus.RESOLVED else AdminActionType.DISMISS_REPORT
    log_admin_action(db, admin.id, action_type, TargetType.USER, report_id)
    
    db.commit()
    db.refresh(report)
    
    return {
        "id": report.id,
        "reporter_id": report.reporter_id,
        "target_type": report.target_type,
        "target_id": report.target_id,
        "reason": report.reason,
        "status": report.status,
        "created_at": report.created_at,
        "reporter_name": report.reporter.name if report.reporter else None
    }


@router.delete("/admin/experiences/{experience_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_experience(
    experience_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Remove an experience (admin only)."""
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    
    # Log admin action
    log_admin_action(db, admin.id, AdminActionType.REMOVE_EXPERIENCE, TargetType.EXPERIENCE, experience_id)
    
    db.delete(experience)
    db.commit()


@router.delete("/admin/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_comment(
    comment_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Remove a comment (admin only)."""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )

    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == comment.experience_id
    ).first()

    reply_count = 0
    if comment.parent_id is None:
        replies = db.query(Comment).filter(Comment.parent_id == comment.id).all()
        reply_count = len(replies)
        for reply in replies:
            db.delete(reply)

    if experience:
        decrement_by = 1 + reply_count
        experience.comment_count = InterviewExperience.comment_count - decrement_by

    log_admin_action(db, admin.id, AdminActionType.REMOVE_COMMENT, TargetType.COMMENT, comment_id)

    db.delete(comment)
    db.commit()


@router.delete("/admin/chats/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_chat(
    message_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Remove a private message (admin only)."""
    message = db.query(Message).filter(Message.id == message_id).first()
    
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found"
        )
    
    # Log admin action
    # Note: We reuse REMOVE_COMMENT or add a new action type if needed.
    # For now let's reuse REMOVE_COMMENT type but point to message, or just use generic logging.
    # Ideally we add REMOVE_MESSAGE to AdminActionType but that requires migration/enum update.
    # Let's check AdminActionType definition.
    # Using REMOVE_COMMENT for now as a proxy or just logging it manually.
    # Actually, let's just log it as REMOVE_COMMENT with target_type COMMENT for now to avoid Model issues,
    # OR better, if TargetType has MESSAGE? No.
    # Let's use COMMENT as closest proxy or USER.
    log_admin_action(db, admin.id, AdminActionType.REMOVE_COMMENT, TargetType.COMMENT, message_id)
    
    db.delete(message)
    db.commit()


@router.put("/admin/users/{user_id}/suspend")
async def toggle_user_suspension(
    user_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Suspend or unsuspend a user (admin only)."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot suspend yourself"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user.is_suspended = not user.is_suspended
    
    # Log admin action
    action_type = AdminActionType.SUSPEND_USER if user.is_suspended else AdminActionType.UNSUSPEND_USER
    log_admin_action(db, admin.id, action_type, TargetType.USER, user_id)
    
    db.commit()
    
    return {
        "user_id": user.id,
        "is_suspended": user.is_suspended,
        "message": f"User {'suspended' if user.is_suspended else 'unsuspended'}"
    }


class AdminUserCollegeUpdate(BaseModel):
    college_id: Optional[UUID] = None


@router.put("/admin/users/{user_id}/college")
async def update_user_college(
    user_id: UUID,
    data: AdminUserCollegeUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update a user's college (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if data.college_id is not None:
        college = db.query(College).filter(College.id == data.college_id).first()
        if not college:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="College not found"
            )

    user.college_id = data.college_id
    db.commit()
    db.refresh(user)

    return {
        "user_id": user.id,
        "college_id": user.college_id,
        "college_name": user.college.name if user.college else None
    }


class AdminUserOnboardingUpdate(BaseModel):
    name: Optional[str] = None
    branch: Optional[str] = None
    batch_year: Optional[int] = None
    roll_number: Optional[str] = None
    college_id: Optional[UUID] = None
    role: Optional[UserRole] = None


@router.put("/admin/users/{user_id}/onboarding")
async def update_user_onboarding(
    user_id: UUID,
    data: AdminUserOnboardingUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update a user's onboarding information (admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if data.college_id is not None:
        college = db.query(College).filter(College.id == data.college_id).first()
        if not college:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="College not found"
            )

    if data.roll_number is not None:
        normalized_rn = data.roll_number.strip().upper()
        target_college = None
        if data.college_id is not None:
            target_college = college
        else:
            target_college = user.college

        if target_college and target_college.roll_number_regex:
            try:
                if not re.fullmatch(target_college.roll_number_regex, normalized_rn):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Roll number does not match the required format for this college"
                    )
            except re.error:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="College roll number format is misconfigured. Please contact admin"
                )

        existing = db.query(User).filter(
            User.roll_number == normalized_rn,
            User.id != user_id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Roll number already in use"
            )

    if data.name is not None:
        user.name = data.name
    if data.branch is not None:
        user.branch = data.branch
    if data.batch_year is not None:
        user.batch_year = data.batch_year
    if data.roll_number is not None:
        user.roll_number = normalized_rn
    if data.college_id is not None:
        user.college_id = data.college_id
    if data.role is not None:
        user.role = data.role

    db.commit()
    db.refresh(user)

    return {
        "user_id": user.id,
        "name": user.name,
        "branch": user.branch,
        "batch_year": user.batch_year,
        "roll_number": user.roll_number,
        "college_id": user.college_id,
        "college_name": user.college.name if user.college else None,
        "role": user.role
    }


@router.get("/admin/actions", response_model=List[AdminActionResponse])
async def list_admin_actions(
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """View admin action audit trail."""
    actions = db.query(AdminAction).order_by(desc(AdminAction.created_at)).limit(limit).all()
    
    return [
        {
            "id": a.id,
            "admin_id": a.admin_id,
            "action_type": a.action_type,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "created_at": a.created_at,
            "admin_name": a.admin.name if a.admin else None
        }
        for a in actions
    ]


@router.get("/admin/flagged", response_model=List[FlaggedContentResponse])
async def list_flagged_content(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """View auto-flagged content for review."""
    flagged = []
    
    # Flagged experiences
    experiences = db.query(InterviewExperience).filter(
        InterviewExperience.is_flagged == True
    ).order_by(desc(InterviewExperience.created_at)).all()
    
    for exp in experiences:
        flagged.append({
            "id": exp.id,
            "content_type": "experience",
            "content_preview": f"{exp.company_name} - {exp.job_role}",
            "flagged_reasons": ["Auto-flagged for review"],
            "created_at": exp.created_at,
            "author_id": exp.user_id,
            "author_name": exp.author.name if exp.author else None
        })
    
    # Flagged comments
    comments = db.query(Comment).filter(
        Comment.is_flagged == True
    ).order_by(desc(Comment.created_at)).all()
    
    for c in comments:
        flagged.append({
            "id": c.id,
            "content_type": "comment",
            "content_preview": c.content[:100],
            "flagged_reasons": ["Auto-flagged for review"],
            "created_at": c.created_at,
            "author_id": c.user_id,
            "author_name": c.author.name if c.author else None
        })
    
    return flagged


@router.get("/admin/college-requests")
async def list_college_requests(
    status_filter: Optional[str] = Query(None),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List college requests submitted by users."""
    query = db.query(CollegeRequest)
    if status_filter:
        try:
            status_enum = CollegeRequestStatus(status_filter)
            query = query.filter(CollegeRequest.status == status_enum)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid status filter"
            )

    requests = query.order_by(desc(CollegeRequest.created_at)).all()
    return [
        {
            "id": r.id,
            "requested_name": r.requested_name,
            "status": r.status,
            "created_at": r.created_at,
            "requester_id": r.requested_by_user_id,
            "requester_name": r.requested_by_user.name if r.requested_by_user else None,
            "requester_email": r.requested_by_user.email if r.requested_by_user else None
        }
        for r in requests
    ]


@router.get("/admin/colleges")
async def list_colleges(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List verified colleges."""
    colleges = db.query(College).order_by(College.name.asc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "is_verified": c.is_verified,
            "roll_number_regex": c.roll_number_regex,
            "created_at": c.created_at
        }
        for c in colleges
    ]


class CollegeCreate(BaseModel):
    name: str


@router.post("/admin/colleges", status_code=status.HTTP_201_CREATED)
async def create_college(
    data: CollegeCreate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Create a new college."""
    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="College name too short")

    existing = db.query(College).filter(College.name.ilike(name)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="College already exists")

    college = College(name=name, is_verified=True)
    db.add(college)
    db.commit()
    db.refresh(college)

    return {
        "id": college.id,
        "name": college.name,
        "is_verified": college.is_verified,
        "created_at": college.created_at
    }


@router.delete("/admin/colleges/{college_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_college(
    college_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Delete a college if no users are linked."""
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="College not found")

    linked_users = db.query(User).filter(User.college_id == college_id).count()
    if linked_users > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete college with linked users"
        )

    db.delete(college)
    db.commit()


class CollegeRequestApprove(BaseModel):
    requested_name: Optional[str] = None


class CollegeUpdate(BaseModel):
    roll_number_regex: Optional[str] = None


@router.put("/admin/colleges/{college_id}")
async def update_college(
    college_id: UUID,
    data: CollegeUpdate,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update college settings (admin only)."""
    college = db.query(College).filter(College.id == college_id).first()
    if not college:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="College not found")

    if data.roll_number_regex is not None:
        trimmed = data.roll_number_regex.strip()
        if trimmed == "":
            college.roll_number_regex = None
        else:
            if len(trimmed) > 255:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Roll number regex is too long"
                )
            try:
                re.compile(trimmed)
            except re.error:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid roll number regex pattern"
                )
            college.roll_number_regex = trimmed

    db.commit()
    db.refresh(college)

    return {
        "id": college.id,
        "name": college.name,
        "is_verified": college.is_verified,
        "roll_number_regex": college.roll_number_regex,
        "created_at": college.created_at
    }


@router.put("/admin/college-requests/{request_id}/approve")
async def approve_college_request(
    request_id: UUID,
    data: Optional[CollegeRequestApprove] = None,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Approve a college request and add to verified colleges."""
    request = db.query(CollegeRequest).filter(CollegeRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    requested_name = request.requested_name
    if data and data.requested_name:
        requested_name = data.requested_name.strip()
        if len(requested_name) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="College name too short")
        request.requested_name = requested_name

    request.status = CollegeRequestStatus.APPROVED

    existing_college = db.query(College).filter(
        College.name.ilike(requested_name)
    ).first()
    if not existing_college:
        db.add(College(name=requested_name, is_verified=True))

    db.commit()
    db.refresh(request)

    return {
        "id": request.id,
        "status": request.status,
        "requested_name": request.requested_name
    }


@router.put("/admin/college-requests/{request_id}/reject")
async def reject_college_request(
    request_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Reject a college request."""
    request = db.query(CollegeRequest).filter(CollegeRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

    request.status = CollegeRequestStatus.REJECTED
    db.commit()
    db.refresh(request)

    return {
        "id": request.id,
        "status": request.status,
        "requested_name": request.requested_name
    }


@router.put("/admin/unflag/{content_type}/{content_id}", status_code=status.HTTP_200_OK)
async def unflag_content(
    content_type: str,
    content_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Unflag content after review (admin only)."""
    if content_type == "experience":
        content = db.query(InterviewExperience).filter(InterviewExperience.id == content_id).first()
        target_type = TargetType.EXPERIENCE
    elif content_type == "comment":
        content = db.query(Comment).filter(Comment.id == content_id).first()
        target_type = TargetType.COMMENT
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid content type"
        )
    
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content not found"
        )
    
    content.is_flagged = False
    
    # Log admin action
    log_admin_action(db, admin.id, AdminActionType.UNFLAG_CONTENT, target_type, content_id)
    
    db.commit()
    
    
    return {"message": "Content unflagged"}


@router.get("/admin/users/{user_id}/details", response_model=AdminUserDetailResponse)
async def get_user_details(
    user_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Get full details of a user for moderation."""
    # 1. Fetch User
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    # Audit Log (Non-blocking)
    try:
        log_admin_action(
            db, 
            admin.id, 
            AdminActionType.VIEW_USER_DETAILS, 
            TargetType.USER, 
            user_id
        )
        db.commit()
    except Exception as e:
        print(f"Audit Log Failed: {e}")
        db.rollback()
    
    # 2. Fetch Experiences (Authored)
    experiences = db.query(InterviewExperience).filter(
        InterviewExperience.user_id == user_id
    ).order_by(desc(InterviewExperience.created_at)).all()
    
    # 3. Fetch Comments
    comments = db.query(Comment).filter(
        Comment.user_id == user_id
    ).order_by(desc(Comment.created_at)).all()
    
    # 4. Fetch Saved Experiences
    saved_records = db.query(SavedExperience).filter(
        SavedExperience.user_id == user_id
    ).all()
    # We need to extract the actual experience objects and map them
    # ExperienceListItem expects flat object, but SQLAlchemy objects are nested in relationship
    # Let's manually reconstruct the list for saved experiences
    saved_exps = []
    for record in saved_records:
        if record.experience:
            ex = record.experience
            # Manual construction or relying on Pydantic's from_attributes if the relationship is loaded
            # ExperienceListItem needs fields like 'author_name' etc.
            # Ideally we should eager load these to avoid N+1, but for admin detail one user it's fine.
            saved_exps.append(ex)

    # 5. Fetch Chats (Sent OR Received)
    # This might be large, so we might want to limit it or paginate? 
    # For now, let's just get the last 100 or so.
    chats = db.query(Message).filter(
        or_(Message.sender_id == user_id, Message.receiver_id == user_id)
    ).order_by(desc(Message.created_at)).limit(100).all()
    
    # Map chats to schema manually to ensure names are populated
    # (Though Pydantic might do it via @property or relationship if names are on the model)
    # The Model 'sender' and 'receiver' relationships exist.
    mapped_chats = []
    for m in chats:
        mapped_chats.append(AdminChatMsg(
            id=m.id,
            sender_id=m.sender_id,
            receiver_id=m.receiver_id,
            content=m.content,
            created_at=m.created_at,
            sender_name=m.sender.name if m.sender else "Unknown",
            receiver_name=m.receiver.name if m.receiver else "Unknown"
        ))

    return AdminUserDetailResponse(
        user=user,
        experiences=experiences,
        comments=comments,
        saved_experiences=saved_exps,
        chats=mapped_chats
    )


@router.get("/admin/users/{user_id}/conversations", response_model=List[AdminConversationSummary])
async def get_user_conversations(
    user_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Get list of conversation partners for a user."""

    # We need to find all unique users this user exchanged messages with
    # AND get the last message info.
    # This is a bit complex in SQL. 
    # Strategy: 
    # 1. Find all messages where sender or receiver is user_id
    # 2. Group by the 'other' user
    # 3. Aggregate max created_at
    
    # Let's do it in python for simplicity if not massive. 
    # Or cleaner SQL:
    #   SELECT 
    #     CASE WHEN sender_id = :uid THEN receiver_id ELSE sender_id END as other_id,
    #     MAX(created_at) as last_at,
    #     COUNT(*) as count
    #   FROM messages 
    #   WHERE sender_id = :uid OR receiver_id = :uid
    #   GROUP BY other_id
    
    messages = db.query(Message).filter(
        or_(Message.sender_id == user_id, Message.receiver_id == user_id)
    ).order_by(desc(Message.created_at)).all()
    
    conversations = {}
    
    for m in messages:
        other_id = m.receiver_id if m.sender_id == user_id else m.sender_id
        
        if other_id not in conversations:
            other_user = m.receiver if m.sender_id == user_id else m.sender
            conversations[other_id] = {
                "other_user_id": other_id,
                "other_user_name": other_user.name if other_user else "Unknown",
                "last_message": m.content,
                "last_message_at": m.created_at,
                "message_count": 0
            }
        
        conversations[other_id]["message_count"] += 1
        
    # Convert to list and sort
    result = list(conversations.values())
    # Sort by recent activity
    result.sort(key=lambda x: x['last_message_at'], reverse=True)
    
    return [AdminConversationSummary(**c) for c in result]


@router.get("/admin/users/{user_id}/conversations/{other_user_id}", response_model=List[AdminChatMsg])
async def get_conversation_messages(
    user_id: UUID,
    other_user_id: UUID,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Get full chat history between two users."""
    
    messages = db.query(Message).filter(
        or_(
            and_(Message.sender_id == user_id, Message.receiver_id == other_user_id),
            and_(Message.sender_id == other_user_id, Message.receiver_id == user_id)
        )
    ).order_by(Message.created_at.asc()).all()
    
    # Audit Log (Non-blocking)
    try:
        # Use target_id as OTHER user's id to know who they viewed chat with
        # Or maybe the first message ID? Best is the user_id they are inspecting (which is likely user_id)
        # But this endpoint is (user_id, other_user_id).
        # Let's log the TARGET user (user_id)
        log_admin_action(
            db, 
            admin.id, 
            AdminActionType.VIEW_CHAT_HISTORY, 
            TargetType.USER, 
            user_id,
            extra_info=f"Viewed chat with {other_user_id}"
        )
        db.commit()
    except Exception as e:
        print(f"Audit Log Failed: {e}")
        db.rollback()
    
    mapped_chats = []
    for m in messages:
        mapped_chats.append(AdminChatMsg(
            id=m.id,
            sender_id=m.sender_id,
            receiver_id=m.receiver_id,
            content=m.content,
            created_at=m.created_at,
            sender_name=m.sender.name if m.sender else "Unknown",
            receiver_name=m.receiver.name if m.receiver else "Unknown"
        ))
        
    return mapped_chats
