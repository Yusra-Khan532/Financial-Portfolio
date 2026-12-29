"""Task #786 (search plan Phase 5, topical authority): a glossary term's "Example from listed companies".

Bing's AI Performance (P2-B, 18 Dec 2026) put all 110 Copilot citations of 29 Nov to 15 Dec on glossary pages, so a ratio or metric term now also
shows its formula worked through on two real listed companies' stored figures, each figure with its period and date, and the source.

Rules kept here:
  * Describe only: the example says what the figures are and how the formula turns them into the result. No "good", "bad", "best", no ranking.
  * The companies are picked by a fixed rule, never by their result (RULE): the largest listed company by market value in each sector
    (scores.market_cap and scores.macro_sector, the screener's own figures), sectors in the order of that company's market value; a term takes the
    first two whose stored figures give every input its formula needs (a figure a bank does not have, such as current assets, skips the bank).
  * Figures come only from what FinLit stores: the company's yearly and quarterly statements (snapshots section "financials", open to every visitor)
    and its stored quote (section "summary"). A missing or unusable figure means no example for that company, never an invented one.
  * Each term follows the formula its own glossary entry gives (ROE on average equity, asset turnover on average assets, P/E on trailing EPS).
  * Light on the server: two small queries (about 15 companies) once every CACHE_S per process, no new job, no provider call (docs/JOBS.md).
    The crawler page (seo.render_term through web.py) and the React term page (GET /api/glossary/{term}/examples) read the same answer, so both say
    the same words.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .normalize.sanity import no_sales_section

log = logging.getLogger("finlit.glossary_examples")
router = APIRouter()

CACHE_S = 6 * 3600.0          # the figures are yearly and quarterly, and the price is dated; a few hours old is fine
FAIL_S = 600.0                # after a failed read, the pages go without examples for 10 minutes before the next try
TITLE = "Example from listed companies"
RULE = ("Companies are picked by a fixed rule, not for their result: the largest listed company by market value in each sector, "
        "taking the first two sectors whose company has every stored figure this formula needs.")
NOTE = "These figures describe what each company reported; they are not a recommendation. Information only, not investment advice."
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# The largest company of each sector by the screener's market value (only listed companies; the newest score row of each).
CANDIDATES_SQL = (
    "SELECT symbol, name, sector, market_cap, has_consolidated FROM ("
    " SELECT DISTINCT ON (s.macro_sector) s.symbol, c.name, s.macro_sector AS sector, s.market_cap::float8 AS market_cap, c.has_consolidated"
    " FROM scores s JOIN companies c ON c.symbol = s.symbol"
    " WHERE s.model = 'v1' AND s.market_cap > 0 AND coalesce(s.macro_sector, '') <> ''"
    " ORDER BY s.macro_sector, s.market_cap DESC, s.symbol) x ORDER BY market_cap DESC, symbol")
# Only the parts of the stored report the examples read (the statements, and the quote and data-quality lines of the summary).
SECTIONS_SQL = (
    "SELECT symbol, statement, section, CASE section"
    " WHEN 'summary' THEN jsonb_build_object('quote', j -> 'quote', 'name', j #> '{profile,name}', 'isBank', j #> '{dataQuality,isBank}',"
    "  'priceAsOf', j #> '{dataQuality,priceAsOf}')::text"
    " ELSE jsonb_build_object('yearly', j -> 'yearly', 'quarterly', j -> 'quarterly')::text END AS body"
    " FROM (SELECT symbol, statement, section, body::jsonb AS j FROM snapshots WHERE symbol = ANY($1::text[]) AND section IN ('summary', 'financials')) y")


# ---------------------------------------------------------------------------------------------------------------- numbers in words
def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def _day(iso: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return None


def say_day(d: Optional[date]) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}" if d else ""


def _group(v: float, dec: int) -> str:
    from .seo import inr      # Indian digit grouping, the same as every other crawler page
    return inr(v, dec)


def cr(v: float) -> str:
    """₹ crore: whole crores from 100 up, else two decimals; a negative amount with a true minus (−₹120 crore)."""
    return f"{'−' if v < 0 else ''}₹{_group(abs(v), 0 if abs(v) >= 100 else 2)} crore"


def rs(v: float) -> str:
    return f"{'−' if v < 0 else ''}₹{_group(abs(v), 2)}"


def pct(v: float) -> str:
    return f"{v:.1f}%"


def times(v: float) -> str:
    return f"{v:.2f}"


# ---------------------------------------------------------------------------------------------------------------- one company's stored figures
class Co:
    """One candidate company: its stored yearly and quarterly statements and its stored quote."""

    def __init__(self, symbol: str, name: str, sector: str, statement: str, summary: Dict[str, Any], fin: Dict[str, Any]):
        from .seo import possessive
        self.symbol, self.name, self.sector, self.statement = symbol, name, sector, statement
        self.own = possessive(name)      # "Alpha Industries'", "Bravo Bank's"
        quote = summary.get("quote") or {}
        self.lender = bool(summary.get("isBank"))
        self.price = _num(quote.get("price"))
        self.price_day = _day(quote.get("asOf") or summary.get("priceAsOf"))
        self.mcap = _num(quote.get("marketCapCr"))
        fin = no_sales_section(fin)      # tasks #940 and #944: these are the stored bytes
        y = fin.get("yearly") or {}
        self.y = {k: (y.get(k) or {}) for k in ("pl", "bs", "cf")}
        self.periods: List[str] = list((self.y["pl"].get("periods") or []))
        self.ends: List[Optional[str]] = list(self.y["pl"].get("periodEnds") or [None] * len(self.periods))
        q = (fin.get("quarterly") or {}).get("pl") or {}
        self.q_periods: List[str] = list(q.get("periods") or [])
        self.q_eps = [_num(x) for x in ((q.get("rows") or {}).get("eps") or [])]

    def row(self, table: str, key: str, back: int = 0) -> Optional[float]:
        """A yearly figure, `back` years before the latest, read only where the table's years match the P&L's (so every input has the same year)."""
        t = self.y.get(table) or {}
        if list(t.get("periods") or []) != self.periods or len(self.periods) <= back:
            return None
        vals = (t.get("rows") or {}).get(key) or []
        return _num(vals[-1 - back]) if len(vals) == len(self.periods) else None

    def year(self, back: int = 0) -> str:
        """'FY26 (year ended 31 Mar 2026)'."""
        p, e = self.periods[-1 - back], _day(self.ends[-1 - back] if len(self.ends) == len(self.periods) else None)
        return f"{p} (year ended {say_day(e)})" if e else p

    def year_end(self, back: int = 0) -> Optional[str]:
        e = self.ends[-1 - back] if len(self.ends) == len(self.periods) and len(self.periods) > back else None
        return str(_day(e)) if _day(e) else None

    def basis(self) -> str:
        return "consolidated" if self.statement == "consolidated" else "standalone"

    def ttm_eps(self) -> Optional[tuple]:
        """The last four quarters' EPS, their labels and their sum; None unless all four are stored."""
        if len(self.q_eps) != len(self.q_periods) or len(self.q_eps) < 4 or None in self.q_eps[-4:]:
            return None
        four = self.q_eps[-4:]
        return four, self.q_periods[-4:], sum(four)   # type: ignore[arg-type]


