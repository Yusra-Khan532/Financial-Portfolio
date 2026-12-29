"""The live price round in the research API's process (29 Dec 2026, for #899, the coordinator; finlit/quotes_live.py): every company's latest price
shared each minute in market hours while a visitor is on the site, without depending on the jobs container's free memory.

Tested here:
- one Dhan batch round a minute across API processes and the quotes job (the lock), both at once included; a Dhan error or 429 ends the round
  with no retry inside the minute; a failure before Dhan was asked hands the round back;
- no visitor, the switch off, outside market hours or on a holiday: no call; an error never reaches the app;
- each Dhan answer is turned into quotes, saved and dropped before the next call; an older trade time never replaces a newer one;
- quotes reads the shared prices only when they are fresh, else asks Dhan itself; the plausibility and mixed-share checks stay;
- the Stock quotes dataset is judged in market hours by the newest shared trade time."""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from finlit import dhan, livequote, quotes_live
from finlit.config import Settings
from finlit.jobs.freshness import quotes_newest
from finlit.jobs.registry import build_jobs
from test_integration import ingested, store  # noqa: F401  (fixtures)

RAW = {"last_price": 1420.5, "net_change": 20.5, "volume": 523000, "ohlc": {"open": 1401, "high": 1425, "low": 1398.2, "close": 1400},
       "upper_circuit_limit": 1540, "lower_circuit_limit": 1260, "last_trade_time": "23/10/2026 15:29:58"}
KEY = ("NSE_EQ", "2885")


class Dhan:
    """A Dhan client that counts its batch rounds; `fail` raises as a 429 does after the client's own tries; `pause` stands for the round's time."""
    configured = True

    def __init__(self, data=None, fail=False, pause=0.0):
        self.data, self.fail, self.pause, self.asked, self.tries, self.threaded = data if data is not None else {KEY: RAW}, fail, pause, [], [], []

    async def quotes(self, ids, tries=4, parse_in_thread=False):
        self.asked.append(list(ids))
        self.tries.append(tries)
        self.threaded.append(parse_in_thread)
        if self.pause:
            await asyncio.sleep(self.pause)
        if self.fail:
            raise dhan.DhanError("/marketfeed/quote: HTTP 429 (too many requests)")
        return self.data


class Never(Dhan):
    async def quotes(self, ids, tries=4, parse_in_thread=False):
        raise AssertionError("quotes asked Dhan although this minute's prices were shared")


async def _reliance(st):
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.execute("INSERT INTO dhan_instruments (exch, security_id, symbol, series) VALUES ('NSE', '2885', 'RELIANCE', 'EQ')")
    await st.redis.set(quotes_live.QUOTE_SYMBOLS_KEY, json.dumps([["RELIANCE", "consolidated"]]))


async def _hold(st, price, as_of):
    from finlit import jsonx
    body = jsonx.loads((await st.get_section("RELIANCE", "consolidated", "summary"))[0])
    body["quote"].update(price=price, previousClose=price, marketCapCr=1_900_000.0, asOf=as_of)
    await st.save_snapshot("RELIANCE", "consolidated", {"summary": body})


async def _quote(st):
    from finlit import jsonx
    return jsonx.loads((await st.get_section("RELIANCE", "consolidated", "summary"))[0])["quote"]


def test_the_symbol_key_is_the_store_s_and_there_is_no_job_for_it():
    from finlit.store import QUOTE_SYMBOLS_KEY
    assert quotes_live.QUOTE_SYMBOLS_KEY == QUOTE_SYMBOLS_KEY
    assert "quotes-live" not in {j.name for j in build_jobs({})}                       # it runs in the API's process, not in the jobs container
    assert quotes_live.ROUND_TTL_S < 60 <= quotes_live.FRESH_S                        # one round a minute; a round is read for two minutes


# ------------------------------------------------------------------ (5) one round a minute, no retry on an error

async def test_a_429_is_one_request_with_tries_1_and_retried_as_before_otherwise():
    calls = []

    def h(req):
        calls.append(req.url.path)
        return httpx.Response(429, json={"errorMessage": "Too many requests"})
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="P"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    with pytest.raises(dhan.DhanError):
        await c.quotes([KEY], tries=1)
    assert len(calls) == 1                                                          # no retry inside the minute
    calls.clear()

    async def no_sleep(_s):
        return None
    real = dhan.asyncio.sleep
    dhan.asyncio.sleep = no_sleep
    try:
        with pytest.raises(dhan.DhanError):
            await c.quotes([KEY])                                                   # quotes' own calls: 4 tries, as before
    finally:
        dhan.asyncio.sleep = real
    assert len(calls) == 4


