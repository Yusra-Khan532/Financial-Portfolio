"""The style tilt of a list of stocks (the diversification card and the equity portfolio page), without numpy, pandas, scipy or sklearn
(21 Dec 2026, memory headroom).

It lived in diversification/calc.py, which imports all four at its top (135 MB in a process, measured), and the equity portfolio page computes it on
EVERY view (a cache hit included: the tilt is added after the cached page, because it depends on the member's plan). So one portfolio view loaded the
four libraries into the website for good. pandas did three things here: rank(pct=True), mean and median over about 2,000 rated companies. This
module does the same in plain Python and gives the SAME numbers: ranks are averaged over ties and divided by the count of known values (pandas'
"average" method with pct=True), the median is the middle value or the mean of the two middle ones, and a mean is numpy's pairwise summation divided
by the count (pandas sums a column with numpy), so even the last bit of every float matches. tests/test_style_tilt_light.py compares it with the
pandas version on fixed and randomised universes. calc.py re-exports these names, so `calc.style_tilt is tilt.style_tilt`."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

TILT_HIGH, TILT_LOW = 65, 35
TILT_PARTS = [  # (field, name, wording when high, wording when low)
    ("prism_fundamental", "Growth & Profitability", "faster-growing, more profitable companies", "slower-growing, less profitable companies"),
    ("prism_valuation", "Valuation", "cheaper stocks", "more expensive stocks"),
    ("prism_quality", "Quality", "higher-quality companies", "lower-quality companies"),
    ("prism_risk", "Safety index", "lower-risk companies", "higher-risk companies"),
    ("prism_st_score", "Short-term technical view", "stocks in short-term uptrends", "stocks in short-term downtrends"),
    ("prism_lt_score", "Long-term technical view", "stocks in long-term uptrends", "stocks in long-term downtrends"),
]


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def _number(v: Any) -> float:
    """pd.to_numeric(errors="coerce") for one value: a number as a float, a numeric string as its number, anything else NaN."""
    if v is None or isinstance(v, bool):
        return math.nan if v is None else float(v)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            return math.nan
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def _known(v: Any) -> bool:
    """pandas notna on the raw column: None and NaN are missing, anything else (a string too) is there."""
    return not (v is None or (isinstance(v, float) and math.isnan(v)))


def _pairwise_sum(a: Sequence[float], lo: int, n: int) -> float:
    """numpy's pairwise summation of a float64 array (numpy/_core/src/umath/loops_utils.h.src, PW_BLOCKSIZE 128), so a mean matches pandas bit for bit."""
    if n < 8:
        res = 0.0
        for i in range(lo, lo + n):
            res += a[i]
        return res
    if n <= 128:
        r = [a[lo + j] for j in range(8)]
        i = 8
        while i < n - (n % 8):
            for j in range(8):
                r[j] += a[lo + i + j]
            i += 8
        res = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]))
        while i < n:
            res += a[lo + i]
            i += 1
        return res
    n2 = n // 2
    n2 -= n2 % 8
    return _pairwise_sum(a, lo, n2) + _pairwise_sum(a, lo + n2, n - n2)


def _mean(values: Sequence[float]) -> float:
    return _pairwise_sum(values, 0, len(values)) / len(values) if values else math.nan


def _median(values: Sequence[float]) -> float:
    v = sorted(x for x in values if not math.isnan(x))
    if not v:
        return math.nan
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


def _pct_ranks(values: Sequence[float]) -> List[float]:
    """pandas Series.rank(pct=True) * 100: average rank over ties, divided by the count of known values; NaN stays NaN."""
    known = sorted((x, i) for i, x in enumerate(values) if not math.isnan(x))
    n = len(known)
    out = [math.nan] * len(values)
    k = 0
    while k < n:
        e = k
        while e + 1 < n and known[e + 1][0] == known[k][0]:
            e += 1
        dups = e - k + 1
        rank = sum(range(k + 1, e + 2)) / dups
        for t in range(k, e + 1):
            out[known[t][1]] = rank / n * 100
        k = e + 1
    return out


