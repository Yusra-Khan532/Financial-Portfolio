"""An NSE group's revenue growth in the latest quarter (B3, 23 Dec 2026; h2h run 6, M6-10: "Which IT services companies grew revenue fastest in
the latest quarter, and which shrank?" got no card, though FinLit's results page holds every declared company's latest quarter with its revenue
growth on a year earlier).

The group is one the KPI tables know (ask/kpitable.GROUPS: private and public sector banks, IT companies, cement, pharma ...); its companies are
those FinLit's NSE classification puts in it. The card reads the results page (GET /api/results/quarter, for the group's NSE macro sector, the
member's own view: a plan without the results figures gets rows without them, and so no card), and names the fastest revenue growers and the
companies whose revenue shrank, each with its revenue, growth and declaration date, and how many of the group have declared so far. "None shrank"
is said plainly. Describes the quarter as filed; never a view or a forecast.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import kpitable as KT

GROWTH = re.compile(r"\b(?:grew|grow\w*|growth|fastest|slowest|shr[ai]nk\w*|declin\w*|fell|fall\w*|drop\w*|rose|rising|increas\w*|decreas\w*)\b")
REVENUE = re.compile(r"\b(?:revenues?|sales|top ?line|income)\b")
LATEST = re.compile(r"\b(?:latest|last|this|recent|most recent|current) quarter\b|\bq[1-4] fy ?\d{2}\b")
OTHER = re.compile(r"\b(?:why|should|buy|sell|will|would|next|forecast|predict\w*|expect\w*|outlook|target|years?|annual|share|margins?|profits?)\b")
MOST, SHRANK_MOST, PAGES = 5, 5, 5
SOURCE = "[results filing, FinLit results page]"


def asks_group_growth(question: str) -> Optional[Tuple[str, str, str]]:
    """(level, NSE name, label) of the group whose revenue growth in the latest quarter is asked; None otherwise (one company, another period,
    another measure, a view). Pure: tested."""
    q = KT.norm(question)
    if not q or OTHER.search(q) or not GROWTH.search(q) or not REVENUE.search(q) or not LATEST.search(q):
        return None
    g = KT.group_of(question)
    return g[:3] if g else None


def _day(iso: Any) -> str:
    try:
        return day_text(date.fromisoformat(str(iso)[:10]))
    except ValueError:
        return str(iso or "")


def _line(word: str, r: Dict[str, Any]) -> str:
    return (f"- {word}: {r.get('name') or r['symbol']} {float(r['revenueYoY']):+.1f}% (revenue ₹{float(r['revenue']):,.0f} Cr, declared "
            f"{_day(r.get('date'))}) {SOURCE}").replace("+-", "-")


def card(rows: Iterable[Dict[str, Any]], members: set, label: str, quarter: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The card from the results rows, the group's symbols and the quarter, or None (fewer than two declared with figures). Pure: tested."""
    got = [r for r in rows if str(r.get("symbol") or "").upper() in members and isinstance(r.get("revenueYoY"), (int, float))
           and isinstance(r.get("revenue"), (int, float))]
    if len(got) < 2:
        return None
    got.sort(key=lambda r: -float(r["revenueYoY"]))
    span = f"{quarter.get('fiscal') or ''} ({quarter.get('label')})" if quarter.get("label") else str(quarter.get("fiscal") or "the latest quarter")
    lines = [f"Revenue growth of {label} in {span.strip()}, on the same quarter a year earlier, from the results declared so far (FinLit results page):"]
    lines += [_line("Fastest", r) for r in got[:MOST] if float(r["revenueYoY"]) >= 0]
    shrank = sorted([r for r in got if float(r["revenueYoY"]) < 0], key=lambda r: float(r["revenueYoY"]))[:SHRANK_MOST]
    if shrank:
        lines += [_line("Shrank", r) for r in shrank]
    else:
        lines.append(f"- None of the {len(got)} {label} declared so far had lower revenue than a year earlier. [FinLit results page]")
    lines.append(f"- {len(got)} of the {len(members)} {label} FinLit classifies have declared this quarter so far. [FinLit results page]")
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    out = {"kind": "group_results", "text": "\n".join(lines), "pages": [{"to": "/results/quarter", "label": "Results this quarter"}],
           "sources": ["get_company_section"], "shared": False, "subject": {"kind": "sector", "id": slug[:80]}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on
    if answershape.enabled():
        out = shapedcards.shaped(out, shapedcards.group_parts(got, shrank, members, label, span.strip(), SOURCE, MOST))
    return out


async def group_growth_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """The card for the group asked, or None (another ask, the group's companies or the results not read)."""
    ask = asks_group_growth(question)
    if ask is None:
        return None
    level, nse, label = ask
    col = {"industry": "industry", "basic_industry": "basic_industry", "sector": "sector"}.get(level)
    if col is None:
        return None
    members = {str(r["symbol"]).upper() for r in await conn.fetch(
        f"SELECT symbol FROM company_classification WHERE {col} = $1", nse)}            # nosec B608 - col is one of three fixed names
    macros = [r["macro_sector"] for r in await conn.fetch(
        f"SELECT DISTINCT macro_sector FROM company_classification WHERE {col} = $1 AND macro_sector IS NOT NULL", nse)]   # nosec B608
    if not members or len(macros) != 1:
        return None
    rows: List[Dict[str, Any]] = []
    quarter: Dict[str, Any] = {}
    for page in range(PAGES):
        body = await gw.json("/api/results/quarter", {"sector": macros[0], "sort": "revenueYoY", "dir": "desc", "limit": 100,
                                                      "offset": page * 100}, subject="The results this quarter")
        if not isinstance(body, dict) or body.get("locked"):
            return None
        quarter = body.get("quarter") or quarter
        got = body.get("rows") or []
        rows += got
        if len(got) < 100:
            break
    return card(rows, members, label, quarter or {})
