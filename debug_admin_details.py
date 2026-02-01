import sys
import asyncio
from uuid import uuid4
from datetime import datetime

# Adjust path to include app
sys.path.append('.')

from app.database import SessionLocal
from app.models.user import User
from app.models.experience import InterviewExperience, SavedExperience
from app.models.comment import Comment
from app.models.message import Message
from app.schemas.admin import AdminUserDetailResponse, AdminChatMsg
from app.schemas.experience import ExperienceListItem
from app.schemas.comment import CommentResponse
from app.schemas.user import UserResponse
from sqlalchemy import desc, or_

def debug_details():
    db = SessionLocal()
    try:
        # 1. Get a test user
        user = db.query(User).filter(User.email == "student@college.edu").first()
        if not user:
            user = db.query(User).first()
            if not user: 
                 print("No users found")
                 return
        
        print(f"Testing for user: {user.name} ({user.id})")

        # 2. Replicate logic from get_user_details
        
        # User
        try:
            user_schema = UserResponse.model_validate(user)
            print("User Schema: OK")
        except Exception as e:
            print(f"User Schema Validate FAILED: {e}")

        # Experiences
        experiences = db.query(InterviewExperience).filter(
            InterviewExperience.user_id == user.id
        ).order_by(desc(InterviewExperience.created_at)).all()
        
        print(f"Found {len(experiences)} experiences.")
        try:
            ex_list = [ExperienceListItem.model_validate(ex) for ex in experiences]
            print("Experiences Schema: OK")
        except Exception as e:
            print(f"Experiences Schema Validate FAILED: {e}")
            # print detail
            for ex in experiences:
                try:
                    ExperienceListItem.model_validate(ex)
                except Exception as inner_e:
                    print(f"  Failed Item ID {ex.id}: {inner_e}")
                    break

        # Comments
        comments = db.query(Comment).filter(
            Comment.user_id == user.id
        ).order_by(desc(Comment.created_at)).all()
        
        print(f"Found {len(comments)} comments.")
        try:
            cm_list = [CommentResponse.model_validate(c) for c in comments]
            print("Comments Schema: OK")
        except Exception as e:
            print(f"Comments Schema Validate FAILED: {e}")
            for c in comments:
                try:
                    CommentResponse.model_validate(c)
                except Exception as inner_e:
                    print(f"  Failed Comment ID {c.id}: {inner_e}")
                    break

        # Saved
        saved_records = db.query(SavedExperience).filter(
            SavedExperience.user_id == user.id
        ).all()
        saved_exps_models = []
        for record in saved_records:
            if record.experience:
                saved_exps_models.append(record.experience)
        
        print(f"Found {len(saved_exps_models)} saved experiences.")
        try:
            saved_list = [ExperienceListItem.model_validate(ex) for ex in saved_exps_models]
            print("Saved Experiences Schema: OK")
        except Exception as e:
            print(f"Saved Experiences Schema Validate FAILED: {e}")

        # Chats
        chats = db.query(Message).filter(
            or_(Message.sender_id == user.id, Message.receiver_id == user.id)
        ).order_by(desc(Message.created_at)).limit(100).all()
        
        mapped_chats = []
        for m in chats:
            mapped_chats.append(AdminChatMsg(
                id=m.id,
                sender_id=m.sender_id,
                receiver_id=m.receiver_id,
                content=m.content,
                created_at=m.created_at,
                sender_name=m.sender.name if m.sender else "Unknown",
                receiver_name=m.receiver.name if m.receiver else "Unknown"
            ))
        print(f"Mapped {len(mapped_chats)} chats. Schema OK (manual mapping).")

        # Full Response
        final_response = AdminUserDetailResponse(
            user=user_schema,
            experiences=ex_list if 'ex_list' in locals() else [],
            comments=cm_list if 'cm_list' in locals() else [],
            saved_experiences=saved_list if 'saved_list' in locals() else [],
            chats=mapped_chats
        )
        print("Full AdminUserDetailResponse: OK")
        print("SUCCESS")

    except Exception as e:
        print(f"GLOBAL FAILED: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    debug_details()
