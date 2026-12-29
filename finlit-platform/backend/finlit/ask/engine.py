"""Which engine writes FinLit AI's answers: Claude (ask/service.py), ChatGPT (ask/openai_engine.py) or Perplexity (ask/perplexity_engine.py).
Console > FinLit AI > Engine (the owner, 3 Dec 2026: "FinLit AI should run with either only Claude, only ChatGPT, or with both"; 7 Dec 2026: "i have to
also check the perpexility in our AI ... put option in backend of switching and multipl model working ... also its cost monitoring table").

Every engine answers under the same rules: the same instructions and note, FinLit's same tools run as the member, the same limits and checks
(the owner, 7 Dec 2026: "that should also work on our rules which are set over others"). The switch only decides who writes:
- "claude", "openai", "perplexity": every answer by that engine (its model chosen in the Console from the price lists below).
- "split": each member kept on one engine by a stable hash of their id against the shares (for example 40 / 30 / 30), so one member's answers read
  alike while the team compares the engines on real questions (their thumbs up and down carry the engine). "both" (Claude and ChatGPT by
  openai_share) is the older form of the same and still reads.
- "route": the engine by the kind of question (ask/routing.py's types: news, economy, a company's financials ...), with a default for the rest,
  so each engine answers what it does best.
- fallback: when the chosen engine fails before any word reached the member (an outage, a refused key, a timeout), the next engine in the
  fallback order answers, if its key is set ("Answering another way").
- budgets: a daily cap in US dollars per engine (India time). An engine at its cap is skipped until midnight, as if its key were not set. When
  every engine with a key is at its cap (`capped`), members' answers come from FinLit's own data without a model (the ladder's data rung, and
  the composer where it is on) until midnight: the cap is hard (docs/finlit-ai/ANSWER-PIPELINE.md section 4, 25 Dec 2026), and members are
  still never left without an answer. choose() itself still names an engine then, for an administrator's own check.

An engine whose key is not set is never chosen. Asking several engines every question and merging the answers was left out on purpose: several
times the cost, the slowest engine's wait, and no streaming (docs/ASK-AI.md, "Three engines"); the Answer check compares them on the same
questions instead. The switch is read at most once a minute; administrators may ask one engine on purpose (the Answer check does)."""
from __future__ import annotations

from ..lazymod import lazy

import asyncio
import copy
import csv
import hashlib
import io
import json
import logging
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Literal, Optional, Tuple

anthropic = lazy("anthropic")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)
openai = lazy("openai")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)
from .. import jsonx
from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..auth.routes import NO_STORE, Ctx, admin_ctx, ip_of
from ..auth.service import audit
from . import meter as meter_mod         # the daily cap, request by request (26 Dec 2026)
from . import openai_engine
from . import perplexity_engine
from . import routing
from . import service

log = logging.getLogger("finlit.ask.engine")
admin = APIRouter(prefix="/api/admin/ask-engine")

Engine = Literal["claude", "openai", "perplexity"]
ENGINES: Tuple[str, ...] = ("claude", "openai", "perplexity")
NAMES = {"claude": "Claude", "openai": "ChatGPT", "perplexity": "Perplexity"}
KEY_NAMES = {"claude": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "perplexity": "PERPLEXITY_API_KEY"}
MODES = ("claude", "openai", "perplexity", "both", "split", "route")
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
# Perplexity's (ask/perplexity_engine.py): estimates only; the cost kept for a Perplexity answer is the one Perplexity reports.
PERPLEXITY_MODELS: Dict[str, Tuple[float, float, float]] = dict(perplexity_engine.MODELS)
# Long prompts (each provider's price page, checked 26 Dec 2026): a request whose whole input (cached prefix included) passes the threshold is
# priced at these rates instead, for all its tokens. Perplexity reports its own cost, so it needs none.
LONG_PROMPT: Dict[str, Tuple[int, Tuple[float, float, float]]] = {
    "claude-haiku-5-5": (100_000, (0.50, 0.05, 2.50)),
    "gpt-6-luna": (272_000, (0.20, 0.02, 0.75)),
    "gpt-5.6-luna": (272_000, (0.40, 0.04, 1.80)),
    "gpt-6.1-terra": (272_000, (2.00, 0.10, 7.50)),
    "gpt-6.2-sol": (272_000, (4.00, 0.20, 15.00)),
}
# A rate the provider states only until a date: after it (India time) the model gives "no_price" until the table is checked again.
PRICE_UNTIL: Dict[str, date] = {"google/gemini-3.8-flash": date(2026, 12, 31)}
WEB_SEARCH_PRICE = 10.0 / 1000          # $ per search on Claude and ChatGPT
WEB_PRICES = {"claude": WEB_SEARCH_PRICE, "openai": WEB_SEARCH_PRICE, "perplexity": perplexity_engine.WEB_SEARCH_PRICE}
ROUTE_TYPES: Tuple[str, ...] = tuple(routing.TYPES)
DEFAULT_SHARES = {"claude": 50, "openai": 50, "perplexity": 0}
DEFAULT = {"mode": "claude", "share": 50, "fallback": True, "openaiModel": "", "claudeSelected": "", "perplexityModel": "",
           "shares": dict(DEFAULT_SHARES), "routes": {}, "order": list(ENGINES), "budgets": {}}
SAVED = ("mode", "share", "fallback", "openaiModel", "claudeSelected", "perplexityModel", "shares", "routes", "order", "budgets")
_cfg: Dict[str, Any] = {"value": dict(DEFAULT), "at": 0.0}
_spent: Dict[str, Any] = {"value": {}, "at": 0.0, "day": ""}
_openai_clients: Dict[str, openai.AsyncOpenAI] = {}


def _json(v: Any, default: Any) -> Any:
    if isinstance(v, (str, bytes)):
        try:
            v = json.loads(v)
        except ValueError:
            return default
    return v if isinstance(v, type(default)) else default


def clean_shares(v: Any) -> Dict[str, int]:
    d = _json(v, {})
    out = {e: max(0, min(100, int(d.get(e, 0) or 0))) for e in ENGINES if isinstance(d.get(e, 0), (int, float)) and not isinstance(d.get(e, 0), bool)}
    return {e: out.get(e, 0) for e in ENGINES} if sum(out.values()) else dict(DEFAULT_SHARES)


def clean_routes(v: Any) -> Dict[str, str]:
    d = _json(v, {})
    return {k: str(e) for k, e in d.items() if (k in ROUTE_TYPES or k == "default") and e in ENGINES}


def clean_order(v: Any) -> List[str]:
    seen: List[str] = []
    for e in (v or []):
        if e in ENGINES and e not in seen:
            seen.append(e)
    return seen + [e for e in ENGINES if e not in seen]


TOTAL = "total"     # budgets["total"]: one daily cap for every engine together (the coordinator, 26 Dec 2026)


def daily_total(cfg: Dict[str, Any]) -> float:
    """The day's cap for all engines together: budgets["total"] when set, else the sum of the engines' own budgets (0: none set)."""
    b = clean_budgets(cfg.get("budgets"))
    return b.get(TOTAL) or round(sum(v for e, v in b.items() if e in ENGINES), 2)


def clean_budgets(v: Any) -> Dict[str, float]:
    d = _json(v, {})
    out: Dict[str, float] = {}
    for e, x in d.items():
        if (e in ENGINES or e == TOTAL) and isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0:
            out[e] = round(min(float(x), 10000.0), 2)
    return out


