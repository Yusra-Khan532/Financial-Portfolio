"""Analogs and event studies (Global Desk Part 14b, docs/WORLD.md D85-D88): what FinLit's 35 sectors did, against the Nifty 500, in the sessions
after past episodes of a world series' sharp move, and around dated world events. Standard library only, so the GitHub Actions runner and the
server's reduced fallback run exactly the same arithmetic (Part 24's contract; Part 14a's factors.py gives the look-ahead rule `known`).

Analog triggers (TRIGGERS): rule-based episodes found in the factor series as they were known on the as-of date (factors.known, D67). For each
observation of the series, its move over the trigger's span (7 calendar days for "a week", 30 for "a month") is measured from the last observation
on or before that many days earlier (at most GRACE_DAYS more, so a gap in the series is never read as one move). An episode starts on the first
observation of a new crossing (a run of observations whose move passes the threshold, begun after the cooling-off below) and ends on the last
observation of that unbroken run; one that still passes it on the
last known observation is "open" (its end is not known yet) and is never used. Episodes of one trigger never overlap, and a cooling-off rule keeps
their sessions apart: after an episode ends, the next one may start only after both (a) COOL_DAYS calendar days and (b) the COOL_SESSIONS-th Indian
session after its end (when that session is beyond the as-of date, no further episode starts). So the t+20 sessions of one episode never reach the
next one.

Analog statistics: for each closed episode, each sector and each horizon h in HORIZONS, the sector's return over the h Indian sessions that start
after the episode's end (from the close of the last session on or before the end date to the close of the h-th session after it: a session on
the end date itself is never counted, so nothing overlaps the episode or looks ahead), less the Nifty 500's return over the same sessions (the
excess return, in per cent). Per trigger, sector and horizon: N, the median, the quartiles (the interquartile range), the mean and the share of
episodes with a positive excess. Below MIN_N episodes the row is "N too small": N and the sample period are kept, no figure. One more row per
trigger and horizon gives the Nifty 500's own return over the same sessions (measure "return").

Event studies: dated events (US FDA warning letters and import alerts naming an Indian pharma company; tariff announcements in the official wire;
global peers' guidance cuts, from tasks.py's export). Day 0 is the first Indian session whose close (15:30 IST) is at or after the item's time (a
date-only item: the first session on or after its date). Abnormal return on a session = the entity's return - beta x the Nifty 500's return, beta
the slope over EST_LEN sessions ending EST_GAP sessions before day 0 (at least EST_MIN pairs). CAR over the windows [0,+1], [0,+5] and [-1,+5]: the
sum of the abnormal returns. One event of a kind for an entity within EVENT_GAP sessions of the one before is the same event (merged). Per kind,
entity and window: N, the mean and median CAR, the share positive, the two-sided sign test, and placebo dates: PLACEBO_DRAWS draws of one random
non-event session per event (more than PLACEBO_EXCLUDE sessions from any event of the same kind on that entity, so no placebo window overlaps an
event's), seeded from the inputs hash, the kind and the entity (so the same inputs always draw the same dates), each giving a placebo mean CAR;
the placebo share is how often a placebo mean was at least as far from zero as the events' mean. When events are so frequent that fewer than
PLACEBO_MIN_POOL sessions lie away from them, no placebo share is given (the line says so). Below MIN_N events: "N too small", no figure.

Every figure describes what happened in the past after such episodes and around such events. None is a forecast, and none says that the episode or
the event moved the sector.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .factors import CA_GUARD, FACTORS, known

TASK = "analog-stats"
VERSION = 1
HORIZONS = (1, 5, 20)
MIN_N = 8                         # "N too small" below 8 episodes or events
GRACE_DAYS = 4                    # a span's base observation may be at most this many days older than the span (weekends, holidays)
COOL_DAYS = 30
COOL_SESSIONS = max(HORIZONS)
EST_LEN, EST_GAP, EST_MIN = 120, 10, 60
WINDOWS: Dict[str, Tuple[int, int]] = {"0_1": (0, 1), "0_5": (0, 5), "m1_5": (-1, 5)}
EVENT_GAP = 5
PLACEBO_DRAWS = 200
# a placebo session's widest window [-1,+5] may not overlap any event's: at least 7 sessions from every event of the kind on that series
PLACEBO_EXCLUDE = max(b for _, b in WINDOWS.values()) - min(a for a, _ in WINDOWS.values())
# fewer eligible sessions than this on a series (events so frequent that little time lies away from them): no placebo share, said in the line
PLACEBO_MIN_POOL = 100
IST = timezone(timedelta(hours=5, minutes=30))
CLOSE_MIN = 15 * 60 + 30          # India's close, 15:30 IST, in minutes
NOTE = ("Computed by FinLit from FinLit's own daily closes, the stored world series, the Nifty 500 history in FinLit's index store and the "
        "official and media items FinLit stores: what each sector did, against the Nifty 500, after past episodes and around past events, with N "
        "and the sample period. Past co-movement, not a forecast.")


@dataclass(frozen=True)
class Trigger:
    label: str          # a short name
    factor: str         # a key of factors.FACTORS (its store, publication lag and source)
    measure: str        # pct: per cent change of the level; bp: change in basis points (a yield in per cent x 100)
    span_days: int      # 7 (a week) or 30 (a month)
    threshold: float    # signed: a rise of at least +x, or a fall of at least -x
    phrase: str         # the episode in words, for the route's lines ("... when <phrase>")


TRIGGERS: Dict[str, Trigger] = {
    "brent_up_5pct_week": Trigger("Brent up 5% or more in a week", "brent", "pct", 7, 5.0, "Brent crude rose 5% or more within a week"),
    "brent_down_5pct_week": Trigger("Brent down 5% or more in a week", "brent", "pct", 7, -5.0, "Brent crude fell 5% or more within a week"),
    "us10y_up_25bp_week": Trigger("US 10-year yield up 25 bp or more in a week", "us10y", "bp", 7, 25.0,
                                  "the US 10-year Treasury yield rose 25 basis points or more within a week"),
    "us10y_down_25bp_week": Trigger("US 10-year yield down 25 bp or more in a week", "us10y", "bp", 7, -25.0,
                                    "the US 10-year Treasury yield fell 25 basis points or more within a week"),
    "rupee_down_2pct_month": Trigger("Rupee down 2% or more in a month", "usdinr", "pct", 30, 2.0,
                                     "the rupee weakened 2% or more within a month (rupees per dollar up 2% or more)"),
    "rupee_up_2pct_month": Trigger("Rupee up 2% or more in a month", "usdinr", "pct", 30, -2.0,
                                   "the rupee strengthened 2% or more within a month (rupees per dollar down 2% or more)"),
    "dollar_up_2pct_month": Trigger("Broad dollar up 2% or more in a month", "dxy", "pct", 30, 2.0,
                                    "the broad US dollar index rose 2% or more within a month"),
    "dollar_down_2pct_month": Trigger("Broad dollar down 2% or more in a month", "dxy", "pct", 30, -2.0,
                                      "the broad US dollar index fell 2% or more within a month"),
}
TRIGGER_FACTORS = tuple(sorted({t.factor for t in TRIGGERS.values()}))


@dataclass(frozen=True)
class EventKind:
    label: str          # plural, for "Over N <label>"
    singular: str
    what: str           # how events of this kind are found (tasks.py applies the rule to the stored items)
    targets: str        # what is measured: stock and its sector | every sector | the mapped sector
    identification: str  # checked | unverified (the matching rule's precision is not measured yet: the figures carry that note)


EVENT_KINDS: Dict[str, EventKind] = {
    "usfda": EventKind("US FDA warning letters and import alerts", "US FDA warning letter or import alert",
                       "an item whose headline names a US FDA warning letter or import alert and that Part 2's matcher linked to an Indian company "
                       "in FinLit's Pharma sector (a headline that says the letter or alert was lifted, closed or resolved is left out)",
                       "the named company, and the Pharma sector on the same dates", "checked"),
    "tariff": EventKind("tariff announcements", "tariff announcement",
                        "an official wire item that names a tariff (or a Section 232 or 301 action): USTR's releases, the White House's and USTR's "
                        "Federal Register documents, and the other official wires (EU, UK, WTO, India's PIB); routine anti-dumping and "
                        "countervailing notices are left out",
                        "every sector", "checked"),
    "peer_guidance_cut": EventKind("guidance cuts by global peers", "guidance cut by a global peer",
                                   "a media or official item linked by Part 2's matcher to a global peer company that FinLit maps to an Indian "
                                   "sector, whose headline says the company cut, lowered or trimmed its guidance, forecast or outlook",
                                   "the sector the peer is mapped to", "unverified"),
}
# The global peers whose guidance is read against an Indian sector (Part 2's xco: entities; decision D87). A peer may map to more than one sector.
PEER_SECTORS: Dict[str, Tuple[str, ...]] = {
    "xco:accenture": ("it_services",), "xco:cognizant": ("it_services",), "xco:ibm": ("it_services",), "xco:oracle": ("it_services",),
    "xco:pfizer": ("pharma",), "xco:novartis": ("pharma",), "xco:sanofi": ("pharma",), "xco:gsk": ("pharma",), "xco:abbott": ("pharma",),
    "xco:eli-lilly": ("pharma",), "xco:novo-nordisk": ("pharma",),
    "xco:toyota": ("autos",), "xco:suzuki": ("autos",), "xco:hyundai": ("autos",), "xco:volkswagen": ("autos",), "xco:tesla": ("autos",),
    "xco:byd": ("autos",), "xco:mazda": ("autos",),
    "xco:bosch": ("auto_ancillaries",), "xco:schaeffler": ("auto_ancillaries",), "xco:timken": ("auto_ancillaries",), "xco:skf": ("auto_ancillaries",),
    "xco:goodyear": ("auto_ancillaries",),
    "xco:unilever": ("fmcg",), "xco:nestle": ("fmcg",), "xco:pg": ("fmcg",), "xco:colgate": ("fmcg",),
    "xco:siemens-ag": ("capital_goods",), "xco:abb": ("capital_goods",), "xco:honeywell": ("capital_goods",), "xco:cummins": ("capital_goods",),
    "xco:hitachi-energy": ("capital_goods",), "xco:siemens-energy": ("capital_goods",),
    "xco:glencore": ("metals_mining",), "xco:bhp": ("metals_mining",), "xco:rio-tinto": ("metals_mining",), "xco:vale": ("metals_mining",),
    "xco:arcelormittal": ("metals_mining",),
    "xco:exxonmobil": ("upstream_oil_gas",), "xco:chevron": ("upstream_oil_gas",), "xco:shell": ("upstream_oil_gas",),
    "xco:totalenergies": ("upstream_oil_gas",), "xco:bp": ("upstream_oil_gas",), "xco:aramco": ("upstream_oil_gas",),
    "xco:basf": ("specialty_chemicals",), "xco:linde": ("specialty_chemicals",),
    "xco:whirlpool": ("consumer_durables",), "xco:lg-electronics": ("consumer_durables",),
}

TRIGGER_COLUMNS = ("trigger", "episode", "status", "start", "end", "base", "peak", "size", "start_move", "cool_until", "sessions_after")
STAT_COLUMNS = ("trigger", "entity_type", "entity", "horizon", "measure", "status", "n", "median", "q1", "q3", "hit_rate", "mean",
                "sample_start", "sample_end")
EVENT_STAT_COLUMNS = ("kind", "entity_type", "entity", "window", "status", "n", "mean", "median", "pos_share", "sign_p", "placebo_p",
                      "placebo_draws", "placebo_seed", "beta_median", "sample_start", "sample_end")
EVENT_COLUMNS = ("kind", "event", "day0", "published", "entity_type", "entity", "source", "item", "merged", "status", "beta", "est_n",
                 "car_0_1", "car_0_5", "car_m1_5")


def _r(x: Optional[float], nd: int = 4) -> Optional[float]:
    return None if x is None else round(x, nd)


# ------------------------------------------------------------------------------------------------ analog triggers
def moves(points: Sequence[Sequence[Any]], trig: Trigger) -> List[Tuple[str, Optional[float], Optional[str]]]:
    """(date, the move over the trigger's span ending on that date, the base observation's date) for every observation; None where no base
    observation lies within the span plus GRACE_DAYS."""
    ds = [str(p[0])[:10] for p in points]
    vs = [float(p[1]) for p in points]
    out: List[Tuple[str, Optional[float], Optional[str]]] = []
    for i, d in enumerate(ds):
        day = date.fromisoformat(d)
        lim = (day - timedelta(days=trig.span_days)).isoformat()
        j = bisect_right(ds, lim) - 1
        if j < 0 or ds[j] < (day - timedelta(days=trig.span_days + GRACE_DAYS)).isoformat():
            out.append((d, None, None))
            continue
        v0, v = vs[j], vs[i]
        if trig.measure == "pct":
            mv = (v / v0 - 1.0) * 100.0 if v0 > 0 else None
        else:
            mv = (v - v0) * 100.0
        out.append((d, mv, ds[j]))
    return out


def _passes(mv: Optional[float], trig: Trigger) -> bool:
    if mv is None:
        return False
    return mv >= trig.threshold - 1e-9 if trig.threshold > 0 else mv <= trig.threshold + 1e-9


def cool_until(end: str, days: Sequence[str]) -> Optional[str]:
    """The last date of the cooling-off after an episode that ended on `end`: the later of end + COOL_DAYS and the COOL_SESSIONS-th Indian session
    after the end. None when that session is not reached by the sessions known (the as-of date): no later episode starts before then."""
    k = bisect_right(days, end) + COOL_SESSIONS - 1
    if k >= len(days):
        return None
    return max((date.fromisoformat(end) + timedelta(days=COOL_DAYS)).isoformat(), days[k])


def episodes(points: Sequence[Sequence[Any]], trig: Trigger, days: Sequence[str]) -> List[Dict[str, Any]]:
    """The trigger's episodes in one series (already filtered to what was known on the as-of date), oldest first. Non-overlapping, with the
    cooling-off between them (module docstring)."""
    mv = moves(points, trig)
    out: List[Dict[str, Any]] = []
    i, blocked_after = 0, ""            # no episode may start on or before blocked_after
    while i < len(mv):
        d, m, base = mv[i]
        if not _passes(m, trig):
            i += 1
            continue
        j = i                           # a run: the unbroken observations that pass the threshold, i .. j
        while j + 1 < len(mv) and _passes(mv[j + 1][1], trig):
            j += 1
        if d > blocked_after:           # a run that began inside the cooling-off is not an episode (an episode starts with a new crossing)
            run = mv[i:j + 1]
            peak = max(run, key=lambda x: abs(x[1] or 0.0))
            closed = j + 1 < len(mv)
            end = mv[j][0]
            cu = cool_until(end, days) if closed else None
            out.append({"start": d, "end": end, "base": base, "peak": peak[0], "size": _r(peak[1], 4), "start_move": _r(m, 4),
                        "status": "closed" if closed else "open", "cool_until": cu,
                        "sessions_after": max(0, len(days) - bisect_right(days, end))})
            if not closed or cu is None:
                break
            blocked_after = cu
        i = j + 1
    return out


# ------------------------------------------------------------------------------------------------ analog statistics
def _after(days: Sequence[str], end: str) -> int:
    """Index of the last Indian session on or before `end` (the base close), or -1. A session more than GRACE_DAYS + 3 days before the end (a gap
    at the start of the sessions held) does not count as the base."""
    t0 = bisect_right(days, end) - 1
    if t0 < 0 or days[t0] < (date.fromisoformat(end) - timedelta(days=GRACE_DAYS + 3)).isoformat():
        return -1
    return t0


def excess(ret: Sequence[Optional[float]], bench: Sequence[Optional[float]], days: Sequence[str], end: str, h: int) -> Tuple[Optional[float], Optional[float]]:
    """(the sector's return over the h sessions after `end` less the Nifty 500's, the Nifty 500's own return), both in per cent; None where a
    session's figure is missing or the h-th session is beyond the sessions held."""
    t0 = _after(days, end)
    if t0 < 0 or t0 + h >= len(days):
        return None, None
    b0, bh = bench[t0], bench[t0 + h]
    if not b0 or not bh or b0 <= 0 or bh <= 0:
        return None, None
    idx = (bh / b0 - 1.0) * 100.0
    cum = 1.0
    for k in range(t0 + 1, t0 + h + 1):
        r = ret[k]
        if r is None:
            return None, idx
        cum *= 1.0 + r
    return (cum - 1.0) * 100.0 - idx, idx


def summarise(xs: Sequence[float]) -> Dict[str, Optional[float]]:
    """N, median, quartiles (the inclusive method: numpy's default linear interpolation), mean and the share above zero; no figure below MIN_N."""
    n = len(xs)
    if n < MIN_N:
        return {"status": "n_too_small", "n": n, "median": None, "q1": None, "q3": None, "hit_rate": None, "mean": None}
    q1, q2, q3 = statistics.quantiles(xs, n=4, method="inclusive")
    return {"status": "ok", "n": n, "median": _r(q2), "q1": _r(q1), "q3": _r(q3), "hit_rate": _r(sum(1 for x in xs if x > 0) / n, 4),
            "mean": _r(statistics.fmean(xs))}


def analog_rows(eps: Dict[str, List[Dict[str, Any]]], sectors: Dict[str, Dict[str, Any]], bench: Sequence[Optional[float]],
                days: Sequence[str]) -> List[list]:
    rows: List[list] = []
    for key in sorted(eps):
        closed = [e for e in eps[key] if e["status"] == "closed"]
        for h in HORIZONS:
            idx_vals, idx_ends = [], []
            per: Dict[str, Tuple[List[float], List[str]]] = {code: ([], []) for code in sectors}
            for e in closed:
                for code, s in sectors.items():
                    x, ix = excess(s["ret"], bench, days, e["end"], h)
                    if x is not None:
                        per[code][0].append(x)
                        per[code][1].append(e["end"])
                _, ix = excess([0.0] * len(days), bench, days, e["end"], h)
                if ix is not None:
                    idx_vals.append(ix)
                    idx_ends.append(e["end"])
            for code in sorted(per):
                xs, ends = per[code]
                s = summarise(xs)
                rows.append([key, "sector", code, h, "excess", s["status"], s["n"], s["median"], s["q1"], s["q3"], s["hit_rate"], s["mean"],
                             ends[0] if ends else None, ends[-1] if ends else None])
            s = summarise(idx_vals)
            rows.append([key, "index", "nifty500", h, "return", s["status"], s["n"], s["median"], s["q1"], s["q3"], s["hit_rate"], s["mean"],
                         idx_ends[0] if idx_ends else None, idx_ends[-1] if idx_ends else None])
    return rows


# ------------------------------------------------------------------------------------------------ event studies
def day0_index(days: Sequence[str], at: str, precision: str) -> int:
    """The first Indian session whose close is at or after the item's time (date-only: the first session on or after its date); len(days) when
    none is held yet."""
    if precision == "day" or len(at) <= 10:
        return bisect_left(days, at[:10])
    t = datetime.fromisoformat(at)
    t = (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(IST)
    d = t.date()
    key = d if t.hour * 60 + t.minute < CLOSE_MIN else d + timedelta(days=1)
    return bisect_left(days, key.isoformat())


class Series:
    """One entity's daily simple returns paired with the Nifty 500's, with prefix sums so that a beta over any span and a CAR over any window
    cost O(1) (the placebo draws ask hundreds of them)."""

    def __init__(self, r: Sequence[Optional[float]], m: Sequence[Optional[float]]):
        n = len(r)
        self.n = n
        self.c = [0] * (n + 1)
        self.sx = [0.0] * (n + 1)
        self.sy = [0.0] * (n + 1)
        self.sxx = [0.0] * (n + 1)
        self.sxy = [0.0] * (n + 1)
        for i in range(n):
            y, x = r[i], m[i]
            ok = y is not None and x is not None
            self.c[i + 1] = self.c[i] + (1 if ok else 0)
            self.sx[i + 1] = self.sx[i] + (x if ok else 0.0)
            self.sy[i + 1] = self.sy[i] + (y if ok else 0.0)
            self.sxx[i + 1] = self.sxx[i] + (x * x if ok else 0.0)
            self.sxy[i + 1] = self.sxy[i] + (x * y if ok else 0.0)

    def beta(self, j: int) -> Tuple[Optional[float], int]:
        """The slope of the entity's return on the Nifty 500's over the EST_LEN sessions ending EST_GAP sessions before session j."""
        lo, hi = j - EST_GAP - EST_LEN, j - EST_GAP          # sessions lo .. hi-1
        if lo < 1:
            return None, 0
        k = self.c[hi] - self.c[lo]
        if k < EST_MIN:
            return None, k
        sx, sy = self.sx[hi] - self.sx[lo], self.sy[hi] - self.sy[lo]
        sxx, sxy = self.sxx[hi] - self.sxx[lo], self.sxy[hi] - self.sxy[lo]
        var = sxx - sx * sx / k
        if var <= 1e-18:
            return None, k
        return (sxy - sx * sy / k) / var, k

    def car(self, j: int, beta: float, a: int, b: int) -> Optional[float]:
        """The sum of the abnormal returns over sessions j+a .. j+b, in per cent; None when a session in it lacks either return."""
        lo, hi = j + a, j + b + 1
        if lo < 1 or hi > self.n or self.c[hi] - self.c[lo] != hi - lo:
            return None
        return ((self.sy[hi] - self.sy[lo]) - beta * (self.sx[hi] - self.sx[lo])) * 100.0


def simple_returns(closes: Sequence[Optional[float]]) -> List[Optional[float]]:
    """Session-to-session simple returns of a close series (entry 0 None); a move beyond the corporate-action guard (factors.CA_GUARD log
    points) is a split or bonus and left out."""
    out: List[Optional[float]] = [None]
    for i in range(1, len(closes)):
        a, b = closes[i - 1], closes[i]
        if a is None or b is None or a <= 0 or b <= 0 or abs(math.log(b / a)) * 100.0 > CA_GUARD:
            out.append(None)
        else:
            out.append(b / a - 1.0)
    return out


def sign_p(k: int, m: int) -> Optional[float]:
    """Two-sided exact sign test: the chance of a split at least as uneven as k positive of m, if positive and negative were equally likely."""
    if m <= 0:
        return None
    lo = min(k, m - k)
    tail = sum(math.comb(m, i) for i in range(lo + 1)) / 2 ** m
    return min(1.0, 2.0 * tail)


def placebo_seed(digest: str, kind: str, etype: str, entity: str) -> int:
    """The placebo draws' seed for one kind and entity: from the inputs hash, so the same inputs draw the same dates (63 bits, fits a bigint)."""
    return int(hashlib.sha256(f"{digest}:{kind}:{etype}:{entity}".encode()).hexdigest()[:15], 16)


def _eligible(n: int, avoid: Sequence[int]) -> List[int]:
    lo, hi = EST_GAP + EST_LEN + 1, n - 1 - max(b for _, b in WINDOWS.values())
    bad = set()
    for j in avoid:
        bad.update(range(j - PLACEBO_EXCLUDE, j + PLACEBO_EXCLUDE + 1))
    return [j for j in range(max(lo, 1 - min(a for a, _ in WINDOWS.values())), hi + 1) if j not in bad]


def placebo(groups: Sequence[Tuple[Series, List[int]]], draws: int, seed: int) -> Dict[str, List[float]]:
    """`draws` placebo mean CARs per window: in each draw every event gets one random eligible session of its own series (no session within
    PLACEBO_EXCLUDE of any event of the kind on that series); a session whose beta or CAR cannot be worked out is drawn again (at most 5 times).
    None of them (empty lists) when a series has fewer than PLACEBO_MIN_POOL eligible sessions: a handful of left-over dates would not stand for
    "a random non-event date"."""
    rng = random.Random(seed)
    pools = [(s, _eligible(s.n, avoid)) for s, avoid in groups]
    out: Dict[str, List[float]] = {w: [] for w in WINDOWS}
    if any(len(pool) < PLACEBO_MIN_POOL for _, pool in pools):
        return out
    for _ in range(draws):
        sums = {w: 0.0 for w in WINDOWS}
        cnt = {w: 0 for w in WINDOWS}
        for s, pool in pools:
            if not pool:
                continue
            for _try in range(5):
                j = pool[rng.randrange(len(pool))]
                beta, _k = s.beta(j)
                if beta is None:
                    continue
                cars = {w: s.car(j, beta, a, b) for w, (a, b) in WINDOWS.items()}
                if any(v is None for v in cars.values()):
                    continue
                for w, v in cars.items():
                    sums[w] += v
                    cnt[w] += 1
                break
        for w in WINDOWS:
            if cnt[w]:
                out[w].append(sums[w] / cnt[w])
    return out


def _dedupe(evs: List[Dict[str, Any]]) -> None:
    """Events of one kind on one entity within EVENT_GAP sessions of the one kept before are the same event: the first is kept (merged counts
    the rest); evs is sorted by day 0."""
    last = None
    for e in evs:
        if last is not None and e["j"] - last["j"] <= EVENT_GAP:
            e["dup"] = True
            last["merged"] += 1
        else:
            e["dup"] = False
            last = e


def event_rows(export: Dict[str, Any], days: List[str], bench: Sequence[Optional[float]], digest: str,
               draws: int = PLACEBO_DRAWS) -> Tuple[List[list], List[list], Dict[str, Any]]:
    """(event statistics rows, event rows, notes). Every event must be dated on or before the as-of date (the last session held)."""
    m = simple_returns(bench)
    sectors = export.get("sectors") or {}
    closes = export.get("closes") or {}
    as_of = export.get("asOf") or (days[-1] if days else "")
    series_cache: Dict[Tuple[str, str], Optional[Series]] = {}

    def series(etype: str, entity: str) -> Optional[Series]:
        k = (etype, entity)
        if k not in series_cache:
            if etype == "sector" and entity in sectors:
                series_cache[k] = Series(sectors[entity]["ret"], m)
            elif etype == "stock" and entity in closes:
                series_cache[k] = Series(simple_returns(closes[entity]), m)
            else:
                series_cache[k] = None
        return series_cache[k]

    # the events, each with the targets it is measured on: (stats entity type, stats entity, series type, series entity)
    raw = sorted((dict(e) for e in export.get("events") or [] if e.get("kind") in EVENT_KINDS),
                 key=lambda e: (e["kind"], str(e.get("at")), str(e.get("entity")), int(e.get("item") or 0)))
    per_kind: Dict[str, List[Dict[str, Any]]] = {}
    before = 0
    for e in raw:
        if str(e.get("at"))[:10] > as_of:
            continue
        if not days or str(e.get("at"))[:10] < days[0]:     # dated before the first session held: no day 0 can be found, so not measured
            before += 1
            continue
        e["j"] = day0_index(days, str(e["at"]), str(e.get("precision") or "minute"))
        e["merged"] = 0
        per_kind.setdefault(e["kind"], []).append(e)
    targets: Dict[Tuple[str, str, str], List[Tuple[Dict[str, Any], Series, str]]] = {}
    ev_out: List[list] = []
    for kind in sorted(per_kind):
        evs = per_kind[kind]
        # one event per kind and entity within EVENT_GAP sessions (for a tariff the entity is the market)
        by_ent: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for e in evs:
            by_ent.setdefault((e.get("entityType") or "market", e.get("entity") or "market"), []).append(e)
        kept: List[Dict[str, Any]] = []
        for k in sorted(by_ent):
            grp = sorted(by_ent[k], key=lambda e: (e["j"], str(e.get("at")), int(e.get("item") or 0)))
            _dedupe(grp)
            kept += [e for e in grp if not e["dup"]]
        kept.sort(key=lambda e: (e["j"], str(e.get("entity")), int(e.get("item") or 0)))
        for no, e in enumerate(kept, 1):
            pending = e["j"] >= len(days)
            own = None
            if kind == "usfda":
                tg = [("stocks", "named", "stock", e["entity"])] + ([("sector", e["sector"], "sector", e["sector"])] if e.get("sector") else [])
                own = ("stock", e["entity"])
            elif kind == "tariff":
                tg = [("sector", code, "sector", code) for code in sorted(sectors)]
            else:
                tg = [("sector", e["entity"], "sector", e["entity"])]
                own = ("sector", e["entity"])
            beta = est_n = None
            s_own = series(*own) if own else None
            cars: Dict[str, Optional[float]] = {w: None for w in WINDOWS}
            if s_own is not None and not pending:
                beta, est_n = s_own.beta(e["j"])
                if beta is not None:
                    cars = {w: s_own.car(e["j"], beta, a, b) for w, (a, b) in WINDOWS.items()}
            status = ("pending" if pending else "no_prices" if own and s_own is None else "short_history" if own and beta is None else "used")
            ev_out.append([kind, no, days[e["j"]] if not pending else None, str(e["at"])[:10], e.get("entityType") or "market",
                           e.get("entity") or "market", str(e.get("source") or "")[:60], int(e.get("item") or 0), e["merged"], status,
                           _r(beta, 4), est_n if est_n else None, _r(cars["0_1"]), _r(cars["0_5"]), _r(cars["m1_5"])])
            if pending:
                continue
            for st, sent, set_, sen in tg:
                s = series(set_, sen)
                if s is not None:
                    targets.setdefault((kind, st, sent), []).append((e, s, sen))
    rows: List[list] = []
    no_placebo = 0
    notes: Dict[str, Any] = {}
    for (kind, st, sent) in sorted(targets):
        items = targets[(kind, st, sent)]
        # the sector of a stock event, or every sector for a tariff: one event per date on that series (EVENT_GAP)
        seen: Dict[str, int] = {}
        uniq = []
        for e, s, sen in sorted(items, key=lambda x: (x[0]["j"], x[2])):
            if sen in seen and e["j"] - seen[sen] <= EVENT_GAP:
                continue
            seen[sen] = e["j"]
            uniq.append((e, s, sen))
        got: Dict[str, List[Tuple[float, str]]] = {w: [] for w in WINDOWS}
        betas: List[float] = []
        for e, s, _sen in uniq:
            beta, _k = s.beta(e["j"])
            if beta is None:
                continue
            betas.append(beta)
            for w, (a, b) in WINDOWS.items():
                v = s.car(e["j"], beta, a, b)
                if v is not None:
                    got[w].append((v, days[e["j"]]))
        seed = placebo_seed(digest, kind, st, sent)
        enough = any(len(got[w]) >= MIN_N for w in WINDOWS)
        plac: Dict[str, List[float]] = {w: [] for w in WINDOWS}
        if enough and draws > 0:
            groups: Dict[int, Tuple[Series, List[int]]] = {}
            for e, s, _sen in uniq:
                groups.setdefault(id(s), (s, []))[1].append(e["j"])
            evs_series = [(s, sorted(js)) for s, js in groups.values()]
            per_event = [(s, js) for s, js in evs_series for _ in js]
            plac = placebo(per_event, draws, seed)
        for w in WINDOWS:
            vals = [v for v, _ in got[w]]
            dts = [d for _, d in got[w]]
            n = len(vals)
            start, end = (min(dts), max(dts)) if dts else (None, None)
            if n < MIN_N:
                rows.append([kind, st, sent, w, "n_too_small", n, None, None, None, None, None, None, None, None, start, end])
                continue
            mean = statistics.fmean(vals)
            pos = sum(1 for v in vals if v > 0)
            nz = sum(1 for v in vals if v != 0)
            pl = plac[w]
            pp = (1 + sum(1 for x in pl if abs(x) >= abs(mean) - 1e-12)) / (len(pl) + 1) if pl else None
            if not pl:
                no_placebo += 1
            rows.append([kind, st, sent, w, "ok", n, _r(mean), _r(statistics.median(vals)), _r(pos / n), _r(sign_p(pos, nz), 6), _r(pp, 6),
                         len(pl) if pl else None, seed if pl else None, _r(statistics.median(betas), 4) if betas else None, start, end])
    notes["events"] = {k: sum(1 for r in ev_out if r[0] == k) for k in EVENT_KINDS}
    notes["used"] = {k: sum(1 for r in ev_out if r[0] == k and r[9] == "used") for k in EVENT_KINDS}
    notes["beforeSessions"] = before
    notes["noPlacebo"] = no_placebo
    return rows, ev_out, notes


# ------------------------------------------------------------------------------------------------ the snapshot
def _canon_events(evs: Sequence[Dict[str, Any]]) -> List[list]:
    return sorted([[str(e.get("kind")), str(e.get("entityType") or "market"), str(e.get("entity") or "market"), str(e.get("sector") or ""),
                    str(e.get("at")), str(e.get("precision") or "minute"), str(e.get("source") or ""), int(e.get("item") or 0)] for e in evs])


def inputs_hash(export: Dict[str, Any]) -> str:
    """SHA-256 of everything the figures depend on (method version, as of, scope, sessions, the trigger series and their settings, sector returns,
    the Nifty 500's closes, the events and the companies' closes), in a canonical form: the same inputs give the same snapshot id (D88)."""
    core = {"version": VERSION, "asOf": export.get("asOf"), "scope": export.get("scope", "full"), "days": list(export.get("days") or []),
            "draws": int(export.get("placeboDraws") or PLACEBO_DRAWS),
            "factors": {k: {"kind": f.get("kind"), "lag": int(f.get("lag", 0)), "pubLag": int(f.get("pubLag", 0)), "points": f.get("points")}
                        for k, f in sorted((export.get("factors") or {}).items()) if k in TRIGGER_FACTORS},
            "sectors": {k: s.get("ret") for k, s in sorted((export.get("sectors") or {}).items())},
            "bench": list((export.get("bench") or {}).get("closes") or []),
            "events": _canon_events(export.get("events") or []),
            "closes": {k: v for k, v in sorted((export.get("closes") or {}).items())}}
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def snapshot_id(as_of: Optional[str], digest: str) -> str:
    return f"an-{(as_of or '00000000').replace('-', '')}-{digest[:12]}"


def compute(export: Dict[str, Any]) -> Dict[str, Any]:
    """The export (tasks.py, export_analog_stats) in, the results payload out (without run id and runner, which the caller adds). Deterministic:
    triggers, sectors, kinds and windows in sorted order, every figure rounded, placebo draws seeded from the inputs hash."""
    days: List[str] = list(export.get("days") or [])
    as_of = export.get("asOf")
    cut = date.fromisoformat(as_of) if as_of else None
    bench = list((export.get("bench") or {}).get("closes") or [])
    bench = (bench + [None] * len(days))[:len(days)]
    sectors = {k: {**s, "ret": (list(s.get("ret") or []) + [None] * len(days))[:len(days)]} for k, s in (export.get("sectors") or {}).items()}
    digest = inputs_hash(export)
    eps: Dict[str, List[Dict[str, Any]]] = {}
    trig_rows: List[list] = []
    fmeta: Dict[str, Any] = {}
    for k in TRIGGER_FACTORS:
        f = (export.get("factors") or {}).get(k) or {}
        pts = known(f.get("points") or [], cut, int(f.get("pubLag", FACTORS[k].pub_lag))) if cut else list(f.get("points") or [])
        fmeta[k] = {"label": FACTORS[k].label, "source": f.get("source"), "pubLag": int(f.get("pubLag", FACTORS[k].pub_lag)),
                    "observations": len(pts), "first": pts[0][0] if pts else None, "last": pts[-1][0] if pts else None, "points": pts}
    for key, t in sorted(TRIGGERS.items()):
        eps[key] = episodes(fmeta[t.factor]["points"], t, days)
        for no, e in enumerate(eps[key], 1):
            trig_rows.append([key, no, e["status"], e["start"], e["end"], e["base"], e["peak"], e["size"], e["start_move"], e["cool_until"],
                              e["sessions_after"]])
    for f in fmeta.values():
        f.pop("points")
    rows = analog_rows(eps, sectors, bench, days)
    draws = int(export.get("placeboDraws") or PLACEBO_DRAWS)
    ev_stats, ev_rows, notes = event_rows({**export, "sectors": sectors}, days, bench, digest, draws)
    bmeta = export.get("bench") or {}
    return {"task": TASK, "version": VERSION, "scope": export.get("scope", "full"), "asOf": as_of, "snapshotId": snapshot_id(as_of, digest),
            "inputsHash": digest, "horizons": list(HORIZONS), "windows": list(WINDOWS), "minN": MIN_N,
            "triggerColumns": list(TRIGGER_COLUMNS), "triggers": trig_rows, "columns": list(STAT_COLUMNS), "rows": rows,
            "eventStatColumns": list(EVENT_STAT_COLUMNS), "eventStats": ev_stats, "eventColumns": list(EVENT_COLUMNS), "events": ev_rows,
            "factors": fmeta, "benchmark": {"source": bmeta.get("source"), "first": bmeta.get("first"), "last": bmeta.get("last"),
                                            "sessions": sum(1 for v in bench if v)},
            "placeboDraws": draws, "notes": notes,
            "inputs": {"sectors": len(sectors), "stocks": len(export.get("closes") or {}), "days": len(days), "events": len(export.get("events") or [])}}
