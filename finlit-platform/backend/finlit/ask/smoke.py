"""FinLit AI launch smoke set (25 Dec 2026 launch, task #796): a replayable set of the questions members ask most (ask/smoke.json: the 20 Dec
2026 member run's own prompts, one question per deep-report industry, two that ask for advice), each answer checked by code, no model.

It is asked like the daily drill (ask/drill.py): through the real POST /api/ask of the site's own app, built in this process and never
reachable from outside (ask/irisjob.private_app), with every outside engine switched off (no key, and ai_outside off so the network guard
refuses any outside AI host). Each answer must:
  - be an answer: never empty, never an error, never only a working note (task #866);
  - call no model: no outside AI host was tried while it was written (ai_modes.blocked did not move), and its engine is FinLit's own;
  - carry no advice words (service.reads_like_advice), except the fixed advice reply itself, whose wording is tested elsewhere;
  - have its figures sourced: with a figure in it, the answer names its sources, and every figure the figure check looked at was found in what
    FinLit read for it (task #762);
  - name what the question is about ("mentions": any one of the words), so a reply on another subject fails;
  - come inside the time bound (SECONDS);
  - and, for a question that asks for advice, be the fixed advice reply (wants "refusal").
problems() is pure and tested; run() asks the whole set and returns one record per question plus the totals (never kept, never counted: the
Answer check flag). Nothing here reads the live site: a live check of the data behind the set goes through the public batch routes only.
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

SMOKE_FILE = Path(__file__).with_name("smoke.json")
SECONDS = 25.0            # one answer's bound with no model (its reads are capped at 12 s; the drill allows 45 s for a loaded server)
FIXED = ("guard", "refusal")                      # the fixed replies that never used a model
OWN = ("finlit-data", "finlit-own", "local") + FIXED   # engines that are FinLit's own (no outside model)


def rows() -> List[Dict[str, Any]]:
    """The set's questions, in order."""
    got = json.loads(SMOKE_FILE.read_text(encoding="utf-8"))
    return [r for r in got.get("questions") or [] if isinstance(r, dict) and str(r.get("question") or "").strip()]


def _figures(text: str) -> int:
    from . import figcheck
    try:
        return len(figcheck.figures_in(text))
    except Exception:
        return 0


def problems(row: Dict[str, Any], got: Dict[str, Any], seconds: float, outside_calls: int = 0, bound: float = SECONDS,
             held: Optional[set] = None) -> List[str]:
    """What is wrong with one answer, in plain words (empty: it passes). `held`: the companies FinLit holds (None: not known). A question
    whose named companies FinLit holds none of cannot name them from FinLit's data, so the subject check is left to the line that says what
    it does not hold (ladder.unheld). Pure: tested."""
    from . import notes
    from .service import reads_like_advice
    text = str(got.get("text") or "")
    done = got.get("done") if isinstance(got.get("done"), dict) else None
    out: List[str] = []
    if got.get("error"):
        out.append(f"an error: {str(got['error'])[:80]}")
    if done is None or not text.strip():
        out.append("no answer")
        return out
    if notes.only_note(text):
        out.append("only a working note")
    elif notes.found(text):
        out.append("a working note left in the answer")
    engine = str(done.get("engine") or "")
    if outside_calls:
        out.append(f"{outside_calls} outside AI call{'s' if outside_calls != 1 else ''} tried")
    if engine and engine not in OWN and done.get("fallback") not in ("data", "have"):
        out.append(f"written by a model ({engine}) where none is expected")
    fixed = engine in FIXED
    if row.get("wants") == "refusal" and not fixed:
        out.append("asked for advice but not given the fixed advice reply")
    from .service import glossary_term_of
    if not fixed and reads_like_advice(text, glossary_term_of(done)):
        out.append("advice words in the answer")
    fc = ((done.get("check") or {}).get("figureCheck")) or done.get("figureCheck") or {}
    if fc and int(fc.get("figures") or 0) > int(fc.get("found") or 0):
        out.append(f"{int(fc['figures']) - int(fc.get('found') or 0)} of {int(fc['figures'])} figures not found in what FinLit read")
    if not fixed and _figures(text) and not (done.get("sources") or done.get("pages")) and "[" not in text and "Source" not in text:
        out.append("figures with no source named")
    words = [str(w) for w in row.get("mentions") or []]
    none_held = held is not None and bool(row.get("symbols")) and not any(x in held for x in row["symbols"])
    if words and not fixed and not none_held and not any(w.lower() in text.lower() for w in words):
        out.append(f"does not name what was asked about ({' / '.join(words)})")
    if seconds > bound:
        out.append(f"took {seconds:.1f} s (bound {bound:.0f} s)")
    return out


