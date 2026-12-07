"""FinLit-computed gauges (Global Desk Part 26, docs/WORLD.md, task #581): figures FinLit works out itself from free inputs, each one a pure,
versioned formula, saved with the exact inputs it read so any day can be worked out again by hand.

The gauges, in order of use to a reader in India (each "Computed by FinLit from <sources>", with its as-of date and a link to its method):
  1. overnight_india   Overnight India signal: the India funds and Indian ADRs in New York (INDA and EPI for the broad market; HDB and IBN for
                       financial services, INFY and WIT for IT, RDY for healthcare), each one's move from the US open to the US close (India's
                       market is shut throughout) in rupees, averaged within its sector and weighted by the Nifty 50's sector shares (D45).
  2. adr_premium       Indian ADR premium: each ADR's price in rupees per Indian share against that share's NSE close, and their average.
  3. dollar            Dollar gauge: the US rate lead, the effective Fed funds rate less the ECB's deposit rate, the Bank of England's Bank Rate
                       and the Bank of Japan's overnight call rate, averaged; beside it the Fed's broad dollar index and its change over a month.
  4. import_basket     India import basket: the World Bank's monthly prices of crude oil, gold, coal, edible oils and fertilisers, weighted by
                       what India paid for each in 2025 (UN Comtrade), 2025 = 100 (D46).
  5. shipping_stress   Shipping-lane stress: ships through Hormuz, Bab el-Mandeb, Suez and Malacca over the last 7 days against each lane's 2025
                       daily average (IMF PortWatch), the average shortfall in per cent; Drewry's World Container Index beside it (D47).
  6. nifty_realised_vol  India VIX stand-in: the Nifty 50's realised volatility over the last 20 sessions, annualised, from FinLit's own index
                       store. Realised (what the index did), not implied (what options price in, which India VIX is).
Not built yet, with the reason (PLANNED): the policy path and the India activity pulse.

Every formula is `work(inputs) -> Calc`: the value and the rows a reader needs to redo the sum come from the same arithmetic. A change to a
formula or to one of its fixed tables is a new version: rows of the old version stay as they were. A gauge whose inputs are missing has no row
for that day; the page shows a dash and the reason (`why`), as the world markets rows do (world/markets.py). Nothing is filled in or guessed.

The job, `world-gauges` (refresh-world-gauges --max-minutes 3, hourly; jobs/registry.py): fetches the inputs that are due (world/gauge_feeds.py:
Yahoo every run, the rates abroad, PortWatch and Drewry twice a day, the Pink Sheet once a day), stores them in world_quotes_daily, computes
every gauge for the days its inputs cover and upserts world_gauges (migration 191). Read by GET /api/world/gauges and /api/world/gauges/{id}
(world/gauges_api.py). Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import httpx

from . import gauge_feeds as F
from .adapters.http import Http

log = logging.getLogger("finlit.world.gauges")

META = "world.gauges"            # macro_meta: when each feed was last asked, what it said, and why each gauge is blank
DEADLINE_MIN = 3.0
DUE_H = {"yahoo": 0.75, "rates": 12.0, "portwatch": 12.0, "drewry": 12.0, "pink": 20.0}
HISTORY_D = 400                  # the days of each daily gauge worked out again on every run, from the store (rows that did not change are kept)
DISCLAIMER = ("FinLit's gauges are worked out by FinLit from the sources named on each one; they are not official figures and describe what the "
              "inputs did. Information only, not investment advice.")
# FinLit's own stores, named as sources beside the register's rows
OWN = {"finlit-nse-closes": ("NSE closes (FinLit's price store)", "Each share's NSE close, as FinLit stores it every evening from NSE's end-of-day file and Dhan."),
       "finlit-index-closes": ("Nifty 50 closes (FinLit's index store)", "The Nifty 50's daily closes, as FinLit's flows job keeps them.")}


# ------------------------------------------------------------------------------------------------------------------ fixed tables
# The Nifty 50's sector shares, copied by hand from NSE Indices' factsheet; a newer factsheet is a new version of overnight_india.
NIFTY_SECTORS = {"asOf": "2026-11-30", "table": "NSE Indices, Nifty 50 factsheet of 30 Nov 2026 (sector representation, % of the index)",
                 "url": "https://www.niftyindices.com/Factsheet/ind_nifty50.pdf",
                 "shares": {"financial": 39.18, "it": 7.91, "health": 4.52}}
# bucket -> (name, the Nifty sector it stands for, the instruments that read it)
BUCKETS: Dict[str, Tuple[str, str, Tuple[str, ...]]] = {
    "financial": ("Financial services", "Financial Services", ("adr_hdb", "adr_ibn")),
    "it": ("IT", "Information Technology", ("adr_infy", "adr_wit")),
    "health": ("Healthcare", "Healthcare", ("adr_rdy",)),
    "broad": ("Rest of the market", "every other sector", ("inda", "epi")),
}
# ADR -> (the NSE share, Indian shares per ADR): the depositary ratio in each company's annual report on Form 20-F, checked on 7 Dec 2026
# against the prices of 4 Dec 2026 (each ADR within 5% of its NSE price in rupees at that ratio).
ADRS: Dict[str, Tuple[str, int]] = {"adr_infy": ("INFY", 1), "adr_wit": ("WIPRO", 1), "adr_hdb": ("HDFCBANK", 3), "adr_ibn": ("ICICIBANK", 2),
                                    "adr_rdy": ("DRREDDY", 1)}
RATIO_SOURCE = "Each company's annual report on Form 20-F (Indian shares per American depositary share), checked on 7 Dec 2026"
# What India paid for each good in 2025, US$ million, from UN Comtrade (India as reporter, imports from the world, calendar 2025, HS codes):
# the query is https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&period=2025&flowCode=M&partnerCode=0&cmdCode=<codes>.
IMPORTS = {"year": 2025, "table": "UN Comtrade, India's merchandise imports in 2025 (US$ million, as India reported them)",
           "url": "https://comtradeplus.un.org/",
           "goods": {"pk_brent": ("Crude oil (Brent price)", "2709", 138860.2), "pk_gold": ("Gold", "7108", 58902.3),
                     "pk_coal_au": ("Coal (Australian price)", "2701", 26818.7), "pk_palm_oil": ("Palm oil", "1511", 8308.6),
                     "pk_soybean_oil": ("Soybean oil", "1507", 6494.8), "pk_sunflower_oil": ("Sunflower oil", "1512", 3459.6),
                     "pk_dap": ("DAP and mixed fertilisers", "3105", 7147.4), "pk_urea": ("Urea and nitrogen fertilisers", "3102", 5074.4),
                     "pk_potash": ("Potash fertilisers", "3104", 1320.4)}}
RATES_ABROAD = (("ecb_dfr", "ECB", "deposit facility rate", "ecb-policy-rates"), ("boe_bank_rate", "Bank of England", "Bank Rate", "boe-bank-rate"),
                ("boj_call", "Bank of Japan", "overnight call rate (daily average)", "boj-api"))
WINDOW_D = 7          # shipping: the days averaged
VOL_N = 20            # realised volatility: daily returns
YEAR_SESSIONS = 252


# ------------------------------------------------------------------------------------------------------------------ the formulas
@dataclass
class Calc:
    value: Optional[float]
    why: Optional[str] = None
    rows: List[List[str]] = field(default_factory=list)     # [label, figure] lines a reader can redo the sum with
    sum: str = ""                                           # the sum itself, written out
    lines: List[str] = field(default_factory=list)          # one-line context shown on the tile (not part of the value)


def pct(x: float, d: int = 2) -> str:
    """+0.42% / −0.42% (a true minus sign)."""
    s = f"{abs(x):,.{d}f}%"
    return ("−" if x < 0 and round(abs(x), d) else "+") + s


def num(x: float, d: int = 2) -> str:
    return ("−" if x < 0 and round(abs(x), d) else "") + f"{abs(x):,.{d}f}"


def dd(iso: Optional[str]) -> str:
    """2026-12-04 -> 4 Dec 2026; 2026-11 -> Nov 2026."""
    if not iso:
        return "no date"
    try:
        if len(iso) == 7:
            return f"{date.fromisoformat(iso + '-01'):%b %Y}"
        d = date.fromisoformat(iso[:10])
        return f"{d.day} {d:%b %Y}"
    except ValueError:
        return iso


def chain(xs: Sequence[float], d: int = 2) -> str:
    """98.0 + 24.0 − 9.3 + 8.6: a sum written out with its signs."""
    out = ""
    for i, x in enumerate(xs):
        t = f"{abs(x):,.{d}f}"
        neg = x < 0 and round(abs(x), d) > 0
        out += (("−" if neg else "") + t) if i == 0 else ((" − " if neg else " + ") + t)
    return out


def _move(a: float, b: float) -> float:
    return (b / a - 1) * 100


def work_overnight(inp: Dict[str, Any]) -> Calc:
    """Each instrument's move from the US open to the US close in rupees, (close / open) x (rupee at the close / rupee at the open) - 1; the
    average of each sector's instruments; the sum of the sector averages weighted by the Nifty 50's shares (the rest of the market takes
    100% less the three named sectors), over the sectors that have a price (their weights scaled up to 100%)."""
    fx = inp.get("rupee") or {}
    if not fx.get("open") or not fx.get("close"):
        return Calc(None, "The rupee rate at the US open and close is missing, so the moves cannot be put in rupees.")
    fxr = fx["close"] / fx["open"]
    shares = inp["weights"]["shares"]
    weights = {**{k: shares[k] for k in ("financial", "it", "health")}, "broad": round(100 - sum(shares[k] for k in ("financial", "it", "health")), 2)}
    rows: List[List[str]] = [["Rupee per US$ at the US open → close", f"{fx['open']:.4f} → {fx['close']:.4f} ({pct(_move(fx['open'], fx['close']), 3)})"]]
    by: Dict[str, List[float]] = {}
    for i in inp.get("instruments") or []:
        if not i.get("open") or not i.get("close"):
            continue
        m = (i["close"] / i["open"] * fxr - 1) * 100
        by.setdefault(i["bucket"], []).append(m)
        rows.append([f"{i['symbol']} ({BUCKETS[i['bucket']][0]})", f"US$ {i['open']:.2f} → {i['close']:.2f}: {pct(_move(i['open'], i['close']))} in US$, {pct(m)} in rupees"])
    if "broad" not in by:
        return Calc(None, "Neither INDA nor EPI has a price for this session, so the broad market is not read.", rows)
    have = [b for b in BUCKETS if b in by]
    cover = sum(weights[b] for b in have)
    if cover < 75:
        return Calc(None, f"Only {cover:.0f}% of the Nifty 50's weight has a price for this session (75% is needed).", rows)
    terms = []
    total = 0.0
    for b in have:
        avg = sum(by[b]) / len(by[b])
        w = weights[b] / cover
        total += w * avg
        terms.append(f"{w:.4f} × ({pct(avg)})")
        rows.append([f"{BUCKETS[b][0]}: weight {weights[b]:.2f}% of the Nifty 50", f"average {pct(avg)}"])
    missing = [BUCKETS[b][0] for b in BUCKETS if b not in by]
    value = round(total, 2)
    s = " + ".join(terms) + f" = {pct(value)}"
    lines = [f"US session of {dd(inp['session']['date'])}" + ("" if inp["session"].get("complete") else ", still trading")]
    if missing:
        lines.append("No price for " + ", ".join(missing) + "; the other weights are scaled up to 100%.")
    sm = inp.get("smallCaps")
    if sm and sm.get("open") and sm.get("close"):
        lines.append(f"Smaller companies (SMIN), not in the figure: {pct((sm['close'] / sm['open'] * fxr - 1) * 100)} in rupees")
    return Calc(value, None, rows, s, lines)


def work_adr_premium(inp: Dict[str, Any]) -> Calc:
    """Each ADR's price in rupees per Indian share, ADR close x rupees per US$ / shares per ADR, against the share's NSE close: premium =
    rupee price / NSE close - 1. The figure is the average of the ADRs with both prices (at least three of the five)."""
    fx = (inp.get("rupee") or {}).get("rate")
    if not fx:
        return Calc(None, "The rupee rate at the US close is missing.")
    rows = [["Rupee per US$ at the US close", f"{fx:.4f}"]]
    prem: List[float] = []
    for a in inp.get("adrs") or []:
        if not a.get("adrClose") or not a.get("nseClose"):
            continue
        rupees = a["adrClose"] * fx / a["ratio"]
        p = (rupees / a["nseClose"] - 1) * 100
        prem.append(p)
        rows.append([f"{a['adr']} ({a['ratio']} share{'s' if a['ratio'] > 1 else ''} of {a['nse']})",
                     f"US$ {a['adrClose']:.2f} × {fx:.4f} ÷ {a['ratio']} = ₹{rupees:,.2f} against NSE ₹{a['nseClose']:,.2f} ({dd(a['nseDate'])}): {pct(p)}"])
    if len(prem) < 3:
        return Calc(None, f"Only {len(prem)} of the five ADRs have both an ADR price and an NSE close for this day (three are needed).", rows)
    value = round(sum(prem) / len(prem), 2)
    return Calc(value, None, rows, f"({chain(prem)}) ÷ {len(prem)} = {pct(value)}",
                [f"US close of {dd(inp['date'])}" + ("" if inp.get("complete", True) else ", still trading") + " against the latest NSE close"])


def work_dollar(inp: Dict[str, Any]) -> Calc:
    """The US rate lead over each bank, the effective Fed funds rate less its rate, in percentage points; the figure is their average."""
    us = inp.get("us") or {}
    abroad = [a for a in inp.get("abroad") or [] if a.get("rate") is not None]
    if us.get("rate") is None:
        return Calc(None, "The effective Fed funds rate is missing.")
    if len(abroad) < len(RATES_ABROAD):
        have = {a["bank"] for a in abroad}
        return Calc(None, "No rate stored yet for " + ", ".join(b for _s, b, _n, _r in RATES_ABROAD if b not in have) + ".")
    rows = [["Effective Fed funds rate", f"{us['rate']:.2f}% ({dd(us['date'])})"]]
    leads = []
    for a in abroad:
        lead = us["rate"] - a["rate"]
        leads.append(lead)
        rows.append([f"{a['bank']} {a['name']}", f"{a['rate']:.3f}% ({dd(a['date'])}); US lead {num(lead)} points"])
    value = round(sum(leads) / len(leads), 2)
    lines = []
    ix = inp.get("index") or {}
    if ix.get("value") is not None:
        line = f"Broad dollar index (Federal Reserve) {ix['value']:.2f} on {dd(ix['date'])}"
        m = inp.get("monthAgo") or {}
        if m.get("value"):
            ch = _move(m["value"], ix["value"])
            line += f", {pct(ch)} since {dd(m['date'])}"
            rows.append(["Broad dollar index, a month", f"{m['value']:.2f} ({dd(m['date'])}) → {ix['value']:.2f}: {pct(ch)}"])
        lines.append(line)
    return Calc(value, None, rows, f"({chain(leads)}) ÷ {len(leads)} = {num(value)} points", lines)


def work_basket(inp: Dict[str, Any]) -> Calc:
    """Each good's price against its 2025 average, weighted by what India paid for it in 2025: sum of w x price / 2025 average x 100."""
    goods = inp["weights"]["goods"]
    total = sum(g[2] for g in goods.values())
    rows, terms = [], []
    value = 0.0
    missing = []
    for sym, (name, hs, usd_m) in sorted(goods.items(), key=lambda kv: -kv[1][2]):
        p, b = (inp.get("prices") or {}).get(sym), (inp.get("base") or {}).get(sym)
        if not p or not b:
            missing.append(name)
            continue
        w = usd_m / total
        rel = p / b * 100
        value += w * rel
        terms.append(f"{w:.4f} × {rel:.2f}")
        rows.append([f"{name} (HS {hs}): {w * 100:.2f}% of the basket", f"{p:,.2f} against the 2025 average {b:,.2f} = {rel:.2f}"])
    if missing:
        return Calc(None, f"The Pink Sheet has no {dd(inp['month'])} price (or no 2025 average) for " + ", ".join(missing) + ".", rows)
    value = round(value, 2)
    return Calc(value, None, rows, " + ".join(terms) + f" = {value:.2f}", [f"Monthly average prices of {dd(inp['month'])}; 2025 = 100"])


