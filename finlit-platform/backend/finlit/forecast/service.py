"""The forecast page's figures for one company (GET /api/forecast/{symbol}): the tested estimates for revenue and profit, years and quarters, with ranges
and accuracy from the nightly accuracy test (accuracy.py, table forecast_calibration). Pure: the router reads the stored sections and the table.

Every figure that is missing says why in plain English. Describes past figures and past accuracy; not a prediction or advice. See docs/forecast/API.md.
"""

from __future__ import annotations

import calendar
import math
from datetime import date
from typing import Dict, List, Optional, Tuple

from ..outlook.model import next_labels
from . import accuracy as A
from . import backtest as BT
from . import models as M

DISCLAIMER = ("Estimates from the company's own reported history, with ranges from how far such estimates missed in past tests. "
              "Not a prediction or advice.")
NO_CALIBRATION = "The range appears after tonight's accuracy test has run."
NOT_POSITIVE = "No range for an estimate of zero or below: the range comes from past percentage misses, which need a figure above zero."
NOT_CHECKED = "This range could not yet be checked on later results (too few later reports)."
# Task #961, fix 11 (1 Jan 2027): say how unsure an estimate is before saying the estimate. Three rules, on the server, so no page can skip one:
#   1. a stand-in (the latest year held flat because revenue x margin could not be used) is not a forecast: it is not sent (NOT_STEADY);
#   2. an estimate goes with the company's own past error, measured on years it had not seen (past_error); with none, it is not sent (NO_PAST_ERROR);
#   3. an estimate goes with its range: a year without one has no middle figure either (`value` None, `rangeReason` says why).
# RANGE_LIMIT is the founders' limit on the range's width, (high - low) / middle for the last forecast year. It is not chosen yet (decision G: "show range
# and past error first; hide nothing yet"), so None: every range is shown, however wide, and a very wide one is called that (A.too_wide, WIDE).
RANGE_LIMIT: Optional[float] = None
NOT_STEADY = "Not enough steady history to forecast this."
TOO_WIDE = "The range is too wide to be useful, so we do not show a forecast."
WIDE = "A very wide range: its top is more than {n:g} times its bottom, so the middle figure says little."
NO_PAST_ERROR = "No past {one} could be tested for this company, so how far this forecast misses is not known and it is not shown."
ESTIMATE_LINE = "An estimate from past figures, not advice."
PAST_ERROR = "Over the last {n} {many}, this forecast missed by {x}% on average."
PAST_ERROR_ONE = "In the one past {one} that could be tested, this forecast missed by {x}%."
SPREAD_OWN = ("Ranges marked 'scaled' are sized to how much this company's {what} has moved: its yearly changes have a spread (standard deviation) of "
              "about {own}%, against {typical}% for the typical company.")
SPREAD_FLOOR = ("Ranges marked 'scaled' are sized to how much this company's {what} has moved: its yearly changes have a spread of about {own}%; "
                "ranges use at least {floor}%, the spread of the steadiest quarter of companies.")
SPREAD_TYPICAL = ("Fewer than {n} yearly changes of this company's {what} are reported one after another, so ranges marked 'scaled' use the typical "
                  "company's spread of about {typical}%.")
UNIT = "Cr"
HISTORY = {"annual": 10, "quarterly": 12}
WORD = {"annual": ("year", "years"), "quarterly": ("quarter", "quarters")}
METHOD_NAIVE = "The latest reported year's figure, held flat for every year ahead."   # the "Latest year held flat" method line (METHOD_LABEL)
METHOD_THETA = ("Theta method: the smoothed level of the past quarters plus half the slope of a straight line through them, without a quarterly "
                "pattern (in past tests the pattern made quarterly profit estimates further off).")
# Yearly net profit (known issue "cz", the owner's decision of 15 Dec 2026): each year's revenue estimate x the company's median net margin of its latest
# 3 reported years (models.rev_margin), tested every night against holding the latest year flat. Until the first night after it is deployed the table has
# no rows of it, so the note claims no result and the range says why it is blank (NO_CALIBRATION).
PROFIT_HOW = ("Net profit for each year ahead is that year's revenue estimate times the company's median net margin over its latest {y} reported years, "
              "so it moves with revenue year by year.")
