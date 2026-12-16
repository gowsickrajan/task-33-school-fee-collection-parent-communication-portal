# Client Proposal — Smart School Fee Collection & Parent Communication Portal

**Prepared For:** School Principal & Management Committee (CBSE School — 1,800 Students)  
**Prepared By:** Student Software Development Intern (Task 33 Submission)  
**Date:** December 2026  

> **Estimation Disclaimer:** All development budgets, monthly operating costs, and ROI projections below are **rough planning estimates** for an initial deployment and are explicitly separated from confirmed vendor quotes or client-verified accounting figures.

---

## 1. Executive Summary & Client Problem
With **1,800 students**, manual cash/cheque fee collection and class WhatsApp communication create severe bottlenecks: **22% of term fees arrive late**, office staff spend **~3 days per term** preparing receipts, long queues form on payment days, basic-phone parents miss WhatsApp circulars, and unconsented messaging risks non-compliance with India's **DPDP Act**.

## 2. Proposed Solution
Deploy the **Smart School Fee Collection & Parent Communication Portal**—a lightweight, mobile-responsive web platform featuring:
- Student-wise term fee tracking and role-based Admin Dashboard.
- Parent-friendly **UPI link & QR payment** workflow with strict confirmation validation (never marks paid without gateway confirmation).
- **Automatic PDF receipt generation** immediately upon confirmed payment.
- **Unpaid Fee Office Report** with overdue-day sorting and 1-click CSV/PDF export.
- **Same-Day Hybrid Parent Communication** (rich Web/App notice + **160-character SMS** for basic-phone parents) with delivery tracking.
- **Low-Bandwidth Lite Mode** (`/lite`, <12 KB) for basic mobile devices and **DPDP Act Parental Consent** logging.

## 3. Project Deliverables
1. Role-based Web Application (Admin Portal, Parent Self-Service Portal, Low-Bandwidth Lite View).
2. Relational SQL Database (`admin_users`, `students`, `parents`, `fee_structures`, `fee_assignments`, `payments`, `receipts`, `notifications`, `notification_deliveries`, `consent_records`, `audit_logs`).
3. UPI Payment Integration Layer (demonstrated via Sandbox UPI Demo; swappable to commercial NPCI/PSP gateway in production) + Automatic PDF Receipt Engine.
4. SMS & Notification Engine (demonstrated via Mock SMS Provider; ready for DLT-registered Indian SMS gateway integration).
5. Admin Training Guide, Database Backup Utility, Automated Test Suite, and DPDP Privacy Notice.

## 4. Implementation Timeline (6 Weeks)
| Phase | Duration | Key Activities |
| :--- | :--- | :--- |
| **Week 1–2: Setup & Data Migration** | 2 Weeks | Finalize CBSE fee structures, clean/import 1,800 student & guardian records, capture DPDP consent forms. |
| **Week 3: Gateway & DLT Integration** | 1 Week | Configure school bank/UPI merchant credentials and DLT-approved SMS templates for basic-phone delivery. |
| **Week 4: Pilot Testing** | 1 Week | Run parallel pilot with 2 classes (e.g., Classes IX–X) to verify UPI reconciliation, PDF receipts, and SMS delivery. |
| **Week 5: Staff Training & Rollout** | 1 Week | Train office clerks and class coordinators; share parent onboarding guide & `/lite` SMS instructions. |
| **Week 6: Go-Live & Term Monitoring** | 1 Week | Full school launch across all 1,800 students with daily KPI & SLA monitoring. |

## 5. Rough Cost Estimates (Estimated vs. Confirmed)
- **Confirmed Costs in This Internship Prototype:** **₹0** (Built using open-source stack: Python/FastAPI, SQLite, ReportLab, QRCode).
- **Rough One-Time Development & Setup Cost (Estimate):** **₹45,000 – ₹75,000** (covers production hardening, bank/UPI gateway onboarding, DLT SMS template registration, data migration, and staff training).
- **Estimated Monthly Operating Cost (Post-Launch):** **₹2,500 – ₹4,200 / month**, comprising:
  - Cloud VPS / Managed Hosting & Automated Backups (Estimate): ₹1,200 – ₹1,800/month
  - Transactional SMS Pack for ~24% basic-phone parents & fee alerts (Estimate, ~2,500–4,000 SMS/month @ ₹0.20–₹0.25/SMS): ₹600 – ₹1,000/month
  - Domain, SSL & Light Maintenance Support (Estimate): ₹700 – ₹1,400/month
  - *(UPI merchant MDR fees: currently ₹0 on standard UPI per NPCI guidelines, subject to PSP platform terms.)*

*Compared to the estimated **₹24,900/month** cost of manual operations (`problem.md`), the portal projects substantial net monthly savings once live.*

## 6. Risks & Mitigation
| Risk | Mitigation Strategy |
| :--- | :--- |
| **Basic-phone parents cannot open links** | Auto-route basic-phone profiles to concise ≤160-char ASCII SMS (`SMS_BASIC`) plus ultra-light `/lite` view. |
| **Payment gateway callback delays** | Keep payments strictly `PENDING` until verified confirmation; provide idempotent reconciliation and office counter fallback. |
| **DPDP Act data exposure** | Collect minimum student fields, store explicit guardian consent records, enforce bcrypt + RBAC + parameterized queries. |
| **Staff resistance to new software** | Retain familiar Cash/Cheque counter recording alongside UPI so transition is gradual and friction-free. |

## 7. Expected Benefits & Mandatory Success Targets

| Mandatory Target | Baseline (Current) | Target Outcome | How Success Will Be Measured |
| :--- | :--- | :--- | :--- |
| **1. Reduce Late Fee Payments** | **22.0%** of term fees paid late | **Below 8.0%** within 2 terms | Measured automatically in **Reports & Analytics → Late Payment Report** (`late_or_overdue_pct` = `(paid_late + currently_overdue) / total_assigned_students × 100`) and Dashboard KPI card across all 1,800 students. |
| **2. Same-Day Parent Notice Delivery** | Delayed / unverified WhatsApp groups | **100% Same-Day Notice Dispatch & Tracking** for every notice | Measured via **Notifications & Delivery Report** comparing `notifications.scheduled_date` vs. `notification_deliveries.delivered_at` (`is_same_day_sla` %) and per-channel delivery rate (`APP_WEB` + `SMS_BASIC`). |
