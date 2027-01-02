"""Task #621, pack 01 (Screen track record and Changes): GET /api/screener/presets/{id}/record, worked out only from the lists FinLit already saves after
every close (screen_runs, screen_snapshots and the spells' closing prices). No new nightly job: the lists are saved by the screens job since 11 Nov 2026.

  list_index     100 at the first saved close. From one saved close (t-1) to the next (t) it moves by the plain average of the price moves of the companies
                 on the t-1 list (equal amounts): a company still on the list at t uses the close saved with the t list; one that left at t uses its close
                 at t (screen_spells.close_left). A night with no saved list (12 Nov) carries the earlier list to the next saved close. A company with no close
                 on either side is left out of that step (never guessed), and the step says how many it priced.
  bench_index    NIFTY 500 on the same scale, from its closes on the saved days; null on a day whose close is not in yet (never carried forward).
  segments       one per set of rules: a new period starts on every day the screen's rules were updated, so no figure mixes two sets of rules.
  scope=top10    the same, with each saved list cut to its top 10 (position <= 10 as saved that night), on the lists that have a top 10.

The answer also carries what the page's Changes view and its "One company" record need (all from the same saved lists, so every figure agrees with the
date menu and the "Left the list" fold): each saved close's joins and leaves, the closes with no saved list, and today's members with their move since
they joined. Cached per close. Describes the past: a hypothetical record before costs and taxes, prices only, not annualised."""
from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import footing, savedlists
from .history import reason_now

log = logging.getLogger("finlit.presets.record")
TOP = 10
CACHE_S = 6 * 3600
CACHE_KEY = "p1:rec:v3:"      # v2 (task #659): the running period ends where NIFTY 500 does; v3: saved prices on today's footing
PRISM_KEYS = ("prism_final", "prism_label", "prism_status", "prism_fundamental", "prism_valuation", "prism_quality", "prism_risk", "prism_st_score", "prism_lt_score")


class Saved:
    """A screen's saved lists with the extra facts the record needs: each member's position, its name, and the close of the day it left."""

    def __init__(self, sl: savedlists.SavedLists, ranks: Dict[date, Dict[str, int]], names: Dict[str, str], left_close: Dict[Tuple[str, date], float],
                 reasons: Dict[Tuple[str, str], str], latest_rows: Optional[Dict[str, dict]] = None):
        self.sl, self.ranks, self.names, self.left_close, self.reasons = sl, ranks, names, left_close, reasons
        self.latest_rows = latest_rows or {}

    @property
    def days(self) -> List[date]:
        return self.sl.days


def make(runs: Sequence[Tuple[date, int, Any]], snaps: Sequence[Tuple[date, str, int, Optional[float], Optional[str]]],
         spells: Sequence[Tuple[str, date, Optional[float], Optional[str]]] = (), latest_rows: Optional[Dict[str, dict]] = None) -> Saved:
    """Pure: the saved lists from rows of screen_runs (session, n, registry), screen_snapshots (session, symbol, position, close, name) and the closed
    spells (symbol, left_on, close_left, left_reason)."""
    sl = savedlists.build(runs, [(d, s, c) for d, s, _, c, _ in snaps])
    ranks: Dict[date, Dict[str, int]] = {}
    names: Dict[str, str] = {}
    for d, s, k, _, nm in sorted(snaps, key=lambda r: r[0]):
        ranks.setdefault(d, {})[s] = int(k) if k is not None else 10 ** 6
        if nm:
            names[s] = nm
    left_close = {(s, d): float(c) for s, d, c, _ in spells if d is not None and c is not None and float(c) > 0}
    reasons = {(s, d.isoformat()): r for s, d, _, r in spells if d is not None and r}
    return Saved(sl, ranks, names, left_close, reasons, latest_rows)


