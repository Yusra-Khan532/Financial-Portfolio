"""Task #920: the crawler pages' memory drops its oldest entries, not everything, and the ETF list is refreshed behind the visitor."""
import asyncio
import time
from types import SimpleNamespace

import pytest

from finlit import disclosure, etf, fundcheck_api, seo
from waits import settled


@pytest.fixture(autouse=True)
def empty():
    seo._cache.clear()
    yield
    seo._cache.clear()


# ------------------------------------------------------------------------------------------------ the page memory
def test_a_crawl_of_every_company_drops_the_oldest_and_keeps_the_company_list():
    seo.remember("dir:all", {"a": []}, 3600.0)
    most = 0
    for i in range(7600):                                     # every company and fund address, one after the other
        seo.remember(f"C{i}", (f"Company {i}", None))
        most = max(most, len(seo._cache))
    assert most == seo.PAGE_LIMIT + 1 == 4001                 # never more than before (4,001), the list included
    assert seo.recall("dir:all") == (True, {"a": []})
    assert seo.recall("C7599")[0] and seo.recall("C4100")[0] and not seo.recall("C0")[0]
    held = [int(k[1:]) for k in seo._cache if k != "dir:all"]
    assert held == list(range(7600 - len(held), 7600)) and len(held) >= 3600    # the youngest, with no gap


def test_entries_whose_time_is_over_go_before_older_ones_still_good(monkeypatch):
    seo.remember("OLD", ("Old", None), 3600.0)
    for i in range(seo.PAGE_LIMIT - 1):
        seo.remember(f"S{i}", ("Short", None), 10.0)
    now = time.monotonic()
    monkeypatch.setattr(seo.time, "monotonic", lambda: now + 60)
    seo.remember("NEW", ("New", None))
    assert set(seo._cache) == {"OLD", "NEW"}


def test_an_entry_kept_again_is_young_again_and_ends_with_its_own_time(monkeypatch):
    seo.remember("FIRST", ("a", None))
    for i in range(seo.PAGE_LIMIT - 1):
        seo.remember(f"C{i}", ("b", None))
    seo.remember("FIRST", ("c", None))
    assert len(seo._cache) == seo.PAGE_LIMIT                  # replacing an entry makes no room and drops nothing
    seo.remember("MORE", ("d", None))
    assert seo.recall("FIRST") == (True, ("c", None)) and not seo.recall("C0")[0]
    seo.remember("dir:all", {}, 3600.0)
    now = time.monotonic()
    monkeypatch.setattr(seo.time, "monotonic", lambda: now + 601)
    assert seo.recall("FIRST") == (False, None) and seo.recall("dir:all")[0]
    monkeypatch.setattr(seo.time, "monotonic", lambda: now + 3601)
    assert seo.recall("dir:all") == (False, None)             # pinned is not for ever


# ------------------------------------------------------------------------------------------------ the ETF rows
class Rows:
    """Stands in for etf._build_rows: counts the builds and lets a test hold one open."""
    def __init__(self):
        self.calls, self.gate, self.fail = 0, asyncio.Event(), False
        self.gate.set()

    async def __call__(self, app, gen=0):
        self.calls += 1
        n = self.calls
        await self.gate.wait()
        if self.fail:
            raise RuntimeError("the database is busy")
        return {"at": time.time(), "n": n, "rows": [], "by": {}}


@pytest.fixture
def app():
    async def delete(key):
        return 1
    return SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(pool=None, redis=SimpleNamespace(delete=delete))))


@pytest.fixture
def rows(monkeypatch):
    r = Rows()
    monkeypatch.setattr(etf, "_build_rows", r)
    return r


def _age(app, seconds, name="etf_cache"):
    getattr(app.state, name)["at"] = time.time() - seconds


async def _settle(app, name="etf_cache"):
    await asyncio.gather(getattr(app.state, name + "_task"), return_exceptions=True)
    await asyncio.sleep(0)


async def test_many_first_visitors_share_one_build(app, rows):
    got = await asyncio.gather(*(etf._load(app) for _ in range(20)))
    assert rows.calls == 1 and {g["n"] for g in got} == {1}


