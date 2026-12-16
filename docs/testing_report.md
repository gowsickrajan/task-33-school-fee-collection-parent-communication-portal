# Automated & UI Verification Testing Report

**Project:** Smart School Fee Collection & Parent Communication Portal  
**Test Framework:** `pytest` 9.2.0 + FastAPI `TestClient` + Isolated Seeded SQLite Database (1,800 synthetic students)  
**Browser Verification:** Headless Microsoft Edge via Chrome DevTools Protocol (Desktop `1440×900` & Mobile `390×844`)

---

## 1. Automated Backend & Integration Test Matrix (`pytest -v`)

Executed command: `pytest -v`  
Observed outcome: **15 passed, 0 failed** in **7.01s**.

| Test ID | Test Description | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **TC01** | Health check & static pages (`/api/health`, `/`, `/lite`) | HTTP 200; JSON health status + HTML portal & Lite view served | Returned 200 OK with `SANDBOX_DEMO` indicator and HTML payloads | **PASS** |
| **TC02** | Invalid login & unauthenticated API guard | Invalid credentials return 401; protected `/api/dashboard/summary` rejects unauthenticated calls (401) | Returned 401 on wrong password and 401 without session cookie | **PASS** |
| **TC03** | Valid admin login, session persistence & logout | Login sets signed session; `/api/auth/me` returns profile; logout invalidates session (401 afterwards) | Login succeeded (`super_admin`), `/me` returned `admin`, post-logout returned 401 | **PASS** |
| **TC04** | Dashboard KPIs for 1,800 students | `total_students == 1800`, paid + unpaid == 1800, 12 class-wise buckets, 8 recent txns | All KPIs and chart datasets matched 1,800-student seeded database | **PASS** |
| **TC05** | RBAC enforcement (`teacher_coordinator`) | Coordinator denied `POST /api/students` (403 Forbidden) | Returned HTTP 403 Forbidden for restricted write endpoint | **PASS** |
| **TC06** | Student CRUD, duplicate roll guard & deactivation | Create assigns fee & 3 DPDP consents; duplicate roll returns 409; edit & soft deactivate succeed | Student created, duplicate roll blocked (409), edited, soft-deactivated (`is_active=0`) | **PASS** |
| **TC07** | Fee structure creation & duplicate-safe assignment | Create Term 3 structure; bulk assign to Class I assigns 150; re-run skips 150 duplicates | Assigned 150 on first call, skipped 150 duplicates on second call | **PASS** |
| **TC08** | UPI demo payment, failure simulation, confirmation & PDF receipt | Over-amount rejected (400); initiate stays `PENDING` with QR PNG; `FAILED` leaves dues unpaid; `SUCCESS` settles dues, generates unique receipt, blocks double-confirm (409), serves valid `%PDF` | All state transitions, QR PNG, receipt creation, 409 idempotency guard, and `%PDF` export verified | **PASS** |
| **TC09** | Unpaid fee report filters, sorting & CSV/PDF export | Filter by class, sort by `days_overdue`, export valid CSV and `%PDF` report | Returned filtered rows, valid CSV header, and valid `%PDF` binary | **PASS** |
| **TC10** | Notification SMS formatting & delivery tracking | SMS preview ≤160 chars; hybrid dispatch logs both `APP_WEB` and `SMS_BASIC` deliveries | Dispatched Class X exam alert; `sms_preview` ≤160 chars; delivery log count matched | **PASS** |
| **TC11** | Parent portal lookup & DPDP consent update | Wrong phone last-4 rejected (401); valid lookup masks phone (`****`) and updates consent | Rejected invalid last-4 (401), returned masked phone, updated consent record | **PASS** |
| **TC12** | All 7 analytics reports & DPDP governance endpoint | Returns all 7 analytics report sections and privacy disclaimer | All 7 analytics keys populated; DPDP non-certification disclaimer present | **PASS** |
| **TC13** | Input validation & SQL injection protection | Invalid mobile rejected (422); SQL injection string in search safely neutralized (`students` intact) | Returned 422 on bad mobile; SQLi search returned 0 rows with 1,800+ rows intact | **PASS** |
| **TC14** | Office counter Cash payment & receipt lookup | `POST /api/payments/counter` records Cash payment and issues retrievable receipt | Returned 201 Created with unique receipt accessible via `/api/receipts/{no}` | **PASS** |
| **TC15** | Responsive CSS breakpoints & low-bandwidth Lite mode size | Responsive `@media` breakpoints present; `/lite` HTML under 12 KB | Verified `960px`/`600px` CSS rules and `/lite` payload size < 12,288 bytes | **PASS** |

---

## 2. Live Browser & UI Flow Verification

Executed via headless Microsoft Edge (CDP) against live Uvicorn server (`http://127.0.0.1:8000`):
- Verified Login screen rendering & demo credential autofill (`01_login_screen.png`).
- Verified Dashboard 1,800-student KPI cards, SVG class-wise chart, and payment method bars (`02_admin_dashboard.png`).
- Verified Student Directory pagination & search (`03_student_management.png`).
- Verified live UPI Demo modal QR rendering & `PENDING` status (`04_fee_upi_payment.png`), followed by Sandbox confirmation generating `RCPT-2026-003169` (`05_generated_receipt.png`).
- Verified Unpaid Fee Office Report (`06_unpaid_fee_report.png`) and Parent Communication with live 142/160-char SMS preview and auto-dispatched payment confirmation log (`07_parent_communication.png`).
- Verified Mobile Viewport (`390×844`) layout on the Parent Self-Service Portal (`08_parent_portal_mobile.png`).
