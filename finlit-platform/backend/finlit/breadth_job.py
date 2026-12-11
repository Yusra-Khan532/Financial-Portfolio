"""Market breadth, the nightly job (Phase 2 pack 01, task #632; command `refresh-breadth`, job `breadth`).

After each sector build it counts, for every session of the past year, the stocks Sector Pulse scans that:
  - closed above their own SIMPLE 20-, 50- and 200-day average (the plain average of the last N adjusted closes; owner's decision of 9 Dec 2026,
    FINDINGS § 3). "Rising" is the 20-day one, the meaning the page already gives the word;
  - rose or fell (close above / below the previous close; unchanged counts in neither);
  - made a new 52-week high or low (the session's high above the highest high of the previous 52 weeks, the low below the lowest low).

Who is counted (owner's decision of 9 Dec 2026, FINDINGS § 1): the members of today's Sector Pulse groups with a reading, the stocks the page scans. Each past
session counts the stocks that met the universe rules THAT day (the sector engine's own membership, month by month), so a stock that joined later is not counted
before it joined. Prices are the sector engine's own (NSE's daily files from FinLit's store, adjusted for splits, bonuses and rights).

It reads the price panel the sector job has just cached (memory-mapped) and the live release's board for the group names; it writes only new sessions to
market_breadth_days (a stored session is never recounted, so a re-run for a past close gives the same row; `--rebuild` recounts) and the latest session's
company-size figures to market_breadth_runs. The website reads the two tables (finlit/breadth.py). numpy and pandas are imported only here, in the job process.
"""
from __future__ import annotations

import asyncio
import calendar
import json
import logging
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from . import sector_data as sd
from . import sizes as site_sizes

log = logging.getLogger("finlit.breadth")

AVERAGES = (20, 50, 200)
SPARK_SESSIONS = 60            # the company-size table's last column: the last 60 sessions
BANDS = (("large", "Large"), ("mid", "Mid"), ("small", "Small"), ("micro", "Micro"))   # the site's one size rule (finlit/sizes.py)
WEEKS_52 = 364                 # days in the 52-week look-back
LOOK_BACK = 400                # sessions read before the year shown: 200 closes for the longest average (more where a stock missed days) and 52 weeks of highs


class Behind(Exception):
    """The price panel and the live sector board are not on the same session (the sector job is still building)."""


# ------------------------------------------------------------------------------------------------ dates
def month_before(d: date) -> date:
    """The same date a month earlier (31 Mar -> 28 or 29 Feb)."""
    y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def year_before(d: date) -> date:
    try:
        return d.replace(year=d.year - 1)
    except ValueError:                 # 29 Feb
        return d.replace(year=d.year - 1, day=28)


def session_on_or_before(dates: Sequence[date], target: date) -> Optional[int]:
    """Index of the last session on or before `target`, or None."""
    best = None
    for i, d in enumerate(dates):
        if d <= target:
            best = i
        else:
            break
    return best


