"""FinLit AI plan F6 (task #814, docs/finlit-ai/NO-API.md): our own writer, the server side that stays on FinLit's server.

Three parts, none of which loads a model (the model runs only on the free machines: world/offload/writer.py):

1. Which questions. The most-asked questions: each question asked on /api/ask is labelled with its nearest question of the team's bank
   (qbank.classify, already done for every question) and only that bank id is counted, in Redis `ask:bankhits:<day>` (20 days): never the
   member, never their words. The 14 days' most-hit bank questions come first (MOST_ASKED), then the head-to-head prompt set (B8: the bank ids
   of iris_h2h.json "bank" when present, and its own prompts), then the bank's questions asked by the most user types, up to MAX_PACKS. A
   question the bank marks for refusal (insider, tax evasion, a verdict with no facts...) or that asks for advice (intent ADV) is never written.

2. The data packs. Each question is read as the Free plan sees FinLit (a Free member's view, the same for every visitor: never a member's
   holdings, watchlists or questions, and never a paid plan's figures, so a stored answer can later be shown to anyone without mixing plans),
   through the site's own routes in this process (ask/irisjob.private_app) with every outside AI host refused (ai_modes.force_local): the
   companies the question names (their cards) and FinLit Learn's pieces, the same reads as the answer ladder's data rung (ask/ladder.py). The
   lines (each with its source and date) go to the runner; the reads stay here, for the figure check. Table own_writer_packs (migration 297).
   Only a pack whose facts hold at least writer.COVER of the question's own words is sent to the model (the subject check): with less, a small
   model moves a fact onto the wrong subject; those questions keep the data rung's answer.

3. The check, the store and the score. world/offload/writer_tasks.py keeps an answer only when every figure is traced to its pack's reads
   (figcheck, B4), it passes the site's advice check (service.reads_like_advice), the writer's stricter judgement check (writer.JUDGE) and the
   direction check (writer.wrong_direction); else it is dropped with the reason (table own_answers). The drill (ask/drill.py) scores the kept
   answers with the bank's own code checks against outside mode's newest answers (table own_writer_scores). Nothing is shown to a member
   until live_ready(): 14 straight days scored, each at least equal to outside mode on at least MIN_OVERLAP questions.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.ownwriter")

JOB = "own-writer"
HITS_KEY = "ask:bankhits:{day}"
HITS_KEEP_DAYS = 20
HITS_DAYS = 14
MOST_ASKED = 100
MAX_PACKS = 150
PACK_SECONDS = 10.0              # one question's reads (the ladder's own limit is 12 s)
PACKS_FRESH_H = 20.0             # packs are rebuilt once a night
NO_WRITE_INTENTS = ("ADV",)
READY_DAYS = 14
MIN_OVERLAP = 20


# ------------------------------------------------------------------------------------------------ 1. which questions
async def count_hit(redis: Any, label: Any, today: date) -> None:
    """One question asked: its nearest bank question counted (the bank id only). Never raises."""
    try:
        near = list(getattr(label, "nearest", None) or [])
        if not near or getattr(label, "refusal", None):
            return
        key = HITS_KEY.format(day=today.isoformat())
        await redis.hincrby(key, str(near[0])[:20], 1)
        await redis.expire(key, HITS_KEEP_DAYS * 86400)
    except Exception:
        log.debug("own writer: a bank hit was not counted", exc_info=True)


async def hits(redis: Any, today: date, days: int = HITS_DAYS) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for i in range(days):
        try:
            got = await redis.hgetall(HITS_KEY.format(day=(today - timedelta(days=i)).isoformat())) or {}
        except Exception:
            got = {}
        for k, v in got.items():
            k = k.decode() if isinstance(k, bytes) else str(k)
            try:
                out[k] = out.get(k, 0) + int(v)
            except (TypeError, ValueError):
                continue
    return out


def writable(row: Dict[str, Any]) -> bool:
    """A bank question the own writer may answer: not marked for refusal, not asking for advice. Pure: tested."""
    from . import qbank
    q = str(row.get("question") or "").strip()
    return bool(q) and row.get("intent") not in NO_WRITE_INTENTS and qbank.refusal_of(q) is None


def h2h_set() -> Tuple[List[str], List[Dict[str, Any]]]:
    """B8's head-to-head prompt set: the bank ids (iris_h2h.json "bank", when present) and the set's own prompts."""
    from pathlib import Path
    try:
        d = json.loads((Path(__file__).parent / "iris_h2h.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], []
    bank = d.get("bank") if isinstance(d.get("bank"), dict) else {}
    ids = [str(x) for x in (bank.get("ids") or [])]
    prompts = [{"key": f"H2H-{p['id']}", "question": str(p.get("prompt") or "").strip(), "source": "h2h"}
               for p in (d.get("prompts") or []) if isinstance(p, dict) and p.get("id") and str(p.get("prompt") or "").strip()]
    return ids, prompts


def choose(bank_rows: Sequence[Dict[str, Any]], counted: Dict[str, int], h2h_ids: Sequence[str], h2h_prompts: Sequence[Dict[str, Any]],
           limit: int = MAX_PACKS) -> List[Dict[str, Any]]:
    """The night's questions, in order: most asked, then the head-to-head set, then the bank's widest-asked. Pure: tested."""
    from . import qbank
    by_id = {str(r["id"]): r for r in bank_rows if isinstance(r, dict) and r.get("id")}
    out: List[Dict[str, Any]] = []
    seen: set = set()

    def add(key: str, question: str, source: str, asked: int = 0) -> None:
        if key in seen or len(out) >= limit:
            return
        seen.add(key)
        out.append({"key": key, "question": question, "source": source, "asked": asked})
    for bid, n in sorted(counted.items(), key=lambda x: (-x[1], x[0]))[:MOST_ASKED]:
        r = by_id.get(bid)
        if r and writable(r):
            add(bid, str(r["question"]), "asked", n)
    for bid in h2h_ids:
        r = by_id.get(bid)
        if r and writable(r):
            add(bid, str(r["question"]), "h2h", counted.get(bid, 0))
    for p in h2h_prompts:
        if qbank.refusal_of(p["question"]) is None:
            add(p["key"], p["question"], "h2h")
    for r in sorted(by_id.values(), key=lambda r: (-len(r.get("asked_by") or []), str(r["id"]))):
        if writable(r):
            add(str(r["id"]), str(r["question"]), "bank", counted.get(str(r["id"]), 0))
    return out


# ------------------------------------------------------------------------------------------------ 2. the data packs
def facts_hash(lines: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]


async def free_view(pool: Any) -> Any:
    """The first administrator, served exactly as the Free plan (auth.service.admin_view): what every visitor sees, no plan's extra figures."""
    from . import irisjob
    from ..auth.service import admin_view
    ctx = await irisjob.admin_ctx(pool)
    return admin_view(ctx, "free") if ctx is not None else None


