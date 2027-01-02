"""Quarter results: every company's results for one quarter, newest declaration first.

Two sources are joined here:
  * WHEN a company declared (or will declare): the `result` rows of the feed table. An exchange filing that says "financial results for the
    period ended <date>" is a confirmed declaration; the provider's board-meeting calendar is the schedule for the rest.
  * WHAT it declared: the screener metrics in `scores.metrics` (q_revenue, q_net_profit ...), for the ~500 companies we load in full.

The trap this module is built around: a company whose results date has passed may not have been refreshed yet, so its q_* figures are
still LAST quarter's. Every metrics row carries `q_period_end` (the quarter-end its q_* figures belong to). A row shows numbers only when
that date is the quarter on screen; otherwise it is "awaiting" and shows the date alone. A row stored before `q_period_end` existed is
read from its stored statements once (small, cached) and never guessed.

Plan gate, on the server: Basic gets dates, names, sector, size and status with every figure withheld; Silver and Gold get everything.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import zlib
from calendar import monthrange
from dataclasses import dataclass, field
import os
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import asyncpg
from . import jsonx, provider_end
from fastapi import APIRouter, Depends, Query, Request, Response

from .auth.entitlements import has
from .auth.routes import NO_STORE, fail
from .auth.service import current
from .calendars import SOURCE_RESULTS, parse_date
from .errortrack import SCOPE_NOTE
from .normalize.duplicates import guard_quarterly_pl
from .screener.compute import quarter_block
from .screener.data import get_table
from .normalize.sanity import NO_SALES_NOTE, TINY_NOTE, TOTAL_ONLY, TOTAL_ONLY_RATIOS, no_ratio, ratios_why, total_only_text   # task #789
from .result_verdicts import add_verdicts, industries, verdict_counts

log = logging.getLogger("finlit.results")
router = APIRouter(prefix="/api/results")
IST = ZoneInfo("Asia/Kolkata")

GAP_FLAG = 15.0            # percentage points between revenue growth and profit growth that earns the red chip (same as the alert's default)
TTL_LATEST, TTL_OLD = 180, 3600   # seconds a quarter's rows are served before they are rebuilt in the background
DECL_TTL = 120
MARKET_TTL = 1800          # while the market is open the stored figures move every minute (market cap, size band): rebuild a quarter this often at most
DECL_KEY = "results:decl"  # the declarations worked out from the feed, kept in Redis under the feed's signature: the hourly job and the site share them
PROBE_SQL = ("SELECT (SELECT count(*) FROM feed_items WHERE kind = 'result') AS fn, (SELECT max(id) FROM feed_items WHERE kind = 'result') AS fid, "
             "(SELECT count(*) FROM scores WHERE model = 'v1') AS sn, (SELECT max(changed_at)::text FROM scores WHERE model = 'v1') AS sa, "
             "(SELECT count(*) FROM companies) AS cn, (SELECT max(updated_at)::text FROM companies) AS ca, (SELECT count(*) FROM index_members) AS mn, "
             "(SELECT count(*) FROM snapshots WHERE section = 'financials') AS gn, (SELECT max(generated_at)::text FROM snapshots WHERE section = 'financials') AS ga, "
             "(SELECT count(*) FROM quarter_light) AS ln, (SELECT max(checked_at)::text FROM quarter_light) AS la, "
             "(SELECT max(updated_at)::text FROM listing_quotes) AS qa, (SELECT count(ath) FROM price_history_long) AS hn")   # prices, 52-week range, all-time high
EXPORT_ROWS = 4000
DATE_MEANING = ("The date is the day the company announced (declared) its results: the date on the exchange filing, or the board-meeting date from the results calendar until the filing appears. "
                "It is an Indian calendar date (IST).")
PAGE = 50
INDEX_FLAGS = ("NIFTY50", "NIFTY100", "NIFTY500")
FILING_SOURCE = "Exchange filing"
FILING_CATEGORIES = ("outcome of board meeting", "result", "results", "financial results", "financial result")
INTEGRATED_FINANCIAL = re.compile(r"^integrated filing\W{0,3}financials?$")
QUARTER_RE = re.compile(r"^\d{4}-(03|06|09|12)$")
NUMERIC_SORTS = {"revenueYoY": "revenueYoY", "profitYoY": "profitYoY", "marginChange": "npmChange", "gap": "gap", "revenue": "revenue", "netProfit": "netProfit",
                 "below52": "below52", "belowAth": "belowAth",
                 # task #224 (results pack of 18 Nov, A1): every column of the Companies table sorts by its heading
                 "revenueQoQ": "revenueQoQ", "operatingProfit": "operatingProfit", "opYoY": "opYoY", "opQoQ": "opQoQ", "opm": "opm",
                 "profitQoQ": "profitQoQ", "npm": "npm", "eps": "eps", "verdict": "verdictRank",
                 "price": "price"}
# Verdict words sort by rank, not alphabetically (A1): the higher the better reading against the industry. Task #710 (pack 04 §4): Strong 6 ... Loss 1.
VERDICT_RANK = {"Strong": 6, "Good": 5, "In line": 4, "Weak": 3, "Poor": 2, "Loss": 1}
TEXT_SORTS = {"company": "symbol"}   # words: ascending is A to Z
SORTS = {"date", "marketCap", *NUMERIC_SORTS, *TEXT_SORTS}
# Task #710 (pack 04 §1, §4; live bug C11): a margin beyond +-100% is "n.m." (revenue too small) and a growth beyond +-999% is shown as ">+999%"; both sort
# last in either direction, with the companies that have no figure. The figure itself is still sent (the cell shows the capped text).
MARGIN_NM = 100.0
GROWTH_CAP = 999.0
_MARGIN_KEYS = {"npm", "opm"}
_GROWTH_KEYS = {"revenueYoY", "profitYoY", "revenueQoQ", "profitQoQ", "opYoY", "opQoQ"}
# Task #710 (live bug C2): the 12 NSE macro sectors. The Sector list showed " Commodities", "Industrials " (stray spaces), "Auto Components", "Industries" and
# "Telecom - Cellular & Fixed line services": a company's stored sector is trimmed, else its NSE classification's macro sector is used, else a known alias.
MACRO_SECTORS = ("Commodities", "Consumer Discretionary", "Diversified", "Energy", "Fast Moving Consumer Goods", "Financial Services", "Healthcare", "Industrials",
                 "Information Technology", "Services", "Telecommunication", "Utilities")
_MACRO_BY_LOWER = {m.lower(): m for m in MACRO_SECTORS}
SECTOR_ALIASES = {"auto components": "Consumer Discretionary", "automobile and auto components": "Consumer Discretionary", "fmcg": "Fast Moving Consumer Goods",
                  "telecom - cellular & fixed line services": "Telecommunication", "telecommunications": "Telecommunication", "it": "Information Technology",
                  "financials": "Financial Services", "finance": "Financial Services", "health care": "Healthcare", "industries": "Industrials", "industrial": "Industrials"}


def clean_sector(raw: Optional[str], cls: Optional[dict] = None) -> Optional[str]:
    """One of the 12 NSE macro sectors, or None. `cls`: the company's stored NSE classification (store.classifications)."""
    for v in (raw, (cls or {}).get("macro_sector")):
        t = re.sub(r"\s+", " ", str(v or "")).strip().lower()
        if t in _MACRO_BY_LOWER:
            return _MACRO_BY_LOWER[t]
    for v in (raw, (cls or {}).get("macro_sector")):
        t = re.sub(r"\s+", " ", str(v or "")).strip().lower()
        if t in SECTOR_ALIASES:
            return SECTOR_ALIASES[t]
    return None


def not_judged_why(r: dict) -> Optional[str]:
    """Task #710 (pack 04 §3; live bug C10): why a company with figures has no result label. None when it has a label or no figures."""
    if r.get("verdict") or not r.get("hasNumbers"):
        return None
    if r.get("ratiosWhy"):   # task #789: a negative revenue as reported gives no revenue growth or margin to judge
        if r.get("revenueRule") == TOTAL_ONLY:
            return "Only total income is known"
        return {NO_SALES_NOTE: "No revenue from operations", TINY_NOTE: "Revenue below ₹0.01 crore"}.get(
            str(r.get("revenueNote")), "Negative revenue as reported by the company")
    if r.get("revenueYoY") is None and r.get("profitYoY") is None:
        return "No year-ago figures"
    if r.get("profitYoY") is None:
        return "No year-ago profit"
    if r.get("revenueYoY") is None:
        return "No year-ago revenue"
    return "Too few companies in its industry yet"


def sorts_last(key: str, v: Any) -> bool:
    """A value that is not comparable: no figure, an n.m. margin or a growth beyond +-999%."""
    if v is None:
        return True
    if key in _MARGIN_KEYS:
        return abs(v) > MARGIN_NM
    if key in _GROWTH_KEYS:
        return abs(v) > GROWTH_CAP
    return False
# every figure a row carries that Basic must not see
FIGURES = ("verdict", "checks", "revenue", "revenueYoY", "revenueQoQ", "operatingProfit", "opYoY", "opQoQ", "opYoYWhy", "opQoQWhy", "opm", "netProfit", "profitYoY", "profitQoQ", "npm", "npmChange", "eps", "gap")
# the price-position figures every row carries (Silver and Gold see them; Basic gets empty cells)
PRICE_FIELDS = ("price", "high52", "low52", "ath", "athDate", "below52", "belowAth", "above52Low", "stale52", "staleAth")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# quarter_light column -> the q_* metric it holds (the same meaning as the stored full-report metric of that name)
LIGHT_COLS = {"revenue": "q_revenue", "operating_profit": "q_operating_profit", "net_profit": "q_net_profit", "eps": "q_eps", "sales_yoy": "q_sales_yoy", "profit_yoy": "q_profit_yoy",
              "sales_qoq": "q_sales_qoq", "profit_qoq": "q_profit_qoq", "opm": "q_opm", "npm": "q_npm"}
METRIC_KEYS = ("q_revenue", "q_net_profit", "q_operating_profit", "q_eps", "q_sales_yoy", "q_profit_yoy", "q_sales_qoq", "q_profit_qoq", "q_opm", "q_npm", "q_period_end")


# ------------------------------------------------------------------ quarters
def retry_minutes(base: int, decl_date: date, today: date) -> int:
    """How long to wait before asking the provider again about a company that declared on `decl_date`: every run (`base` minutes) on the first
    two days, when the figures normally arrive; then every 3 hours, then every 5 hours, so a provider that is simply late is not asked hundreds of times."""
    age = (today - decl_date).days
    return base if age <= 1 else base * 3 if age == 2 else base * 6


def quarter_end(year: int, month: int) -> date:
    return date(year, month, monthrange(year, month)[1])


def quarter_end_before(d: date) -> date:
    """The latest quarter-end strictly before `d`: the quarter a results announcement on `d` is (by default) about."""
    cands = [quarter_end(y, m) for y in (d.year - 1, d.year) for m in (3, 6, 9, 12)]
    return max(e for e in cands if e < d)


