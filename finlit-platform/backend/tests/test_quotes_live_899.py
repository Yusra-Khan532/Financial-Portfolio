"""quotes-live (28 Dec 2026, for #899, the coordinator's approval of 04:55 UTC): every company's latest price shared each minute in market hours by a
light job (finlit/quotes_live.py, registry "quotes-live"), on top of #2598.

The approval's conditions, each with its test here:
(1) the same visitor gate as quotes: no visitor, no extra run (registry);
(2) it never takes or holds back a run-alone turn: never starved, never late, never in the short-job round, and its run does not start a
    run-alone job's idle wait again (supervisor);
(3) quotes reads the shared prices only when they are fresh, else asks Dhan itself; if quotes-live fails, everything is as before;
(4) the plausibility and mixed-share checks stay on every path that writes a member-visible price;
(5) a Dhan error or 429 ends quotes-live's round with no retry inside the minute, and the two jobs together never make more than one batch round
    a minute, both running at once included;
plus the freshness reading: in market hours the Stock quotes dataset is judged by the newest shared trade time, not the listing table's write time."""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from finlit import dhan, livequote, quotes_live
from finlit.config import Settings
from finlit.jobs.due import JobState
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
        self.data, self.fail, self.pause, self.asked, self.tries = data if data is not None else {KEY: RAW}, fail, pause, [], []

    async def quotes(self, ids, tries=4):
        self.asked.append(list(ids))
        self.tries.append(tries)
        if self.pause:
            await asyncio.sleep(self.pause)
        if self.fail:
            raise dhan.DhanError("/marketfeed/quote: HTTP 429 (too many requests)")
        return self.data


class Never(Dhan):
    async def quotes(self, ids, tries=4):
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


def test_the_symbol_key_is_the_store_s_and_the_job_is_light_gated_and_never_alone():
    from finlit.store import QUOTE_SYMBOLS_KEY
    assert quotes_live.QUOTE_SYMBOLS_KEY == QUOTE_SYMBOLS_KEY
    jobs = {j.name: j for j in build_jobs({})}
    ql, q = jobs["quotes-live"], jobs["quotes"]
    assert ql.never_alone and ql.cls == "light" and ql.weight_mb <= 100 and ql.interval_min == 1 and ql.interval_market
    # (1) a visitor on the site, as quotes; with only member alerts on, quotes' own run every 15 minutes serves them: no extra run
    assert ql.visitor_gate == "visitor" and q.visitor_gate == "visitor_or_alerts"
    assert not ql.catchup and ql.module == "finlit.quotes_live" and ql.args == ("share",)
    assert quotes_live.ROUND_TTL_S < 60 <= quotes_live.FRESH_S                    # one round a minute; a round is read for two minutes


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


# ------------------------------------------------------------------ (2) the supervisor: never alone, never holds back a late job

async def test_a_never_alone_job_never_takes_the_turn_even_when_starved_and_never_resets_the_idle_wait():
    from test_jobs_supervisor import light, make, settle
    sup, clock = make([light("ql", 3, weight_mb=100, interval_min=1, never_alone=True, catchup=False),
                       light("heavy", 5, weight_mb=300, interval_min=20)], free=50)
    now = clock.now()
    for n in ("ql", "heavy"):
        s = JobState(job=n, first_seen_at=now - timedelta(days=3))
        s.last_success_at = s.last_attempt_at = now - timedelta(hours=8)                       # both long past their rhythm
        s.last_status = "ok"
        await sup.state.save(s)
    sup.runtimes = {"ql": 9.0}
    plan = await sup.decide()
    assert "ql" in plan.blocked and plan.alone == "heavy"                                       # heavy, not ql, has the run-alone turn
    assert "heavy" in plan.starved and "ql" not in plan.starved and "ql" not in plan.starved_first and "ql" not in plan.short_first
    await sup.step()
    st = await sup.state.load_all()
    assert st["ql"].state == "waiting" and "runs alone" in st["heavy"].state_reason and sup._alone_claim != "ql"

    alone, _ = make([light("ql", 3, weight_mb=100, interval_min=1, never_alone=True, catchup=False)], free=50)
    s = JobState(job="ql", first_seen_at=now - timedelta(days=3))
    s.last_success_at = s.last_attempt_at = now - timedelta(hours=8)
    s.last_status = "ok"
    await alone.state.save(s)
    plan = await alone.decide()
    assert plan.alone is None and "it never runs alone" in plan.blocked["ql"]                  # alone and starved: still only when it fits

    sup2, clock2 = make([light("ql", 3, weight_mb=100, interval_min=1, never_alone=True, catchup=False),
                         light("other", 4, weight_mb=60, interval_min=60)], free=400)
    sup2.runtimes = {"ql": 9.0}
    await sup2.step()
    assert set(sup2.runner.started) == {"ql", "other"}
    sup2.runner.of("other").finish(0)
    await settle(sup2, clock2, 5)
    busy = sup2._last_busy
    await settle(sup2, clock2, 5)                                                              # only ql runs: the idle wait is not started again
    assert sup2._last_busy == busy
    sup2.runner.of("ql").finish(0)
    await settle(sup2, clock2, 3)
    assert sup2._last_busy == busy                                                             # nor by its end


async def test_a_never_alone_job_takes_only_the_room_no_other_due_job_can_use():
    from test_jobs_supervisor import light, make
    sup, _ = make([light("ql", 1, weight_mb=100, interval_min=1, never_alone=True, catchup=False),
                   light("filing", 56, weight_mb=100, interval_min=15)], free=150)                # room for one of the two
    await sup.step()
    assert sup.runner.started == ["filing"]                                                    # looked at last despite its priority 1
    st = await sup.state.load_all()
    assert "it never runs alone" in st["ql"].state_reason
    sup2, _ = make([light("ql", 1, weight_mb=100, interval_min=1, never_alone=True, catchup=False),
                    light("filing", 56, weight_mb=100, interval_min=15)], free=250)
    await sup2.step()
    assert set(sup2.runner.started) == {"ql", "filing"}                                        # room for both: both run
