"""WebSocket auth and payload safety tests."""
from starlette.websockets import WebSocketDisconnect

from app.models.user import User
from app.utils.security import create_access_token


def test_notifications_ws_rejects_invalid_token(client):
    try:
        with client.websocket_connect("/ws/notifications?token=invalid-token"):
            assert False, "Expected websocket connection to be rejected"
    except WebSocketDisconnect as exc:
        assert exc.code == 1008


def test_notifications_ws_sends_unread_count(client, db_session):
    user = User(email="ws-user@college.edu", email_verified=True)
    db_session.add(user)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    with client.websocket_connect(f"/ws/notifications?token={token}") as websocket:
        payload = websocket.receive_json()
        assert payload["type"] == "unread_count"
        assert payload["data"]["count"] == 0
