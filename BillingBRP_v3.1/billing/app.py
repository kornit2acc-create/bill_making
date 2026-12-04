"""Bill maker web app (Flask). Started by serve.py via run.bat at http://127.0.0.1:5000."""
import csv
import json
import os
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

import pdfgen
from paths import BACKUP as OUT  # the data folder (see paths.py)
from thaitext import thai_date

BASE = Path(__file__).parent
DATA = OUT / "data"
BILL_IDX = OUT / "bill_index.csv"
ITEM_IDX = OUT / "item_index.csv"
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8-sig"))
VERSION = (BASE / "VERSION.txt").read_text(encoding="utf-8").strip()  # shown at the bottom of every page
DATA.mkdir(exist_ok=True)

BILL_COLS = ["bill_no", "date", "plate", "customer", "tax_id", "use_category", "vat",
             "subtotal", "vat_amount", "total", "pdf_file", "paid"]   # paid: "0" = not paid yet (see accounting.is_paid)
ITEM_COLS = ["bill_no", "date", "plate", "customer", "category", "line_no", "description",
             "qty", "unit_price", "amount"]

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True

import accounting  # noqa: E402  (accounting module: /accounting)
import auth  # noqa: E402  (password lock + users)
app.register_blueprint(accounting.bp)
app.register_blueprint(auth.bp)

NO_RIGHT = "ไม่มีสิทธิ์ใช้ข้อมูลนี้ — กรุณาเข้าสู่ระบบ"


LOCAL_HOSTS = {"127.0.0.1", "localhost"}


@app.before_request
def block_other_sites():
    """Only this PC's own pages may talk to the app (stops other websites and DNS-rebinding tricks)."""
    if request.host.rsplit(":", 1)[0] not in LOCAL_HOSTS:
        abort(403)
    origin = request.headers.get("Origin")
    if origin and urlparse(origin).hostname not in LOCAL_HOSTS:
        abort(403)
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        abort(403)


@app.after_request
def security_headers(resp):
    resp.headers["X-Frame-Options"] = "DENY"            # nobody can embed the pages in another site
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


def read_csv(p):
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(p, cols, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)


def next_bill_no(d: date) -> str:
    """PREFIX-BuddhistYear-Month-running number per month, e.g. BRP-2569-11-0004."""
    prefix = f"{CFG.get('bill_prefix', 'BRP')}-{d.year + 543}-{d.month:02d}-"
    seqs = [int(r["bill_no"][len(prefix):]) for r in read_csv(BILL_IDX)
            if r["bill_no"].startswith(prefix) and r["bill_no"][len(prefix):].isdigit()]
    return f"{prefix}{max(seqs, default=0) + 1:04d}"


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", s).strip(" .")


@app.context_processor
def inject_shop():
    return {"shop": CFG["shop_name"], "version": VERSION}


@app.get("/api/backup")
def api_backup():
    """Where the shop data lives - shown in the notice at the bottom of every page."""
    return jsonify(path=str(OUT))


@app.post("/api/backup/open")
def api_backup_open():
    """Open the data folder in Windows Explorer (the program runs on the same PC as the browser).
    Open to everyone: whoever sits at this PC can open the folder in Explorer anyway."""
    os.startfile(OUT)
    return jsonify(ok=True)


@app.get("/api/version")
def api_version():
    """Used by run.bat / check_version.bat to see which copy of the program is running."""
    return jsonify(version=VERSION, folder=str(BASE))


@app.get("/")
def index():
    return render_template("index.html", vat_rate=CFG["vat_rate"], active="bill")


@app.get("/search")
def search_page():
    return render_template("search.html", active="search")


@app.get("/logo.png")
def logo():
    return send_from_directory(BASE / "assets", "logo.png")


def _norm(s):  # for matching: ignore spaces, dashes, dots and case ("กม6529" finds "กม 6529")
    return re.sub(r"[\s\-.]", "", s or "").lower()