@pytest.mark.integration
async def test_one_round_a_minute_and_an_error_stops_the_round_without_retry(ingested):  # noqa: F811
    await _reliance(ingested)
    d = Dhan()
    out = await quotes_live.run(ingested, d)
    assert out["shared"] == 1 and out["priced"] == 1 and d.tries == [1]
    assert (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]["price"] == 1420.5
    assert await quotes_live.fresh_round_at(ingested.redis) is not None
    again = await quotes_live.run(ingested, d)
    assert again["shared"] == 0 and "already ran this minute" in again["skipped"] and len(d.asked) == 1

    await ingested.redis.delete(quotes_live.ROUND_KEY, quotes_live.ROUND_AT_KEY)
    bad = Dhan(fail=True)
    out = await quotes_live.run(ingested, bad)
    assert "stopped" in out and len(bad.asked) == 1 and bad.tries == [1]                       # one request, no retry
    assert await quotes_live.fresh_round_at(ingested.redis) is None
    assert not await quotes_live.claim_round(ingested.redis, "quotes")                            # the minute's round was spent: quotes does not ask again
    assert "already ran" in (await quotes_live.run(ingested, Dhan()))["skipped"]


@pytest.mark.integration
async def test_a_failure_before_dhan_was_asked_hands_the_round_back(store, monkeypatch):  # noqa: F811
    async def broken(_s):
        raise RuntimeError("symbol list unreadable")
    monkeypatch.setattr(quotes_live, "symbols", broken)
    d = Dhan()
    with pytest.raises(RuntimeError):
        await quotes_live.run(store, d)
    assert d.asked == [] and await store.redis.get(quotes_live.ROUND_KEY) is None
    assert await quotes_live.claim_round(store.redis, "quotes")                                # quotes asks Dhan itself, as before


@pytest.mark.integration
@pytest.mark.parametrize("first", ["quotes-live", "quotes"])
async def test_both_jobs_at_once_make_one_batch_round(ingested, monkeypatch, first):  # noqa: F811
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    monkeypatch.setattr(worker, "QUOTES_ROUND_WAIT_S", 5)
    await _reliance(ingested)
    await _hold(ingested, 1400.0, "2026-10-23T10:00:00+05:30")
    d = Dhan(pause=0.5)
    async with FinEdgeClient(make_settings()) as fe:
        live = quotes_live.run(ingested, d)
        quotes = worker.refresh_quotes(fe, ingested, dhan_client=d)
        if first == "quotes-live":
            async def later():
                await asyncio.sleep(0.1)
                return await quotes
            out, n = await asyncio.gather(live, later())
        else:
            async def later_live():
                await asyncio.sleep(0.1)
                return await live
            n, out = await asyncio.gather(quotes, later_live())
    assert len(d.asked) == 1 and n == 1                                                        # one batch round for both, and the price is written
    assert (await _quote(ingested))["price"] == 1420.5
    if first == "quotes":
        assert "already ran this minute" in out["skipped"]


@pytest.mark.integration
async def test_quotes_live_s_429_while_quotes_waits_makes_no_second_round(ingested, monkeypatch):  # noqa: F811
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    monkeypatch.setattr(worker, "QUOTES_ROUND_WAIT_S", 2)
    await _reliance(ingested)
    await _hold(ingested, 1.0, "2026-01-01T09:15:00+05:30")
    d = Dhan(fail=True, pause=0.3)
    async with FinEdgeClient(make_settings()) as fe:
        async def later():
            await asyncio.sleep(0.1)
            return await worker.refresh_quotes(fe, ingested, dhan_client=d)
        out, n = await asyncio.gather(quotes_live.run(ingested, d), later())
    assert "stopped" in out and len(d.asked) == 1 and n == 1                                    # quotes used FinEdge, as after a Dhan failure
    assert (await _quote(ingested))["price"] == 1184.0


# ------------------------------------------------------------------ (3) shared prices read only when fresh; else as before