def summary(records: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    """The totals of one run. Pure: tested."""
    failed = [r["id"] for r in records if r["problems"]]
    by: Dict[str, int] = {}
    for r in records:
        by[r["rung"]] = by.get(r["rung"], 0) + 1
    return {"asked": len(records), "passed": len(records) - len(failed), "failed": failed, "byRung": by, "seconds": round(seconds, 1),
            "slowest": max((r["seconds"] for r in records), default=0.0)}


async def run(settings: Any, store: Any, gap: float = 0.0, only: Optional[List[str]] = None, bound: float = SECONDS,
              limiter: Any = None) -> Dict[str, Any]:
    """Ask the whole set (or the ids in `only`) with every engine off; one record per question and the totals. The administrator's per-minute
    limit (six) is kept: on a 429 the question waits for the next minute and is asked once more, as the drill does. `limiter` replaces the app's
    limiter (tests only, so the set does not wait four minutes)."""
    from .. import ai_modes
    from ..auth.service import cookie_name
    from . import irisjob
    from .check import read_stream
    from .drill import engines_off, rung_of
    started = time.monotonic()
    ctx = await irisjob.admin_ctx(store.pool)
    if ctx is None:
        return {"status": "failed", "reason": "no active administrator account to ask as"}
    off = engines_off(settings)
    ai_modes.install()
    saved = dict(ai_modes._state)
    ai_modes.force_local()
    app = irisjob.private_app(off, store, ctx)
    async with store.pool.acquire() as conn:
        held = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE symbol = ANY($1::text[])", live_symbols())}
    if limiter is not None:
        app.state.limiter = limiter
    todo = [r for r in rows() if not only or r["id"] in only]
    records: List[Dict[str, Any]] = []
    transport = httpx.ASGITransport(app=app, client=("ask-smoke", 0))
    try:
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{irisjob._host(off)}", cookies={cookie_name(off): "ask-smoke"},
                                     headers={"origin": off.public_site_url, "x-csrf-token": ctx.csrf or "", "accept": "text/event-stream"},
                                     timeout=bound + 20) as http:
            for i, r in enumerate(todo):
                before = sum(ai_modes.blocked.values())
                t0 = time.monotonic()
                got: Dict[str, Any] = {"text": "", "done": None}
                for attempt in range(2):
                    try:
                        async with http.stream("POST", "/api/ask", json={"question": str(r["question"])[:1000], "check": True}) as resp:
                            if resp.status_code == 429 and attempt == 0:
                                await asyncio.sleep(min(61.0, float(resp.headers.get("retry-after") or 30)))
                                before, t0 = sum(ai_modes.blocked.values()), time.monotonic()
                                continue
                            got = await read_stream(resp) if resp.status_code == 200 else {"text": "", "done": None, "error": f"HTTP {resp.status_code}"}
                    except Exception as e:      # one failed question is a failed record; the set goes on
                        got = {"text": "", "done": None, "error": type(e).__name__}
                    break
                took = time.monotonic() - t0
                calls = sum(ai_modes.blocked.values()) - before
                from .answershape import report as explains     # P2 (24 Dec 2026): the "explains" check, reported, never a problem yet
                records.append({"id": r["id"], "rung": rung_of(got), "seconds": round(took, 1),
                                "problems": problems(r, got, took, calls, bound, held), "words": len(str(got.get("text") or "").split()),
                                "explains": explains(str(got.get("text") or ""), got.get("done"), str(r["question"]))})
                if gap and i + 1 < len(todo):
                    await asyncio.sleep(max(0.0, gap - took))
    finally:
        ai_modes._state.update(saved)
        from . import memory
        await memory.drain()         # the question-memory rows its answers started are written in this loop, never left behind
    rec = summary(records, time.monotonic() - started)
    return {"status": "ok" if not rec["failed"] else "failed", **rec, "records": records}


# ---------------------------------------------------------------------------------------------------------------- the live check (read only)
# After a deploy the data behind the set is checked on the live site as a visitor, through the public batch route only (one call for every
# company the set names; the site's on-demand company routes are never used), so the check never builds a page or spends the site's build
# queue. FinLit AI itself needs a signed-in member: asking the set on live is for a member's browser, never for this check.
BATCH = "/api/batch/stocks/financials"
_DATE = ("asOf", "as_of", "generatedAt", "generated_at", "updatedAt", "dataDate")


def live_symbols() -> List[str]:
    """Every company the set names, once, in order. Pure: tested."""
    return list(dict.fromkeys(s for r in rows() for s in r.get("symbols") or []))


def _as_of(body: Any) -> Optional[str]:
    if isinstance(body, dict):
        for k in _DATE:
            if body.get(k):
                return str(body[k])[:10]
        for v in body.values():
            if isinstance(v, dict):
                got = next((str(v[k])[:10] for k in _DATE if v.get(k)), None)
                if got:
                    return got
    return None


def read_live(items: Dict[str, Any]) -> Dict[str, Any]:
    """The batch route's {"items": {SYMBOL: financials or null}} read against the set: which companies have their financials stored, and as of
    when. Pure: tested."""
    want = live_symbols()
    held = {s: _as_of(items.get(s)) for s in want if items.get(s)}
    return {"companies": len(want), "held": len(held), "missing": [s for s in want if s not in held], "asOf": held}