PROFIT_NOTE = (PROFIT_HOW + " In past tests on {n} companies, one year ahead, it came closer than holding the latest year's profit flat in {b}% of "
               "estimates; the range shows how far such estimates missed.")
PROFIT_NOTE_NO_BEATS = PROFIT_HOW + " In past tests on {n} companies, the range shows how far such estimates missed."
PROFIT_NOTE_NO_TABLE = (PROFIT_HOW + " The nightly accuracy test compares it with holding the latest year's profit flat; until it has run on this "
                        "estimate, no accuracy figures are shown. " + NO_CALIBRATION).format(y=M.MARGIN_YEARS)
LENDER_NOTE = "For a bank or lender, revenue here is its total income (interest and other income), as on the Outlook page."
LENDER_MARGIN = (" For a bank or lender, revenue is its total income (interest and other income), so the margin is net profit as a share of total "
                 "income, the same figure its revenue estimate is made of.")
# Task #722 (the forecast studio on /outlook): each tested method's own estimate beside the one shown, this company's own one-year check, and EPS.
METHOD_KEYS = ("naive", "drift", "damped_trend", "theta")
METHOD_LABEL = {"naive": "Latest year held flat", "drift": "Drift", "damped_trend": "Damped trend", "theta": "Theta method",
                "rev_margin": A.LABEL["rev_margin"]}
CHECK_YEARS = 2                                   # the latest reported years this company's own check hides and estimates, one year ahead each
EPS_UNIT = "Rs per share"
EPS_BASIS = "diluted EPS as reported; estimates: net profit without one-off items, divided by the latest diluted share count"
EPS_NOTE = ("EPS estimates are the net profit estimate (without one-off items) divided by {p}'s diluted share count ({sh} crore shares), held for "
            "every year ahead. The range is the tested net profit range divided the same way; a change in the share count is not in it.")
EPS_NO_SHARES = "The latest year's diluted share count ({p}) is not stored, so the profit estimate cannot be turned into EPS."
EPS_NO_PROFIT = "No EPS estimate, because there is no net profit estimate: {why}"
EPS_QUARTERLY = "EPS is estimated by year only: quarterly EPS is not shown on this page."

Table = Dict[Tuple[str, str, int, str], A.CalRow]


def _r2(v: Optional[float]) -> Optional[float]:
    return None if v is None or not math.isfinite(v) else round(float(v), 2)


def next_quarters(last_end: Optional[str], last_label: Optional[str], n: int) -> List[str]:
    """'Dec 2026', 'Mar 2027' ... after the last quarter end (labels as the stored quarters: month and year)."""
    try:
        d = date.fromisoformat(str(last_end)[:10])
    except (TypeError, ValueError):
        return [f"{last_label or 'Latest quarter'} + {k}" for k in range(1, n + 1)]
    out = []
    y, m = d.year, d.month
    for _ in range(n):
        m += 3
        if m > 12:
            y, m = y + 1, m - 12
        out.append(f"{calendar.month_abbr[m]} {y}")
    return out


def _last_run(freq: str, s: BT.Series) -> Tuple[Optional[List[float]], Optional[str]]:
    """The unbroken run of reported values that ends with the latest period, or the reason there is none."""
    one, many = WORD[freq]
    if not s.values:
        return None, f"No {'yearly' if freq == 'annual' else 'quarterly'} results are stored for this company."
    if s.values[-1] is None:
        return None, f"The latest {one}'s figure ({s.labels[-1]}) is not stored, so no estimate is made from an older one."
    st = BT.run_starts(freq, s)[-1]
    vals = [float(v) for v in s.values[st:]]   # type: ignore[arg-type]
    need = BT.MIN_TRAIN[freq]
    if len(vals) < need:
        gap = " (an earlier figure is missing or a period was skipped)" if st > 0 else ""
        return None, f"Needs at least {need} {many} reported one after another for a tested estimate; the latest unbroken run has {len(vals)}{gap}."
    return vals, None


def window(row: A.CalRow) -> Optional[dict]:
    return {"from": row.window_from, "to": row.window_to} if row.window_from and row.window_to else None


