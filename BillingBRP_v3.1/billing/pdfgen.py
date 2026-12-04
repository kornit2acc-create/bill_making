"""Draws the receipt PDF (layout modelled on SampleBill.pdf)."""
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import qrcode
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import promptpay
from thaitext import baht_text

BASE = Path(__file__).parent
for _name, _file in (("Thai", "tahoma.ttf"), ("Thai-Bold", "tahomabd.ttf")):
    _path = BASE / "fonts" / _file
    if not _path.exists():
        raise SystemExit(f"Missing font {_path}. Run install.bat (it copies Tahoma from Windows).")
    pdfmetrics.registerFont(TTFont(_name, str(_path)))

W, H = A4
LM, RM = 36, W - 36
# header row + category bands: one pale blue-grey (#EBF0F5 on white). Drawn as a 20% overlay of a darker
# blue-grey so the table's column lines stay visible through it.
BAND = HexColor("#9BB4CD")
BAND_ALPHA = 0.2
D2 = Decimal("0.01")

# vertical layout, measured from top of page (pt)
B1_T, B1_B, B2_B = 88, 170, 216
TB_T, TB_HEAD, TB_BOT = 222, 30, 622
TOT_ROW = 26
TOT_BOT = TB_BOT + 4 * TOT_ROW   # bottom edge of the totals block: fixed, so signatures and QR never move
TOT_MAX_H = 300                  # with many categories the rows get thinner instead of growing past this
# columns
X_NO, X_DESC, X_QTY, X_PRICE, X_AMT = LM, 72, 341, 395, 481
PAD = 8


def money(x) -> str:
    return f"{Decimal(x).quantize(D2, ROUND_HALF_UP):,.2f}"


def qty_fmt(q: Decimal) -> str:
    return f"{q:,.0f}" if q == q.to_integral() else f"{q:,.2f}".rstrip("0").rstrip(".")


def y(top):  # convert top-based coordinate to PDF coordinate
    return H - top


def compute(bill):
    """Normalise items to Decimals and compute totals. Returns (sections, subtotal, vat, total)."""
    n = 0
    sections = []
    for cat in bill["categories"]:
        items = []
        for it in cat["items"]:
            qty = Decimal(str(it.get("qty") or 0))
            price = Decimal(str(it.get("price") or 0))
            n += 1
            items.append({"no": n, "desc": it["desc"], "qty": qty, "price": price,
                          "amount": (qty * price).quantize(D2, ROUND_HALF_UP)})
        sections.append({"name": cat.get("name", ""), "items": items,
                         "total": sum((i["amount"] for i in items), Decimal(0))})
    subtotal = sum((s["total"] for s in sections), Decimal(0))
    vat = (subtotal * Decimal(str(bill["vat_rate"])) / 100).quantize(D2, ROUND_HALF_UP) if bill["vat"] else Decimal(0)
    return sections, subtotal, vat, subtotal + vat


def row_h(row, desc_w):
    """Height (pt) of one table row: ("cat", ..) heading or ("item", ..)."""
    if row[0] == "item":
        return max(22, len(simpleSplit(row[1]["desc"], "Thai", 9.5, desc_w)) * 12.5 + 10)
    return 26


def paginate(sections, use_cat, desc_w):
    """Split into pages of rows. Category mode starts every category on a new page."""
    cap = TB_BOT - TB_T - TB_HEAD - 6
    pages, cur, used = [], [], 0

    def add(row, cont_head=None):
        nonlocal cur, used
        h = row_h(row, desc_w)
        if used + h > cap and cur:
            pages.append(cur)
            cur, used = [], 0
            if cont_head:
                cur.append(("cat", {"name": cont_head + " (ต่อ)"}))
                used += 26
        cur.append(row)
        used += h

    for s in sections:
        if use_cat:
            if cur:
                pages.append(cur)
                cur, used = [], 0
            cur.append(("cat", {"name": s["name"] or "-"}))
            used += 26
        head = (s["name"] or "-") if use_cat else None
        for it in s["items"]:
            add(("item", it), head)
    if cur or not pages:
        pages.append(cur)
    return pages


