from app.database import SessionLocal
from app.models.experience import InterviewExperience

db = SessionLocal()
try:
    exp = db.query(InterviewExperience).filter(InterviewExperience.company_name.ilike("%tcs%")).first()
    if exp:
        print(f"--- Content for {exp.company_name} ---")
        print(f"Prep Tips: {exp.preparation_tips}")
        print(f"Common Mistakes: {exp.common_mistakes}")
        for r in exp.rounds:
            print(f"Round {r.round_number}: {r.description}")
finally:
    db.close()
