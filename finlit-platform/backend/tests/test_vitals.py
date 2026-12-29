"""Real-visitor page speed (finlit/vitals.py, migration 283; task #672, launch pipeline L6 part 1): only daily counts per page TYPE, phone or desktop,
measure, rating and value bucket are written (nothing that identifies a person, no single measurement), crawlers, scripts, other sites, floods and
administrators are not measured, and the administrators' report reads p75 per page type and per day from the counts. The last test runs the real
SQL against Postgres (TEST_DATABASE_URL). All figures are made up."""
import datetime as dt
import math
import random

import httpx
import pytest
from fastapi import FastAPI

from finlit import vitals
from finlit.auth.routes import admin_ctx
from finlit.auth.service import Ctx
from tests.test_integration import store  # noqa: F401  (the fixture)
from tests.test_visits import BROWSER, S, Limiter

H = {"origin": "https://finlitventures.com", "user-agent": BROWSER}


def test_a_page_address_becomes_its_type_and_nothing_more():
    cases = {"/": "home", "/stocks/TCS?utm_source=x#top": "company", "/funds/120503": "fund", "/glossary/dividend-yield": "glossary",
             "/glossary": "glossary", "/account/profile": "account", "/holdings": "holdings"}
    for path, want in cases.items():
        assert vitals.kind_of(path) == want, path
    for bad in ("/no-such-page", "/stocks/a/b", "/<script>", "/" + "x" * 200, "/wp-admin"):
        assert vitals.kind_of(bad) is None, bad


def test_buckets_cover_every_value_and_hold_it_between_their_edges():
    for v in [0, 0.4, 1, 1.07, 2, 99.9, 100, 200, 2500, 2500.1, 4000, 59_999, 120_000]:
        lo, hi = vitals.edges(vitals.bucket_of(v))
        assert lo <= v < hi or (v < 1 and (lo, hi) == (0.0, 1.0)), v
        assert hi <= max(1.0, lo * 1.0700001), v                       # each bucket is at most 7% wide


def test_ratings_use_googles_thresholds_and_cls_is_kept_in_thousandths():
    b = vitals.VitalsIn(path="/", lcp=2500, inp=201, cls=0.26, fcp=3000.5, ttfb=10)
    got = {m: r for m, r, _ in vitals.readings(b)}
    assert got == {"lcp": "good", "inp": "needs-improvement", "cls": "poor", "fcp": "poor", "ttfb": "good"}
    assert {m for m, _, _ in vitals.readings(vitals.VitalsIn(path="/", lcp=500_000, inp=None, cls=0.01))} == {"cls"}   # out of range: dropped


def test_p75_from_the_counts_is_within_the_bucket_width_of_the_exact_value():
    rnd = random.Random(672)
    for _ in range(30):
        values = [rnd.lognormvariate(7.5, 0.6) for _ in range(rnd.randint(20, 400))]
        exact = sorted(values)[math.ceil(0.75 * len(values)) - 1]
        hist = {}
        for v in values:
            hist[vitals.bucket_of(v)] = hist.get(vitals.bucket_of(v), 0) + 1
        got = vitals.p75(list(hist.items()))
        assert abs(got - exact) / exact < 0.075, (got, exact)
    assert vitals.p75([]) is None


class Pool:
    def __init__(self):
        self.writes = []

    def acquire(self):
        writes = self.writes

        class C:
            async def __aenter__(self):
                class Conn:
                    async def execute(self, q, *a):
                        writes.append((q, a))
                return Conn()

            async def __aexit__(self, *a):
                return False
        return C()


@pytest.fixture
def app():
    a = FastAPI()
    a.include_router(vitals.router)
    a.state.settings, a.state.limiter = S(), Limiter()
    a.state.store = type("St", (), {"pool": Pool()})()
    return a


def client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://finlitventures.com")


async def test_one_page_load_adds_to_daily_counts_with_nothing_personal(app):
    async with client(app) as c:
        r = await c.post("/api/vitals", json={"path": "/stocks/TCS?ref=abc", "w": 390, "lcp": 3100, "inp": 120, "cls": 0.02, "fcp": 1500, "ttfb": 700}, headers=H)
    assert r.status_code == 204 and r.headers["cache-control"] == "no-store"
    (q, args), = app.state.store.pool.writes
    assert "INSERT INTO web_vitals" in q and "ON CONFLICT" in q and "n = web_vitals.n + 1" in q
    day, kind, device, metrics, ratings, buckets = args
    assert isinstance(day, dt.date) and (kind, device) == ("company", "mobile")
    assert metrics == ["lcp", "inp", "cls", "fcp", "ttfb"] and ratings == ["needs-improvement", "good", "good", "good", "good"]
    assert buckets[0] == vitals.bucket_of(3100) and buckets[2] == vitals.bucket_of(20)
    assert [c[0] for c in app.state.limiter.calls] == ["vitals", "vitals-all"]     # the address is used only for the rate limit, never stored
    for secret in ("TCS", "abc", "127.0.0.1", "testclient", "Mozilla"):
        assert secret not in repr(args), secret


