"""A company's dividend record (B3, 26 Dec 2026; the coordinator's train-36 queue, item 5; M9 Q11 of the owner's 25 Dec member run: "ITC ka
dividend history kya hai aur kya yeh achha dividend stock hai?").

From FinLit's company report (GET /api/stocks/{symbol}/events, /financials and /ratios). Line 1 is the answer: the dividend declared per share
for the latest complete financial year against the first year in the row, and in how many of the years held there was one (the coordinator's
review of #2696, 26 Dec 2026). A question that asks a view ("achha", "good", "safe") is answered next, near the top: FinLit describes the record and
does not judge it. Then the table, one row for every financial year in the span (six complete years and the year still running, marked "so
far"; a year with no dividend shows "none", never dropped): the dividend per share (dividendsByFY: declared for the year, adjusted for later
splits and bonuses), the payout (the dividend declared per share for the year ÷ that year's EPS, as snapshot._payout works it out), the
dividends paid in the year in cash (the cash-flow statement) and operating cash flow. Then what it means: the payout, the cash cover and the yield,
each with the Glossary's own words. A company with no dividend in any year held gets that said in line 1. Never a date ahead, never a forecast.
Pure helpers tested in tests/test_dividend_card_m9q11.py.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from ..report_format import fmt_unit
from . import companies as C
from . import phrase as F

DIVIDEND = re.compile(r"\bdividends?\b", re.I)
RECORD = re.compile(r"\b(?:history|histories|record|track record|over the (?:last|past)|each year|every year|per year|paid|payouts?|payout ratio|"
                    r"kitna|kya hai|stock|so far|years?)\b", re.I)
NOT_THIS = re.compile(r"\b(?:next|when|date|record date|ex[- ]date|which|highest|top|best|will|forecast\w*|expect\w*|raise|cut|what is a|"
                      r"what is dividend|what does dividend|meaning|define|mean)\b", re.I)
# "How much dividend did I get?": the member's own money, not the company's record. "My ITC shares" keeps the card: the company's dividend
# record is the same for everyone (the coordinator, 26 Dec 2026).
OWN_MONEY = re.compile(r"\b(?:did i|have i|will i|i got|i get|i received|i receive|i earned|me paid|paid me)\b", re.I)
OWN = ("dividend", "profit", "price")      # the card's own measures: dividends with the profit and the price they are read against
# "Is ITC a good dividend stock to buy?" (the coordinator, 26 Dec 2026): a buy, best or worth ask is advice. "Achha / good dividend stock?" alone
# keeps the card with its no-judgement line: the owner's own Q11 asks exactly that, and the record is what FinLit can describe.
BUY = re.compile(r"\b(?:buy|buying|purchase|sell|to hold|best|top|worth|should i|invest in)\b", re.I)
# The payout ratio alone (the coordinator, 26 Dec 2026) is the ratio answer's: the record must be asked in another word as well
PAYOUT_RATIO = re.compile(r"\b(?:dividend )?payout (?:ratios?|percentage|percent|%)", re.I)
VIEW = re.compile(r"\b(?:good|achha|accha|acha|safe|reliable|great|worth)\b", re.I)
# Banks, NBFCs and insurers (NSE's industries): their operating cash flow moves with lending and deposits, so it does not show whether a dividend
# is covered; the card leaves that column and the cash cover out for them, with one line saying why (the coordinator, 26 Dec 2026).
LENDERS = {"Banks", "Finance", "Insurance"}
YEARS = 6                     # six complete financial years, as the company report's dividends section keeps them, then the year still running


def asks_dividends(question: str) -> bool:
    """A question about a company's dividend record (not a date ahead, a list, a definition or a forecast). Pure: tested."""
    q = question or ""
    if F.fund(q) or F.abroad(q) or OWN_MONEY.search(q) or BUY.search(q):
        return False                         # also a buy, best or worth ask: the no-advice reply answers it (advice.advice_intent)                         # a fund, another country, or the member's own dividends received (the shared reader, ask/phrase.py)
    if F.how_calculated(q):
        return False                         # "how is it calculated / worked out": the Glossary's or the ratio answer's, not the record
    return len(q) <= 200 and bool(DIVIDEND.search(q)) and bool(RECORD.search(PAYOUT_RATIO.sub(" ", q))) and not NOT_THIS.search(q)


