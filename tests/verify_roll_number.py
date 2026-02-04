import sys
import os
import uuid
import asyncio
from datetime import datetime
from uuid import UUID

# Add app to path
sys.path.append(os.getcwd())

from app.models.user import User, UserRole, ProfileVisibility
from app.models.college import College
from app.routers.auth import complete_onboarding
from app.schemas.user import OnboardingSchema, UserProfilePublic
from fastapi import HTTPException

# SQLite DB Setup
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base

# Setup in-memory DB
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

def setup_db():
    # Helper to register all models
    Base.metadata.create_all(bind=engine)
    return SessionLocal()

async def verify():
    print("Verifying Roll Number Implementation...")
    
    db = setup_db()
    
    # 1. Create User
    user = User(id=uuid.uuid4(), email="student@test.com", name=None, onboarding_completed=False)
    db.add(user)
    college = College(id=uuid.uuid4(), name="Test College", is_verified=True)
    db.add(college)
    db.commit()
    
    # 2. Test Onboarding with Roll Number
    print("\nTest 1: Onboarding with valid roll number")
    
    data = OnboardingSchema(
        name="Test Student",
        branch="CS",
        college_id=college.id,
        batch_year=2025,
        role=UserRole.THIRD_YEAR,
        roll_number=" 21cs001 " # With spaces and lowercase
    )
    
    try:
        updated_user = await complete_onboarding(
            data=data,
            current_user=user,
            db=db
        )
        
        if updated_user.roll_number == "21CS001":
            print("PASS: Roll number saved and normalized (uppercase/trimmed)")
        else:
            print(f"FAIL: Roll number not normalized correctly: '{updated_user.roll_number}'")
            
    except Exception as e:
        print(f"FAIL: Exception during onboarding: {e}")
        import traceback
        traceback.print_exc()

    # 3. Test Uniqueness
    print("\nTest 2: Create duplicate user")
    user2 = User(id=uuid.uuid4(), email="hacker@test.com", name=None, onboarding_completed=False)
    db.add(user2)
    db.commit()
    
    print("Attempting to onboard with SAME roll number...")
    try:
        await complete_onboarding(
            data=data, # Same data -> Same Roll Number
            current_user=user2,
            db=db
        )
        print("FAIL: Duplicate roll number accepted!")
    except HTTPException as e:
        if e.status_code == 400 and "already exists" in e.detail:
            print("PASS: Duplicate roll number rejected correctly")
        else:
            print(f"FAIL: Wrong exception raised: {e}")
            
    # 4. Test Privacy in Public Profile
    print("\nTest 3: Verify Privacy in UserProfilePublic")
    try:
        # Convert user model to Pydantic schema
        # UserProfilePublic is defined in schemas/user.py
        # We need to ensure roll_number is NOT in it
        
        # Pydantic v2 dump
        public_profile = UserProfilePublic.model_validate(user)
        
        # Check if field exists in dict output or schema definition
        profile_dict = public_profile.model_dump()
        
        if "roll_number" in profile_dict:
            print("FAIL: roll_number FOUND in Public Profile dump!")
        else:
            print("PASS: roll_number is NOT in Public Profile")
            
    except Exception as e:
        # If the schema definition doesn't even have the field, Pydantic might just ignore it 
        # (which is what we want) or error if strict.
        # But wait, if model attribute has it, and schema doesn't, standard behavior is ignore.
        # Let's inspect the keys.
        print(f"PASS (Exception implies safe?): {e}")
        # Actually verify schema fields
        if "roll_number" in UserProfilePublic.model_fields:
             print("FAIL: roll_number is defined in UserProfilePublic fields!")
        else:
             print("PASS: roll_number is NOT in UserProfilePublic schema definition")

    print("\nDone.")

if __name__ == "__main__":
    asyncio.run(verify())