def work_shipping(inp: Dict[str, Any]) -> Calc:
    """Each lane's ships a day over the window against its 2025 daily average, shortfall = (1 - window average / 2025 average) x 100; the figure
    is the average shortfall of the four lanes (above 0: fewer ships than in 2025)."""
    rows, terms, short = [], [], []
    for lane in inp.get("lanes") or []:
        days = [n for _d, n in lane.get("days") or []]
        if len(days) < 5 or not lane.get("base"):
            return Calc(None, f"{lane['name']}: only {len(days)} of the last {WINDOW_D} days are in PortWatch's data (five are needed).", rows)
        avg = sum(days) / len(days)
        s = (1 - avg / lane["base"]) * 100
        short.append(s)
        rows.append([lane["name"], f"{avg:.1f} ships a day over {len(days)} days against {lane['base']:.1f} a day in 2025: "
                                   + (f"{s:.1f}% fewer" if s >= 0 else f"{-s:.1f}% more")])
    if len(short) < len(F.LANES):
        return Calc(None, "Not every lane has transits stored for this window.", rows)
    value = round(sum(short) / len(short), 1)
    lines = []
    w = inp.get("wci")
    if w and w.get("value"):
        lines.append(f"Drewry World Container Index US${w['value']:,.0f} per 40ft container ({dd(w['date'])})"
                     + (f", {pct(_move(w['prev'], w['value']), 1)} on the week" if w.get("prev") else ""))
    lines.append("GDELT shipping coverage joins when the coverage store is built (Part 5).")
    return Calc(value, None, rows, f"({chain(short, 1)}) ÷ {len(short)} = {num(value, 1)}%", lines)


