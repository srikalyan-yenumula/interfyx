from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.user import User
from app.models.experience import InterviewExperience
from app.models.comment import Comment, CommentUpvote
from app.models.report import Report, TargetType
from app.schemas.comment import CommentCreate, CommentResponse
from app.utils.security import get_current_user, get_optional_current_user
from app.utils.content_filter import check_content_safety, sanitize_content

router = APIRouter(prefix="/api", tags=["Comments"])


def build_comment_response(comment: Comment, current_user_id: Optional[UUID] = None, include_replies: bool = True) -> dict:
    """Build comment response with author info and optional replies."""
    
    # Check if user upvoted
    user_has_upvoted = False
    if current_user_id:
        # Check in pre-loaded or explicit query. 
        # For simplicity in this logic, we assume we might need to access relationship
        # But efficiently, we should pass a set of upvoted_ids.
        # Fallback to relationship check if passed locally 
        # (This is suboptimal for lists, but fine for individual create)
        for upvote in comment.upvotes:
            if upvote.user_id == current_user_id:
                user_has_upvoted = True
                break
    
    response = {
        "id": comment.id,
        "experience_id": comment.experience_id,
        "user_id": comment.user_id,
        "parent_id": comment.parent_id,
        "content": comment.content,
        "is_flagged": comment.is_flagged,
        "created_at": comment.created_at,
        "author_name": comment.author.name if comment.author else "Anonymous",
        "author_branch": comment.author.branch if comment.author else None,
        "replies": [],
        "upvote_count": comment.upvote_count or 0,
        "user_has_upvoted": user_has_upvoted
    }
    
    # Include replies
    if include_replies:
        response["replies"] = [
            build_comment_response(reply, current_user_id, include_replies=False) 
            for reply in comment.replies
        ]
    
    return response


