"""Main FastAPI application entry point for Smart School Fee Collection & Parent Communication Portal."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.routes import (
    auth,
    dashboard,
    fees,
    notifications,
    parent_portal,
    payments,
    privacy,
    reports,
    students,
)
from database.db import get_db_path, init_schema

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure SQLite schema exists on startup."""
    db_path = get_db_path()
    if not db_path.exists():
        init_schema(db_path)
    yield


app = FastAPI(
    title="Smart School Fee Collection & Parent Communication Portal",
    description="CBSE School Fee Management, Sandbox UPI Payment, Auto PDF Receipts & Multi-Channel Parent Communication",
    version="1.0.0",
    lifespan=lifespan,
)

# Register routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(students.router)
app.include_router(fees.router)
app.include_router(payments.router)
app.include_router(notifications.router)
app.include_router(reports.router)
app.include_router(parent_portal.router)
app.include_router(privacy.router)


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return safe generic error messages without leaking internal stack traces."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please check server logs."},
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Health check endpoint with demo environment indicators."""
    return {
        "status": "ok",
        "school_name": settings.SCHOOL_NAME,
        "payment_gateway_mode": settings.PAYMENT_GATEWAY_MODE,
        "sms_provider_mode": settings.SMS_PROVIDER_MODE,
    }


# Serve static frontend assets
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    """Serve main responsive portal UI."""
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/lite")
def serve_lite_parent_view() -> FileResponse:
    """Serve ultra-lightweight basic-device / low-bandwidth parent portal."""
    return FileResponse(str(FRONTEND_DIR / "lite.html"))
