"""Task #771 (FinLit AI plan B7, never a dead end): the daily drill, job `ai-never-dead-end`.

It proves every day that FinLit AI still answers when no model can: a sample of the team's question bank (ask/qbank.json, 596 questions; 40 a
day, a different 40 each day, so the whole bank is drilled about every 15 days) is asked through the real POST /api/ask of the site's own app,
built in this process (ask/irisjob.private_app: never reachable from outside), with EVERY outside engine switched off in that app's settings
(no Claude, ChatGPT or Perplexity key; the reranker and the embeddings have no key either). So there is no real outage, no API call and no API
cost: each question can only be answered by the ladder's no-model rungs (ask/ladder.py: FinLit's own data, else what FinLit has on this), or by
the guard and advice replies that never used a model. Asked as the first administrator with the Answer check flag (no allowance used, nothing
cached, nothing kept in the question memory, nothing counted in ask:failed), five a minute (under the endpoint's six).

Recorded in Redis `ask:drill:last` and `ask:drill:<day>` (120 days): how many were asked, how many got a useful answer (FinLit's figures or
pieces, or the guard / advice reply), how many got only "what FinLit has", how many ended without an answer (target 0), by rung; how many
answers still held a working note or planning text (task #866, ask/notes.py, target 0; one that is only a note counts as no answer); the seconds
and the process's peak memory. Never a question's or an answer's text. Shown on the scorecard's "Unanswered" row (ask/scorecard.py).
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import resource
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx

log = logging.getLogger("finlit.ask.drill")

JOB = "ai-never-dead-end"
SAMPLE = 40
GAP_SECONDS = 12.5          # five questions a minute: under the endpoint's six (the Answer check's pace)
QUESTION_SECONDS = 45.0     # one question's limit: a no-model answer takes a few seconds (its reads are capped at 12 s)
LAST_KEY = "ask:drill:last"
DAY_KEY = "ask:drill:{day}"
KEEP_DAYS = 120
USEFUL = ("data", "guard", "refusal", "computed")       # an answer with FinLit's own figures or pieces, or a fixed reply that never needed a model


def sample(day_number: int, n: int = SAMPLE) -> List[Dict[str, Any]]:
    """The day's questions from the bank: `n` in a row, starting where the day before stopped (wrapping round). Pure: tested."""
    from . import qbank
    rows = list(qbank.bank().get("questions") or [])
    rows = [r for r in rows if isinstance(r, dict) and str(r.get("question") or "").strip()]
    if not rows:
        return []
    start = (day_number * n) % len(rows)
    return [rows[(start + i) % len(rows)] for i in range(min(n, len(rows)))]


def rung_of(got: Dict[str, Any]) -> str:
    """The rung one drill answer came from: data / have (the ladder), guard / refusal (fixed replies), none (no answer). Pure: tested.
    Task #866: an answer that is only a working note, a plan or a timeout message is no answer ("none")."""
    from . import notes
    done = got.get("done")
    if not isinstance(done, dict) or not str(got.get("text") or "").strip() or notes.only_note(str(got.get("text") or "")):
        return "none"
    if done.get("fallback") in ("data", "have"):
        return str(done["fallback"])
    eng = str(done.get("engine") or "")
    if eng in ("guard", "refusal"):
        return eng
    return "computed"            # served without a model by another path (the portfolio summary, "what's new" with nothing kept)


def summarise(rungs: List[str], seconds: float, peak_mb: float, day: str, noted: int = 0) -> Dict[str, Any]:
    """The record of one drill. `noted` (task #866): answers that still held a working note or planning text (target 0). Pure: tested."""
    by: Dict[str, int] = {}
    for r in rungs:
        by[r] = by.get(r, 0) + 1
    useful = sum(v for k, v in by.items() if k in USEFUL)
    asked = len(rungs)
    return {"day": day, "asked": asked, "useful": useful, "usefulPct": round(useful * 100 / asked, 1) if asked else None,
            "answered": asked - by.get("none", 0), "byRung": by, "workingNotes": int(noted), "seconds": round(seconds, 1), "peakMb": round(peak_mb, 1)}


def local_scores(rows: List[Dict[str, Any]], texts: List[str]) -> Dict[str, float]:
    """Task #794 (F2): each drill answer scored by the question bank's own code checks (ask/bankcheck.fixed: no model), by question id. Pure."""
    from . import bankcheck
    out: Dict[str, float] = {}
    for r, t in zip(rows, texts):
        try:
            out[str(r["id"])] = float(bankcheck.fixed(t, None if t.strip() else "no answer", r)["score"])
        except Exception:
            log.warning("%s: %s could not be scored", JOB, r.get("id"), exc_info=True)
    return out


