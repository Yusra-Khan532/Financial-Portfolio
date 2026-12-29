"""The results pages keep at most RESULTS_QUARTERS_KEPT quarters in the website process (22 Dec 2026, memory headroom).

finlit/results.py keeps one Entry per quarter a visitor opens (the calendar, the results pages, a sector page): the whole market's rows for that
quarter. They were refreshed by their TTL and never evicted (only a reset cleared them), so every past quarter browsed stayed in memory for the
life of the process; launch-day browsing would multiply it. Now the least recently used quarter goes once more than RESULTS_QUARTERS_KEPT are kept,
except the two latest quarters (what the pages ask most), which always stay. A quarter that was let go is simply built again when asked."""
import asyncio
from datetime import date

import pytest

from finlit import results


@pytest.fixture
def fake_build(monkeypatch):
    built = []

    async def _built(store, qkey, force=False):
        built.append(qkey)
        return results.Entry(results.quarter_info(results.parse_quarter(qkey)), [{"symbol": "AAA"}], [])
    monkeypatch.setattr(results, "_built", _built)
    results.reset()
    yield built
    results.reset()


def qk(y, m):
    return results.quarter_key(results.quarter_end(y, m))


QUARTERS = [qk(2024, 3), qk(2024, 6), qk(2024, 9), qk(2024, 12), qk(2025, 3), qk(2025, 6), qk(2025, 9), qk(2025, 12), qk(2026, 3), qk(2026, 6)]


def test_no_more_than_the_cap_and_the_two_latest_always_stay(fake_build, monkeypatch):
    monkeypatch.setattr(results, "QUARTERS_KEPT", 4)

    async def scenario():
        for q in reversed(QUARTERS):                  # the latest first, as a visitor going back in time
            await results.get_entry(None, q)
        assert len(results._entries) == 4
        assert QUARTERS[-1] in results._entries and QUARTERS[-2] in results._entries      # the two latest are pinned
        assert QUARTERS[0] in results._entries        # the most recently opened stays
        assert QUARTERS[2] not in results._entries    # an older one, least recently used, went
    asyncio.run(scenario())


def test_a_quarter_used_again_is_kept_and_one_let_go_is_built_again(fake_build, monkeypatch):
    monkeypatch.setattr(results, "QUARTERS_KEPT", 4)

    async def scenario():
        for q in QUARTERS[:6]:
            await results.get_entry(None, q)
        await results.get_entry(None, QUARTERS[2])    # used again: it moves to the newest end
        for q in QUARTERS[6:8]:                       # two newer quarters: QUARTERS[3] and [4] (least recently used) go, not [2]
            await results.get_entry(None, q)
        assert QUARTERS[2] in results._entries and QUARTERS[3] not in results._entries and len(results._entries) == 4
        for q in QUARTERS[8:]:                        # two more: now [2] is the least recently used unpinned quarter, and it goes
            await results.get_entry(None, q)
        assert QUARTERS[2] not in results._entries and len(results._entries) == 4
        before = fake_build.count(QUARTERS[0])
        e = await results.get_entry(None, QUARTERS[0])    # let go earlier: built again, served as before
        assert e.rows == [{"symbol": "AAA"}] and fake_build.count(QUARTERS[0]) == before + 1
        assert len(results._entries) == 4
    asyncio.run(scenario())


def test_the_default_cap_and_its_floor(monkeypatch):
    monkeypatch.delenv("RESULTS_QUARTERS_KEPT", raising=False)
    assert results.quarters_kept() == 6
    monkeypatch.setenv("RESULTS_QUARTERS_KEPT", "1")
    assert results.quarters_kept() == 2                # never below the two pinned quarters
    monkeypatch.setenv("RESULTS_QUARTERS_KEPT", "bad")
    assert results.quarters_kept() == 6


def test_a_background_refresh_does_not_grow_past_the_cap(fake_build, monkeypatch):
    monkeypatch.setattr(results, "QUARTERS_KEPT", 3)

    async def probe(store, today):
        return {"changed": True}
    monkeypatch.setattr(results, "_probe", probe)

    async def scenario():
        for q in QUARTERS[-5:]:
            await results.get_entry(None, q)
        for q in list(results._entries):
            await results._refresh_entry(None, q)
        await results._refresh_entry(None, QUARTERS[0])   # a refresh for a quarter no longer kept (it was let go meanwhile)
        assert len(results._entries) <= 3 and QUARTERS[-1] in results._entries and QUARTERS[-2] in results._entries
    asyncio.run(scenario())
