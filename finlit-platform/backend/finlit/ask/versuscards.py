"""A commodity against an index (B3, 23 Dec 2026; h2h run 6, CMD-10: "How has gold performed against the Nifty over 20 years?" got no card).

FinLit stores gold's and silver's MCX daily prices (near-month futures, rolled at each expiry; GET /api/commodity-prices/history, up to 3 years)
and the Nifty 50's and Bank Nifty's daily levels (GET /api/indices/{code}/history, up to 5 years). The card compares the two over the span FinLit
holds both: each move from its first to its last close, its yearly compounded rate, the dates and the source; a span asked that is longer than
FinLit holds is said plainly, never filled. Describes past prices; never a view, a forecast or advice.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from ..report_format import day_text

COMMODITIES = (("gold", "gold", "Gold"), ("silver", "silver", "Silver"))
INDICES = (("bank nifty", "NIFBAN", "Bank Nifty"), ("nifty bank", "NIFBAN", "Bank Nifty"), ("nifty 50", "NIF50", "Nifty 50"),
           ("nifty50", "NIF50", "Nifty 50"), ("nifty", "NIF50", "Nifty 50"))
INDEX_NAME = {c: n for _, c, n in INDICES}
COMMODITY_NAME = {c: n for _, c, n in COMMODITIES}
VERSUS = re.compile(r"\b(?:against|vs|versus|compared? (?:with|to)|relative to|beaten|beat|outperform\w*|or)\b")
PERFORMED = re.compile(r"\b(?:perform\w*|returns?|returned|done|do|did|grown|grew|gained|moved|beaten|beat|outperform\w*)\b")
OTHER = re.compile(r"\b(?:should|buy|sell|invest\w*|better|best|worth|good|bad|safe|will|would|next|forecast|predict\w*|expect\w*|outlook|why|"
                   r"etfs?|funds?|expense|price today|today|now|dollar|usd|rupee)\b")
YEARS = re.compile(r"\b(\d{1,2}|one|two|three|four|five|ten|twenty)\s+years?\b")
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "twenty": 20}
CMD_RANGE, INDEX_YEARS = "3Y", 5


def norm(q: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", (q or "").lower().replace("'s", "")).split())


def versus_ask(question: str) -> Optional[Tuple[str, str, Optional[int]]]:
    """(commodity code, index code, years asked or None) for "how has gold done against the Nifty (over N years)"; None otherwise. Pure: tested."""
    q = f" {norm(question)} "
    if len(q) > 160 or OTHER.search(q) or not VERSUS.search(q) or not PERFORMED.search(q):
        return None
    cmd = next((c for w, c, _ in COMMODITIES if f" {w} " in q), None)
    idx = next((c for w, c, _ in INDICES if f" {w} " in q), None)
    if cmd is None or idx is None:
        return None
    m = YEARS.search(q)
    years = (WORDS.get(m.group(1)) or int(m.group(1))) if m else None
    return cmd, idx, years


def _num(v: Any) -> Optional[float]:
    try:
        return float(str(v).replace(",", "")) if v is not None and str(v).strip() else None
    except ValueError:
        return None


def _day(iso: str) -> str:
    return day_text(date.fromisoformat(iso[:10]))


def _pct(r: float) -> str:
    return f"{r * 100:+.1f}%"


def versus_lines(cmd: Dict[str, Any], idx: Dict[str, Any], years: Optional[int]) -> Optional[List[str]]:
    """The comparison over the span both histories hold, or None when either is empty. Pure: tested."""
    cs = [(str(c.get("day"))[:10], _num(c.get("close"))) for c in cmd.get("candles") or []]
    cs = [(d, v) for d, v in cs if len(d) == 10 and v]
    xs = [(str(r.get("d"))[:10], _num(r.get("c"))) for r in idx.get("rows") or []]
    xs = [(d, v) for d, v in xs if len(d) == 10 and v]
    if not cs or not xs:
        return None
    start, end = max(cs[0][0], xs[0][0]), min(cs[-1][0], xs[-1][0])
    c0 = next(((d, v) for d, v in cs if d >= start), None)
    x0 = next(((d, v) for d, v in xs if d >= start), None)
    c1 = next(((d, v) for d, v in reversed(cs) if d <= end), None)
    x1 = next(((d, v) for d, v in reversed(xs) if d <= end), None)
    if not (c0 and x0 and c1 and x1) or c1[0] <= c0[0] or x1[0] <= x0[0]:
        return None
    span = (date.fromisoformat(end) - date.fromisoformat(start)).days / 365.25
    cname, iname = cmd.get("name") or COMMODITY_NAME.get(cmd.get("code"), "The commodity"), idx.get("name") or INDEX_NAME.get(idx.get("code"), "the index")
    unit = str(cmd.get("unit") or "").replace("₹ ", "")
    out: List[str] = []
    if years and years > span + 0.25:
        out.append(f"- {years} years is more than FinLit holds: {cname.lower()}'s daily prices go back to {_day(cs[0][0])} and the {iname}'s daily "
                   f"levels to {_day(xs[0][0])}, so the comparison covers {_day(start)} to {_day(end)}, the span FinLit holds both. [FinLit price history]")
    rc, rx = c1[1] / c0[1] - 1, x1[1] / x0[1] - 1
    yc, yx = (c1[1] / c0[1]) ** (1 / span) - 1, (x1[1] / x0[1]) ** (1 / span) - 1
    out.append(f"- {cname}: ₹{c0[1]:,.2f} to ₹{c1[1]:,.2f} {unit}, {_pct(rc)} ({_pct(yc)} a year compounded) [{cmd.get('source') or 'MCX futures price'}, "
               f"near-month, rolled at each expiry; FinLit commodity history]")
    out.append(f"- {iname}: {x0[1]:,.2f} to {x1[1]:,.2f} points, {_pct(rx)} ({_pct(yx)} a year compounded) [FinLit index history; the price index, "
               f"dividends not included]")
    out.append(f"- Over the same {span:.1f} years, {cname.lower()} moved {_pct(rc)} and the {iname} {_pct(rx)}. [FinLit price history]")
    return out


async def versus_card(gw: Any, question: str) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask, a history not read or empty)."""
    ask = versus_ask(question)
    if ask is None:
        return None
    cmd, idx, years = ask
    c = await gw.json("/api/commodity-prices/history", {"code": cmd, "range": CMD_RANGE}, subject="The commodity history")
    x = await gw.json(f"/api/indices/{idx}/history", {"years": INDEX_YEARS}, subject="The index history")
    lines = versus_lines(c or {}, x or {}, years)
    if not lines:
        return None
    head = f"{COMMODITY_NAME[cmd]} against the {INDEX_NAME[idx]}, from FinLit's stored daily prices:"
    return {"kind": "versus", "text": "\n".join([head] + lines), "pages": [{"to": "/markets", "label": "Markets today"}],
            "sources": ["get_market_overview"], "shared": False, "subject": {"kind": "market", "id": f"{cmd}-vs-{idx.lower()}"}}