def style_tilt(universe: Sequence[Dict[str, Any]], symbols: Sequence[str]) -> Dict[str, Any]:
    """Average Prism part percentile of the list within the rated (or provisional) universe, equal weights, names only. universe: one dict per
    rated or provisional company with 'symbol' and the prism_* fields of TILT_PARTS (None where a part is missing)."""
    rows = list(universe)
    if not rows or any("symbol" not in r for r in rows):
        raise KeyError("symbol")                                    # what pandas' set_index("symbol") raises
    order = [r["symbol"] for r in rows]
    pos = {s: i for i, s in enumerate(order)}
    columns = set().union(*(r.keys() for r in rows)) - {"symbol"}
    have = [s for s in symbols if s in pos]
    parts = []
    for field, name, high, low in TILT_PARTS:
        if field not in columns:
            parts.append({"part": name, "listAverage": None, "universeMedian": None, "avgPercentile": None, "lean": None, "wording": None, "stocks": 0})
            continue
        col = [_number(r.get(field)) for r in rows]
        pct = _pct_ranks(col)
        vals = [(pos[s], col[pos[s]]) for s in have if not math.isnan(col[pos[s]])]
        if not vals:
            parts.append({"part": name, "listAverage": None, "universeMedian": round(float(_median(col)), 1), "avgPercentile": None, "lean": None, "wording": None, "stocks": 0})
            continue
        avg_pct = float(_mean([pct[i] for i, _ in vals]))
        lean = "high" if avg_pct >= TILT_HIGH else "low" if avg_pct <= TILT_LOW else "typical"
        parts.append({"part": name, "listAverage": round(float(_mean([v for _, v in vals])), 1), "universeMedian": round(float(_median(col)), 1),
                      "avgPercentile": round_half_up(avg_pct), "lean": lean, "wording": high if lean == "high" else low if lean == "low" else None,
                      "stocks": int(len(vals))})
    first = TILT_PARTS[0][0]
    universe_n = sum(1 for r in rows if _known(r.get(first))) if first in columns else len(rows)
    return {"universe": int(universe_n), "notRated": [s for s in symbols if s not in pos], "parts": parts}


def tilt_sentence(parts: Sequence[Dict[str, Any]]) -> str:
    """'This list leans towards lower-risk and higher-quality companies, and stocks in short-term uptrends. Growth & profitability, valuation and the
    long-term trend are close to typical.' Built from the data; a lean is a comparison with other rated companies, never a verdict."""
    leaning = sorted((p for p in parts if p.get("lean") in ("high", "low")), key=lambda p: -abs(p["avgPercentile"] - 50))   # the strongest lean first
    typical = [p for p in parts if p.get("lean") == "typical"]
    if not leaning and not typical:
        return ""
    short = {"Growth & Profitability": "growth & profitability", "Valuation": "valuation", "Quality": "quality", "Safety index": "the safety index",
             "Short-term technical view": "the short-term trend", "Long-term technical view": "the long-term trend"}
    bits = []
    if leaning:
        words = [p["wording"] for p in leaning]
        companies = [w for w in words if w.endswith(("companies", "stocks")) and not w.startswith("stocks in")]
        stocks_in = [w for w in words if w.startswith("stocks in")]
        phrase = ""
        if companies:
            # "lower-risk and higher-quality companies" when several end in the same noun
            heads = [w.rsplit(" ", 1)[0] for w in companies]
            noun = companies[0].rsplit(" ", 1)[1]
            if all(w.rsplit(" ", 1)[1] == noun for w in companies):
                phrase = " and ".join(heads) + " " + noun if len(heads) < 3 else ", ".join(heads[:-1]) + " and " + heads[-1] + " " + noun
            else:
                phrase = " and ".join(companies)
        if stocks_in:
            phrase += (", and " if phrase else "") + " and ".join(stocks_in)
        bits.append(f"This list leans towards {phrase}.")
    if typical:
        names = [short[p["part"]] for p in typical]
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        verb = "is" if len(names) == 1 else "are"
        bits.append((joined[0].upper() + joined[1:]) + f" {verb} close to typical." if leaning else f"All parts are close to typical: {joined}.")
    return " ".join(bits)
