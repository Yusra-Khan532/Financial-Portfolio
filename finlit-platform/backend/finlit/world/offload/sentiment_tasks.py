"""Task #899 (the coordinator, 22 Dec 2026): the server side of the offloaded task news-sentiment. The free machine (sentiment_runner.py) runs the
model; everything else stays here.

  export    the items the server's news-sentiment job would read next (sentiment.PENDING_SQL: not read yet, read by an older model or text rules, or
            whose text changed), newest first, at most MAX_ITEMS: each item's id, its text hash, and the text the model reads (sentiment.gate), or no
            text when the item is routine or has no content of its own (the model never sees it). The model version and the SHA-256 of the
            server's own model file go with it, so the free machine scores with exactly this model or not at all. News items and exchange filings
            are public: no member's data, no key.
  validate  the shape, the model version and file, each score's range.
  write     each item read again on arrival: a score is kept only while the item's text hash is still the one scored; the routine list, the
            content gate and the event facts are applied here exactly as the server's job applies them (sentiment.score_pending), and the row is
            stored through the same UPSERT_SQL. The same run twice is one write (the ledger).

The server's own news-sentiment job is the fallback (server_job_plan): it skips only while the offload's last results from the free machine are
inside the job's promise (OFFLOAD_PROMISE_H, its 30 hours: offload_fresh) AND at most one offload run's items (MAX_ITEMS) wait; with more waiting
it scores too, oldest first, and once the results are older than the promise it scores exactly as before. The offload-dispatch job's own fallback for this task stores nothing (there is no
reduced version worth the model's memory in that light job): the server's job takes over by its promise instead.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

from . import sentiment_runner as R
from . import tasks as T
from .tasks import Rejected

TASK = R.TASK
MAX_ITEMS = 12000            # items exported per run: at the measured 25-30 texts a second on one core, under the runner's ten minutes of scoring
OFFLOAD_PROMISE_H = 30.0     # the server's news-sentiment job's promise (jobs/registry.py): older results than this, and the server scores itself
DISPATCH_FROM = (0, 30)      # IST: the quietest part of the NIGHT window for the repository's Actions (run history of 18-21 Dec 2026)
_HASH = re.compile(r"^[0-9a-f]{32}$")
_SHA_CACHE: Dict[tuple, str] = {}

# The items' current text hashes, by id: the same expression as sentiment.PENDING_SQL, so a score is kept only for the text that was scored.
CURRENT_SQL = """
SELECT f.id, f.kind, f.category, f.title, f.summary, f.lead, f.lead_src, f.auto,
  md5($1::text || chr(31) || coalesce(f.kind, '') || chr(31) || coalesce(f.category, '') || chr(31) || coalesce(f.title, '') || chr(31)
      || coalesce(f.summary, '') || chr(31) || coalesce(f.lead, '')) AS h
FROM feed_items f WHERE f.id = ANY($2::bigint[])"""
ROUTINE_SQL = "SELECT name, pattern, unless, reviewed_on FROM sentiment_routine WHERE active ORDER BY name"
FRESH_SQL = ("SELECT max(finished_at) FROM offload_runs WHERE task = $1 AND status = 'ok' AND runner <> 'server' AND scope = 'full' "
             "AND finished_at > $2")


def server_model() -> Optional[Dict[str, str]]:
    """{"version", "sha256"} of the server's own sentiment model (finlit/sentiment.py's MODEL_DIR), or None when its files are not in this image.
    The version is what score_pending stamps (model version + text rules); the file's hash is read once per file (its size and time)."""
    from ... import sentiment
    folder = Path(sentiment.MODEL_DIR)
    onnx, meta = folder / "model.onnx", folder / "meta.json"
    if not (onnx.exists() and meta.exists()):
        return None
    st = onnx.stat()
    key = (str(onnx), st.st_size, st.st_mtime)
    if key not in _SHA_CACHE:
        h = hashlib.sha256()
        with onnx.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        _SHA_CACHE.clear()
        _SHA_CACHE[key] = h.hexdigest()
    return {"version": f"{json.loads(meta.read_text())['version']}+{sentiment.TEXT_RULES}", "sha256": _SHA_CACHE[key]}


