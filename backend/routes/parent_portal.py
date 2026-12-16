"""Parent-facing portal endpoints (low-bandwidth friendly, privacy-scoped)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.routes.payments import _confirm_upi_core, _initiate_upi_core
from backend.schemas import (
    ConsentUpdateRequest,
    ParentLookupRequest,
    PaymentConfirmRequest,
    PaymentInitiateRequest,
)
from backend.security import log_audit, sanitize_text
from database.db import db_session

router = APIRouter(prefix="/api/parent", tags=["Parent Portal"])


@router.post("/lookup")
def parent_student_lookup(payload: ParentLookupRequest) -> dict[str, Any]:
    """Verify student code + last 4 digits of registered guardian phone and return parent view."""
    code = sanitize_text(payload.student_code, 30).upper()
    last4 = payload.phone_last4.strip()

    with db_session() as conn:
        student = conn.execute(
            """
            SELECT s.id, s.student_code, s.full_name, s.class_name, s.section, s.roll_number,
                   p.id AS parent_id, p.guardian_name, p.phone_number, p.preferred_channel, p.device_type
            FROM students s
            JOIN parents p ON p.id = s.parent_id
            WHERE upper(s.student_code) = ? AND s.is_active = 1
            """,
            (code,),
        ).fetchone()

        if not student or not student["phone_number"].endswith(last4):
            raise HTTPException(
                status_code=401,
                detail="Student ID or registered mobile verification failed.",
            )

        # Mask phone number for privacy
        raw_phone = student["phone_number"]
        masked_phone = f"{raw_phone[:5]}****{raw_phone[-2:]}"

        fee_dues = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fa.id AS fee_assignment_id, fs.name AS fee_structure_name, fs.term_name,
                       fs.academic_year, fa.total_fee, fa.discount_amount, fa.late_fee,
                       fa.net_payable, fa.amount_paid, fa.pending_amount, fa.due_date, fa.status
                FROM fee_assignments fa
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                WHERE fa.student_id = ?
                ORDER BY fs.due_date DESC
                """,
                (student["id"],),
            ).fetchall()
        ]

        receipts = [
            dict(r)
            for r in conn.execute(
                """
                SELECT r.receipt_number, r.amount_paid, r.payment_method, r.transaction_reference,
                       r.issued_at, fs.term_name
                FROM receipts r
                JOIN fee_assignments fa ON fa.id = r.fee_assignment_id
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                WHERE r.student_id = ?
                ORDER BY r.issued_at DESC
                """,
                (student["id"],),
            ).fetchall()
        ]

        notices = [
            dict(r)
            for r in conn.execute(
                """
                SELECT n.id, n.title, n.category, n.message_body, n.sms_body,
                       nd.channel_used, nd.status AS delivery_status, nd.sent_at
                FROM notification_deliveries nd
                JOIN notifications n ON n.id = nd.notification_id
                WHERE nd.student_id = ?
                ORDER BY nd.sent_at DESC
                LIMIT 10
                """,
                (student["id"],),
            ).fetchall()
        ]

        consents = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, purpose, consent_version, consent_granted, granted_by_name, granted_at, withdrawn_at
                FROM consent_records
                WHERE student_id = ?
                ORDER BY purpose
                """,
                (student["id"],),
            ).fetchall()
        ]

    return {
        "student": {
            "id": student["id"],
            "student_code": student["student_code"],
            "full_name": student["full_name"],
            "class_name": student["class_name"],
            "section": student["section"],
            "roll_number": student["roll_number"],
            "guardian_name": student["guardian_name"],
            "masked_phone": masked_phone,
            "preferred_channel": student["preferred_channel"],
            "device_type": student["device_type"],
        },
        "fee_dues": fee_dues,
        "receipts": receipts,
        "notices": notices,
        "consents": consents,
    }


@router.post("/payments/initiate")
def parent_initiate_upi(payload: PaymentInitiateRequest) -> dict[str, Any]:
    """Allow verified parent portal view to generate a student-specific sandbox UPI payment link & QR."""
    with db_session() as conn:
        return _initiate_upi_core(conn, payload, actor="PARENT_PORTAL")


@router.post("/payments/confirm")
def parent_confirm_upi(payload: PaymentConfirmRequest) -> dict[str, Any]:
    """Allow sandbox demo confirmation of a PENDING UPI payment from the Parent Portal."""
    with db_session() as conn:
        return _confirm_upi_core(conn, payload, actor="PARENT_PORTAL_DEMO")


@router.put("/consent/{consent_id}")
def parent_update_consent(consent_id: int, payload: ConsentUpdateRequest) -> dict[str, Any]:
    """Allow parent/guardian to grant or withdraw DPDP consent."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM consent_records WHERE id = ?", (consent_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Consent record not found.")

        conn.execute(
            """
            UPDATE consent_records
            SET consent_granted = ?,
                granted_by_name = ?,
                granted_at = CASE WHEN ? = 1 THEN ? ELSE granted_at END,
                withdrawn_at = CASE WHEN ? = 0 THEN ? ELSE NULL END,
                notes = ?
            WHERE id = ?
            """,
            (
                1 if payload.consent_granted else 0,
                sanitize_text(payload.granted_by_name, 100),
                1 if payload.consent_granted else 0,
                now_str,
                1 if payload.consent_granted else 0,
                now_str,
                sanitize_text(payload.notes, 250) or "Updated via Parent Portal",
                consent_id,
            ),
        )
        log_audit(
            conn,
            "PARENT_PORTAL",
            "UPDATE_DPDP_CONSENT",
            "CONSENT",
            consent_id,
            f"consent_granted={payload.consent_granted}",
        )
    return {"message": "DPDP consent preference updated.", "consent_id": consent_id}