def work_vol(inp: Dict[str, Any]) -> Calc:
    """The sample standard deviation of the last 20 daily log returns ln(C_t / C_t-1), times the square root of 252, in per cent."""
    closes = [c for _d, c in inp.get("closes") or []]
    if len(closes) < VOL_N + 1 or any(c <= 0 for c in closes):
        return Calc(None, f"Fewer than {VOL_N + 1} Nifty 50 closes are stored for this window.")
    closes = closes[-(VOL_N + 1):]
    r = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    mean = sum(r) / len(r)
    var = sum((x - mean) ** 2 for x in r) / (len(r) - 1)
    sd = math.sqrt(var)
    value = round(sd * math.sqrt(YEAR_SESSIONS) * 100, 2)
    days = inp["closes"][-(VOL_N + 1):]
    rows = [["Window", f"{dd(days[0][0])} to {dd(days[-1][0])}: {len(closes)} closes, {len(r)} daily returns"],
            ["Average daily log return", f"{mean * 100:.4f}%"], ["Daily standard deviation (n − 1)", f"{sd * 100:.4f}%"]]
    return Calc(value, None, rows, f"{sd * 100:.4f}% × √252 = {value:.2f}%",
                ["Realised: how much the Nifty 50 moved, not India VIX, which is implied by option prices."])


