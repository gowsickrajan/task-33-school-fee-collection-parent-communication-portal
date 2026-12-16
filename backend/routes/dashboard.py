"""Admin dashboard KPIs, charts, recent transactions, and notification metrics."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.security import get_current_admin
from database.db import db_session

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
    """Return comprehensive KPIs and chart data for the Admin Dashboard."""
    with db_session() as conn:
        total_students = conn.execute(
            "SELECT COUNT(*) AS cnt FROM students WHERE is_active = 1"
        ).fetchone()["cnt"]

        # Focus on latest active term (Term 2) for current term metrics, plus all-time totals
        latest_term_row = conn.execute(
            """
            SELECT term_name FROM fee_structures
            WHERE is_active = 1
            ORDER BY due_date DESC
            LIMIT 1
            """
        ).fetchone()
        active_term = latest_term_row["term_name"] if latest_term_row else "Term 2"

        term_stats = conn.execute(
            """
            SELECT
                COUNT(DISTINCT fa.student_id) AS assigned_students,
                COALESCE(SUM(fa.amount_paid), 0) AS term_collected,
                COALESCE(SUM(fa.pending_amount), 0) AS term_pending,
                COALESCE(SUM(fa.net_payable), 0) AS term_net_payable,
                SUM(CASE WHEN fa.status = 'PAID' THEN 1 ELSE 0 END) AS paid_students,
                SUM(CASE WHEN fa.status IN ('PENDING', 'PARTIAL', 'OVERDUE') THEN 1 ELSE 0 END) AS unpaid_students,
                SUM(CASE WHEN fa.status = 'OVERDUE' THEN 1 ELSE 0 END) AS overdue_students,
                SUM(CASE WHEN fa.status = 'PARTIAL' THEN 1 ELSE 0 END) AS partial_students,
                SUM(CASE WHEN fa.late_fee > 0 OR fa.status = 'OVERDUE' THEN 1 ELSE 0 END) AS late_or_overdue_count
            FROM fee_assignments fa
            JOIN fee_structures fs ON fs.id = fa.fee_structure_id
            JOIN students s ON s.id = fa.student_id
            WHERE fs.term_name = ? AND s.is_active = 1
            """,
            (active_term,),
        ).fetchone()

        all_collection = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN status = 'SUCCESS' THEN amount ELSE 0 END), 0) AS total_collected_all_terms
            FROM payments
            """
        ).fetchone()["total_collected_all_terms"]

        all_pending = conn.execute(
            """
            SELECT COALESCE(SUM(fa.pending_amount), 0) AS total_pending_all_terms
            FROM fee_assignments fa
            JOIN students s ON s.id = fa.student_id
            WHERE s.is_active = 1
            """
        ).fetchone()["total_pending_all_terms"]

        assigned_cnt = term_stats["assigned_students"] or 1
        late_pct = round((term_stats["late_or_overdue_count"] / assigned_cnt) * 100, 1)

        recent_transactions = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    p.id, p.payment_reference, p.amount, p.payment_method, p.status,
                    p.gateway_mode, p.initiated_at, p.confirmed_at,
                    s.student_code, s.full_name AS student_name, s.class_name, s.section,
                    r.receipt_number
                FROM payments p
                JOIN students s ON s.id = p.student_id
                LEFT JOIN receipts r ON r.payment_id = p.id
                ORDER BY COALESCE(p.confirmed_at, p.initiated_at) DESC, p.id DESC
                LIMIT 8
                """
            ).fetchall()
        ]

        notif_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_deliveries,
                SUM(CASE WHEN status IN ('DELIVERED', 'READ') THEN 1 ELSE 0 END) AS delivered_count,
                SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed_count,
                SUM(CASE WHEN channel_used = 'SMS_BASIC' THEN 1 ELSE 0 END) AS sms_basic_count,
                SUM(CASE WHEN channel_used = 'APP_WEB' THEN 1 ELSE 0 END) AS app_web_count
            FROM notification_deliveries
            """
        ).fetchone()

        total_notifs_sent = conn.execute("SELECT COUNT(*) AS cnt FROM notifications").fetchone()["cnt"]
        same_day_notifs = conn.execute("SELECT COUNT(*) AS cnt FROM notifications WHERE is_same_day_sla = 1").fetchone()["cnt"]

        class_wise = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    s.class_name,
                    COUNT(DISTINCT s.id) AS student_count,
                    COALESCE(SUM(fa.amount_paid), 0) AS collected,
                    COALESCE(SUM(fa.pending_amount), 0) AS pending
                FROM students s
                JOIN fee_assignments fa ON fa.student_id = s.id
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                WHERE s.is_active = 1 AND fs.term_name = ?
                GROUP BY s.class_name
                ORDER BY CASE s.class_name
                    WHEN 'I' THEN 1 WHEN 'II' THEN 2 WHEN 'III' THEN 3 WHEN 'IV' THEN 4
                    WHEN 'V' THEN 5 WHEN 'VI' THEN 6 WHEN 'VII' THEN 7 WHEN 'VIII' THEN 8
                    WHEN 'IX' THEN 9 WHEN 'X' THEN 10 WHEN 'XI' THEN 11 WHEN 'XII' THEN 12
                END
                """,
                (active_term,),
            ).fetchall()
        ]

        method_breakdown = [
            dict(r)
            for r in conn.execute(
                """
                SELECT payment_method, COUNT(*) AS txn_count, COALESCE(SUM(amount), 0) AS total_amount
                FROM payments
                WHERE status = 'SUCCESS'
                GROUP BY payment_method
                ORDER BY total_amount DESC
                """
            ).fetchall()
        ]

        daily_trend = [
            dict(r)
            for r in conn.execute(
                """
                SELECT substr(confirmed_at, 1, 10) AS pay_date,
                       COUNT(*) AS txn_count,
                       COALESCE(SUM(amount), 0) AS total_amount
                FROM payments
                WHERE status = 'SUCCESS' AND confirmed_at IS NOT NULL
                GROUP BY substr(confirmed_at, 1, 10)
                ORDER BY pay_date DESC
                LIMIT 14
                """
            ).fetchall()
        ]
        daily_trend.reverse()

        consent_stats = conn.execute(
            """
            SELECT
                COUNT(DISTINCT student_id) AS total_with_records,
                SUM(CASE WHEN purpose = 'PARENT_COMMUNICATION' AND consent_granted = 1 THEN 1 ELSE 0 END) AS comm_consented
            FROM consent_records
            """
        ).fetchone()

        total_deliv = notif_stats["total_deliveries"] or 0
        delivered_cnt = notif_stats["delivered_count"] or 0
        delivery_rate = round((delivered_cnt / total_deliv) * 100, 1) if total_deliv else 100.0

        return {
            "active_term": active_term,
            "kpis": {
                "total_students": total_students,
                "total_fee_collection": round(all_collection, 2),
                "current_term_collection": round(term_stats["term_collected"], 2),
                "total_pending_fees": round(all_pending, 2),
                "current_term_pending": round(term_stats["term_pending"], 2),
                "paid_students": term_stats["paid_students"] or 0,
                "unpaid_students": term_stats["unpaid_students"] or 0,
                "overdue_students": term_stats["overdue_students"] or 0,
                "partial_students": term_stats["partial_students"] or 0,
                "late_payment_percentage": late_pct,
                "same_day_notice_pct": round((same_day_notifs / total_notifs_sent) * 100, 1) if total_notifs_sent else 100.0,
            },
            "notification_status": {
                "total_campaigns": total_notifs_sent,
                "total_deliveries": total_deliv,
                "delivered": delivered_cnt,
                "failed": notif_stats["failed_count"] or 0,
                "delivery_rate_pct": delivery_rate,
                "sms_basic_phone": notif_stats["sms_basic_count"] or 0,
                "app_web": notif_stats["app_web_count"] or 0,
            },
            "privacy_summary": {
                "comm_consented_students": consent_stats["comm_consented"] or 0,
                "total_students": total_students,
            },
            "recent_transactions": recent_transactions,
            "charts": {
                "class_wise_collection": class_wise,
                "payment_method_breakdown": method_breakdown,
                "daily_collection_trend": daily_trend,
            },
        }
