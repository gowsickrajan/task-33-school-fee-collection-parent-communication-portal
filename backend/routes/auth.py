"""Admin authentication routes: login, logout, current session."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from backend.config import settings
from backend.schemas import LoginRequest
from backend.security import (
    create_signed_session,
    get_current_admin,
    invalidate_session,
    log_audit,
    sanitize_text,
    verify_password,
)
from database.db import db_session

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    """Authenticate an admin/staff user with bcrypt password verification."""
    username = sanitize_text(payload.username, 50).lower()

    with db_session() as conn:
        user = conn.execute(
            """
            SELECT id, username, full_name, email, role, password_hash, is_active
            FROM admin_users
            WHERE lower(username) = ?
            """,
            (username,),
        ).fetchone()

        if not user or user["is_active"] != 1 or not verify_password(payload.password, user["password_hash"]):
            log_audit(conn, username or "anonymous", "LOGIN_FAILED", "AUTH", None, "Invalid credentials")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
            )

        ip_addr = request.client.host if request.client else None
        user_agent = request.headers.get("User-Agent", "")
        signed_token, expires_at = create_signed_session(conn, user["id"], ip_addr, user_agent)

        conn.execute(
            "UPDATE admin_users SET last_login_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), user["id"]),
        )
        log_audit(conn, user["username"], "LOGIN_SUCCESS", "AUTH", user["id"], f"Role={user['role']}")

    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=signed_token,
        httponly=True,
        samesite="lax",
        max_age=settings.SESSION_TTL_HOURS * 3600,
        path="/",
    )

    return {
        "message": "Login successful.",
        "session_token": signed_token,
        "expires_at": expires_at,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
        },
    }


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, str]:
    """Invalidate active session cookie and database session."""
    invalidate_session(request)
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@router.get("/me")
def me(admin: dict[str, Any] = Depends(get_current_admin)) -> dict[str, Any]:
    """Return authenticated user profile."""
    return {"user": admin}
