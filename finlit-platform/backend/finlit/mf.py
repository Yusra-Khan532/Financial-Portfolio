"""Mutual funds: list, detail and compare, built on AMFI's own public files (no key, no paid service).

Sources, in order of preference
  1. https://portal.amfiindia.com/spages/NAVAll.txt  every scheme AMFI publishes (about 14,400, stopped ones included) with its latest NAV and date.
     The section header lines give the category ("Open Ended Schemes(Equity Scheme - Mid Cap Fund)"), a line below names the fund house.
  2. https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?mf=<id>&frmdt=DD-Mon-YYYY&todt=DD-Mon-YYYY  the official daily NAV history.
     It can only be asked for a whole fund house (the `scheme` parameter is ignored) and at most about 100 days at a time (HISTORY_WINDOW_DAYS), so history is
     loaded one fund house at a time by `backfill`. The ids are the ones in the fund-house dropdown of amfiindia.com/net-asset-value/nav-history (AMC_IDS).
  3. https://api.mfapi.in/mf/<code>  a third-party mirror of the same AMFI data. Used only on demand, for a Growth scheme whose AMFI history has not been
     loaded (for example fund houses missing from AMFI's dropdown), and only after its newest NAV is checked against AMFI's NAVAll. The page always says so.

What is stored (the free database is small): every scheme with its latest NAV, its previous NAV (the 1 day change), its 1, 3 and 5 year returns, its
SIP returns (worked out from about 60 month-end NAVs a scheme, table mf_monthly), fund size, expense ratio and checklist, so the list is a plain query. The daily NAV series (packed at ~3 bytes a point, with volatility, drawdown and the other periods) is kept only for the
100 "hot" schemes, answered from the mf_hot table / Redis in milliseconds; any other Growth scheme's series is fetched when somebody opens it and cached in
Redis for a few days. The 1 year and 5 year figures of the others are kept current each night from AMFI's industry-wide history for just the two start dates. IDCW / dividend options are listed
with their own NAV but no returns: a payout lowers the NAV, so NAV-to-NAV change would understate what an investor earned.

Not here, on purpose: AUM, expense ratio, holdings, sector split, benchmark, manager, launch date, risk-o-meter. AMFI does not put them in the NAV files and
nothing is shown that cannot be checked against a source. This is information only, never advice.
"""

from __future__ import annotations

import array
import asyncio
import calendar
import functools
import hashlib
import json
import logging
import math
import re
import statistics
import sys
import time
import unicodedata
import zlib
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import httpx
from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from .auth.routes import fail
from .config import MF_EXCLUDED_AMCS, MF_FEATURED_AMCS
from .store import dumps, etag_for
from .background import etag_matches
from .mfscreen import spec as screen_spec
from . import mfaum   # task #497: the AUM watch

log = logging.getLogger("finlit.mf")
router = APIRouter(prefix="/api/mf")

NAVALL_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
HISTORY_URL = "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx"
MIRROR_URL = "https://api.mfapi.in/mf"
USER_AGENT = "FinLitVentures-MF/1.0 (+https://finlitventures.com; reads AMFI's public NAV files once a day)"

# AMFI's history download answers at most about 100 days per request (tested 14 Nov 2026: 100 days served, 110 days and a full year return its web form
# instead of data). The backfill asked a year at a time, so every fund house got nothing. 89 days keeps a safe margin; 5 years is about 21 requests a house.
HISTORY_WINDOW_DAYS = 89
# History kept (task #162, 15 Nov 2026: the server disk is now 40 GB): every NAV AMFI publishes, from the first day of its history file (1 April 2006) or the
# scheme's launch if later. It was five years while the database was small. Full history for every active scheme is about 200 MB packed.
HISTORY_START = date(2006, 4, 1)
DEEP_SEGMENT_DAYS = 730       # the older years are loaded about two years at a time, each written before the next is asked (flat memory on a small host)
ACTIVE_DAYS = 7               # a scheme whose last NAV is older than this, against the newest NAV in the file, has stopped publishing
MIN_KEEP_RATIO = 0.8          # a file with fewer schemes than this share of what is stored is refused, never applied
MAX_STALE = 7                 # a return's start NAV may be at most this many days before the start date (weekends, holidays)
SCALE = 100_000_000           # NAVs are stored as integers in 1e-8 units (AMFI gives up to 8 decimals)
PAGE_MAX = 100
COLD_TTL = 3 * 86400          # a scheme that is not hot stays in Redis this long after it was last opened
HOT_SIZE = 100
HOT_TTL = 36 * 3600
OPENS_KEY = "mf:opens"        # Redis hash: scheme code -> how many times it was opened (feeds the fallback hot ranking)
ANCHOR_DAYS = 14             # the window of AMFI history asked for around each return's start date
CACHE_HEADER = "public, max-age=300, stale-while-revalidate=3600"
DISCLAIMER = "Information only. Not investment advice. Past returns do not guarantee future returns."
SOURCE = "AMFI (Association of Mutual Funds in India), official NAV files"

# Task #281 round 5: the fund page's "not available" note names only what is missing for THIS scheme, each with its own reason (it used to list all nine items
# for every fund, even ones whose AUM, expense ratio, holdings and launch date were on the page). (label, fact key) in the order the page shows them.
NA_ITEMS = (("Assets under management (AUM)", "aum"), ("Expense ratio (TER)", "ter"), ("Exit load", "exitLoad"), ("Holdings", "holdings"),
            ("Sector split", "sectors"), ("Benchmark", "benchmark"), ("Fund manager", "managers"), ("Launch date", "launchDate"), ("Risk-o-meter", "riskometer"))
NA_WHY = "Only what is missing for this scheme is listed, each with the reason; nothing is shown in its place rather than a guess."
NA_NO_FACTS = "The fund facts could not be read just now."
NA_NO_PORTFOLIO = "No portfolio is published for this scheme in the sources loaded."


def not_available(plan: Optional[str], facts: Optional[dict], portfolio: Optional[dict]) -> Optional[dict]:
    """{items: [labels], reasons: {label: reason}, why} for the items missing for one scheme, or None when nothing is missing. `facts` is
    disclosure.get_facts (each {value...} or {unavailable: reason}); `portfolio` is the latest monthly portfolio (holdings, sectors) or None."""
    facts = facts if isinstance(facts, dict) else {}
    own = "terDirect" if plan == "Direct" else "terRegular" if plan == "Regular" else None
    reasons: Dict[str, str] = {}
    for label, key in NA_ITEMS:
        if key in ("holdings", "sectors"):
            have = isinstance(portfolio, dict) and bool(portfolio.get("holdings")) if key == "holdings" else \
                isinstance(portfolio, dict) and bool(portfolio.get("sectors") or portfolio.get("holdings"))
            if not have:
                reasons[label] = (portfolio or {}).get("unavailable") if isinstance(portfolio, dict) and portfolio.get("unavailable") else NA_NO_PORTFOLIO
            continue
        keys = [own] if (key == "ter" and own) else (["terDirect", "terRegular"] if key == "ter" else [key])
        got = [facts.get(k) for k in keys]
        if any(isinstance(g, dict) and g.get("value") not in (None, "") for g in got):
            continue
        why = next((g.get("unavailable") for g in got if isinstance(g, dict) and g.get("unavailable")), None)
        reasons[label] = why or (NA_NO_FACTS if not facts else "Not published in the sources loaded for this scheme.")
    if not reasons:
        return None
    return {"items": list(reasons), "reasons": reasons, "why": NA_WHY}


async def scheme_not_available(app, row) -> Optional[dict]:
    """not_available() for one stored scheme, read from the same facts and portfolio the fund page shows. Never raises: on an error the note says the facts
    could not be read, for every item, rather than claiming the data is there."""
    try:
        from . import disclosure, portfolios
        pool = app.state.store.pool
        facts = await disclosure.get_facts(pool, row["code"])
        port = await portfolios.get_portfolio(pool, row["code"])
    except Exception:
        log.warning("fund facts for the not-available note failed for %s", row["code"], exc_info=True)
        return {"items": [lab for lab, _ in NA_ITEMS], "reasons": {lab: NA_NO_FACTS for lab, _ in NA_ITEMS}, "why": NA_WHY}
    return not_available(row["plan"], facts, port)

# Fund-house ids of AMFI's history download, from the dropdown on amfiindia.com/net-asset-value/nav-history (the page embeds the list; `parse_amc_ids` reads it).
AMC_IDS: Dict[str, int] = {
    "360 ONE Mutual Fund": 62, "Abakkus Mutual Fund": 85, "ABN AMRO Mutual Fund": 39, "Aditya Birla Sun Life Mutual Fund": 3, "AEGON Mutual Fund": 50,
    "Alliance Capital Mutual Fund": 1, "Angel One Mutual Fund": 80, "Axis Mutual Fund": 53, "Bajaj Finserv Mutual Fund": 75, "Bandhan Mutual Fund": 48,
    "Bank of India Mutual Fund": 46, "Baroda BNP Paribas Mutual Fund": 4, "Benchmark Mutual Fund": 36, "BNP Paribas Mutual Fund": 59,
    "Canara Robeco Mutual Fund": 32, "Capitalmind Mutual Fund": 81, "Choice Mutual Fund": 84, "Daiwa Mutual Fund": 60, "DBS Chola Mutual Fund": 31,
    "Deutsche Mutual Fund": 38, "DSP Mutual Fund": 6, "Edelweiss Mutual Fund": 47, "Fidelity Mutual Fund": 40, "Fortis Mutual Fund": 51,
    "Franklin Templeton Mutual Fund": 27, "GIC Mutual Fund": 8, "Goldman Sachs Mutual Fund": 49, "Groww Mutual Fund": 63, "HDFC Mutual Fund": 9,
    "Helios Mutual Fund": 76, "HSBC Mutual Fund": 37, "ICICI Prudential Mutual Fund": 20, "IDBI Mutual Fund": 57, "IL&F S Mutual Fund": 11,
    "IL&FS Mutual Fund (IDF)": 65, "ING Mutual Fund": 14, "Invesco Mutual Fund": 42, "ITI Mutual Fund": 70, "Jio BlackRock Mutual Fund": 82,
    "JM Financial Mutual Fund": 16, "JPMorgan Mutual Fund": 43, "Kotak Mahindra Mutual Fund": 17, "L&T Mutual Fund": 56, "LIC Mutual Fund": 18,
    "Mahindra Manulife Mutual Fund": 69, "Mirae Asset Mutual Fund": 45, "Morgan Stanley Mutual Fund": 19, "Motilal Oswal Mutual Fund": 55,
    "Navi Mutual Fund": 54, "Nippon India Mutual Fund": 21, "NJ Mutual Fund": 73, "Old Bridge Mutual Fund": 78, "PGIM India Mutual Fund": 58,
    "PineBridge Mutual Fund": 44, "PNB Mutual Fund": 34, "PPFAS Mutual Fund": 64, "Principal Mutual Fund": 10, "quant Mutual Fund": 13,
    "Quantum Mutual Fund": 41, "Samco Mutual Fund": 74, "SBI Mutual Fund": 22, "Shinsei Mutual Fund": 52, "Shriram Mutual Fund": 67,
    "Standard Chartered Mutual Fund": 2, "SUN F&C Mutual Fund": 24, "Sundaram Mutual Fund": 33, "Tata Mutual Fund": 25, "Taurus Mutual Fund": 26,
    "The Wealth Company Mutual Fund": 83, "Trust Mutual Fund": 72, "Unifi Mutual Fund": 79, "Union Mutual Fund": 61, "UTI Mutual Fund": 28,
    "WhiteOak Capital Mutual Fund": 71, "Zerodha Mutual Fund": 77, "Zurich India Mutual Fund": 29,
}


def amc_key(name: str) -> str:
    """Fund-house name as a comparable key: letters and digits only, 'mutual fund' dropped ("Axis Mutual Fund" and "AXIS MUTUAL FUND" agree)."""
    s = re.sub(r"[^a-z0-9]+", "", re.sub(r"mutual\s*fund", "", unicodedata.normalize("NFKD", name).lower()))
    return s or re.sub(r"[^a-z0-9]+", "", name.lower())


AMC_BY_KEY: Dict[str, int] = {amc_key(n): i for n, i in AMC_IDS.items()}


_HOUSE_WORDS = re.compile(r"\b(?:mutual\s+fund|mf|asset\s+management|asset\s+managers|amc|company|limited|ltd|private|pvt)\b")


def house_stem(name: str) -> str:
    """A fund-house name reduced to its distinctive words: lower case, punctuation gone, 'Mutual Fund' / 'Asset Management' / 'Limited' words dropped.
    'Trust Mutual Fund' -> 'trust', 'PGIM India Mutual Fund' -> 'pgim india', 'ASK MUTUAL FUND' -> 'ask'."""
    t = re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", name).lower().replace("&", " and "))
    return re.sub(r"\s+", " ", _HOUSE_WORDS.sub(" ", t)).strip()


EXCLUDED_STEMS = frozenset(house_stem(n) for n in MF_EXCLUDED_AMCS)


def is_excluded_amc(name: str) -> bool:
    """True when the fund house is on config.MF_EXCLUDED_AMCS. The WHOLE distinctive name must equal an entry (so 'Trust' never matches 'Trustline' or
    'Union', 'ITI' never matches 'ITI' inside another word, and 'NJ' never matches 'NJ' inside a longer name)."""
    return house_stem(name) in EXCLUDED_STEMS


def parse_amc_ids(page: str) -> Dict[str, int]:
    """Fund-house ids from the HTML of AMFI's NAV history page (it embeds {"mfId":"53","mfName":"Axis Mutual Fund"} for the dropdown)."""
    text = page.replace('\\"', '"').replace("\\u0026", "&")
    return {re.sub(r"\s+", " ", n).strip(): int(i) for i, n in re.findall(r'"mfId":"(\d+)","mfName":"([^"]*)"', text)}


# ====================================================================================== parsing AMFI's files

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
CAT_RE = re.compile(r"^((?:open|close|closed|interval)\b[^();]*?)\s*\((.*)\)\s*$", re.I)
ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_date_cache: Dict[str, Optional[date]] = {}


def parse_date(s: str) -> Optional[date]:
    """'19-Oct-2026' (AMFI) -> date, independent of locale; None when it is not a real date."""
    s = s.strip()
    if s in _date_cache:
        return _date_cache[s]
    out: Optional[date] = None
    p = s.split("-")
    if len(p) == 3 and p[0].isdigit() and p[2].isdigit() and p[1][:3].lower() in MONTHS:
        try:
            out = date(int(p[2]), MONTHS[p[1][:3].lower()], int(p[0]))
        except ValueError:
            out = None
    if len(_date_cache) < 20000:
        _date_cache[s] = out
    return out


def parse_nav(s: str) -> Optional[float]:
    """A positive finite NAV, or None for 'N.A.', '-', blanks, text, zero or negative numbers."""
    try:
        v = float(s.strip())
    except ValueError:
        return None
    return v if math.isfinite(v) and v > 0 else None


@dataclass
class Scheme:
    code: int
    name: str
    amc: str
    category: str
    scheme_type: str
    plan: str
    option_class: str
    option_label: str
    family: str
    isin: Optional[str]
    isin_reinvest: Optional[str]
    nav: Optional[float]
    nav_date: Optional[date]


@dataclass
class Parsed:
    schemes: List[Scheme] = field(default_factory=list)
    skipped: Dict[str, int] = field(default_factory=dict)   # what was left out or left blank, and how many
    header_ok: bool = False
    lines: int = 0

    def skip(self, why: str) -> None:
        self.skipped[why] = self.skipped.get(why, 0) + 1

    @property
    def newest(self) -> Optional[date]:
        return max((s.nav_date for s in self.schemes if s.nav_date), default=None)


def split_category(line: str) -> Optional[Tuple[str, str]]:
    """'Open Ended Schemes(Equity Scheme - Mid Cap Fund)' -> ('Open Ended', 'Equity Scheme - Mid Cap Fund'); None when the line is not a section header."""
    m = CAT_RE.match(line.strip())
    if not m:
        return None
    kind = re.sub(r"\s*schemes?$", "", re.sub(r"\s+", " ", m.group(1)).strip(), flags=re.I).strip()
    kind = {"Close": "Close Ended", "Closed": "Closed Ended", "Interval": "Interval Fund"}.get(kind, kind)
    return kind, re.sub(r"\s+", " ", m.group(2)).strip()


_IDCW = re.compile(r"idcw|idwc|dividend|income\s+distribution|payout|reinvest", re.I)   # "IDWC" is AMFI's own typo for IDCW (task #281)
# Task #281: "Cumulative" is the older word for the Growth option (FMPs, ICICI's ELSS series): units are never paid out. A plan for unclaimed redemption or
# IDCW amounts holds money investors did not collect; it is not an option anybody invests in, so it is never read as IDCW or Growth.
_GROWTH = re.compile(r"growth|cumulative", re.I)
_UNCLAIMED = re.compile(r"unclaimed", re.I)
UNCLAIMED = "Unclaimed amounts"


def clean_plan(raw: str, name: str) -> str:
    t = raw.lower()
    if "direct" in t:
        return "Direct"
    if "regular" in t:
        return "Regular"
    n = name.lower()
    if re.search(r"\bdirect\b", n):
        return "Direct"
    if re.search(r"\bregular\b", n):
        return "Regular"
    return "Unspecified"


def clean_option(raw: str, name: str) -> Tuple[str, str]:
    """(class, label). Class is Growth, IDCW (dividend / payout / reinvestment, which change the NAV) or Other (AMFI states no option, or a bonus option).
    AMFI's option column decides; the name is read only when the column is blank, and only its last ' - ' part (a fund can be called 'Dividend Yield Fund')."""
    raw = re.sub(r"\s+", " ", raw).strip()
    if raw:
        if _UNCLAIMED.search(raw):
            return "Other", raw
        if _IDCW.search(raw):
            return "IDCW", raw
        if _GROWTH.search(raw):
            return "Growth", raw
        return "Other", raw
    last = re.split(r"\s[-–]\s", name)[-1].strip().lower() if re.search(r"\s[-–]\s", name) else ""
    if last and _UNCLAIMED.search(last):
        return "Other", UNCLAIMED
    if last and _IDCW.search(last):
        return "IDCW", "IDCW"
    if re.fullmatch(r"(direct |regular )?(plan )?(growth|cumulative)( option| plan)?", last):
        return "Growth", "Growth"
    return "Other", "Not stated"


_ETF_CAT = re.compile(r"\bETFs?\b|exchange\s+traded", re.I)
_LIQUID_ETF = re.compile(r"liquid|overnight|1\s*d\s+rate", re.I)
# "IDCW" anywhere, or "Dividend" as the option part after the last dash; never "Dividend" inside an index's name ("BSE 500 Dividend Leaders 50 ETF")
_NAME_IDCW = re.compile(r"\b(?:idcw|idwc)\b|[\-–]\s*dividend(?:\s+option)?\s*$", re.I)


def is_etf_category(category: str) -> bool:
    """AMFI files every exchange traded fund under a category that names ETFs ("Other Scheme - Other ETFs", "Exchange Traded Funds (ETFs) - Equity ETF")."""
    return bool(_ETF_CAT.search(category or ""))


def etf_plan_option(name: str, option_class: str, option_label: str, nav: Optional[float] = None) -> Tuple[str, str, str]:
    """Task #281: an ETF's units trade on the exchange; there is no Direct or Regular plan, and AMFI's columns for some fund houses still say "Regular Plan;
    IDCW" (SBI's ETFs). Read as stated, those ETFs got no returns ("IDCW") and a plan they do not have. An ETF is a payout option only when AMFI lists a
    separate IDCW code for it (the name says IDCW, e.g. "SBI NIFTY 1D Rate Liquid ETF - IDCW"), when AMFI's own column says IDCW for a liquid / overnight
    ETF, or when a liquid / overnight ETF's NAV is held at exactly 1,000 (its income is paid out every day, so NAV-to-NAV change is not its return).
    Every other ETF's NAV carries its whole return: it reads as Growth. Returns (plan, option class, label)."""
    liquid = bool(_LIQUID_ETF.search(name or ""))
    if _NAME_IDCW.search(name or "") or (liquid and (option_class == "IDCW" or (nav is not None and abs(nav - 1000.0) < 1e-9))):
        return "Unspecified", "IDCW", "IDCW"
    return "Unspecified", "Growth", "Growth"


