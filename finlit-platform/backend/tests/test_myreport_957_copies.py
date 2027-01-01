"""My investments report (task #957): its addresses, the plan's cut, the kept answer, the month-end copies and their job. Invented data only."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from finlit.jobs.freshness import judge_report_copies
from finlit.jobs.registry import build_jobs
from finlit.myreport import build, copies
from test_auth import PW, app, login, new_client, signed_in  # noqa: F401
from test_etfportfolio_api import etf_data  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, add, schemes  # noqa: F401
from test_myreport_957_api import CO, DAY, IST, PX, ROWS, TODAY, line, market, member  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("schemes", "etf_data", "market")]
URL = "/api/me/report"
MONTH = copies.last_month(TODAY.replace(day=1) + timedelta(days=40)).replace(day=1)          # the month TODAY is in: its closes are there


@pytest.fixture(autouse=True)
async def tables(market, app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS report_copies")
        await conn.execute((Path(build.__file__).parent.parent / "migrations" / "354_report_copies.sql").read_text())
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'my_report'")


async def switch(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'my_report'", on)


async def test_who_may_open_it(app):  # noqa: F811
    assert (await new_client(app).get(URL)).status_code == 401
    free = await signed_in(app, "c1@example.com")
    r = await free.get(URL)
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required"
    await switch(app, False)
    c, _uid = await member(app, "c2@example.com")
    assert (await c.get(URL)).status_code == 404 and (await c.get("/api/me/reports")).status_code == 404


async def test_the_site_learns_whether_to_show_the_ways_to_it(app):  # noqa: F811
    async def features(c):
        return (await c.get("/api/auth/me")).json()["features"]
    c, _uid = await member(app, "c2a@example.com")
    visitor = new_client(app)
    assert "my_report" in await features(c) and "my_report" not in await features(visitor)
    await switch(app, False)
    assert "my_report" not in await features(c)
    from types import SimpleNamespace
    from finlit.myreport.api import named
    assert await named(app.state.store.pool, SimpleNamespace(authed=True, role="admin")) == ["my_report"]      # administrators see it before members do
    assert await named(app.state.store.pool, SimpleNamespace(authed=True, role="investor")) == []
    assert await named(None, SimpleNamespace(authed=True, role="investor")) == []                       # the database does not answer: signing in never waits on it


async def test_short_or_full_and_the_monthly_notice_stay_on_the_account(app):  # noqa: F811
    from finlit.auth.routes import PrefsIn
    fresh = PrefsIn()
    assert fresh.reportFull is False and fresh.reportNotice is True
    assert PrefsIn(reportFull=True, reportNotice=False).model_dump()["reportFull"] is True


async def test_kept_for_one_member_and_made_new_on_every_change(app, monkeypatch):  # noqa: F811
    c, uid = await member(app, "c3@example.com")
    calls = []
    real = build.report

    async def counted(*a, **k):
        calls.append(a[1])
        return await real(*a, **k)
    monkeypatch.setattr(build, "report", counted)
    r = await c.get(URL)
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and r.headers["etag"]
    assert (await c.get(URL, headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    assert len(calls) == 1                                                                       # the second came from the kept answer
    keys = [k async for k in app.state.store.redis.scan_iter("myreport:*")]
    kept = [await app.state.store.redis.get(k) for k in keys if uid.encode() in (k if isinstance(k, bytes) else k.encode())]
    assert len(kept) == 1 and b"Inventa" not in (kept[0] if isinstance(kept[0], bytes) else kept[0].encode())      # encrypted: no holding can be read in Redis
    other, _u = await member(app, "c4@example.com", rows=ROWS[:2])
    b = (await other.get(URL)).json()
    assert len(calls) == 2 and {x.get("s") for x in b["all"]["rows"]} == {"INVA", "NIFTYBEES", "MON100", "GOLDBEES", None}        # one member never sees another's
    rows = [dict(x) for x in ROWS]
    rows[0]["qty"] = "11"
    assert (await c.put("/api/me/portfolio", json={"holdings": rows, "portfolios": [{"id": "main", "name": "Main"}]})).status_code == 200
    a = (await c.get(URL)).json()
    assert len(calls) == 3 and next(x for x in a["all"]["rows"] if x.get("s") == "INVA")["q"] == 21
    assert (await c.delete("/api/me/etf-portfolio/NIFTYBEES")).status_code in (200, 204)                                          # an ETF change too
    a = (await c.get(URL)).json()
    assert len(calls) == 4 and not any(x.get("s") == "NIFTYBEES" for x in a["all"]["rows"])


async def test_a_one_area_plan_sees_its_own_area(app):  # noqa: F811
    _c, uid = await member(app, "c5@example.com")
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'equity' WHERE id = $1::uuid", uid)
    c = new_client(app)
    assert (await login(c, "c5@example.com")).status_code == 200
    a = (await c.get(URL)).json()
    assert a["view"] == "eq" and "funds" not in a and a["prism"] is False and all(x["k"] == "Share" for x in a["all"]["rows"])


async def test_a_copy_never_changes_and_is_cut_to_the_plan_when_read(app):  # noqa: F811
    c, uid = await member(app, "c6@example.com")
    m = await copies.make(app, uid, "gold", MONTH)
    assert m["new"] is True and m["opens"] and max(m["asOf"].values()) == DAY.isoformat() and m["bytes"] < 60_000
    assert (await copies.make(app, uid, "gold", MONTH))["new"] is False                              # once
    ym = MONTH.isoformat()[:7]
    a = (await c.get(f"{URL}?copy={ym}")).json()
    assert a["copy"] == ym and a["copies"][0]["month"] == ym and a["view"] == "all"
    async with app.state.store.pool.acquire() as conn:                                               # names, prices and rules change afterwards
        await conn.execute("UPDATE companies SET name = 'Another Name Ltd' WHERE symbol = 'INVA'")
        await conn.execute("UPDATE daily_candles SET close = close * 2 WHERE symbol = 'INVA'")
    await c.put("/api/me/portfolio", json={"holdings": [line(1, "INVB", 1, 100)], "portfolios": [{"id": "main", "name": "Main"}]})
    b = (await c.get(f"{URL}?copy={ym}")).json()
    assert b["all"] == a["all"] and b["top"] == a["top"]
    async with app.state.store.pool.acquire() as conn:
        silver = await copies.read(conn, uid, MONTH, "eq", False)
        funds = await copies.read(conn, uid, MONTH, "fd", True)
    assert silver["view"] == "eq" and silver["prism"] is False and "prism" not in silver["strong"] and "linePlain" not in silver["strong"]
    assert not any(k in x for x in silver["all"]["rows"] for k in build.PRISM_ROW)
    assert funds is None or funds["view"] == "fd"                                                    # four funds and ETFs: no copy of that view
    assert (await c.get(f"{URL}?copy=2020-01")).status_code == 404 and (await c.get(f"{URL}?copy=2020-13")).status_code == 422
    other = await signed_in(app, "c7@example.com", plan="gold")
    assert (await other.get(f"{URL}?copy={ym}")).status_code == 404 and (await other.get("/api/me/reports")).json() == []


async def put_plan(app, uid, plan):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = $2 WHERE id = $1::uuid", uid, plan)


async def test_an_old_copy_opens_by_the_plan_not_by_todays_lists(app):  # noqa: F811
    """A member who cleared a list still reads the whole month; and a plan is offered only the copies it can open, each with the date of its own part."""
    c, uid = await member(app, "c6b@example.com")
    for k in (2, 3):
        assert (await add(c, BASE + k, "5", invested="500")).status_code in (200, 201)
    await copies.make(app, uid, "gold", MONTH)
    ym = MONTH.isoformat()[:7]
    was = (await c.get(f"{URL}?copy={ym}")).json()
    assert was["view"] == "all"
    await c.put("/api/me/portfolio", json={"holdings": [], "portfolios": [{"id": "main", "name": "Main"}]})
    now = (await c.get(f"{URL}?copy={ym}")).json()
    assert now["view"] == "all" and now["all"] == was["all"]                                          # no shares on the list today: still everything of that month
    await c.put("/api/me/portfolio", json={"holdings": ROWS, "portfolios": [{"id": "main", "name": "Main"}]})
    for plan, view in (("equity", "eq"), ("mfetf", "fd"), ("combined", "all")):
        await put_plan(app, uid, plan)
        m = new_client(app)
        assert (await login(m, "c6b@example.com")).status_code == 200
        a = (await m.get(f"{URL}?copy={ym}")).json()
        assert a["view"] == view and a["prism"] is False and a["copies"] == (await m.get("/api/me/reports")).json()
        assert a["copies"][0]["asOf"] == max(d for k, d in a["dates"].items() if k in ("shares", "etfs", "funds") and d)


async def test_a_copy_the_plan_cannot_open_is_not_offered_and_rings_no_bell(app):  # noqa: F811
    """Two shares and four funds and ETFs: the copy holds only the report of everything. On the Equity plan no part of it opens."""
    _c, uid = await member(app, "c6c@example.com", rows=ROWS[:3])
    await put_plan(app, uid, "equity")
    first = copies.month_end(MONTH) + timedelta(days=1)
    out = await copies.run(app, now=datetime(first.year, first.month, first.day, 7, 45, tzinfo=IST))
    assert out["made"] == 1                                                                          # kept all the same: a larger plan opens it later
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1::uuid AND kind = 'report'", uid) == 0
    for plan, n in (("equity", 0), ("combined", 1)):
        await put_plan(app, uid, plan)
        m = new_client(app)
        assert (await login(m, "c6c@example.com")).status_code == 200
        assert len((await m.get("/api/me/reports")).json()) == n
        assert (await m.get(f"{URL}?copy={MONTH.isoformat()[:7]}")).status_code == (200 if n else 404)


async def test_the_notice_names_one_day_only_when_every_price_is_of_it(app):  # noqa: F811
    _c, uid = await member(app, "c6d@example.com")
    for as_of in ({"shares": "2026-12-31", "funds": "2026-12-31"}, {"shares": "2026-12-31", "funds": "2026-12-30"}, {}):
        await copies._tell(app, uid, MONTH, as_of)
    async with app.state.store.pool.acquire() as conn:
        got = [r["body"] for r in await conn.fetch("SELECT body FROM notifications WHERE user_id = $1::uuid AND kind = 'report' ORDER BY id", uid)]
    assert got == ["All prices of 31 December. A copy is kept.", "Prices of 30 December to 31 December. A copy is kept.", "A copy is kept."]


async def test_only_the_member_removes_their_copies(app):  # noqa: F811
    c, uid = await member(app, "c8@example.com")
    c2, uid2 = await member(app, "c9@example.com")
    for u in (uid, uid2):
        await copies.make(app, u, "gold", MONTH)
    assert (await c.delete("/api/me/reports")).json() == {"status": "removed", "removed": 1}
    assert (await c.get("/api/me/reports")).json() == [] and len((await c2.get("/api/me/reports")).json()) == 1


async def test_a_score_shows_what_it_was_in_the_last_copy(app):  # noqa: F811
    a = {"full": {"scores": [{"key": "spread", "v": 60}, {"key": "beta", "v": 1.0}]}, "all": {"rows": [{"k": "Share", "s": "INVA", "pr": 71.0}, {"k": "Share", "s": "INVB"}]}}
    before = {"month": "2026-11", "scores": {"scores": {"spread": 58}, "rows": {"INVA": 70.0, "INVB": 50.0}}}
    b = copies.marks(json.loads(json.dumps(a)), before)
    assert b["full"]["scores"][0]["was"] == 58 and "was" not in b["full"]["scores"][1] and b["all"]["rows"][0]["was"] == 70.0
    assert "was" not in b["all"]["rows"][1]                                                          # not rated now, or not in this plan: no mark
    assert copies.marks(a, None) is a


async def test_the_job_makes_each_copy_once_and_tells_the_member(app):  # noqa: F811
    _c, uid = await member(app, "d1@example.com")
    _c2, quiet = await member(app, "d2@example.com")
    _c3, few = await member(app, "d3@example.com", rows=ROWS[:2], funds=False)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE user_state SET prefs = '{\"reportNotice\": false}'::jsonb WHERE user_id = $1::uuid", quiet)
    first = copies.month_end(MONTH) + timedelta(days=1)
    now = datetime(first.year, first.month, first.day, 7, 45, tzinfo=IST)
    out = await copies.run(app, now=now)
    assert out["made"] == 2 and out["failed"] == 0 and out["status"] == "ok" and uid not in json.dumps(out)
    assert (await copies.run(app, now=now))["due"] == 0                                              # nobody left
    async with app.state.store.pool.acquire() as conn:
        bell = await conn.fetch("SELECT user_id, title, body, link, push FROM notifications WHERE kind = 'report'")
        assert [str(b["user_id"]) for b in bell] == [uid] and bell[0]["push"] is False and bell[0]["link"] == f"/my-investments/report?copy={MONTH.isoformat()[:7]}"
        assert bell[0]["title"].endswith("report is ready") and "A copy is kept." in bell[0]["body"] and "₹" not in bell[0]["body"]
        assert await conn.fetchval("SELECT count(*) FROM report_copies WHERE user_id = $1::uuid", few) == 0
    await switch(app, False)
    _c4, _later = await member(app, "d4@example.com")
    assert (await copies.run(app, now=now))["due"] == 0                                              # the switch is off: administrators only


async def test_the_job_stops_at_its_limit_and_waits_for_the_navs(app, monkeypatch):  # noqa: F811
    await member(app, "e1@example.com")
    first = copies.month_end(MONTH) + timedelta(days=1)
    ticks = iter([0.0, 10_000.0, 10_000.0, 10_000.0])
    out = await copies.run(app, now=datetime(first.year, first.month, first.day, 7, 45, tzinfo=IST), clock=lambda: next(ticks))
    assert out["made"] == 0 and "next run continues" in out["stopped"]

    async def no(_conn, _end):
        return False
    monkeypatch.setattr(copies, "navs_in", no)
    assert "waiting" in await copies.run(app, now=datetime(first.year, first.month, first.day, 6, 0, tzinfo=IST))


def test_the_months_and_the_job_in_the_schedule():
    assert copies.last_month(date(2027, 1, 1)) == date(2026, 12, 1) and copies.month_end(date(2027, 2, 1)) == date(2027, 2, 28)
    j = {x.name: x for x in build_jobs({})}["report-copies"]
    assert j.cls == "light" and j.weight_mb <= 200 and j.resumable and j.catchup and j.args == ("report-copies", "--max-minutes", "15")
    assert j.day_rule(date(2027, 1, 1)) and not j.day_rule(date(2027, 1, 6)) and set(j.prerequisites) == {"mf", "etf", "prism"}
    f = lambda m, d: judge_report_copies(m, d).status  # noqa: E731
    assert f(date(2026, 12, 1), date(2027, 1, 20)) == "fresh" and f(date(2026, 11, 1), date(2027, 1, 1)) == "fresh"
    assert f(date(2026, 11, 1), date(2027, 1, 2)) == "late" and f(date(2026, 11, 1), date(2027, 1, 4)) == "stale"


@pytest.mark.parametrize("eq,mf,shares,funds,want", [(True, True, True, True, "all"), (True, True, True, False, "eq"), (True, True, False, True, "fd"), (True, False, True, True, "eq"),
                                                     (False, True, True, True, "fd"), (False, False, True, True, None)])
def test_the_view_of_a_plan(eq, mf, shares, funds, want):
    assert build.view_of(eq, mf, shares, funds) == want


def test_a_copy_of_the_first_shape_can_still_be_read():
    """One stored sample per version (invented data): a later change of the report must still cut and show it."""
    v = json.loads((Path(__file__).parent / "data" / "myreport_copy_v1.json").read_text())["views"]
    assert set(v) == {"all", "eq"} and v["all"]["version"] == 1
    plain = build.cut(json.loads(json.dumps(v["all"])), False)
    assert "prism" in v["all"]["strong"] and "prism" not in plain["strong"] and plain["strong"]["line"]
    assert copies.scores_of(v)["scores"]["spread"] == next(x["v"] for x in v["eq"]["full"]["scores"] if x["key"] == "spread")


def test_the_price_day_of_a_copy_is_the_months_own():
    assert copies.month_end(date(2027, 1, 1)) == date(2027, 1, 31)               # a Sunday: the closes are of 29 January (price_day upto)


async def test_closing_the_account_removes_its_copies_and_no_others(app):  # noqa: F811
    c, uid = await member(app, "gone@example.com")
    _c2, uid2 = await member(app, "stays@example.com")
    for u in (uid, uid2):
        await copies.make(app, u, "gold", MONTH)
    assert (await c.request("DELETE", "/api/me", json={"password": PW})).status_code == 200
    async with app.state.store.pool.acquire() as conn:
        assert [str(r["user_id"]) for r in await conn.fetch("SELECT user_id FROM report_copies")] == [uid2]


async def test_after_the_close_every_value_is_the_one_all_my_investments_shows(app):  # noqa: F811
    c, _uid = await member(app, "same@example.com")
    async with app.state.store.pool.acquire() as conn:
        for f in ("352_portfolio_pages_929.sql",):
            await conn.execute((Path(build.__file__).parent.parent / "migrations" / f).read_text())
        for s in CO:                                                       # the evening: the quote the portfolio pages read stands at the official close
            q = {"quote": {"price": PX[s][-1], "changePct": 0.1, "asOf": f"{DAY.isoformat()}T15:30:00+05:30"}}
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1,'consolidated','summary',$2,'x',now()) ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", s, json.dumps(q))
    a, page = (await c.get(URL)).json(), (await c.get("/api/me/portfolio-pages/all")).json()["parts"]["all"]
    mine = {(r["k"], str(r.get("s") or r.get("c"))): r["v"] for r in a["all"]["rows"] if r["v"] is not None}
    theirs = {(k, str(x.get("symbol") or x.get("code"))): x["value"] for k, L in (("Share", page["shares"]), ("ETF", page["etfs"]), ("Fund", page["funds"])) for x in L if x["value"] is not None}
    assert len(mine) >= 8 and mine == pytest.approx(theirs, abs=0.01)
    assert a["top"]["value"] == pytest.approx(sum(theirs.values()), abs=0.05)