async def _routine(conn: Any) -> None:
    """The routine list from sentiment_routine, as sentiment.load_routine reads it (the built-in list when the table cannot be read)."""
    from ... import sentiment
    try:
        rows = await conn.fetch(ROUTINE_SQL)
        sentiment._RULES = [(r["name"], sentiment._R(r["pattern"]), sentiment._R(r["unless"]) if r["unless"] else None) for r in rows] or None
    except Exception:                       # a missing table or a bad pattern: the built-in list (as load_routine)
        sentiment._RULES = None


async def export_news_sentiment(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The next items to read as one gzip JSON file (see the module's text). `limit` 0 (the offload-dispatch job's fallback): nothing; the server's
    news-sentiment job scores by its promise instead."""
    from ... import sentiment
    m = server_model()
    body: Dict[str, Any] = {"task": TASK, "asOf": date.today().isoformat(), **(meta or {})}
    if limit == 0:
        body.update(items=[], symbols=0, nothing="the server's news-sentiment job scores these once the offload is older than its promise")
    elif m is None:
        body.update(items=[], symbols=0, nothing="no sentiment model on the server to pin the version to")
    else:
        await _routine(conn)
        since = date.today() - timedelta(days=sentiment.LOOKBACK_DAYS)
        rows = await conn.fetch(sentiment.PENDING_SQL, sentiment.TEXT_RULES, m["version"], since, min(limit or MAX_ITEMS, MAX_ITEMS))
        items = []
        for r in rows:
            text = ""
            if not sentiment.is_routine(r["kind"], r["category"], r["title"]):
                text = sentiment.gate(bool(r["auto"]), r["category"], r["title"], r["summary"], r["lead"], r["lead_src"])["text"]
            items.append({"id": int(r["id"]), "h": r["h"], "t": text})
        body.update(model=m["version"], modelSha256=m["sha256"], items=items, symbols=len(items), toScore=sum(1 for i in items if i["t"]))
        if not items:
            body["nothing"] = "no item waits to be read"
    return gzip.compress(json.dumps(body, ensure_ascii=False).encode(), compresslevel=6, mtime=0), {"symbols": len(body["items"]), "days": 1}


def _prob(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0.0 <= float(v) <= 1.0


def validate_news_sentiment(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    """The shape, the model, the ranges. Rows: (id, text hash, score | None, pos, neu, neg). The server's own empty fallback is 'reduced'."""
    rows = p.get("rows")
    if not isinstance(rows, list) or len(rows) > MAX_ITEMS:
        raise Rejected(f"rows must be a list of at most {MAX_ITEMS}")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if p.get("fallback"):
        if rows:
            raise Rejected("the server's fallback for this task stores nothing")
        return [], as_of, "reduced"
    m = server_model()
    if m is None:
        raise Rejected("there is no sentiment model on the server to check the results against")
    if p.get("model") != m["version"] or p.get("modelSha256") != m["sha256"]:
        raise Rejected("results from another model, model file or text rules than the server's")
    items = p.get("items")
    if inputs_n is not None and (isinstance(items, bool) or not isinstance(items, int) or items != int(inputs_n)):
        raise Rejected("the items answered are not the items exported to this run")
    out, seen = [], set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise Rejected(f"row {i}: not an object")
        fid, h, s = r.get("id"), r.get("h"), r.get("score")
        if isinstance(fid, bool) or not isinstance(fid, int) or fid <= 0 or fid in seen:
            raise Rejected(f"row {i}: id missing, malformed or repeated")
        if not isinstance(h, str) or not _HASH.fullmatch(h):
            raise Rejected(f"row {i}: text hash malformed")
        if s is None:
            out.append((fid, h, None, None, None, None))
        else:
            pos, neu, neg = r.get("pos"), r.get("neu"), r.get("neg")
            if not (isinstance(s, (int, float)) and not isinstance(s, bool) and -1.0 <= float(s) <= 1.0) or not (_prob(pos) and _prob(neu) and _prob(neg)):
                raise Rejected(f"row {i}: score or probabilities out of range")
            if abs(float(pos) + float(neu) + float(neg) - 1.0) > 0.003 or abs(float(pos) - float(neg) - float(s)) > 0.002:
                raise Rejected(f"row {i}: the probabilities do not make the score")
            out.append((fid, h, float(s), float(pos), float(neu), float(neg)))
        seen.add(fid)
    return out, as_of, "full"


async def write_news_sentiment(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Inside the results transaction: each item read again; its row stored as the server's job stores it (sentiment.score_pending), only while
    its text hash is the one scored. Returns the rows stored."""
    from ... import sentiment
    if not rows:
        return 0
    m = server_model()
    if m is None:
        return 0
    await _routine(conn)
    cur = {r["id"]: r for r in await conn.fetch(CURRENT_SQL, sentiment.TEXT_RULES, [r[0] for r in rows])}
    vals = []
    for fid, h, s, pos, neu, neg in rows:
        r = cur.get(fid)
        if r is None or r["h"] != h:           # gone, or its text changed since it was exported: read again by a later run
            continue
        g = sentiment.gate(bool(r["auto"]), r["category"], r["title"], r["summary"], r["lead"], r["lead_src"])
        facts = sentiment.event_facts(f"{sentiment.subject_text(r['title'], r['category'])}. {g['text'] or ''}", r["category"]) if g["source"] != "none" else None
        fj = json.dumps(facts) if facts else None
        if sentiment.is_routine(r["kind"], r["category"], r["title"]):
            vals.append((fid, None, None, None, None, m["version"], "routine", h, g["source"], g["chars"], sentiment.PARSER_VERSION, fj))
        elif not g["text"] or s is None:
            vals.append((fid, None, None, None, None, m["version"], "empty", h, g["source"], g["chars"], sentiment.PARSER_VERSION, fj))
        else:
            vals.append((fid, round(s, 4), round(pos, 4), round(neu, 4), round(neg, 4), m["version"], "read", h, g["source"], g["chars"],
                         sentiment.PARSER_VERSION, fj))
    if vals:
        await conn.executemany(sentiment.UPSERT_SQL, vals)
    return len(vals)


async def summary_news_sentiment(conn: Any) -> Dict[str, Any]:
    from ... import sentiment
    m = server_model()
    last = await conn.fetchrow("SELECT run_id, finished_at, rows, runner FROM offload_runs WHERE task = $1 AND status = 'ok' AND runner <> 'server' "
                               "ORDER BY finished_at DESC LIMIT 1", TASK)
    left = None
    if m is not None:
        left = await conn.fetchval(sentiment.LEFT_SQL, sentiment.TEXT_RULES, m["version"], date.today() - timedelta(days=sentiment.LOOKBACK_DAYS))
    return {"rows": last["rows"] if last else 0, "computedAt": last["finished_at"].isoformat() if last and last["finished_at"] else None,
            "asOf": last["finished_at"].date().isoformat() if last and last["finished_at"] else None, "lastRun": last["run_id"] if last else None,
            "left": int(left) if left is not None else None, "model": m["version"] if m else None, "perRun": MAX_ITEMS,
            "note": "News and filing sentiment read by the server's own model on GitHub's free machines (the same pinned model, checked by its "
                    "file's SHA-256); each score kept only while the item's text is the one read. The server's news-sentiment job scores itself "
                    f"only when these results are older than {OFFLOAD_PROMISE_H:g} hours."}


async def offload_fresh(store: Any, now: Optional[datetime] = None) -> Optional[datetime]:
    """When the free machine last delivered full results inside the server job's promise (OFFLOAD_PROMISE_H), or None: then the server's own
    news-sentiment job scores (it is the fallback). Never raises: a fault reads as not fresh, so the server scores."""
    now = now or datetime.now(timezone.utc)
    try:
        async with store.pool.acquire() as conn:
            return await conn.fetchval(FRESH_SQL, TASK, now - timedelta(hours=OFFLOAD_PROMISE_H))
    except Exception:
        return None


async def pending_count(store: Any) -> Optional[int]:
    """How many items wait to be read by the server's model (sentiment.LEFT_SQL), or None when there is no model or the count fails."""
    from ... import sentiment
    m = server_model()
    if m is None:
        return None
    try:
        async with store.pool.acquire() as conn:
            return int(await conn.fetchval(sentiment.LEFT_SQL, sentiment.TEXT_RULES, m["version"],
                                           date.today() - timedelta(days=sentiment.LOOKBACK_DAYS)))
    except Exception:
        return None


async def server_job_plan(store: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    """What the server's own news-sentiment job (worker score-sentiment) does this run (task #899, the coordinator's rule of 22 Dec 2026):
      skip          the free machine's last full results are inside the promise (OFFLOAD_PROMISE_H) AND at most one of its runs (MAX_ITEMS)
                    waits: the next offload run clears it. The job records a success with nothing scored.
      oldest first  the results are inside the promise but more waits than one offload run can clear: the job scores as before, from the
                    oldest end, while the offload keeps reading from the newest (the write's text-hash check guards an item both read).
      newest first  the results are older than the promise (or there are none): the job scores exactly as before (the fallback).
    A count that cannot be read never makes the job skip."""
    at = await offload_fresh(store, now)
    if at is None:
        return {"action": "score", "oldestFirst": False, "why": f"no offload results inside the {OFFLOAD_PROMISE_H:g}-hour promise"}
    left = await pending_count(store)
    if left is not None and left <= MAX_ITEMS:
        return {"action": "skip", "result": {
            "ok": True, "status": "ok", "scored": 0, "left": left, "offloadAt": at.isoformat(timespec="seconds"),
            "skipped": f"scored on GitHub's free machines by the offload (news-sentiment) inside its {OFFLOAD_PROMISE_H:g}-hour promise, and the "
                       f"{left} items waiting fit in its next run; this job scores only when those results are older or more waits"}}
    return {"action": "score", "oldestFirst": True, "left": left,
            "why": f"the offload is inside its promise but {left if left is not None else 'an unknown number of'} items wait, more than one of "
                   f"its runs ({MAX_ITEMS}) clears: this job scores too, oldest first"}


async def server_job_skip(store: Any, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """The job's result when it skips this run (server_job_plan), else None."""
    plan = await server_job_plan(store, now)
    return plan["result"] if plan["action"] == "skip" else None


# ------------------------------------------------------------------------------------------------ the task (added to tasks.TASKS)
T.register(T.OffloadTask(
    name=TASK, title="News and filing sentiment",
    what="the sentiment of each news item and exchange filing not read yet, by the server's own model (an int8 ONNX DistilRoBERTa, rebuilt on the "
         "free machine from the same pinned revision and checked against the server's model file), each score kept only while the item's text is "
         "the one read",
    runner="github", workflow="offload-news-sentiment.yml",
    export=export_news_sentiment, validate=validate_news_sentiment, write=write_news_sentiment, summary=summary_news_sentiment,
    compute=R.compute, every_h=20.0, deadline_min=60, fresh_h=OFFLOAD_PROMISE_H, stale_h=54.0, fallback_limit=0,
    fallback_text=f"no scores here (the server's news-sentiment job scores the items itself once these results are older than {OFFLOAD_PROMISE_H:g} hours)",
    min_coverage=0.0, part=24, job="offload-dispatch", dispatch_from=DISPATCH_FROM,
    when="Sent from 00:30 IST in the NIGHT window (the quietest hour of the repository's Actions) by the offload-dispatch job"))
