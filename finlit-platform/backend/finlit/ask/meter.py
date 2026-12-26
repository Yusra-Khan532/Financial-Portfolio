"""The daily cap, request by request (the coordinator, 26 Dec 2026: reserve what THIS question may use, and keep the day's overshoot bounded).

ask/engine.py's answer() sets a Meter for each attempt of an engine; the engines' request loops (ask/service.py for Claude,
ask/openai_engine.py for ChatGPT and Perplexity) call before() ahead of every request and spent() after it. before() tops the attempt's
reservation up to what it has cost so far plus the worst this one request can cost (its input as sent, the cached prefix as if written
again, its whole output room, two web searches), atomically against the engine's budget and the daily total; refused, it raises
engine.Capped and the request is not sent. So the day can pass the cap only by one request costing more than its estimate.
No meter set (the tests' direct calls, an administrator's own engine check): nothing is reserved."""
from __future__ import annotations

import contextvars
from typing import Any, Dict, List, Optional

METER: contextvars.ContextVar[Optional[Any]] = contextvars.ContextVar("finlit_ask_meter", default=None)


async def before(messages: Any, max_tokens: int, extra: Any = None, thinking: bool = False) -> None:
    """Ahead of one request: raises engine.Capped when the cap does not allow it (the request is then not sent). `thinking`: the request is
    sent with thinking or reasoning on (its thinking is not seen in the stream)."""
    m = METER.get()
    if m is not None:
        await m.before(messages, max_tokens, extra, thinking)


def spent(usage: Dict[str, Any]) -> None:
    """After a request: the attempt's usage so far (all its requests), so the next top-up starts from its real cost."""
    m = METER.get()
    if m is not None:
        m.spent_by(usage)


def searched() -> None:
    """A web search has started in the request in flight (its start event in the stream): counted if the request is cut off."""
    m = METER.get()
    if m is not None:
        m.searches += 1


def long_round(usage: Dict[str, Any], model: str, input: int, output: int, cache_read: int = 0, cache_write: int = 0) -> None:
    """After one request: when its whole input (cached prefix included) passes the model's long-prompt threshold, its tokens are also added
    under long_* keys, so ask/engine.cost prices them at the long-prompt rate (the totals keep counting them as before)."""
    from .engine import LONG_PROMPT
    lp = LONG_PROMPT.get(model)
    if lp and int(input) + int(cache_read) + int(cache_write) > lp[0]:
        for k, v in (("input", input), ("output", output), ("cache_read", cache_read), ("cache_write", cache_write)):
            usage[f"long_{k}"] = int(usage.get(f"long_{k}", 0)) + int(v or 0)


def tokens(*parts: Any) -> int:
    """An estimate of the tokens in `parts` that errs high: three ASCII characters a token (English text is nearer four), and every other
    character a token of its own (Hindi in Devanagari, the rupee sign: these take far more tokens per character than English)."""
    import json
    n_ascii = n_other = 0
    for p in parts:
        if p is None:
            continue
        t = p if isinstance(p, str) else json.dumps(p, default=str, ensure_ascii=False)
        other = sum(1 for ch in t if ord(ch) > 127)
        n_other += other
        n_ascii += len(t) - other
    return n_ascii // 3 + n_other


def chars(*parts: Any) -> int:
    import json
    n = 0
    for p in parts:
        if p is None:
            continue
        n += len(p) if isinstance(p, str) else len(json.dumps(p, default=str, ensure_ascii=False))
    return n


__all__: List[str] = ["METER", "before", "spent", "searched", "long_round", "chars", "tokens"]
