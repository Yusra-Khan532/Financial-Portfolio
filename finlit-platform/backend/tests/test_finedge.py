import httpx
import pytest

from finlit.config import Settings
from finlit.finedge import FinEdgeClient, FinEdgeError, fixture_transport
from finlit.snapshot import build


def settings(**kw):
    return Settings(finedge_api_key="test", finedge_mode="fixtures", **kw)


async def test_fixture_bundle_has_every_section():
    async with FinEdgeClient(settings()) as client:
        bundle = await client.fetch_bundle("reliance", "standalone")
    assert bundle["symbol"] == "RELIANCE"
    assert bundle["errors"] == {}
    sections = build(bundle)
    assert sections["summary"]["dataQuality"]["missing"] == []


async def test_consolidated_falls_back_to_standalone():
    base = fixture_transport()

    def handler(request):
        if request.url.params.get("statement_type") == "c":
            return httpx.Response(200, json={"financials": [], "symbol": "RELIANCE"})
        return base.handle_request(request)

    async with FinEdgeClient(settings(), transport=httpx.MockTransport(handler)) as client:
        bundle = await client.fetch_bundle("RELIANCE", "consolidated")
    assert bundle["statement"] == "standalone"
    assert bundle["pl_annual"]["financials"]


async def test_retries_on_429_then_succeeds(monkeypatch):
    monkeypatch.setattr("finlit.finedge.asyncio.sleep", _no_sleep)
    hits = {"n": 0}

    def handler(request):
        hits["n"] += 1
        return httpx.Response(429) if hits["n"] < 3 else httpx.Response(200, json={"ok": True})

    async with FinEdgeClient(settings(), transport=httpx.MockTransport(handler)) as client:
        assert await client.get("/x") == {"ok": True}
    assert hits["n"] == 3


