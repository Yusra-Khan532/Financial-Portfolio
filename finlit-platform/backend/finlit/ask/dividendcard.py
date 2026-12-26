"""A company's dividend record (B3, 26 Dec 2026; the coordinator's train-36 queue, item 5; M9 Q11 of the owner's 25 Dec member run: "ITC ka
dividend history kya hai aur kya yeh achha dividend stock hai?").

From FinLit's company report (GET /api/stocks/{symbol}/financials and /ratios): each financial year's dividends paid (the cash-flow statement),
net profit, the share of that year's profit paid out (cash paid in the year divided by the year's net profit, said as that: the declared payout
ratio is on another basis and is shown apart), and operating cash flow beside the dividends; then the latest declared payout ratio and the
dividend yield. A question that asks a view ("achha", "good", "safe") gets one line saying FinLit describes the record and does not judge it.
Never a date ahead, never a forecast. Pure helpers tested in tests/test_dividend_card_m9q11.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..report_format import fmt_unit
from . import companies as C

DIVIDEND = re.compile(r"\bdividends?\b", re.I)
RECORD = re.compile(r"\b(?:history|histories|record|track record|over the (?:last|past)|each year|every year|per year|paid|payouts?|payout ratio|"
                    r"kitna|kya hai|stock|so far|years?)\b", re.I)
NOT_THIS = re.compile(r"\b(?:next|when|date|record date|ex[- ]date|which|highest|top|best|will|forecast\w*|expect\w*|raise|cut|what is a|"
                      r"what is dividend|what does dividend|meaning|define|mean)\b", re.I)
VIEW = re.compile(r"\b(?:good|achha|accha|acha|safe|reliable|great|worth)\b", re.I)
YEARS = 5


def asks_dividends(question: str) -> bool:
    """A question about a company's dividend record (not a date ahead, a list, a definition or a forecast). Pure: tested."""
    q = question or ""
    return len(q) <= 200 and bool(DIVIDEND.search(q)) and bool(RECORD.search(q)) and not NOT_THIS.search(q)


def _cr(v: float) -> str:
    return f"₹{v:,.0f} Cr" if v >= 0 else f"-₹{-v:,.0f} Cr"


def dividend_lines(name: str, sym: str, fin: Any, ratios: Any, view: bool) -> Optional[List[str]]:
    """The card's lines, or None when no year's dividends paid are held. Pure: tested."""
    cf = ((fin or {}).get("yearly") or {}).get("cf") or {}
    pl = ((fin or {}).get("yearly") or {}).get("pl") or {}
    per = cf.get("periods") or []
    paid = (cf.get("rows") or {}).get("dividends_paid") or []
    ops = (cf.get("rows") or {}).get("operating") or []
    profit = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("net_profit") or []))
    years = [(p, abs(float(d)), (float(ops[i]) if i < len(ops) and isinstance(ops[i], (int, float)) else None), profit.get(p))
             for i, (p, d) in enumerate(zip(per, paid)) if isinstance(d, (int, float)) and d != 0][-YEARS:]
    if not years:
        return None
    basis = ((fin or {}).get("meta") or {}).get("statement") or ""
    with_ops = all(o is not None for _, _, o, _ in years)
    head = "| Year | Dividends paid | Net profit | Share of the year's profit paid out |" + (" Operating cash flow |" if with_ops else "")
    lines = [f"{name} ({sym}): dividends paid in each of the last {len(years)} financial year{'s' if len(years) != 1 else ''}, from its FinLit company "
             f"report{f' ({basis})' if basis else ''}:", head, "|---|---|---|---|" + ("---|" if with_ops else "")]
    above = []
    for p, d, o, n in years:
        share = f"{d / n * 100:.1f}%" if isinstance(n, (int, float)) and n > 0 else "not worked out (a loss or no profit held)"
        lines.append(f"| {p} | {_cr(d)} | {_cr(n) if isinstance(n, (int, float)) else 'not held'} | {share} |" + (f" {_cr(o)} |" if with_ops else ""))
        # a year with a loss shows its net profit with its minus sign; dividends paid are shown as the amount paid
        if o is not None and d > o:
            above.append(p)
    lines.append(f"Source: FinLit company report, cash flow and profit and loss{f' · {basis}' if basis else ''}, {years[0][0]} to {years[-1][0]}")
    lines.append("- How the share is worked out: dividends paid in the year (cash) divided by that year's net profit; the declared payout ratio "
                 "below is on the company's own basis. [FinLit company report]")
    latest = (ratios or {}).get("latest") or {}
    po, dy = latest.get("dividend_payout") or {}, latest.get("dividend_yield") or {}
    bits = []
    if isinstance(po.get("value"), (int, float)):
        bits.append(f"Latest declared payout ratio: {fmt_unit(float(po['value']), po.get('unit') or '%')} ({po.get('period') or 'latest'})")
    if isinstance(dy.get("value"), (int, float)):
        bits.append(f"dividend yield: {fmt_unit(float(dy['value']), dy.get('unit') or '%')} ({dy.get('period') or 'latest'})")
    if bits:
        lines.append("- " + "; ".join(bits) + " [FinLit company report, ratios]")
    if with_ops:
        neg = [p for p, _, o, _ in years if o is not None and o < 0]
        lines.append(f"- Paid out of operating cash flow: dividends were above operating cash flow in {len(above)} of the {len(years)} years"
                     + (f" ({', '.join(above)})" if above else "")
                     + (f"; operating cash flow was negative in {', '.join(neg)}" if neg else "") + " [FinLit company report, cash flow]")
    if view:
        lines.append("- Whether it is a good dividend stock is a judgement FinLit does not make; these are the company's own figures. "
                     "[FinLit company report]")
    return lines


async def dividend_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask, not exactly one company, nothing held)."""
    if not asks_dividends(question):
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if not found and page_symbol:
        found = [page_symbol.upper()]
    if len(found) != 1:
        return None
    sym = found[0]
    from .tools import ToolError
    try:
        fin = await gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements")
    except ToolError:
        return None
    try:
        ratios = await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios")
    except ToolError:
        ratios = None
    try:
        stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    except ToolError:
        stock = None
    name = ((stock or {}).get("profile") or {}).get("name") or sym
    lines = dividend_lines(name, sym, fin, ratios, bool(VIEW.search(question)))
    if not lines:
        return None
    return {"kind": "dividends", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_financials", "get_ratios"], "shared": False, "subject": {"kind": "company", "id": sym}}