def next_quarter_end(e: date) -> date:
    m = e.month + 3
    return quarter_end(e.year + (m - 1) // 12, (m - 1) % 12 + 1)


def snap_quarter_end(d: date) -> Optional[date]:
    """A date a filing names as its period end, snapped to the calendar quarter-end it means (None when it is not a quarter-end at all)."""
    for y, m in ((d.year, d.month), (d.year, d.month + 1) if d.month < 12 else (d.year + 1, 1)):
        e = quarter_end(y, m)
        if m in (3, 6, 9, 12) and abs((e - d).days) <= 3:
            return e
    return None


def quarter_key(e: date) -> str:
    return f"{e.year}-{e.month:02d}"


def parse_quarter(key: str) -> Optional[date]:
    return quarter_end(int(key[:4]), int(key[5:])) if QUARTER_RE.match(key or "") else None


def quarter_info(e: date) -> Dict[str, Any]:
    start_month = e.month - 2
    fy_end = e.year + 1 if e.month > 3 else e.year
    q = ((e.month - 4) % 12) // 3 + 1                                       # Apr-Jun is Q1 of the financial year
    mon = lambda m: date(2000, m, 1).strftime("%b")                         # noqa: E731
    return {"key": quarter_key(e), "label": f"{mon(start_month)} to {mon(e.month)} {e.year}", "fiscal": f"Q{q} FY{str(fy_end)[2:]}", "periodEnd": e.isoformat(),
            "from": (e + timedelta(days=1)).isoformat(), "to": next_quarter_end(e).isoformat()}


MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_P1 = re.compile(r"(?:ended|ending)\s+(?:on\s+)?(\d{1,2})(?:st|nd|rd|th)?[\s,.\-/]+([A-Za-z]{3,9})[\s,.\-/]+(\d{4})", re.I)      # 30th September, 2026 / 30-Sep-2026
_P2 = re.compile(r"(?:ended|ending)\s+(?:on\s+)?([A-Za-z]{3,9})[\s.]+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", re.I)                  # September 30, 2026 / Jun 30, 2026
_P3 = re.compile(r"(?:ended|ending)\s+(?:on\s+)?(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", re.I)                                          # 30/09/2026


def period_in_title(title: str) -> Optional[date]:
    """The quarter-end an exchange filing says its results are for ('... for the period ended Jun 30, 2026'), or None."""
    t = " ".join(str(title or "").split())
    try:
        m = _P1.search(t)
        if m and m.group(2)[:3].lower() in MONTHS:
            return snap_quarter_end(date(int(m.group(3)), MONTHS.index(m.group(2)[:3].lower()) + 1, int(m.group(1))))
        m = _P2.search(t)
        if m and m.group(1)[:3].lower() in MONTHS:
            return snap_quarter_end(date(int(m.group(3)), MONTHS.index(m.group(1)[:3].lower()) + 1, int(m.group(2))))
        m = _P3.search(t)
        if m:
            return snap_quarter_end(date(int(m.group(3)), int(m.group(2)), int(m.group(1))))
    except ValueError:
        return None
    return None


# ------------------------------------------------------------------ declarations (when)
@dataclass
class Decl:
    date: date
    confirmed: bool            # an exchange filing exists (not just a scheduled board meeting)
    company: Optional[str] = None


def is_declaration(source: Optional[str], category: Optional[str], title: Optional[str]) -> bool:
    """Exchange filings count only when they are the results themselves: not a meeting notice, a press release or a reply to a query."""
    if source != FILING_SOURCE:
        return False
    low = f"{title or ''}".lower()
    cat = " ".join((category or "").lower().split())
    if INTEGRATED_FINANCIAL.match(cat):   # NSE's own results format since 2025: the filing is the results, whatever its title says
        return "clarification" not in low and "intimation" not in low
    return cat in FILING_CATEGORIES and "result" in low and "clarification" not in low and "intimation" not in low


def assign(rows: List[dict]) -> Dict[str, Dict[str, Decl]]:
    """feed rows -> {quarter key: {symbol: Decl}}. A confirmed filing beats a scheduled date; the earliest date of the kind wins."""
    best: Dict[Tuple[str, str], Decl] = {}
    for r in rows:
        sym, when = (r.get("symbol") or "").strip().upper(), r.get("item_date")
        if not sym or not isinstance(when, date):
            continue
        confirmed = is_declaration(r.get("source"), r.get("category"), r.get("title"))
        if r.get("source") == FILING_SOURCE and not confirmed:
            continue   # a notice that a board meeting will happen carries the notice's date, not the meeting's
        period = period_in_title(r.get("title")) if confirmed else None
        e = period if period and period < when and (when - period).days <= 400 else quarter_end_before(when)
        k = (quarter_key(e), sym)
        cur = best.get(k)
        new = Decl(when, confirmed, r.get("company"))
        if cur is None or (new.confirmed, -new.date.toordinal()) > (cur.confirmed, -cur.date.toordinal()):
            best[k] = new
    out: Dict[str, Dict[str, Decl]] = {}
    for (qk, sym), d in best.items():
        out.setdefault(qk, {})[sym] = d
    return out


# ------------------------------------------------------------------ rows (what)
def _f(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def _r(v: Optional[float], n: int = 2) -> Optional[float]:
    return None if v is None else round(v, n)


def ymd_to_date(v: Optional[float]) -> Optional[date]:
    if v is None:
        return None
    n = int(v)
    try:
        return date(n // 10000, n // 100 % 100, n % 100)
    except ValueError:
        return None


def status_of(decl_date: date, today: date, has_numbers: bool, loaded_end: Optional[date], e: date) -> str:
    """declared: figures for THIS quarter are in. awaiting: the date has passed but our figures are older. due: still to come.
    missing: our figures have moved on to a later quarter and this one was not kept."""
    if has_numbers:
        return "declared"
    if loaded_end is not None and loaded_end > e + timedelta(days=10):
        return "missing"
    return "awaiting" if decl_date <= today else "due"


def build_row(sym: str, decl: Decl, base: dict, m: Dict[str, Optional[float]], e: date, today: date, cap: Optional[str], indices: List[str], opg: Optional[Dict[str, Any]] = None, light: Optional[dict] = None) -> dict:
    """One row. `m` holds the q_* figures ALREADY checked to belong to quarter `e`; an empty/None-filled `m` means no figures.
    `light` describes the light table's part in this row: {"used": the figures come from quarter_light, "basis": its statement basis, "asked": the provider
    was asked and has no figures for this quarter yet}. A row's figures come from ONE source."""
    rev, np_, op = m.get("q_revenue"), m.get("q_net_profit"), m.get("q_operating_profit")
    has_numbers = rev is not None or np_ is not None
    ry, py = m.get("q_sales_yoy"), m.get("q_profit_yoy")
    npm = m.get("q_npm")
    npm_change = None   # net margin now against a year ago, worked out from the two growth rates (exact: prior profit / prior revenue)
    if has_numbers and npm is not None and ry is not None and py is not None and 1 + py / 100 != 0:
        npm_change = npm - npm * (1 + ry / 100) / (1 + py / 100)
    gap = abs(ry - py) if ry is not None and py is not None else None
    loaded_end = ymd_to_date(base.get("q_period_end"))
    status = status_of(decl.date, today, has_numbers, loaded_end, e)
    row = {
        "date": decl.date.isoformat(), "symbol": sym, "name": base.get("name") or decl.company or sym, "sector": base.get("sector"), "marketCap": _r(_f(base.get("market_cap")), 0),
        "cap": cap, "indices": indices, "confirmed": decl.confirmed, "periodEnd": e.isoformat(),
        "loadedPeriodEnd": loaded_end.isoformat() if loaded_end else None, "status": status, "awaiting": status == "awaiting",
        "hasNumbers": has_numbers, "locked": False,
        "revenue": _r(rev), "revenueYoY": _r(ry, 1), "revenueQoQ": _r(m.get("q_sales_qoq"), 1), "operatingProfit": _r(op), "opYoY": None, "opQoQ": None, "opYoYWhy": None, "opQoQWhy": None, "opm": _r(m.get("q_opm"), 1),
        "netProfit": _r(np_), "profitYoY": _r(py, 1), "profitQoQ": _r(m.get("q_profit_qoq"), 1), "npm": _r(npm, 1), "npmChange": _r(npm_change, 1),
        "eps": _r(m.get("q_eps")), "gap": _r(gap, 1), "flagged": bool(gap is not None and gap >= GAP_FLAG), "loss": bool(np_ is not None and np_ < 0),
        "source": "light" if has_numbers and (light or {}).get("used") else ("full" if has_numbers else None), "basis": (light or {}).get("basis") if has_numbers and (light or {}).get("used") else None,
        # task #923: after FinEdge's feed ended (finedge_end.py) the provider will not publish these figures: "ended", never "provider"
        "awaitingWhy": (("ended" if provider_end.ended(today) else "provider") if (light or {}).get("asked") or provider_end.ended(today) else "ours")
                       if status == "awaiting" else None,
        "awaitingStage": ("recent" if decl.date >= today else "late") if status == "awaiting" else None,
        "lastCheckedAt": (light or {}).get("checkedAt") if status == "awaiting" else None,
        "providerLatest": (light or {}).get("providerLatest") if status == "awaiting" else None,
    }
    if has_numbers and rev is None and m.get("q_total_only") is not None:   # task #944: only the total income is known
        row.update(totalIncome=_r(m["q_total_only"]), revenueNote=total_only_text({"totalIncome": m["q_total_only"]}), ratiosWhy=TOTAL_ONLY_RATIOS, revenueRule=TOTAL_ONLY)
    if has_numbers and (no_ratio(rev) or m.get("q_no_sales")):   # task #789: revenue shown as reported; its growth, the margins and what they feed are not meaningful
        row.update(revenueYoY=None, revenueQoQ=None, opm=None, npm=None, npmChange=None, gap=None, flagged=False,
                   **dict(zip(("revenueNote", "ratiosWhy"), ratios_why(rev, m.get("q_no_sales")))))
    if has_numbers:
        g = opg if opg is not None else {}
        if op is None:
            g = {"opYoYWhy": "no_data", "opQoQWhy": "no_data"}
        row.update({"opYoY": _r(g.get("opYoY"), 1), "opQoQ": _r(g.get("opQoQ"), 1),
                    "opYoYWhy": OP_WHY.get(g.get("opYoYWhy") or ("" if g.get("opYoY") is not None else "no_prior")), "opQoQWhy": OP_WHY.get(g.get("opQoQWhy") or ("" if g.get("opQoQ") is not None else "no_prior"))})
    if not has_numbers:
        row.update({k: None for k in FIGURES})
        row["flagged"] = row["loss"] = False
    return row


# ------------------------------------------------------------------ operating profit growth
# Operating profit is the quarterly `operating_profit` row of the stored statements: the same line (and the same definition, see
# normalize/statements.py _operating_profit) the screener's q_operating_profit and the stock page use. Growth follows the screener's rule
# (_growth): undefined when the base period was zero or a loss, never guessed. The earlier quarter must really be a year / a quarter before.
OP_WHY = {"loss_base": "The earlier quarter's operating profit was zero or a loss, so a percentage change is not meaningful.",
          "no_prior": "The earlier quarter is not in the stored statements.", "no_data": "Operating profit is not reported for this company.",
          "mismatch": "Withheld: the stored operating profit does not match the statement for this quarter."}
_ops: Dict[Tuple[str, str], Tuple[Any, Optional[dict]]] = {}     # (symbol, statement) -> (snapshot generated_at, {"ends": [...], "op": [...]})


def _growth(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return None if a is None or b is None or b <= 0 else (a - b) / b * 100


def op_growth(ends: List[Any], ops: List[Any], e: date, stored_op: Optional[float] = None, tolerance_days: int = 10) -> Dict[str, Any]:
    """Operating profit growth for the quarter ending `e` from a company's quarterly statement rows. Returns opYoY / opQoQ (percent or None)
    and opYoYWhy / opQoQWhy (a key of OP_WHY when the figure is missing). `stored_op` (the screener's q_operating_profit) must agree with the statement."""
    dates: List[Optional[date]] = []
    for x in ends:
        try:
            dates.append(date.fromisoformat(str(x)[:10]) if x else None)
        except ValueError:
            dates.append(None)
    best: Optional[Tuple[int, int]] = None
    for j, d in enumerate(dates):
        if d is not None and abs((d - e).days) <= tolerance_days and (best is None or abs((d - e).days) < best[0]):
            best = (abs((d - e).days), j)
    vals = [_f(v) for v in ops]
    if best is None or best[1] >= len(vals) or vals[best[1]] is None:
        return {"opYoY": None, "opQoQ": None, "opYoYWhy": "no_data", "opQoQWhy": "no_data"}
    i = best[1]
    cur = vals[i]
    if stored_op is not None and abs(stored_op - cur) > 0.01 + 0.005 * abs(cur):
        return {"opYoY": None, "opQoQ": None, "opYoYWhy": "mismatch", "opQoQWhy": "mismatch"}

    def one(back: int, lo: int, hi: int) -> Tuple[Optional[float], Optional[str]]:
        j = i - back
        if j < 0 or j >= len(vals) or vals[j] is None or dates[j] is None or dates[i] is None or not lo <= (dates[i] - dates[j]).days <= hi:   # type: ignore[operator]
            return None, "no_prior"
        g = _growth(cur, vals[j])
        return (None, "loss_base") if g is None else (g, None)
    yoy, yw = one(4, 350, 380)
    qoq, qw = one(1, 80, 105)
    return {"opYoY": yoy, "opQoQ": qoq, "opYoYWhy": yw, "opQoQWhy": qw}


async def _op_histories(conn, pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], Optional[dict]]:
    """Quarterly period ends and operating profit per (symbol, statement), read from the stored statements as small JSON slices.
    Cached per snapshot version, so a rebuild only re-reads companies whose report was refreshed."""
    if not pairs:
        return {}
    stamps = {(r["symbol"], r["statement"]): r["generated_at"] for r in await conn.fetch(
        "SELECT symbol, statement, generated_at FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[])", sorted({s for s, _ in pairs}))}
    stale = [k for k in pairs if k in stamps and (k not in _ops or _ops[k][0] != stamps[k])]
    if stale:
        for r in await conn.fetch(
                "SELECT symbol, statement, body::jsonb #> '{quarterly,pl}' AS q FROM snapshots "
                "WHERE section = 'financials' AND symbol = ANY($1::text[])", sorted({s for s, _ in stale})):
            k = (r["symbol"], r["statement"])
            if k not in stale:
                continue
            try:
                # task #907: the whole quarterly table is read so a quarter copying an earlier one is blanked before any growth is worked out
                q = guard_quarterly_pl((json.loads(r["q"]) if isinstance(r["q"], str) else r["q"]) or {})
                ends, op = q.get("periodEnds"), (q.get("rows") or {}).get("operating_profit")
                _ops[k] = (stamps[k], {"ends": ends, "op": op} if isinstance(ends, list) and isinstance(op, list) else None)
            except (ValueError, TypeError):
                _ops[k] = (stamps[k], None)
    return {k: (_ops[k][1] if k in _ops else None) for k in pairs}


@dataclass
class Entry:
    quarter: Dict[str, Any]
    rows: List[dict]
    sectors: List[Tuple[str, int]]
    loaded: float = field(default_factory=time.time)
    ttl: int = TTL_LATEST
    sig: Optional[Dict[str, Any]] = None   # what _probe said before the rows were read: the same again means nothing to rebuild
    by_date: Optional[Tuple[Any, int, Dict[str, List[dict]]]] = field(default=None, repr=False, compare=False)   # rows_by_date()'s index (task #728)


def rows_by_date(entry: "Entry") -> Dict[str, List[dict]]:
    """A quarter's rows by their date, in the rows' own order (task #728). Worked out once per Entry (its rows never change after the build; a list that
    was replaced or grew is indexed again), so a calendar request no longer scans every row of the quarter once per day (about 90 x 5,000 steps)."""
    idx = entry.by_date
    if idx is None or idx[0] is not entry.rows or idx[1] != len(entry.rows):
        by: Dict[str, List[dict]] = {}
        for r in entry.rows:
            by.setdefault(r["date"], []).append(r)
        entry.by_date = idx = (entry.rows, len(entry.rows), by)
    return idx[2]


async def _probe(store, today: date) -> Dict[str, Any]:
    """A few bytes that say whether anything a quarter's rows are built from has changed (and which day it is: a result date turns from due to declared at midnight)."""
    async with store.pool.acquire() as conn:
        return {"day": today.isoformat(), **dict(await conn.fetchrow(PROBE_SQL))}


async def _declarations(store) -> Dict[str, Dict[str, Decl]]:
    """Read from the feed (about 3 MB) only when the feed changed; otherwise the copy in Redis."""
    p = await _probe(store, today_ist())
    sig = [p["day"], p["fn"], p["fid"]]
    try:
        raw = await store.redis.get(DECL_KEY)
        got = jsonx.loads(zlib.decompress(raw)) if raw else None
        if got and got["sig"] == sig:
            return {qk: {sym: Decl(date.fromisoformat(d[0]), d[1], d[2]) for sym, d in by.items()} for qk, by in got["decls"].items()}
    except Exception:   # nosec B110 - an unreadable copy is read again from the feed
        pass
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT symbol, company, item_date, source, category, title FROM feed_items "
                                "WHERE kind = 'result' AND symbol IS NOT NULL AND item_date >= current_date - 430 ORDER BY item_date DESC, id DESC LIMIT 60000")   # newest first: if the cap is ever hit, the oldest rows are the ones left out
    out = assign([dict(r) for r in rows])
    try:
        packed = {qk: {sym: [d.date.isoformat(), d.confirmed, d.company] for sym, d in by.items()} for qk, by in out.items()}
        await store.redis.set(DECL_KEY, zlib.compress(jsonx.dumps({"sig": sig, "decls": packed}), 6), ex=86400)
    except Exception:   # nosec B110 - Redis down: the rows just read are used
        pass
    return out


async def _build(store, e: date, decls: Dict[str, Decl], today: date) -> Entry:
    symbols = sorted(decls)
    keys = ", ".join(f"s.metrics->>'{k}' AS {k}" for k in METRIC_KEYS)   # fixed names from the list above, never user input
    async with store.pool.acquire() as conn:
        base: Dict[str, dict] = {r["symbol"]: dict(r) for r in await conn.fetch("SELECT symbol, name, sector FROM companies WHERE symbol = ANY($1::text[])", symbols)}
        scored = await conn.fetch(
            "SELECT DISTINCT ON (s.symbol) s.symbol, s.statement, s.name AS sname, COALESCE(s.macro_sector, s.sector) AS ssector, s.market_cap::float8 AS market_cap, " + keys +  # nosec B608
            " FROM scores s WHERE s.model = 'v1' AND s.symbol = ANY($1::text[]) ORDER BY s.symbol, (s.statement = 'consolidated') DESC, s.updated_at DESC", symbols)
        members: Dict[str, List[str]] = {}
        for r in await conn.fetch("SELECT symbol, index_code FROM index_members WHERE symbol = ANY($1::text[]) AND index_code = ANY($2::text[])", symbols, list(INDEX_FLAGS)):
            members.setdefault(r["symbol"], []).append(r["index_code"])
        metrics: Dict[str, Dict[str, Optional[float]]] = {}
        need: List[Tuple[str, str]] = []
        lo, hi = e - timedelta(days=10), e + timedelta(days=10)
        for r in scored:
            sym = r["symbol"]
            b = base.setdefault(sym, {"symbol": sym})
            b["name"] = b.get("name") or r["sname"]
            b["sector"] = r["ssector"] or b.get("sector")
            b["market_cap"] = r["market_cap"]
            m = {k: _f(r[k]) for k in METRIC_KEYS}
            qpe = ymd_to_date(m["q_period_end"])
            b["q_period_end"] = m["q_period_end"]
            if qpe is not None and lo <= qpe <= hi:
                metrics[sym] = m                                   # the stored figures are for this very quarter
            elif qpe is not None and qpe < lo:
                metrics[sym] = {}                                  # older than this quarter: not reported (to us) yet, show the date alone
            else:
                need.append((sym, r["statement"]))                 # no stored quarter-end (older row) or a later one: read this quarter from the statements
        hist = await _op_histories(conn, [(r["symbol"], r["statement"]) for r in scored])
        if need:
            wanted = set(need)
            for r in await conn.fetch("SELECT symbol, statement, body FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[])", [s for s, _ in need]):
                if (r["symbol"], r["statement"]) not in wanted:
                    continue
                try:
                    qpl = guard_quarterly_pl(((json.loads(r["body"]).get("quarterly") or {}).get("pl")) or {})   # task #907
                    ends = [x for x in (qpl.get("periodEnds") or []) if x]
                    blk = quarter_block(qpl, e)
                    metrics[r["symbol"]] = {k: _f(v) for k, v in blk.items()}
                    if ends:   # which quarter we do hold: the one asked for, else the newest (so a row can say "figures are for Jun 2026")
                        base[r["symbol"]]["q_period_end"] = blk.get("q_period_end") or quarter_block(qpl).get("q_period_end")
                except (ValueError, TypeError, AttributeError):
                    continue
        light_rows = await conn.fetch("SELECT symbol, statement, filled, period_end, provider_latest, checked_at, " + ", ".join(LIGHT_COLS) + ", op_yoy, op_qoq, op_yoy_why, op_qoq_why"  # nosec B608 - fixed names
                                      " FROM quarter_light WHERE quarter = $1 AND symbol = ANY($2::text[])", quarter_key(e), symbols)
    # Companies the site does not hold in full: their figures come from the light table (one provider call, see results_light.py). A row takes its
    # figures from ONE source: the full report when it already holds this quarter, else the light row. The two are never mixed.
    used_light: Dict[str, dict] = {}
    asked: Dict[str, dict] = {}
    for r in light_rows:
        sym, held = r["symbol"], metrics.get(r["symbol"]) or {}
        if held.get("q_revenue") is not None or held.get("q_net_profit") is not None:
            continue
        if r["filled"] and r["period_end"] is not None and lo <= r["period_end"] <= hi:
            pe = float(r["period_end"].year * 10000 + r["period_end"].month * 100 + r["period_end"].day)
            metrics[sym] = {**{q: _f(r[c]) for c, q in LIGHT_COLS.items()}, "q_period_end": pe}
            used_light[sym] = {"basis": r["statement"], "opg": {"opYoY": r["op_yoy"], "opQoQ": r["op_qoq"], "opYoYWhy": r["op_yoy_why"], "opQoQWhy": r["op_qoq_why"]}}
            base.setdefault(sym, {"symbol": sym})["q_period_end"] = pe
        elif not r["filled"] and (r["provider_latest"] is None or r["provider_latest"] <= hi):
            asked[sym] = {"checkedAt": r["checked_at"].astimezone(timezone.utc).isoformat(timespec="seconds") if r["checked_at"] else None,
                          "providerLatest": r["provider_latest"].isoformat() if r["provider_latest"] else None}   # we asked the provider and it has no figures for this quarter yet
    table = None
    try:
        table = await get_table(store)
        cap_of = lambda s: table.cap[table.pos[s]] if s in table.pos else None   # noqa: E731
    except Exception:
        log.warning("size bands unavailable for the results page")
        cap_of = lambda s: None   # noqa: E731
    stmt_of = {r["symbol"]: r["statement"] for r in scored}
    ath_of: Dict[str, Tuple[float, Any]] = {}
    try:
        async with store.pool.acquire() as conn:   # one indexed read: the stored all-time highs (never a scan of the price arrays)
            ath_of = {r["symbol"]: (float(r["ath"]), r["ath_date"]) for r in await conn.fetch(
                "SELECT symbol, ath, ath_date FROM price_history_long WHERE ath > 0 AND symbol = ANY($1::text[])", symbols)}
    except asyncpg.PostgresError:   # the migration that adds the column has not run: no all-time highs, everything else works
        log.warning("all-time highs unavailable for the results page")

    def quote_of(s: str) -> dict:
        i = table.pos.get(s) if table is not None else None
        col = (lambda k: _f(table.cols[k][i])) if i is not None else (lambda k: None)   # noqa: E731
        return price_position(col("price"), col("high_52w"), col("low_52w"), *(ath_of.get(s) or (None, None)))

    def growth(s: str) -> Optional[Dict[str, Any]]:
        if s in used_light:
            return used_light[s]["opg"]
        m, h = metrics.get(s) or {}, hist.get((s, stmt_of.get(s, "")))
        if not h or (m.get("q_revenue") is None and m.get("q_net_profit") is None):
            return None
        return op_growth(h["ends"], h["op"], e, m.get("q_operating_profit"))
    rows = [{**build_row(s, d, base.get(s, {"symbol": s}), metrics.get(s, {}), e, today, cap_of(s), sorted(members.get(s, [])), growth(s),
                         {"used": s in used_light, "basis": (used_light.get(s) or {}).get("basis"), "asked": s in asked, **asked.get(s, {})}), **quote_of(s)} for s, d in decls.items()]
    try:   # NSE's levels of these companies (task #192, finlit/taxonomy.py): a company missing from NSE's quote-page list is still placed by its stored classification
        classes = await store.classifications([r["symbol"] for r in rows])
    except Exception:   # nosec B110 - the rows' own field is placed by the same rules instead
        classes = {}
    for r in rows:   # task #710 (live bug C2): the clean list of 12 NSE macro sectors, before the verdicts read the sector
        r["sector"] = clean_sector(r.get("sector"), classes.get(str(r["symbol"]).upper()))
    add_verdicts(rows, classes)   # each company against the typical company of its NSE industry this quarter (final pages pack, boards 10 and 11)
    for r in rows:
        r["notJudgedWhy"] = not_judged_why(r)
    counts: Dict[str, int] = {}
    for r in rows:
        if r["sector"]:
            counts[r["sector"]] = counts.get(r["sector"], 0) + 1
    return Entry(quarter_info(e), rows, sorted(counts.items()), ttl=TTL_LATEST if e >= quarter_end_before(today) else TTL_OLD)


# ------------------------------------------------------------------ cache (stale-while-revalidate, like the screener table)
_decl: Optional[Tuple[float, Dict[str, Dict[str, Decl]]]] = None
_entries: "OrderedDict[str, Entry]" = OrderedDict()   # the least recently used quarter first (see _keep)
_tasks: Dict[str, asyncio.Task] = {}


async def candidates(store, today: Optional[date] = None, max_age_days: int = 4, with_dates: bool = False, refresh: bool = True) -> List:
    """Companies that have declared quarterly results (a filing, or a board-meeting date that has passed) within the last `max_age_days`
    and whose stored report is still on an older quarter: biggest first (moved here from worker.results_candidates, 24 Dec 2026, so the
    supervisor's work probe reads the job's own rule). Only companies the site keeps in full (the top INGEST_LIMIT
    set, or any with a stored report) are returned. With `with_dates`, (symbol, declaration date) pairs."""
    today = today or today_ist()
    decls = await get_declarations(store, force=refresh)     # refresh=False (the supervisor's probe): the DECL_TTL copy, refreshed in the background
    recent: Dict[str, date] = {}
    for qk, by_sym in decls.items():
        for sym, d in by_sym.items():
            if d.date <= today and (today - d.date).days <= max_age_days:
                recent[sym] = max(d.date, recent.get(sym, d.date))
    if not recent:
        return []
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            f"WITH ranked AS ({store.RANKED}) "  # nosec B608 - fixed SQL
            "SELECT x.symbol, r.rn, (SELECT s.metrics->>'q_period_end' FROM scores s WHERE s.symbol = x.symbol AND s.model = 'v1' ORDER BY (s.statement = 'consolidated') DESC, s.updated_at DESC LIMIT 1) AS qpe, "
            "EXISTS (SELECT 1 FROM snapshots n WHERE n.symbol = x.symbol) AS held "
            "FROM unnest($1::text[]) AS x(symbol) LEFT JOIN ranked r ON r.symbol = x.symbol", sorted(recent))
    out = []
    for r in rows:
        d = recent[r["symbol"]]
        e = quarter_end_before(d)
        try:
            have = ymd_to_date(float(r["qpe"])) if r["qpe"] else None
        except ValueError:
            have = None
        if have is not None and have >= e - timedelta(days=10):
            continue                                  # the stored report already holds this quarter
        rn = int(r["rn"]) if r["rn"] is not None else 10 ** 9
        if r["held"] or rn <= (int(os.getenv("INGEST_LIMIT") or 0) or 100000):
            out.append((rn, r["symbol"]))
    return [(sym, recent[sym]) if with_dates else sym for _, sym in sorted(out)]


async def waiting(store) -> bool:
    """24 Dec 2026 (for the supervisor, Job.work_probe "results-waiting"; C2's definition): a declared result waiting to be read right now: a
    candidate (candidates, with the cached declarations) not under the results job's own "asked recently" lock (results:try:{symbol}). Exactly
    len(todo) > 0 at the top of worker.refresh_results. A store that cannot be read raises (the probe then says "unknown")."""
    syms = await candidates(store, refresh=False)
    if not syms:
        return False
    redis = store.redis
    try:
        pipe = redis.pipeline()
        for sym in syms:
            pipe.exists(f"results:try:{sym}")
        locked = await pipe.execute()
    except AttributeError:      # a client without pipelines: one call each
        locked = [await redis.exists(f"results:try:{sym}") for sym in syms]
    return any(not x for x in locked)


def quarters_kept() -> int:
    """RESULTS_QUARTERS_KEPT (default 6, never below the 2 pinned quarters)."""
    try:
        return max(2, int(os.environ.get("RESULTS_QUARTERS_KEPT", "6")))
    except ValueError:
        return 6


QUARTERS_KEPT = quarters_kept()


def _keep(qkey: str, entry: Optional[Entry] = None) -> None:
    """22 Dec 2026 (memory headroom): one Entry per quarter a visitor opens holds the whole market's rows for it, and they used to stay for the life
    of the website process (only a reset cleared them). Now `qkey` becomes the most recently used and, past QUARTERS_KEPT, the least recently used
    quarter goes, except the two latest quarters kept (what the pages ask most). One let go is built again when asked (get_entry).
    Tested: tests/test_results_quarters_lru.py."""
    if entry is not None:
        _entries[qkey] = entry
    if qkey in _entries:
        _entries.move_to_end(qkey)
    if len(_entries) <= QUARTERS_KEPT:
        return
    pinned = set(sorted(_entries, key=lambda k: parse_quarter(k) or date.min, reverse=True)[:2])
    for k in list(_entries):
        if len(_entries) <= QUARTERS_KEPT:
            break
        if k not in pinned:
            del _entries[k]
_dlock, _elock = asyncio.Lock(), asyncio.Lock()   # two locks: building a quarter reads the declarations, which may need their own lock


def reset() -> None:
    global _decl
    _decl = None
    _entries.clear()
    _tasks.clear()
    _ops.clear()


async def get_declarations(store, force: bool = False) -> Dict[str, Dict[str, Decl]]:
    global _decl
    if _decl and not force:
        if time.time() - _decl[0] >= DECL_TTL and "decl" not in _tasks:
            _tasks["decl"] = asyncio.create_task(_refresh_decl(store))
        return _decl[1]
    async with _dlock:
        if _decl is None or force:
            _decl = (time.time(), await _declarations(store))
    return _decl[1]


async def _refresh_decl(store) -> None:
    global _decl
    try:
        _decl = (time.time(), await _declarations(store))
    except Exception:
        log.exception("results declarations not refreshed")
    finally:
        _tasks.pop("decl", None)


def today_ist() -> date:
    return datetime.now(IST).date()


def _ttl(e: Entry) -> int:
    from .screener.data import in_market_hours
    return max(e.ttl, MARKET_TTL) if in_market_hours() else e.ttl


async def _built(store, qkey: str, force: bool = False) -> Entry:
    sig = await _probe(store, today_ist())   # before the rows: a change made while they are read shows up in the next probe
    decls = (await get_declarations(store, force)).get(qkey, {})
    entry = await _build(store, parse_quarter(qkey), decls, today_ist())   # type: ignore[arg-type]
    entry.sig = sig
    return entry


async def get_entry(store, qkey: str, force: bool = False) -> Entry:
    e = parse_quarter(qkey)
    assert e is not None
    cur = _entries.get(qkey)
    if cur and not force:
        _keep(qkey)
        if time.time() - cur.loaded >= _ttl(cur) and qkey not in _tasks:
            _tasks[qkey] = asyncio.create_task(_refresh_entry(store, qkey))
        return cur
    async with _elock:
        cur = _entries.get(qkey)
        if cur is None or force:
            cur = await _built(store, qkey, force)
        _keep(qkey, cur)
    return cur


async def _refresh_entry(store, qkey: str) -> None:
    try:
        cur = _entries.get(qkey)
        if cur is not None and cur.sig is not None and cur.sig == await _probe(store, today_ist()):
            cur.loaded = time.time()   # nothing it is built from has changed: as current as a rebuild would be
        elif cur is not None:              # a quarter let go meanwhile is not brought back by its refresh (the next request builds it)
            _entries[qkey] = await _built(store, qkey)
            _keep(qkey)
    except Exception:
        log.exception("results for %s not refreshed", qkey)
    finally:
        _tasks.pop(qkey, None)


def list_quarters(decls: Dict[str, Dict[str, Decl]], today: date) -> List[Dict[str, Any]]:
    out = []
    for qk, by_sym in decls.items():
        e = parse_quarter(qk)
        if e is None:
            continue
        done = sum(1 for d in by_sym.values() if d.date <= today)
        out.append({**quarter_info(e), "total": len(by_sym), "declared": done, "due": len(by_sym) - done})
    return sorted(out, key=lambda q: q["key"], reverse=True)


def default_quarter(quarters: List[Dict[str, Any]], today: date) -> Optional[str]:
    """The latest quarter that has at least one company declared; else the latest quarter listed."""
    for q in quarters:
        if q["declared"] > 0:
            return q["key"]
    return quarters[0]["key"] if quarters else None


# ------------------------------------------------------------------ filtering, summary
def summarize(rows: List[dict], today: date) -> Dict[str, Any]:
    declared = [r for r in rows if r["status"] != "due"]   # figures in, or the date has passed
    withnum = [r for r in rows if r["hasNumbers"]]
    ry = [r["revenueYoY"] for r in withnum if r["revenueYoY"] is not None]
    py = [r["profitYoY"] for r in withnum if r["profitYoY"] is not None]
    mc = [r["npmChange"] for r in withnum if r["npmChange"] is not None]
    med = lambda xs: round(median(xs), 1) if xs else None   # noqa: E731
    share = lambda xs, ok: round(sum(1 for x in xs if ok(x)) / len(xs) * 100, 1) if xs else None   # noqa: E731
    return {"companies": len(rows), "declared": len(declared), "due": sum(1 for r in rows if r["status"] == "due"), "awaiting": sum(1 for r in rows if r["status"] == "awaiting"),
            "awaitingProvider": sum(1 for r in rows if r.get("awaitingWhy") == "provider"), "awaitingOurs": sum(1 for r in rows if r.get("awaitingWhy") == "ours"),
            "withNumbers": len(withnum), "medianRevenueYoY": med(ry), "medianProfitYoY": med(py), "profitUpShare": share(py, lambda x: x > 0), "marginUpShare": share(mc, lambda x: x > 0),
            "flagged": sum(1 for r in withnum if r["flagged"]), "nRevenue": len(ry), "nProfit": len(py), "nMargin": len(mc),
            "verdicts": verdict_counts(withnum), "beatShare": share([r["verdict"] for r in withnum if r.get("verdict")], lambda v: v in ("Strong", "Good"))}


OPEN_FIGURES = ("revenue",)   # task #660 (27 Dec 2026, B8): the one figure every visitor and Free member sees; every other stays with the paid plans


def figures_first(rows: List[dict]) -> List[dict]:
    """Task #660 (27 Dec 2026, B8): visitors and Free members opened the list on rows of dashes (figures not out yet, meetings still due). The companies
    whose figures are in come first, each part in the order it already had."""
    return [r for r in rows if r["hasNumbers"]] + [r for r in rows if not r["hasNumbers"]]


def strip_figures(r: dict) -> dict:
    out = dict(r)
    for k in FIGURES + PRICE_FIELDS:
        if k not in OPEN_FIGURES:
            out[k] = None
    out["flagged"] = out["loss"] = False
    out["locked"] = r["hasNumbers"]
    return out


def select(rows: List[dict], *, q: str = "", sector: str = "", industry: str = "", cap: str = "", index: str = "", symbols: Optional[set] = None, flagged: bool = False, status: str = "",
           sort: str = "date", desc: bool = True, today: str = "9999-12-31", date_from: str = "", date_to: str = "") -> List[dict]:
    out = rows
    if date_from or date_to:   # the announcement date, as ISO text (which sorts like a date)
        out = [r for r in out if (not date_from or r["date"] >= date_from) and (not date_to or r["date"] <= date_to)]
    if q.strip():
        t = q.strip().lower()
        out = [r for r in out if t in r["symbol"].lower() or t in (r["name"] or "").lower()]
    if sector:
        out = [r for r in out if r["sector"] == sector]
    if industry:   # the Sector Pulse group the verdicts compare with (finlit/result_verdicts.py)
        out = [r for r in out if r.get("industry") == industry]
    if cap:
        out = [r for r in out if r["cap"] == cap]
    if index:
        out = [r for r in out if index in r["indices"]]
    if symbols is not None:
        out = [r for r in out if r["symbol"] in symbols]
    if status == "upcoming":   # the announced date is still to come, figures in or not: what the calendar shows as due (task #193)
        out = [r for r in out if r["date"] > today]
    elif status:
        out = [r for r in out if r["status"] == status]
    if flagged:
        out = [r for r in out if r["flagged"]]
    mcap = lambda r: r["marketCap"] if r["marketCap"] is not None else -1.0   # noqa: E731
    if sort == "date":
        # Declared companies first, newest declaration first, the biggest company first within a day (ties: symbol, so the order never wobbles).
        # Dates still to come are listed after them, soonest first: "most recently declared first" must not start with next month's schedule.
        done = [r for r in out if r["date"] <= today]
        coming = sorted((r for r in out if r["date"] > today), key=lambda r: (r["date"], -mcap(r), r["symbol"]))
        done = sorted(done, key=lambda r: (r["date"], mcap(r), r["symbol"]), reverse=True) if desc else sorted(done, key=lambda r: (r["date"], -mcap(r), r["symbol"]))
        return done + coming
    if sort == "marketCap":
        return sorted(out, key=lambda r: (mcap(r), r["date"]), reverse=desc)
    if sort in TEXT_SORTS:
        f = TEXT_SORTS[sort]
        return sorted(out, key=lambda r: (str(r.get(f) or "").upper(), r["date"]), reverse=desc)
    key = NUMERIC_SORTS[sort]
    if key == "verdictRank":
        out = [{**r, "verdictRank": VERDICT_RANK.get(r.get("verdict") or "")} for r in out]
    # Task #710 (pack 04 §4): no figure, "figures not out yet", n.m. margins and growth beyond +-999% always last, in either direction; ties: the larger
    # market value first (then the symbol, so the order never wobbles).
    known = [r for r in out if not sorts_last(key, r.get(key))]
    rest = [r for r in out if sorts_last(key, r.get(key))]
    known = sorted(known, key=lambda r: (-mcap(r), r["symbol"]))
    known = sorted(known, key=lambda r: r[key], reverse=desc)   # stable: equal figures keep the market-value order
    return known + sorted(rest, key=lambda r: (-mcap(r), r["symbol"]))


# ------------------------------------------------------------------ growth filters (QoQ / YoY thresholds)
# metric -> (row field for the quarter-on-quarter growth, row field for the year-on-year growth). The filter reads the SAME rounded figures the table shows.
GROWTH_FIELDS = {"revenue": ("revenueQoQ", "revenueYoY"), "operatingProfit": ("opQoQ", "opYoY"), "netProfit": ("profitQoQ", "profitYoY")}
GROWTH_OPS = {">=": ">=", ">": ">", "<=": "<=", "<": "<", "ge": ">=", "gt": ">", "le": "<=", "lt": "<"}
_NUM_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)$")
MAX_GROWTH = 1_000_000.0


PERIODS = ("qoq", "yoy")
# The six cells of the filter grid (rows Revenue, Operating profit, Net profit; columns QoQ, YoY): cell key -> (metric, period). Query names are <cell>Op and <cell>Value.
GROWTH_CELLS = {"revQoQ": ("revenue", "qoq"), "revYoY": ("revenue", "yoy"), "opQoQ": ("operatingProfit", "qoq"), "opYoY": ("operatingProfit", "yoy"),
                "npQoQ": ("netProfit", "qoq"), "npYoY": ("netProfit", "yoy")}
METRIC_WORDS = {"revenue": "revenue", "operatingProfit": "operating profit", "netProfit": "net profit"}


@dataclass(frozen=True)
class GrowthCond:
    metric: str
    period: str   # "qoq" or "yoy"
    op: str
    value: float


@dataclass(frozen=True)
class GrowthSpec:
    conds: Tuple[GrowthCond, ...] = ()
    join: str = "and"   # "and" = every filled condition must hold, "or" = at least one

    @property
    def active(self) -> bool:
        return bool(self.conds)


def _cond(label: str, metric: str, period: str, op: str, value: str) -> Optional[GrowthCond]:
    """One condition from its query values. Empty value = off (metric and operator are still checked). Anything else wrong is a 400."""
    metric, op, value = (metric or "").strip(), (op or "").strip(), (value or "").strip()
    if metric and metric not in GROWTH_FIELDS:
        raise fail(400, "bad_request", f"The {label} metric must be one of revenue, operatingProfit or netProfit.")
    if op and op not in GROWTH_OPS:
        raise fail(400, "bad_request", f"The {label} operator must be one of >=, >, <= or <.")
    if value == "":
        return None
    if not metric or not op:
        raise fail(400, "bad_request", f"Choose a metric and an operator for the {label} growth filter, or clear its value.")
    if not _NUM_RE.match(value):
        raise fail(400, "bad_request", f"The {label} growth value must be a plain number such as 1, -2.5 or 12.")
    x = float(value)
    if x != x or abs(x) > MAX_GROWTH:
        raise fail(400, "bad_request", f"The {label} growth value is out of range.")
    return GrowthCond(metric, period, GROWTH_OPS[op], x)


def growth_params(request: Request) -> GrowthSpec:
    """Reads the grid cells (revQoQOp / revQoQValue ... npYoYValue) and, for links shared before the grid existed, the old qoqMetric/qoqOp/qoqValue and yoy... trio.
    The old trio is read first, so a grid cell for the same metric and period replaces it."""
    qp = request.query_params
    get = lambda k: qp.get(k, "")[:20]   # noqa: E731
    j = (get("join") or "and").strip().lower()
    if j not in ("and", "or"):
        raise fail(400, "bad_request", "The join must be and or or.")
    found: Dict[Tuple[str, str], GrowthCond] = {}
    for per in PERIODS:
        c = _cond(per.upper(), get(per + "Metric"), per, get(per + "Op"), get(per + "Value"))
        if c is not None:
            found[(c.metric, per)] = c
    for cell, (metric, per) in GROWTH_CELLS.items():
        c = _cond(f"{METRIC_WORDS[metric]} {per.upper()}", metric, per, get(cell + "Op") or ">=", get(cell + "Value"))
        if c is not None:
            found[(metric, per)] = c
    return GrowthSpec(tuple(found[v] for v in GROWTH_CELLS.values() if v in found), j)


def _meets(r: dict, c: GrowthCond) -> bool:
    """True only when the row HAS the growth figure and it passes. A missing figure never passes (not even for '<' or a negative limit)."""
    if not r.get("hasNumbers"):
        return False
    v = r.get(GROWTH_FIELDS[c.metric][PERIODS.index(c.period)])
    if v is None:
        return False
    return {">=": v >= c.value, ">": v > c.value, "<=": v <= c.value, "<": v < c.value}[c.op]


