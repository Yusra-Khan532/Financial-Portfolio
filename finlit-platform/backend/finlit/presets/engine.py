"""Runs a registry record against the screener Table (finlit/screener/data.py) and the stored Prism ratings. Pure: no database, no Redis, no clock.

Every rule of a screen becomes one `Rule` (a plain-words label and a yes/no per company), whatever it came from: a Prism parameter, a line of the Query
builder's own language (parsed and evaluated by finlit/screener/ql.py and qeval.py, so a missing figure fails exactly as it does there), a `derived` rule
(expr.py) or the theme-tag list. A company is listed when every rule holds. With nothing listed, the five companies that fail the fewest rules are returned
with the rules they missed (spec p16, "Empty result").
"""
from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ..screener.ql import analyze, canonical
from ..screener.qeval import Evaluator
from . import derive, expr, listday, modellists, themes
from .registry import AR_GROUP, AR_IDS, Col, DISCLAIMER, IDENTITY_KEYS, PICK_STD, REGISTRY_VERSION, SHARP_FALL, SHARP_RISE, STD_ADVANCED, STD_RETURNS, STD_SECTOR, WORDS, Preset, SIZE_IDS, render_card
from .seed import THEME

EXPORT_MAX = 2000        # rows kept per screen for paging (25 at a time) and for the CSV export; a screen that passes more says so
PAGE = 25
MISS_COUNT = 5
LEADERS = 5
LEADER_FLOOR = 1000.0
SCORED = ("RATED", "PROVISIONAL")
CONFIRMED = 20.0            # "Prism-confirmed": both technical views at +20 or more (spec p6)
NO_CHIPS = "none"           # ?chip=none is the explicit empty set
SECTOR_ROW_KEYS = ("sr_slug", "sr_corner", "sr_weeks", "sr_pulse_code", "sr_rank", "sr_ranked", "sr_rank_4w", "sr_above50", "sr_rebound", "sr_ag", "sr_up", "sr_lead")
SETUP_GROUPS = ("setups", "chart-patterns")
# Task #555 (pack v6, A8 "Prism change"): every row of a list carries the Prism score's move over the last 30 days (service._score_moves puts these on each
# company), so the page's Prism change column can be switched on in any list; prism_big says whether it is a big change (prism_big below)
PRISM_MOVE_KEYS = ("prism_before", "prism_before_rating", "prism_before_day", "prism_change")
# Task #659: figures every row of a list carries (API contract of the screener update): the Results page's verdict of the latest quarter, foreign plus
# domestic institutions' stake change, the Prism score a month ago, and from the company's own daily candles the count of closes, the 20-session average
# value traded (Rs Cr), the 50- and 200-day averages and the 20-session average daily range (%)
ROW_EXTRA_KEYS = ("verdict", "verdict_rank", "inst_chg_both", "prism_month_ago", "closes_n", "tv20_cr", "sma50", "sma200", "adr20")
UP_WORDS = ("Uptrend", "Strong uptrend")
NOT_DOWN_WORDS = UP_WORDS + ("Sideways",)
NOT_WEAK = ("AVERAGE", "HEALTHY", "STRONG")
FINANCIAL = "Financial Services"        # NSE's sector whose debt to equity the Low-risk leaders screen does not read
# the daily-candle readings of presets/modellists.py under the names the All-rounders rules and the rows use
CANDLE_ALIAS = {"closes_n": "sh_sessions", "tv20_cr": "sh_tv20_cr", "sma50": "sh_sma50", "sma200": "sh_sma200", "adr20": "sh_adr20", "close_c": "sh_close"}


# task #659 (28 Dec 2026): the names a rule, a ranking or a column reads from a year of daily candles (presets/modellists.py)
YEAR_NAMES = frozenset(CANDLE_ALIAS) | frozenset(modellists.FIELDS) | {"range4_adr", "adr20_median"}


def reads_year(preset: Preset) -> bool:
    """The list has a rule, a chip, a ranking or a column of its own that is worked out from a year of daily candles, so without them its companies
    would fail rules nobody could check."""
    if preset.group == AR_GROUP:
        return True
    text = " ".join([preset.ql, *(r for r, _ in preset.derived), *(str(k) for k, _ in preset.rank), *(str(k) for k, _ in preset.rank_score),
                     *(c.key for c in preset.columns), *(str(dict(c.effect)) for c in preset.chips)])
    return bool(YEAR_NAMES & set(re.findall(r"[a-z_][a-z0-9_]*", text)))


def prices_missing(fr: "Frame", preset: Preset) -> Optional[str]:
    """Why this list cannot be built from this frame (its daily prices were not read), or None. Such a list is never saved: on 28 Dec 2026 five lists
    were saved with 0 companies because no company's averages could be read, and every company was written down as having left."""
    if fr.prices_failed:
        return fr.prices_failed
    return fr.year_failed if fr.year_failed and reads_year(preset) else None


class Blocked(Exception):
    def __init__(self, preset: Preset):
        super().__init__(preset.blocked_reason or "blocked")
        self.preset = preset


class UnknownChip(ValueError):
    pass


