"""UPI Sandbox payment initiation, confirmation validation, counter payments, and PDF receipts."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status

from backend.config import settings
from backend.schemas import CounterPaymentRequest, PaymentConfirmRequest, PaymentInitiateRequest
from backend.security import get_current_admin, log_audit, require_roles, sanitize_text
from backend.services.notification_service import dispatch_notification
from backend.services.receipt_service import build_receipt_pdf, create_receipt_for_payment
from backend.services.upi_service import build_upi_intent_url, generate_qr_base64, generate_qr_png_bytes
from database.db import db_session

router = APIRouter(prefix="/api", tags=["Payments & Receipts"])


def _load_receipt_detail(conn, receipt_number: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT
            r.receipt_number, r.amount_paid, r.payment_method, r.transaction_reference,
            r.issued_at, r.issued_by,
            p.payment_reference, p.gateway_mode, p.status AS payment_status,
            s.id AS student_id, s.student_code, s.full_name AS student_name,
            s.class_name, s.section, s.roll_number,
            pr.guardian_name, pr.phone_number,
            fa.pending_amount, fa.status AS assignment_status,
            fs.name AS fee_structure_name, fs.term_name, fs.academic_year
        FROM receipts r
        JOIN payments p ON p.id = r.payment_id
        JOIN students s ON s.id = r.student_id
        JOIN parents pr ON pr.id = s.parent_id
        JOIN fee_assignments fa ON fa.id = r.fee_assignment_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
        WHERE r.receipt_number = ?
        """,
        (receipt_number,),
    ).fetchone()
    return dict(row) if row else None


def _initiate_upi_core(conn, payload: PaymentInitiateRequest, actor: str) -> dict[str, Any]:
    fa = conn.execute(
        """
        SELECT fa.*, s.student_code, s.full_name AS student_name, s.class_name, s.section,
               fs.term_name, fs.name AS fee_structure_name
        FROM fee_assignments fa
        JOIN students s ON s.id = fa.student_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
        WHERE fa.id = ? AND s.is_active = 1
        """,
        (payload.fee_assignment_id,),
    ).fetchone()
    if not fa:
        raise HTTPException(status_code=404, detail="Active fee assignment not found.")

    pending = round(float(fa["pending_amount"]), 2)
    if pending <= 0 or fa["status"] == "PAID":
        raise HTTPException(status_code=400, detail="This fee assignment is already fully paid.")

    req_amount = round(float(payload.amount), 2)
    if req_amount > pending:
        raise HTTPException(
            status_code=400,
            detail=f"Requested amount (INR {req_amount:.2f}) exceeds pending balance (INR {pending:.2f}).",
        )

    pay_ref = f"PAY-DEMO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    upi_url = build_upi_intent_url(pay_ref, req_amount, fa["student_code"], fa["term_name"])
    qr_b64 = generate_qr_base64(upi_url)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    cur = conn.execute(
        """
        INSERT INTO payments (
            payment_reference, fee_assignment_id, student_id, amount, payment_method,
            status, upi_vpa, upi_intent_url, gateway_mode, initiated_by, remarks, initiated_at
        )
        VALUES (?, ?, ?, ?, ?, 'PENDING', ?, ?, 'SANDBOX_DEMO', ?, ?, ?)
        """,
        (
            pay_ref,
            fa["id"],
            fa["student_id"],
            req_amount,
            payload.payment_method,
            settings.SCHOOL_UPI_VPA,
            upi_url,
            sanitize_text(actor, 50),
            sanitize_text(payload.remarks, 200) or "Sandbox UPI Demo Payment",
            now_str,
        ),
    )

    log_audit(
        conn,
        actor,
        "INITIATE_UPI_DEMO",
        "PAYMENT",
        pay_ref,
        f"Initiated PENDING UPI payment INR {req_amount:.2f} for {fa['student_code']}",
    )

    return {
        "payment_id": cur.lastrowid,
        "payment_reference": pay_ref,
        "status": "PENDING",
        "gateway_mode": "SANDBOX_DEMO",
        "sandbox_notice": "SANDBOX DEMO ONLY: Payment remains PENDING until explicitly confirmed.",
        "amount": req_amount,
        "student_code": fa["student_code"],
        "student_name": fa["student_name"],
        "class_section": f"{fa['class_name']}-{fa['section']}",
        "term_name": fa["term_name"],
        "upi_vpa": settings.SCHOOL_UPI_VPA,
        "upi_intent_url": upi_url,
        "qr_image_base64": qr_b64,
    }


