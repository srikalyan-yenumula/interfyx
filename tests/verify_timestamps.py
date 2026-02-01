import sys
import os
import uuid
import asyncio
from datetime import datetime, timezone
import logging

# Add app to path
sys.path.append(os.getcwd())

# Setup basic logging to catch our rate limit warning if any
logging.basicConfig(level=logging.INFO)

from app.routers.chat import check_rate_limit, send_message
from app.models.message import Message
from app.schemas.message import MessageCreate
from uuid import UUID

def verify_timestamps():
    print("Verifying Timestamp Awareness...")
    
    # 1. Check if datetime.now(timezone.utc) is working
    now = datetime.now(timezone.utc)
    print(f"Current UTC time: {now}")
    if now.tzinfo is None:
        print("FAIL: datetime.now(timezone.utc) returned naive datetime!")
        sys.exit(1)
        
    print("PASS: Environment can generate aware datetimes.")
    
    # 2. Check Rate Limit Logic (Mock DB)
    print("\nVerifying Rate Limit Logic...")
    
    class MockMessage:
        def __init__(self, created_at):
            self.created_at = created_at
            
    class MockQuery:
        def __init__(self, results):
            self.results = results
        def filter(self, *args): return self
        def order_by(self, *args): return self
        def first(self): return self.results[0] if self.results else None
        
    class MockSession:
        def __init__(self, last_msg_time):
            self.last_msg_time = last_msg_time
        def query(self, *args):
            if self.last_msg_time:
                return MockQuery([MockMessage(self.last_msg_time)])
            return MockQuery([])

    # Case A: Last message was 0.5s ago (Aware)
    last_time = datetime.now(timezone.utc)
    db = MockSession(last_time)
    
    try:
        check_rate_limit(db, uuid.uuid4())
        print("FAIL: Should have raised 429")
        sys.exit(1)
    except Exception as e:
        # Expected HTTPException 429, but check_rate_limit imports it from fastapi
        # We catch generic Exception safely here as we assume it raises SOMETHING.
        if "429" in str(e) or getattr(e, "status_code", 0) == 429:
             print("PASS: Rate limit triggered correctly (Aware comparison)")
        else:
             print(f"FAIL: Wrong exception {e}")
             sys.exit(1)

    # Case B: Last message was 2s ago (Aware)
    from datetime import timedelta
    last_time = datetime.now(timezone.utc) - timedelta(seconds=2)
    db = MockSession(last_time)
    try:
        check_rate_limit(db, uuid.uuid4())
        print("PASS: Rate limit allowed (Aware comparison)")
    except Exception as e:
        print(f"FAIL: Should have allowed. Error: {e}")
        sys.exit(1)
        
    print("\nALL CHECKS PASSED")

if __name__ == "__main__":
    verify_timestamps()
