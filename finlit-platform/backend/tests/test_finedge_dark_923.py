"""Task #923, B1 + B4 (22 Dec 2026): after FinEdge ends (22 Jan 2027, 23:59 IST) it may go dark without ever refusing the key: timeouts,
refused connections, 5xx, 404 everywhere or empty answers. The safety net must start for every one of those shapes (a streak of bad answers on
the core datasets over at least DARK_MIN_S, then every probe bad too, so one blip never flips it); an empty platform answer where empty means
"missing" goes to the stored copy first; and a rebuild never replaces a stored report with one that has less (finlit/dataplatform.py,
finlit/finedge.py, finlit/worker.py). No Postgres or Redis needed: both are stood in for here; tests/test_dataplatform.py covers the stored
copy and the Console with the real ones."""
import asyncio
import json

import httpx
import pytest
import redis.asyncio as aioredis

from finlit import dataplatform as dp
from finlit import worker as W
from finlit.config import Settings
from finlit.finedge import FinEdgeClient, FinEdgeError

FKEY, PKEY = "FINEDGE-SECRET-KEY-1234", "PLATFORM-SECRET-KEY-5678"
GOOD = {"data": [{"date": "2026-03-31", "value": 100}]}
STORED = {"data": [{"date": "2026-03-31", "value": 7}]}


def _settings(**kw):
    return Settings(**{"finedge_api_key": FKEY, "finedge_mode": "live", "database_url": "postgresql://x/y", "redis_url": "redis://fake:6379/0",
                       "data_platform_api_key": PKEY, "data_platform_base_url": "https://data.finlitventures.com/compat/finedge/v1", **kw})


class FakeRedis:
    store: dict = {}

    def __init__(self):
        self.d = FakeRedis.store

    async def get(self, k):
        v = self.d.get(k)
        return v.encode() if isinstance(v, str) else v

    async def set(self, k, v, nx=False, ex=None):
        if nx and k in self.d:
            return None
        self.d[k] = v
        return True

    async def delete(self, *ks):
        for k in ks:
            self.d.pop(k, None)

    async def aclose(self):
        pass


class Upstream:
    """FinEdge stood in for: every request answered by `how` ('timeout', 'refused', an int status, or a (status, json) pair), except `good` paths."""

    def __init__(self, how, good=()):
        self.how, self.good, self.seen = how, good, []

    def handler(self, request):
        self.seen.append(request.url.path)
        if any(request.url.path.endswith(g) for g in self.good):
            return httpx.Response(200, json=GOOD)
        if self.how == "timeout":
            raise httpx.ConnectTimeout("slow", request=request)
        if self.how == "refused":
            raise httpx.ConnectError("connection refused", request=request)
        if isinstance(self.how, tuple):
            return httpx.Response(self.how[0], json=self.how[1])
        return httpx.Response(self.how, json={"message": "error"})

    @property
    def transport(self):
        return httpx.MockTransport(self.handler)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    FakeRedis.store = {}
    monkeypatch.setattr(aioredis.Redis, "from_url", classmethod(lambda cls, *a, **k: FakeRedis()))
    dp.reset()
    dp.set_pool(None)
    dp.PLATFORM_INNER.clear()
    dp.PLATFORM_INNER["transport"] = httpx.MockTransport(lambda r: httpx.Response(200, json={"data": [{"from": "platform"}]}))
    monkeypatch.setattr(dp, "DARK_MIN_S", 0.0)          # the streak's time span is tested on its own below
    yield
    dp.reset()
    dp.PLATFORM_INNER.clear()


async def _no_wait(seconds):
    await asyncio.sleep(0)


async def _calls(c, n, path="/company-profile/ACME"):
    c._sleep = _no_wait          # the client's own backoff after a 503 (its pacing is tested elsewhere): not waited out here
    out = []
    for _ in range(n):
        try:
            out.append(await c.get(path, retries=0))
        except FinEdgeError as e:
            out.append(e)
    return out


# ------------------------------------------------------------------------------------------------ the pure rules
@pytest.mark.parametrize("status,payload,answered,want", [
    (None, None, False, "no answer"), (503, None, False, "HTTP 503"), (404, None, False, "HTTP 404"), (403, None, False, "HTTP 403"),
    (429, None, False, ""), (422, None, False, ""), (200, {"data": []}, True, "empty answer"), (200, {"symbol": "TCS"}, True, "empty answer"),
    (200, GOOD, True, None)])
def test_what_one_answer_says_about_finedge(status, payload, answered, want):
    assert dp.outcome_of(status, payload, answered=answered) == want


