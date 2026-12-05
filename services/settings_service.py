"""Application settings and PIN storage."""
import base64
import binascii
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
import sqlite3
from db import commit, execute


PIN_KEY = "app_pin"
LAST_BACKUP_KEY = "last_backup_time"
PBKDF2_ITERATIONS = 200_000


def get(con: sqlite3.Connection, key: str, default=None):
    row = execute(con, "SELECT value FROM settings WHERE key=?", (key,), "ترتیبات پڑھنا").fetchone()
    return row["value"] if row is not None else default


def set(con: sqlite3.Connection, key: str, value) -> None:
    execute(con,
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
        "ترتیبات محفوظ کرنا")
    commit(con, "ترتیبات محفوظ کرنا")


def _validate_pin(pin) -> str:
    if isinstance(pin, bool):
        raise ValueError("PIN must be exactly 4 digits")
    if isinstance(pin, int):
        pin = str(pin)
    if not isinstance(pin, str) or len(pin) != 4 or not pin.isdigit():
        raise ValueError("PIN must be exactly 4 digits")
    return pin


def set_pin(con: sqlite3.Connection, pin) -> None:
    pin = _validate_pin(pin)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    encoded_salt = base64.b64encode(salt).decode("ascii")
    encoded_hash = base64.b64encode(digest).decode("ascii")
    set(con, PIN_KEY, f"pbkdf2_sha256${PBKDF2_ITERATIONS}${encoded_salt}${encoded_hash}")


def verify_pin(con: sqlite3.Connection, pin) -> bool:
    pin = _validate_pin(pin)
    stored = get(con, PIN_KEY)
    if stored is None:
        return False
    try:
        algorithm, iterations_text, salt_text, hash_text = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(hash_text, validate=True)
    except (ValueError, binascii.Error):
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)


def has_pin(con: sqlite3.Connection) -> bool:
    value = get(con, PIN_KEY)
    return value is not None


def get_last_backup_time(con: sqlite3.Connection):
    return get(con, LAST_BACKUP_KEY)


def set_last_backup_time(con: sqlite3.Connection, when=None) -> None:
    if when is None:
        when = datetime.now(timezone.utc)
    if isinstance(when, datetime):
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        value = when.isoformat()
    else:
        value = str(when)
    set(con, LAST_BACKUP_KEY, value)


def backup_is_due(con: sqlite3.Connection, days=3, now=None) -> bool:
    if isinstance(days, bool) or not isinstance(days, int) or days < 0:
        raise ValueError("days must be a non-negative integer")
    last = get_last_backup_time(con)
    if not last:
        return True
    try:
        last_dt = datetime.fromisoformat(last)
    except (TypeError, ValueError):
        return True
    if last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=timezone.utc)
    if now is None:
        now_dt = datetime.now(timezone.utc)
    elif isinstance(now, datetime):
        now_dt = now
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
    else:
        try:
            now_dt = datetime.fromisoformat(str(now))
        except ValueError:
            raise ValueError("now must be a datetime or ISO-8601 string")
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
    return now_dt - last_dt >= timedelta(days=days)


def get_about_info(con: sqlite3.Connection, db_path: str) -> dict:
    row = execute(con,
        "SELECT COUNT(*) AS count FROM bilti WHERE deleted=0",
        context="ڈیٹا بیس معلومات پڑھنا").fetchone()
    try:
        db_size = os.path.getsize(db_path)
    except FileNotFoundError:
        db_size = None
    return {
        "db_size": db_size,
        "bilti_count": row["count"],
        "last_backup": get_last_backup_time(con),
    }
