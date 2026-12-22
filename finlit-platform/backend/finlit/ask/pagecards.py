"""Page-company cards (B3, 22 Dec 2026; OWN-AI's handover from B3's launch run on the question bank): a question that names no company, asked on
a company's page (card_for's page_symbol, the same body.symbol the data answer uses), about figures FinLit holds only for a company:

  - dividends (COM-38 "What is the dividend yield and payout history?"): the yield, the payout now and by year, the dividend per share by year;
  - the 52-week range (COM-43 "How volatile is the stock (beta, 52-week range) compared with the market?"): the range and the price, and plainly
    that FinLit does not hold the stock's beta or its moves against the market;
  - insider trades (COM-32 "Have insiders bought or sold shares recently?"): the latest trades as filed (SEBI Form C and takeover-code filings);
  - institutions (COM-31 "Have FIIs or mutual funds been buying or selling this stock?"): what foreign and domestic institutions hold, with the
    change over the quarter and the year, and that mutual funds are part of the domestic institutions in the pattern FinLit holds.

These data exist only for a company, so the page's company is meant even where routing.off_company reads the question as a field question; a
question that names an index, a fund or the market as its subject, or asks more than the figures (why, should, will ...), gets no card. Which
funds hold the most (a fund-level list), the next results date and the promoter pledge (the holding card, task #868) are not these cards: None,
and the ladder goes on. Every line with its source and date; describes, never advises. Pure helpers tested in tests/test_page_cards.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from ..report_format import day_text, fmt_unit, time_ist
from . import companies as C

KINDS = (
    ("insiders", re.compile(r"\binsiders?\b|\binsider (?:trades?|trading|buying|selling)\b|\b(?:promoters?|directors?|management) (?:have )?(?:bought|sold|"
                            r"buying|selling)\b")),
    ("holders", re.compile(r"\b(?:fiis?|fpis?|foreign (?:institutions?|investors?|portfolio investors?)|diis?|domestic institutions?|mutual funds?|"
                           r"institutions?|institutional investors?)\b.*\b(?:buy\w*|sell\w*|bought|sold|stake|holding|holds?|added|cut|increas\w*|"
                           r"decreas\w*)\b")),
    ("range52", re.compile(r"\b52[- ]?(?:week|wk)s?\b|\bvolatil\w*\b|\bbeta\b|\b(?:1|one)[- ]year (?:high|low|range)\b")),
    ("dividends", re.compile(r"\bdividends?\b|\bpayout(?: ratio| history)?\b")),
)
# Not these cards: a fund-level list, the next results date, the promoter's pledge (the holding card), or asks beyond the figures.
NOT = re.compile(r"\bwhich (?:mutual )?funds?\b|\bnext results?\b|\bresults? date\b|\brecord date\b|\bpledg\w*\b|\bpromoter holding\b|"
                 r"\bwhy\b|\bshould\b|\bwill\b|\bwould\b|\bforecast\w*\b|\bexpect\w*\b|\btarget\b|\bgood\b|\bbad\b|\bworth\b|\bsafe\b|\brisk\w*\b")
# A subject other than the page's company: an index, a fund, the market as such, many stocks, tax or rules.
ELSEWHERE = re.compile(r"\b(?:nifty|sensex|bank nifty|index|indices|etfs?|the market's|market's|which stocks|stocks hit|this month|last month|"
                       r"taxed|tax|taxes|taxation|tds|reits?|invits?|rules?|regulations?|law|what is an?|how is it different)\b")
# The question points at one stock: the page's (holders and the 52-week range need it; dividends and insider trades are a company's anyway).
POINTS = re.compile(r"\b(?:this|the) (?:stock|share|company|business)\b|\bits\b|\bit\b")


# A name FinLit's index does not resolve on its own ("Adani's", "Tata's", "HDFC's"): a capitalised possessive other than the page's own words
# ("the company's", "the bank's", "its") names another subject, so the page's company never answers it (B3's check layer, 22 Dec 2026).
OTHER_NAME = re.compile(r"\b(?!(?:It|Its|The|This|That|Company|Bank|Lender|Business|Stock|Management|Board|Group)(?:'|’))[A-Z][A-Za-z&.\-]+(?:'s|’s)(?=\s|$|[?,.!])")


def norm(question: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%&'\- ]+", " ", (question or "").lower().replace("’", "'")).split())


def asks_page(question: str) -> Optional[str]:
    """The page card a question asks for: 'dividends', 'range52', 'insiders' or 'holders', or None. Pure: tested."""
    q = norm(question)
    if not q or NOT.search(q) or ELSEWHERE.search(q):
        return None
    for kind, rx in KINDS:
        if rx.search(q):
            if kind in ("holders", "range52") and not POINTS.search(q):
                return None
            if kind == "insiders" and not re.search(r"\bshares?\b|\bstock\b|\bits\b|\bthe company\b", q):
                return None
            return kind
    return None


def _day(iso: Any) -> str:
    from datetime import date
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def _updated(env: Dict[str, Any]) -> str:
    return _day(((env or {}).get("meta") or {}).get("generatedAt"))


def _rs(v: float) -> str:
    return "₹" + fmt_unit(float(v))


def dividends_lines(ratios: Dict[str, Any], events: Dict[str, Any]) -> List[str]:
    """The yield, the payout now and in earlier years, and the dividend per share by financial year. Pure: tested."""
    lines = []
    up_r, up_e = _updated(ratios), _updated(events)
    src_r = "FinLit company report, ratios" + (f" · updated {up_r}" if up_r else "")
    lat = (ratios or {}).get("latest") or {}
    y = lat.get("dividend_yield") or {}
    if isinstance(y.get("value"), (int, float)):
        lines.append(f"- Dividend yield: {y['value']:g}% ({y.get('period') or 'latest'}) [{src_r}]")
    p = lat.get("dividend_payout") or {}
    if isinstance(p.get("value"), (int, float)):
        hist = (ratios or {}).get("history") or {}
        per, vals = hist.get("periods") or [], (hist.get("rows") or {}).get("dividend_payout") or []
        earlier = [f"{a} {b:g}%" for a, b in zip(per, vals) if isinstance(b, (int, float)) and a != p.get("period")]
        lines.append(f"- Dividend payout: {p['value']:g}% ({p.get('period') or 'latest'})" + (f"; earlier years {', '.join(earlier[-6:])}" if earlier else "")
                     + f" [{src_r}]")
    d = (events or {}).get("dividendsByFY") or {}
    per, dps = d.get("periods") or [], d.get("dps") or []
    pairs = [f"{a} ₹{b:g}" for a, b in zip(per, dps) if isinstance(b, (int, float))]
    if pairs:
        basis = str(d.get("basis") or "").strip()
        lines.append(f"- Dividend per share by financial year: {', '.join(pairs[-6:])}" + (f" ({basis[0].lower() + basis[1:]})" if basis else "")
                     + " [FinLit company report, dividends" + (f" · updated {up_e}" if up_e else "") + "]")
    return lines


def range52_lines(stock: Dict[str, Any], question: str) -> List[str]:
    """The 52-week range and the price from the quote; beta and the moves against the market said plainly not held. Pure: tested."""
    from datetime import datetime
    q = (stock or {}).get("quote") or {}
    hi, lo, px = q.get("high52"), q.get("low52"), q.get("price")
    if not isinstance(hi, (int, float)) or not isinstance(lo, (int, float)):
        return []
    when = q.get("asOf")
    try:
        t = datetime.fromisoformat(str(when).replace("Z", "+00:00")) if when else None
    except ValueError:
        t = None
    stamp = f"{day_text(t.date())}, {time_ist(t)}" if t and t.tzinfo else _day(when)
    lines = [f"- 52-week range: {_rs(lo)} to {_rs(hi)}" + (f"; price {_rs(px)}" if isinstance(px, (int, float)) else "") + " [FinLit quote"
             + (f" · {stamp}" if stamp else "") + "]"]
    n = norm(question)
    if re.search(r"\bbeta\b|\bvolatil\w*\b|\bmarket\b", n):
        lines.append("- Beta, and the stock's moves against the market: not held by FinLit, so not shown [FinLit company report]")
    return lines


def insider_lines(ins: Dict[str, Any], most: int = 5) -> List[str]:
    """The latest insider and takeover-code trades as filed, newest first. Pure: tested."""
    out = []
    for r in ((ins or {}).get("rows") or [])[:most]:
        verb = {"buy": "bought", "sell": "sold"}.get(str(r.get("direction") or "").lower(), str(r.get("direction") or "traded").lower())
        sh = r.get("shares")
        bits = [f"{_day(r.get('tradeTo') or r.get('filed'))}: {r.get('person') or 'An insider'}" + (f" ({r['category']})" if r.get("category") else "")
                + f" {verb}" + (f" {fmt_unit(float(sh)).removesuffix('.00')} shares" if isinstance(sh, (int, float)) else "")]
        if isinstance(r.get("valueRs"), (int, float)):
            bits.append(fmt_unit(float(r["valueRs"]) / 1e7, "Cr"))
        if r.get("mode"):
            bits.append(str(r["mode"]))
        line = ", ".join(bits)
        if isinstance(r.get("beforePct"), (int, float)) and isinstance(r.get("afterPct"), (int, float)):
            line += f"; holding {r['beforePct']:g}% to {r['afterPct']:g}%"
        out.append(f"- {line} [{r.get('formName') or 'Exchange filing'}, filed {_day(r.get('filed'))}]")
    return out


def holder_lines(own: Dict[str, Any], question: str) -> List[str]:
    """Foreign and domestic institutions' share of the company, with the change over the quarter and the year; mutual funds named as part of
    the domestic institutions. Pure: tested."""
    per = (own or {}).get("periods") or []
    series = (own or {}).get("series") or {}
    latest = {x.get("key"): x for x in (own or {}).get("latest") or [] if isinstance(x, dict)}
    as_of = (own or {}).get("asOf") or (per[-1] if per else "")
    out = []

    def move(d: float) -> str:
        return f"{'up' if d > 0 else 'down'} {abs(d):.2f} points" if abs(d) >= 0.005 else "unchanged"
    for key in ("fii", "dii"):
        x, s = latest.get(key), series.get(key) or []
        if not x or not isinstance(x.get("value"), (int, float)):
            continue
        parts = [f"{x['label']}: {x['value']:g}% of the shares ({as_of})"]
        if len(s) >= 2 and len(per) >= 2 and isinstance(s[-1], (int, float)) and isinstance(s[-2], (int, float)):
            parts.append(f"{move(s[-1] - s[-2])} from {per[-2]}")
        if isinstance(x.get("change1yPts"), (int, float)):
            parts.append(f"{move(float(x['change1yPts']))} in a year")
        out.append("- " + parts[0] + (", " + " and ".join(parts[1:]) if len(parts) > 1 else "") + f" [FinLit shareholding pattern · {as_of} filing]")
    if out and re.search(r"\bmutual funds?\b", norm(question)):
        out.append("- Mutual funds are part of the domestic institutions; the shareholding pattern FinLit holds does not show them on their own "
                   "[FinLit shareholding pattern]")
    return out


TITLES = {"dividends": "dividends, from its FinLit company report", "range52": "its 52-week range, from FinLit's quote",
          "insiders": "insider trades, as filed with the exchange", "holders": "what institutions hold, from its shareholding pattern"}


async def page_card(gw: Any, question: str, page_symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """The page card for the page's company, or None: no page, another company named, another ask, or nothing FinLit holds."""
    kind = asks_page(question)
    if not page_symbol or kind is None:
        return None
    names, symbols = await C.load(gw)
    if C.find(question, names, symbols, limit=1) or OTHER_NAME.search(question or ""):
        return None                                   # the question names a company (even one the index does not resolve): never the page's
    sym = page_symbol.upper()
    stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    name = ((stock or {}).get("profile") or {}).get("name") or sym
    if kind == "dividends":
        lines = dividends_lines(await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios"),
                                await gw.json(f"/api/stocks/{sym}/events", subject="The dividends"))
        sources, link = ["get_ratios", "get_company_section"], f"/stocks/{sym}"
    elif kind == "range52":
        lines, sources, link = range52_lines(stock, question), ["get_stock_quote"], f"/stocks/{sym}"
    elif kind == "insiders":
        lines, sources, link = insider_lines(await gw.json(f"/api/insider/{sym}", subject="The insider trades")), ["get_company_section"], f"/stocks/{sym}"
    else:
        lines = holder_lines(await gw.json(f"/api/stocks/{sym}/ownership", subject="The shareholding"), question)
        sources, link = ["get_shareholding"], f"/stocks/{sym}"
    if not lines:
        return None
    text = "\n".join([f"{name} ({sym}), the company of this page: {TITLES[kind]}:"] + lines)
    return {"kind": "page", "text": text, "pages": [{"to": link, "label": f"{sym} company report"}], "sources": sources, "shared": False,
            "subject": {"kind": "company", "id": sym}}
