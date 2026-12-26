"""audit-coverage must finish with what it has: a deadline, a per-company limit, and an honest failure when nothing could be checked."""
import asyncio
import time

import httpx
import pytest

from finlit import finedge, worker
from finlit.config import Settings
from finlit.finedge import FinEdgeClient

GOOD = {"summary": {"dataQuality": {"coverage": {"state": "complete", "mismatches": []}}}}


class FakeClient:
    def __init__(self, delay=0.0, hang=(), bad=()):
        self.delay, self.hang, self.bad, self.calls = delay, set(hang), set(bad), []

    async def fetch_bundle(self, sym, statement):
        self.calls.append(sym)
        if sym in self.hang:
            await asyncio.sleep(30)
        await asyncio.sleep(self.delay)
        return {"errors": {"pl_annual": "503"} if sym in self.bad else {}}


@pytest.fixture(autouse=True)
def plain_build(monkeypatch):
    monkeypatch.setattr(worker.snapshot, "build", lambda bundle: GOOD)


async def test_without_a_deadline_every_company_is_checked():
    out = await worker.audit_coverage(FakeClient(), [f"S{i}" for i in range(10)])
    assert out["checked"] == 10 and out["skipped"] == 0 and not out["errors"] and set(out["all"]) == {f"S{i}" for i in range(10)}


async def test_the_deadline_stops_new_companies_and_keeps_what_was_checked():
    syms = [f"S{i}" for i in range(30)]
    out = await worker.audit_coverage(FakeClient(delay=0.05), syms, deadline=time.monotonic() + 0.12)
    assert 0 < out["checked"] < 30 and out["skipped"] > 0
    assert out["checked"] + out["skipped"] + len(out["errors"]) == 30      # every company is accounted for
    assert len(out["all"]) == out["checked"]                              # what was checked is returned (and so recorded)


async def test_one_company_that_hangs_does_not_hold_the_rest_back():
    t0 = time.monotonic()
    out = await worker.audit_coverage(FakeClient(hang={"S1"}), ["S0", "S1", "S2", "S3"], per_company_s=0.2)
    assert time.monotonic() - t0 < 15                        # cut at 0.2 s, not after the 30 s hang (CI, 21 Dec 2026: the limit sits far between the time the cut-off takes and the hang, so a busy runner cannot fail it while a run that waits still does)
    assert out["checked"] == 3 and [s for s, _ in out["errors"]] == ["S1"] and "no answer" in out["errors"][0][1]


async def test_provider_failures_are_listed_not_counted_as_checked():
    out = await worker.audit_coverage(FakeClient(bad={"S2"}), ["S0", "S1", "S2"])
    assert out["checked"] == 2 and out["errors"] == [("S2", "provider did not answer: pl_annual")]


# ------------------------------------------------------------------ 25 Dec 2026: a throttling provider
# Live, 25 Dec 00:52 UTC: "not one company could be checked", after 905 s = six rounds of the 150 s limit. While FinEdge asks us to slow down, calls
# are spaced up to 8 s apart; three companies at once are about 70 calls, so none of them could finish in 150 s, round after round. The run is
# played here in virtual time (the loop's clock jumps to the next timer), so 15 minutes take about a second and the result is the same every time.

class VirtualLoop(asyncio.SelectorEventLoop):
    now = 0.0

    def time(self):
        return self.now

    def _run_once(self):
        if not self._ready and self._scheduled:
            self.now = max(self.now, self._scheduled[0]._when)
        super()._run_once()


def throttled_run(monkeypatch, per_second, companies=60):
    """audit_coverage as the job runs it (13 minutes, the real FinEdgeClient) against a provider that answers `per_second` calls a second, 1.8 s
    each, and says 429 to the rest. Returns (result, seconds taken, slow-down answers)."""
    loop, served = VirtualLoop(), []

    async def handler(request):
        served[:] = [t for t in served if loop.now - t < 1.0]
        if len(served) >= per_second:
            return httpx.Response(429, text="too many requests")
        served.append(loop.now)
        await asyncio.sleep(1.8)
        return httpx.Response(200, json={"financials": [{"year": "2026"}]})

    monkeypatch.setattr(worker.time, "monotonic", lambda: loop.now)
    monkeypatch.setattr(finedge, "stale_reason", lambda *a, **k: None)
    monkeypatch.setattr(finedge, "backoff_delay", lambda attempt, retry_after=None, **k: min(30.0, 0.5 * 2 ** attempt))   # without its random part

    async def go():
        async with FinEdgeClient(Settings(finedge_api_key="k", finedge_mode="live"), transport=httpx.MockTransport(handler), routed=False, clock=loop.time) as c:
            return await worker.audit_coverage(c, [f"S{i}" for i in range(companies)], deadline=13 * 60), c.throttled
    try:
        out, slow = loop.run_until_complete(go())
    finally:
        loop.close()
    return out, loop.now, slow


@pytest.mark.parametrize("per_second,at_least", [(1, 15), (3, 35), (5, 55)])
def test_a_throttling_provider_gives_a_smaller_sample_never_an_empty_one(monkeypatch, per_second, at_least):
    out, seconds, slow = throttled_run(monkeypatch, per_second)
    assert slow > 0                                                          # the provider did ask us to slow down
    assert out["checked"] >= at_least and not out["errors"], out["errors"][:3]
    assert out["checked"] + out["skipped"] == 60
    assert seconds < 22 * 60                                                 # inside the job's own limit (registry: 22 minutes)


def test_an_unhurried_provider_is_still_read_three_companies_at_a_time(monkeypatch):
    out, seconds, slow = throttled_run(monkeypatch, 1000, companies=12)
    one, alone, _ = throttled_run(monkeypatch, 1000, companies=1)
    assert out["checked"] == 12 and slow == 0 and seconds < 12 * alone * 0.85      # three share the client's 8 connections: about a quarter faster


def test_the_failure_says_why_nothing_was_checked():
    res = {"errors": [("A", "no answer within 150 s"), ("B", "no answer within 150 s"), ("C", "provider did not answer: pl_annual")], "skipped": 42}
    assert worker.audit_failure(res, 149) == ("2 x no answer within 150 s; 1 x provider did not answer: pl_annual; 42 not started before the time limit; "
                                              "the provider asked us to slow down 149 times")
    assert worker.audit_failure({"errors": [], "skipped": 0}) == "no reason recorded"
