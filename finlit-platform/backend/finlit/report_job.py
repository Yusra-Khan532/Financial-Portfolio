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
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from . import dataplatform as dp

# report_pdf (reportlab), report_sources and data_source are imported where the PDFs are made: the website imports this module for the queue,
# the status and the zip only, and never loads reportlab.

log = logging.getLogger("finlit.report_job")

REPORT_DIR = os.getenv("REPORT_PDF_DIR", "/data/exports/reports")
META_QUEUE = "report-pdfs:queue"
META_STATUS = "report-pdfs:status:"            # + symbol
KEEP_RUNS = 3
STARTS_BEFORE_END = 8         # minutes: no new company this close to the run's own deadline (a company takes 1-3 minutes a basis)
MAX_ATTEMPTS = 2               # a company whose run is stopped twice (killed at the time limit, a restart) is marked failed, never retried forever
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


def _inside(*parts: str) -> Optional[str]:
    """A path under REPORT_DIR, or None when the parts would lead outside it (the symbol, the run id and the file names are checked by their
    patterns already; this is the last word on where a read can go)."""
    base = os.path.realpath(REPORT_DIR)
    path = os.path.realpath(os.path.join(base, *parts))
    return path if path.startswith(base + os.sep) else None


def _run_file(symbol: str, run_id: str, name: str) -> Optional[str]:
    if not (re.fullmatch(r"\d{8}-\d{6}", run_id or "") and re.fullmatch(r"[A-Za-z0-9._-]+\.(pdf|csv)", name or "")):
        return None
    path = _inside(_dir_name(symbol), run_id, name)
    return path if path and os.path.isfile(path) else None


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
    st["files"] = [f for f in st.get("files") or [] if _run_file(symbol, str(st.get("run") or ""), str(f))]
    st.pop("dir", None)
    return st


STALE_TAKEN_S = 40 * 60          # a company taken by a run that was stopped (a restart, the time limit) is taken again after this long


def _ist_day() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()


def _free(item: Dict[str, Any], now: float, day: Optional[str] = None) -> bool:
    """Waiting for a run: not taken (or taken by a run that stopped long ago), and not held for FinEdge's daily limit today."""
    if item.get("waitDay") and item["waitDay"] == (day or _ist_day()):
        return False
    return not item.get("takenAt") or now - float(item["takenAt"]) > STALE_TAKEN_S


async def _limit_today(conn) -> bool:
    """FinEdge said its daily limit is reached today (the capture's record): the report job waits for the next IST day too."""
    from .finedge_capture import META_LIMIT
    lim = await _meta(conn, META_LIMIT)
    return bool(lim and lim.get("day") == _ist_day())


async def has_work(store) -> bool:
    async with store.pool.acquire() as conn:
        q = await _meta(conn, META_QUEUE)
        if not (q and q.get("items")) or await _limit_today(conn):
            return False
    now = time.time()
    return any(_free(i, now) for i in q.get("items") or [] if isinstance(i, dict))


