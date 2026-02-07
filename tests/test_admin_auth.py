"""Admin access control tests for the current auth model."""
from fastapi.testclient import TestClient

from app.models.user import User
from app.utils.security import create_access_token


def test_admin_endpoint_requires_admin_role(client: TestClient, db_session):
    normal_user = User(email="student@college.edu", email_verified=True, is_admin=False)
    db_session.add(normal_user)
    db_session.commit()

    token = create_access_token({"sub": str(normal_user.id)})
    response = client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert "Admin access required" in response.json()["detail"]


def test_admin_endpoint_allows_admin_user(client: TestClient, db_session):
    admin_user = User(email="admin@college.edu", email_verified=True, is_admin=True)
    db_session.add(admin_user)
    db_session.commit()

    token = create_access_token({"sub": str(admin_user.id)})
    response = client.get("/api/admin/users", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