def _fold(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").lower().replace("&", " and ")).strip()


def option_from_nav_name(nav_name: str, base_name: Optional[str]) -> Tuple[str, str]:
    """Task #281: the option stated in AMFI's scheme master name ("Scheme NAV Name"). When that name starts with the scheme's own name ("Scheme Name"), the
    words after it are only plan and option words, however they are joined ("Motilal Oswal Midcap Fund-Regular Plan-Growth Option", "... Fund- Regular Plan
    Growth", "... Fund - Direct Plan Cumulative Option"), so they are read whole. Otherwise the name is read as the NAV file's name is (its last ' - ' part)."""
    base, full = _fold(base_name or ""), _fold(nav_name)
    if base and full.startswith(base + " "):
        tail = full[len(base):].strip()
        if _UNCLAIMED.search(tail):
            return "Other", UNCLAIMED
        if re.search(r"\bbonus\b", tail):                  # "Growth Plan - Bonus Option" is the bonus option, not the growth one
            return "Other", "Bonus"
        if _IDCW.search(tail):
            return "IDCW", "IDCW"
        if re.search(r"\b(growth|cumulative)\b", tail):
            return "Growth", "Growth"
        return "Other", "Not stated"
    return clean_option("", nav_name)


_FREQ = r"(?:monthly|quarterly|weekly|daily|annual|annually|yearly|half[ -]?yearly|fortnightly|periodic|bi[ -]?monthly)"
_STEM = [
    re.compile(r"\b(?:payout|reinvestment|reinvest)\s+of\s+"),
    re.compile(rf"\b(?:{_FREQ}\s+)?(?:idcw|income distribution cum capital withdrawal|income distribution cum capital withdrawl|income distribution|dividend)\b(?:\s+(?:payout|reinvestment|reinvest|option|plan|sweep))*"),
    re.compile(r"\b(?:growth|bonus)\b(?:\s+(?:option|plan|payout|reinvestment|reinvest))*"),
    re.compile(r"\b(?:direct|regular)\b(?:\s+plan)?"),
    re.compile(r"\b(?:payout|reinvestment|reinvest)\b"),
]


def family_stem(name: str) -> str:
    """The scheme name without its plan and option words, so 'X Fund - Direct Plan - Growth' and 'X Fund - Regular Plan - IDCW' share a stem.
    Frequencies are removed only when they sit next to IDCW ('Monthly IDCW'), never alone: 'Monthly Interval Plan' and 'Quarterly Interval Plan' differ."""
    s = re.sub(r"[^a-z0-9 ]+", " ", unicodedata.normalize("NFKD", name).lower())
    for rx in _STEM:
        s = rx.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


IST = timezone(timedelta(hours=5, minutes=30))
FUTURE_DAYS = 1   # a NAV may carry tomorrow's date near midnight; anything later is a typo in the file and is not stored


def latest_allowed(today: Optional[date] = None) -> date:
    """The latest NAV date accepted: today in India plus a day. A row dated later (a typo such as 2062) would otherwise become the 'newest' date and
    make every correct file look older than what is stored."""
    return (today or india_today()) + timedelta(days=FUTURE_DAYS)


def india_today() -> date:
    return datetime.now(IST).date()


def parse_navall(text: str, today: Optional[date] = None) -> Parsed:
    """Parse NAVAll.txt (also the layout of the history download, minus the history-only columns). Never raises on a bad line: it is counted in `skipped`.
    Schemes without a usable NAV are still listed (nav None). A line is left out only when it has no scheme code or the wrong number of fields."""
    out = Parsed()
    limit = latest_allowed(today)
    seen: Dict[int, int] = {}
    kind, category, amc = "", "", ""
    for raw in text.split("\n"):
        out.lines += 1
        line = raw.strip().lstrip("﻿")
        if not line:
            continue
        if line.lower().startswith("scheme code"):
            out.header_ok = True
            continue
        if ";" not in line:
            cat = split_category(line)
            if cat:
                kind, category = cat
            else:
                amc = re.sub(r"\s+", " ", line)
            continue
        f = [x.strip() for x in line.split(";")]
        if len(f) != 8 or not f[0].isdigit():
            out.skip("malformed line")
            continue
        if not (amc and category):
            out.skip("row before a fund house or category line")
            continue
        code, name = int(f[0]), re.sub(r"\s+", " ", f[3])
        if not name:
            out.skip("no scheme name")
            continue
        nav, nav_date = parse_nav(f[6]), parse_date(f[7])
        if nav_date is not None and nav_date > limit:
            out.skip("NAV dated in the future")
            nav, nav_date = None, None
        if nav is None:
            out.skip("no usable NAV (N.A., dash, blank or zero)")
        if nav is not None and nav_date is None:
            out.skip("NAV with an unreadable date")
            nav = None
        plan = clean_plan(f[4], name)
        opt, label = clean_option(f[5], name)
        if is_etf_category(category):          # task #281: an ETF has no Direct / Regular plan and is not a payout option unless AMFI lists one
            plan, opt, label = etf_plan_option(name, opt, label, nav)
        isin = f[1] if ISIN_RE.match(f[1]) else None
        isin2 = f[2] if ISIN_RE.match(f[2]) else None
        s = Scheme(code, name, amc, category, kind or "Open Ended", plan, opt, label, f"{amc_key(amc)}|{category}|{family_stem(name)}", isin, isin2,
                   nav, nav_date if nav is not None else None)
        if code in seen:
            out.skip("repeated scheme code (last line kept)")
            out.schemes[seen[code]] = s
        else:
            seen[code] = len(out.schemes)
            out.schemes.append(s)
    return out


def category_group(category: str) -> str:
    """'Equity Scheme - Mid Cap Fund' -> 'Equity Scheme' (the part before the first ' - ')."""
    return category.split(" - ")[0].strip() if " - " in category else category


# ====================================================================================== packed NAV series

def pack_series(days: Sequence[int], navs: Sequence[float]) -> bytes:
    """Ascending, unique day numbers (date ordinals) and NAVs -> zlib(count, day gaps as uint16, NAV changes as int64 in 1e-8 units). About 3 bytes a point."""
    gaps = array.array("H")
    steps = array.array("q")
    prev_day, prev = days[0], 0
    for d, v in zip(days, navs):
        gaps.append(d - prev_day)
        prev_day = d
        x = round(v * SCALE)
        steps.append(x - prev)
        prev = x
    if sys.byteorder == "big":   # stored little-endian everywhere
        gaps.byteswap()
        steps.byteswap()
    return zlib.compress(len(days).to_bytes(4, "little") + gaps.tobytes() + steps.tobytes(), 9)


def unpack_series(blob: bytes, first_day: int) -> Tuple[List[int], List[float]]:
    raw = zlib.decompress(blob)
    n = int.from_bytes(raw[:4], "little")
    gaps, steps = array.array("H"), array.array("q")
    gaps.frombytes(raw[4:4 + 2 * n])
    steps.frombytes(raw[4 + 2 * n:4 + 10 * n])
    if sys.byteorder == "big":
        gaps.byteswap()
        steps.byteswap()
    days, navs, d, x = [], [], first_day, 0
    for g, s in zip(gaps, steps):
        d += g
        x += s
        days.append(d)
        navs.append(x / SCALE)
    return days, navs


# ====================================================================================== returns, volatility, drawdown

HORIZONS = (("1m", 1, "1 month"), ("6m", 6, "6 months"), ("1y", 12, "1 year"), ("3y", 36, "3 years"), ("5y", 60, "5 years"))


def shift_months(d: date, months: int) -> date:
    """The date `months` earlier (day clamped to the month's end: 31 Mar minus one month is 28/29 Feb)."""
    y, m = divmod(d.year * 12 + d.month - 1 - months, 12)
    m += 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _fmt(d: date) -> str:
    return f"{d.day} {d.strftime('%b %Y')}"


FACE_STEPS = (10.0, 100.0, 1000.0)   # a scheme's unit face value moving, e.g. from ₹100 to ₹1,000: its NAV jumps by exactly that multiple overnight
FACE_TOLERANCE = 0.05


def continuous(days: List[int], navs: List[float]) -> List[float]:
    """The NAVs with face-value changes taken out, for working out returns and risk. When a scheme changes its unit's face value (ICICI Prudential
    Overnight Fund went from ₹100 to ₹1,000 a unit in August 2022), its NAV moves by 10×, 100× or 1,000× from one NAV day to the next: no fund earns
    or loses that in a day, so it is a change of unit, not a return. The NAVs before such a step are scaled by the same multiple, so returns, risk,
    SIP returns and falls measure what an investor's money did. The NAVs as AMFI published them are kept everywhere else."""
    out = list(navs)
    for i in range(len(out) - 1, 0, -1):
        a, b = out[i - 1], out[i]
        if a <= 0 or b <= 0:
            continue
        r = b / a
        for k in FACE_STEPS:
            for m in (k, 1.0 / k):
                if abs(r / m - 1) <= FACE_TOLERANCE:
                    out[:i] = [v * m for v in out[:i]]
                    break
            else:
                continue
            break
    return out


UNIT_RATIO_LIMIT = 8.0   # 8x in 5 years is 52% a year: no Indian mutual fund has done it, so a bigger move over 5 years or less is a change of unit


def unit_ratio(ratio: float, months: int) -> float:
    """End NAV / start NAV with a face-value change taken out, when only the two NAVs are known (most schemes keep no daily series; their returns come
    from the NAV on the start date and today's, see refresh_anchors). Over 5 years or less a fund cannot grow or shrink 8 times, so a ratio beyond
    that is a change of unit (10x, 100x or 1,000x): it is divided by the power of ten that brings it back into range. Longer horizons are left as they are."""
    if months > 60 or ratio <= 0:
        return ratio
    if ratio >= UNIT_RATIO_LIMIT:
        for k in (10.0, 100.0, 1000.0):   # the smallest multiple that brings it back into range
            if ratio / k < UNIT_RATIO_LIMIT:
                return ratio / k
    if ratio <= 1 / UNIT_RATIO_LIMIT:
        for k in (10.0, 100.0, 1000.0):
            if ratio * k > 1 / UNIT_RATIO_LIMIT:
                return ratio * k
    return ratio


def trailing_returns(days: List[int], navs: List[float], complete: bool) -> Dict[str, dict]:
    """Point-to-point returns to the last NAV, in percent. Start NAV = the latest NAV on or before the start date (one month, six months... earlier).
    Up to one year: (end / start - 1). Beyond one year: annualised, (end / start) ** (365 / days between the two NAV dates) - 1.
    A figure is None, with the reason, when the history does not reach back far enough or has a hole at the start date."""
    out: Dict[str, dict] = {}
    if not days:
        return {k: {"value": None, "kind": "cagr" if m > 12 else "absolute", "from": None, "why": "No NAV history is loaded for this scheme."} for k, m, _ in HORIZONS}
    end_day, end_nav = days[-1], navs[-1]
    end = date.fromordinal(end_day)
    for key, months, label in HORIZONS:
        kind = "cagr" if months > 12 else "absolute"
        target = shift_months(end, months).toordinal()
        i = bisect_right(days, target) - 1
        if i < 0:
            first = date.fromordinal(days[0])
            why = f"Younger than {label}: the first NAV on file is dated {_fmt(first)}." if complete else f"NAV history before {_fmt(first)} is not loaded yet."
            out[key] = {"value": None, "kind": kind, "from": None, "why": why}
        elif target - days[i] > MAX_STALE:
            out[key] = {"value": None, "kind": kind, "from": None, "why": f"No NAV within {MAX_STALE} days before the start date."}
        else:
            span = end_day - days[i]
            ratio = unit_ratio(end_nav / navs[i], months)   # a face-value change between the two NAVs is not a return
            val = (ratio ** (365.0 / span) - 1) * 100 if kind == "cagr" and span > 0 else (ratio - 1) * 100
            out[key] = {"value": val, "kind": kind, "from": date.fromordinal(days[i]), "why": None}
    return out


def volatility(days: List[int], navs: List[float], years: int, complete: bool) -> dict:
    """Annualised volatility: standard deviation (sample) of daily NAV changes over the last `years`, times the square root of 252.
    Saturday and Sunday NAVs (some debt funds publish them) are left out so every fund is measured per trading day; a holiday gap counts as one day."""
    if not days:
        return {"value": None, "why": "No NAV history is loaded for this scheme."}
    end = date.fromordinal(days[-1])
    target = shift_months(end, 12 * years).toordinal()
    i = bisect_right(days, target) - 1
    if i < 0:
        first = date.fromordinal(days[0])
        return {"value": None, "why": f"Younger than {years} year{'s' if years > 1 else ''}: the first NAV on file is dated {_fmt(first)}." if complete
                else f"NAV history before {_fmt(first)} is not loaded yet."}
    pts = [(days[j], navs[j]) for j in range(i, len(days)) if date.fromordinal(days[j]).weekday() < 5]
    rets = [b[1] / a[1] - 1 for a, b in zip(pts, pts[1:])]
    if len(rets) < 0.8 * 252 * years:
        return {"value": None, "why": "Too few NAVs in the period to measure it."}
    return {"value": statistics.stdev(rets) * math.sqrt(252) * 100, "why": None}


def max_drawdown(days: List[int], navs: List[float]) -> dict:
    """Largest fall from a NAV high to a later low over the stored history (since HISTORY_START or the scheme's launch; `since` says from when), in percent."""
    if len(days) < 30:
        return {"value": None, "why": "Too few NAVs to measure it."}
    peak_i, worst, w_peak, w_low = 0, 0.0, 0, 0
    for i, v in enumerate(navs):
        if v > navs[peak_i]:
            peak_i = i
        dd = v / navs[peak_i] - 1
        if dd < worst:
            worst, w_peak, w_low = dd, peak_i, i
    return {"value": worst * 100, "why": None, "peak": date.fromordinal(days[w_peak]), "trough": date.fromordinal(days[w_low]), "since": date.fromordinal(days[0])}


def metrics_for(days: List[int], navs: List[float], complete: bool) -> dict:
    navs = continuous(days, navs)   # a face-value change is not a return
    out = {"returns": trailing_returns(days, navs, complete), "vol1y": volatility(days, navs, 1, complete), "vol3y": volatility(days, navs, 3, complete),
           "mdd": max_drawdown(days, navs)}
    md, mv = month_ends(days, navs)
    out["dash"] = dashboard_figures(md, mv, days[-1], navs[-1]) if days else (None, None, None)
    return out


def metric_columns(m: dict) -> Tuple[Optional[float], ...]:
    r = m["returns"]
    return (r["1m"]["value"], r["6m"]["value"], r["1y"]["value"], r["3y"]["value"], r["5y"]["value"], m["vol1y"]["value"], m["vol3y"]["value"], m["mdd"]["value"])


# ====================================================================================== SIP returns, from month-end NAVs
#
# A monthly SIP is worked out the same way for every scheme, from ONE NAV a month: the last NAV of each calendar month ("month-end NAV").
#   instalments  one equal amount on the month-end NAV day of each of the 36 (60) calendar months BEFORE the month of the latest NAV; each buys
#                amount / NAV units. A month whose last NAV is more than MAX_STALE days before the month's last day counts as missing.
#   value        all the units at the latest NAV, on the latest NAV's day.
#   return       the yearly rate (XIRR) that makes the instalments grow into that value: sum(flow / (1 + r) ** (days from the first flow / 365)) = 0.
# No figure when any instalment month is missing (a younger scheme, a hole in the history). The figure is a rate per year, not a total.

MONTHLY_KEEP = 12 * 22        # month-end NAVs kept per scheme: every month since April 2006 with room to spare (was 63: five years of SIP instalments)
SIP_MONTHS = (36, 60)
FALL_MONTHS = 36             # the month-end fall is measured over the last 3 years, so funds of different ages are measured alike
FALL_MAX_HOLES = 3


def month_key(day: int) -> int:
    """Day number (date ordinal) -> month number (year * 12 + month - 1)."""
    d = date.fromordinal(day)
    return d.year * 12 + d.month - 1


def month_last_day(mk: int) -> int:
    y, m = divmod(mk, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1]).toordinal()


def month_ends(days: Sequence[int], navs: Sequence[float]) -> Tuple[List[int], List[float]]:
    """Ascending daily (days, NAVs) -> the last NAV of each calendar month (the current month's latest NAV included)."""
    od: List[int] = []
    ov: List[float] = []
    for d, v in zip(days, navs):
        if od and month_key(od[-1]) == month_key(d):
            od[-1], ov[-1] = d, v
        else:
            od.append(d)
            ov.append(v)
    return od, ov


def merge_months(*parts: Tuple[Sequence[int], Sequence[float]], keep: int = MONTHLY_KEEP) -> Tuple[List[int], List[float]]:
    """Several (days, NAVs) pieces -> one month-end series: per calendar month the NAV of the LATEST day seen; the newest `keep` months."""
    by: Dict[int, Tuple[int, float]] = {}
    for days, navs in parts:
        for d, v in zip(days, navs):
            k = month_key(d)
            if k not in by or d >= by[k][0]:
                by[k] = (d, v)
    ks = sorted(by)[-keep:]
    return [by[k][0] for k in ks], [by[k][1] for k in ks]


def xirr(flows: Sequence[Tuple[int, float]]) -> Optional[float]:
    """Yearly rate r (a fraction) that sets the present value of dated cash flows to zero, as a spreadsheet's XIRR does: sum(a / (1 + r) ** (t / 365)),
    t = days since the first flow. Newton's method, then bisection when it does not settle. None without both a payment and a receipt, or without a root."""
    if not flows:
        return None
    t0 = min(d for d, _ in flows)
    ts = [(d - t0) / 365.0 for d, _ in flows]
    amts = [a for _, a in flows]
    if not (any(a < 0 for a in amts) and any(a > 0 for a in amts)):
        return None

    def npv(r: float) -> float:
        return sum(a * (1.0 + r) ** -t for a, t in zip(amts, ts))

    r = 0.1
    for _ in range(60):
        try:
            y = npv(r)
            dy = sum(-t * a * (1.0 + r) ** (-t - 1.0) for a, t in zip(amts, ts))
        except (OverflowError, ZeroDivisionError):
            break
        if dy == 0 or not math.isfinite(y) or not math.isfinite(dy):
            break
        nr = r - y / dy
        if nr <= -1.0 or not math.isfinite(nr):
            break
        if abs(nr - r) < 1e-12:
            return nr
        r = nr
    lo, hi = -0.999999, 1.0
    try:
        flo, fhi = npv(lo), npv(hi)
        while flo * fhi > 0 and hi < 1e6:
            hi *= 4
            fhi = npv(hi)
    except (OverflowError, ZeroDivisionError):
        return None
    if flo * fhi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = npv(mid)
        if fm == 0 or hi - lo < 1e-13:
            return mid
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def sip_return(mdays: Sequence[int], mnavs: Sequence[float], end_day: int, end_nav: Optional[float], months: int) -> Optional[float]:
    """XIRR in percent a year of a monthly SIP of equal amounts over `months` months (see the rules above), or None when an instalment month is missing."""
    if not mdays or end_nav is None or end_nav <= 0:
        return None
    end_mk = month_key(end_day)
    by = {month_key(d): (d, v) for d, v in zip(mdays, mnavs)}
    flows: List[Tuple[int, float]] = []
    units = 0.0
    for mk in range(end_mk - months, end_mk):
        p = by.get(mk)
        if p is None or p[1] <= 0 or p[0] < month_last_day(mk) - MAX_STALE or p[0] >= end_day:
            return None
        units += 1.0 / p[1]
        flows.append((p[0], -1.0))
    flows.append((end_day, units * end_nav))
    r = xirr(flows)
    return None if r is None else r * 100


def fall_monthly(mdays: Sequence[int], mnavs: Sequence[float], end_day: int, end_nav: Optional[float], months: int = FALL_MONTHS) -> Optional[float]:
    """Largest fall (percent, 0 or negative) from a month-end NAV to a later month-end NAV (or the latest NAV) over the last `months` months.
    Needs the month-end of the first month and at most FALL_MAX_HOLES missing months, else None."""
    if end_nav is None or end_nav <= 0:
        return None
    end_mk = month_key(end_day)
    pts = [(month_key(d), v) for d, v in zip(mdays, mnavs) if end_mk - months <= month_key(d) < end_mk and v > 0]
    if not pts or pts[0][0] != end_mk - months or len(pts) < months - FALL_MAX_HOLES:
        return None
    peak, worst = pts[0][1], 0.0
    for v in [p[1] for p in pts] + [end_nav]:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst * 100


def dashboard_figures(mdays: Sequence[int], mnavs: Sequence[float], end_day: int, end_nav: Optional[float]) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """(SIP 3 years, SIP 5 years, month-end fall over 3 years) for one scheme. A face-value change in the month-end series is taken out first."""
    if mnavs:
        joined = continuous(list(mdays) + ([end_day] if end_nav else []), list(mnavs) + ([end_nav] if end_nav else []))
        mnavs, end_nav = joined[: len(mnavs)], (joined[-1] if end_nav else end_nav)
    return (sip_return(mdays, mnavs, end_day, end_nav, SIP_MONTHS[0]), sip_return(mdays, mnavs, end_day, end_nav, SIP_MONTHS[1]),
            fall_monthly(mdays, mnavs, end_day, end_nav))


def trim(days: List[int], navs: List[float]) -> Tuple[List[int], List[float]]:
    """Everything from HISTORY_START on is kept; only days before it (never in AMFI's own file, but a mirror may send them) are dropped."""
    cut = bisect_right(days, HISTORY_START.toordinal() - 1)
    return (days[cut:], navs[cut:]) if cut else (days, navs)


def thin(days: List[int], navs: List[float], cap: int) -> Tuple[List[int], List[float]]:
    """At most `cap` points for a chart, always keeping the first and the last (every n-th NAV counting back from the last)."""
    n = len(days)
    if n <= cap:
        return days, navs
    step = math.ceil((n - 1) / (cap - 1))
    idx = sorted(set(range(n - 1, -1, -step)) | {0})
    return [days[i] for i in idx], [navs[i] for i in idx]


# ====================================================================================== tolerant search

def tokens(s: str) -> List[str]:
    return [t for t in re.split(r"[^a-z0-9]+", unicodedata.normalize("NFKD", s).lower()) if t]


def within(a: str, b: str, k: int) -> bool:
    """a and b differ by at most k edits (insert, delete, replace, swap of neighbours)."""
    if abs(len(a) - len(b)) > k:
        return False
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1] and prev2 is not None:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > k:
            return False
        prev2, prev = prev, cur
    return prev[-1] <= k


JOINERS = frozenset({"and"})                     # a name's "&" is dropped by tokens(), so "and" is never required on either side
OPTIONAL_WORDS = frozenset({"fund", "funds", "scheme", "the"})


class SearchIndex:
    """Names and fund houses in memory (about 14,000 short strings) for typo- and space-tolerant search: 'hdfc mid cap', 'hdfcmidcap' and 'hdfc midcp' find HDFC Mid Cap."""

    def __init__(self, rows: Iterable[Sequence]):
        """rows: (code, name, fund house) or (code, name, fund house, fund size in lakh, all plans together; None when not known)."""
        self.codes: List[int] = []
        self.names: List[str] = []
        self.sizes: List[float] = []
        self.toks: List[List[str]] = []
        self.compact: List[str] = []
        vocab = set()
        for row in rows:
            code, name, amc = row[0], row[1], row[2]
            size = row[3] if len(row) > 3 else None
            t = tokens(f"{name} {amc}")
            self.codes.append(code)
            self.names.append(name)
            self.sizes.append(float(size) if size is not None and size > 0 else 0.0)
            self.toks.append(t)
            self.compact.append("".join(w for w in t if w not in JOINERS))   # 'Large & Mid Cap' and 'Large and Mid Cap' read alike
            vocab.update(w for w in t if len(w) >= 4)
        self.vocab = sorted(vocab)
        self._near: Dict[str, List[str]] = {}

    def near(self, word: str) -> List[str]:
        if word not in self._near:
            k = 1 if len(word) <= 6 else 2
            self._near[word] = [v for v in self.vocab if abs(len(v) - len(word)) <= k and within(word, v, k)][:40]
        return self._near[word]

    def search(self, query: str, limit: int = 5000) -> Optional[List[int]]:
        """Scheme codes best match first, or None when the query has no letters or digits (then there is nothing to search for).
        Every word of the query must match: as a whole word (best), the start of a word, or anywhere in the name with spaces ignored; a word that
        matches nothing anywhere is also tried as the nearest real words (one or two typos).
        Equal matches (every fund of a house matches 'quant' alike): the larger fund first (fund size, all plans together; a fund with no size after
        those with one), then the shorter name. Before, the shorter name alone decided, so 'quant' listed quant PSU, BFSI and Gilt before the house's
        largest funds, and a box that shows the first few never reached quant Small Cap. The plans and options of one fund share its size and name,
        so they stay together."""
        qt = tokens(query)
        if not qt:
            return None
        # task #281: "and" / "&" and filler words ("fund", "scheme") are optional: "Bank of India Banking and Financial Services Fund" finds "Bank of
        # India Banking & Financial Services Fund", and "Nifty 50 ETF Fund" still finds an ETF named without "Fund". A query of only such words is kept.
        kept = [t for t in qt if t not in JOINERS and t not in OPTIONAL_WORDS]
        qt = kept or qt
        qc = "".join(qt)
        alts: List[List[Tuple[str, float]]] = []
        for t in qt:
            a = [(t, 1.0)]
            if len(t) >= 4 and not any(t in c for c in self.compact):
                a += [(w, 0.8) for w in self.near(t)]
            alts.append(a)
        scored: List[Tuple[float, float, int, str, int]] = []
        for i, cn in enumerate(self.compact):
            tn = self.toks[i]
            total = 0.0
            for a in alts:
                best = 0.0
                for w, mult in a:
                    if w in tn:
                        s = 3.0
                    elif any(x.startswith(w) for x in tn):
                        s = 2.5
                    elif w in cn:
                        s = 1.5
                    else:
                        continue
                    best = max(best, s * mult)
                if not best:
                    total = 0.0
                    break
                total += best
            if total:
                if qc in cn:   # the whole query, spaces ignored: 'midcap' against 'Mid Cap'
                    total += 2 + (1 if cn.startswith(qc) else 0)
                scored.append((-total, -self.sizes[i], len(self.names[i]), self.names[i], self.codes[i]))
        scored.sort()
        return [s[4] for s in scored[:limit]]


