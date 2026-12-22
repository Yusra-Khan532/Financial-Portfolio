"""The learning loop (FinLit AI plan D9, task #821): "every thumbs-down and every unanswered question goes into the test sets and decides the next
documents."

Every night (job `learning-loop`) each new thumbs-down on a FinLit AI answer (ai_feedback, rating -1, surface ask) is read once, in id order:
  1. the question is labelled by the team's question bank (ask/qbank.py classify, rules only): its bucket, intent and the bank question nearest to it;
  2. FinLit's own Learn search (learn/search.py, keywords only) finds the document that should answer it, or none;
  3. the count is added to ai_learning_gap under the bank id, the kind of miss (thumbs_down, or no_answer when the vote's reason says so), the
     vote's reason and the document; the member's words are never copied (they stay in ai_feedback, for administrators only).
The unanswered questions of the answer ladder (task #771, B7) come in through `note_unanswered` once that lands; until then a vote with the reason
"no answer" is the signal.

What the loop gives:
  * the test set `members` in Console > FinLit AI > Answer check: the bank questions nearest to what members missed, the most missed first, in the
    bank's own words (`rows`), run like the bank's test set;
  * the next documents (`next_docs`): the Learn documents that most missed questions should have answered, and the buckets where no document
    answers (FinLit's gaps, for A8's coverage table and the A3 order);
  * the counts for Console (`GET /api/admin/ai/learning`), all by bank id, never a member's words.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from . import qbank

log = logging.getLogger("finlit.ask.learning")
BATCH = 500
SOURCE_VOTES = "ai_feedback"


def label_of(question: str) -> Optional[Dict[str, str]]:
    """The bank's bucket, intent and nearest bank question for a member's question; None when the question is empty. Pure: tested."""
    q = (question or "").strip()
    if len(q) < 3:
        return None
    lab = qbank.classify(q)
    if not lab.nearest:
        return None
    return {"bank_id": lab.nearest[0], "bucket": lab.bucket, "intent": lab.intent}


async def _doc_for(conn: Any, question: str) -> str:
    """The Learn document FinLit's own search finds for the question ('' when none, or when the Learn pieces are not loaded)."""
    try:
        from ..learn import search as learn_search
        hits = await learn_search.search(conn, question, "platinum", limit=1)
    except Exception:            # the Learn pieces not loaded (a fresh database) or the search failing: the gap is counted without a document
        return ""
    return str(hits[0]["doc_id"]) if hits else ""


async def _add(conn: Any, lab: Dict[str, str], source: str, reason: str, doc_id: str, at: datetime) -> None:
    await conn.execute(
        "INSERT INTO ai_learning_gap (bank_id, bucket, intent, source, reason, doc_id, count, first_seen, last_seen) VALUES ($1,$2,$3,$4,$5,$6,1,$7,$7) "
        "ON CONFLICT (bank_id, source, reason, doc_id) DO UPDATE SET count = ai_learning_gap.count + 1, "
        "last_seen = greatest(ai_learning_gap.last_seen, EXCLUDED.last_seen), first_seen = least(ai_learning_gap.first_seen, EXCLUDED.first_seen)",
        lab["bank_id"], lab["bucket"], lab["intent"], source, reason, doc_id, at)


async def note_unanswered(pool, question: str, at: Optional[datetime] = None) -> bool:
    """A question the answer ladder could not answer (task #771, B7): counted as 'unanswered' under its bank id. Never raises; True when counted."""
    lab = label_of(question)
    if lab is None:
        return False
    try:
        async with pool.acquire() as conn:
            await _add(conn, lab, "unanswered", "", await _doc_for(conn, question), at or datetime.now(timezone.utc))
        return True
    except Exception:
        log.warning("learning loop: an unanswered question could not be counted", exc_info=True)
        return False


