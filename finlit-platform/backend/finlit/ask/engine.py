"""Which engine writes FinLit AI's answers: Claude (ask/service.py) or ChatGPT (ask/openai_engine.py). Console > FinLit AI > Engine (the owner,
3 Dec 2026: "we'll put a check button in our admin: FinLit AI should run with either only Claude, only ChatGPT, or with both").

- "claude": every answer by Claude: the Console's Claude model (Haiku, Sonnet or Opus), else ASK_MODEL (default claude-sonnet-5-5 since 5 Dec 2026).
  The default, and what members get whenever the switch cannot be read.
- "openai": every answer by ChatGPT (the Console's model, else ASK_OPENAI_MODEL, default gpt-6-luna: the same price as Haiku).
- "both": each member is kept on one engine (a stable hash of their id against the share given to ChatGPT), so one member's answers read alike
  while the team compares the two on real questions (their thumbs up and down, ai_feedback, carry the engine).
- "fallback": when the chosen engine fails before any word of the answer reached the member (an outage, a refused key, a timeout), the other
  engine answers instead, if its key is set.

An engine whose key is not set is never chosen (no OPENAI_API_KEY: Claude only, whatever the switch says). Asking both engines every question and
merging the answers was left out on purpose: twice the cost, the slower engine's wait, and no streaming (docs/ASK-AI.md, "Two engines"). The
switch is read at most once a minute; administrators may ask one engine on purpose (the Answer check does)."""
from __future__ import annotations

import copy
import hashlib
import logging
import time
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Tuple

import anthropic
import openai
import orjson
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx, ip_of
from ..auth.service import audit
from . import openai_engine
from . import service

log = logging.getLogger("finlit.ask.engine")
admin = APIRouter(prefix="/api/admin/ask-engine")

Engine = Literal["claude", "openai"]
MODES = ("claude", "openai", "both")
# The ChatGPT models the Console offers, cheapest first ($ per million tokens: input, cached input, output; OpenAI's price page, 3 Dec 2026).
OPENAI_MODELS: Dict[str, Tuple[float, float, float]] = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-5.6-luna": (0.20, 0.02, 1.20),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
}
# Claude's prices, the same way (Anthropic's price list, 3 Dec 2026); a cache write costs 1.25 times the input price.
CLAUDE_MODELS: Dict[str, Tuple[float, float, float]] = {
    "claude-haiku-5-5": (0.10, 0.01, 0.50),
    "claude-sonnet-5-5": (2.00, 0.10, 10.00),
    "claude-opus-5-5": (4.00, 0.20, 20.00),
}
WEB_SEARCH_PRICE = 10.0 / 1000          # $ per search, the same on both
DEFAULT = {"mode": "claude", "share": 50, "fallback": True, "openaiModel": "", "claudeSelected": ""}
_cfg: Dict[str, Any] = {"value": dict(DEFAULT), "at": 0.0}
_openai_clients: Dict[str, openai.AsyncOpenAI] = {}


def reset() -> None:
    _cfg["at"] = 0.0