async def load(store, preset_id: str, chips: str) -> Saved:
    async with store.pool.acquire() as conn:
        runs = await conn.fetch("SELECT session, n, registry FROM screen_runs WHERE preset_id=$1 AND chips=$2 ORDER BY session", preset_id, chips)
        snaps = await conn.fetch("SELECT session, symbol, rank, close, row->>'name' AS name FROM screen_snapshots WHERE preset_id=$1 AND chips=$2", preset_id, chips)
        spells = await conn.fetch("SELECT symbol, left_on, close_left, left_reason FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on IS NOT NULL", preset_id, chips)
        latest_rows: Dict[str, dict] = {}
        if runs:
            for r in await conn.fetch("SELECT symbol, row FROM screen_snapshots WHERE preset_id=$1 AND chips=$2 AND session=$3", preset_id, chips, runs[-1]["session"]):
                d = json.loads(r["row"]) if isinstance(r["row"], str) else dict(r["row"] or {})
                latest_rows[r["symbol"]] = {k: d.get(k) for k in PRISM_KEYS if d.get(k) is not None}
        fixed, breaks = await footing.read(conn, [(s["symbol"], s["session"], s["close"]) for s in snaps] + [(s["symbol"], s["left_on"], s["close_left"]) for s in spells])
    sv = make([(r["session"], r["n"], r["registry"]) for r in runs],
              [(s["session"], s["symbol"], s["rank"], fixed.get((s["symbol"], s["session"]), s["close"]), s["name"]) for s in snaps],
              [(s["symbol"], s["left_on"], fixed.get((s["symbol"], s["left_on"]), s["close_left"]), reason_now(s["left_reason"])) for s in spells], latest_rows)
    sv.sl.breaks = breaks
    return sv


# ------------------------------------------------------------------------------------------------------------------------------------------------ maths
def members(sv: Saved, d: date, top: Optional[int] = None) -> Dict[str, Optional[float]]:
    """The companies on D's saved list with the close saved with it; with `top`, only those at position <= top."""
    on = sv.sl.on(d)
    if top is None:
        return dict(on)
    rk = sv.ranks.get(d, {})
    return {s: c for s, c in on.items() if rk.get(s, 10 ** 6) <= top}


def close_at(sv: Saved, sym: str, d: date) -> Optional[float]:
    """A company's close at D: the one saved with D's list when it is on it, else the close of the day it left (D), else nothing."""
    on = sv.sl.on(d)
    if sym in on:
        return on[sym]
    return sv.left_close.get((sym, d))


def index_series(sv: Saved, top: Optional[int] = None) -> Tuple[List[float], List[int], List[int]]:
    """list_index on every saved day, with how many companies were held into each day and how many of them had both closes."""
    idx: List[float] = []
    held: List[int] = []
    priced: List[int] = []
    for k, d in enumerate(sv.days):
        if k == 0:
            idx.append(100.0)
            held.append(0)
            priced.append(0)
            continue
        prev = sv.days[k - 1]
        m = members(sv, prev, top)
        moves = []
        for s, c0 in m.items():
            c1 = close_at(sv, s, d)
            if c0 is not None and c0 > 0 and c1 is not None and c1 > 0 and not sv.sl.held(s, prev, d):      # an unchecked fall is never counted
                moves.append(c1 / c0 - 1.0)
        step = sum(moves) / len(moves) if moves else 0.0
        idx.append(idx[-1] * (1.0 + step))
        held.append(len(m))
        priced.append(len(moves))
    return idx, held, priced


def bench_series(days: Sequence[date], bench: Dict[str, float]) -> List[Optional[float]]:
    """NIFTY 500 on the same scale (100 at the first saved close), only from its closes on those very days: a day whose close is not in is None."""
    if not days:
        return []
    b0 = bench.get(days[0].isoformat())
    if not b0:
        return [None for _ in days]
    out: List[Optional[float]] = []
    for d in days:
        b = bench.get(d.isoformat())
        out.append(100.0 * b / b0 if b else None)
    return out


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return None if a is None or b is None or a <= 0 else round((b / a - 1.0) * 100.0, 3)


def dip(xs: Sequence[Optional[float]], upto: int) -> Optional[float]:
    """The biggest fall from a high, in percent (0 or below), over the values up to index `upto`."""
    peak, worst, seen = None, 0.0, False
    for v in xs[:upto + 1]:
        if v is None:
            continue
        seen = True
        peak = v if peak is None else max(peak, v)
        worst = min(worst, (v / peak - 1.0) * 100.0)
    return round(worst, 3) if seen else None


def last_index(xs: Sequence[Optional[float]]) -> int:
    for i in range(len(xs) - 1, -1, -1):
        if xs[i] is not None:
            return i
    return -1


