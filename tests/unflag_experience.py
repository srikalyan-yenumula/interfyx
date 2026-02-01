from app.database import SessionLocal
from app.models.experience import InterviewExperience

db = SessionLocal()
try:
    exp = db.query(InterviewExperience).filter(InterviewExperience.company_name.ilike("%tcs%")).first()
    if exp:
        exp.is_flagged = False
        db.commit()
        print(f"Successfully unflagged experience: {exp.company_name}")
    else:
        print("Experience not found")
finally:
    db.close()
