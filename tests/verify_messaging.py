import sys
import os
import uuid
import asyncio
from datetime import datetime
from uuid import UUID

# Add app to path
sys.path.append(os.getcwd())

from app.models.user import User, UserRole, ProfileVisibility
from app.models.message import ChatRequest, ChatRequestStatus, Message, BlockedUser
from app.routers.chat import send_chat_request, update_chat_request, send_message
from app.schemas.message import ChatRequestUpdate, MessageCreate
from fastapi import HTTPException

# Mock DB Session
class MockSession:
    def __init__(self):
        self.store = {
            "users": {},
            "chat_requests": [],
            "messages": [],
            "blocked_users": []
        }
        self.committed = False
    
    def add(self, obj):
        if isinstance(obj, ChatRequest):
            self.store["chat_requests"].append(obj)
        elif isinstance(obj, Message):
            self.store["messages"].append(obj)
        elif isinstance(obj, BlockedUser):
            self.store["blocked_users"].append(obj)
        elif isinstance(obj, User): # Should not happen in this test creation
             self.store["users"][obj.id] = obj

    def commit(self):
        self.committed = True
        
    def refresh(self, obj):
        pass
    
    def rollback(self):
        pass
        
    def query(self, model):
        return MockQuery(model, self.store)

class MockQuery:
    def __init__(self, model, store):
        self.model = model
        self.store = store
        self.filters = []
        self._order_by = None
    
    def filter(self, *args):
        # Very basic mock filtering logic would be complex to implement generic SQLAlchemy filter logic.
        # Instead, we will rely on key lookups relevant to our tests.
        self.filters.extend(args)
        return self
        
    def order_by(self, *args):
        self._order_by = args
        return self

    def first(self):
        # Smart mock: inspect the filters to find what we are looking for
        # This is hard to get right generically.
        # Simpler approach: We know EXACTLY what queries the router runs. We can hardcode responses based on context?
        # No, that's flaky.
        # Better: run basic logic.
        
        objects = []
        if self.model == User:
            # We assume user always exists for this test
            return User(id=uuid.uuid4(), name="Mock User", is_suspended=False)
            
        elif self.model == ChatRequest:
            # Filter logic for Check Existing
            # We iterate store and try to match
            # This is too complex for a script.
            pass
        return None

    def all(self):
        return []

# ALTERNATIVE: Use SQLite in-memory DB really!
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base

engine = create_engine("sqlite:///:memory:")
SessionLocal = sessionmaker(bind=engine)

def setup_db():
    Base.metadata.create_all(bind=engine)
    return SessionLocal()

async def verify():
    print("Verifying Messaging Upgrade...")
    
    db = setup_db()
    
    # Create Users
    user_a = User(id=uuid.uuid4(), email="a@college.edu", name="User A")
    user_b = User(id=uuid.uuid4(), email="b@college.edu", name="User B")
    user_c = User(id=uuid.uuid4(), email="c@college.edu", name="User C")
    
    db.add_all([user_a, user_b, user_c])
    db.commit()
    
    # 1. User A -> User B Request
    print("\nTest 1: A -> B Request (Should Succeed)")
    try:
        await send_chat_request(user_b.id, current_user=user_a, db=db)
        print("PASS")
    except Exception as e:
        print(f"FAIL: {e}")
        sys.exit(1)

    # 2. User B -> User A Request (Should Fail - Duplicate/Reverse)
    print("\nTest 2: B -> A Request (Should Fail - Duplicate)")
    try:
        await send_chat_request(user_a.id, current_user=user_b, db=db)
        print("FAIL: Creation should have been rejected")
        sys.exit(1)
    except HTTPException as e:
        if e.status_code == 400:
            print("PASS: Rejected as expected")
        else:
            print(f"FAIL: Wrong status code {e.status_code}")
            sys.exit(1)

    # 3. User B Accepts
    print("\nTest 3: UDPATE Request to Accepted")
    # Need request ID
    req = db.query(ChatRequest).first()
    update_data = ChatRequestUpdate(status=ChatRequestStatus.ACCEPTED)
    try:
        from app.routers.chat import update_chat_request
        await update_chat_request(req.id, update_data, current_user=user_b, db=db)
        print("PASS")
    except Exception as e:
        print(f"FAIL: {e}")
        sys.exit(1)

    # 4. User A sends message
    print("\nTest 4: A sends message (Should Succeed)")
    try:
        await send_message(user_b.id, MessageCreate(content="Hello"), current_user=user_a, db=db)
        print("PASS")
    except Exception as e:
        print(f"FAIL: {e}")
        sys.exit(1)

    # 5. User A Spams (Rate Limit)
    print("\nTest 5: A spams (Should Fail 429)")
    try:
        await send_message(user_b.id, MessageCreate(content="Spam"), current_user=user_a, db=db)
        print("FAIL: Should be rate limited")
        sys.exit(1)
    except HTTPException as e:
        if e.status_code == 429:
            print("PASS: Rate limited")
        else:
            print(f"FAIL: Wrong status {e.status_code}")
            sys.exit(1)

    # 6. User B Blocks A
    print("\nTest 6: B blocks A, A tries to send")
    blk = BlockedUser(blocker_id=user_b.id, blocked_id=user_a.id)
    db.add(blk)
    db.commit()
    
    # Wait 1.1s to clear rate limit
    import time
    time.sleep(1.1)
    
    try:
        await send_message(user_b.id, MessageCreate(content="Blocked?"), current_user=user_a, db=db)
        print("FAIL: Should be blocked")
        sys.exit(1)
    except HTTPException as e:
        if e.status_code == 403:
            print("PASS: Blocked correctly")
        else:
            print(f"FAIL: Wrong status {e.status_code}")
    
    print("\nALL TESTS PASSED")

if __name__ == "__main__":
    asyncio.run(verify())