def rule_periods(sv: Saved) -> List[Tuple[int, int]]:
    """(first, last) day index of each set of rules; a period ends on the day the next one starts (its list was chosen under the earlier rules)."""
    n = len(sv.days)
    cuts = [0] + [k for k in range(1, n) if sv.sl.rules_changed.get(sv.days[k])]
    return [(s, cuts[i + 1] if i + 1 < len(cuts) else n - 1) for i, s in enumerate(cuts)]


def segments(sv: Saved, idx: Sequence[float], bix: Sequence[Optional[float]]) -> List[dict]:
    out = []
    periods = rule_periods(sv)
    for s, e in periods:
        be = max((k for k in range(s, e + 1) if bix[k] is not None), default=-1)
        bench = pct(bix[s], bix[be]) if bix[s] is not None and be > s else None
        # task #659 (fault 45): the period still running ends where NIFTY 500 does, as the verdict and the chart do: "17 Dec to 28 Dec" stood beside a
        # NIFTY 500 that stops at 24 Dec, and the gap compared two different stretches of days
        if bench is not None and (s, e) == periods[-1]:
            e = be
        out.append({"from": sv.days[s].isoformat(), "to": sv.days[e].isoformat(), "lists": e - s, "list_pct": pct(idx[s], idx[e]) if e > s else None,
                    "bench_pct": bench, "bench_to": sv.days[be].isoformat() if bench is not None else None})
    return out


def summary(sv: Saved, idx: Sequence[float], bix: Sequence[Optional[float]], whole: Optional[Sequence[float]] = None) -> dict:
    """The verdict and the four tiles, like for like: the list and NIFTY 500 up to the last saved close NIFTY 500 has (it can be a day behind)."""
    n, ib = len(sv.days), last_index(bix)
    to = ib if ib > 0 else n - 1
    beat = steps = 0
    for k in range(1, ib + 1):
        if bix[k] is None or bix[k - 1] is None:
            continue
        steps += 1
        if idx[k] / idx[k - 1] > bix[k] / bix[k - 1]:
            beat += 1
    joins = leaves = 0
    for d in sv.days[1:]:
        j, l, _ = savedlists.joined_left(sv.sl, d)
        joins, leaves = joins + len(j), leaves + len(l)
    lp = pct(idx[0], idx[to]) if n > 1 else None
    bp = pct(bix[0], bix[ib]) if ib > 0 and bix[0] is not None else None
    out = {"list_pct": lp, "bench_pct": bp, "gap": round(lp - bp, 3) if lp is not None and bp is not None else None, "to": sv.days[to].isoformat() if n else None,
           "list_to": sv.days[-1].isoformat() if n else None, "list_pct_latest": pct(idx[0], idx[-1]) if n > 1 else None,
           "sessions": n - 1 if n else 0, "compared": steps, "beat": beat, "dip_list": dip(idx, to) if n > 1 else None, "dip_bench": dip(bix, ib) if ib > 0 else None,
           "joins": joins, "leaves": leaves, "per_close": round((joins + leaves) / (n - 1), 2) if n > 1 else None,
           "rule_changes": sum(1 for d in sv.days[1:] if sv.sl.rules_changed.get(d))}
    if whole is not None:
        out["whole_pct"] = pct(whole[0], whole[to]) if n > 1 else None
    return out


def changes(sv: Saved, bench: Dict[str, float]) -> List[dict]:
    """Every saved close, oldest first, with its joins and its leaves (why, since when, how many lists, the move while on it), as the "Left the list" fold
    works them out; the trading days with no saved list sit in between as not saved."""
    out: List[dict] = []
    for k, d in enumerate(sv.days):
        j, l, p = savedlists.joined_left(sv.sl, d)
        left = []
        for s in l:
            start, n_on = savedlists.run_start(sv.sl, s, p) if p else (None, 0)
            # task #660 (09-s27): the move while on it runs to the close of the day it left (screen_spells), as the list's index does; without that close,
            # to its last close on the list, and nothing (not 0.0%) when that is the close it joined at
            end, to = close_at(sv, s, d), d
            if end is None and p and start != p:
                end, to = sv.sl.on(p).get(s), p
            left.append({"symbol": s, "added_on": start.isoformat() if start else None, "lists_on": n_on,
                         "change_pct": sv.sl.move(s, start, sv.sl.on(start).get(s) if start else None, to, end),
                         **savedlists.held_note("change_note", sv.sl.held(s, start, to)),
                         "reason": sv.reasons.get((s, d.isoformat()))})
        out.append({"date": d.isoformat(), "count": sv.sl.counts.get(d, len(sv.sl.on(d))), "joined": j, "left": left, "rulesUpdated": bool(sv.sl.rules_changed.get(d)),
                    "first": k == 0, "saved": True})
    for d in savedlists.not_saved(sv.sl, bench):
        out.append({"date": d.isoformat(), "count": None, "joined": [], "left": [], "rulesUpdated": False, "first": False, "saved": False})
    return sorted(out, key=lambda r: r["date"])