# ---------------------------------------------------------------------------------------------------------------- the formulas
class Ex(dict):
    """One worked example: inputs (each with its period), the working, the result, and what the figures are from."""


def _ex(co: Co, inputs: List[tuple], working: str, result: str, sentence: str, price: bool = False) -> Ex:
    src = f"{co.own} {co.basis()} annual results as stored by FinLit"
    if price:
        src += f", and the share price stored on {say_day(co.price_day)}" if co.price_day else ", and the share price FinLit stores"
    return Ex(symbol=co.symbol, name=co.name, sector=co.sector, basis=co.basis(), period=co.periods[-1], periodEnd=co.year_end(),
              priceDay=str(co.price_day) if price and co.price_day else None,
              inputs=[{"label": a, "value": b} for a, b in inputs], working=working, result=result, sentence=sentence, source=src + ".")


def _pos(*xs: Optional[float]) -> bool:
    return all(x is not None and x > 0 for x in xs)


def _have(*xs: Optional[float]) -> bool:
    return all(x is not None for x in xs)


def roe(co: Co) -> Optional[Ex]:
    np_, e0, e1 = co.row("pl", "net_profit"), co.row("bs", "total_equity"), co.row("bs", "total_equity", 1)
    if not (_have(np_) and _pos(e0, e1)):
        return None
    avg = (e0 + e1) / 2   # type: ignore[operator]
    r = np_ / avg * 100   # type: ignore[operator]
    return _ex(co, [(f"Net profit, {co.year()}", cr(np_)), (f"Shareholders' equity at the end of {co.periods[-1]}", cr(e0)),  # type: ignore[arg-type]
                    (f"Shareholders' equity at the end of {co.periods[-2]}", cr(e1))],  # type: ignore[arg-type]
               f"Average equity = ({cr(e0)} + {cr(e1)}) ÷ 2 = {cr(avg)}. ROE = {cr(np_)} ÷ {cr(avg)} × 100 = {pct(r)}.", pct(r),  # type: ignore[arg-type]
               f"{co.own} ROE for {co.periods[-1]} works out to {pct(r)}.")


def roce(co: Co) -> Optional[Ex]:
    pbt, fc, eq, debt = co.row("pl", "profit_before_tax"), co.row("pl", "finance_costs"), co.row("bs", "total_equity"), co.row("bs", "borrowings")
    if co.lender or not (_have(pbt) and _pos(eq)):
        return None
    fc, debt = fc or 0.0, debt or 0.0      # no line stored: the company reported none (as the screener reads a balance sheet without borrowings)
    ebit, cap = pbt + fc, eq + debt        # type: ignore[operator]
    r = ebit / cap * 100
    return _ex(co, [(f"Profit before tax, {co.year()}", cr(pbt)), (f"Finance costs, {co.periods[-1]}", cr(fc)),  # type: ignore[arg-type]
                    (f"Shareholders' equity at the end of {co.periods[-1]}", cr(eq)), (f"Borrowings at the end of {co.periods[-1]}", cr(debt))],  # type: ignore[arg-type]
               f"EBIT = {cr(pbt)} + {cr(fc)} = {cr(ebit)}. Capital employed = {cr(eq)} + {cr(debt)} = {cr(cap)}. "  # type: ignore[arg-type]
               f"ROCE = {cr(ebit)} ÷ {cr(cap)} × 100 = {pct(r)}.", pct(r), f"{co.own} ROCE for {co.periods[-1]} works out to {pct(r)}.")


def roa(co: Co) -> Optional[Ex]:
    np_, ta = co.row("pl", "net_profit"), co.row("bs", "total_assets")
    if not (_have(np_) and _pos(ta)):
        return None
    r = np_ / ta * 100   # type: ignore[operator]
    return _ex(co, [(f"Net profit, {co.year()}", cr(np_)), (f"Total assets at the end of {co.periods[-1]}", cr(ta))],  # type: ignore[arg-type]
               f"ROA = {cr(np_)} ÷ {cr(ta)} × 100 = {pct(r)}.", pct(r), f"{co.own} ROA for {co.periods[-1]} works out to {pct(r)}.")  # type: ignore[arg-type]


def _ratio(label: str, top_key: tuple, top_name: str, bottom_key: tuple, bottom_name: str, as_pct: bool, lender_ok: bool,
           top_signed: bool = True) -> Callable[[Co], Optional[Ex]]:
    """A one-division formula on the latest year's figures: `top` ÷ `bottom` (× 100 when `as_pct`)."""
    def f(co: Co) -> Optional[Ex]:
        top, bottom = co.row(*top_key), co.row(*bottom_key)
        if (co.lender and not lender_ok) or not _pos(bottom) or top is None or (not top_signed and top < 0):
            return None
        r = top / bottom * (100 if as_pct else 1)   # type: ignore[operator]
        out = pct(r) if as_pct else times(r)
        return _ex(co, [(f"{top_name}, {co.year()}", cr(top)), (f"{bottom_name}, {co.periods[-1]}", cr(bottom))],  # type: ignore[arg-type]
                   f"{label} = {cr(top)} ÷ {cr(bottom)}{' × 100' if as_pct else ''} = {out}.", out,  # type: ignore[arg-type]
                   f"{co.own} {label.lower() if label[1:].islower() else label} for {co.periods[-1]} works out to {out}.")
    return f


def debt_equity(co: Co) -> Optional[Ex]:
    debt, eq = co.row("bs", "borrowings"), co.row("bs", "total_equity")
    if co.lender or not _pos(eq):
        return None
    if debt is None:
        if not co.periods:
            return None
        debt = 0.0
    r = debt / eq   # type: ignore[operator]
    return _ex(co, [(f"Borrowings at the end of {co.year()}", cr(debt)), (f"Shareholders' equity at the end of {co.periods[-1]}", cr(eq))],  # type: ignore[arg-type]
               f"D/E = {cr(debt)} ÷ {cr(eq)} = {times(r)}.", times(r), f"{co.own} debt to equity at the end of {co.periods[-1]} works out to {times(r)}.")  # type: ignore[arg-type]


def current(co: Co) -> Optional[Ex]:
    ca, cl = co.row("bs", "current_assets"), co.row("bs", "current_liabilities")
    if co.lender or not _pos(ca, cl):
        return None
    r = ca / cl   # type: ignore[operator]
    return _ex(co, [(f"Current assets at the end of {co.year()}", cr(ca)), (f"Current liabilities at the end of {co.periods[-1]}", cr(cl))],  # type: ignore[arg-type]
               f"Current ratio = {cr(ca)} ÷ {cr(cl)} = {times(r)}.", times(r), f"{co.own} current ratio at the end of {co.periods[-1]} works out to {times(r)}.")  # type: ignore[arg-type]


def quick(co: Co) -> Optional[Ex]:
    ca, cl, inv = co.row("bs", "current_assets"), co.row("bs", "current_liabilities"), co.row("bs", "inventories")
    if co.lender or not _pos(ca, cl) or inv is None or inv < 0:
        return None
    r = (ca - inv) / cl   # type: ignore[operator]
    return _ex(co, [(f"Current assets at the end of {co.year()}", cr(ca)), (f"Inventory at the end of {co.periods[-1]}", cr(inv)),  # type: ignore[arg-type]
                    (f"Current liabilities at the end of {co.periods[-1]}", cr(cl))],  # type: ignore[arg-type]
               f"Quick ratio = ({cr(ca)} − {cr(inv)}) ÷ {cr(cl)} = {times(r)}.", times(r),  # type: ignore[arg-type]
               f"{co.own} quick ratio at the end of {co.periods[-1]} works out to {times(r)}.")


def eps(co: Co) -> Optional[Ex]:
    np_, sh = co.row("pl", "net_profit"), co.row("pl", "diluted_shares_cr")
    if not (_have(np_) and _pos(sh)):
        return None
    r = np_ / sh   # type: ignore[operator]
    reported = co.row("pl", "eps")
    inputs = [(f"Net profit, {co.year()}", cr(np_)), (f"Weighted average shares (diluted), {co.periods[-1]}", f"{_group(sh, 2)} crore")]  # type: ignore[arg-type]
    if reported is not None:
        inputs.append((f"EPS the company reported for {co.periods[-1]}", rs(reported)))
    return _ex(co, inputs, f"EPS = {cr(np_)} ÷ {_group(sh, 2)} crore shares = {rs(r)} a share. "  # type: ignore[arg-type]
               "FinLit stores no preference dividend line, so net profit is used as it is.", rs(r),
               f"{co.own} EPS for {co.periods[-1]} works out to {rs(r)} a share.")


def _trailing(co: Co) -> Optional[tuple]:
    t = co.ttm_eps()
    if t is None or not _pos(co.price) or t[2] <= 0:
        return None     # a loss over the last four quarters gives no P/E (FinLit shows none either)
    return t


def pe(co: Co) -> Optional[Ex]:
    t = _trailing(co)
    if t is None:
        return None
    four, labels, total = t
    r = co.price / total   # type: ignore[operator]
    return _ex(co, [(f"Share price on {say_day(co.price_day)}" if co.price_day else "Share price", rs(co.price)),  # type: ignore[arg-type]
                    (f"EPS over the last four quarters ({labels[0]} to {labels[-1]})", " + ".join(rs(x) for x in four) + f" = {rs(total)}")],
               f"P/E = {rs(co.price)} ÷ {rs(total)} = {times(r)}.", times(r), f"{co.own} P/E on trailing earnings works out to {times(r)}.", price=True)  # type: ignore[arg-type]


def earnings_yield(co: Co) -> Optional[Ex]:
    t = _trailing(co)
    if t is None:
        return None
    four, labels, total = t
    r = total / co.price * 100   # type: ignore[operator]
    return _ex(co, [(f"EPS over the last four quarters ({labels[0]} to {labels[-1]})", " + ".join(rs(x) for x in four) + f" = {rs(total)}"),
                    (f"Share price on {say_day(co.price_day)}" if co.price_day else "Share price", rs(co.price))],  # type: ignore[arg-type]
               f"Earnings yield = {rs(total)} ÷ {rs(co.price)} × 100 = {pct(r)}.", pct(r),  # type: ignore[arg-type]
               f"{co.own} earnings yield on trailing earnings works out to {pct(r)}.", price=True)


def _bvps(co: Co) -> Optional[tuple]:
    eq, sh = co.row("bs", "total_equity"), co.row("pl", "diluted_shares_cr")
    return (eq, sh, eq / sh) if _pos(eq, sh) else None   # type: ignore[operator]


def bvps(co: Co) -> Optional[Ex]:
    b = _bvps(co)
    if b is None:
        return None
    eq, sh, v = b
    return _ex(co, [(f"Shareholders' equity at the end of {co.year()}", cr(eq)), (f"Shares (diluted share count reported for {co.periods[-1]})", f"{_group(sh, 2)} crore")],
               f"Book value per share = {cr(eq)} ÷ {_group(sh, 2)} crore shares = {rs(v)}.", rs(v),
               f"{co.own} book value per share at the end of {co.periods[-1]} works out to {rs(v)}.")


def pb(co: Co) -> Optional[Ex]:
    b = _bvps(co)
    if b is None or not _pos(co.price):
        return None
    eq, sh, v = b
    r = co.price / v   # type: ignore[operator]
    return _ex(co, [(f"Share price on {say_day(co.price_day)}" if co.price_day else "Share price", rs(co.price)),  # type: ignore[arg-type]
                    (f"Shareholders' equity at the end of {co.year()}", cr(eq)), (f"Shares (diluted share count reported for {co.periods[-1]})", f"{_group(sh, 2)} crore")],
               f"Book value per share = {cr(eq)} ÷ {_group(sh, 2)} crore = {rs(v)}. P/B = {rs(co.price)} ÷ {rs(v)} = {times(r)}.", times(r),  # type: ignore[arg-type]
               f"{co.own} P/B works out to {times(r)}.", price=True)


def cover(co: Co) -> Optional[Ex]:
    pbt, fc = co.row("pl", "profit_before_tax"), co.row("pl", "finance_costs")
    if co.lender or pbt is None or not _pos(fc):
        return None
    ebit = pbt + fc   # type: ignore[operator]
    r = ebit / fc     # type: ignore[operator]
    return _ex(co, [(f"Profit before tax, {co.year()}", cr(pbt)), (f"Finance costs (interest), {co.periods[-1]}", cr(fc))],  # type: ignore[arg-type]
               f"EBIT = {cr(pbt)} + {cr(fc)} = {cr(ebit)}. Interest coverage = {cr(ebit)} ÷ {cr(fc)} = {times(r)}.", times(r),  # type: ignore[arg-type]
               f"{co.own} interest coverage for {co.periods[-1]} works out to {times(r)}.")


def turnover(co: Co) -> Optional[Ex]:
    rev, a0, a1 = co.row("pl", "revenue"), co.row("bs", "total_assets"), co.row("bs", "total_assets", 1)
    if co.lender or not _pos(rev, a0, a1):
        return None
    avg = (a0 + a1) / 2   # type: ignore[operator]
    r = rev / avg         # type: ignore[operator]
    return _ex(co, [(f"Revenue, {co.year()}", cr(rev)), (f"Total assets at the end of {co.periods[-1]}", cr(a0)), (f"Total assets at the end of {co.periods[-2]}", cr(a1))],  # type: ignore[arg-type]
               f"Average total assets = ({cr(a0)} + {cr(a1)}) ÷ 2 = {cr(avg)}. Asset turnover = {cr(rev)} ÷ {cr(avg)} = {times(r)}.", times(r),  # type: ignore[arg-type]
               f"{co.own} asset turnover for {co.periods[-1]} works out to {times(r)}.")


def fcf(co: Co) -> Optional[Ex]:
    cfo, capex = co.row("cf", "operating"), co.row("cf", "capex")
    if co.lender or cfo is None or capex is None:
        return None
    spent = abs(capex)    # stored as a cash outflow (negative); the formula takes the amount spent
    r = cfo - spent
    return _ex(co, [(f"Operating cash flow, {co.year()}", cr(cfo)), (f"Capital expenditure, {co.periods[-1]}", cr(spent))],
               f"FCF = {cr(cfo)} − {cr(spent)} = {cr(r)}.", cr(r), f"{co.own} free cash flow for {co.periods[-1]} works out to {cr(r)}.")


def _net_debt(co: Co) -> Optional[tuple]:
    debt, cash = co.row("bs", "borrowings"), co.row("bs", "cash")
    if co.lender or cash is None or co.row("bs", "total_equity") is None:
        return None
    debt = debt or 0.0    # no borrowings line: the company reported none
    return debt, cash, debt - cash


def net_debt(co: Co) -> Optional[Ex]:
    n = _net_debt(co)
    if n is None:
        return None
    debt, cash, r = n
    return _ex(co, [(f"Borrowings at the end of {co.year()}", cr(debt)), (f"Cash and equivalents at the end of {co.periods[-1]}", cr(cash))],
               f"Net debt = {cr(debt)} − {cr(cash)} = {cr(r)}." + (" A negative figure means more cash than borrowings." if r < 0 else ""), cr(r),
               f"{co.own} net debt at the end of {co.periods[-1]} works out to {cr(r)}.")


def ev(co: Co) -> Optional[Ex]:
    n = _net_debt(co)
    if n is None or not _pos(co.mcap):
        return None
    debt, cash, nd = n
    r = co.mcap + nd   # type: ignore[operator]
    return _ex(co, [(f"Market cap on {say_day(co.price_day)}" if co.price_day else "Market cap", cr(co.mcap)),  # type: ignore[arg-type]
                    (f"Borrowings at the end of {co.year()}", cr(debt)), (f"Cash and equivalents at the end of {co.periods[-1]}", cr(cash))],
               f"EV = {cr(co.mcap)} + {cr(debt)} − {cr(cash)} = {cr(r)}.", cr(r), f"{co.own} enterprise value works out to {cr(r)}.", price=True)  # type: ignore[arg-type]


def cash_conv(co: Co) -> Optional[Ex]:
    cfo, np_ = co.row("cf", "operating"), co.row("pl", "net_profit")
    if co.lender or cfo is None or not _pos(np_):
        return None
    r = cfo / np_ * 100   # type: ignore[operator]
    return _ex(co, [(f"Operating cash flow, {co.year()}", cr(cfo)), (f"Net profit, {co.periods[-1]}", cr(np_))],  # type: ignore[arg-type]
               f"Cash conversion = {cr(cfo)} ÷ {cr(np_)} × 100 = {pct(r)}.", pct(r), f"{co.own} cash conversion for {co.periods[-1]} works out to {pct(r)}.")  # type: ignore[arg-type]


def working_capital(co: Co) -> Optional[Ex]:
    ca, cl = co.row("bs", "current_assets"), co.row("bs", "current_liabilities")
    if co.lender or not _pos(ca, cl):
        return None
    r = ca - cl   # type: ignore[operator]
    return _ex(co, [(f"Current assets at the end of {co.year()}", cr(ca)), (f"Current liabilities at the end of {co.periods[-1]}", cr(cl))],  # type: ignore[arg-type]
               f"Working capital = {cr(ca)} − {cr(cl)} = {cr(r)}.", cr(r), f"{co.own} working capital at the end of {co.periods[-1]} works out to {cr(r)}.")  # type: ignore[arg-type]


def ebit_margin(co: Co) -> Optional[Ex]:
    pbt, fc, rev = co.row("pl", "profit_before_tax"), co.row("pl", "finance_costs"), co.row("pl", "revenue")
    if co.lender or pbt is None or not _pos(rev):
        return None
    fc = fc or 0.0
    ebit = pbt + fc
    r = ebit / rev * 100   # type: ignore[operator]
    return _ex(co, [(f"Profit before tax, {co.year()}", cr(pbt)), (f"Finance costs, {co.periods[-1]}", cr(fc)), (f"Revenue, {co.periods[-1]}", cr(rev))],  # type: ignore[arg-type]
               f"EBIT = {cr(pbt)} + {cr(fc)} = {cr(ebit)}. EBIT margin = {cr(ebit)} ÷ {cr(rev)} × 100 = {pct(r)}.", pct(r),  # type: ignore[arg-type]
               f"{co.own} EBIT margin for {co.periods[-1]} works out to {pct(r)}.")


def sales_cagr(co: Co) -> Optional[Ex]:
    if len(co.periods) < 6:
        return None
    now, then = co.row("pl", "revenue"), co.row("pl", "revenue", 5)
    if not _pos(now, then):
        return None
    r = ((now / then) ** (1 / 5) - 1) * 100   # type: ignore[operator]
    return _ex(co, [(f"Revenue, {co.year()}", cr(now)), (f"Revenue, {co.year(5)}", cr(then))],  # type: ignore[arg-type]
               f"Sales CAGR = ({cr(now)} ÷ {cr(then)})^(1 ÷ 5) − 1 = {pct(r)} a year.", f"{pct(r)} a year",  # type: ignore[arg-type]
               f"{co.own} sales grew at a compound {pct(r)} a year from {co.periods[-6]} to {co.periods[-1]}.")


# term id -> how its example is worked out (each follows the formula of its own glossary entry)
RECIPES: Dict[str, Callable[[Co], Optional[Ex]]] = {
    "return-on-equity-roe": roe,
    "return-on-capital-employed-roce": roce,
    "return-on-assets-roa": roa,
    "debt-to-equity-ratio-d-e": debt_equity,
    "current-ratio": current,
    "quick-ratio-acid-test": quick,
    "operating-margin-opm": _ratio("Operating margin", ("pl", "operating_profit"), "Operating profit", ("pl", "revenue"), "Revenue", True, False),
    "net-margin-profit-margin": _ratio("Net margin", ("pl", "net_profit"), "Net profit", ("pl", "revenue"), "Revenue", True, True),
    "earnings-per-share-eps": eps,
    "price-to-earnings-ratio-p-e": pe,
    "earnings-yield": earnings_yield,
    "price-to-book-ratio-p-b": pb,
    "book-value-per-share": bvps,
    "interest-coverage-ratio": cover,
    "asset-turnover": turnover,
    "free-cash-flow-fcf": fcf,
    "net-debt": net_debt,
    "enterprise-value-ev": ev,
    "cash-conversion-cfo-to-profit": cash_conv,
    "working-capital": working_capital,
    "ebit-and-ebit-margin": ebit_margin,
    "cagr-compound-annual-growth-rate": sales_cagr,
}