def _one_line(text: str, limit: int = 200) -> str:
    """A provider's words for the log: one line, no control characters, at most `limit` characters (no log line can be forged from them)."""
    return "".join(ch if ch.isprintable() else " " for ch in text)[:limit]


def reset() -> None:
    _cfg["at"] = 0.0


async def setting(pool) -> Dict[str, Any]:
    """The switch, read at most once a minute. A switch that cannot be read is Claude only."""
    if time.monotonic() - _cfg["at"] < 60:
        return copy.deepcopy(_cfg["value"])
    value = copy.deepcopy(DEFAULT)
    try:
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT mode, openai_share, fallback, openai_model, claude_model, perplexity_model, shares, routes, fallback_order, budgets, "
                                    "updated_by, updated_at FROM ask_engine WHERE id = 1")
        if r:
            value = {"mode": r["mode"] if r["mode"] in MODES else "claude", "share": int(r["openai_share"]), "fallback": bool(r["fallback"]),
                     "openaiModel": r["openai_model"] or "", "claudeSelected": r["claude_model"] or "", "perplexityModel": r["perplexity_model"] or "",
                     "shares": clean_shares(r["shares"]), "routes": clean_routes(r["routes"]), "order": clean_order(r["fallback_order"]),
                     "budgets": clean_budgets(r["budgets"]), "updatedBy": r["updated_by"],
                     "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None}
    except Exception:
        log.warning("ask engine: the switch could not be read; Claude only", exc_info=True)
    _cfg.update(value=value, at=time.monotonic())
    return copy.deepcopy(value)


def keys(st) -> Dict[str, bool]:
    return {"claude": bool(st.anthropic_api_key), "openai": bool(getattr(st, "openai_api_key", "")),
            "perplexity": bool(getattr(st, "perplexity_api_key", ""))}


def openai_model(st, cfg: Dict[str, Any]) -> str:
    m = cfg.get("openaiModel") or ""
    return m if m in OPENAI_MODELS else (getattr(st, "ask_openai_model", "") or "gpt-6-luna")


def claude_model(st, cfg: Dict[str, Any]) -> str:
    """The Claude model that answers: the Console's choice from the price list, else the server's ASK_MODEL (the founder, 5 Dec 2026: "upgrade
    it to Sonnet")."""
    m = cfg.get("claudeSelected") or ""
    return m if m in CLAUDE_MODELS else st.ask_model


def perplexity_model(st, cfg: Dict[str, Any]) -> str:
    return perplexity_engine.model_of(st, cfg)


async def claude_model_now(request: Request) -> str:
    """claude_model() for code outside the answer path (the call summaries): the server's model whenever the switch cannot be read."""
    st = request.app.state.settings
    try:
        return claude_model(st, await setting(request.app.state.store.pool))
    except Exception:
        return st.ask_model


def model_of(engine: str, st, cfg: Dict[str, Any]) -> str:
    if engine == "openai":
        return openai_model(st, cfg)
    if engine == "perplexity":
        return perplexity_model(st, cfg)
    return claude_model(st, cfg)


def bucket(user_id: str) -> int:
    """0 to 99, the same for a member every time (not random per question)."""
    return int(hashlib.sha256(f"ask-engine:{user_id}".encode()).hexdigest()[:8], 16) % 100


def wanted(cfg: Dict[str, Any], user_id: str, qtypes: Optional[List[str]] = None) -> str:
    """The engine the switch asks for, before keys and budgets are looked at."""
    mode = cfg.get("mode")
    if mode in ENGINES:
        return str(mode)
    if mode == "both":
        return "openai" if bucket(str(user_id)) < int(cfg.get("share", 50)) else "claude"
    if mode == "split":
        shares = clean_shares(cfg.get("shares"))
        total, b, edge = sum(shares.values()) or 100, bucket(str(user_id)), 0.0
        for e in ENGINES:
            edge += shares[e] * 100 / total
            if b < edge:
                return e
        return "claude"
    if mode == "route":
        routes = clean_routes(cfg.get("routes"))
        for t in qtypes or []:
            if t in routes:
                return routes[t]
        return routes.get("default", "claude")
    return "claude"


# The daily cap fails closed (the coordinator, 24 Dec 2026: the cap is the owner's promise, $2 a day). An engine writes nothing when:
#   1. its budget is 0 or not set ("no_budget": every engine is paid, so the switch alone never spends without a cap);
#   2. today's spend cannot be read ("spend_unknown": Redis down, or a counter missing), where it used to count as "under the cap";
#   3. its spend, with the answers already running (reserve() below) and one more answer's worst cost, would pass the budget ("budget").
# In each case FinLit's own data answers, as at the budget before. Each engine has its own budget, and every engine together has one daily
# total (budgets["total"], else the sum of the engines' budgets): an answer starts only under both, so the day's spend across engines never
# passes the total by more than one answer's excess over its reservation.
CAP_REASONS = ("no_budget", "no_price", "spend_unknown", "budget")


class Capped(Exception):
    """No engine may start an answer under the daily cap (reason: one of CAP_REASONS); FinLit's own data answers (ask/ladder.reason_of)."""
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason_code = reason


def blocked(cfg: Dict[str, Any], engine: str, spent: Optional[Dict[str, float]], reserved: float = 0.0, one: float = 0.0) -> Optional[str]:
    """Why `engine` may not start an answer now (one of CAP_REASONS), or None. `spent` is today's spend per engine (None: unreadable);
    `reserved` what the answers already running may still cost; `one` this answer's worst cost (reserve_usd)."""
    cap = clean_budgets(cfg.get("budgets")).get(engine)
    if not cap:
        return "no_budget"
    if spent is None or engine not in spent:
        return "spend_unknown"
    if float(spent[engine]) + reserved + one >= cap:
        return "budget"
    if any(e not in spent for e in ENGINES):
        return "spend_unknown"
    return "budget" if sum(float(spent[e]) for e in ENGINES) + reserved + one >= daily_total(cfg) else None


def over_budget(cfg: Dict[str, Any], engine: str, spent: Optional[Dict[str, float]]) -> bool:
    return blocked(cfg, engine, spent) is not None


def cap_reason(st, cfg: Dict[str, Any], spent: Optional[Dict[str, float]]) -> Optional[str]:
    """None when an engine with a key may answer; else why none may (the one the owner can act on first: a budget to set, then a spend that
    cannot be read, then the budget reached). No key at all is the no-key rung, not this one (None)."""
    have = [e for e, on in keys(st).items() if on]
    why = [blocked(cfg, e, spent) for e in have]
    if not have or None in why:
        return None
    return next(r for r in CAP_REASONS if r in why)


def capped(st, cfg: Dict[str, Any], spent: Optional[Dict[str, float]]) -> bool:
    """True when no engine with a key may start an answer (cap_reason): FinLit's own data answers instead (ask/api.py) until the owner sets a
    budget, the spend can be read again, or midnight (India time) for a budget reached."""
    return cap_reason(st, cfg, spent) is not None


# Answers already running count against the budget (the coordinator: one long answer, or several at once, must not overshoot by much). Since
# 26 Dec 2026 request by request (ask/meter.py, Meter below): before each request the attempt's reservation in Redis (both server workers see
# it) is topped up to its cost so far plus that request's worst (request_usd), atomically against the budget and the total, and held until
# ask/api.py's record() has written the cost. reserve_usd() is a whole answer's worst at every round, for the docs' table and its test only.
RESERVE_INPUT = 40_000          # new input tokens per round (question, note, tool results; the prefix is cached)
RESERVE_PREFIX = 21_000         # the cached prefix (instructions and tools, measured 24 Dec 2026: about 20,600 tokens), written once
RESERVE_TTL = 300               # seconds a reservation lives if a worker dies before giving it back (an answer ends within 80 s + writing)


def reserve_usd(model: str, rounds: int, max_tokens: int) -> float:
    p, _ = prices_of(model)
    turns = max(1, int(rounds)) + 1
    return round((turns * RESERVE_INPUT * p[0] + RESERVE_PREFIX * p[0] * 1.25 + turns * int(max_tokens) * p[2]) / 1e6
                 + 2 * WEB_PRICES[engine_of_model(model)], 6)


# The day's spend survives Redis (the coordinator, 26 Dec 2026): on the server Redis keeps nothing on disk and evicts the least used keys, and a
# deploy can restart it, so ask:usage:<day>:<engine> can vanish mid-day and read as $0. The durable record is ask_cost_log in Postgres (every
# answer's row, and a row for every attempt thrown away). Each engine's counter carries a "seeded" field, set only when it has been raised to
# at least the day's sum in ask_cost_log; it vanishes with the counter. Every check (spent_today, headroom, reserve) needs all three marks,
# and seed() sets them once, atomically, raising each counter to the larger of the two. Neither readable: "spend_unknown", nothing starts.
SEED_FIELD = "seeded"
USAGE_TTL = 120 * 86400
_SEED_LUA = """
for i = 1, #KEYS do
  local cur = tonumber(redis.call('hget', KEYS[i], 'spent_micro') or '0')
  local pg = tonumber(ARGV[i])
  if pg > cur then redis.call('hset', KEYS[i], 'spent_micro', pg) end
  redis.call('hset', KEYS[i], 'seeded', 1)
  redis.call('expire', KEYS[i], tonumber(ARGV[#KEYS + 1]))
end
return 1
"""
_RELEASE_LUA = """
for i = 1, #KEYS do
  local v = redis.call('decrby', KEYS[i], tonumber(ARGV[1]))
  if v <= 0 then redis.call('del', KEYS[i]) end
end
return 1
"""


def _usage_keys(day: str) -> List[str]:
    return [f"ask:usage:{day}:{e}" for e in ENGINES]


async def logged_today(pool) -> Dict[str, int]:
    """Today's spend per engine in millionths of a dollar from ask_cost_log (the durable record). Raises when Postgres cannot be read."""
    day = today_ist()
    out = {e: 0 for e in ENGINES}
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT engine, COALESCE(sum(cost_usd), 0) AS usd FROM ask_cost_log WHERE day = $1 GROUP BY engine",
                                date.fromisoformat(day))
    for r in rows:
        if r["engine"] in out:
            out[r["engine"]] = int(round(float(r["usd"]) * 1e6))
    return out


