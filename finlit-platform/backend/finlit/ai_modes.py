"""Task #794 (FinLit AI plan F2, docs/finlit-ai/NO-API.md "The switch"): one mode for every feature that calls an outside AI model, and one global
switch, so FinLit can run with no outside AI at all and prove it every day.

  mode       outside  the feature may call its outside model (today's behaviour, the default)
             local    it never calls an outside model: its no-model way (rules, templates, FinLit's data, our own small models) or its no-key
                      behaviour until F3 builds one
             off      it does nothing new (stored results are still served)
  ai_outside the global switch (feature_flags): off forces every feature to local (a feature set to off stays off). Off by default since
             22 Dec 2026 (the owner: FinLit AI's answers come only from FinLit's own data and readers; migration 334): a missing row, and the
             state before the first read, are off

Kept in table ai_feature_modes (migration 286), read at most once a minute (`load`; the web process and every job refresh it), shown and set in
Console > Data health > FinLit AI modes (GET/PUT /api/admin/ai-modes).

The guarantee is made at the network, not by trusting each caller: `install()` wraps httpx's transports (every AI SDK FinLit uses, Anthropic,
OpenAI, Perplexity, Gemini over REST and the router's providers, sends through httpx), and a request to an AI host is refused before any
connection is opened unless the feature on whose behalf it runs (`using(feature)`, a context variable; asyncio tasks inherit it) is in outside
mode (a request that names no feature is refused). The refusal is an httpx.ConnectError, which every caller already handles as "the provider could not be reached". Requests to every other
host pass untouched. Each refusal is counted (`blocked`), so the drill and the tests can prove that local mode called no outside host.
"""
from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Tuple

import httpx

log = logging.getLogger("finlit.ai_modes")

MODES = ("outside", "local", "off")
GLOBAL_FLAG = "ai_outside"
REFRESH_S = 60.0
# The audit of 18 Dec 2026 (NO-API.md "Every outside-AI call today"): key -> (what it is, its outside provider, what local means until F3)
FEATURES: Dict[str, Tuple[str, str, str]] = {
    "ask": ("FinLit AI answers", "Claude, ChatGPT or Perplexity", "the answer from FinLit's own data without a model (B7 ladder)"),
    "prism_summary": ("Prism AI summary", "Claude", "the card's own summary"),
    "rerank": ("Document search re-ranker", "Claude Haiku", "the fused keyword and vector order"),
    "query_vector": ("Question vector for document search", "Perplexity", "keywords and FinLit's own vectors"),
    "passage_vectors": ("Filing passage vectors (job doc-index)", "Perplexity", "FinLit's own vectors (job own-embed)"),
    "retrieval_test": ("Weekly retrieval test (new questions)", "Claude Haiku", "the frozen question set only"),
    "filing_articles": ("Filing articles (job doc-articles)", "Claude Haiku", "no new article (kept articles served)"),
    "doc_kpis": ("Industry KPIs from filings (job doc-kpis)", "Claude Haiku", "statement rows only (no reads of filings)"),
    "concall_summary": ("Concall summaries", "FinLit AI's model", "kept summaries served"),
    "swot_wording": ("Portfolio SWOT wording", "FinLit AI's model", "the rule sentences"),
    "mf_swot": ("Mutual fund pages' SWOT (job write-mf-swot)", "Claude Haiku", "the rule lines from the fund page's own figures"),
    "earnings_calls": ("Earnings-call answers (job earnings-calls)", "Gemini", "no new answers"),
    "company_brief": ("Company brief drafts", "Gemini", "no new draft"),
    "answer_check": ("Answer check grading (admin)", "ChatGPT or Claude", "code checks only"),
    "factcheck": ("Correctness judge (admin)", "Claude Haiku", "numeric checks only"),
    "h2h": ("Head-to-head re-run (job ai-h2h-check)", "FinLit AI's engine", "skipped, with the reason"),
    "world_lines": ("Global Desk story and wire one-liners", "the AI router", "the facts line / headline"),
    "world_classify": ("Global Desk story classification", "the AI router", "the rules' reading"),
    "world_impact": ("Global Desk impact cards", "the AI router", "insufficient evidence"),
    "world_exposure": ("Global Desk exposure extraction", "the AI router", "waits"),
    "world_brief": ("Global Desk brief prose", "the AI router", "the template brief"),
    "router_canary": ("AI router canary", "the AI router", "not run"),
}
# Every outside AI host FinLit calls (ai/providers.py, the engines, Gemini). (host, path prefix or "")
AI_HOSTS: Tuple[Tuple[str, str], ...] = (
    ("api.anthropic.com", ""), ("api.openai.com", ""), ("api.perplexity.ai", ""), ("generativelanguage.googleapis.com", ""),
    ("api.groq.com", ""), ("api.sambanova.ai", ""), ("openrouter.ai", "/api/"), ("api.cloudflare.com", "/client/v4/accounts/"),
    ("api.mistral.ai", ""), ("api.together.xyz", ""), ("api.deepseek.com", ""),
)

