"""The offload task registry (docs/WORLD.md, Part 24): for each task, where it runs, its workflow file, the export of its inputs, the schema its
results must pass, the atomic writer, its deadline and its on-box fallback. Add a task by adding an OffloadTask here, its arithmetic in a
standard-library module the client lists in COMPUTE, and its `.github/workflows/offload-<name>.yml` (the lint and the tests check the rest).

First task (decision D20): world betas of Indian companies (betas.py).
"""
from __future__ import annotations

import gzip
import io
import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence, Tuple

from . import betas, factors


class Rejected(ValueError):
    """The results do not pass the task's schema, or they are partial: nothing is written and the previous results stay."""


@dataclass(frozen=True)
class OffloadTask:
    name: str
    title: str
    what: str
    runner: str                      # github: dispatched by the server; kaggle / oracle: started by the runner itself
    workflow: Optional[str]          # .github/workflows/<file> (github runner)
    export: Callable[..., Awaitable[Tuple[bytes, Dict[str, Any]]]]    # (conn, limit) -> (gzip JSON, {"symbols": n, "days": n})
    validate: Callable[[Dict[str, Any], Optional[int]], Tuple[list, Optional[date], str]]   # (payload, inputs_n) -> (rows, as of, scope)
    write: Callable[..., Awaitable[int]]                               # (conn, rows, as_of, run_id, scope) -> rows written
    summary: Callable[..., Awaitable[Dict[str, Any]]]                  # (conn) -> what the Console shows
    compute: Callable[[Dict[str, Any]], Dict[str, Any]]                # the same arithmetic the runner runs (the on-box fallback)
    every_h: float = 20.0            # dispatched once a night: not again while full results this new are held
    deadline_min: int = 180          # results must land this long after the dispatch, or the run expires and the server runs the fallback
    fresh_h: float = 30.0            # the freshness promise of the results (late after this; the job row's SLA)
    stale_h: float = 54.0            # stale after this: the freshness report forces the dispatcher (and so the fallback)
    fallback_limit: int = 100        # the on-box fallback's reduced scope
    fallback_text: str = ""
    min_coverage: float = 0.5        # a full run must cover at least this share of the companies it was given, or it is partial
    part: int = 24
    job: str = "offload-dispatch"    # the registry job that dispatches it, expires its runs and runs its fallback (and that freshness forces)
    sla_kind: str = "hours"          # the job row's promise: hours (sla_h hours) or session (a success after each trading day's data is final,
    sla_h: Optional[float] = None    # overdue sla_h hours after the first session missed); sla_h defaults to fresh_h
    weekday_age: bool = False        # freshness counts Monday-to-Friday hours only (a task that runs on weekday nights only)
    when: str = "Sent in the NIGHT window (from 23:00 IST) by the offload-dispatch job"
    needs_store: bool = False        # the export also reads Redis (Part 14b: the Nifty 500 from the index store), so it is given store=
    dispatch_from: Optional[Tuple[int, int]] = None   # (hour, minute) IST: dispatched only from this time of the NIGHT window (task #899: the
                                                      # repository's quietest Actions hour), never in the hour or two before it
    precompute: bool = False         # the export is built by the job that dispatches the run, in its own process, and the route serves that file
                                     # (ledger.precompute_export; for #899, 26 Dec 2026: analog-stats' export took 14.6 s in the web route)


# ------------------------------------------------------------------------------------------------ world betas: the export
SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9&._-]{0,24}$")
HISTORY_DAYS = 420                   # calendar days read back to find the last 251 sessions
CHUNK = 200


def _w(buf: Any, obj: Any) -> None:
    buf.write(json.dumps(obj, separators=(",", ":"), default=str).encode())


