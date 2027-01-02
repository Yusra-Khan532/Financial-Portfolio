"""Task #655: the red-flag engine. Pure: it takes a Universe (every fund's stored figures, read by job.py) and the threshold table, and returns each
fund's flags. Nothing here reads the database or the network, and nothing here touches the Mutual Fund Score.

The rulebook's common rules, as applied here:
  * same SEBI category: every comparison is within the fund's sub-category (mf.classify), among active funds' direct-plan growth options;
  * direct-plan growth: a fund's NAV, return and expense figures are its direct-plan growth option's (the regular plan where it has no direct one);
  * full window or nothing: a rule runs only when every month-end of its window is on file; a fund too young for a rule gets "Not enough history";
    funds under 1 year old get only the AUM, cost, portfolio and AMC flags, plus the New fund Watch (G1);
  * persistence: a return or risk flag (Rule.persistent) is Red only when its Red test held at 2 of the last 3 month-end checks; else Amber at most;
  * category size: a percentile rule needs 8 funds in the category; a median needs 3;
  * return and risk rules are read at the latest complete month-end (the screener's ruler), and are re-read every night;
  * de-duplication: rules of one group (outflow A3/A4/A5, rank P1/P6, risk-adjusted R4/R5, closet R10/E9, credit D1/D6) count once, at the worst level;
  * Critical: the rulebook's list (catalog.CRITICAL_AT_RED) at Red is marked critical and sorts first; then Red, Amber, Watch, in the document's order.
The words describe the fund's own figure; they never show a threshold, and never say buy, sell, hold, switch or exit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import calc as C, caplist
from .catalog import BY_ID, CRITICAL_AT_RED, LEVEL_RANK, ORDER, RULES
from .config import Thresholds

PASSIVE_KEYS = {"index-funds", "index-debt", "etf", "etf-debt", "gold-etf", "silver-etf"}
DEBT_PASSIVE = {"index-debt", "etf-debt"}
MIX_KIND = "mix_amfi"                       # mf_flag_history: the size split by AMFI's list ("mix", recorded 12-27 Dec 2026 by live market cap, is not read)
ETF_KEYS = {"etf", "etf-debt", "gold-etf", "silver-etf"}
LIQUID_KEYS = {"overnight", "liquid", "money-market"}
D12_SKIP = {"gilt", "gilt-10y", "long-duration", "dynamic-bond"}
NOT_DIVERSIFIED = {"focused", "sectoral-thematic"}
H2_KEYS = {"aggressive-hybrid", "arbitrage", "equity-savings", "balanced-advantage"}
SOLUTION_KEYS = {"retirement", "childrens"}
LOAD_SET_BY_SEBI = {"elss", "life-cycle"}    # ELSS: a lock-in, not a load; Life Cycle Funds: 3% / 2% / 1% in years 1-3, set by SEBI (26 Feb 2026, Annexure B)
PX_WINDOWS = (("PX3M", 3), ("PX6M", 6), ("PX1Y", 12), ("PX3Y", 36), ("PX5Y", 60))
WINDOW_WORDS = {3: "the last 3 months", 6: "the last 6 months", 12: "the last year", 36: "the last 3 years", 60: "the last 5 years"}
HISTORY_WORDS = {3: "3 months", 6: "6 months", 12: "1 year", 36: "3 years", 60: "5 years"}


@dataclass
class Fund:
    fkey: str
    code: int
    name: str
    amc: str
    ckey: str
    tab: str
    scheme_type: str = "Open"
    launch: Optional[date] = None
    by_month: Dict[int, float] = field(default_factory=dict)     # month key -> month-end NAV (direct-plan growth)
    nav: Optional[float] = None
    prev_nav: Optional[float] = None
    nav_date: Optional[date] = None
    ter_direct: Optional[float] = None
    ter_regular: Optional[float] = None
    ter_date: Optional[date] = None
    exit_pct: Optional[float] = None
    exit_days: Optional[int] = None
    aum_m: Dict[int, float] = field(default_factory=dict)        # month key -> month-end AUM, ₹ crore (mf_aum_month)
    aum_now: Optional[float] = None                               # ₹ crore, when mf_aum_month has nothing recent
    aum_now_mk: Optional[int] = None
    ports: List[dict] = field(default_factory=list)              # newest first: {"mk", "as_of", "holdings": [[name, isin, sector, class, pct, ...]]}
    benchmark: Optional[str] = None
    managers: List[str] = field(default_factory=list)
    etf_traded: Optional[float] = None                            # ₹ a day, 20-session average on NSE
    etf_traded_date: Optional[date] = None                        # the last session that average covers
    managers_date: Optional[date] = None                          # the date of the disclosure that names the managers
    exit_date: Optional[date] = None                              # the date of the disclosure that gives the exit load
    isins: Tuple[str, ...] = ()

    @property
    def passive(self) -> bool:
        return self.ckey in PASSIVE_KEYS

    @property
    def aclass(self) -> str:
        if self.ckey in PASSIVE_KEYS:
            return "passive"
        if self.ckey in LIQUID_KEYS:
            return "liquid"
        if self.ckey.startswith("fof-"):
            return "fof"
        if self.tab == "solution":
            eq = split(self.ports[0]["holdings"])["e"] if self.ports else None
            return "equity" if eq is not None and eq >= 65 else "hybrid"
        return self.tab if self.tab in ("equity", "hybrid", "debt") else "other"

    def classes(self) -> List[str]:
        """The threshold table's asset classes for this fund, most specific first (the sub-category key, then the asset class, then active / passive)."""
        out = [self.ckey, self.aclass]
        if self.aclass == "liquid" or self.ckey in DEBT_PASSIVE:
            out.append("debt")
        if self.tab == "solution":
            out.append("solution")
        out.append("passive" if self.passive else "active")
        return out


@dataclass
class Universe:
    funds: Dict[str, Fund]
    T: Thresholds
    run: date
    anchor: int                                                   # month key of the latest complete month-end
    cap_lists: caplist.Lists = field(default_factory=list)        # AMFI's half-yearly large / mid / small lists, newest first (caplist.py)
    loss: Dict[str, bool] = field(default_factory=dict)           # ISIN -> a net loss over the last 12 months
    prism: Dict[str, float] = field(default_factory=dict)         # ISIN -> FinLit Prism score (0-100)
    isin_fkey: Dict[str, str] = field(default_factory=dict)       # a scheme ISIN -> its family (FoF look-through)
    history: Dict[str, Dict[str, List[Tuple[date, Any]]]] = field(default_factory=dict)   # fkey -> kind -> [(day, value)] oldest first
    _stats: Dict[int, dict] = field(default_factory=dict)
    _med: Dict[Tuple[str, int, str], Optional[float]] = field(default_factory=dict)
    _lv: Dict[Tuple[str, int], dict] = field(default_factory=dict)


@dataclass
class Hit:
    id: str
    level: str
    value: Optional[float]
    date: Optional[str]
    sentence: str
    also: List[str] = field(default_factory=list)

    def out(self) -> dict:
        r = BY_ID[self.id]
        return {"id": self.id, "title": r.title, "section": r.section, "level": self.level, "critical": self.level == "red" and self.id in CRITICAL_AT_RED,
                "value": None if self.value is None else round(float(self.value), 2), "dataDate": self.date, "sentence": self.sentence,
                **({"alsoCounts": self.also} if self.also else {})}


# ================================================================================================ small helpers

def split(holdings: Sequence[Sequence[Any]]) -> Dict[str, float]:
    s = {"e": 0.0, "d": 0.0, "c": 0.0, "o": 0.0}
    for h in holdings:
        s[h[3] if h[3] in s else "o"] += float(h[4] or 0.0)
    return s


