"""Fee structures, student-wise fee dues, bulk assignment, and payment history routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.schemas import FeeAssignRequest, FeeStructureCreate
from backend.security import get_current_admin, log_audit, require_roles, sanitize_text
from database.db import db_session

router = APIRouter(prefix="/api/fees", tags=["Fees"])

CLASS_GROUP_MAP = {
    "Primary (I-V)": ("I", "II", "III", "IV", "V"),
    "Middle (VI-VIII)": ("VI", "VII", "VIII"),
    "Secondary (IX-X)": ("IX", "X"),
    "Senior Secondary (XI-XII)": ("XI", "XII"),
}


@router.get("/structures")
def list_fee_structures(admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
    """List configured CBSE term fee structures."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT fs.*,
                   (SELECT COUNT(*) FROM fee_assignments fa WHERE fa.fee_structure_id = fs.id) AS assigned_count
            FROM fee_structures fs
            ORDER BY fs.due_date DESC, fs.id ASC
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/structures", status_code=status.HTTP_201_CREATED)
def create_fee_structure(
    payload: FeeStructureCreate,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Configure a new term fee structure."""
    total = round(payload.tuition_fee + payload.activity_fee + payload.lab_library_fee + payload.exam_fee, 2)
    if total <= 0:
        raise HTTPException(status_code=400, detail="Total fee amount must be greater than zero.")

    with db_session() as conn:
        dup = conn.execute(
            """
            SELECT id FROM fee_structures
            WHERE academic_year = ? AND term_name = ? AND class_group = ?
            """,
            (payload.academic_year, payload.term_name, payload.class_group),
        ).fetchone()
        if dup:
            raise HTTPException(
                status_code=409,
                detail=f"Fee structure already exists for {payload.academic_year} {payload.term_name} ({payload.class_group}).",
            )

        cur = conn.execute(
            """
            INSERT INTO fee_structures (
                name, academic_year, term_name, class_group, tuition_fee,
                activity_fee, lab_library_fee, exam_fee, total_amount, due_date, late_fee_amount
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sanitize_text(payload.name, 120),
                payload.academic_year,
                payload.term_name,
                payload.class_group,
                payload.tuition_fee,
                payload.activity_fee,
                payload.lab_library_fee,
                payload.exam_fee,
                total,
                payload.due_date,
                payload.late_fee_amount,
            ),
        )
        fs_id = cur.lastrowid
        log_audit(conn, admin["username"], "CREATE_FEE_STRUCTURE", "FEE_STRUCTURE", fs_id, payload.name)

    return {"message": "Fee structure created successfully.", "id": fs_id, "total_amount": total}


@router.post("/assign")
def assign_fee(
    payload: FeeAssignRequest,
    admin: dict[str, Any] = Depends(require_roles(["super_admin", "accounts_officer"])),
) -> dict[str, Any]:
    """Assign a fee structure to an individual student or to all students in its class group (duplicate-safe)."""
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    with db_session() as conn:
        fs = conn.execute("SELECT * FROM fee_structures WHERE id = ?", (payload.fee_structure_id,)).fetchone()
        if not fs:
            raise HTTPException(status_code=404, detail="Fee structure not found.")

        if payload.student_id:
            students = conn.execute(
                "SELECT id FROM students WHERE id = ? AND is_active = 1",
                (payload.student_id,),
            ).fetchall()
            if not students:
                raise HTTPException(status_code=404, detail="Active student not found.")
        elif payload.class_name:
            students = conn.execute(
                "SELECT id FROM students WHERE class_name = ? AND is_active = 1",
                (payload.class_name.strip().upper(),),
            ).fetchall()
        else:
            classes = CLASS_GROUP_MAP[fs["class_group"]]
            placeholders = ",".join("?" for _ in classes)
            students = conn.execute(
                f"SELECT id FROM students WHERE class_name IN ({placeholders}) AND is_active = 1",
                classes,
            ).fetchall()

        total_fee = float(fs["total_amount"])
        discount = min(float(payload.discount_amount), total_fee)
        net = round(max(0.0, total_fee - discount), 2)
        fee_status = "OVERDUE" if fs["due_date"] < today_str and net > 0 else ("PAID" if net == 0 else "PENDING")

        inserted = 0
        skipped_duplicates = 0
        for st in students:
            exists = conn.execute(
                "SELECT id FROM fee_assignments WHERE student_id = ? AND fee_structure_id = ?",
                (st["id"], fs["id"]),
            ).fetchone()
            if exists:
                skipped_duplicates += 1
                continue
            conn.execute(
                """
                INSERT INTO fee_assignments (
                    student_id, fee_structure_id, total_fee, discount_amount, late_fee,
                    net_payable, amount_paid, pending_amount, due_date, status
                )
                VALUES (?, ?, ?, ?, 0, ?, 0, ?, ?, ?)
                """,
                (st["id"], fs["id"], total_fee, discount, net, net, fs["due_date"], fee_status),
            )
            inserted += 1

        log_audit(
            conn,
            admin["username"],
            "ASSIGN_FEE",
            "FEE_ASSIGNMENT",
            fs["id"],
            f"Assigned to {inserted} student(s), skipped {skipped_duplicates} duplicate(s)",
        )

    return {
        "message": f"Fee assigned to {inserted} student(s).",
        "assigned_count": inserted,
        "skipped_duplicates": skipped_duplicates,
    }


