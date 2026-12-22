"""For #899 (22 Dec 2026, the coordinator's option 3): the FinEdge capture had made no call since 21 Dec 00:41 UTC. Every pass was "held for site"
(5,943 s on 21 Dec, 7,393 s on 22 Dec, 0 calls) because it waited, with no time cap, while the bulk loader's flag said a visitor waited on a report,
and with a steady stream of on-demand builds the flag never dropped. Now the visitor lane marks each live FinEdge call while it is on the wire
(finedge.LIVE_SET) and the capture gives way per request: nothing is sent while a live call is in flight; with builds queued but no call on the wire
it makes progress; a throttle while live calls are in flight costs it a minute. The owner's rule (the capture never delays a live call) stands."""
import asyncio
import time

import httpx
import pytest

from finlit import finedge_capture as fc
from finlit.finedge import LIVE_SET, FinEdgeClient, LiveUnknown, fixture_transport, live_client, live_in_flight
from test_finedge_capture import TODAY, _client, _reset, _symbols_and_fixtures
from test_integration import make_settings, store  # noqa: F401


class FakeRedis:
    """The sorted-set calls live marks use."""
    def __init__(self):
        self.z = {}

    async def zadd(self, key, mapping):
        self.z.setdefault(key, {}).update(mapping)

    async def zrem(self, key, member):
        self.z.get(key, {}).pop(member, None)

    async def zremrangebyscore(self, key, lo, hi):
        hi = float(hi)
        for m in [m for m, s in self.z.get(key, {}).items() if s <= hi]:
            del self.z[key][m]

    async def zrange(self, key, a, b, withscores=False):
        items = sorted(self.z.get(key, {}).items(), key=lambda kv: kv[1])[a:b + 1]
        return items if withscores else [m for m, _ in items]

    async def zcard(self, key):
        return len(self.z.get(key, {}))


async def test_a_live_call_is_marked_while_on_the_wire_and_unmarked_after():
    r, seen = FakeRedis(), []

    async def handler(request):
        seen.append(await live_in_flight(r))                                  # what the capture would see during the call
        return fixture_transport().handle_request(request)
    c = live_client(FinEdgeClient(make_settings(), transport=httpx.MockTransport(handler), routed=False), r)
    async with c:
        await c.get("/company-profile/RELIANCE")
    assert seen and seen[0][0] == 1 and seen[0][1] > time.time()
    assert await live_in_flight(r) == (0, None)                               # gone once the answer is in


async def test_a_dead_mark_expires_by_its_own_deadline_and_a_broken_redis_counts_as_nothing():
    r = FakeRedis()
    await r.zadd(LIVE_SET, {"dead": time.time() - 1, "live": time.time() + 20})
    n, first = await live_in_flight(r)
    assert n == 1 and first > time.time()

    class Broken:
        async def zremrangebyscore(self, *a):
            raise RuntimeError("down")
    with pytest.raises(LiveUnknown):
        await live_in_flight(Broken())
    with pytest.raises(LiveUnknown):
        await live_in_flight(None)


async def test_redis_down_the_capture_holds_and_a_live_call_is_never_blocked_by_the_mark():
    t = {"now": 0.0}

    class C:
        async def live_check(self):
            raise LiveUnknown("down")

    async def sleep(x):
        t["now"] += x
    assert await fc.site_first(C(), deadline=30, clock=lambda: t["now"], sleep=sleep) == 30     # holds to the run's deadline, sends nothing
    assert await fc._live_now(C()) is True

    class Down:
        async def zadd(self, *a, **k):
            raise RuntimeError("down")

        async def zrem(self, *a, **k):
            raise RuntimeError("down")
    c = FinEdgeClient(make_settings(), transport=httpx.MockTransport(lambda r: fixture_transport().handle_request(r)), routed=False)
    live_client(c, Down())
    async with c:
        assert await c.get("/company-profile/RELIANCE")                        # the visitor's call goes through all the same


async def test_the_owners_rule_nothing_is_sent_while_a_live_call_is_in_flight_then_one_goes():
    t = {"now": 0.0}

    class C:
        async def live_check(self):
            return (1, None) if t["now"] < 5 else (0, None)                   # a live call on the wire for 5 seconds
    c = C()

    async def sleep(x):
        t["now"] += x
    held = await fc.site_first(c, deadline=1000, clock=lambda: t["now"], sleep=sleep)
    assert held == 5.0


async def test_builds_queued_with_no_live_call_on_the_wire_do_not_hold_the_capture():
    class C:
        async def yield_to(self):                                             # the bulk loader's flag: up the whole time (steady builds)
            return True

        async def live_check(self):
            return (0, None)
    assert await fc.site_first(C(), deadline=1000, clock=time.monotonic, sleep=asyncio.sleep) == pytest.approx(0, abs=0.05)


@pytest.mark.integration
async def test_with_steady_builds_but_no_live_call_the_capture_makes_progress(store):  # noqa: F811
    """Fails on the old rule: the flag is up for the whole run, and the capture made 0 calls."""
    await _reset(store)
    handler, _ = _symbols_and_fixtures()
    async with _client(handler) as client:
        async def flag_up():
            return True
        client.yield_to = flag_up                                             # a visitor's build is queued for the whole run
        fc.wire_live(client, FakeRedis())                                     # as the worker sets the capture up: no live call on the wire
        res = await fc.run(store, client, max_minutes=0.05, today=TODAY, interval=0, disk=lambda: 40.0)
    assert res["run"]["calls"] > 1 and client.yield_to is None