_feature: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("finlit_ai_feature", default=None)
_state: Dict[str, Any] = {"outside": False, "modes": {}, "at": 0.0, "loaded": False}   # off until read (the owner, 22 Dec 2026)
blocked: Dict[str, int] = {}          # feature -> refused requests in this process (the drill and the tests read it)
_installed = {"done": False}


class OutsideAIBlocked(httpx.ConnectError):
    """A request to an outside AI host refused because its feature is not in outside mode (no connection was made)."""


HTTP_STACKS = ("httpx", "httpx2")   # the SDKs (anthropic, openai) send through httpx2, FinLit's own code through httpx: both are guarded
_refusals: Dict[str, type] = {"httpx": OutsideAIBlocked}


def is_ai_host(url: Any) -> bool:
    host = (getattr(url, "host", "") or "").lower()
    path = getattr(url, "path", "") or ""
    for h, prefix in AI_HOSTS:
        if (host == h or host.endswith("." + h)) and (not prefix or path.startswith(prefix)):
            return True
    return False


def mode_of(feature: Optional[str]) -> str:
    """The mode a feature runs in now, from the last load: its own mode, forced to local while ai_outside is off (off stays off)."""
    own = _state["modes"].get(feature or "", "outside")
    if own == "off":
        return "off"
    if not _state["outside"]:
        return "local"
    return own


def outside(feature: str) -> bool:
    """True when this feature may call its outside model now."""
    return mode_of(feature) == "outside"


def current() -> Optional[str]:
    return _feature.get()


@contextmanager
def using(feature: str) -> Iterator[None]:
    """The code inside runs on behalf of `feature` (and so do the asyncio tasks it starts)."""
    tok = _feature.set(feature)
    try:
        yield
    finally:
        _feature.reset(tok)


def feature(name: str):
    """Decorator: the coroutine runs on behalf of `name` (its outside calls follow that feature's mode)."""
    import functools

    def wrap(fn):
        @functools.wraps(fn)
        async def inner(*a, **k):
            with using(name):
                return await fn(*a, **k)
        inner.__ai_feature__ = name  # type: ignore[attr-defined]
        return inner
    return wrap


def set_feature(feature: str) -> None:
    """For a request or job that runs on behalf of one feature throughout (each request and job has its own context)."""
    _feature.set(feature)


def allowed(url: Any) -> bool:
    """Whether a request to `url` may go out now: any host that is not an AI host; an AI host only for a feature in outside mode. A request
    with no feature named is refused (W1, 25 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md: with ai_outside on, only "ask" may reach an outside
    model, so a call that names no feature never goes out; with the switch off it was refused already)."""
    if not is_ai_host(url):
        return True
    f = _feature.get()
    return bool(f) and mode_of(f) == "outside"


def _refuse(request: Any, stack: str = "httpx") -> None:
    f = _feature.get() or "-"
    blocked[f] = blocked.get(f, 0) + 1
    log.info("ai_modes: a request to %s for %s was not sent (mode %s)", request.url.host, f, mode_of(_feature.get()))
    raise _refusals[stack](f"Outside AI is switched off for {f} ({request.url.host} not called)", request=request)


def _guard(mod: Any, stack: str) -> None:
    if stack not in _refusals:          # this stack's own ConnectError, so its callers (the SDKs) read it as "could not connect"
        _refusals[stack] = type("OutsideAIBlocked", (mod.ConnectError,), {"__doc__": OutsideAIBlocked.__doc__})
    a_orig = mod.AsyncHTTPTransport.handle_async_request
    s_orig = mod.HTTPTransport.handle_request

    async def a_guarded(self, request):  # type: ignore[no-untyped-def]
        if not allowed(request.url):
            _refuse(request, stack)
        return await a_orig(self, request)

    def s_guarded(self, request):  # type: ignore[no-untyped-def]
        if not allowed(request.url):
            _refuse(request, stack)
        return s_orig(self, request)
    mod.AsyncHTTPTransport.handle_async_request = a_guarded
    mod.HTTPTransport.handle_request = s_guarded


def install() -> None:
    """Wraps the transports of every httpx-family stack in this process, once (every client that does not bring its own transport class uses
    them; FinLit's own PinnedTransport is a subclass of httpx's, so it is covered too). A stack that is not installed is skipped."""
    if _installed["done"]:
        return
    _installed["done"] = True
    import importlib
    for stack in HTTP_STACKS:
        try:
            mod = importlib.import_module(stack)
        except ImportError:
            continue
        _guard(mod, stack)
        _installed[stack] = True


