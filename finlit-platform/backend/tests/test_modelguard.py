"""The model guard: distinct-company budgets, the per-minute crawl limit, trap addresses, and stepping aside when Redis fails."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import modelguard
from finlit.modelguard import ModelGuardMiddleware


T0 = datetime(2026, 12, 23, 12, 0, 30, tzinfo=timezone.utc).timestamp()     # mid-minute, mid-day (UTC)


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """The guard's clock held still for every test (26 Dec 2026, the coordinator): its per-minute key (time.time) and its daily key (_day, UTC)
    read this, so no result depends on a real minute or midnight turning while the calls run. A test moves it on purpose with clock["t"] += 60."""
    state = {"t": T0}
    monkeypatch.setattr(modelguard, "time", SimpleNamespace(time=lambda: state["t"]))
    monkeypatch.setattr(modelguard, "_day", lambda: datetime.fromtimestamp(state["t"], timezone.utc).strftime("%Y%m%d"))
    monkeypatch.setattr(modelguard, "seconds_to_midnight", lambda: 86400 - int(state["t"]) % 86400 + 1)
    return state


@pytest.fixture(autouse=True)
def room(monkeypatch):
    """The switch guard_visitor_room as last read: off, as it ships, unless a test turns it on."""
    state = {"on": False}
    monkeypatch.setattr(modelguard, "_room", state)
    return state


class FakeRedis:
    def __init__(self):
        self.sets, self.nums, self.keys, self.left, self.counts, self.seen = {}, {}, {}, {}, {}, {}

    async def get(self, k):
        return self.keys.get(k)

    async def ttl(self, k):
        return self.left.get(k, -2)

    async def exists(self, k):
        return int(k in self.keys)

    async def set(self, k, v, ex=None):
        self.keys[k], self.left[k] = v, ex

    async def srem(self, k, v):
        self.sets.get(k, set()).discard(v)

    def pipeline(self, transaction=False):
        return Pipe(self)


class Pipe:
    def __init__(self, r):
        self.r, self.ops = r, []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def sadd(self, k, v):
        self.ops.append(lambda k=k, v=v: (int(v not in self.r.sets.setdefault(k, set())), self.r.sets[k].add(v))[0])

    def scard(self, k):
        self.ops.append(lambda: len(self.r.sets.get(k, ())))

    def incr(self, k):
        def f():
            self.r.nums[k] = self.r.nums.get(k, 0) + 1
            return self.r.nums[k]
        self.ops.append(f)

    def hincrby(self, k, f, n):
        self.ops.append(lambda: self.r.counts.update({f: self.r.counts.get(f, 0) + n}))

    def pfadd(self, k, who):
        self.ops.append(lambda: self.r.seen.setdefault(k.rsplit(":", 1)[1], set()).add(who))

    def expire(self, k, s):
        self.ops.append(lambda: 1)

    async def execute(self):
        return [op() for op in self.ops]


def make(redis, budget=None):
    if budget:
        modelguard.BUDGET.update(budget)
    app = FastAPI()
    app.state.limiter = type("L", (), {"redis": redis})()

    @app.get("/api/stocks/{symbol}")
    async def one(symbol: str):
        return {"symbol": symbol}

    @app.get("/api/stocks/{symbol}/price")
    async def price(symbol: str):
        return {"p": 1}

    @app.get("/api/stocks/_all")
    async def trap():
        return {"status": "not_found"}

    app.add_middleware(ModelGuardMiddleware, cookie="fl_session")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def test_a_visitor_opening_many_new_companies_is_slowed_but_repeats_are_free():
    saved = dict(modelguard.BUDGET)
    try:
        c = make(FakeRedis(), {"visitor": (100, 3)})
        for s in ("A", "B", "C"):
            assert (await c.get(f"/api/stocks/{s}")).status_code == 200
        slow = await c.get("/api/stocks/D")
        assert slow.status_code == 429 and int(slow.headers["retry-after"]) >= 1 and slow.json()["status"] == "rate_limited"
        assert (await c.get("/api/stocks/A")).status_code == 200            # already opened: free
        assert (await c.get("/api/stocks/D/price")).status_code == 200      # market data is not counted
    finally:
        modelguard.BUDGET.update(saved)


async def test_the_daily_budget_counts_distinct_companies_and_a_blocked_one_is_not_counted():
    saved = dict(modelguard.BUDGET)
    try:
        r = FakeRedis()
        c = make(r, {"visitor": (2, 50)})
        assert [(await c.get(f"/api/stocks/{s}")).status_code for s in ("A", "B", "C", "A")] == [200, 200, 429, 200]
        assert all("C" not in v for v in r.sets.values())
    finally:
        modelguard.BUDGET.update(saved)


async def test_a_trap_address_flags_the_client_and_lowers_its_budget():
    saved = dict(modelguard.BUDGET)
    try:
        r = FakeRedis()
        c = make(r, {"visitor": (100, 50), "flagged": (1, 50)})
        assert (await c.get("/api/stocks/_all")).status_code == 200         # the app answers; the client is now marked
        assert any(k.startswith("mg:flag:") for k in r.keys)
        assert (await c.get("/api/stocks/A")).status_code == 200
        assert (await c.get("/api/stocks/B")).status_code == 429
    finally:
        modelguard.BUDGET.update(saved)


async def test_the_guard_steps_aside_when_redis_fails():
    class Broken(FakeRedis):
        def pipeline(self, transaction=False):
            raise RuntimeError("down")

        async def exists(self, k):
            raise RuntimeError("down")

    assert (await make(Broken()).get("/api/stocks/A")).status_code == 200


# ---------------------------------------------------------------------------------------------------- the switch guard_visitor_room (task #720)

V4, V6, MEMBER = "49.36.10.20", "2409:4000:1:2::9", {"cookie": "fl_session=made-up"}


def at_address(redis, ip):
    c = make(redis)
    c._transport = httpx.ASGITransport(app=c._transport.app, client=(ip, 1))
    return c


async def allowed(redis, ip, n, headers=None):
    """How many different companies out of n open, with the per-minute limit out of the way."""
    c, ok = at_address(redis, ip), 0
    for i in range(n):
        redis.nums.clear()
        ok += (await c.get(f"/api/stocks/S{i}", headers=headers)).status_code == 200
    return ok


async def in_a_minute(ip, n):
    r = FakeRedis()
    c = at_address(r, ip)
    return sum([(await c.get(f"/api/stocks/S{i}")).status_code == 200 for i in range(n)])


def test_the_numbers():
    assert modelguard.BUDGET == {"visitor": (300, 40), "member": (1500, 90), "flagged": (30, 4)} and modelguard.FLAG_SECONDS == 7 * 86400
    assert modelguard.ROOM_VISITOR == (1000, 120) and modelguard.ROOM_FLAG_SECONDS == 86400


async def test_only_a_visitor_s_ipv4_address_gets_more_and_only_while_the_switch_is_on(room):
    for on, visitor in ((False, 300), (True, 1000), (False, 300)):
        room["on"] = on
        assert await allowed(FakeRedis(), V4, 1010) == visitor
        assert await allowed(FakeRedis(), V6, 1010) == 300
        assert await allowed(FakeRedis(), V4, 1510, MEMBER) == 1500


async def test_new_companies_a_minute(room):
    # the clock is held still (fixture clock): exactly one minute's allowance. It allowed "either one allowance or two", and 65 is a correct count
    # when the minute turns part-way through, so it failed in CI (26 Dec 2026, #2706's run)
    for on, v4 in ((False, 40), (True, 120)):
        room["on"] = on
        assert await in_a_minute(V4, 130) == v4 and await in_a_minute(V6, 130) == 40


@pytest.mark.parametrize("on, ip, burst", [(False, V4, 40), (True, V4, 120), (True, V6, 40)])
async def test_a_minute_turning_after_n_calls_starts_exactly_one_more_allowance(room, clock, on, ip, burst):
    room["on"] = on
    r = FakeRedis()
    c = at_address(r, ip)
    n = burst + 10                                                      # the first minute is used up before it turns
    first = sum([(await c.get(f"/api/stocks/A{i}")).status_code == 200 for i in range(n)])
    clock["t"] += 60                                                    # the minute turns
    second = sum([(await c.get(f"/api/stocks/B{i}")).status_code == 200 for i in range(n)])
    assert (first, second) == (burst, burst)
    clock["t"] += 20                                                    # 12:01:50, the same minute: no third allowance
    assert (await c.get("/api/stocks/C0")).status_code == 429


async def test_the_retry_after_is_the_rest_of_the_held_minute():
    saved = dict(modelguard.BUDGET)
    try:
        c = make(FakeRedis(), {"visitor": (100, 1)})
        assert (await c.get("/api/stocks/A")).status_code == 200
        slow = await c.get("/api/stocks/B")
        assert slow.status_code == 429 and slow.headers["retry-after"] == "30"     # T0 is 30 s into its minute
    finally:
        modelguard.BUDGET.update(saved)


async def test_a_trap_holds_a_shared_address_for_a_day_while_the_switch_is_on_and_a_week_otherwise(room):
    for on, ip, seconds in ((False, V4, 7 * 86400), (True, V4, 86400), (True, V6, 7 * 86400)):
        room["on"], r = on, FakeRedis()
        await at_address(r, ip).get("/api/stocks/_all")
        assert list(r.left.values()) == [seconds], (on, ip)
        assert await allowed(r, ip, 40) == 30, (on, ip)               # and it is held at once


async def test_a_mark_from_before_the_switch_holds_a_shared_address_on_its_first_day_only(room):
    r = FakeRedis()
    await at_address(r, V4).get("/api/stocks/_all")
    key = next(iter(r.left))
    room["on"] = True
    r.left[key] = 7 * 86400 - 3600                                      # set an hour ago
    assert await allowed(r, V4, 40) == 30
    r.sets.clear()
    r.left[key] = 5 * 86400                                             # set two days ago
    assert await allowed(r, V4, 40) == 40
    room["on"] = False                                                  # switched off again: what is left of it counts again
    r.sets.clear()
    assert await allowed(r, V4, 40) == 30


class Pool:
    """A store whose switch answers `value`; None: the database cannot be read."""
    def __init__(self, value):
        self.value, self.reads, self.pool = value, 0, self

    def acquire(self, timeout=None):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def fetchval(self, sql, name):
        self.reads += 1
        assert name == "guard_visitor_room"
        if self.value is None:
            raise RuntimeError("down")
        return self.value


async def test_a_page_never_starts_a_read_of_the_switch():
    """A read started by a request held a database connection just when the page asked for one (CI, 23 Dec 2026)."""
    c, store = at_address(FakeRedis(), V4), Pool(True)
    c._transport.app.state.store = store
    assert (await c.get("/api/stocks/A")).status_code == 200
    await asyncio.sleep(0)                                              # a read left for later would start here
    await asyncio.sleep(0)
    assert store.reads == 0


async def test_the_switch_is_read_on_its_own_clock_and_a_failed_read_keeps_the_last_answer(monkeypatch):
    assert modelguard.ROOM_READ_SECONDS == 20
    monkeypatch.setattr(modelguard, "ROOM_READ_SECONDS", 0)
    store = Pool(True)
    keeper = asyncio.create_task(modelguard.keep_room(store))
    try:
        for value, on in ((True, True), (None, True), (False, False), (None, False), (True, True)):
            store.value, seen = value, store.reads
            while store.reads < seen + 2:                              # one whole read with this value
                await asyncio.sleep(0)
            assert modelguard.room_on() is on, value
    finally:
        keeper.cancel()


async def test_every_refusal_is_counted_by_reader_and_reason_and_no_address_is_kept():
    saved = dict(modelguard.BUDGET)
    try:
        modelguard.BUDGET.update({"visitor": (2, 50), "member": (50, 1), "flagged": (0, 50)})
        r = FakeRedis()
        assert await allowed(r, V4, 5) == 2 and await allowed(r, "49.36.10.21", 3) == 2 and await allowed(r, V6, 3) == 2
        assert await allowed(r, "49.36.10.22", 3, {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"}) == 2
        c = at_address(r, "49.36.10.23")
        r.nums.clear()
        assert [(await c.get(f"/api/stocks/S{i}", headers=MEMBER)).status_code for i in range(2)] in ([200, 429], [200, 200])   # 200 twice only if the minute turned
        r.counts.pop("member|minute", None)
        await at_address(r, "49.36.10.24").get("/api/stocks/_all")
        assert await allowed(r, "49.36.10.24", 1) == 0
        assert r.counts == {"visitor4|day": 4, "visitor6|day": 1, "bot|day": 1, "flagged|day": 1}
        assert len(r.seen["visitor4"]) == 2 and not any(ip in str(r.seen) for ip in ("49.36", "2409"))
    finally:
        modelguard.BUDGET.update(saved)


async def test_a_count_that_fails_changes_nothing_for_the_reader(monkeypatch):
    c = make(FakeRedis())
    monkeypatch.setitem(modelguard.BUDGET, "visitor", (1, 50))
    monkeypatch.setattr(Pipe, "hincrby", lambda self, *a: self.ops.append(lambda: 1 / 0))
    assert [(await c.get(f"/api/stocks/{s}")).status_code for s in ("A", "B")] == [200, 429]
