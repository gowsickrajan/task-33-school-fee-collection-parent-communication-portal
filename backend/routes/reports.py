"""Unpaid Fee Report (with CSV/PDF export) and School Analytics Reports."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from backend.security import get_current_admin, sanitize_text
from backend.services.receipt_service import build_unpaid_report_pdf
from database.db import db_session

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])

SORT_COLUMNS = {
    "days_overdue": "days_overdue",
    "pending_amount": "fa.pending_amount",
    "student_name": "s.full_name",
    "class_name": "s.class_name",
    "due_date": "fa.due_date",
}


def _query_unpaid_rows(
    conn,
    search: str,
    class_name: str,
    status_filter: str,
    min_days_overdue: int,
    sort_by: str,
    sort_dir: str,
) -> list[dict[str, Any]]:
    clauses = ["s.is_active = 1", "fa.status IN ('PENDING', 'PARTIAL', 'OVERDUE')", "fa.pending_amount > 0"]
    params: list[Any] = []

    if search.strip():
        q = f"%{sanitize_text(search, 80).lower()}%"
        clauses.append("(lower(s.student_code) LIKE ? OR lower(s.full_name) LIKE ? OR lower(p.guardian_name) LIKE ? OR p.phone_number LIKE ?)")
        params.extend([q, q, q, q])

    if class_name.strip():
        clauses.append("s.class_name = ?")
        params.append(class_name.strip().upper())

    if status_filter.strip():
        clauses.append("fa.status = ?")
        params.append(status_filter.strip().upper())

    if min_days_overdue > 0:
        clauses.append("MAX(0, CAST(julianday('now') - julianday(fa.due_date) AS INTEGER)) >= ?")
        params.append(min_days_overdue)

    where_sql = " AND ".join(clauses)
    col = SORT_COLUMNS.get(sort_by, "days_overdue")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    rows = conn.execute(
        f"""
        SELECT
            fa.id AS fee_assignment_id,
            s.id AS student_id,
            s.student_code,
            s.full_name AS student_name,
            s.class_name,
            s.section,
            p.guardian_name,
            p.phone_number,
            p.preferred_channel,
            fs.term_name,
            fa.net_payable,
            fa.amount_paid,
            fa.pending_amount,
            fa.due_date,
            MAX(0, CAST(julianday('now') - julianday(fa.due_date) AS INTEGER)) AS days_overdue,
            fa.status
        FROM fee_assignments fa
        JOIN students s ON s.id = fa.student_id
        JOIN parents p ON p.id = s.parent_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
        WHERE {where_sql}
        ORDER BY {col} {direction}, s.student_code ASC
        """,
        params,
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("/unpaid")
def unpaid_fee_report(
    search: str = Query(default="", max_length=80),
    class_name: str = Query(default=""),
    status_filter: str = Query(default=""),
    min_days_overdue: int = Query(default=0, ge=0),
    sort_by: str = Query(default="days_overdue"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=200),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """Office report of all students with unpaid, partial, or overdue fees."""
    with db_session() as conn:
        all_rows = _query_unpaid_rows(conn, search, class_name, status_filter, min_days_overdue, sort_by, sort_dir)

    total = len(all_rows)
    total_pending = round(sum(r["pending_amount"] for r in all_rows), 2)
    overdue_count = sum(1 for r in all_rows if r["days_overdue"] > 0)
    offset = (page - 1) * page_size
    paged = all_rows[offset : offset + page_size]

    return {
        "summary": {
            "total_unpaid_records": total,
            "overdue_records": overdue_count,
            "total_pending_amount": total_pending,
        },
        "items": paged,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/unpaid/export/csv")
def export_unpaid_csv(
    search: str = Query(default=""),
    class_name: str = Query(default=""),
    status_filter: str = Query(default=""),
    min_days_overdue: int = Query(default=0, ge=0),
    sort_by: str = Query(default="days_overdue"),
    sort_dir: str = Query(default="desc"),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> Response:
    """Export filtered unpaid fee report as CSV."""
    with db_session() as conn:
        rows = _query_unpaid_rows(conn, search, class_name, status_filter, min_days_overdue, sort_by, sort_dir)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Student ID", "Student Name", "Class", "Section", "Guardian Name", "Parent Contact",
        "Term", "Total Fee (INR)", "Amount Paid (INR)", "Pending Amount (INR)",
        "Due Date", "Days Overdue", "Payment Status", "Preferred Channel",
    ])
    for r in rows:
        writer.writerow([
            r["student_code"], r["student_name"], r["class_name"], r["section"],
            r["guardian_name"], r["phone_number"], r["term_name"],
            f"{r['net_payable']:.2f}", f"{r['amount_paid']:.2f}", f"{r['pending_amount']:.2f}",
            r["due_date"], r["days_overdue"], r["status"], r["preferred_channel"],
        ])

    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="unpaid_fee_report.csv"'},
    )


@router.get("/unpaid/export/pdf")
def export_unpaid_pdf(
    search: str = Query(default=""),
    class_name: str = Query(default=""),
    status_filter: str = Query(default=""),
    min_days_overdue: int = Query(default=0, ge=0),
    sort_by: str = Query(default="days_overdue"),
    sort_dir: str = Query(default="desc"),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> Response:
    """Export filtered unpaid fee report as printable PDF."""
    with db_session() as conn:
        rows = _query_unpaid_rows(conn, search, class_name, status_filter, min_days_overdue, sort_by, sort_dir)

    summary = {"total_pending": round(sum(r["pending_amount"] for r in rows), 2)}
    pdf_bytes = build_unpaid_report_pdf(rows, summary)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="unpaid_fee_report.pdf"'},
    )


@router.get("/analytics")
def comprehensive_analytics(admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
    """Provide all 7 required analytics reports for school management."""
    with db_session() as conn:
        daily_collection = [
            dict(r)
            for r in conn.execute(
                """
                SELECT substr(confirmed_at, 1, 10) AS collection_date,
                       COUNT(*) AS transactions,
                       COALESCE(SUM(amount), 0) AS total_amount
                FROM payments
                WHERE status = 'SUCCESS' AND confirmed_at IS NOT NULL
                GROUP BY substr(confirmed_at, 1, 10)
                ORDER BY collection_date DESC
                LIMIT 30
                """
            ).fetchall()
        ]

        term_collection = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fs.academic_year, fs.term_name,
                       COUNT(fa.id) AS total_assignments,
                       SUM(CASE WHEN fa.status = 'PAID' THEN 1 ELSE 0 END) AS paid_count,
                       SUM(CASE WHEN fa.status != 'PAID' THEN 1 ELSE 0 END) AS unpaid_count,
                       COALESCE(SUM(fa.net_payable), 0) AS total_billed,
                       COALESCE(SUM(fa.amount_paid), 0) AS total_collected,
                       COALESCE(SUM(fa.pending_amount), 0) AS total_outstanding
                FROM fee_assignments fa
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                GROUP BY fs.academic_year, fs.term_name
                ORDER BY fs.due_date DESC
                """
            ).fetchall()
        ]

        outstanding_by_group = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fs.class_group,
                       COUNT(fa.id) AS unpaid_students,
                       COALESCE(SUM(fa.pending_amount), 0) AS pending_amount
                FROM fee_assignments fa
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                WHERE fa.pending_amount > 0
                GROUP BY fs.class_group
                ORDER BY pending_amount DESC
                """
            ).fetchall()
        ]

        late_payment_report = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fs.term_name,
                       COUNT(fa.id) AS total_students,
                       SUM(CASE WHEN fa.status = 'PAID' AND fa.late_fee = 0 THEN 1 ELSE 0 END) AS paid_on_time,
                       SUM(CASE WHEN fa.status = 'PAID' AND fa.late_fee > 0 THEN 1 ELSE 0 END) AS paid_late,
                       SUM(CASE WHEN fa.status IN ('OVERDUE', 'PARTIAL') THEN 1 ELSE 0 END) AS currently_overdue,
                       ROUND(100.0 * SUM(CASE WHEN fa.late_fee > 0 OR fa.status = 'OVERDUE' THEN 1 ELSE 0 END) / MAX(1, COUNT(fa.id)), 1) AS late_or_overdue_pct
                FROM fee_assignments fa
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                GROUP BY fs.term_name
                ORDER BY fs.due_date DESC
                """
            ).fetchall()
        ]

        class_wise = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.class_name,
                       COUNT(DISTINCT s.id) AS students,
                       COALESCE(SUM(fa.net_payable), 0) AS billed,
                       COALESCE(SUM(fa.amount_paid), 0) AS collected,
                       COALESCE(SUM(fa.pending_amount), 0) AS pending,
                       ROUND(100.0 * COALESCE(SUM(fa.amount_paid), 0) / MAX(1, COALESCE(SUM(fa.net_payable), 0)), 1) AS collection_rate_pct
                FROM students s
                JOIN fee_assignments fa ON fa.student_id = s.id
                WHERE s.is_active = 1
                GROUP BY s.class_name
                ORDER BY CASE s.class_name
                    WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4
                    WHEN 'V' THEN 5 WHEN 'VI' THEN 6 WHEN 'VII' THEN 7 WHEN 'VIII' THEN 8
                    WHEN 'IX' THEN 9 WHEN 'X' THEN 10 WHEN 'XI' THEN 11 WHEN 'XII' THEN 12
                END
                """
            ).fetchall()
        ]

        payment_methods = [
            dict(r)
            for r in conn.execute(
                """
                SELECT payment_method,
                       COUNT(*) AS transactions,
                       COALESCE(SUM(amount), 0) AS total_amount
                FROM payments
                WHERE status = 'SUCCESS'
                GROUP BY payment_method
                ORDER BY total_amount DESC
                """
            ).fetchall()
        ]

        notification_delivery = [
            dict(r)
            for r in conn.execute(
                """
                SELECT channel_used,
                       status,
                       COUNT(*) AS message_count
                FROM notification_deliveries
                GROUP BY channel_used, status
                ORDER BY channel_used, status
                """
            ).fetchall()
        ]

    return {
        "daily_collection_report": daily_collection,
        "term_collection_report": term_collection,
        "outstanding_fee_report": outstanding_by_group,
        "late_payment_report": late_payment_report,
        "class_wise_collection": class_wise,
        "payment_method_breakdown": payment_methods,
        "notification_delivery_report": notification_delivery,
    }
