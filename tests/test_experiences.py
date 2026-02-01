"""Tests for Interview Experience endpoints."""
from fastapi.testclient import TestClient
from app.models.user import User

def test_list_experiences(client: TestClient):
    response = client.get("/api/experiences")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_create_experience_unauthorized(client: TestClient):
    response = client.post("/api/experiences", json={
        "company_name": "Google",
        "job_role": "SDE",
        "interview_year": 2024,
        "placement_type": "on_campus",
        "num_rounds": 1,
        "difficulty": "hard",
        "result": "selected",
        "rounds": []
    })
    assert response.status_code == 401
