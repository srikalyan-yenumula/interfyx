"""Tests for Interview Experience endpoints."""
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.experience import (
    InterviewExperience,
    PlacementType,
    DifficultyLevel,
    InterviewResult,
)
from app.utils.security import create_access_token


def _create_experience(
    db_session: Session,
    author_id,
    company_name: str,
    created_at: datetime,
) -> InterviewExperience:
    exp = InterviewExperience(
        user_id=author_id,
        company_name=company_name,
        job_role="SDE",
        interview_year=2024,
        placement_type=PlacementType.ON_CAMPUS,
        num_rounds=1,
        difficulty=DifficultyLevel.MEDIUM,
        result=InterviewResult.SELECTED,
        created_at=created_at,
    )
    db_session.add(exp)
    db_session.commit()
    db_session.refresh(exp)
    return exp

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


def test_guest_list_returns_only_latest_two(client: TestClient, db_session: Session):
    author = User(email="author_guest_list@college.edu")
    db_session.add(author)
    db_session.commit()

    base = datetime.utcnow()
    old_exp = _create_experience(db_session, author.id, "OldCorp", base)
    mid_exp = _create_experience(db_session, author.id, "MidCorp", base + timedelta(minutes=1))
    new_exp = _create_experience(db_session, author.id, "NewCorp", base + timedelta(minutes=2))

    response = client.get("/api/experiences?search=Ignored&page=9&limit=100&sort_by=helpful")
    assert response.status_code == 200

    payload = response.json()
    assert len(payload) == 2
    returned_ids = [item["id"] for item in payload]
    assert returned_ids == [str(new_exp.id), str(mid_exp.id)]
    assert str(old_exp.id) not in returned_ids


def test_guest_list_sets_has_more_header(client: TestClient, db_session: Session):
    author = User(email="author_guest_header@college.edu")
    db_session.add(author)
    db_session.commit()

    base = datetime.utcnow()
    _create_experience(db_session, author.id, "Header1", base)
    _create_experience(db_session, author.id, "Header2", base + timedelta(minutes=1))
    _create_experience(db_session, author.id, "Header3", base + timedelta(minutes=2))

    response = client.get("/api/experiences")
    assert response.status_code == 200
    assert response.headers.get("X-Explore-Has-More") == "1"


def test_guest_can_open_detail_for_latest_two(client: TestClient, db_session: Session):
    author = User(email="author_guest_detail_ok@college.edu")
    db_session.add(author)
    db_session.commit()

    base = datetime.utcnow()
    _create_experience(db_session, author.id, "DetailOld", base)
    allowed_a = _create_experience(db_session, author.id, "DetailMid", base + timedelta(minutes=1))
    allowed_b = _create_experience(db_session, author.id, "DetailNew", base + timedelta(minutes=2))

    response_a = client.get(f"/api/experiences/{allowed_a.id}")
    response_b = client.get(f"/api/experiences/{allowed_b.id}")

    assert response_a.status_code == 200
    assert response_b.status_code == 200


def test_guest_cannot_open_older_detail(client: TestClient, db_session: Session):
    author = User(email="author_guest_detail_block@college.edu")
    db_session.add(author)
    db_session.commit()

    base = datetime.utcnow()
    blocked = _create_experience(db_session, author.id, "BlockedDetail", base)
    _create_experience(db_session, author.id, "AllowedDetailA", base + timedelta(minutes=1))
    _create_experience(db_session, author.id, "AllowedDetailB", base + timedelta(minutes=2))

    response = client.get(f"/api/experiences/{blocked.id}")
    assert response.status_code == 401
    assert "Login required" in response.json()["detail"]


def test_authenticated_user_list_behavior_unchanged(client: TestClient, db_session: Session):
    author = User(email="author_auth_list@college.edu")
    viewer = User(email="viewer_auth_list@college.edu")
    db_session.add_all([author, viewer])
    db_session.commit()

    base = datetime.utcnow()
    _create_experience(db_session, author.id, "AuthList1", base)
    _create_experience(db_session, author.id, "AuthList2", base + timedelta(minutes=1))
    _create_experience(db_session, author.id, "AuthList3", base + timedelta(minutes=2))
    _create_experience(db_session, author.id, "AuthList4", base + timedelta(minutes=3))

    token = create_access_token({"sub": str(viewer.id)})
    response = client.get("/api/experiences", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 4