# ------------------------------------------------------------------------------------------------------------------------------ the frame
class Frame:
    """One night's view of the market: the Table, the Prism ratings, the nightly scores, the theme tags and the theme states."""

    def __init__(self, table, prism: Dict[str, dict], as_of: date, tags: Optional[Dict[str, List[str]]] = None, industry: Optional[Dict[str, Optional[str]]] = None,
                 theme_eval: Optional[themes.ThemeEval] = None, momentum: Optional[Dict[str, float]] = None, growth: Optional[Dict[str, float]] = None,
                 caps: Optional[Dict[str, Tuple[float, float]]] = None, listed: Optional[Dict[str, str]] = None):
        self.t, self.as_of = table, as_of
        self.listed = listed or {}      # symbol -> "NSE" or "BSE" from the company record; a symbol it does not name has no exchange shown
        self.symbols = table.symbols
        self.pz: List[dict] = [prism.get(s) or {} for s in self.symbols]
        self.tags = tags or {}
        self.industry = industry or {}
        self.theme_eval = theme_eval
        self.momentum = momentum if momentum is not None else derive.momentum_scores(table)
        self.growth = growth if growth is not None else derive.growth_scores(table)
        self.caps = caps if caps is not None else derive.outlier_caps(table)
        self.latest_q = table.latest_quarter()
        self.sector_dates: Dict[str, Optional[str]] = {}     # task #243: the dates of the Sector Pulse board and the Rotation map the sector fields come from
        self.history_days = 0       # how many days apart the oldest and newest Prism history rows used by the rating-change fields are (set by build_frame)
        self.rank_scores: Dict[int, float] = {}      # set by run() for a screen that has a rank score
        self.patterns: Optional[dict] = None         # the nightly chart-pattern run (presets/patterns.py), None until one exists
        # task #394 (developer file 37, F3, F8): every company's close of the list day from the exchange candles (presets/listday.py; set by build_frame)
        self.market = listday.Market()
        self.not_traded_off: set = set()             # the companies F8 left off a list in this frame (for the job's result)
        self.market_line: Optional[dict] = None      # task #555: the broad market line (presets/modellists.py; set by build_frame)
        self.trend_day: Optional[str] = None         # task #659 (fault 8): the day of the trend scores (set by build_frame)
        # task #659 (28 Dec 2026): why the daily prices could not be read, for every list, or only for those reading a year of them (set by build_frame)
        self.prices_failed: Optional[str] = None
        self.year_failed: Optional[str] = None
        self.nifty500_late = False                   # task #659 (fault 8): the Nifty 500 return is to the session before the list's day
        self.fresh_note: dict = {}                   # task #659 (faults 1, 2): how many companies have price figures of the list's day (set by build_frame)
        # task #659: the Nifty 500's 6-month return on the list's day and the day of the close it is worked out to (None: no close of that day yet),
        # and the Setups and Chart patterns lists each company was on in the 4 sessions before the list's day ({symbol: {preset id}}, set by build_frame)
        self.nifty500_6m: Optional[float] = None
        self.nifty500_day: Optional[str] = None
        self.setup_hist: Dict[str, set] = {}
        self._r3: Dict[str, float] = {}
        if theme_eval is not None:
            for ind, v in theme_eval.industries.items():
                if v["r3"] is not None:
                    self._r3[ind] = v["r3"]

    # ---- Quality for lenders (fix 12): a bank or finance company passes a Quality minimum when it ranks as high among lenders as the minimum does among the others
    def _fit(self, field: str) -> List[Optional[float]]:
        cache = self.__dict__.setdefault("_fit_cache", {})
        if field in cache:
            return cache[field]
        n = self.t.n
        raw = [self.get_raw(i, field) for i in range(n)]
        pool_ok = [(self.get_raw(i, "market_cap") or 0) >= LEADER_FLOOR for i in range(n)]
        lender = [self.t.cols["is_bank"][i] == 1.0 if "is_bank" in self.t.cols else False for i in range(n)]
        others = sorted(raw[i] for i in range(n) if raw[i] is not None and pool_ok[i] and not lender[i])
        lend = sorted(raw[i] for i in range(n) if raw[i] is not None and pool_ok[i] and lender[i])
        out: List[Optional[float]] = list(raw)
        if len(others) >= 20 and len(lend) >= 10:
            out = [lender_equivalent(others, lend, raw[i]) if raw[i] is not None and lender[i] else raw[i] for i in range(n)]
        cache[field] = out
        return out

    def get_raw(self, i: int, name: str) -> Any:
        if name in self.t.cols:
            v = self.t.cols[name][i]
            if v == v or not name.startswith("prism_"):
                return v if v == v else None
        z = self.pz[i]     # the screen's own Prism fields (the screener table's Prism columns may be empty where this frame brings them)
        return z.get(name)

    def adr20_median(self) -> Optional[float]:
        """SPEC-all-rounders 3: the median 20-session daily range of every company that passes C3, C4 and C5 that day (a full year of closes, a close of
        Rs 30 or more, Rs 1.5 Cr traded a day). None when no company does."""
        cache = self.__dict__.setdefault("_adr_med", [])
        if cache:
            return cache[0]
        xs = sorted(a for i in range(self.t.n) for a in [self.get(i, "adr20")] if a is not None and actively_traded(self, i))
        m = len(xs) // 2
        cache.append(None if not xs else (xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0))
        return cache[0]

    # ---- fields
    def industry_of(self, i: int) -> Optional[str]:
        return self.industry.get(self.symbols[i])

    def sector_of(self, i: int) -> Optional[str]:
        """The company's Sector label (merged spellings), the one field every cap, tag and theme group of the prebuilt screens uses. Not the broad macro sector
        (`Table.sector`, e.g. "Consumer Discretionary") and not the Industry. None when the company has no label."""
        return self.t.sector_label[i]

    def has_prism(self, i: int) -> bool:
        z = self.pz[i]
        return z.get("prism_final") is not None and z.get("prism_status") in SCORED

    def get(self, i: int, name: str) -> Any:
        """A company's value for a field name: a Table column, a Prism field, a nightly score, or one of the screen helpers. None when unknown."""
        t = self.t
        if name in t.cols:
            v = t.cols[name][i]
            if v == v or not name.startswith("prism_"):
                return v if v == v else None
        if name.startswith("cap:"):
            v = self.get(i, name[4:])
            lo_hi = self.caps.get(name[4:])
            return v if v is None or lo_hi is None else min(max(v, lo_hi[0]), lo_hi[1])
        z = self.pz[i]
        if name in z:
            return z[name]
        if name == "prism_score":
            return z.get("prism_final")
        sym = self.symbols[i]
        if name == "symbol":
            return sym
        if name == "name":
            return t.name[i]
        if name == "sector":
            return self.sector_of(i)
        if name == "industry":
            return self.industry_of(i)
        if name == "cap_bucket":
            return t.cap[i]
        if name == "has_prism":
            return 1.0 if self.has_prism(i) else 0.0
        if name == "rank_score":
            return self.rank_scores.get(i)
        if name == "w52_score":                                     # 100 minus the % below the 52-week high (the redesign's price-strength input)
            v = self.get(i, "pct_from_high")
            return None if v is None else max(0.0, 100.0 - v)
        if name == "abs_vs_breakout":                               # how far the price is from the level it broke, either way (the Setups screens rank on closeness)
            v = self.get(i, "vs_breakout")
            return None if v is None else abs(v)
        if name == "prism_quality_fit":
            return self._fit("prism_quality")[i] if self.has_prism(i) else None
        if name == "abs_b2_level":                                  # the same for the version 2 Breakouts screen
            v = self.get(i, "b2_vs_level")
            return None if v is None else abs(v)
        if name == "high_over_low":                                 # how far the 52-week high stands above the 52-week low, in %
            hi, lo = self.get(i, "high_52w"), self.get(i, "low_52w")
            return None if hi is None or lo is None or lo <= 0 else round((hi / lo - 1.0) * 100.0, 4)
        if name == "is_large_mid":
            return None if t.cap[i] is None else (1.0 if t.cap[i] in ("Large", "Mid") else 0.0)
        if name == "momentum_score":
            return self.momentum.get(sym)
        if name == "growth_score":
            return self.growth.get(sym)
        if name in ("inst_chg_1q", "inst", "inst_chg_both"):          # task #659: foreign plus domestic institutions, last quarter (points)
            a, b = self.get(i, "own_fii_chg_1q"), self.get(i, "own_dii_chg_1q")
            return None if a is None or b is None else round(a + b, 4)
        if name in CANDLE_ALIAS:
            v = z.get(CANDLE_ALIAS[name])
            return v if isinstance(v, (int, float)) and v == v else None
        if name in ("st_up", "lt_up", "lt_not_down"):                 # the technical view's word: Uptrend or Strong uptrend (Sideways too for lt_not_down)
            w = z.get("prism_st" if name == "st_up" else "prism_lt")
            if w not in UP_WORDS + ("Sideways", "Downtrend", "Strong downtrend"):
                return None
            return 1.0 if w in (NOT_DOWN_WORDS if name == "lt_not_down" else UP_WORDS) else 0.0
        if name == "prism_ok_label":
            lab = z.get("prism_label")
            return None if not isinstance(lab, str) else (1.0 if lab.upper() in NOT_WEAK else 0.0)
        if name == "prism_month_ago":
            return z.get("prism_before")
        if name == "prism_month_rise":       # task #659, fault 10: the rise of the two scores as shown, one decimal each (a change of 0 is no rise)
            now, before = z.get("prism_final"), z.get("prism_before")
            if not isinstance(now, (int, float)) or not isinstance(before, (int, float)) or now != now or before != before:
                return None
            return round(round(float(now), 1) - round(float(before), 1), 1)
        if name == "range4_adr":            # task #659 (owner's decision, 18 Dec): the four-session range in usual daily ranges (adr20, both in % of the close)
            r4, adr = self.get(i, "range_4d"), self.get(i, "adr20")
            return None if r4 is None or adr is None or adr <= 0 else r4 / adr
        if name == "nifty500_6m":
            return self.nifty500_6m
        if name == "adr20_median":
            return self.adr20_median()
        if name == "ar_debt_ok":                                       # SPEC-all-rounders 3, screen 3: a financial company's debt is not read; anyone else's blank fails
            if z.get("cls_sector") == FINANCIAL:
                return 1.0
            de = self.get(i, "debt_to_equity")
            return 0.0 if de is None else (1.0 if de <= 1 else 0.0)
        if name == "ar_setup5":
            return 1.0 if ar_setups(self, sym) else 0.0
        if name == "on_strong_results":
            return None if getattr(self, "strong_today", None) is None else (1.0 if sym in self.strong_today else 0.0)
        if name == "recent_results":
            q = t.q_end[i]
            return 1.0 if (self.latest_q is not None and q == q and int(q) == self.latest_q) else 0.0
        if name == "sub_theme":
            subs = self.tags.get(sym)
            return ", ".join(subs) if subs else None
        if name == "vs_industry_3m":
            r3, base = self.get(i, "ret_3m"), self._r3.get(self.sector_of(i) or "")
            return None if r3 is None or base is None else round(r3 - base, 4)
        return None


