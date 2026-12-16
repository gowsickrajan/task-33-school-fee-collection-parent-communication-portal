"""Parent communication routes: announcements, SMS preview, and delivery tracking."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.schemas import NotificationCreate
from backend.security import get_current_admin, log_audit, sanitize_text
from backend.services.notification_service import dispatch_notification, format_sms_message
from database.db import db_session

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(
    category: str = Query(default=""),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """List notification campaigns with aggregated delivery counts."""
    clauses = ["1=1"]
    params: list[Any] = []
    if category.strip():
        clauses.append("n.category = ?")
        params.append(category.strip().upper())

    where_sql = " AND ".join(clauses)
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT
                n.*,
                COUNT(nd.id) AS total_recipients,
                SUM(CASE WHEN nd.status IN ('DELIVERED', 'READ') THEN 1 ELSE 0 END) AS delivered_count,
                SUM(CASE WHEN nd.status = 'READ' THEN 1 ELSE 0 END) AS read_count,
                SUM(CASE WHEN nd.status = 'FAILED' THEN 1 ELSE 0 END) AS failed_count,
                SUM(CASE WHEN nd.channel_used = 'SMS_BASIC' THEN 1 ELSE 0 END) AS sms_basic_count,
                SUM(CASE WHEN nd.channel_used = 'APP_WEB' THEN 1 ELSE 0 END) AS app_web_count
            FROM notifications n
            LEFT JOIN notification_deliveries nd ON nd.notification_id = n.id
            WHERE {where_sql}
            GROUP BY n.id
            ORDER BY n.id DESC
            LIMIT 50
            """,
            params,
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/preview-sms")
def preview_sms(
    title: str = Query(..., min_length=1, max_length=120),
    category: str = Query(default="EVENT"),
    message_body: str = Query(..., min_length=1, max_length=1000),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """Preview the 160-char SMS-friendly version for basic-phone users."""
    sms_text = format_sms_message(title, message_body, category)
    return {"sms_text": sms_text, "length": len(sms_text), "max_length": 160}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_and_send_notification(
    payload: NotificationCreate,
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """Create and dispatch a parent notification with same-day delivery tracking."""
    if payload.target_type == "CLASS" and not payload.target_class:
        raise HTTPException(status_code=400, detail="Target class is required when target_type is CLASS.")
    if payload.target_type == "STUDENT" and not payload.target_student_id:
        raise HTTPException(status_code=400, detail="Target student ID is required when target_type is STUDENT.")

    with db_session() as conn:
        result = dispatch_notification(
            conn=conn,
            title=sanitize_text(payload.title, 120),
            category=payload.category,
            message_body=sanitize_text(payload.message_body, 1000),
            sms_body=sanitize_text(payload.sms_body, 160) if payload.sms_body else None,
            target_type=payload.target_type,
            target_class=payload.target_class.strip().upper() if payload.target_class else None,
            target_section=payload.target_section.strip().upper() if payload.target_section else None,
            target_student_id=payload.target_student_id,
            channel_mode=payload.channel_mode,
            created_by=admin["username"],
        )
        log_audit(
            conn,
            admin["username"],
            "SEND_NOTIFICATION",
            "NOTIFICATION",
            result["notification_id"],
            f"{payload.category}: {result['total_dispatched']} recipients",
        )
    return result


@router.get("/{notification_id}/deliveries")
def list_notification_deliveries(
    notification_id: int,
    status_filter: str = Query(default=""),
    channel_filter: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """View per-recipient delivery status records for a notification campaign."""
    clauses = ["nd.notification_id = ?"]
    params: list[Any] = [notification_id]

    if status_filter.strip():
        clauses.append("nd.status = ?")
        params.append(status_filter.strip().upper())

    if channel_filter.strip():
        clauses.append("nd.channel_used = ?")
        params.append(channel_filter.strip().upper())

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size

    with db_session() as conn:
        notif = conn.execute("SELECT * FROM notifications WHERE id = ?", (notification_id,)).fetchone()
        if not notif:
            raise HTTPException(status_code=404, detail="Notification not found.")

        total = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM notification_deliveries nd WHERE {where_sql}",
            params,
        ).fetchone()["cnt"]

        rows = conn.execute(
            f"""
            SELECT nd.*, s.student_code, s.full_name AS student_name, s.class_name, s.section,
                   p.guardian_name, p.device_type
            FROM notification_deliveries nd
            JOIN students s ON s.id = nd.student_id
            JOIN parents p ON p.id = nd.parent_id
            WHERE {where_sql}
            ORDER BY CASE nd.status WHEN 'FAILED' THEN 1 ELSE 2 END, nd.id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "notification": dict(notif),
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }
