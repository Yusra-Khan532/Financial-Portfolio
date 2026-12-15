"""Walk-forward test of the forecast models on reported company history. Pure functions: the caller loads the data (scripts/forecast_test.py).

For each company, kind (revenue, profit) and frequency (annual, quarterly), and for each origin with at least MIN_TRAIN values reported up to it
(an expanding window: every value from the start of the unbroken run up to the origin), each model estimates the next 1..MAX_H periods. Each estimate
is compared with the figure reported later. No value after the origin is used for the estimate.

MIN_TRAIN. Annual 4: the damped trend fits three parameters and needs at least three one-year errors, and the 3-year card growth rate needs 4 years.
Quarterly 8: seasonal naive with growth compares the last four quarters with the four before, and the quarterly pattern needs two full years.
MAX_H. Annual 5 (the Outlook page's long horizon). Quarterly 4 (the next four quarters).

Series. Revenue is the reported revenue line; where it is missing and total income is stored (lenders), total income is used for the whole series.
Profit is net profit with one-off items taken out, by the same rule as the Outlook page (finlit.outlook.model.adjust_profit), for years and quarters.
A series is split where a value is missing or where periods do not follow each other (a skipped year, or quarter ends not about three months apart).

Metrics (per model, kind, frequency and horizon). APE = |estimate - actual| / actual for actual > 0; loss outcomes (actual <= 0) are left out of
MAPE, counted, and measured by sMAPE, MASE and the sign check. sMAPE = 200 |e| / (|a| + |f|). MASE = |e| / the mean absolute one-period change in
the training window (one-period naive in sample). Bias = median of (estimate - actual) / actual for actual > 0 (positive: estimates ran high).
Beat naive = share of estimates with a strictly smaller absolute error than the naive estimate made at the same origin for the same outcome.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import median
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from finlit.outlook.inputs import build_inputs
from finlit.outlook.model import (MIN_PEERS, SECTOR_COLUMNS, Hist, adjust_profit, company_inputs, default_weights,
                                  forecast as finlit_forecast, hist_from_inputs, sector_inputs)

from . import models as M

MIN_TRAIN = {"annual": 4, "quarterly": 8}
MAX_H = {"annual": 5, "quarterly": 4}
PERIODS = {"annual": 1, "quarterly": 4}           # m: periods in a year
MIN_CHANGES = 3                                   # fewest yearly changes for a company's own spread (yearly_sd)
KINDS = ("revenue", "profit")
CARD_SPANS = (1, 3, 5)                            # the company card's spans; its estimate for span N is N years ahead
FINLIT_HORIZON = {1: "short", 3: "mid", 5: "long"}


@dataclass
class Series:
    labels: List[str]
    ends: List[Optional[str]]
    values: List[Optional[float]]
    source: str = ""


@dataclass
class CompanyData:
    symbol: str
    size: str = "Unknown"
    sector: Optional[str] = None
    industry: Optional[str] = None
    annual: Dict[str, Series] = field(default_factory=dict)
    quarterly: Dict[str, Series] = field(default_factory=dict)
    hist: Optional[Hist] = None


@dataclass(slots=True)
class Row:
    symbol: str
    size: str
    kind: str
    freq: str
    model: str
    h: int
    origin: str
    origin_end: str
    outcome: str
    n_train: int
    estimate: float
    actual: float
    naive: float
    scale: Optional[float]
    outcome_end: str = ""        # the outcome period's end date where stored (forecast v2 part 2: its financial year)
    vol: Optional[float] = None  # the company's own spread at the origin: yearly_sd of the training values (forecast v2 part 2, company-scaled ranges)


def _num(v) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _quarter_profit(q: Dict[str, Dict[str, Optional[float]]], p: str) -> Optional[float]:
    g = lambda k: (q.get(k) or {}).get(p)  # noqa: E731
    return adjust_profit(g("net_profit"), g("net_profit_continuing"), g("exceptional_items"), g("tax"), g("profit_before_tax"))[0]


def uses_total_income(pl_rows: dict) -> bool:
    """True when the revenue line has fewer reported values than total income (lenders store their income as total income)."""
    rev = [v for v in (pl_rows.get("revenue") or []) if _num(v) is not None]
    tot = [v for v in (pl_rows.get("total_income") or []) if _num(v) is not None]
    return len(tot) > len(rev)


def _has_values(rows: dict, key: str) -> bool:
    return any(_num(v) is not None for v in (rows.get(key) or []))


def from_financials(symbol: str, fin: dict, size: str = "Unknown", sector: Optional[str] = None, industry: Optional[str] = None,
                    lender: bool = False) -> CompanyData:
    """The company's annual and quarterly revenue and profit series from the /financials payload ({yearly: {pl}, quarterly: {pl}}).
    `lender`: the stored report marks the company a bank or lender (summary dataQuality.isBank, as the Outlook page reads it): its revenue is then its
    total income wherever total income is stored, as on the Outlook page. Without it, total income is used only where the revenue line is missing."""
    fin = fin if isinstance(fin, dict) else {}
    ypl = ((fin.get("yearly") or {}).get("pl")) or {}
    qpl = ((fin.get("quarterly") or {}).get("pl")) or {}
    yrows, qrows = ypl.get("rows") or {}, qpl.get("rows") or {}
    ylender = uses_total_income(yrows) or (bool(lender) and _has_values(yrows, "total_income"))
    inp = build_inputs({"dataQuality": {"isBank": ylender}}, fin, None, None)
    hist = hist_from_inputs(inp)
    src = ("total income (a bank or lender)" if lender else "total income (revenue line missing)") if ylender else "revenue"
    yends = list(ypl.get("periodEnds") or [None] * len(inp.fy))
    c = CompanyData(symbol, size, sector, industry, hist=hist)
    c.annual["revenue"] = Series(list(hist.fy), yends, [_num(v) for v in hist.revenue], src)
    c.annual["profit"] = Series(list(hist.fy), yends, [_num(v) for v in hist.profit], "net profit without one-off items")
    qlender = uses_total_income(qrows) or (bool(lender) and _has_values(qrows, "total_income"))
    rkey = "total_income" if qlender else "revenue"
    c.quarterly["revenue"] = Series(list(inp.qp), list(inp.qends), [_num((inp.q.get(rkey) or {}).get(p)) for p in inp.qp],
                                    ("total income (a bank or lender)" if lender else "total income (revenue line missing)") if qlender else "revenue")
    c.quarterly["profit"] = Series(list(inp.qp), list(inp.qends), [_num(_quarter_profit(inp.q, p)) for p in inp.qp], "net profit without one-off items")
    return c


def _fy(label: str) -> Optional[int]:
    return int(label[2:]) if len(label) == 4 and label.startswith("FY") and label[2:].isdigit() else None


def _follows(freq: str, s: Series, i: int) -> bool:
    """True when period i directly follows period i - 1 (next financial year; or a quarter end 80-100 days later)."""
    if freq == "annual":
        a, b = _fy(s.labels[i - 1]), _fy(s.labels[i])
        return a is not None and b is not None and (b - a) % 100 == 1
    try:
        d0, d1 = date.fromisoformat(str(s.ends[i - 1])[:10]), date.fromisoformat(str(s.ends[i])[:10])
    except ValueError:
        return False
    return 80 <= (d1 - d0).days <= 100


def run_starts(freq: str, s: Series) -> List[Optional[int]]:
    """For each index: the first index of the unbroken run of reported values that ends there (None where the value is missing)."""
    out: List[Optional[int]] = []
    for i, v in enumerate(s.values):
        if v is None:
            out.append(None)
        elif i > 0 and out[i - 1] is not None and _follows(freq, s, i):
            out.append(out[i - 1])
        else:
            out.append(i)
    return out


def yearly_sd(values: Sequence[Optional[float]], m: int) -> Optional[float]:
    """The standard deviation (n - 1) of the series' yearly log changes: ln(value / value a year earlier), year on year for annual values (m = 1),
    the same quarter a year earlier for quarterly ones (m = 4). Only pairs where both values are above zero count. None with fewer than
    MIN_CHANGES changes, or a spread of zero. The caller passes only values up to the origin (no later figure)."""
    ch = [math.log(b / a) for a, b in zip(values[:-m], values[m:])
          if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a > 0 and b > 0]
    if len(ch) < MIN_CHANGES:
        return None
    sd = float(np.std(np.asarray(ch), ddof=1))
    return sd if math.isfinite(sd) and sd > 0 else None


def in_sample_scale(train: Sequence[float]) -> Optional[float]:
    d = np.abs(np.diff(np.asarray(train, dtype=float)))
    s = float(d.mean()) if len(d) else 0.0
    return s if s > 0 else None


# A model for the walk-forward test: (training values, number of periods, context) -> Forecast. The context has the company, kind, frequency, the
# origin index in the full series, and the period-end dates of the training values.
ModelFn = Callable[[List[float], int, dict], M.Forecast]


def core_models(freq: str) -> Dict[str, ModelFn]:
    m = PERIODS[freq]
    out: Dict[str, ModelFn] = {
        "naive": lambda y, h, ctx: M.naive(y, h),
        "drift": lambda y, h, ctx: M.drift(y, h),
        "damped_trend": lambda y, h, ctx: M.damped_trend(y, h, m),
        "theta": lambda y, h, ctx: M.theta(y, h, m),
    }
    if freq == "quarterly":
        out["damped_trend_nsa"] = lambda y, h, ctx: M.damped_trend(y, h, m, deseasonalise=False)
        out["theta_nsa"] = lambda y, h, ctx: M.theta(y, h, m, deseasonalise=False)
        out["seasonal_naive"] = lambda y, h, ctx: M.seasonal_naive(y, h, m)
        out["seasonal_naive_plain"] = lambda y, h, ctx: M.seasonal_naive(y, h, m, scaled=False)
    return out


@dataclass
class RevenueWindow:
    """What yearly net profit from revenue x margin needs at an origin (models.rev_margin): the revenue values the revenue estimate is made from (the
    unbroken run of revenue that ends at the origin, as the page's revenue estimate), or why there are none, and the revenue at each profit year."""
    train: Optional[List[float]]
    aligned: List[Optional[float]]
    why: Optional[str] = None


def revenue_window(rev: Optional[Series], start: int, end: int, labels: Optional[Sequence[str]] = None) -> RevenueWindow:
    """The revenue the profit estimate at origin `end` may use: values up to `end` only (no later figure). `start`..`end` are the profit training
    years (the same indices: both series are the company's yearly results); `labels` (the profit series' years) must match the revenue's."""
    if rev is None or not rev.values or end >= len(rev.values):
        return RevenueWindow(None, [], "No yearly revenue is stored for this company.")
    if labels is not None and list(rev.labels) != list(labels):
        return RevenueWindow(None, [], "The revenue and profit years do not match.")
    aligned = list(rev.values[start:end + 1])
    if rev.values[end] is None:
        return RevenueWindow(None, aligned, f"The revenue of {rev.labels[end]} is not stored.")
    st = run_starts("annual", rev)[end]
    train = [float(v) for v in rev.values[st:end + 1]]   # type: ignore[arg-type, index]
    if len(train) < MIN_TRAIN["annual"]:
        return RevenueWindow(None, aligned, f"Needs at least {MIN_TRAIN['annual']} years of revenue reported one after another for a tested estimate; "
                                            f"the latest unbroken run has {len(train)}.")
    return RevenueWindow(train, aligned)


def profit_from_revenue(y: Sequence[float], h: int, rw: Optional[RevenueWindow], labels: Optional[Sequence[str]] = None) -> M.Forecast:
    """Yearly net profit h years ahead: the revenue estimate (the combination, as the page's revenue) x the recent net margin (models.rev_margin).
    The page (accuracy.estimate) and the nightly test (rev_margin_model) both call this, so the test scores exactly what the page shows."""
    if rw is None:
        rw = RevenueWindow(None, [None] * len(y), "No yearly revenue is stored for this company.")
    rfc = M.combination(rw.train, h, 1) if rw.train is not None else M.Forecast("combination", None, rw.why)
    return M.rev_margin(y, rw.aligned if len(rw.aligned) == len(y) else [None] * len(y), rfc, h, labels)


def rev_margin_model(y: List[float], h: int, ctx: dict) -> M.Forecast:
    """The walk-forward model for yearly net profit from revenue x margin: the revenue window ends at the same origin as the profit training values."""
    c: CompanyData = ctx["company"]
    if ctx["kind"] != "profit" or ctx["freq"] != "annual":
        return M.Forecast("rev_margin", None, "Yearly net profit only.")
    prof = c.annual.get("profit")
    oi = ctx["origin_index"]
    rw = revenue_window(c.annual.get("revenue"), oi - len(y) + 1, oi, prof.labels if prof is not None else None)
    return profit_from_revenue(y, h, rw)


def card_model(y: List[float], h: int, ctx: dict) -> M.Forecast:
    """The company card (task #215): for span N, the past N-year CAGR carried on for N years. Only its own spans (1, 3, 5) give a figure; other
    periods are left empty (NaN) and are not scored."""
    vals = []
    for k in range(1, h + 1):
        if k in CARD_SPANS:
            f = M.drift(y, k, span=k, strict=True)
            vals.append(f.values[-1] if f.ok else float("nan"))   # type: ignore[index]
        else:
            vals.append(float("nan"))
    if all(math.isnan(v) for v in vals):
        return M.Forecast("card_cagr", None, "No span could be worked out.")
    return M.Forecast("card_cagr", tuple(vals), None, "Past N-year CAGR carried on for N years.")


class SectorBook:
    """The FinLit model's sector inputs as of a past year: the median of the peers' own growth figures at that year (same functions and the same
    minimum of 5 peers as finlit.outlook; industry first, else sector). Peers are the companies in the test. Computed once per company and year."""

    def __init__(self, universe: Iterable[CompanyData]):
        self.figs: Dict[Tuple[str, str, str], Dict[str, Optional[float]]] = {}
        self.by_group: Dict[Tuple[str, str, str, str], List[Tuple[str, str]]] = defaultdict(list)   # (level, group, kind, label) -> symbols
        self.meta: Dict[str, CompanyData] = {}
        for c in universe:
            if c.hist is None:
                continue
            self.meta[c.symbol] = c
            for n in range(1, len(c.hist.fy) + 1):
                label = c.hist.fy[n - 1]
                for kind in KINDS:
                    ins = company_inputs(kind, c.hist.upto(n))
                    self.figs[(c.symbol, kind, label)] = {k: ins[k.replace("sec_", "co_")].raw for k in SECTOR_COLUMNS[kind]}
                    for level, g in (("industry", c.industry), ("sector", c.sector)):
                        if g:
                            self.by_group[(level, g, kind, label)].append((c.symbol, label))

    def inputs(self, kind: str, c: CompanyData, label: str) -> dict:
        peers, groups = {}, {}
        for key in SECTOR_COLUMNS[kind]:
            def vals(level: str, g: Optional[str]) -> List[float]:
                if not g:
                    return []
                out = []
                for sym, lab in self.by_group.get((level, g, kind, label), []):
                    if sym != c.symbol:
                        v = self.figs[(sym, kind, lab)].get(key)
                        if v is not None:
                            out.append(v)
                return out
            ind, sec = vals("industry", c.industry), vals("sector", c.sector)
            if len(ind) >= MIN_PEERS:
                peers[key], groups[key] = ind, f"{c.industry} (industry)"
            else:
                peers[key], groups[key] = sec, f"{c.sector} (sector)"
        return sector_inputs(kind, peers, groups)


def finlit_model(book: SectorBook) -> ModelFn:
    """The existing Outlook model (finlit.outlook.model.forecast, unchanged) with its default weights: the short weights for 1 year ahead, mid for 3,
    long for 5. Other periods are left empty (NaN). It uses the full annual history up to the origin, as the page does."""
    def fn(y: List[float], h: int, ctx: dict) -> M.Forecast:
        c: CompanyData = ctx["company"]
        if ctx["freq"] != "annual" or c.hist is None:
            return M.Forecast("finlit", None, "Annual only.")
        oi = ctx["origin_index"]
        past = c.hist.upto(oi + 1)
        sec = book.inputs(ctx["kind"], c, c.hist.fy[oi])
        vals = []
        for k in range(1, h + 1):
            hz = FINLIT_HORIZON.get(k)
            if hz is None:
                vals.append(float("nan"))
                continue
            fc = finlit_forecast(ctx["kind"], past, hz, default_weights(ctx["kind"], hz), sec)["forecast"]
            vals.append(fc["years"][-1]["valueCr"] if fc["available"] else float("nan"))
        if all(math.isnan(v) for v in vals):
            return M.Forecast("finlit", None, "The Outlook model gave no estimate.")
        return M.Forecast("finlit", tuple(vals), None, "The Outlook page's weighted growth model.")
    return fn


def walk_forward(c: CompanyData, freq: str, kind: str, models: Dict[str, ModelFn], min_train: Optional[int] = None,
                 max_h: Optional[int] = None, combine: bool = True, refusals: Optional[Dict[str, int]] = None) -> List[Row]:
    """Rows for one company, frequency and kind. `combine` adds the combination (median of the members that gave an estimate, from the estimates
    already made). `refusals` (optional) counts, per model, the origins where it gave no estimate."""
    s = (c.annual if freq == "annual" else c.quarterly).get(kind)
    if s is None:
        return []
    mt = min_train or MIN_TRAIN[freq]
    mh = max_h or MAX_H[freq]
    starts = run_starts(freq, s)
    members = M.QUARTERLY_MEMBERS if freq == "quarterly" else M.ANNUAL_MEMBERS
    rows: List[Row] = []
    n = len(s.values)
    for oi in range(n - 1):
        st = starts[oi]
        if st is None or oi - st + 1 < mt:
            continue
        # the outcomes: later periods in the same unbroken run
        outcomes = []
        for k in range(1, mh + 1):
            j = oi + k
            if j >= n or starts[j] != st:
                break
            outcomes.append(j)
        if not outcomes:
            continue
        train = [float(v) for v in s.values[st:oi + 1]]   # type: ignore[arg-type]
        H = len(outcomes)
        ctx = {"company": c, "kind": kind, "freq": freq, "origin_index": oi, "ends": s.ends[st:oi + 1]}
        got = {name: fn(train, H, ctx) for name, fn in models.items()}
        if combine:
            got["combination"] = M.combination(train, H, PERIODS[freq], members, given=got)
        nv = got["naive"].values if "naive" in got else (train[-1],) * H
        scale = in_sample_scale(train)
        vol = yearly_sd(train, PERIODS[freq])
        for name, f in got.items():
            if not f.ok:
                if refusals is not None:
                    refusals[name] = refusals.get(name, 0) + 1
                continue
            for k, j in enumerate(outcomes, start=1):
                est = f.values[k - 1]   # type: ignore[index]
                if est is None or math.isnan(est):
                    continue
                rows.append(Row(c.symbol, c.size, kind, freq, name, k, s.labels[oi], str(s.ends[oi] or s.labels[oi]), s.labels[j], len(train),
                                float(est), float(s.values[j]), float(nv[k - 1]), scale, str(s.ends[j] or ""), vol))   # type: ignore[arg-type, index]
    return rows


# ------------------------------------------------------------------------------------------------- metrics
def metrics(rows: Sequence[Row]) -> dict:
    """The summary of a group of rows (see the module note). APE-based figures use only outcomes above zero; the loss outcomes are counted."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    pos = [r for r in rows if r.actual > 0]
    apes = [abs(r.estimate - r.actual) / r.actual * 100 for r in pos]
    smapes = [200 * abs(r.estimate - r.actual) / (abs(r.actual) + abs(r.estimate)) for r in rows if (abs(r.actual) + abs(r.estimate)) > 0]
    scaled = [abs(r.estimate - r.actual) / r.scale for r in rows if r.scale]
    bias = [(r.estimate - r.actual) / r.actual * 100 for r in pos]
    beat = [abs(r.estimate - r.actual) < abs(r.naive - r.actual) for r in rows]
    loss = [r for r in rows if r.actual <= 0]
    sign_ok = [(r.estimate > 0) == (r.actual > 0) for r in rows]
    return {
        "n": n, "n_pos": len(pos), "n_loss": len(loss),
        "mape": float(np.mean(apes)) if apes else None,
        "mdape": float(median(apes)) if apes else None,
        "smape": float(np.mean(smapes)) if smapes else None,
        "mase": float(np.mean(scaled)) if scaled else None,
        "mdase": float(median(scaled)) if scaled else None,
        "bias": float(median(bias)) if bias else None,
        "beat_naive": float(np.mean(beat)) * 100,
        "sign_hit_loss": (float(np.mean([(r.estimate > 0) == (r.actual > 0) for r in loss])) * 100) if loss else None,
        "sign_hit": float(np.mean(sign_ok)) * 100,
    }


def key(r: Row) -> tuple:
    return (r.symbol, r.kind, r.freq, r.origin, r.outcome)


def common(rows: Sequence[Row], models: Sequence[str]) -> List[Row]:
    """Only the rows whose (company, kind, frequency, origin, outcome) has an estimate from every one of `models`, so they are compared on the same
    forecasts."""
    have: Dict[tuple, set] = defaultdict(set)
    for r in rows:
        if r.model in models:
            have[key(r)].add(r.model)
    need = set(models)
    return [r for r in rows if r.model in need and have[key(r)] >= need]


def summarise(rows: Sequence[Row], by: Tuple[str, ...] = ("kind", "freq", "h", "model")) -> Dict[tuple, dict]:
    groups: Dict[tuple, List[Row]] = defaultdict(list)
    for r in rows:
        groups[tuple(getattr(r, b) for b in by)].append(r)
    return {g: metrics(rs) for g, rs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0]))}