# ------------------------------------------------------------------------------------------------------------------------------ chips
def resolve_chips(preset: Preset, requested: Optional[Sequence[str]]) -> List[str]:
    """The active chip ids, in registry order. No parameter at all = the chips that are on by default; `none` = no chips; an unknown id raises UnknownChip."""
    known = {c.id for c in preset.chips}
    if requested is None or len(requested) == 0:
        return [c.id for c in preset.chips if c.default]
    asked = [r for r in requested if r != NO_CHIPS]
    if "all-caps" in asked and "all-caps" not in known and set(SIZE_IDS) <= known:      # task #659: an old All caps link is the four sizes
        asked = [r for r in asked if r != "all-caps"] + list(SIZE_IDS)
    bad = [r for r in asked if r not in known]
    if bad:
        raise UnknownChip(f"unknown chip: {bad[0]}")
    return [c.id for c in preset.chips if c.id in set(asked)]


def chip_key(active: Sequence[str]) -> str:
    """The key a chip set's lists are stored under. Task #659: all four sizes of the merged Uptrend on both views is the old All caps list, so it keeps
    that list's history (stored under "all-caps")."""
    ids = set(active)
    if set(SIZE_IDS) <= ids:
        ids = (ids - set(SIZE_IDS)) | {"all-caps"}
    return ",".join(sorted(ids)) or NO_CHIPS


class Config:
    """The record with the active chips applied."""

    def __init__(self, preset: Preset, active: Sequence[str]):
        self.preset = preset
        self.prism: Dict[str, Any] = dict(preset.prism_filters)
        self.ql: List[str] = [ln.strip() for ln in preset.ql.splitlines() if ln.strip()]
        self.derived: List[Tuple[str, str]] = list(preset.derived)
        self.rank: Tuple[Tuple[str, str], ...] = preset.rank
        self.subs: List[str] = []
        self.sizes: List[str] = []          # task #659: the sizes picked on a screen with a size filter (any of them)
        self.small_groups = False
        self.top = 0        # task #555: a chip that keeps only the first N of the ranked list ("Top 10 only")
        self.how: List[str] = list(preset.how_it_works)
        if needs_floor(self):
            self.how.append("Market cap Rs 1,000 Cr or more.")
        for c in [c for c in preset.chips if c.id in set(active)]:
            e = c.effect
            for k, v in (e.get("prism_set") or {}).items():
                if v is None:
                    self.prism.pop(k, None)
                else:
                    self.prism[k] = v
            self.ql = [e.get("ql_replace", {}).get(ln, ln) for ln in self.ql] + list(e.get("ql_add", ()))
            self.derived = [e.get("derived_replace", {}).get(rule, (rule, label)) if rule in e.get("derived_replace", {}) else (rule, label) for rule, label in self.derived]
            if e.get("derived_drop"):
                self.derived = [(r, lab) for r, lab in self.derived if r not in set(e["derived_drop"])]
            if e.get("ql_drop"):
                self.ql = [ln for ln in self.ql if ln not in set(e["ql_drop"])]
            self.derived += list(e.get("derived_add", ()))
            if e.get("rank"):
                self.rank = tuple(e["rank"])
            if e.get("sub"):
                self.subs.append(e["sub"])
            if e.get("size"):
                self.sizes.append(e["size"])
            self.small_groups = self.small_groups or bool(e.get("small_groups"))
            if e.get("top"):
                self.top = int(e["top"])
            self.how += list(c.how)
        if self.sizes:          # sizes picked: they replace the default large-and-mid rule
            self.derived = [(r, lab) for r, lab in self.derived if r != "is_large_mid = 1"]


# ------------------------------------------------------------------------------------------------------------------------------ rules
class Rule:
    def __init__(self, label: str, ok: List[bool]):
        self.label, self.ok = label, ok


def _n(v: Any) -> str:
    return f"{v:g}" if isinstance(v, (int, float)) else str(v)


PRISM_PARAMS = {  # filter -> (field, plain words)
    "zmin": ("prism_final", "Prism Fundamental {n} or more"), "zfmin": ("prism_fundamental", "Prism Growth & Profitability {n} or more"), "zvmin": ("prism_valuation", "Prism Valuation {n} or more"),
    "zqmin": ("prism_quality_fit", "Prism Quality {n} or more (a bank or finance company against other lenders)"), "zrmin": ("prism_risk", "Safety index {n} or more"),
    "st": ("prism_st_score", "Short-term technical view {n} or more"), "lt": ("prism_lt_score", "Long-term technical view {n} or more"),
}


def prism_rules(fr: Frame, pf: Dict[str, Any]) -> List[Rule]:
    n, out = fr.t.n, []
    if "zvbelow" in pf:     # strictly below: with the twin view's "50 or more" every rated company is in exactly one of the two
        lim = float(pf["zvbelow"])
        out.append(Rule(f"Prism Valuation below {_n(pf['zvbelow'])}", [(fr.pz[i].get("prism_valuation") is not None and fr.pz[i].get("prism_status") in SCORED and fr.pz[i]["prism_valuation"] < lim) for i in range(n)]))
    if pf.get("rated"):
        out.append(Rule("Rated by Prism", [fr.has_prism(i) for i in range(n)]))
    if pf.get("status"):
        want = pf["status"]
        out.append(Rule(f"Prism Fundamental status is {want.title()}", [fr.pz[i].get("prism_status") == want and fr.pz[i].get("prism_final") is not None for i in range(n)]))
    if pf.get("cap"):
        from ..sizes import RANGE
        out.append(Rule(f"{pf['cap']} cap (market value {RANGE[pf['cap']]})", [fr.t.cap[i] == pf["cap"] for i in range(n)]))   # task #262: the ₹ rule, not ranks
    for key, (field, words) in PRISM_PARAMS.items():
        if key in pf:
            lim = float(pf[key])
            out.append(Rule(words.format(n=_n(pf[key])), [(fr.get(i, field) is not None and fr.pz[i].get("prism_status") in SCORED and fr.get(i, field) >= lim) for i in range(n)]))
    return out


