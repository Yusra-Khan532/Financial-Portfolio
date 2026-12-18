"""Task #850 (FinLit AI D11): the load the switch ask_no_meter adds, for 1,000 members' typical day (docs/finlit-ai/NO-METER.md "Load").

What runs per question with the switch on, before anything else: the switch (cached 30 s), the free answers' limits (one Redis pipeline), the
ready answer lookup (an in-process dict, refreshed from Postgres at most every 10 minutes). This script runs exactly that for MEMBERS members
asking PER_DAY questions each (a busy day; a person reading hard asks well under that), against a real Postgres and Redis, with 150 ready
answers (the own writer's nightly most), and reports the time per question, the Redis keys and bytes the limits add, and the peak memory.

    python scripts/no_meter_load.py postgresql://finlit:finlit@localhost:5432/finlit_test redis://localhost:6379/15
Writes only to the Redis database given, which must be empty (it refuses otherwise; use a spare one), cleared again at the end, and to own_answers / own_writer_scores rows it removes again.
"""
from __future__ import annotations

import asyncio
import random
import resource
import sys
import time
from datetime import date, datetime, timedelta

import asyncpg
import redis.asyncio as aioredis

sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0])
from finlit.ask import meter  # noqa: E402
from finlit.ask.service import IST  # noqa: E402

MEMBERS, PER_DAY, READY = 1000, 12, 150


class Store:
    def __init__(self, pool, redis):
        self.pool, self.redis = pool, redis


async def main(dsn: str, rurl: str) -> None:
    pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5)
    r = aioredis.from_url(rurl)
    if await r.dbsize():
        sys.exit("refused: that Redis database is not empty; give a spare, empty one (nothing was changed)")
    today = datetime.now(IST).date()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM own_answers WHERE run_id = 'load-850'")
        await conn.execute("DELETE FROM own_writer_scores")
        for i in range(14):
            await conn.execute("INSERT INTO own_writer_scores (day, answers, overlap, own, outside, gap, kept, dropped) VALUES ($1, 30, 25, 0.9, 0.8, 0.1, 20, 5)",
                               today - timedelta(days=i))
        await conn.executemany("INSERT INTO own_answers (key, question, run_id, writer, model, text, status, facts_hash, sources, as_of) "
                               "VALUES ($1, $2, 'load-850', 'model', 'own', $3, 'kept', 'h', '[]', $4)",
                               [(f"L-{i}", f"What is measure {i} of company {i}?", "An answer of about one hundred words. " * 12, date.today())
                                for i in range(READY)])
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('ask_no_meter', true) ON CONFLICT (name) DO UPDATE SET enabled = true")
    meter.reset()
    store = Store(pool, r)
    rng = random.Random(850)
    asks = [(f"m{i}", f"10.0.{i % 250}.{i % 7}") for i in range(MEMBERS) for _ in range(PER_DAY)]
    rng.shuffle(asks)
    served = 0
    t0 = time.perf_counter()
    for uid, ip in asks:
        q = f"What is measure {rng.randrange(READY)} of company {rng.randrange(READY)}?"     # about 1 in 150 is a ready answer's question
        if await meter.on(pool) and await meter.allow(r, uid, ip):
            if await meter.ready_answer(store.pool, q):
                served += 1
    took = time.perf_counter() - t0
    info = await r.info("memory")
    keys = await r.dbsize()
    print(f"questions {len(asks)}  free served {served}  total {took:.2f}s  per question {took / len(asks) * 1000:.3f} ms")
    print(f"redis keys {keys}  redis used {info['used_memory'] / 1e6:.1f} MB  peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB")
    await r.flushdb()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM own_answers WHERE run_id = 'load-850'")
        await conn.execute("DELETE FROM own_writer_scores")
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'ask_no_meter'")
    await pool.close()
    await r.aclose()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
