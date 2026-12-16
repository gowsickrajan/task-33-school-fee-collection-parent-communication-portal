"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    APP_ENV: str = os.getenv("APP_ENV", "development")
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    SESSION_SECRET: str = os.getenv("SESSION_SECRET", "dev-only-session-key-change-before-deploy")
    SESSION_COOKIE_NAME: str = "school_portal_session"
    SESSION_TTL_HOURS: int = 12

    SCHOOL_NAME: str = os.getenv("SCHOOL_NAME", "Vidya Bharati Public School (CBSE Demo)")
    SCHOOL_CODE: str = os.getenv("SCHOOL_CODE", "CBSE-AFF-DEMO-1800")
    SCHOOL_UPI_VPA: str = os.getenv("SCHOOL_UPI_VPA", "vidyabharati.demo@sandboxupi")
    PAYMENT_GATEWAY_MODE: str = os.getenv("PAYMENT_GATEWAY_MODE", "SANDBOX_DEMO")
    SMS_PROVIDER_MODE: str = os.getenv("SMS_PROVIDER_MODE", "MOCK_SMS_GATEWAY")


settings = Settings()
