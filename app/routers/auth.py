"""Authentication router with OTP-based login."""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    RequestLoginSchema, 
    VerifyOTPSchema, 
    TokenResponse, 
    OnboardingSchema,
    UserResponse
)
from app.utils.security import (
    generate_otp, 
    hash_otp, 
    verify_otp,
    create_access_token,
    validate_email_format,
    get_current_user
)
from app.utils.email import send_otp_email
from app.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/request-login", status_code=status.HTTP_200_OK)
async def request_login(
    data: RequestLoginSchema, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Request OTP for login/registration.
    
    - Validates college email domain
    - Creates user if not exists
    - Generates and sends OTP (Background Task)
    - Enforces Rate Limiting (5 per hour)
    """
    # 1. Validate Email Format
    if not validate_email_format(data.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email format"
        )

    # 2. Get or create user
    user = db.query(User).filter(User.email == data.email).first()
    
    if not user:
        user = User(email=data.email)
        db.add(user)
    
    # 3. Check if user is suspended
    if user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended"
        )
    
    # 4. Rate Limiting Logic
    now = datetime.now(timezone.utc)
    if user.last_otp_request_at:
        # If less than 1 hour has passed
        if now - user.last_otp_request_at < timedelta(hours=1):
            if user.otp_request_count >= settings.max_otp_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many OTP requests. Please try again in an hour."
                )
        else:
            # Reset count if more than 1 hour passed
            user.otp_request_count = 0
    
    # Update stats
    if user.otp_request_count is None:
        user.otp_request_count = 0
    user.otp_request_count += 1
    user.last_otp_request_at = now
    
    # 5. Generate OTP
    otp = generate_otp()
    user.otp_hash = hash_otp(otp)
    user.otp_expires_at = now + timedelta(minutes=settings.otp_expire_minutes)
    
    db.commit()
    
    # Send OTP via email (Background Task)
    background_tasks.add_task(send_otp_email, data.email, otp)
    
    return {
        "message": "OTP sent to your email",
        "email": data.email,
        "expires_in_minutes": settings.otp_expire_minutes
    }


@router.post("/verify-otp", response_model=TokenResponse)
async def verify_otp_login(data: VerifyOTPSchema, db: Session = Depends(get_db)):
    """
    Verify OTP and issue JWT token.
    
    - Validates OTP
    - Marks email as verified
    - Returns access token
    """
    user = db.query(User).filter(User.email == data.email.lower()).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid email or OTP"
        )
    
    # Check if OTP exists and is not expired
    if not user.otp_hash or not user.otp_expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OTP requested. Please request a new OTP."
        )
    
    # Ensure otp_expires_at is timezone-aware
    otp_expires = user.otp_expires_at
    if otp_expires.tzinfo is None:
        otp_expires = otp_expires.replace(tzinfo=timezone.utc)
        
    if datetime.now(timezone.utc) > otp_expires:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new one."
        )
    
    # Verify OTP
    if not verify_otp(data.otp, user.otp_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP"
        )
    
    # Clear OTP and mark email as verified
    user.otp_hash = None
    user.otp_expires_at = None
    user.otp_expires_at = None
    user.email_verified = True
    
    # 3. Dynamic Admin Assignment
    # Check if admin email is set and matches
    if settings.admin_email and data.email.lower() == settings.admin_email.lower():
        user.is_admin = True
    else:
        # If not matching admin email, ensure admin privileges are revoked
        # This handles case where admin email env var changes or is removed
        user.is_admin = False
    
    db.commit()
    
    # Create access token
    access_token = create_access_token(data={"sub": str(user.id)})
    
    return TokenResponse(
        access_token=access_token,
        requires_onboarding=not user.onboarding_completed
    )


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
    
    # Normalize and set roll number
    if data.roll_number:
        normalized_rn = data.roll_number.strip().upper()
        
        # Check uniqueness check (basic check first to give better error than 500)
        existing_rn = db.query(User).filter(User.roll_number == normalized_rn).first()
        if existing_rn and existing_rn.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Roll number already exists"
            )
            
        current_user.roll_number = normalized_rn
    else:
        # Enforce it if required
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
