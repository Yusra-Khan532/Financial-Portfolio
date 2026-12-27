"""IPO cards (B3, 23 Dec 2026; task #873 M6-25, OWN-AI's analysis, the coordinator's queue): "Which recent IPOs in capital goods listed in 2026,
and how have they performed since listing?" got no card: the no-key path read only cards and Learn, while FinLit's IPO records (the IPO pages,
GET /api/ipos/history) hold every issue's sector, listing date, issue price, listing-day move and its move since listing.

One sector (NSE's classification names: a macro-sector, sector, industry or basic industry) and a listing year ("in 2026"; "recent" or none: the
last 12 months). An issue belongs to the sector by NSE's classification of its listed symbol, else by the sector its own issue record gives. Every
row with its listing date, its figures as the IPO record holds them, and the record's page; a figure not held is said, never filled. No issue found
says so plainly. Describes; never advises (whether to apply, buy or sell goes to the written answer).
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..report_format import day_text

IPO = re.compile(r"\b(?:ipos?|public issues?|initial public offerings?)\b")
YEAR = re.compile(r"\b(20[12]\d)\b")
# Anything beyond what the records hold goes to the written answer.
OTHER = re.compile(r"\b(?:should|buy|sell|apply|applying|subscrib\w*|subscription|invest|worth|good|bad|safe|risky|gmp|grey market|predict|forecast|will|"
                   r"expect\w*|why|target|allot\w*|upcoming|open now|opening|next|best|worst|my)\b")
MOST = 10
WINDOW_DAYS = 365


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9&\- ]+", " ", (text or "").lower().replace("’", "'").replace("'s ", " ")).split())


def sector_asked(question: str, names: Iterable[str]) -> Optional[str]:
    """The NSE classification name the question names (the longest that matches, as a whole phrase), or None. Pure: tested."""
    q = f" {norm(question)} "
    best: Optional[str] = None
    for n in names:
        k = norm(n)
        if k and f" {k} " in q and (best is None or len(k) > len(norm(best))):
            best = n
    return best


def asks_ipo(question: str, names: Iterable[str], this_year: Optional[int] = None) -> Optional[Tuple[str, Optional[int]]]:
    """(sector name, listing year or None for the last 12 months) for a question about one sector's IPOs and how they did ("this year": the
    current year in India); None otherwise. Pure: tested."""
    q = norm(question)
    if not q or not IPO.search(q) or OTHER.search(q):
        return None
    years = set(YEAR.findall(q))
    if len(years) > 1:
        return None
    sec = sector_asked(question, names)
    if sec is None:
        return None
    if not years and this_year is not None and re.search(r"\bthis year\b", q):
        return sec, this_year
    return sec, (int(years.pop()) if years else None)


def _pct(v: Any) -> Optional[str]:
    if not isinstance(v, (int, float)):
        return None
    return f"{v:+.1f}%".replace("+-", "-")


def _rs(v: Any) -> Optional[str]:
    if not isinstance(v, (int, float)):
        return None
    return f"₹{v:,.2f}".rstrip("0").rstrip(".") if v % 1 else f"₹{v:,.0f}"


def _day(iso: Any) -> str:
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def record_levels(name: str) -> Tuple[str, ...]:
    """The four NSE levels of the sector an issue record names (the records use NSE's basic industries: "Industrial Products", "Heavy Electrical
    Equipment"), placed in NSE's tree (finlit/taxonomy.py) at the deepest level the name is; () when NSE's tree has no such name. Pure: tested."""
    from .. import taxonomy
    by = taxonomy.tree()["by"]
    k = taxonomy.key(name)
    for level in reversed(taxonomy.LEVELS):
        entry = by[level].get(k) if k else None
        if entry:
            return tuple(str(entry[lv]) for lv in taxonomy.LEVELS[: taxonomy.LEVELS.index(level) + 1] if entry.get(lv))
    return ()


def in_sector(item: Dict[str, Any], sector: str, classes: Dict[str, Sequence[Optional[str]]]) -> bool:
    """By NSE's classification of the listed symbol (any of its four levels), else by the issue record's own sector: placed in NSE's tree and
    matched at every level (24 Dec 2026, M6-25: "capital goods" missed this year's issues the classification did not hold yet, whose records name
    "Industrial Products" or "Heavy Electrical Equipment"), or, for a name not in the tree, as a phrase in it. A symbol placed in no basic industry
    yet falls back to its record when its own levels do not match. Pure: tested."""
    k = norm(sector)
    if not k:
        return False
    sym = str(item.get("nse") or item.get("symbol") or "").upper()
    cls = classes.get(sym) if sym else None
    if cls is not None:
        if any(norm(x or "") == k for x in cls):
            return True
        if len(cls) >= 4 and cls[3]:
            return False                                 # fully placed by NSE's classification: the record's own sector never overrides it
    own = str(item.get("sector") or "")
    levels = record_levels(own)
    if levels:
        return any(norm(x) == k for x in levels)
    return f" {k} " in f" {norm(own)} "


def picked(items: Sequence[Dict[str, Any]], sector: str, year: Optional[int], classes: Dict[str, Sequence[Optional[str]]],
           today: date) -> List[Dict[str, Any]]:
    """The issues of the sector that listed in the year (or the last 12 months), newest listing first. Pure: tested."""
    out = []
    for it in items:
        try:
            d = date.fromisoformat(str(it.get("listingDate") or "")[:10])
        except ValueError:
            continue
        if d > today or str(it.get("status") or "listed") not in ("listed", ""):
            continue
        if (year is not None and d.year != year) or (year is None and d < today - timedelta(days=WINDOW_DAYS)):
            continue
        if in_sector(it, sector, classes):
            out.append(it)
    return sorted(out, key=lambda it: str(it.get("listingDate")), reverse=True)


def line(it: Dict[str, Any], as_of: str) -> str:
    """One issue: listing date, issue price, listing-day move, move since listing to its latest close, each as the record holds it. Pure: tested."""
    name = str(it.get("name") or "").strip()
    sym = it.get("nse") or it.get("symbol")
    who = f"{name} ({sym})" if sym else name
    board = " (SME)" if str(it.get("board") or "").lower() == "sme" else ""
    parts = [f"listed {_day(it.get('listingDate'))}"]
    ip = _rs(it.get("issuePrice"))
    parts.append(f"issue price {ip}" if ip else "issue price not held")
    lp = _pct(it.get("listingPct"))
    parts.append(f"listing day {lp} on its listing price" if lp else "listing-day move not held")
    since, last, on = _pct(it.get("sinceIpoPct")), _rs(it.get("lastClose")), _day(it.get("lastDay"))
    parts.append(f"since listing {since} on the issue price, to {last} ({on})" if since and last and on else "no close since listing held yet")
    src = f"FinLit IPO record, as of {_day(as_of)}" if _day(as_of) else "FinLit IPO record"
    return f"- {who}{board}: " + "; ".join(parts) + f" [{src}]"


def card(items: Sequence[Dict[str, Any]], sector: str, year: Optional[int], classes: Dict[str, Sequence[Optional[str]]], today: date,
         as_of: str) -> Dict[str, Any]:
    """The IPO card: the issues found (at most MOST, newest first, the rest counted), or the plain line that FinLit's records hold none. Pure:
    tested."""
    rows = picked(items, sector, year, classes, today)
    span = f"listed in {year}" if year is not None else "listed in the last 12 months"
    lines = [f"IPOs in {sector} {span}, from FinLit's IPO records (the sector by NSE's classification of the listed share, else the issue's own):"]
    if not rows:
        src = f"FinLit IPO records, as of {_day(as_of)}" if _day(as_of) else "FinLit IPO records"
        lines.append(f"- FinLit's IPO records hold no {sector} IPO {span}. [{src}]")
    lines += [line(it, as_of) for it in rows[:MOST]]
    if len(rows) > MOST:
        lines.append(f"- {len(rows) - MOST} more on the IPO page. [FinLit IPO records]")
    pages = [{"to": f"/ipo/{it['id']}", "label": f"IPO: {str(it.get('name') or '')[:40]}"} for it in rows[:3] if it.get("id")]
    pages.append({"to": "/ipo/all", "label": "All IPOs"})
    slug = re.sub(r"[^a-z0-9]+", "-", sector.lower()).strip("-")
    out = {"kind": "ipos", "text": "\n".join(lines), "pages": pages, "sources": ["get_ipo_calendar"], "shared": False,
           "subject": {"kind": "sector", "id": slug[:80]}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on: only when issues were found
    if answershape.enabled() and rows and _day(as_of):
        out = shapedcards.shaped(out, shapedcards.ipo_parts(rows, lines[1:], sector, span, _day(as_of), f"FinLit IPO records, as of {_day(as_of)}",
                                                            (year or today.year) - 1))
    return out


async def ipo_card(gw: Any, conn: Any, question: str, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The IPO card for a question about one sector's IPOs, or None (another ask, no sector named, the records not read)."""
    if not IPO.search(norm(question)) or OTHER.search(norm(question)):
        return None
    rows = await conn.fetch("SELECT DISTINCT macro_sector, sector, industry, basic_industry FROM company_classification")
    names = {x for r in rows for x in (r["macro_sector"], r["sector"], r["industry"], r["basic_industry"]) if x}
    from ..calendars import today_ist
    today = today or today_ist()
    ask = asks_ipo(question, names, today.year)
    if ask is None:
        return None
    body = await gw.json("/api/ipos/history", subject="The IPO records")
    items = list((body or {}).get("items") or [])
    syms = sorted({str(it.get("nse") or "").upper() for it in items if it.get("nse")})
    classes: Dict[str, Sequence[Optional[str]]] = {}
    if syms:
        for r in await conn.fetch("SELECT symbol, macro_sector, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])",
                                  syms):
            classes[str(r["symbol"]).upper()] = (r["macro_sector"], r["sector"], r["industry"], r["basic_industry"])
    return card(items, ask[0], ask[1], classes, today, str((body or {}).get("asOf") or ""))
