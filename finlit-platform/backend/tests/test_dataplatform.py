"""Part 13 (30 Nov 2026): the switch from FinEdge to the FinLit Data Platform. Each mode, the main and per-dataset switches with undo and the log,
the compare view and its CSV, the safety net (FinEdge refuses the key), the nightly shadow job and readiness, and that neither key ever reaches a
log, a URL, a stored row or an answer. FinEdge and the platform are both MockTransports: no network."""
import asyncio
import dataclasses
import gzip
import hashlib
import json
import logging
from datetime import timedelta

import httpx
import pytest

from finlit import data_source as dsrc
from finlit import dataplatform as dp
from finlit.dataplatform_compare import compare_payloads, side_by_side
from finlit.finedge import FinEdgeClient, FinEdgeError, bundle_requests
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mailer_387 import _admin

FKEY, PKEY = "FINEDGE-SECRET-KEY-1234", "PLATFORM-SECRET-KEY-5678"
BASE = "https://data.finlitventures.com/compat/finedge/v1"


def _settings(**kw):
    return make_settings(**{"finedge_mode": "live", "finedge_api_key": FKEY, "data_platform_api_key": PKEY, "data_platform_base_url": BASE, **kw})


class Provider:
    """A fake provider: records every request it receives and answers from `answers` (path -> (status, json))."""

    def __init__(self, answers=None, default=(200, {"data": [{"date": "2026-03-31", "value": 100}]})):
        self.seen, self.answers, self.default = [], answers or {}, default

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        path = request.url.path
        for p, a in self.answers.items():
            if path.endswith(p):
                return httpx.Response(a[0], json=a[1])
        return httpx.Response(self.default[0], json=self.default[1])

    @property
    def transport(self):
        return httpx.MockTransport(self.handler)


@pytest.fixture
async def clean(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE data_source_mode, data_source_log, data_source_state, data_source_night, data_source_diff, finedge_raw")
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", dsrc.META_CURSOR)
    await store.redis.delete(dp.REDIS_KEY, dp.CONFIRM_LOCK, "jobs:cred:finedge")
    dp.reset()
    dp.set_pool(store.pool)
    dp.PLATFORM_INNER.clear()
    yield store
    dp.reset()
    dp.set_pool(None)
    dp.PLATFORM_INNER.clear()


async def _modes(store, **modes):  # noqa: F811
    for ds, m in modes.items():
        await dsrc.set_mode(store.pool, store.redis, "owner@example.com", ds, m)


async def _raw(store, path, params, payload, symbol=None, status=200):  # noqa: F811
    from finlit.finedge_capture import req_key
    body = json.dumps(payload).encode()
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                           "VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9, 1)", req_key(path, params), path.split("/")[1], path, json.dumps(params),
                           symbol, status, len(body), hashlib.sha256(body).hexdigest(), gzip.compress(body))


# ------------------------------------------------------------------------------------------------ pure parts
def test_every_request_the_site_makes_has_a_dataset():
    from finlit import finedge_capture as fc
    from datetime import date
    paths = [p for p, _, _ in bundle_requests("M&M", "consolidated").values()]
    paths += [r["path"] for r in fc.company_rows("TCS", 1, date(2026, 11, 30)) + fc.market_rows(date(2026, 11, 30))]
    paths += ["/stock-symbols", "/stock-search", "/index/market-price/daily-feed", "/commodity-price/123", "/notes/TCS", "/results-calendar", "/ipo-calendar"]
    missing = sorted({p for p in paths if dp.dataset_of(p) is None})
    assert not missing, missing
    assert {dp.dataset_of(p) for p in paths} == set(dp.DATASET_NAMES)        # every dataset is reachable
    assert dp.dataset_of("/quote") == "quote" and dp.dataset_of("/quote-something") is None


def test_the_platform_request_carries_its_key_only_in_the_header_and_never_finedges():
    seen = []
    t = dp.PlatformTransport(BASE, PKEY, httpx.MockTransport(lambda r: (seen.append(r), httpx.Response(200, json={}))[1]))
    orig = httpx.Request("GET", "https://data.finedgeapi.com/api/v1/company-profile/M%26M", params={"token": FKEY, "Token": FKEY, "TOKEN": FKEY, "a": "1"},
                         headers={"Cookie": "s=1", "Authorization": "Bearer other"})
    out = t.build(orig)
    assert str(out.url) == BASE + "/company-profile/M%26M?a=1"
    assert out.headers["authorization"] == f"Bearer {PKEY}" and "cookie" not in out.headers
    assert FKEY not in str(out.url) + str(dict(out.headers)) and PKEY not in str(out.url)
    with pytest.raises(ValueError):
        dp.PlatformTransport("http://data.finlitventures.com/compat/finedge/v1", PKEY)    # never a key over plain http


