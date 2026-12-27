"""Standalone against consolidated results for one company (B3, 24 Dec 2026; Q17 of the owner's 25 Dec member run, M10, the coordinator's M9 task 2:
"Explain the difference between standalone and consolidated results, using Tata Steel as the example").

The run's FIX: one line on the difference, a side-by-side table for the latest quarter, what explains the gap. The card: the Glossary's meaning in
one line, then the company's latest quarter on both bases side by side (revenue, net profit) with the gap, from FinLit's company report on each
basis (/api/stocks/{symbol}/financials?statement=standalone|consolidated), and what the gap is: the subsidiaries', joint ventures' and
associates' share. FinLit holds no split by subsidiary, so no unit is named. Both bases or no card (never half a table). Describes the filings;
never advises. Pure helpers tested in tests/test_basis_card_m9q17.py.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from ..report_format import day_text
from . import companies as C
from . import phrase as F

STANDALONE = re.compile(r"\bstandalone\b", re.I)          # both words named, in either order: two plain checks, no pattern spanning the question
CONSOLIDATED = re.compile(r"\bconsolidated\b", re.I)
OTHER = re.compile(r"\b(?:should|buy\w*|sell\w*|purchas\w*|better|worth|forecast|predict\w*|will|target|invest\w*)\b", re.I)
# "Which should I look at, standalone or consolidated?" (the coordinator, 26 Dec 2026): how to read accounts, not what to buy. These reading
# phrases are taken out before the advice words are checked; a buy, sell or invest word left anywhere still declines. The question's spaces
# are collapsed first, so plain single spaces and no whitespace quantifiers.
READING = re.compile(r"\b(?:should|do|must|shall) (?:i|we|one|you) (?:look at|read|check|follow|use|see|focus on|track|refer to|go by|trust)\b|"
                     r"\b(?:better|best) to (?:read|look at|follow|use|check|track)\b", re.I)
TERM = "consolidatedandstandaloneresults"
OWN = ("revenue", "profit")
# The words that may follow "standalone" / "consolidated" when the question is about the basis of results (the coordinator's read, 26 Dec 2026)
BASIS_NEXT = {"results", "result", "figures", "financials", "financial", "statements", "statement", "numbers", "accounts", "basis", "profit",
              "profits", "revenue", "revenues", "earnings", "net", "and", "vs", "versus", "or", "results", "quarterly", "q1", "q2", "q3", "q4",
              "terms", "level", "levels", "view", "data", "reports", "report", "pl", "p", "income", "sales", "mean", "means"}               # the measures the card shows; another one named (debt, dividend, EPS ...) is not answered here
SRC = "FinLit company report, quarterly results"
MEASURES = (("revenue", "Revenue"), ("net_profit", "Net profit"))


def asks_basis(question: str) -> bool:
    """Both bases named, and nothing beyond the figures (no view, no advice). Pure: tested."""
    q = " ".join((question or "")[:400].split())
    if F.mine(q) or F.fund(q) or F.abroad(q) or F.other_measures(q, OWN):
        return False
    if any(w.lower() not in BASIS_NEXT for w in re.findall(r"\b(?:standalone|consolidated) ([a-z]+)", q, re.I)):
        return False                         # "standalone health insurers": a kind of company, not the basis of one company's results                         # the member's own, a fund, another country, or a measure the card does not show (ask/phrase.py)
    return len(q) <= 220 and bool(STANDALONE.search(q)) and bool(CONSOLIDATED.search(q)) and not OTHER.search(READING.sub(" ", q))


def latest(fin: Any) -> Optional[Tuple[str, str, Dict[str, Optional[float]]]]:
    """(period, period end, {measure: value}) of the newest quarter holding revenue, or None. Pure."""
    q = ((fin or {}).get("quarterly") or {}).get("pl") or {}
    per, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    for i in range(len(per) - 1, -1, -1):
        vals = {k: (rows.get(k) or [None] * len(per))[i] if i < len(rows.get(k) or []) else None for k, _ in MEASURES}
        if isinstance(vals.get("revenue"), (int, float)):
            return per[i], (ends[i] if i < len(ends) else ""), vals
    return None


def _cr(v: float) -> str:
    return f"₹{abs(v):,.0f} Cr" if v >= 0 else f"-₹{abs(v):,.0f} Cr"


def _gap(std: Optional[float], con: Optional[float]) -> str:
    if not isinstance(std, (int, float)) or not isinstance(con, (int, float)):
        return "not worked out (one basis not held)"
    d = con - std
    return "the same" if abs(d) < 0.5 else f"{_cr(abs(d))} {'more' if d > 0 else 'less'} consolidated"


def card_of(name: str, sym: str, std_fin: Any, con_fin: Any, term: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The card from both bases' financials, or None (a basis not held, or the two newest quarters differ). Pure: tested."""
    s, c = latest(std_fin), latest(con_fin)
    if not s or not c or s[0] != c[0]:
        return None
    period, end, sv = s
    cv = c[2]
    try:
        ended = day_text(date.fromisoformat(str(end)[:10])) if end else ""
    except ValueError:
        ended = ""
    lines: List[str] = []
    if term:
        lines.append(f"{term.get('meaning')} [FinLit Glossary: {term.get('term')}]")
    lines.append(f"{name} ({sym}), " + (f"quarter ended {ended}" if ended else period) + ", from its FinLit company report on each basis:")
    lines += [f"| {period} | Standalone | Consolidated | Gap |", "|---|---|---|---|"]
    for k, label in MEASURES:
        a, b = sv.get(k), cv.get(k)
        lines.append(f"| {label} | {_cr(a) if isinstance(a, (int, float)) else 'not held'} | {_cr(b) if isinstance(b, (int, float)) else 'not held'} | "
                     f"{_gap(a, b)} |")
    lines.append(f"Source: {SRC} · standalone and consolidated" + (f", quarter ended {ended}" if ended else "") + ".")
    lines.append("- What the gap is: the consolidated figures add the subsidiaries' revenue and profit, and the company's share of its joint "
                 "ventures and associates, to the parent's own, and take out sales and charges between group companies, so revenue can differ "
                 "by less than the subsidiaries' own total. [FinLit Glossary: Consolidated financial statements] FinLit's company report does not "
                 "split the gap by subsidiary. [FinLit company report]")
    a, b = sv.get("net_profit"), cv.get("net_profit")
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b < a:
        lines.append(f"- Here the group earned less than the parent alone in {period}: together the subsidiaries and associates took "
                     f"{_cr(a - b)} off the parent's {_cr(a)} of net profit. [{SRC}]")
    return {"kind": "basis", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_financials"], "shared": False, "subject": {"kind": "company", "id": sym}}


async def basis_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card for one company's standalone against consolidated results, or None (another ask, not exactly one company, a basis not held)."""
    if not asks_basis(question):
        return None
    from .cards import define_card, glossary_index
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if not found and page_symbol:
        found = [page_symbol.upper()]
    term = glossary_index().get(TERM)
    if term and (not found or F.how_calculated(question)):
        return define_card(term)             # no company, or "how is it calculated": the Glossary's card for the two bases, never one quarter's table
    if len(found) != 1:
        return None
    sym = found[0]
    from .tools import ToolError
    try:
        con = await gw.json(f"/api/stocks/{sym}/financials", {"statement": "consolidated"}, subject="The consolidated financial statements")
        std = await gw.json(f"/api/stocks/{sym}/financials", {"statement": "standalone"}, subject="The standalone financial statements")
    except ToolError:          # a basis FinLit does not hold for this company: never half a table; the Glossary's own card for the two bases
        return define_card(term) if term else None
    try:
        stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    except ToolError:          # the name only: the company list's name, else the symbol
        stock = None
    name = ((stock or {}).get("profile") or {}).get("name") or C.display_name(sym) or sym     # else FinLit's company list, else the symbol
    return card_of(name, sym, std, con, term) or (define_card(term) if term else None)    # two newest quarters that differ: the same
