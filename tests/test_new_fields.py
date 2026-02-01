import pytest
import uuid
from app.utils.security import create_access_token
from app.models.user import User

def test_create_experience_with_details(client, db_session):
    # Create a user
    user_id = uuid.uuid4()
    user = User(id=user_id, email="test@example.com", name="Test User", onboarding_completed=True)
    db_session.add(user)
    db_session.commit()

    # Create token
    token = create_access_token(data={"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "company_name": "TestCorp",
        "job_role": "Developer",
        "interview_year": 2024,
        "placement_type": "on_campus",
        "num_rounds": 1,
        "difficulty": "medium",
        "result": "selected",
        "rounds": [
            {
                "round_number": 1,
                "round_type": "technical",
                "description": "Coding questions",
                "questions_count": 5,
                "duration_minutes": 60
            }
        ]
    }

    response = client.post("/api/experiences", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    data = response.json()
    
    assert data["rounds"][0]["questions_count"] == 5
    assert data["rounds"][0]["duration_minutes"] == 60