async def load(pool: Any, force: bool = False) -> Dict[str, Any]:
    """Reads the modes and the global switch at most once a minute. A store that does not answer keeps the last known modes (never a sudden
    change in either direction)."""
    if not force and _state["loaded"] and time.monotonic() - _state["at"] < REFRESH_S:
        return snapshot()
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT feature, mode FROM ai_feature_modes")
            on = await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", GLOBAL_FLAG)
        _state.update(modes={r["feature"]: r["mode"] for r in rows if r["mode"] in MODES}, outside=bool(on),   # a missing row: off (22 Dec 2026)
                      at=time.monotonic(), loaded=True)
    except Exception:
        log.warning("ai_modes: the modes could not be read; the last known are kept", exc_info=True)
        _state["at"] = time.monotonic()
    return snapshot()


async def keep_fresh(pool: Any) -> None:
    """The web process's refresher (a job loads once at its start and again on each `load` call)."""
    while True:
        await load(pool, force=True)
        await asyncio.sleep(REFRESH_S)


def snapshot() -> Dict[str, Any]:
    return {"outside": bool(_state["outside"]), "modes": dict(_state["modes"])}


def reset() -> None:
    _state.update(outside=False, modes={}, at=0.0, loaded=False)
    blocked.clear()


def force_local() -> None:
    """In this process only: every feature in local mode (the drill's process; nothing is written)."""
    _state.update(outside=False, at=time.monotonic(), loaded=True)


# ---------------------------------------------------------------------------------------------------- Console (administrators)
from fastapi import APIRouter, Depends, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, ConfigDict  # noqa: E402

admin = APIRouter(prefix="/api/admin/ai-modes", tags=["admin"])
NO_STORE = {"Cache-Control": "no-store"}


class ModeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str


class OutsideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


def _admin():
    from .auth.routes import admin_ctx
    return admin_ctx


async def _rows(pool: Any) -> List[Dict[str, Any]]:
    async with pool.acquire() as conn:
        got = {r["feature"]: r for r in await conn.fetch("SELECT feature, mode, updated_by, updated_at FROM ai_feature_modes")}
    out = []
    for key, (label, provider, local) in FEATURES.items():
        r = got.get(key)
        own = r["mode"] if r else "outside"
        out.append({"key": key, "label": label, "provider": provider, "local": local, "mode": own, "now": mode_of(key),
                    "updatedBy": r["updated_by"] if r else None, "updatedAt": r["updated_at"].isoformat() if r else None,
                    "blocked": blocked.get(key, 0)})
    return out


@admin.get("")
async def get_modes(request: Request, ctx: Any = Depends(_admin())) -> JSONResponse:
    pool = request.app.state.store.pool
    await load(pool, force=True)
    async with pool.acquire() as conn:
        flag = await conn.fetchrow("SELECT enabled, updated_by, updated_at FROM feature_flags WHERE name = $1", GLOBAL_FLAG)
    return JSONResponse({"outside": bool(flag["enabled"]) if flag else True, "outsideBy": flag["updated_by"] if flag else None,
                         "outsideAt": flag["updated_at"].isoformat() if flag and flag["updated_at"] else None,
                         "features": await _rows(pool), "doc": "docs/finlit-ai/NO-API.md"}, headers=NO_STORE)


@admin.put("/outside")
async def set_outside(request: Request, body: OutsideIn, ctx: Any = Depends(_admin())) -> JSONResponse:
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled, updated_by) VALUES ($1, $2, $3) ON CONFLICT (name) DO UPDATE SET enabled = $2, "
                           "updated_by = $3, updated_at = now()", GLOBAL_FLAG, body.enabled, getattr(ctx, "email", None))
    await load(pool, force=True)
    log.warning("ai_modes: outside AI switched %s by %s", "on" if body.enabled else "off", getattr(ctx, "email", "?"))
    return JSONResponse({"outside": body.enabled}, headers=NO_STORE)


@admin.put("/{feature}")
async def set_mode(request: Request, feature: str, body: ModeIn, ctx: Any = Depends(_admin())) -> JSONResponse:
    if feature not in FEATURES:
        return JSONResponse({"status": "unknown_feature", "detail": f"Choose one of: {', '.join(FEATURES)}."}, status_code=404, headers=NO_STORE)
    if body.mode not in MODES:
        return JSONResponse({"status": "bad_mode", "detail": "A mode is outside, local or off."}, status_code=422, headers=NO_STORE)
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_feature_modes (feature, mode, updated_by) VALUES ($1, $2, $3) ON CONFLICT (feature) DO UPDATE SET "
                           "mode = $2, updated_by = $3, updated_at = now()", feature, body.mode, getattr(ctx, "email", None))
    await load(pool, force=True)
    return JSONResponse({"feature": feature, "mode": body.mode, "now": mode_of(feature)}, headers=NO_STORE)