def ql_rule(fr: Frame, line: str) -> Rule:
    a = analyze(line, "gold")
    if not a.ok:
        raise ValueError(f"preset rule does not parse: {line!r}: {[p.message for p in a.problems if p.severity == 'error']}")
    states = Evaluator(fr.t).state(a.root)
    return Rule(canonical(a.root), [s == 1 for s in states])


def derived_rule(fr: Frame, rule: str, label: str) -> Rule:
    node = expr.parse(rule)
    names = sorted(set(expr.fields_in(node)))
    n = fr.t.n
    ok = []
    for i in range(n):
        vals = {k: fr.get(i, k) for k in names}
        ok.append(expr._state(node, vals.get) is True)
    return Rule(label, ok)


def tag_rule(fr: Frame, subs: Sequence[str]) -> Rule:
    want = set(subs)
    ok = []
    for s in fr.symbols:
        have = fr.tags.get(s)
        ok.append(bool(have) and (not want or bool(want & set(have))))
    return Rule("Tagged " + THEME + (": " + " or ".join(subs) if subs else ""), ok)


def size_rule(fr: Frame, sizes: Sequence[str]) -> Rule:
    """Task #659: the company's size is one of those picked (the site's one size rule, finlit/sizes.py)."""
    want = set(sizes)
    return Rule("Size: " + " or ".join(s.lower() for s in sizes) + " cap", [fr.t.cap[i] in want for i in range(fr.t.n)])


FLOOR_RULE = ("market_cap >= 1000", "Market cap Rs 1,000 Cr or more")


def needs_floor(cfg: "Config") -> bool:
    """Every Advanced list has a floor of Rs 1,000 Cr (task 64, fix 5): a screen that already names a market-cap rule keeps its own; the Basic screens keep theirs."""
    p = cfg.preset
    if p.tab != "advanced" or p.kind not in ("rules", "tags") or not p.floor:      # task #555: a screen that counts its stocks by value traded has no floor
        return False
    return not any("market_cap" in r or "Market cap" in r for r in [x for x, _ in cfg.derived] + list(cfg.ql))


def build_rules(fr: Frame, cfg: Config) -> List[Rule]:
    rules: List[Rule] = []
    if cfg.preset.kind == "tags":
        rules.append(tag_rule(fr, cfg.subs))
    rules += prism_rules(fr, cfg.prism)
    rules += [ql_rule(fr, ln) for ln in cfg.ql]
    rules += [derived_rule(fr, r, lab) for r, lab in cfg.derived]
    if cfg.sizes:
        rules.append(size_rule(fr, cfg.sizes))
    if needs_floor(cfg):
        rules.append(derived_rule(fr, FLOOR_RULE[0], FLOOR_RULE[1]))
    return rules


# ------------------------------------------------------------------------------------------------------------------------------ ranking and rows
def sort_key(fr: Frame, rank: Sequence[Tuple[str, str]], ties: str = "") -> Callable[[int], tuple]:
    def key(i: int) -> tuple:
        parts: List[Any] = []
        for field, direction in rank:
            v = fr.get(i, field)
            parts.append((v is None, 0.0 if v is None else (-v if direction == "desc" else v)))
        if ties != "symbol":            # task #659: the All-rounders screens break ties by symbol A to Z alone
            mc = fr.get(i, "market_cap")
            parts.append((mc is None, 0.0 if mc is None else -mc))
        parts.append((False, fr.symbols[i]))
        return tuple(parts)
    return key


def _pct_in(arr: Sequence[float], v: float) -> float:
    """Percentile 0..1 of v among an ascending list (average rank for ties), for a member or not."""
    n = len(arr)
    if n == 1:
        return 0.5
    lo, hi = bisect_left(arr, v), bisect_right(arr, v)
    return min(1.0, max(0.0, ((lo + hi - 1) / 2.0) / (n - 1)))


def lender_cut(others: Sequence[float], lend: Sequence[float], minimum: float) -> float:
    """The Quality value a lender needs for a minimum: the same pass rate among lenders as the minimum has among the other companies (fix 12). `at or above`: a company
    exactly on the cut-off passes (AXISBANK, Quality 58 with a lender cut-off of 58, is in)."""
    share = sum(1 for v in others if v >= minimum) / len(others)
    if share <= 0:
        return float("inf")
    return lend[min(len(lend) - 1, int(len(lend) * (1 - share)))]


def lender_equivalent(others: Sequence[float], lend: Sequence[float], v: float) -> float:
    """A lender's value on the other companies' scale: the highest minimum it passes, so `value >= minimum` gives the same answer as `v >= lender_cut(minimum)` for every minimum."""
    lo, hi, best = 0, len(others) - 1, others[0]
    while lo <= hi:
        mid = (lo + hi) // 2
        if v >= lender_cut(others, lend, others[mid]):
            best, lo = others[mid], mid + 1
        else:
            hi = mid - 1
    return best


def rank_order_note(preset: Preset) -> Optional[str]:
    """What a list is ordered by, in plain words (no model detail): the Highest-rated lists by the Prism rating. A screen ordered by something
    else says nothing here (its own notes and columns carry it)."""
    if preset.id.startswith("highest-rated-"):
        return "Ordered by rank score, FinLit's screen score: the Prism Fundamental score with the long-term and short-term views."
    return None


def rank_scores_of(fr: Frame, terms: Sequence[Tuple[str, float]], member: Callable[[int], bool]) -> Dict[int, float]:
    """100 x the weighted sum of each input's percentile among its own size bucket's members. A company missing an input has no score (never a zero).
    A term written "-field" counts the other way round: the lower the figure, the higher its percentile (for example how far below the high)."""
    terms = [(f, w) for f, w in terms]
    pops: Dict[Tuple[str, str], List[float]] = {}
    for i in range(fr.t.n):
        b = fr.t.cap[i]
        if b is None or not member(i):
            continue
        for f, _ in terms:
            v = fr.get(i, f.lstrip("-"))
            if v is not None:
                pops.setdefault((b, f), []).append(v)
    for arr in pops.values():
        arr.sort()
    out: Dict[int, float] = {}
    for i in range(fr.t.n):
        b = fr.t.cap[i]
        if b is None:
            continue
        tot, ok = 0.0, True
        for f, w in terms:
            v, arr = fr.get(i, f.lstrip("-")), pops.get((b, f))
            if v is None or not arr:
                ok = False
                break
            p = _pct_in(arr, v)
            tot += w * (1.0 - p if f.startswith("-") else p)
        if ok:
            out[i] = round(100.0 * tot, 4)
    return out


def rank_member(preset: Preset) -> Callable[[Frame], Callable[[int], bool]]:
    """Who counts in the percentile population: the bucket's Prism-rated companies."""
    return lambda fr: (lambda i: fr.pz[i].get("prism_status") == "RATED" and fr.pz[i].get("prism_final") is not None)


def apply_sector_cap(fr: Frame, order: Sequence[int], cap: int) -> List[int]:
    """The ordered list with at most `cap` companies from one Sector label (the label, never the broad macro sector; a company with no label is a group of its own)."""
    if not cap:
        return list(order)
    seen: Dict[str, int] = {}
    out: List[int] = []
    for i in order:
        k = fr.sector_of(i) or f"(no sector) {fr.symbols[i]}"
        if seen.get(k, 0) >= cap:
            continue
        seen[k] = seen.get(k, 0) + 1
        out.append(i)
    return out


VIEW_FIELD = (("Short-term technical view", "prism_st_score"), ("Long-term technical view", "prism_lt_score"))