@router.get("/dues")
def list_fee_dues(
    search: str = Query(default="", max_length=80),
    term_name: str = Query(default=""),
    class_name: str = Query(default=""),
    status_filter: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """Search and filter student-wise fee dues and deadlines."""
    clauses = ["s.is_active = 1"]
    params: list[Any] = []

    if search.strip():
        q = f"%{sanitize_text(search, 80).lower()}%"
        clauses.append("(lower(s.student_code) LIKE ? OR lower(s.full_name) LIKE ? OR p.phone_number LIKE ?)")
        params.extend([q, q, q])

    if term_name.strip():
        clauses.append("fs.term_name = ?")
        params.append(term_name.strip())

    if class_name.strip():
        clauses.append("s.class_name = ?")
        params.append(class_name.strip().upper())

    if status_filter.strip():
        st = status_filter.strip().upper()
        if st == "UNPAID":
            clauses.append("fa.status IN ('PENDING', 'PARTIAL', 'OVERDUE')")
        else:
            clauses.append("fa.status = ?")
            params.append(st)

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size

    base_from = """
        FROM fee_assignments fa
        JOIN students s ON s.id = fa.student_id
        JOIN parents p ON p.id = s.parent_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
    """

    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS cnt {base_from} WHERE {where_sql}", params).fetchone()["cnt"]
        rows = conn.execute(
            f"""
            SELECT
                fa.id AS fee_assignment_id,
                fa.student_id, s.student_code, s.full_name AS student_name, s.class_name, s.section,
                p.guardian_name, p.phone_number, p.preferred_channel,
                fs.name AS fee_structure_name, fs.term_name, fs.academic_year,
                fa.total_fee, fa.discount_amount, fa.late_fee, fa.net_payable,
                fa.amount_paid, fa.pending_amount, fa.due_date, fa.status,
                MAX(0, CAST(julianday('now') - julianday(fa.due_date) AS INTEGER)) AS days_overdue
            {base_from}
            WHERE {where_sql}
            ORDER BY
                CASE fa.status WHEN 'OVERDUE' THEN 1 WHEN 'PARTIAL' THEN 2 WHEN 'PENDING' THEN 3 ELSE 4 END,
                fa.pending_amount DESC,
                s.student_code ASC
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


@router.get("/history")
def list_payment_history(
    search: str = Query(default="", max_length=80),
    payment_method: str = Query(default=""),
    status_filter: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    admin: dict[str, Any] = Depends(get_current_admin),
) -> dict[str, Any]:
    """List complete fee payment history with receipt references."""
    clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        q = f"%{sanitize_text(search, 80).lower()}%"
        clauses.append("(lower(p.payment_reference) LIKE ? OR lower(s.student_code) LIKE ? OR lower(s.full_name) LIKE ? OR lower(COALESCE(r.receipt_number,'')) LIKE ?)")
        params.extend([q, q, q, q])

    if payment_method.strip():
        clauses.append("p.payment_method = ?")
        params.append(payment_method.strip().upper())

    if status_filter.strip():
        clauses.append("p.status = ?")
        params.append(status_filter.strip().upper())

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size

    base_from = """
        FROM payments p
        JOIN students s ON s.id = p.student_id
        JOIN fee_assignments fa ON fa.id = p.fee_assignment_id
        JOIN fee_structures fs ON fs.id = fa.fee_structure_id
        LEFT JOIN receipts r ON r.payment_id = p.id
    """

    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS cnt {base_from} WHERE {where_sql}", params).fetchone()["cnt"]
        rows = conn.execute(
            f"""
            SELECT
                p.id, p.payment_reference, p.amount, p.payment_method, p.status,
                p.gateway_mode, p.gateway_txn_id, p.initiated_by, p.initiated_at, p.confirmed_at,
                s.student_code, s.full_name AS student_name, s.class_name, s.section,
                fs.term_name, r.receipt_number
            {base_from}
            WHERE {where_sql}
            ORDER BY p.id DESC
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