@app.get("/api/search")
def api_search():
    """Bills whose customer name, licence plate or bill number contains the query (newest first)."""
    q = _norm(request.args.get("q", ""))
    own = auth.visible_history()
    bills = [b for b in read_csv(BILL_IDX) if own is None or b["bill_no"] in own]
    if q:
        bills = [b for b in bills if q in _norm(b["plate"]) or q in _norm(b["customer"]) or q in _norm(b["bill_no"])]
    bills.sort(key=lambda b: (b["date"], b["bill_no"]), reverse=True)
    bills = bills[:200] if q else bills[:20]
    items = defaultdict(list)
    wanted = {b["bill_no"] for b in bills}
    money = {b["bill_no"]: auth.can_view("bills", b["bill_no"]) for b in bills}  # False = repair history only
    for r in read_csv(ITEM_IDX):
        if r["bill_no"] in wanted:
            m = money[r["bill_no"]]
            items[r["bill_no"]].append({"category": r["category"], "desc": r["description"], "qty": r["qty"],
                                        "price": float(r["unit_price"] or 0) if m else None,
                                        "amount": float(r["amount"] or 0) if m else None})
    return jsonify([{"bill_no": b["bill_no"], "date": b["date"], "plate": b["plate"], "customer": b["customer"],
                     "total": float(b["total"] or 0) if money[b["bill_no"]] else None, "vat": b["vat"] == "1",
                     "pdf": b["pdf_file"] if money[b["bill_no"]] else None,
                     "paid": accounting.is_paid(b) if money[b["bill_no"]] else None,
                     "items": items[b["bill_no"]], "can_edit": auth.can_edit("bills", b["bill_no"])}
                    for b in bills])


@app.get("/api/next_no")
def api_next_no():
    try:
        d = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        d = date.today()
    return jsonify(bill_no=next_bill_no(d))


def trash(*paths):
    """Move files to backup/trash instead of deleting them for good."""
    t = OUT / "trash"
    t.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for p in paths:
        if p.exists():
            p.replace(t / f"{stamp}_{p.name}")


@app.get("/api/bill/<bill_no>")
def api_get_bill(bill_no):
    """Saved form data of a bill, used to re-open it for editing."""
    if not auth.can_edit("bills", bill_no):
        return jsonify(error=NO_RIGHT), 403
    row = next((r for r in read_csv(BILL_IDX) if r["bill_no"] == bill_no), None)
    p = DATA / f"{Path(row['pdf_file']).stem}.json" if row else None
    if not p or not p.exists():
        return jsonify(error="ไม่พบข้อมูลใบเสร็จนี้"), 404
    return jsonify(json.loads(p.read_text(encoding="utf-8")))


@app.post("/api/bill/<bill_no>/paid")
def api_bill_paid(bill_no):
    """Mark a bill as paid / not paid yet (the PDF does not change)."""
    if not auth.can_edit("bills", bill_no):
        return jsonify(error=NO_RIGHT), 403
    paid = bool((request.get_json() or {}).get("paid"))
    rows = read_csv(BILL_IDX)
    row = next((r for r in rows if r["bill_no"] == bill_no), None)
    if not row:
        return jsonify(error="ไม่พบใบเสร็จ"), 404
    row["paid"] = "1" if paid else "0"
    write_csv(BILL_IDX, BILL_COLS, rows)
    form = DATA / f"{Path(row['pdf_file']).stem}.json"     # keep the saved form in step, so "edit" shows the same status
    if form.exists():
        data = json.loads(form.read_text(encoding="utf-8"))
        data["paid"] = paid
        form.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return jsonify(ok=True, paid=paid)


@app.delete("/api/bill/<bill_no>")
def api_delete_bill(bill_no):
    if not auth.can_edit("bills", bill_no):
        return jsonify(error=NO_RIGHT), 403
    row = next((r for r in read_csv(BILL_IDX) if r["bill_no"] == bill_no), None)
    if not row:
        return jsonify(error="ไม่พบใบเสร็จ"), 404
    write_csv(BILL_IDX, BILL_COLS, [r for r in read_csv(BILL_IDX) if r["bill_no"] != bill_no])
    write_csv(ITEM_IDX, ITEM_COLS, [r for r in read_csv(ITEM_IDX) if r["bill_no"] != bill_no])
    trash(OUT / row["pdf_file"], DATA / f"{Path(row['pdf_file']).stem}.json")
    return jsonify(ok=True)


@app.get("/api/suggest")
def api_suggest():
    """Item suggestions: any known description containing the typed text (min 4 characters)."""
    q = request.args.get("q", "").strip().lower()
    if len(q) < 4:
        return jsonify([])
    known = {}  # desc -> [count, last price]
    seed = BASE / "items_seed.csv"
    if seed.exists():
        for line in seed.read_text(encoding="utf-8-sig").splitlines():
            desc, _, price = line.partition(",")
            if desc.strip():
                known[desc.strip()] = [0, price.strip()]
    own = auth.visible_history()
    for r in read_csv(ITEM_IDX):  # oldest first, so the latest price wins
        if own is not None and r["bill_no"] not in own:
            continue
        k = known.setdefault(r["description"], [0, ""])
        k[0] += 1
        if auth.can_view("bills", r["bill_no"]):  # history-only users get the names, not the prices
            k[1] = r["unit_price"]
    hits = [(-v[0], d, v[1]) for d, v in known.items() if q in d.lower()]
    hits.sort()
    return jsonify([{"desc": d, "price": p} for _, d, p in hits[:8]])