def weights(holdings: Sequence[Sequence[Any]], cls: Optional[str] = None) -> Dict[str, float]:
    """{ISIN (or name when no ISIN): % of NAV} of the portfolio's holdings, cash left out; only one class when given."""
    out: Dict[str, float] = {}
    for h in holdings:
        if h[3] == "c" or (cls and h[3] != cls):
            continue
        k = h[1] or ("name:" + str(h[0]).strip().lower())
        out[k] = out.get(k, 0.0) + float(h[4] or 0.0)
    return out


def level_of(x: Optional[float], T: Thresholds, flag: str, param: str, classes: Sequence[str], *, below: bool, levels=("red", "amber", "watch")) -> Optional[str]:
    """The worst level whose trigger x passes ("below": x < trigger; else x > trigger)."""
    if x is None:
        return None
    for lv in levels:
        t = T.get(flag, lv, param, classes)
        if t is not None and ((x < t) if below else (x > t)):
            return lv
    return None


def age_years(f: Fund, run: date) -> Optional[float]:
    first = f.launch
    if first is None and f.by_month:
        first = C.month_last(min(f.by_month))
    return (run - first).days / 365.25 if first else None


def port_label(p: dict) -> str:
    return C.mk_label(p["mk"])


# ================================================================================================ category figures at one month-end

def stats_at(U: Universe, a: int) -> dict:
    """Every active fund's NAV figures at month-end a, and each category's lists (for percentiles and medians)."""
    if a in U._stats:
        return U._stats[a]
    rf = U.T.get("RF", "param", "rate") or 0.0
    per: Dict[str, dict] = {}
    cat: Dict[str, Dict[str, List[float]]] = {}
    for f in U.funds.values():
        by = f.by_month
        if a not in by:
            continue
        r36 = C.monthly(by, a, 36)
        x = {"r1": C.ret(by, a, 1), "r3": C.ret(by, a, 3), "r6": C.ret(by, a, 6), "r12": C.ret(by, a, 12), "r36": C.ret(by, a, 36), "r60": C.ret(by, a, 60),
             "vol12": C.vol(C.monthly(by, a, 12)), "vol36": C.vol(r36), "sharpe": C.sharpe(r36, rf), "sortino": C.sortino(r36, rf)}
        per[f.fkey] = x
        c = cat.setdefault(f.ckey, {})          # index funds and ETFs have sub-categories of their own, so active and passive never mix
        for k, v in x.items():
            if v is not None:
                c.setdefault(k, []).append(v)
    out = {"per": per, "cat": cat}
    U._stats[a] = out
    return out


def pct_in_cat(U: Universe, f: Fund, a: int, key: str) -> Optional[float]:
    S = stats_at(U, a)
    x = (S["per"].get(f.fkey) or {}).get(key)
    xs = S["cat"].get(f.ckey, {}).get(key, [])
    need = U.T.get("COMMON", "param", "min_peers_pct") or 8
    if x is None or len(xs) < need:
        return None
    return C.percentile(x, xs)


def med_in_cat(U: Universe, ckey: str, a: int, key: str) -> Optional[float]:
    k = (ckey, a, key)
    if k not in U._med:
        xs = stats_at(U, a)["cat"].get(ckey, {}).get(key, [])
        need = U.T.get("COMMON", "param", "min_peers_median") or 3
        U._med[k] = C.median(xs) if len(xs) >= need else None
    return U._med[k]


# ================================================================================================ NAV rules at one month-end (for persistence)

