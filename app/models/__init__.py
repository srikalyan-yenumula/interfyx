"""Model exports to ensure metadata registration."""
from app.models.user import User, UserRole, ProfileVisibility
from app.models.experience import (
    InterviewExperience,
    ExperienceRound,
    Upvote,
    ExperienceView,
    SavedExperience,
    PlacementType,
    DifficultyLevel,
    InterviewResult,
    RoundType,
)
from app.models.comment import Comment, CommentUpvote
from app.models.message import ChatRequest, Message, BlockedUser, ChatRequestStatus
from app.models.notification import Notification
from app.models.report import Report, AdminAction, ReportStatus, AdminActionType, TargetType
from app.models.college import College, CollegeRequest, CollegeRequestStatus

__all__ = [
    "User",
    "UserRole",
    "ProfileVisibility",
    "InterviewExperience",
    "ExperienceRound",
    "Upvote",
    "ExperienceView",
    "SavedExperience",
    "PlacementType",
    "DifficultyLevel",
    "InterviewResult",
    "RoundType",
    "Comment",
    "CommentUpvote",
    "ChatRequest",
    "Message",
    "BlockedUser",
    "ChatRequestStatus",
    "Notification",
    "Report",
    "AdminAction",
    "ReportStatus",
    "AdminActionType",
    "TargetType",
    "College",
    "CollegeRequest",
    "CollegeRequestStatus",
]
