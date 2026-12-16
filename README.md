# Smart School Fee Collection & Parent Communication Portal

A full-stack school fee management, sandbox UPI collection, automatic PDF receipt, and hybrid parent communication portal built for **Internship Task 33** (modeled around a 1,800-student CBSE school).

> **Important Demonstration Disclaimers**
> - **Synthetic Sample Data:** All 1,800 student records, parent contacts (`+919000XXXXXX`), and fee transactions are **synthetically generated** by `database/seed.py`. Never upload real children's personal data into this demo.
> - **Sandbox Payment & Mock SMS:** UPI payment links, QR codes, and parent SMS/push deliveries use clearly labelled **Sandbox Demo** and **Mock Provider** mechanisms (`SANDBOX_DEMO`, `MOCK_SMS_GATEWAY`). No live bank transfers or real carrier SMS messages are triggered.
> - **Privacy Design (DPDP Act):** The portal incorporates parental consent tracking and data minimization aligned with India's DPDP Act principles, but **is not a formal legal compliance certification**.

---

## Problem Statement

A CBSE school with **1,800 students** relies on cash/cheque office collection, an outdated desktop billing tool, and informal class WhatsApp groups. This causes:
- **22% late term fee payments** and long office queues on due dates.
- **~3 days per term** spent manually preparing fee receipts and reconciling cash/cheques.
- **Delayed parent communication** for homework, exams, and school events—especially excluding **basic-phone parents** who do not use WhatsApp.
- Absence of auditable parental consent records required under the DPDP Act.

See [`problem.md`](problem.md) for the transparent operational cost breakdown and [`proposal.md`](proposal.md) for the client proposal and target KPIs (<8% late payments, same-day notice delivery).

---

## Key Features

- **Role-Based Admin Authentication (`backend/routes/auth.py`):** Bcrypt password hashing, HMAC-signed HTTP-only session cookies backed by DB session expiry, logout invalidation, and 3 roles (`super_admin`, `accounts_officer`, `teacher_coordinator`).
- **Executive Admin Dashboard:** Live KPIs for **1,800 students**, total collections, pending dues, paid/unpaid breakdown, late payment %, recent transactions, notification delivery rate, and offline-ready SVG charts.
- **Student Management:** Add, edit, search, filter (Class I–XII, Section, Fee Status), paginate, and soft-deactivate records while preserving financial audit history.
- **Fee Management:** Configure CBSE term fee structures, bulk-assign fees with duplicate prevention, track student-wise dues/deadlines, and record Cash/Cheque/Bank counter payments.
- **Sandbox UPI Link & QR Payment Flow:** Generates student-specific `upi://pay?...` intent links and QR code PNGs. Strictly enforces a `PENDING` → explicit confirmation (`SUCCESS` / `FAILED` / `CANCELLED`) state machine so fees are never marked paid without confirmation.
- **Automatic PDF Receipt Generation:** Automatically issues unique receipt numbers (`RCPT-2026-XXXXXX`) and downloadable **ReportLab PDF receipts** upon payment confirmation.
- **Parent Communication & Basic-Phone SMS:** Sends Fee Reminders, Payment Confirmations, Homework, Exam, and Event notices with auto-formatted **≤160-character SMS** previews, hybrid App/SMS routing, same-day SLA tracking, and per-recipient delivery logs.
- **Unpaid Fee Office Report:** Search, filter by class/status, sort by days overdue or pending amount, and export to **CSV** or **PDF**.
- **7 Management Analytics Reports:** Daily collection, Term collection, Outstanding by class group, Late payment analysis, Class-wise collection, Payment method breakdown, and Notification delivery report.
- **Parent Self-Service & Low-Bandwidth Lite Mode:** Dedicated Parent Portal (Student ID + last 4 mobile digits) and an ultra-lightweight `<12 KB` `/lite` interface for basic mobile devices.
- **DPDP Act Privacy & Security:** Guardian consent registry (`FEE_PROCESSING`, `PARENT_COMMUNICATION`, `DIGITAL_RECEIPTS`), input validation, parameterized SQL queries, XSS escaping, and audit logging.

---

## Technology Stack

- **Backend:** Python 3.14, FastAPI, Uvicorn, Pydantic v2
- **Security & Auth:** `bcrypt`, `itsdangerous`, `python-dotenv`
- **PDF & QR Generation:** `reportlab`, `qrcode`, `pillow`
- **Database:** SQLite 3 (12 normalized relational tables with foreign keys & indexes)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, inline SVG charts
- **Testing:** `pytest`, `httpx` (FastAPI `TestClient`)

---

## Folder Structure

```text
Task 33/
└── client-school-fees/
    ├── backend/
    │   ├── main.py                  # FastAPI app, static hosting, safe error handling
    │   ├── config.py                # Environment configuration loader
    │   ├── schemas.py               # Pydantic input validation models
    │   ├── security.py              # Bcrypt, signed DB sessions, RBAC, sanitization
    │   ├── routes/                  # auth, dashboard, students, fees, payments,
    │   │                            # notifications, reports, parent_portal, privacy
    │   └── services/                # upi_service.py, receipt_service.py, notification_service.py
    ├── database/
    │   ├── schema.sql               # 12-table relational schema + indexes
    │   ├── db.py                    # SQLite connection & transaction helper
    │   ├── seed.py                  # Deterministic 1,800-student synthetic seeder
    │   └── backup.py                # Online SQLite backup utility
    ├── frontend/
    │   ├── index.html               # Admin Portal & Parent Self-Service Portal
    │   ├── lite.html                # <12 KB Basic-Phone / 2G Lite Portal (/lite)
    │   ├── css/styles.css           # Responsive styles (desktop, tablet, mobile)
    │   └── js/app.js                # SPA logic, SVG charts, XSS-safe rendering
    ├── tests/
    │   ├── conftest.py              # Isolated test DB fixture
    │   └── test_portal.py           # 15 automated API, DB, PDF & security tests
    ├── screenshots/                 # Live UI screenshots (01–08)
    ├── docs/
    │   ├── architecture_and_database.md
    │   └── testing_report.md
    ├── demo/
    │   ├── demo_script.md
    │   └── recording_checklist.md
    ├── problem.md
    ├── proposal.md
    ├── linkedin_post.md
    ├── requirements.txt
    ├── .env.example
    └── .gitignore
```