def scaled_reason(row: A.CalRow) -> str:
    unit = "year" if row.freq == "annual" else "quarter"
    span = f" in {row.window_from} to {row.window_to}" if row.window_from else ""
    return (f"Too few results {row.h} {unit}s ahead{span} to measure this range directly, so it is the {row.scaled_from}-{unit} range widened by "
            f"the square root of {row.h}/{row.scaled_from}; not yet checked on later results.")


def _p1(v: Optional[float]) -> Optional[float]:
    return None if v is None else round(v * 100, 1)


def spread_info(kind: str, own: Optional[float], row: A.CalRow) -> dict:
    """The company's spread that scaled ranges use, and a sentence on where it comes from."""
    what = "revenue" if kind == "revenue" else "profit"
    used = A.spread(own, row.spread_floor, row.spread_typical)
    if own is None:
        basis, text = "typical", SPREAD_TYPICAL.format(n=BT.MIN_CHANGES, what=what, typical=_p1(row.spread_typical))
    elif row.spread_floor is not None and own < row.spread_floor:
        basis, text = "floor", SPREAD_FLOOR.format(what=what, own=_p1(own), floor=_p1(row.spread_floor))
    else:
        basis, text = "own", SPREAD_OWN.format(what=what, own=_p1(own), typical=_p1(row.spread_typical))
    return {"used": _r4(used), "own": _r4(own), "floor": _r4(row.spread_floor), "typical": _r4(row.spread_typical), "basis": basis, "text": text}


def _r4(v: Optional[float]) -> Optional[float]:
    return None if v is None or not math.isfinite(v) else round(float(v), 4)


def _accuracy(rows: List[Optional[A.CalRow]], hs: List[int], naive_model: bool) -> List[dict]:
    out = []
    for h, row in zip(hs, rows):
        if row is None:
            out.append({"h": h, "n": None, "companies": None, "sizeUsed": None, "method": None, "window": None, "scaledFrom": None, "mdape": None,
                        "coverage": None,
                        "beatsNaivePct": None, "rangeChecked": False, "reason": NO_CALIBRATION})
            continue
        why = []
        if row.coverage is None:
            why.append("Coverage: " + ("too few later results in this group to check the range on." if row.range_checked
                                       else scaled_reason(row) if row.scaled_from else NOT_CHECKED))
        if naive_model:
            why.append("Closer than flat: this estimate is the latest figure held flat, so there is nothing to compare it with.")
        elif row.beats_naive_pct is None:
            why.append("Closer than flat: not measured for this group.")
        if row.mdape is None:
            why.append("Median miss: no later result above zero to measure it on.")
        out.append({"h": h, "n": row.n, "companies": row.companies, "sizeUsed": row.size, "method": row.method, "window": window(row),
                    "scaledFrom": row.scaled_from,
                    "mdape": row.mdape, "coverage": row.coverage,
                    "beatsNaivePct": row.beats_naive_pct, "rangeChecked": row.range_checked, "reason": " ".join(why) or None})
    return out


def profit_note(table: Table) -> str:
    """The yearly net profit note: how the estimate is made and, once the nightly test has scored it, how it compared with holding profit flat."""
    all1 = table.get(("profit", "annual", 1, A.ALL))
    if all1 is None:
        return PROFIT_NOTE_NO_TABLE
    if all1.beats_naive_pct is None:
        return PROFIT_NOTE_NO_BEATS.format(y=M.MARGIN_YEARS, n=f"{all1.companies:,}")
    return PROFIT_NOTE.format(y=M.MARGIN_YEARS, n=f"{all1.companies:,}", b=f"{all1.beats_naive_pct:.0f}")


