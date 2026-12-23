"""Errors today (finlit/errortrack.py; task #672, launch pipeline L6 part 2): server answers of 500 or more and the errors visitors' browsers report,
counted per India day by fingerprint, with nothing personal: no address with its query, no member id, no IP address, no browser string, no e-mail
address. The administrators' list and the daily mail read the same counts. Runs against the real app and Redis (TEST_REDIS_URL); all figures and
messages are made up."""
import datetime as dt
import json
from datetime import date, timedelta

import httpx
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from finlit import errortrack as E
from finlit.auth.routes import admin_ctx
from finlit.auth.service import Ctx
from tests.test_integration import store  # noqa: F401  (the fixture)
from own_cpu import own_cpu

pytestmark = pytest.mark.integration


def test_a_message_keeps_its_shape_and_loses_its_values():
    assert E.clean("Key (email)=(asha.k@example.com) already exists for user 81723") == "Key (email)=(<email>) already exists for user #"
    assert E.clean("relation 'holdings_2026' row 5f3a9c1e-0b2d-4c55-9e11-0123456789ab missing") == "relation '…' row <id> missing"
    assert E.clean("GET https://finlitventures.com/stocks/TCS?x=1 timed out after 30.5 s") == "GET <url> timed out after # s"
    assert E.clean("Cannot read properties of undefined (reading \"price\")") == "Cannot read properties of undefined (reading '…')"
    assert E.clean("No report for TCS or M&M (HTTP 404)") == "No report for <code> or <code> (HTTP #)"
    a = E.fingerprint("server", "KeyError", 500, "finlit/api.py:812", E.clean("'TCS'"))
    assert a == E.fingerprint("server", "KeyError", 500, "finlit/api.py:812", E.clean("'INFY'"))       # the same fault on another company is one row


def test_cleaning_stays_fast_on_long_or_crafted_messages():
    import time
    for bad in ("+" * 100_000, "0" * 100_000, "a" * 100_000, "a1" * 50_000, ("x." * 40_000) + "@", "a@" + "b." * 50_000):
        with own_cpu() as took:         # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
            out = E.clean(bad)
        assert took() < 0.05 and len(out) <= 160, bad[:10]
    assert E.clean("trace 5f3a9c1e and 0xdeadbeef1 but not cafe or 1234") == "trace <id> and <id> but not cafe or #"


def test_places_and_page_types_never_carry_an_identifier():
    stack = "TypeError: x is undefined\n    at Ln (https://finlitventures.com/assets/CompanyReport-B4x9_kQz.js:1:23456)\n    at https://finlitventures.com/assets/index-Zz81aaQQ.js:3:10"
    assert E.browser_place(stack) == "CompanyReport.js:1:23456" and E.browser_place("no stack") == ""
    assert E.page_type("/stocks/TCS?utm_source=x") == "/stocks/*" and E.page_type("/") == "/" and E.page_type("/account/security") == "/account/*"
    assert E.page_type("/a%40b.com/x") == "/*/*"
    assert E.route_of({"method": "GET", "path": "/stocks/TCS"}) == "GET /stocks/*"
    assert E.route_of({"method": "POST", "path": "/api/me/state", "route": type("R", (), {"path": "/api/me/state"})()}) == "POST /api/me/state"