@dataclass(frozen=True)
class Formula:
    id: str
    version: int
    label: str
    line: str                 # what it tells a reader, one line
    unit: str                 # "%", "points", "index", "% a year"
    cadence: str
    stale_d: int              # a newest day older than this shows a dash with the reason
    sources: Tuple[str, ...]  # register ids (and FinLit's own stores, OWN) its inputs come from
    method: Tuple[str, ...]
    work: Callable[[Dict[str, Any]], Calc]
    change: bool = True       # whether the change from the day before means something (not for the overnight signal: each night stands alone)


FORMULAS: Tuple[Formula, ...] = (
    Formula("overnight_india", 1, "Overnight India signal",
            "How India's shares traded in New York after India's market closed, in rupees, weighted like the Nifty 50.",
            "%", "Every hour while New York trades", 5, ("yahoo-chart", "nse-indices-factsheet"),
            ("India's market is shut while New York trades, so the India funds and Indian ADRs listed there move on news that comes after India's "
             "close. Each instrument's move from the US open to the US close (or its latest price while New York trades) is put in rupees with "
             "the rupee's move over the same hours: (close ÷ open) × (rupee at the close ÷ rupee at the open) − 1.",
             "The instruments are grouped by the Nifty 50 sector they stand for: HDFC Bank and ICICI Bank ADRs for financial services, Infosys and "
             "Wipro ADRs for IT, Dr. Reddy's ADR for healthcare, and the INDA and EPI funds for the rest of the market. Each group's average move "
             "is weighted by that sector's share of the Nifty 50 (NSE Indices' factsheet of 30 Nov 2026); the rest of the market takes the "
             "remaining share. SMIN (smaller companies) is shown beside the figure, not in it, as the Nifty 50 holds only large companies.",
             "It describes what these prices did; GIFT Nifty and the next morning's open can differ, as the instruments and hours are not the same."),
            work_overnight, change=False),
    Formula("adr_premium", 1, "Indian ADR premium",
            "How far Indian ADRs in New York trade above or below the same shares on the NSE, in rupees.",
            "%", "Every hour while New York trades", 5, ("yahoo-chart", "finlit-nse-closes"),
            ("Each ADR's price is turned into rupees per Indian share: ADR price × rupees per US$ ÷ the Indian shares one ADR holds (Infosys, "
             "Wipro and Dr. Reddy's 1, ICICI Bank 2, HDFC Bank 3). The premium is that rupee price against the share's latest NSE close, minus 1. "
             "The figure is the average premium of the ADRs that have both prices.",
             "The NSE close is from earlier the same day (India closes before New York opens), so part of a premium is news since India's close."),
            work_adr_premium),
    Formula("dollar", 1, "Dollar gauge: the US rate lead",
            "How much more US dollar deposits pay than euro, pound and yen ones, beside the Fed's broad dollar index.",
            "points", "Daily", 10, ("nyfed-effr", "ecb-policy-rates", "boe-bank-rate", "boj-api", "fed-h10"),
            ("The US rate lead over each central bank is the effective Fed funds rate less that bank's rate: the ECB's deposit facility rate, "
             "the Bank of England's Bank Rate and the Bank of Japan's overnight call rate. The figure is the average of the three leads, in "
             "percentage points. Each rate is the latest published on or before the day of the dollar index.",
             "Beside it: the Federal Reserve's broad dollar index (H.10) and its change over the month, as published. A wider lead has often "
             "gone with a firmer dollar; the two are shown together, not combined."),
            work_dollar),
    Formula("import_basket", 1, "India import basket",
            "The price of what India imports most, crude, gold, coal, edible oils and fertilisers, weighted by what India paid for each in 2025.",
            "index", "Monthly (World Bank Pink Sheet)", 50, ("worldbank-pinksheet", "un-comtrade-preview"),
            ("Each good's monthly average price from the World Bank's Pink Sheet is divided by its 2025 average and multiplied by 100. The figure "
             "is the sum of these, each weighted by India's 2025 import bill for that good (UN Comtrade, US$): crude oil, gold, coal, palm, "
             "soybean and sunflower oil, and urea, DAP and potash fertilisers. 2025 = 100.",
             "Prices are in US dollars, as the Pink Sheet gives them; the weights stay fixed until a new version."),
            work_basket),
    Formula("shipping_stress", 1, "Shipping-lane stress",
            "How many fewer ships pass India's main sea lanes than in 2025: Hormuz, Bab el-Mandeb, Suez and Malacca.",
            "%", "Daily (PortWatch is updated weekly)", 21, ("imf-portwatch", "drewry-wci"),
            ("For each lane, the ships a day over the last 7 days in IMF PortWatch's data are set against the lane's 2025 daily average: "
             "shortfall = (1 − 7-day average ÷ 2025 average) × 100. The figure is the average shortfall of the four lanes; above 0 means fewer "
             "ships than in 2025, below 0 more.",
             "Beside it: Drewry's World Container Index, the weekly price of shipping a 40ft container, as published."),
            work_shipping),
    Formula("nifty_realised_vol", 1, "India VIX stand-in: Nifty 50 realised volatility",
            "How much the Nifty 50 has swung over the last 20 sessions, as a yearly rate. Realised, not implied like India VIX.",
            "% a year", "Daily, after the close", 7, ("finlit-index-closes",),
            ("The daily log returns of the Nifty 50's last 21 closes, ln(close ÷ previous close); their sample standard deviation (dividing by "
             "n − 1) times √252, in per cent a year.",
             "This is realised volatility, what the index did. India VIX is implied volatility, what option prices expect for the next 30 days; "
             "the two often differ."),
            work_vol),
)
BY_ID = {f.id: f for f in FORMULAS}
PLANNED = (
    {"id": "policy_path", "label": "Policy path",
     "why": "Not built yet: its inputs (the Atlanta Fed's rate tracker, the FOMC projections, a Treasury-bill path, RBI's T-bill auctions and "
            "survey) have no reader in FinLit yet; the economic calendar (Part 8) brings them."},
    {"id": "india_pulse", "label": "India activity pulse",
     "why": "Not built yet: only IIP is stored today; GST collections, power demand and vehicle retail sales have no reader in FinLit yet. "
            "It is built once they do (Part 8)."},
)