# ====================================================================================== downloading AMFI's files

def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=30.0), follow_redirects=True, headers={"User-Agent": USER_AGENT})


async def _retry(fn, tries: int = 3, base: float = 3.0):
    """Run an async download, retrying transient failures (timeouts, resets, 5xx) with growing waits; the last error is raised."""
    for n in range(tries):
        try:
            return await fn()
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                raise
            if n == tries - 1:
                raise
            log.warning("AMFI download failed (%s); retrying", exc.__class__.__name__)
            await asyncio.sleep(base * (n + 1))


async def fetch_navall(client: httpx.AsyncClient) -> str:
    async def go():
        r = await client.get(NAVALL_URL)
        r.raise_for_status()
        return r.content.decode("utf-8", "replace")
    return await _retry(go)


async def fetch_history(client: httpx.AsyncClient, frm: date, to: date, amc_id: Optional[int], wanted: set) -> Optional[Tuple[Dict[int, Tuple[array.array, array.array]], dict]]:
    """AMFI's NAV history for one fund house (or, without amc_id, every fund house) between two dates, read as a stream. Keeps only the `wanted` scheme codes.
    Returns ({code: (day numbers, NAVs)}, stats), or None when AMFI answers with its web form instead of data (no records for that selection)."""
    params = {"frmdt": f"{frm.day:02d}-{frm.strftime('%b')}-{frm.year}", "todt": f"{to.day:02d}-{to.strftime('%b')}-{to.year}"}
    if amc_id is not None:
        params["mf"] = str(amc_id)

    async def go():
        series: Dict[int, Tuple[array.array, array.array]] = {}
        stats = {"rows": 0, "kept": 0, "bytes": 0, "badRows": 0}
        async with client.stream("GET", HISTORY_URL, params=params) as r:
            r.raise_for_status()
            first = True
            async for raw in r.aiter_lines():
                line = raw.strip()
                if not line:
                    continue
                if first:
                    first = False
                    if not line.lower().startswith("scheme code"):
                        return None
                    continue
                if ";" not in line:
                    continue
                f = line.split(";")
                stats["rows"] += 1
                if len(f) < 8 or not f[0].isdigit():
                    stats["badRows"] += 1
                    continue
                code = int(f[0])
                if code not in wanted:
                    continue
                nav, d = parse_nav(f[6]), parse_date(f[7])
                if nav is None or d is None:
                    stats["badRows"] += 1
                    continue
                pair = series.get(code)
                if pair is None:
                    pair = series[code] = (array.array("l"), array.array("d"))
                pair[0].append(d.toordinal())
                pair[1].append(nav)
                stats["kept"] += 1
            stats["bytes"] = r.num_bytes_downloaded
        return series, stats
    return await _retry(go)


def merge_points(*parts: Tuple[Sequence[int], Sequence[float]]) -> Tuple[List[int], List[float]]:
    """Several (days, NAVs) pieces into one ascending series, one NAV a day (a later piece wins for a repeated day)."""
    by_day: Dict[int, float] = {}
    for days, navs in parts:
        for d, v in zip(days, navs):
            by_day[d] = v
    ds = sorted(by_day)
    return ds, [by_day[d] for d in ds]


# ====================================================================================== the nightly refresh

HIST_WANTED = "active AND option_class = 'Growth' AND nav IS NOT NULL"   # the schemes whose returns are worked out (Growth options only)
# The schemes whose daily NAV series is KEPT: every active scheme, every plan and option (founder, 13 Nov 2026: five years of daily NAVs for all ~8,300
# active schemes, about 50 MB packed; it was the 100 hot schemes only while the database was a small free one). IDCW and other options keep their series for
# the NAV chart, but no return, SIP or drawdown is worked out from it (a payout lowers the NAV, so those numbers would mislead).
HIST_KEEP = "active AND nav IS NOT NULL"


def verdict(parsed: Parsed, stored: int, stored_newest: Optional[date], stored_active: int) -> Optional[str]:
    """Why a freshly downloaded file must NOT be applied, or None when it looks complete. Nothing stored is touched on a refusal."""
    n = len(parsed.schemes)
    if not parsed.header_ok:
        return "the file does not start with AMFI's column header (not the NAV file)"
    if n == 0:
        return "no scheme rows could be read"
    bad = sum(v for k, v in parsed.skipped.items() if k in ("malformed line", "row before a fund house or category line", "no scheme name"))
    if bad > 0.02 * parsed.lines:
        return f"{bad} of {parsed.lines} lines could not be read (more than 2%)"
    newest = parsed.newest
    if newest is None:
        return "no scheme has a readable NAV date"
    if stored and n < MIN_KEEP_RATIO * stored:
        return f"the file lists {n} schemes but {stored} are stored (less than {int(MIN_KEEP_RATIO * 100)}%)"
    if stored_newest and newest < stored_newest:
        return f"the newest NAV date in the file ({newest}) is older than the one stored ({stored_newest})"
    if stored_active:
        active = sum(1 for s in parsed.schemes if s.nav_date and (newest - s.nav_date).days <= ACTIVE_DAYS)
        if active < MIN_KEEP_RATIO * stored_active:
            return f"only {active} schemes have a current NAV but {stored_active} had one before (less than {int(MIN_KEEP_RATIO * 100)}%)"
    return None


UPSERT = """
INSERT INTO mf_schemes (code, name, isin, isin_reinvest, amc, scheme_type, category, plan, option_class, option_label, family, nav, nav_date, last_seen)
SELECT * FROM unnest($1::int[], $2::text[], $3::text[], $4::text[], $5::text[], $6::text[], $7::text[], $8::text[], $9::text[], $10::text[], $11::text[],
                     $12::float8[], $13::date[], $14::date[])
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name, isin = EXCLUDED.isin, isin_reinvest = EXCLUDED.isin_reinvest, amc = EXCLUDED.amc, scheme_type = EXCLUDED.scheme_type,
    category = EXCLUDED.category, plan = EXCLUDED.plan, option_class = EXCLUDED.option_class, option_label = EXCLUDED.option_label, family = EXCLUDED.family,
    prev_nav  = CASE WHEN EXCLUDED.nav IS NOT NULL AND mf_schemes.nav_date IS NOT NULL AND EXCLUDED.nav_date > mf_schemes.nav_date THEN mf_schemes.nav ELSE mf_schemes.prev_nav END,
    prev_date = CASE WHEN EXCLUDED.nav IS NOT NULL AND mf_schemes.nav_date IS NOT NULL AND EXCLUDED.nav_date > mf_schemes.nav_date THEN mf_schemes.nav_date ELSE mf_schemes.prev_date END,
    nav       = CASE WHEN EXCLUDED.nav IS NULL THEN mf_schemes.nav WHEN mf_schemes.nav_date IS NULL OR EXCLUDED.nav_date >= mf_schemes.nav_date THEN EXCLUDED.nav ELSE mf_schemes.nav END,
    nav_date  = CASE WHEN EXCLUDED.nav IS NULL THEN mf_schemes.nav_date WHEN mf_schemes.nav_date IS NULL OR EXCLUDED.nav_date >= mf_schemes.nav_date THEN EXCLUDED.nav_date ELSE mf_schemes.nav_date END,
    last_seen = EXCLUDED.last_seen, updated_at = now()
"""
HIST_UPSERT = """
INSERT INTO mf_history (code, n, d0, d1, blob, complete, source, updated_at) VALUES ($1, $2, $3, $4, $5, $6, $7, now())
ON CONFLICT (code) DO UPDATE SET n = EXCLUDED.n, d0 = EXCLUDED.d0, d1 = EXCLUDED.d1, blob = EXCLUDED.blob, complete = EXCLUDED.complete, source = EXCLUDED.source, updated_at = now()
"""
METRICS_UPDATE = """UPDATE mf_schemes SET has_hist = true, r1m = $2, r6m = $3, r1y = $4, r3y = $5, r5y = $6, vol1y = $7, vol3y = $8, mdd = $9, metrics_date = $10,
    prev_nav = CASE WHEN nav_date = $10 AND $11::float8 IS NOT NULL THEN $11 ELSE prev_nav END,
    prev_date = CASE WHEN nav_date = $10 AND $11::float8 IS NOT NULL THEN $12 ELSE prev_date END,
    sip3y = $13, sip5y = $14, mdd3y_m = $15 WHERE code = $1"""
MONTHLY_UPSERT = """INSERT INTO mf_monthly (code, days, navs, updated_at) VALUES ($1, $2::date[], $3::float8[], now())
    ON CONFLICT (code) DO UPDATE SET days = EXCLUDED.days, navs = EXCLUDED.navs, updated_at = now()"""


PREV_ONLY_UPDATE = """UPDATE mf_schemes SET prev_nav = CASE WHEN nav_date = $2 AND $3::float8 IS NOT NULL THEN $3 ELSE prev_nav END,
    prev_date = CASE WHEN nav_date = $2 AND $3::float8 IS NOT NULL THEN $4 ELSE prev_date END WHERE code = $1"""


async def _write_series(conn, items: List[Tuple[int, List[int], List[float], bool]]) -> None:
    """Store packed series and their worked-out numbers for (code, days, NAVs, complete) items; their month-end NAVs go to mf_monthly too.
    Only Growth options get returns, SIP figures and drawdown from their series; any other option (IDCW, bonus...) stores its series and its previous NAV
    (for the day change) and nothing else, because a payout lowers the NAV and a return worked out from it would be wrong."""
    hist, mets, months, prevs = [], [], {}, []
    growth = {r["code"] for r in await conn.fetch("SELECT code FROM mf_schemes WHERE code = ANY($1::int[]) AND option_class = 'Growth'", [i[0] for i in items])}
    for code, days, navs, complete in items:
        days, navs = trim(days, navs)
        hist.append((code, len(days), date.fromordinal(days[0]), date.fromordinal(days[-1]), pack_series(days, navs), complete, "amfi"))
        prev = (navs[-2], date.fromordinal(days[-2])) if len(days) > 1 else (None, None)   # the NAV before the last one gives the day change
        if code not in growth:
            prevs.append((code, date.fromordinal(days[-1]), *prev))
            continue
        m = metrics_for(days, navs, complete)
        mets.append((code, *metric_columns(m), date.fromordinal(days[-1]), *prev, *m["dash"]))
        months[code] = month_ends(days, continuous(days, navs))
    await conn.executemany(HIST_UPSERT, hist)
    if mets:
        await conn.executemany(METRICS_UPDATE, mets)
    if prevs:
        await conn.executemany(PREV_ONLY_UPDATE, prevs)
    if months:
        old = {r["code"]: ([d.toordinal() for d in r["days"]], list(r["navs"]))
               for r in await conn.fetch("SELECT code, days, navs FROM mf_monthly WHERE code = ANY($1::int[])", list(months))}
        rows = []
        for code, piece in months.items():
            d, v = merge_months(old.get(code, ([], [])), piece)
            rows.append((code, [date.fromordinal(x) for x in d], v))
        await conn.executemany(MONTHLY_UPSERT, rows)


async def _meta(conn, key: str) -> Optional[dict]:
    raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", key)
    return json.loads(raw) if isinstance(raw, str) else raw


async def _set_meta(conn, key: str, value: dict) -> None:
    await conn.execute("INSERT INTO mf_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()",
                       key, json.dumps(value, default=str))


