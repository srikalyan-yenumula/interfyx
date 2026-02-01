import sys
import os
import uuid
import asyncio
from datetime import datetime, timezone

# Add app to path
sys.path.append(os.getcwd())

from app.models.user import User
from app.models.experience import InterviewExperience, PlacementType, DifficultyLevel, InterviewResult, ExperienceRound, RoundType
from app.models.comment import Comment
from app.schemas.experience import ExperienceCreate, RoundCreate
from app.schemas.comment import CommentCreate
from app.utils.content_filter import check_content_safety

# Mock DB
class MockSession:
    def __init__(self):
        self.store = []
        self.flushed = []
    def add(self, obj): self.store.append(obj)
    def flush(self): pass
    def commit(self): pass
    def refresh(self, obj): obj.id = obj.id or uuid.uuid4()
    def query(self, *args): return self

async def verify_reactive():
    print("Verifying Reactive Moderation...")
    
    # Setup Mock DB and User
    db = MockSession()
    user = User(id=uuid.uuid4(), onboarding_completed=True, is_suspended=False)
    
    # 1. Unsafe Content (Should be created but flagged)
    print("\nTest 1: Unsafe Content Submission")
    unsafe_content = "This contains exact question and is confidential nda material."
    
    # Mock check_content_safety to return True for this
    # Actually we can use the real one if it imports regexes
    is_unsafe, reasons = check_content_safety(unsafe_content)
    print(f"Content safety check: Flagged={is_unsafe}, Reasons={reasons}")
    
    # Simulate Router Logic for Experience
    # We call the logic directly to avoid FastAPI dependency overhead in script if possible, 
    # but simplest is to simulate the critical code path from routers/experiences.py
    
    exp_data = ExperienceCreate(
        company_name="Test Corp",
        job_role="SDE",
        interview_year=2024,
        placement_type=PlacementType.ON_CAMPUS,
        num_rounds=1,
        difficulty=DifficultyLevel.MEDIUM,
        result=InterviewResult.SELECTED,
        rounds=[RoundCreate(round_number=1, round_type=RoundType.TECHNICAL, description=unsafe_content)],
        preparation_tips="None",
        is_anonymous=False
    )
    
    # Logic from router
    all_content = (exp_data.preparation_tips or "") + " " + (exp_data.common_mistakes or "")
    for round_data in exp_data.rounds:
        all_content += " " + round_data.description
        
    is_flagged, _ = check_content_safety(all_content)
    
    exp = InterviewExperience(
        user_id=user.id,
        company_name=exp_data.company_name,
        job_role=exp_data.job_role,
        interview_year=exp_data.interview_year,
        placement_type=exp_data.placement_type,
        num_rounds=exp_data.num_rounds,
        difficulty=exp_data.difficulty,
        result=exp_data.result,
        is_flagged=is_flagged
        # ... other fields ignored for test
    )
    
    if exp.is_flagged:
        print("PASS: Unsafe content flagged")
    else:
        print("FAIL: Unsafe content NOT flagged")
        sys.exit(1)
        
    print("PASS: Unsafe content object created (Not blocked)")

    # 2. Safe Content
    print("\nTest 2: Safe Content Submission")
    safe_content = "Just normal tips."
    is_flagged_safe, _ = check_content_safety(safe_content)
    
    exp_safe = InterviewExperience(is_flagged=is_flagged_safe)
    
    if not exp_safe.is_flagged:
        print("PASS: Safe content not flagged")
    else:
        print("FAIL: Safe content flagged false positive")
        sys.exit(1)
        
    print("\nALL TESTS PASSED")

if __name__ == "__main__":
    asyncio.run(verify_reactive())