def growth_filter(rows: List[dict], spec: GrowthSpec) -> Tuple[List[dict], Optional[Dict[str, Any]]]:
    """Rows that pass the growth conditions (order kept: all of them with join 'and', at least one with 'or'), and the summary over EVERY company with figures
    in `rows` (before paging). metAll + metSome + metNone == withFigures, where 'met' counts the conditions a company passes; a missing figure never passes."""
    if not spec.active:
        return rows, None
    k = len(spec.conds)
    hits = [[_meets(r, c) for c in spec.conds] for r in rows]
    ok = (lambda h: all(h)) if spec.join == "and" else (lambda h: any(h))
    out = [r for r, h in zip(rows, hits) if ok(h)]
    base = [(r, h) for r, h in zip(rows, hits) if r.get("hasNumbers")]
    met_all = sum(1 for _, h in base if all(h))
    met_none = sum(1 for _, h in base if not any(h))
    conds = [{"metric": c.metric, "period": c.period, "op": c.op, "value": c.value, "met": sum(1 for _, h in base if h[i]),
              "missing": sum(1 for r, _ in base if r.get(GROWTH_FIELDS[c.metric][PERIODS.index(c.period)]) is None)} for i, c in enumerate(spec.conds)]
    summary = {"join": spec.join, "k": k, "withFigures": len(base), "matching": len(out), "metAll": met_all, "metNone": met_none,
               "metSome": len(base) - met_all - met_none, "conditions": conds}
    return out, summary


# ------------------------------------------------------------------ price position (distance below the 52-week high / the all-time high)
# Distance below a high = (high - price) / high x 100, with price = the latest price the screener holds for the company. A price above the stored high (the
# high is a day old) counts as 0 and is marked stale. The 52-week high is the exchange's intraday high; the all-time high is the highest weekly close in
# our price history, raised by any newer price (nightly, refresh-listing). They are different bases and the page says so. A missing high or price never matches.
BANDS = ((0.0, 5.0), (5.0, 10.0), (10.0, 15.0), (15.0, 20.0), (20.0, 30.0), (30.0, 40.0), (40.0, 50.0), (50.0, None))   # half-open [lo, hi): every distance is in exactly one
PRICE_KEYS = {"w52": ("below52", "52-week high"), "ath": ("belowAth", "all-time high")}
PRICE_PARAMS = {"w52": ("p52", "p52min", "p52max"), "ath": ("pAth", "pAthMin", "pAthMax")}


def price_strip(rows: List[dict]) -> Dict[str, Any]:
    """Counts over the companies in the table for the line above it: how many are within 5% of each high, and how many have no such high at all."""
    near = lambda f: sum(1 for r in rows if r.get(f) is not None and r[f] < BANDS[0][1])   # noqa: E731
    have = lambda f: sum(1 for r in rows if r.get(f) is not None)   # noqa: E731
    return {"companies": len(rows), "have52": have("below52"), "near52": near("below52"), "haveAth": have("belowAth"), "nearAth": near("belowAth")}


def price_position(price: Optional[float], hi: Optional[float], lo: Optional[float], ath: Optional[float], ath_date: Any) -> dict:
    """The price-position fields of a row (PRICE_FIELDS). Distances are rounded to 1 decimal like the table shows them and are what the filter reads."""
    p = price if price is not None and price > 0 else None
    h = hi if hi is not None and hi > 0 else None
    l = lo if lo is not None and lo > 0 else None   # noqa: E741
    a = ath if ath is not None and ath > 0 else None

    def below(high: Optional[float]) -> Tuple[Optional[float], bool]:
        if p is None or high is None:
            return None, False
        return (0.0, True) if p > high else (round((high - p) / high * 100, 1), False)
    b52, s52 = below(h)
    ba, sa = below(a)
    return {"price": p, "high52": h, "low52": l, "ath": a, "athDate": ath_date.isoformat() if a is not None and ath_date else None, "below52": b52, "belowAth": ba,
            "above52Low": round((p - l) / l * 100, 1) if p is not None and l is not None else None, "stale52": s52, "staleAth": sa}


@dataclass(frozen=True)
class PriceCond:
    key: str                  # "w52" or "ath"
    lo: float                 # distance >= lo ...
    hi: Optional[float]       # ... and < hi for a band (half-open); <= hi for a typed range (closed). None: no upper limit
    band: Optional[int] = None


@dataclass(frozen=True)
class PriceSpec:
    conds: Tuple[PriceCond, ...] = ()
    join: str = "and"

    @property
    def active(self) -> bool:
        return bool(self.conds)


def _num(label: str, v: str) -> Optional[float]:
    v = (v or "").strip()
    if v == "":
        return None
    if not _NUM_RE.match(v) or not 0 <= float(v) <= 100:
        raise fail(400, "bad_request", f"The {label} must be a plain number from 0 to 100.")
    return float(v)


def price_params(request: Request) -> PriceSpec:
    """p52 / pAth = a band number 0-7 (0-5%, 5-10%, 10-15%, 15-20%, 20-30%, 30-40%, 40-50%, 50% and more); p52min+p52max / pAthMin+pAthMax = a typed range
    instead (both ends included, either may be left out); pJoin = and (default) or or. Unknown parameters are ignored."""
    get = lambda k: request.query_params.get(k, "")[:12]   # noqa: E731
    j = (get("pJoin") or "and").strip().lower()
    if j not in ("and", "or"):
        raise fail(400, "bad_request", "The price-position join must be and or or.")
    conds: List[PriceCond] = []
    for key, (pb, pmin, pmax) in PRICE_PARAMS.items():
        word = PRICE_KEYS[key][1]
        band, lo, hi = get(pb).strip(), _num(f"{word} minimum", get(pmin)), _num(f"{word} maximum", get(pmax))
        if band and (lo is not None or hi is not None):
            raise fail(400, "bad_request", f"For the {word}, choose a band or a typed range, not both.")
        if band:
            if not band.isdigit() or int(band) >= len(BANDS):
                raise fail(400, "bad_request", f"The {word} band must be a number from 0 to {len(BANDS) - 1}.")
            conds.append(PriceCond(key, BANDS[int(band)][0], BANDS[int(band)][1], int(band)))
        elif lo is not None or hi is not None:
            if lo is not None and hi is not None and lo > hi:
                raise fail(400, "bad_request", f"The {word} minimum is above its maximum.")
            conds.append(PriceCond(key, lo or 0.0, hi))
    return PriceSpec(tuple(conds), j)


def _in_band(v: Optional[float], c: PriceCond) -> bool:
    if v is None:
        return False
    if c.band is None:   # typed range: both ends included
        return v >= c.lo and (c.hi is None or v <= c.hi)
    return v >= c.lo and (c.hi is None or v < c.hi)


def price_filter(rows: List[dict], spec: PriceSpec) -> Tuple[List[dict], Optional[Dict[str, Any]]]:
    """Rows that pass the price-position conditions (all with join 'and', at least one with 'or') and the summary over EVERY company in `rows`.
    A company without the figure for a condition never passes it; `missing` counts them per condition."""
    if not spec.active:
        return rows, None
    field = [PRICE_KEYS[c.key][0] for c in spec.conds]
    hits = [[_in_band(r.get(f), c) for f, c in zip(field, spec.conds)] for r in rows]
    ok = (lambda h: all(h)) if spec.join == "and" else (lambda h: any(h))
    out = [r for r, h in zip(rows, hits) if ok(h)]
    conds = [{"key": c.key, "band": c.band, "min": c.lo, "max": c.hi, "met": sum(1 for h in hits if h[i]),
              "missing": sum(1 for r in rows if r.get(field[i]) is None)} for i, c in enumerate(spec.conds)]
    with_fig = sum(1 for r in rows if any(r.get(f) is not None for f in field))
    return out, {"join": spec.join, "k": len(spec.conds), "companies": len(rows), "withFigures": with_fig, "matching": len(out), "conditions": conds}


TOP_SECTORS = 7
from .sizes import SIZES as CAP_ORDER   # task #262: Large, Mid, Small, Micro


def distribution(rows: List[dict]) -> Dict[str, Any]:
    """Sector (top few + Others) and market-cap-band counts over `rows`. Names and sizes only: no figure, so every plan may see it."""
    sec: Dict[str, int] = {}
    for r in rows:
        if r.get("sector"):
            sec[r["sector"]] = sec.get(r["sector"], 0) + 1
    ranked = sorted(sec.items(), key=lambda kv: (-kv[1], kv[0]))
    top, rest = ranked[:TOP_SECTORS], ranked[TOP_SECTORS:]
    others = sum(n for _, n in rest) + sum(1 for r in rows if not r.get("sector"))
    sectors = [{"name": k, "n": n} for k, n in top] + ([{"name": "Others", "n": others}] if others else [])
    caps = [{"name": c, "n": sum(1 for r in rows if r.get("cap") == c)} for c in CAP_ORDER]
    caps.append({"name": "Not classified", "n": sum(1 for r in rows if r.get("cap") not in CAP_ORDER)})
    return {"total": len(rows), "sectors": sectors, "caps": [c for c in caps if c["n"]]}


def cap_facets(rows: List[dict], today: date) -> List[Dict[str, Any]]:
    """Task #710 (live bug C1; pack 04 §8): every size's count in one answer (the page fired 8 `limit=1` calls and showed the total for every size), with how
    many of them have declared. Names and counts only: free for every plan."""
    out = []
    for name in (*CAP_ORDER, "Not classified"):
        mine = [r for r in rows if (r.get("cap") if r.get("cap") in CAP_ORDER else "Not classified") == name]
        if mine or name != "Not classified":
            out.append({"name": name, "n": len(mine), "declared": sum(1 for r in mine if r["status"] != "due")})
    return out


def status_facets(rows: List[dict]) -> Dict[str, int]:
    """Task #710 (pack 04 §3): Figures in / Figures not out yet / Due. "missing" (our figures moved on to a later quarter) counts as not out."""
    return {"in": sum(1 for r in rows if r["status"] == "declared"), "notOut": sum(1 for r in rows if r["status"] in ("awaiting", "missing")),
            "due": sum(1 for r in rows if r["status"] == "due")}


async def _symbols_of(request: Request, ctx, scope: str) -> Optional[set]:
    if scope == "all":
        return None
    if not ctx.authed:
        raise fail(401, "auth_required", "Sign in to filter by your watchlist or portfolio.")
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT watchlist, portfolio FROM user_state WHERE user_id = $1", ctx.user_id)
    if not row:
        return set()
    parse = lambda v: (json.loads(v) if isinstance(v, str) else v) or {}   # noqa: E731
    watched = {str(s).upper() for lst in parse(row["watchlist"]).get("lists") or [] for s in lst.get("symbols") or []}
    held = {str(h.get("symbol", "")).upper() for h in parse(row["portfolio"]).get("holdings") or []}
    if scope == "watchlist":
        return watched
    if scope == "mine":   # task #710 (live bug C8): what the member holds or follows, read here from the session instead of a list in the address
        return watched | held
    return held


def parse_range(on: str, frm: str, to: str, today: date, future: bool = False) -> Optional[Tuple[date, date]]:
    """`date=` (one day) or `from=`+`to=` (a range, both ends included), as India dates. None when no date was asked for. Raises a 400 with a plain message.
    `future`: dates still to come are allowed (only for the companies still due: "who reports next week", the final pages pack's Results calendar)."""
    if not (on or frm or to):
        return None
    if on and (frm or to):
        raise fail(400, "bad_request", "Use either one date or a from and to range, not both.")
    if to and not frm:
        raise fail(400, "bad_request", "A range needs a from date as well as a to date.")
    vals = []
    for label, v in (("date", on), ("from", frm), ("to", to)):
        if not v:
            continue
        try:
            if not DATE_RE.match(v):
                raise ValueError
            vals.append(date.fromisoformat(v))
        except ValueError:
            raise fail(400, "bad_request", f"The {label} must look like {today.isoformat()} (year-month-day) and be a real calendar date.")
    start = vals[0]
    end = vals[0] if on else (vals[1] if len(vals) > 1 else today)
    if max(start, end) > today and not future:
        raise fail(400, "future_date", f"Results can be looked up for dates up to today ({today.strftime('%a %d %b %Y')}, India time). Dates still to come are listed under 'Still to declare' for the quarter.", today=today.isoformat())
    if start > end:
        raise fail(400, "bad_request", "The from date is after the to date.")
    return start, end


def majority_quarter(decls: Dict[str, Dict[str, Decl]], lo: date, hi: date) -> Optional[str]:
    """The quarter most of the range's announcements belong to (a late-October day is mostly about the September quarter); ties go to the later quarter.
    One rule for the list (`?date=`) and the calendar (`/calendar`), so a day's count on the calendar is the number of companies its list shows (task #193)."""
    counts = {qk: sum(1 for d in by_sym.values() if lo <= d.date <= hi) for qk, by_sym in decls.items()}
    best = max(counts.items(), key=lambda kv: (kv[1], kv[0]), default=(None, 0))
    return best[0] if best[1] else None


def day_quarters(decls: Dict[str, Dict[str, Decl]], lo: date, hi: date) -> Dict[date, str]:
    """majority_quarter(decls, day, day) for every day of [lo, hi] that has announcements, in one pass (task #631 RS1). Calling majority_quarter once per
    announcement re-counted every announcement each time: about 3,000 x 10,000 steps for a three-month calendar, 8 s with the server's event loop held, so
    every other request waited. Same rule and tie-break: the quarter with the most announcements that day, ties to the later quarter."""
    per: Dict[date, Dict[str, int]] = {}
    for qk, by_sym in decls.items():
        for d in by_sym.values():
            if lo <= d.date <= hi:
                c = per.setdefault(d.date, {})
                c[qk] = c.get(qk, 0) + 1
    return {day: max(c.items(), key=lambda kv: (kv[1], kv[0]))[0] for day, c in per.items()}


def date_facts(decls: Dict[str, Dict[str, Decl]], rng: Tuple[date, date], qkey: Optional[str]) -> Dict[str, Any]:
    """What the date filter found in the declarations (before any other filter): per quarter in range, and the nearest days with results around it."""
    lo, hi = rng
    in_range: Dict[str, int] = {}
    per_day: Dict[date, int] = {}
    for qk, by_sym in decls.items():
        for d in by_sym.values():
            if lo <= d.date <= hi:
                in_range[qk] = in_range.get(qk, 0) + 1
            if qk == qkey:
                per_day[d.date] = per_day.get(d.date, 0) + 1
    quarters = []
    for qk, n in sorted(in_range.items(), reverse=True):
        e = parse_quarter(qk)
        if e is not None:
            quarters.append({"key": qk, "label": quarter_info(e)["label"], "fiscal": quarter_info(e)["fiscal"], "n": n})
    before = max((d for d in per_day if d < lo), default=None)
    after = min((d for d in per_day if d > hi), default=None)
    every = [d.date for by in decls.values() for d in by.values()]
    return {"from": lo.isoformat(), "to": hi.isoformat(), "single": lo == hi, "quarters": quarters, "inQuarter": sum(1 for d in per_day if lo <= d <= hi) > 0,
            "nearest": [{"date": d.isoformat(), "n": per_day[d]} for d in (before, after) if d is not None],
            "coverage": {"earliest": min(every).isoformat() if every else None, "latest": max(every).isoformat() if every else None}}


