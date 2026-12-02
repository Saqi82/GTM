"""Backup / restore using the sqlite3 backup API."""
import os
import shutil
import sqlite3
from datetime import datetime
from db import LATEST_VERSION


def backup_filename() -> str:
    return datetime.now().strftime("gtm_backup_%Y%m%d_%H%M.db")


def backup(con: sqlite3.Connection, dest_path: str) -> str:
    dst = sqlite3.connect(dest_path)
    try:
        con.backup(dst)
    finally:
        dst.close()
    return dest_path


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