async def export_betas(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The inputs of world-betas as one gzip JSON file, written as it is read (a chunk of CHUNK companies at a time, so the web process never holds
    the whole price history): the last 251 sessions, the four world factors, and each company's closes on those sessions (null where it did not
    trade). Companies are taken by market value, largest first (all of them, or the first `limit`), among those with at least 31 closes."""
    since = date.today() - timedelta(days=HISTORY_DAYS)
    rows = await conn.fetch("WITH c AS (SELECT day, count(*) AS n FROM price_daily WHERE day >= $1 GROUP BY day) "
                            "SELECT day FROM c WHERE n >= 0.5 * (SELECT max(n) FROM c) ORDER BY day DESC LIMIT $2", since, betas.DAYS_NEEDED)
    days = sorted(r["day"] for r in rows)
    syms: List[str] = []
    if days:
        syms = [r["symbol"] for r in await conn.fetch(
            "WITH s AS (SELECT symbol FROM price_daily WHERE day >= $1 GROUP BY symbol HAVING count(*) >= $2) "
            "SELECT s.symbol FROM s LEFT JOIN listing_quotes l USING (symbol) ORDER BY l.market_cap DESC NULLS LAST, s.symbol LIMIT $3",
            days[0], betas.min_n(min(betas.WINDOWS)) + 1, limit or 100000)]
        syms = [s for s in syms if SYMBOL.match(s)]
    first = (days[0] - timedelta(days=15)) if days else since
    series = {f[0]: k for k, f in betas.FACTORS.items()}
    pts: Dict[str, List[list]] = {k: [] for k in betas.FACTORS}
    for r in await conn.fetch("SELECT series, d, v FROM macro_points WHERE series = ANY($1) AND d >= $2 ORDER BY series, d", list(series), first):
        if r["v"] is not None and math.isfinite(r["v"]):
            pts[series[r["series"]]].append([r["d"].isoformat(), r["v"]])
    out = io.BytesIO()
    gz = gzip.GzipFile(fileobj=out, mode="wb", compresslevel=6, mtime=0)
    dstr = [d.isoformat() for d in days]
    head = {"task": betas.TASK, "version": betas.VERSION, "scope": "reduced" if limit else "full", "asOf": dstr[-1] if dstr else None,
            "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "windows": list(betas.WINDOWS), "days": dstr,
            "factors": {k: {"label": f[1], "series": f[0], "kind": f[2], "lag": f[3], "points": pts[k]} for k, f in betas.FACTORS.items()},
            "symbols": len(syms), **(meta or {})}
    gz.write(json.dumps(head, separators=(",", ":"), default=str)[:-1].encode() + b',"closes":{')
    index = {d: i for i, d in enumerate(days)}
    first_sym = True
    for i in range(0, len(syms), CHUNK):
        part = syms[i:i + CHUNK]
        got: Dict[str, List[Optional[float]]] = {s: [None] * len(days) for s in part}
        for r in await conn.fetch("SELECT symbol, day, close FROM price_daily WHERE symbol = ANY($1) AND day >= $2 AND day <= $3",
                                  part, days[0], days[-1]):
            j = index.get(r["day"])
            if j is not None and r["close"] is not None:
                got[r["symbol"]][j] = float(r["close"])
        for s in part:
            gz.write((b"" if first_sym else b",") + json.dumps(s).encode() + b":")
            _w(gz, got[s])
            first_sym = False
    gz.write(b"}}")
    gz.close()
    return out.getvalue(), {"symbols": len(syms), "days": len(days)}


def export_csv(raw_gzip_json: bytes) -> bytes:
    """The same export as CSV (kind,key,day,value): one line per factor point and per company close."""
    e = json.loads(gzip.decompress(raw_gzip_json))
    lines = ["kind,key,day,value"]
    for k, f in e["factors"].items():
        lines += [f"factor,{k},{d},{v}" for d, v in f["points"]]
    for s, closes in e["closes"].items():
        lines += [f"close,{s},{d},{c}" for d, c in zip(e["days"], closes) if c is not None]
    return gzip.compress(("\n".join(lines) + "\n").encode(), 6, mtime=0)


# ------------------------------------------------------------------------------------------------ world betas: the results
MAX_ROWS = 200_000


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validate_betas(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    if p.get("task") != betas.TASK or p.get("version") != betas.VERSION:
        raise Rejected("task or version does not match")
    if list(p.get("columns") or []) != list(betas.COLUMNS):
        raise Rejected(f"columns must be {', '.join(betas.COLUMNS)}")
    scope = p.get("scope")
    if scope not in ("full", "reduced"):
        raise Rejected("scope must be full or reduced")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if as_of > date.today() + timedelta(days=1):
        raise Rejected("asOf is in the future")
    rows = p.get("rows")
    if not isinstance(rows, list) or not rows:
        raise Rejected("no rows")
    if len(rows) > MAX_ROWS:
        raise Rejected(f"more than {MAX_ROWS} rows")
    seen, out, syms = set(), [], set()
    for i, r in enumerate(rows):
        if not (isinstance(r, list) and len(r) == 6):
            raise Rejected(f"row {i}: six values expected")
        sym, fac, w, beta, corr, n = r
        if not (isinstance(sym, str) and SYMBOL.match(sym)):
            raise Rejected(f"row {i}: bad symbol")
        if fac not in betas.FACTORS:
            raise Rejected(f"row {i}: unknown factor")
        if w not in betas.WINDOWS or isinstance(w, bool):
            raise Rejected(f"row {i}: unknown window")
        if not (_num(beta) and abs(beta) <= 1000):
            raise Rejected(f"row {i}: beta is not a finite number")
        if not (_num(corr) and -1 <= corr <= 1):
            raise Rejected(f"row {i}: corr must be between -1 and 1")
        if not (isinstance(n, int) and not isinstance(n, bool) and betas.min_n(w) <= n <= w):
            raise Rejected(f"row {i}: n out of range")
        k = (sym, fac, w)
        if k in seen:
            raise Rejected(f"row {i}: duplicate company, factor and window")
        seen.add(k)
        syms.add(sym)
        out.append((sym, fac, int(w), float(beta), float(corr), int(n)))
    if scope == "full" and inputs_n and len(syms) < p_min(inputs_n):
        raise Rejected(f"partial: {len(syms)} of {inputs_n} companies (at least {p_min(inputs_n)} expected)")
    return out, as_of, scope


def p_min(inputs_n: int, task: str = betas.TASK) -> int:
    return int(math.ceil(inputs_n * TASKS[task].min_coverage)) if task in TASKS else inputs_n


async def write_betas(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Called inside the results transaction: a full run replaces every row, the reduced fallback only its own companies' rows."""
    if scope == "full":
        await conn.execute("DELETE FROM world_betas")
    else:
        await conn.execute("DELETE FROM world_betas WHERE symbol = ANY($1)", sorted({r[0] for r in rows}))
    await conn.copy_records_to_table("world_betas", columns=["symbol", "factor", "win", "beta", "corr", "n", "as_of", "run_id", "scope"],
                                     records=[(*r, as_of, run_id, scope) for r in rows])
    return len(rows)