async def _answer(request: Request, quarter: str, q: str, sector: str, cap: str, index: str, scope: str, flagged: bool, status: str, sort: str, dir_: str,
                  on: str = "", frm: str = "", to: str = "", growth: Optional[GrowthSpec] = None, price: Optional[PriceSpec] = None, industry: str = ""):
    ctx = await current(request)
    plan = ctx.plan if ctx.authed else "basic"
    silver = has(plan, "silver")
    if (sort in NUMERIC_SORTS or flagged) and not silver:
        raise fail(403, "plan_required", "Sorting and filtering by results figures is part of every paid plan.", plan="silver")
    if growth is not None and growth.active and not silver:
        raise fail(403, "plan_required", "Filtering by growth is part of every paid plan.", plan="silver")
    if price is not None and price.active and not silver:
        raise fail(403, "plan_required", "Filtering by price position is part of every paid plan.", plan="silver")
    store = request.app.state.store
    today = today_ist()
    rng = parse_range(on, frm, to, today, future=status in ("due", "upcoming"))
    decls = await get_declarations(store)
    quarters = list_quarters(decls, today)
    qkey = quarter or None
    if qkey is None and rng is not None:
        qkey = majority_quarter(decls, rng[0], rng[1])
        if qkey is None:
            guess = quarter_key(quarter_end_before(rng[1]))
            qkey = guess if guess in {x["key"] for x in quarters} else None
    qkey = qkey or default_quarter(quarters, today)
    if qkey is None:
        return ctx, plan, quarters, None, [], [], today, None, None
    if parse_quarter(qkey) is None:
        raise fail(400, "bad_request", "Quarter must look like 2026-09 (a quarter-end month: 03, 06, 09 or 12).")
    entry = await get_entry(store, qkey)
    syms = await _symbols_of(request, ctx, scope)
    rows = select(entry.rows, q=q, sector=sector, industry=industry, cap=cap, index=index, symbols=syms, flagged=flagged, status=status, sort=sort, desc=dir_ == "desc", today=today.isoformat(),
                  date_from=rng[0].isoformat() if rng else "", date_to=rng[1].isoformat() if rng else "")
    # The two cards combine with AND. Each summary describes its own card over the same companies; `combined` is how many pass both.
    g_rows, gsum = growth_filter(rows, growth or GrowthSpec())
    p_rows, psum = price_filter(rows, price or PriceSpec())
    if gsum is not None and psum is not None:
        keep = {r["symbol"] for r in p_rows}
        rows = [r for r in g_rows if r["symbol"] in keep]
        gsum["combined"] = psum["combined"] = len(rows)
    else:
        rows = g_rows if gsum is not None else p_rows
    return ctx, plan, quarters, entry, rows, entry.rows, today, (date_facts(decls, rng, qkey) if rng else None), (gsum, psum)


def by_verdict(rows: List[dict], verdict: str, silver: bool):
    """Task #330 (developer file 28): the Companies view's verdict chips (All · Strong · Good · In line · Weak · Poor · Loss). The counts are of the rows the
    other filters leave, before the chip, so every chip says how many it would show; the chip then keeps one verdict. A verdict is a figure: Silver."""
    if verdict and not silver:
        raise fail(403, "plan_required", "Filtering by verdict is part of every paid plan.", plan="silver")
    counts = verdict_counts(rows) if silver else None
    if counts is not None:   # task #710 (pack 01 §4): the Result drop-down's "Not judged" (no label: no year-ago figures, or figures not out yet), so the counts add up
        counts["Not judged"] = len(rows) - sum(counts.values())
    if verdict == "Not judged":
        return [r for r in rows if not r.get("verdict")], counts
    return ([r for r in rows if r.get("verdict") == verdict] if verdict else rows), counts


def _dump(body: dict) -> Response:
    return Response(content=json.dumps(body, separators=(",", ":")), media_type="application/json", headers={**NO_STORE, "Vary": "Cookie"})


@router.get("/quarter")
async def quarter_results(request: Request, quarter: str = Query("", max_length=7), q: str = Query("", max_length=60), sector: str = Query("", max_length=80), industry: str = Query("", max_length=80),
                          cap: str = Query("", pattern="^(Large|Mid|Small|Micro)?$"), index: str = Query("", pattern="^(NIFTY50|NIFTY100|NIFTY500)?$"),
                          scope: str = Query("all", pattern="^(all|watchlist|portfolio)$"), flagged: bool = False,
                          status: str = Query("", pattern="^(declared|awaiting|due|missing|upcoming)?$"), sort: str = Query("date", max_length=20), dir: str = Query("desc", pattern="^(asc|desc)$"),
                          offset: int = Query(0, ge=0, le=20000), limit: int = Query(PAGE, ge=1, le=100),
                          on: str = Query("", alias="date", max_length=10), from_: str = Query("", alias="from", max_length=10), to: str = Query("", max_length=10),
                          growth: GrowthSpec = Depends(growth_params), price: PriceSpec = Depends(price_params),
                          verdict: str = Query("", pattern="^(Strong|Good|In line|Weak|Poor|Loss|Not judged)?$")):
    """One quarter's results, newest declaration first. Without `quarter` the latest quarter with declarations is used."""
    if sort not in SORTS:
        raise fail(400, "bad_request", "Unknown sort.")
    started = time.perf_counter()
    ctx, plan, quarters, entry, rows, all_rows, today, dates, sums = await _answer(request, quarter, q, sector, cap, index, scope, flagged, status, sort, dir, on, from_, to, growth, price, industry)
    gsum, psum = sums or (None, None)
    silver = has(plan, "silver")
    rows, vcounts = by_verdict(rows, verdict, silver)
    if not silver and sort == "date" and dir == "desc":
        rows = figures_first(rows)
    if entry is None:
        return _dump({"plan": plan, "locked": not silver, "today": today.isoformat(), "quarter": None, "quarters": quarters, "rows": [], "total": 0, "offset": 0, "limit": limit,
                      "summary": summarize([], today), "totals": summarize([], today), "days": [], "facets": {"sectors": [], "indices": []}, "dates": dates,
                      "growth": None, "price": None, "priceStrip": None, "distribution": distribution([])})
    page = rows[offset: offset + limit]
    out_rows = page if silver else [strip_figures(r) for r in page]
    summary = summarize(rows, today)
    totals = summarize(all_rows, today)
    if not silver:   # the headline counts are free; every average, share and flag is a figure
        for k in ("medianRevenueYoY", "medianProfitYoY", "profitUpShare", "marginUpShare", "flagged", "nRevenue", "nProfit", "nMargin", "verdicts", "beatShare"):
            summary[k] = totals[k] = None
    per_day: Dict[str, int] = {}
    for r in rows:
        per_day[r["date"]] = per_day.get(r["date"], 0) + 1
    idx_counts = {c: sum(1 for r in entry.rows if c in r["indices"]) for c in INDEX_FLAGS}
    return _dump({"plan": plan, "locked": not silver, "today": today.isoformat(), "quarter": entry.quarter, "quarters": quarters, "total": len(rows), "offset": offset, "limit": limit,
                  "summary": summary, "totals": totals, "rows": out_rows, "days": [{"date": d, "n": n} for d, n in sorted(per_day.items(), reverse=True)], "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(entry.loaded)),
                  "facets": {"sectors": [{"name": n, "n": c} for n, c in entry.sectors], "indices": [{"code": c, "n": n} for c, n in idx_counts.items()],
                             "caps": cap_facets(entry.rows, today), "statuses": status_facets(entry.rows)},
                  "dates": dates, "dateMeaning": DATE_MEANING, "gapFlag": GAP_FLAG, "growth": gsum, "price": psum, "priceStrip": price_strip(rows) if silver else None, "distribution": distribution(rows),
                  "verdictCounts": vcounts,
                  "industries": industries(entry.rows) if silver else [{k: v for k, v in x.items() if k in ("name", "companies", "declared")} for x in industries(entry.rows)],
                  "took": round((time.perf_counter() - started) * 1000, 1)})


@router.get("/quarter/export")
async def quarter_export(request: Request, quarter: str = Query("", max_length=7), q: str = Query("", max_length=60), sector: str = Query("", max_length=80), industry: str = Query("", max_length=80),
                         cap: str = Query("", pattern="^(Large|Mid|Small|Micro)?$"), index: str = Query("", pattern="^(NIFTY50|NIFTY100|NIFTY500)?$"),
                         scope: str = Query("all", pattern="^(all|watchlist|portfolio)$"), flagged: bool = False,
                         status: str = Query("", pattern="^(declared|awaiting|due|missing)?$"), sort: str = Query("date", max_length=20), dir: str = Query("desc", pattern="^(asc|desc)$"),
                         on: str = Query("", alias="date", max_length=10), from_: str = Query("", alias="from", max_length=10), to: str = Query("", max_length=10),
                         growth: GrowthSpec = Depends(growth_params), price: PriceSpec = Depends(price_params),
                         verdict: str = Query("", pattern="^(Strong|Good|In line|Weak|Poor|Loss|Not judged)?$")):
    """The same rows without paging, as JSON the website turns into a CSV (Silver and Gold)."""
    if sort not in SORTS:
        raise fail(400, "bad_request", "Unknown sort.")
    ctx = await current(request)
    if not has(ctx.plan if ctx.authed else "basic", "silver"):
        raise fail(403, "plan_required", "Downloading the quarter's results is part of every paid plan.", plan="silver")
    _, _, _, entry, rows, _, today, _, _ = await _answer(request, quarter, q, sector, cap, index, scope, flagged, status, sort, dir, on, from_, to, growth, price, industry)
    rows, _ = by_verdict(rows, verdict, True)
    return _dump({"quarter": entry.quarter if entry else None, "today": today.isoformat(), "rows": rows[:EXPORT_ROWS]})


# ------------------------------------------------------------------ the month calendar (task #193)
CAL_MAX_DAYS = 92   # one request covers at most a quarter
CAL_WAIT_S = 12     # task #616 rework: the longest a calendar request waits for a quarter being built
CAL_PUBLIC = {"Cache-Control": "public, max-age=60"}   # task #728: the whole-market calendar only; the quarter's rows behind it refresh every 3 minutes
_cal_jobs: Dict[Tuple[str, ...], "asyncio.Future[Dict[str, Entry]]"] = {}


async def _entries_of(store, keys: List[str]) -> Dict[str, "Entry"]:
    return {qk: await get_entry(store, qk) for qk in keys}


def day_label(r: dict) -> str:
    """How a company is named in a calendar cell: its NSE symbol, or its name when it has only a BSE code."""
    return r["name"] if r["symbol"].isdigit() and r.get("name") else r["symbol"]


def calendar_days(decls: Dict[str, Dict[str, Decl]], entries: Dict[str, "Entry"], lo: date, hi: date, today: date, symbols: Optional[set] = None) -> List[Dict[str, Any]]:
    """Each day of [lo, hi] with companies on it: how many, the three biggest by market value, and whether the date has passed. A day's companies are the rows
    its list (`/quarter?date=<day>`) shows, from the same quarter chosen by the same rule (majority_quarter), so the two counts agree by construction.
    `entries`: quarter key -> its rows (get_entry); a quarter missing from it is skipped. `symbols`: only these companies (the watchlist switch)."""
    by_day = day_quarters(decls, lo, hi)   # task #631 RS1: each day's quarter in one pass
    out: List[Dict[str, Any]] = []
    for day in sorted(by_day):
        qk = by_day[day]
        entry = entries.get(qk or "")
        if entry is None:
            continue
        iso = day.isoformat()
        rows = [r for r in rows_by_date(entry).get(iso, ()) if symbols is None or r["symbol"] in symbols]
        if not rows:
            continue
        big = sorted(rows, key=lambda r: (-(r["marketCap"] if r["marketCap"] is not None else -1.0), r["symbol"]))[:3]
        # Task #710 (pack 04 §6): the day's state: figures in (green), meeting held but figures not out (amber), meeting ahead (blue)
        fut = day > today
        declared = 0 if fut else sum(1 for r in rows if r["status"] == "declared")
        out.append({"date": iso, "n": len(rows), "names": [day_label(r) for r in big], "companies": [r.get("name") or day_label(r) for r in big], "due": fut, "quarter": qk,
                    "declared": declared, "awaiting": 0 if fut else len(rows) - declared, "dueN": len(rows) if fut else 0})
    return out


@router.get("/calendar")
async def results_calendar(request: Request, from_: str = Query(..., alias="from", max_length=10), to: str = Query(..., max_length=10),
                           scope: str = Query("all", pattern="^(all|watchlist|portfolio|mine)$"), symbols: str = Query("", max_length=4000)):
    """The Results calendar's days (task #193): per day the number of companies, the three biggest and whether it is still to come. Counts and names are
    open to every plan; figures are not part of this answer. The same rows as the day's list, so the calendar and the list never disagree."""
    return await _calendar(request, from_, to, scope, symbols)