async def test_an_older_copy_answers_at_once_while_one_rebuild_runs(app, rows):
    await etf._load(app)
    _age(app, etf.CACHE_SECONDS + 1)
    rows.gate.clear()
    got = await settled(asyncio.gather(*(etf._load(app) for _ in range(20))))   # nobody waits for the rebuild held open here (it would hang)
    assert {g["n"] for g in got} == {1}
    await asyncio.sleep(0)
    assert rows.calls == 2
    rows.gate.set()
    await _settle(app)
    assert (await etf._load(app))["n"] == 2 and rows.calls == 2


async def test_a_copy_past_the_second_limit_is_not_served_without_asking(app, rows):
    await etf._load(app)
    _age(app, etf.STALE_SECONDS + 1)
    assert (await etf._load(app))["n"] == 2


@pytest.mark.parametrize("age", [etf.CACHE_SECONDS + 1, etf.STALE_SECONDS + 1])
async def test_a_failed_rebuild_keeps_the_copy_is_logged_and_waits_before_the_next_try(app, rows, caplog, age):
    await etf._load(app)
    _age(app, age)
    rows.fail = True
    assert (await etf._load(app))["n"] == 1
    await _settle(app)
    assert "etf_cache not rebuilt" in caplog.text
    for _ in range(5):
        assert (await etf._load(app))["n"] == 1
    assert rows.calls == 2                                    # not a new try for every visitor
    rows.fail = False
    app.state.etf_cache_failed -= etf.RETRY_SECONDS + 1
    await etf._load(app)
    await _settle(app)
    assert (await etf._load(app))["n"] == 3


async def test_the_first_read_of_a_process_still_fails_when_there_is_nothing_to_serve(app, rows):
    rows.fail = True
    with pytest.raises(RuntimeError):
        await etf._load(app)
    rows.fail = False
    assert (await etf._load(app))["n"] == 2                   # and the next visitor tries again


async def test_a_checked_premium_drops_the_copy_at_once_even_during_a_rebuild(app, rows):
    await etf._load(app)
    _age(app, etf.CACHE_SECONDS + 1)
    rows.gate.clear()
    await etf._load(app)
    await asyncio.sleep(0)
    old = app.state.etf_cache_task                            # build 2 read its rows before the check
    await fundcheck_api._forget(app)
    rows.gate.set()
    assert (await etf._load(app))["n"] == 3
    await old
    assert app.state.etf_cache["n"] == 3 and (await etf._load(app))["n"] == 3


async def test_one_visitor_leaving_does_not_end_the_build_for_the_others(app, rows):
    rows.gate.clear()
    a, b = asyncio.create_task(etf._load(app)), asyncio.create_task(etf._load(app))
    await asyncio.sleep(0)
    a.cancel()
    await asyncio.sleep(0)
    rows.gate.set()
    assert (await b)["n"] == 1 and rows.calls == 1


# ------------------------------------------------------------------------------------------------ the expense ratios
async def test_expense_ratios_are_refreshed_behind_the_visitor_and_survive_a_failed_read(app, monkeypatch):
    calls, fail = [], [False]

    async def ters(pool, isins):
        calls.append(list(isins))
        if fail[0]:
            raise RuntimeError("busy")
        return {i: {"value": 0.1 * len(calls), "asOf": "2026-12-21"} for i in isins}

    monkeypatch.setattr(disclosure, "etf_ters", ters)
    want = [{"isin": "INF000X01012"}]
    assert (await etf._ters(app, want))["INF000X01012"]["value"] == 0.1
    _age(app, etf.TER_SECONDS + 1, "etf_ters")
    fail[0] = True
    assert (await etf._ters(app, want))["INF000X01012"] == {"value": 0.1, "asOf": "2026-12-21"}   # the held figure with its own date
    await _settle(app, "etf_ters")
    assert (await etf._ters(app, want))["INF000X01012"]["value"] == 0.1 and len(calls) == 2


async def test_no_expense_ratio_copy_and_a_failed_read_gives_the_reason(app, monkeypatch):
    async def ters(pool, isins):
        raise RuntimeError("busy")
    monkeypatch.setattr(disclosure, "etf_ters", ters)
    assert (await etf._ters(app, [{"isin": "X"}]))["X"] == {"unavailable": "The expense ratio could not be read right now."}