async def seed(redis, pool) -> bool:
    """True when every engine's counter for today is marked as holding at least the day's sum in ask_cost_log (seeding it now if a mark is
    missing: after a Redis restart or an eviction). False when that cannot be made sure: the cap then fails closed."""
    ks = _usage_keys(today_ist())
    try:
        async with redis.pipeline(transaction=False) as p:
            for k in ks:
                p.hget(k, SEED_FIELD)
            marks = await p.execute()
    except Exception:
        log.warning("ask engine: today's spend could not be read, so no outside answer starts", exc_info=True)
        return False
    if all(marks):
        return True
    if pool is None:
        return False
    try:
        logged = await logged_today(pool)
    except Exception:
        log.warning("ask engine: today's spend is not in Redis and ask_cost_log could not be read, so no outside answer starts", exc_info=True)
        return False
    try:
        await redis.eval(_SEED_LUA, len(ks), *ks, *[logged[e] for e in ENGINES], USAGE_TTL)
    except Exception:
        log.warning("ask engine: today's spend could not be restored in Redis, so no outside answer starts", exc_info=True)
        return False
    log.info("ask engine: today's spend restored from ask_cost_log (%s)", {e: logged[e] / 1e6 for e in ENGINES})
    return True


async def reserve(redis, cfg: Dict[str, Any], engine: str, usd: float) -> Tuple[Optional[str], Optional[Tuple[str, str]]]:
    """(why not, reservation keys): reserves `usd` for one attempt by `engine`, against its own budget and the daily total of every engine,
    or says why it may not start (CAP_REASONS). Atomic across workers: the reservation is added first and the check made on totals that
    include it, so two answers starting together cannot both slip under a budget. Any Redis failure: "spend_unknown" (nothing starts)."""
    cap = clean_budgets(cfg.get("budgets")).get(engine)
    if not cap:
        return "no_budget", None
    day, micro = today_ist(), int(round(usd * 1e6))
    keys_ = (f"ask:reserved:{day}:{engine}", f"ask:reserved:{day}:{TOTAL}")
    try:
        async with redis.pipeline(transaction=True) as p:
            for k in keys_:
                p.incrby(k, micro)
                p.expire(k, RESERVE_TTL)
            for e in ENGINES:
                p.hmget(f"ask:usage:{day}:{e}", "spent_micro", SEED_FIELD)
            got = await p.execute()
    except Exception:
        log.warning("ask engine: the budget could not be checked, so no outside answer starts", exc_info=True)
        return "spend_unknown", None
    held, held_all = int(got[0]), int(got[2])
    if not all(m for _, m in got[4:]):           # a counter vanished since the check (a Redis restart): its spend is not known
        await release(redis, keys_, micro)
        return "spend_unknown", None
    spent = {e: int(v or 0) for e, (v, _) in zip(ENGINES, got[4:])}
    if spent[engine] + held > int(round(cap * 1e6)) or sum(spent.values()) + held_all > int(round(daily_total(cfg) * 1e6)):
        await release(redis, keys_, micro)
        return "budget", None
    return None, keys_


TOKEN_CHARS = 3                 # ASCII characters per token for the estimate (English: about 4; 3 errs high); any other character: one token
_CLOSERS: set = set()           # the settle-and-release tasks of attempts cut off (kept here so they finish even after the request is gone)


def request_usd(model: str, input_tokens: int, max_tokens: int) -> float:
    """The worst one request can cost: its input as sent, the cached prefix as if written again, its whole output room, two web searches."""
    p = long_prices(model, int(input_tokens) + RESERVE_PREFIX)
    return round((int(input_tokens) * p[0] + RESERVE_PREFIX * p[0] * 1.25 + int(max_tokens) * p[2]) / 1e6 + 2 * WEB_PRICES[engine_of_model(model)], 6)