def view_notes(fr: Frame, rules: List[Rule]) -> List[str]:
    """How many rated companies were left out only because a technical view is blank (mostly recent listings), said on the card."""
    out = []
    for r in rules:
        field = next((f for w, f in VIEW_FIELD if r.label.startswith(w)), None)
        if field is None:
            continue
        n = sum(1 for i in range(fr.t.n) if fr.has_prism(i) and fr.get(i, field) is None and all(o.ok[i] for o in rules if o is not r))
        if n:
            out.append(f"{n} rated {'company has' if n == 1 else 'companies have'} no {'short' if field == 'prism_st_score' else 'long'}-term technical view yet "
                       f"(mostly recent listings), so {'it is' if n == 1 else 'they are'} left out.")
    return out


def _fmt(v: Any, fmt: str) -> Any:
    if v is None:
        return None
    if fmt == "label":
        return str(v).title()
    if isinstance(v, float):
        return round(v, 2)
    return v


def standard_columns(preset: Preset) -> List[Tuple[str, str, str, str, str]]:
    """The columns every list carries (key, label, format, align, band), then the returns behind their switch. Themes and Top gainers keep their own layouts."""
    if preset.kind in ("themes", "gainers"):
        return []
    return list(STD_ADVANCED) + list(STD_RETURNS) + list(STD_SECTOR)       # task #243: the Sector reading band, behind its switch in Columns


def own_columns(preset: Preset) -> list:
    """The screen's own columns: those that are not identity (#, Stock, Sector) and not already standard."""
    if preset.kind in ("themes", "gainers"):
        return list(preset.columns)
    if preset.group == AR_GROUP:        # task #659: the All-rounders table names its own 6 months and From high, under "This screen"
        return [c for c in preset.columns if c.key not in IDENTITY_KEYS]
    std = {c[0] for c in standard_columns(preset)} - set(PICK_STD.get(preset.id, ()))      # task #660 (09-s10): the figure it picks on stays its own
    return [c for c in preset.columns if c.key not in std and c.key not in IDENTITY_KEYS]


def risk_why(fr: "Frame", i: int) -> Optional[str]:
    """Task #660 (09-s10): why a company is on the Higher-risk list, in the words of its three rules (the page's key column reads the same: listKey.riskWhy)."""
    risk, p, hi, lt = (fr.get(i, k) for k in ("prism_risk", "prism_final", "pct_from_high", "prism_lt_score"))
    num = lambda v: isinstance(v, (int, float)) and v == v      # noqa: E731
    out = (["Low Safety index"] if num(risk) and risk < 40 else []) + (["Low Prism Fundamental score"] if num(p) and p < 35 else [])
    if num(hi) and num(lt) and hi >= 40 and lt <= -50:
        out.append(f"{hi:.0f}% below its high, long-term downtrend")
    return " · ".join(out) or None


def prism_big(z: dict) -> Optional[float]:
    """Task #555 (pack v6, A8): 1.0 when the Prism score's move over the last 30 days is a big one (it changed band, up or down, or it rose by SHARP_RISE or fell by
    SHARP_FALL points or more: the two rating lists' own thresholds, registry.py), 0.0 when it is not ("No big change" on the page), None with no earlier score."""
    ch = z.get("prism_change")
    if not isinstance(ch, (int, float)):
        return None
    if z.get("prism_band_up") == 1.0 or z.get("prism_band_down") == 1.0 or ch >= SHARP_RISE or ch <= -SHARP_FALL:
        return 1.0
    return 0.0


def _row(fr: Frame, preset: Preset, i: int, pos: int, extra: Sequence[str] = ()) -> dict:
    row: Dict[str, Any] = {"symbol": fr.symbols[i], "name": fr.t.name[i], "exchange": fr.listed.get(fr.symbols[i]), "position": pos,
                           # task #243 (pack v4): the open screen's "F&O stocks only" and "Liquid only" filters read these (not shown as columns)
                           "fno": fr.get(i, "fno"), "turnover20_cr": _fmt(fr.get(i, "turnover20_cr"), "num1")}
    if preset.tab != "basic":       # task #243 (pack v4): what the Sector reading cells, the industry board and the two sector filters read (not columns of their own)
        z = fr.pz[i]
        for k in SECTOR_ROW_KEYS:
            row[k] = _fmt(z.get(k), "num1") if isinstance(z.get(k), float) else z.get(k)
    if preset.kind not in ("themes", "gainers"):
        z = fr.pz[i]
        for k in PRISM_MOVE_KEYS:
            row[k] = _fmt(z.get(k), "num1") if isinstance(z.get(k), float) else z.get(k)
        row["prism_big"] = prism_big(z)
        for k in ROW_EXTRA_KEYS:
            row[k] = _fmt(fr.get(i, k), "num1")
    cols = list(preset.columns) + [Col(k, l, f, a) for k, l, f, a, _ in standard_columns(preset) if k not in {c.key for c in preset.columns}]
    for c in cols:
        if c.key == "rank":
            row["rank"] = pos
        elif c.key == "name":
            continue
        elif c.key == "risk_why":
            row["risk_why"] = risk_why(fr, i)
        elif c.key == "prism_status":
            s = fr.pz[i].get("prism_status")
            row["prism_status"] = s.title() if s in SCORED else None
        else:
            row[c.key] = _fmt(fr.get(i, c.key), c.format)
    if preset.group == AR_GROUP:
        ar_row(fr, preset, i, row)
    row["badges"] = badges(fr, preset, i) + [b for b in extra if b]
    if "price" in row or "ret_1d" in row:          # F3: the official close of the list day, its day and the day change worked out from the same candles
        listday.row_price(row, fr.market.closes.get(fr.symbols[i]), fr.as_of.isoformat(), loading=not fr.market.complete)
    return row


def traded(fr: Frame, idx: Sequence[int]) -> List[int]:
    """F8 (developer file 37): the companies of `idx` that traded in the last five sessions; the others are left off and remembered for the job's log."""
    off = [i for i in idx if fr.market.not_traded(fr.symbols[i])]
    if not off:
        return list(idx)
    fr.not_traded_off.update(fr.symbols[i] for i in off)
    gone = set(off)
    return [i for i in idx if i not in gone]


def badges(fr: Frame, preset: Preset, i: int) -> List[str]:
    out: List[str] = []
    z = fr.pz[i]
    if "provisional" in preset.badges and z.get("prism_status") == "PROVISIONAL":
        out.append("Provisional")
    if "prism_confirmed" in preset.badges:
        st, lt = z.get("prism_st_score"), z.get("prism_lt_score")
        if st is not None and lt is not None and st >= CONFIRMED and lt >= CONFIRMED:
            out.append("Prism-confirmed")
    if "unrated" in preset.badges and not fr.has_prism(i):
        out.append("Not rated by Prism")
    if "loss_making" in preset.badges and fr.get(i, "flag_loss") == 1:
        out.append("Loss-making")
    return out


def closest_misses(fr: Frame, rules: List[Rule]) -> List[dict]:
    """The MISS_COUNT companies that fail the fewest rules, each with the rules it missed (only companies with a stored report and a market cap are considered)."""
    mc = fr.t.cols["market_cap"]
    best: List[Tuple[int, float, str, int]] = []
    for i in range(fr.t.n):
        if not fr.t.full[i] or mc[i] != mc[i]:
            continue
        failed = sum(1 for r in rules if not r.ok[i])
        best.append((failed, -mc[i], fr.symbols[i], i))
    best.sort()
    out = []
    for failed, _, sym, i in best[:MISS_COUNT]:
        if failed:
            out.append({"symbol": sym, "name": fr.t.name[i], "exchange": fr.listed.get(sym), "failed": [r.label for r in rules if not r.ok[i]]})
    return out


