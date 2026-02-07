"""Tests for notifications pagination and unread filtering semantics."""
from fastapi.testclient import TestClient

from app.models.user import User
from app.models.notification import Notification
from app.utils.security import create_access_token


def test_notifications_support_limit_offset_and_unread_filter(client: TestClient, db_session):
    user = User(email="notify-user@college.edu", email_verified=True)
    db_session.add(user)
    db_session.commit()

    # Insert newest first order expectation is created_at DESC from DB.
    notifications = [
        Notification(user_id=user.id, type="system", content="A", is_read=False),
        Notification(user_id=user.id, type="system", content="B", is_read=True),
        Notification(user_id=user.id, type="system", content="C", is_read=False),
    ]
    db_session.add_all(notifications)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    page_one = client.get("/api/notifications/?limit=2&offset=0", headers=headers)
    assert page_one.status_code == 200
    assert len(page_one.json()) == 2

    page_two = client.get("/api/notifications/?limit=2&offset=2", headers=headers)
    assert page_two.status_code == 200
    assert len(page_two.json()) == 1

    unread = client.get("/api/notifications/?limit=10&offset=0&unread_only=true", headers=headers)
    assert unread.status_code == 200
    assert len(unread.json()) == 2
    assert all(item["is_read"] is False for item in unread.json())


def test_notifications_limit_validation(client: TestClient, db_session):
    user = User(email="notify-limit@college.edu", email_verified=True)
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/notifications/?limit=1000", headers=headers)
    assert response.status_code == 422
