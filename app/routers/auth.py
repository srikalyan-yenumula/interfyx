"""Authentication router with Google OAuth login."""
import re
import logging
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from authlib.integrations.starlette_client import OAuth
from app.database import get_db
from app.models.user import User
from app.models.college import College
from app.schemas.user import (
    TokenResponse, 
    OnboardingSchema,
    UserResponse
)
from app.utils.security import (
    create_access_token,
    get_current_user
)
from app.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()
logger = logging.getLogger(__name__)

# OAuth Configuration
oauth = OAuth()
oauth.register(
    name='google',
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)


@router.get("/login/google")
async def login_via_google(request: Request):
    """
    Redirects user to Google Login.
    """
    # Dynamic redirect URI based on the request host (handles localhost vs production)
    redirect_uri = request.url_for('auth_google_callback')
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback", name="auth_google_callback")
async def auth_google_callback(request: Request, db: Session = Depends(get_db)):
    """
    Handle Google OAuth Callback.
    1. Verify Token
    2. Get User Info
    3. Optionally Check Domain (if configured)
    4. Login/Register User
    5. Issue JWT
    """
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as exc:
        logger.warning("google_auth_callback_failed", extra={"error": str(exc)})
        # Catch OAuth errors (e.g. user cancelled)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Login failed" if settings.is_production else f"Google Login failed: {str(exc)}"
        )
        
    user_info = token.get('userinfo')
    if not user_info:
        # Try fetching manually if not in token
        user_info = await oauth.google.userinfo(token=token)
        
    email = user_info.get('email')
    
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not retrieve email from Google"
        )
        
    # Domain policy enforcement
    allowed_domain = settings.allowed_email_domain.lower().strip()
    if allowed_domain and not email.lower().endswith(f"@{allowed_domain}"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Only emails from {allowed_domain} are allowed."
        )

    # Database Logic
    user = db.query(User).filter(User.email == email).first()
    
    if not user:
        # Create new user
        user = User(email=email)
        user.name = user_info.get('name', 'Unknown')
        user.email_verified = bool(user_info.get("email_verified", True))
        db.add(user)
    else:
        # Update existing info
        if not user.email_verified:
            user.email_verified = bool(user_info.get("email_verified", True))
    
    # Dynamic Admin check
    if settings.admin_email and email.lower() == settings.admin_email.lower():
        user.is_admin = True
    
    db.commit()
    db.refresh(user)
    
    if user.is_suspended:
        raise HTTPException(
             status_code=status.HTTP_403_FORBIDDEN,
             detail="Your account has been suspended"
        )

    # Create Access Token
    access_token = create_access_token(data={"sub": str(user.id)})
    
    # Return HTML page that saves token and redirects
    from fastapi.templating import Jinja2Templates
    templates = Jinja2Templates(directory="templates")

    response = templates.TemplateResponse("auth/callback.html", {
        "request": request,
        "access_token": access_token,
        "requires_onboarding": not user.onboarding_completed
    })
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return response


# Onboarding and Me routes remain the same
@router.post("/onboarding", response_model=UserResponse)
async def complete_onboarding(
    data: OnboardingSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Complete user onboarding with profile information.
    """
    if current_user.onboarding_completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Onboarding already completed"
        )
    
    current_user.name = data.name
    current_user.branch = data.branch
    
    college = db.query(College).filter(
        College.id == data.college_id,
        College.is_verified == True
    ).first()
    if not college:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected college is invalid or not verified"
        )
    current_user.college = college
    
    # Normalize and set roll number
    if data.roll_number:
        normalized_rn = data.roll_number.strip().upper()

        if college.roll_number_regex:
            try:
                if not re.fullmatch(college.roll_number_regex, normalized_rn):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Roll number does not match the required format for this college"
                    )
            except re.error:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="College roll number format is misconfigured. Please contact admin"
                )
        
        existing_rn = db.query(User).filter(User.roll_number == normalized_rn).first()
        if existing_rn and existing_rn.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Roll number already exists"
            )
            
        current_user.roll_number = normalized_rn
    else:
        raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Roll number is required"
        )
            
    current_user.batch_year = data.batch_year
    current_user.role = data.role
    current_user.onboarding_completed = True
    
    db.commit()
    db.refresh(current_user)
    
    return current_user


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current authenticated user's information."""
    return current_user