class Meter:
    """One attempt's reservation, topped up before each request (ask/meter.py). held >= what the attempt has cost so far + the worst of the
    request about to be sent; given back (or kept in `holds` until record()) when the attempt ends."""

    def __init__(self, redis, cfg: Dict[str, Any], engine: str, model: str):
        self.redis, self.cfg, self.engine, self.model = redis, cfg, engine, model
        self.keys: Optional[Tuple[str, ...]] = None
        self.held = 0           # millionths of a dollar reserved
        self.cost = 0           # millionths of a dollar spent so far (all its finished requests)
        self.requests = 0
        self.flight: Optional[Tuple[int, int, bool]] = None   # the request sent and not finished: (estimated input tokens, output room, thinking)
        self.streamed: List[str] = []   # the answer text that request has streamed so far
        self.searches = 0       # web searches started in that request

    async def before(self, messages: Any, max_tokens: int, extra: Any = None, thinking: bool = False) -> None:
        from .meter import tokens
        _, known = prices_of(self.model)
        if not known:                                   # the cap is only as right as the price table: no price, no outside answer
            log.warning("ask engine: no price is known for %s, so it does not answer", self.model)
            raise Capped("no_price")
        est = tokens(messages)
        worst = int(round(request_usd(self.model, est, max_tokens) * 1e6))
        need = self.cost + worst - self.held
        if need > 0:
            why, keys_ = await reserve(self.redis, self.cfg, self.engine, need / 1e6)
            if why:
                log.warning("ask engine: %s may not send request %d (%s)", NAMES.get(self.engine, self.engine), self.requests + 1, why)
                raise Capped(why)
            self.keys, self.held = keys_, self.held + need
        self.requests += 1
        self.flight, self.streamed, self.searches = (est, int(max_tokens), bool(thinking)), [], 0

    def spent_by(self, usage: Dict[str, Any]) -> None:
        self.cost = int(round(cost(self.model, usage) * 1e6))
        self.flight = None

    def in_flight(self) -> int:
        """What the request sent and not finished has cost, in millionths of a dollar: its estimated input (the prefix as if written again),
        its output (the text it streamed, counted as meter.tokens does; its whole output room when it streamed none or was sent with thinking
        on, since the thinking is not seen) and each web search whose start has appeared. Never above what is reserved for it."""
        if self.flight is None:
            return 0
        from .meter import tokens
        est, room, thinking = self.flight
        out = room if thinking or not self.streamed else min(room, tokens("".join(self.streamed)) + 1)
        p = long_prices(self.model, est + RESERVE_PREFIX)
        raw = int(round(est * p[0] + RESERVE_PREFIX * p[0] * 1.25 + out * p[2] + self.searches * WEB_PRICES[engine_of_model(self.model)] * 1e6))
        return min(raw, max(0, self.held - self.cost))

    def close_later(self, pool, include_flight: bool = True) -> None:
        """For an attempt cut off (the member pressed Stop, a time-out, any error once a request went out): its finished requests and the one
        in flight added to the day's spend (Redis and ask_cost_log), then its reservation given back, in a task of its own, so a second
        cancellation cannot cut the write."""
        lost = self.cost + (self.in_flight() if include_flight else 0)
        held, keys_ = self.held, self.keys
        self.held = 0

        async def run() -> None:
            try:
                if lost:
                    await settle(self.redis, self.engine, lost / 1e6, pool, self.model)
            finally:
                await release(self.redis, keys_, held)
        t = asyncio.get_running_loop().create_task(run())
        _CLOSERS.add(t)
        t.add_done_callback(_CLOSERS.discard)

    async def give_back(self) -> None:
        await release(self.redis, self.keys, self.held)
        self.held = 0


def price_known(model: str) -> bool:
    return prices_of(model)[1]


async def headroom(redis, cfg: Dict[str, Any], engine: str, usd: float) -> Optional[str]:
    """Why `engine` may not start an answer costing up to `usd` now, read fresh (the spend of every engine and the reservations running), or
    None. Reserves nothing: the reservation itself is made when the attempt starts (reserve()). Any Redis failure: "spend_unknown"."""
    day = today_ist()
    try:
        async with redis.pipeline(transaction=False) as p:
            for e in ENGINES:
                p.hmget(f"ask:usage:{day}:{e}", "spent_micro", SEED_FIELD)
            p.get(f"ask:reserved:{day}:{engine}")
            p.get(f"ask:reserved:{day}:{TOTAL}")
            got = await p.execute()
    except Exception:
        log.warning("ask engine: the budget could not be checked, so no outside answer starts", exc_info=True)
        return "spend_unknown"
    if not all(m for _, m in got[:3]):
        return "spend_unknown"
    spent = {e: int(v or 0) / 1e6 for e, (v, _) in zip(ENGINES, got)}
    mine, every = int(got[3] or 0) / 1e6, int(got[4] or 0) / 1e6
    return blocked(cfg, engine, spent, reserved=mine, one=usd) or ("budget" if sum(spent.values()) + every + usd >= daily_total(cfg) else None)


async def settle(redis, engine: str, usd: float, pool=None, model: str = "") -> None:
    """Adds the cost of an attempt no member's answer row records (thrown away, or an answer not kept) to the engine's spend for the day: in
    Redis (the budget reads it) and as a row of ask_cost_log (kind "extra"), so it survives Redis too."""
    if usd <= 0 or engine not in ENGINES:
        return
    try:
        await redis.hincrby(f"ask:usage:{today_ist()}:{engine}", "spent_micro", int(round(usd * 1e6)))
    except Exception:   # nosec B110 - the next reserve() fails closed if Redis is down
        log.warning("ask engine: a thrown-away attempt's cost could not be added to today's spend")
    if pool is not None:
        try:
            async with pool.acquire() as conn:
                await conn.execute("INSERT INTO ask_cost_log (day, engine, model, kind, cost_usd, exact, stop) VALUES ($1, $2, $3, 'extra', $4, false, 'extra')",
                                   date.fromisoformat(today_ist()), engine, model[:80], round(usd, 6))
        except Exception:   # nosec B110 - Redis holds it for the day; only a Redis restart could then lose it
            log.warning("ask engine: a thrown-away attempt's cost could not be written to ask_cost_log", exc_info=True)


async def release_holds(redis, holds: Optional[List[Tuple[Any, ...]]], pool=None, unrecorded: bool = False) -> None:
    """Gives back the reservations an answer kept until its cost was recorded (ask/api.py, after record()). `unrecorded`: record() did not
    write it (the member left, a test question, an answer not shown): each attempt's cost is added to the day's spend first, as "extra"."""
    while holds:
        h = holds.pop()
        keys_, micro = h[0], h[1]
        try:
            if unrecorded and len(h) >= 5 and h[2]:
                await settle(redis, h[3], h[2] / 1e6, pool, h[4])
        finally:
            await release(redis, keys_, micro)


async def release(redis, keys_: Optional[Tuple[str, ...]], micro: int) -> None:
    """Gives a reservation back. Never below 0: a reservation that already expired (RESERVE_TTL) is not taken off the others'."""
    if not keys_ or redis is None:
        return
    try:
        await redis.eval(_RELEASE_LUA, len(keys_), *keys_, int(micro))
    except Exception:   # nosec B110 - the reservation expires on its own (RESERVE_TTL)
        log.warning("ask engine: a budget reservation could not be given back (it expires in %ss)", RESERVE_TTL)


def usable(st, cfg: Dict[str, Any], spent: Optional[Dict[str, float]] = None) -> List[str]:
    """The engines that may answer now, in the fallback order: their key set and under their daily budget."""
    have = keys(st)
    return [e for e in clean_order(cfg.get("order")) if have.get(e) and not over_budget(cfg, e, spent)]


def choose(st, cfg: Dict[str, Any], user_id: str, override: Optional[str] = None, qtypes: Optional[List[str]] = None,
           spent: Optional[Dict[str, float]] = None) -> Optional[str]:
    """The engine for this answer: the administrator's own choice (override, budgets aside), else the switch; never an engine without its
    key; one at its daily budget only when every engine is; None when no engine has a key."""
    have = keys(st)
    order = clean_order(cfg.get("order"))
    if override in ENGINES:
        if have.get(override):
            return override
        return next((e for e in order if have.get(e)), None)
    want = wanted(cfg, user_id, qtypes)
    ok = usable(st, cfg, spent)
    if want in ok:
        return want
    if ok:
        return ok[0]
    return want if have.get(want) else next((e for e in order if have.get(e)), None)


