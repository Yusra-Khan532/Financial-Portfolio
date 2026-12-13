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

DISCLAIMER = ("Estimates from the company's own reported history, with ranges from how far such estimates missed in past tests. "
              "Not a prediction or advice.")
NO_CALIBRATION = "The range appears after tonight's accuracy test has run."
NOT_POSITIVE = "No range for an estimate of zero or below: the range comes from past percentage misses, which need a figure above zero."
LOSS_FLAT = ("The latest year was a loss, so the estimate holds the loss flat. No range: the range comes from past percentage misses, "
             "which need a figure above zero.")
NOT_CHECKED = "This range could not yet be checked on later results (too few later reports)."
TOO_WIDE = "Past estimates this far ahead missed by too much for a useful range."
SPREAD_OWN = ("Ranges marked 'scaled' are sized to how much this company's {what} has moved: its yearly changes have a spread (standard deviation) of "
              "about {own}%, against {typical}% for the typical company.")
SPREAD_FLOOR = ("Ranges marked 'scaled' are sized to how much this company's {what} has moved: its yearly changes have a spread of about {own}%; "
                "ranges use at least {floor}%, the spread of the steadiest quarter of companies.")
SPREAD_TYPICAL = ("Fewer than {n} yearly changes of this company's {what} are reported one after another, so ranges marked 'scaled' use the typical "
                  "company's spread of about {typical}%.")
UNIT = "Cr"
HISTORY = {"annual": 10, "quarterly": 12}
WORD = {"annual": ("year", "years"), "quarterly": ("quarter", "quarters")}
METHOD_NAIVE = "The latest reported year's figure, held flat for every year ahead."
METHOD_THETA = ("Theta method: the smoothed level of the past quarters plus half the slope of a straight line through them, without a quarterly "
                "pattern (in past tests the pattern made quarterly profit estimates further off).")
PROFIT_NOTE = ("In past tests on {n} companies, no statistical model came closer than holding the latest year's profit flat, so this estimate holds it "
               "flat; the range shows how far profit moved in those tests.")
PROFIT_NOTE_NO_TABLE = ("In past tests, no statistical model came closer than holding the latest year's profit flat, so this estimate holds it flat. "
                        + NO_CALIBRATION)
LENDER_NOTE = "For a bank or lender, revenue here is its total income (interest and other income), as on the Outlook page."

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


