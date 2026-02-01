import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from app.database import SessionLocal
from app.models.user import User

def make_admin(email: str):
    """Promotes a user to admin by email."""
    print(f"Connecting to database...")
    db = SessionLocal()
    try:
        print(f"Searching for user with email: {email}")
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            print(f"Error: User with email '{email}' not found in the database.")
            print("Please ensure you have registered and logged in at least once.")
            return

        if user.is_admin:
            print(f"User '{email}' is already an admin.")
            return

        user.is_admin = True
        db.commit()
        print(f"Success! User '{email}' has been promoted to admin.")
        print("You can now access the admin dashboard at /admin")
        
    except Exception as e:
        print(f"An error occurred: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\nUsage: python make_admin.py <your-email>")
        print("Example: python make_admin.py student@college.edu\n")
    else:
        make_admin(sys.argv[1])