# ------------------------------------------------------------------------------------------------ the counting (pure numpy; tested on small arrays)
def stock_flags(dates, close, high, low):
    """For one stock over the calendar (arrays of length T, nan where it did not trade): per session, whether it closed above its simple 20/50/200-day average
    (None where it has fewer closes than the average needs), rose, fell, made a new 52-week high or low. The averages use the stock's own last N closes (days
    it traded), so a holiday or a suspension does not shorten them."""
    import numpy as np
    import pandas as pd
    T = len(close)
    out = {k: np.zeros(T, bool) for k in ("a20", "a50", "a200", "h20", "h50", "h200", "rose", "fell", "hi", "lo")}
    ok = ~np.isnan(close)
    if not ok.any():
        return out
    idx = np.where(ok)[0]
    c = close[ok].astype(float)
    csum = np.concatenate([[0.0], np.cumsum(c)])
    k = np.arange(1, len(c) + 1)
    for n in AVERAGES:
        has = k >= n
        sma = np.full(len(c), np.nan)
        sma[has] = (csum[n:] - csum[:-n])[: has.sum()] / n
        above = np.zeros(len(c), bool)
        above[has] = c[has] > sma[has]
        out[f"a{n}"][idx] = above
        out[f"h{n}"][idx] = has
    prev = np.concatenate([[np.nan], c[:-1]])
    with np.errstate(invalid="ignore"):
        out["rose"][idx] = c > prev
        out["fell"][idx] = c < prev
    h = np.where(np.isnan(high[ok]), c, high[ok].astype(float))
    lo = np.where(np.isnan(low[ok]), c, low[ok].astype(float))
    when = pd.DatetimeIndex(pd.to_datetime(np.asarray(dates)[ok]))
    hi_prev = pd.Series(h, index=when).rolling(f"{WEEKS_52}D", closed="left").max().to_numpy()
    lo_prev = pd.Series(lo, index=when).rolling(f"{WEEKS_52}D", closed="left").min().to_numpy()
    full = (when - when[0]) >= pd.Timedelta(days=WEEKS_52)          # a full 52 weeks of prices before the session
    with np.errstate(invalid="ignore"):
        out["hi"][idx] = full & (h > hi_prev)
        out["lo"][idx] = full & (lo < lo_prev)
    return out


def count_sessions(dates, close, high, low, member, start: int) -> Dict[str, Any]:
    """Counts per session from `start` to the last. close/high/low: T x M adjusted prices (nan when not traded); member: T x M bool (the stock was counted
    that day). Returns {"rows": [...], "flags": per-stock flag matrices, "act": T x M bool}."""
    import numpy as np
    T, M = close.shape
    F = {k: np.zeros((T, M), bool) for k in ("a20", "a50", "a200", "h200", "rose", "fell", "hi", "lo")}
    for j in range(M):
        f = stock_flags(dates, close[:, j], high[:, j], low[:, j])
        for k in F:
            F[k][:, j] = f[k]
    act = np.asarray(member, bool) & ~np.isnan(close)
    rows = []
    for t in range(start, T):
        a = act[t]
        n = int(a.sum())
        rows.append({"d": str(dates[t])[:10], "n": n, "a20": int((a & F["a20"][t]).sum()), "a50": int((a & F["a50"][t]).sum()),
                     "a200": int((a & F["a200"][t]).sum()), "n200": int((a & F["h200"][t]).sum()), "rose": int((a & F["rose"][t]).sum()),
                     "fell": int((a & F["fell"][t]).sum()), "hi52": int((a & F["hi"][t]).sum()), "lo52": int((a & F["lo"][t]).sum())})
    return {"rows": rows, "flags": F, "act": act}


def size_rows(dates, flags, act, band_of: Sequence[Optional[str]], month_ago_i: Optional[int]) -> List[Dict[str, Any]]:
    """The latest session's figures by company size (band per stock, None when it has no market value), with the 50-day share a month earlier and over the
    last SPARK_SESSIONS sessions (same bands throughout)."""
    import numpy as np
    T = act.shape[0]
    bands = np.array([b or "" for b in band_of])
    out = []
    for key, _word in BANDS:
        sel = bands == key
        a = act[-1] & sel
        n = int(a.sum())

        def pct(t, sel=sel):
            x = act[t] & sel
            m = int(x.sum())
            return round(100.0 * int((x & flags["a50"][t]).sum()) / m, 1) if m else None
        out.append({"band": key, "n": n, "a20": int((a & flags["a20"][-1]).sum()), "a50": int((a & flags["a50"][-1]).sum()),
                    "a200": int((a & flags["a200"][-1]).sum()), "n200": int((a & flags["h200"][-1]).sum()),
                    "rose": int((a & flags["rose"][-1]).sum()), "fell": int((a & flags["fell"][-1]).sum()),
                    "hi52": int((a & flags["hi"][-1]).sum()), "lo52": int((a & flags["lo"][-1]).sum()),
                    "a50_month_ago_pct": pct(month_ago_i) if month_ago_i is not None else None,
                    "a50_3m_pct": [pct(t) for t in range(max(0, T - SPARK_SESSIONS), T)]})
    return out