def _columns(preset: Preset) -> List[dict]:
    if preset.kind in ("themes", "gainers"):
        return [{"key": c.key, "label": c.label, "format": c.format, "align": c.align} for c in preset.columns]
    ident = [{"key": c.key, "label": c.label, "format": c.format, "align": c.align, "band": "Company"} for c in preset.columns if c.key in IDENTITY_KEYS]
    mine = {c.key for c in own_columns(preset)}
    std = [{"key": k, "label": l, "format": f, "align": a, "band": b} for k, l, f, a, b in standard_columns(preset) if k not in mine]
    own = [{"key": c.key, "label": c.label, "format": c.format, "align": c.align, "band": c.band or "This screen"} for c in own_columns(preset)]
    return ident + std + own


def _base(fr: Frame, preset: Preset, cfg: Config, active: Sequence[str], count: int, rows: List[dict]) -> dict:
    return {"id": preset.id, "name": preset.name, "asOf": fr.as_of.isoformat(), "count": count, "shown": len(rows), "columns": _columns(preset), "rows": rows,
            "chips": list(active), "howItWorks": cfg.how, "cardText": preset.card_text, "disclaimer": DISCLAIMER, "version": REGISTRY_VERSION,
            "snapshot": fr.t.fingerprint() if hasattr(fr.t, "fingerprint") else None}


# ------------------------------------------------------------------------------------------------------------------------------ run
def run(fr: Frame, preset: Preset, requested: Optional[Sequence[str]] = None) -> dict:
    """The answer for one screen and chip set. Raises Blocked for a screen that cannot run, UnknownChip for a bad chip."""
    if preset.kind == "blocked":
        raise Blocked(preset)
    if preset.kind == "quickview":
        raise Blocked(preset)
    active = resolve_chips(preset, requested)
    if preset.group not in SETUP_GROUPS:
        ensure_setups(fr)
    cfg = Config(preset, active)
    if any("on_strong_results" in r for r, _ in cfg.derived):
        ensure_strong(fr)
    fr.rank_scores = rank_scores_of(fr, preset.rank_score, rank_member(preset)(fr)) if preset.rank_score else {}
    if preset.kind == "themes":
        return run_themes(fr, preset, cfg, active)
    if preset.kind == "pattern":
        return run_pattern(fr, preset, cfg, active)
    rules = build_rules(fr, cfg)
    n = fr.t.n
    fr._ar_active = list(active) if preset.group == AR_GROUP else []
    idx = [i for i in range(n) if all(r.ok[i] for r in rules)]
    passed = len(idx)
    idx = traded(fr, idx)
    if preset.id == "results-standouts" and fr.latest_q is None:
        idx = []      # no reporting quarter can be told: say nothing rather than guess (the Query builder's recent check refuses the same way)
    key = sort_key(fr, cfg.rank, preset.ties)
    idx.sort(key=key)
    if cfg.top:
        idx = idx[:cfg.top]
    listed = apply_sector_cap(fr, idx, preset.sector_cap)
    filled: List[int] = []
    if preset.fill and len(listed) < preset.limit:
        # a short list: the next names that fail ONLY a gate this screen allows to fail (the trend and 52-week gates), badged
        soft = [r for r in rules if any(w.lower() in r.label.lower() for w in preset.fill)]
        hard = [r for r in rules if r not in soft]
        have = set(idx)
        cand = sorted(traded(fr, [i for i in range(n) if i not in have and all(r.ok[i] for r in hard)]), key=key)
        taken = apply_sector_cap(fr, listed + cand, preset.sector_cap)
        filled = [i for i in taken if i not in set(listed)][:preset.limit - len(listed)]
    rows = [_row(fr, preset, i, pos) for pos, i in enumerate(listed[:preset.limit], 1)]
    rows += [_row(fr, preset, i, pos, ("Trend not confirmed",)) for pos, i in enumerate(filled, len(rows) + 1)]
    rest: List[int] = []
    if preset.top10:
        # fix 10: the top ten first (at most three from one Sector label), then every other company that passes, by the same score; `held` marks a company whose
        # score would have put it in the top ten but whose Sector label already has its three
        top = listed[:preset.limit]
        intop = set(top)
        rest = [i for i in idx if i not in intop]
        cut = idx.index(top[-1]) if top and top[-1] in idx else -1
        for r in rows:
            r["top"] = True
        for pos, i in enumerate(rest, len(rows) + 1):
            r = _row(fr, preset, i, pos)
            r["top"], r["held"] = False, idx.index(i) < cut
            if r["held"]:
                r["badges"] = r["badges"] + ["Industry limit"]
            rows.append(r)
    out = _base(fr, preset, cfg, active, len(idx), rows)
    if passed > len(idx):
        out["notTradedCount"] = passed - len(idx)     # F8: a count; the companies are in the job's log
    if preset.tab != "basic":       # task #243 (pack v4): which date each kind of data is from, said on the page
        out["dataDates"] = {"prices": fr.as_of.isoformat(), "setups": (fr.patterns or {}).get("as_of"), "sectors": fr.sector_dates.get("sectors"),
                            "rotation": fr.sector_dates.get("rotation")}
    if preset.own_sector:
        out["ownSector"] = list(preset.own_sector)      # task #555: the standard Sector reading columns that are this list's own
    if preset.tab != "basic":       # task #659: the date of the newest Prism score the list reads ("Data as of") and of the Nifty 500 close
        out["dataDates"]["prism"] = max((z.get("prism_at") for z in fr.pz if isinstance(z.get("prism_at"), str)), default=None)
        out["dataDates"]["nifty500"] = fr.nifty500_day
        out["dataDates"]["trend"] = fr.trend_day        # task #659, fault 8: the page shows it beside the price date when it is older
    if preset.needs_index or preset.group == AR_GROUP:
        out["nifty500_6m"] = fr.nifty500_6m
        out["nifty500Day"] = fr.nifty500_day
        if fr.nifty500_late:
            out["nifty500Late"] = True                  # task #659, fault 8: the index's close of the list's day is not out yet
    if preset.needs_index and fr.nifty500_6m is None:
        out["waiting"] = WORDS["waitingForIndex"]      # SPEC-all-rounders 7: the nightly job keeps the last list with its date; a list built now says why it is empty
    note = rank_order_note(preset)
    if note:
        out["rankScoreNote"] = note
    notes = view_notes(fr, rules)
    if preset.id == "rating-upgrades":
        notes = notes + [f"The Prism history on file covers {fr.history_days} day{'' if fr.history_days == 1 else 's'}, so changes are measured over that span, up to 30 days." if fr.history_days < 30
                         else "Changes are measured over the last 30 days."]
        both = sum(1 for z in fr.pz if z.get("prism_rise_30d") is not None)
        moved = sum(1 for z in fr.pz if z.get("prism_rise_30d"))
        notes = notes + ["No company has an earlier score of the same scoring version to compare with yet." if not both else
                         f"{both:,} {'company has' if both == 1 else 'companies have'} an earlier score of the same scoring version to compare with; "
                         f"{moved:,} of them {'has' if moved == 1 else 'have'} a different score now."]
    if notes:
        out["notes"] = notes
    if preset.top10:
        out["listText"] = f"{len(idx)} pass · The top {preset.limit} first"     # the top ten, then every other company that passes: paged like every screen
        out["topCount"] = min(preset.limit, len(listed))
    out["pageSize"] = PAGE                                                       # the API serves ?offset=25, 50 ... from exportRows
    out["cardText"] = render_card(preset, sum(1 for i in range(n) if fr.t.cap[i] == preset.prism_filters.get("cap") and fr.pz[i].get("prism_status") == "RATED") or None) if "{n}" in preset.card_text else preset.card_text
    out["ratedCount"] = sum(1 for i in idx if fr.has_prism(i))
    if preset.id == "fno-both-positive":
        out["of"] = {"label": "F&O stocks", "n": sum(1 for i in range(n) if fr.t.cols["fno"][i] == 1.0)}
    if preset.id in ("highest-rated-small", "highest-rated-micro"):
        sz = preset.prism_filters.get("cap")
        out["of"] = {"label": f"rated {sz.lower()} caps", "n": sum(1 for i in range(n) if fr.t.cap[i] == sz and fr.pz[i].get("prism_status") == "RATED")}
    if not idx:
        out["closestMisses"] = closest_misses(fr, rules)
        out["emptyText"] = out["waiting"] if out.get("waiting") else "No company meets every rule today."
    out["exportRows"] = rows[:EXPORT_MAX] if preset.top10 else [_row(fr, preset, i, pos) for pos, i in enumerate(listed[:EXPORT_MAX], 1)]
    if not preset.top10 and len(listed) > EXPORT_MAX:
        out["notes"] = out.get("notes", []) + [f"The first {EXPORT_MAX} of {len(listed)} companies are available to page through and export."]
    return out


