"""Comprehensive automated tests for Smart School Fee Collection & Parent Communication Portal."""

from __future__ import annotations

import sqlite3
from fastapi.testclient import TestClient

from database.db import get_db_path


def _login(client: TestClient, username: str = "admin", password: str = "AdminDemo@2026"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_TC01_health_and_static_pages(test_client: TestClient):
    res = test_client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["payment_gateway_mode"] == "SANDBOX_DEMO"

    home = test_client.get("/")
    assert home.status_code == 200
    assert "Smart School Fee Collection" in home.text

    lite = test_client.get("/lite")
    assert lite.status_code == 200
    assert "Lite Parent Portal" in lite.text


def test_TC02_invalid_login_and_unauthenticated_guard(test_client: TestClient):
    bad = test_client.post("/api/auth/login", json={"username": "admin", "password": "WrongPassword!"})
    assert bad.status_code == 401

    unauth = test_client.get("/api/dashboard/summary")
    assert unauth.status_code == 401


def test_TC03_valid_admin_login_session_and_logout(test_client: TestClient):
    login = _login(test_client, "admin", "AdminDemo@2026")
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "super_admin"

    me = test_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "admin"

    logout = test_client.post("/api/auth/logout")
    assert logout.status_code == 200

    after_logout = test_client.get("/api/auth/me")
    assert after_logout.status_code == 401


def test_TC04_dashboard_kpis_for_1800_students(test_client: TestClient):
    _login(test_client, "admin", "AdminDemo@2026")
    res = test_client.get("/api/dashboard/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_students"] == 1800
    assert data["kpis"]["total_fee_collection"] > 0
    assert data["kpis"]["total_pending_fees"] > 0
    assert data["kpis"]["paid_students"] + data["kpis"]["unpaid_students"] == 1800
    assert len(data["recent_transactions"]) == 8
    assert len(data["charts"]["class_wise_collection"]) == 12


def test_TC05_rbac_teacher_coordinator_restricted_from_fee_writes(test_client: TestClient):
    _login(test_client, "coordinator", "TeacherDemo@2026")
    res = test_client.post(
        "/api/students",
        json={
            "full_name": "Test Student",
            "class_name": "V",
            "section": "A",
            "roll_number": 99,
            "guardian_name": "Test Guardian",
            "phone_number": "9876543211",
        },
    )
    assert res.status_code == 403
    test_client.post("/api/auth/logout")


def test_TC06_student_create_edit_and_deactivate(test_client: TestClient):
    _login(test_client, "admin", "AdminDemo@2026")
    create_res = test_client.post(
        "/api/students",
        json={
            "full_name": "Rhea Deshpande",
            "class_name": "VI",
            "section": "B",
            "roll_number": 77,
            "guardian_name": "Milind Deshpande",
            "phone_number": "9822001122",
            "preferred_channel": "SMS",
            "device_type": "BASIC_PHONE",
            "consent_granted": True,
            "assign_current_term_fee": True,
        },
    )
    assert create_res.status_code == 201
    sid = create_res.json()["student_id"]

    # Duplicate active roll number in same class-section should be rejected
    dup_res = test_client.post(
        "/api/students",
        json={
            "full_name": "Duplicate Roll",
            "class_name": "VI",
            "section": "B",
            "roll_number": 77,
            "guardian_name": "Someone",
            "phone_number": "9822001133",
        },
    )
    assert dup_res.status_code == 409

    # Edit student
    edit_res = test_client.put(
        f"/api/students/{sid}",
        json={"full_name": "Rhea M. Deshpande", "roll_number": 78},
    )
    assert edit_res.status_code == 200

    detail = test_client.get(f"/api/students/{sid}")
    assert detail.status_code == 200
    assert detail.json()["student"]["full_name"] == "Rhea M. Deshpande"
    assert len(detail.json()["fee_assignments"]) >= 1
    assert len(detail.json()["consents"]) == 3

    # Deactivate student
    del_res = test_client.delete(f"/api/students/{sid}")
    assert del_res.status_code == 200
    detail_after = test_client.get(f"/api/students/{sid}")
    assert detail_after.json()["student"]["is_active"] == 0


def test_TC07_fee_structure_and_duplicate_safe_assignment(test_client: TestClient):
    _login(test_client, "accounts", "AccountsDemo@2026")
    fs_res = test_client.post(
        "/api/fees/structures",
        json={
            "name": "AY 2026-27 Term 3 - Primary (I-V)",
            "academic_year": "2026-27",
            "term_name": "Term 3",
            "class_group": "Primary (I-V)",
            "tuition_fee": 9500,
            "activity_fee": 1500,
            "lab_library_fee": 800,
            "exam_fee": 700,
            "due_date": "2027-02-15",
            "late_fee_amount": 250,
        },
    )
    assert fs_res.status_code == 201
    fs_id = fs_res.json()["id"]

    # Assign to Class I
    assign1 = test_client.post("/api/fees/assign", json={"fee_structure_id": fs_id, "class_name": "I"})
    assert assign1.status_code == 200
    assert assign1.json()["assigned_count"] == 150

    # Re-assigning same class skips duplicates
    assign2 = test_client.post("/api/fees/assign", json={"fee_structure_id": fs_id, "class_name": "I"})
    assert assign2.status_code == 200
    assert assign2.json()["assigned_count"] == 0
    assert assign2.json()["skipped_duplicates"] == 150


def test_TC08_upi_demo_pending_validation_failure_and_success_receipt_pdf(test_client: TestClient):
    _login(test_client, "accounts", "AccountsDemo@2026")
    dues = test_client.get("/api/fees/dues?term_name=Term+2&status_filter=OVERDUE&page_size=5").json()
    target = dues["items"][0]
    fa_id = target["fee_assignment_id"]
    pending = target["pending_amount"]

    # Over-amount rejected
    over_res = test_client.post(
        "/api/payments/initiate",
        json={"fee_assignment_id": fa_id, "amount": pending + 500, "payment_method": "UPI_DEMO"},
    )
    assert over_res.status_code == 400

    # 1. Initiate first attempt -> stays PENDING
    init1 = test_client.post(
        "/api/payments/initiate",
        json={"fee_assignment_id": fa_id, "amount": pending, "payment_method": "UPI_QR"},
    )
    assert init1.status_code == 200
    p1 = init1.json()
    assert p1["status"] == "PENDING"
    assert p1["upi_intent_url"].startswith("upi://pay?")
    assert p1["qr_image_base64"].startswith("data:image/png;base64,")

    # QR endpoint returns valid PNG
    qr_png = test_client.get(f"/api/payments/{p1['payment_reference']}/qr")
    assert qr_png.status_code == 200
    assert qr_png.headers["content-type"] == "image/png"

    # Simulate failure -> dues must remain unpaid
    fail_res = test_client.post(
        "/api/payments/confirm",
        json={"payment_reference": p1["payment_reference"], "outcome": "FAILED"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == "FAILED"
    assert fail_res.json()["receipt"] is None

    # 2. Initiate second attempt and confirm SUCCESS
    init2 = test_client.post(
        "/api/payments/initiate",
        json={"fee_assignment_id": fa_id, "amount": pending, "payment_method": "UPI_DEMO"},
    )
    ref2 = init2.json()["payment_reference"]
    ok_res = test_client.post(
        "/api/payments/confirm",
        json={"payment_reference": ref2, "outcome": "SUCCESS"},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["status"] == "SUCCESS"
    assert body["updated_pending_amount"] == 0.0
    assert body["updated_fee_status"] == "PAID"
    rcpt_no = body["receipt"]["receipt_number"]
    assert rcpt_no.startswith("RCPT-2026-")

    # Double-confirmation prevented
    double_conf = test_client.post(
        "/api/payments/confirm",
        json={"payment_reference": ref2, "outcome": "SUCCESS"},
    )
    assert double_conf.status_code == 409

    # PDF receipt download works and starts with %PDF
    pdf_res = test_client.get(f"/api/receipts/{rcpt_no}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"


def test_TC09_unpaid_report_filters_and_exports(test_client: TestClient):
    _login(test_client, "admin", "AdminDemo@2026")
    rep = test_client.get("/api/reports/unpaid?class_name=X&sort_by=days_overdue&sort_dir=desc")
    assert rep.status_code == 200
    assert rep.json()["summary"]["total_unpaid_records"] > 0

    csv_res = test_client.get("/api/reports/unpaid/export/csv?class_name=X")
    assert csv_res.status_code == 200
    assert "Student ID,Student Name" in csv_res.text

    pdf_res = test_client.get("/api/reports/unpaid/export/pdf?class_name=X")
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"


def test_TC10_notifications_sms_format_and_delivery_tracking(test_client: TestClient):
    _login(test_client, "coordinator", "TeacherDemo@2026")
    prev = test_client.post(
        "/api/notifications/preview-sms?title=Exam+Alert&category=EXAM&message_body=Class+X+Science+Practical+on+22-Dec"
    )
    assert prev.status_code == 200
    assert prev.json()["length"] <= 160

    send_res = test_client.post(
        "/api/notifications",
        json={
            "title": "Class X Science Practical Exam",
            "category": "EXAM",
            "message_body": "Class X Science Practical Exam is scheduled for 22-Dec-2026 at 09:00 AM in Lab 1.",
            "target_type": "CLASS",
            "target_class": "X",
            "channel_mode": "AUTO_HYBRID",
        },
    )
    assert send_res.status_code == 201
    sbody = send_res.json()
    assert sbody["total_dispatched"] > 0
    assert sbody["sms_basic_phone_count"] > 0
    assert sbody["app_web_count"] > 0
    assert len(sbody["sms_preview"]) <= 160

    deliv = test_client.get(f"/api/notifications/{sbody['notification_id']}/deliveries")
    assert deliv.status_code == 200
    assert deliv.json()["total"] == sbody["total_dispatched"]


def test_TC11_parent_portal_lookup_and_dpdp_consent(test_client: TestClient):
    bad = test_client.post("/api/parent/lookup", json={"student_code": "CBSE-2026-0001", "phone_last4": "9999"})
    assert bad.status_code == 401

    ok = test_client.post("/api/parent/lookup", json={"student_code": "CBSE-2026-0001", "phone_last4": "0001"})
    assert ok.status_code == 200
    data = ok.json()
    assert data["student"]["student_code"] == "CBSE-2026-0001"
    assert "****" in data["student"]["masked_phone"]
    consent_id = data["consents"][0]["id"]

    upd = test_client.put(
        f"/api/parent/consent/{consent_id}",
        json={"consent_granted": False, "granted_by_name": "Parent Test", "notes": "Opt-out test"},
    )
    assert upd.status_code == 200


def test_TC12_analytics_reports_and_privacy_governance(test_client: TestClient):
    _login(test_client, "admin", "AdminDemo@2026")
    analytics = test_client.get("/api/reports/analytics")
    assert analytics.status_code == 200
    ab = analytics.json()
    for key in [
        "daily_collection_report",
        "term_collection_report",
        "outstanding_fee_report",
        "late_payment_report",
        "class_wise_collection",
        "payment_method_breakdown",
        "notification_delivery_report",
    ]:
        assert key in ab and len(ab[key]) > 0

    priv = test_client.get("/api/privacy/consents")
    assert priv.status_code == 200
    assert "not a formal legal compliance certification" in priv.json()["disclaimer"]


def test_TC13_input_validation_and_sql_injection_protection(test_client: TestClient):
    _login(test_client, "admin", "AdminDemo@2026")
    # Invalid phone number rejected by Pydantic
    bad_phone = test_client.post(
        "/api/students",
        json={
            "full_name": "Bad Phone",
            "class_name": "I",
            "section": "A",
            "roll_number": 88,
            "guardian_name": "Guard",
            "phone_number": "12345",
        },
    )
    assert bad_phone.status_code == 422

    # SQL injection attempt in search query safely parameterized
    sqli = test_client.get("/api/students?search=' OR '1'='1'; DROP TABLE students; --")
    assert sqli.status_code == 200
    assert sqli.json()["total"] == 0

    # Verify students table still intact in DB
    conn = sqlite3.connect(str(get_db_path()))
    cnt = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()
    assert cnt >= 1800


def test_TC14_counter_payment_and_receipt_lookup(test_client: TestClient):
    _login(test_client, "accounts", "AccountsDemo@2026")
    dues = test_client.get("/api/fees/dues?term_name=Term+2&status_filter=OVERDUE&page_size=5").json()
    target = dues["items"][0]
    res = test_client.post(
        "/api/payments/counter",
        json={
            "fee_assignment_id": target["fee_assignment_id"],
            "amount": target["pending_amount"],
            "payment_method": "CASH",
            "reference_note": "OFFICE-CASH-TEST-01",
        },
    )
    assert res.status_code == 201
    rcpt_no = res.json()["receipt"]["receipt_number"]
    rcpt_res = test_client.get(f"/api/receipts/{rcpt_no}")
    assert rcpt_res.status_code == 200
    assert rcpt_res.json()["receipt"]["payment_method"] == "CASH"


def test_TC15_responsive_assets_and_low_bandwidth_lite_size(test_client: TestClient):
    css_res = test_client.get("/static/css/styles.css")
    assert css_res.status_code == 200
    assert "@media (max-width: 960px)" in css_res.text
    assert "@media (max-width: 600px)" in css_res.text

    lite_res = test_client.get("/lite")
    assert lite_res.status_code == 200
    assert len(lite_res.content) < 12288  # Under 12 KB for basic-phone / 2G readiness

