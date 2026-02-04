import os
import sys

sys.path.append(os.getcwd())

from app.database import SessionLocal
from app.models.college import College, CollegeRequest, CollegeRequestStatus


DEFAULT_COLLEGES = [
    {"name": "Central Institute of Technology", "is_verified": True},
    {"name": "Metro College of Engineering", "is_verified": True},
    {"name": "Lakeside University", "is_verified": True},
    {"name": "Riverdale Institute of Science", "is_verified": True},
    {"name": "State Engineering College", "is_verified": True},
]


def seed_colleges() -> None:
    db = SessionLocal()
    try:
        existing_names = {name.lower() for (name,) in db.query(College.name).all()}

        added = 0
        for college in DEFAULT_COLLEGES:
            name_key = college["name"].strip()
            if not name_key or name_key.lower() in existing_names:
                continue
            db.add(College(**college))
            existing_names.add(name_key.lower())
            added += 1

        approved_requests = db.query(CollegeRequest).filter(
            CollegeRequest.status == CollegeRequestStatus.APPROVED
        ).all()

        requested_added = 0
        for request in approved_requests:
            name_key = request.requested_name.strip()
            if not name_key or name_key.lower() in existing_names:
                continue
            db.add(College(name=name_key, is_verified=True))
            existing_names.add(name_key.lower())
            requested_added += 1

        db.commit()
        print(f"Seeded {added} default colleges and {requested_added} approved requests.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_colleges()
