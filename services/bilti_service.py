"""Bilti CRUD, payments, search, suggestions. No UI code here."""
import json
import sqlite3
from datetime import datetime
from . import calc
from db import commit, ensure_own_broker, execute, executemany

FIELDS = ["bilti_no", "date", "vehicle_no", "goods", "from_stop", "to_stop",
          "weight_ton", "broker_id", "kiraya", "advance", "commission", "note"]
MAX_MONEY = 1_000_000_000
MAX_BILTI_NO = 99_999_999
MAX_WEIGHT_TON = 10_000.0

BASE_SQL = """
SELECT t.*, b.name AS broker_name,
  COALESCE(p.to_driver,0) AS paid_to_driver,
  COALESCE(p.from_party,0) AS paid_from_party
FROM bilti t
LEFT JOIN broker b ON b.id = t.broker_id
LEFT JOIN (
  SELECT bilti_id,
    SUM(CASE WHEN direction='to_driver' THEN amount END) AS to_driver,
    SUM(CASE WHEN direction='from_party' THEN amount END) AS from_party
  FROM payment GROUP BY bilti_id) p ON p.bilti_id = t.id
"""


def _audit(con, entity, eid, action, old=None, new=None):
    execute(con,
        "INSERT INTO audit_log(entity,entity_id,action,old_value,new_value) VALUES(?,?,?,?,?)",
        (entity, eid, action,
         json.dumps(old, ensure_ascii=False) if old is not None else None,
         json.dumps(new, ensure_ascii=False) if new is not None else None))


def _with_totals(row) -> dict:
    d = dict(row)
    d["gari_milega"] = calc.gari_milega(d["kiraya"], d["commission"])
    d["party_baqaya"] = calc.party_baqaya(d["kiraya"], d["advance"], d["paid_from_party"])
    d["gari_baqaya"] = calc.gari_baqaya(d["kiraya"], d["commission"], d["paid_to_driver"])
    d["adda_cash"] = calc.adda_cash(d["advance"], d["paid_from_party"], d["paid_to_driver"])
    d["status"] = calc.status(d["gari_baqaya"], d["party_baqaya"])
    return d


def next_bilti_no(con) -> int:
    r = execute(con, "SELECT MAX(bilti_no) m FROM bilti").fetchone()
    return (r["m"] or 0) + 1


def list_brokers(con) -> list[dict]:
    ensure_own_broker(con)
    rows = execute(con,
        "SELECT id, name, is_own FROM broker ORDER BY is_own DESC, name COLLATE NOCASE",
        context="بروکر فہرست پڑھنا")
    return [dict(r) for r in rows]


def create_broker(con, name: str) -> int:
    normalized = name.strip()
    if not normalized:
        raise ValueError("broker name is required")
    try:
        cur = execute(con, "INSERT INTO broker(name) VALUES(?)", (normalized,), "بروکر محفوظ کرنا")
        commit(con)
        return cur.lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError("broker name already exists") from error


def get_entry_defaults(con) -> dict:
    values = dict(execute(con,
        "SELECT key, value FROM settings WHERE key IN "
        "('last_entry_date', 'last_entry_broker')",
        context="آخری اندراج کی معلومات پڑھنا"))
    return {
        "date": values.get("last_entry_date"),
        "broker_id": int(values["last_entry_broker"])
        if values.get("last_entry_broker") else None,
    }


def remember_entry_defaults(con, date: str, broker_id: int | None) -> None:
    executemany(con,
        "INSERT INTO settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        [
            ("last_entry_date", date),
            ("last_entry_broker", str(broker_id or "")),
        ],
    )
    commit(con)


def entry_summary(kiraya: int, advance: int, commission: int,
                  paid_from_party: int = 0) -> dict:
    return {
        "gari_milega": calc.gari_milega(kiraya, commission),
        "party_baqaya": calc.party_baqaya(kiraya, advance, paid_from_party),
    }


