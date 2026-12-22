"""Task #875 (22 Dec 2026, the owner through the coordinator: "check that the counter can't double-count a retried or streamed answer"): a
written answer the member did not receive in full is not paid for twice.

- A question whose stream ended before its final event (Stop, a closed panel, a dropped connection, a deploy) leaves a mark for ten minutes: the
  same question asked again by the same member in the same chat (the panel's "Ask again") is answered without using another of the month's.
  Before this, such a question stayed counted and asking again counted it a second time (an AI summary was already given back, task #312).
- The same question sent again while the first is still being answered (a double press, a client or proxy that resends the request) is answered
  without using another one either.

Both are keyed by the member and a hash of the question (its words with case and spacing ignored, the page's company and the chat before it);
the words themselves are never stored. Redis failing only means the question is counted as before.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Iterable, Optional, Tuple

log = logging.getLogger("finlit.ask")

RETRY_SECONDS = 10 * 60        # how long "Ask again" after a cut answer stays free
INFLIGHT_SECONDS = 4 * 60      # longer than any answer runs (the model's part stops at 80 s, the panel stops waiting at 120 s)


def key(user_id: str, question: str, symbol: Optional[str], history: Iterable[Any] = ()) -> str:
    """The member, and a hash of what was asked: the same question on the same page after the same chat gives the same key. Pure: tested."""
    turns = [[getattr(t, "role", ""), getattr(t, "content", "")] if not isinstance(t, dict) else [t.get("role", ""), t.get("content", "")]
             for t in history]
    what = json.dumps([" ".join((question or "").lower().split()), (symbol or "").upper(), turns], ensure_ascii=False)
    return f"{user_id}:{hashlib.sha256(what.encode('utf-8')).hexdigest()[:32]}"


async def claim(redis, k: str) -> Tuple[bool, bool]:
    """(free, owner): `free` when this question repeats one the member did not receive in full, or one still being answered; `owner` when this
    request holds the "being answered" mark (and clears it when done). Redis failing: (False, False), counted as before."""
    try:
        again = await redis.delete(f"ask:retry:{k}")          # an atomic take of the mark: two repeats cannot both use one
        owner = bool(await redis.set(f"ask:inflight:{k}", "1", nx=True, ex=INFLIGHT_SECONDS))
        return bool(again) or not owner, owner
    except Exception:
        log.warning("ask: the repeat marks could not be read; counted as usual", exc_info=True)
        return False, False


async def finished(redis, k: str, received: bool, owner: bool) -> None:
    """The answer's stream ended: its "being answered" mark goes (only the request that set it clears it) and, when the member did not
    receive it in full, asking again is free for RETRY_SECONDS."""
    try:
        if owner:
            await redis.delete(f"ask:inflight:{k}")
        if not received:
            await redis.set(f"ask:retry:{k}", "1", ex=RETRY_SECONDS)
    except Exception:
        log.warning("ask: the repeat marks could not be written", exc_info=True)