async def setting(pool) -> Dict[str, Any]:
    """The switch, read at most once a minute. A switch that cannot be read is Claude only."""
    if time.monotonic() - _cfg["at"] < 60:
        return dict(_cfg["value"])
    value = dict(DEFAULT)
    try:
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT mode, openai_share, fallback, openai_model, claude_model, updated_by, updated_at FROM ask_engine WHERE id = 1")
        if r:
            value = {"mode": r["mode"] if r["mode"] in MODES else "claude", "share": int(r["openai_share"]), "fallback": bool(r["fallback"]),
                     "openaiModel": r["openai_model"] or "", "claudeSelected": r["claude_model"] or "", "updatedBy": r["updated_by"],
                     "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None}
    except Exception:
        log.warning("ask engine: the switch could not be read; Claude only", exc_info=True)
    _cfg.update(value=value, at=time.monotonic())
    return dict(value)


def keys(st) -> Dict[str, bool]:
    return {"claude": bool(st.anthropic_api_key), "openai": bool(getattr(st, "openai_api_key", ""))}


def openai_model(st, cfg: Dict[str, Any]) -> str:
    m = cfg.get("openaiModel") or ""
    return m if m in OPENAI_MODELS else (getattr(st, "ask_openai_model", "") or "gpt-6-luna")


def claude_model(st, cfg: Dict[str, Any]) -> str:
    """The Claude model that answers: the Console's choice from the price list, else the server's ASK_MODEL (the founder, 5 Dec 2026: "upgrade
    it to Sonnet")."""
    m = cfg.get("claudeSelected") or ""
    return m if m in CLAUDE_MODELS else st.ask_model


async def claude_model_now(request: Request) -> str:
    """claude_model() for code outside the answer path (the call summaries): the server's model whenever the switch cannot be read."""
    st = request.app.state.settings
    try:
        return claude_model(st, await setting(request.app.state.store.pool))
    except Exception:
        return st.ask_model


def model_of(engine: str, st, cfg: Dict[str, Any]) -> str:
    return claude_model(st, cfg) if engine == "claude" else openai_model(st, cfg)


def bucket(user_id: str) -> int:
    """0 to 99, the same for a member every time (not random per question)."""
    return int(hashlib.sha256(f"ask-engine:{user_id}".encode()).hexdigest()[:8], 16) % 100


def choose(st, cfg: Dict[str, Any], user_id: str, override: Optional[str] = None) -> Optional[str]:
    """The engine for this answer: the administrator's own choice (override), else the switch; never an engine without its key; None when no
    engine has a key."""
    have = keys(st)
    if override in ("claude", "openai"):
        want = override
    elif cfg.get("mode") == "openai":
        want = "openai"
    elif cfg.get("mode") == "both":
        want = "openai" if bucket(str(user_id)) < int(cfg.get("share", 50)) else "claude"
    else:
        want = "claude"
    if have.get(want):
        return want
    other = "claude" if want == "openai" else "openai"
    return other if have.get(other) else None


def openai_client(key: str) -> openai.AsyncOpenAI:
    c = _openai_clients.get(key)
    if c is None:
        c = _openai_clients[key] = openai.AsyncOpenAI(api_key=key, max_retries=1, timeout=35.0)
    return c


async def _run_one(engine: str, st, cfg: Dict[str, Any], gw, messages: List[Dict[str, Any]], emit, prefetched, effort: str,
                   claude_client, budget: Optional["service.Budget"] = None) -> Dict[str, Any]:
    if engine == "openai":
        return await openai_engine.answer(openai_client(st.openai_api_key), openai_model(st, cfg), gw, messages, emit, prefetched,
                                          max_tokens=st.ask_max_tokens, effort=effort, budget=budget)
    return await service.answer(claude_client(st.anthropic_api_key), claude_model(st, cfg), gw, messages, emit, prefetched, max_tokens=st.ask_max_tokens,
                                effort=effort, budget=budget)


PROVIDER_ERRORS = (anthropic.APIError, openai.APIError)


async def answer(engine: str, st, cfg: Dict[str, Any], gw, messages: List[Dict[str, Any]], emit, prefetched: Optional[List[Any]], effort: str,
                 claude_client, allow_fallback: bool = True, budget: Optional["service.Budget"] = None) -> Dict[str, Any]:
    """One answer by `engine`, with the other standing in when the switch allows it and nothing of the answer reached the member. Returns
    service.answer's result plus "engine" and "model"; a provider error that is not covered reaches the caller as before. `messages` ends as the
    engine that answered left it (its tool rounds, in Claude's shape, for the question memory)."""
    wrote = False

    async def watched(event: str, data: Dict[str, Any]) -> None:
        nonlocal wrote
        if event == "text" and data.get("text"):
            wrote = True
        await emit(event, data)

    first = copy.deepcopy(messages)
    try:
        result = await _run_one(engine, st, cfg, gw, first, watched, prefetched, effort, claude_client, budget)
    except PROVIDER_ERRORS as e:
        other = "claude" if engine == "openai" else "openai"
        if wrote or not allow_fallback or not cfg.get("fallback", True) or not keys(st).get(other):
            raise
        log.warning("ask engine: %s failed (%s: %s); %s answers instead", engine, type(e).__name__, str(getattr(e, "message", e))[:200], other)
        await emit("status", {"text": "Answering another way"})
        second = copy.deepcopy(messages)
        result = await _run_one(other, st, cfg, gw, second, emit, prefetched, effort, claude_client, budget)
        messages[:] = second
        return {**result, "engine": other, "model": model_of(other, st, cfg), "fellBack": engine}
    messages[:] = first
    return {**result, "engine": engine, "model": model_of(engine, st, cfg)}


def cost(model: str, usage: Dict[str, Any]) -> float:
    """US dollars for one engine's usage, from the price tables above (an unknown model: Haiku's prices, said as an estimate in the Console)."""
    p = OPENAI_MODELS.get(model) or CLAUDE_MODELS.get(model) or CLAUDE_MODELS["claude-haiku-5-5"]
    write = p[0] * 1.25 if model not in OPENAI_MODELS else 0.0
    return round((int(usage.get("input", 0)) * p[0] + int(usage.get("cache_read", 0)) * p[1] + int(usage.get("cache_write", 0)) * write
                  + int(usage.get("output", 0)) * p[2]) / 1e6 + int(usage.get("web_searches", 0)) * WEB_SEARCH_PRICE, 4)


# ---------------------------------------------------------------------------------------------------- the switch (administrators)
class EngineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["claude", "openai", "both"]
    share: int = Field(default=50, ge=0, le=100)
    fallback: bool = True
    openaiModel: str = Field(default="", max_length=40)
    claudeSelected: str = Field(default="", max_length=40)


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=orjson.dumps(body, default=str), status_code=status, media_type="application/json", headers=NO_STORE)