def pick(cos: List[Co], term_id: str, n: int = 2) -> List[Ex]:
    """The first `n` companies of the fixed order whose stored figures give the term's formula every input (one per sector)."""
    fn = RECIPES.get(term_id)
    out: List[Ex] = []
    if fn is None:
        return out
    seen = set()
    for co in cos:
        if co.sector in seen or not co.periods:
            continue
        try:
            ex = fn(co)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):   # an odd stored figure: no example for that company, never a wrong one
            ex = None
        if ex is not None:
            out.append(ex)
            seen.add(co.sector)
            if len(out) == n:
                break
    return out


def answer(cos: List[Co], term_id: str, as_of: str) -> Dict[str, Any]:
    return {"term": term_id, "title": TITLE, "rule": RULE, "note": NOTE, "asOf": as_of, "examples": pick(cos, term_id)}


# ---------------------------------------------------------------------------------------------------------------- reading the store
def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


async def read(pool: Any) -> List[Co]:
    """The candidate companies in the fixed order, with their stored statements and quote (two queries)."""
    from .seofacts import pick as basis_of
    async with pool.acquire() as conn:
        cands = [dict(r) for r in await conn.fetch(CANDIDATES_SQL)]
        if not cands:
            return []
        rows = await conn.fetch(SECTIONS_SQL, [c["symbol"] for c in cands])
    got: Dict[tuple, Dict[str, Any]] = {}
    for r in rows:
        got[(r["symbol"], r["statement"], r["section"])] = json.loads(r["body"])
    out: List[Co] = []
    for c in cands:
        have = {st for (s, st, sec) in got if s == c["symbol"] and sec == "financials" and (c["symbol"], st, "summary") in got}
        st = basis_of(have, c.get("has_consolidated") is not False)
        if st is None:
            continue      # no stored report for this company: it gives no example (the next sector's company is used)
        summ = got[(c["symbol"], st, "summary")]
        out.append(Co(c["symbol"], c.get("name") or summ.get("name") or c["symbol"], c["sector"], st, summ, got[(c["symbol"], st, "financials")]))
    return out


_held: Dict[str, Any] = {"until": 0.0, "cos": None, "asOf": None}
_lock = asyncio.Lock()


async def companies(app: Any) -> Optional[tuple]:
    """(the candidates, the day they were read), kept CACHE_S in this process; None while the store cannot be read."""
    if _held["until"] > time.monotonic():
        return (_held["cos"], _held["asOf"]) if _held["cos"] is not None else None
    async with _lock:
        if _held["until"] > time.monotonic():
            return (_held["cos"], _held["asOf"]) if _held["cos"] is not None else None
        try:
            cos = await read(app.state.store.pool)
            _held.update(cos=cos, asOf=str(_today()), until=time.monotonic() + CACHE_S)
        except Exception:
            log.warning("glossary examples not read", exc_info=True)
            _held.update(cos=None, until=time.monotonic() + FAIL_S)
            return None
    return _held["cos"], _held["asOf"]


async def for_term(app: Any, term_id: str) -> Optional[Dict[str, Any]]:
    """The term's answer, or None for a term without a recipe or while the store cannot be read. Never raises."""
    if term_id not in RECIPES:
        return None
    try:
        held = await companies(app)
    except Exception:
        log.warning("glossary examples failed for %s", term_id.replace("\r", "").replace("\n", ""), exc_info=True)
        return None
    return answer(held[0], term_id, held[1]) if held else None


@router.get("/api/glossary/{term_id}/examples")
async def examples_api(term_id: str, request: Request) -> JSONResponse:
    from .seo import TERMS
    if term_id not in TERMS:
        return JSONResponse({"status": "not_found"}, status_code=404, headers={"Cache-Control": "public, max-age=300"})
    got = await for_term(request.app, term_id)
    body = got if got is not None else {"term": term_id, "title": TITLE, "rule": RULE, "note": NOTE, "asOf": None, "examples": []}
    # the same answer for everyone (no member data, no plan): shared caches may keep it an hour
    return JSONResponse(body, headers={"Cache-Control": "public, max-age=3600" if got is not None else "public, max-age=300"})