async def outside_scores(pool: Any, ids: List[str]) -> Tuple[Dict[str, float], Optional[int]]:
    """The newest outside-mode answer of each question, as the Answer check scored it with the same code checks (ask_check_answers of bank runs:
    checks.fixed.score), and the newest run it came from. Nothing is asked of a model here."""
    if not ids:
        return {}, None
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT DISTINCT ON (a.qid) a.qid, (a.checks->'fixed'->>'score')::float AS score, a.run_id FROM ask_check_answers a "
            "JOIN ask_check_runs r ON r.id = a.run_id WHERE r.qset = 'bank' AND a.qid = ANY($1::text[]) AND a.checks->'fixed'->>'score' IS NOT NULL "
            "AND coalesce(a.checks->>'engine', '') NOT IN ('finlit-data', 'finlit-own', 'guard', 'refusal') ORDER BY a.qid, a.run_id DESC", ids)
    return {r["qid"]: float(r["score"]) for r in rows}, (max(int(r["run_id"]) for r in rows) if rows else None)


def correctness(local: Dict[str, float], outside: Dict[str, float], run: Optional[int]) -> Dict[str, Any]:
    """Local (no model) against outside mode on the questions both answered, by the same code checks; the plan's rule: within 5 points before a
    feature switches (docs/finlit-ai/NO-API.md "Measures"). Pure: tested."""
    both = [q for q in local if q in outside]
    out: Dict[str, Any] = {"localAll": round(sum(local.values()) / len(local), 1) if local else None, "overlap": len(both), "outsideRun": run}
    if both:
        lo, ou = sum(local[q] for q in both) / len(both), sum(outside[q] for q in both) / len(both)
        out.update(local=round(lo, 1), outside=round(ou, 1), gap=round(ou - lo, 1), within5=ou - lo <= 5.0)
    return out


async def own_writer_score(store: Any, today: Any) -> Dict[str, Any]:
    """Task #814 (F6): every kept answer of our own writer (written in the last 72 hours) scored by the bank's own code checks, as the drill
    scores its no-model answers, against outside mode's newest answers to the same questions; recorded in own_writer_scores (the live gate,
    ask/ownwriter.live_ready, reads it). The head-to-head set's own prompts (H2H-...) are not bank questions and are not scored here."""
    from . import ownwriter, qbank
    answers = await ownwriter.kept(store.pool)
    by_id = {str(r["id"]): r for r in (qbank.bank().get("questions") or []) if isinstance(r, dict) and r.get("id")}
    keys = [k for k in answers if k in by_id]
    mine = local_scores([by_id[k] for k in keys], [answers[k] for k in keys])
    theirs, run_id = await outside_scores(store.pool, list(mine))
    rec = correctness(mine, theirs, run_id)
    rec["answers"] = len(mine)
    async with store.pool.acquire() as conn:
        last = await conn.fetchval("SELECT run_id FROM own_answers WHERE writer = 'model' ORDER BY written_at DESC LIMIT 1")
        counts = await conn.fetch("SELECT status, count(*) AS n FROM own_answers WHERE run_id = $1 GROUP BY 1", last) if last else []
    n = {r["status"]: int(r["n"]) for r in counts}
    if mine:
        await ownwriter.record_score(store.pool, today, rec, n.get("kept", 0), n.get("dropped", 0))
    rec.update(kept=n.get("kept", 0), dropped=n.get("dropped", 0), live=await ownwriter.live_ready(store.pool, today))
    return rec


def peak_mb() -> float:
    """This process's peak resident memory so far (Linux reports kilobytes)."""
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def engines_off(settings: Any) -> Any:
    """The settings with every outside engine's key empty: no model, no reranker, no embeddings, no cost."""
    fields = {f.name for f in dataclasses.fields(settings)} if dataclasses.is_dataclass(settings) else set()
    off = {k: "" for k in ("anthropic_api_key", "openai_api_key", "perplexity_api_key", "gemini_api_key") if k in fields}
    return dataclasses.replace(settings, **off) if off else settings


async def last(redis: Any) -> Optional[Dict[str, Any]]:
    """The newest drill's record, or None."""
    raw = await redis.get(LAST_KEY)
    if not raw:
        return None
    try:
        got = json.loads(raw)
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


