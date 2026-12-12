"""SIP Pulse (task #550, finlit/sip_pulse.py): the flows worked out from AMFI's monthly category report, the pack's sector grouping rules and group
figures, and the API. The flow checks use the real AMFI files in tests/fixtures/mf_industry (August and September 2026); the expected figures are
AMFI's own (equity total of September 2026: 38,306.56 crore, as the design pack's data spec states)."""

import gzip
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import mf, mf_insights as mi, sip_pulse as sp

FX = Path(__file__).parent / "fixtures" / "mf_industry"
AUG26, SEP26 = date(2026, 8, 1), date(2026, 9, 1)


def _report(name: str, m: date):
    rep = mi.parse_report(gzip.decompress((FX / f"{name}.gz").read_bytes()), m)
    t = rep.total
    month = {"month": m, "aum": t["aum"], "net_flow": t["net_flow"], "folios": t["folios"], "released": rep.released, "source_url": f"https://x/{name}"}
    rows = [{"grp": x.grp, "section": x.section, "category": x.category, "net_flow": x.values["net_flow"], "aum": x.values["aum"], "folios": x.values["folios"]}
            for x in rep.rows]
    return month, rows


@pytest.fixture(scope="module")
def two_months():
    a, ra = _report("amaug2026repo.xls", AUG26)
    s, rs = _report("amsep2026repo.xls", SEP26)
    eq = {m: sum(x["net_flow"] or 0 for x in r if x["grp"] == "equity" and x["section"] == "open") for m, r in ((AUG26, ra), (SEP26, rs))}
    return [a, s], {AUG26: ra, SEP26: rs}, eq


# ------------------------------------------------------------------------------------------------------------- flows

def test_categories_are_matched_by_amfi_label_and_group():
    assert sp.cat_of("equity", "open", "Large & Mid Cap Fund") == "lmc"
    assert sp.cat_of("equity", "open", "ELSS- Tax Saver Fund") == "elss"
    assert sp.cat_of("equity", "close", "ELSS") is None                               # close-ended rows are not a category of the page
    assert sp.cat_of("debt", "open", "Sectoral Fund") is None                          # AMFI's debt "Sectoral Fund" is not the equity one
    assert sp.cat_of("equity", "open", "Sectoral Fund") == "sec"
    assert sp.cat_of("equity", "open", "Value Fund/Contra Fund") is None               # the old combined row has no figure of its own
    assert sp.cat_of("other", "open", "Silver ETF") == "setf" and sp.cat_of("debt", "open", "Liquid Fund") == "liq"
    assert sp.cat_of("hybrid", "open", "Balanced Advantage Fund/ Dynamic Asset Allocation") == "baf"


def test_flows_from_amfis_august_and_september_files(two_months):
    months, rows, eq = two_months
    v = sp.flows_view(months, rows, eq)
    assert v["status"] == "ok" and v["month"] == "2026-09" and v["prevMonth"] == "2026-08" and v["monthName"] == "September 2026"
    assert v["sourceUrl"].endswith("amsep2026repo.xls") and v["source"] == "AMFI Monthly Category Report"
    m = v["metrics"]
    assert m["equity"] == 38306.56 or abs(m["equity"] - 38306.56) < 0.02          # the sum of the open-ended equity categories
    cats = {c["id"]: c for c in v["cats"]}
    assert cats["sc"]["v"] == [7973.33, 9038.57] and cats["fc"]["v"] == [5059.42, 6701.8] and cats["con"]["v"] == [1328.01, -97.88]
    assert cats["setf"]["v"] == [1270.63, 1974.32] and cats["ovn"]["v"] == [-30654.25, -7281.2]
    # the formulas of the data spec, worked out again here from AMFI's figures
    now = {c: cats[c]["v"][1] for c in sp.EQ_IDS}
    prev = {c: cats[c]["v"][0] for c in sp.EQ_IDS}
    eq_prev = sum(prev.values())
    assert m["rotation"] == round(sum(abs(now[c] - prev[c]) for c in sp.EQ_IDS) / 2 / eq_prev * 100, 1)
    assert m["breadth"] == sum(1 for c in sp.EQ_IDS if now[c] > prev[c]) and m["breadthOf"] == 13
    assert m["big"] == round((now["lc"] + now["lmc"]) / m["equity"] * 100, 1)
    assert m["smid"] == round((now["sc"] + now["mc"]) / m["equity"] * 100, 1)
    assert m["top3Names"] == ["Small Cap", "Mid Cap", "Flexi Cap"]
    assert m["folios"] == 286231680 and m["folioChg"] == 286231680 - 283519085
    assert m["cashShare"] is None                    # September's industry net flow was an outflow: a share of it would mean nothing
    assert m["equityYoy"] is None and m["momentum"] is None and m["folios6"] is None   # two months on file: no year-ago, 3-month or 6-month figure
    assert m["streak"] == 2 and m["days"] == 30
    assert v["sip"]["available"] is False and "press note" in v["sip"]["why"] and "SIP inflow each month" in v["sip"]["measures"]