def _cr(v: float) -> str:
    return f"₹{v:,.0f} Cr" if v >= 0 else f"−₹{-v:,.0f} Cr"


def _rs(v: float) -> str:
    return f"₹{v:,.2f}"


def _fy(n: int) -> str:
    return f"FY{n % 100:02d}"


def _num(p: Any) -> Optional[int]:
    m = re.fullmatch(r"FY(\d{2})", str(p or ""))
    return int(m.group(1)) if m else None


def _row(view: Dict[str, Any], key: str) -> Dict[str, Any]:
    return dict(zip(view.get("periods") or [], (view.get("rows") or {}).get(key) or []))


def dividend_lines(name: str, sym: str, fin: Any, ratios: Any, events: Any, view: bool,
                   gloss: Optional[Dict[str, Dict[str, Any]]] = None, industry: Optional[str] = None,
                   listed: Optional[date] = None, others: Sequence[str] = ()) -> Optional[List[str]]:
    """The card's lines, or None when FinLit holds neither the dividends declared nor any year's dividends paid. Pure: tested.

    Line 1 is the answer (the latest complete year's dividend per share against the first year in the row, and how many years had one); a view
    asked is answered next ("does not judge"); then the table, one row for every financial year in the span, a year with none shown "none", the
    year still running marked "so far"; then what the figures mean (the payout, the cash cover, the yield), with the Glossary's own words."""
    from ..snapshot import _payout
    gloss = gloss or {}
    yearly = (fin or {}).get("yearly") or {}
    pl, cf = yearly.get("pl") or {}, yearly.get("cf") or {}
    paid, ops, eps = _row(cf, "dividends_paid"), _row(cf, "operating"), _row(pl, "eps")
    known = isinstance(events, dict)                    # the dividends declared were read (an empty record is "none", a failed read is "not held")
    evd = ((events or {}).get("dividendsByFY") or {}) if known else {}
    dps = {p: float(v or 0) for p, v in zip(evd.get("periods") or [], evd.get("dps") or [])}
    part = [p for p in evd.get("partial") or [] if p in dps]
    ended = _num(evd.get("endedFY")) or max([n for n in map(_num, [*dps, *cf.get("periods", []), *pl.get("periods", [])]) if n is not None] or [0])
    held = [n for n in map(_num, [*[p for p in dps if p not in part], *cf.get("periods", []), *pl.get("periods", [])]) if n is not None and n <= ended]
    if not ended or not held or (not known and not any(isinstance(v, (int, float)) and v for v in paid.values())):
        return None
    first = max(ended - (YEARS - 1), min(held))
    years = [_fy(n) for n in range(first, ended + 1)]
    running = [p for p in part if (_num(p) or 0) > ended][-1:]
    basis = ((fin or {}).get("meta") or {}).get("statement") or ""
    got = [p for p in years if dps.get(p, 0) > 0]
    # Years FinLit cannot speak for (the coordinator, 26 Dec 2026): the exchange's dividend records start at listing while the statements go back
    # further, so a year that ended before the first trading day in FinLit's price history (the "Since listing" row of analytics/returns.py: the
    # first day of the prices held, which for a move from BSE to NSE or a late start is not the listing itself, so the card never calls it that)
    # is "not held", not "none"; and a year with no declared dividend but cash dividends
    # paid in it, where the year before had none either, is "not held" too (cash paid can include last year's final, but not when there was none).
    before = [p for p in years if listed and date(2000 + (_num(p) or 0), 3, 31) < listed and p not in got] if known else []

    def cash_in(p: str) -> bool:
        return isinstance(paid.get(p), (int, float)) and bool(paid[p])
    unrecorded = [p for p in years if known and p not in got and p not in before and cash_in(p)
                  and dps.get(_fy((_num(p) or 0) - 1), 0) <= 0]
    gap = set(before) | set(unrecorded)
    counted = [p for p in years if p not in gap]
    n = len(counted)
    who = f"{name} ({sym})"
    notes = ""
    if before:
        notes += f"; the years before its first trading day in FinLit's price history ({listed.day} {listed:%B %Y}) are not held"
    if unrecorded:
        notes += (f"; {', '.join(unrecorded)} {'is' if len(unrecorded) == 1 else 'are'} not held (dividends were paid in cash, but no declared "
                  "dividend is in FinLit's record)")
    if not known:
        cash = [p for p in years if isinstance(paid.get(p), (int, float)) and paid[p]]
        lead = (f"{who} paid dividends in cash in {len(cash)} of the {n} financial year{'s' if n != 1 else ''} held, {years[0]} to {years[-1]}; "
                "the dividend per share is not held. [FinLit company report, cash flow]")
    elif not got and not (running and dps.get(running[0], 0) > 0) and not any(cash_in(p) for p in years) and counted:
        lead = (f"{who} declared no dividend in any of the {n} financial year{'s' if n != 1 else ''} in FinLit's record, {counted[0]} to {counted[-1]}"
                f"{notes}. [FinLit company report, dividends]")
    elif not got and not (running and dps.get(running[0], 0) > 0):
        lead = (f"{who}: no declared dividend per share is in FinLit's record for {years[0]} to {years[-1]}{notes}. "
                "[FinLit company report, dividends and cash flow]")
    else:
        last, one = counted[-1], counted[0]
        now = f"declared {_rs(dps[last])} a share for {last}" if dps.get(last, 0) > 0 else f"declared no dividend for {last}"
        then = (f", against {_rs(dps[one])} for {one}" if dps.get(one, 0) > 0 else f", against none for {one}") if n > 1 else ""
        none = [p for p in counted if p not in got]
        count = (f"it declared one in each of the {n} financial year{'s' if n != 1 else ''} held" if not none
                 else f"it declared one in {len(got)} of the {n} financial years held (none for {', '.join(none)})")
        sofar = f"; {_rs(dps[running[0]])} so far for {running[0]}" if running and dps.get(running[0], 0) > 0 else ""
        lead = f"{who} {now}{then}; {count}{notes}{sofar}. [FinLit company report, dividends]"
    lines = [lead]
    if others:
        lines.append(f"- This card answers the dividend record only; the {' and '.join(others)} part of the question is not answered here. "
                     "[FinLit company report]")
    if view:
        lines.append("- Whether it is a good dividend stock is a judgement FinLit does not make; below is the company's own record. [FinLit company report]")
    lender = (industry or "") in LENDERS
    with_ops = not lender and any(isinstance(ops.get(p), (int, float)) for p in years)
    lines += ["| Year | Dividend per share | Payout (declared ÷ EPS) | Dividends paid in the year (cash) |" + (" Operating cash flow |" if with_ops else ""),
              "|---|---|---|---|" + ("---|" if with_ops else "")]
    above, neg = [], []
    for p in years + running:
        so_far = p in running
        d = dps.get(p, 0)
        per = ("not held" if not known or p in gap else _rs(d) + (" so far" if so_far else "") if d > 0 else "none" + (" so far" if so_far else ""))
        if p in gap:
            po = "not held"
        elif not known or d <= 0:
            po = "none" if known and d <= 0 else "not held"
        elif so_far:
            po = "year not over"
        else:
            v, e = _payout(evd, pl, p), eps.get(p)
            po = (f"{v:.1f}%" if v is not None else "not meaningful (a loss)" if isinstance(e, (int, float)) and e <= 0 else "not worked out (no EPS held)")
        c, o = paid.get(p), ops.get(p)
        cash = (_cr(abs(float(c))) if c else "none") if isinstance(c, (int, float)) else "not held"
        lines.append(f"| {p + (' (so far)' if so_far else '')} | {per} | {po} | {cash} |" + ((f" {_cr(float(o))} |" if isinstance(o, (int, float)) else " not held |") if with_ops else ""))
        if not so_far and isinstance(o, (int, float)):
            if isinstance(c, (int, float)) and abs(float(c)) > float(o):
                above.append(p)
            if o < 0:
                neg.append(p)
    lines.append(f"Source: FinLit company report, dividends, cash flow and profit and loss{f' · {basis}' if basis else ''}, {years[0]} to {(years + running)[-1]}")
    lines.append("- How the figures are worked out: the dividend per share is the dividend declared for each financial year, adjusted for later splits "
                 "and bonuses (a year with none in FinLit's record shows \"none\""
                 + ("; a year before that first trading day, or one with cash dividends paid but no declared dividend in the record, shows "
                    "\"not held\"" if gap else "")
                 + (f"; {running[0]} is not over, so it shows what was declared so far" if running else "") + "). The payout is the dividend declared "
                 "per share for the year ÷ that year's EPS. Dividends paid in the year are the cash paid out in the cash-flow statement, which can "
                 "include the previous year's final dividend. [FinLit company report]")
    lines.append("What it means:")
    term = gloss.get("dividendpayoutratio")
    latest = (ratios or {}).get("latest") or {}
    po, dy = latest.get("dividend_payout") or {}, latest.get("dividend_yield") or {}
    if term or isinstance(po.get("value"), (int, float)):
        lines.append("- Payout: " + (f"{term.get('meaning')} [FinLit Glossary: {term.get('term')}] " if term else "")
                     + (f"The latest is {fmt_unit(float(po['value']), po.get('unit') or '%')} ({po.get('period') or 'latest'}), the dividend declared per "
                        "share for the year ÷ that year's EPS. [FinLit company report, ratios]" if isinstance(po.get("value"), (int, float)) else ""))
    counted = [p for p in years if isinstance(ops.get(p), (int, float)) and isinstance(paid.get(p), (int, float))] if not lender else []
    if lender:
        lines.append(f"- Cash cover: not shown for a {'bank' if industry == 'Banks' else 'insurer' if industry == 'Insurance' else 'lender (NBFC)'}: its "
                     "operating cash flow moves with its lending and deposits, so it does not show whether the dividend is covered. "
                     "[FinLit company report; NSE classification]")
    if counted:
        sus = gloss.get("payoutsustainability")
        lines.append(f"- Cash cover: the cash paid in dividends was above operating cash flow in {len(above)} of the {len(counted)} years held"
                     + (f" ({', '.join(above)})" if above else "") + (f"; operating cash flow was negative in {', '.join(neg)}" if neg else "")
                     + ". [FinLit company report, cash flow]" + (f" {sus.get('term')}: {sus.get('meaning')} [FinLit Glossary: {sus.get('term')}]" if sus else ""))
    if isinstance(dy.get("value"), (int, float)):
        yt = gloss.get("dividendyield")
        lines.append(f"- Dividend yield: {fmt_unit(float(dy['value']), dy.get('unit') or '%')} ({dy.get('period') or 'latest'}) [FinLit company report, ratios]"
                     + (f" {yt.get('why')} [FinLit Glossary: {yt.get('term')}]" if yt and yt.get("why") else ""))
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
        events = await gw.json(f"/api/stocks/{sym}/events", subject="The dividends")
    except ToolError:
        events = None
    try:
        stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    except ToolError:
        stock = None
    name = ((stock or {}).get("profile") or {}).get("name") or C.display_name(sym) or sym     # else FinLit's company list, else the symbol
    since = next((r.get("from") for r in ((stock or {}).get("returns") or []) if isinstance(r, dict) and r.get("period") == "Since listing"), None)
    try:
        listed = date.fromisoformat(str(since)[:10]) if since else None
    except ValueError:
        listed = None
    try:
        tax = await gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")
    except ToolError:
        tax = None
    from .cards import glossary_index
    lines = dividend_lines(name, sym, fin, ratios, events, bool(VIEW.search(question)), glossary_index(),
                           (tax or {}).get("industry") if isinstance(tax, dict) else None, listed, F.other_measures(question, OWN))
    if not lines:
        return None
    return {"kind": "dividends", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_financials", "get_ratios", "get_company_section"], "shared": False, "subject": {"kind": "company", "id": sym}}