@pytest.mark.integration
async def test_quotes_reads_a_fresh_round_and_asks_dhan_itself_when_there_is_none(ingested):  # noqa: F811
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    await _reliance(ingested)
    await _hold(ingested, 1400.0, "2026-10-23T10:00:00+05:30")
    async with FinEdgeClient(make_settings()) as fe:
        assert (await quotes_live.run(ingested, Dhan()))["shared"] == 1
        assert await worker.refresh_quotes(fe, ingested, dhan_client=Never()) == 1             # the shared round, no Dhan call
        q = await _quote(ingested)
        assert q["price"] == 1420.5 and q["marketCapCr"] == round(1_900_000.0 * 1420.5 / 1400.0, 2)

        await ingested.redis.set(quotes_live.ROUND_AT_KEY, str(datetime.now(timezone.utc).timestamp() - quotes_live.FRESH_S - 5))
        await ingested.redis.delete(quotes_live.ROUND_KEY)
        await _hold(ingested, 1400.0, "2026-10-23T10:00:00+05:30")
        d = Dhan()
        assert await worker.refresh_quotes(fe, ingested, dhan_client=d) == 1                    # an old round: quotes asks Dhan, as before
        assert len(d.asked) == 1 and d.tries == [4] and (await _quote(ingested))["price"] == 1420.5

        await ingested.redis.delete(quotes_live.ROUND_KEY, quotes_live.ROUND_AT_KEY)            # quotes-live never ran (or is not deployed)
        await _hold(ingested, 1400.0, "2026-10-23T10:00:00+05:30")
        d = Dhan()
        assert await worker.refresh_quotes(fe, ingested, dhan_client=d) == 1 and len(d.asked) == 1
        d2 = Dhan()
        await _hold(ingested, 1400.0, "2026-10-23T10:00:00+05:30")
        assert await worker.refresh_quotes(fe, ingested, dhan_client=d2) == 1 and len(d2.asked) == 1   # quotes' own rhythm, as before
        assert await quotes_live.fresh_round_at(ingested.redis) is None                         # quotes' rounds never pose as quotes-live's


# ------------------------------------------------------------------ (4) the checks stay on the shared path

@pytest.mark.integration
async def test_a_shared_price_never_goes_over_a_newer_held_one_and_an_implausible_one_is_refused(ingested):  # noqa: F811
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    from test_integration import make_settings
    await _reliance(ingested)
    async with FinEdgeClient(make_settings()) as fe:
        assert (await quotes_live.run(ingested, Dhan()))["shared"] == 1
        await _hold(ingested, 1400.0, "2026-10-24T10:00:00+05:30")                              # held price newer than the shared one
        await worker.refresh_quotes(fe, ingested, dhan_client=Never())
        q = await _quote(ingested)
        assert (q["price"], q["asOf"]) == (1400.0, "2026-10-24T10:00:00+05:30")

        await _hold(ingested, 1.0, "2026-01-01T09:15:00+05:30")                                 # far from the held price: refused, FinEdge used
        assert await worker.refresh_quotes(fe, ingested, dhan_client=Never()) == 1
        assert (await _quote(ingested))["price"] == 1184.0


@pytest.mark.integration
async def test_a_mixed_share_keeps_its_own_match_from_the_shared_round(store):  # noqa: F811
    from finlit import jsonx, worker
    from test_second_share_936 import _Provider, _shares
    await _shares(store)
    held = {"price": 23.87, "previousClose": 23.93, "marketCapCr": 46.06, "asOf": "2026-12-24T13:55:32+05:30", "volume": 25502}
    for s in ("JISLDVREQS", "TCS"):
        await store.save_snapshot(s, "consolidated", {"summary": {"meta": {"symbol": s, "generatedAt": "2026-12-24T14:00:00+05:30"}, "profile": {}, "quote": dict(held)}})
    both = [("JISLDVREQS", "consolidated"), ("TCS", "consolidated")]
    await store.redis.set(quotes_live.QUOTE_SYMBOLS_KEY, json.dumps([list(b) for b in both]))
    raw = {("NSE_EQ", "25684"): {"last_price": 16.24, "net_change": -0.2, "volume": 4424, "last_trade_time": "28/12/2026 15:29:00", "ohlc": {"open": 16.2}}}
    assert (await quotes_live.run(store, Dhan(raw)))["shared"] == 1
    provider = _Provider()
    provider.asked = []
    await worker.refresh_quotes(provider, store, both, dhan_client=Never())
    q = jsonx.loads((await store.get_section("JISLDVREQS", "consolidated", "summary"))[0])["quote"]
    assert q["price"] == 16.24 and q["ownShare"] is True and q["marketCapCr"] == round(46.06 * 16.24 / 23.87, 2)   # as with quotes' own round
    assert provider.asked == ["TCS"]                                                           # every other company: as before


