"""Student management CRUD, search, filter, and deactivation routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.schemas import StudentCreate, StudentUpdate
from backend.security import get_current_admin, log_audit, require_roles, sanitize_text
from database.db import db_session

router = APIRouter(prefix="/api/students", tags=["Students"])


def _class_group(class_name: str) -> str:
    if class_name in {"I", "II", "III", "IV", "V"}:
        return "Primary (I-V)"
    if class_name in {"VI", "VII", "VIII"}:
        return "Middle (VI-VIII)"
    if class_name in {"IX", "X"}:
        return "Secondary (IX-X)"
    return "Senior Secondary (XI-XII)"


@router.get("")
def list_students(
    search: str = Query(default="", max_length=80),
    class_name: str = Query(default=""),
    section: str = Query(default=""),
    payment_status: str = Query(default=""),
    include_inactive: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """List students with parent details, latest term fee status, search, and pagination."""
    where_clauses = []
    params: list[Any] = []

    if not include_inactive:
        where_clauses.append("s.is_active = 1")

    if search.strip():
        q = f"%{sanitize_text(search, 80).lower()}%"
        where_clauses.append(
            "(lower(s.student_code) LIKE ? OR lower(s.full_name) LIKE ? OR lower(p.guardian_name) LIKE ? OR p.phone_number LIKE ?)"
        )
        params.extend([q, q, q, q])

    if class_name.strip():
        where_clauses.append("s.class_name = ?")
        params.append(class_name.strip().upper())

    if section.strip():
        where_clauses.append("s.section = ?")
        params.append(section.strip().upper())

    if payment_status.strip():
        st = payment_status.strip().upper()
        if st == "UNPAID":
            where_clauses.append("COALESCE(fa.status, 'PENDING') IN ('PENDING', 'PARTIAL', 'OVERDUE')")
        else:
            where_clauses.append("COALESCE(fa.status, 'PENDING') = ?")
            params.append(st)

    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
    offset = (page - 1) * page_size

    base_join = """
        FROM students s
        JOIN parents p ON p.id = s.parent_id
        LEFT JOIN fee_assignments fa ON fa.id = (
            SELECT fa2.id FROM fee_assignments fa2
            JOIN fee_structures fs2 ON fs2.id = fa2.fee_structure_id
            WHERE fa2.student_id = s.id
            ORDER BY fs2.due_date DESC, fa2.id DESC
            LIMIT 1
        )
        LEFT JOIN fee_structures fs ON fs.id = fa.fee_structure_id
    """

    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS cnt {base_join} WHERE {where_sql}", params).fetchone()["cnt"]

        rows = conn.execute(
            f"""
            SELECT
                s.id, s.student_code, s.full_name, s.class_name, s.section, s.roll_number,
                s.admission_year, s.is_active, s.created_at,
                p.id AS parent_id, p.guardian_name, p.phone_number, p.email,
                p.preferred_channel, p.device_type,
                fa.id AS latest_assignment_id,
                fs.name AS assigned_fee_structure,
                COALESCE(fa.net_payable, 0) AS net_payable,
                COALESCE(fa.amount_paid, 0) AS amount_paid,
                COALESCE(fa.pending_amount, 0) AS pending_amount,
                COALESCE(fa.status, 'UNASSIGNED') AS payment_status,
                fa.due_date
            {base_join}
            WHERE {where_sql}
            ORDER BY s.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{student_id}")
