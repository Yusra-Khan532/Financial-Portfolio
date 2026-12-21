"""Global Desk Part 22 (docs/WORLD.md): source adapters. The one interface (world/adapters/base.py), the shared fetcher's manners
(world/adapters/http.py: per-host caps, conditional requests, the relay), the contract tests that replay recorded answers through each adapter,
the resolver (world/resolver.py: first healthy source of each fallback group, back-off, health), the world-sources job, and the Console routes
(/api/world/admin/...)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.auth import crypto
from finlit.jobs.registry import build_jobs
from finlit.world import api as wapi
from finlit.world import register, resolver
from finlit.world.adapters import BadAnswer, NoAnswer, adapter_for
from finlit.world.adapters.base import Adapter
from finlit.world.adapters.feeds import FeedAdapter, parse, when
from finlit.world.adapters.http import Http
from finlit.world.adapters.us_rates import FedH15Adapter, TreasuryAdapter
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
WORLD = FIX / "world"
H15 = (FIX / "global" / "frb_h15_tcm.csv").read_text()
TSY = (FIX / "global" / "treasury_yield_curve_2026.csv").read_text()
RBI = (WORLD / "rbi_press.xml").read_text(encoding="utf-8")
SEED = {s["id"]: {**s, "grp": s["group"], "enabled": True} for s in register.seed()}
# The groups a job serves (Console's "byJob"): the resolver's rates-us and, since Part 3 (task #578), every wire group with a source in use, which the
# world-wire job reads source by source.
JOB_GROUPS = len({s["grp"] for s in SEED.values() if s["status"] == "active" and adapter_for(s) is not None})
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)      # Thursday: the H.15 file's last day is 1 Dec 2026 (60 weekday hours, fresh); the Treasury's is Friday 27 Nov (108 weekday hours, older than 96 h; weekend hours do not count, task #567 follow-up)


class FakeRedis:
    def __init__(self):
        self.d = {}

    async def get(self, k):
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        self.d[k] = v

    async def delete(self, *ks):
        for k in ks:
            self.d.pop(k, None)


def mock_http(answers, seen=None, **kw):
    """An Http whose requests are answered by host: answers[host] is (status, text) or a callable(request) -> (status, text)."""
    def handle(req: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(req)
        a = answers.get(req.url.host)
        if a is None:
            return httpx.Response(404, text="no route")
        status, text, *hdr = a(req) if callable(a) else a
        return httpx.Response(status, text=text, headers=(hdr[0] if hdr else {}))
    return Http(client=httpx.AsyncClient(transport=httpx.MockTransport(handle)), gap_s=0, **kw)


# ------------------------------------------------------------------------------------------------ contract tests: recorded answers, each adapter
@pytest.mark.parametrize("name,region,count", [("rbi_press.xml", "IN", 10), ("fed_press.xml", "US", 20), ("ecb_press.xml", "EU", 15),
                                               ("boe_news.xml", "UK", 50), ("govuk_news.atom", "UK", 20), ("sebi_rss.xml", "IN", 0)])
def test_every_recorded_feed_reads_into_stories(name, region, count):
    text = (WORLD / name).read_text(encoding="utf-8")
    rows = parse(text, region)
    assert len(rows) == (count or text.count("<item>"))
    assert all(r["title"] and r["title"] == r["title"].strip() and r["url"].startswith("http") for r in rows)
    assert all(r["at"].tzinfo is not None and r["at"].utcoffset() == timedelta(0) for r in rows)
    assert [r["at"] for r in rows] == sorted((r["at"] for r in rows), reverse=True)          # newest first


def test_a_feed_date_without_a_zone_is_read_in_the_publishers_zone():
    top = parse(RBI, "IN")[0]
    assert top["title"].startswith("RBI invites public comments on the draft Framework for Issuance of Bonds")
    assert top["at"] == datetime(2026, 12, 4, 13, 50, tzinfo=timezone.utc)                    # "Fri, 04 Dec 2026 19:20:00" is IST
    assert when("Fri, 04 Dec 2026 19:20:00", "US") == datetime(2026, 12, 4, 19, 20, tzinfo=timezone.utc)
    assert when("Fri, 04 Dec 2026 14:00:00 +0100") == datetime(2026, 12, 4, 13, 0, tzinfo=timezone.utc)
    assert when("2026-12-06T17:13:50+00:00") == datetime(2026, 12, 6, 17, 13, 50, tzinfo=timezone.utc)
    assert when("04 Dec, 2026 +0530") == datetime(2026, 12, 3, 18, 30, tzinfo=timezone.utc)                     # SEBI's own way
    assert when("06 Dec 2026 22:00:05 +0530") == datetime(2026, 12, 6, 16, 30, 5, tzinfo=timezone.utc)
    assert when("") is None and when("not a date") is None


@pytest.mark.parametrize("text", ["<html><body>Service unavailable</body></html>", "Access denied", "<rss><channel><item>", ""])
def test_an_answer_that_is_not_a_feed_is_a_bad_answer(text):
    with pytest.raises(BadAnswer):
        parse(text)


def test_the_h15_and_treasury_adapters_read_the_same_figures():
    src = SEED["fed-h15"]
    h = {i.key: i for i in FedH15Adapter().normalise(H15, src)}
    assert set(h) == {"us10y", "us2y"}
    assert (h["us10y"].value, h["us2y"].value) == (5.06, 4.84) and h["us10y"].as_of == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert h["us10y"].extra == {"prev": 4.93, "prevDate": "2026-11-30"}
    assert h["us10y"].source_id == "fed-h15" and h["us10y"].unit == "%" and h["us10y"].attribution == src["attribution"]
    t = {i.key: i for i in TreasuryAdapter().normalise(TSY, SEED["treasury-yield-curve"])}
    assert (t["us10y"].value, t["us2y"].value) == (4.94, 4.69) and t["us10y"].as_of == datetime(2026, 11, 27, tzinfo=timezone.utc)
    assert t["us10y"].source_id == "treasury-yield-curve"
    with pytest.raises(BadAnswer):
        FedH15Adapter().normalise("<html>maintenance</html>", src)
    with pytest.raises(BadAnswer):
        TreasuryAdapter().normalise("Date\n", SEED["treasury-yield-curve"])


def test_each_source_gets_the_right_adapter():
    assert isinstance(adapter_for(SEED["fed-h15"]), FedH15Adapter)
    assert isinstance(adapter_for(SEED["treasury-yield-curve"]), TreasuryAdapter)
    assert isinstance(adapter_for(SEED["rbi-press"]), FeedAdapter) and isinstance(adapter_for(SEED["govuk-news"]), FeedAdapter)
    assert type(adapter_for(SEED["google-news-rss"])).__name__ == "GoogleNewsAdapter"   # Part 4 (task #587) reads it with its search terms (D16)
    assert adapter_for(SEED["globenewswire"]) is None                     # no address yet
    assert adapter_for(SEED["yahoo-chart"]) is None                       # its part is not built yet
    built = [s for s in SEED.values() if adapter_for(s)]
    assert len(built) >= 20 and all(s["endpoint"].startswith("https://") or s["endpoint"].startswith("http://") for s in built)


@pytest.mark.asyncio
async def test_collect_turns_nothing_or_a_crash_into_a_bad_answer():
    class Empty(Adapter):
        async def fetch(self, http, src, since):
            return "x"

        def normalise(self, raw, src):
            return []

    class Crash(Empty):
        def normalise(self, raw, src):
            raise KeyError("layout moved")

    with pytest.raises(BadAnswer, match="nothing the desk can use"):
        await Empty().collect(None, SEED["rbi-press"])
    with pytest.raises(BadAnswer, match="could not be read"):
        await Crash().collect(None, SEED["rbi-press"])


# ------------------------------------------------------------------------------------------------ the fetcher's manners
@pytest.mark.asyncio
async def test_per_host_cap_and_user_agent():
    seen = []
    http = mock_http({"a.example": (200, "ok"), "b.example": (200, "ok")}, seen, per_run=2)
    await http.get("https://a.example/1")
    await http.get("https://a.example/2")
    with pytest.raises(NoAnswer, match="per-host cap"):
        await http.get("https://a.example/3")
    assert (await http.get("https://b.example/1")).text == "ok"                   # another host is not held back
    assert http.calls == 3 and len(seen) == 3
    await http.close()


@pytest.mark.asyncio
async def test_one_request_at_a_time_to_a_host_with_a_gap():
    import asyncio
    import time
    http = mock_http({"a.example": (200, "ok")})
    http.gap_s = 0.2
    t = time.monotonic()
    await asyncio.gather(http.get("https://a.example/1"), http.get("https://a.example/2"), http.get("https://a.example/3"))
    assert time.monotonic() - t >= 0.4
    await http.close()


@pytest.mark.asyncio
async def test_an_unchanged_feed_answers_304_and_the_kept_copy_is_used():
    seen = []

    def feed(req):
        if req.headers.get("if-none-match") == '"v1"':
            return (304, "")
        return (200, RBI, {"ETag": '"v1"', "Content-Type": "text/xml"})
    redis = FakeRedis()
    http = mock_http({"rbi.org.in": feed}, seen, redis=redis)
    a = await http.get("https://rbi.org.in/pressreleases_rss.xml")
    b = await http.get("https://rbi.org.in/pressreleases_rss.xml")
    assert not a.not_modified and b.not_modified and b.text == a.text == RBI
    assert seen[1].headers["if-none-match"] == '"v1"'
    assert len(await FeedAdapter().collect(http, SEED["rbi-press"])) == 10        # the kept copy reads like a fresh answer
    await http.close()


@pytest.mark.asyncio
async def test_errors_are_plain_sentences():
    def boom(req):
        raise httpx.ConnectError("refused")
    http = mock_http({"a.example": (503, "busy"), "b.example": boom})
    with pytest.raises(NoAnswer, match="answered HTTP 503"):
        await http.get("https://a.example/")
    with pytest.raises(NoAnswer, match="could not connect"):
        await http.get("https://b.example/")
    await http.close()


@pytest.mark.asyncio
async def test_the_relay_is_used_when_the_register_says_so_and_skipped_when_it_refuses():
    seen = []
    http = mock_http({"relay.example": (200, "via relay"), "fred.example": (200, "direct")}, seen, relay="https://relay.example", relay_key="k")
    a = await http.get("https://fred.example/x.csv?id=DGS10", relay=True)
    assert a.text == "via relay" and a.via == "relay" and seen[0].headers["x-relay-key"] == "k"
    assert "u=https%3A%2F%2Ffred.example%2Fx.csv%3Fid%3DDGS10" in str(seen[0].url)
    assert (await http.get("https://fred.example/y.csv")).via == "direct"          # not a relay source
    await http.close()
    http = mock_http({"relay.example": (403, "host not allowed"), "fred.example": (200, "direct")}, relay="https://relay.example", relay_key="k")
    b = await http.get("https://fred.example/x.csv", relay=True)
    assert b.text == "direct" and b.via == "direct"
    await http.close()


# ------------------------------------------------------------------------------------------------ the resolver, on the real table
async def _reset(pool):
    await register.sync(pool)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET enabled = true, last_success_at = NULL, last_error_at = NULL, last_error = NULL, newest_item_at = NULL, "
                           "fail_count = 0, retry_at = NULL, last_attempt_at = NULL, items_last = NULL")
        await conn.execute("DELETE FROM world_groups")


def rates(h15=(200, H15), tsy=(200, TSY)):
    return {"www.federalreserve.gov": h15, "home.treasury.gov": tsy}


@pytest.mark.asyncio
async def test_the_primary_serves_and_every_item_names_its_source(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    async with mock_http(rates()) as http:
        r = await resolver.resolve_group(store, http, "rates-us", NOW)
    assert r["serving"] == "fed-h15" and r["answered"] and not r["switched"]
    assert [t["outcome"] for t in r["tried"]] == ["ok"]                   # the second source is not asked when the first is healthy
    async with store.pool.acquire() as conn:
        g = await conn.fetchrow("SELECT * FROM world_groups WHERE grp = 'rates-us'")
        s = await conn.fetchrow("SELECT * FROM world_sources WHERE id = 'fed-h15'")
    from finlit import jsonx
    items = jsonx.loads(g["items"])
    assert {i["source_id"] for i in items} == {"fed-h15"} and {i["key"] for i in items} == {"us10y", "us2y"}
    assert g["serving_since"] == NOW and g["newest_at"] == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert s["last_success_at"] == NOW and s["items_last"] == 2 and s["fail_count"] == 0 and register.health(dict(s), NOW) == "ok"


@pytest.mark.asyncio
async def test_a_failing_primary_hands_over_rests_and_takes_back_over(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    async with mock_http(rates()) as http:
        await resolver.resolve_group(store, http, "rates-us", NOW)
    # the Board's server fails: the Treasury serves within the same run, and its label changes
    later = NOW + timedelta(minutes=15)
    async with mock_http(rates(h15=(500, "error"))) as http:
        r = await resolver.resolve_group(store, http, "rates-us", later)
    assert r["serving"] == "treasury-yield-curve" and r["switched"]
    assert [(t["id"], t["outcome"]) for t in r["tried"]] == [("fed-h15", "failed"), ("treasury-yield-curve", "stale")]
    assert "took over from fed-h15" in r["note"] and "nothing fresher answered" in r["note"]
    async with store.pool.acquire() as conn:
        s = dict(await conn.fetchrow("SELECT * FROM world_sources WHERE id = 'fed-h15'"))
        g = await conn.fetchrow("SELECT serving, serving_since FROM world_groups WHERE grp = 'rates-us'")
    assert s["last_error"] == "answered HTTP 500" and s["fail_count"] == 1 and s["retry_at"] == later + timedelta(seconds=900)
    assert register.health(s, later) == "failing" and g["serving"] == "treasury-yield-curve" and g["serving_since"] == later
    # resting: the next run does not ask the Board again before retry_at, even though it would answer now
    seen = []
    async with mock_http(rates(), seen) as http:
        r = await resolver.resolve_group(store, http, "rates-us", later + timedelta(minutes=5))
    assert r["tried"][0]["outcome"] == "resting" and not any(q.url.host == "www.federalreserve.gov" for q in seen)
    # a second failure doubles the rest
    async with mock_http(rates(h15=(500, "error"))) as http:
        await resolver.resolve_group(store, http, "rates-us", later, force=True)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT retry_at FROM world_sources WHERE id = 'fed-h15'") == later + timedelta(seconds=1800)
    # recovered: after its rest the primary serves again, from the first run that asks it
    back = later + timedelta(hours=1)
    async with mock_http(rates()) as http:
        r = await resolver.resolve_group(store, http, "rates-us", back)
    assert r["serving"] == "fed-h15" and r["switched"]
    async with store.pool.acquire() as conn:
        s = await conn.fetchrow("SELECT fail_count, retry_at FROM world_sources WHERE id = 'fed-h15'")
    assert s["fail_count"] == 0 and s["retry_at"] is None


@pytest.mark.asyncio
async def test_a_switched_off_source_is_passed_over(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET enabled = false WHERE id = 'fed-h15'")
    seen = []
    async with mock_http(rates(), seen) as http:
        r = await resolver.resolve_group(store, http, "rates-us", datetime(2026, 11, 28, 12, tzinfo=timezone.utc), force=True)
    assert r["serving"] == "treasury-yield-curve" and r["tried"][0] == {"id": "fed-h15", "outcome": "off", "detail": "switched off in the Console"}
    assert r["tried"][1]["outcome"] == "ok" and "nothing fresher" not in r["note"]
    assert not any(q.url.host == "www.federalreserve.gov" for q in seen)


@pytest.mark.asyncio
async def test_a_stale_primary_gives_way_to_a_fresher_source(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    old = "\n".join(l for l in H15.splitlines() if not l[:4].isdigit() or l < "2026-11-01")     # the Board's file stops in October
    async with mock_http(rates(h15=(200, old))) as http:
        r = await resolver.resolve_group(store, http, "rates-us", datetime(2026, 11, 28, 12, tzinfo=timezone.utc))
    assert [t["outcome"] for t in r["tried"]] == ["stale", "ok"] and r["serving"] == "treasury-yield-curve"


@pytest.mark.asyncio
async def test_when_nothing_answers_the_last_items_stay(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    async with mock_http(rates()) as http:
        await resolver.resolve_group(store, http, "rates-us", NOW)
    async with mock_http(rates(h15=(500, ""), tsy=(500, ""))) as http:
        r = await resolver.resolve_group(store, http, "rates-us", NOW + timedelta(hours=1))
    assert not r["answered"] and r["serving"] == "fed-h15" and r["note"] == "no source answered; the last items stay"
    async with store.pool.acquire() as conn:
        g = await conn.fetchrow("SELECT serving, items, checked_at FROM world_groups WHERE grp = 'rates-us'")
    assert g["serving"] == "fed-h15" and "us10y" in g["items"] and g["checked_at"] == NOW + timedelta(hours=1)


@pytest.mark.asyncio
async def test_a_source_that_needs_a_key_waits_for_it(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET key_env = 'WORLD_TEST_KEY' WHERE id = 'fed-h15'")     # the next sync puts the seed back
    monkeypatch.delenv("WORLD_TEST_KEY", raising=False)
    async with mock_http(rates()) as http:
        r = await resolver.resolve_group(store, http, "rates-us", datetime(2026, 11, 28, 12, tzinfo=timezone.utc))
    assert r["tried"][0] == {"id": "fed-h15", "outcome": "no-key", "detail": "WORLD_TEST_KEY is not set on the server"}
    assert r["serving"] == "treasury-yield-curve"
    monkeypatch.setenv("WORLD_TEST_KEY", "set")
    async with mock_http(rates()) as http:
        assert (await resolver.resolve_group(store, http, "rates-us", datetime(2026, 11, 28, 12, tzinfo=timezone.utc)))["serving"] == "fed-h15"
    await _reset(store.pool)


@pytest.mark.asyncio
async def test_the_job_serves_only_groups_in_use_when_due(app):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    due = await resolver.due_groups(store, NOW)
    assert set(due) == {"rates-us"}           # active sources with an adapter; planned groups wait for their part; the wire groups are world-wire's (Part 3)
    async with mock_http(rates()) as http:
        out = await resolver.run_due(store, http=http, now=NOW)
    assert out["status"] == "ok" and set(out["groups"]) == {"rates-us"} and out["requests"] == 1
    assert await resolver.due_groups(store, NOW + timedelta(minutes=4)) == []
    assert await resolver.due_groups(store, NOW + timedelta(hours=6)) == ["rates-us"]
    async with mock_http(rates(h15=(500, ""), tsy=(500, ""))) as http:
        out = await resolver.run_due(store, http=http, now=NOW + timedelta(hours=6))
    assert out["status"] == "partial" and out["unanswered"] == ["rates-us"]   # a failing source is a partial run, never a failed one


def test_the_world_sources_job():
    job = next(j for j in build_jobs({}) if j.name == "world-sources")
    assert job.args == ("refresh-world-sources", "--max-minutes", "3") and job.max_runtime_min == 8 and job.interval_min == 15
    assert job.gate is None or job.gate.disabled_reason({}) is None


# ------------------------------------------------------------------------------------------------ the Console routes
async def _mfa_admin(app, email):
    import time
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


@pytest.mark.asyncio
async def test_the_console_routes(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    await _reset(store.pool)
    member = await signed_in(app, "world-member@example.com")
    for c in (anon, member):
        assert (await c.get("/api/world/admin/sources")).status_code in (401, 403)
        assert (await c.put("/api/world/admin/sources/fed-h15", json={"enabled": False})).status_code in (401, 403)
    admin = await _mfa_admin(app, "world-console@example.com")
    v = (await admin.get("/api/world/admin/sources")).json()
    assert v["counts"]["sources"] == sum(1 for s in SEED.values() if s["status"] != "retired") and v["counts"]["byJob"] == JOB_GROUPS
    assert all(g["byJob"] for g in v["groups"][:JOB_GROUPS])              # groups a job reads come first, by name (Part 4 adds news-*)
    rates_g = next(g for g in v["groups"] if g["group"] == "rates-us")
    assert [s["id"] for s in rates_g["sources"]] == ["fed-h15", "treasury-yield-curve"] and rates_g["sources"][0]["adapter"].startswith("Federal Reserve")
    assert rates_g["serving"] is None and rates_g["sources"][0]["health"] == "waiting"

    # the proof of Part 22: switch the primary off and the group is served by the next source on the next check, with its own label
    monkeypatch.setattr(wapi, "Http", lambda **kw: mock_http(rates()))
    assert (await admin.post("/api/world/admin/groups/rates-us/check")).json()["serving"] == "fed-h15"
    r = await admin.put("/api/world/admin/sources/fed-h15", json={"enabled": False, "note": "drill"})
    assert r.status_code == 200 and r.json() == {"id": "fed-h15", "enabled": False, "group": "rates-us"}
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT checked_at FROM world_groups WHERE grp = 'rates-us'") is None     # checked again on the next run
        assert await conn.fetchval("SELECT count(*) FROM audit_events WHERE action = 'world_source_off' AND target = 'fed-h15'") == 1
    assert "rates-us" in await resolver.due_groups(store)
    c = (await admin.post("/api/world/admin/groups/rates-us/check")).json()
    assert c["serving"] == "treasury-yield-curve" and c["switched"] and c["tried"][0]["outcome"] == "off"
    v = (await admin.get("/api/world/admin/sources")).json()
    g = next(x for x in v["groups"] if x["group"] == "rates-us")
    assert g["serving"] == "treasury-yield-curve" and g["items"][0]["source_id"] == "treasury-yield-curve" and v["counts"]["off"] == 1
    assert next(s for s in g["sources"] if s["id"] == "fed-h15")["health"] == "off"
    await store.redis.delete(wapi.CACHE_KEY)
    pub = {s["id"]: s for s in (await anon.get("/api/world/sources")).json()["sources"]}
    assert pub["treasury-yield-curve"]["inUse"] and not pub["fed-h15"]["inUse"] and pub["fed-h15"]["health"] == "off"
    assert pub["fed-press"]["health"] == "waiting"                        # not in use yet, whatever a check found
    assert (await admin.put("/api/world/admin/sources/fed-h15", json={"enabled": True})).json()["enabled"] is True
    assert (await admin.put("/api/world/admin/sources/no-such", json={"enabled": False})).status_code == 404
    assert (await admin.post("/api/world/admin/groups/no-such/check")).status_code == 404


@pytest.mark.asyncio
async def test_the_boards_empty_file_is_asked_again(monkeypatch):
    from finlit.world.adapters import us_rates
    monkeypatch.setattr(us_rates, "FRB_RETRY_S", 0)
    calls = []

    def board(req):
        calls.append(req)
        return (200, "" if len(calls) < 3 else H15)
    async with mock_http({"www.federalreserve.gov": board}) as http:
        items = await FedH15Adapter().collect(http, SEED["fed-h15"])
    assert len(calls) == 3 and {i.key for i in items} == {"us10y", "us2y"}
    assert "%2F" not in str(calls[0].url) and "/" in str(calls[0].url).split("from=")[1][:10]       # the dates' slashes as they are
    async with mock_http({"www.federalreserve.gov": (200, "")}) as http:
        with pytest.raises(BadAnswer, match="empty file 8 times"):
            await FedH15Adapter().collect(http, SEED["fed-h15"])