async def summary_betas(conn: Any) -> Dict[str, Any]:
    s = await conn.fetchrow("SELECT count(*) AS rows, count(DISTINCT symbol) AS companies, max(as_of) AS as_of, max(computed_at) AS computed_at, "
                            "count(DISTINCT symbol) FILTER (WHERE scope = 'full') AS full_n, count(DISTINCT symbol) FILTER (WHERE scope = 'reduced') AS reduced_n "
                            "FROM world_betas")
    examples = []
    if s["rows"]:
        for k, f in betas.FACTORS.items():
            top = await conn.fetch("SELECT symbol, beta, corr, n FROM world_betas WHERE factor = $1 AND win = 250 ORDER BY corr DESC LIMIT 3", k)
            low = await conn.fetch("SELECT symbol, beta, corr, n FROM world_betas WHERE factor = $1 AND win = 250 ORDER BY corr ASC LIMIT 3", k)
            examples.append({"factor": k, "label": f[1], "highest": [dict(r) for r in top], "lowest": [dict(r) for r in low]})
    return {"rows": s["rows"], "companies": s["companies"], "asOf": s["as_of"].isoformat() if s["as_of"] else None,
            "computedAt": s["computed_at"].isoformat() if s["computed_at"] else None,
            "fullCompanies": s["full_n"], "reducedCompanies": s["reduced_n"], "factors": {k: f[1] for k, f in betas.FACTORS.items()},
            "windows": list(betas.WINDOWS), "examples": examples,
            "note": "Computed by FinLit: how each company's daily price moved with each world series over the last 60 and 250 sessions. "
                    "A description of the past, not a forecast."}


# ------------------------------------------------------------------------------------------------ factor betas (Part 14a): the export
SECTOR_CODE = re.compile(r"^[a-z0-9_]{1,40}$")
FB_HISTORY_DAYS = 1150               # calendar days read back to find the last 751 sessions (daily_candles keeps 1,200)
KEEP_SNAPSHOTS = 15                  # snapshots kept (about three weeks of weekday nights); the newest full one is always kept
FB_MAX_ROWS = 60_000
IST_OFFSET = timedelta(hours=5, minutes=30)


def ist_today(now: Optional[datetime] = None) -> date:
    return ((now or datetime.now(timezone.utc)) + IST_OFFSET).date()


def _macro_source(meta: Dict[str, Any], ref: str) -> str:
    """The register id of a stored macro series (macro_meta glob.sources names the publisher of each latest download)."""
    if ref == "usdinr_d":
        return "fbil-ref-rate"
    from .. import series
    from ..markets import source_of
    key = next((k for k, s in series.SERIES.items() if s == ref), None)
    return source_of(meta.get(key) if key else None)