def get_student(student_id: int, admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
    """Get detailed student profile, parent info, fee assignments, payments, and DPDP consents."""
    with db_session() as conn:
        student = conn.execute(
            """
            SELECT s.*, p.guardian_name, p.phone_number, p.email, p.preferred_channel, p.device_type
            FROM students s
            JOIN parents p ON p.id = s.parent_id
            WHERE s.id = ?
            """,
            (student_id,),
        ).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found.")

        assignments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fa.*, fs.name AS fee_structure_name, fs.term_name, fs.academic_year
                FROM fee_assignments fa
                JOIN fee_structures fs ON fs.id = fa.fee_structure_id
                WHERE fa.student_id = ?
                ORDER BY fs.due_date DESC
                """,
                (student_id,),
            ).fetchall()
        ]

        payments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.*, r.receipt_number
                FROM payments p
                LEFT JOIN receipts r ON r.payment_id = p.id
                WHERE p.student_id = ?
                ORDER BY p.initiated_at DESC
                """,
                (student_id,),
            ).fetchall()
        ]

        consents = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM consent_records WHERE student_id = ? ORDER BY purpose",
                (student_id,),
            ).fetchall()
        ]

    return {
        "student": dict(student),
        "fee_assignments": assignments,
        "payments": payments,
        "consents": consents,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Create a new student, link/create parent record, record DPDP consent, and optionally assign current term fee."""
    full_name = sanitize_text(payload.full_name, 100)
    guardian_name = sanitize_text(payload.guardian_name, 100)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    with db_session() as conn:
        # Generate unique student code if omitted
        if payload.student_code:
            student_code = sanitize_text(payload.student_code, 30).upper()
            exists = conn.execute("SELECT id FROM students WHERE student_code = ?", (student_code,)).fetchone()
            if exists:
                raise HTTPException(status_code=409, detail=f"Student ID '{student_code}' already exists.")
        else:
            next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM students").fetchone()["n"]
            student_code = f"CBSE-2026-{next_num:04d}"

        # Prevent duplicate active roll number in the same class & section
        dup_roll = conn.execute(
            """
            SELECT id FROM students
            WHERE class_name = ? AND section = ? AND roll_number = ? AND is_active = 1
            """,
            (payload.class_name, payload.section, payload.roll_number),
        ).fetchone()
        if dup_roll:
            raise HTTPException(
                status_code=409,
                detail=f"Roll number {payload.roll_number} already assigned in Class {payload.class_name}-{payload.section}.",
            )

        # Reuse parent if phone already exists (sibling support), else insert parent
        parent = conn.execute(
            "SELECT id FROM parents WHERE phone_number = ?",
            (payload.phone_number,),
        ).fetchone()
        if parent:
            parent_id = parent["id"]
            conn.execute(
                """
                UPDATE parents
                SET guardian_name = ?, preferred_channel = ?, device_type = ?, updated_at = ?
                WHERE id = ?
                """,
                (guardian_name, payload.preferred_channel, payload.device_type, now_str, parent_id),
            )
        else:
            cur_p = conn.execute(
                """
                INSERT INTO parents (guardian_name, phone_number, email, preferred_channel, device_type)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    guardian_name,
                    payload.phone_number,
                    sanitize_text(payload.email, 120) if payload.email else None,
                    payload.preferred_channel,
                    payload.device_type,
                ),
            )
            parent_id = cur_p.lastrowid

        cur_s = conn.execute(
            """
            INSERT INTO students (student_code, full_name, class_name, section, roll_number, admission_year, parent_id, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                student_code,
                full_name,
                payload.class_name,
                payload.section,
                payload.roll_number,
                payload.admission_year,
                parent_id,
            ),
        )
        student_id = cur_s.lastrowid

        # DPDP consent records
        consent_val = 1 if payload.consent_granted else 0
        for purpose in ("FEE_PROCESSING", "PARENT_COMMUNICATION", "DIGITAL_RECEIPTS"):
            conn.execute(
                """
                INSERT INTO consent_records (
                    parent_id, student_id, purpose, consent_version, consent_granted,
                    granted_by_name, granted_at, channel, notes
                )
                VALUES (?, ?, ?, 'DPDP-v1.0', ?, ?, ?, 'ADMIN_PORTAL', 'Recorded during student admission')
                """,
                (parent_id, student_id, purpose, consent_val, guardian_name, now_str),
            )

        # Assign latest active term fee structure for the student's class group
        assigned_fee = None
        if payload.assign_current_term_fee:
            grp = _class_group(payload.class_name)
            fs = conn.execute(
                """
                SELECT * FROM fee_structures
                WHERE class_group = ? AND is_active = 1
                ORDER BY due_date DESC LIMIT 1
                """,
                (grp,),
            ).fetchone()
            if fs:
                fee_status = "OVERDUE" if fs["due_date"] < datetime.now(timezone.utc).strftime("%Y-%m-%d") else "PENDING"
                conn.execute(
                    """
                    INSERT INTO fee_assignments (
                        student_id, fee_structure_id, total_fee, discount_amount, late_fee,
                        net_payable, amount_paid, pending_amount, due_date, status
                    )
                    VALUES (?, ?, ?, 0, 0, ?, 0, ?, ?, ?)
                    """,
                    (student_id, fs["id"], fs["total_amount"], fs["total_amount"], fs["total_amount"], fs["due_date"], fee_status),
                )
                assigned_fee = fs["name"]

        log_audit(
            conn,
            admin["username"],
            "CREATE_STUDENT",
            "STUDENT",
            student_code,
            f"Added {full_name} ({payload.class_name}-{payload.section})",
        )

    return {
        "message": "Student created successfully.",
        "student_id": student_id,
        "student_code": student_code,
        "assigned_fee_structure": assigned_fee,
    }


@router.put("/{student_id}")
def update_student(
    student_id: int,
    payload: StudentUpdate,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Update student and linked guardian details."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found.")

        new_name = sanitize_text(payload.full_name, 100) if payload.full_name is not None else existing["full_name"]
        new_class = payload.class_name or existing["class_name"]
        new_section = payload.section or existing["section"]
        new_roll = payload.roll_number or existing["roll_number"]
        new_active = (1 if payload.is_active else 0) if payload.is_active is not None else existing["is_active"]

        if new_active == 1:
            dup = conn.execute(
                """
                SELECT id FROM students
                WHERE class_name = ? AND section = ? AND roll_number = ? AND is_active = 1 AND id != ?
                """,
                (new_class, new_section, new_roll, student_id),
            ).fetchone()
            if dup:
                raise HTTPException(
                    status_code=409,
                    detail=f"Roll number {new_roll} is already used in Class {new_class}-{new_section}.",
                )

        conn.execute(
            """
            UPDATE students
            SET full_name = ?, class_name = ?, section = ?, roll_number = ?, is_active = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_name, new_class, new_section, new_roll, new_active, now_str, student_id),
        )

        # Update parent details if supplied
        parent = conn.execute("SELECT * FROM parents WHERE id = ?", (existing["parent_id"],)).fetchone()
        if parent:
            g_name = sanitize_text(payload.guardian_name, 100) if payload.guardian_name is not None else parent["guardian_name"]
            phone = payload.phone_number or parent["phone_number"]
            email = sanitize_text(payload.email, 120) if payload.email is not None else parent["email"]
            chan = payload.preferred_channel or parent["preferred_channel"]
            dev = payload.device_type or parent["device_type"]

            # Ensure phone uniqueness if changed
            if phone != parent["phone_number"]:
                dup_p = conn.execute("SELECT id FROM parents WHERE phone_number = ? AND id != ?", (phone, parent["id"])).fetchone()
                if dup_p:
                    raise HTTPException(status_code=409, detail="Another guardian record already uses that phone number.")

            conn.execute(
                """
                UPDATE parents
                SET guardian_name = ?, phone_number = ?, email = ?, preferred_channel = ?, device_type = ?, updated_at = ?
                WHERE id = ?
                """,
                (g_name, phone, email, chan, dev, now_str, parent["id"]),
            )

        log_audit(conn, admin["username"], "UPDATE_STUDENT", "STUDENT", existing["student_code"], f"Updated student #{student_id}")

    return {"message": "Student record updated successfully.", "student_id": student_id}


@router.delete("/{student_id}")
def deactivate_or_delete_student(
    student_id: int,
    hard_delete: bool = Query(default=False),
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Soft-deactivate a student by default, or hard-delete only when no financial records exist."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Student not found.")

        if hard_delete:
            has_payments = conn.execute("SELECT id FROM payments WHERE student_id = ? LIMIT 1", (student_id,)).fetchone()
            if has_payments:
                raise HTTPException(
                    status_code=409,
                    detail="Cannot hard-delete a student with payment history. Deactivate the record instead to preserve audit trails.",
                )
            conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
            log_audit(conn, admin["username"], "DELETE_STUDENT", "STUDENT", existing["student_code"], "Hard deleted student without financial history")
            return {"message": "Student deleted permanently.", "student_id": student_id}

        conn.execute(
            "UPDATE students SET is_active = 0, updated_at = ? WHERE id = ?",
            (now_str, student_id),
        )
        log_audit(conn, admin["username"], "DEACTIVATE_STUDENT", "STUDENT", existing["student_code"], "Soft deactivated student")

    return {"message": "Student deactivated successfully.", "student_id": student_id}
