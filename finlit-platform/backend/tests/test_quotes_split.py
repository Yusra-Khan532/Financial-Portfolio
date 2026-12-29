"""The quote job splits its work so every run finishes inside its time limit (12 Nov 2026: with about 5,800 reports one run tried all of them at once and timed out
every time). A few companies at a time, no new company after the budget, the next run starts where this one stopped, and one company failing never stops the run."""
import asyncio

from finlit import worker


class FakeRedis:
    def __init__(self):
        self.kv = {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, ex=None):
        self.kv[k] = v


class FakeStore:
    def __init__(self, n, delay=0.01, broken=()):
        self.items = [(f"S{i:03d}", "consolidated") for i in range(n)]
        self.redis, self.delay, self.broken = FakeRedis(), delay, set(broken)
        self.seen, self.running, self.peak = [], 0, 0

    async def quote_symbols(self):
        return list(self.items)

    async def get_section(self, symbol, statement, section):
        self.running += 1
        self.peak = max(self.peak, self.running)
        try:
            self.seen.append(symbol)
            await asyncio.sleep(self.delay)
            if symbol in self.broken:
                raise RuntimeError("bad summary")
            return None              # no stored summary: nothing to patch, nothing to write
        finally:
            self.running -= 1


def test_a_run_stops_on_time_a_few_at_a_time_and_the_next_run_carries_on():
    store = FakeStore(100, delay=0.02)
    asyncio.run(worker.refresh_quotes(object(), store, budget_s=0.05))
    first = list(store.seen)
    assert 0 < len(first) < 100                                          # stopped on time, not all of them
    assert store.peak <= worker.QUOTES_AT_ONCE                           # never more than a few at once
    assert first[0] == "S000"
    store.seen.clear()
    asyncio.run(worker.refresh_quotes(object(), store, budget_s=0.05))
    assert store.seen[0] == f"S{len(first):03d}"                         # the next run starts with the first company not reached
    seen_all = set(first)
    for _ in range(30):
        seen_all |= set(store.seen)
        if len(seen_all) == 100:
            break
        store.seen.clear()
        asyncio.run(worker.refresh_quotes(object(), store, budget_s=0.05))
    assert len(seen_all) == 100                                          # every company is reached in turn


def test_without_a_budget_every_company_is_done_and_one_failing_company_does_not_stop_the_others():
    store = FakeStore(60, delay=0.001, broken={"S010"})
    assert asyncio.run(worker.refresh_quotes(object(), store)) == 0     # nothing to patch in this fake, but no exception
    assert len(store.seen) == 60 and store.peak <= worker.QUOTES_AT_ONCE


class PricedStore(FakeStore):
    """Every company has a stored summary and gets a new price, so each one is saved and followed up (live scores, screener numbers)."""
    def __init__(self, n, delay=0.002):
        super().__init__(n, delay=delay)
        self.saved = []

    async def get_section(self, symbol, statement, section):
        await asyncio.sleep(self.delay)
        self.seen.append(symbol)
        return ('{"quote": {"price": 100}}',)

    async def save_snapshot(self, symbol, statement, sections):
        self.saved.append(symbol)


class Client:
    async def get(self, path, params=None, timeout=None):
        return {"price": 101}


class VirtualClock:
    """The worker's time.monotonic, moved only by the work the fakes stand for: the budget is measured in simulated seconds, so a slow or busy
    runner never changes what the test sees (22 Dec 2026: on a loaded CI runner the 0.3 s wall-clock budget ran out before the first price, and
    "0 < len(store.saved)" failed on a PR that does not touch quotes)."""

    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def use(self, monkeypatch, module):
        import time as real
        monkeypatch.setattr(module, "time", type("T", (), {"monotonic": staticmethod(self.monotonic), "perf_counter": staticmethod(real.perf_counter),
                                                           "time": staticmethod(real.time)}))


class VirtualPricedStore(PricedStore):
    def __init__(self, n, clock, delay):
        super().__init__(n, delay=delay)
        self.clock = clock

    async def get_section(self, symbol, statement, section):
        self.clock.t += self.delay                     # the stored summary's read, in simulated seconds
        await asyncio.sleep(0)
        self.seen.append(symbol)
        return ('{"quote": {"price": 100}}',)


def _priced_run(monkeypatch, clock):
    from finlit import scorelive
    from finlit.screener import jobs as screener_jobs
    # a quote as market.quote gives it, with its trade time (asOf): the fallback guard of #899 never writes a timeless fallback price
    monkeypatch.setattr(worker.market, "quote", lambda payload, symbol: {"price": payload["price"], "asOf": "2026-11-17T10:00:00+05:30"})
    async def no_score(*a, **k):
        return None
    monkeypatch.setattr(scorelive, "apply_live_price", no_score)
    followed = []
    async def slow_follow_up(store, pairs):        # about a millisecond a company, like the real per-company screener update
        clock.t += 0.001 * len(pairs)
        await asyncio.sleep(0)
        followed.extend(s for s, _ in pairs)
        return len(pairs)
    monkeypatch.setattr(screener_jobs, "refresh_metrics_for", slow_follow_up)
    monkeypatch.setattr(worker, "QUOTES_SLICE", 50, raising=False)
    clock.use(monkeypatch, worker)
    return followed


def test_the_follow_up_of_each_price_is_inside_the_budget_and_none_is_lost(monkeypatch):
    """17 November 2026: the screener follow-up ran once after all ~3,000 prices and outside the 7-minute budget, so every run passed its 10-minute limit,
    was killed ("timeout") and the run's screener numbers were never stored. Now each slice is followed up before the next one starts."""
    clock = VirtualClock()
    followed = _priced_run(monkeypatch, clock)
    store = VirtualPricedStore(2000, clock, delay=0.01)
    budget = 0.3
    asyncio.run(worker.refresh_quotes(Client(), store, budget_s=budget))
    took = clock.t
    assert 0 < len(store.saved) < 2000                                    # stopped on time
    assert sorted(followed) == sorted(store.saved)                       # every saved price had its screener follow-up
    assert took < budget + 0.5                                            # ends about one slice after the budget, follow-up included


def test_a_price_saved_as_its_time_runs_out_still_gets_its_follow_up(monkeypatch):
    """A company's update is cut off after QUOTES_COMPANY_S (asyncio.wait_for). Cut off inside its save, the price could be stored while the company
    was never handed to the follow-up, so its screener numbers stayed on the old price until its next change (22 Dec 2026). The company is handed to
    the follow-up before the save: a follow-up for a save that did not happen only recomputes the numbers from the price held."""
    clock = VirtualClock()
    followed = _priced_run(monkeypatch, clock)
    monkeypatch.setattr(worker, "QUOTES_COMPANY_S", 0.05, raising=False)

    class SlowSaveStore(VirtualPricedStore):
        async def save_snapshot(self, symbol, statement, sections):
            self.saved.append(symbol)                  # the write has reached the database ...
            if symbol == "S001":
                await asyncio.sleep(1)                 # ... and the reply comes too late: the company's time runs out here
    store = SlowSaveStore(3, clock, delay=0.001)
    asyncio.run(worker.refresh_quotes(Client(), store, budget_s=10))
    assert "S001" in store.saved and "S001" in followed               # stored, and followed up although the save was cut off
    assert sorted(followed) == sorted(store.saved)

