"""The one switch for FinLit AI's explained answers (the owner's ask of 24 Dec 2026; B7's composer, ask/explain.py, and B3's answer cards).

On, an answer comes in the explained shape: the answer first, what it means, context, what to watch, follow-up chips. Off, every answer is as
today. Two ways to turn it on, neither opening a secrets file:

    feature_flags row "ask_explain"   the release switch: Console > Data health > Feature switches (PUT /api/admin/features/ask_explain);
                                      read at most every 20 seconds, at once after the switch is moved (reset); off as it ships (migration
                                      344); a database error reads as off. Undo: move it back; no deploy, no restart.
    ASK_EXPLAIN=on (environment)      the override for tests and the 623-question bank runs, as before; never needed on the server.

The flag is read once per question (enter, in ask/api.py) and kept for that request in a context variable, so every part of one answer (the
cards, the composer, the panel's extras) sees the same switch even if it is moved while the answer is written. Pure apart from enter."""
from __future__ import annotations

import os
import time
from contextvars import ContextVar
from typing import Any, Dict, Optional

FLAG = "ask_explain"
ENV = "ASK_EXPLAIN"
REFRESH_S = 20.0
_request: ContextVar[Optional[bool]] = ContextVar("ask_explain", default=None)
_cache: Dict[str, Any] = {"at": 0.0, "on": False}


def env_on() -> bool:
    return (os.environ.get(ENV) or "off").strip().lower() in ("on", "1", "true", "yes")


def on() -> bool:
    """Whether this answer is explained: the environment override, or the release switch as read for this request (off outside a request)."""
    return env_on() or bool(_request.get())


async def flag_on(pool: Any) -> bool:
    """The release switch, from feature_flags, at most every REFRESH_S seconds; a database error (or no row) reads as off."""
    if time.monotonic() - _cache["at"] > REFRESH_S:
        try:
            async with pool.acquire() as conn:
                _cache["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:  # noqa: BLE001
            _cache["on"] = False
        _cache["at"] = time.monotonic()
    return bool(_cache["on"])


async def enter(pool: Any) -> bool:
    """Read the switch for this request and keep it for every part of the answer (ask/api.py calls this once per question)."""
    v = await flag_on(pool)
    _request.set(v)
    return v


def reset() -> None:
    """Read the flag again on the next question (the Console's switch calls this when it is moved)."""
    _cache["at"] = 0.0
