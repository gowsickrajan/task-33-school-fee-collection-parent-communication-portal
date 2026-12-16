# Architecture, Database Design, Privacy & Backup Guide

## 1. System Architecture
The application follows a clean three-tier architecture designed for low-bandwidth reliability and easy local/cloud deployment:
- **Presentation Layer (`frontend/`):** Responsive HTML5/CSS3/Vanilla JS application with inline SVG charts (zero external CDN blocking) plus an ultra-lightweight `/lite` portal (<12 KB) for basic devices.
- **API & Business Logic Layer (`backend/`):** FastAPI REST services organized into dedicated route modules (`auth`, `dashboard`, `students`, `fees`, `payments`, `notifications`, `reports`, `parent_portal`, `privacy`) and domain services (`upi_service`, `receipt_service`, `notification_service`).
- **Persistence Layer (`database/`):** SQLite 3 relational database with `PRAGMA foreign_keys = ON` and WAL mode enabled, supporting 1,800+ student records and thousands of payment/delivery logs seamlessly.

---

## 2. Relational Database Schema Overview (12 Tables)

| Table | Primary Key | Key Relationships (Foreign Keys) | Purpose |
| :--- | :--- | :--- | :--- |
| `admin_users` | `id` | — | Staff accounts (`super_admin`, `accounts_officer`, `teacher_coordinator`) with bcrypt hashes. |
| `sessions` | `session_token` | `admin_user_id → admin_users.id` | Server-validated signed login sessions with expiry & instant logout invalidation. |
| `parents` | `id` | — | Guardian contact details, `device_type` (`SMARTPHONE`/`BASIC_PHONE`), `preferred_channel` (`APP_WEB`/`SMS`). |
| `students` | `id` | `parent_id → parents.id` | Minimal student identity (`student_code`, `full_name`, `class_name`, `section`, `roll_number`). |
| `consent_records` | `id` | `parent_id → parents.id`, `student_id → students.id` | DPDP Act consent flags per purpose (`FEE_PROCESSING`, `PARENT_COMMUNICATION`, `DIGITAL_RECEIPTS`). |
| `fee_structures` | `id` | — | Term-wise fee configuration per CBSE class group (`Primary`, `Middle`, `Secondary`, `Senior Secondary`). |
| `fee_assignments` | `id` | `student_id → students.id`, `fee_structure_id → fee_structures.id` | Student-wise fee dues, discounts, late fees, paid/pending totals, and status (`UNIQUE(student_id, fee_structure_id)`). |
| `payments` | `id` | `fee_assignment_id → fee_assignments.id`, `student_id → students.id` | Sandbox UPI & counter payment records (`PENDING` → `SUCCESS`/`FAILED`/`CANCELLED`). |
| `receipts` | `id` | `payment_id → payments.id` (`UNIQUE`), `student_id`, `fee_assignment_id` | Official unique receipt numbers (`RCPT-2026-XXXXXX`) generated strictly after confirmed payment. |
| `notifications` | `id` | — | School notices (Fee Reminder, Homework, Exam, Event) with full body and ≤160-char `sms_body`. |
| `notification_deliveries` | `id` | `notification_id`, `parent_id`, `student_id` | Per-recipient delivery log (`APP_WEB` vs `SMS_BASIC`) and status (`DELIVERED`, `READ`, `FAILED`). |
| `audit_logs` | `id` | — | Security and administrative action trail. |

---

## 3. Data Privacy & Security (DPDP Act Alignment)
- **Parental Consent Tracking:** Consent is recorded per student and per processing purpose in `consent_records`. Guardians can grant or withdraw communication consent directly in the Parent Portal.
- **Data Minimization:** Only essential academic/billing fields are collected (no government IDs, biometric data, or unnecessary sensitive attributes).
- **Authentication & RBAC:** Passwords are salted and hashed using `bcrypt`; sessions use `itsdangerous` HMAC signatures backed by database expiration checks; `teacher_coordinator` cannot alter fees or delete students.
- **SQL Injection & XSS Protection:** Every database query uses parameterized `?` bindings; all dynamic strings rendered in the browser are escaped via `esc()`.
- **Demo Disclaimer:** This implementation demonstrates privacy-conscious engineering principles relevant to India's DPDP Act using synthetic sample data. **It is not a formal legal compliance certification.**

---

## 4. Database Backup & Recovery Guidance
A built-in online SQLite backup utility is provided at `database/backup.py` using SQLite's native consistent backup API (safe even while the server is running).

### Create a Backup
```bash
python database/backup.py
```
This writes a timestamped snapshot to `database/backups/school_portal_backup_YYYYMMDD_HHMMSS.db` (excluded from Git via `.gitignore`).

### Restore from Backup
1. Stop the running FastAPI/Uvicorn server.
2. Copy the chosen backup file over `database/school_portal.db`.
3. Restart the server and run `GET /api/health` and `pytest` to verify integrity.