def ensure_setups(fr: Frame) -> None:
    """Task #243 (pack v4): the Sectors screens and the Tailwinds column read which companies are on tonight's Setups and Chart patterns lists (Advanced). Worked out
    once per frame from the same lists the page shows, so a screen served from a cold cache gives the nightly answer."""
    if getattr(fr, "setups_marked", False):
        return
    fr.setups_marked = True
    from . import sectorread
    from .registry import ADVANCED
    lists: Dict[str, List[str]] = {}
    today: Dict[str, set] = {}
    for p in ADVANCED:
        if p.group not in SETUP_GROUPS or p.kind not in ("rules", "pattern"):
            continue
        try:
            body = run(fr, p, [NO_CHIPS])
        except Exception:
            continue
        lists[p.name] = [r["symbol"] for r in body.get("exportRows") or body.get("rows") or []]
        for sym in lists[p.name]:
            today.setdefault(sym, set()).add(p.id)
    fr.setup_today = today          # task #659: tonight's Setups and Chart patterns lists of each company (the All-rounders' 5 sessions start here)
    sectorread.mark_setups(fr, lists)


SETUP_ORDER: Dict[str, int] = {}


def ar_setups(fr: Frame, sym: str) -> List[str]:
    """SPEC-all-rounders 3: the names of the Setups and Chart patterns lists the company was on today or in any of the 4 sessions before (registry order).
    Today's from this frame's own lists, the 4 sessions before from the stored daily lists (fr.setup_hist, read by build_frame)."""
    from .registry import ADVANCED, BY_ID
    if not SETUP_ORDER:
        SETUP_ORDER.update({p.id: n for n, p in enumerate(ADVANCED) if p.group in SETUP_GROUPS})
    ids = set((getattr(fr, "setup_today", None) or {}).get(sym) or ()) | set((fr.setup_hist or {}).get(sym) or ())
    return [BY_ID[x].name for x in sorted((x for x in ids if x in SETUP_ORDER), key=SETUP_ORDER.get)]


def actively_traded(fr: Frame, i: int) -> bool:
    """SPEC-all-rounders C3, C4, C5: a full year of daily closes (252 or more), a latest close of Rs 30 or more, Rs 1.5 Cr traded a day over 20 sessions."""
    n, c, tv = fr.get(i, "closes_n"), fr.get(i, "close_c"), fr.get(i, "tv20_cr")
    return n is not None and c is not None and tv is not None and n >= 252 and c >= 30 and tv >= 1.5


def ensure_strong(fr: Frame) -> None:
    """Task #659 (RULE-CHANGES 3, SPEC-all-rounders screen 4): the companies on the Strong results, sound rating list today, worked out once per frame
    from that list itself, so "strong results" means the same on every screen that reads it."""
    if getattr(fr, "strong_today", None) is not None:
        return
    from .registry import BY_ID
    fr.strong_today = set()
    try:
        body = run(fr, BY_ID["strong-results"], [NO_CHIPS])
        fr.strong_today = {r["symbol"] for r in body.get("exportRows") or body.get("rows") or []}
    except Exception:
        fr.strong_today = set()


def ar_members(fr: Frame, active: Sequence[str]) -> Dict[str, List[int]]:
    """symbol -> the All-rounders screens (1 to 4) it is on today, with the same chips (Include provisional or not). Worked out once per chip set."""
    from .registry import BY_ID
    cache = fr.__dict__.setdefault("_ar_on", {})
    key = chip_key(active)
    if key in cache:
        return cache[key]
    ensure_setups(fr)
    ensure_strong(fr)
    on: Dict[str, List[int]] = {}
    for n, pid in enumerate(AR_IDS, 1):
        p = BY_ID[pid]
        rules = build_rules(fr, Config(p, [c for c in active if c in {x.id for x in p.chips}]))
        for i in range(fr.t.n):
            if all(r.ok[i] for r in rules) and not fr.market.not_traded(fr.symbols[i]):
                on.setdefault(fr.symbols[i], []).append(n)
    cache[key] = on
    return on


def _int_words(v: Any) -> str:
    return "" if v is None else f"{v:.0f}"


def ar_row(fr: Frame, preset: Preset, i: int, row: dict) -> None:
    """The All-rounders row (SPEC-all-rounders 4): Fundamentals as a number to sort on (the first figure of its line) and its two lines in the pack's words,
    the Setups and Chart patterns lists of the last 5 sessions, the screens it is on today, and the NSE industry."""
    m = preset.meta or {}
    num = m.get("number")
    first = {1: "prism_quality", 2: "prism_fundamental", 3: "prism_risk", 4: "prism_fundamental"}.get(num or 0)
    row["ar_fund"] = _fmt(fr.get(i, first), "num1") if first else None
    fc = m.get("fundamentalsColumn") or {}
    line1 = str(fc.get("line1") or "")
    for k in ("prism_quality", "prism_fundamental", "prism_valuation", "prism_risk"):
        line1 = line1.replace("{" + k + "}", _int_words(fr.get(i, k)))
    line2 = str(fc.get("line2") or "")
    if num == 3:            # "Debt to equity 0.00 | Debt to equity not used (financial)": the first for most companies, the second for a financial one
        nonfin, _, fin = line2.partition(" | ")
        de = fr.get(i, "debt_to_equity")
        line2 = fin if fr.pz[i].get("cls_sector") == FINANCIAL else (nonfin.replace("{debt_to_equity:0.00}", f"{de:.2f}") if de is not None else "")
    row["ar_fund_lines"] = [line1, line2]
    row["ar_setups"] = ar_setups(fr, fr.symbols[i])
    on = ar_members(fr, getattr(fr, "_ar_active", []) or []).get(fr.symbols[i], [])
    row["ar_on"] = list(on)
    row["ar_on_n"] = len(on)
    row["ar_on_lines"] = [WORDS["onHowManyColumn"]["line1"].replace("{n}", str(len(on))),
                          ("Screens " + " · ".join(str(n) for n in on)) if on else ""]
    row["cls_industry"] = fr.pz[i].get("cls_industry")