def make_app(store):  # noqa: F811
    a = FastAPI()

    @a.get("/api/boom/{symbol}")
    async def boom(symbol: str):
        raise KeyError(f"{symbol} for member 4411 (asha.k@example.com)")

    @a.get("/api/busy")
    async def busy():
        return JSONResponse({"status": "busy"}, status_code=503)

    @a.get("/api/fine")
    async def fine():
        return {"ok": True}

    @a.get("/api/missing")
    async def missing():
        raise HTTPException(404)

    @a.exception_handler(TimeoutError)
    async def timeout(request, exc):        # as api.py's own 503 handlers: the cause is named for the counter
        request.scope[E.SCOPE_NOTE] = type(exc).__name__
        return JSONResponse({"status": "busy"}, status_code=503)

    @a.get("/api/slow")
    async def slow():
        raise TimeoutError("waited 30 s")

    @a.get("/api/planned")
    async def planned(request: Request, boom: int = 0):
        request.scope[E.SCOPE_PLANNED] = True
        if boom:
            raise ValueError("a fault is always counted")
        return JSONResponse({"ready": False}, status_code=503)

    @a.exception_handler(Exception)
    async def unhandled(request, exc):
        return JSONResponse({"status": "error"}, status_code=500)

    a.add_middleware(E.ServerErrors)
    a.include_router(E.admin)
    a.state.store = store
    from tests.test_visits import S
    a.state.settings = S()
    return a


async def clear(redis, day):
    await redis.delete(E.KEY_COUNT + day, E.KEY_INFO + day, E.KEY_LAST + day)


async def test_server_faults_and_5xx_are_counted_by_route_with_nothing_personal_and_the_rest_is_not(store):  # noqa: F811
    day = E.day_of()
    await clear(store.redis, day)
    a = make_app(store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=a, raise_app_exceptions=False), base_url="https://finlitventures.com") as c:
        for sym in ("TCS", "INFY", "RELIANCE"):
            assert (await c.get(f"/api/boom/{sym}?ref=mail")).status_code == 500
        assert (await c.get("/api/busy")).status_code == 503
        assert (await c.get("/api/slow")).status_code == 503
        assert (await c.get("/api/fine")).status_code == 200
        assert (await c.get("/api/missing")).status_code == 404
    rows = await E.read_day(store.redis, day)
    by = {r["route"]: r for r in rows}
    assert set(by) == {"GET /api/boom/{symbol}", "GET /api/busy", "GET /api/slow"}          # 200 and 404 are not errors here
    b = by["GET /api/boom/{symbol}"]
    assert b["count"] == 3 and b["source"] == "server" and b["kind"] == "KeyError" and b["status"] == 500
    assert b["where"].startswith("test_errortrack.py:")                       # where the fault was raised, not a middleware that passed it on
    assert b["message"] == "'…'" and b["first"] and b["last"]
    assert by["GET /api/busy"]["kind"] == "HTTP 503" and by["GET /api/slow"]["kind"] == "TimeoutError"
    raw = repr([await store.redis.hgetall(k + day) for k in (E.KEY_COUNT, E.KEY_INFO, E.KEY_LAST)])
    for secret in ("TCS", "INFY", "4411", "asha", "example.com", "ref=mail", "127.0.0.1", "python-httpx"):
        assert secret not in raw, secret
    assert 0 < await store.redis.ttl(E.KEY_COUNT + day) <= E.DAYS_KEPT * 86400
    await clear(store.redis, day)


async def test_the_readiness_checks_own_503_is_not_an_error_and_every_other_503_is(store, tmp_path, monkeypatch):  # noqa: F811
    """23 Dec 2026: 444 of the day's 492 "errors" were /api/ping?ready=1 saying "not yet" or "leaving", by design, and hid the real ones."""
    from finlit import ready
    from finlit.api import create_app
    from test_integration import make_settings
    day = E.day_of()
    await clear(store.redis, day)
    a = make_app(store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=a, raise_app_exceptions=False), base_url="https://finlitventures.com") as c:
        assert (await c.get("/api/planned")).status_code == 503 and (await c.get("/api/busy")).status_code == 503
        assert (await c.get("/api/planned?boom=1")).status_code == 500
    assert {(x["route"], x["count"], x["status"]) for x in await E.read_day(store.redis, day)} == {("GET /api/busy", 1, 503), ("GET /api/planned", 1, 500)}
    await clear(store.redis, day)
    real = create_app(make_settings(), store=store)
    async with real.router.lifespan_context(real):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=real), base_url="http://test") as c:
            real.state.readiness = ready.Readiness(max_s=60)                              # warming up
            assert (await c.get("/api/ping?ready=1")).status_code == 503
            mark = tmp_path / "draining"
            mark.write_text("")
            monkeypatch.setattr(ready, "DRAIN_FILE", str(mark))                           # leaving
            assert (await c.get("/api/ping?ready=1")).json()["draining"] is True
    assert await E.read_day(store.redis, day) == []