def block(kind: str, freq: str, s: Optional[BT.Series], size: Optional[str], table: Table, lender: bool,
          revenue: Optional[BT.Series] = None) -> dict:
    """One estimate block (kind x frequency): history, estimates with ranges, accuracy, or the reason there is no estimate. Yearly net profit is made
    from `revenue` (the company's yearly revenue series, total income for a lender) x its recent net margin."""
    model = A.SHOWN[(kind, freq)]
    out: dict = {"available": False, "reason": None, "model": model, "modelLabel": A.LABEL[model], "method": None,
                 "basis": (s.source if s else None), "unit": UNIT, "history": [], "points": [], "rangeLevel": A.TARGET_LEVEL, "rangeWindow": None,
                 "spread": None, "accuracy": [], "note": None, "heldFlat": None,
                 "pastError": None, "rangeWidth": None, "follows": "revenue" if kind == "profit" and freq == "annual" else None}
    if s is not None:
        out["history"] = [{"period": p, "value": _r2(v)} for p, v in zip(s.labels, s.values)][-HISTORY[freq]:]
    if kind == "revenue" and lender:
        out["note"] = LENDER_NOTE
    by_margin = kind == "profit" and freq == "annual"
    if by_margin:
        out["note"] = profit_note(table)
    vals, why = _last_run(freq, s) if s is not None else (None, f"No {'yearly' if freq == 'annual' else 'quarterly'} results are stored for this company.")
    if vals is None:
        if kind == "revenue" and lender and s is not None and s.values and not any(v is not None for v in s.values):
            why = "For a bank or lender, revenue here is its total income; it is not stored for this company, so no estimate is shown."
        out["reason"] = f"{NOT_STEADY} {why}" if s is not None and s.values and s.values[-1] is not None else why
        return out
    H = BT.MAX_H[freq]
    st = BT.run_starts(freq, s)[-1]   # type: ignore[arg-type]
    rw = BT.revenue_window(revenue, st, len(s.values) - 1, s.labels) if by_margin else None   # type: ignore[union-attr]
    fc = A.estimate(kind, freq, vals, H, rw, s.labels[st:])   # type: ignore[union-attr]
    if not fc.ok or fc.values is None:
        out["reason"] = fc.reason or "The model gave no estimate for this company."
        return out
    if by_margin and fc.model == "naive":               # revenue x margin could not be used: holding the latest year flat is a stand-in, not a forecast
        out["heldFlat"] = fc.method[len(M.REV_MARGIN_FLAT):]
        out["reason"] = f"{NOT_STEADY} {_cap(out['heldFlat'])}"
        out["note"] = None
        return out
    one, many = WORD[freq]
    out["pastError"] = past_error(kind, freq, vals, s.labels[st:], revenue, st)   # type: ignore[union-attr]
    if out["pastError"] is None:
        out["reason"] = NO_PAST_ERROR.format(one=one)
        return out
    out["method"] = METHOD_THETA if model == "theta_nsa" else fc.method
    if by_margin and lender:
        out["method"] += LENDER_MARGIN
    labels = next_labels(s.labels[-1], H) if freq == "annual" else next_quarters(s.ends[-1], s.labels[-1], H)   # type: ignore[union-attr]
    rows = [A.pick(table, kind, freq, h, size) for h in range(1, H + 1)]
    own = BT.yearly_sd(vals, BT.PERIODS[freq])          # the company's own spread, from its latest unbroken run (as the test's, up to the origin)
    scaled = [r for r in rows if r is not None and r.method == A.SCALED]
    if scaled:
        out["spread"] = spread_info(kind, own, scaled[0])
    measured = any(k[0] == kind and k[1] == freq for k in table)   # this model's rows (a model changed today has none until tonight's test)
    for h, (lab, est, row) in enumerate(zip(labels, fc.values, rows), start=1):
        enough = row is not None and (row.n >= A.MIN_ROWS or row.scaled_from is not None)   # a measured row needs MIN_ROWS misses even pooled
        sd = A.spread(own, row.spread_floor, row.spread_typical) if row is not None else None
        rg = A.band(row, est, sd) if enough else None
        reason = None
        if rg is None:
            if not measured:
                reason = NO_CALIBRATION
            elif not est > 0:
                reason = NOT_POSITIVE
            elif row is None:
                reason = "No past tests for this horizon yet, so no measured range."
            else:
                reason = (f"Only {row.n} past tests for this horizon so far (at least {A.MIN_ROWS} are needed), so no measured range yet.")
        elif row is not None and row.scaled_from:
            reason = scaled_reason(row)
        elif row is not None and not row.range_checked:
            reason = NOT_CHECKED
        wide = A.too_wide(rg)
        if wide:
            reason = " ".join(x for x in (WIDE.format(n=A.MAX_WIDTH), reason) if x)
        lo_pct, hi_pct = A.QUANTILES[row.level] if row is not None else (None, None)
        out["points"].append({"period": lab, "h": h, "value": _r2(est) if rg else None, "lo": _r2(rg[0]) if rg else None, "hi": _r2(rg[1]) if rg else None,
                              "percentiles": [round(lo_pct * 100, 1), round(hi_pct * 100, 1)] if rg and lo_pct is not None else None,
                              "rangeMethod": row.method if rg and row is not None else None,
                              "rangeChecked": bool(rg and row is not None and row.range_checked), "rangeWide": wide, "rangeReason": reason})
    out["rangeWidth"] = range_width(out["points"])
    shown = [p for p in out["points"] if p["value"] is not None]
    if not shown or (RANGE_LIMIT is not None and (out["rangeWidth"] is None or out["rangeWidth"] > RANGE_LIMIT)):
        out["reason"] = out["points"][0]["rangeReason"] if not shown else TOO_WIDE
        out["points"] = []
        return out
    out["available"] = True
    out["accuracy"] = _accuracy(rows, list(range(1, H + 1)), model == "naive")
    if freq == "annual":
        out["methods"] = methods(kind, vals, H, fc if by_margin else None)
        for m in out["methods"]:     # a year whose estimate is not shown has no figure from a single method either
            m["values"] = [v if p["value"] is not None else None for v, p in zip(m["values"], out["points"])] if m["values"] else None
        out["check"] = self_check(kind, vals, s.labels[st:], revenue, st)   # type: ignore[union-attr]
    w = next((window(r) for r in rows if r is not None and r.window_from), None)
    out["rangeWindow"] = {"from": w["from"], "to": w["to"], "text": f"Ranges come from how estimates missed in {w['from']} to {w['to']} results."} if w else None
    return out


