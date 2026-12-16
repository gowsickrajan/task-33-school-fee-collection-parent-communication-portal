"""Authentication, password hashing, session validation, RBAC, and input sanitization."""

from __future__ import annotations

import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, URLSafeSerializer

from backend.config import settings
from database.db import db_session

_serializer = URLSafeSerializer(settings.SESSION_SECRET, salt="school-portal-session-v1")


def hash_password(plain_password: str) -> str:
    """Hash plaintext password with bcrypt."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plaintext password against stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def sanitize_text(value: str | None, max_length: int = 255) -> str:
    """Strip unsafe control characters and normalize whitespace."""
    if value is None:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value).strip()
    return cleaned[:max_length]


def create_signed_session(
    conn: sqlite3.Connection,
    admin_user_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, str]:
    """Create a database-backed session token and return (signed_cookie_value, expires_at)."""
    raw_token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_TTL_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO sessions (session_token, admin_user_id, expires_at, ip_address, user_agent)
        VALUES (?, ?, ?, ?, ?)
        """,
        (raw_token, admin_user_id, expires_at, ip_address, (user_agent or "")[:200]),
    )
    signed = _serializer.dumps({"t": raw_token})
    return signed, expires_at


def _extract_raw_token(request: Request) -> str | None:
    cookie_val = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not cookie_val:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            cookie_val = auth_header[7:].strip()
    if not cookie_val:
        return None
    try:
        payload = _serializer.loads(cookie_val)
        return payload.get("t")
    except BadSignature:
        return None


def invalidate_session(request: Request) -> None:
    """Remove active session token from the database on logout."""
    raw_token = _extract_raw_token(request)
    if not raw_token:
        return
    with db_session() as conn:
        conn.execute("DELETE FROM sessions WHERE session_token = ?", (raw_token,))


def get_current_admin(request: Request) -> dict[str, Any]:
    """Validate session cookie/bearer token and return current active admin user."""
    raw_token = _extract_raw_token(request)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.username, u.full_name, u.email, u.role, u.is_active, s.expires_at
            FROM sessions s
            JOIN admin_users u ON u.id = s.admin_user_id
            WHERE s.session_token = ?
            """,
            (raw_token,),
        ).fetchone()

        if not row or row["is_active"] != 1:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or inactive session. Please log in again.",
            )

        if row["expires_at"] < now_str:
            conn.execute("DELETE FROM sessions WHERE session_token = ?", (raw_token,))
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired. Please log in again.",
            )

        return {
            "id": row["id"],
            "username": row["username"],
            "full_name": row["full_name"],
            "email": row["email"],
            "role": row["role"],
        }


def require_roles(allowed_roles: list[str]) -> Callable:
    """FastAPI dependency enforcing role-based access control."""

    def dependency(admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
        if admin["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for role '{admin['role']}'. Required: {', '.join(allowed_roles)}.",
            )
        return admin

    return dependency


def log_audit(
    conn: sqlite3.Connection,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    details: str | None = None,
) -> None:
    """Append an audit trail entry for administrative actions."""
    conn.execute(
        """
        INSERT INTO audit_logs (actor_username, action, entity_type, entity_id, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (actor, action, entity_type, str(entity_id) if entity_id is not None else None, sanitize_text(details, 500)),
    )
