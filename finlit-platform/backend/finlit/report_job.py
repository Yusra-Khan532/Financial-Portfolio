"""Part 13R: the company report PDFs, made in the jobs container (never in the website's process) and kept on the exports volume.

The Console's "Download PDFs" (Data source > compare view) queues a company (flows_meta report-pdfs:queue); the `report-pdfs` job (probe
"report-pdfs": the queue is not empty) makes, for each basis: 1 the FinEdge report, 2 the FinLit Data Platform report, 3 the comparison, plus the
comparison as CSV, in REPORT_DIR/<SYMBOL>/<run>/ (the last KEEP_RUNS runs a company). The Console then downloads them as one zip.
`python -m finlit.worker report-pdfs --symbols RELIANCE` makes them at once on the server (the first run).

One company at a time; each bundle is dropped once compared (2 GB server). The FinEdge path holds back while a visitor waits for a report (the same
yield as every bulk job). The platform's key travels in a header only; no file, log line or URL here carries it (tests/test_report_pdf.py)."""
from __future__ import annotations

import io
import json
import logging
import os
import re
import shutil
import time
import zipfile
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from . import data_source as dsrc
from . import dataplatform as dp
from . import report_pdf as rp
from . import report_sources as rs
from .finedge import FinEdgeClient

log = logging.getLogger("finlit.report_job")

REPORT_DIR = os.getenv("REPORT_PDF_DIR", "/data/exports/reports")
META_QUEUE = "report-pdfs:queue"
META_STATUS = "report-pdfs:status:"            # + symbol
KEEP_RUNS = 3
MAX_QUEUE = 20
SYMBOL_RE = re.compile(r"^[A-Z0-9&-]{1,20}$")
STATEMENTS = ("both", "consolidated", "standalone")


def _now_z() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


def safe_symbol(symbol: str) -> str:
    s = (symbol or "").strip().upper()
    if not SYMBOL_RE.match(s):
        raise ValueError("unknown symbol")
    return s


def _dir_name(symbol: str) -> str:
    return symbol.replace("&", "and")          # a folder and file name without "&"


# ------------------------------------------------------------------------------------------------ the queue and the status (flows_meta)
async def _meta(conn, key: str) -> Optional[Dict[str, Any]]:
    raw = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", key)
    if raw is None:
        return None
    return json.loads(raw) if isinstance(raw, str) else raw


async def _put(conn, key: str, body: Dict[str, Any]) -> None:
    await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) "
                       "ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body, updated_at = now()", key, json.dumps(body, default=str))


async def enqueue(pool, symbol: str, statement: str, by: str) -> Dict[str, Any]:
    """Queue a company (once; a second request while it waits changes nothing). Returns its status."""
    symbol = safe_symbol(symbol)
    statement = statement if statement in STATEMENTS else "both"
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('report-pdfs:queue'))")
            q = (await _meta(conn, META_QUEUE)) or {"items": []}
            items = [i for i in q.get("items") or [] if isinstance(i, dict)]
            if not any(i.get("symbol") == symbol for i in items):
                if len(items) >= MAX_QUEUE:
                    raise OverflowError(f"{MAX_QUEUE} companies are already waiting; try again when they are done")
                items.append({"symbol": symbol, "statement": statement, "by": by, "at": _now_z()})
                await _put(conn, META_QUEUE, {"items": items})
                st = (await _meta(conn, META_STATUS + symbol)) or {}
                await _put(conn, META_STATUS + symbol, {**st, "symbol": symbol, "state": "queued", "statement": statement, "queuedAt": items[-1]["at"],
                                                        "queuedBy": by, "error": None})
            return (await _meta(conn, META_STATUS + symbol)) or {}


async def status(pool, symbol: str) -> Dict[str, Any]:
    symbol = safe_symbol(symbol)
    async with pool.acquire() as conn:
        st = (await _meta(conn, META_STATUS + symbol)) or {"symbol": symbol, "state": "none"}
        q = (await _meta(conn, META_QUEUE)) or {"items": []}
    ahead = next((i for i, x in enumerate(q.get("items") or []) if x.get("symbol") == symbol), None)
    if ahead is not None:
        st["position"] = ahead + 1
    st["files"] = [f for f in st.get("files") or [] if os.path.isfile(os.path.join(REPORT_DIR, _dir_name(symbol), st.get("run") or "", f))]
    return st


