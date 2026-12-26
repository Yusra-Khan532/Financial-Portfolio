"""The Stress Lab's daily closes from 2018, from the market panel the sector job already keeps (finlit_technicals/nse.py): NSE's own closes for every main-board
company, adjusted for splits, bonuses, rights issues and demergers, and followed through symbol changes.

Why (26 Dec 2026): the past-shock falls were measured on weekly closes beside a daily Nifty 50. On NSE's daily closes 844 of 991 falls of 2018, 2020 and 2022 were
off by more than a point (Asian Paints 2020: 7.2% shown, 20.9% real), companies that had changed their symbol showed no past falls, and the Adani Gas demerger read
as a loss for Adani Enterprises.

The panel is only read, never built here: when it is missing or being replaced, the rows of the last run stay and the next run tries again. It is read in a short
process of its own (about 170 MB for a second or two), so the nightly run does not carry numpy and pandas for its 40 minutes; the website only reads the table."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import pickle  # nosec B403 - reads only the cache file our own sector job wrote
import sys
from datetime import date
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.stress")
FROM = "2018-01-01"
REWRITE_DAYS = 30        # price_daily holds the newest 500 days, so a stored row is rewritten once a month, or at once when a new action moved the older prices
READ_LIMIT = 1 << 20     # the longest line of the reader: nine years of closes are about 50 KB
READ_SECONDS = 180.0


def open_history(folder: Optional[str] = None) -> Optional[Any]:
    """The sector job's NseHistory with its panel opened from the cache (memory-mapped: one company's closes are one small read), or None. Never builds the panel."""
    path = Path(folder or os.environ.get("SECTOR_NSE_DIR") or "/data/nse")
    if not (path / ".finlit_cache" / "panel" / "meta.pkl").is_file():
        return None
    from finlit_technicals import nse
    try:
        src = nse.NseHistory(path)
        with open(src.cache_dir / "meta.pkl", "rb") as fh:
            meta = pickle.load(fh)  # nosec B301 - our own file
        if meta.get("version") != nse.CACHE_VERSION:
            return None
        src._panel = nse.open_panel(src.cache_dir, meta)       # a panel a few days old is fine: price_daily has the days after it
        return src
    except Exception as exc:   # the panel is being replaced, or a file is short
        log.warning("stress daily closes: the market panel could not be opened: %s", type(exc).__name__)
        return None


def closes_of(src: Any, symbol: str) -> Tuple[List[date], List[float]]:
    """One company's adjusted closes from 2018, oldest first. Empty when NSE's main board never had it."""
    import numpy as np
    key = src.key(symbol)
    if key is None:
        return [], []
    p = src.panel
    c = p.adj_col(p.col(key))
    ok = ~np.isnan(c) & (c > 0) & (p.dates >= FROM)
    return [d.date() for d in p.dates[ok]], [float(x) for x in c[ok]]


def main() -> int:
    """The reader process: {our symbol: NSE symbol} as JSON on stdin, one JSON line a company on stdout. Exit 3: no market panel on this machine."""
    wanted: Dict[str, str] = json.load(sys.stdin)
    src = open_history()
    if src is None:
        return 3
    for sym, code in wanted.items():
        dates, closes = closes_of(src, code)
        sys.stdout.write(json.dumps({"s": sym, "d": [d.isoformat() for d in dates], "c": [round(c, 4) for c in closes]}) + "\n")
    return 0


async def read_panel(wanted: Dict[str, str]) -> AsyncIterator[Tuple[str, List[date], List[float]]]:
    """(symbol, dates, closes) of each company, from the reader process."""
    root = str(Path(__file__).resolve().parents[2])
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(x for x in (root, os.environ.get("PYTHONPATH")) if x)}
    proc = await asyncio.create_subprocess_exec(sys.executable, "-m", "finlit.stress.nse_daily", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                limit=READ_LIMIT, env=env)
    assert proc.stdin is not None and proc.stdout is not None  # nosec B101 - both are pipes
    try:
        proc.stdin.write(json.dumps(wanted).encode())
        proc.stdin.close()
        while line := await asyncio.wait_for(proc.stdout.readline(), READ_SECONDS):
            r = json.loads(line)
            yield r["s"], [date.fromisoformat(d) for d in r["d"]], [float(c) for c in r["c"]]
        code = await asyncio.wait_for(proc.wait(), READ_SECONDS)
        if code:
            log.info("stress daily closes: %s", "no market panel here; the stored closes stay" if code == 3 else f"the reader stopped with code {code}")
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()


async def refresh(store, symbols: List[str]) -> Dict[str, int]:
    """Copies the closes of `symbols` into price_history_daily. A row already there on the same basis and less than a month old is left alone."""
    out = {"written": 0, "kept": 0, "not_on_nse": 0}
    async with store.pool.acquire() as conn:
        codes = {r["symbol"]: r["nse_code"] for r in await conn.fetch("SELECT symbol, nse_code FROM companies WHERE symbol = ANY($1::text[])", symbols)}
        have = {r["symbol"]: r for r in await conn.fetch(
            "SELECT symbol, dates[1] AS d0, closes[1] AS c0, dates[cardinality(dates)] AS d1 FROM price_history_daily WHERE symbol = ANY($1::text[])", symbols)}
    async for sym, dates, closes in read_panel({s: codes.get(s) or s for s in symbols}):
        if not dates:
            out["not_on_nse"] += 1
            continue
        h = have.get(sym)
        if h and h["d0"] == dates[0] and h["c0"] and abs(closes[0] / h["c0"] - 1) < 1e-4 and (dates[-1] - h["d1"]).days < REWRITE_DAYS:
            out["kept"] += 1
            continue
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO price_history_daily (symbol, dates, closes) VALUES ($1, $2, $3) "
                               "ON CONFLICT (symbol) DO UPDATE SET dates = EXCLUDED.dates, closes = EXCLUDED.closes, updated_at = now()", sym, dates, closes)
        out["written"] += 1
    log.info("stress daily closes %s", out)
    return out


if __name__ == "__main__":
    raise SystemExit(main())
