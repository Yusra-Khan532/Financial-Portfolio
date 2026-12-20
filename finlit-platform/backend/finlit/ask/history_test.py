"""Calculations as tools, part 1: the history test (FinLit AI plan D2, task #835).

"When the Nifty fell 3% in a day before, what did Nifty Bank do over the next month?" FinLit AI answered such questions from memory or not at
all. history_test answers them from FinLit's own series, the ones get_market_series and portfolio_risk read (ask/risk.py): an index (up to
5 years of daily closes), USD/INR (FBIL, up to 3 years) or a share (NSE daily closes adjusted for splits and bonuses, up to 3 years).

    the trigger    a series rising or falling by at least X% over K sessions (K from 1 to 20), close to close
    the outcome    a series (the same or another) from the trigger day's close to the close H sessions later, for each H asked (1 to 120)
    the cases      every trigger day, in date order; a trigger within the longest horizon of the case before it is the same episode and is not
                   counted again (so one fall is not counted ten times)

It returns every case with its date, the trigger's move and the outcome after each horizon (or "not yet" when the window has not passed), and
for each horizon: how many cases, how many ended higher, the median, the lowest and the highest. Fewer than 5 cases are said to be too few to
read anything into. What happened before, never a forecast: the answer says so, and no figure here is about the future. Pure sums, tested by hand
in tests/test_history_test_835.py."""
from __future__ import annotations

import asyncio
import statistics
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import ArgError, clean_symbol
from ..mcp.tools import Out, Tool
from . import risk as R

MAX_SESSIONS = 20
MAX_HORIZON = 120
FEW = 5
LOOKBACK_YEARS = {"index": 5, "fx": 3, "stock": 3}
NOT_A_FORECAST = ("What happened after past cases, from FinLit's stored closes: a description of history, not a forecast or a suggestion. "
                  "Past cases differ from today in many ways the test does not hold equal.")
METHOD = ("A case is a day on which the trigger series closed at least {pct}% {way} its close {k} session(s) before. The outcome is the outcome "
          "series' simple change from that day's close to its close {hs} session(s) later, on the sessions both series share. A case within "
          "{gap} sessions of the case before it belongs to the same episode and is not counted again.")


def find_cases(dates: Sequence[str], trig: Sequence[float], move: str, pct: float, k: int, gap: int) -> List[int]:
    """The indexes of trigger days: the close at i against the close at i - k moved at least pct% in the asked way; a day within `gap` sessions
    of the last counted case is skipped. Pure: tested."""
    out: List[int] = []
    for i in range(k, len(dates)):
        if trig[i - k] <= 0:
            continue
        ch = (trig[i] / trig[i - k] - 1) * 100
        hit = ch <= -pct if move == "fall" else ch >= pct
        if hit and (not out or i - out[-1] > gap):
            out.append(i)
    return out


def outcomes(cases: Sequence[int], dates: Sequence[str], trig: Sequence[float], outc: Sequence[float], k: int,
             horizons: Sequence[int]) -> List[Dict[str, Any]]:
    """Each case's date, trigger move and outcome change after each horizon (None while the window has not passed). Pure: tested."""
    rows = []
    for i in cases:
        after = {}
        for h in horizons:
            j = i + h
            after[str(h)] = R.r((outc[j] / outc[i] - 1) * 100) if j < len(outc) and outc[i] > 0 else None
        rows.append({"date": dates[i], "triggerMovePct": R.r((trig[i] / trig[i - k] - 1) * 100), "afterPct": after})
    return rows


def summary(rows: Sequence[Dict[str, Any]], horizons: Sequence[int]) -> List[Dict[str, Any]]:
    """Per horizon: cases with a full window, how many ended higher, median, lowest, highest. Pure: tested."""
    out = []
    for h in horizons:
        xs = [x["afterPct"][str(h)] for x in rows if x["afterPct"][str(h)] is not None]
        out.append({"sessions": h, "cases": len(xs), "endedHigher": sum(1 for x in xs if x > 0),
                    "medianPct": R.r(statistics.median(xs)) if xs else None, "lowestPct": R.r(min(xs)) if xs else None,
                    "highestPct": R.r(max(xs)) if xs else None, "tooFew": len(xs) < FEW})
    return out


async def _series(gw: Gateway, name: str) -> Tuple[str, str, R.Levels, str]:
    """(label, kind, levels, unit) of an index or USDINR name, else a share symbol."""
    try:
        code = R.series_code(name)
        known = R._norm(name) in (R._ALIAS or {}) or code == R.USDINR
    except ArgError:
        code, known = "", False
    if known:
        kind = "fx" if code == R.USDINR else "index"
        label, lv, unit = await R._index(gw, code, LOOKBACK_YEARS[kind])
        return label, kind, lv, unit
    try:
        sym = clean_symbol(name)
    except ArgError as e:
        raise ArgError(f"'{str(name)[:40]}' is not an index, USDINR or a share symbol FinLit knows.") from e
    try:
        lv, _grain = await R._stock(gw, sym, 3 * 366)
        return sym, "stock", lv, "₹ per share (adjusted for splits and bonuses)"
    except ToolError:
        if code:            # an index code FinLit's list does not name: let the index route say whether it has it
            label, lv, unit = await R._index(gw, code, LOOKBACK_YEARS["index"])
            return label, "index", lv, unit
        raise


async def history_test(gw: Gateway, a: Dict[str, Any]) -> Out:
    move = a.get("move") or "fall"
    if move not in ("fall", "rise"):
        raise ArgError("move is 'fall' or 'rise'.")
    pct = float(a.get("pct") or 0)
    if not 0 < pct <= 50:
        raise ArgError("pct is the size of the move in percent, more than 0 and at most 50.")
    k = int(a.get("over_sessions") or 1)
    if not 1 <= k <= MAX_SESSIONS:
        raise ArgError(f"over_sessions is from 1 to {MAX_SESSIONS}.")
    horizons = sorted({int(h) for h in (a.get("after_sessions") or [5, 20, 60])})
    if not horizons or horizons[0] < 1 or horizons[-1] > MAX_HORIZON or len(horizons) > 5:
        raise ArgError(f"after_sessions is 1 to 5 numbers of sessions, each from 1 to {MAX_HORIZON}.")
    trig_name = str(a.get("trigger") or "")
    out_name = str(a.get("outcome") or trig_name)
    same = R._norm(out_name) == R._norm(trig_name)
    got = await asyncio.gather(_series(gw, trig_name), *([] if same else [_series(gw, out_name)]))
    t_label, t_kind, t_lv, _ = got[0]
    o_label, o_kind, o_lv, o_unit = got[0] if same else got[1]
    dates = sorted(set(t_lv) & set(o_lv))
    if len(dates) < k + horizons[0] + 20:
        raise ToolError(f"{t_label} and {o_label} share only {len(dates)} trading days in FinLit's store: too few for a history test.")
    trig, outc = [t_lv[d] for d in dates], [o_lv[d] for d in dates]
    gap = horizons[-1]
    cases = find_cases(dates, trig, move, pct, k, gap)
    rows = outcomes(cases, dates, trig, outc, k, horizons)
    summ = summary(rows, horizons)
    way = "below" if move == "fall" else "above"
    notes = [NOT_A_FORECAST, METHOD.format(pct=R.r(pct), way=way, k=k, hs=", ".join(map(str, horizons)), gap=gap)]
    if any(s["tooFew"] for s in summ):
        notes.append(f"Fewer than {FEW} cases for at least one horizon: too few to read a pattern into; say so in the answer.")
    if "fx" in (t_kind, o_kind):
        notes.append(R.FX_TIMING)
    data = {"trigger": {"series": t_label, "move": move, "pct": R.r(pct), "overSessions": k},
            "outcome": {"series": o_label, "unit": o_unit}, "covers": {"from": dates[0], "to": dates[-1], "sessions": len(dates)},
            "cases": rows[-40:], "caseCount": len(rows), "byHorizon": summ}
    if len(rows) > 40:
        notes.append(f"The latest 40 of {len(rows)} cases are listed; byHorizon uses all of them.")
    routes = sorted({("/api/macro/usdinr/daily" if kind == "fx" else f"/api/stocks/{lbl}/price" if kind == "stock" else "/api/indices/…/history")
                     for lbl, kind in ((t_label, t_kind), (o_label, o_kind))})
    return Out(data, as_of=dates[-1], source=R.SOURCE, routes=routes, notes=notes)


_NAME = {"type": "string", "maxLength": 40, "description": "An index code or name (NIF50 or Nifty 50, NIFBAN, NIFIT ...), USDINR, or an NSE share symbol"}
TOOL = Tool(
    "history_test", "What happened before (history test)",
    "What happened after past cases of a move: every day an index, USD/INR or a share rose or fell by at least X% over K sessions, and how the same "
    "or another series moved over the next sessions (for example: after the Nifty 50 fell 3% in a day, Nifty Bank over the next 5, 20 and 60 "
    "sessions), each case dated, with the count, how many ended higher, the median, lowest and highest per horizon. Up to 5 years for indices, 3 for "
    "shares and USD/INR. It describes history, never forecasts: say so, and say when there are too few cases.",
    {"trigger": _NAME, "move": {"type": "string", "enum": ["fall", "rise"], "default": "fall"},
     "pct": {"type": "number", "exclusiveMinimum": 0, "maximum": 50, "description": "The size of the move in percent, e.g. 3"},
     "over_sessions": {"type": "integer", "minimum": 1, "maximum": MAX_SESSIONS, "default": 1, "description": "Over how many sessions (1 = in a day)"},
     "outcome": dict(_NAME, description="Optional: the series to follow after (default: the trigger series)"),
     "after_sessions": {"type": "array", "minItems": 1, "maxItems": 5, "items": {"type": "integer", "minimum": 1, "maximum": MAX_HORIZON},
                        "default": [5, 20, 60], "description": "The horizons in sessions (default 5, 20 and 60)"}},
    history_test, ["trigger", "pct"])
DOING = {"history_test": "Testing what happened before"}