async def test_4xx_is_not_retried(monkeypatch):
    monkeypatch.setattr("finlit.finedge.asyncio.sleep", _no_sleep)
    hits = {"n": 0}

    def handler(request):
        hits["n"] += 1
        return httpx.Response(403, text="plan not entitled")

    async with FinEdgeClient(settings(), transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(FinEdgeError):
            await client.get("/x")
    assert hits["n"] == 1


async def test_token_sent_as_query_param():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return httpx.Response(200, json={})

    async with FinEdgeClient(Settings(finedge_api_key="secret-key"), transport=httpx.MockTransport(handler)) as client:
        await client.get("/quote", {"symbol": "TCS"})
    assert seen == {"symbol": "TCS", "token": "secret-key"}


async def _no_sleep(_):
    return None


def test_has_rows_understands_every_endpoint_shape():
    from finlit.finedge import _has_rows
    assert _has_rows({"symbol": "X", "financials": [{"a": 1}]})
    assert _has_rows({"symbol": "X", "ratios": [{"a": 1}]})
    assert _has_rows({"symbol": "X", "ratio_type": "growth", "financial_metrics": {"cagr": 1}})
    assert _has_rows({"RELIANCE": {"price": 1}})
    assert _has_rows([{"ex_date": "2026-01-01"}])
    assert not _has_rows({"symbol": "X", "financials": []})
    assert not _has_rows({"symbol": "X", "ratio_type": "growth"})
    assert not _has_rows([]) and not _has_rows(None)


def test_announcements_request_carries_the_required_date_range():
    from finlit.finedge import bundle_requests
    _, params, _ = bundle_requests("RELIANCE", "consolidated")["announcements"]
    assert params["symbol"] == "RELIANCE" and params["from_date"] < params["to_date"]


def _stale_consolidated_client(cut_quarter: str, cut_year: str):
    """Consolidated P&L rows stop at the given period ends; standalone is the full recorded set."""
    base = fixture_transport()

    def handler(request):
        p = request.url.params
        response = base.handle_request(request)
        if p.get("statement_type") == "c" and p.get("statement_code") == "pl" and "/financials/" in request.url.path and "basic" not in request.url.path:
            body = response.json()
            cut = cut_quarter if p.get("period") == "quarterly" else cut_year
            body["financials"] = [r for r in body["financials"] if str(r.get("period_end")) <= cut]
            return httpx.Response(200, json=body)
        return response

    return FinEdgeClient(settings(), transport=httpx.MockTransport(handler))


async def test_stale_consolidated_switches_every_statement_to_standalone_and_says_so():
    full = fixture_transport()
    async with FinEdgeClient(settings(), transport=full) as c0:
        latest = (await c0.fetch_bundle("RELIANCE", "standalone"))["pl_quarterly"]["financials"]
    last = max(str(r["period_end"]) for r in latest)
    year = str(int(last[:4]) - 2) + last[4:]
    async with _stale_consolidated_client(year, year) as client:
        bundle = await client.fetch_bundle("RELIANCE", "consolidated")
    assert bundle["statement"] == "standalone" and bundle["requestedStatement"] == "consolidated"
    assert bundle["basisChoice"]["reason"] == "stale_consolidated"
    assert max(str(r["period_end"]) for r in bundle["pl_quarterly"]["financials"]) == last
    sections = build(bundle)
    assert sections["summary"]["meta"]["statement"] == "standalone"
    dq = sections["summary"]["dataQuality"]
    assert dq["basis"]["chosen"] == "standalone"
    assert any("standalone, which are up to date" in n and n.startswith("Consolidated statements stop at") for n in dq["notes"])


async def test_healthy_consolidated_stays_consolidated_and_adds_no_note():
    async with FinEdgeClient(settings()) as client:
        bundle = await client.fetch_bundle("RELIANCE", "consolidated")
    assert bundle["statement"] == "consolidated" and "basisChoice" not in bundle
    assert "pl_annual_standalone" in bundle   # fetched once here, reused by the worker's revenue guard
    assert not any("standalone, which are up to date" in n for n in build(bundle)["summary"]["dataQuality"]["notes"])


async def test_bulk_client_holds_back_while_a_visitor_waits_then_goes_on(monkeypatch):
    """A bulk job's calls wait while a visitor's report is being built, and never longer than YIELD_MAX_S of every YIELD_WINDOW_S of wall clock,
    however many calls wait together (the job is held back, never stopped or pushed past its time limit)."""
    from finlit import finedge
    clock = {"t": 1000.0}

    async def fake_sleep(s):
        clock["t"] += s
    monkeypatch.setattr("finlit.finedge.asyncio.sleep", fake_sleep)
    looks = {"n": 0}

    async def visitor_waiting():
        looks["n"] += 1
        return looks["n"] <= 3          # the visitor's report is done after three looks
    async with FinEdgeClient(settings()) as client:
        client._clock = lambda: clock["t"]
        client.yield_to = visitor_waiting
        assert await client.get("/quote", {"symbol": "RELIANCE"})
    assert clock["t"] - 1000.0 == 3 * finedge.YIELD_POLL_S

    async def always():
        return True
    clock["t"] = 1000.0
    async with FinEdgeClient(settings()) as client:
        client._clock = lambda: clock["t"]
        client.yield_to = always
        for _ in range(20):              # 20 calls in a row while a visitor waits the whole time: held 12 s once, not 12 s each
            assert await client.get("/quote", {"symbol": "RELIANCE"})
        assert clock["t"] - 1000.0 == pytest.approx(finedge.YIELD_MAX_S)
        clock["t"] += finedge.YIELD_WINDOW_S   # the next window: held again, still bounded
        start = clock["t"]
        assert await client.get("/quote", {"symbol": "RELIANCE"})
        assert clock["t"] - start == pytest.approx(finedge.YIELD_MAX_S)


async def test_visitor_client_never_holds_back(monkeypatch):
    slept = []

    async def fake_sleep(s):
        slept.append(s)
    monkeypatch.setattr("finlit.finedge.asyncio.sleep", fake_sleep)
    async with FinEdgeClient(settings()) as client:      # yield_to is unset on the visitor lane's client
        assert await client.get("/quote", {"symbol": "RELIANCE"})
    assert slept == []


# ---- the client's own waits can be recorded (FinEdgeClient(sleep=..., clock=...), CI speed of 21 Dec 2026)
def _throttle_then_ok(n_throttles):
    """The first `n_throttles` requests answer 429 without Retry-After (the client doubles its pace each time), then the recorded fixtures answer."""
    inner, seen = fixture_transport(), {"n": 0}

    async def handler(request):
        seen["n"] += 1
        if seen["n"] <= n_throttles:
            return httpx.Response(429, json={"message": "slow down"})
        return await inner.handle_async_request(request)
    return httpx.MockTransport(handler)


async def _paced_run(client):
    """Three throttles, then six quotes: the pacing and the retry backoff both wait."""
    for _ in range(6):
        assert await client.get("/quote", {"symbol": "RELIANCE"}, retries=3)


async def test_without_a_sleep_the_client_waits_with_asyncio_sleep_looked_up_at_each_wait(monkeypatch):
    """The server's behaviour is unchanged: no `sleep` given means asyncio.sleep, read when the wait happens (so a patch made after import is used,
    as before) and time.monotonic as the clock."""
    import asyncio
    import time
    from finlit import finedge
    client = FinEdgeClient(settings(), transport=_throttle_then_ok(3))
    assert client._sleep is None and client._clock is time.monotonic
    waits = []
    real = asyncio.sleep

    async def recorded(s):
        waits.append(s)
        await real(0)
    monkeypatch.setattr("finlit.finedge.asyncio.sleep", recorded)
    monkeypatch.setattr(finedge, "backoff_delay", lambda attempt, retry_after=None: 0.01)      # small and fixed: the test is about who waits
    async with client:
        await _paced_run(client)
    assert waits and client.throttled == 3


async def test_a_recording_sleep_with_its_clock_sees_the_same_waits_as_the_real_sleep(monkeypatch):
    """The same run twice: once with the real asyncio.sleep and time.monotonic (pace kept tiny so it takes well under a second), once with a recording
    sleep that moves its own clock. The pacing and the backoff ask for the same waits in the same order, so the totals agree."""
    import asyncio
    import time
    from finlit import finedge
    monkeypatch.setattr(finedge, "PACE_STEP", 0.02)
    monkeypatch.setattr(finedge, "backoff_delay", lambda attempt, retry_after=None: 0.01)
    real_waits = []

    async def real_recorded(s):
        real_waits.append(s)
        await asyncio.sleep(s)
    async with FinEdgeClient(settings(), transport=_throttle_then_ok(3), sleep=real_recorded, clock=time.monotonic) as client:
        await _paced_run(client)
        real_throttled = client.throttled

    clock, fake_waits = {"t": 5000.0}, []

    async def fake(s):
        fake_waits.append(s)
        clock["t"] += s
    async with FinEdgeClient(settings(), transport=_throttle_then_ok(3), sleep=fake, clock=lambda: clock["t"]) as client:
        await _paced_run(client)
        assert client.throttled == real_throttled == 3
    assert len(fake_waits) == len(real_waits) and fake_waits
    assert sum(fake_waits) == pytest.approx(sum(real_waits), abs=0.02)      # the real clock moves a little between waits; nothing else differs
    assert clock["t"] - 5000.0 == pytest.approx(sum(fake_waits))
