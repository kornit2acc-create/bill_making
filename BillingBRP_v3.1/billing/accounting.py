"""Accounting module: income/expense summary, manual entries, calendar data.

Income from printed bills comes from backup/bill_index.csv (written by the bill maker).
Other income / expenses are kept in backup/ledger.csv.
Income (bills and other income) has a payment status in the "paid" column: "0" = not paid yet; anything else,
including a missing column in data from older versions, = paid.
"""
import csv
import uuid
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, render_template, request

import auth
from paths import BACKUP

OUT = BACKUP  # the data folder (see paths.py)
BILL_IDX = OUT / "bill_index.csv"
LEDGER = OUT / "ledger.csv"
COLS = ["id", "date", "type", "category", "description", "amount", "paid"]

bp = Blueprint("accounting", __name__)

DEFAULT_CATS = {
    "expense": ["ค่าอะไหล่", "ค่าแรงช่าง", "เงินเดือน", "ค่าเช่า", "ค่าน้ำ/ค่าไฟ", "ค่าเครื่องมือ/อุปกรณ์", "ค่าขนส่ง", "อื่นๆ"],
    "income": ["รายได้อื่นๆ", "ขายของเก่า", "ดอกเบี้ย", "อื่นๆ"],
}


def _read(p):
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_ledger(rows):
    OUT.mkdir(exist_ok=True)
    with LEDGER.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)


def is_paid(row):
    """Payment status of a bill / income row. Older data has no "paid" column: it counts as paid."""
    return str(row.get("paid") or "").strip() != "0"


def _dec(s):
    try:
        return Decimal(str(s))
    except InvalidOperation:
        return Decimal(0)


def _bills():
    """Bill rows this user may see (see auth.py)."""
    own = auth.visible("bills")
    return [r for r in _read(BILL_IDX) if own is None or r["bill_no"] in own]


def _entries():
    own = auth.visible("entries")
    return [r for r in _read(LEDGER) if own is None or r["id"] in own]


TOTAL_KEYS = ("bill", "other", "expense", "bill_unpaid", "other_unpaid")


def _zero():
    return {k: Decimal(0) for k in TOTAL_KEYS}


def _day_totals(prefix):
    """date -> totals (bill, other, expense + the unpaid part of bill / other) for dates starting with prefix."""
    days = defaultdict(_zero)
    for r in _bills():
        if r["date"].startswith(prefix):
            days[r["date"]]["bill"] += _dec(r["total"])
            if not is_paid(r):
                days[r["date"]]["bill_unpaid"] += _dec(r["total"])
    for r in _entries():
        if r["date"].startswith(prefix):
            if r["type"] == "income":
                days[r["date"]]["other"] += _dec(r["amount"])
                if not is_paid(r):
                    days[r["date"]]["other_unpaid"] += _dec(r["amount"])
            else:
                days[r["date"]]["expense"] += _dec(r["amount"])
    return days


def _pack(t):
    inc = t["bill"] + t["other"]
    unpaid = t["bill_unpaid"] + t["other_unpaid"]
    return {"bill": float(t["bill"]), "other": float(t["other"]), "income": float(inc),
            "expense": float(t["expense"]), "net": float(inc - t["expense"]),
            "bill_unpaid": float(t["bill_unpaid"]), "other_unpaid": float(t["other_unpaid"]),
            "unpaid": float(unpaid), "net_paid": float(inc - unpaid - t["expense"])}


@bp.get("/accounting")
def page():
    return render_template("accounting.html", active="acc")


@bp.get("/api/acc/month")
def month():
    ym = request.args.get("ym", datetime.now().strftime("%Y-%m"))
    days = _day_totals(ym)
    total = _zero()
    for t in days.values():
        for k in total:
            total[k] += t[k]
    return jsonify(days={d: _pack(t) for d, t in days.items()}, total=_pack(total))


BILL_CAT = "รายได้จากใบเสร็จ"