def block(kind: str, freq: str, s: Optional[BT.Series], size: Optional[str], table: Table, lender: bool) -> dict:
    """One estimate block (kind x frequency): history, estimates with ranges, accuracy, or the reason there is no estimate."""
    model = A.SHOWN[(kind, freq)]
    out: dict = {"available": False, "reason": None, "model": model, "modelLabel": A.LABEL[model], "method": None,
                 "basis": (s.source if s else None), "unit": UNIT, "history": [], "points": [], "rangeLevel": A.TARGET_LEVEL, "rangeWindow": None,
                 "spread": None, "accuracy": [], "note": None}
    if s is not None:
        out["history"] = [{"period": p, "value": _r2(v)} for p, v in zip(s.labels, s.values)][-HISTORY[freq]:]
    if kind == "revenue" and lender:
        out["note"] = LENDER_NOTE
    if kind == "profit" and freq == "annual":
        all1 = table.get(("profit", "annual", 1, A.ALL))
        out["note"] = PROFIT_NOTE.format(n=f"{all1.companies:,}") if all1 else PROFIT_NOTE_NO_TABLE
    vals, why = _last_run(freq, s) if s is not None else (None, f"No {'yearly' if freq == 'annual' else 'quarterly'} results are stored for this company.")
    if vals is None:
        if kind == "revenue" and lender and s is not None and s.values and not any(v is not None for v in s.values):
            why = "For a bank or lender, revenue here is its total income; it is not stored for this company, so no estimate is shown."
        out["reason"] = why
        return out
    H = BT.MAX_H[freq]
    fc = A.estimate(kind, freq, vals, H)
    if not fc.ok or fc.values is None:
        out["reason"] = fc.reason or "The model gave no estimate for this company."
        return out
    out["available"] = True
    out["method"] = METHOD_NAIVE if model == "naive" else METHOD_THETA if model == "theta_nsa" else fc.method
    labels = next_labels(s.labels[-1], H) if freq == "annual" else next_quarters(s.ends[-1], s.labels[-1], H)   # type: ignore[union-attr]
    rows = [A.pick(table, kind, freq, h, size) for h in range(1, H + 1)]
    own = BT.yearly_sd(vals, BT.PERIODS[freq])          # the company's own spread, from its latest unbroken run (as the test's, up to the origin)
    scaled = [r for r in rows if r is not None and r.method == A.SCALED]
    if scaled:
        out["spread"] = spread_info(kind, own, scaled[0])
    wide = False
    for h, (lab, est, row) in enumerate(zip(labels, fc.values, rows), start=1):
        enough = row is not None and (row.n >= A.MIN_ROWS or row.scaled_from is not None)   # a measured row needs MIN_ROWS misses even pooled
        sd = A.spread(own, row.spread_floor, row.spread_typical) if row is not None else None
        rg = A.band(row, est, sd) if enough else None
        reason = None
        if A.too_wide(rg) or (wide and rg is not None):  # top more than MAX_WIDTH times the bottom (lead review, 13 Dec 2026), and every
            rg, reason, wide = None, TOO_WIDE, True      # later horizon after one too wide: a range does not come back further ahead
        elif rg is None:
            if not table:
                reason = NO_CALIBRATION
            elif not est > 0:
                reason = LOSS_FLAT if model == "naive" and vals[-1] <= 0 else NOT_POSITIVE
            elif row is None:
                reason = "No past tests for this horizon yet, so no measured range."
            else:
                reason = (f"Only {row.n} past tests for this horizon so far (at least {A.MIN_ROWS} are needed), so no measured range yet.")
        elif row is not None and row.scaled_from:
            reason = scaled_reason(row)
        elif row is not None and not row.range_checked:
            reason = NOT_CHECKED
        lo_pct, hi_pct = A.QUANTILES[row.level] if row is not None else (None, None)
        out["points"].append({"period": lab, "h": h, "value": _r2(est), "lo": _r2(rg[0]) if rg else None, "hi": _r2(rg[1]) if rg else None,
                              "percentiles": [round(lo_pct * 100, 1), round(hi_pct * 100, 1)] if rg and lo_pct is not None else None,
                              "rangeMethod": row.method if rg and row is not None else None,
                              "rangeChecked": bool(rg and row is not None and row.range_checked), "rangeReason": reason})
    out["accuracy"] = _accuracy(rows, list(range(1, H + 1)), model == "naive")
    w = next((window(r) for r in rows if r is not None and r.window_from), None)
    out["rangeWindow"] = {"from": w["from"], "to": w["to"], "text": f"Ranges come from how estimates missed in {w['from']} to {w['to']} results."} if w else None
    return out


def build_response(symbol: str, statement: str, sections: Dict[str, Optional[dict]], size: Optional[str], table: Table,
                   calibrated_at: Optional[str]) -> dict:
    summary = sections.get("summary") or {}
    lender = bool((summary.get("dataQuality") or {}).get("isBank"))
    c = BT.from_financials(symbol, sections.get("financials") or {}, size or "Unknown", lender=lender)
    kinds: dict = {}
    for kind in BT.KINDS:                # revenue, then profit
        kinds[kind] = {freq: block(kind, freq, (c.annual if freq == "annual" else c.quarterly).get(kind), size, table, lender)
                       for freq in ("annual", "quarterly")}
    ya, qa = c.annual.get("revenue"), c.quarterly.get("revenue")
    return {
        "symbol": symbol, "name": (summary.get("profile") or {}).get("name"), "statement": statement, "isLender": lender,
        "sizeBucket": size if size in A.SIZES else None,
        "sizeNote": None if size in A.SIZES else "The company's market value is not known, so its ranges use every company's past misses.",
        "asOf": {"yearly": ya.labels[-1] if ya and ya.labels else None, "quarterly": qa.labels[-1] if qa and qa.labels else None},
        "calibratedAt": calibrated_at if table else None,
        "kinds": kinds,
        "disclaimer": DISCLAIMER,
    }