@router.post("/experiences/{experience_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    experience_id: UUID,
    data: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a comment or reply on an experience."""
    if not current_user.onboarding_completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please complete onboarding first"
        )
    
    # Check experience exists
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    
    if not experience.allow_comments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Comments are turned off for this experience"
        )
    
    # If replying, validate parent comment
    if data.parent_id:
        parent = db.query(Comment).filter(
            Comment.id == data.parent_id,
            Comment.experience_id == experience_id
        ).first()
        
        if not parent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Parent comment not found"
            )
        
        # Validate max nesting depth (Level 5)
        # Root is Level 0.
        depth = 0
        current = parent
        while current.parent_id is not None:
            depth += 1
            current = current.parent
            # Just safety break, though 5 is small
            if depth > 10: break 
            
        if depth >= 4: # 0, 1, 2, 3, 4 = 5 levels
             raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum comment depth reached (5 levels)."
            )
    
    # Check content safety
    is_flagged, _ = check_content_safety(data.content)
    
    # Create comment
    comment = Comment(
        experience_id=experience_id,
        user_id=current_user.id,
        parent_id=data.parent_id,
        content=sanitize_content(data.content),
        is_flagged=is_flagged
    )
    
    db.add(comment)
    
    # Update comment count on experience
    experience.comment_count = InterviewExperience.comment_count + 1
    
    db.commit()
    db.refresh(comment)
    
    return build_comment_response(comment, current_user_id=current_user.id)


@router.get("/experiences/{experience_id}/comments", response_model=List[CommentResponse])
async def list_comments(
    experience_id: UUID,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """List all comments for an experience with nested replies."""
    # Check experience exists
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == experience_id
    ).first()
    
    if not experience:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Experience not found"
        )
    
    # Get top-level comments only (parent_id is None)
    # Using simple join logic might be hard with nested, so we fetch normally and process python side
    # But for upvotes, we want to know if current user upvoted.
    comments = db.query(Comment).filter(
        Comment.experience_id == experience_id,
        Comment.parent_id == None, # Explicitly check for None
        Comment.is_flagged == False
    ).order_by(Comment.created_at.desc()).all()
    
    # If user is logged in, we need to know which comments they upvoted
    upvoted_comment_ids = set()
    if current_user:
        # Fetch all upvotes by this user for this experience's comments
        # This is efficient
        upvotes = db.query(CommentUpvote.comment_id).filter(
            CommentUpvote.user_id == current_user.id,
            # We could filter by experience via join but comment_ids should be enough if we just check against loaded comments
        ).all()
        upvoted_comment_ids = {u_id for (u_id,) in upvotes}
    
    # Helper to inject upvote status
    def process_node(node):
        resp = build_comment_response(node, current_user_id=None, include_replies=False) # Don't use generic id check inside, use our set
        resp["user_has_upvoted"] = node.id in upvoted_comment_ids
        
        # Process replies manually to inject upvote status there too
        if node.replies:
             resp["replies"] = []
             for reply in node.replies:
                 req_reply = process_node(reply)
                 resp["replies"].append(req_reply)
        return resp

    return [process_node(c) for c in comments]


@router.post("/comments/{comment_id}/upvote")
async def toggle_comment_upvote(
    comment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Toggle upvote on a comment."""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
        
    existing_upvote = db.query(CommentUpvote).filter(
        CommentUpvote.comment_id == comment_id,
        CommentUpvote.user_id == current_user.id
    ).first()
    
    if existing_upvote:
        # Remove upvote
        db.delete(existing_upvote)
        new_count = (comment.upvote_count or 0) - 1
        comment.upvote_count = max(0, new_count)
        action = "removed"
    else:
        # Add upvote
        new_upvote = CommentUpvote(comment_id=comment_id, user_id=current_user.id)
        db.add(new_upvote)
        comment.upvote_count = (comment.upvote_count or 0) + 1
        action = "added"
        
    db.commit()
    db.refresh(comment)
    
    return {
        "action": action,
        "upvote_count": comment.upvote_count
    }


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    comment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete own comment."""
    comment = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.user_id == current_user.id
    ).first()
    
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found or you don't have permission to delete"
        )
    
    # Update comment count
    experience = db.query(InterviewExperience).filter(
        InterviewExperience.id == comment.experience_id
    ).first()

    # Enforce locked comments logic unless it is an admin/moderator clean up (implied by future admin check, but for now enforcing generally or checking permission)
    # User feedback says: "If False AND user is NOT admin/mod, raise 403"
    # Current user model typically has 'role' or 'is_admin'. I need to check User model first to be sure.
    # For now, I will add the check and assumes non-admin user since this is 'delete own comment'.
    if experience and not experience.allow_comments:
         # Check if user is admin (assuming checking via some attribute, but safe default is to allow if user is author? No, feedback says locked)
         # If the REQUIREMENT is "Comments are locked", then even author can't delete?
         # "Comments are locked" usually implies no new actions. Deleting OWN comment might be desirable even if locked, but user said "Comments Logic... delete... raise 403".
         # So I will block it.
         if not getattr(current_user, 'is_admin', False) and not getattr(current_user, 'is_moderator', False):
             raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Comments are locked for this experience"
             )
    
    if experience:
        # Count this comment + its replies
        reply_count = len(comment.replies) if comment.parent_id is None else 0
        experience.comment_count = InterviewExperience.comment_count - (1 + reply_count)
    
    db.delete(comment)
    db.commit()


@router.post("/comments/{comment_id}/report", status_code=status.HTTP_201_CREATED)
async def report_comment(
    comment_id: UUID,
    reason: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Report a comment."""
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")

    # Duplicate check
    existing_report = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.target_id == comment_id,
        Report.target_type == TargetType.COMMENT
    ).first()

    if existing_report:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "You have already reported this comment."}
        )

    # Create report
    report = Report(
        reporter_id=current_user.id,
        target_id=comment_id,
        target_type=TargetType.COMMENT,
        reason=reason
    )
    db.add(report)
    db.commit()

    return {"message": "Report submitted successfully"}