async def run(pool, limit: int = BATCH) -> Dict[str, Any]:
    """Read the thumbs-downs not read yet (at most `limit` a run, oldest first), count each once. Database only; rules only."""
    async with pool.acquire() as conn:
        mark = await conn.fetchval("SELECT last_id FROM ai_learning_mark WHERE source = $1", SOURCE_VOTES) or 0
        rows = await conn.fetch("SELECT id, question, reason, created_at FROM ai_feedback WHERE id > $1 AND surface = 'ask' AND rating = -1 "
                                "ORDER BY id LIMIT $2", mark, limit)
        counted = skipped = 0
        for r in rows:
            lab = label_of(r["question"] or "")
            if lab is None:
                skipped += 1
                continue
            reason = r["reason"] or ""
            await _add(conn, lab, "no_answer" if reason == "no_answer" else "thumbs_down", reason, await _doc_for(conn, r["question"]), r["created_at"])
            counted += 1
        if rows:
            await conn.execute("INSERT INTO ai_learning_mark (source, last_id, updated_at) VALUES ($1, $2, now()) "
                               "ON CONFLICT (source) DO UPDATE SET last_id = EXCLUDED.last_id, updated_at = now()", SOURCE_VOTES,
                               rows[-1]["id"])
        more = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM ai_feedback WHERE id > $1 AND surface = 'ask' AND rating = -1)",
                                   rows[-1]["id"] if rows else mark)
    return {"status": "ok", "read": len(rows), "counted": counted, "skipped": skipped, "more": bool(more)}


async def summary(conn: Any, top: int = 50) -> Dict[str, Any]:
    """The loop's counts by bank question and by document, the most missed first; no member's words. For Console and the next documents."""
    bank = {q["id"]: q for q in qbank.bank()["questions"]}
    rows = await conn.fetch("SELECT bank_id, bucket, intent, sum(count) AS n, max(last_seen) AS last, "
                            "sum(count) FILTER (WHERE source IN ('no_answer', 'unanswered')) AS unanswered, "
                            "array_agg(DISTINCT doc_id) FILTER (WHERE doc_id <> '') AS docs, "
                            "array_agg(DISTINCT reason) FILTER (WHERE reason <> '') AS reasons "
                            "FROM ai_learning_gap GROUP BY bank_id, bucket, intent ORDER BY n DESC, last DESC LIMIT $1", top)
    docs = await conn.fetch("SELECT doc_id, sum(count) AS n FROM ai_learning_gap GROUP BY doc_id ORDER BY n DESC LIMIT $1", top)
    total = await conn.fetchval("SELECT coalesce(sum(count), 0) FROM ai_learning_gap")
    return {"total": int(total),
            "questions": [{"bankId": r["bank_id"], "bankQuestion": (bank.get(r["bank_id"]) or {}).get("question"), "bucket": r["bucket"],
                           "intent": r["intent"], "missed": int(r["n"]), "unanswered": int(r["unanswered"] or 0), "docs": list(r["docs"] or []),
                           "reasons": list(r["reasons"] or []), "lastSeen": r["last"].isoformat()} for r in rows],
            "nextDocs": [{"docId": r["doc_id"], "missed": int(r["n"])} for r in docs if r["doc_id"]],
            "noDocument": next((int(r["n"]) for r in docs if not r["doc_id"]), 0)}


def rows(ids: List[str], limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """The test set `members`: each bank question in `ids` (most missed first) in the bank's own words (its base variant), as the Answer check asks
    the bank's test set. Pure: tested."""
    by = {r["id"]: r for r in qbank.dataset() if r["id"].endswith("-v01")}
    out = [by[f"{i}-v01"] for i in ids if f"{i}-v01" in by]
    return out[:limit] if limit else out


async def member_ids(pool, top: int = 200) -> List[str]:
    async with pool.acquire() as conn:
        return [r["bank_id"] for r in await conn.fetch("SELECT bank_id FROM ai_learning_gap GROUP BY bank_id ORDER BY sum(count) DESC, max(last_seen) DESC "
                                                      "LIMIT $1", top)]


# ------------------------------------------------------------------------------------------------ Console (administrators only)
from fastapi import APIRouter, Depends, Request  # noqa: E402
from fastapi.responses import Response  # noqa: E402

from .. import jsonx  # noqa: E402
from ..auth.routes import Ctx, admin_ctx  # noqa: E402

admin = APIRouter(prefix="/api/admin/ai/learning", tags=["admin"])


@admin.get("")
async def get_learning(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    """The learning loop's counts by bank question and by document, the next documents and the "members" test set's size. No member's words."""
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        body = await summary(conn)
        mark = await conn.fetchrow("SELECT last_id, updated_at FROM ai_learning_mark WHERE source = $1", SOURCE_VOTES)
    body["testSet"] = len(rows(await member_ids(pool)))
    body["readUpTo"] = {"vote": mark["last_id"], "at": mark["updated_at"].isoformat()} if mark else None
    return Response(jsonx.dumps(body), media_type="application/json", headers={"Cache-Control": "private, no-store"})