async def known_series(conn: Any, as_of: date, since: date) -> Dict[str, Dict[str, Any]]:
    """Every factor series as it was known on `as_of` (decision D67): only observations dated on or after `since` and published by `as_of`
    (date + the factor's publication lag <= as_of). A market series held from more than one source takes the one source with the most days in the
    sample (never a mix of sources inside one series); a gauge takes its newest formula version. Each series carries its source and settings."""
    from ...macro import get_meta
    try:
        gmeta = (await get_meta(conn, "glob.sources")) or {}
    except Exception:   # the source note is a label; the figures do not depend on it
        gmeta = {}
    out: Dict[str, Dict[str, Any]] = {}
    for k, f in factors.FACTORS.items():
        hi = as_of - timedelta(days=f.pub_lag)
        pts: List[list] = []
        source = ""
        if f.store == "macro":
            pts = [[r["d"], r["v"]] for r in await conn.fetch("SELECT d, v FROM macro_points WHERE series = $1 AND d >= $2 AND d <= $3 ORDER BY d",
                                                             f.ref, since, hi)]
            source = _macro_source(gmeta, f.ref) if pts else ""
        elif f.store == "quotes":
            by: Dict[str, List[list]] = {}
            for r in await conn.fetch("SELECT date, close, source FROM world_quotes_daily WHERE symbol = $1 AND date >= $2 AND date <= $3 ORDER BY date",
                                      f.ref, since, hi):
                by.setdefault(r["source"], []).append([r["date"], r["close"]])
            if by:
                source = sorted(by, key=lambda s: (-len(by[s]), s))[0]
                pts = by[source]
        else:
            ver = await conn.fetchval("SELECT max(version) FROM world_gauges WHERE gauge = $1", f.ref)
            if ver is not None:
                pts = [[r["date"], r["value"]] for r in await conn.fetch(
                    "SELECT date, value FROM world_gauges WHERE gauge = $1 AND version = $2 AND date >= $3 AND date <= $4 ORDER BY date", f.ref, ver, since, hi)]
                source = f"finlit-gauge:{f.ref}:v{ver}" if pts else ""
        pts = factors.known(pts, as_of, f.pub_lag)
        out[k] = {"label": f.label, "source": source, "kind": f.kind, "lag": f.lag, "pubLag": f.pub_lag, "unit": f.unit, "points": pts}
    return out


SECTOR_SQL = """
WITH cal AS (SELECT d, lag(d) OVER (ORDER BY d) AS pd FROM unnest($1::date[]) AS d),
pool AS (SELECT symbol FROM listing_quotes WHERE market_cap > 0 ORDER BY market_cap DESC, symbol LIMIT $2),
m AS (SELECT csm.symbol, sm.sector_code FROM company_sector_mapping csm JOIN sector_master sm ON sm.id = csm.sector_id JOIN pool USING (symbol)
      WHERE csm.is_primary AND csm.effective_to IS NULL AND sm.active),
c AS (SELECT dc.symbol, dc.day, dc.close, lag(dc.close) OVER w AS pc, lag(dc.day) OVER w AS pday
      FROM daily_candles dc WHERE dc.symbol IN (SELECT symbol FROM m) AND dc.day = ANY($1::date[]) AND dc.close > 0
      WINDOW w AS (PARTITION BY dc.symbol ORDER BY dc.day))
SELECT m.sector_code, c.day, avg(c.close / c.pc - 1) AS r, count(*) AS n
FROM c JOIN m USING (symbol) JOIN cal ON cal.d = c.day AND cal.pd = c.pday
WHERE c.pc > 0 AND abs(ln(c.close / c.pc)) <= $3
GROUP BY m.sector_code, c.day HAVING count(*) >= $4
"""


async def sector_returns(conn: Any, days: Sequence[date]) -> Dict[str, Dict[str, Any]]:
    """Each active FinLit sector's equal-weighted daily return (Sector Pulse's method: a move beyond the corporate-action guard left out, at least
    6 members with a move that day, else no return), from its companies among the 1,000 largest by market value (current primary mapping), each
    member's move from one session's close to the next (a member that did not trade the session before adds nothing that day)."""
    sectors = {r["sector_code"]: {"label": r["name"], "members": int(r["members"] or 0), "ret": [None] * len(days)} for r in await conn.fetch(
        "WITH pool AS (SELECT symbol FROM listing_quotes WHERE market_cap > 0 ORDER BY market_cap DESC, symbol LIMIT $1) "
        "SELECT sm.sector_code, sm.name, count(p.symbol) AS members FROM sector_master sm "
        "LEFT JOIN company_sector_mapping csm ON csm.sector_id = sm.id AND csm.is_primary AND csm.effective_to IS NULL "
        "LEFT JOIN pool p ON p.symbol = csm.symbol WHERE sm.active GROUP BY sm.sector_code, sm.name ORDER BY sm.sector_code", factors.SECTOR_POOL)
        if SECTOR_CODE.match(r["sector_code"])}
    if not days or not sectors:
        return sectors
    index = {d: i for i, d in enumerate(days)}
    # Planned for its own values every time (for #899, 26 Dec 2026). asyncpg prepares each statement once per connection and the website's pool
    # keeps its connections, so from the 6th run on one connection PostgreSQL may switch to its generic plan, which knows neither the sessions nor
    # the pool size: measured on a production-shaped copy (2.2 million daily candles, 857 sessions, PostgreSQL 16), runs 1 to 5 took 2.3 to 3.3 s
    # and runs 6 and 7 took 40.9 and 45.1 s. analog-stats' export (and factor-betas', the same statement) then passed the website's 10 s.
    async with conn.transaction():
        await conn.execute("SET LOCAL plan_cache_mode = force_custom_plan")
        rows = await conn.fetch(SECTOR_SQL, list(days), factors.SECTOR_POOL, factors.CA_GUARD / 100.0, factors.SECTOR_MIN_STOCKS)
    for r in rows:
        s, i = sectors.get(r["sector_code"]), index.get(r["day"])
        if s is not None and i is not None and r["r"] is not None and math.isfinite(r["r"]):
            s["ret"][i] = round(float(r["r"]), 8)
    return sectors