def render(bill, out_path: Path, receiver_id: str):
    sections, subtotal, vat, total = compute(bill)
    use_cat = bill["use_category"]
    desc_w = X_QTY - X_DESC - 2 * PAD
    pages = paginate(sections, use_cat, desc_w)
    tot = total_rows(bill, sections, use_cat, subtotal, vat, total)
    last_bot = totals_geom(len(tot))[1]   # on the last page the table ends where the totals block starts
    if sum(row_h(r, desc_w) for r in pages[-1]) > last_bot - TB_T - TB_HEAD - 6:
        pages.append([])                  # the totals need more room than the last page has left

    c = canvas.Canvas(str(out_path), pagesize=A4)
    c.setTitle(f"Bill {bill['bill_no']} {bill['plate']}")
    qr_img = None
    if total > 0:
        qr = qrcode.QRCode(border=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(promptpay.payload(receiver_id, total))
        qr.make(fit=True)
        qr_img = ImageReader(qr.make_image(fill_color="black", back_color="white").get_image())

    for pi, rows in enumerate(pages):
        last = pi == len(pages) - 1
        draw_header(c, bill, pi + 1, len(pages))
        draw_table(c, rows, last_bot if last else TB_BOT)
        if last:
            draw_totals(c, tot, total, qr_img)
        c.showPage()
    c.save()
    return {"subtotal": subtotal, "vat": vat, "total": total, "pages": len(pages), "sections": sections}


# reportlab draws Thai letter by letter without the font's stacking rules, so a tone mark that follows a vowel
# written above the letter (ั ิ ี ึ ื ็ ํ) lands on top of it (สิ้น looks like สืน). Those tone marks are lifted.
UPPER = set("ัิีึื็ํ")
TONE = set("่้๊๋")
TONE_LIFT = 0.28   # of the font size


def text(c, x, top, s, font="Thai", size=10, align="l"):
    c.setFont(font, size)
    if any(a in UPPER and b in TONE for a, b in zip(s, s[1:])):
        x -= {"l": 0, "c": stringWidth(s, font, size) / 2, "r": stringWidth(s, font, size)}[align]
        prev = ""
        for ch in s:
            c.drawString(x, y(top) + (size * TONE_LIFT if ch in TONE and prev in UPPER else 0), ch)
            x += stringWidth(ch, font, size)
            prev = ch
        return
    fn = {"l": c.drawString, "r": c.drawRightString, "c": c.drawCentredString}[align]
    fn(x, y(top), s)


def draw_header(c, b, page, npages):
    logo = BASE / "assets" / "logo.png"
    lw = 140
    c.drawImage(str(logo), RM - lw, y(28) - lw * 0.375, width=lw, height=lw * 0.375, mask="auto")
    text(c, 285, 62, "ใบเสร็จรับเงิน", "Thai-Bold", 15, "c")
    if npages > 1:
        text(c, LM, 40, f"หน้า {page}/{npages}", size=8)

    c.setStrokeColor(black)
    c.setLineWidth(0.8)
    c.rect(LM, y(B2_B), RM - LM, B2_B - B1_T)
    c.setLineWidth(1.6)
    c.line(LM, y(B1_B), RM, y(B1_B))
    c.setLineWidth(0.8)
    xs = 412
    c.line(xs, y(B1_T), xs, y(B1_B))

    L = lambda x, t, label, val="": (text(c, x, t, label, size=9.5),
                                     text(c, x + c.stringWidth(label, "Thai", 9.5) + 6, t, val, size=9.5))
    t0 = B1_T + 14
    L(LM + 10, t0, "ชื่อ", b["customer"])
    addr = simpleSplit(b["address"], "Thai", 9.5, xs - LM - 60)[:2]
    text(c, LM + 10, t0 + 20, "ที่อยู่", size=9.5)
    for i, ln in enumerate(addr):
        text(c, LM + 45, t0 + 20 + i * 12, ln, size=9.5)
    L(LM + 10, t0 + 60, "เลขประจำตัวผู้เสียภาษี", b["tax_id"])
    L(xs + 10, t0, "เลขที่/ No. :", b["bill_no"])
    L(xs + 10, t0 + 20, "อ้างอิงใบเสนอราคา :", b["ref_quote"])
    L(xs + 10, t0 + 40, "อ้างอิงใบแจ้งซ่อม :", b["ref_repair"])
    L(xs + 10, t0 + 60, "วันที่ Date :", b["date"])

    t1 = B1_B + 14
    L(LM + 10, t1, "เลขทะเบียน", b["plate"])
    L(231, t1, "หมายเลขเครื่อง", b["engine_no"])
    L(425, t1, "เลขกิโลเมตร", b["mileage"])
    L(LM + 10, t1 + 20, "หมายเลขตัวถัง", b["chassis_no"])
    L(231, t1 + 20, "ยี่ห้อ", b["brand"])
    L(363, t1 + 20, "รุ่น", b["model"])
    L(466, t1 + 20, "สี", b["color"])


def band(c, top, h):
    """Full-width pale blue-grey strip (see-through, so column lines show)."""
    c.saveState()
    c.setFillColor(BAND)
    c.setFillAlpha(BAND_ALPHA)
    c.rect(LM, y(top + h), RM - LM, h, stroke=0, fill=1)
    c.restoreState()


def draw_table(c, rows, bot=TB_BOT):
    top = TB_T
    hb = top + TB_HEAD
    band(c, top, TB_HEAD)                      # shaded column-header row
    c.setLineWidth(0.8)
    c.rect(LM, y(bot), RM - LM, bot - top)
    c.line(LM, y(hb), RM, y(hb))
    for x in (X_DESC, X_QTY, X_PRICE, X_AMT):
        c.line(x, y(top), x, y(bot))
    heads = [((X_NO + X_DESC) / 2, "ลำดับ", "No."), ((X_DESC + X_QTY) / 2, "รายการ", "Description"),
             ((X_QTY + X_PRICE) / 2, "จำนวน", "Quantity"), ((X_PRICE + X_AMT) / 2, "ราคา / หน่วย", "Unit Price"),
             ((X_AMT + RM) / 2, "จำนวนเงิน", "Amount")]
    for cx, th, en in heads:
        text(c, cx, top + 12, th, "Thai-Bold", 9, "c")   # Thai bold, English regular
        text(c, cx, top + 24, en, "Thai", 8, "c")

    cur = hb + 4
    for kind, r in rows:
        if kind == "cat":
            if cur == hb + 4:  # first row: sit flush under the column header
                cur = hb
            band(c, cur, 24)
            text(c, X_DESC + PAD, cur + 16, r["name"], "Thai-Bold", 10.5)   # bold black heading
            cur += 24 + 2
        else:
            lines = simpleSplit(r["desc"], "Thai", 9.5, X_QTY - X_DESC - 2 * PAD)
            h = max(22, len(lines) * 12.5 + 10)
            text(c, (X_NO + X_DESC) / 2, cur + 15, str(r["no"]), "Thai-Bold", 9.5, "c")
            for i, ln in enumerate(lines):
                text(c, X_DESC + PAD, cur + 15 + i * 12.5, ln, size=9.5)
            text(c, (X_QTY + X_PRICE) / 2, cur + 15, qty_fmt(r["qty"]), size=9.5, align="c")
            text(c, X_AMT - PAD, cur + 15, money(r["price"]), size=9.5, align="r")
            text(c, RM - PAD, cur + 15, money(r["amount"]), size=9.5, align="r")
            cur += h


def total_rows(b, sections, use_cat, subtotal, vat, total):
    """Bottom of the bill as [(label, value)]: one "รวม" line per category, then VAT, then the grand total."""
    if use_cat:
        rows = [(f"รวม {s['name']}" if s["name"] else f"รวม หมวดที่ {i}", money(s["total"]))
                for i, s in enumerate(sections, 1)]
    else:
        rows = [("รวม", money(subtotal))]
    rows.append((f"Vat{b['vat_rate']:g}%", money(vat) if b["vat"] else ""))
    rows.append(("รวมทั้งสิ้น", money(total)))
    return rows


def totals_geom(n):
    """(row height, top edge) of a totals block with n rows. The bottom edge is always TOT_BOT."""
    h = min(n * TOT_ROW, TOT_MAX_H)
    return h / n, TOT_BOT - h


def wrap(s, font, size, width, maxlines):
    """Break s into at most maxlines lines that fit width (at a space when there is one), cutting with '...' if needed."""
    lines = []
    while s and len(lines) < maxlines:
        k = len(s)
        while k > 1 and stringWidth(s[:k], font, size) > width:
            k -= 1
        if k < len(s):
            cut = s.rfind(" ", 0, k + 1)
            if cut > k * 0.4:
                k = cut
        lines.append(s[:k].rstrip())
        s = s[k:].lstrip()
    if s:
        last = lines[-1]
        while last and stringWidth(last + "...", font, size) > width:
            last = last[:-1]
        lines[-1] = last + "..."
    return lines


def label_layout(label, tr, size):
    """Lines + font size for a totals label: shrink a little, then use two lines, else cut."""
    w = X_AMT - X_QTY - 2 * PAD
    while size > 8 and stringWidth(label, "Thai-Bold", size) > w:
        size -= 0.5
    if stringWidth(label, "Thai-Bold", size) <= w:
        return [label], size
    return wrap(label, "Thai-Bold", 8, w, 2 if tr >= 24 else 1), 8


def draw_totals(c, rows, total, qr_img):
    n = len(rows)
    tr, top = totals_geom(n)
    size = 9.5 if tr >= 20 else 8
    c.setLineWidth(0.8)
    c.rect(LM, y(TOT_BOT), RM - LM, TOT_BOT - top)
    c.line(X_QTY, y(top), X_QTY, y(TOT_BOT))
    c.line(X_AMT, y(top), X_AMT, y(TOT_BOT))
    for i, (label, val) in enumerate(rows):
        t = top + i * tr
        if i:
            c.line(LM if i == n - 1 else X_QTY, y(t), RM, y(t))
        lines, ls = label_layout(label, tr, size)
        lead = ls * 1.2
        for k, ln in enumerate(lines):
            text(c, X_QTY + PAD, t + tr / 2 + ls * 0.35 + (k - (len(lines) - 1) / 2) * lead, ln, "Thai-Bold", ls)
        text(c, RM - PAD, t + tr / 2 + size * 0.35, val, "Thai-Bold" if i == n - 1 else "Thai", size, "r")
    text(c, (LM + X_QTY) / 2, TOT_BOT - tr / 2 + 9.5 * 0.35, f"({baht_text(total)})", size=9.5, align="c")

    # signatures
    sy = TOT_BOT + 52
    for cx, lab in ((120, "ผู้รับเงิน"), (232, "ผู้ตรวจสอบ"), (345, "ผู้มีอำนาจลงนาม")):
        c.setDash(1, 2)
        c.line(cx - 48, y(sy), cx + 48, y(sy))
        c.setDash()
        text(c, cx, sy + 14, lab, size=9, align="c")
        text(c, cx, sy + 30, "วันที่..........................", size=9, align="c")

    # PromptPay QR (amount = grand total)
    if qr_img:
        qs = 70
        qx = RM - qs - 22
        qt = TOT_BOT + 12
        c.setFillColor(HexColor("#1C4E80"))
        c.roundRect(qx, y(qt + 15), qs, 15, 2, stroke=0, fill=1)
        c.setFillColor(white)
        text(c, qx + qs / 2, qt + 11, "PromptPay", "Thai-Bold", 9, "c")
        c.setFillColor(black)
        c.drawImage(qr_img, qx, y(qt + 15 + qs), width=qs, height=qs)
        text(c, qx + qs / 2, qt + 15 + qs + 9, f"{money(total)} บาท", size=7.5, align="c")