def test_the_streak_needs_twelve_bad_core_answers_in_a_row_over_two_minutes(monkeypatch):
    monkeypatch.setattr(dp, "DARK_MIN_S", 120.0)
    assert not any(dp.note_outcome("/company-profile/X", "no answer", now=t) for t in range(11))
    assert not dp.note_outcome("/company-profile/X", "no answer", now=60)            # 12 in a row, but within a minute: a burst, not gone
    assert dp.note_outcome("/quote", "HTTP 503", now=130)                             # 13 over 130 s: confirm with the probes
    dp.note_outcome("/financials/X", None)                                            # one answer with figures resets it
    assert dp._DARK["streak"] == 0
    for _ in range(30):
        dp.note_outcome("/dividend/X", "no answer")                                   # not a core dataset: never counted
        dp.note_outcome("/quote", "")                                                 # a rate limit or a 422: FinEdge is there, not counted
    assert dp._DARK["streak"] == 0


def test_the_dates_say_the_configured_end():
    import inspect
    from finlit import finedge_capture as fc, finedge_end
    for mod in (dp, fc):
        src = inspect.getsource(mod)
        assert "FinEdge stops on 20 Dec" not in src and "plan ended on 20 Dec" not in src and "ended at 23:59 IST that day" not in src
        assert "26 Dec" not in src
    assert finedge_end.LAST_DAY_TEXT in dp.__doc__


# ------------------------------------------------------------------------------------------------ every shape of "dark" starts the net
@pytest.mark.parametrize("how", ["timeout", "refused", 503, 500, 404, (200, {"data": []}), (200, {"symbol": "ACME", "company_name": "Acme"})])
async def test_finedge_dark_in_any_form_moves_to_the_platform_and_says_why(how, caplog):
    up = Upstream(how)
    async with FinEdgeClient(_settings(), transport=up.transport) as c:
        out = await _calls(c, dp.DARK_STREAK)
        assert out[-1] == {"data": [{"from": "platform"}]}                            # the 12th call: confirmed, the platform answers
        assert all(isinstance(o, FinEdgeError) for o in out[:-1]) if not isinstance(how, tuple) else all(o == how[1] for o in out[:-1])
        asked = len(up.seen)
        assert await c.get("/financials/ACME", {"statement_code": "pl"}, retries=0) == {"data": [{"from": "platform"}]}
        assert len(up.seen) == asked                                                  # once dark, FinEdge is not asked again
    probes = [p for p in up.seen if p.endswith(("/company-profile/TCS", "/company-profile/INFY", "/quote"))]
    assert len(probes) == 3                                                           # every probe was asked and answered badly
    refused = json.loads(FakeRedis.store[dp.REDIS_KEY])["refused"]
    assert refused["kind"] == "dark" and refused["status"] is None and "12 core answers in a row failed" in refused["reason"]
    assert "3 of 3 checks" in refused["reason"] and dp.snapshot()["refused"]
    assert "FinEdge went dark" in caplog.text and FKEY not in caplog.text and FKEY not in json.dumps(refused)


async def test_one_blip_never_flips_it_when_a_probe_still_answers_with_figures():
    up = Upstream("timeout", good=("/company-profile/TCS",))
    async with FinEdgeClient(_settings(), transport=up.transport) as c:
        out = await _calls(c, dp.DARK_STREAK)
    assert isinstance(out[-1], FinEdgeError) and not dp.snapshot()["refused"] and dp._DARK["streak"] == 0
    assert dp.REDIS_KEY not in FakeRedis.store


async def test_a_refused_key_still_works_as_before_and_is_not_dark():
    up = Upstream(403)
    async with FinEdgeClient(_settings(), transport=up.transport) as c:
        assert await c.get("/company-profile/ACME", retries=0) == {"data": [{"from": "platform"}]}
    refused = json.loads(FakeRedis.store[dp.REDIS_KEY])["refused"]
    assert refused["status"] == 403 and "kind" not in refused and not dp.is_dark()


# ------------------------------------------------------------------------------------------------ B4: an empty platform answer
async def test_an_empty_platform_answer_for_a_core_dataset_goes_to_the_stored_copy_first(monkeypatch):
    dp.apply_snapshot({"modes": {"profile": "platform", "dividends": "platform"}})
    dp.PLATFORM_INNER["transport"] = httpx.MockTransport(lambda r: httpx.Response(200, json={"data": []}))
    held = {}

    async def frozen(path, params):
        return (held[path], "2026-12-26T18:00:00") if path in held else None
    monkeypatch.setattr(dp, "frozen", frozen)
    held["/company-profile/TCS"] = STORED
    held["/dividend/TCS"] = STORED
    async with FinEdgeClient(_settings(), transport=Upstream(200).transport) as c:
        assert await c.get("/company-profile/TCS") == STORED                      # empty where that means missing: the stored copy
        assert await c.get("/company-profile/NEW") == {"data": []}                # nothing stored either: the empty answer, as before
        assert await c.get("/dividend/TCS") == {"data": []}                       # no dividends is a real answer: served as it is


