# LinkedIn Post — Internship Task 33

I recently completed my Internship Task 33 project: **Smart School Fee Collection & Parent Communication Portal**, designed for a 1,800-student CBSE school transitioning away from manual office workflows.

### The Real-World Problem
Many mid-to-large schools still collect fees via cash and cheques at the office counter while relying on informal class WhatsApp groups for parent updates. At 1,800 students, this leads to long payment-day queues, ~22% late term fee payments, roughly 3 days per term spent manually preparing receipts, and missed updates for parents who use basic mobile phones without smartphones.

### What I Built
As an end-to-end student developer project, I designed and built a full-stack web application featuring:
- **Role-Based Admin Dashboard** tracking 1,800 synthetic student records, term collections, pending dues, late payment percentages, and interactive class-wise & payment-method SVG charts.
- **Student & Term Fee Management** with search, class/section filtering, duplicate-safe bulk fee assignment, and Cash/Cheque counter recording.
- **Sandbox UPI Payment & QR Flow** that generates student-specific UPI deep links and QR codes while strictly keeping payments `PENDING` until explicit confirmation—never marking fees paid prematurely.
- **Automatic PDF Receipt Generation** using ReportLab immediately upon confirmed payment.
- **Unpaid Fee Office Report** with overdue-day sorting and one-click CSV & PDF exports.
- **Hybrid Parent Communication Engine** that auto-formats ≤160-character SMS alerts for basic-phone parents alongside rich portal notices, plus per-recipient delivery tracking (demonstrated with a safe mock SMS provider) and a `<12 KB` Low-Bandwidth Lite view (`/lite`).
- **Privacy-Conscious Design (DPDP Act)** featuring guardian consent tracking per purpose, data minimization, bcrypt password hashing, RBAC, and parameterized SQL queries.

### Tech Stack Used
- **Backend:** Python 3.14, FastAPI, Pydantic, bcrypt, itsdangerous, ReportLab, qrcode
- **Database:** SQLite 3 (normalized 12-table relational schema with foreign keys and indexes)
- **Frontend:** Responsive HTML5, CSS3, Vanilla JavaScript, inline SVG data visualizations
- **Testing & Verification:** Pytest (15 automated test cases) + live headless browser screenshot verification

### Key Takeaways
Building this taught me how critical **idempotency and confirmation state machines** are in fee software (never trusting a payment initiation as a completed payment), how to design inclusive interfaces for low-bandwidth and basic-phone users, and how to translate regulatory principles like India's DPDP Act into concrete database tables (`consent_records`) rather than afterthoughts.

*(Note: This is an educational internship project running locally with synthetically generated sample data, a sandbox UPI demo flow, and a mock SMS provider—not deployed to a live school or connected to real banking/UPI networks.)*

GitHub Repository: https://github.com/dharinendra2005/task-33-smart-school-fee-portal

#Python #FastAPI #FullStackDevelopment #EdTech #SQLite #SoftwareEngineering #WebDevelopment #UIUX #InternshipProject #DPDPAct #DigitalPayments #CleanCode