async def _today(request: Request) -> Dict[str, Any]:
    """Today's questions, tokens and estimated cost per engine (the daily counters of ask/api.py's record())."""
    from .service import IST
    day = datetime.now(IST).date().isoformat()
    out: Dict[str, Any] = {}
    try:
        for eng in ("claude", "openai"):
            raw = await request.app.state.store.redis.hgetall(f"ask:usage:{day}:{eng}")
            vals = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (raw or {}).items()}
            models = {k[6:]: v for k, v in vals.items() if k.startswith("model:")}
            usage = {k: v for k, v in vals.items() if not k.startswith("model:")}
            m = max(models, key=models.get) if models else None
            out[eng] = {**usage, "model": m, "cost": cost(m or "", usage) if usage.get("questions") else 0.0}
    except Exception:
        log.warning("ask engine: today's counters could not be read", exc_info=True)
    return out


async def _state(request: Request) -> Dict[str, Any]:
    st = request.app.state.settings
    cfg = await setting(request.app.state.store.pool)
    return {**cfg, "keys": keys(st), "claudeModel": claude_model(st, cfg), "claudeDefault": st.ask_model, "claudeModels": list(CLAUDE_MODELS), "openaiModels": list(OPENAI_MODELS), "openaiDefault": getattr(st, "ask_openai_model", ""),
            "openaiModelInUse": openai_model(st, cfg), "prices": {**{k: list(v) for k, v in CLAUDE_MODELS.items()}, **{k: list(v) for k, v in OPENAI_MODELS.items()}},
            "today": await _today(request)}


@admin.get("")
async def get_engine(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    reset()
    return _reply(await _state(request))


@admin.put("")
async def set_engine(request: Request, body: EngineIn, ctx: Ctx = Depends(admin_ctx)) -> Response:
    st = request.app.state.settings
    if body.openaiModel and body.openaiModel not in OPENAI_MODELS:
        return _reply({"status": "unknown_model", "detail": f"Choose one of: {', '.join(OPENAI_MODELS)}."}, 422)
    if body.claudeSelected and body.claudeSelected not in CLAUDE_MODELS:
        return _reply({"status": "unknown_model", "detail": f"Choose one of: {', '.join(CLAUDE_MODELS)}."}, 422)
    if body.mode in ("openai", "both") and not keys(st)["openai"]:
        return _reply({"status": "no_openai_key", "detail": "ChatGPT cannot answer yet: OPENAI_API_KEY is not set on the server. Add it to "
                       "/opt/finlit/.env.aws and restart the API, then choose ChatGPT here."}, 409)
    pool = request.app.state.store.pool
    who = str(getattr(ctx, "email", None) or ctx.user_id)
    before = await setting(pool)
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ask_engine (id, mode, openai_share, fallback, openai_model, claude_model, updated_by, updated_at) "
                           "VALUES (1, $1, $2, $3, $4, $6, $5, now()) ON CONFLICT (id) DO UPDATE SET mode = $1, openai_share = $2, fallback = $3, "
                           "openai_model = $4, claude_model = $6, updated_by = $5, updated_at = now()",
                           body.mode, body.share, body.fallback, body.openaiModel, who, body.claudeSelected)
    reset()
    after = await setting(pool)
    try:
        await audit(pool, str(ctx.user_id), "ask.engine", "ask_engine", ip_of(request),
                    before={k: before.get(k) for k in DEFAULT}, after={k: after.get(k) for k in DEFAULT})
    except Exception:
        log.warning("ask engine: the change could not be written to the audit log", exc_info=True)
    return _reply(await _state(request))
