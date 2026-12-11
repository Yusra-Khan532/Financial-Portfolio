"""Phase 2 pack 05: the three accounting checks (Piotroski F, Beneish M, Altman Z), GET /api/stocks/{symbol}/checks, the screener fields
piotroski_f / beneish_m / altman_z and the p2_checks switch. Statements are real (tests/fixtures/p2_checks: the yearly tables of six companies)."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from finlit import acc_checks as ac
from finlit import p2a_flags
from finlit.screener import compute as compute_mod
from finlit.screener.catalog import BY_KEY, CATALOG, P2_CHECK_KEYS
from test_auth import ORIGIN, app, login, new_client, signed_in, signup  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, make_settings, store  # noqa: F401

FIX = Path(__file__).parent / "fixtures" / "p2_checks"
TCS_PREVIEW_MCAP = 969430.0      # the preview's market value for TCS (p2data), which gives its Z of 11.86


def load(sym):
    return json.loads((FIX / f"{sym}.json").read_text())


def checks_of(sym, mv=None, date=None):
    d = load(sym)
    return ac.compute_checks(d["financials"], lender=ac.is_finance(d["summary"]), market_value=mv if mv is not None else d["summary"]["quote"]["marketCapCr"],
                             price_date=date, basis="consolidated")


@pytest.fixture(autouse=True)
def _fresh_switch():
    p2a_flags.reset()
    yield
    p2a_flags.reset()


# ------------------------------------------------------------------------------------------------ the formulas
def test_tcs_matches_the_preview():
    c = checks_of("TCS", TCS_PREVIEW_MCAP, "2026-12-07")
    assert (c["fy"], c["vs"], c["not_used"]) == ("FY26", "FY25", [])
    assert c["f"]["score"] == 6 and c["f"]["points"] == [1, 1, 0, 1, 1, 0, 1, 1, 0]
    assert c["f"]["standins"] == ["operating margin for gross margin"]
    assert c["m"]["score"] == -2.36 and c["m"]["standins"] == ["operating margin for gross margin", "overheads held at 1.00"]
    p = c["m"]["parts"]
    assert set(p) == {"dsri", "gmi", "aqi", "sgi", "depi", "sgai", "lvgi", "tata"} and p["sgai"] == 1.0
    assert (round(p["dsri"], 2), round(p["gmi"], 2), round(p["sgi"], 2), round(p["tata"], 2)) == (1.10, 0.97, 1.05, -0.02)
    assert c["z"]["score"] == 11.86 and c["z"]["price_date"] == "2026-12-07"
    z = c["z"]["parts"]
    assert (round(z["wc_ta"], 2), round(z["re_ta"], 2), round(z["s_ta"], 2)) == (0.41, 0.59, 1.46)
    # the score is the published formula over its parts
    assert round(-4.84 + sum(ac.M_WEIGHTS[k] * v for k, v in p.items()), 2) == pytest.approx(-2.36, abs=0.01)
    assert round(sum(ac.Z_WEIGHTS[k] * v for k, v in z.items()), 2) == pytest.approx(11.86, abs=0.01)


def test_z_uses_the_latest_finished_close():
    d = load("TCS")
    shares = d["summary"]["quote"]["marketCapCr"] / d["summary"]["quote"]["price"]
    ist = ac.IST
    # in the evening of 7 Dec the 7 Dec close counts; on the morning of 8 Dec (market open, today's bar not finished) it is still the 7 Dec close
    for now in (datetime(2026, 12, 7, 16, 0, tzinfo=ist), datetime(2026, 12, 8, 10, 0, tzinfo=ist)):
        mv, day = ac.close_value(d["summary"]["quote"], d["price"]["daily"]["t"], d["price"]["daily"]["c"], now)
        assert day == "2026-12-07" and mv == pytest.approx(2664.6 * shares)
    sections = {"summary": d["summary"], "financials": d["financials"], "price": d["price"]}
    c = ac.from_sections(sections, now=datetime(2026, 12, 8, 10, 0, tzinfo=ist))
    assert c["z"]["price_date"] == "2026-12-07" and c["z"]["score"] == pytest.approx(11.81, abs=0.01)
    assert c["f"]["score"] == 6 and c["m"]["score"] == -2.36          # F and M do not move with the price
    # no closes stored: the quote's own market value, dated by the quote
    mv, day = ac.close_value(d["summary"]["quote"], [], [], datetime(2026, 12, 10, 18, 0, tzinfo=ist))
    assert mv == d["summary"]["quote"]["marketCapCr"] and day == "2026-12-10"


def test_a_bank_gets_f_only():
    c = checks_of("HDFCBANK")
    assert c["not_used"] == ["m", "z"] and c["m"] is None and c["z"] is None
    assert isinstance(c["f"]["score"], int) and 0 <= c["f"]["score"] <= 9 and len(c["f"]["points"]) == 9
    assert c["f"]["not_reported"] == [5] and c["f"]["points"][5] == 0          # a bank reports no current assets: the current-ratio question scores no point
    assert ac.screener_fields({"summary": load("HDFCBANK")["summary"], "financials": load("HDFCBANK")["financials"]}) == {
        "piotroski_f": float(c["f"]["score"]), "beneish_m": None, "altman_z": None}


def test_finance_companies_beyond_the_lender_flag():
    d = load("BAJFINANCE")
    assert ac.is_finance(d["summary"])
    assert ac.is_finance({"profile": {"macroSector": "Financial Services"}, "dataQuality": {"isBank": False}})      # an insurer, an exchange
    assert not ac.is_finance({"profile": {"macroSector": "Information Technology"}, "dataQuality": {"isBank": False}})
    assert ac.is_finance({"profile": {}, "dataQuality": {"isBank": True}})
    c = checks_of("BAJFINANCE")
    assert c["not_used"] == ["m", "z"] and c["f"]["score"] is not None


def test_a_loss_company_with_a_share_issue():
    c = checks_of("ATHERENERG")
    pts = c["f"]["points"]
    assert pts[0] == 0          # a loss: "Made a profit" is not met
    assert pts[6] == 0          # shares were issued
    assert c["f"]["score"] == sum(pts) == 6
    assert c["m"]["score"] == -2.22 and c["z"]["score"] is not None


def test_missing_lines_are_named_never_zero():
    c = checks_of("MEESHO")                  # listed this year: FY25 share count and current assets are not reported
    assert c["f"]["score"] is None and c["f"]["points"] is None and c["f"]["missing"]
    assert any(x.startswith("Share count") for x in c["f"]["missing"])
    assert c["m"]["score"] is None and c["m"]["missing"]
    for part in (c["f"], c["m"]):
        assert part["score"] != 0
    # one statement line gone: the score is None and the line is named with its year
    d = load("TCS")
    del d["financials"]["yearly"]["bs"]["rows"]["receivables"]
    c = ac.compute_checks(d["financials"], lender=False, market_value=TCS_PREVIEW_MCAP, price_date=None, basis="consolidated")
    assert c["m"]["score"] is None and c["m"]["missing"] == ["Receivables FY26", "Receivables FY25"]
    assert c["f"]["score"] == 6 and c["z"]["score"] == 11.86      # the other two do not need receivables
    # no market value: Z names it
    c = ac.compute_checks(load("TCS")["financials"], lender=False, market_value=None, price_date=None, basis="consolidated")
    assert c["z"]["score"] is None and c["z"]["missing"] == ["Market value"]
    # no statements at all
    c = ac.compute_checks({}, lender=False, market_value=None, price_date=None, basis="consolidated")
    assert c["fy"] is None and c["f"]["score"] is None and c["f"]["missing"] == ["Yearly statements"]


def test_a_zero_line_gives_no_score():
    d = load("TCS")
    rows, per = d["financials"]["yearly"]["bs"]["rows"], d["financials"]["yearly"]["bs"]["periods"]
    rows["receivables"][per.index("FY25")] = 0.0
    c = ac.compute_checks(d["financials"], lender=False, market_value=TCS_PREVIEW_MCAP, price_date=None, basis="consolidated")
    assert c["m"]["score"] is None and c["m"]["missing"]


# ------------------------------------------------------------------------------------------------ the screener fields
def test_the_fields_are_stored_with_the_other_figures(reliance_sections):
    m = compute_mod.compute(reliance_sections)
    assert {"piotroski_f", "beneish_m", "altman_z"} <= set(m)
    assert 0 <= m["piotroski_f"] <= 9 and float(m["piotroski_f"]).is_integer()
    assert set(P2_CHECK_KEYS) <= set(BY_KEY) and not set(P2_CHECK_KEYS) & {x.key for x in CATALOG}    # outside the catalogue: no list shows them unless switched on


def test_the_checks_change_no_other_figure(reliance_sections, monkeypatch):
    """The red-flag count, Prism's inputs and every other figure are the same with and without the checks (they never feed anything else)."""
    with_checks = compute_mod.compute(reliance_sections)

    def boom(_sections):
        raise RuntimeError("left out")
    monkeypatch.setattr(compute_mod.acc_checks, "screener_fields", boom)
    without = compute_mod.compute(reliance_sections)
    assert {k: v for k, v in with_checks.items() if k not in P2_CHECK_KEYS} == without
    assert "flag_count" not in with_checks or with_checks["flag_count"] == without["flag_count"]