def _group(rows, empty, records=False):
    """rows -> [{name, amount, count, unpaid, unpaid_count, ...}], biggest first.
    records=True (income): every bill / entry is listed with its payment status, not-paid first.
    records=False (expenses): items with the same description are added up."""
    groups = {}
    for r in rows:
        g = groups.setdefault(r["cat"].strip() or empty,
                              {"amount": Decimal(0), "count": 0, "unpaid": Decimal(0), "unpaid_count": 0, "rows": []})
        g["amount"] += r["amount"]
        g["count"] += 1
        if not r["paid"]:
            g["unpaid"] += r["amount"]
            g["unpaid_count"] += 1
        g["rows"].append(r)
    out = []
    for n, g in groups.items():
        e = {"name": n, "amount": float(g["amount"]), "count": g["count"],
             "unpaid": float(g["unpaid"]), "unpaid_count": g["unpaid_count"]}
        if records:
            recs = sorted(g["rows"], key=lambda r: r["date"], reverse=True)
            recs.sort(key=lambda r: r["paid"])                      # not paid first, newest first inside each
            e["records"] = [{"key": r["key"], "date": r["date"], "desc": r["desc"].strip() or "-", "ref": r["ref"],
                             "amount": float(r["amount"]), "paid": r["paid"], "can_edit": r["can_edit"]} for r in recs]
        else:
            items = {}
            for r in g["rows"]:
                it = items.setdefault(r["desc"].strip() or "-", {"amount": Decimal(0), "count": 0})
                it["amount"] += r["amount"]
                it["count"] += 1
            e["items"] = sorted(({"desc": d, "amount": float(i["amount"]), "count": i["count"]} for d, i in items.items()),
                                key=lambda i: -i["amount"])
        out.append(e)
    return sorted(out, key=lambda g: -g["amount"])


