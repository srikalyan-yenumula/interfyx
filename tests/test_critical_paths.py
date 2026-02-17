from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import pytest
from app.models.user import User
from app.models.experience import InterviewExperience, Upvote, PlacementType, DifficultyLevel, InterviewResult, RoundType
from app.utils.security import create_access_token
from app.utils.content_filter import check_content_safety

def test_auth_domain_restriction(client: TestClient):
    """Auth protection sanity check for Google-auth flow."""
    response = client.get("/api/auth/me")
    assert response.status_code == 401

def test_admin_suspension_blocks_login(client: TestClient, db_session: Session):
    """Suspended users must be blocked from authenticated API usage."""
    # Create suspended user
    user = User(email="suspended@college.edu", is_suspended=True)
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    assert "suspended" in response.json()["detail"]

def test_upvote_toggle_logic(client: TestClient, db_session: Session):
    """Test upvote toggle behavior and count integrity."""
    # Setup
    user = User(email="user@college.edu", onboarding_completed=True)
    author = User(email="author@college.edu")
    db_session.add_all([user, author])
    db_session.commit()
    
    exp = InterviewExperience(
        user_id=author.id,
        company_name="Test Corp",
        job_role="SDE",
        interview_year=2024,
        placement_type=PlacementType.ON_CAMPUS,
        num_rounds=1,
        difficulty=DifficultyLevel.MEDIUM,
        result=InterviewResult.SELECTED,
        upvote_count=0
    )
    db_session.add(exp)
    db_session.commit()
    db_session.refresh(exp)

    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Upvote
    response = client.post(f"/api/experiences/{exp.id}/upvote", headers=headers)
    assert response.status_code == 200
    assert response.json()["action"] == "added"
    assert response.json()["upvote_count"] == 1

    # Verify DB count
    db_session.refresh(exp)
    assert exp.upvote_count == 1

    # 2. Downvote (Toggle)
    response = client.post(f"/api/experiences/{exp.id}/upvote", headers=headers)
    assert response.status_code == 200
    assert response.json()["action"] == "removed"
    assert response.json()["upvote_count"] == 0

    # Verify DB count
    db_session.refresh(exp)
    assert exp.upvote_count == 0

def test_db_unique_constraint_upvotes(db_session: Session):
    """Verify separate unique constraint logic at DB level."""
    user = User(email="u1@college.edu")
    
    # We need a valid experience ID but can rely on FK constraint failing if not exists, 
    # so let's create one.
    author = User(email="a1@college.edu")
    db_session.add_all([user, author])
    db_session.commit()
    
    exp = InterviewExperience(
        user_id=author.id,
        company_name="Test",
        job_role="Role",
        interview_year=2024,
        placement_type=PlacementType.ON_CAMPUS,
        num_rounds=1,
        difficulty=DifficultyLevel.EASY,
        result=InterviewResult.SELECTED
    )
    db_session.add(exp)
    db_session.commit()

    # Insert first upvote
    u1 = Upvote(user_id=user.id, experience_id=exp.id)
    db_session.add(u1)
    db_session.commit()

    # Try duplicate
    u2 = Upvote(user_id=user.id, experience_id=exp.id)
    db_session.add(u2)
    
    with pytest.raises(IntegrityError):
        db_session.commit()
    
    db_session.rollback()

def test_content_auto_flagging(client: TestClient, db_session: Session):
    """Test that suspicious content is auto-flagged."""
    user = User(email="poster@college.edu", onboarding_completed=True)
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    data = {
        "company_name": "Secret Corp",
        "job_role": "Spy",
        "interview_year": 2024,
        "placement_type": "on_campus",
        "num_rounds": 1,
        "difficulty": "hard",
        "result": "selected",
        "preparation_tips": "This is a confidential interview, do not share.",
        "rounds": [
            {
                "round_number": 1,
                "round_type": "technical",
                "description": "Asked about NDA."
            }
        ]
    }

    response = client.post("/api/experiences", json=data, headers=headers)
    assert response.status_code == 201
    assert response.json()["is_flagged"] == True


@pytest.mark.parametrize(
    "content",
    [
        "Sharing exact interview questions from round 1.",
        "I can post actual coding questions asked in the OA.",
        "Do-not-share this, it's confidential.",
        "This is a leaked question list.",
    ],
)
def test_sensitive_keyword_variants_are_flagged(content: str):
    """Sensitive disclosure keyword variants should trigger auto-flagging."""
    is_flagged, reasons = check_content_safety(content)
    assert is_flagged is True
    assert any("sensitive/confidential" in reason for reason in reasons)