async def record_run(store, cmd: str, info: dict) -> None:
    """One line per boot or nightly step (what ran, how it ended), readable at /api/mf/status: the host's logs are not reachable from outside."""
    try:
        async with store.pool.acquire() as conn:
            await _set_meta(conn, "run:" + cmd, {**info, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    except Exception:
        log.warning("could not record the %s result", cmd)


async def last_run_age_hours(store, cmd: str):
    """(hours since the step last ran, its status) from record_run, or (None, None) when it never ran."""
    try:
        async with store.pool.acquire() as conn:
            v = await _meta(conn, "run:" + cmd)
        at = datetime.fromisoformat(v["at"]) if v else None
        return ((datetime.now(timezone.utc) - at).total_seconds() / 3600, v.get("status")) if at else (None, None)
    except Exception:
        return None, None


async def _bump(store, newest: Optional[date]) -> None:
    """New data version: cached list and detail pages built from older data stop being served (their keys include the version)."""
    try:
        await store.redis.set("mf:ver", f"{newest}-{int(time.time())}")
    except Exception:
        log.warning("could not publish the mf data version to Redis")


async def refresh(store, settings=None, backfill_amc: Optional[str] = None, *, client: Optional[httpx.AsyncClient] = None) -> dict:
    """Nightly job (`python -m finlit.worker refresh-mf`, 21:10 IST): one download of NAVAll.txt, then a small write.

    1. The file is checked first (verdict): not AMFI's file, no rows, far fewer schemes than stored, or older than what is stored -> REFUSED, nothing changes.
    2. Every scheme's name, category and latest NAV are upserted (a missing or 'N.A.' NAV never overwrites a stored one; nothing is deleted).
    3. Today's NAV is appended to each stored history (the hot schemes') and their returns / volatility / drawdown are worked out again.
    4. If whole days were missed (the job did not run), AMFI's industry-wide history for just those days fills the hole.
    5. Every other Growth scheme gets its 1, 3 and 5 year returns worked out again from AMFI's history for just the three start dates (`refresh_anchors`).
       A scheme whose code changed in a takeover gets its earlier code's NAV history joined before its own (task #281, `finlit/mf_lineage.py`).
    6. Month-end NAVs: today's NAV is folded into every Growth scheme's month-end series, month-ends not read yet come from AMFI's history (a few each
       run until the full history is filled), and the SIP returns and month-end fall are worked out again (`refresh_monthly`).
    7. Fund size, expense ratio and the checklist are copied / worked out for the category table (`derive_dashboard`).
    8. The hot set is chosen and its pages are rebuilt (`refresh_hot`); the stored series of everything else is dropped.
    Fund houses on config.MF_EXCLUDED_AMCS are never loaded; their rows, if any, are deleted first (`prune_excluded`, idempotent).
    `backfill_amc` (an AMC id, name or 'all') additionally loads the full history (from HISTORY_START) for those fund houses: see `backfill`."""
    started = time.perf_counter()
    own = client is None
    client = client or make_client()
    try:
        text = await fetch_navall(client)
        parsed = parse_navall(text)
        pruned = await prune_excluded(store)   # rows of unlisted fund houses are removed first, so the checks below compare like with like
        dropped = drop_excluded(parsed)
        async with store.pool.acquire() as conn:
            # a NAV stored with a future date (a typo in an earlier file) is forgotten, so it can neither block this file nor outrank today's NAV
            res_fix = await conn.execute("UPDATE mf_schemes SET nav_date = NULL WHERE nav_date > $1", latest_allowed())
            future_fixed = int(res_fix.split()[-1])
            if future_fixed:
                log.warning("mf refresh: %d stored NAV dates were in the future and were cleared", future_fixed)
            stored = await conn.fetchrow("SELECT count(*) AS n, max(nav_date) AS newest, count(*) FILTER (WHERE active) AS act FROM mf_schemes")
            why = verdict(parsed, stored["n"], stored["newest"], stored["act"])
        if why:
            log.error("mf refresh refused: %s", why)
            return {"status": "refused", "reason": why, "parsed": len(parsed.schemes), "stored": stored["n"], "skipped": parsed.skipped}
        newest = parsed.newest
        res = await apply_navall(store, parsed, newest)
        res["futureDatesCleared"] = future_fixed
        res["excludedSchemesSkipped"], res["excludedRowsPruned"] = dropped, pruned
        res["gapDays"] = await _repair_gaps(store, client, res.pop("_gap_since", None), newest)
        if backfill_amc:
            res["backfill"] = await backfill(store, settings, amc=backfill_amc, client=client)
        res["anchors"] = await refresh_anchors(store, client, newest)
        res["lineage"] = await _guarded("lineage", _lineage(store, client))   # task #281: history across a takeover's new codes, before the month-ends
        res["monthly"] = await _guarded("monthly", refresh_monthly(store, client, newest))
        res["dashboard"] = await _guarded("dashboard", derive_dashboard(store))
        res["hot"] = await refresh_hot(store, client)
        res["late"] = await _guarded("late", late_schemes(store))   # task #656: who has not published the day's NAV yet
        await _bump(store, newest)
        res["seconds"] = round(time.perf_counter() - started, 1)
        return res
    finally:
        if own:
            await client.aclose()


async def late_schemes(store, sample: int = 25) -> dict:
    """Task #656: the schemes still publishing whose latest NAV is older than the NAV in use, after a refresh: how many, and the first few by fund house,
    so the job's result (and the admin report) names them. The next run (the night ones every 1.5 h, then the morning retry) picks them up."""
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(f"""WITH u AS (SELECT {screen_spec.NAV_IN_USE} AS d)
                                    SELECT s.code, s.amc, s.nav_date, u.d FROM mf_schemes s, u WHERE s.active AND s.nav_date < u.d
                                    ORDER BY s.amc, s.code""")  # nosec B608 - fixed SQL text, no input
    if rows:
        log.warning("mf refresh: %d schemes still publishing are on an older NAV than %s", len(rows), rows[0]["d"])
    return {"count": len(rows), "navInUse": iso(rows[0]["d"]) if rows else None,
            "schemes": [{"code": r["code"], "amc": r["amc"], "navDate": iso(r["nav_date"])} for r in rows[:sample]]}


async def apply_nav_names(conn) -> int:
    """Task #256: AMFI's NAV file leaves the Plan and Option columns blank for some fund houses and names those schemes only "HSBC Small Cap Fund", so plan
    and option read "not stated" (and returns, chart and score were withheld). AMFI's scheme master names every code in full ("HSBC Small Cap Fund -
    Direct Growth"; kept in mf_facts.nav_name by the disclosure job). Read the plan and option from that name, the same way as from the NAV file's own
    name; only what the NAV file did not state is filled, never overwritten. Returns how many schemes changed."""
    rows = await conn.fetch("SELECT s.code, s.plan, s.option_class, s.option_label, s.category, f.nav_name, f.base_name FROM mf_schemes s JOIN mf_facts f USING (code) "
                            "WHERE f.nav_name IS NOT NULL AND (s.plan = 'Unspecified' OR s.option_label = 'Not stated')")
    ups = []
    for r in rows:
        if is_etf_category(r["category"]):     # task #281: an ETF's plan and option are settled when the NAV file is read (etf_plan_option)
            continue
        plan = r["plan"] if r["plan"] != "Unspecified" else clean_plan("", r["nav_name"])
        # task #281: the words after the scheme's own name, however AMFI joins them ("Fund-Regular Plan-Growth Option")
        oc, ol = (r["option_class"], r["option_label"]) if r["option_label"] != "Not stated" else option_from_nav_name(r["nav_name"], r["base_name"])
        if (plan, oc, ol) != (r["plan"], r["option_class"], r["option_label"]):
            ups.append((r["code"], plan, oc, ol))
    if ups:
        await conn.executemany("UPDATE mf_schemes SET plan = $2, option_class = $3, option_label = $4, updated_at = now() WHERE code = $1", ups)
    return len(ups)


async def apply_navall(store, parsed: Parsed, newest: date) -> dict:
    """Write an accepted file (see refresh). Everything is one transaction: a failure leaves the previous data exactly as it was."""
    drop_excluded(parsed)   # normally done by refresh already; a direct call must not store them either
    ss = parsed.schemes
    cols = list(zip(*[(s.code, s.name, s.isin, s.isin_reinvest, s.amc, s.scheme_type, s.category, s.plan, s.option_class, s.option_label, s.family, s.nav, s.nav_date, newest)
                      for s in ss]))
    appended = 0
    gap_since: Optional[date] = None
    async with store.pool.acquire() as conn, conn.transaction():
        before = await conn.fetchval("SELECT count(*) FROM mf_schemes")
        prev_meta = await _meta(conn, "refresh") or {}
        await conn.execute(UPSERT, *[list(c) for c in cols])
        named = await apply_nav_names(conn)   # task #256: plan and option from AMFI's scheme master where the NAV file states neither
        await conn.execute("UPDATE mf_schemes SET active = (nav_date IS NOT NULL AND nav_date >= $1::date - $2::int)", newest, ACTIVE_DAYS)
        # Schemes whose newest NAV is later than the last stored day of their history (every active scheme once the backfill has run): append it.
        # A scheme with no stored history yet gets its 1 and 5 year figures from refresh_anchors instead.
        rows = await conn.fetch("""SELECT s.code, s.amc, s.nav, s.nav_date, h.blob, h.d0, h.d1, h.complete FROM mf_schemes s JOIN mf_history h USING (code)
                                   WHERE s.active AND s.nav IS NOT NULL AND s.nav_date > h.d1""")
        items = []
        for r in rows:
            nd = r["nav_date"].toordinal()
            days, navs = unpack_series(bytes(r["blob"]), r["d0"].toordinal())
            if days[-1] == nd and navs[-1] == r["nav"]:
                continue
            if nd - days[-1] > 4 and (newest.toordinal() - nd) <= ACTIVE_DAYS:
                gap_since = min(gap_since or r["d1"], r["d1"])
            days, navs = merge_points((days, navs), ([nd], [r["nav"]]))
            items.append((r["code"], days, navs, bool(r["complete"])))
            appended += 1
            if len(items) >= 300:   # written in batches: holding every series as Python lists at once needs hundreds of MB
                await _write_series(conn, items)
                items = []
        if items:
            await _write_series(conn, items)
        # Whole days were missed only when the previous run's newest date is itself more than 4 days old: then many schemes show the same hole.
        prev_newest = date.fromisoformat(prev_meta["navDate"]) if prev_meta.get("navDate") else None
        if not (prev_newest and (newest - prev_newest).days > 4):
            gap_since = None
        active = await conn.fetchval("SELECT count(*) FROM mf_schemes WHERE active")
        total = await conn.fetchval("SELECT count(*) FROM mf_schemes")
        with_hist = await conn.fetchval("SELECT count(*) FROM mf_history")
        res = {"status": "ok", "navDate": newest.isoformat(), "schemesInFile": len(ss), "schemesStored": total, "newSchemes": total - before, "active": active,
               "withHistory": with_hist, "historyAppended": appended, "skipped": parsed.skipped, "planOptionFromMaster": named,
               "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "_gap_since": gap_since}
        await _set_meta(conn, "refresh", {k: v for k, v in res.items() if not k.startswith("_")})
    return res


async def _repair_gaps(store, client, since: Optional[date], newest: date) -> int:
    """Fill NAV days a missed run left out, from AMFI's history for every fund house, 20 days at a time (about 15 MB each). Returns the days covered."""
    if since is None:
        return 0
    start, covered = since + timedelta(days=1), 0
    async with store.pool.acquire() as conn:
        wanted = {r["code"] for r in await conn.fetch(f"SELECT code FROM mf_schemes WHERE {HIST_KEEP} AND code IN (SELECT code FROM mf_history)")}  # nosec B608 - fixed column list and constant filter, no input
    pieces: Dict[int, List[Tuple[array.array, array.array]]] = {}
    while start <= newest and covered < 120:
        end = min(newest, start + timedelta(days=19))
        got = await fetch_history(client, start, end, None, wanted)
        if got:
            for code, pair in got[0].items():
                pieces.setdefault(code, []).append(pair)
        covered += (end - start).days + 1
        start = end + timedelta(days=1)
    if not pieces:
        return 0
    async with store.pool.acquire() as conn, conn.transaction():
        rows = await conn.fetch("SELECT code, blob, d0, complete FROM mf_history WHERE code = ANY($1::int[])", list(pieces))
        items = []
        for r in rows:
            days, navs = unpack_series(bytes(r["blob"]), r["d0"].toordinal())
            days, navs = merge_points((days, navs), *pieces[r["code"]])
            items.append((r["code"], days, navs, bool(r["complete"])))
        for i in range(0, len(items), 300):
            await _write_series(conn, items[i:i + 300])
    return covered


async def rebuild(store, batch: int = 300) -> int:
    """Work out every stored scheme's returns, volatility, drawdown and day change again from its stored series (no download). Run after the maths changes."""
    n = 0
    async with store.pool.acquire() as conn:
        codes = [r["code"] for r in await conn.fetch("SELECT code FROM mf_history ORDER BY code")]
    for i in range(0, len(codes), batch):
        async with store.pool.acquire() as conn, conn.transaction():
            items = []
            for r in await conn.fetch("SELECT code, blob, d0, complete FROM mf_history WHERE code = ANY($1::int[])", codes[i:i + batch]):
                days, navs = unpack_series(bytes(r["blob"]), r["d0"].toordinal())
                items.append((r["code"], days, navs, bool(r["complete"])))
            await _write_series(conn, items)
            n += len(items)
    # every other scheme's SIP figures from its stored month-end NAVs (no download), then fund size, expense ratio and the checklist
    async with store.pool.acquire() as conn:
        newest = await conn.fetchval("SELECT max(nav_date) FROM mf_schemes")
    if newest:
        await refresh_monthly(store, None, newest)
    await derive_dashboard(store)
    await _bump(store, None)
    return n


# ====================================================================================== unlisted fund houses

def drop_excluded(parsed: Parsed) -> int:
    """Remove schemes of unlisted fund houses (config.MF_EXCLUDED_AMCS) from a parsed file; returns how many."""
    keep = [s for s in parsed.schemes if not is_excluded_amc(s.amc)]
    n = len(parsed.schemes) - len(keep)
    if n:
        parsed.schemes = keep
        parsed.skipped["scheme of an unlisted fund house"] = n
    return n


async def prune_excluded(store) -> int:
    """Delete what is stored for unlisted fund houses (schemes, their series, hot rows and the backfill record). Idempotent; touches only those houses."""
    async with store.pool.acquire() as conn, conn.transaction():
        gone = [r["amc"] for r in await conn.fetch("SELECT DISTINCT amc FROM mf_schemes") if is_excluded_amc(r["amc"])]
        n = 0
        if gone:
            n = await conn.fetchval("WITH d AS (DELETE FROM mf_schemes WHERE amc = ANY($1::text[]) RETURNING 1) SELECT count(*) FROM d", gone)
        marks = [r["amc_key"] for r in await conn.fetch("SELECT amc_key, amc FROM mf_backfill") if is_excluded_amc(r["amc"])]
        if marks:
            await conn.execute("DELETE FROM mf_backfill WHERE amc_key = ANY($1::text[])", marks)
    return n


# ====================================================================================== 1 year / 5 year figures for schemes without a stored series

async def refresh_anchors(store, client, newest: date) -> dict:
    """Keep the 1, 3 and 5 year returns of every active Growth scheme WITHOUT a stored series current, with three small downloads: AMFI's industry-wide
    history for the days around the 1, 3 and 5 year start dates. The figure is worked out exactly as for a stored series (`trailing_returns`: start NAV =
    the latest on or before the start date, at most MAX_STALE days back; 3 and 5 year = per year). If a download fails, the old figures stay with their
    old date (the 1 and 5 year ones are written together; the 3 year one on its own)."""
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("""SELECT s.code, s.nav, s.nav_date FROM mf_schemes s WHERE s.active AND s.option_class = 'Growth' AND s.nav IS NOT NULL
                                   AND NOT EXISTS (SELECT 1 FROM mf_history h WHERE h.code = s.code)""")
    out = {"schemes": len(rows), "updated": 0, "failed": []}
    if not rows:
        return out
    wanted = {r["code"] for r in rows}
    windows: Dict[str, Dict[int, Tuple[array.array, array.array]]] = {}
    for key, months in (("1y", 12), ("3y", 36), ("5y", 60)):
        t = shift_months(newest, months)
        try:
            got = await fetch_history(client, t - timedelta(days=ANCHOR_DAYS), t, None, wanted)
        except Exception as exc:   # a failed download must not stop the rest of the nightly job
            log.warning("mf anchors %s failed: %s", key, exc.__class__.__name__)
            got = None
        if got is None:
            out["failed"].append(key)
        else:
            windows[key] = got[0]
    # The previous NAV (the 1 day change) from AMFI's own history for the last week: the NAV file alone can miss a day when a fund house published late.
    try:
        got = await fetch_history(client, newest - timedelta(days=7), newest, None, wanted)
    except Exception as exc:
        log.warning("mf anchors 1d failed: %s", exc.__class__.__name__)
        got = None
    if got is None:
        out["failed"].append("1d")
    else:
        prevs = []
        for r in rows:
            pair = got[0].get(r["code"])
            before = [(d, v) for d, v in zip(pair[0], pair[1]) if d < r["nav_date"].toordinal()] if pair else []
            if before:
                d, v = max(before)
                prevs.append((r["code"], v, date.fromordinal(d)))
        async with store.pool.acquire() as conn:
            await conn.executemany("UPDATE mf_schemes SET prev_nav = $2, prev_date = $3 WHERE code = $1 AND (prev_date IS NULL OR $3::date >= prev_date)", prevs)
        out["previousNavs"] = len(prevs)
    if "1y" not in windows or "5y" not in windows:
        return out
    has3 = "3y" in windows
    upd = []
    for r in rows:
        end, vals = r["nav_date"].toordinal(), {}
        for key in windows:
            pair = windows[key].get(r["code"])
            days, navs = merge_points(([] if pair is None else pair[0], [] if pair is None else pair[1]), ([end], [r["nav"]]))
            ret = trailing_returns(days, continuous(days, navs), True)[key]
            vals[key] = ret["value"]
        upd.append((r["code"], vals["1y"], vals["5y"], r["nav_date"], vals.get("3y"), has3))
    async with store.pool.acquire() as conn, conn.transaction():
        await conn.executemany("""UPDATE mf_schemes SET r1y = $2, r5y = $3, metrics_date = $4, has_hist = (has_hist OR $2::float8 IS NOT NULL OR $3::float8 IS NOT NULL),
                                  r3y = CASE WHEN $6::boolean THEN $5::float8 ELSE r3y END,
                                  r1m = NULL, r6m = NULL, vol1y = NULL, vol3y = NULL, mdd = NULL WHERE code = $1""", upd)
    out["updated"] = len(upd)
    return out


LINEAGE_SECONDS = 240         # the nightly refresh-mf asks the mirror about earlier codes for at most this long; the rest are asked on the next runs


async def _lineage(store, client) -> dict:
    """Task #281: link schemes whose code changed in a takeover to their earlier code and join the history (finlit/mf_lineage.py); time-limited."""
    from .mf_lineage import link
    return await link(store, client, max_seconds=LINEAGE_SECONDS)


async def _guarded(step: str, job) -> dict:
    """Run one of the nightly job's later steps; its failure is reported in the result and never stops the steps after it."""
    try:
        return await job
    except Exception as exc:
        log.exception("mf %s step failed", step)
        return {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]}


# ====================================================================================== month-end NAVs (SIP returns) for every scheme

MONTH_WINDOW_DAYS = 8         # a month-end is read from AMFI's industry-wide history for the month's last 8 days (a month-end NAV may be 7 days early)
MONTH_FILL_SECONDS = 240      # the nightly refresh-mf (20-minute limit) starts no new month download after this long; the rest are read on the next runs
MONTH_DEEP_SECONDS = 1800     # backfill-mf (2-hour limit) reads the older month-ends (task #162) for at most this long, after its fund houses
BACKFILL_HOUSE_MINUTES = 80   # backfill-mf starts no new fund house after this long, so the run always ends inside its 2-hour limit; the rest go next run
MONTH_FILL_FAILS = 3          # ...and after this many failed downloads in a row (AMFI is down: nothing is hammered)
MONTH_BATCH = 1000


def _same(a: Optional[float], b: Optional[float]) -> bool:
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9)


async def refresh_monthly(store, client: Optional[httpx.AsyncClient], newest: date, *, max_seconds: float = MONTH_FILL_SECONDS) -> dict:
    """Keep every active Growth scheme's month-end NAVs (mf_monthly) and the figures worked out from them current.
    1. Month-ends not read yet (every month from HISTORY_START to the newest NAV's month; mf_meta 'monthly' remembers which were read) come from AMFI's
       industry-wide history for each month's last days: one download a month, newest first, at most `max_seconds` a run (after task #162 the older
       months, about 190 downloads of a few MB, are read over the next runs; afterwards one a month). No client: nothing is downloaded.
    2. Each scheme's stored month-ends, those downloads and its latest NAV (the current month) are merged (per month, the NAV of the latest day wins).
    3. Schemes without a stored daily series get their SIP 3 / 5 year figures and month-end fall worked out again (the hot ones get them from their
       daily series in _write_series, by the same rules)."""
    out: Dict[str, object] = {"status": "ok", "monthsRead": 0, "monthsFailed": 0, "monthsMissing": 0, "schemes": 0, "seriesWritten": 0, "figuresWritten": 0}
    end_mk = month_key(newest.toordinal())
    want_months = set(range(month_key(HISTORY_START.toordinal()), end_mk))   # every month since AMFI's history starts (task #162; was the last 60)
    async with store.pool.acquire() as conn:
        meta = await _meta(conn, "monthly") or {}
        wanted = {r["code"] for r in await conn.fetch(f"SELECT code FROM mf_schemes WHERE {HIST_WANTED}")}  # nosec B608 - constant filter, no input
    done = {int(m) for m in meta.get("read", []) if int(m) in want_months}
    pieces: Dict[int, Tuple[array.array, array.array]] = {}
    if client is not None and wanted:
        started, fails = time.perf_counter(), 0
        for mk in sorted(want_months - done, reverse=True):
            if time.perf_counter() - started > max_seconds or fails >= MONTH_FILL_FAILS:
                break
            last = month_last_day(mk)
            first = last - (MONTH_WINDOW_DAYS - 1)
            try:
                got = await fetch_history(client, date.fromordinal(first), date.fromordinal(last), None, wanted)
            except Exception as exc:   # a failed month is simply asked again next run
                log.warning("mf month-end %s failed: %s", mk, exc.__class__.__name__)
                got = None
            if got is None:
                fails += 1
                out["monthsFailed"] += 1   # type: ignore[operator]
                continue
            fails = 0
            for code, (ds, vs) in got[0].items():
                best = None
                for d, v in zip(ds, vs):
                    if first <= d <= last and (best is None or d > best[0]):
                        best = (d, v)
                if best:
                    p = pieces.get(code)
                    if p is None:
                        p = pieces[code] = (array.array("l"), array.array("d"))
                    p[0].append(best[0])
                    p[1].append(best[1])
            done.add(mk)
            out["monthsRead"] += 1   # type: ignore[operator]
    out["monthsMissing"] = len(want_months - done)
    after = 0
    while True:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("""SELECT s.code, s.nav, s.nav_date, s.sip3y, s.sip5y, s.mdd3y_m, m.days, m.navs,
                                              EXISTS (SELECT 1 FROM mf_history h WHERE h.code = s.code) AS series
                                       FROM mf_schemes s LEFT JOIN mf_monthly m ON m.code = s.code
                                       WHERE s.active AND s.option_class = 'Growth' AND s.nav IS NOT NULL AND s.code > $1 ORDER BY s.code LIMIT $2""", after, MONTH_BATCH)
        if not rows:
            break
        after = rows[-1]["code"]
        series_up, figs_up = [], []
        for r in rows:
            old = ([d.toordinal() for d in r["days"]], list(r["navs"])) if r["days"] else ([], [])
            end = r["nav_date"].toordinal()
            d, v = merge_months(old, pieces.get(r["code"], ((), ())), ([end], [r["nav"]]))
            if (d, v) != old:
                series_up.append((r["code"], [date.fromordinal(x) for x in d], v))
            if not r["series"]:
                figs = dashboard_figures(d, v, end, r["nav"])
                if not all(_same(a, b) for a, b in zip(figs, (r["sip3y"], r["sip5y"], r["mdd3y_m"]))):
                    figs_up.append((r["code"], *figs))
        async with store.pool.acquire() as conn, conn.transaction():
            if series_up:
                await conn.executemany(MONTHLY_UPSERT, series_up)
            if figs_up:
                await conn.executemany("UPDATE mf_schemes SET sip3y = $2, sip5y = $3, mdd3y_m = $4 WHERE code = $1", figs_up)
        out["schemes"] += len(rows)   # type: ignore[operator]
        out["seriesWritten"] += len(series_up)   # type: ignore[operator]
        out["figuresWritten"] += len(figs_up)   # type: ignore[operator]
    async with store.pool.acquire() as conn, conn.transaction():
        # a scheme that stopped publishing (or is no longer a Growth option with a NAV) keeps no month-ends and shows no SIP figure
        await conn.execute("""DELETE FROM mf_monthly m USING mf_schemes s WHERE s.code = m.code AND NOT (s.active AND s.option_class = 'Growth' AND s.nav IS NOT NULL)""")
        await conn.execute("""UPDATE mf_schemes SET sip3y = NULL, sip5y = NULL, mdd3y_m = NULL WHERE NOT (active AND option_class = 'Growth' AND nav IS NOT NULL)
                              AND (sip3y IS NOT NULL OR sip5y IS NOT NULL OR mdd3y_m IS NOT NULL)""")
        await _set_meta(conn, "monthly", {"read": sorted(done), "through": newest.isoformat(), "missing": out["monthsMissing"]})
    return out


# ====================================================================================== categories, the checklist, fund size and expense ratio
#
# AMFI files a scheme under a category line of its NAV file. Two generations of names are in use side by side ("Equity Scheme - Large Cap Fund" and
# "Equity Schemes - Large Cap Fund", "Debt Scheme - Low Duration Fund" and "Income/Debt Oriented Schemes - Ultra Short to Short Term Fund"), plus old
# category lines without a group ("ELSS", "Income", "Growth"). `classify` puts each name in one of five tabs and one sub-category, so one choice on the
# page covers both spellings. The page has the same table (frontend/src/lib/mfCategories.ts); keep the two in step.

TABS: Tuple[Tuple[str, str], ...] = (("equity", "Equity"), ("hybrid", "Hybrid"), ("debt", "Debt"), ("solution", "Solution Oriented"), ("other", "Others"))
TAB_KEYS = tuple(k for k, _ in TABS)


def _cnorm(s: str) -> str:
    t = unicodedata.normalize("NFKD", s or "").lower()
    t = re.sub(r"[’'`*]", "", t).replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


_GROUP_TABS: Tuple[Tuple[str, str], ...] = (
    (r"^equity schemes?\b", "equity"), (r"^hybrid schemes?\b", "hybrid"), (r"^(debt schemes?|income debt oriented schemes?)\b", "debt"),
    (r"^(solution oriented schemes?|childrens? funds?|life cycle funds?)\b", "solution"),
    (r"^(other schemes?|index funds?|exchange traded funds?|fund of funds|overseas fund of funds)\b", "other"),
)
_LEGACY: Dict[str, Tuple[str, str, str]] = {   # category lines without a group (older and closed-ended schemes)
    "elss": ("equity", "elss", "ELSS (Tax Savings)"), "growth": ("equity", "equity-other", "Equity - Other"),
    "income": ("debt", "fixed-term", "Fixed Term & Interval"), "gilt": ("debt", "gilt", "Gilt"), "liquid": ("debt", "liquid", "Liquid"),
    "money market": ("debt", "money-market", "Money Market"), "balanced": ("hybrid", "hybrid-other", "Hybrid - Other"),
}
_SUBS: Dict[str, Tuple[Tuple[str, str, str], ...]] = {
    "equity": (
        (r"\bcontra\b", "contra", "Contra"), (r"\bdividend yield\b", "dividend-yield", "Dividend Yield"), (r"\belss\b|\btax saver\b", "elss", "ELSS (Tax Savings)"),
        (r"\bflexi ?cap\b", "flexi-cap", "Flexi Cap"), (r"\bfocused\b", "focused", "Focused"), (r"\blarge and mid ?cap\b", "large-mid-cap", "Large & Mid Cap"),
        (r"\blarge ?cap\b", "large-cap", "Large Cap"), (r"\bmid ?cap\b", "mid-cap", "Mid Cap"), (r"\bmulti ?cap\b", "multi-cap", "Multi Cap"),
        (r"\bsmall ?cap\b", "small-cap", "Small Cap"), (r"\bsectoral\b|\bthematic\b", "sectoral-thematic", "Sectoral / Thematic"), (r"\bvalue\b", "value", "Value"),
        (r"", "equity-other", "Equity - Other")),
    "debt": (
        (r"\bovernight\b", "overnight", "Overnight"), (r"\bliquid\b", "liquid", "Liquid"), (r"\bultra short to short\b|\blow duration\b", "low-duration", "Low Duration"),
        (r"\bultra short\b", "ultra-short", "Ultra Short Duration"), (r"\bmoney market\b", "money-market", "Money Market"),
        (r"\bmedium to long\b", "medium-long-duration", "Medium to Long Duration"), (r"\bmedium (duration|term)\b", "medium-duration", "Medium Duration"),
        (r"\bshort (duration|term)\b", "short-duration", "Short Duration"), (r"\blong (duration|term)\b", "long-duration", "Long Duration"),
        (r"\bdynamic (bond|term)\b", "dynamic-bond", "Dynamic Bond"), (r"\bcorporate bond\b", "corporate-bond", "Corporate Bond"),
        (r"\bcredit risk\b", "credit-risk", "Credit Risk"), (r"\bbanking and psu\b", "banking-psu", "Banking & PSU"),
        (r"\b10 ?year\b|\bconstant (duration|maturity)\b", "gilt-10y", "Gilt, 10-year Constant Duration"), (r"\bgilt\b", "gilt", "Gilt"),
        (r"\bfloat(er|ing)\b", "floater", "Floater"), (r"\bfixed term\b|\binterval\b", "fixed-term", "Fixed Term & Interval"), (r"", "debt-other", "Debt - Other")),
    "hybrid": (
        (r"\bconservative\b", "conservative-hybrid", "Conservative Hybrid"), (r"\bbalanced hybrid\b", "balanced-hybrid", "Balanced Hybrid"),
        (r"\bbalanced advantage\b|\bdynamic asset allocation\b", "balanced-advantage", "Balanced Advantage / Dynamic Asset Allocation"),
        (r"\baggressive\b", "aggressive-hybrid", "Aggressive Hybrid"), (r"\bmulti asset\b", "multi-asset", "Multi Asset Allocation"),
        (r"\barbitrage\b", "arbitrage", "Arbitrage"), (r"\bequity savings\b", "equity-savings", "Equity Savings"), (r"", "hybrid-other", "Hybrid - Other")),
    "solution": (
        (r"\bretirement\b", "retirement", "Retirement"), (r"\bchild", "childrens", "Children's"), (r"\blife cycle\b", "life-cycle", "Life Cycle"),
        (r"", "solution-other", "Solution Oriented - Other")),
    "other": (   # matched against the whole name: the group says as much as the rest here
        (r"\bgold\b", "gold-etf", "Gold ETFs"), (r"\bsilver\b", "silver-etf", "Silver ETFs"),
        (r"^index funds? debt\b", "index-debt", "Index Funds (Debt)"), (r"\bindex funds?\b", "index-funds", "Index Funds"),
        (r"\bdebt etf\b", "etf-debt", "ETFs (Debt)"), (r"\betfs?\b|\bexchange traded\b", "etf", "ETFs (Other)"),
        (r"\boverseas\b", "fof-overseas", "FoF Overseas"), (r"\bfof\b|\bfund of funds\b", "fof-domestic", "FoF Domestic"), (r"", "other", "Other")),
}


@functools.lru_cache(maxsize=4096)
def classify(category: str) -> Tuple[str, str, str]:
    """AMFI category name -> (tab, sub-category key, sub-category label). Every name gets one; anything unrecognised lands in Others."""
    n = _cnorm(category)
    head = _cnorm(category.split(" - ")[0]) if " - " in category else ""
    if not head and n in _LEGACY:
        return _LEGACY[n]
    tab = next((t for rx, t in _GROUP_TABS if re.search(rx, head or n)), "other")
    sub = n if tab == "other" else (_cnorm(category.split(" - ", 1)[1]) if " - " in category else n)
    for rx, key, label in _SUBS[tab]:
        if re.search(rx, sub):
            return tab, key, label
    return tab, f"{tab}-other", "Other"   # pragma: no cover - every table ends with a catch-all


# The checklist: plain pass/fail checks of a scheme against the other schemes of its sub-category and plan (Direct with Direct, Regular with Regular),
# active Growth options only. A check is "unknown" (not counted) when the scheme has no figure for it or fewer than CHECK_MIN_PEERS schemes have one.
CHECKS = (
    ("ret", "Long-term return above the category median (5 years per year; 3 years when the scheme has no 5 year figure)"),
    ("ter", "Expense ratio below the category median"),
    ("fall", "Smaller largest fall than the category median (month-end NAVs, last 3 years)"),
    ("size", "Fund size at least ₹500 crore (all plans together)"),
    ("age", "At least 5 years since launch"),
)
CHECK_MIN_PEERS = 3
CHECK_MIN_AUM_LAKH = 50_000.0   # ₹500 crore
CHECK_RET5_BIT = 32

DERIVE_FUND_FACTS = """
WITH q AS (SELECT max(aum_end) AS e FROM mf_facts WHERE aum_lakh IS NOT NULL),
-- task #281: each family's own latest AMFI quarter (a scheme missing from the newest quarter keeps its last one, with that quarter's date)
fam_q AS (SELECT family, sum(lakh) AS lakh, max(e) AS asof
          FROM (SELECT s.family, f.aum_lakh AS lakh, f.aum_end AS e, max(f.aum_end) OVER (PARTITION BY s.family) AS fe
                FROM mf_facts f JOIN mf_schemes s ON s.code = f.code WHERE f.aum_lakh IS NOT NULL) x
          WHERE e = fe GROUP BY family),
fam_m AS (SELECT DISTINCT ON (fkey) fkey AS family, net_assets_lakh AS lakh, as_of AS asof FROM disclosure_portfolios
          WHERE net_assets_lakh IS NOT NULL AND net_assets_lakh > 0 ORDER BY fkey, as_of DESC),
own_t AS (SELECT s.code, s.family, t.ter_regular, t.ter_direct, t.ter_date FROM mf_schemes s JOIN mf_facts f ON f.code = s.code JOIN mf_ter t ON t.name_key = f.name_key),
fam_t AS (SELECT DISTINCT ON (family) family, ter_regular, ter_direct, ter_date FROM own_t ORDER BY family, ter_date DESC, code),
fam_h AS (SELECT fkey AS family, (value->>'regular')::float8 AS ter_regular, (value->>'direct')::float8 AS ter_direct, as_of AS ter_date
          FROM disclosure_facts WHERE kind = 'ter'),
-- a scheme with one plan only (ETFs: AMFI lists some as Direct but files their one TER under Regular, e.g. UTI Nifty 50 ETF): either column is its TER
one_p AS (SELECT family FROM mf_schemes GROUP BY family HAVING count(DISTINCT plan) = 1),
v AS (SELECT s.code,
             -- AMFI's quarterly average when it is the newest quarter (or nothing newer exists); an older quarter gives way to a newer month-end figure
             CASE WHEN a.lakh IS NOT NULL AND (a.asof >= q.e OR m.lakh IS NULL OR a.asof >= m.asof) THEN a.lakh ELSE m.lakh END AS lakh,
             CASE WHEN a.lakh IS NOT NULL AND (a.asof >= q.e OR m.lakh IS NULL OR a.asof >= m.asof) THEN a.asof ELSE m.asof END AS asof,
             CASE WHEN a.lakh IS NOT NULL AND (a.asof >= q.e OR m.lakh IS NULL OR a.asof >= m.asof) THEN 'q' WHEN m.lakh IS NOT NULL THEN 'm' END AS kind,
             CASE WHEN s.plan = 'Direct' THEN COALESCE(o.ter_direct, ft.ter_direct, CASE WHEN op.family IS NOT NULL THEN COALESCE(o.ter_regular, ft.ter_regular) END)
                  WHEN s.plan = 'Regular' THEN COALESCE(o.ter_regular, ft.ter_regular, CASE WHEN op.family IS NOT NULL THEN COALESCE(o.ter_direct, ft.ter_direct) END)
                  ELSE COALESCE(o.ter_regular, o.ter_direct, ft.ter_regular, ft.ter_direct) END AS ter,
             COALESCE(o.ter_date, ft.ter_date) AS ter_date,
             CASE s.plan WHEN 'Direct' THEN h.ter_direct WHEN 'Regular' THEN h.ter_regular ELSE COALESCE(h.ter_regular, h.ter_direct) END AS house_ter,
             h.ter_date AS house_date
      FROM q, mf_schemes s LEFT JOIN fam_q a ON a.family = s.family LEFT JOIN fam_m m ON m.family = s.family
           LEFT JOIN own_t o ON o.code = s.code LEFT JOIN fam_t ft ON ft.family = s.family LEFT JOIN fam_h h ON h.family = s.family
           LEFT JOIN one_p op ON op.family = s.family),
-- task #281: AMFI's figure first; when AMFI's file has none for the plan, the fund house's own daily TER (the figure the scheme page already shows),
-- with its own date, so the list, the screener and the score read the same expense ratio as the page
w AS (SELECT code, lakh, asof, kind, COALESCE(ter, house_ter) AS ter,
             CASE WHEN ter IS NOT NULL THEN ter_date WHEN house_ter IS NOT NULL THEN house_date END AS ter_date FROM v),
u AS (UPDATE mf_schemes s SET aum_lakh = w.lakh, aum_asof = w.asof, aum_kind = w.kind, ter = w.ter, ter_date = w.ter_date FROM w
      WHERE s.code = w.code AND (s.aum_lakh IS DISTINCT FROM w.lakh OR s.aum_asof IS DISTINCT FROM w.asof OR s.aum_kind IS DISTINCT FROM w.kind
                                 OR s.ter IS DISTINCT FROM w.ter OR s.ter_date IS DISTINCT FROM w.ter_date) RETURNING 1)
SELECT count(*) FROM u
"""
DERIVE_CHECKLIST = """
WITH cm AS (SELECT * FROM unnest($1::text[], $2::text[]) AS c(category, ckey)),
base AS (SELECT s.code, s.plan, cm.ckey, s.r3y, s.r5y, s.ter, s.mdd3y_m, s.aum_lakh, s.nav_date, f.launch_date
         FROM mf_schemes s JOIN cm ON cm.category = s.category LEFT JOIN mf_facts f ON f.code = s.code
         WHERE s.active AND s.option_class = 'Growth' AND s.nav IS NOT NULL),
med AS (SELECT ckey, plan,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY r5y) AS m5, count(r5y) AS n5,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY r3y) AS m3, count(r3y) AS n3,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY ter) AS mt, count(ter) AS nt,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY mdd3y_m) AS md, count(mdd3y_m) AS nd, count(*) AS n
        FROM base GROUP BY ckey, plan),
c AS (SELECT b.code,
             CASE WHEN b.r5y IS NOT NULL AND m.n5 >= $3 THEN b.r5y > m.m5 WHEN b.r3y IS NOT NULL AND m.n3 >= $3 THEN b.r3y > m.m3 END AS c0,
             (b.r5y IS NOT NULL AND m.n5 >= $3) AS used5,
             CASE WHEN b.ter IS NOT NULL AND m.nt >= $3 THEN b.ter < m.mt END AS c1,
             CASE WHEN b.mdd3y_m IS NOT NULL AND m.nd >= $3 THEN b.mdd3y_m > m.md END AS c2,
             CASE WHEN b.aum_lakh IS NOT NULL THEN b.aum_lakh >= $4 END AS c3,
             CASE WHEN b.r5y IS NOT NULL THEN true WHEN b.launch_date IS NOT NULL THEN b.launch_date <= (b.nav_date - interval '5 years')::date END AS c4
      FROM base b JOIN med m ON m.ckey = b.ckey AND m.plan = b.plan),
v AS (SELECT code,
             (CASE WHEN c0 THEN 1 ELSE 0 END + CASE WHEN c1 THEN 2 ELSE 0 END + CASE WHEN c2 THEN 4 ELSE 0 END + CASE WHEN c3 THEN 8 ELSE 0 END
              + CASE WHEN c4 THEN 16 ELSE 0 END + CASE WHEN c0 IS NOT NULL AND used5 THEN 32 ELSE 0 END)::smallint AS bits,
             (CASE WHEN c0 IS NOT NULL THEN 1 ELSE 0 END + CASE WHEN c1 IS NOT NULL THEN 2 ELSE 0 END + CASE WHEN c2 IS NOT NULL THEN 4 ELSE 0 END
              + CASE WHEN c3 IS NOT NULL THEN 8 ELSE 0 END + CASE WHEN c4 IS NOT NULL THEN 16 ELSE 0 END)::smallint AS mask,
             (COALESCE(c0::int, 0) + COALESCE(c1::int, 0) + COALESCE(c2::int, 0) + COALESCE(c3::int, 0) + COALESCE(c4::int, 0))::smallint AS pass,
             ((c0 IS NOT NULL)::int + (c1 IS NOT NULL)::int + (c2 IS NOT NULL)::int + (c3 IS NOT NULL)::int + (c4 IS NOT NULL)::int)::smallint AS known
      FROM c),
u AS (UPDATE mf_schemes s SET chk_bits = v.bits, chk_mask = v.mask, chk_pass = v.pass, chk_known = v.known FROM v
      WHERE s.code = v.code AND (s.chk_bits IS DISTINCT FROM v.bits OR s.chk_mask IS DISTINCT FROM v.mask) RETURNING 1),
x AS (UPDATE mf_schemes s SET chk_bits = NULL, chk_mask = NULL, chk_pass = NULL, chk_known = NULL
      WHERE s.chk_mask IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v WHERE v.code = s.code) RETURNING 1)
SELECT ckey, plan, m5, n5, m3, n3, mt, nt, md, nd, n, (SELECT count(*) FROM u) AS changed, (SELECT count(*) FROM x) AS cleared FROM med
"""


async def derive_dashboard(store) -> dict:
    """Fund size and expense ratio per scheme (from the fund facts tables, as the scheme page shows them), then the checklist and the category medians
    behind it (kept in mf_meta 'dashboard' for the page's explanations). Plain SQL over the stored rows; a few seconds for the whole industry."""
    async with store.pool.acquire() as conn:
        cats = [r["category"] for r in await conn.fetch("SELECT DISTINCT category FROM mf_schemes")]
        keys = [classify(c)[1] for c in cats]
        async with conn.transaction():
            facts_changed = await conn.fetchval(DERIVE_FUND_FACTS)
            rows = await conn.fetch(DERIVE_CHECKLIST, cats, keys, CHECK_MIN_PEERS, CHECK_MIN_AUM_LAKH)
            peers = {f"{r['ckey']}|{r['plan']}": {"r5y": rnd(r["m5"]), "n5": r["n5"], "r3y": rnd(r["m3"]), "n3": r["n3"], "ter": rnd(r["mt"], 3), "nTer": r["nt"],
                                                   "fall": rnd(r["md"]), "nFall": r["nd"], "n": r["n"]} for r in rows}
            await _set_meta(conn, "dashboard", {"peers": peers, "minPeers": CHECK_MIN_PEERS, "minAumCrore": CHECK_MIN_AUM_LAKH / 100})
    _tab_cache["tabs"] = None   # categories may have changed with the data
    return {"status": "ok", "factsChanged": facts_changed, "checklistChanged": rows[0]["changed"] if rows else 0,
            "checklistCleared": rows[0]["cleared"] if rows else 0, "peerGroups": len(peers)}


# ====================================================================================== hot and cold

HOT_BASIS_FALLBACK = ("No verified fund size (AUM) is loaded yet, so this is NOT a ranking by size or quality: first the schemes opened most often on this site, "
                      "then a spread of Direct Growth schemes across the categories, A to Z within each category.")


async def choose_hot(store, n: int = HOT_SIZE) -> Tuple[str, List[int]]:
    """(basis text, scheme codes) of the hot set.
    1. By AUM when the disclosure module can name the largest schemes (`finlit.disclosure.top_by_aum(pool, n)` -> scheme codes), checked against what is stored.
    2. Otherwise the fallback: schemes opened most often (Redis counter, at least 3 opens), then a round-robin over categories of active Direct Growth schemes
       that have a 5 year figure (categories with the most schemes first, A to Z inside each). The basis text says plainly that this is not a size ranking."""
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT code, name, category, plan FROM mf_schemes WHERE active AND option_class = 'Growth' AND nav IS NOT NULL AND r5y IS NOT NULL")
    ok = {r["code"] for r in rows}
    try:
        from . import disclosure   # written by the data-source side; may not exist yet
        fn = getattr(disclosure, "top_by_aum", None)
        got = [int(c) for c in (await fn(store.pool, n) if fn else [])]
        got = [c for c in dict.fromkeys(got) if c in ok][:n]
        if len(got) >= n // 2:
            return "Largest schemes by assets under management (AUM): AMFI's average for the latest quarter, all plans of a scheme together.", got
    except Exception:
        log.debug("no AUM ranking available; using the fallback", exc_info=True)
    picked: List[int] = []
    try:
        counts = {int(k): int(v) for k, v in (await store.redis.hgetall(OPENS_KEY)).items()}
    except Exception:
        counts = {}
    for c, k in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if k >= 3 and c in ok and len(picked) < n // 3:
            picked.append(c)
    by_cat: Dict[str, List[Tuple[str, int]]] = {}
    for r in rows:
        if r["plan"] == "Direct" and r["code"] not in picked:
            by_cat.setdefault(r["category"], []).append((r["name"], r["code"]))
    cats = sorted(by_cat, key=lambda c: (-len(by_cat[c]), c))
    for c in cats:
        by_cat[c].sort()
    i = 0
    while len(picked) < n and any(i < len(v) for v in by_cat.values()):
        for c in cats:
            if len(picked) < n and i < len(by_cat[c]):
                picked.append(by_cat[c][i][1])
        i += 1
    return HOT_BASIS_FALLBACK, picked[:n]


async def refresh_hot(store, client: Optional[httpx.AsyncClient] = None) -> dict:
    """Nightly: choose the hot set, make sure each hot scheme has its series stored (from the checked mirror when it is missing), drop the stored series of
    schemes that are no longer active (every active scheme keeps its series: HIST_KEEP), rebuild the hot pages and copy them to Redis."""
    from types import SimpleNamespace
    basis, codes = await choose_hot(store)
    app = SimpleNamespace(state=SimpleNamespace(store=store, mf_client=client))
    async with store.pool.acquire() as conn:
        have = {r["code"] for r in await conn.fetch("SELECT code FROM mf_history WHERE code = ANY($1::int[])", codes)}
        todo = [dict(r) for r in await conn.fetch("SELECT code, nav, nav_date FROM mf_schemes WHERE code = ANY($1::int[]) AND code <> ALL($2::int[])", codes, list(have))]
    fetched = 0
    if client is not None:
        items = []
        for row in todo:
            got = await mirror_fetch(client, store.redis, row)
            if got:
                items.append((row["code"], list(got[0]), list(got[1]), False))
        if items:
            async with store.pool.acquire() as conn, conn.transaction():
                await _write_series(conn, items)
            fetched = len(items)
    async with store.pool.acquire() as conn, conn.transaction():
        # only the series of schemes that left HIST_KEEP (stopped publishing, or lost their NAV) go; every active scheme keeps its own
        dropped = await conn.fetchval("""WITH d AS (DELETE FROM mf_history h WHERE code <> ALL($1::int[])
                                             AND NOT EXISTS (SELECT 1 FROM mf_schemes s WHERE s.code = h.code AND s.active AND s.nav IS NOT NULL)
                                             RETURNING 1) SELECT count(*) FROM d""", codes)
        # a scheme without a stored series keeps 1Y, 3Y, 5Y (refresh_anchors) and the SIP figures (refresh_monthly); figures only a series gives go
        await conn.execute("""UPDATE mf_schemes s SET r1m = NULL, r6m = NULL, vol1y = NULL, vol3y = NULL, mdd = NULL
                              WHERE NOT EXISTS (SELECT 1 FROM mf_history h WHERE h.code = s.code)
                                AND (r1m IS NOT NULL OR r6m IS NOT NULL OR vol1y IS NOT NULL OR vol3y IS NOT NULL OR mdd IS NOT NULL)""")
    built = []
    for rank, code in enumerate(codes, 1):
        async with store.pool.acquire() as conn:
            row = await conn.fetchrow(f"SELECT {LIST_COLS}, isin, isin_reinvest, family FROM mf_schemes WHERE code = $1", code)  # nosec B608 - fixed column list; code is a bound parameter
        built.append((rank, code, list_item(row), dumps(await detail_payload(app, row))))
    async with store.pool.acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM mf_hot")
        await conn.executemany("INSERT INTO mf_hot (code, rank, basis, item, detail) VALUES ($1, $2, $3, $4::jsonb, $5)",
                               [(code, rank, basis, json.dumps(item), detail if isinstance(detail, str) else detail.decode()) for rank, code, item, detail in built])
    async with store.pool.acquire() as conn:
        facts = await _facts(conn)
    await publish_hot(store, basis, built, facts)
    if dropped and dropped > 200:   # the freed space is only returned to the disk by a rewrite; the table is small afterwards
        try:
            async with store.pool.acquire() as conn:
                await conn.execute("VACUUM (FULL) mf_history")
        except Exception:
            log.warning("could not compact mf_history", exc_info=True)
    return {"hot": len(codes), "basis": "aum" if basis.startswith("Largest") else "fallback", "historyFetched": fetched, "historyDropped": dropped}


async def publish_hot(store, basis: str, built, facts: dict) -> None:
    """Copy the hot list and pages to Redis (no data version in the keys: they are rebuilt every night and live HOT_TTL)."""
    try:
        r = store.redis
        keep = {f"mf:hot:d:{code}" for _, code, _, _ in built}
        async for k in r.scan_iter("mf:hot:d:*"):
            if (k.decode() if isinstance(k, bytes) else k) not in keep:
                await r.delete(k)
        for _, code, _, detail in built:
            await r.set(f"mf:hot:d:{code}", detail, ex=HOT_TTL)
        await r.set("mf:hot:list", dumps({"basis": basis, "items": [{**item, "rank": rank} for rank, _, item, _ in built], **facts}), ex=HOT_TTL)
    except Exception:
        log.warning("could not copy the hot set to Redis")


# ====================================================================================== history backfill (separate, resumable)

def featured_rank(amc: str) -> int:
    """Where a fund house comes in the 'best known first' order: its place in config.MF_FEATURED_AMCS (matched as the start of the lower-case name),
    or after all of them."""
    low = (amc or "").lower()
    for i, stem in enumerate(MF_FEATURED_AMCS):
        if low.startswith(stem):
            return i
    return len(MF_FEATURED_AMCS)


async def _history_wiped(conn) -> bool:
    """True when the 'house done' markers outlived the figures they stand for: many active Growth schemes, and under 5% of them with a 1-year return.
    That happens after the scheme table is rebuilt (every scheme is new again) while mf_backfill is kept; without this the load skips every house forever."""
    row = await conn.fetchrow(f"SELECT count(*) AS n, count(r1y) AS ok FROM mf_schemes WHERE {HIST_WANTED}")  # nosec B608 - constant filter, no input
    return row["n"] >= 100 and row["ok"] < 0.05 * row["n"]


async def backfill(store, settings=None, amc: Optional[str] = "all", *, client: Optional[httpx.AsyncClient] = None, force: bool = False,
                   log_fn=print, settle: bool = True, max_minutes: Optional[float] = BACKFILL_HOUSE_MINUTES, monthly_seconds: float = 0) -> dict:
    """Load the full NAV history (from HISTORY_START) from AMFI for every active scheme (HIST_KEEP), ONE FUND HOUSE AT A TIME (AMFI cannot filter below a
    fund house). A house loaded before task #162 (five years, mf_backfill.full_from NULL) is picked again and only its missing older years are asked.
    The best-known houses go first (config.MF_FEATURED_AMCS, in that order), then the rest by number of schemes.
    `amc` is an AMC id, part of a name, or 'all' (every house not done yet; `force` redoes them). A house is written only when all its yearly downloads
    succeeded, then recorded in mf_backfill, so an interrupted run simply continues. Cost for the whole industry: see the figures logged per house."""
    own = client is None
    client = client or make_client()
    out: Dict[str, object] = {"done": [], "skipped": [], "failed": [], "points": 0, "bytes": 0}
    try:
        async with store.pool.acquire() as conn:
            newest = await conn.fetchval("SELECT max(nav_date) FROM mf_schemes")
            rows = await conn.fetch(f"SELECT code, amc, nav, nav_date FROM mf_schemes WHERE {HIST_KEEP}")  # nosec B608 - fixed column list and constant filter, no input
            done = {r["amc_key"] for r in await conn.fetch("SELECT amc_key FROM mf_backfill WHERE full_from IS NOT NULL AND full_from <= $1", HISTORY_START)}
            if done and not force and await _history_wiped(conn):
                await conn.execute("DELETE FROM mf_backfill")
                log.warning("mf backfill: %d fund houses were marked done but almost no scheme has a 1-year return; the markers are cleared and every house is loaded again", len(done))
                done = set()
        if newest is None:
            return {**out, "status": "empty", "reason": "no schemes stored yet: run refresh first"}
        by_amc: Dict[str, List[dict]] = {}
        names: Dict[str, str] = {}
        for r in rows:
            if is_excluded_amc(r["amc"]):
                continue
            k = amc_key(r["amc"])
            by_amc.setdefault(k, []).append(dict(r))
            names[k] = r["amc"]
        want = (amc or "all").strip()
        picks = []
        for k, nm in sorted(names.items(), key=lambda kv: (featured_rank(kv[1]), -len(by_amc[kv[0]]), kv[1])):
            ident = AMC_BY_KEY.get(k)
            if want.lower() != "all" and not (want.isdigit() and ident == int(want)) and want.lower() not in nm.lower():
                continue
            if k in done and not force:
                out["skipped"].append(nm)
                continue
            picks.append((k, nm, ident))
        started = time.perf_counter()
        for n_done, (k, nm, ident) in enumerate(picks):
            if max_minutes is not None and time.perf_counter() - started > max_minutes * 60:
                out["waiting"] = [p[1] for p in picks[n_done:]]   # not started this run: the next run continues with them (the job stays inside its limit)
                break
            t0 = time.perf_counter()
            if ident is None:
                async with store.pool.acquire() as conn:
                    await conn.execute("INSERT INTO mf_backfill (amc_key, amc, amc_id, note, full_from) VALUES ($1, $2, NULL, $3, $4) "
                                   "ON CONFLICT (amc_key) DO UPDATE SET note = EXCLUDED.note, full_from = EXCLUDED.full_from, done_at = now()",
                                       k, nm, "no AMFI history id for this fund house; the mirror fallback serves its schemes", HISTORY_START)
                out["failed"].append(f"{nm}: no AMFI id")
                continue
            try:
                res = await _backfill_one(store, client, k, nm, ident, by_amc[k], newest)
            except Exception as exc:   # one fund house failing must not stop the others; it stays "not done" and is retried next run
                log.exception("backfill failed for %s", nm)
                out["failed"].append(f"{nm}: {exc.__class__.__name__}: {exc}")
                continue
            res["seconds"] = round(time.perf_counter() - t0, 1)
            out["done"].append(res)
            out["points"] += res["points"]
            out["bytes"] += res["bytes"]
            log_fn(f"backfill {nm}: {res['schemes']} schemes, {res['points']} points, {res['bytes'] / 1e6:.1f} MB downloaded, {res['seconds']} s")
        if monthly_seconds > 0:
            left = monthly_seconds if max_minutes is None else min(monthly_seconds, max(0.0, (max_minutes + 30) * 60 - (time.perf_counter() - started)))
            if left > 0:
                out["monthly"] = await _guarded("monthly", refresh_monthly(store, client, newest, max_seconds=left))
        if out["done"] and settle:
            out["hot"] = await refresh_hot(store, client)   # series of everything but the hot schemes is dropped again; their figures stay
            await _bump(store, newest)
        out["status"] = "partial" if out.get("waiting") else "ok"
        return out
    finally:
        if own:
            await client.aclose()


async def _backfill_window(store, client, amc_id: int, wanted: set, frm: date, to: date, schemes: List[dict]) -> dict:
    """Ask AMFI for [frm, to] in HISTORY_WINDOW_DAYS pieces and merge what comes back into the stored series (nothing stored is ever lost: the merge
    keeps every day already there). Written in batches inside one transaction."""
    pieces: Dict[int, List[Tuple[array.array, array.array]]] = {}
    total_bytes = ok_windows = 0
    while frm <= to:
        end = min(to, frm + timedelta(days=HISTORY_WINDOW_DAYS))
        got = await fetch_history(client, frm, end, amc_id, wanted)
        if got is not None:
            ok_windows += 1
            total_bytes += got[1]["bytes"]
            for code, pair in got[0].items():
                pieces.setdefault(code, []).append(pair)
        frm = end + timedelta(days=1)
    points = mismatches = written = 0
    if pieces:
        latest = {s["code"]: s for s in schemes}
        async with store.pool.acquire() as conn, conn.transaction():
            existing = {r["code"]: r for r in await conn.fetch("SELECT code, blob, d0 FROM mf_history WHERE code = ANY($1::int[])", list(pieces))}
            items = []
            for code, parts in pieces.items():
                ps = [(p[0], p[1]) for p in parts]
                if code in existing:
                    ps.insert(0, unpack_series(bytes(existing[code]["blob"]), existing[code]["d0"].toordinal()))
                days, navs = merge_points(*ps)
                # AMFI's history and its NAVAll must agree on the newest day; a difference is counted and reported, never hidden.
                s = latest[code]
                if days[-1] == s["nav_date"].toordinal() and navs[-1] != s["nav"]:
                    mismatches += 1
                items.append((code, days, navs, True))
                points += len(days)
                written += 1
                if len(items) >= 200:   # batches keep the memory flat on a small host
                    await _write_series(conn, items)
                    items = []
            if items:
                await _write_series(conn, items)
    return {"ok": ok_windows, "bytes": total_bytes, "points": points, "written": written, "mismatches": mismatches}


async def _backfill_one(store, client, key: str, name: str, amc_id: int, schemes: List[dict], newest: date) -> dict:
    """One fund house. A house with stored series gets only the years before its oldest stored NAV (the old five-year load already covers the rest);
    a new house gets everything from HISTORY_START. The older years go DEEP_SEGMENT_DAYS at a time, each written before the next is asked."""
    wanted = {s["code"] for s in schemes}
    async with store.pool.acquire() as conn:
        oldest = await conn.fetchval("SELECT min(d0) FROM mf_history WHERE code = ANY($1::int[])", list(wanted))
    end = (oldest - timedelta(days=1)) if oldest is not None else newest
    total = {"ok": 0, "bytes": 0, "points": 0, "written": 0, "mismatches": 0}
    segments = 0
    frm = HISTORY_START
    while frm <= end:
        to = min(end, frm + timedelta(days=DEEP_SEGMENT_DAYS))
        res = await _backfill_window(store, client, amc_id, wanted, frm, to, schemes)
        segments += 1
        for k in total:
            total[k] += res[k] if k != "written" else 0
        total["written"] = max(total["written"], res["written"])
        frm = to + timedelta(days=1)
    if segments and not total["ok"]:
        # AMFI answered every window with its web form instead of data: that is a refused request (a busy site), not a fund house without history.
        # It is NOT marked done, so the next run asks again (marking it done once kept 41 houses without history for good).
        raise RuntimeError(f"AMFI returned no history for any of the {HISTORY_WINDOW_DAYS + 1}-day windows; not marked done, asked again next run")
    note = (f"{total['ok']} downloads from {HISTORY_START} to {end}; {total['mismatches']} newest-NAV mismatches against NAVAll" if segments
            else f"history already reaches {HISTORY_START}")
    if segments and not total["points"]:
        note = "AMFI answered but holds none of this house's active schemes before " + str(end) + "; the mirror fallback serves them"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO mf_backfill (amc_key, amc, amc_id, schemes, points, bytes, note, full_from) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
                           "ON CONFLICT (amc_key) DO UPDATE SET amc = EXCLUDED.amc, amc_id = EXCLUDED.amc_id, schemes = EXCLUDED.schemes, points = EXCLUDED.points, "
                           "bytes = EXCLUDED.bytes, note = EXCLUDED.note, full_from = EXCLUDED.full_from, done_at = now()",
                           key, name, amc_id, total["written"], total["points"], total["bytes"], note, HISTORY_START)
    return {"amc": name, "schemes": total["written"], "points": total["points"], "bytes": total["bytes"], "mismatches": total["mismatches"],
            "windows": total["ok"], "from": HISTORY_START.isoformat(), "to": end.isoformat()}