def _cap(t: str) -> str:
    return t[:1].upper() + t[1:]


def range_width(points: List[dict]) -> Optional[float]:
    """How wide the range is: (high - low) / middle for the last forecast period (task #961, fix 11). None when that period has no range."""
    p = points[-1] if points else None
    if p is None or p["lo"] is None or p["hi"] is None or not p["value"]:
        return None
    return _r4((p["hi"] - p["lo"]) / p["value"])


def _estimate_before(kind: str, freq: str, vals: List[float], cut: int, revenue: Optional[BT.Series], start: int) -> M.Forecast:
    """The shown model's estimate of period `cut`, made from the periods before it only. A stand-in (the year before held flat) is refused: it is not
    the forecast the page shows."""
    rw = BT.revenue_window(revenue, start, start + cut - 1) if kind == "profit" and freq == "annual" else None
    f = A.estimate(kind, freq, vals[:cut], 1, rw)
    if kind == "profit" and freq == "annual" and f.ok and f.model == "naive":
        return M.Forecast(f.model, None, f"{NOT_STEADY} {_cap(f.method[len(M.REV_MARGIN_FLAT):])}")
    return f


def past_error(kind: str, freq: str, vals: List[float], labels: List[str], revenue: Optional[BT.Series] = None, start: int = 0) -> Optional[dict]:
    """This company's own past error (task #961, fix 11): every past period of the latest unbroken run that has enough periods before it is estimated
    from those only, one period ahead, and compared with what was reported. The average of the misses, and each of them, so the figure can be worked
    out again. Periods reported at zero or a loss have no percentage miss and are left out. None when no period could be tested."""
    rows = []
    for cut in range(BT.MIN_TRAIN[freq], len(vals)):
        act = vals[cut]
        f = _estimate_before(kind, freq, vals, cut, revenue, start)
        est = f.values[0] if f.ok and f.values else None
        if est is None or not act > 0:
            continue
        rows.append({"period": labels[cut], "estimate": _r2(est), "reported": _r2(act), "missPct": _r2((est - act) / act * 100)})
    if not rows:
        return None
    avg = round(sum(abs(r["missPct"]) for r in rows) / len(rows), 1)
    one, many = WORD[freq]
    x = f"{avg:,.1f}".removesuffix(".0")
    text = PAST_ERROR.format(n=len(rows), many=many, x=x) if len(rows) > 1 else PAST_ERROR_ONE.format(one=one, x=x)
    return {"periods": len(rows), "from": rows[0]["period"], "to": rows[-1]["period"], "avgMissPct": avg, "text": text, "rows": rows}