@app.get("/bills/<path:name>")
def bills(name):
    """Only bill PDFs are served (never users.json, the CSV files, ...)."""
    own = auth.visible("bills")
    rows = [r for r in read_csv(BILL_IDX) if own is None or r["bill_no"] in own]
    if name not in {r["pdf_file"] for r in rows}:
        abort(403 if own is not None else 404)
    return send_from_directory(OUT, name)


@app.post("/api/generate")
def api_generate():
    f = request.get_json()
    try:
        d = datetime.strptime(f["date"], "%Y-%m-%d").date()
    except (KeyError, ValueError):
        return jsonify(error="วันที่ไม่ถูกต้อง"), 400
    if CFG["promptpay_id"].strip("0") == "":
        return jsonify(error="กรุณาตั้งค่า promptpay_id ใน billing/config.json ก่อน (ผู้รับเงินของ QR)"), 400

    use_cat = bool(f.get("use_category"))
    cats = []
    for c in f.get("categories", []):
        items = [i for i in c.get("items", []) if str(i.get("desc", "")).strip()]
        if items or (use_cat and c.get("name", "").strip()):
            cats.append({"name": c.get("name", "").strip(), "items": items})
    if not any(c["items"] for c in cats):
        return jsonify(error="กรุณาเพิ่มรายการอย่างน้อย 1 รายการ"), 400
    if use_cat:
        cats = [c for c in cats if c["items"]]

    g = lambda k: str(f.get(k, "")).strip()
    bill_no = g("bill_no") or next_bill_no(d)
    if not auth.can_edit("bills", bill_no) and any(r["bill_no"] == bill_no for r in read_csv(BILL_IDX)):
        return jsonify(error=f"เลขที่ {bill_no} มีอยู่แล้ว — กรุณาใช้เลขอื่น"), 403
    bill = {
        "bill_no": bill_no, "date": thai_date(d), "use_category": use_cat,
        "vat": bool(f.get("vat")), "vat_rate": CFG["vat_rate"], "categories": cats,
        **{k: g(k) for k in ("customer", "address", "tax_id", "ref_quote", "ref_repair", "plate",
                             "engine_no", "chassis_no", "mileage", "brand", "model", "color")},
    }

    # file name = licence plate; if another bill already owns that name, add the bill number
    stem = safe_name(bill["plate"]) or bill_no
    owner = DATA / f"{stem}.json"
    if owner.exists() and json.loads(owner.read_text(encoding="utf-8")).get("bill_no") != bill_no:
        stem = f"{stem}_{bill_no}"
    pdf_name = f"{stem}.pdf"

    try:
        res = pdfgen.render(bill, OUT / pdf_name, CFG["promptpay_id"])
    except ValueError as e:
        return jsonify(error=str(e)), 400

    # accounting index (one row per bill + one row per line item)
    all_bills = read_csv(BILL_IDX)
    old = next((r for r in all_bills if r["bill_no"] == bill_no), None)  # set when editing an existing bill
    bill_rows = [r for r in all_bills if r["bill_no"] != bill_no]
    bill_rows.append({"bill_no": bill_no, "date": d.isoformat(), "plate": bill["plate"],
                      "customer": bill["customer"], "tax_id": bill["tax_id"],
                      "use_category": int(use_cat), "vat": int(bill["vat"]),
                      "subtotal": res["subtotal"], "vat_amount": res["vat"], "total": res["total"],
                      "pdf_file": pdf_name, "paid": "1" if f.get("paid", True) else "0"})
    item_rows = [r for r in read_csv(ITEM_IDX) if r["bill_no"] != bill_no]
    for s in res["sections"]:
        for it in s["items"]:
            item_rows.append({"bill_no": bill_no, "date": d.isoformat(), "plate": bill["plate"],
                              "customer": bill["customer"], "category": s["name"], "line_no": it["no"],
                              "description": it["desc"], "qty": it["qty"], "unit_price": it["price"],
                              "amount": it["amount"]})
    write_csv(BILL_IDX, BILL_COLS, bill_rows)
    write_csv(ITEM_IDX, ITEM_COLS, item_rows)
    (DATA / f"{stem}.json").write_text(json.dumps(f | {"bill_no": bill_no}, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    if old and old["pdf_file"] != pdf_name:  # plate changed -> the old file name is obsolete
        trash(OUT / old["pdf_file"], DATA / f"{Path(old['pdf_file']).stem}.json")
    auth.remember("bills", bill_no)
    return jsonify(ok=True, file=pdf_name, url=f"/bills/{pdf_name}", bill_no=bill_no,
                   total=str(res["total"]), pages=res["pages"])