# ====================================================================================== the mirror (fallback only)

def parse_mirror(payload: dict, code: int) -> Optional[Tuple[List[int], List[float]]]:
    """api.mfapi.in/mf/<code> -> ascending (days, NAVs), or None when the answer is not for this scheme or has no usable data."""
    try:
        if int(payload["meta"]["scheme_code"]) != code or payload.get("status", "SUCCESS") != "SUCCESS":
            return None
        pairs = {}
        for x in payload["data"]:
            dd, mm, yy = x["date"].split("-")
            nav = parse_nav(str(x["nav"]))
            if nav is not None:
                pairs[date(int(yy), int(mm), int(dd)).toordinal()] = nav
    except (KeyError, TypeError, ValueError):
        return None
    if not pairs:
        return None
    days = sorted(pairs)
    return trim(days, [pairs[d] for d in days])


async def mirror_fetch(client: httpx.AsyncClient, redis, row: dict) -> Optional[Tuple[List[int], List[float]]]:
    """The mirror's history for a scheme, only if its newest NAV agrees with AMFI's own latest NAV for the same day (else it is not used).
    This is the COLD path: a scheme that is not in the hot set is fetched when somebody opens it and kept in Redis for COLD_TTL with a 'last opened' stamp
    (rewritten at every open, so a scheme nobody opens for a few days simply expires: that is the prune). A cached copy that does not end on the scheme's
    current NAV date is not used."""
    code = row["code"]
    key = f"mf:cold:{code}"
    want = row["nav_date"].toordinal() if row["nav_date"] else None
    try:
        hit = await redis.get(key)
    except Exception:
        hit = None
    if hit is not None:
        raw = json.loads(hit)
        if not raw:
            return None
        if raw["d"] and raw["d"][-1] == want:
            raw["o"] = int(time.time())
            try:
                await redis.set(key, json.dumps(raw), ex=COLD_TTL)
            except Exception:
                pass
            return raw["d"], raw["v"]
    series = None
    try:
        r = await client.get(f"{MIRROR_URL}/{code}")
        if r.status_code == 200:
            series = parse_mirror(r.json(), code)
    except (httpx.HTTPError, ValueError):
        series = None
    if series and row["nav_date"] and row["nav"]:
        days, navs = series
        i = bisect_right(days, row["nav_date"].toordinal()) - 1
        if i < 0 or days[i] != row["nav_date"].toordinal() or abs(navs[i] - row["nav"]) > 1e-6 * max(1.0, row["nav"]):
            series = None   # the mirror disagrees with AMFI (or lags it): show nothing rather than a number we cannot confirm
    try:
        await redis.set(key, json.dumps({"d": series[0], "v": series[1], "o": int(time.time())} if series else None), ex=COLD_TTL if series else 600)
    except Exception:
        pass
    return series