def methods(kind: str, vals: List[float], H: int, shown_fc: Optional[M.Forecast] = None) -> List[dict]:
    """Each tested yearly method's own estimate for 1..H years ahead, from the same reported years as the estimate shown (task #722: the page draws
    them side by side). `inEstimate` marks the methods the shown estimate is made of (revenue: the median of drift, damped trend and Theta). Yearly
    profit adds its own line, revenue estimate x recent net margin (`shown_fc`, inEstimate), after the four; "Latest year held flat" stays beside it
    (inEstimate only where the company's estimate fell back to it). A method that cannot run says why."""
    shown = M.ANNUAL_MEMBERS if kind == "revenue" else (("naive",) if shown_fc is not None and shown_fc.model == "naive" else ("rev_margin",))
    out = []
    for k in METHOD_KEYS:
        f = M.run_model(k, vals, H, 1)
        ok = f.ok and f.values is not None and len(f.values) >= H
        out.append({"key": k, "label": METHOD_LABEL[k], "values": [_r2(v) for v in f.values[:H]] if ok else None,   # type: ignore[index]
                    "reason": None if ok else (f.reason or "This method gave no estimate for this company."), "inEstimate": k in shown})
    if shown_fc is not None:
        ok = shown_fc.model == "rev_margin" and shown_fc.values is not None and len(shown_fc.values) >= H
        out.append({"key": "rev_margin", "label": METHOD_LABEL["rev_margin"], "values": [_r2(v) for v in shown_fc.values[:H]] if ok else None,   # type: ignore[index]
                    "reason": None if ok else ("Not used for this company: " + (shown_fc.method[len(M.REV_MARGIN_FLAT):] if shown_fc.ok else
                                                                                   shown_fc.reason or "no estimate.")),
                    "inEstimate": ok})
    return out


def self_check(kind: str, vals: List[float], labels: List[str], revenue: Optional[BT.Series] = None, start: int = 0) -> List[dict]:
    """This company's own check (task #722): each of the latest CHECK_YEARS reported years estimated one year ahead from the years before it only,
    with the shown model, against what was reported. The miss is in percent of the reported figure (none when that figure is zero or a loss).
    Yearly profit uses the revenue up to the same year only (`revenue`, the company's revenue series; `start` the first of `vals` in it)."""
    out = []
    for cut in range(max(0, len(vals) - CHECK_YEARS), len(vals)):
        act = vals[cut]
        if cut < BT.MIN_TRAIN["annual"]:
            out.append({"period": labels[cut], "estimate": None, "reported": _r2(act), "missPct": None,
                        "reason": f"Needs at least {BT.MIN_TRAIN['annual']} years reported before {labels[cut]} to estimate it from them."})
            continue
        f = _estimate_before(kind, "annual", vals, cut, revenue, start)
        est = f.values[0] if f.ok and f.values else None
        miss = (est - act) / act * 100 if est is not None and act > 0 else None
        why = None if est is not None else (f.reason or "The model gave no estimate.")
        if est is not None and miss is None:
            why = "No percentage miss: the reported figure was zero or a loss."
        out.append({"period": labels[cut], "estimate": _r2(est), "reported": _r2(act), "missPct": _r2(miss), "reason": why})
    return out


def _yearly_rows(fin: dict) -> Tuple[List[str], List[Optional[str]], dict]:
    ypl = ((fin.get("yearly") or {}).get("pl")) or {}
    return list(ypl.get("periods") or []), list(ypl.get("periodEnds") or []), (ypl.get("rows") or {})


def fy_end_month(fin: dict) -> Optional[int]:
    """The month the company's financial year ends in (3 for March), from the latest yearly period end; None when not stored."""
    _, ends, _ = _yearly_rows(fin)
    try:
        return date.fromisoformat(str(ends[-1])[:10]).month if ends else None
    except (TypeError, ValueError):
        return None