def is_duplicate(con, no: int, exclude_id: int | None = None) -> bool:
    r = execute(con,
        "SELECT 1 FROM bilti WHERE bilti_no=? AND deleted=0 "
        "AND (? IS NULL OR id<>?) LIMIT 1",
        (no, exclude_id, exclude_id),
        "بلٹی نمبر کی جانچ").fetchone()
    return bool(r)


def _clean(data: dict, con=None) -> dict:
    d = {k: data.get(k) for k in FIELDS}
    d["bilti_no"] = int(d["bilti_no"]) if d["bilti_no"] not in (None, "") else 0
    for k in ("kiraya", "advance", "commission"):
        d[k] = int(d[k] or 0)
    try:
        d["weight_ton"] = float(d["weight_ton"] or 0)
    except (TypeError, ValueError):
        raise ValueError("weight_ton must be numeric") from None
    if d["bilti_no"] <= 0 or d["bilti_no"] > MAX_BILTI_NO:
        raise ValueError("bilti number is invalid")
    if not d.get("date"):
        raise ValueError("date is required")
    try:
        parsed = datetime.strptime(d["date"], "%Y-%m-%d")
        if parsed.strftime("%Y-%m-%d") != d["date"]:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("date is invalid") from None
    for key in ("vehicle_no",):
        d[key] = str(d.get(key) or "").strip()
        if not d[key]:
            raise ValueError(f"{key} is required")
    if d["broker_id"] not in (None, ""):
        d["broker_id"] = int(d["broker_id"])
    if d["broker_id"] is not None and d["broker_id"] <= 0:
        raise ValueError("broker_id is invalid")
    if d["weight_ton"] < 0 or d["weight_ton"] > MAX_WEIGHT_TON:
        raise ValueError("weight is invalid")
    d["note"] = str(d.get("note") or "").strip()
    for k in ("kiraya", "advance", "commission"):
        if d[k] < 0 or d[k] > MAX_MONEY:
            raise ValueError(f"{k} is invalid")
    calc.validate_amounts(d["kiraya"], d["advance"], d["commission"])
    return d


def create_bilti(con, data: dict) -> int:
    """Duplicate numbers are allowed; the UI should warn first via is_duplicate()."""
    d = _clean(data, con)
    cur = execute(con,
        f"INSERT INTO bilti({','.join(FIELDS)}) VALUES({','.join('?' * len(FIELDS))})",
        [d[k] for k in FIELDS])
    _audit(con, "bilti", cur.lastrowid, "create", None, d)
    commit(con)
    return cur.lastrowid


def get_bilti(con, bilti_id: int) -> dict | None:
    r = execute(con, BASE_SQL + " WHERE t.id=?", (bilti_id,), "بلٹی تفصیل پڑھنا").fetchone()
    return _with_totals(r) if r else None


def update_bilti(con, bilti_id: int, data: dict) -> None:
    old = execute(con, "SELECT * FROM bilti WHERE id=?", (bilti_id,), "بلٹی پڑھنا").fetchone()
    if not old:
        raise ValueError("bilti not found")
    d = _clean(data, con)
    execute(con, f"UPDATE bilti SET {','.join(k + '=?' for k in FIELDS)} WHERE id=?",
            [d[k] for k in FIELDS] + [bilti_id], "بلٹی میں تبدیلی محفوظ کرنا")
    _audit(con, "bilti", bilti_id, "update", {k: old[k] for k in FIELDS}, d)
    commit(con)


def delete_bilti(con, bilti_id: int) -> None:
    """Soft delete. The bilti_no is freed (set to -id) so it can be reused."""
    old = execute(con, "SELECT * FROM bilti WHERE id=?", (bilti_id,), "بلٹی پڑھنا").fetchone()
    if not old:
        raise ValueError("bilti not found")
    execute(con, "UPDATE bilti SET deleted=1, bilti_no=-id WHERE id=?", (bilti_id,), "بلٹی حذف کرنا")
    _audit(con, "bilti", bilti_id, "delete", {k: old[k] for k in FIELDS}, None)
    commit(con)


def copy_previous(con) -> dict:
    r = execute(con, "SELECT vehicle_no,goods,from_stop,to_stop,broker_id FROM bilti "
                    "WHERE deleted=0 ORDER BY date DESC, id DESC LIMIT 1",
                    context="پچھلی بلٹی پڑھنا").fetchone()
    return dict(r) if r else {}


