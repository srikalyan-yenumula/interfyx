"""Tests for active Google-auth based authentication flows."""
from fastapi.testclient import TestClient

from app.models.user import User
from app.models.college import College
from app.models.user import UserRole
from app.utils.security import create_access_token


def test_me_requires_auth(client: TestClient):
    response = client.get("/api/auth/me")
    assert response.status_code in (401, 403)


def test_me_returns_current_user(client: TestClient, db_session):
    user = User(email="student@college.edu", email_verified=True)
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "student@college.edu"
    assert data["id"] == str(user.id)


def test_onboarding_completes_with_verified_college(client: TestClient, db_session):
    college = College(name="Campus College", is_verified=True)
    user = User(email="newuser@college.edu", email_verified=True, onboarding_completed=False)
    db_session.add_all([college, user])
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    payload = {
        "name": "New User",
        "branch": "CSE",
        "college_id": str(college.id),
        "roll_number": "CSE001",
        "batch_year": 2026,
        "role": UserRole.FOURTH_YEAR.value,
    }

    response = client.post(
        "/api/auth/onboarding",
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["onboarding_completed"] is True
    assert data["roll_number"] == "CSE001"
