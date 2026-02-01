
async def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_optional),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Extract current user from JWT token if present."""
    if not credentials:
        return None
        
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            return None
            
        user = db.query(User).filter(User.id == user_id).first()
        if not user or user.is_suspended:
            return None
            
        return user
    except Exception:
        return None