def test_a_gap_keeps_only_the_latest_run_of_months(two_months):
    months, rows, eq = two_months
    older = {**months[0], "month": date(2026, 6, 1)}
    v = sp.flows_view([older, months[1]], {date(2026, 6, 1): rows[AUG26], SEP26: rows[SEP26]}, eq)
    assert v["labels"] == ["2026-09"] and v["prevMonth"] is None and v["metrics"]["rotation"] is None and v["metrics"]["equityChg"] is None


def test_nothing_loaded_says_so():
    assert sp.flows_view([], {}, {})["status"] == "empty"
    assert sp.sectors_view([], 2026) == {"status": "empty", "reason": sp.NO_FUNDS}


# ------------------------------------------------------------------------------------------------------------- sector groups

SECT = "Equity Scheme - Sectoral/ Thematic"
IDX = "Other Scheme - Index Funds"


@pytest.mark.parametrize("name,cat,group", [
    ("HDFC Defence Fund", SECT, "Defence"),
    ("Tata Digital India Fund", SECT, "IT and technology"),
    ("ICICI Prudential Banking & Financial Services Fund", SECT, "Banking and financial"),
    ("quant Infrastructure Fund", SECT, "Infrastructure"),                   # the house name "quant" is removed first: not Factor and quant
    ("Quantum ESG Best In Class Strategy Fund", SECT, "ESG and ethical"),
    ("DSP India T.I.G.E.R. Fund", SECT, "Infrastructure"),
    ("ICICI Prudential India Opportunities Fund", SECT, "Opportunities"),
    ("UTI Nifty 200 Momentum 30 Index Fund", IDX, "Factor and quant"),
    ("Nippon India Nifty IT Index Fund", "Index Funds - Equity Funds", "IT and technology"),
    ("Kotak Business Cycle Fund", SECT, "Business cycle"),
    ("Some House Children Fund", SECT, sp.OTHER),                         # an active fund that fits no rule: Other themes
    ("UTI Nifty 50 Index Fund", IDX, None),                               # an index fund that fits no group is dropped
    ("Axis CRISIL IBX SDL Index Fund", IDX, None),                        # target-maturity debt index funds are left out
    ("SBI Large Cap Fund", "Equity Scheme - Large Cap Fund", None),        # not a sector or theme fund
])
def test_grouping_rules(name, cat, group):
    assert sp.sector_group(name, cat) == group


def _f(name, aum, r1, r3=None, f3=None, ter=1.0, cat=SECT, launch=None, s3=None):
    return {"name": name, "category": cat, "aum": aum, "aumAsOf": date(2026, 9, 30), "r1y": r1, "r3y": r3, "r5y": None, "sip3y": s3, "fall3y": f3, "ter": ter,
            "retDate": date(2026, 12, 4), "launch": launch}


