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

The closing auction (29 Dec 2026, the coordinator; SEBI's circular of 15 Oct 2026, in force 7 Dec 2026): for shares with F&O the day's closing price
is set in an auction from 15:30 to 15:40 (a random close from 15:38), no longer by the trades before 15:30. The last price before 15:30 therefore is
not the close, and it stands all evening (the exchanges' end-of-day files only fill daily_candles; nothing else puts a later price into livequote
before the next morning). So on a trading day the round also runs from 15:41 to 15:50 (CLOSE_FROM, CLOSE_UNTIL), one a minute at most (the same
lock), visitor or not, until the shared prices hold a trade time of 15:38 or later (AUCTION_FROM) for at least CLOSE_SHARE of the F&O shares
(fno_futures) that have a shared price; then it stops for the day (CLOSE_DONE_KEY). Safe whichever trade time Dhan gives the auction:
- a time of 15:38 or later: the first round after the auction brings it and the rounds stop;
- an older or the same time as the last trade: the rounds go on to 15:50 and every round's price is written (livequote.save takes a price with an
  equal or newer time, never an older one), so the 15:50 round's price stands;
- no F&O list (the table unreadable or empty): never "done", so the rounds go on to 15:50 (10 rounds at most, as in any ten minutes of the session).
schedule.market_open is unchanged everywhere; QUOTES_LIVE_IN_APP=0 switches these rounds off with the rest, QUOTES_LIVE_CLOSE=0 only these.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import date, datetime, time as dtime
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
CLOSE_FROM, CLOSE_UNTIL = dtime(15, 41), dtime(15, 51)   # the closing rounds: the ticks of 15:41 to 15:50 IST on a trading day
AUCTION_FROM = dtime(15, 38)           # the earliest end of the closing auction (a random close from 15:38 to 15:40)
CLOSE_SHARE = 0.9                      # done when at least this share of the F&O shares with a shared price trade at AUCTION_FROM or later today
CLOSE_DONE_KEY = "live:quote:close-done:{day}"
CLOSE_SWITCH_ENV = "QUOTES_LIVE_CLOSE"  # "0": no closing rounds (the session's rounds go on)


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


def close_enabled(env: Optional[Dict[str, str]] = None) -> bool:
    return (os.environ if env is None else env).get(CLOSE_SWITCH_ENV, "1") != "0"


def trading_day(now: Optional[datetime] = None) -> bool:
    """A weekday that is not a listed exchange holiday (IST)."""
    from datetime import timezone
    from .jobs.schedule import ist, is_weekday
    d = ist(now or datetime.now(timezone.utc)).date()
    if not is_weekday(d):
        return False
    try:
        from .finedge_capture import exchange_holidays
        return d not in exchange_holidays()
    except Exception:
        return True


def closing_window(now: Optional[datetime] = None) -> bool:
    """15:41 to 15:50 IST on a trading day: the minutes after the closing auction (market_open is False there and stays so)."""
    from datetime import timezone
    from .jobs.schedule import ist
    now = now or datetime.now(timezone.utc)
    return CLOSE_FROM <= ist(now).time() < CLOSE_UNTIL and trading_day(now)


_fno: Dict[str, Any] = {}


async def fno_symbols(store: Any, day: date) -> List[str]:
    """The shares with stock futures (fno_futures, the Trading Lab's copy of Dhan's instrument file), read once a day; [] when unreadable."""
    if _fno.get("day") == day:
        return _fno["symbols"]
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT DISTINCT underlying FROM fno_futures WHERE expiry >= $1", day)
    except Exception:
        log.warning("the F&O shares could not be read; the closing rounds go on to 15:50", exc_info=True)
        return []
    syms = sorted({r["underlying"] for r in rows if r["underlying"]})
    if syms:
        _fno.update(day=day, symbols=syms)
    return syms


def auction_priced(quotes: Dict[str, dict], day: date, now: Optional[datetime] = None) -> Tuple[int, int]:
    """(how many of these quotes trade at AUCTION_FROM or later on `day`, how many have a price). A time more than livequote.AHEAD_S ahead of now
    (a bad stamp) never counts."""
    from .livequote import IST as LIST, _ahead, _when
    have = of = 0
    for q in quotes.values():
        if not q or not q.get("price"):
            continue
        of += 1
        t = _when(q)
        if t is None or _ahead(t, now):
            continue
        t = (t if t.tzinfo else t.replace(tzinfo=LIST)).astimezone(LIST)
        if t.date() == day and t.time() >= AUCTION_FROM:
            have += 1
    return have, of


async def closing_state(store: Any, day: date, now: Optional[datetime] = None) -> Dict[str, Any]:
    """{"done", "auctionPriced", "fno", "priced"} from the shared prices (whoever wrote them: this round or the quotes job)."""
    from . import livequote
    syms = await fno_symbols(store, day)
    live = await livequote.read(store.redis, syms) if syms else {}
    have, of = auction_priced(live, day, now)
    return {"done": bool(of) and have >= CLOSE_SHARE * of, "auctionPriced": have, "priced": of, "fno": len(syms)}


async def _close_done(redis: Any, day: date) -> bool:
    try:
        return bool(await redis.get(CLOSE_DONE_KEY.format(day=day.isoformat())))
    except Exception:
        return False


async def _set_close_done(redis: Any, day: date) -> None:
    try:
        await redis.set(CLOSE_DONE_KEY.format(day=day.isoformat()), "1", ex=86400)
    except Exception:   # nosec B110 - the next tick reads the shared prices again
        pass


async def _status(redis: Any, out: Dict[str, Any]) -> None:
    try:
        await redis.set(STATUS_KEY, json.dumps({**out, "at": time.time()}), ex=86400)
    except Exception:   # nosec B110 - a status figure only
        pass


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
    """One minute: the gates, then the round. Returns the round's result, or None when a gate said no. Never raises (but a cancel).
    In the closing window (15:41 to 15:50 on a trading day) the round runs visitor or not, until the closing prices are in (closing_state)."""
    try:
        if not enabled():
            return None
        closing = False
        if not trading_now(now):
            if not (close_enabled() and closing_window(now)):
                return None
            closing = True
        store = app.state.store
        if closing:
            from datetime import timezone
            from .jobs.schedule import ist
            day = ist(now or datetime.now(timezone.utc)).date()
            if await _close_done(store.redis, day):
                return None
            before = await closing_state(store, day, now)
            if before["done"]:                 # the quotes job's round brought them: no call
                await _set_close_done(store.redis, day)
                out = {"shared": 0, "skipped": "the closing prices are in", "closing": before}
                await _status(store.redis, out)
                return out
        else:
            from .wake import visitor_active
            if not await visitor_active(store.redis):
                return None
        client = _client(app)
        if client is None:
            return None
        out = await run(store, client)
        if closing:
            after = await closing_state(store, day, now)
            out = {**out, "closing": after}
            if after["done"]:
                await _set_close_done(store.redis, day)
        await _status(store.redis, out)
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