def openai_client(key: str) -> openai.AsyncOpenAI:
    c = _openai_clients.get(key)
    if c is None:
        c = _openai_clients[key] = openai.AsyncOpenAI(api_key=key, max_retries=1, timeout=35.0)
    return c


async def _run_one(engine: str, st, cfg: Dict[str, Any], gw, messages: List[Dict[str, Any]], emit, prefetched, effort: str,
                   claude_client, budget: Optional["service.Budget"] = None, max_tokens: Optional[int] = None) -> Dict[str, Any]:
    room = max_tokens or st.ask_max_tokens          # the answering level's room (ask/depth.py), else the server's ASK_MAX_TOKENS
    if engine == "openai":
        return await openai_engine.answer(openai_client(st.openai_api_key), openai_model(st, cfg), gw, messages, emit, prefetched,
                                          max_tokens=room, effort=effort, budget=budget)
    if engine == "perplexity":
        return await perplexity_engine.answer(perplexity_engine.client(st.perplexity_api_key), perplexity_model(st, cfg), gw, messages, emit, prefetched,
                                              max_tokens=room, effort=effort, budget=budget)
    return await service.answer(claude_client(st.anthropic_api_key), claude_model(st, cfg), gw, messages, emit, prefetched, max_tokens=room,
                                effort=effort, budget=budget)


def provider_errors() -> Tuple[type, ...]:
    """Both providers' error classes; a function, so naming them does not load the SDKs at import (finlit/lazymod.py)."""
    return (anthropic.APIError, openai.APIError)


STANDIN_BY = 50.0    # task #771: a stand-in engine (or a retry) starts only while the answer has used less than this; later the no-model rung answers


def no_answer(result: Dict[str, Any]) -> Optional[str]:
    """Task #771: why a finished result is no answer for the member (the ladder's reason code), or None when it has text. Task #866: a reply
    that is only a working note, a plan or a timeout message ("SBI's presentation search timed out") is no answer either ("working_note")."""
    from . import notes
    text = (result.get("text") or "").strip()
    if text:
        return "working_note" if notes.only_note(text) else None
    stop = result.get("stop")
    return "declined" if stop == "refusal" else "slow" if stop == "deadline" else "empty"


async def answer(engine: str, st, cfg: Dict[str, Any], gw, messages: List[Dict[str, Any]], emit, prefetched: Optional[List[Any]], effort: str,
                 claude_client, allow_fallback: bool = True, budget: Optional["service.Budget"] = None,
                 spent: Optional[Dict[str, float]] = None, max_tokens: Optional[int] = None, on_failure=None, redis=None, pool=None,
                 holds: Optional[List[Tuple[Any, ...]]] = None) -> Dict[str, Any]:
    """One answer by `engine`, with the next engine of the fallback order standing in when the switch allows it (each stand-in tried once, in
    turn). Returns service.answer's result plus "engine" and "model" (and "fellBack", the engine that failed first); when every engine failed,
    the last provider error reaches the caller, or the last result with no text (the caller's no-model rungs answer then, ask/ladder.py).
    `messages` ends as the engine that answered left it (its tool rounds, in Claude's shape, for the question memory).

    Task #771 (FinLit AI B7, never a dead end): a stand-in also answers after a refusal with no text, an empty answer, a deadline with no text,
    and a failure after the first words (the half answer is cleared with "replace" and the stand-in writes it whole: never a half answer with an
    error under it). With no stand-in, a passing fault (busy, connection, timeout, 5xx) is asked once more on the same engine after a short
    pause. Nothing new starts after STANDIN_BY seconds. `on_failure(engine, reason, exc)` hears each failure (counted, a refused key alerted).

    The daily cap: with `redis` (ask/api.py always passes it), every attempt, a stand-in's too, runs with a Meter (ask/meter.py) that reserves
    before each request; a request the cap refuses is not sent, the attempt is a failure with the cap's reason (its finished requests added to
    the spend), and the next engine is tried. An attempt whose result is thrown away still cost
    money: its cost is added to that engine's spend for the day (the answer that is kept is recorded by ask/api.py's record()). With `holds`, the
    reservation of the attempt whose result is returned is kept there, not given back, until ask/api.py has recorded its cost (so between the
    end of an answer and its record nothing slips under the cap)."""
    from . import ladder
    started = time.monotonic()
    wrote = False

    async def watched(event: str, data: Dict[str, Any]) -> None:
        nonlocal wrote
        if event == "text" and data.get("text"):
            wrote = True
            mm = meter_mod.METER.get()
            if mm is not None:
                mm.streamed.append(str(data.get("text")))
        elif event == "replace":
            wrote = bool(data.get("text"))
        await emit(event, data)

    queue: List[str] = [engine]
    stand_ins: Optional[List[str]] = None
    retried = False
    first_failed: Optional[str] = None
    last_exc: Optional[BaseException] = None
    last_result: Optional[Dict[str, Any]] = None
    while queue:
        now = queue.pop(0)
        if wrote:                          # the failed engine's words are on the member's screen: cleared, the next one writes it whole
            await emit("replace", {"text": ""})
            wrote = False
        trial = copy.deepcopy(messages)
        late = time.monotonic() - started > 20
        this = service.normal() if late and now != engine else budget
        m = Meter(redis, cfg, now, model_of(now, st, cfg)) if redis is not None else None
        token = meter_mod.METER.set(m)
        try:
            result = await _run_one(now, st, cfg, gw, trial, watched, prefetched, effort, claude_client, this, max_tokens)
        except Capped as e:                          # the cap refused a request (the first: nothing was sent): the next engine is tried
            meter_mod.METER.reset(token)
            assert m is not None  # nosec B101 - Capped comes only from a meter
            if m.cost:                               # earlier requests of this attempt were paid for
                await settle(redis, now, m.cost / 1e6, pool, m.model)
            await m.give_back()
            why, last_exc, last_result = e.reason_code, e, None
            if not allow_fallback:
                raise
        except provider_errors() as e:
            meter_mod.METER.reset(token)
            if m is not None:
                # the coordinator's decision (26 Dec 2026): count what is known. The finished requests' real cost; the request the error cut
                # only when words had come (it was paid for); an error in the first request adds nothing, so an outage cannot stop answers
                lost = m.cost + (m.in_flight() if wrote else 0)
                if lost:
                    await settle(redis, now, lost / 1e6, pool, m.model)
                await m.give_back()
            why, last_exc, last_result = ("after_words" if wrote else ladder.reason_of(e)), e, None
            if not allow_fallback:
                raise
        except BaseException:
            meter_mod.METER.reset(token)
            if m is not None:              # cancelled (the member pressed Stop) or any other error once a request went out: counted, then given back
                m.close_later(pool)
            raise
        else:
            meter_mod.METER.reset(token)
            why = no_answer(result)
            if m is not None and m.held and holds is not None and (why is None or not allow_fallback):
                holds.append((m.keys, m.held, m.cost, m.engine, m.model))   # given back once its cost is recorded (else added as "extra")
            elif m is not None:
                await m.give_back()
            if why is None:
                messages[:] = trial
                out = {**result, "engine": now, "model": model_of(now, st, cfg)}
                if first_failed:
                    out["fellBack"] = first_failed
                return out
            if m is not None and allow_fallback:     # thrown away below (a stand-in or the data rung answers), but paid for
                await settle(redis, now, cost(m.model, result.get("usage") or {}), pool, m.model)
            last_exc, last_result = None, {**result, "engine": now, "model": model_of(now, st, cfg)}
            if not allow_fallback:
                messages[:] = trial
                return last_result
        first_failed = first_failed or now
        if on_failure is not None:
            try:
                await on_failure(now, why, last_exc)
            except Exception:   # nosec B110 - hearing a failure never changes the answer
                pass
        if stand_ins is None:
            stand_ins = [x for x in usable(st, cfg, spent) if x != engine] if cfg.get("fallback", True) else []
            queue += stand_ins
            if not stand_ins and why in ladder.TRANSIENT and not retried:
                retried = True
                queue.append(now)
        if queue and time.monotonic() - started > STANDIN_BY:
            log.warning("ask engine: %s failed (%s) after %ss; no time for another engine, FinLit's own data answers", NAMES.get(now, now), why,
                        int(time.monotonic() - started))
            break
        if queue:
            nxt = queue[0]
            log.warning("ask engine: %s failed (%s%s); %s", NAMES.get(now, "an engine"), why,
                        f": {_one_line(str(getattr(last_exc, 'message', last_exc)))}" if last_exc is not None else "",
                        "asking it once more" if nxt == now else f"{NAMES.get(nxt, 'another engine')} answers instead")
            await emit("status", {"text": "Answering another way"})
            if nxt == now:
                await asyncio.sleep(ladder.RETRY_PAUSE)
    if wrote:
        await emit("replace", {"text": ""})
    if last_exc is not None:
        raise last_exc
    assert last_result is not None  # nosec B101 - set whenever no exception was kept
    if first_failed and last_result.get("engine") != first_failed:
        last_result["fellBack"] = first_failed
    return last_result