async def pack_of(gw: Any, q: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One question's pack: {"facts": lines, "reads": [[name, args, text]], ...}, or None when FinLit's data has nothing on it."""
    from . import companies, ladder
    until = time.monotonic() + PACK_SECONDS
    named = await companies.named_in(gw, q["question"], limit=ladder.CARD_READS)
    reads = await ladder._quick_reads(gw, q["question"], named, until)
    lines, used = ladder.facts_of(reads, q["question"])
    lines = ladder.describe_only(lines)
    if not any(x.strip() and not x.startswith(("Source:", "From FinLit Learn:")) for x in lines):
        return None
    keep = {(n, json.dumps(a, sort_keys=True)) for n, a in used}
    from ..world.offload.writer import coverage
    cover, _ = coverage(q["question"], lines)
    return {**q, "facts": lines, "named": named, "cover": round(cover, 3),
            "reads": [[n, a, t] for n, a, t in reads if (n, json.dumps(a, sort_keys=True)) in keep]}


async def build_packs(settings: Any, store: Any, limit: int = MAX_PACKS, max_minutes: float = 15.0, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Tonight's packs, replacing last night's in one transaction (a run cut short keeps last night's)."""
    from . import gateway, irisjob, qbank
    from .. import ai_modes
    from ..auth.service import cookie_name
    from .drill import engines_off, peak_mb
    from .service import IST
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(IST).date()
    ctx = await free_view(store.pool)
    if ctx is None:
        return {"status": "failed", "reason": "no active administrator account to read as"}
    ai_modes.install()
    saved = dict(ai_modes._state)
    ai_modes.force_local()                      # no outside AI host can be reached while the packs are read
    try:
        counted = await hits(store.redis, today)
        ids, prompts = h2h_set()
        qs = choose(list(qbank.bank().get("questions") or []), counted, ids, prompts, limit)
        off = engines_off(settings)
        app = irisjob.private_app(off, store, ctx)
        gw = gateway.MemberGateway(app, irisjob._host(off), "own-writer", cookie_name=cookie_name(off), cookie="own-writer", csrf=ctx.csrf or "",
                                   origin=off.public_site_url)
        packs: List[Dict[str, Any]] = []
        empty = cut = 0
        for q in qs:
            if time.monotonic() - t0 > max_minutes * 60:
                cut += 1
                continue
            try:
                p = await pack_of(gw, q)
            except Exception:
                log.warning("%s: the pack of %s could not be read", JOB, q["key"], exc_info=True)
                p = None
            if p is None:
                empty += 1
                continue
            packs.append(p)
        try:
            await gw.aclose()
        except Exception:
            pass
    finally:
        ai_modes._state.update(saved)
    if cut and not packs:
        return {"status": "failed", "reason": "no pack was read in the time allowed"}
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM own_writer_packs")
            await conn.executemany(
                "INSERT INTO own_writer_packs (key, question, source, asked, facts, reads, named, facts_hash, cover, as_of, built_at) "
                "VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7, $8, $9, $10, $11)",
                [(p["key"], p["question"], p["source"], int(p.get("asked") or 0), json.dumps(p["facts"]), json.dumps(p["reads"], default=str),
                  list(p.get("named") or []), facts_hash(p["facts"]), float(p.get("cover", 1.0)), today, now) for p in packs])
    by: Dict[str, int] = {}
    for p in packs:
        by[p["source"]] = by.get(p["source"], 0) + 1
    from ..world.offload.writer import COVER
    return {"status": "ok" if not cut else "partial", "chosen": len(qs), "packs": len(packs), "toWrite": sum(p["cover"] >= COVER for p in packs),
            "noData": empty, "notReached": cut, "bySource": by,
            "seconds": round(time.monotonic() - t0, 1), "peakMb": round(peak_mb(), 1)}


async def packs_age_h(pool: Any, now: Optional[datetime] = None) -> Optional[float]:
    async with pool.acquire() as conn:
        t = await conn.fetchval("SELECT max(built_at) FROM own_writer_packs")
    return None if t is None else ((now or datetime.now(timezone.utc)) - t).total_seconds() / 3600


async def run(settings: Any, store: Any, max_minutes: float = 15.0, force: Optional[str] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The own-writer job (every 30 minutes): tonight's packs, in the NIGHT window, when last night's are older than PACKS_FRESH_H, then the offload dispatcher for this task (it sends
    the task to GitHub Actions in the NIGHT window, expires a run past its deadline and, when the runner did not deliver, stores the facts-only
    version so the ledger never waits)."""
    from ..world.offload import dispatch
    from ..world.offload.writer import TASK
    out: Dict[str, Any] = {}
    age = await packs_age_h(store.pool, now)
    from ..jobs.schedule import window_open
    if force == "packs" or ((age is None or age >= PACKS_FRESH_H) and window_open("NIGHT", now or datetime.now(timezone.utc))):
        out["packs"] = await build_packs(settings, store, max_minutes=max_minutes, now=now)
    elif age is None:
        out["packs"] = {"status": "waiting", "reason": "the packs are read in the NIGHT window (from 23:00 IST)"}
    else:
        out["packs"] = {"status": "fresh" if age < PACKS_FRESH_H else "waiting", "ageHours": round(age, 1)}
    if age is None and out["packs"].get("status") in ("failed", "waiting"):
        # nothing to send yet: a failure to read is the job's failure, the wait for the night is not
        return {"status": "failed" if out["packs"]["status"] == "failed" else "ok", **({"error": out["packs"].get("reason")}
                if out["packs"]["status"] == "failed" else {}), **out}
    d = await dispatch.run(store, now=now, only=TASK, force=force if force in ("dispatch", "fallback") else None, job=JOB)
    out["offload"] = d["tasks"].get(TASK, {})
    status = "failed" if d["status"] == "failed" else "partial" if d["status"] == "partial" or out["packs"].get("status") == "partial" else "ok"
    res = {"status": status, **out}
    if d.get("error"):
        res["error"] = d["error"]
    return res


# ------------------------------------------------------------------------------------------------ 3. the score and the gate
async def kept(pool: Any, max_age_h: float = 72.0) -> Dict[str, str]:
    """The newest kept model answer of each question, written within max_age_h, as a member would see it (with its sources)."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT DISTINCT ON (key) key, text, sources FROM own_answers WHERE status = 'kept' AND writer = 'model' "
                                "AND written_at > now() - make_interval(hours => $1) ORDER BY key, written_at DESC", float(max_age_h))
    from ..world.offload.writer_tasks import shown
    return {r["key"]: shown(r["text"], json.loads(r["sources"]) if isinstance(r["sources"], str) else r["sources"]) for r in rows}


async def record_score(pool: Any, day: date, rec: Dict[str, Any], kept_n: int, dropped_n: int) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO own_writer_scores (day, answers, overlap, own, outside, gap, kept, dropped, outside_run, recorded_at) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, now()) ON CONFLICT (day) DO UPDATE SET answers = $2, overlap = $3, own = $4, outside = $5, "
            "gap = $6, kept = $7, dropped = $8, outside_run = $9, recorded_at = now()",
            day, int(rec.get("answers") or 0), int(rec.get("overlap") or 0), rec.get("local"), rec.get("outside"), rec.get("gap"), kept_n, dropped_n,
            rec.get("outsideRun"))