@bp.get("/api/acc/summary")
def summary():
    """Totals per category between two dates (inclusive). Printed bills are one income category.
    Income is split into paid / not paid yet everywhere (totals, chart data, categories, records)."""
    a, b = request.args.get("from", ""), request.args.get("to", "")
    inside = lambda d: a <= d <= b
    rows = []  # {kind, cat, desc, amount, date, paid, key, ref, can_edit}
    for r in _bills():
        if inside(r["date"]):
            rows.append({"kind": "income", "cat": BILL_CAT, "amount": _dec(r["total"]), "date": r["date"],
                         "desc": " · ".join(x for x in (r["plate"], r["customer"]) if x) or r["bill_no"],
                         "ref": r["bill_no"], "paid": is_paid(r), "key": "bill:" + r["bill_no"],
                         "can_edit": auth.can_edit("bills", r["bill_no"])})
    for r in _entries():
        if inside(r["date"]):
            income = r["type"] == "income"
            rows.append({"kind": r["type"], "cat": r["category"], "desc": r["description"], "amount": _dec(r["amount"]),
                         "date": r["date"], "ref": "", "paid": is_paid(r) if income else True, "key": "entry:" + r["id"],
                         "can_edit": auth.can_edit("entries", r["id"])})
    t = _zero()
    for r in rows:
        if r["kind"] == "expense":
            t["expense"] += r["amount"]
            continue
        k = "bill" if r["cat"] == BILL_CAT else "other"
        t[k] += r["amount"]
        if not r["paid"]:
            t[k + "_unpaid"] += r["amount"]
    # chart data: one bucket per day (short ranges) or per month
    gran = "day" if (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days <= 62 else "month"
    cut = (lambda d: d) if gran == "day" else (lambda d: d[:7])
    periods = defaultdict(lambda: {"income": Decimal(0), "expense": Decimal(0), "unpaid": Decimal(0)})
    series = defaultdict(lambda: defaultdict(Decimal))         # "income|รายได้จากใบเสร็จ" -> period -> amount
    unpaid = defaultdict(lambda: defaultdict(Decimal))         # same keys, only the not-paid part
    for r in rows:
        key, p = r["kind"] + "|" + (r["cat"].strip() or "ไม่ระบุหมวด"), cut(r["date"])
        periods[p][r["kind"]] += r["amount"]
        series[key][p] += r["amount"]
        if not r["paid"]:
            periods[p]["unpaid"] += r["amount"]
            unpaid[key][p] += r["amount"]
    num = lambda d: {k: float(v) for k, v in d.items()}
    return jsonify(gran=gran, total=_pack(t), bill_count=sum(r["cat"] == BILL_CAT for r in rows),
                   periods={p: num(x) for p, x in periods.items()},
                   series={k: num(x) for k, x in series.items()},
                   series_unpaid={k: num(x) for k, x in unpaid.items()},
                   income=_group([r for r in rows if r["kind"] == "income"], "ไม่ระบุหมวด", records=True),
                   expense=_group([r for r in rows if r["kind"] == "expense"], "ไม่ระบุหมวด"))


@bp.get("/api/acc/day")
def day():
    d = request.args.get("date", "")
    bills = [{"bill_no": r["bill_no"], "plate": r["plate"], "customer": r["customer"],
              "total": float(_dec(r["total"])), "pdf": r["pdf_file"], "paid": is_paid(r),
              "can_edit": auth.can_edit("bills", r["bill_no"])}
             for r in _bills() if r["date"] == d]
    entries = [{**r, "amount": float(_dec(r["amount"])), "paid": is_paid(r) if r["type"] == "income" else True,
                "can_edit": auth.can_edit("entries", r["id"])}
               for r in _entries() if r["date"] == d]
    return jsonify(bills=bills, entries=entries)


@bp.get("/api/acc/categories")
def categories():
    used = defaultdict(list)
    for r in _read(LEDGER):
        if r["category"] and r["category"] not in used[r["type"]]:
            used[r["type"]].append(r["category"])
    return jsonify({t: list(dict.fromkeys(used[t] + DEFAULT_CATS[t])) for t in DEFAULT_CATS})


@bp.post("/api/acc/entry")
def save_entry():
    f = request.get_json()
    try:
        datetime.strptime(f["date"], "%Y-%m-%d")
        amount = Decimal(str(f["amount"])).quantize(Decimal("0.01"))
    except (KeyError, ValueError, InvalidOperation):
        return jsonify(error="วันที่หรือจำนวนเงินไม่ถูกต้อง"), 400
    if f.get("type") not in ("income", "expense") or amount <= 0:
        return jsonify(error="กรุณาเลือกประเภทและใส่จำนวนเงินมากกว่า 0"), 400
    row = {"id": f.get("id") or uuid.uuid4().hex[:10], "date": f["date"], "type": f["type"],
           "category": str(f.get("category", "")).strip(), "description": str(f.get("description", "")).strip(),
           "amount": str(amount),
           "paid": ("1" if f.get("paid", True) else "0") if f["type"] == "income" else ""}
    rows = _read(LEDGER)
    for i, r in enumerate(rows):
        if r["id"] == row["id"]:
            if not auth.can_edit("entries", row["id"]):
                return jsonify(error="ไม่มีสิทธิ์แก้ไขรายการนี้"), 403
            rows[i] = row
            break
    else:
        rows.append(row)
    _write_ledger(rows)
    auth.remember("entries", row["id"])
    return jsonify(ok=True)


@bp.post("/api/acc/entry/<eid>/paid")
def set_entry_paid(eid):
    """Mark an income entry as paid / not paid yet."""
    if not auth.can_edit("entries", eid):
        return jsonify(error="ไม่มีสิทธิ์แก้ไขรายการนี้"), 403
    paid = bool((request.get_json() or {}).get("paid"))
    rows = _read(LEDGER)
    row = next((r for r in rows if r["id"] == eid and r["type"] == "income"), None)
    if not row:
        return jsonify(error="ไม่พบรายการรายรับนี้"), 404
    row["paid"] = "1" if paid else "0"
    _write_ledger(rows)
    return jsonify(ok=True, paid=paid)


@bp.delete("/api/acc/entry/<eid>")
def delete_entry(eid):
    if not auth.can_edit("entries", eid):
        return jsonify(error="ไม่มีสิทธิ์ลบรายการนี้"), 403
    _write_ledger([r for r in _read(LEDGER) if r["id"] != eid])
    return jsonify(ok=True)
