import sys
import os
import uuid
from datetime import datetime

# Add app to path
sys.path.append(os.getcwd())

from app.schemas.user import UserProfilePublic, UserProfileLimited, UserRole, ProfileVisibility
from app.routers.profiles import get_user_profile

# Mock classes to simulate DB and User
class MockUser:
    def __init__(self, id, name, branch, batch_year, role, profile_visibility):
        self.id = id
        self.name = name
        self.branch = branch
        self.batch_year = batch_year
        self.role = role
        self.profile_visibility = profile_visibility

class MockExperience:
    def __init__(self, user_id, company_name, upvote_count, is_anonymous=False):
        self.user_id = user_id
        self.company_name = company_name
        self.upvote_count = upvote_count
        self.is_anonymous = is_anonymous

class MockDB:
    def __init__(self, users, experiences):
        self.users = users
        self.experiences = experiences
    
    def query(self, model):
        self.current_model = model
        return self

    def filter(self, *args):
        # Very basic mock filter
        if self.current_model.__name__ == 'User':
            # args[0] is User.id == user_id (BinaryExpression)
            # We can't easily evaluate SQLAlchemy expressions here without a real DB.
            # So we will just look at the last user passed to __init__ for this simple test
            # PROVIDED we passed the right user_id.
            # Actually, let's just cheat and store a "result" to return
            pass
        return self
    
    def first(self):
        # Return the first user in our list
        return self.users[0] if self.users else None

    def all(self):
        return self.experiences

def verify():
    print("Verifying Profile Visibility Logic...")
    
    user_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    
    # CASE 1: Limited Profile, Non-Owner Viewer
    target_user = MockUser(
        id=user_id,
        name="Real Name",
        branch="CSE",
        batch_year=2025,
        role=UserRole.THIRD_YEAR,
        profile_visibility=ProfileVisibility.LIMITED
    )
    
    viewer_user = MockUser(
        id=viewer_id, # Different ID
        name="Viewer",
        branch="ECE",
        batch_year=2025,
        role=UserRole.THIRD_YEAR,
        profile_visibility=ProfileVisibility.PUBLIC
    )
    
    # Mock DB Session
    # We need to monkeypath the query logic or just pass a mock that returns what we want
    # Since the router does: user = db.query(User).filter(...).first()
    # We can create a strict mock.
    
    class SessionMock:
        def query(self, model):
            return self
        def filter(self, *args):
            return self
        def first(self):
            return target_user
        def all(self):
            return [] # No experiences for now

    db = SessionMock()
    
    print("\nTest 1: Non-Owner viewing LIMITED profile")
    try:
        response = run_endpoint_logic(target_user, viewer_user, db)
        print(f"Result type: {type(response)}")
        print(f"Result name: {response.name}")
        
        if isinstance(response, UserProfileLimited) and response.name == "Anonymous User":
            print("PASS: Returned UserProfileLimited with Anonymous User")
        else:
            print("FAIL: Did not return UserProfileLimited or name leaked")
            print(f"Actual: {response}")
            sys.exit(1)
            
    except Exception as e:
        print(f"FAIL: Exception {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # CASE 2: Public Profile, Non-Owner Viewer
    target_user.profile_visibility = ProfileVisibility.PUBLIC
    print("\nTest 2: Non-Owner viewing PUBLIC profile")
    try:
        response = run_endpoint_logic(target_user, viewer_user, db)
        if isinstance(response, UserProfilePublic) and response.name == "Real Name":
            print("PASS: Returned UserProfilePublic with Real Name")
        else:
            print("FAIL: Did not return UserProfilePublic")
            sys.exit(1)
    except Exception as e:
         print(f"FAIL: Exception {e}")
         sys.exit(1)

    # CASE 3: Owner viewing LIMITED profile
    target_user.profile_visibility = ProfileVisibility.LIMITED
    viewer_user.id = user_id # Same ID
    print("\nTest 3: Owner viewing OWN LIMITED profile")
    try:
        response = run_endpoint_logic(target_user, viewer_user, db)
        if isinstance(response, UserProfilePublic) and response.name == "Real Name":
             print("PASS: Owner saw Real Name")
        else:
             print("FAIL: Owner did not see Real Name")
             sys.exit(1)
    except Exception as e:
         print(f"FAIL: Exception {e}")
         sys.exit(1)

    print("\nALL CHECKS PASSED")

async def run_endpoint_logic(target_user, current_user, db):
    # Depending on how the router is implemented, we might call it directly.
    # But current implementation is async def get_user_profile(...)
    # We can import it and call it.
    from app.routers.profiles import get_user_profile
    return await get_user_profile(target_user.id, db, current_user)

async def async_main():
    await verify_async()

async def verify_async():
    # ... logic from verify() adapted to async ...
    # Actually simpler to just write verifying logic inside here
    
    user_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    
    # Setup Mocks
    from app.routers.profiles import get_user_profile
    from app.schemas.user import UserProfilePublic, UserProfileLimited
    from app.models.user import UserRole, ProfileVisibility, User # We need class User for isinstance checks if any? No, router uses duck typing mostly but hints User.

    # Mock User Object (SQLAlchemy model instance)
    class MockORMUser:
        def __init__(self, id, name, branch, batch_year, role, profile_visibility):
            self.id = id
            self.name = name
            self.branch = branch
            self.batch_year = batch_year
            self.role = role
            self.profile_visibility = profile_visibility
            self.experiences = []
            
    target_user = MockORMUser(
        id=user_id,
        name="Real Name",
        branch="CSE",
        batch_year=2025,
        role=UserRole.THIRD_YEAR,
        profile_visibility=ProfileVisibility.LIMITED
    )
    
    viewer_user = MockORMUser(
        id=viewer_id, 
        name="Viewer",
        branch="ECE",
        batch_year=2025,
        role=UserRole.THIRD_YEAR,
        profile_visibility=ProfileVisibility.PUBLIC
    )

    class SessionMock:
        def query(self, model):
            return self
        def filter(self, *args):
            return self
        def first(self):
            return target_user
        def all(self):
            return []

    db = SessionMock()
    
    print("Test 1: Non-Owner viewing LIMITED profile")
    res = await get_user_profile(user_id, db, viewer_user)
    print(f"Result type: {type(res)}")
    if isinstance(res, UserProfileLimited) and res.name == "Anonymous User":
        print("PASS")
    else:
        print(f"FAIL: {res}")
        # Dont exit, just log
    
    print("Test 2: Non-Owner viewing PUBLIC profile")
    target_user.profile_visibility = ProfileVisibility.PUBLIC
    res = await get_user_profile(user_id, db, viewer_user)
    if isinstance(res, UserProfilePublic) and res.name == "Real Name":
        print("PASS")
    else:
        print(f"FAIL: {res}")

    print("Test 3: Owner viewing OWN LIMITED profile")
    target_user.profile_visibility = ProfileVisibility.LIMITED
    viewer_user.id = user_id 
    res = await get_user_profile(user_id, db, viewer_user)
    if isinstance(res, UserProfilePublic) and res.name == "Real Name":
        print("PASS")
    else:
        print(f"FAIL: {res}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(async_main())

if __name__ == "__main__":
    import asyncio
    asyncio.run(async_main())
