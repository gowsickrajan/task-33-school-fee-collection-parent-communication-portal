"""Synthetic sample data seeder for 1,800 CBSE students.

Generates realistic, non-real demonstration records for:
- 3 role-based admin accounts
- 1,680 synthetic parent/guardian profiles (including sibling households)
- 1,800 synthetic students across Classes I-XII, Sections A-C (50 per section)
- DPDP Act consent records for every student
- Term 1 & Term 2 CBSE fee structures and assignments
- Confirmed payments, automatic receipts, and sandbox transactions
- School notifications and multi-channel delivery logs (App/Web + Basic-Phone SMS)

DISCLAIMER: All names, phone numbers (+919000XXXXXX), and transactions are
synthetically generated for demonstration only. Never use real children's data.
"""

from __future__ import annotations

import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import bcrypt

# Ensure project root is importable when executed directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import get_db_path, init_schema, db_session  # noqa: E402

CLASSES = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
SECTIONS = ["A", "B", "C"]  # 12 classes * 3 sections * 50 students = 1,800 students

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Shaurya", "Atharv", "Ananya", "Diya", "Aadhya", "Saanvi",
    "Myra", "Pari", "Anika", "Navya", "Ira", "Kavya", "Prisha", "Riya",
    "Rohan", "Kabir", "Dev", "Karan", "Nikhil", "Siddharth", "Tanvi", "Sneha",
    "Meera", "Pooja", "Neha", "Aryan", "Om", "Harsh", "Yash", "Nandini",
]

GUARDIAN_FIRST = [
    "Rajesh", "Suresh", "Anil", "Ramesh", "Vikram", "Manoj", "Sanjay", "Deepak",
    "Prakash", "Ashok", "Sunita", "Anita", "Kavita", "Meena", "Rekha", "Pooja",
    "Priya", "Seema", "Nitin", "Gaurav", "Vivek", "Alok", "Geeta", "Shalini",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Patel", "Singh", "Kumar", "Nair", "Iyer",
    "Reddy", "Joshi", "Kulkarni", "Deshmukh", "Mehta", "Agarwal", "Banerjee",
    "Chatterjee", "Mishra", "Tiwari", "Rao", "Malhotra", "Kapoor", "Bhat",
]


