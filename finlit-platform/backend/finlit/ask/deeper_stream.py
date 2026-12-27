"""The Knowledge Centre list under a FinLit AI answer, carried in the answer's own "done" event (the coordinator, 27 Dec 2026).

One wrapper on the /api/ask stream, nothing else in ask/api.py: when the stream's "done" event passes, the Knowledge Centre pages that answer the
question on their own title, search words and FAQ questions (learn/search.go_deeper) are added to it as "go_deeper". The member's question never
goes into an address, and the list is never asked for apart.

- Only for a typed question (kind "question"); never under a refusal, a guard reply or a clarifying question.
- A page the answer already links ("pages") is not listed again.
- It adds nothing a member would feel: go_deeper is pure Python over the pages held in memory and runs once, in a worker thread given at most
  GO_DEEPER_BUDGET seconds; past that the event goes without the list (the thread still fills the page cache for the next answer).
- An error in it never touches the answer: the original event passes unchanged.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Dict, List, Optional

log = logging.getLogger(__name__)

DONE = b"event: done\n"
SKIP_ENGINES = {"refusal", "guard", "clarify"}
GO_DEEPER_BUDGET = 0.1   # seconds


def _path(link: Any) -> str:
    return str(link or "").split("#", 1)[0].rstrip("/")


def deeper_for_done(data: Dict[str, Any], question: str, finder: Any = None) -> Optional[List[Dict[str, Any]]]:
    """The list to add to a "done" event's data, or None to leave it as it is. Pure apart from the finder: tested."""
    if not question or len(question.strip()) < 2 or data.get("refusal") or data.get("engine") in SKIP_ENGINES or "go_deeper" in data:
        return None
    if finder is None:
        from ..learn import search as finder_mod
        finder = finder_mod.go_deeper
    shown = {_path(p.get("to")) for p in data.get("pages") or [] if isinstance(p, dict)}
    got = [x for x in finder(question) if _path(x.get("link")) not in shown]
    return got or None


def add_to_done(chunk: bytes, question: str, finder: Any = None) -> bytes:
    """The chunk with "go_deeper" added to its data when it is the "done" event and a list is found; else the chunk unchanged."""
    if not isinstance(chunk, (bytes, bytearray)) or not chunk.startswith(DONE):
        return chunk
    try:
        head, _, rest = bytes(chunk).partition(b"\ndata: ")
        body, sep, tail = rest.partition(b"\n\n")
        data = json.loads(body.decode())
        if not isinstance(data, dict):
            return chunk
        got = deeper_for_done(data, question, finder)
        if not got:
            return chunk
        data["go_deeper"] = got
        return head + b"\ndata: " + json.dumps(data, ensure_ascii=False).encode() + (sep or b"\n\n") + tail
    except Exception:   # never touches the answer
        log.exception("ask: the Knowledge Centre list failed; the answer goes on without it")
        return chunk


async def _wrapped(it: AsyncIterator[Any], question: str) -> AsyncIterator[Any]:
    done = False
    async for chunk in it:
        if not done and isinstance(chunk, (bytes, bytearray)) and chunk.startswith(DONE):
            done = True
            try:
                chunk = await asyncio.wait_for(asyncio.to_thread(add_to_done, chunk, question), GO_DEEPER_BUDGET)
            except Exception:   # past the budget, or failed: the event as it was
                log.warning("ask: the Knowledge Centre list was not ready in time; the answer goes on without it")
        yield chunk


def wrap(resp: Any, question: Optional[str], kind: Optional[str]) -> Any:
    """The /api/ask answer, with the Knowledge Centre list in its "done" event when it is a stream answering a typed question."""
    try:
        from fastapi.responses import StreamingResponse
        if kind == "question" and question and isinstance(resp, StreamingResponse) and "event-stream" in (resp.media_type or ""):
            resp.body_iterator = _wrapped(resp.body_iterator, question)
    except Exception:
        log.exception("ask: the Knowledge Centre list could not be attached; the answer goes on without it")
    return resp