async def test_crawlers_other_sites_unknown_pages_empty_messages_and_floods_are_not_measured(app):
    async with client(app) as c:
        for h, body in [({**H, "user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"}, {"path": "/", "lcp": 900}),
                        ({**H, "origin": "https://evil.example"}, {"path": "/", "lcp": 900}),
                        ({"user-agent": BROWSER}, {"path": "/", "lcp": 900}),
                        (H, {"path": "/no-such-page", "lcp": 900}),
                        (H, {"path": "/", "lcp": 900_000})]:
            assert (await c.post("/api/vitals", json=body, headers=h)).status_code == 204
        assert (await c.post("/api/vitals", json={"path": "/", "lcp": -5}, headers=H)).status_code == 422   # nonsense is refused by the model
        app.state.limiter.allow = False
        assert (await c.post("/api/vitals", json={"path": "/", "lcp": 900}, headers=H)).status_code == 204
    assert app.state.store.pool.writes == []


async def test_administrators_are_not_measured_and_a_database_failure_never_shows(app, monkeypatch):
    async def admin(request):
        return Ctx(user_id="u1", role="admin")
    monkeypatch.setattr(vitals, "current", admin)
    async with client(app) as c:
        assert (await c.post("/api/vitals", json={"path": "/", "lcp": 900}, headers=H)).status_code == 204
    assert app.state.store.pool.writes == []
    monkeypatch.undo()

    class Broken:
        def acquire(self):
            raise RuntimeError("database down")
    app.state.store.pool = Broken()
    async with client(app) as c:
        assert (await c.post("/api/vitals", json={"path": "/", "lcp": 900}, headers=H)).status_code == 204


async def test_the_report_is_for_administrators_only(app):
    async with client(app) as c:
        assert (await c.get("/api/admin/vitals")).status_code in (401, 403)


@pytest.mark.integration
async def test_against_postgres_the_counts_add_up_and_the_report_reads_p75_per_page_type_and_day(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM web_vitals")
        old = dt.date.today() - dt.timedelta(days=vitals.KEEP_DAYS + 3)
        await conn.execute("INSERT INTO web_vitals VALUES ($1, 'home', 'desktop', 'lcp', 'good', 10, 4)", old)   # older than kept: removed when read
    a = FastAPI()
    a.include_router(vitals.router)
    a.state.settings, a.state.limiter, a.state.store = S(), Limiter(), store

    async def visitor(request):
        return Ctx(user_id=None, role="anon")
    monkeypatch.setattr(vitals, "current", visitor)
    lcps = [1200, 1800, 2200, 2600, 3000, 3400, 4200, 5000]            # made up: 8 company page loads on phones
    async with client(a) as c:
        for v in lcps:
            assert (await c.post("/api/vitals", json={"path": "/stocks/EXAMPLE", "w": 390, "lcp": v, "cls": 0.05, "ttfb": 300}, headers=H)).status_code == 204
        for v in (900, 1000):
            assert (await c.post("/api/vitals", json={"path": "/glossary", "w": 1440, "lcp": v, "inp": 80}, headers=H)).status_code == 204
        a.dependency_overrides[admin_ctx] = lambda: Ctx(user_id="u1", role="admin", mfa_ok=True)
        r = await c.get("/api/admin/vitals?days=7")
        one = await c.get("/api/admin/vitals?days=7&kind=glossary&device=desktop")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    b = r.json()
    assert [p["kind"] for p in b["pages"]] == ["company", "glossary"] and b["pages"][0]["loads"] == 8
    co = b["pages"][0]["measures"]
    exact = sorted(lcps)[5]                                            # 6th of 8 = the 75th percentile
    assert abs(co["lcp"]["p75"] - exact) / exact < 0.075 and co["lcp"]["n"] == 8
    assert co["lcp"]["good"] == 38 and co["lcp"]["poor"] == 25 and co["lcp"]["rating"] == "needs-improvement"
    assert co["cls"]["p75"] == pytest.approx(0.05, rel=0.075) and co["cls"]["good"] == 100 and co["ttfb"]["n"] == 8
    assert b["daily"][-1]["measures"]["lcp"]["n"] == 10 and b["daily"][0]["measures"] == {} and len(b["daily"]) == 7
    assert b["sample"] == vitals.SAMPLE and b["thresholds"]["cls"] == {"good": 0.1, "poor": 0.25} and "nothing identifies a person" in b["how"]
    g = one.json()
    assert g["daily"][-1]["measures"]["lcp"]["n"] == 2 and g["daily"][-1]["measures"]["inp"]["p75"] <= 86
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM web_vitals WHERE day < current_date - 30") == 0
        cols = {r["column_name"] for r in await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'web_vitals'")}
        assert cols == {"day", "kind", "device", "metric", "rating", "bucket", "n"}      # no address, IP, browser or member column
        await conn.execute("DELETE FROM web_vitals")
