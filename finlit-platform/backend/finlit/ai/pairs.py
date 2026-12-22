"""Keep what the outside models teach us, now (FinLit AI plan F1, NO-API.md; task #782).

While the outside keys work, every reply a feature gets from an outside model is a lesson FinLit can train its own models on later (F7): the
exact input, the model's exact reply and what FinLit's own checks said of it. This module keeps each pair:

    pairs.keep("doc-articles", model, prompt, reply_text, verdict="passed", grade={...}, refs={"link": ..., "pages": 42})

- verdict: "passed" (FinLit's checks kept it), "failed" (they did not, or the reply was unusable: a failure teaches too), "unchecked" (no
  check exists for it). grade: the check's own counts (points kept and dropped, citations found), never free text about a member.
- refs: where the input came from (the document's link, the company, the period), so a pair can be traced and rebuilt.
- Only features whose input is public: filing documents, earnings-call transcripts, company and fund data, news. Nothing a member wrote or owns (their questions, holdings,
  watchlists) and no member id is ever kept; FinLit AI's own answers are left to a later step that keeps only question-bank questions.
- Stored compressed (zlib) and once: a pair whose input and reply are the same as one already kept is not stored again (training_pairs
  unique on feature, input sha, output sha). Written in batches like the ledger; never raises; never slows a feature.
- Nothing is deleted (the owner's rule of 11 Dec 2026). The disk comes first: past PAIRS_STORE_CAP_MB (default 3,000 MB of table), a new pair
  keeps its reply, verdict and refs but not the input text (rebuilt from the stored document). Growth is measured: GET /api/admin/ai-pairs counts pairs and stored bytes per feature
  and per day; the JSONL export (GET /api/admin/ai-pairs/export, scripts for F7) reads them back."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import zlib
from typing import Any, AsyncIterator, Dict, List, Optional

log = logging.getLogger("finlit.ai.pairs")

VERDICTS = ("passed", "failed", "unchecked")
MAX_TEXT = 400_000            # a prompt longer than this (a whole annual report) is kept to this many characters, said in refs
FLUSH_ROWS = 10
FLUSH_SECONDS = 20.0
MAX_BUFFER = 300              # rows are large: a database that does not answer never grows memory far
PUBLIC_FEATURES = {"doc-articles", "doc-kpis", "company-brief", "earnings-call", "mf-swot", "concall-summary", "router",
                   "ask-qbank"}      # ask-qbank: FinLit AI's answers to its own fixed question sets (ask/check.py), never a member's question

CAP_CHECK_SECONDS = 600       # how often the table's size is read (pg_total_relation_size: cheap)
_cap = {"at": 0.0, "over": False}

_buf: List[tuple] = []
_first: Optional[float] = None
_task: Optional[asyncio.Task] = None


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pack(text: str) -> bytes:
    return zlib.compress(text.encode("utf-8"), 6)


def unpack(blob: bytes) -> str:
    return zlib.decompress(blob).decode("utf-8")


def row(feature: str, model: str, prompt: str, output: str, verdict: str, grade: Optional[Dict[str, Any]], refs: Optional[Dict[str, Any]]) -> Optional[tuple]:
    """The training_pairs row of one reply, or None when it must not be kept. Pure: tested."""
    base = feature.split(":", 1)[0]
    if base not in PUBLIC_FEATURES or not (output or "").strip():
        return None
    refs = dict(refs or {})
    if len(prompt) > MAX_TEXT:
        refs["promptCutAt"] = MAX_TEXT
        prompt = prompt[:MAX_TEXT]
    out = output[:MAX_TEXT]
    p, o = pack(prompt), pack(out)
    return (feature[:40], (model or "")[:80], sha(prompt), sha(out), p, o, verdict if verdict in VERDICTS else "unchecked",
            json.dumps(grade or {}, default=str)[:4000], json.dumps(refs, default=str)[:4000], len(p) + len(o), len(prompt) + len(out))


def keep(feature: str, model: str, prompt: str, output: str, verdict: str = "unchecked", grade: Optional[Dict[str, Any]] = None,
         refs: Optional[Dict[str, Any]] = None) -> None:
    """Keep one pair for the next batch. Never raises."""
    global _first, _task
    try:
        r = row(feature, model, prompt or "", output or "", verdict, grade, refs)
        if r is None:
            return
        _buf.append(r)
        if len(_buf) > MAX_BUFFER:
            del _buf[: len(_buf) - MAX_BUFFER]
            log.warning("ai pairs: the database did not take the pairs; the oldest were dropped")
        now = time.monotonic()
        if _first is None:
            _first = now
        loop = asyncio.get_running_loop()
        if len(_buf) >= FLUSH_ROWS or now - _first >= FLUSH_SECONDS:
            loop.create_task(flush())
        elif _task is None or _task.done():
            _task = loop.create_task(_later())
    except Exception:   # nosec B110 - keeping a pair must never break the feature
        log.warning("ai pairs: a pair could not be kept", exc_info=True)


async def _later() -> None:
    await asyncio.sleep(FLUSH_SECONDS)
    await flush()


async def flush() -> int:
    """Write the kept pairs in one statement (a pair already kept is skipped). Returns how many rows were sent. Never raises."""
    global _first
    if not _buf:
        return 0
    rows, _buf[:] = list(_buf), []
    _first = None
    from . import ledger
    p = ledger._pool()
    if p is None:
        _buf[:0] = rows[-MAX_BUFFER:]
        return 0
    try:
        async with p.acquire() as conn:
            if time.monotonic() - _cap["at"] > CAP_CHECK_SECONDS:
                size = await conn.fetchval("SELECT pg_total_relation_size('training_pairs')")
                _cap.update(at=time.monotonic(), over=bool(size) and size / 1e6 > cap_mb())
            if _cap["over"]:            # the disk comes first: past the cap a pair keeps its reply and where the input came from, not the input text
                rows = [over_cap(r) for r in rows]
            await conn.executemany(
                "INSERT INTO training_pairs (feature, model, input_sha, output_sha, input_z, output_z, verdict, grade, refs, stored_bytes, text_chars) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9::jsonb, $10, $11) ON CONFLICT (feature, input_sha, output_sha) DO NOTHING", rows)
        return len(rows)
    except Exception:   # nosec B110
        log.warning("ai pairs: %d pairs could not be written; kept for the next batch", len(rows), exc_info=True)
        _buf[:0] = rows[-MAX_BUFFER:]
        return 0


def cap_mb() -> float:
    import os
    try:
        return float(os.environ.get("PAIRS_STORE_CAP_MB") or 3000)
    except ValueError:
        return 3000.0


def over_cap(r: tuple) -> tuple:
    """A row past the store cap: the input text left out (its sha and refs kept, so it can be rebuilt from the stored document). Pure: tested."""
    refs = json.loads(r[8])
    refs["inputLeftOut"] = f"the pairs table is past PAIRS_STORE_CAP_MB ({cap_mb():g} MB); the input is rebuilt from refs"
    p = pack("")
    return (*r[:4], p, r[5], r[6], r[7], json.dumps(refs)[:4000], len(p) + len(r[5]), r[10])


async def counts(pool: Any) -> Dict[str, Any]:
    """Pairs and stored bytes per feature and verdict, today and in all, and the last 14 days' growth."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT feature, verdict, count(*) AS n, sum(stored_bytes) AS b, count(*) FILTER (WHERE made_at >= current_date) AS today "
                                "FROM training_pairs GROUP BY 1, 2 ORDER BY 1, 2")
        days = await conn.fetch("SELECT made_at::date AS day, count(*) AS n, sum(stored_bytes) AS b FROM training_pairs "
                                "WHERE made_at >= current_date - 13 GROUP BY 1 ORDER BY 1")
        table = await conn.fetchval("SELECT pg_total_relation_size('training_pairs')")
    per: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        f = per.setdefault(r["feature"], {"feature": r["feature"], "pairs": 0, "today": 0, "storedMb": 0.0, "byVerdict": {}})
        f["pairs"] += int(r["n"])
        f["today"] += int(r["today"])
        f["storedMb"] = round(f["storedMb"] + int(r["b"] or 0) / 1e6, 3)
        f["byVerdict"][r["verdict"]] = int(r["n"])
    return {"features": sorted(per.values(), key=lambda x: -x["pairs"]), "total": sum(x["pairs"] for x in per.values()),
            "storedMb": round(sum(x["storedMb"] for x in per.values()), 3),
            "growth": [{"day": d["day"].isoformat(), "pairs": int(d["n"]), "storedMb": round(int(d["b"] or 0) / 1e6, 3)} for d in days],
            "store": store_state(int(table or 0), cap_mb())}


