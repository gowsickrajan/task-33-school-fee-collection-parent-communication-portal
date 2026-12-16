"""Pydantic request/response validation schemas."""

from __future__ import annotations

import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator

VALID_CLASSES = {"I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"}
VALID_SECTIONS = {"A", "B", "C", "D"}


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=4, max_length=128)


class StudentCreate(BaseModel):
    student_code: str | None = Field(default=None, max_length=30)
    full_name: str = Field(..., min_length=2, max_length=100)
    class_name: str = Field(...)
    section: str = Field(...)
    roll_number: int = Field(..., ge=1, le=200)
    admission_year: int = Field(default=2026, ge=2010, le=2035)
    guardian_name: str = Field(..., min_length=2, max_length=100)
    phone_number: str = Field(..., min_length=10, max_length=16)
    email: str | None = Field(default=None, max_length=120)
    preferred_channel: Literal["APP_WEB", "SMS"] = "APP_WEB"
    device_type: Literal["SMARTPHONE", "BASIC_PHONE"] = "SMARTPHONE"
    consent_granted: bool = True
    assign_current_term_fee: bool = True

    @field_validator("class_name")
    @classmethod
    def check_class(cls, v: str) -> str:
        val = v.strip().upper()
        if val not in VALID_CLASSES:
            raise ValueError("Class must be a valid CBSE class (I to XII).")
        return val

    @field_validator("section")
    @classmethod
    def check_section(cls, v: str) -> str:
        val = v.strip().upper()
        if val not in VALID_SECTIONS:
            raise ValueError("Section must be A, B, C, or D.")
        return val

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str) -> str:
        digits = re.sub(r"[\s\-]", "", v)
        if not re.match(r"^(\+91)?[6-9]\d{9}$", digits):
            raise ValueError("Phone number must be a valid 10-digit Indian mobile number (optionally prefixed with +91).")
        return digits if digits.startswith("+91") else f"+91{digits}"


class StudentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    class_name: str | None = None
    section: str | None = None
    roll_number: int | None = Field(default=None, ge=1, le=200)
    guardian_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone_number: str | None = None
    email: str | None = Field(default=None, max_length=120)
    preferred_channel: Literal["APP_WEB", "SMS"] | None = None
    device_type: Literal["SMARTPHONE", "BASIC_PHONE"] | None = None
    is_active: bool | None = None

    @field_validator("class_name")
    @classmethod
    def check_class(cls, v: str | None) -> str | None:
        if v is None:
            return None
        val = v.strip().upper()
        if val not in VALID_CLASSES:
            raise ValueError("Class must be I to XII.")
        return val

    @field_validator("section")
    @classmethod
    def check_section(cls, v: str | None) -> str | None:
        if v is None:
            return None
        val = v.strip().upper()
        if val not in VALID_SECTIONS:
            raise ValueError("Section must be A, B, C, or D.")
        return val

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        if v is None:
            return None
        digits = re.sub(r"[\s\-]", "", v)
        if not re.match(r"^(\+91)?[6-9]\d{9}$", digits):
            raise ValueError("Invalid mobile number format.")
        return digits if digits.startswith("+91") else f"+91{digits}"


class FeeStructureCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    academic_year: str = Field(default="2026-27", pattern=r"^\d{4}-\d{2}$")
    term_name: Literal["Term 1", "Term 2", "Term 3", "Annual"]
    class_group: Literal["Primary (I-V)", "Middle (VI-VIII)", "Secondary (IX-X)", "Senior Secondary (XI-XII)"]
    tuition_fee: float = Field(..., ge=0, le=200000)
    activity_fee: float = Field(default=0, ge=0, le=50000)
    lab_library_fee: float = Field(default=0, ge=0, le=50000)
    exam_fee: float = Field(default=0, ge=0, le=50000)
    due_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    late_fee_amount: float = Field(default=250, ge=0, le=10000)


class FeeAssignRequest(BaseModel):
    fee_structure_id: int = Field(..., ge=1)
    student_id: int | None = Field(default=None, ge=1)
    class_name: str | None = None
    discount_amount: float = Field(default=0, ge=0, le=100000)


class PaymentInitiateRequest(BaseModel):
    fee_assignment_id: int = Field(..., ge=1)
    amount: float = Field(..., gt=0, le=500000)
    payment_method: Literal["UPI_DEMO", "UPI_QR"] = "UPI_DEMO"
    initiated_by: str = Field(default="PARENT", max_length=50)
    remarks: str | None = Field(default=None, max_length=200)


class PaymentConfirmRequest(BaseModel):
    payment_reference: str = Field(..., min_length=4, max_length=60)
    outcome: Literal["SUCCESS", "FAILED", "CANCELLED"]
    gateway_txn_id: str | None = Field(default=None, max_length=80)
    failure_reason: str | None = Field(default=None, max_length=200)


class CounterPaymentRequest(BaseModel):
    fee_assignment_id: int = Field(..., ge=1)
    amount: float = Field(..., gt=0, le=500000)
    payment_method: Literal["CASH", "CHEQUE", "BANK_TRANSFER"]
    reference_note: str | None = Field(default=None, max_length=120)


class NotificationCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    category: Literal["FEE_REMINDER", "PAYMENT_CONFIRMATION", "HOMEWORK", "EXAM", "EVENT"]
    message_body: str = Field(..., min_length=5, max_length=1000)
    sms_body: str | None = Field(default=None, max_length=160)
    target_type: Literal["ALL", "CLASS", "UNPAID_ONLY", "STUDENT"]
    target_class: str | None = None
    target_section: str | None = None
    target_student_id: int | None = None
    channel_mode: Literal["AUTO_HYBRID", "SMS_ONLY", "APP_WEB_ONLY"] = "AUTO_HYBRID"


class ConsentUpdateRequest(BaseModel):
    consent_granted: bool
    granted_by_name: str = Field(..., min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=250)


class ParentLookupRequest(BaseModel):
    student_code: str = Field(..., min_length=4, max_length=30)
    phone_last4: str = Field(..., pattern=r"^\d{4}$")