# ------------------------------------------------------------------------------------------------ it clears by itself
class FakeConn:
    def __init__(self, sql):
        self.sql = sql

    async def execute(self, q, *a):
        self.sql.append(q)

    def transaction(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class FakePool:
    def __init__(self):
        self.sql = []

    def acquire(self):
        return FakeConn(self.sql)


async def test_dark_clears_by_itself_once_every_probe_answers_with_figures_but_a_refused_key_does_not():
    pool = FakePool()
    dp.set_pool(pool)
    body = {"modes": {}, "refused": {"kind": "dark", "status": None, "since": "2026-12-27T00:00:00Z", "reason": "x"}}
    FakeRedis.store[dp.REDIS_KEY] = json.dumps(body)
    dp.apply_snapshot(body)
    async with FinEdgeClient(_settings(), transport=Upstream("timeout").transport) as c:
        assert not await dp.recover_dark(c)                                         # still dark: stays
    FakeRedis.store.pop(dp.DARK_LOCK + ":recheck", None)
    async with FinEdgeClient(_settings(), transport=Upstream(200, good=("/company-profile/TCS", "/company-profile/INFY", "/quote")).transport) as c:
        assert await dp.recover_dark(c)
    assert not dp.snapshot()["refused"] and json.loads(FakeRedis.store[dp.REDIS_KEY])["refused"] is None
    assert any("DELETE FROM data_source_state" in q and "'dark'" in q for q in pool.sql) and any("FinEdge answers again" in q for q in pool.sql)
    refused = {"modes": {}, "refused": {"status": 403, "since": "2026-12-27T00:00:00Z"}}
    dp.apply_snapshot(refused)
    FakeRedis.store.pop(dp.DARK_LOCK + ":recheck", None)
    async with FinEdgeClient(_settings(), transport=Upstream(200, good=("/company-profile/TCS", "/company-profile/INFY", "/quote")).transport) as c:
        assert not await dp.recover_dark(c)                                         # a refused key is cleared in the Console only
    assert dp.snapshot()["refused"]


# ------------------------------------------------------------------------------------------------ a rebuild never overwrites with less
FULL = {"summary": {"quote": {"price": 3500.0}, "profile": {"sector": "IT"}},
        "financials": {"yearly": {"pl": {"periods": ["FY25", "FY26"]}, "bs": {"periods": ["FY25", "FY26"]}}, "quarterly": {"pl": {"periods": ["Sep 2026"]}}},
        "ratios": {"latest": {"roe": 40}}}
EMPTY = {"summary": {"quote": {"price": None}, "profile": {}}, "financials": {"yearly": {"pl": {"periods": []}, "bs": {"periods": []}},
                                                                             "quarterly": {"pl": {"periods": []}}}, "ratios": {"latest": {}}}


def test_what_a_new_report_lacks_that_the_stored_one_has():
    assert W.thinner_than_stored(EMPTY, FULL) == ["price", "profile", "yearly P&L", "balance sheet", "quarterly P&L", "ratios"]
    assert W.thinner_than_stored(FULL, FULL) == [] and W.thinner_than_stored(EMPTY, {}) == []     # a company never stored: built as before
    fewer = json.loads(json.dumps(FULL))
    fewer["financials"]["yearly"]["pl"]["periods"] = ["FY26"]
    assert W.thinner_than_stored(fewer, FULL) == []                                   # fewer periods is not "nothing": the rebuild goes ahead


class FakeStore:
    def __init__(self, sections):
        self.sections, self.reads, self.redis = sections, [], self

    async def get_section(self, symbol, statement, name):
        self.reads.append((symbol, statement, name))
        return (json.dumps(self.sections[name]).encode(), '"e"') if name in self.sections else None

    async def set(self, k, v, ex=None):
        self.note = (k, json.loads(v), ex)


@pytest.mark.parametrize("errors", ["404", "empty"])
async def test_404_or_empty_core_parts_keep_the_stored_report_and_say_why(errors):
    st = FakeStore(FULL)
    bundle = {"requestedStatement": "consolidated", "errors": {k: "404" for k in W.CORE_PARTS} if errors == "404" else {},
              **({} if errors == "404" else {k: {"data": []} for k in W.CORE_PARTS})}
    with pytest.raises(FinEdgeError) as e:
        await W._keep_if_thinner(st, "TCS", bundle, EMPTY)
    assert "kept the stored report" in str(e.value) and "did not answer" not in str(e.value)   # not a retry loop: the next scheduled run asks again
    key, note, ex = st.note
    assert key == "ingest:kept:TCS:consolidated" and note["missing"][0] == "price" and ex == W.KEPT_NOTE_S


async def test_a_full_load_never_reads_the_store_and_a_first_load_is_built():
    full = {k: GOOD for k in W.CORE_PARTS}
    st = FakeStore(FULL)
    await W._keep_if_thinner(st, "TCS", {"errors": {}, **full}, FULL)
    assert st.reads == []                                                             # every core part had figures: no extra read
    st = FakeStore({})
    await W._keep_if_thinner(st, "NEWCO", {"errors": {k: "404" for k in W.CORE_PARTS}}, EMPTY)   # nothing stored: nothing to keep


def test_the_rebuild_guard_runs_before_any_section_can_be_saved():
    import inspect
    src = inspect.getsource(W._build_sections)
    assert src.index("snapshot.build(bundle)") < src.index("_keep_if_thinner(") < src.index("return sections")


class IngestStore(FakeStore):
    """A store that holds a full report for TCS; anything that would write a report is recorded."""

    def __init__(self):
        super().__init__(FULL)
        self.writes, self.runs, self.pool = [], [], None

    async def company(self, symbol):
        return None

    async def save_snapshot(self, *a, **k):
        self.writes.append("snapshot")

    async def save_score_only(self, *a, **k):
        self.writes.append("score")

    async def log_run(self, symbol, statement, status, calls, duration, errors):
        self.runs.append((status, errors))

    def __getattr__(self, name):          # every other store call the load may make (candles, notes): a harmless no-op
        async def noop(*a, **k):
            return None
        return noop


class NothingClient:
    """FinEdge after the end in its "404 everywhere" shape: every core part answers 404, the prices come from FinLit's own candles."""
    calls = 0

    def __init__(self):
        self.settings = _settings()

    async def fetch_bundle(self, symbol, statement, low=False, **k):
        return {"symbol": symbol, "statement": statement, "requestedStatement": statement,
                "errors": {p: "404" for p in W.CORE_PARTS if p != "daily_quotes"},
                "daily_quotes": {"data": [{"date": "2026-12-24", "close": 3600.0, "open": 3590, "high": 3610, "low": 3580, "volume": 1}]}}

    async def get(self, *a, **k):
        raise FinEdgeError("x", 404, "not found")


async def test_404_everywhere_never_overwrites_the_stored_report(monkeypatch):
    monkeypatch.setattr(W, "_exchange_candles", lambda *a, **k: asyncio.sleep(0))
    st = IngestStore()
    res = await W.ingest_one(NothingClient(), st, "TCS")
    assert st.writes == [] and res["status"] == "failed" and "kept the stored report" in str(res["errors"])
    assert st.runs and st.runs[0][0] == "failed"


@pytest.mark.parametrize("answer,cleared", [({"data": []}, False), ({"symbol": "RELIANCE"}, False), ({"data": [{"ltp": 1400.0}]}, True)])
async def test_the_canary_steps_the_net_back_only_on_an_answer_with_figures(monkeypatch, answer, cleared):
    from finlit import data_source
    from finlit import finedge as fe
    from finlit.jobs import cli
    seen = []

    async def get(self, *a, **k):
        return answer

    async def clear(pool, redis, actor):
        seen.append(actor)
    monkeypatch.setattr(fe.FinEdgeClient, "get", get)
    monkeypatch.setattr(data_source, "clear_refused", clear)
    monkeypatch.setattr(cli, "clear_credential", lambda *a, **k: asyncio.sleep(0))
    store = type("S", (), {"pool": None, "redis": None})()
    out = await cli.finedge_probe(_settings(), store)
    assert (seen == ["canary"]) is cleared and (out == "answered") is cleared


def test_the_admin_alert_says_finedge_stopped_answering_not_refused():
    from finlit import data_source
    key, subject, body = data_source.fallback_alert({"modes": {}, "refused": {"kind": "dark", "status": None, "since": "2026-12-27T00:05:00Z",
                                                                               "reason": "12 core answers in a row failed (last: no answer)"}})
    assert key == "finedge:fallback" and "stopped answering" in subject and "HTTP" not in body and "no answer" in body and "by itself" in body