@pytest.mark.integration
async def test_a_throttle_while_live_calls_are_in_flight_backs_the_capture_off_a_minute(store):  # noqa: F811
    await _reset(store)
    seen = {"n": 0}

    def extra(request, path):
        if path == "/stock-symbols":
            return httpx.Response(200, json=[{"symbol": "RELIANCE"}])
        seen["n"] += 1
        return httpx.Response(429, json={"message": "slow down"}) if seen["n"] == 1 else None
    handler, _ = _symbols_and_fixtures(extra)
    live = {"on": False}

    async def check():
        return (1, None) if live["on"] else (0, None)

    async def handler2(request):
        resp = handler(request)
        live["on"] = seen["n"] == 1                                           # a visitor's call arrives with the throttle
        return await resp if asyncio.iscoroutine(resp) else resp
    async with _client(handler2) as client:
        client.yield_to = None
        client.live_check = check
        res = await fc.run(store, client, max_minutes=0.03, today=TODAY, interval=0, disk=lambda: 40.0, inflight=1)
    assert res["run"]["throttled"] >= 1 and res["run"].get("liveBackoffs", 0) >= 1


# ------------------------------------------------------------------------------------------------ every client the code constructs
# Each place that constructs a FinEdge client, and what it is. "live": it answers a visitor, so it must be set up with finedge.live_client. "job":
# a background job's or an audit's (it holds on the bulk loader's flag or checks FinEdge itself) and never marks. A new construction site fails
# this test until it is listed here, so no live call can bypass the mark.
SITES = {
    ("worker.py", "async with FinEdgeClient(settings, routed=args.cmd not in"): "live",   # drain-queue's client is live (the jobs get yield_to)
    ("indices.py", "c = app.state.index_client = live_client(FinEdgeClient(app.state.settings)"): "live",
    ("worker.py", "async with FinEdgeClient(settings, routed=False) as client:   # it checks FinEdge itself"): "job",
    ("jobs/cli.py", "async with FinEdgeClient(settings, routed=False) as client:"): "job",
    ("report_job.py", "client = fe_client or rs.ReportFinEdgeClient(settings)"): "job",
    ("report_job.py", "client = ReportFinEdgeClient(settings)"): "job",
    ("report_sources.py", "client = client or ReportFinEdgeClient(settings)"): "job",
    ("filingfeed.py", "async with FinEdgeClient(settings, routed=False) as c:"): "job",
    ("data_source.py", "fe_client = fe_client or FinEdgeClient(settings, routed=False)"): "job",
}


def test_every_finedge_client_construction_is_listed_and_every_live_one_is_marked():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "finlit"
    found = []
    for f in sorted(root.rglob("*.py")):
        rel = f.relative_to(root).as_posix()
        if rel == "finedge.py":
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            if re.search(r"\b(Report)?FinEdgeClient\(", line) and not line.lstrip().startswith(("class ", "def ", "#")):
                found.append((rel, line.strip()))
    unlisted = [(f, l) for f, l in found if not any(f == sf and l.startswith(sl) for (sf, sl) in SITES)]
    assert not unlisted, f"a FinEdge client constructed here is not classified as live or job: {unlisted}"
    for (sf, sl), kind in SITES.items():
        assert any(f == sf and l.startswith(sl) for f, l in found), f"listed site no longer in the code: {sf}: {sl}"
    src = (root / "worker.py").read_text(encoding="utf-8")
    assert "live_client(client, store.redis)" in src and "wire_live(client, store.redis)" in src
    assert "live_client(FinEdgeClient(" in (root / "indices.py").read_text(encoding="utf-8")


async def test_a_prewarm_build_is_not_live_but_a_visitor_build_on_the_same_client_is(store):  # noqa: F811
    """drain-queue's low lane (a report's peers, crawler requests) runs on the visitor lane's client, but nobody waits for it: its calls are not
    marked, so the capture does not stand aside for them. A build somebody waits for, on the same client, is marked."""
    from finlit import worker
    r, seen = FakeRedis(), {"low": [], "visitor": []}
    phase = ["low"]

    async def handler(request):
        seen[phase[0]].append((await live_in_flight(r))[0])
        return fixture_transport().handle_request(request)
    c = live_client(FinEdgeClient(make_settings(), transport=httpx.MockTransport(handler), routed=False), r)
    async with c:
        assert await store.enqueue_low("TCS", "consolidated")
        await worker.drain_queue(c, store, loop=False, idle_seconds=0.01)
        phase[0] = "visitor"
        await store.enqueue("RELIANCE", "consolidated")
        await worker.drain_queue(c, store, loop=False, idle_seconds=0.01)
    assert seen["low"] and set(seen["low"]) == {0}, seen["low"]                # pre-warm: nothing marked
    assert seen["visitor"] and min(seen["visitor"]) >= 1, seen["visitor"]      # the visitor's build: every call marked while on the wire
    assert await live_in_flight(r) == (0, None)