def test_group_figures_follow_the_data_spec():
    funds = [_f("A Defence Fund", 300, 30.0, 32.0, -30.0, 0.6, launch=date(2026, 2, 1)),
             _f("B Nifty India Defence Index Fund", 100, 20.0, None, None, 0.4, cat=IDX, launch=date(2025, 5, 1)),
             _f("C Pharma Fund", 200, 10.0, 20.0, -10.0, 1.0), _f("D Healthcare Fund", 200, 30.0, None, -20.0, 1.2),
             _f("E Theme One Fund", 50, 1.0), _f("F Theme Two Fund", 50, 2.0)]             # two "Other themes" funds: under four, not shown
    v = sp.sectors_view(funds, 2026)
    g = {x["s"]: x for x in v["groups"]}
    assert set(g) == {"Defence", "Pharma and healthcare"}
    d = g["Defence"]
    assert d["aum"] == 400 and d["aumPas"] == 100 and d["n"] == 2 and d["pas"] == 1 and d["pasSh"] == 25.0
    assert d["r1"] == 27.5                                                   # (30 x 300 + 20 x 100) / 400
    assert d["r3"] == 32.0 and d["f3"] == -30.0                                # only the funds that have the figure count
    assert d["ter"] == 0.5 and d["hi"] == 30.0 and d["lo"] == 20.0 and d["spread"] == 10.0
    assert d["new26"] == 1 and d["new25"] == 1 and d["topSh"] == 75.0
    assert d["rpf"] == round(32 / 30, 2) and d["need"] == round((1 / 0.7 - 1) * 100, 1)
    assert d["top"][0][:3] == ["A Defence Fund", 300, 30.0] and d["top"][1][7] == 1
    p = g["Pharma and healthcare"]
    assert p["r3"] == 20.0 and p["f3"] == -15.0 and p["s3"] is None              # no fund has a SIP return: blank, never 0
    t = v["totals"]
    assert t["best"] == "Defence" and t["worst"] == "Pharma and healthcare" and t["spread"] == 7.5 and t["n"] == 4 and t["aum"] == 800
    assert v["retDate"] == "2026-12-04" and v["aumLabel"] == "Jul–Sep 2026 average" and [x["s"] for x in v["groups"]] == ["Defence", "Pharma and healthcare"]
    assert all(x["plain"] and x["drivers"] for x in v["groups"])


def test_fund_size_label_names_its_month_656():
    """Task #656: the Size column reads AMFI's latest month-end AUM, and the footnote says so; a fund still on an older figure is counted."""
    assert sp.aum_label(date(2026, 11, 28), "month") == "Nov 2026 month-end"
    assert sp.aum_label(date(2026, 9, 30), "quarter") == "Jul–Sep 2026 average" and sp.aum_label(None, "month") is None
    nov = {"aumAsOf": date(2026, 11, 28), "aumKind": "month"}
    funds = [{**_f("A Defence Fund", 300, 30.0), **nov}, {**_f("B Defence Fund", 100, 20.0), **nov}, _f("C Pharma Fund", 200, 10.0),
             {**_f("D Pharma Fund", 200, 30.0), **nov}]
    v = sp.sectors_view(funds, 2026)
    assert v["aumAsOf"] == "2026-11-28" and v["aumKind"] == "month" and v["aumOther"] == 1
    assert v["aumLabel"] == "Nov 2026 month-end; 1 fund from an earlier figure"
    assert sp.sectors_view([{**f, **nov} for f in funds], 2026)["aumLabel"] == "Nov 2026 month-end"


def test_words_describe_and_never_advise():
    import re
    text = " ".join([sp.DISCLAIMER, sp.SIP_WHY, *sp.PLAIN.values(), *sp.DRIVERS.values(), *sp.CAT_TEXT.values()]).lower()
    assert not re.search(r"\b(buy|sell|hold|accumulate|avoid|target|best|multibagger|top pick|recommend)\b", text.replace("buy, sell or hold", ""))


# ------------------------------------------------------------------------------------------------------------- the API

def test_the_site_registers_sip_pulse_before_the_scheme_page():
    from finlit.api import create_app
    from finlit.config import Settings
    app = create_app(Settings(finedge_api_key="test", finedge_mode="fixtures"))

    def flat(routes):
        for r in routes:
            inner = getattr(r, "original_router", None)
            yield from flat(inner.routes) if inner is not None else [getattr(r, "path", "")]
    paths = list(flat(app.routes))
    assert paths.index("/api/mf/sip-pulse") < paths.index("/api/mf/{code}")


