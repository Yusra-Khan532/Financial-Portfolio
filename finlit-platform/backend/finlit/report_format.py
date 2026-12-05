"""Part 13R: the website's number and date formats (frontend/src/lib/format.ts), in Python, for the company report PDFs. Kept to the same output as the
browser's Intl.NumberFormat("en-IN"): Indian grouping (12,34,567), half-up rounding of the decimal as written, a true minus sign, "—" for a blank.
tests/fixtures/format_golden.json holds the same cases for both languages (tests/test_report_format.py and frontend/src/lib/formatGolden.test.ts)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

MINUS = "−"
BLANK = "—"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")   # the house short months (task #542: "Sep", not en-IN's "Sept")
LONG_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _group_in(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def nf(n: float, d: int = 2) -> str:
    """format.ts nf: |n| with `d` decimals, Indian grouping."""
    q = Decimal(1).scaleb(-d) if d else Decimal(1)
    v = Decimal(repr(abs(float(n)))).quantize(q, rounding=ROUND_HALF_UP)
    whole, _, frac = f"{v:f}".partition(".")
    return _group_in(whole) + ("." + frac if d else "")


def num(n: Optional[float], d: int = 2) -> str:
    if n is None:
        return BLANK
    return (MINUS if n < 0 else "") + nf(n, d)


def signed(n: Optional[float], d: int = 2, unit: str = "%") -> str:
    if n is None:
        return BLANK
    return ("▲ +" if n > 0 else ("▼ " + MINUS) if n < 0 else "") + nf(n, d) + unit


def cr(n: Optional[float]) -> str:
    """Crore amount, switching to lakh crore (L) above Rs 1,00,000 Cr."""
    if n is None:
        return BLANK
    if abs(n) >= 100000:
        return (MINUS if n < 0 else "") + nf(n / 100000, 2) + " L"
    return num(n, 0)


def pct(n: Optional[float], d: int = 2) -> str:
    return BLANK if n is None else num(n, d) + "%"


def fmt_unit(v: Optional[float], unit: Optional[str] = None) -> str:
    if v is None:
        return BLANK
    if unit == "%":
        return num(v) + "%"
    if unit == "x":
        return num(v) + "×"
    if unit == "Cr":
        return "₹" + cr(v) + " Cr"
    if unit == "days":
        return num(v, 0) + " days"
    return num(v)


def _day(iso: Optional[str]) -> Optional[date]:
    try:
        return date.fromisoformat(str(iso)[:10]) if len(str(iso)) == 10 else datetime.fromisoformat(str(iso).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def date_in(iso: Optional[str]) -> str:
    """format.ts dateIN with its default options: '5 Sep 2026'."""
    if not iso:
        return BLANK
    d = _day(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}" if d else str(iso)



def day_text(d: Optional[date]) -> str:
    """The house date (task #542, format.ts fmtDate): '4 Dec 2026', no leading zero, "Sep" not "Sept". '' for no date."""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}" if d else ""


def time_ist(t: Optional[datetime], with_day: bool = False) -> str:
    """The house time in India (format.ts fmtTime / fmtDateTime): '3:59 pm IST', or '4 Dec, 3:59 pm IST' with the day. '' for no time."""
    if not t:
        return ""
    from zoneinfo import ZoneInfo
    d = t.astimezone(ZoneInfo("Asia/Kolkata")) if t.tzinfo else t
    hm = f"{d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'} IST"
    return f"{d.day} {MONTHS[d.month - 1]}, {hm}" if with_day else hm

def date_long(iso: Optional[str]) -> str:
    """toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" }): '30 June 2026' (the quarter's end, section 04)."""
    if not iso:
        return BLANK
    d = _day(iso)
    return f"{d.day} {LONG_MONTHS[d.month - 1]} {d.year}" if d else str(iso)