def eps_block(fin: dict, profit: dict) -> dict:
    """Diluted EPS by year (task #722): reported EPS and diluted share counts from the stored yearly results, and the estimate = the shown net profit
    estimate divided by the latest reported diluted share count, with the tested profit range divided the same way. Every blank says why."""
    periods, _, rows = _yearly_rows(fin)
    eps, shares, np_ = (rows.get(k) or [] for k in ("eps", "diluted_shares_cr", "net_profit"))
    at = lambda a, i: BT._num(a[i]) if i < len(a) else None   # noqa: E731
    history = [{"period": p, "value": _r2(at(eps, i)), "shares": _r2(at(shares, i)), "netProfit": _r2(at(np_, i))} for i, p in enumerate(periods)]
    out: dict = {"available": False, "reason": None, "model": profit.get("model"), "modelLabel": profit.get("modelLabel"), "method": None,
                 "basis": EPS_BASIS, "unit": EPS_UNIT, "history": history[-HISTORY["annual"]:], "points": [], "rangeLevel": profit.get("rangeLevel"),
                 "rangeWindow": profit.get("rangeWindow"), "spread": None, "accuracy": [], "note": None, "shares": None, "methods": [], "latest": None,
                 "pastError": profit.get("pastError"), "rangeWidth": profit.get("rangeWidth"), "follows": "profit"}
    last = history[-1] if history else None
    if last:
        sh = last["shares"]
        pps = BT._num(last["netProfit"]) / sh if last["netProfit"] is not None and sh else None
        out["latest"] = {"period": last["period"], "reportedEps": last["value"], "shares": sh, "netProfit": last["netProfit"], "profitPerShare": _r2(pps)}
    if not profit.get("available"):
        out["reason"] = EPS_NO_PROFIT.format(why=profit.get("reason") or "not available.")
        return out
    base = profit.get("history") or []
    period = base[-1]["period"] if base else None
    sh = next((h["shares"] for h in history if h["period"] == period), None)
    if not sh or sh <= 0:
        out["reason"] = EPS_NO_SHARES.format(p=period or "the latest year")
        return out
    per = lambda v: None if v is None else _r2(v / sh)   # noqa: E731
    out.update(available=True, shares={"period": period, "value": sh},
               method=f"Net profit: {profit.get('method') or 'the estimate shown'} EPS: that estimate divided by {period}'s diluted share count.",
               note=EPS_NOTE.format(p=period, sh=f"{sh:,.2f}"),
               accuracy=profit.get("accuracy") or [])
    out["points"] = [{**p, "value": per(p["value"]), "lo": per(p["lo"]), "hi": per(p["hi"])} for p in profit.get("points") or []]
    out["methods"] = [{**m, "values": [per(v) for v in m["values"]] if m.get("values") else None} for m in profit.get("methods") or []]
    return out


def build_response(symbol: str, statement: str, sections: Dict[str, Optional[dict]], size: Optional[str], table: Table,
                   calibrated_at: Optional[str]) -> dict:
    summary = sections.get("summary") or {}
    lender = bool((summary.get("dataQuality") or {}).get("isBank"))
    c = BT.from_financials(symbol, sections.get("financials") or {}, size or "Unknown", lender=lender)
    table = A.current(table)             # only the rows of the models shown now (a changed model waits for its first night: NO_CALIBRATION)
    kinds: dict = {}
    for kind in BT.KINDS:                # revenue, then profit
        kinds[kind] = {freq: block(kind, freq, (c.annual if freq == "annual" else c.quarterly).get(kind), size, table, lender,
                                   c.annual.get("revenue") if freq == "annual" else None)
                       for freq in ("annual", "quarterly")}
    ya, qa = c.annual.get("revenue"), c.quarterly.get("revenue")
    return {
        "symbol": symbol, "name": (summary.get("profile") or {}).get("name"), "statement": statement, "isLender": lender,
        "sizeBucket": size if size in A.SIZES else None,
        "sizeNote": None if size in A.SIZES else "The company's market value is not known, so its ranges use every company's past misses.",
        "asOf": {"yearly": ya.labels[-1] if ya and ya.labels else None, "quarterly": qa.labels[-1] if qa and qa.labels else None},
        "calibratedAt": calibrated_at if table else None,
        "kinds": kinds,
        # task #722: EPS by year, from the profit estimate and the reported diluted share count (no quarterly EPS: EPS_QUARTERLY)
        "eps": {"annual": eps_block(sections.get("financials") or {}, kinds["profit"]["annual"]),
                "quarterly": {"available": False, "reason": EPS_QUARTERLY, "unit": EPS_UNIT, "history": [], "points": []}},
        "fyEndMonth": fy_end_month(sections.get("financials") or {}),
        "disclaimer": DISCLAIMER,
        "estimateLine": ESTIMATE_LINE,
    }