def run_pattern(fr: Frame, preset: Preset, cfg: Config, active: Sequence[str]) -> dict:
    """A Chart patterns screen: the companies the nightly scan found for this pattern, with every figure the engine worded, the four the screen shows as
    numbered columns, the status, How clean, and the drawing the chart panel places. Ordered by how cleanly the chart meets the pattern (engine 2, task #325),
    then the larger market cap. The page never sees a rule or the quality number itself."""
    from . import patterns as P
    run = fr.patterns or {}
    hits = (run.get("scans") or {}).get(preset.spec) or {}
    n = fr.t.n
    # Task #394 (developer file 37): the list's day is the close the scans ran on (F3); a company whose candles end before it is left off (F4), and so
    # is a company with no trade in the last five sessions (F8)
    run_day = str(run.get("as_of") or fr.as_of.isoformat())[:10]
    held_day = (run.get("heldAsOf") or {}).get(preset.spec)       # task #659, fault 4: the last good list, kept because tonight's read failed
    if held_day:
        run_day = str(held_day)[:10]
    found = [i for i in range(n) if fr.symbols[i] in hits and fr.has_prism(i)]
    if preset.spec == "tight_range":        # task #659 (RULE-CHANGES 9): a tight range counts only in a long-term uptrend (Uptrend or Strong uptrend)
        found = [i for i in found if fr.get(i, "lt_up") == 1.0]
    stale = [i for i in found if str(hits[fr.symbols[i]].get("last") or run_day)[:10] != run_day]
    in_scope = traded(fr, [i for i in found if i not in set(stale)])
    mcap = lambda i: fr.get(i, "market_cap") or 0   # noqa: E731
    in_scope.sort(key=lambda i: (-(hits[fr.symbols[i]].get("q") or 0), -mcap(i)))
    labels = P.FACT_LABELS[preset.spec]
    rows = []
    for pos, i in enumerate(in_scope, 1):
        row = _row(fr, preset, i, pos)
        h = hits[fr.symbols[i]]
        row["facts"], row["draw"], row["new"] = h.get("facts") or [], h.get("draw") or {}, bool(h.get("new"))
        if h.get("close") is not None and h.get("last"):        # F3, F5: the row's price and day change are the close the figures are worked out from
            listday.row_price(row, listday.DayClose(day=h["last"], close=h["close"], prev=h.get("prev"), prev_day=h.get("prevDay")), run_day)
            row["factsAsOf"] = h["last"]
        nums = h.get("nums") or {}
        by = {lab: val for lab, val in row["facts"]}
        for j, lab in enumerate(labels, 1):
            if lab:
                row[f"pf{j}"] = nums.get(lab, by.get(lab)) if lab in nums else by.get(lab)
        row["pf_status"], row["pf_clean"] = h.get("status"), h.get("clean")
        rows.append(row)
    out = _base(fr, preset, cfg, active, len(rows), rows[:preset.limit])
    if run:
        out["asOf"] = run_day                   # the list is dated by the session whose closes it was built on
        if rows and all(r.get("factsAsOf") == run_day for r in rows):
            out["factsAsOf"] = run_day          # one day for every row: "What the chart shows · 23 Nov close"
    if stale:
        out["staleCount"] = len(stale)
    if len(found) - len(stale) > len(in_scope):
        out["notTradedCount"] = len(found) - len(stale) - len(in_scope)
    out["pageSize"] = PAGE
    out["exportRows"] = rows[:EXPORT_MAX]
    out["newToday"] = sum(1 for r in rows if r["new"])
    out["leftOutCount"] = len([1 for s, _ in (run.get("left_out") or []) if s in {x for x in fr.symbols}])      # a count: the companies are in the server log, not sent to the browser
    out["cardText"] = preset.card_text
    if held_day:
        d = date.fromisoformat(run_day)
        out["heldNote"] = (f"Kept from the {d.day} {d.strftime('%b')} close: the three-year prices this list reads could not be read at the last run. "
                           "It is worked out again at the next run.")
        out["notes"] = out.get("notes", []) + [out["heldNote"]]
    if not run:
        out["emptyText"] = "The nightly chart-pattern run has not been made yet. Check back after the next evening update."
    elif not rows:
        out["emptyText"] = "No company shows this pattern at the latest close."
    return out


def leaders_of(fr: Frame, idx: Sequence[int], r3: Optional[float], rank: Optional[Sequence[Tuple[str, str]]] = None) -> List[int]:
    """A sector's leaders: market cap Rs 1,000 Cr or more, within 15% of the 52-week high, 3-month return above the sector's median; rated companies first."""
    pick = []
    for i in traded(fr, idx):
        mc, below, ret3 = fr.get(i, "market_cap"), fr.get(i, "pct_from_high"), fr.get(i, "ret_3m")
        if mc is None or mc < LEADER_FLOOR or below is None or below > themes.NEAR_HIGH or ret3 is None or r3 is None or ret3 <= r3:
            continue
        pick.append(i)
    pick.sort(key=sort_key(fr, rank or (("has_prism", "desc"), ("prism_final", "desc"))))
    return pick[:LEADERS]


def run_themes(fr: Frame, preset: Preset, cfg: Config, active: Sequence[str]) -> dict:
    ev = fr.theme_eval
    cards: List[dict] = []
    rows: List[dict] = []
    in_play_n = 0
    if ev is not None:
        market = ev.market

        def card(ind: str, state: str, leaders: List[int], reason: Optional[str] = None) -> dict:
            v = ev.industries[ind]
            return {"industry": ind, "state": state, "breadth": v["b50"], "r3": v["r3"], "rs3": v["rs3"], "members": v["members"], "small": v["small"],
                    "leaders": [fr.symbols[i] for i in leaders], "marketBreadth": market.b50, "reason": reason}

        names = sorted((k for k, v in ev.industries.items() if v["state"] == "in_play" and (cfg.small_groups or not v["small"])),
                       key=lambda k: -(ev.industries[k]["rs3"] or 0))
        for ind in names:
            v = ev.industries[ind]
            lead = leaders_of(fr, v["idx"], v["r3"], cfg.rank if preset.rank_score else None)
            cards.append(card(ind, "in_play", lead))
            for i in lead:
                r = _row(fr, preset, i, len(rows) + 1)
                r["sector"] = ind
                r["state"] = "in_play"
                rows.append(r)
        in_play_n = len(names)
        for state in ("emerging", "fading"):
            for ind, v in sorted(ev.industries.items()):
                if v["state"] == state and (cfg.small_groups or not v["small"]):
                    cards.append(card(ind, state, []))
        for ind in ev.closest:
            cards.append(card(ind, "closest", [], themes.why_not(ev.industries[ind], market)))
    out = _base(fr, preset, cfg, active, in_play_n, rows)
    if in_play_n:
        out["listText"] = f"{in_play_n} {'industry' if in_play_n == 1 else 'industries'} · {len(rows)} {'company' if len(rows) == 1 else 'companies'}"   # the count is industries, not companies
    out["themes"] = cards
    out["market"] = None if ev is None else {"breadth": ev.market.b50, "r3": ev.market.r3, "members": ev.market.members}
    out["closestTitle"] = "Closest to qualifying"
    out["exportRows"] = list(rows)
    return out


def how_it_works(preset: Preset) -> List[str]:
    return list(preset.how_it_works)
