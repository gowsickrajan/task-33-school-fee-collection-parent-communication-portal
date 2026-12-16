"""Database backup utility using SQLite's online backup API."""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.db import get_db_path


def create_backup(backup_dir: Path | None = None) -> Path:
    """Create a consistent timestamped backup of the SQLite database."""
    source_db = get_db_path()
    if not source_db.exists():
        raise FileNotFoundError(f"Database file not found: {source_db}")

    target_dir = backup_dir or (PROJECT_ROOT / "database" / "backups")
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = target_dir / f"school_portal_backup_{stamp}.db"

    src = sqlite3.connect(str(source_db))
    dst = sqlite3.connect(str(dest_path))
    try:
        with dst:
            src.backup(dst)
    finally:
        dst.close()
        src.close()

    return dest_path


if __name__ == "__main__":
    backup_file = create_backup()
    print(f"Database backup created at: {backup_file}")
