"""DPDP Act parental consent & privacy governance routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.schemas import ConsentUpdateRequest
from backend.security import get_current_admin, log_audit, require_roles, sanitize_text
from database.db import db_session

router = APIRouter(prefix="/api/privacy", tags=["DPDP Privacy & Security"])


@router.get("/consents")
def list_consents(
    search: str = Query(default=""),
    granted_filter: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """Audit parental consent records across students and purposes."""
    clauses = ["s.is_active = 1"]
    params: list[Any] = []

    if search.strip():
        q = f"%{sanitize_text(search, 80).lower()}%"
        clauses.append("(lower(s.student_code) LIKE ? OR lower(s.full_name) LIKE ? OR lower(p.guardian_name) LIKE ?)")
        params.extend([q, q, q])

    if granted_filter in {"0", "1"}:
        clauses.append("cr.consent_granted = ?")
        params.append(int(granted_filter))

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size

    with db_session() as conn:
        summary = conn.execute(
            """
            SELECT
                COUNT(*) AS total_records,
                SUM(CASE WHEN consent_granted = 1 THEN 1 ELSE 0 END) AS granted_count,
                SUM(CASE WHEN consent_granted = 0 THEN 1 ELSE 0 END) AS pending_or_withdrawn_count
            FROM consent_records
            """
        ).fetchone()

        total = conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM consent_records cr
            JOIN students s ON s.id = cr.student_id
            JOIN parents p ON p.id = cr.parent_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()["cnt"]

        rows = conn.execute(
            f"""
            SELECT cr.*, s.student_code, s.full_name AS student_name, s.class_name, s.section,
                   p.guardian_name, p.phone_number
            FROM consent_records cr
            JOIN students s ON s.id = cr.student_id
            JOIN parents p ON p.id = cr.parent_id
            WHERE {where_sql}
            ORDER BY cr.consent_granted ASC, cr.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

        audit_logs = [
            dict(r)
            for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 15").fetchall()
        ]

    return {
        "disclaimer": (
            "Privacy-conscious DPDP Act demonstration using synthetic sample records only. "
            "This prototype is not a formal legal compliance certification."
        ),
        "summary": dict(summary),
        "items": [dict(r) for r in rows],
        "audit_logs": audit_logs,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.put("/consents/{consent_id}")
def admin_update_consent(
    consent_id: int,
    payload: ConsentUpdateRequest,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Update parental consent status with audit logging."""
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
                sanitize_text(payload.notes, 250) or f"Updated by {admin['username']}",
                consent_id,
            ),
        )
        log_audit(conn, admin["username"], "UPDATE_CONSENT", "CONSENT", consent_id, f"granted={payload.consent_granted}")
    return {"message": "Consent record updated.", "id": consent_id}
