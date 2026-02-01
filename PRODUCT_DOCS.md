# Campus Interview Platform - Product Documentation

**Date:** January 31, 2026  
**Version:** 1.0  
**Status:** Production Ready

---

## 1. Introduction

### Purpose
The Campus Interview Platform is a specialized community web application designed to democratize interview knowledge within the college campus. It bridges the gap between seniors who have cracked placements and juniors seeking guidance. By providing a structured, safe, and searchable repository of interview experiences, the platform aims to improve overall placement success rates.

### Target Users
*   **Students (Juniors/Seniors):** To read and share experiences, ask questions, and connect with peers.
*   **Alumni:** To give back to the community by sharing industry insights.
*   **College Administrators:** To moderate content and ensure campus safety.

### Key Principles
1.  **Privacy-First:** Students can share valid experiences anonymously without fear of judgment, while the system retains immutable identity trails for safety.
2.  **Campus Safety:** Strict validation of college identity ensures the platform remains exclusive and trusted.
3.  **Auditability:** Every privileged action (especially by admins) is logged to prevent abuse of power.

---

## 2. System Architecture

The platform follows a **Monolithic Architecture** designed for simplicity, ease of deployment, and data consistency.

### High-Level Components
*   **Backend:** FastAPI (Python) - High-performance async REST API.
*   **Database:** PostgreSQL - Relational data storage with strong consistency.
*   **Frontend:** Server-Side Rendering (SSR) with Jinja2 templates, styled with Tailwind CSS and enhanced with Vanilla JavaScript for interactivity.
*   **ORM:** SQLAlchemy - Database abstraction layer.
*   **Migrations:** Alembic - Database schema version control.

### Responsibilities
*   **Backend:** Handles business logic, authentication, database transactions, email dispatch (OTP), and API security.
*   **Frontend:** Renders responsive UI, handles client-side form validation, and manages dynamic interactions (API calls for upvotes, comments, chat).
*   **Data Flow:** Client requests $\rightarrow$ FastAPI Router $\rightarrow$ Service/Controller Logic $\rightarrow$ SQLAlchemy ORM $\rightarrow$ PostgreSQL.

---

## 3. Authentication & User Lifecycle

The platform uses a passwordless, OTP-based authentication system linked strictly to college email addresses.

### Authentication Flow
1.  **Request Login:** User enters their college email.
2.  **Validation:** System verifies the email format and domain.
3.  **OTP Generation:** A secure 6-digit OTP is generated, hashed, and stored in the DB with an expiration time (default: 10 minutes).
4.  **Delivery:** OTP is sent via email (background task).
5.  **Verification:** User submits OTP. If valid, the email is marked `verified`.
6.  **Token Issuance:** A JWT (JSON Web Token) is issued for session management.

### User Onboarding
Upon first login, users must complete a mandatory onboarding step to provide:
*   **Full Name**
*   **Branch & Batch Year**
*   **Roll Number:** A critical, unique identifier for the user on campus (e.g., "19B81A05K6"). This field is **immutable** after onboarding to prevent identity spoofing.

### College Domain Restriction
Access is strictly limited to users with a valid college email domain, ensuring the community remains exclusive to the campus.

---

## 4. User Roles & Permissions

The system implements Role-Based Access Control (RBAC) with two primary roles.

### 1. Normal User (Student/Alumni)
*   **View:** Can view all public experiences, comments, and profiles (subject to privacy settings).
*   **Create:** Can post interview experiences (public or anonymous) and comments.
*   **Interact:** Can upvote, save experiences, and chat (if request accepted).
*   **Restrictions:** Cannot access admin dashboard or view others' private data (Roll Number is never public).

### 2. Admin
*   **Assignment:** Dynamically assigned via environment variables (`ADMIN_EMAIL`) or database flags.
*   **Capabilities:**
    *   **Moderation:** Delete any experience, comment, or chat message.
    *   **User Management:** Suspend/Unsuspend users.
    *   **Oversight:** View full details of any user, including **private chat history** (for safety investigations).
    *   **Audit:** All sensitive actions are logged in the `admin_actions` table.

---

## 5. Interview Experience Module

The core value proposition of the platform.

### Structure
An experience consists of:
*   **Company & Role:** e.g., "Google - Software Engineer"
*   **Metadata:** Year, Placement Type (On/Off Campus), Difficulty (Easy/Medium/Hard), Result (Selected/Rejected).
*   **Rounds:** Detailed breakdown of each round (Aptitude, Coding, Technical, HR) with duration and focus areas.
*   **Tips:** Preparation strategy, common mistakes, and overall summary.

### Anonymous Posting
*   **Feature:** Users can toggle `is_anonymous` when posting.
*   **Behavior:** The UI hides the author's name, branch, and profile link.
*   **Backend:** The database *always* links the experience to the actual `user_id`, ensuring accountability if moderation is needed.

### Interaction
*   **Allow Comments:** Authors can enable/disable comments per post.
*   **Stats:** Tracks view counts (unique per user), upvotes, and saves.

---

## 6. Comment System

A threaded discussion board for deep engagement.

### Features
*   **Structure:** Supports 1-level nesting (Parent Comment $\rightarrow$ Replies). This mimics YouTube/Reddit style for readability.
*   **Visuals:** Connector lines visually group reply threads.
*   **Ordering:** Comments are sorted chronologically.
*   **Reporting:** Users can flag abusive comments for admin review.
*   **Thread Locking:** If an author disables comments on a post, the existing thread becomes read-only.

---

## 7. Chat & Messaging System

A permission-based direct messaging system designed to prevent spam.