def credit_line(sources: Iterable[str], reg: Dict[str, Dict[str, Any]]) -> str:
    names = []
    for s in sources:
        n = OWN.get(s, (None,))[0] or (reg.get(s) or {}).get("name") or s
        if n not in names:
            names.append(n)
    return "Computed by FinLit from " + ", ".join(names)


# ------------------------------------------------------------------------------------------------------------------ inputs from the store
def _pts(stored: Dict[str, Dict[str, List[Tuple[date, float]]]], sym: str) -> Tuple[Dict[date, float], Dict[date, str]]:
    """One symbol's closes, a day from the first source that has it (sources in the order the store lists them), and each day's source."""
    out: Dict[date, float] = {}
    src: Dict[date, str] = {}
    for sid, pts in (stored.get(sym) or {}).items():
        for d, v in pts:
            if d not in out:
                out[d], src[d] = v, sid
    return out, src


def _on_or_before(pts: Dict[date, float], d: date, max_age: int) -> Optional[Tuple[date, float]]:
    best = max((x for x in pts if x <= d), default=None)
    return (best, pts[best]) if best and (d - best).days <= max_age else None


def overnight_inputs(bars: Dict[str, Dict[date, F.Bar]], fx: Sequence[Tuple[datetime, Optional[float], Optional[float]]]) -> Dict[date, Dict[str, Any]]:
    """overnight_india's inputs, one per US session the funds or ADRs have a bar for."""
    out: Dict[date, Dict[str, Any]] = {}
    days = sorted({d for b in bars.values() for d in b})
    bucket_of = {s: b for b, (_n, _s, syms) in BUCKETS.items() for s in syms}
    for d in days:
        ref = next((bars[s][d] for s in ("inda", "epi", *bucket_of) if s in bars and d in bars[s]), None)
        if ref is None:
            continue
        end = ref.start + timedelta(minutes=F.SESSION_MIN)
        fo, fc = F.fx_at_open(list(fx), ref.start), F.fx_at_close(list(fx), ref.at if not ref.complete else end)
        inst = [{"symbol": F.ABROAD[s][0], "bucket": bucket_of[s], "open": round(bars[s][d].open, 4), "close": round(bars[s][d].close, 4)}
                for s in bucket_of if s in bars and d in bars[s]]
        sm = bars.get("smin", {}).get(d)
        out[d] = {"session": {"date": d.isoformat(), "start": ref.start.isoformat(), "end": end.isoformat(), "complete": ref.complete,
                              "asOf": ref.at.isoformat()},
                  "weights": NIFTY_SECTORS,
                  "rupee": {"open": round(fo[0], 4) if fo else None, "openAt": fo[1].isoformat() if fo else None,
                            "close": round(fc[0], 4) if fc else None, "closeAt": fc[1].isoformat() if fc else None, "symbol": F.FX_SYMBOL},
                  "instruments": inst,
                  "smallCaps": {"symbol": "SMIN", "open": round(sm.open, 4), "close": round(sm.close, 4)} if sm else None}
    return out


def adr_inputs(bars: Dict[str, Dict[date, F.Bar]], fx: Sequence[Tuple[datetime, Optional[float], Optional[float]]],
               nse: Dict[str, Dict[date, float]]) -> Dict[date, Dict[str, Any]]:
    out: Dict[date, Dict[str, Any]] = {}
    days = sorted({d for s in ADRS for d in bars.get(s, {})})
    for d in days:
        here = [bars[s][d] for s in ADRS if d in bars.get(s, {})]
        ref = here[0]
        t = ref.at if not ref.complete else ref.start + timedelta(minutes=F.SESSION_MIN)
        fc = F.fx_at_close(list(fx), t)
        adrs = []
        for s, (code, ratio) in ADRS.items():
            b = bars.get(s, {}).get(d)
            n = _on_or_before(nse.get(code, {}), d, 4)
            adrs.append({"adr": F.ABROAD[s][0], "nse": code, "ratio": ratio, "adrClose": round(b.close, 4) if b else None,
                         "nseClose": n[1] if n else None, "nseDate": n[0].isoformat() if n else None})
        out[d] = {"date": d.isoformat(), "complete": all(b.complete for b in here), "ratios": RATIO_SOURCE,
                  "rupee": {"rate": round(fc[0], 4) if fc else None, "at": fc[1].isoformat() if fc else None, "symbol": F.FX_SYMBOL}, "adrs": adrs}
    return out


def dollar_inputs(stored, since: date) -> Tuple[Dict[date, Dict[str, Any]], Dict[date, List[str]]]:
    dxy, dsrc = _pts(stored, "dxy")
    ff, fsrc = _pts(stored, "fedfunds")
    abroad = {sym: _pts(stored, sym) for sym, *_ in RATES_ABROAD}
    out, srcs = {}, {}
    for d in sorted(x for x in dxy if x >= since):
        us = _on_or_before(ff, d, 5)
        if not us:
            continue
        month = _on_or_before(dxy, d - timedelta(days=30), 7)
        ab, used = [], [dsrc[d], fsrc[us[0]]]
        for sym, bank, name, _sid in RATES_ABROAD:
            got = _on_or_before(abroad[sym][0], d, 10)
            if got:
                used.append(abroad[sym][1][got[0]])
            ab.append({"bank": bank, "name": name, "rate": got[1] if got else None, "date": got[0].isoformat() if got else None})
        out[d] = {"date": d.isoformat(), "index": {"value": dxy[d], "date": d.isoformat()},
                  "monthAgo": {"value": month[1], "date": month[0].isoformat()} if month else None,
                  "us": {"rate": us[1], "date": us[0].isoformat()}, "abroad": ab}
        srcs[d] = list(dict.fromkeys(used))
    return out, srcs


def basket_inputs(stored) -> Dict[date, Dict[str, Any]]:
    prices = {sym: _pts(stored, sym)[0] for sym in IMPORTS["goods"]}
    base = {}
    for sym, pts in prices.items():
        yr = [v for d, v in pts.items() if d.year == IMPORTS["year"]]
        if len(yr) == 12:
            base[sym] = round(sum(yr) / 12, 4)
    out = {}
    months = sorted({d for pts in prices.values() for d in pts if d.year >= IMPORTS["year"]})
    for m in months:
        out[m] = {"month": f"{m:%Y-%m}", "weights": IMPORTS, "base": base, "baseYear": IMPORTS["year"],
                  "prices": {sym: prices[sym].get(m) for sym in IMPORTS["goods"]}}
    return out


def shipping_inputs(stored, since: date) -> Dict[date, Dict[str, Any]]:
    lanes = {sym: _pts(stored, sym)[0] for sym in F.LANES}
    base = {}
    for sym, pts in lanes.items():
        yr = [v for d, v in pts.items() if d.year == 2025]
        if len(yr) >= 330:
            base[sym] = (round(sum(yr) / len(yr), 4), len(yr))
    wci = _pts(stored, "wci")[0]
    common = set.intersection(*(set(p) for p in lanes.values())) if all(lanes.values()) else set()
    out = {}
    for d in sorted(x for x in common if x >= since):
        lane_rows = []
        for sym, (pid, name) in F.LANES.items():
            days = [[x.isoformat(), lanes[sym][x]] for x in sorted(lanes[sym]) if d - timedelta(days=WINDOW_D) < x <= d]
            lane_rows.append({"symbol": pid, "name": name, "days": days, "base": base.get(sym, (None, 0))[0], "baseDays": base.get(sym, (None, 0))[1]})
        w = _on_or_before(wci, d + timedelta(days=WINDOW_D), 14)     # PortWatch runs about a week behind Drewry's weekly figure
        wprev = _on_or_before(wci, w[0] - timedelta(days=5), 6) if w else None
        out[d] = {"date": d.isoformat(), "window": WINDOW_D, "baseYear": 2025, "lanes": lane_rows,
                  "wci": {"value": w[1], "date": w[0].isoformat(), "prev": wprev[1] if wprev else None} if w else None}
    return out


def vol_inputs(closes: Dict[date, float], since: date) -> Dict[date, Dict[str, Any]]:
    days = sorted(closes)
    out = {}
    for i, d in enumerate(days):
        if d < since or i < VOL_N:
            continue
        out[d] = {"index": "Nifty 50", "closes": [[x.isoformat(), closes[x]] for x in days[i - VOL_N:i + 1]]}
    return out


# ------------------------------------------------------------------------------------------------------------------ the job
_UPSERT = """
INSERT INTO world_gauges (gauge, date, version, value, inputs, sources, computed_at) VALUES ($1, $2, $3, $4, $5::jsonb, $6::text[], $7)
ON CONFLICT (gauge, date, version) DO UPDATE SET value = EXCLUDED.value, inputs = EXCLUDED.inputs, sources = EXCLUDED.sources, computed_at = EXCLUDED.computed_at
WHERE (world_gauges.value, world_gauges.inputs, world_gauges.sources) IS DISTINCT FROM (EXCLUDED.value, EXCLUDED.inputs, EXCLUDED.sources)
"""
_QUOTE = """
INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class, fetched_at) VALUES ($1, $2, $3, $4, $5, $6, now())
ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close, prev = EXCLUDED.prev, class = EXCLUDED.class, fetched_at = now()
WHERE (world_quotes_daily.close, world_quotes_daily.prev, world_quotes_daily.class) IS DISTINCT FROM (EXCLUDED.close, EXCLUDED.prev, EXCLUDED.class)
"""
STORE_SYMBOLS = (*F.ABROAD, *(s for s, *_ in RATES_ABROAD), *F.LANES, "wci", *F.PINK, "dxy", "fedfunds")


def _due(meta: Dict[str, Any], feed: str, now: datetime) -> bool:
    try:
        return now - datetime.fromisoformat(meta["fetched"][feed]) >= timedelta(hours=DUE_H[feed])
    except (KeyError, TypeError, ValueError):
        return True


async def _health(conn, g: F.Got, now: datetime) -> None:
    """The source's health on the register row (Console > World sources shows it), as the resolver records it."""
    try:
        if g.rows:
            newest = max(d for pts in g.rows.values() for d in pts)
            await conn.execute("UPDATE world_sources SET last_success_at = $2, last_attempt_at = $2, newest_item_at = $3, items_last = $4, fail_count = 0, "
                               "retry_at = NULL WHERE id = $1", g.source, now, datetime(newest.year, newest.month, newest.day, tzinfo=timezone.utc),
                               sum(len(p) for p in g.rows.values()))
        elif g.why:
            await conn.execute("UPDATE world_sources SET last_error_at = $2, last_attempt_at = $2, last_error = $3, fail_count = fail_count + 1 WHERE id = $1",
                               g.source, now, g.why[:300])
    except Exception:    # the register's health is a convenience for the Console
        log.warning("world gauges: the health of %s was not recorded", g.source, exc_info=True)


def _rows(g: F.Got) -> List[Tuple]:
    out = []
    for sym, pts in g.rows.items():
        prev = None
        for d in sorted(pts):
            out.append((sym, d, float(pts[d]), prev, g.source, g.cls.get(sym, "index")))
            prev = float(pts[d])
    return out


async def _enabled(conn) -> Dict[str, bool]:
    try:
        return {r["id"]: bool(r["enabled"]) for r in await conn.fetch("SELECT id, enabled FROM world_sources")}
    except Exception:    # the register's table is a convenience: every source counts as switched on
        return {}


async def nse_closes(conn, codes: Iterable[str], since: date) -> Dict[str, Dict[date, float]]:
    """Each NSE share's daily closes from FinLit's own price store (daily_candles, NSE rows)."""
    rows = await conn.fetch("SELECT upper(c.nse_code) AS code, dc.day, dc.close FROM daily_candles dc JOIN companies c ON c.symbol = dc.symbol "
                            "WHERE dc.exch = 'NSE' AND dc.close > 0 AND upper(c.nse_code) = ANY($1::text[]) AND dc.day >= $2", list(codes), since)
    out: Dict[str, Dict[date, float]] = {}
    for r in rows:
        out.setdefault(r["code"], {})[r["day"]] = float(r["close"])
    return out


async def index_closes(conn, since: date) -> Dict[date, float]:
    rows = await conn.fetch("SELECT d, close FROM flows_index WHERE code = 'NIF50' AND close > 0 AND d >= $1 ORDER BY d", since)
    return {r["d"]: float(r["close"]) for r in rows}