def test_keys_never_appear_in_settings_or_redacted_text():
    s = _settings()
    assert FKEY not in repr(s) and PKEY not in repr(s)
    text = f"url?token={FKEY}&x=1 Authorization: Bearer {PKEY} {FKEY} {PKEY.replace('-', '%2D')}"
    clean = dp.redact_secrets(text, FKEY, PKEY)
    assert FKEY not in clean and PKEY not in clean and "Bearer ***" in clean


def test_modes_default_to_finedge_and_a_lost_redis_falls_back_to_finedge():
    dp.reset()
    s = _settings(redis_url="redis://127.0.0.1:1/0")
    assert dp.route("/dividend/TCS", s) == ("finedge", False)
    dp.apply_snapshot({"modes": {"dividends": "platform", "nope": "platform", "profile": "weird"}})
    assert dp.route("/dividend/TCS", s)[0] == "platform" and dp.route("/company-profile/TCS", s)[0] == "finedge"
    assert dp.route("/unknown-path", s) == ("finedge", False)
    dp._SNAP["ok"] -= dp.STALE_S + 1                                         # Redis unreadable for more than 5 minutes ...
    asyncio.run(dp.refresh(s))
    assert dp.route("/dividend/TCS", s)[0] == "finedge"                       # ... and every dataset is on FinEdge again
    dp.reset()


def test_the_05_percent_rule_lines_rows_up_by_date_whatever_their_order():
    fe = {"data": [{"date": "2026-03-31", "sales": 1000, "name": "TCS"}, {"date": "2025-03-31", "sales": 900}]}
    assert compare_payloads(fe, {"data": [{"date": "2025-03-31", "sales": 904}, {"date": "2026-03-31", "sales": 1004.9, "name": "TCS"}]})["status"] == "match"
    off = compare_payloads(fe, {"data": [{"date": "2026-03-31", "sales": 1006, "name": "TCS"}, {"date": "2025-03-31"}]})
    assert off["status"] == "mismatch" and {d["field"] for d in off["diffs"]} == {"data[date=2026-03-31,name=TCS].sales", "data[date=2025-03-31].sales"}
    assert compare_payloads(fe, None)["status"] == "missing"
    rows = side_by_side(fe, {"data": [{"date": "2026-03-31", "sales": 1000, "name": "TCS"}]})
    assert [r["off"] for r in rows if r["field"].endswith("sales")] == [False, True]


# ------------------------------------------------------------------------------------------------ the modes
@pytest.mark.integration
async def test_finedge_mode_is_todays_request_and_the_platform_is_never_asked(clean):
    fe, pf = Provider(), Provider()
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        a = await c.get("/dividend/TCS", {"x": "1"})
    async with FinEdgeClient(_settings(), transport=fe.transport, routed=False) as c:
        b = await c.get("/dividend/TCS", {"x": "1"})
    assert a == b and len(fe.seen) == 2 and pf.seen == []
    assert str(fe.seen[0].url) == str(fe.seen[1].url) == f"https://data.finedgeapi.com/api/v1/dividend/TCS?x=1&token={FKEY}"


