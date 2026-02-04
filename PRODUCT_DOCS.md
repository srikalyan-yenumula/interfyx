# Campus Interview Platform - Product Documentation

**Date:** February 4, 2026  
**Version:** 1.1  
**Status:** Production Ready

---

## 1. Product Overview

### Mission
The Campus Interview Platform is a community-driven web application that helps students learn from real interview experiences shared by peers and alumni. It makes placement preparation transparent, searchable, and safer by combining curated content with strong moderation and privacy controls.

### What the Product Does
* Provides a structured repository of interview experiences.
* Enables peer-to-peer discussion and mentorship.
* Allows verified college-based access and accountability.
* Supports moderation workflows and audit trails for safety.

### Primary Users
* **Students (Juniors/Seniors):** Read, share, and discuss interview experiences.
* **Alumni:** Contribute insights and guidance.
* **Admins:** Moderate content and handle safety, abuse, and data integrity.

---

## 2. Core Features

### Interview Experiences
* Structured entries including company, role, year, placement type, difficulty, result, and rounds.
* Supports anonymous posting to reduce social friction while keeping auditability.
* Engagement tools: views, upvotes, and saves.

### Comments and Discussions
* Threaded comments with one-level nesting.
* Reporting for abusive content.
* Optional comment disabling per post.

### Chat and Mentorship
* Request-based chat (accept/reject flow).
* Spam prevention with explicit user consent.
* Admin visibility for safety investigations.

### College Verification and Requests
* Users select a verified college during onboarding.
* If the college is missing, users can submit a request.
* Admins can approve, reject, or edit requested college names.

### Moderation and Safety
* Admin dashboard for reports, flagged content, users, chats, and experiences.
* Ability to suspend users, remove content, and resolve reports.
* Full audit logging of admin actions.

---

## 3. User Lifecycle

### Authentication
* Passwordless OTP login (email-based).
* JWT used for session access.

### Onboarding
* Required: name, branch, batch year, roll number, and college selection.
* Roll number is immutable post-onboarding for integrity.

### Roles
* **Student/Alumni:** Content creation and interaction.
* **Admin:** Moderation, audit access, and user management.

---

## 4. Feed, Search, and Discovery

### Sorting
* Latest
* Most Helpful (engagement-weighted)
* Most Viewed

### Filters
* Company
* Role
* Batch year
* Difficulty
* Result
* Same college filter

---

## 5. Moderation Workflow

### Reports
* Users can report experiences, comments, chats, or profiles.
* Admins can resolve or dismiss reports.

### Flagged Content
* Auto-flagging supports additional safety review.
* Admins can approve or remove.

### College Requests
* Admins can approve with name edits, reject, or manage college lists directly.

---

## 6. Privacy and Safety

### Anonymous Posting
* Publicly anonymous, internally traceable for moderation.

### Roll Number Protection
* Never exposed publicly.

### Admin Audit Log
* Every sensitive action is logged with admin ID, action type, target, and timestamp.

---

## 7. System Architecture

* **Backend:** FastAPI (Python)
* **Database:** PostgreSQL
* **Frontend:** Jinja2 templates + Tailwind CSS + Vanilla JS
* **ORM:** SQLAlchemy
* **Migrations:** Alembic

---

## 8. Database Highlights

Key tables:
* `users`
* `interview_experiences`
* `experience_rounds`
* `comments`
* `messages`
* `chat_requests`
* `reports`
* `admin_actions`
* `colleges`
* `college_requests`

---

## 9. Deployment and Operations

### Required Environment Variables
* `DATABASE_URL`
* `SECRET_KEY`
* `ADMIN_EMAIL`

### Setup Checklist
1. Run migrations: `alembic upgrade head`
2. Seed colleges: `python scripts/seed_colleges.py`
3. Verify admin access and moderation endpoints

---

## 10. Roadmap (Optional Enhancements)

* Multi-college tenancy
* Real-time chat via WebSockets
* Full-text search
* Analytics dashboard for placement trends
* Advanced verification badges