async def refresh(store, client: Optional[httpx.AsyncClient] = None, now: Optional[datetime] = None, max_minutes: float = DEADLINE_MIN,
                  gap_s: float = 1.0) -> Dict[str, Any]:
    """The world-gauges job. ok: every gauge has a figure for a recent day and every feed asked answered; partial: a feed did not answer or a
    gauge is blank (each with its reason; what is stored stays); failed: the database could not be read or written."""
    from ..macro import get_meta, set_meta
    from .markets import load
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today = now.date()
    async with store.pool.acquire() as conn:
        meta = (await get_meta(conn, META)) or {}
        on = await _enabled(conn)
        held = {r["symbol"]: r["n"] for r in await conn.fetch(
            "SELECT symbol, count(*) AS n FROM world_quotes_daily WHERE symbol = ANY($1::text[]) AND date >= '2025-01-01' AND date < '2026-01-01' GROUP BY symbol",
            list(F.LANES))}
    meta.setdefault("fetched", {})
    feeds_why: Dict[str, str] = {}
    paused = {"yahoo": "yahoo-chart", "portwatch": "imf-portwatch", "drewry": "drewry-wci", "pink": "worldbank-pinksheet"}
    due = [f for f in DUE_H if _due(meta, f, now)]
    for f in list(due):
        if f in paused and on.get(paused[f]) is False:
            due.remove(f)
            feeds_why[f] = f"FinLit has paused {paused[f]} in the Console."
    own = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=True, headers={"User-Agent": F.UA})
    http = Http(client=client, redis=getattr(store, "redis", None), gap_s=gap_s, per_run=20)
    pw_since = date(2025, 1, 1) if any(held.get(s, 0) < 330 for s in F.LANES) else today - timedelta(days=60)
    tasks: Dict[str, Any] = {}
    if "yahoo" in due:
        tasks["yahoo"] = F.yahoo(http, now)
    if "rates" in due:
        tasks["rates"] = F.rates_abroad(http, today, skip={sid for *_x, sid in RATES_ABROAD if on.get(sid) is False})
    if "portwatch" in due:
        tasks["portwatch"] = F.portwatch(http, pw_since)
    if "drewry" in due:
        tasks["drewry"] = F.drewry(http, today)
    if "pink" in due:
        tasks["pink"] = F.pink_sheet(http)
    got: Dict[str, Any] = {}
    try:
        if tasks:
            done = await asyncio.wait_for(asyncio.gather(*tasks.values(), return_exceptions=True), timeout=max_minutes * 60)
            got = dict(zip(tasks, done))
    except asyncio.TimeoutError:
        feeds_why["deadline"] = f"the fetch stopped at its deadline ({max_minutes:g} minutes); what came is kept and the rest is asked next run"
    finally:
        if own:
            await client.aclose()
    results: List[F.Got] = []
    for f, r in got.items():
        if isinstance(r, BaseException):
            feeds_why[f] = f"{type(r).__name__}: {r}"[:300]
            continue
        rs = r if isinstance(r, list) else [r]
        results += rs
        whys = [f"{g.source}: {g.why}" for g in rs if g.why]
        if whys:
            feeds_why[f] = "; ".join(whys)
        if any(g.rows for g in rs):
            meta["fetched"][f] = now.isoformat(timespec="seconds")
    yahoo = next((g for g in results if g.source == "yahoo-chart"), None)

    out: Dict[str, Any] = {"asked": list(tasks), "stored": {}, "gauges": {}, "why": {}}
    since = today - timedelta(days=HISTORY_D)
    async with store.pool.acquire() as conn:
        rows = [r for g in results for r in _rows(g)]
        if rows:
            await conn.executemany(_QUOTE, rows)
        for g in results:
            await _health(conn, g, now)
            for sym, pts in g.rows.items():
                out["stored"][sym] = len(pts)
        stored = await load(conn, STORE_SYMBOLS, date(2024, 12, 1))
        nse = await nse_closes(conn, [c for c, _r in ADRS.values()], today - timedelta(days=60))
        nifty = await index_closes(conn, since - timedelta(days=45))
        built: Dict[str, Tuple[Dict[date, Dict[str, Any]], Dict[date, List[str]]]] = {}
        if yahoo and yahoo.extra.get("bars"):
            bars, fx = yahoo.extra["bars"], yahoo.extra["fx"]
            built["overnight_india"] = (overnight_inputs(bars, fx), {})
            built["adr_premium"] = (adr_inputs(bars, fx, nse), {})
        d_in, d_src = dollar_inputs(stored, since)
        built["dollar"] = (d_in, d_src)
        built["import_basket"] = (basket_inputs(stored), {})
        built["shipping_stress"] = (shipping_inputs(stored, since), {})
        built["nifty_realised_vol"] = (vol_inputs(nifty, since), {})
        why_meta = meta.get("why") or {}
        batch = []
        for f in FORMULAS:
            if f.id not in built:          # Yahoo was not due this run (its rows stay as they are), or it gave nothing
                if "yahoo" in tasks:
                    why_meta[f.id] = "Yahoo Finance gave no prices on the last run: " + feeds_why.get("yahoo", "no answer")
                continue
            inputs, srcs = built[f.id]
            last_ok: Optional[date] = None
            last_why: Optional[str] = None
            why_day: Optional[date] = None
            n = 0
            for d in sorted(inputs):
                c = f.work(inputs[d])
                if c.value is None:
                    last_why, why_day = f"{dd(d.isoformat())}: {c.why}", d
                    continue
                last_ok = d
                batch.append((f.id, d, f.version, c.value, json.dumps(inputs[d], sort_keys=True, default=str), srcs.get(d) or list(f.sources), now))
                n += 1
            out["gauges"][f.id] = {"days": n, "latest": last_ok.isoformat() if last_ok else None}
            if last_ok is None or (why_day and why_day > last_ok):
                why_meta[f.id] = last_why or no_inputs(f, feeds_why)
            else:
                why_meta.pop(f.id, None)
        if batch:
            await conn.executemany(_UPSERT, batch)
        meta["why"] = why_meta
        meta["feeds"] = feeds_why
        meta["ran"] = now.isoformat(timespec="seconds")
        await set_meta(conn, META, meta)
    try:
        from .gauges_api import forget
        await forget(store)
    except Exception:   # the cache is a convenience: it expires by itself within minutes
        log.warning("world gauges: the cache could not be cleared", exc_info=True)
    out["why"] = {**{k: v for k, v in why_meta.items()}, **{f"feed:{k}": v for k, v in feeds_why.items()}}
    out["seconds"] = round(time.monotonic() - t0, 1)
    blank = [f.id for f in FORMULAS if not out["gauges"].get(f.id, {}).get("latest")]
    out["status"] = "partial" if (feeds_why or blank) else "ok"
    return out


