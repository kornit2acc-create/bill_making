"""PromptPay (Thai QR Payment, EMVCo) payload builder."""
import re
from decimal import Decimal


def _crc16(data: str) -> str:
    crc = 0xFFFF
    for b in data.encode("ascii"):
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value):02d}{value}"


def payload(receiver: str, amount: Decimal | None = None) -> str:
    """receiver: mobile (10 digits), national/tax ID (13 digits) or e-wallet (15 digits)."""
    digits = re.sub(r"\D", "", receiver)
    if len(digits) == 10:  # mobile number -> 0066XXXXXXXXX
        sub, target = "01", "0066" + digits[1:]
    elif len(digits) == 13:
        sub, target = "02", digits
    elif len(digits) == 15:
        sub, target = "03", digits
    else:
        raise ValueError("PromptPay ID must be a 10-digit phone, 13-digit ID or 15-digit e-wallet number")

    merchant = _tlv("00", "A000000677010111") + _tlv(sub, target)
    amt = amount is not None and amount > 0
    body = (
        _tlv("00", "01")
        + _tlv("01", "11")  # same as the sample bill's QR (static QR with preset amount)
        + _tlv("29", merchant)
        + _tlv("53", "764")
    )
    if amt:
        body += _tlv("54", f"{amount:.2f}")
    body += _tlv("58", "TH") + "6304"
    return body + _crc16(body)