def prices_of(model: str) -> Tuple[Tuple[float, float, float], bool]:
    """(input, cached input, output) $ per million tokens for a model, and whether it was listed (an unknown model: Haiku's prices)."""
    p = OPENAI_MODELS.get(model) or CLAUDE_MODELS.get(model) or PERPLEXITY_MODELS.get(model)
    until = PRICE_UNTIL.get(model)
    if p and until is not None and date.fromisoformat(today_ist()) > until:
        return p, False                                 # the stated rate has run out: unknown until the table is checked again
    return (p, True) if p else (CLAUDE_MODELS["claude-haiku-5-5"], False)


def long_prices(model: str, whole_input: int) -> Tuple[float, float, float]:
    """The model's rates for one request whose whole input (cached prefix included) is `whole_input` tokens."""
    lp = LONG_PROMPT.get(model)
    return lp[1] if lp and int(whole_input) > lp[0] else prices_of(model)[0]


def engine_of_model(model: str) -> str:
    return "openai" if model in OPENAI_MODELS else "perplexity" if model in PERPLEXITY_MODELS else "claude"


def exact(usage: Dict[str, Any]) -> bool:
    """The provider reported the price itself (Perplexity does): no estimate."""
    return int(usage.get("cost_micro", 0) or 0) > 0


def cost(model: str, usage: Dict[str, Any]) -> float:
    """US dollars for one engine's usage: the provider's own price when it reports one, else from the price tables above (an unknown model:
    Haiku's prices, said as an estimate in the Console)."""
    if exact(usage):
        return round(int(usage["cost_micro"]) / 1e6, 6)
    p, _ = prices_of(model)
    claude = model in CLAUDE_MODELS or engine_of_model(model) == "claude"
    write = p[0] * 1.25 if claude else 0.0
    usd = (int(usage.get("input", 0)) * p[0] + int(usage.get("cache_read", 0)) * p[1] + int(usage.get("cache_write", 0)) * write
           + int(usage.get("output", 0)) * p[2])
    lp = LONG_PROMPT.get(model)
    if lp:                                              # the requests past the long-prompt threshold (meter.long_round): the difference
        q = lp[1]
        usd += (int(usage.get("long_input", 0)) * (q[0] - p[0]) + int(usage.get("long_cache_read", 0)) * (q[1] - p[1])
                + int(usage.get("long_cache_write", 0)) * ((q[0] * 1.25 if claude else 0.0) - write) + int(usage.get("long_output", 0)) * (q[2] - p[2]))
    return round(usd / 1e6 + int(usage.get("web_searches", 0)) * WEB_PRICES[engine_of_model(model)], 6)


def today_ist() -> str:
    from .service import IST
    return datetime.now(IST).date().isoformat()


async def spent_today(redis, pool=None) -> Optional[Dict[str, float]]:
    """Today's spend per engine in US dollars (India time), from the daily counters ask/api.py's record() keeps; read at most every 30 seconds
    (the hard check is reserve(), read fresh for every attempt). Unreadable: None, and nothing outside starts (the cap fails closed; it used
    to count as 0)."""
    day = today_ist()
    if _spent["day"] == day and time.monotonic() - _spent["at"] < 30:
        return dict(_spent["value"])
    out: Dict[str, float] = {}
    if pool is not None and not await seed(redis, pool):
        return None
    try:
        for e in ENGINES:
            v, mark = await redis.hmget(f"ask:usage:{day}:{e}", "spent_micro", SEED_FIELD)
            if not mark:                 # not seeded from ask_cost_log: the counter may have lost the day's spend
                log.warning("ask engine: today's spend for %s is not known (the counter was not restored), so no outside answer starts", e)
                return None
            out[e] = int(v or 0) / 1e6
    except Exception:
        log.warning("ask engine: today's spend could not be read, so no outside answer starts", exc_info=True)
        return None
    _spent.update(value=out, at=time.monotonic(), day=day)
    return dict(out)


# ---------------------------------------------------------------------------------------------------- the switch (administrators)
class EngineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["claude", "openai", "perplexity", "both", "split", "route"]
    share: int = Field(default=50, ge=0, le=100)
    fallback: bool = True
    openaiModel: str = Field(default="", max_length=40)
    claudeSelected: str = Field(default="", max_length=40)
    perplexityModel: str = Field(default="", max_length=60)
    shares: Dict[str, int] = Field(default_factory=lambda: dict(DEFAULT_SHARES))
    routes: Dict[str, str] = Field(default_factory=dict)
    order: List[str] = Field(default_factory=lambda: list(ENGINES), max_length=3)
    budgets: Dict[str, float] = Field(default_factory=dict)


def _reply(body: Any, status: int = 200) -> Response:
    return Response(content=jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=NO_STORE)


