"""/api/me/mf-portfolio against real Postgres and Redis: plan gating (the Mutual Fund Score is Gold and the server decides), per-member ownership, the plan's limit on
funds, add / merge / update / delete, validation, Origin and CSRF checks, rate limits, the import preview (matched / choose / not_found / ignored / invalid /
duplicate, with CAMS-style and messy files) and the import commit (nothing unmatched is stored, existing holdings are skipped or replaced)."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from finlit.mfportfolio import api as mfp
from test_auth import PW, anon, app, make_admin, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pytestmark = pytest.mark.integration
URL = "/api/me/mf-portfolio"
BASE = 910000
MIGRATION = Path(mfp.__file__).parent.parent / "migrations" / "079_mf_portfolio.sql"
LARGE = "Equity Scheme - Large Cap Fund"
TODAY = date.today()
NAV_DATE = TODAY - timedelta(days=1)
LONG_AGO = (TODAY - timedelta(days=3 * 365)).isoformat()

# code, name, plan, option, isin, nav, active, category, r1y, r3y, r5y, ter, aum_lakh
SCHEMES = [
    (BASE + 1, "Alpha Bluechip Fund - Direct Plan - Growth", "Direct", "Growth", "INF000A01011", 150.0, True, LARGE, 12.5, 14.1, 15.2, 0.62, 1234500.0),
    (BASE + 2, "Alpha Bluechip Fund - Regular Plan - Growth", "Regular", "Growth", "INF000A01029", 140.0, True, LARGE, 11.5, 13.1, 14.2, 1.62, 1234500.0),
    (BASE + 3, "Beta Flexi Cap Fund - Direct Plan - Growth", "Direct", "Growth", "INF000B01012", 80.5, True, "Equity Scheme - Flexi Cap Fund", None, None, None, None, None),
    (BASE + 4, "Gamma Liquid Fund - Direct Plan - Growth", "Direct", "Growth", "INF000G01011", None, False, "Debt Scheme - Liquid Fund", None, None, None, 0.2, None),
    (BASE + 5, "Delta Small Cap Fund - Direct Plan - Growth", "Direct", "Growth", "INF000D01013", 60.0, True, "Equity Scheme - Small Cap Fund", 20.0, 22.0, 25.0, 0.4, 500000.0),
]


@pytest.fixture(autouse=True)
async def schemes(app):  # noqa: F811
    mfp._index_cache.update(ver=None, index=None)
    async with app.state.store.pool.acquire() as conn:
        # the shared test fixture drops `users` (and with it the foreign keys onto it) but not our tables: make them again from the migration itself
        await conn.execute("DROP TABLE IF EXISTS mf_holding_lots, mf_holdings CASCADE")
        await conn.execute(MIGRATION.read_text())
        await conn.execute((MIGRATION.parent / "108_mf_holdings_isin.sql").read_text())   # task #183: each holding stored with its ISIN
        await conn.execute("DROP TABLE IF EXISTS mf_books CASCADE")
        await conn.execute((MIGRATION.parent / "113_mf_book.sql").read_text())   # task #235: each line's platform and side
        await conn.execute((MIGRATION.parent / "163_mf_book_lines.sql").read_text())   # task #493: first purchase date; lines outside the list moved
        await conn.execute("DELETE FROM mf_scores WHERE code >= $1", BASE)
        await conn.execute("DELETE FROM mf_schemes WHERE code >= $1", BASE)
        for c, name, plan, opt, isin, nav, active, cat, r1, r3, r5, ter, aum in SCHEMES:
            await conn.execute(
                "INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, option_label, family, isin, nav, nav_date, active, r1y, r3y, r5y, ter, aum_lakh, metrics_date, has_hist) "
                "VALUES ($1,$2,$3,'Open Ended',$4,$5,$6,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18)",
                c, name, name.split()[0] + " Mutual Fund", cat, plan, opt, name.split(" - ")[0], isin, nav, NAV_DATE if nav else None, active, r1, r3, r5, ter, aum, NAV_DATE, True)
        for code, final, label, perf, risk, cost, quality in ((BASE + 1, 83.0, "Strong", 80.0, 85.0, 90.0, 77.0), (BASE + 2, 61.5, "Average", 60.0, 62.0, 40.0, 70.0),
                                                              (BASE + 5, 52.0, "Average", 55.0, 45.0, 60.0, 48.0)):
            await conn.execute(
                "INSERT INTO mf_scores (key, kind, code, plan, grp, mtype, sub, category, run_date, nav_date, final, raw_final, perf, risk, cost, quality, label, status, model) "
                "VALUES ($1,'mf',$2,'Direct','EQ-LARGE','Equity','large-cap',$3,$4,$5,$6,$6,$7,$8,$9,$10,$11,'RATED','v1')",
                f"mf:{code}", code, LARGE, TODAY, NAV_DATE, final, perf, risk, cost, quality, label)
    yield
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_scores WHERE code >= $1", BASE)
        await conn.execute("DELETE FROM mf_schemes WHERE code >= $1", BASE)


async def add(c, code, units="100", **kw):
    return await c.post(URL, json={"code": code, "units": units, "pf": "main", **kw})   # task #493 (A2): units name their platform ("main" while the list is empty)


# ------------------------------------------------------------------------------------------------------------------ plan gating

async def test_visitors_and_basic_are_refused_silver_and_gold_are_not(app):
    assert (await new_client(app).get(URL)).status_code == 401
    basic = await signed_in(app, "b@example.com")
    r = await basic.get(URL)
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required"
    assert (await add(basic, BASE + 1)).status_code == 403
    assert (await (await signed_in(app, "s@example.com", plan="silver")).get(URL)).status_code == 200


async def test_the_health_score_is_for_every_member_with_the_page(app):   # task #183, COMMON-RULES 3: "Mutual Fund + ETF and up" = Silver and up for now
    silver = await signed_in(app, "s@example.com", plan="silver")
    gold = await signed_in(app, "g@example.com", plan="gold")
    for c in (silver, gold):
        assert (await add(c, BASE + 1, "100", invested="12000", boughtOn=LONG_AGO)).status_code == 201
        assert (await add(c, BASE + 2, "10", invested="1000")).status_code == 201
    s = await silver.get(URL)
    assert s.headers["cache-control"] == "private, no-store" and "Cookie" in s.headers["vary"]
    for body in (s.json(), (await gold.get(URL)).json()):
        assert body["scoreLocked"] is False
        one = next(h for h in body["holdings"] if h["code"] == BASE + 1)["score"]
        assert one["final"] == 83.0 and one["label"] == "Strong" and one["parts"] == {"performance": 80.0, "risk": 85.0, "cost": 90.0, "quality": 77.0} and one["status"] == "RATED"
        assert one["words"] == {"performance": "Strong", "risk": "Strong", "cost": "Strong", "quality": "Strong"}       # the server's words (70+ Strong, 50-69 Fair)
        two = next(h for h in body["holdings"] if h["code"] == BASE + 2)["score"]
        assert two["words"] == {"performance": "Fair", "risk": "Fair", "cost": "Weak", "quality": "Strong"}
        assert body["summary"]["score"]["value"] is not None and body["summary"]["score"]["label"] in ("Strong", "Healthy", "Average")
    assert s.json()["plan"] == "silver"


async def test_admin_sees_everything_and_is_not_limited_like_silver(app):
    admin = await make_admin(app)
    assert (await add(admin, BASE + 1)).status_code == 201
    body = (await admin.get(URL)).json()
    assert body["scoreLocked"] is False and body["limit"] == 500 and body["holdings"][0]["score"]["final"] == 83.0


async def test_a_downgraded_member_keeps_the_holdings(app):   # Silver still sees the Health Score (task #183); Basic loses the page, never the funds
    c = await signed_in(app, "g@example.com", plan="gold")
    await add(c, BASE + 1)
    assert (await c.get(URL)).json()["holdings"][0]["score"]["final"] == 83.0
    for plan, status in (("silver", 200), ("basic", 403)):
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE users SET plan = $1 WHERE email = 'g@example.com'", plan)
        await app.state.store.redis.flushdb()
        assert (await c.get(URL)).status_code == status
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_holdings h JOIN users u ON u.id = h.user_id WHERE u.email = 'g@example.com'") == 1


async def test_a_gold_fund_with_no_score_says_why(app):
    gold = await signed_in(app, "g@example.com", plan="gold")
    await add(gold, BASE + 3)
    sc = (await gold.get(URL)).json()["holdings"][0]["score"]
    assert sc["final"] is None and sc["status"] == "NOT SCORED" and sc["reason"] and not sc["locked"]
    summary = (await gold.get(URL)).json()["summary"]["score"]
    assert summary["value"] is None and "no score" in summary["why"]


# ------------------------------------------------------------------------------------------------------------------ the numbers

async def test_values_use_the_latest_nav_and_show_its_date(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1, "100.5", invested="10000", boughtOn=LONG_AGO)
    h = (await c.get(URL)).json()["holdings"][0]
    assert h["name"] == SCHEMES[0][1] and h["amc"] == "Alpha Mutual Fund" and h["plan"] == "Direct" and h["categoryLabel"] == "Large Cap"
    assert h["nav"] == 150.0 and h["navDate"] == NAV_DATE.isoformat() and h["navStale"] is False
    assert h["units"] == 100.5 and h["invested"] == 10000.0 and h["current"] == 15075.0
    assert h["gain"] == 5075.0 and h["gainPct"] == 50.75 and h["gainWhy"] is None
    assert h["xirr"] is not None and 12 < h["xirr"] < 18 and h["xirrKind"] == "cagr"                        # (1.5075)^(1/3.0) - 1 about 14.7 %
    assert h["returns"] == {"r1y": 12.5, "r3y": 14.1, "r5y": 15.2, "asOf": NAV_DATE.isoformat(), "why": None, "partialWhy": None}
    assert h["ter"] == 0.62 and h["aum"] == 12345.0 and h["weight"] == 100.0


async def test_every_blank_has_its_reason(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 3, "10")                              # no cost, no date, no returns, no expense ratio, no size
    await add(c, BASE + 4, "10", invested="500")              # stopped scheme with no NAV
    body = (await c.get(URL)).json()
    flexi = next(h for h in body["holdings"] if h["code"] == BASE + 3)
    assert flexi["invested"] is None and "not known" in flexi["investedWhy"] and flexi["gain"] is None and flexi["gainWhy"]
    assert flexi["xirr"] is None and "date of this buy" in flexi["xirrWhy"] and flexi["xirrCode"] == "no_date"     # task #629: the buy's words
    assert flexi["returns"]["r1y"] is None and flexi["returns"]["why"] and flexi["terWhy"] and flexi["aumWhy"]
    assert flexi["current"] == 805.0 and flexi["weight"] == 100.0
    liquid = next(h for h in body["holdings"] if h["code"] == BASE + 4)
    assert liquid["current"] is None and liquid["currentWhy"] and liquid["weight"] is None and liquid["weightWhy"] and liquid["gainWhy"]
    s = body["summary"]
    assert s["funds"] == 2 and s["valued"] == 1 and s["withCost"] == 0 and s["invested"] is None and s["gain"] is None and any("could not be valued" in n for n in s["notes"])


async def test_summary_allocation_and_concentration(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1, "100", invested="10000", boughtOn=LONG_AGO)       # 15,000
    await add(c, BASE + 2, "50", invested="5000")                           # 7,000
    await add(c, BASE + 5, "100", invested="4000")                          # 6,000
    b = (await c.get(URL)).json()
    s = b["summary"]
    assert s["invested"] == 19000.0 and s["current"] == 28000.0 and s["gain"] == 9000.0 and s["gainPct"] == 47.37 and s["funds"] == 3
    assert s["xirrFunds"] == 1 and s["xirr"] is not None
    weights = {h["code"]: h["weight"] for h in b["holdings"]}
    assert weights == {BASE + 1: 53.6, BASE + 2: 25.0, BASE + 5: 21.4}
    cat = {p["label"]: p["pct"] for p in b["allocation"]["byCategory"]}
    assert cat == {"Large Cap": 78.6, "Small Cap": 21.4}
    assert b["allocation"]["byAmc"][0] == {"label": "Alpha Mutual Fund", "value": 22000.0, "pct": 78.6}
    assert b["concentration"]["top1Pct"] == 53.6 and "Alpha Bluechip" in b["concentration"]["text"] and "not investment" not in b["concentration"]["text"].lower()
    assert b["disclaimer"] == "Information only, not investment advice." and b["scoreDisclaimer"].startswith("Describes the fund's health")


# ------------------------------------------------------------------------------------------------------------------ ownership

async def test_one_member_cannot_see_change_or_delete_anothers_holdings(app):
    a = await signed_in(app, "a@example.com", plan="silver")
    b = await signed_in(app, "b2@example.com", plan="silver")
    hid = (await add(a, BASE + 1)).json()["id"]
    assert (await b.get(URL)).json()["count"] == 0
    assert (await b.put(f"{URL}/{hid}", json={"lots": [{"pf": "main", "units": "1"}]})).status_code == 404
    assert (await b.delete(f"{URL}/{hid}")).status_code == 404
    assert (await a.get(URL)).json()["holdings"][0]["units"] == 100.0
    assert (await a.delete(f"{URL}/not-a-uuid")).status_code == 404
    assert (await a.delete(f"{URL}/{hid}")).status_code == 200 and (await a.get(URL)).json()["count"] == 0


async def test_remove_all_deletes_every_holding_of_the_member_and_only_theirs(app):   # task #127
    a = await signed_in(app, "all-a@example.com", plan="silver")
    b = await signed_in(app, "all-b@example.com", plan="silver")
    for code in (BASE + 1, BASE + 2): await add(a, code)
    await add(b, BASE + 1)
    r = await a.delete(URL)
    assert r.status_code == 200 and r.json() == {"status": "deleted", "removed": 2}
    assert (await a.get(URL)).json()["count"] == 0
    assert (await b.get(URL)).json()["count"] == 1                                  # another member's funds are untouched
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_holding_lots l JOIN mf_holdings h ON h.id = l.holding_id") == 1   # only b's purchases are left
    r = await a.delete(URL)
    assert r.status_code == 200 and r.json()["removed"] == 0                        # an empty list is not an error


async def test_remove_all_needs_a_member(app, anon):   # noqa: F811
    assert (await anon.delete(URL)).status_code in (401, 403)
    basic = await signed_in(app, "all-basic@example.com", plan="basic")
    assert (await basic.delete(URL)).status_code == 403


async def test_task_183_clear_portfolio_holds_the_list_for_undo_then_is_final(app):   # COMMON-RULES 10
    a = await signed_in(app, "clr-a@example.com", plan="silver")
    b = await signed_in(app, "clr-b@example.com", plan="silver")
    assert (await a.post(URL, json={"pf": "main", "code": BASE + 1, "folio": "111", "units": "10.5", "invested": "1500", "boughtOn": "2024-01-15"})).status_code == 201
    assert (await a.post(URL, json={"pf": "main", "code": BASE + 1, "folio": "111", "units": "2", "invested": "300", "boughtOn": "2025-02-01"})).status_code == 201
    assert (await a.post(URL, json={"pf": "main", "code": BASE + 5, "follow": True})).status_code == 201
    await add(b, BASE + 1)
    before = sorted(((h["code"], h["folio"], h["isin"], h["units"], h["invested"], len(h["lots"])) for h in (await a.get(URL)).json()["holdings"]), key=str)
    r = await a.post(f"{URL}/clear")
    assert r.status_code == 200 and r.json() == {"status": "cleared", "removed": 2, "undoSeconds": 10}
    assert (await a.get(URL)).json()["count"] == 0 and (await b.get(URL)).json()["count"] == 1     # another member's funds are untouched
    r = await a.post(f"{URL}/undo-clear")
    assert r.status_code == 200 and r.json()["restored"] == 2
    after = sorted(((h["code"], h["folio"], h["isin"], h["units"], h["invested"], len(h["lots"])) for h in (await a.get(URL)).json()["holdings"]), key=str)
    assert after == before                                                                    # exactly as it was: funds, ISINs, folios, purchases
    assert (await a.post(f"{URL}/undo-clear")).status_code == 410                              # one Undo only
    assert (await a.post(f"{URL}/clear")).status_code == 200
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id::text FROM users WHERE email = $1", "clr-a@example.com")
    await app.state.store.redis.delete(f"mfclear:{uid}")                                      # the window has passed
    r = await a.post(f"{URL}/undo-clear")
    assert r.status_code == 410 and "The clear is final" in r.text and (await a.get(URL)).json()["count"] == 0


async def test_task_183_clear_portfolio_needs_a_member(app, anon):   # noqa: F811
    assert (await anon.post(f"{URL}/clear")).status_code in (401, 403)
    basic = await signed_in(app, "clr-basic@example.com", plan="basic")
    assert (await basic.post(f"{URL}/clear")).status_code == 403 and (await basic.post(f"{URL}/undo-clear")).status_code == 403


async def test_deleting_the_account_deletes_the_holdings(app):
    c = await signed_in(app, "gone@example.com", plan="silver")
    await add(c, BASE + 1)
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_holdings") == 1
    r = await c.request("DELETE", "/api/me", json={"password": PW})            # the real "delete my account" route
    assert r.status_code == 200
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_holdings") == 0 and await conn.fetchval("SELECT count(*) FROM mf_holding_lots") == 0


# ------------------------------------------------------------------------------------------------------------------ writes

async def test_origin_and_csrf_are_required_for_writes(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    good = {"code": BASE + 1, "units": "1"}
    assert (await c.post(URL, json=good, headers={"Origin": "https://evil.example"})).status_code == 403
    r = await c.post(URL, json=good, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403 and r.json()["detail"]["status"] == "bad_csrf"
    c2 = new_client(app, cookies=c.cookies)           # same session, no Origin and no token at all
    assert (await c2.post(URL, json=good)).status_code == 403
    assert (await c2.post(f"{URL}/import-preview", json={"rows": []})).status_code == 403
    assert (await c2.delete(f"{URL}/{'0' * 8}-0000-0000-0000-{'0' * 12}")).status_code == 403
    assert (await c.get(URL)).json()["count"] == 0


@pytest.mark.parametrize("bad", [
    {"units": "0"}, {"pf": "main", "units": "-5"}, {"pf": "main", "units": ""}, {"pf": "main", "units": "abc"}, {"pf": "main", "units": None}, {"pf": "main", "units": "1", "invested": "-1"}, {"pf": "main", "units": "1", "invested": "x"},
    {"units": "1", "invested": "10", "avgCost": "10"}, {"pf": "main", "units": "1", "boughtOn": "2999-01-01"}, {"pf": "main", "units": "1", "boughtOn": "garbage"}, {"pf": "main", "units": "99999999999"},
    {"units": "0.00001"}, {"pf": "main", "units": "1", "invested": "99999999999999999"},
])
async def test_bad_numbers_are_refused_with_a_reason(app, bad):
    c = await signed_in(app, "s@example.com", plan="silver")
    r = await c.post(URL, json={"pf": "main", "code": BASE + 1, **bad})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "invalid_holding" and r.json()["detail"]["detail"]
    assert (await c.get(URL)).json()["count"] == 0


async def test_unknown_scheme_and_bad_codes(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    assert (await add(c, 999999)).status_code == 404
    assert (await add(c, 0)).status_code == 422 and (await c.post(URL, json={"units": "1"})).status_code == 422


async def test_decimal_precision_is_kept_and_rounded_half_up(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1, "12.34565", avgCost="10.005")
    h = (await c.get(URL)).json()["holdings"][0]
    assert h["units"] == 12.3457                                    # 4 places, half up
    assert h["invested"] == 123.52                                  # 12.3457 x 10.005 = 123.5187... -> 123.52


async def test_same_fund_and_folio_merges_as_a_new_purchase_other_folio_is_separate(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    first = (await add(c, BASE + 1, "10", invested="1000", folio="123/45", boughtOn="2022-01-01")).json()
    second = (await add(c, BASE + 1, "5", invested="600", folio=" 123 / 45 ", boughtOn="2023-01-01")).json()
    assert second["merged"] is True and second["id"] == first["id"]
    other = (await add(c, BASE + 1, "1", folio="999")).json()
    assert other["merged"] is False and other["id"] != first["id"]
    b = (await c.get(URL)).json()
    assert b["count"] == 2
    h = next(h for h in b["holdings"] if h["id"] == first["id"])
    assert h["units"] == 15.0 and h["invested"] == 1600.0 and len(h["lots"]) == 2 and h["folio"] == "123/45"
    assert h["xirr"] is not None and h["xirrKind"] == "xirr"


async def test_update_replaces_the_purchases_and_guards_the_folio(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    a = (await add(c, BASE + 1, "10", folio="A1")).json()["id"]
    b = (await add(c, BASE + 1, "10", folio="B1")).json()["id"]
    r = await c.put(f"{URL}/{a}", json={"folio": "b1", "lots": [{"pf": "main", "units": "1"}]})
    assert r.status_code == 409
    r = await c.put(f"{URL}/{a}", json={"lots": [{"pf": "main", "units": "4", "invested": "400", "boughtOn": "2020-05-05"}, {"pf": "main", "units": "6", "avgCost": "100"}]})
    assert r.status_code == 200
    h = next(h for h in (await c.get(URL)).json()["holdings"] if h["id"] == a)
    assert h["units"] == 10.0 and h["invested"] == 1000.0 and [l["boughtOn"] for l in h["lots"]] == ["2020-05-05", None]
    assert (await c.put(f"{URL}/{a}", json={"lots": [{"pf": "main", "units": "-1"}]})).status_code == 422
    assert next(h for h in (await c.get(URL)).json()["holdings"] if h["id"] == a)["units"] == 10.0          # a refused update changes nothing
    # task #235: every buy and sale removed leaves the fund followed, with no units (the page's "remove the last buy"); it is not refused
    assert (await c.put(f"{URL}/{a}", json={"lots": []})).status_code == 200
    assert next(h for h in (await c.get(URL)).json()["holdings"] if h["id"] == a)["units"] is None
    assert b


async def test_the_plan_limit_on_funds(app, monkeypatch):
    monkeypatch.setitem(mfp.LIMITS["silver"], "mf_holdings", 2)
    c = await signed_in(app, "s@example.com", plan="silver")
    assert (await add(c, BASE + 1)).status_code == 201 and (await add(c, BASE + 2)).status_code == 201
    r = await add(c, BASE + 3)
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_limit"
    assert (await add(c, BASE + 1, "1")).status_code == 201                    # another purchase of a fund already held is not a new fund
    assert (await c.get(URL)).json()["limit"] == 2


async def test_write_rate_limit(app, monkeypatch):
    # The limiter counts in fixed 10-minute windows (now // 600). On a slow runner the 121 writes could straddle a window boundary, the counter
    # restarted and the 121st write was allowed (201 instead of 429). The limiter's clock is held still for the test, so all 121 writes fall
    # in one window and the 121st is always refused.
    import types
    from finlit import security
    t0 = float(int(security.time.time()) // 600 * 600 + 1)
    monkeypatch.setattr(security, "time", types.SimpleNamespace(time=lambda: t0))
    c = await signed_in(app, "s@example.com", plan="silver")
    codes = []
    for i in range(121):
        codes.append((await add(c, BASE + 1, "1")).status_code)
        if codes[-1] == 429:
            break
    assert codes[-1] == 429 and codes.count(201) == 120


# ------------------------------------------------------------------------------------------------------------------ import

def preview(c, rows):
    return c.post(f"{URL}/import-preview", json={"rows": rows})


def by_status(body):
    out = {}
    for r in body["rows"]:
        out.setdefault(r["status"], []).append(r)
    return out


async def test_preview_classifies_every_row_and_stores_nothing(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    rows = [
        {"row": 2, "name": "Alpha Bluechip Fund - Direct Plan - Growth", "isin": "INF000A01011", "folio": "111", "units": "1,000.500", "invested": "1,20,000.00", "date": "15-03-2021"},   # matched by ISIN
        {"row": 3, "name": "Beta Flexi Cap Fund - Direct Plan - Growth", "amfi": str(BASE + 3), "units": "50", "avgCost": "70"},                                                       # matched by AMFI code
        {"row": 4, "name": "Delta Small Cap Fund", "units": "10"},                                                                                                                         # only one scheme of that fund: matched by name
        {"row": 5, "name": "Alpha Bluechip Fund", "units": "10"},                                                                                                                          # direct or regular? choose
        {"row": 6, "name": "Zzz Imaginary Fund", "units": "10"},                                                                                                                           # not found
        {"row": 7, "name": "Reliance Industries Ltd", "isin": "INE002A01018", "units": "10"},                                                                                              # a share
        {"row": 8, "name": "Alpha Bluechip Fund - Direct Plan - Growth", "isin": "INF000A01011", "units": "0"},                                                                           # nothing held
        {"row": 9, "name": "Alpha Bluechip Fund - Direct Plan - Growth", "isin": "INF000A01011", "units": "-5"},                                                                          # a sale line
        {"row": 10, "name": "Alpha Bluechip Fund - Direct Plan - Growth", "isin": "INF000A01011", "folio": "111", "units": "1000.5", "invested": "120000", "date": "2021-03-15"},      # the same line again
        {"row": 11, "name": "Beta Flexi Cap Fund", "units": ""},                                                                                                                          # units missing
    ]
    r = await preview(c, rows)
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    body = r.json()
    st = by_status(body)
    assert body["counts"] == {"matched": 3, "choose": 1, "not_found": 1, "ignored": 2, "invalid": 2, "duplicate": 1} and body["total"] == 10
    first = body["rows"][0]
    assert first["status"] == "matched" and first["via"] == "isin" and first["fund"]["code"] == BASE + 1 and first["units"] == 1000.5 and first["invested"] == 120000.0
    assert first["boughtOn"] == "2021-03-15" and first["folio"] == "111" and first["existing"] is False
    assert body["rows"][1]["via"] == "amfi" and body["rows"][1]["invested"] == 3500.0
    assert body["rows"][2]["via"] == "name" and body["rows"][2]["fund"]["code"] == BASE + 5
    ch = st["choose"][0]
    assert {s["code"] for s in ch["candidates"]} == {BASE + 1, BASE + 2} and ch["fund"] is None and ch["reason"]
    assert st["not_found"][0]["fund"] is None and st["not_found"][0]["candidates"] == [] and st["not_found"][0]["reason"]
    assert [x["reason"] for x in st["ignored"]][0].startswith("A company share") and "Zero units" in st["ignored"][1]["reason"]
    assert any("redemption" in x["reason"] for x in st["invalid"]) and any("missing" in x["reason"] for x in st["invalid"])
    assert st["duplicate"][0]["row"] == 10 and "row 2" in st["duplicate"][0]["reason"]
    assert body["capacity"] == {"limit": 30, "used": 0, "room": 30}
    assert (await c.get(URL)).json()["count"] == 0                                   # a preview stores nothing


async def test_preview_marks_funds_already_held(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1, "10", folio="111")
    body = (await preview(c, [{"row": 1, "isin": "INF000A01011", "folio": "111", "units": "5"}, {"row": 2, "isin": "INF000A01011", "folio": "222", "units": "5"}])).json()
    assert [r["existing"] for r in body["rows"]] == [True, False] and body["capacity"]["used"] == 1


async def test_cams_style_statement_rows(app):
    """What a CAMS / KFintech consolidated holdings export looks like once the browser has mapped its columns (the sample is typical, not a real file)."""
    c = await signed_in(app, "s@example.com", plan="silver")
    rows = [
        {"row": 12, "folio": "1234567890 / 12", "name": "Alpha Bluechip Fund - Direct Plan - Growth (Erstwhile Old Bluechip Fund)", "isin": "INF000A01011", "units": "2,345.678", "nav": "150.0000", "invested": "2,50,000.00", "current": "3,51,851.70"},
        {"row": 13, "folio": "NA", "name": "Delta Small Cap Fund - Direct Growth", "units": "10.000", "invested": "₹ 500"},
        {"row": 14, "folio": "", "name": "Total", "units": ""},
    ]
    body = (await preview(c, rows)).json()
    assert [r["status"] for r in body["rows"]] == ["matched", "matched", "invalid"]
    assert body["rows"][0]["folio"] == "1234567890/12" and body["rows"][0]["units"] == 2345.678 and body["rows"][1]["folio"] == "" and body["rows"][1]["invested"] == 500.0


async def test_preview_limits(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    assert (await preview(c, [{"pf": "main", "units": "1"}] * 2001)).status_code == 422
    assert (await preview(c, [{"name": "x" * 301, "units": "1"}])).status_code == 422
    assert (await preview(c, [])).json()["total"] == 0
    big = await preview(c, [{"row": i, "name": "Alpha Bluechip Fund - Direct Plan - Growth", "units": "1", "folio": str(i)} for i in range(2000)])
    assert big.status_code == 200 and big.json()["counts"]["matched"] == 2000                      # 2,000 rows are above the 64 KB default and within the import allowance
    row = b'{"units": "1", "name": "' + b"x" * 250 + b'"},'
    over = await c.post(f"{URL}/import-preview", content=b'{"rows": [' + row * 9000 + b'{}]}', headers={"Content-Type": "application/json"})
    assert over.status_code == 413
    assert (await c.post(URL, content=b'{"code": 1, "units": "' + b"1" * 70000 + b'"}', headers={"Content-Type": "application/json"})).status_code == 413    # other routes keep 64 KB


async def test_commit_stores_only_what_was_confirmed(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    items = [{"code": BASE + 1, "folio": "111", "units": 100.5, "invested": 12000.0, "boughtOn": "2021-03-15"},
             {"code": BASE + 1, "folio": "111", "units": 20, "invested": 2500.0, "boughtOn": "2022-03-15"},
             {"code": BASE + 1, "folio": "111", "units": 20, "invested": 2500.0, "boughtOn": "2022-03-15"},          # the same line twice: once
             {"code": BASE + 5, "folio": "", "units": 10, "invested": None, "boughtOn": None}]
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": items})
    # task #493 (A3): the answer says what changed, every time: funds by name, and lines added and removed
    assert r.status_code == 201 and r.json() == {"status": "saved", "pf": "main", "added": 2, "replaced": 0, "skipped": 0, "moved": 0, "duplicates": 1,
                                                 "linesAdded": 3, "linesRemoved": 0, "funds": {"added": ["Alpha Bluechip Fund - Direct Plan - Growth", "Delta Small Cap Fund - Direct Plan - Growth"], "replaced": [], "skipped": [], "moved": []}}
    b = (await c.get(URL)).json()
    assert b["count"] == 2
    h = next(h for h in b["holdings"] if h["code"] == BASE + 1)
    assert h["units"] == 120.5 and h["invested"] == 14500.0 and len(h["lots"]) == 2 and h["folio"] == "111"
    d = next(h for h in b["holdings"] if h["code"] == BASE + 5)
    assert d["invested"] is None and d["gain"] is None and d["current"] == 600.0            # no cost given stays unknown


async def test_commit_refuses_rows_without_a_real_scheme_or_with_bad_numbers(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [{"code": BASE + 1, "units": 1}, {"code": 4242424, "units": 1}]})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "unknown_scheme"
    assert (await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [{"pf": "main", "units": 1}]})).status_code == 422                       # no scheme chosen: never imported
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [{"code": BASE + 1, "units": 1}, {"code": BASE + 1, "folio": "2", "units": -3}]})
    assert r.status_code == 422 and "Line 2" in r.json()["detail"]["detail"]
    assert (await c.post(f"{URL}/import-commit", json={"pf": "main", "items": []})).status_code == 422
    assert (await c.get(URL)).json()["count"] == 0                                                                           # all or nothing


async def test_commit_skips_or_replaces_funds_already_held(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1, "10", invested="100", folio="111")
    item = {"code": BASE + 1, "folio": "111", "units": 99, "invested": 9900.0}
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [item, {"code": BASE + 2, "units": 1}]})
    assert r.json() == {"status": "saved", "pf": "main", "added": 1, "replaced": 0, "skipped": 1, "moved": 0, "duplicates": 0, "linesAdded": 1, "linesRemoved": 0,
                        "funds": {"added": ["Alpha Bluechip Fund - Regular Plan - Growth"], "replaced": [], "skipped": ["Alpha Bluechip Fund - Direct Plan - Growth"], "moved": []}}
    assert next(h for h in (await c.get(URL)).json()["holdings"] if h["code"] == BASE + 1)["units"] == 10.0              # untouched: a re-import never double counts
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [item], "existing": "replace"})
    assert r.json()["replaced"] == 1 and r.json()["linesRemoved"] == 1 and r.json()["funds"]["replaced"] == ["Alpha Bluechip Fund - Direct Plan - Growth"]
    assert next(h for h in (await c.get(URL)).json()["holdings"] if h["code"] == BASE + 1)["units"] == 99.0


async def test_commit_respects_the_plan_limit_all_or_nothing(app, monkeypatch):
    monkeypatch.setitem(mfp.LIMITS["silver"], "mf_holdings", 2)
    c = await signed_in(app, "s@example.com", plan="silver")
    await add(c, BASE + 1)
    r = await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [{"code": BASE + 2, "units": 1}, {"code": BASE + 3, "units": 1}]})
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_limit" and "adds 2" in r.json()["detail"]["detail"]
    assert (await c.get(URL)).json()["count"] == 1


async def test_import_rate_limit(app):
    c = await signed_in(app, "s@example.com", plan="silver")
    codes = [(await preview(c, [])).status_code for _ in range(31)]
    assert codes[-1] == 429 and codes.count(200) == 30


# ------------------------------------------------------------------------------------------------------------------ a fund that is only followed

async def test_a_fund_can_be_added_with_no_units_and_is_followed_with_its_score_and_returns(app):
    gold = await signed_in(app, "follow@example.com", plan="gold")
    r = await gold.post(URL, json={"pf": "main", "code": BASE + 1, "follow": True})
    assert r.status_code == 201 and r.json()["merged"] is False
    assert (await gold.post(URL, json={"pf": "main", "code": BASE + 1, "follow": True})).json()["merged"] is True               # the same fund again: nothing is added
    assert (await gold.post(URL, json={"pf": "main", "code": BASE + 5, "follow": True})).status_code == 201
    body = (await gold.get(URL)).json()
    assert body["count"] == 2 and body["summary"]["valued"] == 0 and body["summary"]["notes"] == []
    h = next(x for x in body["holdings"] if x["code"] == BASE + 1)
    assert h["followed"] is True and h["current"] is None and h["units"] is None and "No units were added" in h["currentWhy"]
    assert h["score"]["final"] == 83.0 and h["score"]["parts"]["quality"] == 77.0 and h["returns"]["r1y"] == 12.5 and h["categoryLabel"]
    assert body["summary"]["score"]["value"] == 67.5            # (83.0 + 52.0) / 2: every followed fund counts the same
    assert (await gold.post(URL, json={"pf": "main", "code": BASE + 2, "units": "10"})).status_code == 201     # a fund with units still works as before
    mixed = (await gold.get(URL)).json()
    assert mixed["summary"]["valued"] == 1 and next(x for x in mixed["holdings"] if x["code"] == BASE + 2)["current"] == 1400.0


async def test_task_183_each_holding_is_stored_and_read_by_its_isin(app):   # COMMON-RULES 9: added, imported or followed, a holding keeps the scheme's ISIN
    c = await signed_in(app, "isin183@example.com", plan="silver")
    assert (await c.post(URL, json={"pf": "main", "code": BASE + 1, "follow": True})).status_code == 201
    assert (await c.post(f"{URL}/import-commit", json={"pf": "main", "items": [{"code": BASE + 5, "folio": "", "units": 10, "invested": None, "boughtOn": None}]})).status_code == 201
    async with app.state.store.pool.acquire() as conn:
        stored = {r["code"]: r["isin"] for r in await conn.fetch("SELECT code, isin FROM mf_holdings WHERE code = ANY($1::int[])", [BASE + 1, BASE + 5])}
    assert stored == {BASE + 1: "INF000A01011", BASE + 5: "INF000D01013"}
    rows = {h["code"]: h for h in (await c.get(URL)).json()["holdings"]}
    assert rows[BASE + 1]["isin"] == "INF000A01011" and rows[BASE + 1]["isinWhy"] is None and rows[BASE + 5]["isin"] == "INF000D01013"


async def test_a_missing_units_figure_is_still_refused_unless_following_was_asked_for(app):
    c = await signed_in(app, "nofollow@example.com", plan="silver")
    assert (await c.post(URL, json={"pf": "main", "code": BASE + 1})).status_code == 422
    assert (await c.post(URL, json={"pf": "main", "code": BASE + 1, "follow": True, "units": "5"})).status_code == 201     # with units it is an ordinary purchase
    assert (await c.get(URL)).json()["holdings"][0].get("followed") is not True


# ------------------------------------------------------------------------------------------------------------------ diversification

async def test_diversification_is_silver_words_only_and_names_funds_without_holdings(app):
    basic = await signed_in(app, "b@example.com")
    assert (await basic.get(URL + "/diversification")).status_code == 403
    silver = await signed_in(app, "s@example.com", plan="silver")
    empty = await silver.get(URL + "/diversification")
    assert empty.status_code == 200 and empty.json()["count"] == 0 and empty.json()["why"]
    assert (await add(silver, BASE + 1, "100")).status_code == 201
    assert (await add(silver, BASE + 5, "50")).status_code == 201
    r = await silver.get(URL + "/diversification")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    body = r.json()
    assert body["count"] == 2 and body["basis"] == "value"
    assert body["overall"] in ("Widely spread", "Spread", "Partly spread", "Concentrated")
    assert all("level" not in x for x in body["readings"].values()), "the bands must stay on the server"
    assert {f["code"] for f in body["funds"]} == {BASE + 1, BASE + 5} and all(f["why"] for f in body["funds"])
    assert all("assetSplit" in f for f in body["funds"])                     # task #183: each fund's own split, for "What your money is in"
    assert {"lookThrough", "sectorMacro", "perFund"} <= set(body) and body["coverage"]["notMatched"] == 0
    assert body["coverage"]["missing"] == sorted([BASE + 1, BASE + 5])


async def test_diversification_trend_is_gold_and_has_no_cutoffs(app):
    silver = await signed_in(app, "s@example.com", plan="silver")
    gold = await signed_in(app, "g@example.com", plan="gold")
    for c in (silver, gold):
        assert (await add(c, BASE + 1, "100")).status_code == 201
    s = (await silver.get(URL + "/diversification")).json()
    assert s["trendLocked"] is True and "trend" not in s
    g = (await gold.get(URL + "/diversification")).json()
    assert "trendLocked" not in g and set(g["trend"]) == {"all", "perFund", "sharedWeakSpots"}
    assert "gap" not in g["trend"]["all"] and g["trend"]["all"]["rated"] == 0


async def test_task_493_a_followed_fund_is_left_out_and_plans_of_one_scheme_are_one_row(app):
    """C3: a fund with no units is not weighted (it read "basis":"equal" with every fund weighted the same); the answer names it. C4: the Direct and
    Regular plans of Alpha Bluechip (one family) are one row "Alpha Bluechip (2 holdings)", counted once."""
    silver = await signed_in(app, "c493@example.com", plan="silver")
    assert (await add(silver, BASE + 1, "100")).status_code == 201             # Alpha Bluechip Direct Growth, NAV 150 -> 15,000
    assert (await add(silver, BASE + 2, "50")).status_code == 201              # Alpha Bluechip Regular Growth, NAV 140 -> 7,000
    assert (await add(silver, BASE + 5, "50")).status_code == 201              # Delta Small Cap, NAV 60 -> 3,000
    assert (await silver.post(URL, json={"code": BASE + 3, "follow": True})).status_code == 201   # Beta Flexi Cap: followed, no units
    body = (await silver.get(URL + "/diversification")).json()
    assert body["basis"] == "value" and body["basisWhy"] is None
    assert body["leftOut"] == {"count": 1, "names": ["Beta Flexi Cap"], "codes": [BASE + 3]}
    assert body["count"] == 2 and body["holdings"] == 3 and body["coverage"]["funds"] == 2
    by = {f["code"]: f for f in body["funds"]}
    assert set(by) == {BASE + 1, BASE + 5}
    alpha = by[BASE + 1]
    assert alpha["label"] == "Alpha Bluechip (2 holdings)" and sorted(alpha["codes"]) == [BASE + 1, BASE + 2] and alpha["holdingCount"] == 2
    assert sorted(alpha["plans"]) == ["Direct · Growth", "Regular · Growth"]
    assert alpha["weight"] == round(22000 / 25000 * 100, 1) and by[BASE + 5]["weight"] == round(3000 / 25000 * 100, 1)
    # the list itself still shows every holding as its own row (C2), and the score says how many funds it leaves out
    lst = (await silver.get(URL)).json()
    assert lst["count"] == 4 and lst["summary"]["score"]["leftOut"] == 1
    # no fund with units: equal weights over every fund, and the answer says so
    other = await signed_in(app, "c493b@example.com", plan="silver")
    for c in (BASE + 1, BASE + 5):
        assert (await other.post(URL, json={"code": c, "follow": True})).status_code == 201
    eq = (await other.get(URL + "/diversification")).json()
    assert eq["basis"] == "equal" and eq["basisWhy"] == "No fund has units yet, so each fund counts the same." and eq["leftOut"]["count"] == 0 and eq["count"] == 2


async def test_task_493_risk_leaves_out_a_followed_fund_and_names_plans_apart(app):
    await _risk_data(app)
    silver = await signed_in(app, "r493@example.com", plan="silver")
    assert (await add(silver, BASE + 1, "100")).status_code == 201
    assert (await add(silver, BASE + 2, "50")).status_code == 201
    assert (await add(silver, BASE + 5, "50")).status_code == 201
    assert (await silver.post(URL, json={"code": BASE + 3, "follow": True})).status_code == 201
    body = (await silver.get(URL + "/risk")).json()
    assert body["basis"] == "value" and body["leftOut"] == {"count": 1, "names": ["Beta Flexi Cap"], "codes": [BASE + 3]}
    by = {f["code"]: f for f in body["funds"]}
    assert set(by) == {BASE + 1, BASE + 2, BASE + 5} and body["count"] == 3
    assert by[BASE + 1]["short"] == "Alpha Bluechip · Direct · Growth" and by[BASE + 2]["short"] == "Alpha Bluechip · Regular · Growth"
    assert by[BASE + 5]["short"] == "Delta Small Cap"


# ------------------------------------------------------------------------------------------------------------------ risk figures

def _trading_days(n):
    out, d = [], TODAY - timedelta(days=1)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


async def _risk_data(app, with_bench=True):
    import json
    import time
    from finlit import mf
    days = _trading_days(800)
    bench = [100.0]
    for i in range(1, len(days)):
        bench.append(bench[-1] * (1 + (0.01 if i % 3 else -0.012)))
    navs = {BASE + 1: [b * 1.5 for b in bench], BASE + 5: [100.0]}
    for i in range(1, len(days)):                           # the small-cap fund moves twice the index
        navs[BASE + 5].append(navs[BASE + 5][-1] * (1 + 2 * (bench[i] / bench[i - 1] - 1)))
    async with app.state.store.pool.acquire() as conn:
        for code, v in navs.items():
            await conn.execute("INSERT INTO mf_history (code, n, d0, d1, blob, complete) VALUES ($1,$2,$3,$4,$5,true) ON CONFLICT (code) DO UPDATE SET blob = EXCLUDED.blob, d0 = EXCLUDED.d0, d1 = EXCLUDED.d1, n = EXCLUDED.n",
                               code, len(days), days[0], days[-1], mf.pack_series([d.toordinal() for d in days], v))
    if with_bench:
        rows = [{"quote_date": d.isoformat(), "close_price": c} for d, c in zip(days, bench)]
        await app.state.store.redis.set("idx:px:NIF500", json.dumps({"t": time.time(), "v": {"rows": rows}}))
    else:
        await app.state.store.redis.delete("idx:px:NIF500")


async def test_risk_figures_are_silver_and_come_from_the_navs_against_the_nifty_500(app):
    await _risk_data(app)
    basic = await signed_in(app, "b@example.com")
    assert (await basic.get(URL + "/risk")).status_code == 403
    silver = await signed_in(app, "s@example.com", plan="silver")
    assert (await silver.get(URL + "/risk")).json()["count"] == 0
    assert (await add(silver, BASE + 1, "100")).status_code == 201
    assert (await add(silver, BASE + 5, "50")).status_code == 201
    r = await silver.get(URL + "/risk")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    body = r.json()
    by = {f["code"]: f for f in body["funds"]}
    assert by[BASE + 1]["beta"] == 1.0 and by[BASE + 1]["fallsTaken"] == 100
    assert by[BASE + 5]["beta"] == 2.0 and by[BASE + 5]["fallsTaken"] == 200 and by[BASE + 5]["short"] == "Delta Small Cap"
    assert by[BASE + 5]["swing"] > by[BASE + 1]["swing"] and by[BASE + 5]["worstFall"] < 0
    assert body["bench"]["name"] == "NIFTY 500" and body["bench"]["swing"] == by[BASE + 1]["swing"]
    lvl = body["list"]["level"]
    assert lvl["word"] == "A little higher" and lvl["because"] == "because of Delta Small Cap (small cap)" and lvl["riskier"] == ["Delta Small Cap"]
    assert body["basis"] == "value"
    assert all("cut" not in k and "band" not in k for k in lvl), "the cut-offs stay on the server"


async def test_task_183_each_fund_against_its_own_category_benchmark(app):   # pack 02 "Benchmark for each SEBI category", COMMON-RULES 8
    import json
    import time
    await _risk_data(app)
    raw = json.loads(await app.state.store.redis.get("idx:px:NIF500"))
    for code in ("NIF100", "NIFSMA250"):                     # the large-cap and small-cap indices move as the test index does
        await app.state.store.redis.set(f"idx:px:{code}", json.dumps({"t": time.time(), "v": raw["v"]}))
    silver = await signed_in(app, "own183@example.com", plan="silver")
    assert (await add(silver, BASE + 1, "100")).status_code == 201       # Alpha Bluechip: large cap, NAV 150 -> worth 15,000
    assert (await add(silver, BASE + 5, "50")).status_code == 201        # Delta Small Cap: twice its index, NAV 60 -> worth 3,000
    body = (await silver.get(URL + "/risk")).json()
    by = {f["code"]: f for f in body["funds"]}
    a, d = by[BASE + 1], by[BASE + 5]
    assert (a["benchmark"], a["betaOwn"], a["explained"], a["band"]["key"], a["type"]) == ("Nifty 100", 1.0, 100, "similar", "Large cap")
    # twice the index each day compounds to a little over twice it each week (Friday to Friday): about 2.03, explained almost fully
    assert (d["benchmark"], d["band"]["key"], d["type"]) == ("Nifty Smallcap 250", "very_high", "Small cap") and d["betaOwn"] == pytest.approx(2.0, abs=0.05) and d["explained"] >= 99
    assert d["upPer100"] == pytest.approx(200, abs=8) and d["standIn"] is False and d["compared"] is True
    assert d["downPer100"] is None                                       # the test index rose every week of the past year: no down weeks to read
    assert (a["listShare"], d["listShare"]) == (83.3, 16.7)
    own = body["own"]["list"]
    assert own["betaOwn"] == pytest.approx((15000 * 1.0 + 3000 * d["betaOwn"]) / 18000, abs=0.006) and own["betaExLiquid"] == own["betaOwn"] and own["liquidShare"] == 0.0
    assert own["beta500"] == pytest.approx(own["betaOwn"], abs=0.02)        # both funds follow the same index here
    assert own["fall10"]["own"] == pytest.approx(-10 * own["betaOwn"], abs=0.06) and own["worst10"]["list"] == pytest.approx(own["betaOwn"] * own["worst10"]["nifty500"], abs=0.1)
    assert a["riskShare"] + d["riskShare"] == pytest.approx(100, abs=0.11)
    assert body["own"]["to"] <= body["bench"]["to"]                       # the past year of weekly closes ends at the last whole week


async def test_risk_says_why_when_the_nifty_500_history_is_missing(app, monkeypatch):
    await _risk_data(app, with_bench=False)
    from finlit import indices

    async def none(*a, **k):
        return None
    monkeypatch.setattr(indices, "_fetch_levels", none)
    silver = await signed_in(app, "s@example.com", plan="silver")
    assert (await add(silver, BASE + 1, "100")).status_code == 201
    r = await silver.get(URL + "/risk")
    assert r.status_code == 503 and "NIFTY 500" in r.json()["detail"]["detail"]


async def test_task_183_sizes_follow_the_rupee_rule(app):   # task #262 (finlit/sizes.py): large above ₹75,000 Cr, mid ₹25,000-75,000 (both edges Mid), small ₹10,000-<25,000, micro below
    from finlit.mfportfolio.api import size_ranks
    rows = [("ZZLARGE", "INE0ZZ101011", 75000.01), ("ZZEDGE", "INE0ZZ201011", 75000.0), ("ZZMID", "INE0ZZ301011", 25000.0), ("ZZSMALL", "INE0ZZ401011", 10000.0),
            ("ZZMICRO", "INE0ZZ501011", 9999.0)]
    async with app.state.store.pool.acquire() as conn:
        for sym, isin, mc in rows:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", sym)
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap", sym, mc)
            await conn.execute("INSERT INTO disclosure_isin (isin, symbol) VALUES ($1, $2) ON CONFLICT (isin) DO UPDATE SET symbol = EXCLUDED.symbol", isin, sym)
        got = await size_ranks(conn, [r[1] for r in rows] + ["INE0ZZ999999"])
    assert got == {"INE0ZZ101011": "Large", "INE0ZZ201011": "Mid", "INE0ZZ301011": "Mid", "INE0ZZ401011": "Small", "INE0ZZ501011": "Micro"}