def _confirm_upi_core(conn, payload: PaymentConfirmRequest, actor: str) -> dict[str, Any]:
    payment = conn.execute(
        """
        SELECT p.*, s.student_code, s.full_name AS student_name, s.class_name, s.section,
               fa.pending_amount, fa.amount_paid, fa.net_payable, fa.due_date, fs.term_name
        FROM payments p
        JOIN students s ON s.id = p.student_id
        JOIN fee_assignments fa ON fa.id = p.fee_assignment_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
        WHERE p.payment_reference = ?
        """,
        (payload.payment_reference,),
    ).fetchone()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment reference not found.")

    if payment["status"] != "PENDING":
        raise HTTPException(
            status_code=409,
            detail=f"Payment {payment['payment_reference']} is already finalized with status '{payment['status']}'.",
        )

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    if payload.outcome != "SUCCESS":
        reason = sanitize_text(payload.failure_reason, 200) or f"Simulated sandbox {payload.outcome.lower()}"
        conn.execute(
            """
            UPDATE payments
            SET status = ?, remarks = ?, confirmed_at = ?
            WHERE id = ?
            """,
            (payload.outcome, reason, now_str, payment["id"]),
        )
        log_audit(conn, actor, f"PAYMENT_{payload.outcome}", "PAYMENT", payment["payment_reference"], reason)
        return {
            "payment_reference": payment["payment_reference"],
            "status": payload.outcome,
            "message": f"Payment marked as {payload.outcome}. Fee dues were NOT credited.",
            "receipt": None,
        }

    # Validate pending amount hasn't dropped below payment amount in the meantime
    current_pending = round(float(payment["pending_amount"]), 2)
    pay_amt = round(float(payment["amount"]), 2)
    if pay_amt > current_pending:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot confirm payment: amount INR {pay_amt:.2f} exceeds current pending INR {current_pending:.2f}.",
        )

    gw_txn_id = sanitize_text(payload.gateway_txn_id, 80) or f"SANDBOX-UPI-{uuid.uuid4().hex[:10].upper()}"

    conn.execute(
        """
        UPDATE payments
        SET status = 'SUCCESS', gateway_txn_id = ?, confirmed_at = ?
        WHERE id = ?
        """,
        (gw_txn_id, now_str, payment["id"]),
    )

    new_paid = round(float(payment["amount_paid"]) + pay_amt, 2)
    new_pending = round(max(0.0, float(payment["net_payable"]) - new_paid), 2)
    if new_pending <= 0:
        new_status = "PAID"
    elif payment["due_date"] < datetime.now(timezone.utc).strftime("%Y-%m-%d"):
        new_status = "PARTIAL"
    else:
        new_status = "PARTIAL"

    conn.execute(
        """
        UPDATE fee_assignments
        SET amount_paid = ?, pending_amount = ?, status = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_paid, new_pending, new_status, now_str, payment["fee_assignment_id"]),
    )

    receipt = create_receipt_for_payment(
        conn=conn,
        payment_id=payment["id"],
        student_id=payment["student_id"],
        fee_assignment_id=payment["fee_assignment_id"],
        amount_paid=pay_amt,
        payment_method=payment["payment_method"],
        transaction_reference=gw_txn_id,
        issued_by=actor,
    )

    # Automatic payment confirmation notification
    sms_msg = (
        f"[VIDYA CBSE] Paid: INR {pay_amt:,.0f} recd for {payment['student_name']} "
        f"({payment['student_code']}) {payment['term_name']}. Rcpt {receipt['receipt_number']}."
    )
    dispatch_notification(
        conn=conn,
        title=f"Fee Payment Confirmation - {receipt['receipt_number']}",
        category="PAYMENT_CONFIRMATION",
        message_body=(
            f"Confirmed receipt of INR {pay_amt:,.2f} for {payment['student_name']} "
            f"(Class {payment['class_name']}-{payment['section']}) towards {payment['term_name']}. "
            f"Receipt Number: {receipt['receipt_number']} | Txn Ref: {gw_txn_id}."
        ),
        sms_body=sms_msg,
        target_type="STUDENT",
        target_class=None,
        target_section=None,
        target_student_id=payment["student_id"],
        channel_mode="AUTO_HYBRID",
        created_by="SYSTEM_AUTO",
    )

    log_audit(
        conn,
        actor,
        "CONFIRM_UPI_PAYMENT",
        "PAYMENT",
        payment["payment_reference"],
        f"Confirmed INR {pay_amt:.2f}; Receipt {receipt['receipt_number']}",
    )

    return {
        "payment_reference": payment["payment_reference"],
        "status": "SUCCESS",
        "gateway_txn_id": gw_txn_id,
        "message": "Payment confirmed and official digital receipt generated.",
        "receipt": receipt,
        "updated_pending_amount": new_pending,
        "updated_fee_status": new_status,
    }


@router.post("/payments/initiate")
def initiate_upi_payment(
    payload: PaymentInitiateRequest,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Admin-assisted UPI payment link & QR initiation (stays PENDING until confirmed)."""
    with db_session() as conn:
        return _initiate_upi_core(conn, payload, admin["username"])


@router.post("/payments/confirm")
def confirm_upi_payment(
    payload: PaymentConfirmRequest,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Validate and confirm or fail a PENDING sandbox UPI payment."""
    with db_session() as conn:
        return _confirm_upi_core(conn, payload, admin["username"])


@router.post("/payments/counter", status_code=status.HTTP_201_CREATED)
def record_counter_payment(
    payload: CounterPaymentRequest,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Record a verified Cash, Cheque, or Bank Transfer payment at the school office counter."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        fa = conn.execute(
            """
            SELECT fa.*, s.student_code, s.full_name AS student_name, s.class_name, s.section, fs.term_name
            FROM fee_assignments fa
            JOIN students s ON s.id = fa.student_id
            JOIN fee_structures fs ON fs.id = fa.fee_structure_id
            WHERE fa.id = ? AND s.is_active = 1
            """,
            (payload.fee_assignment_id,),
        ).fetchone()
        if not fa:
            raise HTTPException(status_code=404, detail="Fee assignment not found.")

        pending = round(float(fa["pending_amount"]), 2)
        amt = round(float(payload.amount), 2)
        if pending <= 0:
            raise HTTPException(status_code=400, detail="Fee assignment is already fully paid.")
        if amt > pending:
            raise HTTPException(status_code=400, detail=f"Amount exceeds pending balance INR {pending:.2f}.")

        pay_ref = f"OFF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        txn_ref = sanitize_text(payload.reference_note, 80) or f"COUNTER-{uuid.uuid4().hex[:8].upper()}"

        cur = conn.execute(
            """
            INSERT INTO payments (
                payment_reference, fee_assignment_id, student_id, amount, payment_method,
                status, gateway_mode, gateway_txn_id, initiated_by, remarks, initiated_at, confirmed_at
            )
            VALUES (?, ?, ?, ?, ?, 'SUCCESS', 'SCHOOL_COUNTER', ?, ?, ?, ?, ?)
            """,
            (
                pay_ref,
                fa["id"],
                fa["student_id"],
                amt,
                payload.payment_method,
                txn_ref,
                admin["username"],
                f"Office counter {payload.payment_method} collection",
                now_str,
                now_str,
            ),
        )
        new_paid = round(float(fa["amount_paid"]) + amt, 2)
        new_pending = round(max(0.0, float(fa["net_payable"]) - new_paid), 2)
        new_status = "PAID" if new_pending <= 0 else "PARTIAL"

        conn.execute(
            """
            UPDATE fee_assignments
            SET amount_paid = ?, pending_amount = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_paid, new_pending, new_status, now_str, fa["id"]),
        )

        receipt = create_receipt_for_payment(
            conn=conn,
            payment_id=cur.lastrowid,
            student_id=fa["student_id"],
            fee_assignment_id=fa["id"],
            amount_paid=amt,
            payment_method=payload.payment_method,
            transaction_reference=txn_ref,
            issued_by=admin["username"],
        )

        log_audit(conn, admin["username"], "COUNTER_PAYMENT", "PAYMENT", pay_ref, f"Receipt {receipt['receipt_number']}")

    return {
        "message": "Counter payment recorded and receipt issued.",
        "payment_reference": pay_ref,
        "receipt": receipt,
        "updated_pending_amount": new_pending,
        "updated_fee_status": new_status,
    }


