"""How figures and names are written in every alert, on the page and on WhatsApp: ₹1,316.50, ₹340 Cr, 5.4%, 24 Dec, and company names without "Ltd"."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, List, Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
_LTD = re.compile(r"[\s,.]+(?:private\s+|pvt\.?\s+)?(?:limited|ltd)\.?(?=\s*(?:\(|$))", re.I)


def company(name: Optional[str], symbol: str = "") -> str:
    """"Sahyadri Power Ltd." -> "Sahyadri Power"."""
    n = re.sub(r"\s+", " ", (name or "")[:200]).strip()
    return _LTD.sub("", n).strip(" ,.") or n or symbol


def group(whole: str) -> str:
    """Indian grouping: 1234567 -> 12,34,567."""
    if len(whole) <= 3:
        return whole
    head, tail, parts = whole[:-3], whole[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + parts + [tail])


def number(v: Any, places: int = 2) -> str:
    """Whole numbers without decimals, others with two: 800 -> "800", 611.7 -> "611.70"."""
    f = round(float(v), places)
    sign, f = ("-" if f < 0 else ""), abs(f)
    if f == int(f):
        return sign + group(str(int(f)))
    whole, frac = f"{f:.{places}f}".split(".")
    return f"{sign}{group(whole)}.{frac}"


def price(v: Any, kind: Optional[str] = "stock") -> str:
    return number(v) if kind == "index" else "₹" + number(v)


def crore(v: Any) -> str:
    f = float(v)
    return ("-" if f < 0 else "") + "₹" + number(abs(f), 0 if abs(f) >= 100 else 2) + " Cr"


def pct(v: Any, places: int = 1) -> str:
    """5.4 -> "5.4%", 5.0 -> "5%": the size only, the sign is said in words."""
    f = f"{abs(float(v)):.{places}f}"
    return (f.rstrip("0").rstrip(".") if "." in f else f) + "%"


def updown(v: Any, places: int = 1) -> str:
    f = round(float(v), places)
    return "unchanged" if f == 0 else ("up " if f > 0 else "down ") + pct(f, places)


def day(d: date) -> str:
    return f"{d.day} {d:%b}"


def long_day(d: date) -> str:
    return f"{d.day} {d:%B}"


def clock(t: datetime) -> str:
    t = t.astimezone(IST)
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'am' if t.hour < 12 else 'pm'}"


def names(items: List[str], shown: int = 3) -> str:
    """"A, B, C and 4 more"; "A and B" when there are no more."""
    more = len(items) - shown
    if more > 0:
        return ", ".join(items[:shown]) + f" and {more} more"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""