async def _take(pool) -> Optional[Dict[str, Any]]:
    """The first company no run is working on; it stays in the queue (marked) until it is finished, so a stopped run's company is done again,
    at most MAX_ATTEMPTS times (then it is marked failed). None while FinEdge's daily limit holds."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('report-pdfs:queue'))")
            if await _limit_today(conn):
                return None
            q = (await _meta(conn, META_QUEUE)) or {"items": []}
            items = [i for i in q.get("items") or [] if isinstance(i, dict)]
            now = time.time()
            while True:
                item = next((i for i in items if _free(i, now)), None)
                if item is None:
                    await _put(conn, META_QUEUE, {"items": items})
                    return None
                if int(item.get("attempts") or 0) >= MAX_ATTEMPTS:      # stopped twice before finishing: give up on it, say why
                    items.remove(item)
                    st = (await _meta(conn, META_STATUS + item["symbol"])) or {"symbol": item["symbol"]}
                    await _put(conn, META_STATUS + item["symbol"], {**st, "state": "failed", "failedAt": _now_z(),
                                                                     "error": f"stopped {MAX_ATTEMPTS} times before the PDFs were written (time limit or restart)"})
                    continue
                item["takenAt"] = now
                item["attempts"] = int(item.get("attempts") or 0) + 1
                item.pop("waitDay", None)
                await _put(conn, META_QUEUE, {"items": items})
                return dict(item)


async def _hold_for_limit(pool, symbol: str) -> None:
    """FinEdge's daily limit: the company stays queued (attempt not counted) and waits for the next IST day."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('report-pdfs:queue'))")
            q = (await _meta(conn, META_QUEUE)) or {"items": []}
            items = [i for i in q.get("items") or [] if isinstance(i, dict)]
            for i in items:
                if i.get("symbol") == symbol:
                    i.update(takenAt=None, waitDay=_ist_day(), attempts=max(0, int(i.get("attempts") or 1) - 1))
            await _put(conn, META_QUEUE, {"items": items})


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
async def make_reports(settings: Any, symbol: str, statement: str = "both", out_dir: Optional[str] = None, *, fe_client: Any = None,
                       platform_inner: Any = None, today: Optional[date] = None) -> Dict[str, Any]:
    """The PDFs (and the comparison CSV) for one company, each basis: 1 FinEdge, 2 FinLit Data Platform, 3 the comparison. Written into
    out_dir/<SYMBOL>/<run>.part/ and renamed to <run>/ only when every file is written, so a stopped run never leaves a half folder that counts
    as a run. Returns {run, dir, files, bases, notes}. Raises report_sources.DailyLimit when FinEdge says its daily limit is reached."""
    from . import data_source as dsrc
    from . import report_pdf as rp
    from . import report_sources as rs
    symbol = safe_symbol(symbol)
    now = rs.utc_now()
    run = now.strftime("%Y%m%d-%H%M%S")
    final = os.path.join(out_dir or REPORT_DIR, _dir_name(symbol), run)
    folder = final + ".part"
    os.makedirs(folder, exist_ok=True)
    files: List[str] = []
    notes: List[str] = []
    bases_done: List[Dict[str, Any]] = []
    platform_ok = dp.platform_configured(settings)
    if not platform_ok:
        notes.append("DATA_PLATFORM_API_KEY is not set on the server: only the FinEdge report was made (2 and 3 need the platform).")
    own = fe_client is None
    client = fe_client or rs.ReportFinEdgeClient(settings)
    seen: set = set()
    try:
        for basis in rs.bases(statement):
            if basis in seen:                                  # consolidated already fell back to standalone: no second fetch of the same set
                notes.append(f"{basis.capitalize()} accounts: the set above is already {basis}.")
                continue
            t0 = time.monotonic()
            fe = await rs.finedge_report(settings, symbol, basis, now, client=client)
            used = fe.get("statementUsed") or basis
            if used in seen:
                rs.release(fe)
                continue
            seen.add(used)
            if used != basis:
                notes.append(f"{basis.capitalize()} accounts asked for; FinEdge's report settled on {used} (as the website does), and the platform was asked for {used} too.")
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
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        if own:
            await client.aclose()
    os.replace(folder, final)
    _prune(os.path.dirname(final))
    return {"run": run, "dir": final, "files": files, "bases": bases_done, "notes": notes, "generatedAt": now.isoformat()}


def _write(folder: str, name: str, data: bytes) -> str:
    path = os.path.join(folder, name)
    tmp = path + ".part"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)
    return name


def _prune(company_dir: str) -> None:
    """The last KEEP_RUNS finished runs stay; a half folder (<run>.part) older than a day is a stopped run's and goes."""
    names = os.listdir(company_dir)
    runs = sorted(d for d in names if re.fullmatch(r"\d{8}-\d{6}", d))
    for d in runs[:-KEEP_RUNS]:
        shutil.rmtree(os.path.join(company_dir, d), ignore_errors=True)
    for d in names:
        p = os.path.join(company_dir, d)
        if d.endswith(".part") and time.time() - os.path.getmtime(p) > 86400:
            shutil.rmtree(p, ignore_errors=True)