# ------------------------------------------------------------------------------------------------ the switch, the endpoint, the screener
async def _admin(app, email="boss@example.com"):  # noqa: F811
    c = new_client(app)
    await signup(app, c, email)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET role = 'admin' WHERE lower(email) = $1", email)
    r = await login(c, email)
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    return c


async def _switch(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'p2_checks'", on)
    p2a_flags.reset()


async def test_migration_seeds_the_switch_on(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p2_checks'") is True


async def test_endpoint_plan_and_switch(app):  # noqa: F811
    async with new_client(app) as anon:
        r = await anon.get("/api/stocks/RELIANCE/checks")          # the showcase company: open to everyone, like the section around it
        assert r.status_code == 200, r.text
        b = r.json()
        assert set(b) >= {"fy", "vs", "basis", "f", "m", "z", "not_used"} and b["basis"] == "consolidated"
        assert b["f"]["score"] is None or 0 <= b["f"]["score"] <= 9
        assert "no-store" in r.headers["cache-control"]
        r = await anon.get("/api/stocks/TCS/checks")                # any other company: Gold and Platinum, as section 10
        assert r.status_code == 403 and r.json()["detail"]["plan"] == "gold"
        assert (await anon.get("/api/stocks/bad$sym/checks")).status_code in (400, 404)
    gold = await signed_in(app, "g5@example.com", plan="gold")
    r = await gold.get("/api/stocks/ZZNOTSTORED/checks")
    assert r.status_code == 404 and r.json()["detail"]["status"] == "not_ready"
    assert (await gold.get("/api/stocks/RELIANCE/checks")).status_code == 200
    # switched off: today's API for everyone but administrators
    await _switch(app, False)
    assert (await gold.get("/api/stocks/RELIANCE/checks")).status_code == 404
    async with new_client(app) as anon:
        assert (await anon.get("/api/stocks/RELIANCE/checks")).status_code == 404
    admin = await _admin(app)
    assert (await admin.get("/api/stocks/RELIANCE/checks")).status_code == 200
    await _switch(app, True)


async def test_screener_catalog_and_query_follow_the_switch(app):  # noqa: F811
    silver = await signed_in(app, "s5@example.com", plan="silver")
    cat = (await silver.get("/api/screener/catalog")).json()
    g = [x for x in cat["groups"] if x["id"] == "checks"]
    assert cat.get("p2Checks") is True and len(g) == 1 and g[0]["label"] == "Accounting checks" and g[0] is cat["groups"][-1]
    ms = {m["key"]: m for m in g[0]["metrics"]}
    assert list(ms) == ["piotroski_f", "beneish_m", "altman_z"] and all(m["hidden"] and m["p2"] and not m["locked"] and not m["ratioable"] for m in ms.values())
    q = await silver.post("/api/screener/query", json={"filters": {"piotroski_f": {"min": 0}}, "columns": ["market_cap", "piotroski_f", "beneish_m", "altman_z"],
                                                       "sort": {"key": "altman_z", "dir": "desc"}})
    assert q.status_code == 200, q.text
    assert q.json()["columns"] == ["market_cap", "piotroski_f", "beneish_m", "altman_z"]
    async with new_client(app) as anon:      # Silver figures, like the rest of the screener's
        assert (await anon.post("/api/screener/query", json={"columns": ["piotroski_f"]})).status_code == 403
    # switched off: the catalogue is today's (no group, no key) and a query naming a check is refused as an unknown column
    await _switch(app, False)
    off = (await silver.get("/api/screener/catalog")).json()
    assert "p2Checks" not in off and all(x["id"] != "checks" for x in off["groups"])
    assert [x["id"] for x in off["groups"]] == [x["id"] for x in cat["groups"][:-1]]
    for body in ({"filters": {"altman_z": {"min": 3}}}, {"columns": ["beneish_m"]}, {"sort": {"key": "piotroski_f", "dir": "desc"}}):
        assert (await silver.post("/api/screener/query", json=body)).status_code == 400, body
    assert (await silver.post("/api/screener/query", json={"columns": ["market_cap"]})).status_code == 200
    admin = await _admin(app, "boss5@example.com")
    assert (await admin.get("/api/screener/catalog")).json().get("p2Checks") is True
    await _switch(app, True)