async def export_factor_betas(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None,
                              as_of: Optional[date] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The inputs of factor-betas as one gzip JSON file: the last 751 Indian sessions up to `as_of` (default today, IST), the factor series as
    known on the last session (known_series), the 35 sectors' daily returns, and the closes of the largest companies by market value (500, or the
    first `limit` for the reduced fallback), null where a company did not trade. Companies are written a chunk at a time."""
    cap = as_of or ist_today()
    since = cap - timedelta(days=FB_HISTORY_DAYS)
    rows = await conn.fetch("WITH c AS (SELECT day, count(*) AS n FROM daily_candles WHERE day >= $1 AND day <= $2 AND close > 0 GROUP BY day) "
                            "SELECT day FROM c WHERE n >= 0.5 * (SELECT max(n) FROM c) ORDER BY day DESC LIMIT $3", since, cap, factors.DAYS_NEEDED)
    days = sorted(r["day"] for r in rows)
    fseries = await known_series(conn, days[-1], days[0] - timedelta(days=15)) if days else {}
    sectors = await sector_returns(conn, days)
    syms: List[str] = []
    if days:
        syms = [r["symbol"] for r in await conn.fetch(
            "WITH s AS (SELECT DISTINCT symbol FROM daily_candles WHERE day >= $1 AND day <= $2 AND close > 0) "
            "SELECT s.symbol FROM s JOIN listing_quotes l USING (symbol) WHERE l.market_cap > 0 ORDER BY l.market_cap DESC, s.symbol LIMIT $3",
            days[0], days[-1], (limit or factors.STOCKS_FULL) * 2)]
        syms = [s for s in syms if SYMBOL.match(s)][:limit or factors.STOCKS_FULL]
    dstr = [d.isoformat() for d in days]
    for f in fseries.values():
        f["points"] = [[str(d), v] for d, v in f["points"]]
    out = io.BytesIO()
    gz = gzip.GzipFile(fileobj=out, mode="wb", compresslevel=6, mtime=0)
    head = {"task": factors.TASK, "version": factors.VERSION, "scope": "reduced" if limit else "full", "asOf": dstr[-1] if dstr else None,
            "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "windows": list(factors.WINDOWS), "days": dstr,
            "factors": fseries, "sectors": sectors, "symbols": len(syms) + len(sectors), **(meta or {})}
    gz.write(json.dumps(head, separators=(",", ":"), default=str)[:-1].encode() + b',"closes":{')
    index = {d: i for i, d in enumerate(days)}
    first_sym = True
    for i in range(0, len(syms), CHUNK):
        part = syms[i:i + CHUNK]
        got: Dict[str, List[Optional[float]]] = {s: [None] * len(days) for s in part}
        for r in await conn.fetch("SELECT symbol, day, close FROM daily_candles WHERE symbol = ANY($1) AND day >= $2 AND day <= $3",
                                  part, days[0], days[-1]):
            j = index.get(r["day"])
            if j is not None and r["close"] is not None and r["close"] > 0:
                got[r["symbol"]][j] = round(float(r["close"]), 4)
        for s in part:
            gz.write((b"" if first_sym else b",") + json.dumps(s).encode() + b":")
            _w(gz, got[s])
            first_sym = False
    gz.write(b"}}")
    gz.close()
    return out.getvalue(), {"symbols": len(syms) + len(sectors), "days": len(days), "sectors": len(sectors), "stocks": len(syms)}


# ------------------------------------------------------------------------------------------------ factor betas: the results
class Snapshot(list):
    """The validated rows of one snapshot, with its id, inputs hash, factor notes and counts (what write_factor_betas stores beside them)."""
    snapshot_id: str = ""
    inputs_hash: str = ""
    factor_meta: Dict[str, Any] = {}
    sectors: int = 0
    stocks: int = 0


_SNAP = re.compile(r"^fb-[0-9]{8}-[0-9a-f]{12}$")
_HASH = re.compile(r"^[0-9a-f]{64}$")


def _day(x: Any, i: int, what: str) -> Optional[date]:
    if x is None:
        return None
    try:
        return date.fromisoformat(str(x))
    except ValueError:
        raise Rejected(f"row {i}: {what} must be a date") from None


def _meta_text(x: Any, n: int = 120) -> Optional[str]:
    return x[:n] if isinstance(x, str) else None


def validate_factor_betas(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    if p.get("task") != factors.TASK or p.get("version") != factors.VERSION:
        raise Rejected("task or version does not match")
    if list(p.get("columns") or []) != list(factors.COLUMNS):
        raise Rejected(f"columns must be {', '.join(factors.COLUMNS)}")
    scope = p.get("scope")
    if scope not in ("full", "reduced"):
        raise Rejected("scope must be full or reduced")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if as_of > ist_today() + timedelta(days=1):
        raise Rejected("asOf is in the future")
    sid, digest = p.get("snapshotId"), p.get("inputsHash")
    if not (isinstance(digest, str) and _HASH.match(digest)):
        raise Rejected("inputsHash must be a SHA-256 in hex")
    if not (isinstance(sid, str) and _SNAP.match(sid) and sid == factors.snapshot_id(as_of.isoformat(), digest)):
        raise Rejected("snapshotId must be fb-<as of>-<the first 12 of inputsHash>")
    rows = p.get("rows")
    if not isinstance(rows, list) or not rows:
        raise Rejected("no rows")
    if len(rows) > FB_MAX_ROWS:
        raise Rejected(f"more than {FB_MAX_ROWS} rows")
    out, seen, ents = Snapshot(), set(), {"sector": set(), "stock": set()}
    for i, r in enumerate(rows):
        if not (isinstance(r, list) and len(r) == len(factors.COLUMNS)):
            raise Rejected(f"row {i}: {len(factors.COLUMNS)} values expected")
        et, ent, fac, w, st, beta, se, t, r2, stab, subw, lag, n, start, end = r
        if et == "sector":
            if not (isinstance(ent, str) and SECTOR_CODE.match(ent)):
                raise Rejected(f"row {i}: bad sector code")
        elif et == "stock":
            if not (isinstance(ent, str) and SYMBOL.match(ent)):
                raise Rejected(f"row {i}: bad symbol")
        else:
            raise Rejected(f"row {i}: entity type must be sector or stock")
        if fac not in factors.FACTORS:
            raise Rejected(f"row {i}: unknown factor")
        if isinstance(w, bool) or w not in factors.WINDOWS:
            raise Rejected(f"row {i}: unknown window")
        if not (isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= w):
            raise Rejected(f"row {i}: n out of range")
        d0, d1 = _day(start, i, "sample start"), _day(end, i, "sample end")
        if (d0 is None) != (d1 is None) or (d0 and (d0 > d1 or d1 > as_of)) or (n > 0 and d0 is None):
            raise Rejected(f"row {i}: the sample period must run from start to end, on or before asOf")
        if st == "ok":
            if n < factors.MIN_N[w]:
                raise Rejected(f"row {i}: n below {factors.MIN_N[w]} must be n_too_small")
            if not (_num(beta) and abs(beta) <= 1000):
                raise Rejected(f"row {i}: beta is not a finite number")
            if not (_num(se) and 0 <= se <= 1000) or not _num(t):
                raise Rejected(f"row {i}: the standard error and t must be finite")
            if not (_num(r2) and 0 <= r2 <= 1):
                raise Rejected(f"row {i}: r2 must be between 0 and 1")
            if stab is not None and not (_num(stab) and 0 <= stab <= 1):
                raise Rejected(f"row {i}: sign stability must be between 0 and 1")
            for v, what in ((subw, "sub-windows"), (lag, "lag")):
                if not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 100):
                    raise Rejected(f"row {i}: {what} out of range")
        elif st == "n_too_small":
            if n >= factors.MIN_N[w]:
                raise Rejected(f"row {i}: n_too_small with n of {n}")
            if any(v is not None for v in (beta, se, t, r2, stab, subw, lag)):
                raise Rejected(f"row {i}: an n_too_small row carries no figure")
        else:
            raise Rejected(f"row {i}: status must be ok or n_too_small")
        k = (et, ent, fac, w)
        if k in seen:
            raise Rejected(f"row {i}: duplicate entity, factor and window")
        seen.add(k)
        ents[et].add(ent)
        out.append((et, ent, fac, int(w), st, beta, se, t, r2, stab, subw, lag, int(n), d0, d1))
    if scope == "full" and inputs_n and len(ents["sector"]) + len(ents["stock"]) < p_min(inputs_n, factors.TASK):
        raise Rejected(f"partial: {len(ents['sector']) + len(ents['stock'])} of {inputs_n} sectors and companies "
                       f"(at least {p_min(inputs_n, factors.TASK)} expected)")
    fm = p.get("factors") if isinstance(p.get("factors"), dict) else {}
    out.factor_meta = {k: {"label": factors.FACTORS[k].label, "unit": factors.FACTORS[k].unit, "kind": factors.FACTORS[k].kind,
                           "lag": factors.FACTORS[k].lag, "pubLag": factors.FACTORS[k].pub_lag, "rhythm": factors.FACTORS[k].rhythm,
                           "source": _meta_text((fm.get(k) or {}).get("source"), 60) if isinstance(fm.get(k), dict) else None,
                           "observations": (fm.get(k) or {}).get("observations") if isinstance(fm.get(k), dict) and isinstance((fm.get(k) or {}).get("observations"), int) else None,
                           "first": _meta_text((fm.get(k) or {}).get("first"), 10) if isinstance(fm.get(k), dict) else None,
                           "last": _meta_text((fm.get(k) or {}).get("last"), 10) if isinstance(fm.get(k), dict) else None}
                       for k in factors.FACTORS}
    out.snapshot_id, out.inputs_hash = sid, digest
    out.sectors, out.stocks = len(ents["sector"]), len(ents["stock"])
    return out, as_of, scope


async def write_factor_betas(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Called inside the results transaction. A new snapshot, never a change to an old one: its rows, then the snapshot marked complete. The same
    inputs give the same snapshot id, so a second run on the same inputs writes nothing new (its rows are the ones already held). Then the oldest
    snapshots beyond KEEP_SNAPSHOTS are removed whole, never the newest full one."""
    sid = getattr(rows, "snapshot_id", "")
    held = await conn.fetchrow("SELECT status, rows FROM factor_beta_snapshots WHERE snapshot_id = $1", sid)
    if held and held["status"] == "complete":
        return int(held["rows"])
    if held:   # a snapshot left half-written (cannot happen inside one transaction; removed rather than trusted)
        await conn.execute("DELETE FROM factor_beta_snapshots WHERE snapshot_id = $1", sid)
    await conn.execute("INSERT INTO factor_beta_snapshots (snapshot_id, as_of, method_version, scope, status, run_id, inputs_hash, factors) "
                       "VALUES ($1, $2, $3, $4, 'writing', $5, $6, $7::jsonb)", sid, as_of, factors.VERSION, scope, run_id,
                       getattr(rows, "inputs_hash", ""), json.dumps(getattr(rows, "factor_meta", {})))
    await conn.copy_records_to_table("factor_betas", columns=["snapshot_id", "entity_type", "entity", "factor", "win", "status", "beta", "nw_se", "t_stat",
                                                              "r2", "sign_stability", "sub_windows", "nw_lag", "n", "sample_start", "sample_end", "as_of"],
                                     records=[(sid, *r, as_of) for r in rows])
    await conn.execute("UPDATE factor_beta_snapshots SET status = 'complete', completed_at = clock_timestamp(), rows = $2, sectors = $3, stocks = $4 "
                       "WHERE snapshot_id = $1", sid, len(rows), getattr(rows, "sectors", 0), getattr(rows, "stocks", 0))
    await conn.execute("DELETE FROM factor_beta_snapshots WHERE status = 'complete' AND snapshot_id IN ("
                       "SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC OFFSET $1) "
                       "AND snapshot_id <> COALESCE((SELECT snapshot_id FROM factor_beta_snapshots WHERE status = 'complete' AND scope = 'full' "
                       "ORDER BY as_of DESC, completed_at DESC LIMIT 1), '')", KEEP_SNAPSHOTS)
    return len(rows)