@router.post("/calendar")
async def results_calendar_post(request: Request) -> Response:
    """Task #710 (live bug C8): the same answer, with the member's own list in the body, so holdings never go into an address (server and CDN logs).
    Body: {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD", "scope": "all|watchlist|portfolio|mine", "symbols": ["TCS", "531997", ...]}."""
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise fail(400, "bad_request", "Send a JSON object with from, to and symbols.")
    frm, to, scope, syms = body.get("from"), body.get("to"), body.get("scope") or "all", body.get("symbols") or []
    if not (isinstance(frm, str) and DATE_RE.match(frm) and isinstance(to, str) and DATE_RE.match(to)):
        raise fail(400, "bad_request", "from and to are dates like 2026-12-01.")
    if scope not in ("all", "watchlist", "portfolio", "mine"):
        raise fail(400, "bad_request", "Unknown scope.")
    if not isinstance(syms, list) or len(syms) > 500 or not all(isinstance(x, str) for x in syms):
        raise fail(400, "bad_request", "symbols is a list of up to 500 NSE symbols or BSE codes.")
    return await _calendar(request, frm, to, scope, ",".join(syms))


def _quarters_job(store, keys: List[str]) -> "asyncio.Future[Dict[str, Entry]]":
    """The one build of these quarters that every request for them waits on; it goes on when a request stops waiting, and is let go when it ends."""
    k = tuple(keys)
    job = _cal_jobs.get(k)
    if job is None or job.done():
        job = _cal_jobs[k] = asyncio.ensure_future(_entries_of(store, keys))

        def ended(j: "asyncio.Future[Dict[str, Entry]]") -> None:
            if _cal_jobs.get(k) is j:
                del _cal_jobs[k]
            if not j.cancelled() and j.exception() is not None:
                log.warning("results calendar: quarters %s not built: %s", ", ".join(k), type(j.exception()).__name__)
        job.add_done_callback(ended)
    return job


def _calendar_keys(decls: Dict[str, Dict[str, "Decl"]], lo: date, hi: date) -> List[str]:
    wanted = set(day_quarters(decls, lo, hi).values())   # task #631 RS1: was majority_quarter once per announcement (8 s for three months)
    return sorted(k for k in wanted if k and parse_quarter(k) is not None)


WARM_CALENDAR_S = 45.0   # inside the 60 s after which a new process reports ready whatever its warm-up does (ready.READY_MAX_S)


async def warm_calendar(store, ranges: List[Tuple[date, date]], wait_s: Optional[float] = None) -> bool:
    """The start-up warm-up's own way in (api.py): builds the quarters behind these ranges and waits for them, longer than a visitor is kept waiting.
    True when they are ready; False when they take longer (the build goes on in the background)."""
    decls = await get_declarations(store)
    jobs = [_quarters_job(store, keys) for keys in (_calendar_keys(decls, lo, hi) for lo, hi in ranges) if keys]
    if not jobs:
        return True
    done, pending = await asyncio.wait(jobs, timeout=WARM_CALENDAR_S if wait_s is None else wait_s)
    return not pending and all(not j.cancelled() and j.exception() is None for j in done)


async def _calendar(request: Request, from_: str, to: str, scope: str, symbols: str) -> Response:
    ctx = await current(request)
    today = today_ist()
    lo, hi = parse_range("", from_, to, today, future=True) or (today, today)
    if (hi - lo).days >= CAL_MAX_DAYS:
        raise fail(400, "bad_request", f"Ask for at most {CAL_MAX_DAYS} days at a time.")
    store = request.app.state.store
    decls = await get_declarations(store)
    syms = await _symbols_of(request, ctx, scope)
    if symbols.strip():   # "Only my watchlist": the page's own lists (they also work for a visitor who is not signed in)
        own = {s.strip().upper() for s in symbols.split(",") if s.strip()}
        if len(own) > 500 or not all(re.fullmatch(r"[A-Z0-9&_.-]{1,20}", s) for s in own):
            raise fail(400, "bad_request", "symbols is a comma-separated list of up to 500 NSE symbols or BSE codes.")
        syms = own if syms is None else syms & own
    keys = _calendar_keys(decls, lo, hi)
    # Task #616 rework (11 Dec 2026): after a restart the first request builds each quarter (6 to 21 s measured, more while the server is busy) and the
    # dashboard waited 40 s+ on "Loading…". The build now goes on in the background and this answer stops after CAL_WAIT_S with a reason and a
    # Retry-After; the next request finds the quarter ready.
    try:
        entries = await asyncio.wait_for(asyncio.shield(_quarters_job(store, keys)), CAL_WAIT_S)
    except asyncio.TimeoutError:
        request.scope[SCOPE_NOTE] = "CalendarBeingPrepared"   # "errors today" names the cause: before, 22 of these read only "HTTP 503"
        return Response(content=jsonx.dumps({"status": "busy", "detail": "The results calendar is being prepared after an update. Try again in a minute."}),
                        status_code=503, media_type="application/json", headers={"Retry-After": "30", "Cache-Control": "no-store"})
    body = {"today": today.isoformat(), "from": lo.isoformat(), "to": hi.isoformat(), "days": calendar_days(decls, entries, lo, hi, today, syms),
            "meaning": "Board-meeting dates for quarterly results as announced to the exchanges; a passed date counts as declared."}
    if syms is None:   # task #728: every company, no member list (scope=all, no symbols): the same answer for every visitor, kept a minute by the browser
        return Response(content=json.dumps(body, separators=(",", ":")), media_type="application/json", headers=CAL_PUBLIC)
    return _dump(body)   # a member's own list (watchlist, portfolio, mine, or symbols): never kept by any shared cache


# ------------------------------------------------------------------ pipeline status (read-only, no secrets)
# What one day of the results season takes, so the founder can compare it with "perRun" above. Per-company cost: results-light 1 provider call (2 when the
# consolidated statements lack the quarter); results (full rebuild) ~21 calls. FinEdge's exact limit is not published; what is known is that the light job at its
# 0.4 s pause (~2 calls/s at most) ran without 503s, while the full rebuild (3 companies x ~20 calls at once) drew them. So the pace adapts (0.4 s up to a 3 s cap
# after a 503) and a throttled company is skipped, not waited on. Per run, and per 08:00-23:00 day (~16 light runs, ~36 full runs).
THROUGHPUT = {
    "resultsLight": {"companiesPerRun": 300, "timeBudgetMinutes": 24, "typicalPerMinute": "40-60", "worstCasePerRun": "~360 at the 3 s pace cap", "runsPerDay": 16,
                     "companiesPerDay": 4800, "pastWindowPerRun": 60, "askedAgainAfter": "every run for 2 days, then 3 h, then 5 h, then once a day up to 14 days"},
    "results": {"companiesPerRun": 120, "timeBudgetMinutes": 16, "batchSize": 3, "providerCallsPerCompany": 21, "paceCapSeconds": 2, "runsPerDay": 36,
                "companyTimeoutSeconds": 150},
    "declarationsPerBusyDay": 1300,
}
RUN_KEYS = {"calendars": "refresh-calendars", "results": "refresh-results", "resultsLight": "refresh-results-light"}
NOTE_JOBS = ("calendars", "calendars-day", "calendars-hourly", "calendars-late", "results", "results-light")   # the names scheduler.sh gives these jobs


async def newest_result_date(conn, today: date) -> Optional[date]:
    """The newest results date held that is not in the future: a filing, or a board-meeting date that has passed."""
    return await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE kind = 'result' AND item_date <= $1", today)


async def pipeline_status(store, today: Optional[date] = None) -> Dict[str, Any]:
    """When each results job last ran and how it ended, and the newest result held: the answer to 'are the latest results updating?' from a browser."""
    from .mf import _meta
    today = today or today_ist()
    last: Dict[str, Any] = {}
    async with store.pool.acquire() as conn:
        for name, cmd in RUN_KEYS.items():
            last[name] = await _meta(conn, "run:" + cmd)
        newest = await newest_result_date(conn, today)
        filing = await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE kind = 'result' AND source = $1 AND item_date <= $2", FILING_SOURCE, today)
        upcoming = await conn.fetchval("SELECT count(*) FROM feed_items WHERE kind = 'result' AND item_date >= $1", today)
        declared_recent = await conn.fetchval("SELECT count(DISTINCT symbol) FROM feed_items WHERE kind = 'result' AND item_date BETWEEN $1 AND $2", today - timedelta(days=1), today)
    skipped: Dict[str, Any] = {}
    try:
        for job in NOTE_JOBS:
            raw = await store.redis.get("wake:note:" + job)
            if raw:
                skipped[job] = jsonx.loads(raw)
    except Exception:   # nosec B110 - Redis down: the notes are simply not shown
        pass
    failed_syms: List[Dict[str, Any]] = []
    try:   # companies the full rebuild could not store (quality gate / provider did not answer): the reason per symbol; each is asked again on the next run
        raw_fail = await store.redis.hgetall("results:fail")
        for k, v in raw_fail.items():
            d = jsonx.loads(v)
            failed_syms.append({"symbol": k.decode() if isinstance(k, bytes) else k, "status": d.get("status"), "reason": d.get("reason"), "attempts": d.get("attempts"),
                                "lastTriedAt": datetime.fromtimestamp(float(d["at"]), timezone.utc).isoformat(timespec="seconds") if d.get("at") else None})
        failed_syms.sort(key=lambda x: (x["lastTriedAt"] or "", x["symbol"]), reverse=True)
    except Exception:   # nosec B110 - Redis down: the list is simply not shown
        pass
    cal = dict(last.get("calendars") or {})
    ipo_fields = cal.pop("ipoFields", None)   # shown once, at the top level: the field names the provider's /ipo-calendar rows really carry, and one sample row
    if last.get("calendars") is not None:
        last["calendars"] = cal
    from . import wake
    sched = await wake.scheduler_status(store.redis)   # is scheduler.sh itself alive, and which jobs did it start in the last hour
    paused = None
    try:   # the admin switch "Heavy data loads": it pauses the bulk loads; the results jobs ignore it, but it is shown here so nobody wonders
        from .sysctl import loads_enabled
        paused = not await loads_enabled(store.pool)
    except Exception:   # nosec B110
        pass
    progress: Dict[str, Any] = {}
    per_run: Dict[str, Any] = {}
    try:
        from . import results_run
        for name, cmd in RUN_KEYS.items():
            if name == "calendars":
                continue
            note = await results_run.read_progress(store.redis, cmd)
            if note:
                progress[name] = {**note, **{k: datetime.fromtimestamp(note[k], timezone.utc).isoformat(timespec="seconds") for k in ("startedAt", "updatedAt", "finishedAt") if note.get(k)}}
            if (last.get(name) or {}).get("run"):
                per_run[name] = {"status": last[name].get("status"), "at": last[name].get("at"), **last[name]["run"]}
    except Exception:   # nosec B110 - the progress is extra information
        pass
    return {**sched, "loadsPaused": paused, "progress": progress, "perRun": per_run, "throughput": THROUGHPUT, "todayIST": today.isoformat(), "ipoFields": ipo_fields, "newestResultInDb": newest.isoformat() if newest else None, "newestFilingInDb": filing.isoformat() if filing else None,
            "upcomingCount": int(upcoming or 0), "companiesWithResultsDateTodayOrYesterday": int(declared_recent or 0),
            "lastRun": last, "lastSkipped": skipped, "failedSymbols": failed_syms[:50], "failedSymbolCount": len(failed_syms)}


@router.get("/status")
async def results_status(request: Request) -> Response:
    """Public, read-only. Counts, dates and our own error text only; no keys or addresses."""
    body = await pipeline_status(request.app.state.store)
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers={"Cache-Control": "no-store"})