# ------------------------------------------------------------------------------------------------ the engine side
def compute(nse: Path, group_names: List[str], as_of: str, mcaps: Dict[str, float], progress: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    """Opens the sector engine on the NSE folder (the panel the sector job cached), checks it ends on `as_of`, and counts the past year. `progress` is told
    each stage as it starts (11 Dec 2026: a run reached its time limit and nothing said where; the job records the stage so the next one says)."""
    step = progress or (lambda _s: None)
    step("opening the sector engine on the price files")
    import sys
    import numpy as np
    backend = str(Path(__file__).resolve().parents[1])           # the folder that holds both finlit/ and finlit_technicals/ (as sector_job.py does)
    if backend not in sys.path:
        sys.path.insert(0, backend)
    from finlit_technicals import NseHistory, SectorEngine
    src = NseHistory(Path(nse))
    eng = SectorEngine(src, lean=True)          # the sector job's own settings (finlit_technicals/staged.py _open)
    eng._build()
    p = eng.panel
    step("counting the stocks")
    dates = [d.date() for d in p.dates]
    pos = next((i for i in range(len(dates) - 1, -1, -1) if str(dates[i]) == as_of), None)
    if pos is None:
        raise Behind(f"the price files end on {dates[-1] if dates else 'no day'} but the sector board is for {as_of}")
    end = pos + 1     # the files can already hold a newer session (a sector run that refreshed the prices and has not published its board yet): count to the board's
    dates = dates[:end]
    cols = sorted({j for nm in group_names for j in eng.groups.get(nm, [])})
    if not cols:
        raise LookupError("none of the board's groups is in the price files")
    keys = [p.keys[j] for j in cols]
    last = dates[-1]
    start = next(i for i, d in enumerate(dates) if d > year_before(last))
    lo_t = max(0, start - LOOK_BACK)          # enough sessions before the year for a 200-day average and a 52-week high; the older ones are never read
    close = np.column_stack([p.adj_col(j)[lo_t:end] for j in cols]).astype(float)
    cum = np.column_stack([np.asarray(p.cum[lo_t:end, j], float) for j in cols])
    high = np.asarray(p.high[lo_t:end, cols], float) * cum
    low = np.asarray(p.low[lo_t:end, cols], float) * cum
    del cum
    member = np.asarray(eng.member[lo_t:end, cols], bool)
    dates = dates[lo_t:]
    start -= lo_t
    res = count_sessions(np.array(dates, dtype="datetime64[D]"), close, high, low, member, start)
    step("sorting the stocks by company size")
    caps = eng.universe.inputs.get("caps")
    band_of: List[Optional[str]] = []
    unsized = 0
    for k, j in zip(keys, cols):
        v = mcaps.get(k.upper())
        if (v is None or not v > 0) and caps is not None and caps[-1, j] == caps[-1, j]:
            v = float(caps[-1, j])               # AMFI's figure (the universe rule's own) when the store has no market value
        b = site_sizes.size_of(v)
        band_of.append(b.lower() if b else None)
    mi = session_on_or_before(dates, month_before(last))
    sizes = size_rows(dates, res["flags"], res["act"], band_of, mi)
    unsized = int((res["act"][-1] & np.array([b is None for b in band_of])).sum())
    return {"as_of": as_of, "rows": res["rows"], "traded": int(res["act"][-1].sum()), "month_ago": str(dates[mi]) if mi is not None else None,
            "sizes": sizes, "unsized": unsized, "stocks": len(cols)}


# ------------------------------------------------------------------------------------------------ the job
MCAP_SQL = ("SELECT upper(c.nse_code) AS sym, COALESCE(NULLIF(l.market_cap, 0), x.market_cap)::float8 AS mcap FROM companies c "
            "LEFT JOIN listing_quotes l ON l.symbol = c.symbol "
            "LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = c.symbol AND market_cap > 0 ORDER BY updated_at DESC LIMIT 1) x ON true "
            "WHERE c.nse_code <> ''")


MCAP_TIMEOUT_S = 120.0


async def market_caps(store) -> Dict[str, float]:
    """Each NSE symbol's market value at the latest close (Rs crore), as the rest of the site reads it (search, screener)."""
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(MCAP_SQL, timeout=MCAP_TIMEOUT_S)     # 11 Dec 2026: bounded, so a slow database falls back to AMFI's figure
    except Exception as exc:  # noqa: BLE001 - without them the sizes come from AMFI's figure alone
        log.warning("breadth: market values not read (%s)", type(exc).__name__)
        return {}
    return {r["sym"]: float(r["mcap"]) for r in rows if r["mcap"]}


async def stored_as_of(store) -> Optional[str]:
    async with store.pool.acquire() as conn:
        v = await conn.fetchval("SELECT max(as_of) FROM market_breadth_runs")
    return v.isoformat() if v else None


INSERT_NEW = ("INSERT INTO market_breadth_days (d, n, a20, a50, a200, n200, rose, fell, hi52, lo52) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) "
              "ON CONFLICT (d) DO NOTHING")
INSERT_REBUILD = ("INSERT INTO market_breadth_days (d, n, a20, a50, a200, n200, rose, fell, hi52, lo52) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) "
                  "ON CONFLICT (d) DO UPDATE SET n = EXCLUDED.n, a20 = EXCLUDED.a20, a50 = EXCLUDED.a50, a200 = EXCLUDED.a200, n200 = EXCLUDED.n200, "
                  "rose = EXCLUDED.rose, fell = EXCLUDED.fell, hi52 = EXCLUDED.hi52, lo52 = EXCLUDED.lo52, made_at = now()")


async def save(store, res: Dict[str, Any], rebuild: bool = False) -> int:
    """Writes the sessions not stored yet (all of them with rebuild) and the run's row. Returns how many sessions were written."""
    rows = [(date.fromisoformat(r["d"]), r["n"], r["a20"], r["a50"], r["a200"], r["n200"], r["rose"], r["fell"], r["hi52"], r["lo52"]) for r in res["rows"]]
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            before = await conn.fetchval("SELECT count(*) FROM market_breadth_days")
            await conn.executemany(INSERT_REBUILD if rebuild else INSERT_NEW, rows)
            after = await conn.fetchval("SELECT count(*) FROM market_breadth_days")
            await conn.execute("INSERT INTO market_breadth_runs (as_of, traded, month_ago, sizes, unsized) VALUES ($1, $2, $3, $4::jsonb, $5) "
                               "ON CONFLICT (as_of) DO UPDATE SET traded = EXCLUDED.traded, month_ago = EXCLUDED.month_ago, sizes = EXCLUDED.sizes, "
                               "unsized = EXCLUDED.unsized, made_at = now()",
                               date.fromisoformat(res["as_of"]), res["traded"], date.fromisoformat(res["month_ago"]) if res.get("month_ago") else None,
                               json.dumps(res["sizes"]), res.get("unsized", 0))
    return len(rows) if rebuild else int(after) - int(before)


def board_groups(rel: Path) -> tuple:
    """(date, group names) of the live Industries board: the groups with a reading."""
    board = sd.read_json(rel / "sectors" / "_board.json") if rel else None
    if not isinstance(board, dict) or not board.get("rows"):
        return None, []
    return str(board.get("date"))[:10], [r["name"] for r in board["rows"] if isinstance(r, dict) and r.get("name")]


async def refresh(store, env: Optional[Dict[str, str]] = None, rebuild: bool = False, compute_fn=compute) -> Dict[str, Any]:
    """The job. ok: counted and stored; unchanged: this board's session is already counted; waiting: no sector board yet; behind: the price files are not on
    the board's session (tried again later); error: the reason in plain words."""
    t0 = time.monotonic()
    rel = sd.live_release(sd.out_dir(env))
    as_of, names = board_groups(rel) if rel else (None, [])
    if not as_of:
        return {"status": "waiting", "reason": "Sector Pulse has no board yet: breadth is counted after the first sector build."}
    try:
        if not rebuild and await stored_as_of(store) == as_of:
            return {"status": "unchanged", "asOf": as_of}
    except Exception as exc:  # noqa: BLE001 - a database fault is returned with its reason so the run is recorded, not lost (11 Dec 2026)
        log.exception("breadth: could not read the stored session")
        return {"status": "error", "reason": f"reading the stored session: {type(exc).__name__}: {exc}"[:300], "asOf": as_of}
    loop = asyncio.get_running_loop()
    notes: List[Any] = []

    def progress(stage: str) -> None:   # called from the counting thread: the stage is recorded (at /api/mf/status) so a run that is stopped says where it was
        loop.call_soon_threadsafe(lambda: notes.append(loop.create_task(_note(store, stage, as_of, t0, notes[-1] if notes else None))))   # in order

    try:
        return await _count(store, env, rebuild, compute_fn, as_of, names, progress, t0)
    finally:
        await asyncio.sleep(0)                               # a stage noted just before the end is scheduled before it is awaited
        await asyncio.gather(*notes, return_exceptions=True)  # every stage note is written before the caller records the result, never after it


async def _count(store, env, rebuild: bool, compute_fn, as_of: str, names: List[str], progress, t0: float) -> Dict[str, Any]:
    progress("reading market values")
    mcaps = await market_caps(store)
    try:
        args = (sd.nse_dir(env), names, as_of, mcaps)
        res = await asyncio.to_thread(compute_fn, *args, progress=progress) if compute_fn is compute else await asyncio.to_thread(compute_fn, *args)
    except Behind as exc:
        return {"status": "behind", "reason": str(exc), "asOf": as_of}
    except Exception as exc:  # noqa: BLE001 - recorded with its reason; the supervisor retries
        log.exception("breadth: counting failed")
        return {"status": "error", "reason": f"{type(exc).__name__}: {exc}"[:300], "asOf": as_of}
    try:
        written = await save(store, res, rebuild=rebuild)
    except Exception as exc:  # noqa: BLE001 - as above: nothing is half-written (one transaction), the reason is recorded and the supervisor retries
        log.exception("breadth: storing failed")
        return {"status": "error", "reason": f"storing: {type(exc).__name__}: {exc}"[:300], "asOf": as_of}
    last = res["rows"][-1] if res["rows"] else {}
    return {"status": "ok", "asOf": as_of, "sessions": len(res["rows"]), "written": written, "stocks": res.get("stocks"), "traded": res["traded"],
            "rising": last.get("a20"), "unsized": res.get("unsized", 0), "seconds": round(time.monotonic() - t0, 1)}


async def _note(store, stage: str, as_of: str, t0: float, after=None) -> None:
    """The stage the run is at, as its run record (the final result replaces it), written after the previous stage's note. Best effort: never stops the count."""
    if after is not None:
        await asyncio.gather(after, return_exceptions=True)
    try:
        from .mf import record_run
        await record_run(store, "refresh-breadth", {"status": "running", "stage": stage, "asOf": as_of, "seconds": round(time.monotonic() - t0, 1)})
    except Exception:  # noqa: BLE001  # nosec B110
        pass


def exit_code(res: Dict[str, Any]) -> int:
    return 0 if res.get("status") in ("ok", "unchanged", "waiting") else 1
