# Campus Interview Platform (MVP)

A platform for college students to share and discover interview experiences, built with FastAPI, PostgreSQL, and Tailwind CSS.

## Features

- **Authentication**: OTP-based login (College Email only).
- **Interview Experiences**: Share detailed experiences with round-wise descriptions.
- **Feed**: Sortable and filterable feed of experiences.
- **Engagement**: Upvote and comment system with nested replies.
- **Chat**: 1-to-1 messaging with direct polling.
- **Moderation**: Admin dashboard to review flagged content and reports.

## Prerequisites

- Python 3.11+
- PostgreSQL 15+

## Setup Instructions

1. **Clone the repository**
   ```bash
   cd c:\college\campus-interview-platform
   ```

2. **Create Virtual Environment**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configuration**
   - Copy `.env.example` to `.env`
   - Update `DATABASE_URL` in `.env` with your PostgreSQL credentials.
   - Example: `postgresql://postgres:yourpassword@localhost:5432/campus_interview_db`

5. **Initialize Database**
   Ensure your PostgreSQL server is running and the database exists.
   ```bash
   # Create initial migration
   alembic revision --autogenerate -m "Initial migration"
   
   # Apply migration
   alembic upgrade head
   ```

6. **Run the Application**
   ```bash
   uvicorn app.main:app --reload
   ```

7. **Access the App**
   Open http://localhost:8000 in your browser.

## Security & Hardening (v1.0)
- **Environment config enforced**: Application will not start without required secrets in `.env`.
- **Database Integrity**: Unique constraints on upvotes prevent duplication; cascades used for cleanup.
- **Safety**: Automated keyword flagging system for confidential content.
- **Async Emails**: OTP emails are sent via background tasks for performance.

## Known Limitations
- **Chat**: Implemented via REST polling (not WebSockets) for MVP simplicity. Real-time updates may have slight latency.
- **Notifications**: No central notification center is implemented in this version.
- **Hardcoded Domain**: Validates against `college.edu` configured in `.env`.
- **Frontend**: Tailwind CSS is loaded via CDN; production deployment should bundle CSS.

## Admin Setup

To create an admin user:
1. Register/Login normally via the UI.
2. Manually update the database row for your user:
   ```sql
   UPDATE users SET is_admin = true WHERE email = 'your-email@college.edu';
   ```

## Development Notes

- **OTP**: In development mode (`SMTP_PASSWORD` not set), OTP codes are logged to the console/terminal.
- **Rate Limiting**: Login OTP requests are limited to 5 per hour per user.
- **Testing**: Run `pytest tests/test_critical_paths.py` to verify core flows.

