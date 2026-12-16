-- Smart School Fee Collection & Parent Communication Portal
-- Relational Database Schema (SQLite 3 with Foreign Keys Enabled)
-- Privacy Note: Designed with DPDP Act data minimization principles.
-- Sample data only; never store real children's personal data in demo/test environments.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS admin_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('super_admin', 'accounts_officer', 'teacher_coordinator')),
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    session_token TEXT PRIMARY KEY,
    admin_user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL,
    ip_address TEXT,
    user_agent TEXT,
    FOREIGN KEY (admin_user_id) REFERENCES admin_users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS parents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_name TEXT NOT NULL,
    phone_number TEXT NOT NULL UNIQUE,
    alternate_phone TEXT,
    email TEXT,
    preferred_channel TEXT NOT NULL DEFAULT 'APP_WEB' CHECK (preferred_channel IN ('APP_WEB', 'SMS')),
    device_type TEXT NOT NULL DEFAULT 'SMARTPHONE' CHECK (device_type IN ('SMARTPHONE', 'BASIC_PHONE')),
    preferred_language TEXT NOT NULL DEFAULT 'English',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    class_name TEXT NOT NULL CHECK (class_name IN ('I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII')),
    section TEXT NOT NULL CHECK (section IN ('A','B','C','D')),
    roll_number INTEGER NOT NULL CHECK (roll_number > 0),
    admission_year INTEGER NOT NULL,
    parent_id INTEGER NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (parent_id) REFERENCES parents(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS consent_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('FEE_PROCESSING', 'PARENT_COMMUNICATION', 'DIGITAL_RECEIPTS')),
    consent_version TEXT NOT NULL DEFAULT 'DPDP-v1.0',
    consent_granted INTEGER NOT NULL CHECK (consent_granted IN (0, 1)),
    granted_by_name TEXT NOT NULL,
    granted_at TEXT NOT NULL DEFAULT (datetime('now')),
    withdrawn_at TEXT,
    channel TEXT NOT NULL DEFAULT 'DIGITAL_PORTAL',
    notes TEXT,
    UNIQUE (parent_id, student_id, purpose),
    FOREIGN KEY (parent_id) REFERENCES parents(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fee_structures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    academic_year TEXT NOT NULL,
    term_name TEXT NOT NULL CHECK (term_name IN ('Term 1', 'Term 2', 'Term 3', 'Annual')),
    class_group TEXT NOT NULL CHECK (class_group IN ('Primary (I-V)', 'Middle (VI-VIII)', 'Secondary (IX-X)', 'Senior Secondary (XI-XII)')),
    tuition_fee REAL NOT NULL CHECK (tuition_fee >= 0),
    activity_fee REAL NOT NULL DEFAULT 0 CHECK (activity_fee >= 0),
    lab_library_fee REAL NOT NULL DEFAULT 0 CHECK (lab_library_fee >= 0),
    exam_fee REAL NOT NULL DEFAULT 0 CHECK (exam_fee >= 0),
    total_amount REAL NOT NULL CHECK (total_amount > 0),
    due_date TEXT NOT NULL,
    late_fee_amount REAL NOT NULL DEFAULT 250 CHECK (late_fee_amount >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (academic_year, term_name, class_group)
);

CREATE TABLE IF NOT EXISTS fee_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    fee_structure_id INTEGER NOT NULL,
    total_fee REAL NOT NULL CHECK (total_fee > 0),
    discount_amount REAL NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    late_fee REAL NOT NULL DEFAULT 0 CHECK (late_fee >= 0),
    net_payable REAL NOT NULL CHECK (net_payable >= 0),
    amount_paid REAL NOT NULL DEFAULT 0 CHECK (amount_paid >= 0),
    pending_amount REAL NOT NULL CHECK (pending_amount >= 0),
    due_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PAID', 'PARTIAL', 'PENDING', 'OVERDUE', 'WAIVED')),
    assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (student_id, fee_structure_id),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (fee_structure_id) REFERENCES fee_structures(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_reference TEXT NOT NULL UNIQUE,
    fee_assignment_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    amount REAL NOT NULL CHECK (amount > 0),
    payment_method TEXT NOT NULL CHECK (payment_method IN ('UPI_DEMO', 'UPI_QR', 'CASH', 'CHEQUE', 'BANK_TRANSFER')),
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'SUCCESS', 'FAILED', 'CANCELLED')),
    upi_vpa TEXT,
    upi_intent_url TEXT,
    gateway_mode TEXT NOT NULL DEFAULT 'SANDBOX_DEMO',
    gateway_txn_id TEXT UNIQUE,
    initiated_by TEXT NOT NULL DEFAULT 'PARENT',
    remarks TEXT,
    initiated_at TEXT NOT NULL DEFAULT (datetime('now')),
    confirmed_at TEXT,
    FOREIGN KEY (fee_assignment_id) REFERENCES fee_assignments(id) ON DELETE RESTRICT,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_number TEXT NOT NULL UNIQUE,
    payment_id INTEGER NOT NULL UNIQUE,
    student_id INTEGER NOT NULL,
    fee_assignment_id INTEGER NOT NULL,
    amount_paid REAL NOT NULL CHECK (amount_paid > 0),
    payment_method TEXT NOT NULL,
    transaction_reference TEXT NOT NULL,
    issued_at TEXT NOT NULL DEFAULT (datetime('now')),
    issued_by TEXT NOT NULL DEFAULT 'SYSTEM_AUTO',
    pdf_generated INTEGER NOT NULL DEFAULT 1 CHECK (pdf_generated IN (0, 1)),
    FOREIGN KEY (payment_id) REFERENCES payments(id) ON DELETE RESTRICT,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE RESTRICT,
    FOREIGN KEY (fee_assignment_id) REFERENCES fee_assignments(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('FEE_REMINDER', 'PAYMENT_CONFIRMATION', 'HOMEWORK', 'EXAM', 'EVENT')),
    message_body TEXT NOT NULL,
    sms_body TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('ALL', 'CLASS', 'UNPAID_ONLY', 'STUDENT')),
    target_class TEXT,
    target_section TEXT,
    channel_mode TEXT NOT NULL DEFAULT 'AUTO_HYBRID' CHECK (channel_mode IN ('AUTO_HYBRID', 'SMS_ONLY', 'APP_WEB_ONLY')),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    scheduled_date TEXT NOT NULL,
    is_same_day_sla INTEGER NOT NULL DEFAULT 1 CHECK (is_same_day_sla IN (0, 1))
);