def today_members(sv: Saved, bench: Dict[str, float], bench_last: Optional[date]) -> List[dict]:
    """Today's list, in its own order, each with its move since it joined (its current run, as the table's Since added) and NIFTY 500 over the same days up
    to NIFTY 500's last close; the FinLit Prism figures saved with today's list."""
    if not sv.days:
        return []
    d = sv.days[-1]
    rk = sv.ranks.get(d, {})
    out = []
    for s in sorted(sv.sl.on(d), key=lambda x: (rk.get(x, 10 ** 6), x)):
        added, n_on = savedlists.run_start(sv.sl, s, d)
        b0 = bench.get(added.isoformat()) if added else None
        b1 = bench.get(bench_last.isoformat()) if bench_last else None
        out.append({"symbol": s, "name": sv.names.get(s), "position": rk.get(s), "added_on": added.isoformat() if added else None, "lists_on": n_on,
                    "first": bool(added and added == sv.days[0]), "since_added_pct": sv.sl.move(s, added, sv.sl.on(added).get(s) if added else None, d, sv.sl.on(d).get(s)),
                    **savedlists.held_note("since_added_note", sv.sl.held(s, added, d)),
                    "bench_since_added_pct": pct(b0, b1) if added and bench_last and added < bench_last else None,
                    "bench_to": bench_last.isoformat() if bench_last and added and added < bench_last else None, **sv.latest_rows.get(s, {})})
    return out


def build_record(sv: Saved, bench: Dict[str, float], scope: str = "all", has_top: bool = False) -> dict:
    """The whole answer of /record for one screen (pure, so the tests check the maths on fixed lists)."""
    top = TOP if scope == "top10" else None
    idx, held, priced = index_series(sv, top)
    bix = bench_series(sv.days, bench)
    whole = index_series(sv)[0] if top else None
    rule_no, no = {}, 1
    for k, d in enumerate(sv.days):          # the rules each saved list was made with: 1, then one more on every rules-updated day
        no += 1 if k and sv.sl.rules_changed.get(d) else 0
        rule_no[k] = no
    ib = last_index(bix)
    points = []
    for k, d in enumerate(sv.days):
        pt = {"date": d.isoformat(), "list_index": round(idx[k], 4), "bench_index": round(bix[k], 4) if bix[k] is not None else None,
              "count": sv.sl.counts.get(d, len(sv.sl.on(d))), "rules": rule_no.get(k, 1), "held": held[k], "priced": priced[k]}
        if whole is not None:
            pt["whole_index"] = round(whole[k], 4)
        points.append(pt)
    bench_last = sv.days[ib] if ib >= 0 else None
    return {"scope": scope, "top10": has_top, "first": sv.days[0].isoformat() if sv.days else None, "latest": sv.days[-1].isoformat() if sv.days else None,
            "bench_last": bench_last.isoformat() if bench_last else None, "points": points, "segments": segments(sv, idx, bix) if sv.days else [],
            "summary": summary(sv, idx, bix, whole) if sv.days else None, "changes": changes(sv, bench), "members": today_members(sv, bench, bench_last),
            "names": sv.names}


async def cached(store, key: str, make_body) -> dict:
    """One answer per screen, options, scope, latest saved close and NIFTY 500's last close (cache per close); the page never waits for it twice."""
    try:
        hit = await store.redis.get(CACHE_KEY + key)
        if hit:
            return json.loads(hit)
    except Exception:
        log.warning("track record cache not read", exc_info=True)
    body = await make_body()
    try:
        await store.redis.set(CACHE_KEY + key, json.dumps(body, separators=(",", ":"), default=str), ex=CACHE_S)
    except Exception:
        log.warning("track record cache not written", exc_info=True)
    return body