def no_inputs(f: Formula, feeds_why: Dict[str, str]) -> str:
    feed = {"overnight_india": "yahoo", "adr_premium": "yahoo", "dollar": "rates", "import_basket": "pink", "shipping_stress": "portwatch"}.get(f.id)
    if feed and feeds_why.get(feed):
        return f"No inputs stored yet: {feeds_why[feed]}"
    if f.id == "dollar":
        return ("The broad dollar index or the effective Fed funds rate is not in the world data store yet (the world-markets job stores them "
                "every hour)" + (f"; {feeds_why['rates']}" if feeds_why.get("rates") else "") + ".")
    if f.id == "nifty_realised_vol":
        return f"Fewer than {VOL_N + 1} Nifty 50 closes are in FinLit's index store yet."
    return "No inputs stored yet; the world-gauges job reads them every hour."


# ------------------------------------------------------------------------------------------------------------------ reading
def stale(f: Formula, newest: date, today: date) -> Optional[str]:
    if (today - newest).days > f.stale_d:
        return (f"The newest figure is from {newest.day} {newest:%b %Y}, more than {f.stale_d} days old; the gauge shows again when newer "
                f"inputs arrive.")
    return None


def explain(f: Formula, inputs: Dict[str, Any]) -> Dict[str, Any]:
    c = f.work(inputs)
    return {"rows": c.rows, "sum": c.sum, "lines": c.lines, "value": c.value, "why": c.why}


async def board(conn, reg: Dict[str, Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    """Every gauge's latest figure (its newest row of the current version), the change from the row before, its as-of date, sources, the
    method and the latest inputs worked through; or a dash and the reason."""
    from ..macro import get_meta
    meta = (await get_meta(conn, META)) or {}
    rows = await conn.fetch("SELECT DISTINCT ON (gauge) gauge, date, version, value, inputs, sources, computed_at FROM world_gauges "
                            "WHERE (gauge, version) IN (SELECT unnest($1::text[]), unnest($2::int[])) ORDER BY gauge, date DESC",
                            [f.id for f in FORMULAS], [f.version for f in FORMULAS])
    latest = {r["gauge"]: r for r in rows}
    prev = {}
    for f in FORMULAS:
        r = latest.get(f.id)
        if r:
            prev[f.id] = await conn.fetchrow("SELECT date, value FROM world_gauges WHERE gauge = $1 AND version = $2 AND date < $3 ORDER BY date DESC LIMIT 1",
                                             f.id, f.version, r["date"])
    out = []
    for f in FORMULAS:
        r = latest.get(f.id)
        g = gauge_head(f, reg)
        why = (meta.get("why") or {}).get(f.id)
        if r is None:
            out.append({**g, "value": None, "why": why or "No figure stored yet; the world-gauges job works it out every hour."})
            continue
        s = stale(f, r["date"], now.date())
        inputs = r["inputs"] if isinstance(r["inputs"], dict) else json.loads(r["inputs"])
        p = prev.get(f.id)
        g.update({"credit": credit_line(r["sources"], reg), "sourceIds": list(r["sources"]), "asOf": r["date"].isoformat(),
                  "computedAt": r["computed_at"].isoformat(timespec="seconds"), "value": None if s else r["value"],
                  "change": round(r["value"] - p["value"], 2) if p and not s and f.change else None,
                  "prevDate": p["date"].isoformat() if p and not s and f.change else None,
                  "why": s, "explain": explain(f, inputs), "complete": (inputs.get("session") or {}).get("complete", inputs.get("complete", True))})
        if not s and why:
            g["note"] = why
        out.append(g)
    return {"gauges": out, "planned": list(PLANNED), "disclaimer": DISCLAIMER, "ran": meta.get("ran"), "builtAt": now.isoformat(timespec="seconds")}


def gauge_head(f: Formula, reg: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    return {"id": f.id, "label": f.label, "line": f.line, "unit": f.unit, "version": f.version, "formula": f"{f.id}@{f.version}",
            "cadence": f.cadence, "method": list(f.method), "credit": credit_line(f.sources, reg), "sourceIds": list(f.sources),
            "sources": [{"id": s, "name": OWN.get(s, (None,))[0] or (reg.get(s) or {}).get("name") or s,
                         "attribution": OWN.get(s, (None, None))[1] or (reg.get(s) or {}).get("attribution"),
                         "url": (reg.get(s) or {}).get("homepage")} for s in f.sources],
            "methodUrl": f"/world/gauges#{f.id}"}


async def detail(conn, f: Formula, reg: Dict[str, Dict[str, Any]], on: Optional[date] = None, days: int = 400) -> Dict[str, Any]:
    """One gauge for its method page: its history (date, value, version) and the inputs of one day (the newest, or `on`) worked through."""
    hist = await conn.fetch("SELECT date, version, value FROM world_gauges WHERE gauge = $1 ORDER BY date DESC, version DESC LIMIT $2", f.id, days)
    if on:
        r = await conn.fetchrow("SELECT date, version, value, inputs, sources, computed_at FROM world_gauges WHERE gauge = $1 AND date = $2 "
                                "ORDER BY version DESC LIMIT 1", f.id, on)
    else:
        r = await conn.fetchrow("SELECT date, version, value, inputs, sources, computed_at FROM world_gauges WHERE gauge = $1 AND version = $2 "
                                "ORDER BY date DESC LIMIT 1", f.id, f.version)
    day = None
    if r:
        inputs = r["inputs"] if isinstance(r["inputs"], dict) else json.loads(r["inputs"])
        day = {"date": r["date"].isoformat(), "version": r["version"], "value": r["value"], "inputs": inputs, "sources": list(r["sources"]),
               "credit": credit_line(r["sources"], reg), "computedAt": r["computed_at"].isoformat(timespec="seconds"),
               "explain": explain(f, inputs) if r["version"] == f.version else None}
    return {**gauge_head(f, reg), "history": [{"date": h["date"].isoformat(), "version": h["version"], "value": h["value"]} for h in reversed(hist)],
            "day": day, "disclaimer": DISCLAIMER}
