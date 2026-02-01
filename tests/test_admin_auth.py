import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.models.user import User
from app.utils.security import hash_otp
from app.config import get_settings

def test_admin_assignment_logic(client: TestClient, db_session):
    """
    Integration test to verify that logging in with the configured
    admin email automatically grants admin privileges.
    """
    settings = get_settings()
    admin_email = "okaticheppali@gmail.com"
    
    # Ensure our assumption about config is correct
    assert settings.admin_email == admin_email
    
    # 1. Request OTP (Creates user)
    response = client.post("/api/auth/request-login", json={"email": admin_email})
    assert response.status_code == 200
    
    # 2. Manually set OTP in DB (since we can't intercept email in this test scope easily)
    otp_code = "123456"
    test_otp_hash = hash_otp(otp_code)
    
    user = db_session.query(User).filter(User.email == admin_email).first()
    assert user is not None
    
    user.otp_hash = test_otp_hash
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db_session.commit()
    
    # 3. Verify OTP (This checks the admin logic in auth.py)
    verify_response = client.post("/api/auth/verify-otp", json={
        "email": admin_email,
        "otp": otp_code
    })
    
    assert verify_response.status_code == 200, f"Verification failed: {verify_response.text}"
    token = verify_response.json()["access_token"]
    
    # 4. Check /me to verify is_admin flag
    headers = {"Authorization": f"Bearer {token}"}
    me_response = client.get("/api/auth/me", headers=headers)
    
    assert me_response.status_code == 200
    user_data = me_response.json()
    
    assert user_data["email"] == admin_email
    assert user_data["is_admin"] is True
    
def test_non_admin_assignment(client: TestClient, db_session):
    """Verify other users do NOT get admin access."""
    email = "student@college.edu"
    
    # 1. Request OTP
    client.post("/api/auth/request-login", json={"email": email})
    
    # 2. Set OTP
    otp_code = "654321"
    user = db_session.query(User).filter(User.email == email).first()
    user.otp_hash = hash_otp(otp_code)
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db_session.commit()
    
    # 3. Verify
    verify_response = client.post("/api/auth/verify-otp", json={
        "email": email,
        "otp": otp_code
    })
    token = verify_response.json()["access_token"]
    
    # 4. Check
    me_response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_response.json()["is_admin"] is False
