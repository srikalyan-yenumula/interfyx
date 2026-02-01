import pytest
import uuid
from app.utils.security import create_access_token
from app.models.user import User

def test_create_experience_with_round_difficulty(client, db_session):
    # Create a user
    user_id = uuid.uuid4()
    user = User(id=user_id, email="test_diff@example.com", name="Test Diff", onboarding_completed=True)
    db_session.add(user)
    db_session.commit()

    # Create token
    token = create_access_token(data={"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "company_name": "TestDiffCorp",
        "job_role": "SDE",
        "interview_year": 2024,
        "placement_type": "on_campus",
        "num_rounds": 1,
        "difficulty": "medium",
        "result": "selected",
        "rounds": [
            {
                "round_number": 1,
                "round_type": "coding",
                "description": "Round description",
                "difficulty": "hard",
                "questions_count": 2,
                "duration_minutes": 45
            }
        ]
    }

    response = client.post("/api/experiences", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    data = response.json()
    
    assert data["rounds"][0]["difficulty"] == "hard"

    # Test retrieval
    exp_id = data["id"]
    get_res = client.get(f"/api/experiences/{exp_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["rounds"][0]["difficulty"] == "hard"