def add_payment(con, bilti_id, amount, direction, date, note=None) -> dict:
    """Overpayment is a warning (overpaid=True), not a block."""
    if direction not in ("to_driver", "from_party"):
        raise ValueError("bad direction")
    if isinstance(amount, bool):
        raise ValueError("amount must be positive")
    try:
        amount = int(amount)
    except (TypeError, ValueError):
        raise ValueError("amount must be positive") from None
    if amount <= 0 or amount > MAX_MONEY:
        raise ValueError("amount must be positive")
    if not isinstance(date, str):
        raise ValueError("payment date is invalid")
    try:
        parsed = datetime.strptime(date, "%Y-%m-%d")
        if parsed.strftime("%Y-%m-%d") != date:
            raise ValueError
    except ValueError:
        raise ValueError("payment date is invalid") from None
    before = get_bilti(con, bilti_id)
    if not before:
        raise ValueError("bilti not found")
    remaining = before["gari_baqaya"] if direction == "to_driver" else before["party_baqaya"]
    cur = execute(con, "INSERT INTO payment(bilti_id,amount,date,direction,note) VALUES(?,?,?,?,?)",
                      (bilti_id, int(amount), date, direction, note))
    _audit(con, "payment", cur.lastrowid, "create", None,
           {"bilti_id": bilti_id, "amount": int(amount), "direction": direction})
    commit(con)
    return {"id": cur.lastrowid, "overpaid": int(amount) > remaining}


def list_payments(con, bilti_id):
    rows = execute(con,
        "SELECT * FROM payment WHERE bilti_id=? ORDER BY date, id", (bilti_id,),
        "ادائیگیوں کی فہرست پڑھنا")
    return [dict(r) for r in rows]


def search(con, text=None, date_from=None, date_to=None, vehicle=None,
           broker_id=None, status=None, limit=50, offset=0) -> list[dict]:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 1_000_000_000:
        raise ValueError("invalid page limit")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("invalid page offset")
    where, args = ["t.deleted=0"], []
    if text:
        like = f"%{text}%"
        where.append("(CAST(t.bilti_no AS TEXT) LIKE ? OR t.vehicle_no LIKE ? OR t.goods LIKE ? "
                     "OR t.from_stop LIKE ? OR t.to_stop LIKE ? OR b.name LIKE ?)")
        args += [like] * 6
    if date_from:
        where.append("t.date>=?"); args.append(date_from)
    if date_to:
        where.append("t.date<=?"); args.append(date_to)
    if vehicle:
        where.append("t.vehicle_no=?"); args.append(vehicle)
    if broker_id:
        where.append("t.broker_id=?"); args.append(broker_id)
    sql = BASE_SQL + " WHERE " + " AND ".join(where) + " ORDER BY t.date DESC, t.id DESC"
    if not status:
        sql += " LIMIT ? OFFSET ?"
        args += [limit, offset]
    rows = execute(con, sql, args, "بلٹی تلاش کرنا").fetchall()
    out = [_with_totals(r) for r in rows]
    if status:
        out = [d for d in out if d["status"] == status]
        return out[offset:offset + limit]
    return out


def suggestions(con, field: str, limit=30) -> list[str]:
    if field not in ("vehicle_no", "goods", "from_stop", "to_stop"):
        raise ValueError("bad field")
    rows = execute(con,
        f"SELECT {field} v, COUNT(*) c FROM bilti WHERE deleted=0 AND {field} IS NOT NULL "
        f"AND {field}<>'' GROUP BY {field} ORDER BY c DESC, v LIMIT ?", (limit,),
        "تجاویز پڑھنا")
    return [r["v"] for r in rows]


def get_audit(con, entity, entity_id):
    rows = execute(con,
        "SELECT * FROM audit_log WHERE entity=? AND entity_id=? ORDER BY id", (entity, entity_id),
        "تبدیلیوں کی تاریخ پڑھنا")
    return [dict(r) for r in rows]