async def run(store, settings, max_minutes: float = 20.0, symbols: Optional[List[str]] = None, statement: str = "both", out_dir: Optional[str] = None,
              **kw: Any) -> Dict[str, Any]:
    """The job: the queued companies one at a time until the queue is empty or the time box is spent; `symbols` (the command line) instead.
    The Console's status (and its zip) follows the runs written to REPORT_DIR; a command-line run into another folder (--out) leaves it as it was.
    A second company is not started when less than STARTS_BEFORE_END minutes remain, so a run is not killed at the job's limit half-way."""
    from .report_sources import DailyLimit, ReportFinEdgeClient
    started = time.monotonic()
    done: List[Dict[str, Any]] = []
    todo = [{"symbol": safe_symbol(s), "statement": statement, "by": "command line"} for s in symbols or []]
    to_console = out_dir is None or os.path.realpath(out_dir) == os.path.realpath(REPORT_DIR)
    while time.monotonic() - started < max_minutes * 60:
        if done and time.monotonic() - started > (max_minutes - STARTS_BEFORE_END) * 60:
            break
        item = todo.pop(0) if todo else (None if symbols else await _take(store.pool))
        if not item:
            break
        sym = item["symbol"]
        if to_console:
            await _set(store.pool, sym, state="running", startedAt=_now_z(), error=None)
        try:
            client = ReportFinEdgeClient(settings)
            client.yield_to = lambda: store.redis.exists(store.READER_FLAG)   # a visitor's report goes first on FinEdge's limit
            try:
                res = await make_reports(settings, sym, item.get("statement") or "both", out_dir, fe_client=client, **kw)
            finally:
                await client.aclose()
            if to_console:
                await _set(store.pool, sym, state="done", run=res["run"], files=res["files"], bases=res["bases"], notes=res["notes"],
                           generatedAt=res["generatedAt"], by=item.get("by"))
            done.append({"symbol": sym, "files": len(res["files"]), "run": res["run"], "dir": res["dir"], "names": res["files"], "notes": res["notes"]})
            log.info("report pdfs %s: %d files in %s", sym, len(res["files"]), res["run"])
        except DailyLimit as exc:     # FinEdge's limit is shared with the visitors: stop the run, keep the company queued for the next IST day
            why = dp.redact_secrets(str(exc))[:300]
            log.warning("report pdfs %s: %s", sym, why)
            if not symbols:
                await _hold_for_limit(store.pool, sym)
            if to_console:
                await _set(store.pool, sym, state="queued" if not symbols else "failed", error=why)
            done.append({"symbol": sym, "error": why})
            break
        except Exception as exc:   # one company failing never stops the others; the Console shows why
            why = dp.redact_secrets(f"{type(exc).__name__}: {exc}")[:300]
            log.warning("report pdfs %s failed: %s", sym, why)
            if to_console:
                await _set(store.pool, sym, state="failed", error=why, failedAt=_now_z())
            done.append({"symbol": sym, "error": why})
        if not symbols:
            await _finish(store.pool, sym)
    return {"done": done, "seconds": round(time.monotonic() - started, 1)}


def zip_latest(symbol: str, st: Dict[str, Any]) -> Optional[bytes]:
    """The latest run's files as one zip (the Console's download), or None when there is none."""
    symbol = safe_symbol(symbol)
    run_id = st.get("run") or ""
    if not re.fullmatch(r"\d{8}-\d{6}", run_id):
        return None
    found = [(f, p) for f in st.get("files") or [] if (p := _run_file(symbol, run_id, str(f)))]
    if not found:
        return None
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f, p in found:
            z.write(p, arcname=f"{_dir_name(symbol)}-{run_id}/{f}")
        z.writestr(f"{_dir_name(symbol)}-{run_id}/README.txt",
                   "FinEdge vs FinLit Data Platform: company report PDFs. For internal comparison only.\n"
                   "1 = the report from FinEdge as finlitventures.com shows it; 2 = the same report from the FinLit Data Platform; 3 = the comparison.\n"
                   + "".join(f"Note: {n}\n" for n in st.get("notes") or []))
    return buf.getvalue()
