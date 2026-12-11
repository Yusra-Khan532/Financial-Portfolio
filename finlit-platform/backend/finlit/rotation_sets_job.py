"""Company size and My stocks on the rotation map, the nightly job (Phase 2 pack 02, task #632; command `refresh-rotation-sets`, job `rotation-sets`).

The pack's rule (api.md): use the rotation engine that already feeds /api/rotation, never a second method. Each new dot is one more group passed through the
same engine (finlit_technicals.rotation.Rotation), against the same yardstick (the average group of the Industries view: `Rotation(engine).bench`), with the
same 6-month and last-month look-backs and the same 8 weekly tail points. Nothing about the method is shown on the page.

  - Size groups: the counted stocks of Sector Pulse (the members of the groups with a reading) at the latest close, in the site's four size bands
    (finlit/sizes.py: the store's market value, else AMFI's figure the universe rule reads), each band one equal-weighted group, built by the engine's own
    `run_group` with the engine's day-by-day membership, as the sector groups are.
  - Stocks: every NSE stock with a close on the latest session, each its own group of one (the engine's group rules with one member), so the website can
    draw a person's portfolio, watchlist or basket from the stored rows without computing anything. A stock with too little history for the 6-month figure
    is stored with no row and named under the map as left off.

It reads the price panel the sector job has just cached (memory-mapped) and the live release's board; it writes rotation_set_runs (the four size rows, one row
per sector build) and replaces rotation_set_stocks in one transaction. The website reads the two tables (finlit/rotation_sets.py). numpy and pandas are
imported only here, in the job process.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import sector_data as sd
from . import sizes as site_sizes
from .breadth_job import Behind, board_groups, market_caps

log = logging.getLogger("finlit.rotation_sets")

SIZE_GROUPS = (("large", "Large caps"), ("mid", "Mid caps"), ("small", "Small caps"), ("micro", "Micro caps"))
STOCK_SESSIONS = 420           # sessions read for a stock's own group: the year the engine's longest look-back needs, plus the warm-up of its weekly boxes
CHUNK = 300                    # stocks passed through the engine at a time (memory)
ROW_KEYS = ("name", "slug", "kind", "corner", "corner_name", "corner_since", "weeks_in_corner", "previous_corner", "previous_corner_name",  # gitleaks:allow (field names, not a secret)
            "this_week_reading", "this_week_reading_name", "strength_pts", "change_pts", "vs_average", "tail")


def _engine(nse: Path):
    import sys
    backend = str(Path(__file__).resolve().parents[1])
    if backend not in sys.path:
        sys.path.insert(0, backend)
    from finlit_technicals import NseHistory, SectorEngine
    eng = SectorEngine(NseHistory(Path(nse)), lean=True)       # the sector job's own settings (finlit_technicals/staged.py _open)
    eng._build()
    return eng


def _size_row(rot, g: str, key: str, n: int) -> Dict[str, Any]:
    r = rot.row(g)
    out = {k: r.get(k) for k in ROW_KEYS}
    out.update({"slug": key, "kind": "size", "n": n, "stocks_counted": n, "sector": None, "industries": [],
                "rank": r.get("rank"), "ranked": r.get("ranked"), "rank_change_1w": r.get("rank_change_1w"), "rank_change_4w": r.get("rank_change_4w"),
                "rank_best_26w": r.get("rank_best_26w"), "rank_worst_26w": r.get("rank_worst_26w"), "rank_history": r.get("rank_history") or [],
                "breadth_above_50": r.get("breadth_above_50"), "breadth": r.get("breadth"), "breadth_name": r.get("breadth_name"),
                "sector_state": None, "sector_state_code": None})
    return out


def _stock_row(rot, g: str) -> Dict[str, Any]:
    r = rot.row(g)
    out = {k: r.get(k) for k in ROW_KEYS}
    out.update({"slug": g.lower(), "symbol": g, "kind": "stock", "n": 1, "stocks_counted": 1, "sector": None, "industries": [],
                "rank": None, "ranked": 0, "rank_change_1w": None, "rank_change_4w": None, "rank_best_26w": None, "rank_worst_26w": None, "rank_history": [],
                "breadth_above_50": None, "breadth": None, "breadth_name": None, "sector_state": None, "sector_state_code": None})
    return out


def compute(nse: Path, group_names: List[str], as_of: str, mcaps: Dict[str, float], eng=None) -> Dict[str, Any]:
    """The size rows and every stock's row for the session `as_of` (the live board's date)."""
    import dataclasses
    import numpy as np
    import pandas as pd
    from finlit_technicals import rotation as RT
    from finlit_technicals.sectors import run_group
    eng = eng if eng is not None else _engine(nse)
    p = eng.panel
    dates = p.dates
    if not len(dates) or str(dates[-1].date()) != as_of:
        raise Behind(f"the price files end on {dates[-1].date() if len(dates) else 'no day'} but the sector board is for {as_of}")
    rot = RT.Rotation(eng)                                      # the Industries view's rotation: its average group is the yardstick
    bench = rot.bench
    caps = eng.universe.inputs.get("caps")

    def mcap(j: int) -> Optional[float]:
        v = mcaps.get(p.keys[j].upper())
        if (v is None or not v > 0) and caps is not None and caps[-1, j] == caps[-1, j]:
            v = float(caps[-1, j])
        return float(v) if v and v > 0 else None

    # ---- the four size groups: Sector Pulse's counted stocks at the latest close
    counted = sorted({j for nm in group_names for j in eng.groups.get(nm, []) if eng.member[-1, j]})
    if not counted:
        raise LookupError("none of the board's groups is in the price files")
    bands: Dict[str, List[int]] = {k: [] for k, _ in SIZE_GROUPS}
    unsized = 0
    for j in counted:
        b = site_sizes.size_of(mcap(j))
        if b:
            bands[b.lower()].append(j)
        else:
            unsized += 1
    groups, members = {}, {}
    for key, name in SIZE_GROUPS:
        closes, masks = {}, {}
        for j in bands[key]:
            s = pd.Series(p.adj_col(j), index=dates).dropna()
            if len(s):
                closes[p.keys[j]] = s
                masks[p.keys[j]] = eng.member[:, j]
        if closes:
            groups[name] = run_group(name, list(closes), closes, dates, eng.p, kind="size", masks=masks)
            members[name] = len(closes)
    srot = RT.Rotation(groups=groups, params=RT.RotationParams(), bench=bench)
    have = set(srot.group_names())
    sizes = [_size_row(srot, name, key, members[name]) for key, name in SIZE_GROUPS if name in have]
    week = srot.weeks[-1]

    # ---- every stock with a close on the latest session, each its own group of one
    one = dataclasses.replace(eng.p, min_mem=1, min_ret=1)
    rp = RT.RotationParams(min_mem=1)
    cal = dates[-STOCK_SESSIONS:]
    last_close = np.asarray(p.close[-1, :], float)
    traded = [j for j in range(len(p.keys)) if last_close[j] == last_close[j] and last_close[j] > 0]
    stocks: Dict[str, Optional[Dict[str, Any]]] = {}
    for k in range(0, len(traded), CHUNK):
        part = traded[k:k + CHUNK]
        gs = {}
        for j in part:
            sym = p.keys[j].upper()
            s = pd.Series(p.adj_col(j)[-STOCK_SESSIONS:], index=cal).dropna()
            if len(s) < 2:
                stocks[sym] = None
                continue
            gs[sym] = run_group(sym, [sym], {sym: s}, cal, one, kind="stock")
        if not gs:
            continue
        r = RT.Rotation(groups=gs, params=rp, bench=bench)
        ok = set(r.group_names())
        for j in part:
            sym = p.keys[j].upper()
            if sym not in gs:
                continue
            if sym not in ok:
                stocks[sym] = None
                continue
            row = _stock_row(r, sym)
            row["close"] = round(float(last_close[j]), 2)
            row["mcap"] = mcap(j)
            stocks[sym] = row
        del gs, r
    return {"as_of": as_of, "week": str(pd.Timestamp(week).date()), "sizes": sizes, "unsized": unsized, "counted": len(counted),
            "stocks": stocks}


# ------------------------------------------------------------------------------------------------ the job
async def stored_as_of(store) -> Optional[str]:
    async with store.pool.acquire() as conn:
        v = await conn.fetchval("SELECT max(as_of) FROM rotation_set_runs")
    return v.isoformat() if v else None


async def save(store, res: Dict[str, Any]) -> int:
    a = date.fromisoformat(res["as_of"])
    rows = [(sym, a, json.dumps(row) if row is not None else None) for sym, row in sorted(res["stocks"].items())]
    short = sum(1 for _, _, r in rows if r is None)
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM rotation_set_stocks")
            await conn.executemany("INSERT INTO rotation_set_stocks (sym, as_of, row) VALUES ($1, $2, $3::jsonb)", rows)
            await conn.execute("INSERT INTO rotation_set_runs (as_of, week, sizes, stocks, short) VALUES ($1, $2, $3::jsonb, $4, $5) "
                               "ON CONFLICT (as_of) DO UPDATE SET week = EXCLUDED.week, sizes = EXCLUDED.sizes, stocks = EXCLUDED.stocks, "
                               "short = EXCLUDED.short, made_at = now()",
                               a, date.fromisoformat(res["week"]), json.dumps({"rows": res["sizes"], "unsized": res.get("unsized", 0),
                                                                                "counted": res.get("counted")}), len(rows) - short, short)
    return len(rows)


async def refresh(store, env: Optional[Dict[str, str]] = None, force: bool = False, compute_fn=compute) -> Dict[str, Any]:
    """The job. ok: worked out and stored; unchanged: this board's session is already stored; waiting: no sector board yet; behind: the price files are not on
    the board's session (tried again later); error: the reason in plain words."""
    t0 = time.monotonic()
    rel = sd.live_release(sd.out_dir(env))
    as_of, names = board_groups(rel) if rel else (None, [])
    if not as_of:
        return {"status": "waiting", "reason": "Sector Rotation has no board yet: the size groups and stocks are worked out after the first sector build."}
    if not force and await stored_as_of(store) == as_of:
        return {"status": "unchanged", "asOf": as_of}
    mcaps = await market_caps(store)
    try:
        res = await asyncio.to_thread(compute_fn, sd.nse_dir(env), names, as_of, mcaps)
    except Behind as exc:
        return {"status": "behind", "reason": str(exc), "asOf": as_of}
    except Exception as exc:  # noqa: BLE001 - recorded with its reason; the supervisor retries
        log.exception("rotation sets: failed")
        return {"status": "error", "reason": f"{type(exc).__name__}: {exc}"[:300], "asOf": as_of}
    n = await save(store, res)
    return {"status": "ok", "asOf": as_of, "week": res["week"], "sizes": len(res["sizes"]), "stocks": n,
            "withRow": sum(1 for r in res["stocks"].values() if r is not None), "seconds": round(time.monotonic() - t0, 1)}


def exit_code(res: Dict[str, Any]) -> int:
    return 0 if res.get("status") in ("ok", "unchanged", "waiting") else 1
