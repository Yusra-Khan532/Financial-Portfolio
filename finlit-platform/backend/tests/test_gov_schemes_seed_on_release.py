"""22 Dec 2026 (A3-auto: /api/schemes answered 0 schemes and lastRead null). The gov-schemes job had never run (it waited behind the run-alone turns),
and the 32-scheme list went into gov_schemes only inside its run. Now Store.migrate's once-per-release seed syncs put the list in whether or not the
job runs, with outlay and period blank until an official release states them; the route and FinLit AI's tool say "not stated" for a blank. The
job's only input, the PIB releases the Global Desk wire stores, is refused (403) and retired (#2048), so the blanks stay until another official
source is decided."""
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from finlit import schemes as S
from test_integration import store  # noqa: F401  (fixture)


async def test_a_migrated_store_lists_the_32_schemes_with_outlay_and_period_not_stated(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE gov_scheme_releases, gov_scheme_candidates, gov_scheme_state")
        await conn.execute("DELETE FROM gov_schemes")
    await store.redis.delete(*[k async for k in store.redis.scan_iter("store:seeds-synced:*")] or ["-"])
    await store.migrate()                                                     # the release's seed syncs: no job run
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT key, outlay_cr, period, origin FROM gov_schemes")
        assert len(rows) == len(S.SEED) == 32
        assert all(r["outlay_cr"] is None and r["period"] is None and r["origin"] == "list" for r in rows)
    app = FastAPI()
    app.include_router(S.router)
    app.state.store = store
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        body = (await c.get("/api/schemes")).json()

        class Gw:                                                             # FinLit AI's tool reads the same route
            async def json(self, path, params=None, **k):
                return (await c.get(path, params=params)).json()
        out = await S.tool().handler(Gw(), {})
    assert len(body["schemes"]) == 32
    assert all(x["outlayCrore"] is None and x["outlayText"] == "not stated" and x["period"] is None and x["periodText"] == "not stated"
               for x in body["schemes"])
    assert len(out.data["schemes"]) == 32 and any("say 'not stated'" in n for n in out.notes)


async def test_the_sync_never_raises_and_a_stated_outlay_reads_as_a_figure(store):  # noqa: F811
    class Broken:
        def acquire(self):
            raise RuntimeError("no database")
    assert await S.sync_seed(Broken()) == 0
    async with store.pool.acquire() as conn:
        await S.seed(conn)
        await conn.execute("UPDATE gov_schemes SET outlay_cr = 26058, period = '2022-23 to 2026-27' WHERE key = 'pli-auto'")
        got = {x["key"]: x for x in await S.listing(conn)}
    assert got["pli-auto"]["outlayText"] is None and got["pli-auto"]["outlayCrore"] == 26058 and got["pli-auto"]["periodText"] == "2022-23 to 2026-27"
