"""Live prices that do not depend on the jobs container's free memory (29 Dec 2026, for #899, the coordinator).

Measured live: on 28 Dec the shared price (livequote: search, every page's quote overlay) stood 59 minutes while prism (800 MB) held the jobs
container's memory; on 29 Dec 54 minutes while technicals ran, and 56 minutes at 13:48 IST while portfolios (bulk, past its promise) ran. Holding
one kind of job after another cannot make the price safe on this server, so the price's round no longer runs in the jobs container at all.

It runs as ONE background task inside the research API's process (api.py lifespan, `keeper`), which already holds Redis, the database pool and a
Dhan client. Measured locally at real size (5,900 companies, Dhan answers of 1,000 full quote entries): about 10 MB of extra Python memory while a
round runs (each answer is parsed, turned into quotes, saved and dropped before the next: never all raw answers at once), the longest hold of the
event loop under 10 ms (each answer is parsed in a worker thread, quotes are made and saved in slices of SLICE), about 2.5 s of work plus Dhan's
1.05 s between calls (6 calls) a round.

Rules:
- market hours on a trading day (a weekday not in finedge_capture.exchange_holidays), and only while a visitor is on the site (wake.visitor_active);
  with nobody here no call is made;
- one Dhan batch round a minute across every API process and the quotes job together (ROUND_KEY, SET NX for ROUND_TTL_S): during a deploy, with two
  API containers, only one of them asks;
- a Dhan error or 429 ends the round at once (DhanClient.quotes tries=1); the next minute is the retry; nothing is ever raised into the app;
- prices are written only through livequote.save, which never puts an older trade time over a newer one; the plausibility check against a page's
  held price stays on every read that lays a shared price over a held one (livequote.overlay) and in quotes' summary writes;
- QUOTES_LIVE_IN_APP=0 in the environment switches it off (then everything is as before: quotes finds no fresh round and asks Dhan itself).
No job, window, limit or promise changes. quotes runs as today and reads this round's prices when they are fresh (worker.refresh_quotes).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.quotes_live")

ROUND_KEY = "quotes:dhan-round"        # held by whoever asks Dhan for this minute's batch round (the API's round, or the quotes job)
ROUND_TTL_S = 55                       # one round a minute at most
ROUND_AT_KEY = "live:quote:round-at"   # epoch seconds of the last API round that shared prices (quotes reads them instead of asking Dhan)
STATUS_KEY = "live:quote:round"        # the last round's outcome, for the status pages (JSON, a day)
FRESH_S = 120                          # quotes reads the shared prices instead of asking Dhan when a round shared them this recently
QUOTE_SYMBOLS_KEY = "quotes:symbols"   # store.QUOTE_SYMBOLS_KEY (kept equal by a test): the symbol list quotes keeps for 30 minutes
CHUNK = 1000                           # Dhan's limit per quote call
SLICE = 100                            # quotes made and saved per step, the event loop free between steps
SWITCH_ENV = "QUOTES_LIVE_IN_APP"      # "0": off
TICK_S = 60.0


async def claim_round(redis: Any, who: str) -> bool:
    """True when `who` ("quotes-live" or "quotes") may ask Dhan for this minute's batch round: nobody else asked within ROUND_TTL_S. quotes may
    always follow its own last round (its rhythm is its own, as before this module); the API's round never asks within a minute of anyone's round.
    Without Redis: True (as before)."""
    try:
        if await redis.set(ROUND_KEY, who, nx=True, ex=ROUND_TTL_S):
            return True
        held = await redis.get(ROUND_KEY)
        held = held.decode() if isinstance(held, bytes) else held
        if who == "quotes" and held == "quotes":
            await redis.set(ROUND_KEY, who, ex=ROUND_TTL_S)
            return True
        return False
    except Exception:
        return True


async def _release(redis: Any, who: str) -> None:
    """Drop ROUND_KEY if `who` still holds it. Never raises (the key then lapses after ROUND_TTL_S)."""
    try:
        held = await redis.get(ROUND_KEY)
        if (held.decode() if isinstance(held, bytes) else held) == who:
            await redis.delete(ROUND_KEY)
    except Exception:   # nosec B110 - lapses by itself
        pass


async def fresh_round_at(redis: Any, now: Optional[float] = None) -> Optional[float]:
    """When the last API round shared its prices (epoch seconds), if within FRESH_S; else None."""
    try:
        raw = await redis.get(ROUND_AT_KEY)
        at = float(raw) if raw else None
    except Exception:
        return None
    now = time.time() if now is None else now
    return at if at is not None and 0 <= now - at <= FRESH_S else None


async def share_round(store: Any, dhan_client: Any, symbols: List[str], tries: int = 4, mark: bool = False) -> Tuple[Dict[str, dict], int]:
    """quotes' own round (worker.refresh_quotes): the security map, Dhan's batch answers, to_quote, livequote.save. Returns (the batch, how many
    were written); quotes needs the whole batch for its summaries. Raises DhanError as the client does."""
    from . import dhan, livequote
    ids = await dhan.security_map(store, sorted(set(symbols)))
    wanted = sorted(set(ids.values()))
    raw = await (dhan_client.quotes(wanted) if tries == 4 else dhan_client.quotes(wanted, tries=tries))
    batch = {sym: q for sym, key in ids.items() if (q := dhan.to_quote(raw.get(key) or {}))}
    written = await livequote.save(store.redis, batch) if batch else 0
    if batch and mark:
        await _mark(store.redis)
    return batch, written


async def _mark(redis: Any) -> None:
    from . import livequote
    try:
        await redis.set(ROUND_AT_KEY, str(time.time()), ex=livequote.KEEP_S)
    except Exception:   # nosec B110 - quotes then asks Dhan itself, as before
        pass


async def round_batched(store: Any, dhan_client: Any, symbols: List[str]) -> Dict[str, int]:
    """The API's round: per Dhan answer of CHUNK, parsed in a worker thread, turned into quotes and saved in slices of SLICE (the event loop is
    free between slices), then dropped before the next call. Raises DhanError on the first refused or failed call (tries=1)."""
    from . import dhan, livequote
    ids = await dhan.security_map(store, sorted(set(symbols)))
    by_key = {key: sym for sym, key in ids.items()}
    wanted = sorted(by_key)
    priced = written = 0
    for i in range(0, len(wanted), CHUNK):
        raw = await dhan_client.quotes(wanted[i:i + CHUNK], tries=1, parse_in_thread=True)
        keys = list(raw)
        for j in range(0, len(keys), SLICE):
            part = {}
            for key in keys[j:j + SLICE]:
                q = dhan.to_quote(raw.get(key) or {})
                sym = by_key.get(key)
                if q and sym:
                    part[sym] = q
            priced += len(part)
            if part:
                written += await livequote.save(store.redis, part)
            await asyncio.sleep(0)
        del raw, keys                      # this answer is gone before the next call
    if priced:
        await _mark(store.redis)
    return {"priced": priced, "shared": written, "companies": len(symbols), "matched": len(wanted)}


async def symbols(store: Any) -> List[str]:
    """The companies quotes keeps: its 30-minute list from Redis; only when that is gone, the store builds it again."""
    try:
        raw = await store.redis.get(QUOTE_SYMBOLS_KEY)
        if raw:
            return sorted({s for s, _ in json.loads(raw)})
    except Exception:   # nosec B110 - rebuilt below
        pass
    from .store import Store
    return sorted({s for s, _ in await Store.quote_symbols(store)})


class _Asked:
    """The Dhan client, noting whether a batch was asked for (a failure before that hands the round back; after it, never: one round a minute)."""
    def __init__(self, client: Any) -> None:
        self.client, self.asked = client, False

    @property
    def configured(self) -> bool:
        return getattr(self.client, "configured", False)

    async def quotes(self, ids: Any, **kw: Any) -> Any:
        self.asked = True
        return await self.client.quotes(ids, **kw)


async def run(store: Any, dhan_client: Any) -> Dict[str, Any]:
    """One minute's round. Never raises for Dhan: a refused or failed round is reported and ends; the next minute tries again. A failure before
    Dhan was asked hands the round back (quotes then asks Dhan itself, as before); after it, never (one round a minute)."""
    from . import dhan
    t0 = time.monotonic()
    if not getattr(dhan_client, "configured", False):
        return {"shared": 0, "skipped": "Dhan is not set up"}
    if not await claim_round(store.redis, "quotes-live"):
        return {"shared": 0, "skipped": "a batch round already ran this minute"}
    asked = _Asked(dhan_client)
    try:
        syms = await symbols(store)
        out = await round_batched(store, asked, syms)
    except dhan.DhanError as e:
        return {"shared": 0, "stopped": f"Dhan answered with an error; this round stops, the next minute tries again ({str(e)[:160]})"}
    except Exception:
        if not asked.asked:
            await _release(store.redis, "quotes-live")
        raise
    return {**out, "seconds": round(time.monotonic() - t0, 1)}


def enabled(env: Optional[Dict[str, str]] = None) -> bool:
    return (os.environ if env is None else env).get(SWITCH_ENV, "1") != "0"


def trading_now(now: Optional[datetime] = None) -> bool:
    """Market hours on a weekday that is not a listed exchange holiday."""
    from datetime import timezone
    from .jobs.schedule import ist, market_open
    now = now or datetime.now(timezone.utc)
    if not market_open(now):
        return False
    try:
        from .finedge_capture import exchange_holidays
        return ist(now).date() not in exchange_holidays()
    except Exception:
        return True


def _client(app: Any) -> Any:
    """One Dhan client for this round, kept on the app state (closed at shutdown); None when Dhan is not set up."""
    client = getattr(app.state, "quotes_dhan", None)
    if client is None:
        settings = getattr(app.state, "settings", None)
        if not getattr(settings, "dhan_client_id", ""):
            return None
        from .dhan import DhanClient
        client = app.state.quotes_dhan = DhanClient(settings, app.state.store.redis)
    return client if getattr(client, "configured", False) else None


async def tick(app: Any, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """One minute: the gates, then the round. Returns the round's result, or None when a gate said no. Never raises (but a cancel)."""
    try:
        if not enabled() or not trading_now(now):
            return None
        store = app.state.store
        from .wake import visitor_active
        if not await visitor_active(store.redis):
            return None
        client = _client(app)
        if client is None:
            return None
        out = await run(store, client)
        try:
            await store.redis.set(STATUS_KEY, json.dumps({**out, "at": time.time()}), ex=86400)
        except Exception:   # nosec B110 - a status figure only
            pass
        return out
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("the live price round failed; the next minute tries again")
        return {"shared": 0, "error": True}


START_DELAY_S = 60.0                   # the first tick waits this long after the API starts, so a deploy's start is not loaded


async def keeper(app: Any) -> None:
    """The API's background task: one tick just after the start of every minute, the first once the API has been up START_DELAY_S."""
    await asyncio.sleep(START_DELAY_S)
    while True:
        await asyncio.sleep(TICK_S - (time.time() % TICK_S) + 1.0)
        await tick(app)