@pytest.mark.integration
async def test_shadow_serves_finedge_and_compares_with_the_platform_in_the_background(clean, monkeypatch):
    await _modes(clean, dividends="shadow")
    fe, pf = Provider(), Provider(default=(200, {"data": [{"date": "2026-03-31", "value": 103}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    monkeypatch.setattr(dp, "SHADOW_SAMPLE", 1.0)
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        got = await c.get("/dividend/TCS")
        assert got == {"data": [{"date": "2026-03-31", "value": 100}]}               # the visitor gets FinEdge's answer, untouched
        for _ in range(100):
            if c._shadow.done:
                break
            await asyncio.sleep(0.02)
    assert len(pf.seen) == 1 and pf.seen[0].headers["authorization"] == f"Bearer {PKEY}" and "token" not in str(pf.seen[0].url)
    async with clean.pool.acquire() as conn:
        n = await conn.fetchrow("SELECT compared, mismatched FROM data_source_night WHERE dataset = 'dividends' AND source = 'live'")
        diff = await conn.fetchrow("SELECT field, finedge, platform, diff_pct FROM data_source_diff WHERE dataset = 'dividends'")
    assert (n["compared"], n["mismatched"]) == (1, 1) and (diff["finedge"], diff["platform"], round(diff["diff_pct"], 2)) == ("100", "103", 2.91)


@pytest.mark.integration
async def test_platform_mode_serves_the_platform_then_the_stored_copy(clean):
    await _modes(clean, dividends="platform", profile="platform")
    fe, pf = Provider(), Provider({"/company-profile/TCS": (404, {"message": "not found"})}, default=(200, {"data": [{"date": "2026-03-31", "value": 7}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    await _raw(clean, "/company-profile/TCS", {}, {"data": {"name": "TCS (stored)"}}, "TCS")
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        assert await c.get("/dividend/TCS") == {"data": [{"date": "2026-03-31", "value": 7}]}
        assert await c.get("/company-profile/TCS") == {"data": {"name": "TCS (stored)"}}      # the platform had nothing: the stored copy
        assert await c.get("/peers/TCS") == {"data": [{"date": "2026-03-31", "value": 100}]}  # another dataset, still on FinEdge
    assert [r.url.path for r in fe.seen] == ["/api/v1/peers/TCS"]


@pytest.mark.integration
async def test_an_empty_platform_answer_is_a_real_answer_not_a_reason_for_old_data(clean):
    await _modes(clean, dividends="platform")
    pf = Provider(default=(200, {"data": []}))                                   # no dividends: what FinEdge would have said too
    dp.PLATFORM_INNER["transport"] = pf.transport
    await _raw(clean, "/dividend/TCS", {}, {"data": [{"date": "2019-08-01", "amount": 5}]}, "TCS")
    async with FinEdgeClient(_settings(), transport=Provider().transport) as c:
        assert await c.get("/dividend/TCS") == {"data": []}


@pytest.mark.integration
@pytest.mark.parametrize("answer", ["422", "503", "429", "timeout"])
async def test_a_platform_that_cannot_answer_keeps_finlits_last_good_data_and_is_logged(clean, caplog, answer):
    await _modes(clean, dividends="platform")
    def handler(request):
        if answer == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(int(answer), json={"detail": "cannot answer exactly"})
    dp.PLATFORM_INNER["transport"] = httpx.MockTransport(handler)
    await _raw(clean, "/dividend/TCS", {}, {"data": [{"date": "2025-08-01", "amount": 24}]}, "TCS")
    fe = Provider()
    caplog.set_level(logging.WARNING, logger="finlit.dataplatform")
    dp._NOTED.update(at=float("-inf"), n=0)                                 # one warning a minute: start this test's minute
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        assert await c.get("/dividend/TCS") == {"data": [{"date": "2025-08-01", "amount": 24}]}    # the last good data FinLit holds, no error
        with pytest.raises(FinEdgeError) as e:                                                     # nothing stored: the caller keeps what it shows
            await c.get("/dividend/INFY")
    assert e.value.status == 503 and "keeps its last good figures" in str(e.value) and e.value.keep_last_good and fe.seen == []   # never FinEdge
    assert "platform could not answer /dividend/TCS" in caplog.text and ("no answer" if answer == "timeout" else f"HTTP {answer}") in caplog.text
    # a report part the platform could not answer: the whole stored report is kept (no section overwritten with nothing)
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        got, errors = await c._fetch_many({"dividends": ("/dividend/INFY", {}, 5)})
    assert got == {} and errors == {"dividends": "keep"}


@pytest.mark.integration
async def test_unknown_company_and_empty_wrapper_follow_the_platforms_meaning(clean):
    await _modes(clean, dividends="platform")
    pf = Provider({"/dividend/NOPE": (404, {"detail": "unknown company"})}, default=(200, {"data": []}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=Provider().transport) as c:
        assert await c.get("/dividend/TCS") == {"data": []}                                   # nothing for that request: the empty wrapper, served
        with pytest.raises(FinEdgeError) as e:
            await c.get("/dividend/NOPE")
    assert e.value.status == 404                                                               # FinEdge's own "no such data"


@pytest.mark.integration
async def test_frozen_mode_serves_the_stored_copy_even_for_a_different_date_window(clean):
    await _modes(clean, corporate_actions="frozen")
    fe, pf = Provider(), Provider()
    dp.PLATFORM_INNER["transport"] = pf.transport
    await _raw(clean, "/corporate-actions/all", {"symbol": "TCS", "from_date": "1990-01-01", "to_date": "2026-11-29"}, {"data": [{"ex_date": "2026-01-10"}]}, "TCS")
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        got = await c.get("/corporate-actions/all", {"symbol": "TCS", "from_date": "2020-01-01", "to_date": "2027-12-31"})
    assert got == {"data": [{"ex_date": "2026-01-10"}]} and fe.seen == [] and pf.seen == []


# ------------------------------------------------------------------------------------------------ the safety net
@pytest.mark.integration
async def test_a_refused_finedge_key_falls_through_to_the_platform_then_the_stored_copy(clean):
    fe = Provider(default=(403, {"message": "Invalid token"}))
    pf = Provider({"/dividend/TCS": (404, {"message": "none"}), "/dividend/INFY": (404, {"message": "none"})},
                  default=(200, {"data": [{"date": "2026-03-31", "value": 9}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    await _raw(clean, "/dividend/TCS", {}, {"data": [{"date": "2025-08-01", "amount": 24}]}, "TCS")
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        assert await c.get("/company-profile/RELIANCE", retries=0) == {"data": [{"date": "2026-03-31", "value": 9}]}
        asked = len(fe.seen)
        assert await c.get("/dividend/TCS", retries=0) == {"data": [{"date": "2025-08-01", "amount": 24}]}   # platform 404: the stored copy
        assert len(fe.seen) == asked                                                  # once confirmed, FinEdge is not asked again
        with pytest.raises(FinEdgeError) as e:
            await c.get("/dividend/INFY", retries=0)                                  # nothing anywhere: FinEdge's own "not found", no error page
        assert e.value.status == 404
    assert [r.url.path for r in fe.seen][:2] == ["/api/v1/company-profile/RELIANCE", "/api/v1/company-profile/TCS"]   # confirmed by a second request
    body = json.loads(await clean.redis.get(dp.REDIS_KEY))
    assert body["refused"]["status"] == 403
    await dsrc.set_mode(clean.pool, clean.redis, "owner@example.com", "peers", "shadow")   # an admin switch in the same minute never erases it
    assert json.loads(await clean.redis.get(dp.REDIS_KEY))["refused"]["status"] == 403 and dp.snapshot()["refused"]
    state = await dsrc.sync(clean.pool, clean.redis)                                  # kept in Postgres
    assert state["refused"]["status"] == 403
    alert = dsrc.fallback_alert(state)
    assert alert[0] == "finedge:fallback" and "Visitors see no error page" in alert[2]
    await dsrc.clear_refused(clean.pool, clean.redis, "owner@example.com")
    assert (await dsrc.sync(clean.pool, clean.redis))["refused"] is None
    await clean.redis.set(dp.REDIS_KEY, json.dumps({"modes": {}, "refused": {"status": 403}}))     # a stale copy in Redis never brings it back
    assert (await dsrc.sync(clean.pool, clean.redis))["refused"] is None
    await clean.redis.set(dp.REDIS_KEY, json.dumps({"modes": {}, "refused": {"status": 401, "since": "2999-01-01T00:00:00Z"}}))
    assert (await dsrc.sync(clean.pool, clean.redis))["refused"]["status"] == 401              # a newer refusal only Redis held is kept


@pytest.mark.integration
@pytest.mark.parametrize("status", [402, 410])
async def test_a_plan_that_ended_with_402_or_410_also_falls_through(clean, status):
    # task #773 (FinEdge ended on 20 Dec 2026 at 23:59 IST): a provider may say "your plan has ended" with 402 Payment Required or 410 Gone,
    # not only 401/403. Confirmed by a second, different request answering the same way, the safety net moves to the platform
    fe = Provider(default=(status, {"message": "subscription expired"}))
    pf = Provider(default=(200, {"data": [{"date": "2026-03-31", "value": 9}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        assert await c.get("/company-profile/RELIANCE", retries=0) == {"data": [{"date": "2026-03-31", "value": 9}]}
    assert [r.url.path for r in fe.seen][:2] == ["/api/v1/company-profile/RELIANCE", "/api/v1/company-profile/TCS"]   # confirmed by a second request
    assert json.loads(await clean.redis.get(dp.REDIS_KEY))["refused"]["status"] == status and dp.snapshot()["refused"]


@pytest.mark.integration
async def test_a_402_on_one_endpoint_only_is_not_a_refused_key(clean):
    fe = Provider({"/segment-revenue/TCS": (402, {"message": "not in your plan"})})
    pf = Provider()
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        with pytest.raises(FinEdgeError) as e:
            await c.get("/segment-revenue/TCS", retries=0)
    assert e.value.status == 402 and pf.seen == [] and not dp.snapshot()["refused"]


@pytest.mark.integration
async def test_one_endpoint_the_plan_lacks_is_not_a_refused_key(clean):
    fe = Provider({"/segment-revenue/TCS": (403, {"message": "not in your plan"})})
    pf = Provider()
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        with pytest.raises(FinEdgeError) as e:
            await c.get("/segment-revenue/TCS", retries=0)
    assert e.value.status == 403 and pf.seen == [] and not dp.snapshot()["refused"]


@pytest.mark.integration
async def test_no_key_reaches_a_log_a_url_or_a_stored_row(clean, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    for name in ("httpx", "httpcore", "finlit"):                               # every level, restored afterwards (other tests rely on httpx at WARNING)
        monkeypatch.setattr(logging.getLogger(name), "level", logging.DEBUG)
    await _modes(clean, dividends="shadow", peers="platform")
    monkeypatch.setattr(dp, "SHADOW_SAMPLE", 1.0)
    fe = Provider({"/ratios/TCS": (500, {"message": f"echo token={FKEY} {FKEY}"})})
    pf = Provider(default=(200, {"data": [{"date": "2026-03-31", "value": f"{PKEY} {FKEY}"}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    async with FinEdgeClient(_settings(), transport=fe.transport) as c:
        await c.get("/dividend/TCS")
        await c.get("/peers/TCS")
        with pytest.raises(FinEdgeError) as e:
            await c.get("/ratios/TCS", retries=0)
        assert FKEY not in str(e.value)
        for _ in range(100):
            if c._shadow.done:
                break
            await asyncio.sleep(0.02)
    for r in pf.seen:
        assert FKEY not in str(r.url) + str(dict(r.headers)) and PKEY not in str(r.url)
    assert FKEY not in caplog.text and PKEY not in caplog.text
    async with clean.pool.acquire() as conn:
        for t in ("data_source_mode", "data_source_log", "data_source_state", "data_source_night", "data_source_diff"):
            dump = json.dumps([dict(r) for r in await conn.fetch(f"SELECT * FROM {t}")], default=str)   # nosec B608 - fixed table names
            assert FKEY not in dump and PKEY not in dump, t
    async for k in clean.redis.scan_iter(match="dataplatform:*"):
        v = await clean.redis.get(k)
        assert FKEY.encode() not in (v or b"") and PKEY.encode() not in (v or b"")


# ------------------------------------------------------------------------------------------------ switches, log, undo, readiness
@pytest.mark.integration
async def test_switches_are_logged_and_undone_and_the_main_switch_respects_readiness(clean):
    p, r = clean.pool, clean.redis
    await dsrc.set_mode(p, r, "a@x", "profile", "shadow")
    async with p.acquire() as conn:
        for i in range(4):                                                          # four clean nights for profile only
            await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) VALUES ($1, 'profile', 100, 100, true)",
                               dsrc.night_of() - timedelta(days=i))
        await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) VALUES ($1, 'dividends', 100, 90, true)", dsrc.night_of())
        ready = {x["dataset"]: x for x in await dsrc.readiness(conn)}
    assert ready["profile"]["ready"] and ready["profile"]["cleanNights"] == 4 and not ready["dividends"]["ready"] and ready["dividends"]["matchRate"] == 90.0
    async with p.acquire() as conn:                                               # a night with no finished comparison ends the run of clean nights
        await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) VALUES ($1, 'segments', 100, 100, true), "
                           "($2, 'segments', 100, 100, true), ($3, 'segments', 100, 100, true), ($4, 'segments', 100, 100, true)",
                           dsrc.night_of(), dsrc.night_of() - timedelta(days=1), dsrc.night_of() - timedelta(days=3), dsrc.night_of() - timedelta(days=4))
        await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) VALUES ($1, 'peers', 10, 10, true), ($2, 'peers', 10, 10, false), "
                           "($3, 'peers', 10, 10, true), ($4, 'peers', 10, 10, true)", dsrc.night_of(), dsrc.night_of() - timedelta(days=1),
                           dsrc.night_of() - timedelta(days=2), dsrc.night_of() - timedelta(days=3))
        ready = {x["dataset"]: x for x in await dsrc.readiness(conn)}
        await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) SELECT $1::date - g, 'ratios', 100, 100, true "
                           "FROM generate_series(5, 9) g", dsrc.night_of())          # five clean nights, but a week ago: not ready now
        ready = {x["dataset"]: x for x in await dsrc.readiness(conn)}
    assert ready["segments"]["cleanNights"] == 2 and ready["peers"]["cleanNights"] == 1 and ready["ratios"]["cleanNights"] == 0
    res = await dsrc.set_main(p, r, "a@x", "platform")
    assert res["changed"] == ["profile"] and "dividends" in res["skippedNotReady"]
    assert dp.route("/company-profile/TCS", _settings())[0] == "platform" and dp.route("/dividend/TCS", _settings())[0] == "finedge"
    res = await dsrc.set_main(p, r, "a@x", "platform", include_not_ready=True)
    assert len(res["changed"]) == len(dp.DATASET_NAMES) - 1
    async with p.acquire() as conn:
        log = await dsrc.switch_log(conn)
    assert (log[0]["via"], log[0]["to_mode"]) == ("main", "platform") and log[-1]["from_mode"] == "finedge" and log[-1]["to_mode"] == "shadow"
    undone = await dsrc.undo(p, r, "b@x", log[0]["id"])                                 # the whole main switch of that moment goes back
    assert len(undone["changed"]) == len(dp.DATASET_NAMES) - 1
    assert json.loads(await r.get(dp.REDIS_KEY))["modes"] == {"profile": "platform"}
    await dsrc.set_main(p, r, "a@x", "finedge")
    assert json.loads(await r.get(dp.REDIS_KEY))["modes"] == {}


@pytest.mark.integration
async def test_the_nightly_shadow_job_compares_every_stored_answer_and_counts_the_night(clean, monkeypatch):
    s = _settings()
    monkeypatch.setattr(dsrc, "SLICES", 1)                                              # one slice: every company in one night (for #899 the default is 4)
    await _modes(clean, dividends="shadow")
    for sym, amount in (("TCS", 24), ("INFY", 20), ("WIPRO", 1)):
        await _raw(clean, f"/dividend/{sym}", {}, {"data": [{"date": "2025-08-01", "amount": amount}]}, sym)
    await _raw(clean, "/company-profile/TCS", {}, {"data": {"name": "TCS"}}, "TCS")         # not in shadow: not compared
    pf = Provider({"/dividend/WIPRO": (200, {"data": [{"date": "2025-08-01", "amount": 2}]}), "/dividend/INFY": (404, {"message": "no"})},
                  default=(200, {"data": [{"date": "2025-08-01", "amount": 24}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    res = await dsrc.run_night(clean, s, max_minutes=5, pace=0)
    assert (res["compared"], res["matched"], res["mismatched"], res["missing"], res["status"]) == (3, 1, 1, 1, "done")
    assert all(r.url.path.startswith("/compat/finedge/v1/dividend/") for r in pf.seen)
    async with clean.pool.acquire() as conn:
        n = await conn.fetchrow("SELECT compared, matched, failed, done FROM data_source_night WHERE dataset = 'dividends' AND source = 'night'")
    assert dict(n) == {"compared": 3, "matched": 1, "failed": 1, "done": True}
    assert (await dsrc.run_night(clean, s, max_minutes=5, pace=0))["compared"] == 0      # done for the night


def test_the_slices_rotate_night_by_night_and_say_what_was_compared():
    from datetime import date
    assert [dsrc.slice_of(date(2026, 12, 21) + timedelta(days=i), 4) for i in range(6)] == [0, 1, 2, 3, 0, 1]
    assert dsrc.slice_label({"slice": 2, "of": 4, "companies": 1450, "total": 5800}) == "slice 2 of 4, 1,450 companies"
    assert dsrc.slice_label(None) is None


@pytest.mark.integration
async def test_a_night_compares_its_slice_only_and_the_slices_together_cover_every_company(clean, monkeypatch):
    """For #899: a night was counted only when every company was compared, so the large datasets never finished one. Each night now compares one
    of the disjoint slices (the first byte of md5 of the company), rotating, so the slices together cover every company; the Console says which."""
    import hashlib
    s = _settings()
    monkeypatch.setattr(dsrc, "SLICES", 2)
    async with clean.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", dsrc.META_SLICES)    # a label kept by an earlier test the same night
    await _modes(clean, dividends="shadow")
    syms = ["TCS", "INFY", "WIPRO", "HCLTECH", "TECHM", "LTIM"]
    for sym in syms:
        await _raw(clean, f"/dividend/{sym}", {}, {"data": [{"date": "2025-08-01", "amount": 24}]}, sym)
    pf = Provider({}, default=(200, {"data": [{"date": "2025-08-01", "amount": 24}]}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    k = dsrc.slice_of(dsrc.night_of(), 2)
    mine = sorted(x for x in syms if hashlib.md5(x.encode()).digest()[0] % 2 == k)
    other = sorted(x for x in syms if x not in mine)
    assert sorted(mine + other) == sorted(syms)                                          # two nights cover every company, none twice
    res = await dsrc.run_night(clean, s, max_minutes=5, pace=0)
    assert (res["compared"], res["status"]) == (len(mine), "done")
    assert sorted(r.url.path.rsplit("/", 1)[-1] for r in pf.seen) == mine
    async with clean.pool.acquire() as conn:
        ready = {x["dataset"]: x for x in await dsrc.readiness(conn)}
    assert ready["dividends"]["lastSlice"] == f"slice {k + 1} of 2, {len(mine)} companies"
    assert ready["dividends"]["nights"][0]["slice"] == ready["dividends"]["lastSlice"]


@pytest.mark.integration
async def test_the_shadow_job_is_quiet_without_the_key_or_a_dataset_in_shadow(clean, monkeypatch):
    from datetime import datetime
    monkeypatch.setattr(dsrc, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 2, 2, 0, tzinfo=dsrc.IST))}))
    assert await dsrc.has_work(clean, _settings()) is False                              # nothing in shadow
    await _modes(clean, dividends="shadow")
    assert await dsrc.has_work(clean, _settings()) is True
    assert await dsrc.has_work(clean, _settings(data_platform_api_key="")) is False      # no platform key
    from finlit.jobs.registry import build_jobs
    job = next(j for j in build_jobs({}) if j.name == "data-shadow")
    assert job.cls == "audit" and job.resumable and job.probe == "data-shadow" and "shadow-compare" in job.args


# ------------------------------------------------------------------------------------------------ the Console
@pytest.mark.integration
async def test_the_console_page_is_for_administrators_only_and_switches_compares_and_downloads(app, monkeypatch):  # noqa: F811
    store = app.state.store
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE data_source_mode, data_source_log, data_source_state, data_source_night, data_source_diff")
    await store.redis.delete(dp.REDIS_KEY)
    dp.reset()
    member = await signed_in(app, "member13@example.com")
    assert (await member.get("/api/admin/data-source")).status_code == 403
    admin = await _admin(app)
    st = (await admin.get("/api/admin/data-source")).json()
    assert st["live"] == "FinEdge" and {d["mode"] for d in st["datasets"]} == {"finedge"} and st["platformKeySet"] is False
    assert (await admin.post("/api/admin/data-source/mode", json={"dataset": "nope", "mode": "shadow"})).status_code == 422
    assert (await admin.post("/api/admin/data-source/mode", json={"dataset": "dividends", "mode": "wrong"})).status_code == 422
    no_key = await admin.post("/api/admin/data-source/mode", json={"dataset": "dividends", "mode": "platform"})
    assert no_key.status_code == 422 and "DATA_PLATFORM_API_KEY" in no_key.text                    # never the platform without its key
    assert (await admin.post("/api/admin/data-source/main", json={"target": "platform"})).status_code == 422
    r = (await admin.post("/api/admin/data-source/mode", json={"dataset": "dividends", "mode": "shadow"})).json()
    assert r["changed"] == ["dividends"] and next(d for d in r["datasets"] if d["dataset"] == "dividends")["mode"] == "shadow"
    assert r["log"][0]["actor"] == "boss@example.com" and r["live"] == "mixed"
    assert (await admin.post("/api/admin/data-source/main", json={"target": "finedge"}, headers={"X-CSRF-Token": ""})).status_code == 403
    r = (await admin.post("/api/admin/data-source/undo", json={"id": r["log"][0]["id"]})).json()
    assert r["changed"] == ["dividends"] and r["live"] == "FinEdge"
    await dsrc.set_mode(store.pool, store.redis, "x@x", "quote", "platform")
    await dsrc.set_mode(store.pool, store.redis, "x@x", "quote", "finedge")
    back = (await admin.get("/api/admin/data-source")).json()["log"][0]
    assert (await admin.post("/api/admin/data-source/undo", json={"id": back["id"]})).status_code == 422       # undo never puts it on the platform without the key
    # compare: FinEdge (the recorded fixtures) and the platform side by side, then as CSV
    pf = Provider(default=(200, {"data": {"name": "Reliance Industries", "market_cap": 1}}))
    dp.PLATFORM_INNER["transport"] = httpx.MockTransport(lambda r: (lambda resp: httpx.Response(resp.status_code, json=resp.json(), headers={"X-FDP-Source": "finedge-copy"}))(pf.handler(r)))
    monkeypatch.setattr(app.state, "settings", dataclasses.replace(app.state.settings, data_platform_api_key=PKEY, data_platform_base_url=BASE))
    c = (await admin.post("/api/admin/data-source/compare", json={"symbol": "reliance"})).json()
    assert c["symbol"] == "RELIANCE" and c["fields"] > 50 and c["off"] > 0 and {p["part"] for p in c["parts"]} >= {"profile", "pl_annual"}
    assert all(p["fdpSource"] == "finedge-copy" for p in c["parts"])
    # Part 13R: every figure has its category and section; the counts add up; each part has its newest period on both sides
    assert all(r["category"] in ("same", "differs", "missing_ours", "only_ours", "lagging") and r["section"] for r in c["rows"])
    assert sum(c["categories"].values()) == c["fields"] and c["asOf"] and all("lagging" in p and "finedgeNewest" in p for p in c["parts"])
    assert any(r["off"] and r["platform"] is None for r in c["rows"]) and all(r["finedgeSource"] == "FinEdge (live)" for r in c["rows"])
    csv = await admin.post("/api/admin/data-source/compare", json={"symbol": "RELIANCE", "format": "csv"})
    assert csv.headers["content-type"].startswith("text/csv") and csv.text.startswith("Company,Part,Dataset,Field,FinEdge,FinLit Data platform")
    assert PKEY not in csv.text and "RELIANCE" in csv.text
    assert (await admin.post("/api/admin/data-source/compare", json={"symbol": "<script>"})).status_code == 422
    dp.PLATFORM_INNER.clear()
    dp.reset()


@pytest.mark.integration
async def test_a_dataset_that_is_not_ready_goes_to_finlit_data_or_frozen_only_when_confirmed(app, monkeypatch):  # noqa: F811
    """Task #899: a per-dataset switch to FinLit Data or Frozen for a dataset that is not ready answers 409 (nothing changes) unless the request
    carries confirmNotReady; Shadow, FinEdge and ready datasets switch as before, and the main switch keeps its includeNotReady tick."""
    store = app.state.store
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE data_source_mode, data_source_log, data_source_state, data_source_night, data_source_diff")
        for i in range(4):                                                          # four clean nights for profile only
            await conn.execute("INSERT INTO data_source_night (night, dataset, compared, matched, done) VALUES ($1, 'profile', 100, 100, true)",
                               dsrc.night_of() - timedelta(days=i))
    await store.redis.delete(dp.REDIS_KEY)
    dp.reset()
    monkeypatch.setattr(app.state, "settings", dataclasses.replace(app.state.settings, data_platform_api_key=PKEY, data_platform_base_url=BASE))
    admin = await _admin(app)
    mode = lambda st, d: next(x for x in st["datasets"] if x["dataset"] == d)["mode"]      # noqa: E731
    for m in ("platform", "frozen"):
        r = await admin.post("/api/admin/data-source/mode", json={"dataset": "announcements", "mode": m})
        assert r.status_code == 409 and "Announcements is not ready: 0 of 4 clean nights" in r.json()["detail"]
    st = (await admin.get("/api/admin/data-source")).json()
    assert mode(st, "announcements") == "finedge" and st["log"] == []                       # nothing changed, nothing logged
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "announcements", "mode": "platform", "confirmNotReady": True})
    assert r.status_code == 200 and r.json()["changed"] == ["announcements"] and mode(r.json(), "announcements") == "platform"
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "announcements", "mode": "platform"})
    assert r.status_code == 200 and r.json()["changed"] == []                               # already there: no question, no change
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "announcements", "mode": "finedge"})
    assert r.status_code == 200 and r.json()["changed"] == ["announcements"]                # back to FinEdge: never asked
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "dividends", "mode": "shadow"})
    assert r.status_code == 200 and r.json()["changed"] == ["dividends"]                    # Shadow still serves FinEdge: never asked
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "profile", "mode": "frozen"})
    assert r.status_code == 200 and r.json()["changed"] == ["profile"]                      # ready: switches as before
    r = await admin.post("/api/admin/data-source/mode", json={"dataset": "profile", "mode": "platform"})
    assert r.status_code == 200 and r.json()["changed"] == ["profile"]
    r = await admin.post("/api/admin/data-source/main", json={"target": "platform"})
    assert r.status_code == 200 and "dividends" in r.json()["skippedNotReady"]               # the main switch: unchanged
    r = await admin.post("/api/admin/data-source/main", json={"target": "platform", "includeNotReady": True})
    assert r.status_code == 200 and r.json()["live"] == "FinLit Data platform"
    dp.reset()


@pytest.mark.integration
async def test_a_failed_shadow_compare_records_why(clean, monkeypatch):
    # task #899 (21 Dec 2026): data-shadow failed three times on 18 Dec and left no public reason; the failure is now recorded, secrets taken out
    from finlit import worker
    from test_integration import make_settings
    s = make_settings()

    async def boom(store, settings, max_minutes=45.0):
        raise RuntimeError(f"platform answered oddly for token={s.finedge_api_key}")
    monkeypatch.setattr(dsrc, "run_night", boom)
    async with clean.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_meta WHERE key = 'run:shadow-compare'")     # no earlier run's record answers for this one
    with pytest.raises(RuntimeError):
        await worker.main(["shadow-compare", "--max-minutes", "1"], settings=s)
    async with clean.pool.acquire() as conn:
        raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = 'run:shadow-compare'")
    got = json.loads(raw) if isinstance(raw, str) else raw
    assert got["status"] == "failed" and got["error"].startswith("RuntimeError: platform answered oddly")
    if s.finedge_api_key:
        assert s.finedge_api_key not in got["error"]