### Request-Based Flow
1.  **Request:** User A sends a "Chat Request" to User B.
    *   *Anonymous Context:* If User A sends a request from an anonymous experience formatted by User B, the request maintains User A's anonymity until they choose to reveal it.
2.  **Pending:** User B sees a request. They can **Accept** or **Reject**.
3.  **Messaging:** Only after "Accept", both users can exchange messages.
4.  **Blind Chat:** Before acceptance, no messages can be exchanged.

### Safety Features
*   **Block/Mute:** Users can block others, preventing any future interaction.
*   **Admin Access:** Admins can view private chat logs. This is a deliberate safety feature to investigate harassment or malpractice claims. This action is **strictly audited**.

---

## 8. Feed, Search & Discovery

### Feed Ranking
The feed supports multiple sorting algorithms:
*   **Latest:** Chronological (default).
*   **Most Helpful:** Algo: `(Upvotes + Comments) DESC`.
*   **Most Viewed:** Popularity based on unique views.

### Filters
Users can filter experiences by:
*   **Company Name** (Search)
*   **Job Role**
*   **Batch Year**
*   **Difficulty Level**
*   **Result** (Selected/Rejected)

### Saved & "My" Experiences
*   **Saved:** Bookmarked experiences stored in `saved_experiences` table.
*   **My Experiences:** Dashboard for users to manage their own contributions.

---

## 9. Moderation & Safety

A robust suite of tools for maintaining community health.

### Reporting System
*   **Targets:** Users can report Experiences, Comments, Chats, or Profiles.
*   **Status:** Reports track status (`Pending`, `Resolved`, `Dismissed`).
*   **Auto-Flagging:** Keywords or patterns can trigger `is_flagged` on content automatically.

### Admin Dashboard
*   **Content Review:** Lists flagged content for approval/removal.
*   **User Oversight:** View detailed user profiles, history, and engagement.
*   **Suspension:** "Kill switch" to suspend a user's account, revoking login access immediately.

### Audit Logs
To police the police, every significant admin action is recorded in `admin_actions`:
*   *Who* (Admin ID)
*   *Did What* (Action Type: e.g., `VIEW_CHAT_HISTORY`, `SUSPEND_USER`)
*   *To Whom* (Target ID)
*   *When* (Timestamp)

---

## 10. Database Schema

### Key Tables
*   **`users`**: Stores profile, role, and auth tokens (hashed OTPs).
    *   *Privacy:* `roll_number` is unique but nullable (for alumni/special cases).
*   **`interview_experiences`**: Main content table.
    *   *Indexes:* `(company_name, job_role)`, `user_id`, `created_at`.
*   **`experience_rounds`**: One-to-many relation with experiences.
*   **`comments`**: Self-referential table for threading (`parent_id`).
*   **`messages`**: Stores chat content.
    *   *Indexes:* `(sender_id, created_at)`, `(sender_id, receiver_id)`.
*   **`chat_requests`**: Manages the handshake for messaging permissions.
*   **`admin_actions`**: Immutable audit log.

### Relationships
*   `User` (1) $\leftrightarrow$ (N) `InterviewExperience`
*   `User` (1) $\leftrightarrow$ (N) `Comment`
*   `InterviewExperience` (1) $\leftrightarrow$ (N) `ExperienceRound`

---

## 11. Security & Privacy Design

### Anonymous Identity Protection
*   **UI Layer:** The API actively strips author data from responses when `is_anonymous=True`.
*   **Data Layer:** The DB maintains the link for moderation, but it is never exposed to public endpoints.

### Roll Number Privacy
*   **Visibility:** Roll numbers are **never** displayed on public profiles or experiences. They are strictly for administrative identification and uniqueness enforcement.

### Admin Guidelines
*   **Trust but Verify:** Admin access is powerful (viewing private chats). The system relies on the **Audit Log** to deter and detect curiosity-driven snooping.

---

## 12. Mobile & UX Design Philosophy

### Mobile-First
*   **Response Design:** Tailwind's utility classes ensure the UI adapts from mobile (320px) to large desktops.
*   **Touch Targets:** Buttons and interactive elements are sized for touch execution.

### UX Decisions
*   **Feed Optimization:** Compact cards on mobile, expanded details on desktop.
*   **Chat:** Full-screen chat interface on mobile to maximize readability.
*   **Dark Mode:** Native support for system theme preference, reducing eye strain for late-night reading.

---

## 13. Production Readiness

### Deployment Checklist
1.  **Database Migration:** Run `alembic upgrade head` before starting the app.
2.  **Environment Variables:** Ensure `DATABASE_URL`, `SECRET_KEY`, and `ADMIN_EMAIL` are securely set.
3.  **HTTPS:** Mandatory for production to secure JWTs and OTPs.

### Optimization
*   **Indexes:** Critical paths (Feed sort, Chat history) are indexed.
*   **Pagination:** All list endpoints (`/experiences`, `/users`, `/comments`) are paginated to prevent payload bloat.

### Technical Debt / Limitations
*   **Search:** Currently uses SQL `ILIKE`. For high scale (>100k rows), migrate to Full-Text Search (Elasticsearch or Postgres `TSVECTOR`).
*   **Notifications:** Currently polling-based or simple triggers. WebSocket integration recommended for real-time alerts.

---

## 14. Future Enhancements

*   **Multi-College Support:** Isolate data by `college_domain` to serve multiple campuses from one instance.
*   **Real-Time Chat:** WebSocket implementation for instant messaging.
*   **Analytics Dashboard:** Visual graphs for placement trends (e.g., "Companies hiring the most this year").
*   **Verification Badges:** "Verified Planned" badge via automated email parsing or alumni confirmation.
