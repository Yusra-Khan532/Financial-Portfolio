"""quotes-live (28 Dec 2026, for #899, the coordinator): every company's latest price shared each minute in market hours, on a small footprint.

On 28 Dec at the open quotes (220 MB) waited for its memory with no job running, ran once (09:18 to 09:24 IST) and waited again: the shared live
price (livequote, what /api/search/live and every page's quote overlay read) was 25 to 36 minutes old at worst. Measured locally at real size, the
part of refresh-quotes that shares those prices (security map from its Redis cache, Dhan's batch answers, to_quote, livequote.save) peaks at about
80 MB for 5,800 companies and takes about 8 s, 6.3 s of it the pause between Dhan's calls; the rest of quotes' weight is its per-company summary work.

This module is that first part alone, run by its own light job (registry "quotes-live", same visitor and alerts gate as quotes, market hours only):
- one Dhan batch round a minute for quotes-live and quotes together (ROUND_KEY, held ROUND_TTL_S); whoever holds it asks Dhan, the other one does
  not (quotes then reads the shared prices, worker.refresh_quotes);
- a Dhan error or 429 ends the round at once, with no retry inside the minute (DhanClient.quotes tries=1); the next minute is the retry;
- the prices are written only through livequote.save, which never puts an older trade time over a newer one, whoever writes; the plausibility check
  against a page's held price stays where it is, on every read that lays a shared price over a held one (livequote.overlay) and in quotes' summary
  writes; mixed shares keep their own Dhan match, as in refresh_quotes' share;
- it imports only what that needs (no finlit.worker, no finlit.store unless the symbol list must be rebuilt), so the process stays small.
If it fails or does not run, nothing else changes: quotes finds no fresh round and asks Dhan itself, as before.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.quotes_live")

ROUND_KEY = "quotes:dhan-round"        # held by the job asking Dhan for this minute's batch round (quotes-live or quotes)
ROUND_TTL_S = 55                       # one round a minute at most: a round takes about 8 s (6 calls 1.05 s apart)
ROUND_AT_KEY = "live:quote:round-at"   # epoch seconds of the last round whose prices were shared
FRESH_S = 120                          # quotes reads the shared prices instead of asking Dhan when a round shared them this recently
QUOTE_SYMBOLS_KEY = "quotes:symbols"   # store.QUOTE_SYMBOLS_KEY (kept equal by a test): the symbol list quotes keeps for 30 minutes


async def claim_round(redis: Any, who: str) -> bool:
    """True when `who` ("quotes-live" or "quotes") may ask Dhan for this minute's batch round: nobody else asked within ROUND_TTL_S. quotes may
    always follow its own last round (its rhythm is its own, as before this module); quotes-live never asks within a minute of anyone's round.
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


async def fresh_round_at(redis: Any, now: Optional[float] = None) -> Optional[float]:
    """When the last round shared its prices (epoch seconds), if within FRESH_S; else None."""
    try:
        raw = await redis.get(ROUND_AT_KEY)
        at = float(raw) if raw else None
    except Exception:
        return None
    now = time.time() if now is None else now
    return at if at is not None and 0 <= now - at <= FRESH_S else None


async def share_round(store: Any, dhan_client: Any, symbols: List[str], tries: int = 4, mark: bool = False) -> Tuple[Dict[str, dict], int]:
    """One batch round: the security map, Dhan's batch answers, to_quote, livequote.save. Returns (the batch, how many were written). Raises
    DhanError as the client does (with tries=1 a 429 or an error is not retried). With `mark` (quotes-live's rounds only), records ROUND_AT_KEY
    when something was shared, which quotes then reads instead of asking Dhan (quotes' own rounds never mark: its next run asks as before)."""
    from . import dhan, livequote
    ids = await dhan.security_map(store, sorted(set(symbols)))
    wanted = sorted(set(ids.values()))
    raw = await (dhan_client.quotes(wanted) if tries == 4 else dhan_client.quotes(wanted, tries=tries))
    batch = {sym: q for sym, key in ids.items() if (q := dhan.to_quote(raw.get(key) or {}))}
    written = await livequote.save(store.redis, batch) if batch else 0
    if batch and mark:
        try:
            await store.redis.set(ROUND_AT_KEY, str(time.time()), ex=livequote.KEEP_S)
        except Exception:   # nosec B110 - quotes then asks Dhan itself, as before
            pass
    return batch, written


