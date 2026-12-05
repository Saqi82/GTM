"""Reports and ledgers. All amounts come from the same calc functions."""
import csv
import io
from datetime import date as _date
from . import bilti_service as bs


def build_report_csv(month: str, totals: dict) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["month", month])
    writer.writerow(["count", totals["count"]])
    writer.writerow(["kiraya", totals["kiraya"]])
    writer.writerow(["advance", totals["advance"]])
    writer.writerow(["commission", totals["commission"]])
    writer.writerow(["weight_ton", totals["weight_ton"]])
    writer.writerow([])
    writer.writerow(["broker", "count", "commission"])
    for name, values in totals["by_broker"].items():
        writer.writerow([name, values["count"], values["commission"]])
    writer.writerow([])
    writer.writerow(["route", "count"])
    for route, count in totals["by_route"].items():
        writer.writerow([route, count])
    writer.writerow([])
    writer.writerow(["vehicle", "count", "commission"])
    for name, values in totals["by_vehicle"].items():
        writer.writerow([name, values["count"], values["commission"]])
    return output.getvalue()


def _all(con, **kw):
    return bs.search(con, limit=10**9, **kw)


def _totals(rows):
    return {"count": len(rows),
            "kiraya": sum(r["kiraya"] for r in rows),
            "advance": sum(r["advance"] for r in rows),
            "commission": sum(r["commission"] for r in rows),
            "weight_ton": round(sum(r["weight_ton"] for r in rows), 3)}


def daily(con, day: str) -> dict:
    return _totals(_all(con, date_from=day, date_to=day))


def monthly(con, ym: str) -> dict:
    rows = _all(con, date_from=f"{ym}-01", date_to=f"{ym}-31")
    res = _totals(rows)
    for key, name in (("broker_name", "by_broker"), ("vehicle_no", "by_vehicle")):
        agg = {}
        for r in rows:
            a = agg.setdefault(r[key] or "-", {"count": 0, "commission": 0})
            a["count"] += 1
            a["commission"] += r["commission"]
        res[name] = agg
    routes = {}
    for r in rows:
        k = f"{r['from_stop']} -> {r['to_stop']}"
        routes[k] = routes.get(k, 0) + 1
    res["by_route"] = routes
    return res


def monthly_commission_series(con, year: int) -> list[int]:
    return [monthly(con, f"{year}-{m:02d}")["commission"] for m in range(1, 13)]


def gari_ledger(con, vehicle: str) -> dict:
    rows = sorted(_all(con, vehicle=vehicle), key=lambda r: (r["date"], r["id"]))
    bal, lines = 0, []
    for r in rows:
        bal += r["gari_milega"] - r["paid_to_driver"]
        lines.append({"bilti_no": r["bilti_no"], "date": r["date"], "kiraya": r["kiraya"],
                      "commission": r["commission"], "gari_milega": r["gari_milega"],
                      "paid": r["paid_to_driver"], "balance": bal})
    return {"lines": lines, "balance": bal}


def gari_dena_list(con) -> list[dict]:
    agg = {}
    for r in _all(con):
        agg[r["vehicle_no"]] = agg.get(r["vehicle_no"], 0) + r["gari_baqaya"]
    out = [{"vehicle": v, "baqaya": b} for v, b in agg.items() if b > 0]
    return sorted(out, key=lambda x: -x["baqaya"])


def broker_ledger(con, broker_id: int) -> dict:
    rows = _all(con, broker_id=broker_id)
    return {"trips": len(rows), "kiraya": sum(r["kiraya"] for r in rows),
            "commission": sum(r["commission"] for r in rows),
            "party_baqaya": sum(r["party_baqaya"] for r in rows)}


def party_lena_list(con, today: str | None = None) -> list[dict]:
    t = _date.fromisoformat(today) if today else _date.today()
    out = []
    for r in _all(con):
        if r["party_baqaya"] > 0:
            days = (t - _date.fromisoformat(r["date"])).days
            bucket = "0-7" if days <= 7 else "8-30" if days <= 30 else "30+"
            out.append({"bilti_no": r["bilti_no"], "broker": r["broker_name"],
                        "baqaya": r["party_baqaya"], "days": days,
                        "bucket": bucket, "red_flag": bucket == "30+"})
    return sorted(out, key=lambda x: -x["days"])