def hash_password(plain: str) -> str:
    """Hash a password securely using bcrypt."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def class_group_for(class_name: str) -> str:
    if class_name in {"I", "II", "III", "IV", "V"}:
        return "Primary (I-V)"
    if class_name in {"VI", "VII", "VIII"}:
        return "Middle (VI-VIII)"
    if class_name in {"IX", "X"}:
        return "Secondary (IX-X)"
    return "Senior Secondary (XI-XII)"


def seed_database(force_reset: bool = True) -> dict[str, int]:
    """Seed the SQLite database with 1,800 synthetic CBSE students and full operational data."""
    db_path = get_db_path()
    if force_reset and db_path.exists():
        db_path.unlink()

    init_schema(db_path)
    rng = random.Random(332026)  # Deterministic seed for reproducible reviewer evaluation
    now = datetime(2026, 12, 16, 9, 30, 0)

    admin_pwd = os.getenv("DEMO_ADMIN_PASSWORD", "AdminDemo@2026")
    accounts_pwd = os.getenv("DEMO_ACCOUNTS_PASSWORD", "AccountsDemo@2026")
    teacher_pwd = os.getenv("DEMO_TEACHER_PASSWORD", "TeacherDemo@2026")

    with db_session(db_path) as conn:
        # 1. Admin users
        admin_rows = [
            ("admin", "Dr. Kavita Menon (Principal)", "principal@vidyabharati-demo.edu.in", "super_admin", hash_password(admin_pwd)),
            ("accounts", "Raghavendra Kulkarni (Fee Officer)", "accounts@vidyabharati-demo.edu.in", "accounts_officer", hash_password(accounts_pwd)),
            ("coordinator", "Sunanda Iyer (Academic Coordinator)", "coordinator@vidyabharati-demo.edu.in", "teacher_coordinator", hash_password(teacher_pwd)),
        ]
        conn.executemany(
            """
            INSERT INTO admin_users (username, full_name, email, role, password_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            admin_rows,
        )

        # 2. Parents (1,680 synthetic households; 120 families have 2 children = 1,800 students)
        parent_rows = []
        for idx in range(1, 1681):
            g_first = GUARDIAN_FIRST[(idx - 1) % len(GUARDIAN_FIRST)]
            g_last = LAST_NAMES[(idx * 7) % len(LAST_NAMES)]
            guardian_name = f"{g_first} {g_last}"
            phone = f"+919000{idx:06d}"
            # ~24% parents use basic phones and rely on SMS
            is_basic = (idx % 100) < 24
            device_type = "BASIC_PHONE" if is_basic else "SMARTPHONE"
            preferred_channel = "SMS" if is_basic else "APP_WEB"
            email = None if is_basic else f"parent{idx}@demo-mail.example"
            lang = "Hindi" if (idx % 5 == 0) else "English"
            parent_rows.append(
                (guardian_name, phone, None, email, preferred_channel, device_type, lang)
            )

        conn.executemany(
            """
            INSERT INTO parents (guardian_name, phone_number, alternate_phone, email, preferred_channel, device_type, preferred_language)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            parent_rows,
        )

        parent_meta = {
            row["id"]: dict(row)
            for row in conn.execute("SELECT id, guardian_name, phone_number, preferred_channel FROM parents")
        }

        # 3. Students (exactly 1,800)
        student_rows = []
        student_parent_map: list[tuple[int, str, str, int]] = []
        student_counter = 0
        for class_name in CLASSES:
            for section in SECTIONS:
                for roll in range(1, 51):
                    student_counter += 1
                    first = FIRST_NAMES[(student_counter * 3 + roll) % len(FIRST_NAMES)]
                    # Sibling linkage for the first 120 students after 1680
                    if student_counter <= 1680:
                        parent_id = student_counter
                    else:
                        parent_id = student_counter - 1680
                    g_last = parent_meta[parent_id]["guardian_name"].split()[-1]
                    full_name = f"{first} {g_last}"
                    student_code = f"CBSE-2026-{student_counter:04d}"
                    class_idx = CLASSES.index(class_name)
                    adm_year = max(2015, 2026 - class_idx)
                    student_rows.append(
                        (student_code, full_name, class_name, section, roll, adm_year, parent_id, 1)
                    )
                    student_parent_map.append((student_counter, class_name, section, parent_id))

        conn.executemany(
            """
            INSERT INTO students (student_code, full_name, class_name, section, roll_number, admission_year, parent_id, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            student_rows,
        )

        # 4. DPDP Consent Records
        consent_rows = []
        purposes = ["FEE_PROCESSING", "PARENT_COMMUNICATION", "DIGITAL_RECEIPTS"]
        for s_id, _, _, p_id in student_parent_map:
            g_name = parent_meta[p_id]["guardian_name"]
            # 97% granted, 3% pending/ungranted for realistic compliance auditing
            granted = 0 if (s_id % 37 == 0) else 1
            granted_at = (now - timedelta(days=rng.randint(15, 120))).strftime("%Y-%m-%d %H:%M:%S")
            for purpose in purposes:
                consent_rows.append(
                    (
                        p_id,
                        s_id,
                        purpose,
                        "DPDP-v1.0",
                        granted,
                        g_name,
                        granted_at,
                        None if granted else granted_at,
                        "SCHOOL_ADMISSION_PORTAL",
                        "Parental consent captured under DPDP Act demonstration policy"
                        if granted
                        else "Awaiting guardian confirmation",
                    )
                )

        conn.executemany(
            """
            INSERT INTO consent_records (
                parent_id, student_id, purpose, consent_version, consent_granted,
                granted_by_name, granted_at, withdrawn_at, channel, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            consent_rows,
        )

        # 5. Fee Structures (Term 1 completed + Term 2 current active)
        group_amounts = {
            "Primary (I-V)": (9500.0, 1500.0, 800.0, 700.0),         # 12,500
            "Middle (VI-VIII)": (11200.0, 1600.0, 1200.0, 1000.0),   # 15,000
            "Secondary (IX-X)": (13000.0, 1700.0, 1600.0, 1200.0),   # 17,500
            "Senior Secondary (XI-XII)": (14800.0, 1800.0, 2000.0, 1400.0),  # 20,000
        }

        fee_struct_rows = []
        for term, due_dt in [("Term 1", "2026-08-10"), ("Term 2", "2026-12-01")]:
            for grp, (tuition, act, lab, exam) in group_amounts.items():
                total = tuition + act + lab + exam
                fee_struct_rows.append(
                    (
                        f"AY 2026-27 {term} - {grp}",
                        "2026-27",
                        term,
                        grp,
                        tuition,
                        act,
                        lab,
                        exam,
                        total,
                        due_dt,
                        250.0,
                        1,
                    )
                )

        conn.executemany(
            """
            INSERT INTO fee_structures (
                name, academic_year, term_name, class_group, tuition_fee,
                activity_fee, lab_library_fee, exam_fee, total_amount, due_date, late_fee_amount, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fee_struct_rows,
        )

        fs_lookup: dict[tuple[str, str], dict] = {}
        for row in conn.execute("SELECT * FROM fee_structures"):
            fs_lookup[(row["term_name"], row["class_group"])] = dict(row)

        # 6. Fee Assignments, Payments, and Automatic Receipts
        assignment_rows = []
        payment_seed_plan: list[dict] = []

        for s_id, cls_name, _, _ in student_parent_map:
            grp = class_group_for(cls_name)

            # Term 1: 98% paid, 2% pending/overdue carry-forward
            fs1 = fs_lookup[("Term 1", grp)]
            t1_total = fs1["total_amount"]
            if s_id % 50 != 0:
                assignment_rows.append(
                    (s_id, fs1["id"], t1_total, 0.0, 0.0, t1_total, t1_total, 0.0, fs1["due_date"], "PAID")
                )
                pay_dt = datetime(2026, 8, 1) + timedelta(days=rng.randint(0, 14), hours=rng.randint(8, 17))
                payment_seed_plan.append(
                    {
                        "student_id": s_id,
                        "fee_structure_id": fs1["id"],
                        "amount": t1_total,
                        "method": rng.choice(["UPI_DEMO", "UPI_QR", "CASH", "CHEQUE", "BANK_TRANSFER"]),
                        "paid_at": pay_dt,
                        "is_late": pay_dt.date() > datetime(2026, 8, 10).date(),
                    }
                )
            else:
                assignment_rows.append(
                    (s_id, fs1["id"], t1_total, 0.0, 250.0, t1_total + 250.0, 0.0, t1_total + 250.0, fs1["due_date"], "OVERDUE")
                )

            # Term 2 (Current Active Term - due 2026-12-01; current date 2026-12-16)
            # Distribution across 1,800 students:
            # - 60% (1080) Paid on time
            # - 12% (216) Paid late (after Dec 1)
            # - 6% (108) Partial paid (overdue balance)
            # - 22% (396) Unpaid / Overdue (matches 22% overdue problem metric!)
            fs2 = fs_lookup[("Term 2", grp)]
            t2_total = fs2["total_amount"]
            bucket = s_id % 100

            if bucket < 60:
                # Paid on time
                assignment_rows.append(
                    (s_id, fs2["id"], t2_total, 0.0, 0.0, t2_total, t2_total, 0.0, fs2["due_date"], "PAID")
                )
                pay_dt = datetime(2026, 11, 18) + timedelta(days=rng.randint(0, 13), hours=rng.randint(8, 18))
                payment_seed_plan.append(
                    {
                        "student_id": s_id,
                        "fee_structure_id": fs2["id"],
                        "amount": t2_total,
                        "method": rng.choices(["UPI_DEMO", "UPI_QR", "CASH", "CHEQUE", "BANK_TRANSFER"], weights=[40, 25, 18, 10, 7])[0],
                        "paid_at": pay_dt,
                        "is_late": False,
                    }
                )
            elif bucket < 72:
                # Paid late (after Dec 1, with ₹250 late fee)
                late_fee = 250.0
                net = t2_total + late_fee
                assignment_rows.append(
                    (s_id, fs2["id"], t2_total, 0.0, late_fee, net, net, 0.0, fs2["due_date"], "PAID")
                )
                pay_dt = datetime(2026, 12, 2) + timedelta(days=rng.randint(0, 14), hours=rng.randint(8, 18))
                payment_seed_plan.append(
                    {
                        "student_id": s_id,
                        "fee_structure_id": fs2["id"],
                        "amount": net,
                        "method": rng.choices(["UPI_DEMO", "UPI_QR", "CASH", "CHEQUE", "BANK_TRANSFER"], weights=[45, 25, 15, 8, 7])[0],
                        "paid_at": pay_dt,
                        "is_late": True,
                    }
                )
            elif bucket < 78:
                # Partial payment (50% paid, remaining overdue)
                paid = round(t2_total * 0.5, 2)
                pending = t2_total - paid
                assignment_rows.append(
                    (s_id, fs2["id"], t2_total, 0.0, 0.0, t2_total, paid, pending, fs2["due_date"], "PARTIAL")
                )
                pay_dt = datetime(2026, 11, 22) + timedelta(days=rng.randint(0, 22), hours=rng.randint(9, 17))
                payment_seed_plan.append(
                    {
                        "student_id": s_id,
                        "fee_structure_id": fs2["id"],
                        "amount": paid,
                        "method": rng.choice(["UPI_DEMO", "CASH", "CHEQUE"]),
                        "paid_at": pay_dt,
                        "is_late": pay_dt.date() > datetime(2026, 12, 1).date(),
                    }
                )
            else:
                # Overdue / Unpaid (22% of 1,800 = 396 students)
                late_fee = 250.0
                net = t2_total + late_fee
                assignment_rows.append(
                    (s_id, fs2["id"], t2_total, 0.0, late_fee, net, 0.0, net, fs2["due_date"], "OVERDUE")
                )

        conn.executemany(
            """
            INSERT INTO fee_assignments (
                student_id, fee_structure_id, total_fee, discount_amount, late_fee,
                net_payable, amount_paid, pending_amount, due_date, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            assignment_rows,
        )

        # Map (student_id, fee_structure_id) -> fee_assignment_id
        fa_map: dict[tuple[int, int], int] = {
            (r["student_id"], r["fee_structure_id"]): r["id"]
            for r in conn.execute("SELECT id, student_id, fee_structure_id FROM fee_assignments")
        }

        payment_rows = []
        for idx, p in enumerate(payment_seed_plan, start=1):
            fa_id = fa_map[(p["student_id"], p["fee_structure_id"])]
            pay_ref = f"PAY-2026-{idx:06d}"
            gw_txn = f"DEMO-TXN-{idx:07d}"
            paid_ts = p["paid_at"].strftime("%Y-%m-%d %H:%M:%S")
            vpa = "vidyabharati.demo@sandboxupi" if p["method"].startswith("UPI") else None
            intent = (
                f"upi://pay?pa=vidyabharati.demo@sandboxupi&pn=VidyaBharatiCBSE&tr={pay_ref}&am={p['amount']:.2f}&cu=INR"
                if vpa
                else None
            )
            payment_rows.append(
                (
                    pay_ref,
                    fa_id,
                    p["student_id"],
                    p["amount"],
                    p["method"],
                    "SUCCESS",
                    vpa,
                    intent,
                    "SANDBOX_DEMO" if p["method"].startswith("UPI") else "SCHOOL_COUNTER",
                    gw_txn,
                    "PARENT" if p["method"].startswith("UPI") else "accounts",
                    "Seeded synthetic payment record",
                    paid_ts,
                    paid_ts,
                )
            )

        conn.executemany(
            """
            INSERT INTO payments (
                payment_reference, fee_assignment_id, student_id, amount, payment_method,
                status, upi_vpa, upi_intent_url, gateway_mode, gateway_txn_id,
                initiated_by, remarks, initiated_at, confirmed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            payment_rows,
        )

        # Generate receipts for all confirmed payments
        receipt_rows = []
        for r_idx, prow in enumerate(
            conn.execute("SELECT id, student_id, fee_assignment_id, amount, payment_method, gateway_txn_id, confirmed_at FROM payments ORDER BY id"),
            start=1,
        ):
            receipt_rows.append(
                (
                    f"RCPT-2026-{r_idx:06d}",
                    prow["id"],
                    prow["student_id"],
                    prow["fee_assignment_id"],
                    prow["amount"],
                    prow["payment_method"],
                    prow["gateway_txn_id"],
                    prow["confirmed_at"],
                    "SYSTEM_AUTO",
                    1,
                )
            )

        conn.executemany(
            """
            INSERT INTO receipts (
                receipt_number, payment_id, student_id, fee_assignment_id, amount_paid,
                payment_method, transaction_reference, issued_at, issued_by, pdf_generated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            receipt_rows,
        )

        # 7. Notifications and Delivery Records (Same-Day SLA + Basic Phone SMS)
        sample_notices = [
            (
                "Term 2 Fee Overdue Reminder",
                "FEE_REMINDER",
                "Dear Parent, Term 2 tuition fees were due on 01-Dec-2026. Please pay online via the Parent Portal UPI link or at the School Accounts Counter to avoid further late charges.",
                "[VIDYA CBSE] Fee Due: Term-2 fees overdue since 01-Dec. Pay via Parent Portal UPI or School Office. Ignore if paid.",
                "UNPAID_ONLY",
                None,
                None,
                "AUTO_HYBRID",
                "accounts",
                "2026-12-15 10:00:00",
                "2026-12-15",
                1,
            ),
            (
                "Class X Pre-Board Examination Timetable",
                "EXAM",
                "Pre-Board Examinations for Class X begin on 05-Jan-2027. Reporting time is 08:30 AM in full school uniform with admit card.",
                "[VIDYA CBSE] Class X Pre-Board Exams start 05-Jan-2027 at 08:30 AM. Carry admit card. Check portal for full datesheet.",
                "CLASS",
                "X",
                None,
                "AUTO_HYBRID",
                "coordinator",
                "2026-12-15 14:15:00",
                "2026-12-15",
                1,
            ),
            (
                "Winter Vacation Homework & Reading List",
                "HOMEWORK",
                "Holiday homework packets for Classes I to VIII have been uploaded to the portal. Printed copies are available for basic-phone families via class teachers.",
                "[VIDYA CBSE] Winter HW for Cl I-VIII published. View in Portal or collect print sheet from class teacher.",
                "ALL",
                None,
                None,
                "AUTO_HYBRID",
                "coordinator",
                "2026-12-16 08:45:00",
                "2026-12-16",
                1,
            ),
            (
                "Annual Science & Cultural Exhibition",
                "EVENT",
                "Parents are warmly invited to the Annual Science & Cultural Exhibition on Saturday, 19-Dec-2026 from 09:30 AM to 01:30 PM at the Main Auditorium.",
                "[VIDYA CBSE] Science & Cultural Expo on Sat 19-Dec, 9:30AM-1:30PM at School Auditorium. Parents invited.",
                "ALL",
                None,
                None,
                "AUTO_HYBRID",
                "admin",
                "2026-12-16 09:10:00",
                "2026-12-16",
                1,
            ),
        ]

        conn.executemany(
            """
            INSERT INTO notifications (
                title, category, message_body, sms_body, target_type, target_class,
                target_section, channel_mode, created_by, created_at, scheduled_date, is_same_day_sla
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_notices,
        )

        # Build delivery records for each notification
        unpaid_student_ids = {
            r["student_id"]
            for r in conn.execute("SELECT DISTINCT student_id FROM fee_assignments WHERE status IN ('OVERDUE', 'PENDING', 'PARTIAL')")
        }

        delivery_rows = []
        deliv_counter = 0
        for nrow in conn.execute("SELECT * FROM notifications ORDER BY id"):
            nid = nrow["id"]
            ttype = nrow["target_type"]
            tclass = nrow["target_class"]
            sms_body = nrow["sms_body"]
            created_at = nrow["created_at"]

            for s_id, cls_name, _, p_id in student_parent_map:
                if ttype == "CLASS" and cls_name != tclass:
                    continue
                if ttype == "UNPAID_ONLY" and s_id not in unpaid_student_ids:
                    continue

                deliv_counter += 1
                pinfo = parent_meta[p_id]
                channel = "SMS_BASIC" if pinfo["preferred_channel"] == "SMS" else "APP_WEB"
                # 98.5% delivered/read same day, 1.5% simulated carrier failure for realistic tracking
                if deliv_counter % 67 == 0:
                    status = "FAILED"
                    delivered_at = None
                    err = "Simulated carrier DND / unreachable handset"
                elif channel == "APP_WEB" and deliv_counter % 3 != 0:
                    status = "READ"
                    delivered_at = created_at
                    err = None
                else:
                    status = "DELIVERED"
                    delivered_at = created_at
                    err = None

                delivery_rows.append(
                    (
                        nid,
                        p_id,
                        s_id,
                        pinfo["phone_number"],
                        channel,
                        sms_body,
                        status,
                        "MOCK_SMS_PUSH_GATEWAY",
                        f"MOCK-MSG-{nid}-{deliv_counter:06d}",
                        created_at,
                        delivered_at,
                        err,
                    )
                )

        conn.executemany(
            """
            INSERT INTO notification_deliveries (
                notification_id, parent_id, student_id, phone_number, channel_used,
                sms_text, status, provider_name, provider_msg_id, sent_at, delivered_at, error_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            delivery_rows,
        )

        conn.execute(
            """
            INSERT INTO audit_logs (actor_username, action, entity_type, entity_id, details)
            VALUES ('SYSTEM_SEED', 'INITIALIZE_DEMO_DB', 'DATABASE', '1800_STUDENTS', 'Seeded 1,800 synthetic CBSE students and operational records')
            """
        )

    return {
        "students": 1800,
        "parents": 1680,
        "payments": len(payment_seed_plan),
        "notifications": len(sample_notices),
    }


if __name__ == "__main__":
    summary = seed_database(force_reset=True)
    print(f"Database seeded successfully: {summary}")
