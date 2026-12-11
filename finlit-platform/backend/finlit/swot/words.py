"""Plain words for the portfolio summary (task #551): Indian number formats, dates, and the two guards every sentence passes before it is shown.

  rupees(v)        Rs in Indian format: "₹12,400", "₹1.6 lakh", "₹2.35 crore"
  pct(v)           "12.3%"   (one decimal, ".0" dropped)
  day(d)           "4 Dec 2026"
  advice_words(t)  the advice words a text uses (buy, sell, exit, switch, hold, add, add more, book profit, recommend, target, best, ...): the spec's
                   ground rule 4 and the site's standing rule. "exit load" and "buy price" are names of figures, not advice, and are allowed.
  numbers_in(t)    every number a text states, as floats (lakh and crore read as rupees)
  invented(t, ok)  the numbers of a text that are not among the allowed numbers `ok` (ground rule 5: no invented numbers)

Pure functions, no I/O. Information only, not investment advice.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date
from typing import Any, List, Optional, Set

DISCLAIMER = "Describes your holdings from their NAVs, filings and prices; not a recommendation. General information, not investment advice."
NO_GOAL = "No goal was given, so this view assumes a long horizon (5+ years)."
NOTHING = "Nothing notable"

# Ground rule 4 and the prompt's rule 4, plus the site's standing list (CLAUDE.md: buy / sell / hold / reduce / avoid / accumulate / target / best).
ADVICE = re.compile(
    r"\b(?:buy(?:ing|s)?(?![- ](?:price|prices|date|dates|nav|navs))|sell(?:ing|s)?|exit(?:ing|s)?(?![- ]load)|switch(?:ing|es|ed)?|holds?"
    r"|add(?:ing)?(?: more)?|book(?:ing)? (?:profit|profits|gains)|recommend\w*|target\w*|best|reduce|avoid|accumulate|multibagger|top pick|should)\b",
    re.I)
_NUM = re.compile(r"(?<![\w.])[-−]?(?:₹\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:lakh|crore|cr|L)\b)?")


def advice_words(text: str) -> List[str]:
    return sorted({m.group(0).lower() for m in ADVICE.finditer(text or "")})


def _round(v: float, dp: int) -> str:
    s = f"{v:.{dp}f}"
    return s[:-2] if dp == 1 and s.endswith(".0") else s


def pct(v: Optional[float], dp: int = 1) -> str:
    return "–" if v is None else _round(v, dp) + "%"


def num(v: Optional[float], dp: int = 1) -> str:
    return "–" if v is None else _round(v, dp)


def indian(n: int) -> str:
    """12345678 -> '1,23,45,678'."""
    s = str(abs(int(n)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    return ("-" if n < 0 else "") + s


def rupees(v: Optional[float]) -> str:
    if v is None:
        return "–"
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e7:
        return f"{sign}₹{a / 1e7:.2f} crore"
    if a >= 1e5:
        return f"{sign}₹{f'{a / 1e5:.2f}'.rstrip('0').rstrip('.')} lakh"
    return f"{sign}₹{indian(round(a))}"


def crore(v: Optional[float]) -> str:
    return "–" if v is None else f"₹{indian(round(v))} crore"


def day(d: Any) -> str:
    if not d:
        return "–"
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d[:10])
        except ValueError:      # task #616 rework: one unreadable date never fails a whole summary; it is shown as the source wrote it
            return d.strip()[:20] or "–"
    return f"{d.day} {d.strftime('%b %Y')}"


def months(n: Optional[float]) -> str:
    if n is None:
        return "–"
    n = int(round(n))
    if n >= 24 and n % 12 == 0:
        return f"{n // 12} years"
    return f"{n} {'month' if n == 1 else 'months'}"


def times(v: Optional[float]) -> str:
    return "–" if v is None else _round(v, 1) + "×"


def names(xs: List[str], limit: int = 3) -> str:
    xs = [x for x in xs if x]
    if len(xs) > limit:
        return ", ".join(xs[:limit]) + f" and {len(xs) - limit} more"
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def bold(name: str) -> str:
    return f"**{name}**"


# ------------------------------------------------------------------------------------------------ numbers

def _value(tok: str) -> Optional[float]:
    t = tok.replace("₹", "").replace(",", "").replace("−", "-").strip()
    mult = 1.0
    m = re.match(r"^(-?[\d.]+)\s?(lakh|crore|cr|L)?$", t)
    if not m:
        return None
    if m.group(2) == "lakh" or m.group(2) == "L":
        mult = 1e5
    elif m.group(2) in ("crore", "cr"):
        mult = 1e7
    try:
        return float(m.group(1)) * mult
    except ValueError:
        return None


def numbers_in(text: str) -> List[float]:
    out = []
    for m in _NUM.finditer(text or ""):
        v = _value(m.group(0))
        if v is not None and not math.isnan(v):
            out.append(v)
    return out


def _decimals(tok: str) -> int:
    t = tok.replace(",", "")
    m = re.search(r"\.(\d+)", t)
    return len(m.group(1)) if m else 0


def allowed_numbers(*payloads: Any) -> Set[float]:
    """Every number found anywhere in the payloads (their JSON text, so pre-formatted strings count too), plus small counting words the
    sentences use (1 to 12, the 3- and 5-year windows, 10 years)."""
    found: Set[float] = set(float(i) for i in range(0, 13))
    for p in payloads:
        text = p if isinstance(p, str) else json.dumps(p, ensure_ascii=False, default=str)
        for m in _NUM.finditer(text):
            v = _value(m.group(0))
            if v is not None:
                found.add(v)
                found.add(abs(v))
        for m in re.finditer(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", text):   # raw JSON numbers, also in exponent form
            try:
                v = float(m.group(0))
                found.add(v)
                found.add(abs(v))
            except ValueError:
                pass
    return found


def invented(text: str, ok: Set[float]) -> List[str]:
    """The numbers in `text` that no allowed number explains: equal after rounding to the text's own decimals, or, for rupees in lakh or crore,
    within the rounding of that unit. Years and days of dates are allowed when the payload has them (they are in `ok`)."""
    bad = []
    for m in _NUM.finditer(text or ""):
        tok = m.group(0)
        v = _value(tok)
        if v is None:
            continue
        v = abs(v)
        dp = _decimals(tok)
        unit = 1e7 if re.search(r"crore|cr\b", tok) else 1e5 if re.search(r"lakh|L\b", tok) else 1.0
        step = unit * (10 ** -dp)
        good = False
        for a in ok:
            a = abs(a)
            if unit == 1.0:
                if abs(round(a, dp) - v) < 1e-9 or (dp == 0 and abs(round(a) - v) < 1e-9):
                    good = True
                    break
            elif abs(a - v) <= step / 2 + 1e-6:
                good = True
                break
        if not good:
            bad.append(tok)
    return bad
