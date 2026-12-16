"""Sandbox UPI payment link and QR-code generation service.

IMPORTANT: Uses a clearly labelled SANDBOX/DEMO UPI intent mechanism for
internship evaluation. Does not connect to live NPCI or commercial PSP APIs.
"""

from __future__ import annotations

import base64
import io
from urllib.parse import quote

import qrcode

from backend.config import settings


def build_upi_intent_url(
    payment_reference: str,
    amount: float,
    student_code: str,
    term_name: str,
) -> str:
    """Build a standard NPCI-compatible UPI deep-link URI for sandbox demonstration."""
    note = f"{student_code} {term_name} Fee ({payment_reference})"
    params = (
        f"pa={quote(settings.SCHOOL_UPI_VPA)}"
        f"&pn={quote(settings.SCHOOL_NAME)}"
        f"&tr={quote(payment_reference)}"
        f"&tn={quote(note[:50])}"
        f"&am={amount:.2f}"
        f"&cu=INR"
    )
    return f"upi://pay?{params}"


def generate_qr_png_bytes(data: str) -> bytes:
    """Render a crisp PNG QR code image for the given UPI URI."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f2942", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_base64(data: str) -> str:
    """Return a data-URI base64 PNG string for inline UI display."""
    raw = generate_qr_png_bytes(data)
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{encoded}"