# ------------------------------------------------------------------ freshness: the live price's own time in market hours

def test_the_quotes_dataset_is_judged_by_the_newest_shared_trade_time_in_market_hours():
    ist = timezone(timedelta(hours=5, minutes=30))
    open_now = datetime(2026, 12, 28, 11, 0, tzinfo=ist)                                       # a Monday, market open
    listing, live = datetime(2026, 12, 28, 9, 6, tzinfo=ist), datetime(2026, 12, 28, 10, 59, tzinfo=ist)
    assert quotes_newest({"listing_newest": listing, "live_newest": live}, open_now) == live
    assert quotes_newest({"listing_newest": listing, "live_newest": None}, open_now) == listing        # none held: as before
    assert quotes_newest({"listing_newest": listing, "live_newest": live}, open_now.replace(hour=17)) == listing   # after the close: as before


@pytest.mark.integration
async def test_the_newest_shared_trade_time_never_moves_back(store):  # noqa: F811
    newer = {"price": 10.0, "asOf": "2026-12-28T10:59:00+05:30"}
    older = {"price": 9.0, "asOf": "2026-12-28T10:00:00+05:30"}
    await livequote.save(store.redis, {"A": newer})
    await livequote.save(store.redis, {"B": older})
    got = await livequote.newest(store.redis)
    assert got is not None and got.isoformat().startswith("2026-12-28T10:59")


# ------------------------------------------------------------------ the round in the API's process (29 Dec 2026)
from types import SimpleNamespace  # noqa: E402

IST_ = timezone(timedelta(hours=5, minutes=30))
OPEN = datetime(2026, 12, 29, 11, 0, tzinfo=IST_)        # a Monday, market open


def _app(st, client):
    app = SimpleNamespace(state=SimpleNamespace(store=st, settings=SimpleNamespace(dhan_client_id="x")))
    app.state.quotes_dhan = client
    return app


async def _visitor(st, on=True):
    from finlit import wake
    if on:
        await st.redis.set(wake.K_VISIT, str(datetime.now(timezone.utc).timestamp()))
    else:
        await st.redis.delete(wake.K_VISIT)


@pytest.mark.integration
async def test_the_round_asks_only_in_market_hours_on_a_trading_day_with_a_visitor_and_the_switch_on(ingested, monkeypatch):  # noqa: F811
    await _reliance(ingested)
    d = Dhan()
    app = _app(ingested, d)
    await _visitor(ingested, on=False)
    assert await quotes_live.tick(app, OPEN) is None and d.asked == []                    # nobody on the site: no call
    await _visitor(ingested)
    assert await quotes_live.tick(app, OPEN.replace(hour=16)) is None                     # after the close
    assert await quotes_live.tick(app, datetime(2026, 12, 27, 11, 0, tzinfo=IST_)) is None   # Sunday
    assert await quotes_live.tick(app, datetime(2026, 12, 25, 11, 0, tzinfo=IST_)) is None   # Christmas, a listed holiday
    monkeypatch.setenv(quotes_live.SWITCH_ENV, "0")
    assert await quotes_live.tick(app, OPEN) is None                                      # switched off
    assert d.asked == []
    monkeypatch.delenv(quotes_live.SWITCH_ENV)
    out = await quotes_live.tick(app, OPEN)
    assert out["shared"] == 1 and len(d.asked) == 1 and d.tries == [1] and d.threaded == [True]
    status = json.loads(await ingested.redis.get(quotes_live.STATUS_KEY))
    assert status["shared"] == 1 and status["at"]


@pytest.mark.integration
async def test_two_api_processes_at_once_make_one_round(ingested):  # noqa: F811
    """During a deploy two API containers run the round's task: the lock lets one of them ask."""
    await _reliance(ingested)
    await _visitor(ingested)
    d1, d2 = Dhan(pause=0.2), Dhan(pause=0.2)
    a, b = await asyncio.gather(quotes_live.tick(_app(ingested, d1), OPEN), quotes_live.tick(_app(ingested, d2), OPEN))
    assert len(d1.asked) + len(d2.asked) == 1
    assert sorted([("skipped" in a), ("skipped" in b)]) == [False, True]