async def test_browser_reports_are_counted_through_the_existing_endpoint(store):  # noqa: F811
    from finlit import clienterrors

    class Limiter:
        async def hit(self, *a, **k):
            return True, 0
    a = FastAPI()
    a.include_router(clienterrors.router)
    a.state.store, a.state.limiter = store, Limiter()
    day = E.day_of()
    await clear(store.redis, day)
    stack = "TypeError: Cannot read properties of undefined (reading 'price')\n at https://finlitventures.com/assets/CompanyReport-B4x9_kQz.js:1:23456"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=a), base_url="https://finlitventures.com") as c:
        for sym in ("TCS", "INFY"):
            r = await c.post("/api/client-errors", json={"message": f"Cannot read properties of undefined (reading 'price') for {sym}", "stack": stack,
                                                         "path": f"/stocks/{sym}?tab=peers", "kind": "render", "build": "a1b2c3"})
            assert r.status_code == 204
    (row,) = await E.read_day(store.redis, day)
    assert row["count"] == 2 and row["source"] == "browser" and row["kind"] == "render" and row["route"] == "/stocks/*"
    assert row["where"] == "CompanyReport.js:1:23456" and "TCS" not in json.dumps(row) and "INFY" not in json.dumps(row)
    await clear(store.redis, day)


async def test_an_error_storm_cannot_fill_memory(store):  # noqa: F811
    day = E.day_of()
    await clear(store.redis, day)
    for i in range(E.MAX_KINDS + 25):
        await E.record(store.redis, "server", f"Fault{chr(65 + i % 26)}{chr(65 + i // 26 % 26)}", 500, f"finlit/x.py:{i}", "boom")
    rows = await E.read_day(store.redis, day)
    assert len(rows) == E.MAX_KINDS + 1 and {r["id"]: r for r in rows}[E.OTHER]["count"] == 25
    await clear(store.redis, day)


async def test_the_list_is_for_administrators_only_and_reads_the_day_and_two_weeks(store):  # noqa: F811
    day = E.day_of()
    await clear(store.redis, day)
    await E.record(store.redis, "server", "KeyError", 500, "finlit/api.py:9", "x", "GET /api/a")
    await E.record(store.redis, "browser", "chunk", 0, "", "Failed to fetch dynamically imported module", "/glossary/*")
    await E.record(store.redis, "browser", "chunk", 0, "", "Failed to fetch dynamically imported module", "/glossary/*")
    a = make_app(store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=a), base_url="https://finlitventures.com") as c:
        assert (await c.get("/api/admin/errors")).status_code in (401, 403)
        a.dependency_overrides[admin_ctx] = lambda: Ctx(user_id="u1", role="admin", mfa_ok=True)
        r = await c.get("/api/admin/errors")
        assert (await c.get("/api/admin/errors?day=not-a-day")).status_code == 422
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    b = r.json()
    assert b["day"] == day and b["totals"] == {"server": 1, "browser": 2, "other": 0, "kinds": 2}
    assert b["errors"][0]["source"] == "browser" and b["errors"][0]["count"] == 2 and len(b["recent"]) == 14 and b["recent"][0]["browser"] == 2
    await clear(store.redis, day)


