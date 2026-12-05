"""Backup / restore using the sqlite3 backup API."""
import os
import shutil
import sqlite3
import tempfile
from datetime import datetime
from db import LATEST_VERSION
from services import settings_service


def backup_filename() -> str:
    return datetime.now().strftime("gtm_backup_%Y%m%d_%H%M.db")


def backup(con: sqlite3.Connection, dest_path: str) -> str:
    dst = sqlite3.connect(dest_path)
    try:
        con.backup(dst)
    finally:
        dst.close()
    return dest_path


def backup_bytes(
    con: sqlite3.Connection, last_backup_time: datetime | None = None
) -> bytes:
    """Create a consistent SQLite backup and return its bytes."""
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, backup_filename())
        backup(con, path)
        if last_backup_time is not None:
            snapshot = sqlite3.connect(path)
            try:
                settings_service.set_last_backup_time(snapshot, last_backup_time)
            finally:
                snapshot.close()
        with open(path, "rb") as backup_file:
            return backup_file.read()


def validate_backup(path: str) -> None:
    try:
        c = sqlite3.connect(path)
        if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("backup file is corrupt")
        ver = c.execute("PRAGMA user_version").fetchone()[0]
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        c.close()
    except sqlite3.DatabaseError as e:
        raise ValueError("not a valid GTM backup") from e
    if not {"bilti", "payment", "broker"} <= tables:
        raise ValueError("not a GTM backup")
    if ver > LATEST_VERSION:
        raise ValueError("backup is from a newer app version")


def restore(db_path: str, backup_path: str, safety_dir: str) -> str:
    """Validate, make a safety copy of the current DB, then replace it."""
    validate_backup(backup_path)
    os.makedirs(safety_dir, exist_ok=True)
    safety = os.path.join(safety_dir, "before_restore_" + backup_filename())
    if os.path.exists(db_path):
        shutil.copy2(db_path, safety)
    shutil.copy2(backup_path, db_path)
    return safety