async def summary_factor_betas(conn: Any) -> Dict[str, Any]:
    """What Console > Data health > Offloaded work shows: the newest complete snapshot, and a look at the sectors that moved most and least with
    Brent, the rupee, the US 10-year yield and the S&P 500 over 250 sessions (the same shape as world-betas' summary)."""
    s = await conn.fetchrow("SELECT * FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    full_n = await conn.fetchval("SELECT stocks FROM factor_beta_snapshots WHERE status = 'complete' AND scope = 'full' "
                                 "ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    base = {"factors": {k: f.label for k, f in factors.FACTORS.items()}, "windows": list(factors.WINDOWS), "note": factors.NOTE}
    if s is None:
        return {"rows": 0, "companies": 0, "asOf": None, "computedAt": None, "fullCompanies": 0, "reducedCompanies": 0, "examples": [], **base}
    small = await conn.fetchval("SELECT count(*) FROM factor_betas WHERE snapshot_id = $1 AND status = 'n_too_small'", s["snapshot_id"])
    examples = []
    for k in ("brent", "usdinr", "us10y", "sp500"):
        got = [dict(r) for r in await conn.fetch("SELECT entity, beta, r2 FROM factor_betas WHERE snapshot_id = $1 AND entity_type = 'sector' "
                                                 "AND factor = $2 AND win = 250 AND status = 'ok' ORDER BY entity", s["snapshot_id"], k)]
        pair = lambda r: {"symbol": r["entity"], "beta": r["beta"], "corr": round(math.copysign(math.sqrt(r["r2"]), r["beta"]), 4)}   # noqa: E731
        got.sort(key=lambda r: -pair(r)["corr"])       # the Console's heading names correlation: highest and lowest by it
        examples.append({"factor": k, "label": factors.FACTORS[k].label, "highest": [pair(r) for r in got[:3]],
                         "lowest": [pair(r) for r in got[::-1][:3]] if len(got) > 3 else []})
    return {"rows": s["rows"], "companies": s["stocks"], "asOf": s["as_of"].isoformat(),
            "computedAt": s["completed_at"].isoformat() if s["completed_at"] else None, "fullCompanies": full_n or 0,
            "reducedCompanies": s["stocks"] if s["scope"] == "reduced" else 0, "snapshotId": s["snapshot_id"], "scope": s["scope"],
            "nTooSmall": small, "examples": examples, **base,
            "note": factors.NOTE + f" Snapshot {s['snapshot_id']}: {s['sectors']} sectors and {s['stocks']} companies; {small} figures show "
                                   "N too small (fewer sessions than half the window)."}


TASKS: Dict[str, OffloadTask] = {t.name: t for t in (
    OffloadTask(name=betas.TASK, title="World betas of Indian companies",
                what="how each listed company's daily price moved with the US 10-year yield, the dollar index, Brent crude and the rupee "
                     "(beta and correlation over 60 and 250 sessions)",
                runner="github", workflow="offload-world-betas.yml",
                export=export_betas, validate=validate_betas, write=write_betas, summary=summary_betas, compute=betas.compute,
                # 2 Jan 2027: built ahead, like analog-stats: 13 to 67 s in the web route on six runs, each statement against the website's 10 s limit
                fallback_text="the betas of the 100 largest companies by market value", precompute=True),
    # Part 14a (docs/WORLD.md D65-D68): dispatched by its own job, impact-stats, on weekday nights only (the sector job has the mornings and the
    # weekend nights, docs/JOBS.md 4b); its freshness counts weekday hours, its promise is one snapshot after each trading day.
    OffloadTask(name=factors.TASK, title="Factor statistics of sectors and companies",
                what="how the 35 FinLit sectors and the 500 largest companies moved with 15 world series (beta with its Newey-West standard "
                     "error, t, R squared, sign stability, N and sample period over 250 and 750 sessions), as immutable snapshots",
                runner="github", workflow="offload-factor-betas.yml",
                export=export_factor_betas, validate=validate_factor_betas, write=write_factor_betas, summary=summary_factor_betas,
                compute=factors.compute, deadline_min=150, fresh_h=30.0, stale_h=54.0, fallback_limit=100,
                fallback_text="the statistics of the 35 sectors and the 100 largest companies", part=14, job="impact-stats",
                # 2 Jan 2027: built ahead: 16 to 27 s in the web route, and on 1 Jan at 18:53 UTC all four tries ended on the 503 of its time limit
                sla_kind="session", sla_h=16.0, weekday_age=True, precompute=True,
                when="Sent on weekday nights (Monday to Friday, from 23:00 IST; the sector job has the mornings and the weekend nights) by the "
                     "impact-stats job"),
)}

# The order of TASKS is what the Console, /api/jobs/status and the dispatcher show and walk. analog-stats and own-writer add themselves from
# their own modules, so plain dict insertion would follow whichever module a process imported first (importing analog_tasks first runs this
# file's imports below while analog_tasks is half-loaded, so own-writer lands before analog-stats). register() keeps one fixed order instead;
# a task not in ORDER goes after these, in the order it was added.
ORDER: Tuple[str, ...] = (betas.TASK, factors.TASK, "analog-stats", "own-writer", "deep-writer", "news-sentiment", "own-embed-learn")


def register(task: OffloadTask) -> OffloadTask:
    TASKS[task.name] = task
    rank = {n: i for i, n in enumerate(ORDER)}
    ordered = sorted(TASKS.items(), key=lambda kv: rank.get(kv[0], len(ORDER)))
    TASKS.clear()
    TASKS.update(ordered)
    return task


# Part 14b (docs/WORLD.md D85-D88): analogs and event studies (analog-stats), dispatched by the same weekday-night job as factor-betas
# (impact-stats), after it. analog_tasks.py imports this module's helpers and adds its task to TASKS itself; importing it here makes sure it is
# registered whichever of the two modules is imported first.
from . import analog_tasks as _an  # noqa: E402,F401


# Task #814 (FinLit AI plan F6): our own writer (own-writer), dispatched by its own night job (own-writer: ask/ownwriter.run reads tonight's
# packs first). Registered the same way as analog-stats.
from . import writer_tasks as _ow  # noqa: E402,F401

# Task #862 (FinLit AI plan A3-auto): the deep reports' prose (deep-writer), dispatched weekly by its own job (deep-auto, Saturday evening).
from . import deep_writer_tasks as _dw  # noqa: E402,F401

# Task #899 (the coordinator, 22 Dec 2026): news and filing sentiment (news-sentiment), dispatched by offload-dispatch from 00:30 IST; the
# server's own news-sentiment job skips only while these results are inside its promise and at most one run's items wait (sentiment_tasks.server_job_plan).
from . import sentiment_tasks as _ns  # noqa: E402,F401
# Task #899 (the coordinator, 22 Dec 2026): FinLit's own vectors for the free Learn pieces (own-embed-learn), dispatched by offload-dispatch; the
# server's own-embed job leaves those pieces to it only while its results are inside their promise and at most one run's pieces wait
# (embed_tasks.server_job_plan).
from . import embed_tasks as _oe  # noqa: E402,F401