def store_state(table_bytes: int, cap: float) -> Dict[str, Any]:
    """The table's size on disk against PAIRS_STORE_CAP_MB, and whether to warn (from 80%) or say the cap is reached. Pure: tested."""
    mb = round(table_bytes / 1e6, 1)
    pct = round(mb / cap * 100, 1) if cap else None
    state = "over" if pct is not None and pct >= 100 else "warn" if pct is not None and pct >= 80 else "ok"
    words = {"ok": "", "warn": "The pairs table is past 80% of its cap: past the cap new pairs keep their reply but not their input. The team can raise "
             "PAIRS_STORE_CAP_MB in .env.aws once the disk allows.", "over": "The cap is reached: new pairs keep their reply and refs, not their input "
             "text (nothing is deleted). The team can raise PAIRS_STORE_CAP_MB in .env.aws once the disk allows."}[state]
    return {"tableMb": mb, "capMb": cap, "pct": pct, "state": state, "note": words}


async def export(pool: Any, feature: str = "", verdict: str = "", since: Optional[str] = None, batch: int = 200) -> AsyncIterator[str]:
    """The pairs as JSON lines (one object each: feature, model, made, verdict, grade, refs, input, output), oldest first, read in batches."""
    last = 0
    while True:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT id, feature, model, made_at, verdict, grade, refs, input_z, output_z FROM training_pairs WHERE id > $1 "
                "AND ($2 = '' OR feature = $2) AND ($3 = '' OR verdict = $3) AND ($4::date IS NULL OR made_at >= $4::date) ORDER BY id LIMIT $5",
                last, feature, verdict, since, batch)
        if not rows:
            return
        for r in rows:
            g, f = r["grade"], r["refs"]
            yield json.dumps({"feature": r["feature"], "model": r["model"], "made": r["made_at"].isoformat(timespec="seconds"), "verdict": r["verdict"],
                              "grade": json.loads(g) if isinstance(g, str) else g, "refs": json.loads(f) if isinstance(f, str) else f,
                              "input": unpack(r["input_z"]), "output": unpack(r["output_z"])}, ensure_ascii=False) + "\n"
        last = rows[-1]["id"]
