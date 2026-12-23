"""Task #631 SI1 (UI/UX audit, 9 Dec 2026): "Superinvestors shows 'Loading the tracked investors…' on a near-empty page for about 10 seconds". On live on
10 Dec the first /api/superinvestors call after the hour took 11.8 s to its first byte and the next 0.5 s: the answer expired after an hour and the
next visitor waited for the build. Now an answer up to a day old is sent at once while one rebuild runs in the background."""
import asyncio
import time

from finlit import jsonx
import pytest

from finlit import superinvestors as si


def built(seconds_ago: float, tag: str) -> dict:
    return {"builtAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - seconds_ago)), "tag": tag}


class Redis:
    def __init__(self, value=None):
        self.value, self.sets = value, []

    async def get(self, key):
        return jsonx.dumps(self.value) if self.value is not None else None

    async def set(self, key, raw, ex=None):
        self.value = si._decode(raw)   # the copy is stored gzip-compressed since 11 Dec 2026
        self.sets.append((key, ex))


class App:
    def __init__(self, redis):
        self.state = type("S", (), {})()
        self.state.store = type("St", (), {"redis": redis})()


@pytest.fixture
def builds(monkeypatch):
    calls = []

    async def load(app, slow=0.0):
        calls.append(1)
        await asyncio.sleep(0.05)
        return built(0, f"new{len(calls)}")

    monkeypatch.setattr(si, "_load", load)
    monkeypatch.setattr(si, "_mem", (0.0, None))
    monkeypatch.setattr(si, "_refresh", None)
    return calls


async def settle():
    if si._refresh is not None:
        await si._refresh


async def test_an_answer_past_the_hour_is_sent_at_once_and_rebuilt_once_in_the_background(builds):
    redis = Redis(built(2 * 3600, "old"))
    app = App(redis)
    first = await asyncio.gather(*(si.data(app) for _ in range(5)))     # five visitors at once
    # nobody waited for the build (before: every one waited for it): all five answered while the one rebuild (0.05 s) was still running. Checked on
    # the rebuild itself, not on a wall-clock limit (was < 0.04 s), so a loaded CI runner cannot fail it.
    assert si._refresh is not None and not si._refresh.done()
    assert {d["tag"] for d in first} == {"old"}
    await settle()
    assert len(builds) == 1                                             # one rebuild, not five
    assert (await si.data(app))["tag"] == "new1"
    assert redis.sets == [(si.CACHE_KEY, si.COPY_SECONDS)]              # kept a week (task #915), so the next expiry is not a wait either


async def test_a_fresh_answer_is_not_rebuilt(builds):
    app = App(Redis(built(600, "fresh")))
    assert (await si.data(app))["tag"] == "fresh"
    await settle()
    assert builds == []


async def test_with_nothing_stored_or_an_answer_over_a_day_old_the_visitor_waits_for_the_build(builds):
    assert (await si.data(App(Redis())))["tag"] == "new1"
    si._mem = (0.0, None)
    assert (await si.data(App(Redis(built(2 * 86400, "too old")))))["tag"] == "new2"
    si._mem = (0.0, None)
    assert (await si.data(App(Redis({"tag": "no build time"}))))["tag"] == "new3"   # an older stored shape without builtAt is built again


async def test_a_newer_answer_another_process_stored_is_taken_without_building(builds):
    redis = Redis(built(2 * 3600, "old"))
    app = App(redis)
    assert (await si.data(app))["tag"] == "old"
    redis.value = built(60, "from another process")
    await settle()
    assert builds == []
    assert (await si.data(app))["tag"] == "from another process"


async def test_a_failed_background_build_keeps_the_last_answer(builds, monkeypatch):
    async def broken(app):
        raise RuntimeError("database away")
    monkeypatch.setattr(si, "_load", broken)
    app = App(Redis(built(2 * 3600, "old")))
    assert (await si.data(app))["tag"] == "old"
    await settle()                                                      # the failure is logged, not raised
    assert (await si.data(app))["tag"] == "old"


def test_age_of():
    assert 3590 < si.age_of(built(3600, "x")) < 3610
    assert si.age_of({}) == float("inf") and si.age_of(None) == float("inf") and si.age_of({"builtAt": "not a time"}) == float("inf")


# ---------------------------------------------------------------- task #915: what a crawler page reads (held)
class Shared(Redis):
    """Redis with the one-build-at-a-time mark, and a read slow enough for two crawlers to meet."""
    def __init__(self, value=None):
        super().__init__(value)
        self.marks, self.touched = {}, 0

    async def get(self, key):
        await asyncio.sleep(0.02)
        return await super().get(key)

    async def set(self, key, raw, ex=None, nx=False):
        if key != si.CRAWL_BUILD_KEY:
            return await super().set(key, raw, ex)
        if nx and key in self.marks:
            return None
        self.marks[key] = ex
        return True

    async def touch(self, key):
        self.touched += 1


@pytest.fixture
def fresh_clock(monkeypatch):
    monkeypatch.setattr(si, "_touched", [float("-inf")])


async def test_crawlers_arriving_together_all_get_the_stored_copy(builds, fresh_clock):
    app = App(Shared(built(600, "copy")))
    got = await asyncio.gather(*(si.held(app) for _ in range(4)))
    assert [d and d["tag"] for d in got] == ["copy"] * 4                # before: the first alone; the others were told there was none
    assert builds == [] and si._refresh is None and app.state.store.redis.touched == 1     # a crawler's read keeps the copy too


async def test_a_day_old_copy_is_used_and_one_build_starts_behind_it(builds, fresh_clock):
    redis = Shared(built(3 * 86400, "three days old"))
    app = App(redis)
    assert (await si.held(app))["tag"] == "three days old"              # its prices carry their own day on the page
    await si.held(app)
    await settle()
    assert len(builds) == 1 and redis.marks == {si.CRAWL_BUILD_KEY: si.CRAWL_BUILD_S}
    assert (await si.held(app))["tag"] == "new1"


async def test_with_no_copy_a_crawler_never_waits_and_the_next_one_has_the_list(builds, fresh_clock):
    redis = Shared()
    app = App(redis)
    assert await si.held(app) is None and si._refresh is not None and not si._refresh.done()     # answered while the build still ran
    assert await si.held(app) is None
    await settle()
    assert len(builds) == 1 and (await si.held(app))["tag"] == "new1"


async def test_another_process_building_is_not_joined_and_no_redis_starts_nothing(builds, fresh_clock):
    redis = Shared()
    redis.marks[si.CRAWL_BUILD_KEY] = 600
    assert await si.held(App(redis)) is None and si._refresh is None
    assert await si.held(App(None)) is None and si._refresh is None
    assert builds == []


async def test_a_crawler_does_not_wait_for_a_visitor_s_build(builds, fresh_clock):
    app = App(Shared())
    visitor = asyncio.create_task(si.data(app))
    await asyncio.sleep(0.03)                                           # the visitor found no copy and is building
    assert si._building and await si.held(app) is None and not visitor.done()
    assert (await visitor)["tag"] == "new1" and not si._building and len(builds) == 1