def ready_from(rows: Sequence[Dict[str, Any]], today: date) -> Dict[str, Any]:
    """The gate: the last READY_DAYS days each scored, each on at least MIN_OVERLAP questions, own at least equal to outside. Pure: tested."""
    by = {r["day"]: r for r in rows}
    days = [today - timedelta(days=i) for i in range(READY_DAYS)]
    passed = [d for d in days if d in by and (by[d].get("overlap") or 0) >= MIN_OVERLAP and by[d].get("own") is not None
              and by[d].get("outside") is not None and float(by[d]["own"]) >= float(by[d]["outside"])]
    return {"ready": len(passed) == READY_DAYS, "daysPassed": len(passed), "daysNeeded": READY_DAYS, "minOverlap": MIN_OVERLAP}


async def live_ready(pool: Any, today: Optional[date] = None) -> Dict[str, Any]:
    from .service import IST
    today = today or datetime.now(IST).date()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT day, overlap, own, outside FROM own_writer_scores WHERE day > $1", today - timedelta(days=READY_DAYS))
    return ready_from([dict(r) for r in rows], today)


# ------------------------------------------------------------------------------------------------ 4. the rung (served only after the gate)
# Task #814 part 2 (NO-API.md F6: "then a rung in the answer ladder (B7) before any outside model"). A member's question is served a kept answer
# only when all of these hold:
#   - the gate is open (live_ready: 14 straight days scored, each at least equal to outside mode on at least MIN_OVERLAP questions);
#   - the question is the answer's own question, word for word once case, spaces and punctuation are set aside (norm_question): never a "near"
#     question, since a small model's answer to another company or period would read as an answer to this one;
#   - the answer was kept within SERVE_MAX_AGE_H (its pack was read from FinLit's data that night) and passes the advice check again here.
# Every kept answer was written from a pack read as the Free plan sees FinLit, so it is the same for every member: no plan's figures leak.
SERVE_MAX_AGE_H = 36.0          # one night's answers, with room for a late run
SERVE_CACHE_S = 600.0           # the gate and the kept answers are read from the database at most every 10 minutes per process
_serve: Dict[str, Any] = {"at": None, "ready": False, "answers": {}}     # at: when last read (time.monotonic()), None = never