---

## Installation & Setup

### 1. Prerequisites
- Python 3.11+ (verified on Python 3.14.3)
- `pip`

### 2. Install Dependencies
```bash
cd "Task 33/client-school-fees"
pip install -r requirements.txt
```

### 3. Environment Setup
Copy `.env.example` to `.env` (optional for local development; safe dev defaults apply if omitted):
```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

### 4. Initialize & Seed Database (1,800 Synthetic Students)
```bash
python database/seed.py
```
Expected output:
```text
Database seeded successfully: {'students': 1800, 'parents': 1680, 'payments': 3168, 'notifications': 4}
```

### 5. Run the Application
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Open in your browser:
- **Main Portal (Admin + Parent Portal):** http://127.0.0.1:8000/
- **Basic-Phone / Low-Bandwidth Lite Portal:** http://127.0.0.1:8000/lite
- **API Documentation (Swagger UI):** http://127.0.0.1:8000/docs

---

## Demo Login Credentials

### Staff / Admin Accounts (for Demonstration Only)
| Role | Username | Demo Password | Access Scope |
| :--- | :--- | :--- | :--- |
| **Principal (`super_admin`)** | `admin` | `AdminDemo@2026` | Full access to all modules, fees, students, privacy & audit |
| **Fee Officer (`accounts_officer`)** | `accounts` | `AccountsDemo@2026` | Student CRUD, fee structures, payments, receipts, unpaid reports |
| **Academic Coordinator (`teacher_coordinator`)** | `coordinator` | `TeacherDemo@2026` | View students/reports & send homework/exam/event notices (fee writes blocked) |

*(Override passwords at seed time via `DEMO_ADMIN_PASSWORD`, `DEMO_ACCOUNTS_PASSWORD`, `DEMO_TEACHER_PASSWORD` in `.env`.)*

### Parent Self-Service Portal Demo Lookups
- **Overdue Sample Student:** Student ID `CBSE-2026-0080` | Last 4 Mobile Digits: `0080`
- **Paid Sample Student:** Student ID `CBSE-2026-0001` | Last 4 Mobile Digits: `0001`

---

## How to Test Each Module

1. **Automated Test Suite (`pytest`):**
   ```bash
   pytest -v
   ```
   Runs 15 tests (`TC01`–`TC15`) covering login/logout, RBAC, 1,800-student dashboard KPIs, student CRUD, fee assignment deduplication, UPI pending/failure/success state machine, PDF receipt output, CSV/PDF unpaid report exports, SMS formatting, parent portal lookup, SQL injection safety, and responsive/lite checks.
2. **Manual UI Walkthrough:**
   - Sign in as `admin` → verify 1,800 students on Dashboard.
   - Open **Student Management** → add or edit a student.
   - Open **Fee & UPI Management** → click **UPI Demo** on an overdue student → generate QR (`PENDING`) → click **Confirm Payment Success** → click **Download PDF Receipt**.
   - Open **Unpaid Fee Report** → filter by Class X and export CSV/PDF.
   - Open **Parent Communication** → type a message to inspect the live 160-char SMS preview → dispatch and inspect **Delivery Log**.
   - Open **Parent Fee & Notice Portal** (or `/lite`) → enter `CBSE-2026-0080` / `0080`.

---

## Screenshots

| Admin Login & Portal Entry | Admin Dashboard (1,800 Students) |
| :---: | :---: |
| ![Login Screen](screenshots/01_login_screen.png) | ![Admin Dashboard](screenshots/02_admin_dashboard.png) |

| Student Management | Sandbox UPI QR Payment (`PENDING`) |
| :---: | :---: |
| ![Student Management](screenshots/03_student_management.png) | ![UPI Payment Demo](screenshots/04_fee_upi_payment.png) |

| Automatic Digital Receipt | Unpaid Fee Office Report |
| :---: | :---: |
| ![Generated Receipt](screenshots/05_generated_receipt.png) | ![Unpaid Fee Report](screenshots/06_unpaid_fee_report.png) |

| Parent Communication & SMS Preview | Parent Portal (Mobile Responsive) |
| :---: | :---: |
| ![Parent Communication](screenshots/07_parent_communication.png) | ![Parent Portal Mobile](screenshots/08_parent_portal_mobile.png) |

---

## Known Limitations
1. **Sandbox Payment Gateway:** Uses a simulated UPI confirmation workflow rather than live NPCI/Razorpay/Cashfree webhooks.
2. **Mock SMS Provider:** Dispatches and logs formatted ≤160-character SMS payloads locally without calling a live telecom DLT SMS gateway.
3. **SQLite Concurrency:** Suitable for a single-school deployment (1,800 students); multi-branch scaling would benefit from PostgreSQL.
4. **Demo Video:** A 2-minute script and recording checklist are provided in `demo/`, while the video file itself has not been pre-recorded.

---

## Security & Privacy Notes
- All database queries use parameterized SQL (`?` placeholders).
- Passwords use salted `bcrypt` hashes; session tokens are signed and validated server-side.
- Parent lookup masks phone numbers (`+9190****80`) and restricts visibility to a single verified student.
- This project uses synthetic sample data and is **not** a legal DPDP compliance certification.