async def mirror_series(app, row: dict) -> Optional[Tuple[List[int], List[float]]]:
    client = getattr(app.state, "mf_client", None)
    if client is None:
        client = app.state.mf_client = httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0), follow_redirects=True, headers={"User-Agent": USER_AGENT})
    return await mirror_fetch(client, app.state.store.redis, row)


# ====================================================================================== API

LIST_COLS = ("code, name, amc, category, scheme_type, plan, option_class, option_label, nav, nav_date, prev_nav, prev_date, active, has_hist, r1m, r6m, r1y, r3y, r5y, "
             "vol1y, vol3y, mdd, metrics_date, sip3y, sip5y, mdd3y_m, aum_lakh, aum_asof, aum_kind, ter, ter_date, chk_pass, chk_known, chk_bits, chk_mask, ret_hold")
# The list shows returns over 1 day, 1, 3 and 5 years (3 and 5 per year), SIP returns over 3 and 5 years, fund size, expense ratio and the checklist.
# Volatility, drawdown and the other periods are on the scheme's own page.
SORTS = {"name": "name", "amc": "amc", "category": "category", "nav": "nav", "navDate": "nav_date", "r1y": "r1y", "r3y": "r3y", "r5y": "r5y",
         "change": "(CASE WHEN prev_nav > 0 THEN nav / prev_nav - 1 END)", "sip3y": "sip3y", "sip5y": "sip5y", "aum": "aum_lakh", "ter": "ter",
         "checklist": "(chk_pass * 8 + chk_known)",
         "score": "(SELECT sc.final FROM mf_scores sc WHERE sc.key = 'mf:' || mf_schemes.code::text)"}   # the Mutual Fund Score (finlit/mfscore): Gold only, see list_funds
SORTS.update(screen_spec.SORT_EXTRA)   # the screener's sorts (fall, age, rank in category ...): they read mf_screen, which the list always joins
MAX_CATEGORIES = 80
PLANS = ("Direct", "Regular", "Unspecified")
OPTIONS = ("Growth", "IDCW", "Other", "All")   # no choice means Growth; "All" turns the default off


def rnd(v: Optional[float], n: int = 2) -> Optional[float]:
    return None if v is None else round(v, n)


def iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


def day_change(row) -> Optional[dict]:
    """Change against the previous NAV AMFI gave for this scheme (named by its date: it can be a few days back for slow-reporting schemes)."""
    if row["nav"] and row["prev_nav"] and row["prev_nav"] > 0:
        return {"abs": round(row["nav"] - row["prev_nav"], 6), "pct": round((row["nav"] / row["prev_nav"] - 1) * 100, 2), "since": iso(row["prev_date"])}
    return None


def why_no_returns(row) -> Optional[str]:
    """A short code for why a scheme has no return figures at all (the page turns it into words); None when it has some."""
    if row["r1y"] is not None or row["r5y"] is not None:
        return None
    if not row["active"]:
        return "stopped"
    if row["option_class"] == "IDCW":
        return "idcw"
    if row["option_class"] != "Growth":
        return "unstated"
    return "no_history" if not row["has_hist"] else "short"


GROWTH_SIBLING_SQL = """
SELECT s.code AS of_code, g.code, g.name, g.r1y, g.r3y, g.r5y, g.metrics_date
  FROM mf_schemes s
  JOIN LATERAL (SELECT code, name, r1y, r3y, r5y, metrics_date FROM mf_schemes g
                 WHERE g.family = s.family AND g.plan = s.plan AND g.option_class = 'Growth' AND g.active ORDER BY g.code LIMIT 1) g ON true
 WHERE s.code = ANY($1::int[]) AND s.option_class <> 'Growth' AND s.plan IN ('Direct', 'Regular')
"""
GROWTH_RETURNS_LABEL = "Growth option's returns (before payouts)"
NO_GROWTH_SIBLING = "No Growth option of the same fund and plan is publishing a NAV, so there are no returns to show for this option."


async def growth_siblings(conn, codes: Sequence[int]) -> Dict[int, dict]:
    """Task #281 (owner, 20 Nov 2026): an IDCW or other payout option has no NAV-to-NAV returns of its own (payouts would make them wrong), so its rows showed
    a dash. The same fund's Growth option of the SAME plan (Direct with Direct, Regular with Regular) is shown instead, always labelled as the Growth option's
    returns before payouts and never as this option's own NAV change. code -> {code, name, r1y, r3y, r5y, retDate, label}; a code with no such sibling is absent."""
    if not codes:
        return {}
    out: Dict[int, dict] = {}
    for r in await conn.fetch(GROWTH_SIBLING_SQL, list(codes)):
        out[r["of_code"]] = {"code": r["code"], "name": r["name"], "r1y": rnd(r["r1y"]), "r3y": rnd(r["r3y"]), "r5y": rnd(r["r5y"]),
                             "retDate": iso(r["metrics_date"]), "label": GROWTH_RETURNS_LABEL}
    return out


async def attach_aum_watch(conn, items: List[dict]) -> None:
    """Task #497: `aumWatch` on a row whose fund carries an AUM alert (mfaum.watch_for_codes): direction, since, how much, similar funds, its usual month,
    still moving or held, and the sentence the red dot shows. Rows without an alert get nothing. A missing table (before the migration) is no alert."""
    try:
        got = await mfaum.watch_for_codes(conn, [i["code"] for i in items if i.get("code")])
    except Exception:                                   # never let the watch break the list
        log.warning("aum watch lookup failed", exc_info=True)
        return
    for i in items:
        f = got.get(i.get("code"))
        if f:
            i["aumWatch"] = {k: f.get(k) for k in ("dir", "sinceLabel", "months", "changeCrore", "changePct", "peerPct", "group", "band", "usual", "status", "asOfLabel", "text")}


async def attach_growth_returns(conn, items: List[dict]) -> None:
    """Put `growthReturns` on every non-Growth item (None, with `growthReturnsWhy`, when the fund has no Growth option of that plan)."""
    want = [i["code"] for i in items if i.get("optionClass") != "Growth" and i.get("code")]
    sib = await growth_siblings(conn, want)
    for i in items:
        if i.get("optionClass") != "Growth" and i.get("code"):
            i["growthReturns"] = sib.get(i["code"])
            if i["growthReturns"] is None:
                i["growthReturnsWhy"] = NO_GROWTH_SIBLING


def checklist_item(r) -> Optional[dict]:
    """The checklist of a list row: passed / checked, which passed (bits) and which could be checked (mask), and the peer group whose medians it used."""
    if r["chk_mask"] is None:
        return None
    return {"pass": r["chk_pass"], "of": r["chk_known"], "bits": r["chk_bits"], "mask": r["chk_mask"], "peer": f"{classify(r['category'])[1]}|{r['plan']}"}


def list_item(r) -> dict:
    ch = day_change(r)
    aum = r["aum_lakh"]
    return {"code": r["code"], "name": r["name"], "amc": r["amc"], "category": r["category"], "plan": r["plan"], "option": r["option_label"], "optionClass": r["option_class"],
            "nav": r["nav"], "navDate": iso(r["nav_date"]), "change": ch["pct"] if ch else None, "changeSince": ch["since"] if ch else None, "active": r["active"],
            "r1y": rnd(r["r1y"]), "r3y": rnd(r["r3y"]), "r5y": rnd(r["r5y"]), "retDate": iso(r["metrics_date"]), "noReturns": why_no_returns(r),
            "sip3y": rnd(r["sip3y"]), "sip5y": rnd(r["sip5y"]), "fall3y": rnd(r["mdd3y_m"]),
            "aum": None if aum is None else round(aum / 100, 2), "aumAsOf": iso(r["aum_asof"]), "aumKind": r["aum_kind"],
            "ter": rnd(r["ter"], 2), "terDate": iso(r["ter_date"]), "checklist": checklist_item(r), **held_returns(r)}


HELD_WHY = "Held back: worked out again from the stored NAVs, this return did not match, so it is being checked (the nightly fund check)."


def held_returns(r) -> dict:
    """Task #656 (F): the returns the nightly check held back (fundcheck.py) are left out of the row, with the reason, while the row's figures are still
    of the day checked."""
    from .fundcheck import held
    cols = held(r, r["metrics_date"], ("r1y", "r3y", "r5y"))
    return {**{c: None for c in cols}, "retHeld": cols, "retHeldWhy": HELD_WHY} if cols else {}


def extra_item(r) -> dict:
    """The screener's figures of one row (`extra=true`): worked out nightly into mf_screen, so a missing one is None, never a guess."""
    f = lambda k, n=2: rnd(r[k], n)   # noqa: E731
    rk = lambda a, b: None if r[a] is None or r[b] is None else {"rank": r[a], "of": r[b]}   # noqa: E731
    return {"age": f("x_age"), "launch": iso(r["x_launch"]), "ckey": r["x_ckey"], "tags": list(r["x_tags"] or []), "isEtf": bool(r["x_is_etf"]), "r1m": f("r1m"), "r6m": f("r6m"),
            "ex": {"1y": f("x_ex1y"), "3y": f("x_ex3y"), "5y": f("x_ex5y")}, "rank": {"1y": rk("x_rk1", "x_rn1"), "3y": rk("x_rk3", "x_rn3"), "5y": rk("x_rk5", "x_rn5")},
            "aumRank": rk("x_aum_rk", "x_aum_rn"), "aumShare": f("x_aum_share"), "naChg": f("x_na_chg", 1), "houseAum": f("x_house_aum_cr", 0), "terRel": f("x_ter_rel"), "terGap": f("x_ter_gap"), "feeShare": f("x_fee_share", 1),
            "exit": {"state": r["x_exit_state"], "pct": f("x_exit_pct"), "days": r["x_exit_days"]},
            "risk": {"vol1": f("x_vol1", 1), "vol3": f("x_vol3", 1), "worstMonth": f("x_worst_loss"), "worstYear": f("x_worst12_loss"), "negShare": f("x_neg_share", 0),
                     "belowHigh": f("x_below_high", 0), "downCapture": f("x_down_cap", 0), "sharpe": f("x_sharpe"), "consistency": f("x_consist", 0),
                     "upMonth": f("x_up_month"), "downDev": f("x_down_dev", 1), "volRel": f("x_vol_rel"), "fallRel": f("x_fall_rel")},
            "calYears": {"1": f("x_cy1", 1), "2": f("x_cy2", 1), "3": f("x_cy3", 1)},
            "portfolio": None if r["x_port_asof"] is None else {"asOf": iso(r["x_port_asof"]), "equity": f("x_eq_pct", 1), "debt": f("x_debt_pct", 1), "cash": f("x_cash_pct", 1),
                                                                "other": f("x_other_pct", 1), "holdings": r["x_n_hold"], "top10": f("x_top10", 1), "largest": f("x_max_hold", 1),
                                                                "sector": r["x_top_sector"], "sectorPct": f("x_top_sector_pct", 1)},
            "category": {"month": iso(r["x_cf_month"]), "flow": f("x_cf_flow", 0), "streak": r["x_cf_streak"], "aumMom": f("x_cf_aum_mom", 1), "aumYoy": f("x_cf_aum_yoy", 1),
                         "share": f("x_cf_share", 1), "folioMom": f("x_cf_folio_mom", 1)}}


EXTRA_COLS = ("x_age, x_launch, x_ckey, x_tags, x_is_etf, x_ex1y, x_ex3y, x_ex5y, x_rk1, x_rn1, x_rk3, x_rn3, x_rk5, x_rn5, x_aum_rk, x_aum_rn, x_house_aum_cr, x_ter_rel, "
              "x_ter_gap, x_fee_share, x_exit_state, x_exit_pct, x_exit_days, x_vol1, x_vol3, x_worst_loss, x_worst12_loss, x_neg_share, x_below_high, x_down_cap, x_sharpe, x_consist, x_up_month, x_down_dev, x_vol_rel, x_fall_rel, x_cy1, x_cy2, x_cy3, "
              "x_port_asof, x_eq_pct, x_debt_pct, x_cash_pct, x_other_pct, x_n_hold, x_top10, x_max_hold, x_top_sector, x_top_sector_pct, x_cf_month, x_cf_flow, x_cf_streak, "
              "x_cf_aum_mom, x_cf_aum_yoy, x_cf_folio_mom, x_cf_share, x_aum_share, x_na_chg")


async def _version(redis) -> str:
    try:
        v = await redis.get("mf:ver")
        return v.decode() if v else "0"
    except Exception:
        return "0"


CACHE_KEEP_S = 6 * 3600        # a rendered copy is kept this long after its last build; past its ttl it is served at once and rebuilt behind the answer
CACHE_LOCK_S = 120             # one background rebuild per copy at a time (a Redis lock that lapses by itself)
_rebuilds: set = set()         # background rebuilds in flight, kept so a task is not collected half-way


async def cached_json(request: Request, kind: str, key: str, build, ttl: int = 900) -> Response:
    """Rendered JSON kept in Redis under the current data version (a refresh makes older copies unreachable), with ETag / 304 and a shared-cache header.

    Stale while revalidate (11 Dec 2026, the status page's "Mutual fund page data" check): a copy used to expire after `ttl` (15 minutes), so with the
    check asking every 5 minutes one ask in three found no copy and waited for a full build of the fund page (about a dozen queries, 1 to 8 s while
    the jobs kept the database busy; the check allows 4 s and passed 69% of the time). Now a copy is fresh for `ttl` and kept CACHE_KEEP_S: an older
    copy of the SAME data version is served at once and one rebuild runs after the answer. Only a missing copy (first open, or the first open after a
    data refresh, which changes the version) is built while the visitor waits."""
    store = request.app.state.store
    rk = f"mf:{await _version(store.redis)}:{kind}:{hashlib.blake2b(key.encode(), digest_size=12).hexdigest()}"
    try:
        hit = await store.redis.hmget(rk, ["body", "etag", "built"])
    except Exception:
        hit = [None, None, None]
    if hit[0] is None or hit[1] is None:
        body, etag = await _build_copy(store, rk, build)
    else:
        body, etag = hit[0], hit[1].decode() if isinstance(hit[1], bytes) else hit[1]
        if _copy_stale(hit[2], ttl):
            await _rebuild_later(store, rk, build)
    headers = {"ETag": etag, "Cache-Control": CACHE_HEADER}
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)


