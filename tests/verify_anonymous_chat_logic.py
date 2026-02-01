import sys
import os
import uuid
import asyncio
from datetime import datetime
from uuid import UUID

# Add app to path
sys.path.append(os.getcwd())

from app.models.user import User, UserRole
from app.models.experience import InterviewExperience, ExperienceRound, DifficultyLevel, InterviewResult
from app.models.message import ChatRequest, ChatRequestStatus, Message
from app.models.notification import Notification
from app.routers.chat import send_chat_request, list_chat_requests
from app.schemas.message import ChatRequestCreate, ChatRequestStatus as SchemaStatus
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
    print("Verifying Anonymous Chat Logic...")
    
    db = setup_db()
    
    # 1. Create Users
    user_a = User(id=uuid.uuid4(), email="author@test.com", name="Author User")
    user_b = User(id=uuid.uuid4(), email="reader@test.com", name="Reader User")
    
    db.add_all([user_a, user_b])
    db.commit()
    
    # 2. Create Anonymous Experience by User A
    exp = InterviewExperience(
        id=uuid.uuid4(),
        user_id=user_a.id,
        company_name="Test Corp",
        job_role="SDE",
        interview_year=2024,
        placement_type="on_campus",
        result=InterviewResult.SELECTED,
        difficulty=DifficultyLevel.MEDIUM,
        is_anonymous=True, # ANONYMOUS
        num_rounds=1
    )
    db.add(exp)
    db.commit()
    
    print(f"\nCreated Anonymous Experience: {exp.id} by {user_a.name}")
    
    # 3. User B requests chat with User A (Blind Request)
    print("\nTest 1: Reader sends Chat Request with source_experience_id")
    
    request_data = ChatRequestCreate(source_experience_id=exp.id)
    
    try:
        response = await send_chat_request(
            user_id=user_a.id, 
            data=request_data, 
            current_user=user_b, 
            db=db
        )
        
        print("Request Sent Successfully")
        
        # Verify Response properties
        # Receiver Name (Author) should be masked for the Sender (Reader)
        if response["receiver_name"] == "Anonymous User":
            print("PASS: Receiver Name is masked in response")
        else:
            print(f"FAIL: Receiver Name is exposed! {response['receiver_name']}")
            
        # Verify DB State
        chat_req = db.query(ChatRequest).filter(ChatRequest.id == response["id"]).first()
        if chat_req.is_anonymous:
            print("PASS: ChatRequest is marked as is_anonymous=True")
        else:
            print("FAIL: ChatRequest is NOT marked anonymous")
            
    except Exception as e:
        print(f"FAIL: Exception during request: {e}")
        import traceback
        traceback.print_exc()

    # 4. Receiver (Author) lists requests
    print("\nTest 2: Author checks received requests")
    
    try:
        # list_chat_requests checks current_user as receiver
        # We need to mock dependency injection? No, we call function directly?
        # Function signature: async def list_chat_requests(status_filter, current_user, db)
        
        requests = await list_chat_requests(
            status_filter=None,
            current_user=user_a, # Author checking requests
            db=db
        )
        
        found = False
        for req in requests:
            if req["id"] == chat_req.id:
                found = True
                # Sender Name (Reader) should be masked?
                # Per my logic implementation: if req.is_anonymous ... sender_name="Anonymous User"
                # Requirement: "The receiver should initially see 'Anonymous user requested to chat'"
                if req["sender_name"] == "Anonymous User":
                    print("PASS: Sender Name is masked for Receiver")
                else:
                    print(f"FAIL: Sender Name exposed to Receiver: {req['sender_name']}")
                    
        if not found:
            print("FAIL: Request not found in list")
            
    except Exception as e:
        print(f"FAIL: Exception during listing: {e}")
        import traceback
        traceback.print_exc()

    print("\nDone.")

if __name__ == "__main__":
    asyncio.run(verify())