async def test_the_daily_mail_lists_the_day_and_goes_to_the_configured_team_address(store):  # noqa: F811
    day = E.day_of()
    after = date.fromisoformat(day) + timedelta(days=1)      # the job runs just after midnight and mails the day that ended
    await clear(store.redis, day)

    class Mailer:
        def __init__(self):
            self.sent = []

        async def send(self, to, subject, body):
            self.sent.append((to, subject, body))
    m = Mailer()
    empty = await E.send_daily(store.redis, m, "team@finlit.example", "https://finlitventures.com", after)
    assert empty["sent"] and m.sent[0][1] == f"FinLit errors on {day}: 0" and "No errors were counted" in m.sent[0][2]
    for _ in range(3):
        await E.record(store.redis, "server", "KeyError", 500, "finlit/api.py:9", "symbol 'X' missing", "GET /api/stocks/{symbol}")
    await E.record(store.redis, "browser", "chunk", 0, "Company.js:1:2", "Failed to fetch", "/stocks/*")
    out = await E.send_daily(store.redis, m, "team@finlit.example", "https://finlitventures.com", after)
    to, subject, body = m.sent[1]
    assert out["sent"] and to == "team@finlit.example" and subject == f"FinLit errors on {day}: 4 (server 3, browsers 1)"
    assert "3 x  server KeyError 500  GET /api/stocks/{symbol}" in body and "symbol '…' missing" in body and "/console?tab=monitoring" in body
    assert (await E.send_daily(store.redis, m, "", "https://finlitventures.com", after))["sent"] is False and len(m.sent) == 2
    await clear(store.redis, day)


def test_the_mail_address_comes_from_the_settings_never_from_code():
    S = lambda e, f: type("S", (), {"errors_notify_email": e, "feedback_notify_email": f})()   # noqa: E731
    assert E.mail_to(S("", "team@finlit.example")) == "team@finlit.example"
    assert E.mail_to(S("ops@finlit.example", "team@finlit.example")) == "ops@finlit.example"
    assert E.mail_to(S("-", "team@finlit.example")) == ""
    src = open(E.__file__).read()
    assert "@gmail" not in src and "@finlitventures" not in src


def test_the_daily_mail_is_one_scheduled_job_just_after_midnight():
    from finlit.jobs.registry import by_name, limit_policy
    j = by_name()["errors-mail"]
    assert j.args == ("errors-mail",) and j.daily_at == (0, 10) and j.interval_min is None and not j.catchup and limit_policy(j)


def test_a_long_job_over_midnight_no_longer_loses_the_day():
    """22 Dec 2026: one long job held the queue from 23:27 to 00:18, so the mail due at 23:45 was dropped with the day. Now it stays due until it is sent."""
    from finlit.jobs.due import Ctx as DueCtx, JobState, need
    from finlit.jobs.registry import by_name
    from tests.jobs_fakes import ist
    j = by_name()["errors-mail"]
    never, sent = JobState("errors-mail"), JobState("errors-mail", last_success_at=ist(2026, 12, 23, 0, 11))
    assert need(j, never, DueCtx(now=ist(2026, 12, 23, 0, 18)))[0] and need(j, never, DueCtx(now=ist(2026, 12, 23, 14, 0)))[0]
    assert not need(j, sent, DueCtx(now=ist(2026, 12, 23, 23, 59)))[0] and need(j, sent, DueCtx(now=ist(2026, 12, 24, 0, 10)))[0]


def test_the_real_app_counts_its_own_5xx():
    from finlit.api import create_app
    from tests.test_integration import make_settings
    a = create_app(make_settings())
    names = [m.cls.__name__ for m in a.user_middleware]
    assert "ServerErrors" in names and names.index("ServerErrors") < names.index("SecurityHeadersMiddleware")   # outside the inner layers, so their faults count
    src = open(__import__("finlit.api", fromlist=["x"]).__file__).read()
    assert "app.include_router(errortrack.admin)" in src and src.count("request.scope[errortrack.SCOPE_NOTE] = type(exc).__name__") == 2   # the two 503 handlers name their cause
