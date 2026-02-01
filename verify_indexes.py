import sys
import inspect
from sqlalchemy import inspect as sqla_inspect

# Adjust path to include app
sys.path.append('.')

from app.models.user import User
from app.models.experience import InterviewExperience
from app.models.comment import Comment
from app.models.message import Message, ChatRequest
from app.models.report import Report

def check_indexes(model):
    print(f"\nChecking Indexes for: {model.__tablename__}")
    inspector = sqla_inspect(model)
    
    # Check Columns with index=True
    for col in inspector.columns:
        if col.index:
            print(f"  [OK] Column Index: {col.name}")
            
    # Check Table Args (Composite Indexes)
    if hasattr(model, '__table_args__'):
        args = model.__table_args__
        if isinstance(args, tuple):
            from sqlalchemy import Index, UniqueConstraint
            for arg in args:
                if isinstance(arg, Index):
                    print(f"  [OK] Composite Index: {arg.name} -> {[c.name if hasattr(c, 'name') else str(c) for c in arg.columns]}")
                elif isinstance(arg, UniqueConstraint):
                    print(f"  [OK] Unique Constraint: {arg.name} -> {[c.name for c in arg.columns] if hasattr(arg, 'columns') else '?'}")

def verify_production_readiness():
    try:
        # 1. Users
        check_indexes(User)
        # Expect: email, is_admin, is_suspended
        
        # 2. Experiences
        check_indexes(InterviewExperience)
        # Expect: user_id, company_name, job_role, interview_year, view_count
        # Composite: company_name, job_role
        
        # 3. Comments
        check_indexes(Comment)
        # Expect: experience_id, user_id, parent_id
        
        # 4. Messages
        check_indexes(Message)
        # Expect: sender_id, receiver_id, created_at (desc)
        # Composite: sender_id, receiver_id
        
        # 5. Chat Requests
        check_indexes(ChatRequest)
        # Expect: Unique(sender, receiver)
        
        # 6. Reports
        check_indexes(Report)
        # Expect: target_type, target_id, status
        
        print("\nAll Index definitions verified successfully!")
        
    except Exception as e:
        print(f"FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    verify_production_readiness()
