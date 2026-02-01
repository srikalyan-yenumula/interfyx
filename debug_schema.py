from app.schemas.experience import ExperienceDetail, RoundResponse
from app.models.experience import PlacementType, DifficultyLevel, InterviewResult, RoundType
from uuid import uuid4
from datetime import datetime

try:
    print("Testing RoundResponse...")
    r = RoundResponse(
        id=uuid4(),
        round_number=1,
        round_type=RoundType.TECHNICAL,
        description="test"
    )
    print("RoundResponse OK", r)

    print("Testing ExperienceDetail...")
    e = ExperienceDetail(
        id=uuid4(),
        company_name="Test",
        job_role="Role",
        interview_year=2023,
        placement_type=PlacementType.ON_CAMPUS,
        difficulty=DifficultyLevel.MEDIUM,
        result=InterviewResult.SELECTED,
        is_anonymous=False,
        upvote_count=1,
        comment_count=1,
        helpfulness_score=2,
        created_at=datetime.utcnow(),
        num_rounds=1,
        is_flagged=False,
        rounds=[r]
    )
    print("ExperienceDetail OK", e)

except Exception as e:
    print("Validation Error:")
    import traceback
    traceback.print_exc()
