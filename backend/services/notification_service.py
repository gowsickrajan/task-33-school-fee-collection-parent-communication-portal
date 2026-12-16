"""Parent notification formatter and safe mock SMS/Push delivery service.

Supports:
- SMS-friendly 160-character plain-text formatting for basic-phone parents
- Hybrid routing (App/Web for smartphone parents, SMS for basic-phone parents)
- DPDP parental communication consent verification
- Same-day delivery tracking via a clearly labelled mock provider
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any


def format_sms_message(title: str, body: str, category: str) -> str:
    """Create a concise <=160 character ASCII SMS message for basic mobile phones."""
    prefix_map = {
        "FEE_REMINDER": "[VIDYA CBSE] Fee Due:",
        "PAYMENT_CONFIRMATION": "[VIDYA CBSE] Paid:",
        "HOMEWORK": "[VIDYA CBSE] HW:",
        "EXAM": "[VIDYA CBSE] Exam:",
        "EVENT": "[VIDYA CBSE] Event:",
    }
    prefix = prefix_map.get(category, "[VIDYA CBSE]")
    clean_body = " ".join(body.split())
    candidate = f"{prefix} {clean_body}"
    if len(candidate) <= 160:
        return candidate
    short_title = " ".join(title.split())
    candidate2 = f"{prefix} {short_title} - {clean_body}"
    return candidate2[:157].rstrip() + "..."


def dispatch_notification(
    conn: sqlite3.Connection,
    title: str,
    category: str,
    message_body: str,
    sms_body: str | None,
    target_type: str,
    target_class: str | None,
    target_section: str | None,
    target_student_id: int | None,
    channel_mode: str,
    created_by: str,
) -> dict[str, Any]:
    """Persist a notification and simulate same-day delivery to targeted parents."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    final_sms = (sms_body or "").strip() or format_sms_message(title, message_body, category)
    if len(final_sms) > 160:
        final_sms = final_sms[:157] + "..."

    cur = conn.execute(
        """
        INSERT INTO notifications (
            title, category, message_body, sms_body, target_type, target_class,
            target_section, channel_mode, created_by, created_at, scheduled_date, is_same_day_sla
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (
            title,
            category,
            message_body,
            final_sms,
            target_type,
            target_class,
            target_section,
            channel_mode,
            created_by,
            now_str,
            today_str,
        ),
    )
    notification_id = cur.lastrowid

    # Select recipients while respecting active status & DPDP communication consent (except mandatory payment receipts)
    base_sql = """
        SELECT s.id AS student_id, s.student_code, s.full_name, s.class_name, s.section,
               p.id AS parent_id, p.guardian_name, p.phone_number, p.preferred_channel,
               COALESCE(cr.consent_granted, 1) AS comm_consent
        FROM students s
        JOIN parents p ON p.id = s.parent_id
        LEFT JOIN consent_records cr
          ON cr.student_id = s.id AND cr.parent_id = p.id AND cr.purpose = 'PARENT_COMMUNICATION'
        WHERE s.is_active = 1
    """
    params: list[Any] = []

    if target_type == "CLASS" and target_class:
        base_sql += " AND s.class_name = ?"
        params.append(target_class)
        if target_section:
            base_sql += " AND s.section = ?"
            params.append(target_section)
    elif target_type == "STUDENT" and target_student_id:
        base_sql += " AND s.id = ?"
        params.append(target_student_id)
    elif target_type == "UNPAID_ONLY":
        base_sql += """
            AND EXISTS (
                SELECT 1 FROM fee_assignments fa
                WHERE fa.student_id = s.id AND fa.status IN ('PENDING', 'PARTIAL', 'OVERDUE')
            )
        """

    recipients = conn.execute(base_sql, params).fetchall()

    delivery_rows = []
    delivered_count = 0
    sms_count = 0
    app_count = 0
    skipped_no_consent = 0

    for rec in recipients:
        if category != "PAYMENT_CONFIRMATION" and rec["comm_consent"] == 0:
            skipped_no_consent += 1
            continue

        if channel_mode == "SMS_ONLY":
            channel_used = "SMS_BASIC"
        elif channel_mode == "APP_WEB_ONLY":
            channel_used = "APP_WEB"
        else:
            channel_used = "SMS_BASIC" if rec["preferred_channel"] == "SMS" else "APP_WEB"

        if channel_used == "SMS_BASIC":
            sms_count += 1
        else:
            app_count += 1

        msg_id = f"MOCK-{notification_id}-{uuid.uuid4().hex[:10].upper()}"
        status = "DELIVERED"
        delivered_count += 1

        delivery_rows.append(
            (
                notification_id,
                rec["parent_id"],
                rec["student_id"],
                rec["phone_number"],
                channel_used,
                final_sms,
                status,
                "MOCK_SMS_PUSH_GATEWAY",
                msg_id,
                now_str,
                now_str,
                None,
            )
        )

    if delivery_rows:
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

    return {
        "notification_id": notification_id,
        "title": title,
        "category": category,
        "sms_preview": final_sms,
        "total_dispatched": len(delivery_rows),
        "delivered_count": delivered_count,
        "sms_basic_phone_count": sms_count,
        "app_web_count": app_count,
        "skipped_dpdp_no_consent": skipped_no_consent,
        "provider_mode": "MOCK_SMS_PUSH_GATEWAY",
        "same_day_sla": True,
    }
