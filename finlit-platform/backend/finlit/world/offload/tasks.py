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

from . import betas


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


def p_min(inputs_n: int) -> int:
    return int(math.ceil(inputs_n * TASKS[betas.TASK].min_coverage)) if betas.TASK in TASKS else inputs_n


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


TASKS: Dict[str, OffloadTask] = {t.name: t for t in (
    OffloadTask(name=betas.TASK, title="World betas of Indian companies",
                what="how each listed company's daily price moved with the US 10-year yield, the dollar index, Brent crude and the rupee "
                     "(beta and correlation over 60 and 250 sessions)",
                runner="github", workflow="offload-world-betas.yml",
                export=export_betas, validate=validate_betas, write=write_betas, summary=summary_betas, compute=betas.compute,
                fallback_text="the betas of the 100 largest companies by market value"),
)}