@router.get("/payments/{payment_reference}/qr")
def get_payment_qr_png(payment_reference: str) -> Response:
    """Return PNG QR image for a UPI payment reference."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT upi_intent_url FROM payments WHERE payment_reference = ?",
            (payment_reference,),
        ).fetchone()
        if not row or not row["upi_intent_url"]:
            raise HTTPException(status_code=404, detail="UPI QR not found for this payment reference.")
        png_bytes = generate_qr_png_bytes(row["upi_intent_url"])
    return Response(content=png_bytes, media_type="image/png")


@router.get("/receipts/{receipt_number}")
def get_receipt(receipt_number: str) -> dict[str, Any]:
    """Retrieve structured details for a generated receipt."""
    with db_session() as conn:
        detail = _load_receipt_detail(conn, receipt_number)
    if not detail:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    return {"receipt": detail}


@router.get("/receipts/{receipt_number}/pdf")
def download_receipt_pdf(receipt_number: str) -> Response:
    """Download official PDF receipt generated by ReportLab."""
    with db_session() as conn:
        detail = _load_receipt_detail(conn, receipt_number)
    if not detail:
        raise HTTPException(status_code=404, detail="Receipt not found.")
    pdf_bytes = build_receipt_pdf(detail)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{receipt_number}.pdf"'},
    )
