"""Automatic receipt generation and PDF export service (ReportLab)."""

from __future__ import annotations

import io
import sqlite3
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.config import settings


def generate_next_receipt_number(conn: sqlite3.Connection) -> str:
    """Generate sequential unique receipt number for the current year."""
    row = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM receipts").fetchone()
    next_id = int(row["next_id"])
    return f"RCPT-2026-{next_id:06d}"


def create_receipt_for_payment(
    conn: sqlite3.Connection,
    payment_id: int,
    student_id: int,
    fee_assignment_id: int,
    amount_paid: float,
    payment_method: str,
    transaction_reference: str,
    issued_by: str = "SYSTEM_AUTO",
) -> dict[str, Any]:
    """Create and persist a unique fee receipt after confirmed payment."""
    existing = conn.execute(
        "SELECT * FROM receipts WHERE payment_id = ?", (payment_id,)
    ).fetchone()
    if existing:
        return dict(existing)

    receipt_number = generate_next_receipt_number(conn)
    issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO receipts (
            receipt_number, payment_id, student_id, fee_assignment_id,
            amount_paid, payment_method, transaction_reference, issued_at, issued_by, pdf_generated
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (
            receipt_number,
            payment_id,
            student_id,
            fee_assignment_id,
            amount_paid,
            payment_method,
            transaction_reference,
            issued_at,
            issued_by,
        ),
    )
    row = conn.execute(
        "SELECT * FROM receipts WHERE receipt_number = ?", (receipt_number,)
    ).fetchone()
    return dict(row)


def build_receipt_pdf(receipt_detail: dict[str, Any]) -> bytes:
    """Generate a clean, professional PDF fee receipt using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Fee Receipt {receipt_detail['receipt_number']}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SchoolTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0f2942"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "SubTitle",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    label_style = ParagraphStyle(
        "SectionLabel",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#0f2942"),
        spaceBefore=8,
        spaceAfter=6,
    )

    elements = [
        Paragraph(settings.SCHOOL_NAME, title_style),
        Paragraph(
            f"Affiliation Ref: {settings.SCHOOL_CODE} | Official Fee Payment Receipt (Demo Sandbox)",
            sub_style,
        ),
    ]

    banner_table = Table(
        [[f"RECEIPT NO: {receipt_detail['receipt_number']}", f"ISSUED AT: {receipt_detail['issued_at']}"]],
        colWidths=[92 * mm, 82 * mm],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eff6ff")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1e3a8a")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#93c5fd")),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    elements.extend([banner_table, Spacer(1, 10)])

    elements.append(Paragraph("Student & Guardian Information", label_style))
    student_rows = [
        ["Student Name", receipt_detail["student_name"], "Student ID", receipt_detail["student_code"]],
        ["Class & Section", f"Class {receipt_detail['class_name']} - {receipt_detail['section']}", "Roll Number", str(receipt_detail["roll_number"])],
        ["Guardian Name", receipt_detail["guardian_name"], "Registered Mobile", receipt_detail["phone_number"]],
        ["Fee Term", receipt_detail["term_name"], "Academic Year", receipt_detail["academic_year"]],
    ]
    st_table = Table(student_rows, colWidths=[34 * mm, 53 * mm, 35 * mm, 52 * mm])
    st_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f8fafc")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([st_table, Spacer(1, 12)])

    elements.append(Paragraph("Payment Breakdown", label_style))
    pay_rows = [
        ["Description", "Details"],
        ["Fee Structure", receipt_detail["fee_structure_name"]],
        ["Payment Method", f"{receipt_detail['payment_method']} ({receipt_detail.get('gateway_mode', 'SANDBOX_DEMO')})"],
        ["Payment Reference", receipt_detail["payment_reference"]],
        ["Transaction Reference", receipt_detail["transaction_reference"]],
        ["Amount Paid", f"INR {receipt_detail['amount_paid']:,.2f}"],
        ["Remaining Term Balance", f"INR {receipt_detail.get('pending_amount', 0.0):,.2f}"],
        ["Current Fee Status", receipt_detail.get("assignment_status", "PAID")],
    ]
    pay_table = Table(pay_rows, colWidths=[58 * mm, 116 * mm])
    pay_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2942")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 5), (-1, 5), colors.HexColor("#ecfdf5")),
                ("TEXTCOLOR", (1, 5), (1, 5), colors.HexColor("#065f46")),
                ("FONTNAME", (1, 5), (1, 5), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("PADDING", (0, 0), (-1, -1), 6.5),
            ]
        )
    )
    elements.extend([pay_table, Spacer(1, 16)])

    footer_note = Paragraph(
        "<i>Note: This is a system-generated digital receipt issued upon confirmed sandbox/office payment. "
        "Generated for Internship Task 33 demonstration using synthetic sample records.</i>",
        sub_style,
    )
    elements.append(footer_note)
    doc.build(elements)
    return buf.getvalue()


def build_unpaid_report_pdf(rows: list[dict[str, Any]], summary: dict[str, Any]) -> bytes:
    """Generate a printable landscape PDF for the Unpaid Fee Office Report."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title="Unpaid Fee Office Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#0f2942"),
        spaceAfter=3,
    )
    sub_style = ParagraphStyle(
        "ReportSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )

    elements = [
        Paragraph(f"{settings.SCHOOL_NAME} - Unpaid & Overdue Fee Office Report", title_style),
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
            f"Records Shown: {len(rows)} | Total Pending in Report: INR {summary.get('total_pending', 0):,.2f}",
            sub_style,
        ),
    ]

    table_data = [[
        "Student ID", "Student Name", "Class", "Guardian Contact",
        "Total Fee", "Paid", "Pending", "Due Date", "Overdue Days", "Status"
    ]]
    for r in rows[:250]:
        table_data.append([
            r["student_code"],
            r["student_name"][:22],
            f"{r['class_name']}-{r['section']}",
            r["phone_number"],
            f"INR {r['net_payable']:,.0f}",
            f"INR {r['amount_paid']:,.0f}",
            f"INR {r['pending_amount']:,.0f}",
            r["due_date"],
            str(r["days_overdue"]),
            r["status"],
        ])

    tbl = Table(
        table_data,
        colWidths=[28 * mm, 42 * mm, 16 * mm, 32 * mm, 24 * mm, 22 * mm, 24 * mm, 24 * mm, 22 * mm, 22 * mm],
        repeatRows=1,
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2942")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()
