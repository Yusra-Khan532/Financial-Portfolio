"""The screener's in-memory table: one column of numbers per filter, so any filter combination answers in milliseconds.

Loaded from the `scores` table (+ index membership and score history); the rows are cached (see below), not re-read. Every listed company is in it: the ones whose full
report is stored carry all their figures; the rest carry what the nightly listing refresh stores (price, market cap, day change, 52-week range, volume)
and nothing else, so every other figure is unknown (a dash) for them and they are left out of a filter only when that filter is on a figure they lack. A column is a list of floats with
NaN where a value is unknown; a company with an unknown value never matches a filter on it (it is not guessed).
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
import zlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import asyncpg
from .. import jsonx
from .. import dhan
from ..advanced.catalog import METRIC_LIST as AX_METRICS
from ..advanced.derive import AGG_GROWTH, COMPONENTS
from .catalog import BY_KEY, CAPS, CATALOG, INDEX_LISTS, P2_CHECKS, P2_COMPARE
from .compute import METRICS_VERSION, MULTIPLES
from .listing import metrics_of
from . import trading
from ..presets.industry import sector_map
from .. import prism_screen

NAN = float("nan")
PRISM_KEYS = ("prism_final", "prism_fundamental", "prism_valuation", "prism_quality", "prism_risk", "prism_st_score", "prism_lt_score")
# advanced-chart figures (advanced/derive.py), plus the stored amounts behind them that index aggregates are summed from
AX_COLS = sorted({m.col for m in AX_METRICS if m.col.startswith("ax_")} | {f"ax_c_{c}" for c in COMPONENTS}
                 | {f"ax_{p}_{g}" for g in AGG_GROWTH for p in ("gc", "gp")})
log = logging.getLogger("finlit.screener")
# How the table stays current without re-reading the database (the full table can be tens of megabytes).
# The raw rows are kept compressed in Redis and in memory; a check is one tiny probe query, and only the rows that changed are fetched.
MARKET_GAP = 1800        # seconds between checks while the market is open: the live-quote job rewrites about 500 rows a minute, so prices here can be this old
OFF_GAP = 600            # outside market hours a check is a probe of a few bytes; rows are fetched only if it says something changed (the nightly jobs)
RECONCILE_EVERY = 6 * 3600   # also re-reads the symbol list (drops pruned companies, adds new ones), the companies, listing, index and score-history extras
FULL_EVERY = 7 * 86400   # every row again from Postgres (tens of MB): only a safety net, as every writer stamps changed_at
MARGIN = 120             # seconds of overlap on "changed since", for a transaction that committed after a later one
CACHE_KEY = "screener:rows"
CACHE_TTL = 7 * 86400
FORMAT = 2   # 2: the FinLit Prism ratings ride along (task #64)
IST = timezone(timedelta(hours=5, minutes=30))
# Columns kept on the old scores table before metrics existed: used until a company's metrics are rebuilt.
LEGACY = {"market_cap": "market_cap", "price": "price", "pe": "pe", "pb": "pb", "roe": "roe", "roce": "roce", "dividend_yield": "dividend_yield",
          "debt_to_equity": "debt_to_equity", "sales_cagr_5y": "sales_cagr", "profit_cagr_5y": "profit_cagr", "operating_margin": "operating_margin",
          "ret_1d": "change_pct", "ret_1m": "return_1m", "ret_1y": "return_1y", "overall": "overall", "pillar_quality": "pillar_quality",
          "pillar_growth": "pillar_growth", "pillar_profitability": "pillar_profitability", "pillar_balance": "pillar_balance", "pillar_technical": "pillar_technical"}


_ZERO = re.compile(r'"(?:price|market_cap)": ?0(?:\.0+)?[,}]')   # a stored report's price or market cap of 0: a missing figure (task #542)


def _num(v: Any) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return NAN
    return f if math.isfinite(f) else NAN


def _median(xs: List[float]) -> float:
    xs = sorted(x for x in xs if x == x)
    n = len(xs)
    return NAN if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)


def _pct(sorted_xs: List[float], p: float) -> float:
    return sorted_xs[min(len(sorted_xs) - 1, int(p * (len(sorted_xs) - 1)))]


# Task #259 (pack 03 §3, SHARED §1): NSE's classification tree. Every screener company is filed under one of NSE's 59 industries; its sector (22) and
# macro sector (12) follow from the industry. An industry missing from the file takes its macro sector's only sector when it has exactly one.
_NSE_TREE: Optional[Dict[str, Tuple[str, str]]] = None


def nse_tree() -> Dict[str, Tuple[str, str]]:
    """industry (59) -> (sector (22), macro sector (12)), from data/nse_classification.json."""
    global _NSE_TREE
    if _NSE_TREE is None:
        from pathlib import Path
        rows = json.loads((Path(__file__).resolve().parents[1] / "data" / "nse_classification.json").read_text())["basic_industries"]
        _NSE_TREE = {r["industry"]: (r["sector"], r["macro_sector"]) for r in rows}
    return _NSE_TREE


def nse_levels(industry: Optional[str], macro: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """(NSE sector, NSE macro sector) of a company from its NSE industry and stored macro sector; (None, macro) when the sector cannot be told."""
    tree = nse_tree()
    if industry in tree:
        return tree[industry]
    if macro:
        only = {s for s, m in tree.values() if m == macro}
        return (only.pop() if len(only) == 1 else None), macro
    return None, None


def _tidy_sectors(raw: List[Optional[str]]) -> Tuple[List[Optional[str]], Dict[str, str]]:
    """The sector labels with variant spellings merged, and raw spelling -> shown label (a saved filter may still carry a raw spelling)."""
    counts: Dict[str, int] = {}
    for v in raw:
        if v:
            counts[v] = counts.get(v, 0) + 1
    m = sector_map(counts)
    return [m.get(v, v) if v else v for v in raw], m


LOG_SPREAD = 25      # a figure whose 95th percentile is more than this many times its 5th (all positive) is drawn on a log scale


def _hist30(xs: List[float]) -> dict:
    """The Stock screener's rule-card figures (task #64, file 04) for one sorted column: quartiles, and 30 bars between the 5th and 95th percentile with the tails in the end bars.
    Long-tailed positive figures (market cap, price, P/E, P/B) use a log scale, so the bars show where most companies are instead of one tall first bar."""
    p5, p95 = _pct(xs, .05), _pct(xs, .95)
    out = {"p25": _pct(xs, .25), "p75": _pct(xs, .75), "p5": p5, "p95": p95, "scale": "linear", "hist30": []}
    if p95 <= p5:
        return out
    log = p5 > 0 and p95 > LOG_SPREAD * p5
    a, b = (math.log(p5), math.log(p95)) if log else (p5, p95)
    bins = [0] * 30
    for x in xs:
        v = (math.log(x) if x > 0 else -math.inf) if log else x
        bins[min(29, max(0, int((v - a) / (b - a) * 30))) if v != -math.inf else 0] += 1
    out.update(scale="log" if log else "linear", hist30=bins)
    return out


def twins(rows: List[dict], isins: Optional[Dict[str, str]] = None) -> Dict[int, str]:
    """The rows that repeat a company another row already stands for, as {id(row): the symbol of the row kept} (task #789).

    Task #64 (file 04, data fix 5): a company listed under both its NSE symbol and its BSE code keeps the NSE row; a BSE code (all digits) is a
    twin only when an NSE row carries the very same company name. Task #789 (18 Dec 2026): rows that share a share ISIN are one company too.
    17 ISINs sat under two symbols (Rs 37,057 Cr counted twice in a sum): BSE codes whose name differs from the NSE row's, and old symbols left
    after a rename (BAJAJNIV/MAHSCOOTER, EVONILE/NOVARTIND). The row kept: an NSE symbol before a BSE code, then the one with a stored report,
    then the newest score, then the larger market value."""
    def key(r: dict) -> str:
        return " ".join((r.get("name") or "").lower().replace(".", " ").replace("&", " and ").split())
    nse = {key(r): r["symbol"] for r in rows if not str(r["symbol"]).isdigit() and r.get("name")}
    out: Dict[int, str] = {id(r): nse[key(r)] for r in rows if str(r["symbol"]).isdigit() and r.get("name") and key(r) in nse}
    isins = isins or {}
    groups: Dict[str, List[dict]] = {}
    for r in rows:
        i = r.get("isin") or isins.get(r["symbol"])
        if i and id(r) not in out:
            groups.setdefault(i, []).append(r)

    def rank(r: dict):
        stamp = r.get("updated_at")
        return (not str(r["symbol"]).isdigit(), r.get("overall") is not None or bool(r.get("metrics")),
                stamp.timestamp() if hasattr(stamp, "timestamp") else 0.0, float(r.get("market_cap") or 0))
    for g in groups.values():
        if len(g) > 1:
            keep = max(g, key=rank)
            out.update({id(r): keep["symbol"] for r in g if r is not keep})
    return out


def dedupe(rows: List[dict], isins: Optional[Dict[str, str]] = None) -> List[dict]:
    """One row per company (task #64; task #789: by share ISIN too): the rows `twins` names are left out."""
    drop = twins(rows, isins)
    return [r for r in rows if id(r) not in drop] if drop else rows


ROCE_SWITCH_SHARE = 0.95      # 27 Dec 2026 (coordinator): the ROCE column moves to FinLit's own basis once 95% of rows above Rs 1,000 Cr carry it ...
ROCE_SWITCH_C_SHARE = 0.80    # ... and at least 80% of those stand on rule C (four quarters over the newest half-year capital), the rest on the year
ROCE_SWITCH_CAP = 1000.0
ROCE_SERVE: Dict[str, bool] = {"on": False}   # the switch, read from feature_flags "roce_finlit" by get_table (finlit/roce_switch.py)


class Table:
    def _roce_one_basis(self, fin: List[bool], prov: List[float], prov3: List[float], c: Optional[List[bool]] = None,
                        mine: Optional[List[float]] = None, mine3: Optional[List[float]] = None, out: Optional[List[bool]] = None) -> str:
        """One basis in the ROCE column, never a mix. Until the switch (feature_flags "roce_finlit", ROCE_SERVE) every row shows the
        provider's figure, as before; with it on, every row shows FinLit's own (snapshot.finlit_roce, stored beside at each build), and a row
        without it shows none. The whole column moves at once. roce_share / roce_c_share say how far the rows are: the switch may be turned on
        only when ROCE_SWITCH_SHARE of the rows above ROCE_SWITCH_CAP carry FinLit's figure and ROCE_SWITCH_C_SHARE of those stand on rule C."""
        caps = self.cols["market_cap"]
        n = len(fin)
        c = c or [False] * n
        mine = mine or [NAN] * n
        mine3 = mine3 or [NAN] * n
        out = out or [False] * n
        # the base: rows above the cap, less those where ROCE doesn't apply for a stated reason (lender, insurer, capital zero or negative);
        # "carrying FinLit's figure" means a figure, not a blank (coordinator, 27 Dec 2026)
        big = [i for i, cap in enumerate(caps) if cap == cap and cap > ROCE_SWITCH_CAP and not out[i]]
        with_fig = [i for i in big if fin[i] and mine[i] == mine[i]]
        self.roce_share = round(len(with_fig) / len(big), 4) if big else 0.0
        self.roce_out = sum(1 for i, cap in enumerate(caps) if cap == cap and cap > ROCE_SWITCH_CAP and out[i])
        self.roce_c_share = round(sum(c[i] for i in with_fig) / len(with_fig), 4) if with_fig else 0.0
        on_finlit = bool(ROCE_SERVE["on"])
        for i in range(n):
            if on_finlit:
                self.cols["roce"][i] = mine[i] if fin[i] else NAN
                self.cols["roce_3y"][i] = mine3[i] if fin[i] else NAN
            else:
                if prov[i] == prov[i]:
                    self.cols["roce"][i] = prov[i]
                if prov3[i] == prov3[i]:
                    self.cols["roce_3y"][i] = prov3[i]
        return "finlit" if on_finlit else "provider"

    def __init__(self, rows: List[dict], members: Dict[str, List[str]], score_move: Dict[str, float], fno: Optional[Dict[str, bool]] = None,
                 prism: Optional[Dict[str, dict]] = None, isins: Optional[Dict[str, str]] = None):
        self.loaded = time.time()
        self.sig: Dict[str, Any] = {}
        rows = dedupe(rows, isins)
        self.symbols: List[str] = []
        self.name: List[str] = []
        self.sector: List[Optional[str]] = []
        self.sector_label: List[Optional[str]] = []   # the company's own Sector label (scores.sector / companies.sector), never the broad macro sector in `sector` above
        self.industry: List[Optional[str]] = []
        self.band: List[Optional[str]] = []
        self.full: List[bool] = []   # True: the company's full report is stored; False: only the light listing row (quote figures)
        self.cols: Dict[str, List[float]] = {m.key: [] for m in CATALOG + P2_CHECKS + P2_COMPARE}   # Phase 2: pack 05's three scores (flag p2_checks), pack 04's eight fields (p2_compare)
        # advanced charts: ax_* columns, the financial year they are for, why a value is missing, and whether the row has them at all
        self.ax: Dict[str, List[float]] = {c: [] for c in AX_COLS}
        self.ax_fy: List[Optional[str]] = []
        self.ax_sig_fy: List[Optional[str]] = []
        self.ax_miss: List[Dict[str, str]] = []
        self.ax_ready: List[bool] = []
        self.q_end: List[float] = []   # the quarter-end (yyyymmdd) the company's q_* figures are for; NaN when not stored
        self.p2_fy: List[float] = []   # Phase 2 pack 04: the year FY means for the company (2026 for FY26); NaN when not stored
        roce_fin: List[bool] = []; roce_prov: List[float] = []; roce3_prov: List[float] = []; roce_c: List[bool] = []
        roce_mine: List[float] = []; roce3_mine: List[float] = []; roce_out: List[bool] = []
        for r in rows:
            raw = r.get("metrics")
            m: Dict[str, Any] = json.loads(raw) if isinstance(raw, str) else (raw or {})
            roce_fin.append(_num(m.get("roce_finlit")) == 1.0)
            roce_c.append(_num(m.get("roce_c")) == 1.0)
            roce_mine.append(_num(m.get("roce_finlit_value")))
            roce_out.append(_num(m.get("roce_out")) == 1.0)
            roce3_mine.append(_num(m.get("roce_3y_finlit")))
            roce_prov.append(_num(m.get("roce_provider")))
            roce3_prov.append(_num(m.get("roce_3y_provider")))
            self.symbols.append(r["symbol"])
            self.name.append(r.get("name") or r["symbol"])
            self.sector.append(r.get("macro_sector") or r.get("sector"))
            self.sector_label.append(r.get("sector") or None)
            self.industry.append(r.get("industry"))
            self.band.append(r.get("band"))
            self.full.append(bool(r.get("full", True)))
            for k, col in self.cols.items():
                v = m.get(k)
                if v is None:
                    if k in LEGACY and not m:
                        v = r.get(LEGACY[k])
                    if v is None:
                        col.append(NAN)   # most cells of a listing-only row: no parsing
                        continue
                v = _num(v)
                col.append(NAN if v == v and k in MULTIPLES and v <= 0 else v)
            for k, col in self.ax.items():
                v = m.get(k)
                col.append(NAN if v is None else _num(v))
            self.q_end.append(_num(m.get("q_period_end")))
            self.p2_fy.append(_num(m.get("p2_fy")))
            self.ax_fy.append(m.get("ax_fy") if isinstance(m.get("ax_fy"), str) else None)
            self.ax_sig_fy.append(m.get("ax_sig_fy") if isinstance(m.get("ax_sig_fy"), str) else None)
            self.ax_miss.append(m.get("ax_miss") if isinstance(m.get("ax_miss"), dict) else {})
            self.ax_ready.append(isinstance(m.get("ax_miss"), dict) and _num(m.get("m_ver")) >= METRICS_VERSION)
        self.roce_basis = self._roce_one_basis(roce_fin, roce_prov, roce3_prov, roce_c, roce_mine, roce3_mine, roce_out)
        self.sector, self.sector_alias = _tidy_sectors(self.sector)   # variant spellings of one sector share a label in the filter, the cap and the tables; the stored label is untouched
        self.industry, self.industry_alias = _tidy_sectors(self.industry)   # the same for industries ("Oil, Gas & Consumable Fuels" and "Oil Gas & Consumable Fuels" are one)
        self.sector_label, _ = _tidy_sectors(self.sector_label)   # same merge of spellings; the prebuilt screens group, cap and tag on this field
        n = len(self.symbols)
        self.n = n
        self.n_full = sum(self.full)
        self.pos = {s: i for i, s in enumerate(self.symbols)}
        self._fp: Optional[str] = None
        # size by market value in rupees crore, one rule for the whole site (finlit/sizes.py, task #262): Large, Mid, Small, Micro; no size without a market cap
        self.cap: List[Optional[str]] = [size_of(self.cols["market_cap"][i]) for i in range(n)]
        # against-the-sector valuation
        by_sector: Dict[str, List[int]] = {}
        for i, s in enumerate(self.sector):
            if s:
                by_sector.setdefault(s, []).append(i)
        for key, src in (("pe_vs_sector", "pe"), ("pb_vs_sector", "pb")):
            for s, idx in by_sector.items():
                vals = [self.cols[src][i] for i in idx if self.cols[src][i] == self.cols[src][i] and self.cols[src][i] > 0]
                med = _median(vals) if len(vals) >= 5 else NAN
                for i in idx:
                    v = self.cols[src][i]
                    if med == med and med > 0 and v == v and v > 0:
                        self.cols[key][i] = (v - med) / med * 100
        for sym, d in score_move.items():
            if sym in self.pos:
                self.cols["score_change"][self.pos[sym]] = d
        # FinLit Prism (Gold): the stored rating of each company (prism_screen.shape fields); its band is the Prism word (strong, healthy, average, weak, poor)
        self.pband: List[Optional[str]] = [None] * n
        for sym, p in (prism or {}).items():
            i = self.pos.get(sym)
            if i is None:
                continue
            for k in PRISM_KEYS:
                v = p.get(k)
                self.cols[k][i] = NAN if v is None else _num(v)
            lab, st = p.get("prism_label"), p.get("prism_status")
            self.pband[i] = lab.lower() if isinstance(lab, str) and p.get("prism_final") is not None and st != "NOT RATED" else None
        for sym, on in (fno or {}).items():   # companies Dhan's file does not match stay unknown, never "no"
            if sym in self.pos:
                self.cols["fno"][self.pos[sym]] = 1.0 if on else 0.0
        self.members: Dict[str, set] = {code: {s for s in syms if s in self.pos} for code, syms in members.items()}
        # facets and per-filter ranges for the filter panel
        self.sectors = self._facet(self.sector)
        self.industries: List[Tuple[str, Optional[str], int]] = []
        seen: Dict[str, Tuple[Optional[str], int]] = {}
        for sec, ind in zip(self.sector, self.industry):
            if ind:
                s0, c = seen.get(ind, (sec, 0))
                seen[ind] = (s0, c + 1)
        self.industries = sorted(((k, v[0], v[1]) for k, v in seen.items()), key=lambda t: t[0])
        # task #259: NSE's macro sector (12) and sector (22) of each company, from its NSE industry; only companies with an NSE industry have them
        lv = [nse_levels(ind, sec) if ind else (None, None) for sec, ind in zip(self.sector, self.industry)]
        self.nsector: List[Optional[str]] = [x[0] for x in lv]
        self.macro: List[Optional[str]] = [x[1] for x in lv]
        self.macros = self._facet(self.macro)
        ns: Dict[str, Tuple[Optional[str], int]] = {}
        for s, m in zip(self.nsector, self.macro):
            if s:
                ns[s] = (m, ns.get(s, (m, 0))[1] + 1)
        self.nsectors: List[Tuple[str, Optional[str], int]] = sorted(((k, v[0], v[1]) for k, v in ns.items()), key=lambda t: t[0])
        self.stats: Dict[str, dict] = {}
        for k, col in self.cols.items():
            xs = sorted(x for x in col if x == x)
            if xs:
                lo, hi = _pct(xs, .02), _pct(xs, .98)    # the bars and slider cover the middle 96%: a few extreme values must not squash the rest
                if hi <= lo:
                    lo, hi = xs[0], xs[-1]
                bins = 28
                counts = [0] * bins
                if hi > lo:
                    for x in xs:
                        counts[min(bins - 1, max(0, int((x - lo) / (hi - lo) * bins)))] += 1
                self.stats[k] = {"min": xs[0], "p10": _pct(xs, .1), "p50": _pct(xs, .5), "p90": _pct(xs, .9), "max": xs[-1], "n": len(xs),
                                 "lo": lo, "hi": hi, "hist": counts, **_hist30(xs)}

    def latest_quarter(self, at_least: int = 25) -> Optional[int]:
        """The newest quarter-end (yyyymmdd) that at least `at_least` companies have reported: the quarter now being reported. None when the table cannot tell."""
        counts: Dict[int, int] = {}
        for q in self.q_end:
            if q == q:
                counts[int(q)] = counts.get(int(q), 0) + 1
        good = [q for q, c in counts.items() if c >= at_least]
        return max(good) if good else None

    @staticmethod
    def _facet(vals: List[Optional[str]]) -> List[Tuple[str, int]]:
        c: Dict[str, int] = {}
        for v in vals:
            if v:
                c[v] = c.get(v, 0) + 1
        return sorted(c.items(), key=lambda t: t[0])

    # ------------------------------------------------------------------ query
    def fingerprint(self) -> str:
        """A short id of what is IN the table (not of when it was loaded): the prebuilt lists carry it, and the API rebuilds a list built from another one (task 64, fix 1)."""
        if self._fp is None:
            def tot(k: str) -> float:
                col = self.cols.get(k) or []
                return sum(v for v in col if v == v)
            self._fp = f"{self.n}:{round(tot('market_cap'))}:{round(tot('price'), 1)}:{round(tot('pct_from_high'), 1)}:{round(tot('ret_3m'), 1)}"
        return self._fp

    def match(self, filters: Dict[str, Dict[str, Optional[float]]], cats: Dict[str, List[str]], q: str = "") -> List[int]:
        idx = range(self.n)
        for key, rg in filters.items():
            col, lo, hi = self.cols[key], rg.get("min"), rg.get("max")
            if BY_KEY[key].unit == "flag":  # yes/no: min 1 = only "yes", max 0 = only "no"
                idx = [i for i in idx if col[i] == col[i] and (lo is None or col[i] >= lo) and (hi is None or col[i] <= hi)]
            else:
                idx = [i for i in idx if col[i] == col[i] and (lo is None or col[i] >= lo) and (hi is None or col[i] <= hi)]
        if cats.get("sector"):
            want = {self.sector_alias.get(w, w) for w in cats["sector"]}; idx = [i for i in idx if self.sector[i] in want]
        if cats.get("macro"):      # task #259: NSE macro sector (12), sector (22); AND across the levels, OR inside one
            want = set(cats["macro"]); idx = [i for i in idx if self.macro[i] in want]
        if cats.get("nsector"):
            want = set(cats["nsector"]); idx = [i for i in idx if self.nsector[i] in want]
        if cats.get("industry"):
            want = {self.industry_alias.get(w, w) for w in cats["industry"]}; idx = [i for i in idx if self.industry[i] in want]
        if cats.get("cap"):
            want = set(cats["cap"]); idx = [i for i in idx if self.cap[i] in want]
        if cats.get("band"):
            want = set(cats["band"]); idx = [i for i in idx if self.band[i] in want]
        if cats.get("pband"):    # the FinLit Prism rating word (Gold)
            want = set(cats["pband"]); idx = [i for i in idx if self.pband[i] in want]
        if cats.get("index"):
            allowed = set().union(*(self.members.get(c, set()) for c in cats["index"]))
            idx = [i for i in idx if self.symbols[i] in allowed]
        if q:
            t = q.strip().lower()
            idx = [i for i in idx if t in self.symbols[i].lower() or t in self.name[i].lower()]
        return list(idx)

    def funnel(self, filters: Dict[str, Dict[str, Optional[float]]], cats: Dict[str, List[str]], q: str = "",
               model: Optional[Dict[str, Dict[str, Optional[float]]]] = None, ratios: Optional[List[Tuple[str, List[float], Optional[float], Optional[float]]]] = None) -> List[dict]:
        """What is left after each rule in turn (the screen's own order): [{key, before, after, missing}], `missing` being the companies of that step that have no figure for the rule.
        Categories (size, sector, industry, index, rating, search) count as one step each, first. A ready-made screen on the FinLit model (`model`, its cut-offs) is one
        step named "model": which figures it uses and where it cuts are never told."""
        steps: List[dict] = []
        have: Dict[str, Dict[str, Optional[float]]] = {}
        stages = [("size", {"cap": cats.get("cap") or []}), ("sector", {"sector": cats.get("sector") or []}), ("macro", {"macro": cats.get("macro") or []}),
                  ("nsector", {"nsector": cats.get("nsector") or []}), ("industry", {"industry": cats.get("industry") or []}),
                  ("index", {"index": cats.get("index") or []}), ("band", {"band": cats.get("band") or []}), ("band", {"pband": cats.get("pband") or []})]
        cur = list(range(self.n))
        for name, c in stages:
            if not any(c.values()):
                continue
            nxt = set(self.match({}, {**{k: [] for k in ("sector", "macro", "nsector", "industry", "cap", "band", "pband", "index")}, **c}))
            before = len(cur)
            cur = [i for i in cur if i in nxt]
            steps.append({"key": name, "before": before, "after": len(cur), "missing": 0})
        if model:
            nxt = set(self.match(model, {}))
            before = len(cur)
            cur = [i for i in cur if i in nxt]
            steps.append({"key": "model", "before": before, "after": len(cur), "missing": 0})
        for key, rg in filters.items():
            have[key] = rg
            col, lo, hi = self.cols[key], rg.get("min"), rg.get("max")
            before = len(cur)
            miss = sum(1 for i in cur if col[i] != col[i])
            cur = [i for i in cur if col[i] == col[i] and (lo is None or col[i] >= lo) and (hi is None or col[i] <= hi)]
            steps.append({"key": key, "before": before, "after": len(cur), "missing": miss})
        for rid, col, lo, hi in ratios or []:      # a custom ratio with a condition is a step too (task #64, CR-6): "-> 412 after Cash to market cap"
            if lo is None and hi is None:
                continue
            before = len(cur)
            miss = sum(1 for i in cur if col[i] != col[i])
            cur = [i for i in cur if col[i] == col[i] and (lo is None or col[i] >= lo) and (hi is None or col[i] <= hi)]
            steps.append({"key": rid, "before": before, "after": len(cur), "missing": miss})
        return steps

    def sort(self, idx: List[int], key: str, desc: bool) -> List[int]:
        if key == "name":
            return sorted(idx, key=lambda i: self.name[i].lower(), reverse=desc)
        if key == "symbol":
            return sorted(idx, key=lambda i: self.symbols[i], reverse=desc)
        col = self.cols[key]
        known = [i for i in idx if col[i] == col[i]]
        rest = [i for i in idx if col[i] != col[i]]   # unknowns always last
        return sorted(known, key=lambda i: col[i], reverse=desc) + rest

    def ratio(self, num: str, den: str, show: str = "times") -> List[float]:
        """num / den for every company (x 100 when shown as a percentage); NaN where either figure is missing or the bottom figure is zero or below
        (negative equity or working capital would flip the sign and pass or fail a company for the wrong reason: task #64, CR-4). Never a guess."""
        a, b, k = self.cols[num], self.cols[den], 100.0 if show == "pct" else 1.0
        return [(a[i] / b[i] * k) if (a[i] == a[i] and b[i] == b[i] and b[i] > 0) else float("nan") for i in range(self.n)]

    def row(self, i: int, columns: List[str]) -> dict:
        return {"symbol": self.symbols[i], "name": self.name[i], "sector": self.sector[i], "cap": self.cap[i], "band": self.band[i], "pband": self.pband[i], "full": self.full[i],
                "v": {k: (None if self.cols[k][i] != self.cols[k][i] else round(self.cols[k][i], 4)) for k in columns}}


_table: Optional[Table] = None
_blob: Optional[bytes] = None    # the compressed raw rows behind _table (the same bytes as in Redis): kept instead of the parsed rows, which would take ~150 MB
_lock = asyncio.Lock()
_lock_loop: Any = None
_refreshing: Optional[asyncio.Task] = None
SCORE_COLS = ("symbol", "name", "sector", "macro_sector", "industry", "band", "metrics") + tuple(sorted(set(LEGACY.values())))
from ..sizes import size_of   # task #262: one rule for the whole site (Large > 75,000 Cr, Mid 25,000-75,000, Small 10,000-25,000, Micro < 10,000)


QUOTE_COLS = ("price", "change_pct", "market_cap", "high52", "low52", "volume")


def _the_lock() -> asyncio.Lock:
    """One lock per event loop: tests start a new loop each, and a lock left held by a task of a finished one must not block the next."""
    global _lock, _lock_loop
    loop = asyncio.get_running_loop()
    if _lock_loop is not loop:
        _lock, _lock_loop = asyncio.Lock(), loop
    return _lock


def _plain(r: Any) -> dict:
    """A database row as plain JSON-able values (numbers as floats: the table reads them with float() anyway). The metrics stay the JSON text the database
    sent: as parsed objects they would take four times the memory (the free server has 512 MB), and the table parses them row by row."""
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in dict(r).items()}


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.isoformat() if v else None


def in_market_hours(now: Optional[float] = None) -> bool:
    t = datetime.fromtimestamp(now if now is not None else time.time(), IST)
    return t.weekday() < 5 and 9 <= t.hour <= 15   # the hours the quote job runs


async def _probe(store) -> dict:
    """What decides whether anything changed: a few bytes."""
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow(
            "SELECT (SELECT count(*) FROM scores WHERE model = 'v1') AS n, (SELECT max(changed_at) FROM scores WHERE model = 'v1') AS at, "
            "(SELECT count(*) FROM listing_quotes) AS lq, (SELECT max(updated_at) FROM listing_quotes) AS lat")
    return {"n": r["n"], "at": _iso(r["at"]), "lq": r["lq"], "lat": _iso(r["lat"])}


async def _score_rows(store, symbols: Optional[List[str]] = None, since: Optional[datetime] = None) -> Dict[str, dict]:
    """The row the table uses per symbol. DISTINCT ON prefers the consolidated statement, so a changed standalone row is judged against its sibling:
    the symbols that changed are picked first and ALL their rows are ranked again."""
    sql = f"SELECT DISTINCT ON (symbol) {', '.join(SCORE_COLS)} FROM scores WHERE model = 'v1'"  # nosec B608 - fixed column names
    args: list = []
    if since is not None:
        sql += " AND symbol IN (SELECT symbol FROM scores WHERE model = 'v1' AND changed_at > $1)"
        args = [since]
    elif symbols is not None:
        sql += " AND symbol = ANY($1::text[])"
        args = [symbols]
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(sql + " ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC", *args)
    return await asyncio.to_thread(_plain_by_symbol, rows)   # 11 Dec 2026: every company's row made plain in a worker thread, not on the event loop


def _plain_by_symbol(rows: Any) -> Dict[str, dict]:
    return {r["symbol"]: _plain(r) for r in rows}


async def _listing(store, state: dict) -> None:
    """Companies with no score (name, sector from the symbol list) and every company's nightly listing figures: both change a night at a time."""
    async with store.pool.acquire() as conn:
        light = await conn.fetch("SELECT c.symbol, c.name, c.sector, c.industry FROM companies c "
                                 "WHERE NOT EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') ORDER BY c.symbol")
        lq = await conn.fetch(f"SELECT symbol, {', '.join(QUOTE_COLS)} FROM listing_quotes")  # nosec B608 - fixed column names
    state["light"], state["lq"] = await asyncio.to_thread(_listing_maps, light, lq)
    state["gone"] = await trading.not_trading(store.pool)     # task #789: listings that no longer trade, with the listing refresh's record


def _listing_maps(light: Any, lq: Any) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    return {r["symbol"]: _plain(r) for r in light}, {r["symbol"]: {k: v for k, v in _plain(r).items() if k != "symbol"} for r in lq}


async def _extras(store, state: dict) -> None:
    """Index membership and the 80-day score move: rows that change a day at a time."""
    mem: Dict[str, List[str]] = {}
    move: Dict[str, float] = {}
    async with store.pool.acquire() as conn:
        for r in await conn.fetch("SELECT index_code, symbol FROM index_members"):
            mem.setdefault(r["index_code"], []).append(r["symbol"])
        for r in await conn.fetch(
                "SELECT DISTINCT ON (h.symbol) h.symbol, s.overall - h.overall AS d FROM score_history h JOIN scores s ON s.symbol = h.symbol AND s.model = h.model "
                "WHERE h.model = 'v1' AND h.day <= current_date - 80 AND h.overall IS NOT NULL AND s.overall IS NOT NULL ORDER BY h.symbol, h.day DESC"):
            move[r["symbol"]] = float(r["d"])
    state["mem"], state["move"] = mem, move
    try:        # FinLit Prism (Gold): the newest stored rating of every company, the small card only (prism_screen); refreshed with the other day-at-a-time rows
        state["prism"] = await asyncio.to_thread(prism_screen.cards, await store.prism_cards(None))
    except Exception:   # nosec B110 - no Prism ratings yet (or the table is missing): the Prism columns stay empty, every other figure is unaffected
        state.setdefault("prism", {})
    await _listing(store, state)


async def _fno(store, state: dict, symbols: Optional[List[str]] = None) -> None:
    """F&O from Dhan's daily instrument file, joined here rather than stored with the figures: it changes with the exchange's list, not the report.
    Known only for a company matched on NSE (where the contracts are): one matched by its BSE code alone stays unknown, never "no"."""
    got = await dhan.fno_flags(store, symbols if symbols is not None else sorted({*state["rows"], *state["light"]}))
    state["fno"] = {**(state["fno"] if symbols is not None else {}), **got}
    if symbols is None:
        state["ver"] = await dhan.instruments_version(store)
        try:      # task #789: each company's share ISIN, from the same instrument file, so a company under two symbols counts once (dedupe)
            from ..isin import SYMBOL_ISIN_SQL, valid
            async with store.pool.acquire() as conn:
                state["isin"] = {r["symbol"]: r["isin"] for r in await conn.fetch(SYMBOL_ISIN_SQL) if r["isin"] and valid(r["isin"])}
        except Exception:
            log.warning("screener: share ISINs not read; one company under two symbols may count twice", exc_info=True)


async def _full(store, now: float) -> dict:
    try:
        probe: Optional[dict] = await _probe(store)   # before the rows: a change made while they are read is then fetched again next time
    except asyncpg.UndefinedColumnError:   # the migration that adds changed_at has not run: every check is a full read, as before
        probe = None
    state: Dict[str, Any] = {"fmt": FORMAT, "full_at": now, "recon_at": now, "sig": probe, "fno": {}, "ver": ""}
    state["rows"] = await _score_rows(store)
    await _extras(store, state)
    await _fno(store, state)
    return state


async def _reconcile(store, state: dict) -> None:
    async with store.pool.acquire() as conn:
        live = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM scores WHERE model = 'v1'")}
    for s in [s for s in state["rows"] if s not in live]:   # pruned companies
        del state["rows"][s]
    absent = sorted(live - state["rows"].keys())
    if absent:
        state["rows"].update(await _score_rows(store, symbols=absent))
    await _extras(store, state)
    await _fno(store, state)


async def _delta(store, state: dict, since: datetime) -> None:
    got = await _score_rows(store, since=since)
    new = [s for s in got if s not in state["rows"] and s not in state["light"]]
    for s in got:
        state["light"].pop(s, None)   # a company that has just been scored leaves the listing-only rows
    state["rows"].update(got)
    if new:
        await _fno(store, state, new)


async def _catch_up(store, state: dict, probe: dict, now: float) -> bool:
    """Bring the saved rows up to date by the smallest read that is enough. True when anything changed."""
    sig, changed = state["sig"], False
    deleted = probe["at"] == sig["at"] and probe["n"] != sig["n"]   # rows went and none were written: a prune
    if now - state["recon_at"] >= RECONCILE_EVERY or deleted:
        await _reconcile(store, state)
        state["recon_at"], changed = now, True
    else:
        if probe["at"] != sig["at"]:
            await _delta(store, state, datetime.fromisoformat(sig["at"]) - timedelta(seconds=MARGIN) if sig["at"] else datetime.fromtimestamp(0, timezone.utc))
            changed = True
        if (probe["lq"], probe["lat"]) != (sig["lq"], sig["lat"]):
            await _listing(store, state)
            changed = True
        if await dhan.instruments_version(store) != state["ver"]:
            await _fno(store, state)
            changed = True
    state["sig"] = probe
    return changed


def _pack(state: dict) -> bytes:
    return zlib.compress(jsonx.dumps(state), 6)


def _unpack(blob: bytes) -> dict:
    return jsonx.loads(zlib.decompress(blob))


def _build(state: dict) -> Table:
    rows = [state["rows"][s] for s in sorted(state["rows"])]
    lq = state["lq"]
    for i, r in enumerate(rows):   # a stored report that lacks the price or market cap (half-loaded) takes them from the listing row, where we hold them
        q, raw = lq.get(r["symbol"]), r.get("metrics")
        if not raw or (isinstance(raw, str) and '"price"' in raw and '"market_cap"' in raw and "null" not in raw and not _ZERO.search(raw)):
            continue   # (a report that holds both figures, no null and no 0, needs no parsing to know it needs nothing)
        m = json.loads(raw) if isinstance(raw, str) else raw
        # task #542 (M70): a 0 is a missing figure too (the provider's profile sends market cap 0.0); with no listing figure it is None, never 0
        fill = {k: (float(q[k]) if q and q.get(k) else None) for k in ("price", "market_cap") if m and not m.get(k)} if m else {}
        fill = {k: v for k, v in fill.items() if v is not None or m.get(k) is not None}    # only what changes: a listing figure, or a 0 made None
        if fill:
            rows[i] = {**r, "metrics": {**m, **fill}}
    light = [with_listing({**r, **{k: lq.get(r["symbol"], {}).get(k) for k in QUOTE_COLS}}) for r in state["light"].values()]
    # task #789: a listing that no longer trades (missing from the market-wide list for weeks) and a rights entitlement are not companies here
    t = Table(trading.leave_out(rows + light, state.get("gone") or {}), state["mem"], state["move"], state["fno"], state.get("prism"), state.get("isin"))
    t.sig = state.get("sig") or {}      # when the newest quote and the newest score were written: the page header names them (task #64, S-9)
    return t


async def _load(store) -> Table:
    """Every row from Postgres, no cache read or written."""
    return _build(await _full(store, time.time()))


async def _sync(store, force: bool = False) -> None:
    """Make `_table` current. Cheapest first: nothing changed (one probe); some rows changed (those rows only); a cache gone or old (everything).
    `force` ignores the saved rows and reads everything."""
    global _table, _blob
    now = time.time()
    key = f"{CACHE_KEY}:{getattr(store, 'db_tag', '')}"   # a different database (a new Neon project) never reuses another one's rows
    state, blob = None, None
    if not force:
        blob = _blob
        if blob is None:
            try:
                blob = await store.redis.get(key)
            except Exception:   # Redis missing or busy: Postgres has everything
                log.warning("screener rows not read from Redis; reading Postgres")
        if blob:
            try:
                state = await asyncio.to_thread(_unpack, blob)
            except Exception:
                state = None
            if state and (state.get("fmt") != FORMAT or not state.get("sig") or now - state["full_at"] >= FULL_EVERY):
                state = None
            if state:
                _blob = blob
    changed = persist = True
    if state is not None:
        try:
            probe = await _probe(store)
        except asyncpg.UndefinedColumnError:
            probe = None
        if probe is None or (probe["at"] and state["sig"]["at"] and probe["at"] < state["sig"]["at"]) or (probe["n"] == 0 and state["sig"]["n"]):
            state = None   # the database is not the one the rows came from (restored, replaced): start again
        else:
            changed = await _catch_up(store, state, probe, now)
            persist = state["recon_at"] == now   # Redis gets the rows after a full read or a reconcile, not after each delta: 8-13 MB written every 30 minutes would push the other keys out of a small Redis
    if state is None:
        state = await _full(store, now)
    if changed or _table is None:
        _table = await asyncio.to_thread(_build, state)
    else:
        _table.loaded = now   # nothing moved: the table in memory is as current as a new one would be
        _table.sig = state.get("sig") or _table.sig
    if changed:
        _blob = await asyncio.to_thread(_pack, state)
        if persist:
            try:
                await store.redis.set(key, _blob, ex=CACHE_TTL)
            except Exception:
                log.warning("screener rows not saved to Redis")


def with_listing(r: dict) -> dict:
    """Row shape the Table reads. A company with no stored report gets its quote figures only (`full` False); no figure is ever made up."""
    return {"symbol": r["symbol"], "name": r.get("name"), "sector": r.get("sector"), "industry": r.get("industry"), "band": None, "full": False,
            "metrics": metrics_of(r)}


async def _refresh(store) -> None:
    async with _the_lock():
        try:
            await _sync(store)
        except Exception:
            log.exception("screener table not refreshed; the last one is kept")


def nse_pairs(t: "Table") -> Dict[str, Tuple[str, str]]:
    """symbol -> (NSE sector, NSE industry), as the Stock screener's catalog files them (task #64, N-28 / N-34): a company's sector is its industry's
    sector. A company with no NSE industry is left out, so its own label ("Auto Components", "Industries") never shows as a sector."""
    sector_of = {ind: sec for ind, sec, _n in t.industries if sec}
    return {sym: (sector_of[t.industry[i]], t.industry[i]) for sym, i in t.pos.items() if t.industry[i] in sector_of}


async def get_table(store, force: bool = False) -> Table:
    """The in-memory table. Only the very first request after a start waits for it; after that an old table is served at once
    while a check runs in the background (stale-while-revalidate), so no visitor waits on the database."""
    try:   # 27 Dec 2026: the ROCE column's basis follows its switch (finlit/roce_switch.py); a table of the other basis is built again at once
        from .. import roce_switch
        ROCE_SERVE["on"] = await roce_switch.is_on(store.pool)
    except Exception:
        ROCE_SERVE["on"] = False
    global _refreshing
    if _table is not None and getattr(_table, "roce_basis", "provider") != ("finlit" if ROCE_SERVE["on"] else "provider"):
        force = True
    if _table and not force:
        gap = MARKET_GAP if in_market_hours() else OFF_GAP
        if time.time() - _table.loaded >= gap and (_refreshing is None or _refreshing.done()):
            _refreshing = asyncio.create_task(_refresh(store))
        return _table
    async with _the_lock():
        if _table is None or force:
            await _sync(store, force)
    return _table  # type: ignore[return-value]


def reset() -> None:
    global _table, _blob
    _table = _blob = None
