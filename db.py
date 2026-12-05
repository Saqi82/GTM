"""GTM database layer: SQLite, offline, versioned migrations."""
import os
import sqlite3
from datetime import datetime, timezone


class DatabaseOperationError(RuntimeError):
    """Technical database failures are logged separately from user-facing errors."""

SCHEMA_V1 = """
CREATE TABLE broker(
  id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
  phone TEXT, is_own INTEGER NOT NULL DEFAULT 0);
CREATE TABLE vehicle(
  id INTEGER PRIMARY KEY, number TEXT UNIQUE NOT NULL,
  owner_name TEXT, driver_name TEXT, mobile TEXT);
CREATE TABLE bilti(
  id INTEGER PRIMARY KEY,
  bilti_no INTEGER UNIQUE NOT NULL,
  date TEXT NOT NULL,
  vehicle_no TEXT, goods TEXT, from_stop TEXT, to_stop TEXT,
  weight_ton REAL NOT NULL DEFAULT 0,
  broker_id INTEGER REFERENCES broker(id),
  kiraya INTEGER NOT NULL DEFAULT 0,
  advance INTEGER NOT NULL DEFAULT 0,
  commission INTEGER NOT NULL DEFAULT 0,
  note TEXT,
  deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE payment(
  id INTEGER PRIMARY KEY,
  bilti_id INTEGER NOT NULL REFERENCES bilti(id),
  amount INTEGER NOT NULL CHECK(amount > 0),
  date TEXT NOT NULL,
  direction TEXT NOT NULL CHECK(direction IN ('to_driver','from_party')),
  note TEXT);
CREATE TABLE audit_log(
  id INTEGER PRIMARY KEY, entity TEXT, entity_id INTEGER, action TEXT,
  old_value TEXT, new_value TEXT, time TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX ix_bilti_date ON bilti(date);
CREATE INDEX ix_bilti_vehicle ON bilti(vehicle_no);
CREATE INDEX ix_bilti_broker ON bilti(broker_id);
CREATE INDEX ix_payment_bilti ON payment(bilti_id);
"""
SCHEMA_V2 = """
PRAGMA foreign_keys=OFF;
BEGIN;
CREATE TABLE bilti_v2(
  id INTEGER PRIMARY KEY,
  bilti_no INTEGER NOT NULL,
  date TEXT NOT NULL,
  vehicle_no TEXT, goods TEXT, from_stop TEXT, to_stop TEXT,
  weight_ton REAL NOT NULL DEFAULT 0,
  broker_id INTEGER REFERENCES broker(id),
  kiraya INTEGER NOT NULL DEFAULT 0,
  advance INTEGER NOT NULL DEFAULT 0,
  commission INTEGER NOT NULL DEFAULT 0,
  note TEXT,
  deleted INTEGER NOT NULL DEFAULT 0);
INSERT INTO bilti_v2(
  id,bilti_no,date,vehicle_no,goods,from_stop,to_stop,weight_ton,broker_id,
  kiraya,advance,commission,note,deleted)
SELECT id,bilti_no,date,vehicle_no,goods,from_stop,to_stop,weight_ton,broker_id,
       kiraya,advance,commission,note,deleted FROM bilti;
DROP TABLE bilti;
ALTER TABLE bilti_v2 RENAME TO bilti;
CREATE INDEX ix_bilti_date ON bilti(date);
CREATE INDEX ix_bilti_vehicle ON bilti(vehicle_no);
CREATE INDEX ix_bilti_broker ON bilti(broker_id);
COMMIT;
PRAGMA foreign_keys=ON;
"""
MIGRATIONS = {1: SCHEMA_V1, 2: SCHEMA_V2}
LATEST_VERSION = max(MIGRATIONS)


def get_db_path() -> str:
    d = os.environ.get("FLET_APP_STORAGE_DATA")
    if d:
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "gtm.db")
    return "gtm.db"


def get_app_storage_dir() -> str:
    d = os.environ.get("FLET_APP_STORAGE_DATA")
    if d:
        os.makedirs(d, exist_ok=True)
        return d
    return os.path.dirname(os.path.abspath(get_db_path()))


def log_technical_error(context: str, error: BaseException) -> None:
    log_path = os.path.join(get_app_storage_dir(), "gtm.log")
    timestamp = datetime.now(timezone.utc).isoformat()
    try:
        with open(log_path, "a", encoding="utf-8") as log:
            log.write(f"{timestamp} {context}: {type(error).__name__}: {error}\n")
    except OSError:
        pass


def run_db(con: sqlite3.Connection, operation, context: str):
    try:
        return operation(con)
    except sqlite3.Error as error:
        log_technical_error(context, error)
        raise DatabaseOperationError(context) from error


def execute(con: sqlite3.Connection, sql: str, parameters=(), context: str = "ڈیٹا بیس کارروائی"):
    return run_db(con, lambda db: db.execute(sql, parameters), context)


def commit(con: sqlite3.Connection, context: str = "ڈیٹا بیس محفوظ کرنا") -> None:
    run_db(con, lambda db: db.commit(), context)


def executemany(con: sqlite3.Connection, sql: str, parameters, context: str = "ڈیٹا بیس محفوظ کرنا"):
    return run_db(con, lambda db: db.executemany(sql, parameters), context)


def migrate(con: sqlite3.Connection) -> None:
    v = con.execute("PRAGMA user_version").fetchone()[0]
    for ver in sorted(MIGRATIONS):
        if ver > v:
            con.executescript(MIGRATIONS[ver])
            con.execute(f"PRAGMA user_version={ver}")
    con.commit()


def connect(path: str | None = None) -> sqlite3.Connection:
    try:
        con = sqlite3.connect(path or get_db_path())
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        migrate(con)
        return con
    except sqlite3.Error as error:
        log_technical_error("ڈیٹا بیس کھولنا", error)
        raise DatabaseOperationError("ڈیٹا بیس کھولنا") from error


def ensure_own_broker(con, name="Apna Adda") -> int:
    r = execute(con, "SELECT id FROM broker WHERE is_own=1", context="بروکر پڑھنا").fetchone()
    if r:
        return r["id"]
    cur = execute(con, "INSERT INTO broker(name,is_own) VALUES(?,1)", (name,), "بروکر محفوظ کرنا")
    commit(con, "بروکر محفوظ کرنا")
    return cur.lastrowid
