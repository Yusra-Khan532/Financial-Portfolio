"""Task #929, the live check of 1 Jan 2027: /holdings showed no price for any of 102 shares. Two reads gave up under load: the page's own (each stored report
was read about 50 times over) and the screener's whole list, whose build was cut off, kept nothing and began again at every ask."""
import asyncio
import gzip
import json

import pytest

from finlit import api as api_mod
from finlit import portfolio_overview as po
from finlit.diversification import api as div
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pytestmark = pytest.mark.integration
URL = "/api/screener/universe"


async def _clear(app):  # noqa: F811
    await app.state.store.redis.delete(*[f"universe:{lv}{x}" for lv in ("basic", "silver", "gold") for x in ("", ":last", ":building")])


def _slow(app, monkeypatch, gate, fail=None):  # noqa: F811
    """The list's long read waits for `gate` (a busy database), then answers, or ends with `fail`."""
    real, asked = app.state.store.screener_rows, []

    async def rows(**kw):
        asked.append(kw)
        await gate.wait()
        if fail:
            raise fail
        return await real(**kw)
    monkeypatch.setattr(app.state.store, "screener_rows", rows)
    return asked


async def test_a_build_nobody_waits_for_any_more_is_finished_and_kept(app, monkeypatch):  # noqa: F811
    await _clear(app)
    gate = asyncio.Event()
    asked = _slow(app, monkeypatch, gate)
    monkeypatch.setattr(api_mod, "UNIVERSE_WAIT_S", 0.05)
    async with new_client(app) as c:
        for _ in range(2):
            r = await c.get(URL)
            assert r.status_code == 503 and r.json()["status"] == "busy"
        assert len(asked) == 1 and asked[0]["timeout"] == api_mod.UNIVERSE_QUERY_S      # the second ask joined the same build, which has longer than a page's read
        gate.set()
        for _ in range(200):
            if await app.state.store.redis.exists("universe:basic"):
                break
            await asyncio.sleep(0.05)
        r = await c.get(URL)
        assert r.status_code == 200 and r.json()["rows"] and len(asked) == 1             # it was kept: nobody builds it again


@pytest.mark.parametrize("fail", [None, asyncio.TimeoutError()])
async def test_the_last_copy_is_shown_while_a_new_one_cannot_be_built(app, monkeypatch, fail):  # noqa: F811
    await _clear(app)
    async with new_client(app) as c:
        first = (await c.get(URL)).json()
        assert 0 < await app.state.store.redis.ttl("universe:basic:last") <= api_mod.UNIVERSE_LAST_S
        await app.state.store.redis.delete("universe:basic")                               # a quiet half-hour
        gate = asyncio.Event()
        if fail:
            gate.set()
        _slow(app, monkeypatch, gate, fail)
        monkeypatch.setattr(api_mod, "UNIVERSE_WAIT_LAST_S", 0.05)
        for how in ("gzip", "identity"):
            r = await c.get(URL, headers={"Accept-Encoding": how})
            assert r.status_code == 200 and r.json() == first, how
        gate.set()
        await asyncio.sleep(0.1)


async def test_a_plans_last_copy_is_never_shown_to_another_plan(app, monkeypatch):  # noqa: F811
    await _clear(app)
    await app.state.store.redis.hset("universe:gold:last", mapping={"gz": gzip.compress(b'{"rows": ["gold only"]}'), "etag": '"g"'})
    _slow(app, monkeypatch, asyncio.Event())
    monkeypatch.setattr(api_mod, "UNIVERSE_WAIT_S", 0.05)
    monkeypatch.setattr(api_mod, "UNIVERSE_WAIT_LAST_S", 0.05)
    assert (await new_client(app).get(URL)).status_code == 503
    gold = await signed_in(app, "last929@example.com", plan="gold")
    assert (await gold.get(URL)).json() == {"rows": ["gold only"]}


async def test_the_rows_of_named_companies_are_the_lists_own_on_every_plan(app):  # noqa: F811
    await _clear(app)
    for plan in (None, "silver", "gold"):
        c = new_client(app) if plan is None else await signed_in(app, f"rows929{plan}@example.com", plan=plan)
        whole = {r["symbol"]: r for r in (await c.get(URL)).json()["rows"]}
        names = sorted(whole)[:3]
        r = await c.post("/api/screener/rows", json={"symbols": [names[0].lower(), *names, "NOSUCHCO"]})
        assert r.status_code == 200, r.text
        got = r.json()
        assert {x["symbol"]: x for x in got["rows"]} == {s: whole[s] for s in names}, plan      # same figures, same locks; a name not listed is left out
        assert got["listed"] is None and got["prism"] is None and "no-store" in r.headers["cache-control"]
    c = new_client(app)
    assert (await c.post("/api/screener/rows", json={"symbols": ["A B"]})).status_code == 400
    assert (await c.post("/api/screener/rows", json={"symbols": []})).status_code == 422
    assert (await c.post("/api/screener/rows", json={"symbols": ["X"] * (api_mod.UNIVERSE_ROWS_MAX + 1)})).status_code == 422
    assert (await c.post("/api/screener/rows", json={"symbols": ["TCS"], "qty": [1]})).status_code == 422       # names only, never what a member holds


async def test_each_stored_report_is_read_once_for_the_page(app):  # noqa: F811
    """The plan must hold the one step that turns a report into fields, apart from the step that picks them; without it every field reads the report again."""
    async with app.state.store.pool.acquire() as conn:
        plan = "\n".join(r[0] for r in await conn.fetch("EXPLAIN (VERBOSE, COSTS OFF) " + po._SNAP_SQL, ["RELIANCE", "TCS"]))
    assert sum(line.strip() == "Output: (s.body)::jsonb" for line in plan.splitlines()) == 1, plan


async def test_the_closes_of_a_list_are_read_together_and_are_the_same(app, monkeypatch):  # noqa: F811
    st = app.state.store
    syms = [f"ZP{i}" for i in range(7)]
    body = {s: json.dumps({"series": {"t": ["2026-12-10", "2026-12-17", "2026-12-24"], "c": [10.0 + i, None, 12.5 + i]}}) for i, s in enumerate(syms)}
    async with st.pool.acquire() as conn:
        for i, s in enumerate(syms):
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, $2, 'price-MAX', $3, '\"e\"', now())",
                               s, "standalone" if i == 2 else "consolidated", body[s])
    try:
        taken, real = [], st.price_sections

        async def reads(names, statement, section):
            taken.append(len(names))
            return await real(names, statement, section)

        async def one_by_one(*_a, **_k):
            raise AssertionError("one read a share")
        monkeypatch.setattr(st, "price_sections", reads)
        monkeypatch.setattr(st, "get_section", one_by_one)
        for again in (False, True):
            got = await div._prices(app, [*syms, "NOSUCHCO"])
            assert list(got) == syms and got["ZP1"] == {"t": ["2026-12-10", "2026-12-24"], "c": [11.0, 13.5]} and got["ZP2"]["c"] == [12.0, 14.5], again
        assert len(taken) <= 4 and taken[0] == 8          # one read a basis and ask, never one a share
        monkeypatch.undo()
        for s in syms:
            one = await st.get_section(s, "standalone" if s == "ZP2" else "consolidated", "price-MAX")
            assert json.loads(one[0]) == json.loads(body[s])
        with pytest.raises(ValueError):
            await st.price_sections(syms, "consolidated", "financials")        # the guarded sections stay with get_section
    finally:
        monkeypatch.undo()
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", syms)
        for s in syms:
            for k in [k async for k in st.redis.scan_iter(f"*{s}*")]:
                await st.redis.delete(k)