@pytest.mark.integration
async def test_an_error_in_the_round_never_reaches_the_app(ingested, monkeypatch):  # noqa: F811
    await _reliance(ingested)
    await _visitor(ingested)

    class Broken(Dhan):
        async def quotes(self, ids, tries=4, parse_in_thread=False):
            raise RuntimeError("a bug in the round")
    out = await quotes_live.tick(_app(ingested, Broken()), OPEN)
    assert out == {"shared": 0, "error": True}                                          # logged, not raised
    out = await quotes_live.tick(_app(ingested, Dhan(fail=True)), OPEN)
    assert out is None or out.get("skipped") or out.get("stopped")                       # the minute's round was spent by the broken one

    monkeypatch.setattr(quotes_live, "enabled", lambda env=None: (_ for _ in ()).throw(RuntimeError("x")))
    assert await quotes_live.tick(_app(ingested, Dhan()), OPEN) == {"shared": 0, "error": True}


@pytest.mark.integration
async def test_each_answer_is_saved_and_dropped_before_the_next_call(ingested, monkeypatch):  # noqa: F811
    monkeypatch.setattr(quotes_live, "CHUNK", 2)
    monkeypatch.setattr(quotes_live, "SLICE", 1)
    syms = [f"S{i}" for i in range(5)]
    ids = {s: ("NSE_EQ", str(100 + i)) for i, s in enumerate(syms)}

    async def fake_map(store, symbols):
        return {s: ids[s] for s in symbols}
    monkeypatch.setattr(dhan, "security_map", fake_map)
    events = []
    real_save = livequote.save

    async def save(redis, quotes):
        events.append(("save", sorted(quotes)))
        return await real_save(redis, quotes)
    monkeypatch.setattr(livequote, "save", save)

    class Paged(Dhan):
        async def quotes(self, ids_, tries=4, parse_in_thread=False):
            events.append(("call", [k[1] for k in ids_]))
            return {k: {**RAW, "last_price": 100.0 + int(k[1])} for k in ids_}
    out = await quotes_live.round_batched(ingested, Paged(), syms)
    assert out["priced"] == 5 and out["shared"] == 5
    assert [e[0] for e in events] == ["call", "save", "save", "call", "save", "save", "call", "save"]   # never two answers held at once
    assert all(len(e[1]) <= 1 for e in events if e[0] == "save")                       # saved in slices of SLICE


@pytest.mark.integration
async def test_an_older_trade_time_from_the_round_never_replaces_a_newer_shared_one(ingested):  # noqa: F811
    await _reliance(ingested)
    newer = {"price": 1500.0, "asOf": "2026-10-24T10:00:00+05:30"}
    await livequote.save(ingested.redis, {"RELIANCE": newer})
    await quotes_live.round_batched(ingested, Dhan(), ["RELIANCE"])                     # RAW trades at 23 Oct 15:29:58
    held = (await livequote.read(ingested.redis, ["RELIANCE"]))["RELIANCE"]
    assert (held["price"], held["asOf"]) == (1500.0, "2026-10-24T10:00:00+05:30")


async def test_a_thousand_quote_answer_is_parsed_in_a_worker_thread_with_the_same_result():
    body = {"data": {"NSE_EQ": {"2885": RAW}}, "status": "success"}

    def h(req):
        return httpx.Response(200, json=body)
    c = dhan.DhanClient(Settings(dhan_client_id="1000000001", dhan_access_token="P"), http=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    assert await c.quotes([KEY], parse_in_thread=True) == await c.quotes([KEY]) == {KEY: RAW}


def test_the_api_starts_and_stops_the_round_s_task():
    import inspect
    from finlit import api
    src = inspect.getsource(api.create_app)
    assert "quotes_live.keeper(app)" in src and "live_round.cancel()" in src and "quotes_dhan.aclose()" in src


async def test_the_first_tick_waits_until_the_api_has_been_up_a_minute(monkeypatch):
    sleeps, ticks = [], []

    async def fake_sleep(s):
        sleeps.append(s)
        if len(sleeps) >= 3:
            raise asyncio.CancelledError

    async def fake_tick(app, now=None):
        ticks.append(len(sleeps))
    monkeypatch.setattr(quotes_live.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(quotes_live, "tick", fake_tick)
    with pytest.raises(asyncio.CancelledError):
        await quotes_live.keeper(object())
    assert sleeps[0] == quotes_live.START_DELAY_S == 60.0 and ticks[0] == 2          # no tick before the start delay and the minute's turn
    assert all(0 < s <= quotes_live.TICK_S + 1 for s in sleeps[1:])