def norm_question(q: Any) -> str:
    """A question as compared for serving: lower case, letters and digits only, single spaces. Pure: tested."""
    import re
    return " ".join(re.sub(r"[^\w]+", " ", str(q or "").casefold()).split())


def reset() -> None:
    """Read the gate and the kept answers again at the next question (the Console's switches and the tests)."""
    _serve.update(at=None, ready=False, answers={})


async def _serving(pool: Any, now: Optional[float] = None) -> Tuple[bool, Dict[str, Dict[str, Any]]]:
    now = time.monotonic() if now is None else now
    if _serve["at"] is not None and now - float(_serve["at"]) <= SERVE_CACHE_S:   # never "fresh" by a zero: monotonic time starts near 0 at boot
        return bool(_serve["ready"]), dict(_serve["answers"])
    ready, answers = False, {}
    try:
        ready = bool((await live_ready(pool)).get("ready"))
        if ready:
            async with pool.acquire() as conn:
                rows = await conn.fetch("SELECT DISTINCT ON (key) key, question, text, sources, as_of FROM own_answers WHERE status = 'kept' "
                                        "AND writer = 'model' AND written_at > now() - make_interval(hours => $1) ORDER BY key, written_at DESC",
                                        float(SERVE_MAX_AGE_H))
            for r in rows:
                src = json.loads(r["sources"]) if isinstance(r["sources"], str) else (r["sources"] or [])
                answers.setdefault(norm_question(r["question"]), {"key": r["key"], "text": str(r["text"]), "sources": [str(s) for s in src],
                                                                  "asOf": r["as_of"].isoformat() if r["as_of"] else None})
    except Exception:
        log.warning("own writer: the kept answers could not be read; the ladder goes on without them", exc_info=True)
        ready, answers = False, {}
    _serve.update(at=now, ready=ready, answers=answers)
    return ready, answers


async def answer_for(pool: Any, question: str) -> Optional[Dict[str, Any]]:
    """The kept own-writer answer to exactly this question, as a member sees it ({"text", "key", "asOf"}), or None (gate closed, no answer to this
    very question, it reads like advice, or it is only a working note: task #866). Never raises."""
    if pool is None or not norm_question(question):
        return None
    ready, answers = await _serving(pool)
    got = answers.get(norm_question(question)) if ready else None
    if not got:
        return None
    from ..world.offload.writer_tasks import shown
    from . import notes
    from .service import reads_like_advice
    # task #866 holds here too: a small model's planning line ("Let me check the filing...") is cut, and an answer that is only such a note
    # is not served (the data rung answers instead)
    said, _ = notes.cut(got["text"])                   # the model's own words, before its sources are added
    if not said.strip() or notes.only_note(got["text"]):
        return None
    text = shown(said, got["sources"])
    if reads_like_advice(text):
        return None
    return {"text": text, "key": got["key"], "asOf": got["asOf"]}
