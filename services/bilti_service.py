"""Bilti CRUD, payments, search, suggestions. No UI code here."""
import json
from . import calc

FIELDS = ["bilti_no", "date", "vehicle_no", "goods", "from_stop", "to_stop",
          "weight_ton", "broker_id", "kiraya", "advance", "commission", "note"]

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
    con.execute(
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
    r = con.execute("SELECT MAX(bilti_no) m FROM bilti").fetchone()
    return (r["m"] or 0) + 1


def is_duplicate(con, no: int, exclude_id: int | None = None) -> bool:
    r = con.execute("SELECT id FROM bilti WHERE bilti_no=? AND deleted=0", (no,)).fetchone()
    return bool(r) and r["id"] != exclude_id


def _clean(data: dict) -> dict:
    d = {k: data.get(k) for k in FIELDS}
    for k in ("kiraya", "advance", "commission"):
        d[k] = int(d[k] or 0)
    d["weight_ton"] = float(d["weight_ton"] or 0)
    if not d.get("bilti_no") or not d.get("date"):
        raise ValueError("bilti_no and date are required")
    if d["weight_ton"] < 0:
        raise ValueError("weight cannot be negative")
    calc.validate_amounts(d["kiraya"], d["advance"], d["commission"])
    return d


def create_bilti(con, data: dict) -> int:
    """Duplicate numbers are rejected by the DB; the UI should warn first via is_duplicate()."""
    d = _clean(data)
    cur = con.execute(
        f"INSERT INTO bilti({','.join(FIELDS)}) VALUES({','.join('?' * len(FIELDS))})",
        [d[k] for k in FIELDS])
    _audit(con, "bilti", cur.lastrowid, "create", None, d)
    con.commit()
    return cur.lastrowid


def get_bilti(con, bilti_id: int) -> dict | None:
    r = con.execute(BASE_SQL + " WHERE t.id=?", (bilti_id,)).fetchone()
    return _with_totals(r) if r else None


def update_bilti(con, bilti_id: int, data: dict) -> None:
    old = con.execute("SELECT * FROM bilti WHERE id=?", (bilti_id,)).fetchone()
    if not old:
        raise ValueError("bilti not found")
    d = _clean(data)
    con.execute(f"UPDATE bilti SET {','.join(k + '=?' for k in FIELDS)} WHERE id=?",
                [d[k] for k in FIELDS] + [bilti_id])
    _audit(con, "bilti", bilti_id, "update", {k: old[k] for k in FIELDS}, d)
    con.commit()


def delete_bilti(con, bilti_id: int) -> None:
    """Soft delete. The bilti_no is freed (set to -id) so it can be reused."""
    old = con.execute("SELECT * FROM bilti WHERE id=?", (bilti_id,)).fetchone()
    if not old:
        raise ValueError("bilti not found")
    con.execute("UPDATE bilti SET deleted=1, bilti_no=-id WHERE id=?", (bilti_id,))
    _audit(con, "bilti", bilti_id, "delete", {k: old[k] for k in FIELDS}, None)
    con.commit()


def copy_previous(con) -> dict:
    r = con.execute("SELECT vehicle_no,goods,from_stop,to_stop,broker_id FROM bilti "
                    "WHERE deleted=0 ORDER BY date DESC, id DESC LIMIT 1").fetchone()
    return dict(r) if r else {}


def add_payment(con, bilti_id, amount, direction, date, note=None) -> dict:
    """Overpayment is a warning (overpaid=True), not a block."""
    if direction not in ("to_driver", "from_party"):
        raise ValueError("bad direction")
    if int(amount) <= 0:
        raise ValueError("amount must be positive")
    before = get_bilti(con, bilti_id)
    if not before:
        raise ValueError("bilti not found")
    remaining = before["gari_baqaya"] if direction == "to_driver" else before["party_baqaya"]
    cur = con.execute("INSERT INTO payment(bilti_id,amount,date,direction,note) VALUES(?,?,?,?,?)",
                      (bilti_id, int(amount), date, direction, note))
    _audit(con, "payment", cur.lastrowid, "create", None,
           {"bilti_id": bilti_id, "amount": int(amount), "direction": direction})
    con.commit()
    return {"id": cur.lastrowid, "overpaid": int(amount) > remaining}


def list_payments(con, bilti_id):
    return [dict(r) for r in con.execute(
        "SELECT * FROM payment WHERE bilti_id=? ORDER BY date, id", (bilti_id,))]


def search(con, text=None, date_from=None, date_to=None, vehicle=None,
           broker_id=None, status=None, limit=50, offset=0) -> list[dict]:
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
    rows = con.execute(BASE_SQL + " WHERE " + " AND ".join(where) +
                       " ORDER BY t.date DESC, t.id DESC", args).fetchall()
    out = [_with_totals(r) for r in rows]
    if status:
        out = [d for d in out if d["status"] == status]
    return out[offset:offset + limit]


def suggestions(con, field: str, limit=30) -> list[str]:
    if field not in ("vehicle_no", "goods", "from_stop", "to_stop"):
        raise ValueError("bad field")
    rows = con.execute(
        f"SELECT {field} v, COUNT(*) c FROM bilti WHERE deleted=0 AND {field} IS NOT NULL "
        f"AND {field}<>'' GROUP BY {field} ORDER BY c DESC, v LIMIT ?", (limit,))
    return [r["v"] for r in rows]


def get_audit(con, entity, entity_id):
    return [dict(r) for r in con.execute(
        "SELECT * FROM audit_log WHERE entity=? AND entity_id=? ORDER BY id", (entity, entity_id))]