def nav_levels(U: Universe, f: Fund, a: int) -> Dict[str, Tuple[str, float, str]]:
    """{rule: (level, value, sentence)} of the NAV-based rules at month-end a."""
    T, cl, out = U.T, f.classes(), {}
    S = stats_at(U, a)
    me = S["per"].get(f.fkey)
    if not me:
        return out
    when = C.mk_label(a)
    # the excess-return table: debt against the category median (equity and hybrid need the benchmark TRI, which FinLit does not store)
    if f.aclass == "debt" and not f.passive:
        for rid, n in PX_WINDOWS:
            k = {3: "r3", 6: "r6", 12: "r12", 36: "r36", 60: "r60"}[n]
            m = med_in_cat(U, f.ckey, a, k)
            if me.get(k) is None or m is None:
                continue
            gap = me[k] - m
            lv = level_of(gap, T, rid, "excess_below", cl, below=True)
            if lv:
                per = " a year" if n > 12 else ""
                out[rid] = (lv, gap, f"Trailed its category median by {C.pp(gap)}{per} over {WINDOW_WORDS[n]} (to {when}).")
    if f.aclass == "liquid":
        worst = None
        for k, mult, words in (("r1", 12, "1 month"), ("r3", 4, "3 months")):
            m = med_in_cat(U, f.ckey, a, k)
            if me.get(k) is None or m is None:
                continue
            gap = (me[k] - m) * mult
            if worst is None or gap < worst[0]:
                worst = (gap, words)
        if worst:
            lv = level_of(worst[0], T, "PXY", "gap_below", cl, below=True)
            if lv:
                out["PXY"] = (lv, worst[0], f"Its annualised yield over the last {worst[1]} (to {when}) was {C.pp(worst[0])} below its category median.")
    if not f.passive:
        p1, p3 = pct_in_cat(U, f, a, "r12"), pct_in_cat(U, f, a, "r36")
        if p3 is not None:
            red, amb = T.get("P1", "red", "pct_below", cl), T.get("P1", "amber", "pct_below", cl)
            if red is not None and p3 < red:
                out["P1"] = ("red", p3, f"Ranked in the bottom tenth of its category over 3 years (to {when}).")
            elif amb is not None and p1 is not None and p3 < amb and p1 < amb:
                out["P1"] = ("amber", p3, f"Ranked in the bottom quarter of its category over both 1 and 3 years (to {when}).")
        months = int(T.get("P7", "param", "months", cl) or 6)
        before = pct_in_cat(U, f, a - months, "r12")
        if p1 is not None and before is not None:
            drop = before - p1
            lv = None
            for l in ("red", "amber"):
                t = T.get("P7", l, "drop_at_least", cl)
                if t is not None and drop >= t:
                    lv = l
                    break
            if lv:
                out["P7"] = (lv, drop, f"Its 1-year rank in its category fell {drop:.0f} points in {months} months (to {when}).")
        for rid, key, words in (("R4", "sharpe", "Sharpe ratio"), ("R5", "sortino", "Sortino ratio")):
            if rid == "R5" and f.aclass not in ("equity", "hybrid"):
                continue
            if f.aclass == "liquid":                      # their return over the T-bill is a few hundredths of a point: a fixed 6% in its place decides
                continue                                   # the answer, not the fund (14 of 16 overnight funds were Red on it). PXY and P1 read them
            p = pct_in_cat(U, f, a, key)
            v = me.get(key)
            neg = rid == "R4" and v is not None and v < 0
            lv = "red" if neg else level_of(p, T, rid, "pct_below", cl, below=True, levels=("red", "amber"))
            if lv:
                txt = (f"Its 3-year {words} was below zero ({v:.2f}, to {when})." if neg else
                       f"Its return for the risk taken ({words}, 3 years to {when}) was among the {'lowest tenth' if lv == 'red' else 'lowest quarter'} in its category.")
                out[rid] = (lv, v if neg else p, txt)
    m = med_in_cat(U, f.ckey, a, "vol36")
    if me.get("vol36") and m:
        ratio = me["vol36"] / m
        lv = level_of(ratio, T, "R1", "ratio_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out["R1"] = (lv, ratio, f"Its returns swung {ratio:.2f} times as much as its category median over 3 years (to {when}).")
    if me.get("vol12") and me.get("vol36"):
        ratio = me["vol12"] / me["vol36"]
        lv = level_of(ratio, T, "R2", "ratio_above", cl, below=False, levels=("amber", "watch"))
        if lv:
            out["R2"] = (lv, ratio, f"Its returns swung {ratio:.2f} times as much over the last year as over 3 years (to {when}).")
    if f.ckey == "arbitrage" and me.get("r12") is not None:
        m = med_in_cat(U, "liquid", a, "r12")
        if m is not None:
            gap = me["r12"] - m
            lv = level_of(gap, T, "H4", "gap_below", cl, below=True, levels=("red", "amber"))
            if lv:
                out["H4"] = (lv, gap, f"Its 1-year return (to {when}) trailed the liquid fund category median by {C.pp(gap)}.")
    return out


def levels_at(U: Universe, f: Fund, a: int) -> Dict[str, Tuple[str, float, str]]:
    """nav_levels, worked out once per fund and month-end (the persistence check and the back-test read the same month-ends again)."""
    k = (f.fkey, a)
    if k not in U._lv:
        U._lv[k] = nav_levels(U, f, a)
    return U._lv[k]


def shown(U: Universe, f: Fund, hits: List[Hit]) -> List[Hit]:
    """The levels as FinLit shows them (owner, 27 Dec 2026: Red is for serious problems only). The rulebook's triggers decide the level first; then, by the
    table's settings, a rule with `red_shows_as_amber` is Amber at most, and one with `one_level_softer` shows its Red as Amber and its Amber not at all.
    Then (owner, 2 Jan 2027) a rule with `shows_as_watch` shows what is left of its Red or Amber as Watch: the line stays in the answer, at the lowest level."""
    cl, out = f.classes(), []
    for h in hits:
        softer = U.T.get(h.id, "param", "one_level_softer", cl)
        if softer and h.level == "amber":
            continue
        if h.level == "red" and (softer or U.T.get(h.id, "param", "red_shows_as_amber", cl)):
            h.level = "amber"
        if h.level in ("red", "amber") and U.T.get(h.id, "param", "shows_as_watch", cl):
            h.level = "watch"
        out.append(h)
    return out


def nav_hits_at(U: Universe, f: Fund, a: int) -> Dict[str, Hit]:
    """The NAV rules at month-end a, with the persistence filter: Red only when Red held at 2 of the last 3 month-end checks."""
    now = levels_at(U, f, a)
    of = int(U.T.get("COMMON", "param", "persist_of") or 3)
    need = int(U.T.get("COMMON", "param", "persist_need") or 2)
    past = [levels_at(U, f, a - i) for i in range(1, of)] if any(v[0] == "red" for v in now.values()) else []
    out = {}
    for rid, (lv, val, txt) in now.items():
        if lv == "red" and BY_ID[rid].persistent:
            held = 1 + sum(1 for p in past if p.get(rid, ("",))[0] == "red")
            if held < need:
                lv = "amber"
        out[rid] = Hit(rid, lv, val, C.month_last(a).isoformat(), txt)
    return {h.id: h for h in shown(U, f, list(out.values()))}


def nav_hits(U: Universe, f: Fund) -> Dict[str, Hit]:
    """The NAV rules at the latest complete month-end."""
    return nav_hits_at(U, f, U.anchor)


# ================================================================================================ everything else (latest data)

def _aum(f: Fund) -> Tuple[Optional[float], Optional[int]]:
    if f.aum_m:
        mk = max(f.aum_m)
        return f.aum_m[mk], mk
    return f.aum_now, f.aum_now_mk


def flow(f: Fund, mk: int, n: int) -> Optional[float]:
    return C.net_flow(f.aum_m.get(mk - n), f.aum_m.get(mk), C.ret(f.by_month, mk, n))


def aum_hits(U: Universe, f: Fund, quarterly: Dict[str, List[Optional[float]]]) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    aum, mk = _aum(f)
    if aum is None or mk is None:
        return out
    when, d = C.mk_label(mk), C.month_last(mk).isoformat()
    lv = level_of(aum, T, "A1", "aum_cr_below", cl, below=True, levels=("red", "amber"))
    if lv:
        out.append(Hit("A1", lv, aum, d, f"Its assets were {C.inr_crore(aum)} at the end of {when}."))
    a2cl = ["small-cap", *cl] if f.ckey == "sectoral-thematic" and "micro" in f.name.lower() else cl
    lv = level_of(aum, T, "A2", "aum_cr_above", a2cl, below=False, levels=("red", "amber"))
    if lv:
        out.append(Hit("A2", lv, aum, d, f"Its assets were {C.inr_crore(aum)} at the end of {when}, large for its segment."))
    if not f.aum_m:
        return out
    for rid, n, words in (("A3", 3, "the last 3 months"), ("A4", 6, "the last 6 months"), ("A5", 12, "the last year")):
        x = flow(f, mk, n)
        lv = level_of(x, T, rid, "flow_pct_below", cl, below=True, levels=("red", "amber"))
        if lv:
            out.append(Hit(rid, lv, x, d, f"Investors took out a net {abs(x):.1f}% of its assets over {words} (to {when}), after taking out market moves."))
    a0 = f.aum_m.get(mk - 6)
    if a0:
        chg = (aum / a0 - 1) * 100
        if level_of(chg, T, "A6", "aum_pct_below", cl, below=True, levels=("watch",)):
            out.append(Hit("A6", "watch", chg, d, f"Its assets fell {abs(chg):.1f}% over the last 6 months (to {when}), market moves included."))
    if not f.passive:
        q = quarterly.get(f.fkey) or []
        bottom = T.get("A7", "param", "bottom_pct", cl)
        run = 0
        for p in q:                                   # newest quarter first
            if p is None or bottom is None or p >= bottom:
                break
            run += 1
        for lv in ("red", "amber"):
            t = T.get("A7", lv, "quarters", cl)
            if t is not None and run >= t:
                out.append(Hit("A7", lv, run, d, f"Its net inflows were among the lowest in its category for the last {run} quarters (to {when})."))
                break
    if f.aclass == "equity" and not f.passive:
        x = flow(f, mk, 3)
        lv = level_of(x, T, "A9", "flow_pct_above", cl, below=False, levels=("amber", "watch"))
        if lv:
            out.append(Hit("A9", lv, x, d, f"Investors put in a net {x:.1f}% of its assets over the last 3 months (to {when})."))
    return out


def quarterly_flow_pcts(U: Universe) -> Dict[str, List[Optional[float]]]:
    """{fkey: [percentile of the quarter's net flow % within the category, newest quarter first]} for active funds (A7), quarters that end in
    Mar, Jun, Sep or Dec, up to the latest month-end AUM on file."""
    last = max((max(f.aum_m) for f in U.funds.values() if f.aum_m), default=None)
    if last is None:
        return {}
    q_end = last - ((last % 12) - 2) % 3                 # the latest month-end that closes a quarter (month index 2, 5, 8, 11)
    need = U.T.get("COMMON", "param", "min_peers_pct") or 8
    quarters = 8
    out: Dict[str, List[Optional[float]]] = {fk: [None] * quarters for fk, f in U.funds.items() if not f.passive and f.aum_m}
    for i in range(quarters):
        qe = q_end - 3 * i
        by_cat: Dict[str, Dict[str, float]] = {}
        for fk in out:
            x = flow(U.funds[fk], qe, 3)
            if x is not None:
                by_cat.setdefault(U.funds[fk].ckey, {})[fk] = x
        for d in by_cat.values():
            if len(d) < need:
                continue
            xs = list(d.values())
            for fk, x in d.items():
                out[fk][i] = C.percentile(x, xs)
    return out


def cost_hits(U: Universe, f: Fund, cat_ter: Dict[str, List[float]], index_ter: Dict[str, List[Tuple[str, float]]]) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    d = f.ter_date.isoformat() if f.ter_date else None
    if f.ter_direct is not None and not f.passive:
        xs = [x for x in cat_ter.get(f.ckey, [])]
        m = C.median(xs) if len(xs) >= (T.get("COMMON", "param", "min_peers_median") or 3) else None
        if m is not None:
            gap = f.ter_direct - m
            lv = level_of(gap, T, "C1", "gap_above", cl, below=False, levels=("red", "amber"))
            if lv:
                out.append(Hit("C1", lv, gap, d, f"Its direct-plan expense ratio was {C.pp(gap)} above its category median."))
    if f.ter_direct is not None and f.ter_regular is not None:
        gap = f.ter_regular - f.ter_direct
        lv = level_of(gap, T, "C5", "gap_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out.append(Hit("C5", lv, gap, d, f"The regular plan costs {C.pp(gap)} a year more than the direct plan."))
    if f.scheme_type == "Open" and f.ckey not in LOAD_SET_BY_SEBI and f.exit_pct:
        lv = None
        red = T.get("C6", "red", "load_above", cl)
        if red is not None and f.exit_pct > red:
            lv = "red"
        elif f.aclass == "equity":
            la, da = T.get("C6", "amber", "load_above", cl), T.get("C6", "amber", "days_above", cl)
            if (la is not None and f.exit_pct > la) or (da is not None and f.exit_days and f.exit_days > da):
                lv = "amber"
        elif f.aclass in ("debt", "liquid"):
            da = T.get("C6", "amber", "days_above", cl)
            if da is not None and f.exit_days and f.exit_days > da:
                lv = "amber"
        if lv:
            span = f" for up to {f.exit_days} days" if f.exit_days else ""
            out.append(Hit("C6", lv, f.exit_pct, f.exit_date.isoformat() if f.exit_date else d, f"An exit load of {f.exit_pct:g}% applies{span}."))
    if f.passive and f.ter_direct is not None and f.benchmark:
        peers = [t for k, t in index_ter.get(norm_bench(f.benchmark), []) if k != f.fkey]
        if len(peers) >= (T.get("COMMON", "param", "min_peers_median") or 3):
            gap = f.ter_direct - C.median(peers)
            lv = level_of(gap, T, "I4", "ter_gap_above", cl, below=False, levels=("red", "amber"))
            if lv:
                out.append(Hit("I4", lv, gap, d, f"Its expense ratio was {C.pp(gap)} above the median of funds tracking the same index."))
    return out


def norm_bench(s: str) -> str:
    s = (s or "").lower().replace("total return index", "").replace("tri", "").replace("&", "and")
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def is_reit(isin: Any) -> bool:
    """A REIT unit by its ISIN (INE + issuer + security type 25; an InvIT's is 23). SEBI counts REITs, not InvITs, as equity-related from 1 Jan 2026."""
    s = str(isin or "")
    return len(s) == 12 and s.startswith("INE") and s[7:9] == "25"


def reit_pct(holdings: Sequence[Sequence[Any]]) -> float:
    return sum(float(h[4] or 0.0) for h in holdings if h[3] != "e" and is_reit(h[1]))


def size_mixes(U: Universe, holdings: Sequence[Sequence[Any]], mk: int) -> List[Dict[str, float]]:
    """{large, mid, small, known, equity} of a month's portfolio, % of NAV, once per AMFI list it may be judged on (caplist.usable): one, two in the month
    a new list takes over, none when no list covers the month. "known" is the part whose company is on the list."""
    out = []
    for sizes in caplist.usable(U.cap_lists, mk):
        m = {"large": 0.0, "mid": 0.0, "small": 0.0, "known": 0.0, "equity": 0.0}
        for h in holdings:
            if h[3] != "e" and not is_reit(h[1]):
                continue
            pct = float(h[4] or 0.0)
            m["equity"] += pct
            size = sizes.get(h[1] or "")
            if size:
                m["known"] += pct
                m[size] += pct
        if m["equity"] > 0:
            out.append(m)
    return out


def size_test(U: Universe, f: Fund, holdings: Sequence[Sequence[Any]], mk: int) -> Optional[Tuple[str, float, str, float]]:
    """(level, %, which size, % not on the list) of the category's size minimums, or None. Red only when the fund is below the minimum even if every company
    missing from AMFI's list (listed since, or abroad) were of the size it lacks; with two lists in force, the milder answer stands."""
    cl = f.classes()
    cover = U.T.get("E1", "param", "min_known", cl) or 90
    within = U.T.get("E1", "amber", "within_pp", cl) or 0
    answers: List[Optional[Tuple[str, float, str, float]]] = []
    for m in size_mixes(U, holdings, mk):
        if m["known"] / m["equity"] * 100 < cover:
            continue
        rest, worst = m["equity"] - m["known"], None
        for key, label in (("large", "Large caps"), ("mid", "Mid caps"), ("small", "Small caps")):
            mn = U.T.get("E1", "param", "min_" + key, [f.ckey])
            if mn is None or m[key] >= mn + within:
                continue
            lv = "red" if m[key] + rest < mn else "amber"
            if worst is None or LEVEL_RANK[lv] < LEVEL_RANK[worst[0]]:
                worst = (lv, m[key], label, rest)
        answers.append(worst)
    if not answers or None in answers:
        return None
    return max((a for a in answers if a), key=lambda a: LEVEL_RANK[a[0]])


def share_of(holdings, test, cover) -> Tuple[Optional[float], float]:
    """(% of NAV in equity holdings that pass `test`, % of the equity weight whose answer is known)."""
    eq = tot = known = 0.0
    for h in holdings:
        if h[3] != "e":
            continue
        pct = float(h[4] or 0.0)
        eq += pct
        ans = test(h[1] or "")
        if ans is None:
            continue
        known += pct
        if ans:
            tot += pct
    return (tot if eq and known / eq * 100 >= cover else None), (known / eq * 100 if eq else 0.0)


def portfolio_hits(U: Universe, f: Fund, pairs: Dict[str, Tuple[float, str, bool]], copy: Dict[str, Tuple[float, str]], red_funds: set) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    if not f.ports:
        return out
    p = f.ports[0]
    hs = p["holdings"]
    when, d = port_label(p), p["as_of"]
    s = split(hs)
    if f.aclass == "equity" and not f.passive and f.tab == "equity":
        cover = T.get("E1", "param", "min_known", cl) or 90
        within = T.get("E1", "amber", "within_pp", cl) or 0
        worst = size_test(U, f, hs, p["mk"])
        mn, eq = T.get("E1", "param", "min_equity", [f.ckey]), s["e"] + reit_pct(hs)
        if mn is not None and eq < mn + within:
            lv = "red" if eq < mn else "amber"
            if worst is None or LEVEL_RANK[lv] < LEVEL_RANK[worst[0]]:
                worst = (lv, eq, "Equity", 0.0)
        if worst:
            lv, v, label, rest = worst
            words = "below what its SEBI category requires" if lv == "red" else "close to the least its SEBI category requires"
            verb = "was" if label == "Equity" else "were"
            unsized = f" A further {rest:.1f}% was in companies not on AMFI's latest size list." if rest >= 0.05 else ""
            out.append(Hit("E1", lv, v, d, f"{label} {verb} {v:.1f}% of the fund at the end of {when}, {words}.{unsized}"))
        mx = T.get("E1", "param", "max_stocks", [f.ckey])
        n_eq = sum(1 for h in hs if h[3] == "e")
        if mx is not None and n_eq > mx:
            out.append(Hit("E1", "red", n_eq, d, f"It held {n_eq} stocks at the end of {when}, more than its SEBI category allows."))
        eqw = weights(hs, "e")
        top = sorted(eqw.values(), reverse=True)
        if top:
            t10 = sum(top[:10])
            lv = level_of(t10, T, "E3", "top10_above", cl, below=False, levels=("red", "amber"))
            if lv:
                out.append(Hit("E3", lv, t10, d, f"Its 10 largest holdings were {t10:.1f}% of the fund at the end of {when}."))
            mx_w = top[0]
            lv = level_of(mx_w, T, "E4", "max_above", cl, below=False, levels=("red", "amber"))
            if lv:
                name = next((str(h[0]) for h in hs if h[3] == "e" and (h[1] or "name:" + str(h[0]).strip().lower()) == max(eqw, key=eqw.get)), "")
                out.append(Hit("E4", lv, mx_w, d, f"Its largest holding{', ' + name + ',' if name else ''} was {mx_w:.1f}% of the fund at the end of {when}."))
        if f.ckey not in NOT_DIVERSIFIED and n_eq:
            lv = level_of(n_eq, T, "E6", "count_below", cl, below=True, levels=("red", "amber"))
            if lv:
                out.append(Hit("E6", lv, n_eq, d, f"It held {n_eq} stocks at the end of {when}."))
            elif level_of(n_eq, T, "E6", "count_above", cl, below=False, levels=("watch",)):
                out.append(Hit("E6", "watch", n_eq, d, f"It held {n_eq} stocks at the end of {when}."))
        red_t, amb_t = T.get("E7", "red", "cash_above", cl), T.get("E7", "amber", "cash_above", cl)
        prev_cash = split(f.ports[1]["holdings"])["c"] if len(f.ports) > 1 and f.ports[1]["mk"] == p["mk"] - 1 and f.ports[1]["holdings"] else None
        if red_t is not None and s["c"] > red_t and prev_cash is not None and prev_cash > red_t:
            out.append(Hit("E7", "red", s["c"], d, f"Cash was {s['c']:.1f}% of the fund at the end of {when}, and {prev_cash:.1f}% a month before."))
        elif amb_t is not None and s["c"] > amb_t:
            out.append(Hit("E7", "amber", s["c"], d, f"Cash was {s['c']:.1f}% of the fund at the end of {when}."))
        if f.fkey in pairs:
            ov, other, special = pairs[f.fkey]
            lv = None
            if special:
                lv = level_of(ov, T, "E8", "overlap_special_above", cl, below=False, levels=("red", "amber"))
            if lv is None:
                lv = level_of(ov, T, "E8", "overlap_above", cl, below=False, levels=("amber",))
            if lv:
                out.append(Hit("E8", lv, ov, d, f"It shares {ov:.0f}% of its portfolio with {other}, another scheme of the same fund house ({when})."))
        x, _ = share_of(hs, lambda i: U.loss.get(i), cover)
        lv = level_of(x, T, "E12", "share_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out.append(Hit("E12", lv, x, d, f"{x:.1f}% of the fund was in companies with a net loss over the last 12 months ({when})."))
        cut = T.get("E14", "param", "score_below", cl) or 40
        x, _ = share_of(hs, lambda i: (U.prism[i] < cut) if i in U.prism else None, cover)
        lv = level_of(x, T, "E14", "share_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out.append(Hit("E14", lv, x, d, f"{x:.1f}% of the fund was in companies with a weak Prism Fundamental score ({when})."))
        if len(f.ports) > 1 and f.ports[1]["mk"] == p["mk"] - 1 and f.ports[1]["holdings"]:
            ch = C.churn(weights(hs), weights(f.ports[1]["holdings"]))
            lv = level_of(ch, T, "E15", "churn_above", cl, below=False, levels=("red", "amber"))
            if lv:
                out.append(Hit("E15", lv, ch, d, f"About {ch:.0f}% of the portfolio changed between {port_label(f.ports[1])} and {when}."))
    if f.passive and f.ckey in ("index-funds", "etf"):
        lv = level_of(s["c"], T, "I5", "cash_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out.append(Hit("I5", lv, s["c"], d, f"Cash was {s['c']:.1f}% of the fund at the end of {when}."))
    if f.tab == "hybrid":
        eq_min, eq_max = T.get("H1", "param", "eq_min", [f.ckey]), T.get("H1", "param", "eq_max", [f.ckey])
        within = T.get("H1", "amber", "within_pp", cl) or 0
        debt = s["d"] + s["c"]
        smallest = min(s["e"], debt, s["o"])
        found: List[Tuple[str, float, str]] = []           # (level, value, what) for each band the category has
        if eq_min is not None or eq_max is not None:
            lo, hi = eq_min if eq_min is not None else 0.0, eq_max if eq_max is not None else 100.0
            eq = s["e"] + reit_pct(hs)                     # REITs count towards the least equity; units bought before 2026 may still sit outside it, so
            if eq < lo or s["e"] > hi:                     # the most is tested on shares alone
                found.append(("red", eq if eq < lo else s["e"], "Equity"))
            elif (eq_min is not None and eq < lo + within) or (eq_max is not None and s["e"] > hi - within):
                found.append(("amber", eq if eq < lo + within else s["e"], "Equity"))
        dmin = T.get("H1", "param", "debt_min", [f.ckey])
        if dmin is not None and debt < dmin + within:
            found.append(("red" if debt < dmin else "amber", debt, "Debt and cash"))
        each = T.get("H1", "param", "each_min", [f.ckey])
        if each is not None and smallest < each + within:
            found.append(("red" if smallest < each else "amber", smallest, "Its smallest asset class"))
        if found:
            lv, v, what = sorted(found, key=lambda x: LEVEL_RANK[x[0]])[0]
            words = "outside the range its SEBI category allows" if lv == "red" else "close to the edge of the range its SEBI category allows"
            verb = "were" if what == "Debt and cash" else "was"
            out.append(Hit("H1", lv, v, d, f"{what} {verb} {v:.1f}% of the fund at the end of {when}, {words}."))
        if f.ckey in H2_KEYS:
            red_t, within2 = T.get("H2", "red", "eq_below", cl), T.get("H2", "amber", "within_pp", cl) or 0
            if red_t is not None and s["e"] < red_t + within2:
                lv = "red" if s["e"] < red_t else "amber"
                words = "below the level that keeps equity-fund tax treatment" if lv == "red" else "close to the level that keeps equity-fund tax treatment"
                out.append(Hit("H2", lv, s["e"], d, f"Gross equity was {s['e']:.1f}% of the fund at the end of {when}, {words}."))
        if f.ckey == "multi-asset":
            lv = level_of(smallest, T, "H6", "smallest_below", cl, below=True, levels=("red", "amber"))
            if lv:
                out.append(Hit("H6", lv, smallest, d, f"Its smallest asset class was {smallest:.1f}% of the fund at the end of {when}."))
    if f.aclass == "fof":
        under = [(U.isin_fkey.get(h[1] or ""), float(h[4] or 0.0)) for h in hs if h[3] != "c"]
        tot = sum(w for _, w in under)
        known = [(U.funds.get(k), w) for k, w in under if k and U.funds.get(k) and U.funds[k].ter_direct is not None]
        kw = sum(w for _, w in known)
        if tot and kw / tot >= 0.8 and f.ter_direct is not None:
            wter = sum(u.ter_direct * w for u, w in known) / kw
            gap = f.ter_direct - wter
            if T.get("H7", "red", "times_above", cl) is not None and wter > 0 and f.ter_direct > T.get("H7", "red", "times_above", cl) * wter:
                out.append(Hit("H7", "red", gap, f.ter_date.isoformat() if f.ter_date else d,
                               f"Its own expense ratio is more than {f.ter_direct / wter:.1f} times the weighted expense ratio of the funds it holds."))
            elif level_of(gap, T, "H7", "own_above", cl, below=False, levels=("amber",)):
                out.append(Hit("H7", "amber", gap, f.ter_date.isoformat() if f.ter_date else d,
                               f"Its own expense ratio is {C.pp(gap)} above the weighted expense ratio of the funds it holds."))
        if tot:
            rw = sum(w for k, w in under if k in red_funds) / tot * 100 if red_funds else 0.0
            lv = level_of(rw, T, "H8", "red_weight_above", cl, below=False, levels=("red", "amber"))
            if lv:
                out.append(Hit("H8", lv, rw, d, f"{rw:.1f}% of the fund was in schemes that carry a Red flag ({when})."))
    if f.fkey in copy:
        ov, other = copy[f.fkey]
        lv = level_of(ov, T, "H12", "overlap_above", cl, below=False, levels=("amber", "watch"))
        if lv:
            out.append(Hit("H12", lv, ov, d, f"Its first full portfolio shares {ov:.0f}% with {other}, an existing scheme of the same fund house."))
    return out


def sibling_pairs(U: Universe) -> Tuple[Dict[str, Tuple[float, str, bool]], Dict[str, Tuple[float, str]]]:
    """E8: each active equity fund's highest overlap with another active equity scheme of the same AMC, same month-end (special: value vs contra, or
    sectoral / thematic vs other equity that is not large cap, where SEBI caps the overlap). H12: a new scheme's overlap with existing ones."""
    new_years = U.T.get("H12", "param", "new_years") or 1
    by_amc: Dict[Tuple[str, int], List[Fund]] = {}
    for f in U.funds.values():
        if f.ports and f.ports[0]["holdings"] and f.amc:
            by_amc.setdefault((f.amc, f.ports[0]["mk"]), []).append(f)
    best: Dict[str, Tuple[float, str, bool]] = {}
    copy: Dict[str, Tuple[float, str]] = {}
    for fs in by_amc.values():
        w = {f.fkey: weights(f.ports[0]["holdings"]) for f in fs}
        eq = [f for f in fs if f.tab == "equity" and not f.passive]
        for i, a in enumerate(eq):
            for b in eq[i + 1:]:
                ov = C.overlap(w[a.fkey], w[b.fkey])
                ks = {a.ckey, b.ckey}
                # SEBI circular of 26 Feb 2026, 2.6.3.4-5: value vs contra; a sectoral / thematic scheme vs any other equity scheme of the house,
                # another sectoral / thematic one included, except large cap
                special = ks == {"value", "contra"} or ("sectoral-thematic" in ks and "large-cap" not in ks)
                for x, y in ((a, b), (b, a)):
                    cur = best.get(x.fkey)
                    if cur is None or (special, ov) > (cur[2], cur[0]):
                        best[x.fkey] = (ov, y.name, special)
        for f in fs:
            ag = age_years(f, U.run)
            if ag is None or ag >= new_years or f.passive:
                continue
            for g in fs:
                ag2 = age_years(g, U.run)
                if g is f or g.passive or ag2 is None or ag2 < new_years:
                    continue
                ov = C.overlap(w[f.fkey], w[g.fkey])
                if ov > copy.get(f.fkey, (0.0, ""))[0]:
                    copy[f.fkey] = (ov, g.name)
    return best, copy


def other_hits(U: Universe, f: Fund) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    ag = age_years(f, U.run)
    if ag is not None and ag < (T.get("G1", "watch", "age_below_years", cl) or 1):
        first = f.launch or (C.month_last(min(f.by_month)) if f.by_month else None)     # the date its age is counted from
        out.append(Hit("G1", "watch", ag, first.isoformat() if first else None,
                       f"Less than 1 year of track record{': launched on ' + C.day_label(f.launch) if f.launch else ''}."))
    if f.etf_traded is not None and f.ckey in ETF_KEYS:
        lv = level_of(f.etf_traded, T, "I8", "traded_below", cl, below=True, levels=("red", "amber"))
        if lv:
            out.append(Hit("I8", lv, f.etf_traded, f.etf_traded_date.isoformat() if f.etf_traded_date else None, f"It traded {C.inr_day(f.etf_traded)} a day on NSE on average over the last 20 sessions."))
    if (f.aclass in ("debt", "liquid") and not f.passive and f.ckey not in D12_SKIP and f.nav and f.prev_nav and f.prev_nav > 0
            and ag is not None and ag >= 1):
        fall = (1 - f.nav / f.prev_nav) * 100
        lv = level_of(fall, T, "D12", "fall_above", cl, below=False, levels=("red", "amber"))
        if lv:
            out.append(Hit("D12", lv, fall, f.nav_date.isoformat() if f.nav_date else None,
                           f"Its NAV fell {fall:.2f}% in one day{', on ' + C.day_label(f.nav_date) if f.nav_date else ''}."))
    years = T.get("H11", "param", "years", [f.ckey, "solution" if f.ckey in SOLUTION_KEYS else ""])
    if years is not None and (f.ckey == "elss" or f.ckey in SOLUTION_KEYS):
        out.append(Hit("H11", "watch", years, U.run.isoformat(), f"Money put in is locked in for {years:g} years from each purchase."))
    return out


def manager_hits(U: Universe, f: Fund, mgr: Dict[str, List[str]], p3: Dict[str, Optional[float]]) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    if not f.managers:
        return out
    lead = norm_name(f.managers[0])
    runs = mgr.get(lead, [])
    n = len(runs)
    lv = level_of(n, T, "M3", "schemes_above", cl, below=False, levels=("red", "amber"))
    if lv:
        out.append(Hit("M3", lv, n, f.managers_date.isoformat() if f.managers_date else U.run.isoformat(), f"Its lead fund manager, {f.managers[0]}, runs at least {n} schemes."))
    others = [p3.get(k) for k in runs if k != f.fkey]
    others = [x for x in others if x is not None]
    if len(others) >= (T.get("M5", "param", "min_others", cl) or 1):      # one other scheme is 0% or 100%: not a record
        share = sum(1 for x in others if x < 25) / len(others) * 100
        lv = level_of(share, T, "M5", "share_above", cl, below=False, levels=("red", "amber"))
        if lv:
            k = sum(1 for x in others if x < 25)
            out.append(Hit("M5", lv, share, C.month_last(U.anchor).isoformat(), f"{k} of the {len(others)} other active schemes run by its lead manager are in the bottom quarter of their "
                                                  f"categories over 3 years."))
    return out


def norm_name(s: str) -> str:
    s = (s or "").lower()
    for t in ("mr.", "ms.", "mrs.", "dr.", "shri"):
        s = s.replace(t, " ")
    return " ".join("".join(ch if ch.isalpha() else " " for ch in s).split())


def amc_hits(U: Universe, f: Fund, amc: Dict[str, Tuple[float, Optional[float], int]]) -> List[Hit]:
    T, cl, out = U.T, f.classes(), []
    if f.amc not in amc:
        return out
    tot, chg, mk = amc[f.amc]
    when, d = C.mk_label(mk), C.month_last(mk).isoformat()
    red = T.get("M6", "red", "change_below", cl)
    if chg is not None and red is not None and chg < red:
        out.append(Hit("M6", "red", chg, d, f"Its fund house's assets fell {abs(chg):.1f}% over the last year, to {C.inr_crore(tot)} ({when})."))
        return out
    amb_c, amb_a = T.get("M6", "amber", "change_below", cl), T.get("M6", "amber", "aum_cr_below", cl)
    if chg is not None and amb_c is not None and chg < amb_c:
        out.append(Hit("M6", "amber", chg, d, f"Its fund house's assets fell {abs(chg):.1f}% over the last year, to {C.inr_crore(tot)} ({when})."))
    elif amb_a is not None and tot < amb_a:
        out.append(Hit("M6", "amber", tot, d, f"Its fund house manages {C.inr_crore(tot)} in all ({when})."))
    return out


# ================================================================================================ recorded histories (C3, C4, P10, M1, M4, M9, E2)

def _months_back(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return date(y, m + 1, min(d.day, 28))


def changes(rows: List[Tuple[date, Any]], key=lambda v: v) -> List[date]:
    """The days a recorded value changed (the first row is the baseline, not a change)."""
    out, prev = [], None
    for i, (d, v) in enumerate(rows):
        k = key(v)
        if i and k != prev:
            out.append(d)
        prev = k
    return out


def history_hits(U: Universe, f: Fund) -> Tuple[List[Hit], List[dict]]:
    T, cl, hits, short = U.T, f.classes(), [], []
    H = U.history.get(f.fkey, {})

    def since(kind: str) -> Optional[date]:
        rows = H.get(kind) or []
        return rows[0][0] if rows else None

    def not_yet(rid: str, kind: str, months: int) -> None:
        s = since(kind)
        short.append({"id": rid, "title": BY_ID[rid].title, "why": f"Needs {HISTORY_WORDS.get(months, f'{months} months')} of recorded history; "
                                                                  f"recording began {C.day_label(s) if s else 'with this release'}."})

    # C3: direct TER rise over 3 months
    rows = H.get("ter_direct") or []
    m3 = int(T.get("C3", "param", "months", cl) or 3)
    if rows and f.ter_direct is not None:
        cut = _months_back(U.run, m3)
        old = [v for d, v in rows if d <= cut]
        if old:
            rise = f.ter_direct - float(old[-1])
            for lv in ("red", "amber"):
                t = T.get("C3", lv, "rise_at_least", cl)
                if t is not None and rise >= t - 1e-9:
                    hits.append(Hit("C3", lv, rise, f.ter_date.isoformat() if f.ter_date else None,
                                    f"Its direct-plan expense ratio rose {C.pp(rise)} over {m3} months."))
                    break
        else:
            not_yet("C3", "ter_direct", m3)
    # C4: AUM up over 50% in a year while the TER stayed flat or rose
    if not f.passive and f.aum_m:
        mk = max(f.aum_m)
        a0 = f.aum_m.get(mk - 12)
        if a0:
            g = (f.aum_m[mk] / a0 - 1) * 100
            t = T.get("C4", "watch", "aum_growth_above", cl)
            if t is not None and g > t:
                old = [v for d, v in rows if d <= _months_back(U.run, 12)]
                if old and f.ter_direct is not None:
                    if f.ter_direct >= float(old[-1]):
                        hits.append(Hit("C4", "watch", g, C.month_last(mk).isoformat(),
                                        f"Its assets grew {g:.0f}% over the last year while its expense ratio did not fall."))
                else:
                    not_yet("C4", "ter_direct", 12)
    # P10: benchmark switch in the last 12 months (Watch)
    rows = H.get("benchmark") or []
    m = int(T.get("P10", "watch", "months", cl) or 12)
    ch = [d for d in changes(rows, norm_bench) if d > _months_back(U.run, m)]
    if ch:
        hits.append(Hit("P10", "watch", None, ch[-1].isoformat(), f"Its benchmark changed on {C.day_label(ch[-1])}, so comparisons with older periods may "
                                                                     f"not be like for like."))
    elif rows and rows[0][0] > _months_back(U.run, m):
        not_yet("P10", "benchmark", m)
    # M1 / M4: lead manager changes
    rows = H.get("managers") or []
    lead = lambda v: norm_name((v or [""])[0]) if isinstance(v, list) else norm_name(str(v))   # noqa: E731
    chs = changes(rows, lead)
    m = int(T.get("M1", "amber", "months", cl) or 12)
    recent = [d for d in chs if d > _months_back(U.run, m)]
    if recent:
        hits.append(Hit("M1", "amber", None, recent[-1].isoformat(), f"Its lead fund manager changed on {C.day_label(recent[-1])}."))
    elif rows and rows[0][0] > _months_back(U.run, m):
        not_yet("M1", "managers", m)
    yrs = int(T.get("M4", "param", "years", cl) or 5)
    n5 = len([d for d in chs if d > _months_back(U.run, 12 * yrs)])
    for lv in ("red", "amber"):
        t = T.get("M4", lv, "changes_at_least", cl)
        if t is not None and n5 >= t:
            hits.append(Hit("M4", lv, n5, chs[-1].isoformat(), f"Its lead fund manager changed {n5} times in the last {yrs} years."))
            break
    else:
        if rows and rows[0][0] > _months_back(U.run, 12 * yrs):
            not_yet("M4", "managers", 12 * yrs)
    # M9: category change
    rows = H.get("category") or []
    chs = changes(rows)
    r6, a12 = int(T.get("M9", "red", "months", cl) or 6), int(T.get("M9", "amber", "months", cl) or 12)
    if chs and chs[-1] > _months_back(U.run, r6):
        hits.append(Hit("M9", "red", None, chs[-1].isoformat(), f"Its SEBI category changed on {C.day_label(chs[-1])}, so comparisons with its new "
                                                                  f"category are not yet like for like."))
    elif chs and chs[-1] > _months_back(U.run, a12):
        hits.append(Hit("M9", "amber", None, chs[-1].isoformat(), f"Its SEBI category changed on {C.day_label(chs[-1])}."))
    # E2: large / mid / small mix over 6 months (recorded by portfolio month)
    if f.tab == "equity" and not f.passive:
        rows = H.get(MIX_KIND) or []
        m6 = int(T.get("E2", "param", "months", cl) or 6)
        if rows:
            last_d, last_v = rows[-1]
            want = _months_back(last_d, m6)
            old = [v for d, v in rows if (d.year, d.month) == (want.year, want.month)]
            if old:
                move = max(abs(float(last_v.get(k, 0)) - float(old[-1].get(k, 0))) for k in ("large", "mid", "small"))
                lv = level_of(move, T, "E2", "move_above", cl, below=False, levels=("red", "amber"))
                if lv:
                    hits.append(Hit("E2", lv, move, last_d.isoformat(), f"Its mix of large, mid and small caps moved by {move:.0f} points in {m6} months "
                                                                         f"(to {C.mk_label(C.month_key(last_d))})."))
            else:
                not_yet("E2", MIX_KIND, m6)
    return hits, short


# ================================================================================================ the run

def not_enough(U: Universe, f: Fund) -> List[dict]:
    """The NAV rules the fund is too young for ("Not enough history" instead of hiding the rule)."""
    out = []
    by, a = f.by_month, U.anchor
    have = 0
    while (a - have) in by:
        have += 1
    months = max(0, have - 1)
    ag = age_years(f, U.run)
    young = ag is not None and ag < 1

    def need(rid: str, n: int) -> None:
        if young or months < n:
            out.append({"id": rid, "title": BY_ID[rid].title, "why": f"Needs {HISTORY_WORDS.get(n, f'{n} months')} of month-end NAVs; "
                                                                     f"{'the fund is less than 1 year old' if young else f'{months} on file'}."})
    if f.aclass == "debt" and not f.passive:
        for rid, n in PX_WINDOWS:
            need(rid, n)
    if f.aclass == "liquid":
        need("PXY", 3)
    if not f.passive:
        need("P1", 36)
        need("P7", 18)
        if f.aclass != "liquid":
            need("R4", 36)
        if f.aclass in ("equity", "hybrid"):
            need("R5", 36)
    need("R1", 36)
    need("R2", 36)
    if f.tab == "equity" and f.ports and any(U.T.get("E1", "param", "min_" + k, [f.ckey]) is not None for k in caplist.SIZES) \
            and not caplist.usable(U.cap_lists, f.ports[0]["mk"]):
        out.append({"id": "E1", "title": BY_ID["E1"].title, "why": "AMFI's half-yearly list of large, mid and small companies for this month is not loaded yet."})
    if f.ckey == "arbitrage":
        need("H4", 12)
    if young and f.aclass in ("debt", "liquid") and not f.passive and f.ckey not in D12_SKIP:
        out.append({"id": "D12", "title": BY_ID["D12"].title, "why": "Needs 1 year of NAVs; the fund is less than 1 year old."})
    return out


def dedupe(hits: List[Hit]) -> List[Hit]:
    groups: Dict[str, List[Hit]] = {}
    out = []
    for h in hits:
        g = BY_ID[h.id].dedup
        if g:
            groups.setdefault(g, []).append(h)
        else:
            out.append(h)
    for hs in groups.values():
        hs.sort(key=lambda h: (LEVEL_RANK[h.level], ORDER[h.id]))
        keep = hs[0]
        keep.also = [h.id for h in hs[1:]]
        out.append(keep)
    return out


def order(hits: List[Hit]) -> List[Hit]:
    """Critical first, then Red, Amber, Watch; within a level, in the document's order."""
    return sorted(hits, key=lambda h: (0 if (h.level == "red" and h.id in CRITICAL_AT_RED) else 1, LEVEL_RANK[h.level], ORDER[h.id]))


def evaluate(U: Universe) -> Dict[str, dict]:
    """{fkey: {"flags": [...], "notEnough": [...]}} for every fund in the universe."""
    funds = list(U.funds.values())
    quarterly = quarterly_flow_pcts(U)
    cat_ter: Dict[str, List[float]] = {}
    index_ter: Dict[str, List[Tuple[str, float]]] = {}
    for f in funds:
        if f.ter_direct is None:
            continue
        if not f.passive:
            cat_ter.setdefault(f.ckey, []).append(f.ter_direct)
        elif f.benchmark:
            index_ter.setdefault(norm_bench(f.benchmark), []).append((f.fkey, f.ter_direct))
    pairs, copy = sibling_pairs(U)
    p3 = {f.fkey: pct_in_cat(U, f, U.anchor, "r36") for f in funds if not f.passive}
    mgr: Dict[str, List[str]] = {}
    for f in funds:
        if f.passive or f.aclass == "fof":
            continue
        for nm in f.managers:
            mgr.setdefault(norm_name(nm), []).append(f.fkey)
    amc: Dict[str, Tuple[float, Optional[float], int]] = {}
    last = max((max(f.aum_m) for f in funds if f.aum_m), default=None)
    if last is not None:
        tot: Dict[str, float] = {}
        old: Dict[str, float] = {}
        for f in funds:
            if f.amc and last in f.aum_m:
                tot[f.amc] = tot.get(f.amc, 0.0) + f.aum_m[last]
            if f.amc and (last - 12) in f.aum_m:
                old[f.amc] = old.get(f.amc, 0.0) + f.aum_m[last - 12]
        for k, v in tot.items():
            o = old.get(k)
            amc[k] = (v, (v / o - 1) * 100 if o else None, last)
    first: Dict[str, List[Hit]] = {}
    shorts: Dict[str, List[dict]] = {}
    for f in funds:
        ag = age_years(f, U.run)
        hits: List[Hit] = []
        nav = [] if ag is not None and ag < 1 else list(nav_hits(U, f).values())      # already at the level shown
        hits += aum_hits(U, f, quarterly)
        hits += cost_hits(U, f, cat_ter, index_ter)
        hits += other_hits(U, f)
        hits += manager_hits(U, f, mgr, p3)
        hits += amc_hits(U, f, amc)
        h2, short = history_hits(U, f)
        hits += h2
        first[f.fkey] = nav + shown(U, f, hits)
        shorts[f.fkey] = not_enough(U, f) + short
    # portfolio rules last: H8 needs to know which underlying schemes carry a Red flag
    red_funds = {k for k, hs in first.items() if any(h.level == "red" for h in hs)}
    for f in funds:
        first[f.fkey] += shown(U, f, portfolio_hits(U, f, pairs, copy, red_funds))
    return {k: {"flags": [h.out() for h in order(dedupe(hs))], "notEnough": shorts[k]} for k, hs in first.items()}


def backtest(U: Universe, months: int = 60) -> dict:
    """The rulebook's pre-launch check: the NAV rules (the only ones with 5 years of stored data) run at each of the last `months` month-ends, with the same
    persistence filter, and the share of funds per category whose worst NAV flag was Amber, and that carried a Red. Funds count at a month-end when they
    had a NAV there and were at least 1 year old. Rules that need portfolios, AUM or costs are counted on the latest run only (job.py)."""
    cats: Dict[str, Dict[str, float]] = {}
    rules: Dict[str, Dict[str, int]] = {}
    used = 0
    for i in range(months):
        a = U.anchor - i
        if not any(a in f.by_month for f in U.funds.values()):
            continue
        used += 1
        end = C.month_last(a)
        for f in U.funds.values():
            if a not in f.by_month:
                continue
            ag = age_years(f, end)
            if ag is None or ag < 1:
                continue
            hs = nav_hits_at(U, f, a)
            c = cats.setdefault(f.ckey, {"checks": 0, "amber": 0, "red": 0, "watch": 0})
            c["checks"] += 1
            worst = min((LEVEL_RANK[h.level] for h in hs.values()), default=None)
            if worst is not None:
                c[min(hs.values(), key=lambda h: LEVEL_RANK[h.level]).level] += 1
            for h in hs.values():
                rules.setdefault(h.id, {"amber": 0, "red": 0, "watch": 0})[h.level] += 1
        # month-ends are walked newest first and a check reads only its own and the 2 before it: month a is not read again
        for k in [k for k in U._lv if k[1] == a]:
            del U._lv[k]
        for k in [k for k in U._med if k[1] == a]:
            del U._med[k]
        if a != U.anchor:
            U._stats.pop(a, None)
    out_c = {}
    tot = {"checks": 0, "amber": 0, "red": 0, "watch": 0}
    for k, c in sorted(cats.items()):
        for x in tot:
            tot[x] += c[x]
        out_c[k] = {"fundMonths": int(c["checks"]), "funds": round(c["checks"] / used, 1) if used else 0,
                    "amberPct": round(c["amber"] / c["checks"] * 100, 1) if c["checks"] else None,
                    "redPct": round(c["red"] / c["checks"] * 100, 1) if c["checks"] else None,
                    "watchPct": round(c["watch"] / c["checks"] * 100, 1) if c["checks"] else None}
    pct = lambda x: round(tot[x] / tot["checks"] * 100, 1) if tot["checks"] else None   # noqa: E731
    return {"monthEnds": used, "from": C.month_last(U.anchor - months + 1).isoformat(), "to": C.month_last(U.anchor).isoformat(),
            "overall": {"fundMonths": tot["checks"], "amberPct": pct("amber"), "redPct": pct("red"), "watchPct": pct("watch")},
            "categories": out_c, "rules": rules,
            "note": "NAV rules only (excess return, rank, rank drop, risk-adjusted return, volatility, arbitrage vs liquid), at each month-end with the "
                    "2-of-3 persistence filter; a fund counts once per month-end at its worst level. Target in the rulebook: 10-20% Amber, 3-8% Red."}


def rules_used() -> List[str]:
    """The rules this engine works out (state live or recording), for the coverage test."""
    return [r.id for r in RULES if r.state != "data"]