def _copy_stale(built, ttl: int) -> bool:
    try:
        return time.time() - float(built) > ttl
    except (TypeError, ValueError):   # a copy stored before the build time was kept: rebuild it once
        return True


async def _build_copy(store, rk: str, build) -> Tuple[bytes, str]:
    body = dumps(await build())
    etag = etag_for(body)
    try:
        await store.redis.hset(rk, mapping={"body": body, "etag": etag, "built": f"{time.time():.0f}"})
        await store.redis.expire(rk, CACHE_KEEP_S)
    except Exception:   # nosec B110 - the cache is busy: the answer is served all the same and the next visit builds again
        pass
    return body, etag


async def _rebuild_later(store, rk: str, build) -> None:
    """One rebuild of a stale copy, after this answer, by one request at a time; a failed rebuild keeps the stored copy."""
    try:
        if not await store.redis.set(f"{rk}:building", "1", nx=True, ex=CACHE_LOCK_S):
            return
    except Exception:
        return

    async def run() -> None:
        try:
            await _build_copy(store, rk, build)
        except Exception:
            log.warning("mf cache: background rebuild of %s failed; the stored copy stays", rk, exc_info=True)
        finally:
            try:
                await store.redis.delete(f"{rk}:building")
            except Exception:   # nosec B110 - the lock lapses by itself
                pass
    task = asyncio.get_running_loop().create_task(run())
    _rebuilds.add(task)
    task.add_done_callback(_rebuilds.discard)


# Task #656: the NAV in use (screen_spec.NAV_IN_USE) and how many schemes still publishing have an older NAV ("Fund house has not published today's NAV
# yet"); a stopped scheme keeps its last date and is not counted. Fixed SQL text, no input.
LATE_SQL = (f"WITH u AS (SELECT {screen_spec.NAV_IN_USE} AS d) "  # nosec B608 - fixed SQL constants, no input
            "SELECT u.d, (SELECT count(*) FROM mf_schemes s WHERE s.active AND s.nav_date < u.d) AS late FROM u")


async def _facts(conn) -> dict:
    """The data date and last-updated time every page shows. The data date is the date of the NAV in use (task #542, M62: see screen_spec.NAV_IN_USE)."""
    ref = await _meta(conn, "refresh") or {}
    row = await conn.fetchrow(LATE_SQL)  # nosec B608 - a fixed SQL constant, no input
    newest = row["d"] if row else None
    shown, listed = await not_loaded_houses(conn)
    return {"dataDate": iso(newest) or ref.get("navDate"), "updatedAt": ref.get("at"), "source": SOURCE, "disclaimer": DISCLAIMER, "excludedAmcs": listed,
            "notLoadedAmcs": shown,
            "navLate": row["late"] if row else 0}   # task #656: schemes still publishing whose latest NAV is older than the NAV in use


NOT_LOADED_HOUSE = "FinLit doesn't load this fund house's holdings."


def new_fund_why(launch: Optional[date], today: date) -> Optional[str]:
    """Why a new fund has no portfolio, or None for an older one. A fund house publishes a month's portfolio within 10 days of its end
    (fund_files.month_due gives the newest month due). Started after that month's end: no portfolio of it is due yet. Started within that month: it may
    be in the house's file of that month, so FinLit says only that it does not have it yet. Pure: tested."""
    if not launch:
        return None
    from .fund_files import month_due
    due = month_due(today)
    if launch > due:
        return f"This fund started on {launch.day} {launch:%b %Y}: its first monthly portfolio is not published yet."
    if (launch.year, launch.month) == (due.year, due.month):
        return f"This fund started on {launch.day} {launch:%b %Y}: its first monthly portfolio is not in FinLit yet."
    return None


def split_excluded(amcs: Sequence[str]) -> Tuple[List[str], List[str]]:
    """27 Dec 2026 (the coordinator): AMFI now names Zerodha's house "Zerodha CASE Mutual Fund", which the whole-name exclusion does not match, so its
    schemes are shown while the portfolio job (portfolios.looks_excluded) never loads their holdings. (houses shown whose holdings FinLit never loads,
    the excluded houses that are truly not shown). Pure: tested."""
    from .portfolios import looks_excluded
    shown = sorted({a for a in amcs if a and looks_excluded(a) and not is_excluded_amc(a)})
    stems = [house_stem(a) for a in shown]
    listed = [x for x in MF_EXCLUDED_AMCS if not any(st.startswith(house_stem(x)) for st in stems)]
    return shown, listed


async def not_loaded_houses(conn) -> Tuple[List[str], List[str]]:
    rows = await conn.fetch("SELECT DISTINCT amc FROM mf_schemes WHERE active")
    return split_excluded([r["amc"] for r in rows])


_index_cache: Dict[str, object] = {"ver": None, "index": None}


async def _search_index(store) -> SearchIndex:
    ver = await _version(store.redis)
    if _index_cache["ver"] != ver or _index_cache["index"] is None:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT code, name, amc, aum_lakh FROM mf_schemes")
        _index_cache["index"], _index_cache["ver"] = await asyncio.to_thread(SearchIndex, [(r["code"], r["name"], r["amc"], r["aum_lakh"]) for r in rows]), ver
    return _index_cache["index"]   # type: ignore[return-value]


async def _opened_codes(store, n: int = 200) -> List[int]:
    """The schemes opened most often on this site (the counter behind the fallback hot ranking), most opened first."""
    try:
        raw = await store.redis.hgetall(OPENS_KEY)
    except Exception:
        return []
    pairs = sorted(((int(v), int(k)) for k, v in raw.items() if str(k.decode() if isinstance(k, bytes) else k).isdigit()), reverse=True)
    return [c for _, c in pairs[:n]]


async def _screen_ctx(request: Request, q: str) -> screen_spec.Ctx:
    """What the query-string parser needs from the database: the category names behind every sub-category key, the text search hits and, when asked, the most opened schemes."""
    store = request.app.state.store
    by_key, by_tab = await _cat_maps(store)
    search = (await _search_index(store)).search(q) if q.strip() else None
    if ISIN_RE.match(q.strip().upper()):          # task #183 (COMMON-RULES 9): a fund is found by its ISIN too (growth / payout or reinvestment ISIN)
        async with store.pool.acquire() as conn:
            search = [r["code"] for r in await conn.fetch("SELECT code FROM mf_schemes WHERE isin = $1 OR isin_reinvest = $1 ORDER BY code", q.strip().upper())]
    wanted = {t.strip() for v in request.query_params.getlist("tick") for t in v.split(",")}
    opened = await _opened_codes(store) if "opened" in wanted else ()
    return screen_spec.Ctx(by_key=by_key, by_tab=by_tab, search=search, opened=opened)


@router.get("")
async def list_funds(request: Request, q: str = Query("", max_length=80), category: str = Query("", max_length=160), amc: str = Query("", max_length=120),
                     categories: List[str] = Query([]), group: str = Query("", max_length=12),
                     plan: str = Query("", max_length=20), option: str = Query("", max_length=20), stopped: bool = False,
                     min1y: Optional[float] = Query(None, ge=-100, le=100000), max1y: Optional[float] = Query(None, ge=-100, le=100000),
                     min5y: Optional[float] = Query(None, ge=-100, le=100000), max5y: Optional[float] = Query(None, ge=-100, le=100000),
                     sort: str = Query("", max_length=12), dir: str = Query("asc", pattern="^(asc|desc)$"), extra: bool = False,
                     page: int = Query(1, ge=1, le=2000), size: int = Query(50, ge=1, le=PAGE_MAX)) -> Response:
    """Schemes, filtered and sorted on the server (about 14,000 exist). The count is exact for the filters given. Without a chosen sort the order is by relevance
    when searching, otherwise A to Z. Schemes that stopped publishing NAVs are left out unless `stopped=true`.
    Categories: `category` (one exact AMFI name), `categories` (exact AMFI names, the parameter repeated: categories=A&categories=B) and `group` (a whole tab:
    equity, hybrid, debt, solution, other; see `classify`). Given together, a scheme must match each one given.
    The Mutual Fund Screener adds more filters, all validated against fixed lists (finlit/mfscreen/spec.py, docs/MF-FILTERS.md): subs, cap, style, struct, mat, amcs,
    house, plans, options, inst, status, family, fresh, aumbasis, aumrank, launch_from, launch_to, rng=field:min:max (with nd=field to keep funds with no figure),
    rk, chk, chk_each, exit, tick, tags, sector, sector_min, holds, pfdate, cflow, cstreak, csize. `extra=true` adds the screener's figures to each row."""
    if sort and sort not in SORTS:
        raise fail(400, "bad_request", "Unknown sort column.")
    if sort == "score":   # the order of the score says what the score says: Gold only, and never kept by a shared cache
        from .mfscore.api import require_score_plan
        await require_score_plan(request)
    if group and group not in TAB_KEYS:
        raise fail(400, "bad_request", "Unknown category group: use equity, hybrid, debt, solution or other.")
    cats = sorted({c.strip() for c in categories if c.strip()})
    if len(cats) > MAX_CATEGORIES or any(len(c) > 160 for c in cats):
        raise fail(400, "bad_request", f"At most {MAX_CATEGORIES} categories of up to 160 characters each.")
    if plan and plan not in PLANS or option and option not in OPTIONS:
        raise fail(400, "bad_request", "Unknown plan or option.")
    ctx = await _screen_ctx(request, q)
    try:
        scr = screen_spec.parse(request.query_params, ctx)
    except screen_spec.ScreenError as exc:
        raise fail(400, "bad_request", str(exc))
    if scr.scores:   # task #350: a Mutual Fund Score filter says what the score says: Gold only, like the score sort
        from .mfscore.api import require_score_plan
        await require_score_plan(request)
    key = json.dumps([q.strip().lower(), scr.key, scr.family, sort, dir, page, size, extra], default=str)

    async def build():
        store = request.app.state.store
        src, args = screen_spec.source(scr.preds, scr.family)
        n_where = len(args)

        def arg(v):
            args.append(v)
            return f"${len(args)}"
        if sort:
            order = f"{SORTS[sort]} {'DESC' if dir == 'desc' else 'ASC'} NULLS LAST, name, code"
        elif ctx.search is not None:
            order = f"array_position({arg(list(ctx.search))}::int[], code)"
        else:   # best-known fund houses first (the list in config), then A to Z
            feat = arg(list(MF_FEATURED_AMCS))
            order = f"COALESCE((SELECT min(u.i) FROM unnest({feat}::text[]) WITH ORDINALITY AS u(p, i) WHERE lower(amc) LIKE u.p || '%'), 999), name, code"  # nosec B608 - only a bound-parameter placeholder and fixed text; the house list is a bound array
        cols = LIST_COLS + (", " + EXTRA_COLS if extra else "")
        async with store.pool.acquire() as conn:
            total = await conn.fetchval(f"SELECT count(*) FROM {src}", *args[:n_where])  # nosec B608 - WHERE text is built from fixed column names; every value is a bound parameter
            rows = await conn.fetch(f"SELECT {cols} FROM {src} ORDER BY {order} LIMIT {size} OFFSET {(page - 1) * size}", *args)  # nosec B608 - column list and sort come from fixed maps; size and page are range-checked integers
            facts = await _facts(conn)
            dash = await _meta(conn, "dashboard") or {}
            items = [{**list_item(r), **({"x": extra_item(r)} if extra else {})} for r in rows]
            await attach_growth_returns(conn, items)   # task #281: IDCW rows show their Growth option's returns, labelled as such
            await attach_aum_watch(conn, items)        # task #497: the red dot of the AUM watch
        want = {i["checklist"]["peer"] for i in items if i["checklist"]}
        peers = {k: v for k, v in (dash.get("peers") or {}).items() if k in want}
        return {"total": total, "page": page, "size": size, "pages": max(1, math.ceil(total / size)), "items": items, "peers": peers,
                "checklist": {"checks": [{"key": k, "rule": t} for k, t in CHECKS], "minPeers": CHECK_MIN_PEERS}, **facts}
    res = await cached_json(request, "list", key, build)
    if sort == "score" or scr.scores:
        res.headers["Cache-Control"], res.headers["Vary"] = "private, no-store", "Cookie"
    return res


_tab_cache: Dict[str, object] = {"ver": None, "tabs": None, "keys": None, "at": 0.0}
TAB_CACHE_SECONDS = 600


async def _cat_maps(store) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    """(sub-category key -> category names, tab -> category names) over every stored category name (about 100; worked out once per data version)."""
    ver = await _version(store.redis)
    if _tab_cache["ver"] != ver or _tab_cache["tabs"] is None or time.monotonic() - float(_tab_cache["at"]) > TAB_CACHE_SECONDS:  # type: ignore[arg-type]
        async with store.pool.acquire() as conn:
            names = [r["category"] for r in await conn.fetch("SELECT DISTINCT category FROM mf_schemes")]
        by_key, by_tab = screen_spec.categories_by_key(names, classify)
        tabs: Dict[str, List[str]] = {k: by_tab.get(k, []) for k in TAB_KEYS}
        _tab_cache["tabs"], _tab_cache["keys"], _tab_cache["ver"], _tab_cache["at"] = tabs, by_key, ver, time.monotonic()
    return dict(_tab_cache["keys"]), {k: list(v) for k, v in _tab_cache["tabs"].items()}   # type: ignore[union-attr]


async def _tab_categories(store, tab: str) -> List[str]:
    """Every stored category name that `classify` puts in this tab."""
    return list((await _cat_maps(store))[1][tab])


@router.get("/filters")
async def filters(request: Request, screen: bool = False, fields: str = Query("", max_length=800), q: str = Query("", max_length=80)) -> Response:
    """Categories and fund houses with how many schemes each has (active ones, and all), plus plan and option counts, for the filter menus.
    With `screen=true` and the same filter parameters as the list it also answers, in this one call, everything the Mutual Fund Screener's panel shows: the count
    beside every option, a histogram and "N of M funds have this figure" for every numeric field (each counted with all the OTHER filters applied), the return-vs-risk
    points of the result and the category flow bars. `fields=r3y,ter` limits the numeric fields worked out."""
    scr, ctx, want = None, None, None
    if screen:
        ctx = await _screen_ctx(request, q)
        try:
            scr = screen_spec.parse(request.query_params, ctx)
        except screen_spec.ScreenError as exc:
            raise fail(400, "bad_request", str(exc))
        if scr.scores:   # task #350: counts under a score filter tell the score too: Gold only
            from .mfscore.api import require_score_plan
            await require_score_plan(request)
        if fields.strip():
            want = {f.strip() for f in fields.split(",") if f.strip()}
            bad = sorted(want - set(screen_spec.NUM_BY_KEY))
            if bad:
                raise fail(400, "bad_request", f"Unknown field: {bad[0][:40]}.")

    async def build():
        async with request.app.state.store.pool.acquire() as conn:
            cats = await conn.fetch("""SELECT category, scheme_type, count(*) FILTER (WHERE active) AS active, count(*) AS total,
                                              count(*) FILTER (WHERE active AND option_class = 'Growth') AS growth,
                                              count(*) FILTER (WHERE active AND option_class = 'Growth' AND plan = 'Direct') AS direct,
                                              count(*) FILTER (WHERE active AND option_class = 'Growth' AND plan = 'Regular') AS regular
                                       FROM mf_schemes GROUP BY 1, 2 ORDER BY 1, 2""")
            amcs = await conn.fetch("SELECT amc, count(*) FILTER (WHERE active) AS active, count(*) AS total FROM mf_schemes GROUP BY 1 ORDER BY 1")
            plans = await conn.fetch("SELECT plan, count(*) FILTER (WHERE active) AS active FROM mf_schemes GROUP BY 1")
            opts = await conn.fetch("SELECT option_class, count(*) FILTER (WHERE active) AS active FROM mf_schemes GROUP BY 1")
            tot = await conn.fetchrow("SELECT count(*) AS total, count(*) FILTER (WHERE active) AS active, count(*) FILTER (WHERE has_hist) AS hist FROM mf_schemes")
            facts = await _facts(conn)
            # task #656: the fund size date most live schemes carry, for the list's data status chip ("AUM: Nov 2026 month-end")
            aum = await conn.fetchrow("SELECT aum_asof, aum_kind FROM mf_schemes WHERE active AND aum_asof IS NOT NULL GROUP BY 1, 2 ORDER BY count(*) DESC, 1 DESC LIMIT 1")
            block = None
            if scr is not None:
                from .mfscreen import facets as screen_facets
                block = await screen_facets.build(conn, scr, ctx, classify, want)
        merged: Dict[str, dict] = {}
        for c in cats:   # one category can appear under two scheme types (rare); the filter is by category text, so counts add up
            tab, sub, label = classify(c["category"])
            m = merged.setdefault(c["category"], {"name": c["category"], "group": category_group(c["category"]), "type": c["scheme_type"], "tab": tab, "key": sub,
                                                  "label": label, "active": 0, "total": 0, "growth": 0, "direct": 0, "regular": 0})
            for k in ("active", "total", "growth", "direct", "regular"):
                m[k] += c[k]
        out = {"categories": list(merged.values()), "tabs": [{"key": k, "label": t} for k, t in TABS],
               "amcs": [{"name": a["amc"], "active": a["active"], "total": a["total"]} for a in amcs],
               "plans": [{"name": p["plan"], "active": p["active"]} for p in plans], "options": [{"name": o["option_class"], "active": o["active"]} for o in opts],
               "totals": {"schemes": tot["total"], "active": tot["active"], "withHistory": tot["hist"]},
               "aumAsOf": iso(aum["aum_asof"]) if aum else None, "aumKind": aum["aum_kind"] if aum else None, **facts}
        if block is not None:
            out["screen"] = block
        return out
    res = await cached_json(request, "filters", "all" if scr is None else json.dumps(["screen", q.strip().lower(), scr.key, scr.family, sorted(want or [])], default=str), build)
    if scr is not None and scr.scores:   # task #350: never in a shared cache while a score filter is on
        res.headers["Cache-Control"], res.headers["Vary"] = "private, no-store", "Cookie"
    return res


RANGES = (("1M", 1), ("6M", 6), ("1Y", 12), ("3Y", 36), ("5Y", 60), ("10Y", 120))
MAX_EXTRA_DAYS = 183            # "since launch / since 2006" is offered only when it reaches at least half a year beyond the longest range
RANGE_CAP = {"1M": 40, "6M": 200, "1Y": 380, "3Y": 450, "5Y": 450, "10Y": 500, "MAX": 520}


async def load_series(app, row) -> Tuple[List[int], List[float], bool, str, Optional[str]]:
    """(days, NAVs, complete, source, note) for a scheme: the stored AMFI series; else, for an active Growth scheme only, the checked mirror; else empty."""
    async with app.state.store.pool.acquire() as conn:
        h = await conn.fetchrow("SELECT blob, d0, complete FROM mf_history WHERE code = $1", row["code"])
    if h:
        days, navs = unpack_series(bytes(h["blob"]), h["d0"].toordinal())
        return days, navs, bool(h["complete"]), "amfi", None
    if row["active"] and row["option_class"] == "Growth":
        got = await mirror_series(app, row)
        if got:
            return got[0], got[1], False, "mirror", "NAV history: third-party mirror of AMFI data (api.mfapi.in)"
        return [], [], False, "none", "NAV history could not be fetched right now; try again in a moment."
    return [], [], False, "none", None


def series_block(days: List[int], navs: List[float]) -> Dict[str, dict]:
    """Chart series per range. A range is offered only if the history reaches back to its start; MAX (since the first NAV on file) whenever the history
    goes further back than the longest range offered (task #162: the full history is kept, so a fund from 2006 offers 10Y and MAX)."""
    out: Dict[str, dict] = {}
    if len(days) < 2:
        return out
    end = date.fromordinal(days[-1])
    for key, months in RANGES:
        i = bisect_right(days, shift_months(end, months).toordinal()) - 1
        if i >= 0:
            d, v = thin(days[i:], navs[i:], RANGE_CAP[key])
            out[key] = {"t": [date.fromordinal(x).isoformat() for x in d], "v": v}
    longest = next((key for key, _ in reversed(RANGES) if key in out), None)
    # MAX only when it adds something: the history reaches at least MAX_EXTRA_DAYS before the longest range's start (not a near copy of 5Y)
    if longest is None or date.fromisoformat(out[longest]["t"][0]).toordinal() - days[0] >= MAX_EXTRA_DAYS:
        d, v = thin(days, navs, RANGE_CAP["MAX"])
        out["MAX"] = {"t": [date.fromordinal(x).isoformat() for x in d], "v": v}
    return out


def returns_json(m: dict) -> dict:
    return {k: {"value": rnd(x["value"]), "kind": x["kind"], "from": iso(x["from"]), "why": x["why"]} for k, x in m["returns"].items()}


def ret_from_row(row, ret: dict) -> dict:
    """No series right now (a cold scheme whose history could not be fetched): the 1 and 5 year figures worked out nightly from AMFI's history are still true
    (the page says as of when), so they are kept; the other periods stay empty."""
    if row["option_class"] == "Growth" and row["active"] and (row["r1y"] is not None or row["r5y"] is not None):
        for k in ("1y", "5y"):
            v = row["r1y" if k == "1y" else "r5y"]
            ret[k] = {"value": rnd(v), "kind": ret[k]["kind"], "from": None, "why": None if v is not None else ret[k]["why"]}
    return ret


def risk_json(m: dict) -> dict:
    dd = m["mdd"]
    return {"vol1y": {"value": rnd(m["vol1y"]["value"]), "why": m["vol1y"]["why"]}, "vol3y": {"value": rnd(m["vol3y"]["value"]), "why": m["vol3y"]["why"]},
            "maxDrawdown": {"value": rnd(dd["value"]), "why": dd["why"], "peak": iso(dd.get("peak")), "trough": iso(dd.get("trough")), "since": iso(dd.get("since"))}}


def returns_note(row, source: str, has_series: bool) -> Optional[str]:
    if not row["active"]:
        return "This scheme has stopped publishing NAVs, so no current return is shown."
    if row["option_class"] == "IDCW":
        return "Returns are not worked out for IDCW (dividend) options: each payout lowers the NAV, so NAV-to-NAV change would understate what an investor earned. See the Growth option of the same fund."
    if row["option_class"] != "Growth":
        return "AMFI does not state a Growth option for this scheme, so NAV-to-NAV returns are not shown: any payout it made would be missing from them."
    if not has_series:
        return "NAV history is fetched when a scheme is opened and could not be fetched right now, so the risk figures are missing; try again in a moment."
    return None


