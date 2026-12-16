# 2-Minute Video Demo Script — Smart School Fee Collection & Parent Communication Portal

**Target Duration:** 2 minutes (120 seconds)  
**Environment:** Local FastAPI + SQLite Portal (`http://127.0.0.1:8000`) seeded with 1,800 synthetic CBSE students.  
**Disclaimer to State Clearly:** Uses synthetic sample records, a Sandbox UPI Demo payment flow, and a Mock SMS provider for internship evaluation.

---

## Scene 1: Problem & Secure Login (0:00 – 0:20)
- **Visual:** Show `01_login_screen.png` / Login page (`http://127.0.0.1:8000`).
- **Narration:**
  > "CBSE schools with 1,800 students often struggle with cash/cheque queues, 22% late term fee payments, 3 days per term spent preparing manual receipts, and unreliable class WhatsApp groups. I built the Smart School Fee Collection & Parent Communication Portal to solve this. Let's sign in as the Principal using role-based authentication backed by bcrypt password hashing and server-validated sessions."
- **Action:** Click **Principal (Full)** autofill button and click **Sign In to School Portal**.

## Scene 2: Admin Dashboard & 1,800-Student Telemetry (0:20 – 0:40)
- **Visual:** Admin Dashboard (`02_admin_dashboard.png`).
- **Narration:**
  > "The dashboard immediately tracks all 1,800 active students across Classes I to XII, showing total fee collection, pending fees, paid vs. unpaid student counts, late payment percentage, class-wise collection charts, payment method breakdown, and same-day parent notice delivery metrics."

## Scene 3: Student Directory & Fee Dues (0:40 – 0:55)
- **Visual:** Click **Student Management** (`03_student_management.png`), search or filter by Class, then click **Fee & UPI Management**.
- **Narration:**
  > "Staff can add, edit, or deactivate student records with DPDP Act parental consent tracking and preferred communication channel—Smartphone App/Web or Basic-Phone SMS. Under Fee Management, we can filter student-wise dues and launch a payment."

## Scene 4: Sandbox UPI QR & Automatic PDF Receipt (0:55 – 1:25)
- **Visual:** Click **UPI Demo**, generate student-specific UPI link & QR code (`04_fee_upi_payment.png`), then click **Confirm Payment Success** (`05_generated_receipt.png`) and click **Download PDF Receipt**.
- **Narration:**
  > "Generating a UPI link creates a QR code and keeps the payment strictly PENDING until gateway confirmation—never marking fees paid prematurely. Once confirmed in the sandbox gateway, the portal updates the student's dues, logs a unique receipt number, sends an automatic payment confirmation notice, and produces a downloadable PDF receipt instantly."

## Scene 5: Unpaid Office Report & Same-Day Parent Notices (1:25 – 1:45)
- **Visual:** Open **Unpaid Fee Report** (`06_unpaid_fee_report.png`), highlight CSV/PDF export, then open **Parent Communication** (`07_parent_communication.png`).
- **Narration:**
  > "The office can filter overdue accounts by days overdue and export CSV or PDF reports in one click. Under Parent Communication, every notice is auto-formatted into a 160-character SMS for basic-phone parents alongside rich portal alerts, with full per-parent delivery tracking."

## Scene 6: Parent Portal, Mobile & Basic-Phone Lite View (1:45 – 2:00)
- **Visual:** Open **Parent Fee & Notice Portal** (`08_parent_portal_mobile.png`) and briefly show `/lite` Basic-Phone Lite Mode.
- **Narration:**
  > "Parents can also look up dues securely with their Student ID and last 4 mobile digits, pay via UPI, download receipts, manage DPDP consent, or use the under-12KB Lite view on basic devices. Thank you for watching!"