async def symbols(store: Any) -> List[str]:
    """The companies quotes keeps: its 30-minute list from Redis; only when that is gone, the store builds it again (a heavier import, rare)."""
    try:
        raw = await store.redis.get(QUOTE_SYMBOLS_KEY)
        if raw:
            return sorted({s for s, _ in json.loads(raw)})
    except Exception:   # nosec B110 - rebuilt below
        pass
    from .store import Store
    return sorted({s for s, _ in await Store.quote_symbols(store)})


async def run(store: Any, dhan_client: Any) -> Dict[str, Any]:
    """One minute's work. Never raises for Dhan: a refused or failed round is reported and ends the run (exit 0); the next minute tries again."""
    from . import dhan
    t0 = time.monotonic()
    if not getattr(dhan_client, "configured", False):
        return {"shared": 0, "skipped": "Dhan is not set up"}
    if not await claim_round(store.redis, "quotes-live"):
        return {"shared": 0, "skipped": "a batch round already ran this minute"}
    asked = _Asked(dhan_client)
    try:
        syms = await symbols(store)
        batch, written = await share_round(store, asked, syms, tries=1, mark=True)
    except dhan.DhanError as e:
        return {"shared": 0, "stopped": f"Dhan answered with an error; this round stops, the next minute tries again ({str(e)[:160]})"}
    except Exception:
        if not asked.asked:     # Dhan was never asked this minute: the round is handed back, so quotes asks Dhan itself as before
            await _release(store.redis, "quotes-live")
        raise
    return {"shared": written, "priced": len(batch), "companies": len(syms), "seconds": round(time.monotonic() - t0, 1)}


class _Asked:
    """The Dhan client, noting whether its batch was asked for (a failure before that hands the round back; after it, never: one round a minute)."""
    def __init__(self, client: Any) -> None:
        self.client, self.asked = client, False

    async def quotes(self, ids: Any, **kw: Any) -> Any:
        self.asked = True
        return await self.client.quotes(ids, **kw)


async def _release(redis: Any, who: str) -> None:
    """Drop ROUND_KEY if `who` still holds it. Never raises (the key then lapses after ROUND_TTL_S)."""
    try:
        held = await redis.get(ROUND_KEY)
        if (held.decode() if isinstance(held, bytes) else held) == who:
            await redis.delete(ROUND_KEY)
    except Exception:   # nosec B110 - lapses by itself
        pass


class _Small:
    """The two things the round needs from a store (pool, redis), without importing finlit.store."""
    def __init__(self, pool: Any, redis: Any) -> None:
        self.pool, self.redis = pool, redis

    async def snapshot_symbols(self) -> List[Tuple[str, str]]:     # used only by Store.quote_symbols when the Redis list is gone
        from .store import Store
        return await Store.snapshot_symbols(self)                  # type: ignore[arg-type]


async def _main() -> int:
    import asyncpg
    import redis.asyncio as aioredis
    from .config import get_settings
    from .dhan import DhanClient
    s = get_settings()
    pool = await asyncpg.create_pool(s.database_url, min_size=1, max_size=2)
    r = aioredis.from_url(s.redis_url)
    try:
        async with DhanClient(s, redis=r) as dc:
            out = await run(_Small(pool, r), dc)
    finally:
        await pool.close()
        await r.aclose()
    print("quotes-live: " + json.dumps(out), flush=True)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if sys.argv[1:] not in ([], ["share"]):
        print("usage: python -m finlit.quotes_live [share]", file=sys.stderr)
        sys.exit(2)
    sys.exit(asyncio.run(_main()))