def problems(body: EngineIn, have: Dict[str, bool]) -> Optional[Tuple[int, Dict[str, str]]]:
    """Why a switch cannot be saved, as (status, reply), or None. Pure: tested on its own."""
    lists = (("openaiModel", OPENAI_MODELS), ("claudeSelected", CLAUDE_MODELS), ("perplexityModel", PERPLEXITY_MODELS))
    for field_, table in lists:
        v = getattr(body, field_)
        if v and v not in table:
            return 422, {"status": "unknown_model", "detail": f"Choose one of: {', '.join(table)}."}
    if set(body.shares) - set(ENGINES) or any(not 0 <= v <= 100 for v in body.shares.values()):
        return 422, {"status": "bad_shares", "detail": "Shares are given for Claude, ChatGPT and Perplexity, each from 0 to 100."}
    if body.mode == "split" and sum(body.shares.values()) != 100:
        return 422, {"status": "bad_shares", "detail": f"The shares add up to {sum(body.shares.values())}%; they must add up to 100%."}
    bad = [k for k, e in body.routes.items() if (k not in ROUTE_TYPES and k != "default") or e not in ENGINES]
    if bad:
        return 422, {"status": "bad_routes", "detail": f"Unknown question type or engine: {', '.join(bad)}."}
    if any(e not in ENGINES for e in body.order) or len(set(body.order)) != len(body.order):
        return 422, {"status": "bad_order", "detail": "The fallback order lists each engine at most once."}
    if any((e not in ENGINES and e != TOTAL) or not 0 <= v <= 10000 for e, v in body.budgets.items()):
        return 422, {"status": "bad_budget", "detail": "A daily budget is from $0 to $10,000, per engine, plus one total for every engine together; an engine with no budget (or $0) does not answer."}
    if body.mode in ENGINES:
        used = {body.mode}
    elif body.mode == "both":
        used = {"claude", "openai"} if body.share > 0 else {"claude"}
    elif body.mode == "split":
        used = {e for e, v in body.shares.items() if v > 0}
    else:
        used = set(clean_routes(body.routes).values()) | {clean_routes(body.routes).get("default", "claude")}
    missing = sorted(e for e in used if not have.get(e))
    if missing:
        e = missing[0]
        return 409, {"status": f"no_{e}_key", "detail": f"{NAMES[e]} cannot answer yet: {KEY_NAMES[e]} is not set on the server. Add it to "
                     "/opt/finlit/.env.aws and restart the API, then choose it here."}
    return None


async def _today(request: Request) -> Dict[str, Any]:
    """Today's questions, tokens and cost per engine (the daily counters of ask/api.py's record())."""
    day = today_ist()
    out: Dict[str, Any] = {}
    try:
        for eng in ENGINES:
            raw = await request.app.state.store.redis.hgetall(f"ask:usage:{day}:{eng}")
            vals = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (raw or {}).items()}
            models = {k[6:]: v for k, v in vals.items() if k.startswith("model:")}
            usage = {k: v for k, v in vals.items() if not k.startswith("model:") and k != SEED_FIELD}
            m = max(models, key=models.get) if models else None
            spent = usage.get("spent_micro")
            out[eng] = {**usage, "model": m, "cost": round(spent / 1e6, 6) if spent is not None else (cost(m or "", usage) if usage.get("questions") else 0.0)}
    except Exception:
        log.warning("ask engine: today's counters could not be read", exc_info=True)
    return out


async def _state(request: Request) -> Dict[str, Any]:
    st = request.app.state.settings
    cfg = await setting(request.app.state.store.pool)
    today = await _today(request)
    return {**cfg, "keys": keys(st), "names": NAMES, "keyNames": KEY_NAMES, "claudeModel": claude_model(st, cfg), "claudeDefault": st.ask_model,
            "claudeModels": list(CLAUDE_MODELS), "openaiModels": list(OPENAI_MODELS), "openaiDefault": getattr(st, "ask_openai_model", ""),
            "openaiModelInUse": openai_model(st, cfg), "perplexityModels": list(PERPLEXITY_MODELS),
            "perplexityDefault": perplexity_engine.model_of(st, {}), "perplexityModelInUse": perplexity_model(st, cfg),
            "prices": {**{k: list(v) for k, v in CLAUDE_MODELS.items()}, **{k: list(v) for k, v in OPENAI_MODELS.items()},
                       **{k: list(v) for k, v in PERPLEXITY_MODELS.items()}},
            "webPrices": WEB_PRICES, "routeTypes": list(ROUTE_TYPES), "usable": usable(st, cfg, {e: (today.get(e) or {}).get("cost", 0.0) for e in ENGINES}),
            # why each engine with a key may not answer now (the Console says it in words): no_budget, spend_unknown, budget
            "blocked": {e: why for e, on in keys(st).items() if on
                        and (why := blocked(cfg, e, {x: (today.get(x) or {}).get("cost", 0.0) for x in ENGINES} if today is not None else None))},
            "today": today}