CREATE TABLE IF NOT EXISTS notification_deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    notification_id INTEGER NOT NULL,
    parent_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    phone_number TEXT NOT NULL,
    channel_used TEXT NOT NULL CHECK (channel_used IN ('APP_WEB', 'SMS_BASIC')),
    sms_text TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('QUEUED', 'SENT', 'DELIVERED', 'READ', 'FAILED')),
    provider_name TEXT NOT NULL DEFAULT 'MOCK_SMS_PUSH_GATEWAY',
    provider_msg_id TEXT NOT NULL,
    sent_at TEXT NOT NULL DEFAULT (datetime('now')),
    delivered_at TEXT,
    error_reason TEXT,
    FOREIGN KEY (notification_id) REFERENCES notifications(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_id) REFERENCES parents(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_username TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Performance indexes for 1,800+ student records & reporting queries
CREATE INDEX IF NOT EXISTS idx_students_class_sec ON students(class_name, section, is_active);
CREATE INDEX IF NOT EXISTS idx_students_parent ON students(parent_id);
CREATE INDEX IF NOT EXISTS idx_fee_assign_status ON fee_assignments(status, due_date);
CREATE INDEX IF NOT EXISTS idx_fee_assign_student ON fee_assignments(student_id);
CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status, confirmed_at);
CREATE INDEX IF NOT EXISTS idx_payments_student ON payments(student_id);
CREATE INDEX IF NOT EXISTS idx_notif_deliv_notif ON notification_deliveries(notification_id, status);
CREATE INDEX IF NOT EXISTS idx_consent_student ON consent_records(student_id);