STALE_TAKEN_S = 40 * 60          # a company taken by a run that was stopped (a restart, the time limit) is taken again after this long


def _free(item: Dict[str, Any], now: float) -> bool:
    return not item.get("takenAt") or now - float(item["takenAt"]) > STALE_TAKEN_S


async def has_work(store) -> bool:
    async with store.pool.acquire() as conn:
        q = await _meta(conn, META_QUEUE)
    now = time.time()
    return any(_free(i, now) for i in (q or {}).get("items") or [] if isinstance(i, dict))


async def _take(pool) -> Optional[Dict[str, Any]]:
    """The first company no run is working on; it stays in the queue (marked) until it is finished, so a stopped run's company is done again."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('report-pdfs:queue'))")
            q = (await _meta(conn, META_QUEUE)) or {"items": []}
            items = [i for i in q.get("items") or [] if isinstance(i, dict)]
            now = time.time()
            item = next((i for i in items if _free(i, now)), None)
            if item is None:
                return None
            item["takenAt"] = now
            await _put(conn, META_QUEUE, {"items": items})
            return dict(item)


async def _finish(pool, symbol: str) -> None:
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('report-pdfs:queue'))")
            q = (await _meta(conn, META_QUEUE)) or {"items": []}
            await _put(conn, META_QUEUE, {"items": [i for i in q.get("items") or [] if isinstance(i, dict) and i.get("symbol") != symbol]})


async def _set(pool, symbol: str, **kw: Any) -> None:
    async with pool.acquire() as conn:
        st = (await _meta(conn, META_STATUS + symbol)) or {"symbol": symbol}
        await _put(conn, META_STATUS + symbol, {**st, **kw})


# ------------------------------------------------------------------------------------------------ making the PDFs
async def make_reports(settings: Any, symbol: str, statement: str = "both", out_dir: Optional[str] = None, *, fe_client: Optional[FinEdgeClient] = None,
                       platform_inner: Any = None, today: Optional[date] = None) -> Dict[str, Any]:
    """The PDFs (and the comparison CSV) for one company, each basis: 1 FinEdge, 2 FinLit Data Platform, 3 the comparison. Writes into
    out_dir/<SYMBOL>/<run>/ and returns {run, dir, files, bases, notes}."""
    symbol = safe_symbol(symbol)
    now = rs.utc_now()
    run = now.strftime("%Y%m%d-%H%M%S")
    folder = os.path.join(out_dir or REPORT_DIR, _dir_name(symbol), run)
    os.makedirs(folder, exist_ok=True)
    files: List[str] = []
    notes: List[str] = []
    bases_done: List[Dict[str, Any]] = []
    platform_ok = dp.platform_configured(settings)
    if not platform_ok:
        notes.append("DATA_PLATFORM_API_KEY is not set on the server: only the FinEdge report was made (2 and 3 need the platform).")
    own = fe_client is None
    client = fe_client or FinEdgeClient(settings, routed=False)
    seen: set = set()
    try:
        for basis in rs.bases(statement):
            t0 = time.monotonic()
            fe = await rs.finedge_report(settings, symbol, basis, now, client=client)
            used = fe.get("statementUsed") or basis
            if used in seen:                                   # consolidated fell back to standalone: one set is enough
                notes.append(f"{basis.capitalize()} accounts: FinEdge has none for {symbol}; the {used} set covers it.")
                rs.release(fe)
                continue
            seen.add(used)
            stem = f"{_dir_name(symbol)}-{used}"
            files.append(_write(folder, f"{stem}-1-finedge.pdf", rp.render_report_pdf(fe, generated_at=now)))
            entry: Dict[str, Any] = {"basis": used, "requested": basis, "finedgeErrors": fe.get("errors") or {}}
            if platform_ok:
                pf = await rs.platform_report(settings, symbol, used, now, inner=platform_inner)
                files.append(_write(folder, f"{stem}-2-finlit-data-platform.pdf", rp.render_report_pdf(pf, generated_at=now)))
                cmp = await dsrc.compare_company(settings, symbol, used, today=today, fe_bundle=fe["bundle"], pf_bundle=pf["bundle"], pf_answers=pf["parts"])
                files.append(_write(folder, f"{stem}-3-comparison.pdf", rp.render_comparison_pdf(cmp, generated_at=now, fe=fe, pf=pf)))
                files.append(_write(folder, f"{stem}-comparison.csv", dp.redact_secrets(dsrc.compare_csv(cmp)).encode("utf-8")))
                entry.update(fields=cmp["fields"], categories=cmp["categories"], lagging=[x["part"] for x in cmp["lagging"]],
                             platformBasis=pf.get("statementUsed"), sectionSources={k: v["source"] for k, v in (pf.get("sectionSources") or {}).items()})
                rs.release(fe, pf)
                del cmp
            else:
                rs.release(fe)
            entry["seconds"] = round(time.monotonic() - t0, 1)
            bases_done.append(entry)
    finally:
        if own:
            await client.aclose()
    _prune(os.path.dirname(folder))
    return {"run": run, "dir": folder, "files": files, "bases": bases_done, "notes": notes, "generatedAt": now.isoformat()}


def _write(folder: str, name: str, data: bytes) -> str:
    path = os.path.join(folder, name)
    tmp = path + ".part"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)
    return name


def _prune(company_dir: str) -> None:
    runs = sorted(d for d in os.listdir(company_dir) if re.fullmatch(r"\d{8}-\d{6}", d))
    for d in runs[:-KEEP_RUNS]:
        shutil.rmtree(os.path.join(company_dir, d), ignore_errors=True)


async def run(store, settings, max_minutes: float = 20.0, symbols: Optional[List[str]] = None, statement: str = "both", out_dir: Optional[str] = None,
              **kw: Any) -> Dict[str, Any]:
    """The job: the queued companies one at a time until the queue is empty or the time box is spent; `symbols` (the command line) first."""
    started = time.monotonic()
    done: List[Dict[str, Any]] = []
    todo = [{"symbol": safe_symbol(s), "statement": statement, "by": "command line"} for s in symbols or []]
    while time.monotonic() - started < max_minutes * 60:
        item = todo.pop(0) if todo else (None if symbols else await _take(store.pool))
        if not item:
            break
        sym = item["symbol"]
        await _set(store.pool, sym, state="running", startedAt=_now_z(), error=None)
        try:
            client = FinEdgeClient(settings, routed=False)
            client.yield_to = lambda: store.redis.exists(store.READER_FLAG)   # a visitor's report goes first on FinEdge's limit
            try:
                res = await make_reports(settings, sym, item.get("statement") or "both", out_dir, fe_client=client, **kw)
            finally:
                await client.aclose()
            await _set(store.pool, sym, state="done", run=res["run"], files=res["files"], bases=res["bases"], notes=res["notes"],
                       generatedAt=res["generatedAt"], by=item.get("by"))
            done.append({"symbol": sym, "files": len(res["files"]), "run": res["run"]})
            log.info("report pdfs %s: %d files in %s", sym, len(res["files"]), res["run"])
        except Exception as exc:   # one company failing never stops the others; the Console shows why
            why = dp.redact_secrets(f"{type(exc).__name__}: {exc}")[:300]
            log.warning("report pdfs %s failed: %s", sym, why)
            await _set(store.pool, sym, state="failed", error=why, failedAt=_now_z())
            done.append({"symbol": sym, "error": why})
        await _finish(store.pool, sym)
    return {"done": done, "seconds": round(time.monotonic() - started, 1)}


def zip_latest(symbol: str, st: Dict[str, Any]) -> Optional[bytes]:
    """The latest run's files as one zip (the Console's download), or None when there is none."""
    symbol = safe_symbol(symbol)
    run_id = st.get("run") or ""
    if not re.fullmatch(r"\d{8}-\d{6}", run_id):
        return None
    folder = os.path.join(REPORT_DIR, _dir_name(symbol), run_id)
    names = [f for f in st.get("files") or [] if re.fullmatch(r"[A-Za-z0-9._-]+\.(pdf|csv)", f) and os.path.isfile(os.path.join(folder, f))]
    if not names:
        return None
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in names:
            z.write(os.path.join(folder, f), arcname=f"{_dir_name(symbol)}-{run_id}/{f}")
        z.writestr(f"{_dir_name(symbol)}-{run_id}/README.txt",
                   "FinEdge vs FinLit Data Platform: company report PDFs. For internal comparison only.\n"
                   "1 = the report from FinEdge as finlitventures.com shows it; 2 = the same report from the FinLit Data Platform; 3 = the comparison.\n"
                   + "".join(f"Note: {n}\n" for n in st.get("notes") or []))
    return buf.getvalue()