@admin.get("")
async def get_engine(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    reset()
    return _reply(await _state(request))


@admin.put("")
async def set_engine(request: Request, body: EngineIn, ctx: Ctx = Depends(admin_ctx)) -> Response:
    st = request.app.state.settings
    bad = problems(body, keys(st))
    if bad:
        return _reply(bad[1], bad[0])
    pool = request.app.state.store.pool
    who = str(getattr(ctx, "email", None) or ctx.user_id)
    before = await setting(pool)
    shares = {e: int(body.shares.get(e, 0)) for e in ENGINES} if sum(body.shares.values()) else dict(DEFAULT_SHARES)
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ask_engine (id, mode, openai_share, fallback, openai_model, claude_model, perplexity_model, shares, routes, "
                           "fallback_order, budgets, updated_by, updated_at) VALUES (1, $1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9, $10::jsonb, $11, now()) "
                           "ON CONFLICT (id) DO UPDATE SET mode = $1, openai_share = $2, fallback = $3, openai_model = $4, claude_model = $5, "
                           "perplexity_model = $6, shares = $7::jsonb, routes = $8::jsonb, fallback_order = $9, budgets = $10::jsonb, updated_by = $11, "
                           "updated_at = now()",
                           body.mode, body.share, body.fallback, body.openaiModel, body.claudeSelected, body.perplexityModel, json.dumps(shares),
                           json.dumps(clean_routes(body.routes)), clean_order(body.order), json.dumps(clean_budgets(body.budgets)), who)
    reset()
    _spent["at"] = 0.0
    after = await setting(pool)
    try:
        await audit(pool, str(ctx.user_id), "ask.engine", "ask_engine", ip_of(request),
                    before={k: before.get(k) for k in SAVED}, after={k: after.get(k) for k in SAVED})
    except Exception:
        log.warning("ask engine: the change could not be written to the audit log", exc_info=True)
    return _reply(await _state(request))


# ---------------------------------------------------------------------------------------------------- the cost table (administrators)
async def log_cost(pool, result: Dict[str, Any], user_id: Optional[str], plan: Optional[str], kind: str, qtypes: Optional[List[str]],
                   seconds: Optional[float], first_seconds: Optional[float] = None) -> None:
    """One row of ask_cost_log for an answer written fresh for a member (ask/api.py's record()). Never breaks an answer. first_seconds (task #761):
    when the answer's first words reached the member, for the FinLit AI scorecard's speed row."""
    try:
        u = result.get("usage") or {}
        model = str(result.get("model") or "")
        eng = result.get("engine") if result.get("engine") in ENGINES else engine_of_model(model)
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO ask_cost_log (day, engine, model, fell_back, kind, qtype, user_id, plan, input, output, cache_read, cache_write, "
                               "web_searches, cost_usd, exact, seconds, stop, first_seconds) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18)",
                               date.fromisoformat(today_ist()), eng, model[:80], result.get("fellBack") if result.get("fellBack") in ENGINES else None,
                               kind[:20], ",".join((qtypes or [])[:3])[:60], user_id, plan, int(u.get("input", 0)), int(u.get("output", 0)),
                               int(u.get("cache_read", 0)), int(u.get("cache_write", 0)), int(u.get("web_searches", 0)), cost(model, u), exact(u),
                               round(seconds, 2) if seconds is not None else None, str(result.get("stop") or "")[:20],
                               round(first_seconds, 2) if first_seconds is not None else None)
    except Exception:   # nosec B110 - the cost table must never break an answer
        log.warning("ask engine: the cost row could not be written", exc_info=True)


def _f(v: Any) -> float:
    return float(v or 0)


def project_month(month_to_date: float, today: date) -> float:
    """The month's likely total at today's pace (month to date / days so far * days in the month), to 4 places and never below the month to
    date (OWN-AI, 24 Dec 2026: rounded to 2 places, a small month such as 0.004 by day 25 projected 0.00, below what was already spent, and the
    admin cost table's own check failed). Pure: tested."""
    nxt = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    days_in = (nxt - today.replace(day=1)).days
    return max(month_to_date, round(month_to_date / max(1, today.day) * days_in, 4))


async def costs(pool, days: int) -> Dict[str, Any]:
    """What FinLit AI cost over the last `days` days (India time), from ask_cost_log: by day, engine and model; totals per engine (today, 7 days,
    the month so far and its projection); by kind of question; the votes per engine; fallbacks; the members who cost the most."""
    today = date.fromisoformat(today_ist())
    since = today - timedelta(days=days - 1)
    month0 = today.replace(day=1)
    first = min(since, month0, today - timedelta(days=6))
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT day, engine, model, count(*) FILTER (WHERE kind <> 'extra') AS answers, sum(input) AS input, sum(output) AS output, sum(cache_read) AS cache_read, "
            "sum(cache_write) AS cache_write, sum(web_searches) AS web_searches, sum(cost_usd) AS cost, count(*) FILTER (WHERE exact) AS exact, "
            "avg(seconds) AS seconds, count(*) FILTER (WHERE fell_back IS NOT NULL) AS fell_back, count(DISTINCT user_id) AS members "
            "FROM ask_cost_log WHERE day >= $1 GROUP BY day, engine, model ORDER BY day DESC, engine, model", first)
        types = await conn.fetch(
            "SELECT engine, coalesce(nullif(split_part(qtype, ',', 1), ''), 'other') AS qtype, count(*) FILTER (WHERE kind <> 'extra') AS answers, sum(cost_usd) AS cost, avg(seconds) AS seconds "
            "FROM ask_cost_log WHERE day >= $1 GROUP BY 1, 2 ORDER BY 1, 3 DESC", since)
        votes = await conn.fetch(
            "SELECT engine, count(*) FILTER (WHERE rating = 1) AS up, count(*) FILTER (WHERE rating = -1) AS down FROM ai_feedback "
            "WHERE surface = 'ask' AND engine IS NOT NULL AND created_at >= $1::date GROUP BY engine", since)
        heavy = await conn.fetch(
            "SELECT l.user_id, u.email, max(l.plan) AS plan, count(*) AS answers, sum(l.cost_usd) AS cost FROM ask_cost_log l LEFT JOIN users u ON u.id = l.user_id "
            "WHERE l.day >= $1 AND l.user_id IS NOT NULL GROUP BY l.user_id, u.email ORDER BY sum(l.cost_usd) DESC LIMIT 10", since)
    by_day = [{"day": r["day"].isoformat(), "engine": r["engine"], "model": r["model"], "answers": int(r["answers"]), "input": int(r["input"] or 0),
               "output": int(r["output"] or 0), "cacheRead": int(r["cache_read"] or 0), "cacheWrite": int(r["cache_write"] or 0),
               "webSearches": int(r["web_searches"] or 0), "cost": round(_f(r["cost"]), 6), "exact": int(r["exact"]),
               "seconds": round(_f(r["seconds"]), 1) if r["seconds"] is not None else None, "fellBack": int(r["fell_back"]), "members": int(r["members"])}
              for r in rows]

    def total(e: Optional[str], start: date) -> Dict[str, Any]:
        pick = [r for r in by_day if (e is None or r["engine"] == e) and date.fromisoformat(r["day"]) >= start]
        n, c = sum(r["answers"] for r in pick), sum(r["cost"] for r in pick)
        return {"answers": n, "cost": round(c, 4), "perAnswer": round(c / n, 5) if n else None}

    totals = {e: {"today": total(e, today), "week": total(e, today - timedelta(days=6)), "month": total(e, month0), "window": total(e, since)}
              for e in (*ENGINES, None)}
    all_ = totals.pop(None)
    return {"days": days, "since": since.isoformat(), "today": today.isoformat(), "byDay": [r for r in by_day if date.fromisoformat(r["day"]) >= since],
            "totals": totals, "all": {**all_, "projectedMonth": project_month(all_["month"]["cost"], today)},
            "byType": [{"engine": r["engine"], "type": r["qtype"], "answers": int(r["answers"]), "cost": round(_f(r["cost"]), 4),
                        "perAnswer": round(_f(r["cost"]) / int(r["answers"]), 5) if r["answers"] else None,
                        "seconds": round(_f(r["seconds"]), 1) if r["seconds"] is not None else None} for r in types],
            "votes": {r["engine"]: {"up": int(r["up"]), "down": int(r["down"])} for r in votes},
            "heaviest": [{"member": (r["email"] or str(r["user_id"])[:8]), "plan": r["plan"], "answers": int(r["answers"]), "cost": round(_f(r["cost"]), 4)}
                         for r in heavy]}


@admin.get("/costs")
async def get_costs(request: Request, days: int = Query(30, ge=1, le=366), ctx: Ctx = Depends(admin_ctx)) -> Response:
    try:
        body = await costs(request.app.state.store.pool, days)
    except Exception:
        log.exception("ask engine: the cost table could not be read")
        return _reply({"status": "unavailable", "detail": "The cost table could not be read just now."}, 503)
    st = request.app.state.settings
    cfg = await setting(request.app.state.store.pool)
    return _reply({**body, "budgets": clean_budgets(cfg.get("budgets")), "spentToday": await spent_today(request.app.state.store.redis, request.app.state.store.pool) or {},
                   "names": NAMES, "keys": keys(st)})


CSV_COLUMNS = ("day", "engine", "model", "answers", "input", "output", "cacheRead", "cacheWrite", "webSearches", "cost", "exact", "seconds", "fellBack", "members")


def to_csv(by_day: List[Dict[str, Any]]) -> str:
    """The cost table by day, engine and model, as CSV (Excel opens it). Pure: tested."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Day (IST)", "Engine", "Model", "Answers", "Tokens in", "Tokens out", "Cached tokens read", "Cache tokens written", "Web searches",
                "Cost (USD)", "Answers with the provider's own price", "Average seconds", "Answered after another engine failed", "Members"])
    for r in by_day:
        w.writerow([NAMES.get(r[c], r[c]) if c == "engine" else ("" if r[c] is None else r[c]) for c in CSV_COLUMNS])
    return buf.getvalue()


@admin.get("/costs.csv")
async def get_costs_csv(request: Request, days: int = Query(30, ge=1, le=366), ctx: Ctx = Depends(admin_ctx)) -> Response:
    body = await costs(request.app.state.store.pool, days)
    return Response(content=to_csv(body["byDay"]), media_type="text/csv; charset=utf-8",
                    headers={**NO_STORE, "Content-Disposition": f'attachment; filename="finlit-ai-cost-{body["today"]}-{days}d.csv"'})
