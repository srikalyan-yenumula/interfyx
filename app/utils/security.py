"""Security utilities for JWT authentication and role checks."""
from uuid import UUID
from datetime import datetime, timedelta, timezone
from typing import Optional
from authlib.jose import jwt
from authlib.jose.errors import JoseError
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User

settings = get_settings()
security = HTTPBearer(auto_error=False)
security_optional = HTTPBearer(auto_error=False)




def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    to_encode.update({"exp": expire})
    token = jwt.encode({"alg": settings.jwt_algorithm}, to_encode, settings.jwt_secret_key)
    if isinstance(token, bytes):
        return token.decode("utf-8")
    return token


def decode_access_token(token: str) -> dict:
    """Decode and validate JWT token."""
    try:
        claims = jwt.decode(token, settings.jwt_secret_key)
        if claims.header.get("alg") != settings.jwt_algorithm:
            raise JoseError("Invalid token algorithm")
        claims.validate()
        return dict(claims)
    except JoseError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) 


def get_user_from_token(token: str, db: Session) -> Optional[User]:
    """Validate JWT from a raw token string and return user or None (for WebSocket auth)."""
    if not token:
        return None
    try:
        claims = jwt.decode(token, settings.jwt_secret_key)
        if claims.header.get("alg") != settings.jwt_algorithm:
            return None
        claims.validate()
        payload = dict(claims)
        user_id = payload.get("sub")
        if not user_id:
            return None
        try:
            user_uuid = UUID(str(user_id))
        except ValueError:
            return None

        user = db.query(User).filter(User.id == user_uuid).first()
        if not user or user.is_suspended:
            return None
        return user
    except Exception:
        return None


def validate_email_format(email: str) -> bool:
    """Validate email format (basic check)."""
    return '@' in email and len(email.strip()) > 3


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """Extract current user from JWT token."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    
    try:
        user_uuid = UUID(str(user_id))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )

    user = db.query(User).filter(User.id == user_uuid).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    if user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended"
        )
    
    return user


async def get_current_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    """Verify current user is an admin."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


async def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_optional),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Extract current user from JWT token if present."""
    if not credentials:
        return None
        
    try:
        # We manually verify here to avoid raising 401
        claims = jwt.decode(credentials.credentials, settings.jwt_secret_key)
        if claims.header.get("alg") != settings.jwt_algorithm:
            return None
        claims.validate()
        payload = dict(claims)
        user_id = payload.get("sub")
        if not user_id:
            return None

        try:
            user_uuid = UUID(str(user_id))
        except ValueError:
            return None

        user = db.query(User).filter(User.id == user_uuid).first()
        if not user or user.is_suspended:
            return None
            
        return user
    except Exception:
        # Ignore any token errors (expired, invalid) -> treated as Guest
        return None