async def has_work(store: Any, now: Optional[datetime] = None) -> bool:
    """The job's probe: today's drill (India day) has not been recorded yet. `now` (default: the clock) lets a caller ask about the same
    moment `run` stamped, so India's midnight falling between the two never changes the answer (the coordinator, 26 Dec 2026)."""
    from .service import IST
    got = await last(store.redis)
    return not (got and got.get("day") == (now or datetime.now(IST)).astimezone(IST).date().isoformat())


async def run(settings: Any, store: Any, n: int = SAMPLE, gap: float = GAP_SECONDS, now: Optional[datetime] = None) -> Dict[str, Any]:
    """One drill. Returns its record (also kept in Redis)."""
    from . import irisjob
    from .check import read_stream
    from .service import IST
    from ..auth.service import cookie_name
    started = time.monotonic()
    today = (now or datetime.now(IST)).astimezone(IST).date()
    ctx = await irisjob.admin_ctx(store.pool)
    if ctx is None:
        return {"status": "failed", "reason": "no active administrator account to ask as"}
    off = engines_off(settings)
    from .. import ai_modes        # task #794 (F2): ai_outside off in this process too: the network guard refuses every outside AI host
    ai_modes.install()
    saved_modes = dict(ai_modes._state)
    ai_modes.force_local()
    refused_before = sum(ai_modes.blocked.values())
    texts: List[str] = []
    app = irisjob.private_app(off, store, ctx)
    rows = sample(today.toordinal(), n)
    rungs: List[str] = []
    host = irisjob._host(off)
    transport = httpx.ASGITransport(app=app, client=("ask-drill", 0))
    async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}", cookies={cookie_name(off): "ai-never-dead-end"},
                                 headers={"origin": off.public_site_url, "x-csrf-token": ctx.csrf or "", "accept": "text/event-stream"},
                                 timeout=QUESTION_SECONDS) as http:
        for i, r in enumerate(rows):
            t0 = time.monotonic()
            got: Dict[str, Any] = {"text": "", "done": None}
            for attempt in range(2):
                try:
                    async with http.stream("POST", "/api/ask", json={"question": str(r["question"])[:1000], "check": True}) as resp:
                        if resp.status_code == 429 and attempt == 0:
                            # the administrator's per-minute limit is shared with their own questions: wait for the next minute, ask once more
                            wait = min(61.0, float(resp.headers.get("retry-after") or 30))
                            log.info("%s: the per-minute limit; asking %s again in %ss", JOB, r.get("id"), int(wait))
                            await asyncio.sleep(wait)
                            continue
                        got = await read_stream(resp) if resp.status_code == 200 else {"text": "", "done": None}
                except Exception as e:      # one question that fails is a dead end in the record; the drill goes on
                    log.warning("%s: question %s failed (%s)", JOB, r.get("id"), type(e).__name__)
                    got = {"text": "", "done": None}
                break
            rungs.append(rung_of(got))
            texts.append(str(got.get("text") or "") if isinstance(got.get("done"), dict) else "")
            if (i + 1) % 10 == 0:
                print(f"{JOB}: {i + 1} of {len(rows)} asked", flush=True)
            if i + 1 < len(rows):
                await asyncio.sleep(max(0.0, gap - (time.monotonic() - t0)))
    ai_modes._state.update(saved_modes)           # this process's modes as they were (the job's process ends here anyway)
    from . import notes
    rec = summarise(rungs, time.monotonic() - started, peak_mb(), today.isoformat(), noted=sum(1 for t in texts if t and notes.found(t)))
    rec["outsideCallsRefused"] = sum(ai_modes.blocked.values()) - refused_before     # a no-model rung that tried an outside host (target 0)
    try:
        mine = local_scores(rows[:len(texts)], texts)
        theirs, run_id = await outside_scores(store.pool, list(mine))
        rec["correct"] = correctness(mine, theirs, run_id)
    except Exception:
        log.warning("%s: correctness could not be compared", JOB, exc_info=True)
    try:
        rec["ownWriter"] = await own_writer_score(store, today)
    except Exception:
        log.warning("%s: the own writer's answers could not be scored", JOB, exc_info=True)
    body = json.dumps(rec)
    try:
        async with store.redis.pipeline(transaction=False) as p:
            p.set(LAST_KEY, body)
            p.set(DAY_KEY.format(day=today.isoformat()), body, ex=KEEP_DAYS * 86400)
            await p.execute()
    except Exception:
        log.warning("%s: the record could not be kept", JOB, exc_info=True)
    return {"status": "ok" if rec["byRung"].get("none", 0) == 0 else "partial", **rec}