async def detail_payload(app, row) -> dict:
    days, navs, complete, source, note = await load_series(app, row)
    m = metrics_for(days, navs, complete) if days and row["option_class"] == "Growth" and row["active"] else None
    async with app.state.store.pool.acquire() as conn:
        kin = await conn.fetch("SELECT code, name, plan, option_class, option_label, nav, nav_date, active, isin FROM mf_schemes WHERE family = $1 AND code <> $2 ORDER BY plan, option_class, name LIMIT 40",
                               row["family"], row["code"])
        facts = await _facts(conn)
        from .mf_lineage import notes as lineage_notes
        earlier = await lineage_notes(conn, row["code"])   # task #281: the history includes an earlier code's NAVs (a takeover gave the scheme a new code)
        gsib = (await growth_siblings(conn, [row["code"]])).get(row["code"]) if row["option_class"] != "Growth" else None
        etf = await conn.fetchval(f"SELECT ({ETF_OF_SCHEME}) FROM mf_schemes s WHERE s.code = $1", row["code"])  # nosec B608 - a fixed sub-query; the code is bound
    empty = {"value": None, "kind": "absolute", "from": None, "why": returns_note(row, source, bool(days))}
    ret = returns_json(m) if m else {k: {**empty, "kind": "cagr" if mo > 12 else "absolute"} for k, mo, _ in HORIZONS}
    if not m:
        ret = ret_from_row(row, ret)
    risk = risk_json(m) if m else {"vol1y": {"value": None, "why": empty["why"]}, "vol3y": {"value": None, "why": empty["why"]}, "maxDrawdown": {"value": None, "why": empty["why"], "peak": None, "trough": None, "since": None}}
    change = day_change(row)
    if len(days) >= 2 and days[-1] == row["nav_date"].toordinal() if days and row["nav_date"] else False:
        # the 1 day change straight from the last two NAVs of the series (the scheme's own previous NAV date is named, it can be a few days back)
        change = {"abs": round(navs[-1] - navs[-2], 6), "pct": round((navs[-1] / navs[-2] - 1) * 100, 2), "since": date.fromordinal(days[-2]).isoformat()}
    return {"code": row["code"], "name": row["name"], "isin": row["isin"], "isinReinvest": row["isin_reinvest"], "amc": row["amc"], "category": row["category"],
            "categoryGroup": category_group(row["category"]), "schemeType": row["scheme_type"], "plan": row["plan"], "optionClass": row["option_class"], "option": row["option_label"],
            "active": row["active"], "nav": row["nav"], "navDate": iso(row["nav_date"]), "prevNav": row["prev_nav"], "prevDate": iso(row["prev_date"]), "change": change,
            "returns": ret, "risk": risk, "retDate": iso(row["metrics_date"]), "returnsNote": returns_note(row, source, bool(days)) if not m and ret["1y"]["value"] is None and ret["5y"]["value"] is None else None,
            "series": series_block(days, navs) if m else {},
            "history": {"source": source if days else None, "from": iso(date.fromordinal(days[0])) if days else None, "to": iso(date.fromordinal(days[-1])) if days else None,
                        "points": len(days), "complete": complete, "note": note if source != "amfi" else (earlier["note"] if earlier and days else None),
                        "earlier": earlier if days else None},
            "family": [{"code": k["code"], "name": k["name"], "plan": k["plan"], "optionClass": k["option_class"], "option": k["option_label"], "nav": k["nav"],
                        "navDate": iso(k["nav_date"]), "active": k["active"], "isin": k["isin"] or None} for k in kin],   # task #183: each option by its ISIN
            "growthReturns": gsib, "growthReturnsWhy": NO_GROWTH_SIBLING if row["option_class"] != "Growth" and gsib is None else None,   # task #281
            "sip": sip_block(row),   # task #484: the SIP return (XIRR) on the fund's own page, the same figures as the list and the screener
            "notAvailable": await scheme_not_available(app, row),
            "etfSymbol": etf,   # task #542 (item 14): set for an ETF; the app opens /etfs/<symbol>, its one page
            **facts,
            "navLatest": facts["dataDate"],   # task #656: the NAV in use, so a live scheme still on an older NAV shows its date in amber
            "dataDate": iso(row["nav_date"]) or facts["dataDate"]}   # task #542 (M62): a fund's page is dated by the NAV it shows


# Task #542 (item 14): an ETF has one page, /etfs/<symbol>. AMFI files every ETF as a scheme too (NIFTYBEES is scheme 140084), so its scheme code is
# matched to its exchange symbol by ISIN (etf_funds holds the ETFs listed on NSE, by ISIN). Used as a sub-query on mf_schemes aliased `s`.
ETF_OF_SCHEME = "SELECT e.symbol FROM etf_funds e WHERE e.isin IN (s.isin, s.isin_reinvest) ORDER BY e.active DESC, e.symbol LIMIT 1"


SIP_WHY_IDCW = "Not worked out for an IDCW (payout) option: each payout lowers the NAV. See the Growth option of the same fund."


def sip_block(row) -> dict:
    """Task #484: a monthly SIP's yearly rate (XIRR) over 3 and 5 years, as stored by the nightly SIP job (mf_schemes.sip3y / sip5y, see the rules above
    under "SIP returns"), valued at the scheme's latest NAV. Each blank carries its reason."""
    def one(key: str, months: int) -> dict:
        v = row[key]
        if v is not None:
            return {"value": rnd(v), "why": None}
        if row["option_class"] != "Growth":
            return {"value": None, "why": SIP_WHY_IDCW}
        if not row["active"]:
            return {"value": None, "why": "This scheme no longer publishes a NAV."}
        return {"value": None, "why": f"Needs a month-end NAV for each of the last {months} months; younger schemes, and month-ends not loaded yet, have none."}
    return {"3y": one("sip3y", 36), "5y": one("sip5y", 60), "asOf": iso(row["nav_date"])}


async def _scheme(request: Request, code: int):
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow(f"SELECT {LIST_COLS}, isin, isin_reinvest, family FROM mf_schemes WHERE code = $1", code)  # nosec B608 - fixed column list; the scheme code is a bound parameter
    if not row:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")
    return row


@router.get("/compare")
async def compare(request: Request, ids: str = Query("", max_length=60), range: str = Query("1Y", pattern="^(1M|6M|1Y|3Y|5Y|10Y|MAX)$")) -> Response:
    """2 to 4 schemes side by side: facts, returns, risk, and each NAV series rebased to 100 on the first day all of them have a NAV in the range."""
    try:
        codes = list(dict.fromkeys(int(x) for x in ids.split(",") if x.strip()))
    except ValueError:
        raise fail(400, "bad_request", "ids must be scheme codes separated by commas.")
    if not 2 <= len(codes) <= 4 or any(not 0 < c < 10**7 for c in codes):
        raise fail(400, "bad_request", "Compare 2 to 4 schemes: ids=code1,code2.")

    async def build():
        rows = [await _scheme(request, c) for c in codes]
        loaded = [await load_series(request.app, r) for r in rows]
        funds, spans = [], []
        for r, (days, navs, complete, source, note) in zip(rows, loaded):
            ok = bool(days) and r["option_class"] == "Growth" and r["active"]
            m = metrics_for(days, navs, complete) if ok else None
            empty = returns_note(r, source, bool(days))
            ret = returns_json(m) if m else ret_from_row(r, {k: {"value": None, "kind": "cagr" if mo > 12 else "absolute", "from": None, "why": empty} for k, mo, _ in HORIZONS})
            risk = risk_json(m) if m else {"vol1y": {"value": None, "why": empty}, "vol3y": {"value": None, "why": empty}, "maxDrawdown": {"value": None, "why": empty, "peak": None, "trough": None, "since": None}}
            start = None   # index of the NAV the range starts from; None when this fund's history does not reach back that far
            if ok and len(days) > 1:
                start = 0 if range == "MAX" else bisect_right(days, shift_months(date.fromordinal(days[-1]), dict(RANGES)[range]).toordinal()) - 1
                start = start if start >= 0 else None
            spans.append((days, continuous(days, navs) if ok else navs, start))   # the rebased line follows the money, not a face-value change
            funds.append({"code": r["code"], "name": r["name"], "amc": r["amc"], "category": r["category"], "plan": r["plan"], "option": r["option_label"], "optionClass": r["option_class"],
                          "nav": r["nav"], "navDate": iso(r["nav_date"]), "change": day_change(r), "active": r["active"], "returns": ret, "risk": risk, "retDate": iso(r["metrics_date"]),
                          "history": {"source": source if days else None, "from": iso(date.fromordinal(days[0])) if days else None, "note": note if source != "amfi" else None}})
        # rebase: the common start is the latest of the funds' range starts; every fund shows its NAV on or before that day as 100
        chart = None
        if all(st is not None for _, _, st in spans):
            common = max(d[st] for d, _, st in spans)
            chart = {"from": date.fromordinal(common).isoformat(), "range": range, "series": []}
            for f, (d, v, _) in zip(funds, spans):
                i0 = bisect_right(d, common) - 1
                dd, vv = thin(d[i0:], v[i0:], RANGE_CAP[range])
                chart["series"].append({"code": f["code"], "t": [date.fromordinal(x).isoformat() for x in dd], "v": [round(x / v[i0] * 100, 4) for x in vv]})
        async with request.app.state.store.pool.acquire() as conn:
            facts = await _facts(conn)
            await attach_growth_returns(conn, funds)   # task #281: an IDCW option compared shows its Growth option's returns, labelled as such
        return {"funds": funds, "chart": chart, "chartNote": None if chart else "A rebased chart needs NAV history for every fund over this range; try a shorter one.",
                "notAvailable": None, **facts}   # task #281: the per-scheme note is on each fund's page (/api/mf/<code>); no fixed list here
    return await cached_json(request, "compare", f"{codes}|{range}", build)


@router.get("/status")
async def run_status(request: Request) -> Response:
    """When each load step last ran and how it ended (no secrets: counts, statuses and our own error text)."""
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT key, value, updated_at FROM mf_meta WHERE key LIKE 'run:%' OR key = 'refresh'")
    body = {r["key"]: (json.loads(r["value"]) if isinstance(r["value"], str) else r["value"]) for r in rows}
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers={"Cache-Control": "no-store"})


# ---- developer file 37: the add boxes' fund search (MF portfolio: the add box and Add several)
SEARCH_FUNDS_MAX = 50


def fund_groups(rows: Sequence) -> List[dict]:
    """Scheme rows (in search order) -> one row per fund, the way the add boxes show them: fund house + name (case and spaces ignored), every plan and
    option under `variants`, in the order the search ranked them. The fund size is the fund's own (all plans together), in crore."""
    out: List[dict] = []
    at: Dict[str, dict] = {}
    for r in rows:
        key = f"{(r['amc'] or '').strip().lower()}|{r['name'].strip().lower()}"
        g = at.get(key)
        if g is None:
            aum = r["aum_lakh"]
            g = at[key] = {"key": key, "name": r["name"].strip(), "amc": r["amc"], "category": r["category"],
                           "aum": None if aum is None else round(aum / 100, 2), "aumAsOf": iso(r["aum_asof"]), "variants": []}
            out.append(g)
        g["variants"].append({"code": r["code"], "name": r["name"], "amc": r["amc"], "category": r["category"], "plan": r["plan"],
                              "option": r["option_label"], "active": r["active"], "navDate": iso(r["nav_date"])})
    return out


@router.get("/search")
async def search_funds(request: Request, q: str = Query("", max_length=80), limit: int = Query(30, ge=1, le=SEARCH_FUNDS_MAX)) -> Response:
    """One row per fund for the add boxes, best match first and, among equal matches, the larger fund first (`SearchIndex.search`). `total` counts every
    fund that matches, so a box can say it shows 30 of 35 and that typing more narrows it. A fund is found by its ISIN too. Schemes that stopped
    publishing NAVs are left out, as in the list. Fewer than two letters or digits: nothing."""
    text = q.strip()

    async def build():
        store = request.app.state.store
        codes: List[int] = []
        if ISIN_RE.match(text.upper()):
            async with store.pool.acquire() as conn:
                codes = [r["code"] for r in await conn.fetch("SELECT code FROM mf_schemes WHERE isin = $1 OR isin_reinvest = $1 ORDER BY code", text.upper())]
        elif len(re.sub(r"[^0-9A-Za-z]", "", text)) >= 2:
            codes = (await _search_index(store)).search(text) or []
        rows: Sequence = []
        if codes:
            async with store.pool.acquire() as conn:
                rows = await conn.fetch("SELECT code, name, amc, category, plan, option_label, active, nav_date, aum_lakh, aum_asof FROM mf_schemes "
                                        "WHERE active AND code = ANY($1::int[]) ORDER BY array_position($1::int[], code)", codes)
        funds = fund_groups(rows)
        return {"q": text, "total": len(funds), "items": funds[:limit]}
    return await cached_json(request, "search", json.dumps([text.lower(), limit]), build)


@router.get("/hot")
async def hot_list(request: Request) -> Response:
    """The schemes kept ready (rebuilt every night): list rows with their rank, answered from Redis, else from the small mf_hot table."""
    store = request.app.state.store
    try:
        body = await store.redis.get("mf:hot:list")
    except Exception:
        body = None
    if body is None:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT rank, basis, item FROM mf_hot ORDER BY rank")
            facts = await _facts(conn)
        items = [{**(json.loads(r["item"]) if isinstance(r["item"], str) else r["item"]), "rank": r["rank"]} for r in rows]
        body = dumps({"basis": rows[0]["basis"] if rows else None, "items": items, **facts})
        if rows:
            try:
                await store.redis.set("mf:hot:list", body, ex=HOT_TTL)
            except Exception:
                pass
    return Response(content=body, media_type="application/json", headers={"Cache-Control": CACHE_HEADER})


WISH_MAX = 100   # task #375: the most schemes a member keeps in the Mutual Funds wishlist (routes PUT /api/me/fund-wishlist checks the same)


@router.get("/rows")
async def rows_by_code(request: Request, codes: str = Query("", max_length=900)) -> Response:
    """Task #375: the list rows of the schemes given by code (at most 100, comma separated), in the order given, for the Mutual Funds page's
    Wishlist tab: the same row shape, checklist peers and data dates as the list, so the same table draws them. A code that is no scheme is left out."""
    try:
        want = [int(c) for c in codes.split(",") if c.strip()]
    except ValueError:
        raise fail(400, "bad_request", "codes: scheme codes, comma separated.")
    want = list(dict.fromkeys(c for c in want if 0 < c < 10_000_000))[:WISH_MAX]
    if not want:
        return Response(content=dumps({"items": [], "peers": {}}), media_type="application/json", headers={"Cache-Control": CACHE_HEADER})
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {LIST_COLS} FROM mf_schemes LEFT JOIN mf_screen ON x_code = code WHERE code = ANY($1::int[])", want)  # nosec B608 - fixed column list; the codes are a bound parameter
        facts = await _facts(conn)
        dash = await _meta(conn, "dashboard") or {}
        by = {r["code"]: list_item(r) for r in rows}
        items = [by[c] for c in want if c in by]
        await attach_growth_returns(conn, items)
        await attach_aum_watch(conn, items)
    peers = {k: v for k, v in (dash.get("peers") or {}).items() if k in {i["checklist"]["peer"] for i in items if i["checklist"]}}
    return Response(content=dumps({"items": items, "peers": peers, **facts}), media_type="application/json", headers={"Cache-Control": CACHE_HEADER})


FACT_KEYS = ("aum", "terRegular", "terDirect", "exitLoad", "benchmark", "managers", "riskometer", "launchDate", "minInvestment")
NO_FACTS = "The fund house's monthly disclosure is not loaded yet."
NO_PORTFOLIO = "The fund house's monthly portfolio disclosure is not loaded yet."


async def _disclosure(request: Request, fn_name: str, code: int):
    """Call finlit.disclosure.<fn_name>(pool, code) defensively: the module belongs to the data-source side and may not exist yet. None when unavailable."""
    try:
        from . import disclosure
        fn = getattr(disclosure, fn_name)
    except Exception:
        return None
    try:
        return await fn(request.app.state.store.pool, code)
    except Exception:
        log.warning("disclosure.%s failed for %s", fn_name, code, exc_info=True)
        return None


ISIN_RE = re.compile(r"^IN[A-Z0-9]{10}$")


async def _by_isin(request: Request, code: str, suffix: str = "") -> Optional[Response]:
    """Task #183 (COMMON-RULES 9): /api/mf/{ISIN} works. A scheme's ISIN (growth / payout, or its reinvestment ISIN) answers with a redirect to the
    scheme's code URL, so every scheme keeps one cached copy. A number is left to the route; anything else is not a scheme."""
    if code.isdigit():
        return None
    isin = code.strip().upper()
    if not ISIN_RE.match(isin):
        raise fail(404, "not_found", "No mutual fund scheme has this code or ISIN.")
    async with request.app.state.store.pool.acquire() as conn:
        hit = await conn.fetchval("SELECT code FROM mf_schemes WHERE isin = $1 OR isin_reinvest = $1 ORDER BY (isin = $1) DESC, active DESC, code LIMIT 1", isin)
    if hit is None:
        raise fail(404, "not_found", "No mutual fund scheme has this ISIN.")
    return RedirectResponse(f"/api/mf/{hit}{suffix}", status_code=307, headers={"Cache-Control": CACHE_HEADER})


@router.get("/{code}/aum-watch")
async def aum_watch_route(request: Request, code: str) -> Response:
    """Task #497: the fund report's AUM watch: the alert (or why there is none), month-end AUM and the similar funds' median, indexed, with source and date."""
    moved = await _by_isin(request, code, "/aum-watch")
    if moved is not None:
        return moved
    try:
        c = int(code)
    except ValueError:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")
    if not 0 < c < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")

    async def build():
        async with request.app.state.store.pool.acquire() as conn:
            return await mfaum.watch_for_code(conn, c)
    return await cached_json(request, "aumwatch", str(c), build)


@router.get("/{code}/facts")
async def facts_route(request: Request, code: str) -> Response:
    moved = await _by_isin(request, code, "/facts")
    if moved is not None:
        return moved
    code = int(code)  # type: ignore[assignment]
    """Fund facts, each {value, asOf, source} or {unavailable: reason}. Category and fund house come from AMFI's NAV file; the rest from the disclosure module."""
    if not 0 < code < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")

    async def build():
        row = await _scheme(request, code)
        got = await _disclosure(request, "get_facts", code)
        got = got if isinstance(got, dict) else {}
        out = {}
        for k in FACT_KEYS:
            v = got.get(k)
            out[k] = v if isinstance(v, dict) and ("value" in v or "unavailable" in v) else {"unavailable": NO_FACTS if not got else "Not published in the sources loaded for this scheme."}
        src = {"source": SOURCE, "asOf": iso(row["nav_date"])}
        out["category"] = {"value": row["category"], **src}
        out["amc"] = {"value": row["amc"], **src}
        return {"code": code, "facts": out, "order": [*FACT_KEYS, "category", "amc"]}
    return await cached_json(request, "facts", str(code), build)


@router.get("/{code}/portfolio")
async def portfolio_route(request: Request, code: str) -> Response:
    moved = await _by_isin(request, code, "/portfolio")
    if moved is not None:
        return moved
    code = int(code)  # type: ignore[assignment]
    """The latest monthly portfolio (finlit.disclosure.get_portfolio) or {unavailable: reason}."""
    if not 0 < code < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")

    async def build():
        row = await _scheme(request, code)
        got = await _disclosure(request, "get_portfolio", code)
        if isinstance(got, dict) and got.get("holdings") is not None:
            return got
        from .portfolios import looks_excluded
        if looks_excluded(row["amc"] or ""):              # never loaded by design (Zerodha CASE): "not loaded yet" would be untrue (27 Dec 2026)
            return {"unavailable": NOT_LOADED_HOUSE}
        if got is None:                                    # a new fund: its first monthly portfolio may not be out yet (27 Dec 2026, the coordinator)
            async with request.app.state.store.pool.acquire() as conn:
                launch = await conn.fetchval("SELECT x_launch FROM mf_screen WHERE x_code = $1", code)
            why = new_fund_why(launch, date.today())
            if why:
                return {"unavailable": why}
        return {"unavailable": NO_PORTFOLIO if got is None else "No portfolio is published for this scheme in the sources loaded."}
    return await cached_json(request, "portfolio2", str(code), build)   # "2": holdings named by NSE industry (task #192 round 3)


@router.get("/{code}")
async def detail(request: Request, code: str) -> Response:
    moved = await _by_isin(request, code, "")
    if moved is not None:
        return moved
    code = int(code)  # type: ignore[assignment]
    if not 0 < code < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")
    store = request.app.state.store
    try:
        await store.redis.hincrby(OPENS_KEY, str(code), 1)   # feeds the fallback hot ranking
    except Exception:
        pass
    try:
        hot = await store.redis.get(f"mf:hot:d:{code}")   # a hot scheme: finished page, no database work
    except Exception:
        hot = None
    if hot is not None and b'"etfSymbol"' not in (hot if isinstance(hot, bytes) else str(hot).encode()):
        hot = None   # task #542 (item 14): a page built before the ETF link was added is rebuilt below (the nightly hot set catches up)
    if hot is not None:
        return Response(content=hot, media_type="application/json", headers={"Cache-Control": CACHE_HEADER, "ETag": etag_for(hot), "X-MF-Path": "hot"})

    async def build():
        return await detail_payload(request.app, await _scheme(request, code))
    return await cached_json(request, "detail", str(code), build)


# ====================================================================================== command line (local runs)

async def _main(argv: List[str]) -> int:
    """python -m finlit.mf refresh | backfill [--amc ID_OR_NAME|all] [--force] | rebuild   (uses DATABASE_URL / REDIS_URL like the worker)"""
    import argparse
    from .config import get_settings
    from .store import Store
    p = argparse.ArgumentParser(prog="finlit.mf")
    p.add_argument("cmd", choices=["refresh", "backfill", "rebuild"])
    p.add_argument("--amc", default="all")
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    settings = get_settings()
    store = await Store.connect(settings, migrate=True)
    try:
        out = await (refresh(store, settings) if a.cmd == "refresh" else backfill(store, settings, amc=a.amc, force=a.force) if a.cmd == "backfill" else rebuild(store))
        print(json.dumps(out, indent=1, default=str))
    finally:
        await store.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main(sys.argv[1:])))
