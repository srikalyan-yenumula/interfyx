import pytest
import uuid
from app.utils.security import create_access_token
from app.models.user import User

def test_create_experience_with_focus_area(client, db_session):
    # Create a user
    user_id = uuid.uuid4()
    user = User(id=user_id, email="test_focus@example.com", name="Test Focus", onboarding_completed=True)
    db_session.add(user)
    db_session.commit()

    # Create token
    token = create_access_token(data={"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "company_name": "TestFocusCorp",
        "job_role": "Engineer",
        "interview_year": 2024,
        "placement_type": "on_campus",
        "num_rounds": 1,
        "difficulty": "medium",
        "result": "selected",
        "rounds": [
            {
                "round_number": 1,
                "round_type": "technical",
                "description": "Round description",
                "questions_count": 5,
                "duration_minutes": 60,
                "focus_area": "Polymorphism, OOPs, Projects"
            }
        ]
    }

    response = client.post("/api/experiences", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    data = response.json()
    
    assert data["rounds"][0]["focus_area"] == "Polymorphism, OOPs, Projects"