@pytest.fixture
async def api():
    import os
    from finlit.config import Settings
    from finlit.store import Store
    settings = Settings(finedge_api_key="test", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test_mf"),
                        redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/14"))
    try:
        s = await Store.connect(settings, migrate=True)
        await s.redis.ping()
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    async with s.pool.acquire() as conn:
        await conn.execute("TRUNCATE mf_industry, mf_industry_months")
        await conn.execute("DELETE FROM mf_schemes WHERE code BETWEEN 955000 AND 955099")
        await conn.execute("DELETE FROM mf_aum_month WHERE fkey LIKE 'f9550%'")
        # Order-independent: other test files leave active sector, thematic and index funds in the shared database, which made the page read "ok"
        # before this test loaded anything (seen in CI, PR #1274). They are switched off for this test only and switched back on after it.
        hidden = [r["code"] for r in await conn.fetch(
            "UPDATE mf_schemes SET active = false WHERE active AND code NOT BETWEEN 955000 AND 955099 AND (category ~* '^equity schemes? - (sectoral|thematic)' "
            "OR category IN ('Index Funds - Equity Funds', 'Other Scheme - Index Funds')) RETURNING code")]
    async for k in s.redis.scan_iter("sipp:*"):
        await s.redis.delete(k)
    app = FastAPI()
    app.include_router(sp.router)
    app.include_router(mf.router)
    app.state.store = s
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c, s
    async with s.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_schemes WHERE code BETWEEN 955000 AND 955099")
        if hidden:
            await conn.execute("UPDATE mf_schemes SET active = true WHERE code = ANY($1::int[])", hidden)
    await s.close()


@pytest.mark.integration
async def test_api_empty_then_full_then_304(api):
    c, s = api
    r = await c.get("/api/mf/sip-pulse")
    d = r.json()
    assert r.status_code == 200 and d["status"] == "empty" and d["flows"]["status"] == "empty" and "not been loaded" in d["flows"]["reason"]
    async with s.pool.acquire() as conn:
        for m, name in ((AUG26, "amaug2026repo.xls"), (SEP26, "amsep2026repo.xls")):
            rep = mi.parse_report(gzip.decompress((FX / f"{name}.gz").read_bytes()), m)
            await mi.save_report(conn, rep, f"https://x/{name}", None, "sha")
        await conn.execute("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, family, nav, nav_date, active) VALUES "
                           "(955001, 'HDFC Defence Fund', 'HDFC Mutual Fund', 'Open Ended', $1, 'Direct', 'Growth', 'f955001', 10, '2026-12-04', true), "
                           "(955002, 'HDFC Defence Fund', 'HDFC Mutual Fund', 'Open Ended', $1, 'Regular', 'Growth', 'f955001', 10, '2026-12-04', true)", SECT)
        await conn.execute("UPDATE mf_schemes SET r1y = 30, r3y = 32, mdd3y_m = -30, ter = 0.6, aum_lakh = 1500000, aum_asof = '2026-09-30', metrics_date = '2026-12-04' "
                           "WHERE code BETWEEN 955001 AND 955002")
    async for k in s.redis.scan_iter("sipp:*"):
        await s.redis.delete(k)
    r = await c.get("/api/mf/sip-pulse")
    d = r.json()
    assert d["status"] == "ok" and d["flows"]["month"] == "2026-09" and d["flows"]["metrics"]["breadthOf"] == 13
    g = d["sectors"]["groups"]
    assert [x["s"] for x in g] == ["Defence"] and g[0]["n"] == 1 and g[0]["aum"] == 15000      # the Direct plan only: no double count
    assert d["links"] == {"sectorPulse": "/sectors", "rotation": "/sectors/rotation"} and "not investment advice" in d["disclaimer"]
    assert (await c.get("/api/mf/sip-pulse", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    # task #656: AMFI's month-end AUM (mf_aum_month, the family's newest month) replaces the quarterly average in the Size column and its label
    async with s.pool.acquire() as conn:
        await conn.execute("INSERT INTO mf_aum_month (fkey, month, day, aum_crore, grp, grp_name) VALUES "
                           "('f955001', '2026-10-01', '2026-10-31', 15800, 'g', 'Sectoral'), ('f955001', '2026-11-01', '2026-11-28', 16250.5, 'g', 'Sectoral')")
    async for k in s.redis.scan_iter("sipp:*"):
        await s.redis.delete(k)
    sx = (await c.get("/api/mf/sip-pulse")).json()["sectors"]
    assert sx["groups"][0]["aum"] == 16250 and sx["aumAsOf"] == "2026-11-28" and sx["aumLabel"] == "Nov 2026 month-end" and sx["aumOther"] == 0
    # a month-end figure older than the quarter's end is not used: the newer quarterly average stays, with its own label
    async with s.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_aum_month WHERE fkey = 'f955001' AND month > '2026-08-01'")
        await conn.execute("INSERT INTO mf_aum_month (fkey, month, day, aum_crore, grp, grp_name) VALUES ('f955001', '2026-08-01', '2026-08-29', 14000, 'g', 'Sectoral')")
    async for k in s.redis.scan_iter("sipp:*"):
        await s.redis.delete(k)
    sx = (await c.get("/api/mf/sip-pulse")).json()["sectors"]
    assert sx["groups"][0]["aum"] == 15000 and sx["aumLabel"] == "Jul–Sep 2026 average"
