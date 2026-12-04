"""Thai helpers: baht in words, Buddhist-era dates."""
from datetime import date
from decimal import Decimal

_D = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
_P = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"]


def _below_million(n: int) -> str:
    s = str(n)
    out = ""
    for i, ch in enumerate(s):
        d, pos = int(ch), len(s) - i - 1
        if d == 0:
            continue
        if pos == 1:
            out += ("" if d == 1 else "ยี่" if d == 2 else _D[d]) + "สิบ"
        elif pos == 0 and d == 1 and len(s) > 1:
            out += "เอ็ด"
        else:
            out += _D[d] + _P[pos]
    return out


def _number(n: int) -> str:
    if n == 0:
        return "ศูนย์"
    parts = []
    while n:
        parts.append(n % 1_000_000)
        n //= 1_000_000
    out = ""
    for i, p in enumerate(reversed(parts)):
        if p:
            out += _below_million(p)
        if i < len(parts) - 1:
            out += "ล้าน"
    return out


def baht_text(amount: Decimal) -> str:
    amount = Decimal(amount).quantize(Decimal("0.01"))
    baht, satang = divmod(int(amount * 100), 100)
    s = _number(baht) + "บาท"
    return s + ("ถ้วน" if satang == 0 else _number(satang) + "สตางค์")


def thai_date(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}/{d.year + 543}"
