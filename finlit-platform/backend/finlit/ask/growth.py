"""Task #557 (the 6 Dec head-to-head, prompt Q5): a growth rate (CAGR) in a finished answer is worked out again from the financials tool's own
figures before the answer stands.

Asked for Reliance's FY21-FY26 EPS CAGR "adjusted for the 2024 1:1 bonus", the model halved FY21's EPS (Rs 36.33, already adjusted in FinLit's
financials) to Rs 18.17 and gave 26.9%; the figures give about 10.4%. The instructions and the tool now say the per-share figures are already
adjusted (service.SYSTEM, mcp/tools.PER_SHARE); this is the check behind them.

`claims(text, question)` finds each CAGR the answer states, with its years (FY21 to FY26, in the same line, else in the question) and what grew
(EPS, revenue or net profit, from the line, else the question). `problems(claims, series)` works each one out from the tool's figures,
(end / start) ^ (1 / years) - 1, and returns those more than TOLERANCE points off. `retry_note` asks the model to write the answer again with the
right figure and its working; `correction` is the line added when the rewrite is still off. Pure functions; the API (ask/api.py) reads the
figures with the same get_financials tool and runs the retry.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

TOLERANCE = 0.5          # percentage points: rounding and a one-decimal answer are never flagged
CAGR = re.compile(r"\bCAGR\b|compound(?:ed)? annual growth|compound(?:ed)? growth rate|annuali[sz]ed growth", re.I)
FY = re.compile(r"\bFY\s?'?(20\d{2}|\d{2})\b", re.I)
PCT = re.compile(r"([-−–]?)\s?(\d{1,3}(?:\.\d+)?)\s?%")
METRICS = (   # (row key in the financials, its name in a sentence, how it is written)
    ("eps", "EPS", re.compile(r"\bEPS\b|earnings per share", re.I)),
    ("revenue", "revenue", re.compile(r"\brevenues?\b|\bsales\b|top[- ]line", re.I)),
    ("net_profit", "net profit", re.compile(r"net profit|\bPAT\b|profit after tax|bottom[- ]line", re.I)),
)
NAME = {k: n for k, n, _ in METRICS}


@dataclass
class Claim:
    metric: str
    start: int           # financial years as two digits: 21 for FY21 (FY2021)
    end: int
    stated: float        # the percentage the answer gives
    line: str


@dataclass
class Problem:
    claim: Claim
    symbol: str
    first: float
    last: float
    years: int
    right: float         # percent


def _fy(s: str) -> int:
    return int(s) % 100


def _years(s: str) -> List[int]:
    return [_fy(m.group(1)) for m in FY.finditer(s)]


def _metric(s: str) -> Optional[str]:
    hits = [k for k, _, rx in METRICS if rx.search(s)]
    return hits[0] if len(hits) == 1 else None


def _segments(text: str) -> List[str]:
    return [p for line in text.splitlines() for p in re.split(r"(?<=[.;])\s+(?=[A-Z*])", line) if p.strip()]


def claims(text: str, question: str = "") -> List[Claim]:
    """Each CAGR the answer states with a percentage, its years and what grew. A line that does not say (and a question that does not either)
    is left alone: a figure is only checked when it is clear what it is."""
    out: List[Claim] = []
    q_years, q_metric = _years(question), _metric(question)
    for seg in _segments(text or ""):
        m = CAGR.search(seg)
        if not m:
            continue
        after = [p for p in PCT.finditer(seg) if p.start() >= m.start()]
        pct = after[0] if after else (list(PCT.finditer(seg))[-1:] or [None])[0]
        if pct is None:
            continue
        ys = _years(seg)
        if len(set(ys)) < 2:
            ys = q_years
        if len(set(ys)) < 2:
            continue
        metric = _metric(seg) or q_metric
        if not metric:
            continue
        stated = float(pct.group(2)) * (-1 if pct.group(1) else 1)
        out.append(Claim(metric, min(ys), max(ys), stated, seg.strip()))
    return out


def series(financials: Dict[str, Any]) -> Dict[str, Dict[int, float]]:
    """The yearly figures of a get_financials result ({"profitAndLoss": {"periods": ["FY21", ...], "rows": {"eps": [...]}}}) by row and year."""
    pl = (financials or {}).get("profitAndLoss") or {}
    periods = pl.get("periods") or []
    out: Dict[str, Dict[int, float]] = {}
    for key in NAME:
        vals = (pl.get("rows") or {}).get(key) or []
        row: Dict[int, float] = {}
        for p, v in zip(periods, vals):
            ys = _years(str(p))
            if ys and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                row[ys[0]] = float(v)
        if row:
            out[key] = row
    return out


def right_cagr(first: float, last: float, years: int) -> Optional[float]:
    if years <= 0 or first <= 0 or last <= 0:
        return None          # a loss at either end has no CAGR
    return ((last / first) ** (1 / years) - 1) * 100


def problems(found: Sequence[Claim], by_symbol: Dict[str, Dict[str, Dict[int, float]]]) -> List[Problem]:
    """The claims that the tool's figures do not bear out. With figures for more than one company, a claim is checked only when its line names
    one of them (by symbol), so a comparison of two companies is never checked against the wrong one."""
    out: List[Problem] = []
    for c in found:
        syms = list(by_symbol)
        if len(syms) > 1:
            syms = [s for s in syms if re.search(rf"\b{re.escape(s)}\b", c.line, re.I)]
        if len(syms) != 1:
            continue
        row = by_symbol[syms[0]].get(c.metric) or {}
        if c.start not in row or c.end not in row:
            continue
        years = c.end - c.start
        right = right_cagr(row[c.start], row[c.end], years)
        if right is None or abs(right - c.stated) <= TOLERANCE:
            continue
        out.append(Problem(c, syms[0], row[c.start], row[c.end], years, right))
    return out


def _amount(metric: str, v: float) -> str:
    return f"Rs {v:,.2f}" if metric == "eps" else f"Rs {v:,.0f} crore"


def working(p: Problem) -> str:
    c = p.claim
    return (f"{p.symbol} {NAME[c.metric]} went from {_amount(c.metric, p.first)} in FY{c.start:02d} to {_amount(c.metric, p.last)} in FY{c.end:02d}, "
            f"{p.years} years: ({p.last:g} / {p.first:g})^(1/{p.years}) - 1 = {p.right:.1f}% a year")


def retry_note(found: Sequence[Problem]) -> str:
    lines = "\n".join(f"- {working(p)}. The answer said {p.claim.stated:g}%." for p in found)
    return ("Check before this answer is sent: a growth rate in it does not match FinLit's own figures. FinLit's per-share figures are already "
            "adjusted for every later split, bonus and rights issue, so they are never adjusted again. Worked out from the financials tool:\n"
            f"{lines}\nWrite the whole answer again with these figures and this working. Keep everything else that is right, and do not add a stance "
            "or view that rested on the wrong figure.")


def correction(found: Sequence[Problem]) -> str:
    return "\n\n" + "\n".join(f"Checked against FinLit's figures: {working(p)} (per-share figures are already adjusted for splits and bonuses)."
                              for p in found)
