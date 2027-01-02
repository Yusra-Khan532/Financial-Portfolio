"""Task #791 (FinLit AI plan A12b, part of #790): unlisted companies and their reported figures.

The owner (18 Dec 2026): "In the deep documents there should be also unlisted companies, not only listed companies." These tests prove: the tables
refuse a figure without its source (link on its family's hosts, exact quote, period, value, unit) and any price-based figure; a stored figure is
never changed in place (a new value supersedes it, both kept) and flags its documents; the rule-based readers (AMFI fund-house AUM, TRAI's
operator tables) read the real published answers recorded on 18 Dec 2026; the per-industry files load through the same rules; the job asks each
family only on its rhythm and records the families not built yet with the reason.
"""
from __future__ import annotations

import io
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.jobs import registry
from finlit.unlisted import files as F
from finlit.unlisted import job as J
from finlit.unlisted import store as S
from finlit.unlisted.readers import amfi, trai
from finlit.world.adapters.base import BadAnswer
from finlit.world.adapters.http import Http
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "unlisted"
ROOT = Path(__file__).resolve().parents[2]
AMFI_JSON = json.loads((FIX / "amfi_fundwise_jul_sep_2026.json").read_text())
TRAI_LIST = (FIX / "trai_list.html").read_text()
TRAI_PAGES = (FIX / "trai_oct2026_pages1-4.txt").read_text().split("\n\f\n")
TRAI_PDF = "https://www.trai.gov.in/sites/default/files/2026-12/PR_No166of2026_0.pdf"
LISTED = {S.norm("Bharti Airtel Ltd."): "BHARTIARTL", S.norm("Vodafone Idea Ltd."): "IDEA",
          S.norm("HDFC Asset Management Company Ltd."): "HDFCAMC"}


def fig(**kw) -> S.Figure:
    base = dict(company="tata-asset-management", measure="avg_aum_quarter", label="Average AUM", period="July - September 2026",
                period_end=date(2026, 9, 30), value=23619887.9, unit="rupees lakh", source_kind="industry_body", source_name="AMFI",
                link="https://www.amfiindia.com/api/average-aum-fundwise?fyId=1&periodId=1", quote='Tata Mutual Fund: 23619887.9', reader="test")
    base.update(kw)
    return S.Figure(**base)


CO = {"key": "tata-asset-management", "status": "unlisted", "website": "https://www.tatamutualfund.com", "doc_id": "x"}


# ---------- the register and the rules (no database) ----------
def test_register_is_valid_and_places_every_company_in_finlit_s_taxonomy():
    reg = S.load_register()
    assert len(reg["companies"]) >= 40
    for c in reg["companies"]:
        industry, doc = S.place(c["basic_industry"])
        assert doc.startswith("A-B-") and S.industry_doc(doc).startswith("A-I-")
        assert c["ownership"] and set(c["ownership"]) <= set(S.OWNERSHIP)
        assert c["source_names"], c["key"]           # a register row exists for a reader; one without a source name has nothing to read
    assert S.place("Asset Management Company")[1] == "A-B-financial-services--capital-markets--asset-management-company"
    assert S.industry_doc("A-B-financial-services--capital-markets--asset-management-company") == "A-I-financial-services--capital-markets"
    with pytest.raises(ValueError):
        S.place("Unlisted Widgets")
    # a source name maps to one company only
    for fam in ("amfi", "trai"):
        owner: dict = {}
        for c in reg["companies"]:
            for n in (c.get("source_names") or {}).get(fam, []):
                assert owner.setdefault(S.norm(n), c["key"]) == c["key"], n


def test_a_figure_without_its_source_is_refused():
    assert S.refusal(fig(), CO) is None
    assert "not in the register" in S.refusal(fig(), None)
    assert "listed now" in S.refusal(fig(), {**CO, "status": "listed", "listed_symbol": "TATAAMC"})
    assert "no quote" in S.refusal(fig(quote=" "), CO)
    assert "no value" in S.refusal(fig(value=None), CO) and "no value" in S.refusal(fig(value="n/a"), CO)
    assert "no value" in S.refusal(fig(value=float("nan")), CO)
    assert "no unit" in S.refusal(fig(unit=""), CO)
    assert "no period" in S.refusal(fig(period=""), CO)
    assert "no period end" in S.refusal(fig(period_end=None), CO)
    assert "no link" in S.refusal(fig(link="amfiindia.com/x"), CO)
    assert "not a industry_body host" in S.refusal(fig(link="https://www.moneycontrol.com/x"), CO)
    assert "unknown source kind" in S.refusal(fig(source_kind="news"), CO)
    # a look-alike host is not the source's host
    assert S.refusal(fig(link="https://amfiindia.com.example.net/x"), CO)
    # rating agencies: regulated disclosure hosts, for this table only
    assert S.refusal(fig(source_kind="rating_rationale", link="https://www.icra.in/Rationale/ShowRationaleReport?Id=1"), CO) is None
    # an annual report only from the company's own site
    assert S.refusal(fig(source_kind="annual_report", link="https://www.tatamutualfund.com/ar.pdf"), CO) is None
    assert S.refusal(fig(source_kind="annual_report", link="https://www.example.com/ar.pdf"), CO)
    assert S.refusal(fig(source_kind="annual_report", link="https://www.tatamutualfund.com/ar.pdf"), {**CO, "website": None})


@pytest.mark.parametrize("measure", ["market_value", "market_cap", "mcap", "pe", "pe_ratio", "pb", "share_price", "price_return_1y",
                                     "total_return", "dividend_yield", "ev_ebitda"])
def test_an_unlisted_company_never_gets_a_price_based_figure(measure):
    assert "no share price" in S.refusal(fig(measure=measure), CO)


@pytest.mark.parametrize("measure", ["avg_aum_quarter", "revenue_from_operations", "return_on_equity", "net_profit", "gross_premium"])
def test_reported_measures_are_allowed(measure):
    assert S.refusal(fig(measure=measure), CO) is None


def test_norm_matches_legal_forms_but_not_other_names():
    assert S.norm("Reliance Jio Infocomm Ltd.") == S.norm("Reliance Jio Infocomm Limited")
    assert S.norm("HDFC Asset Management Company Limited") == S.norm("HDFC Asset Management Co. Ltd.")
    assert S.norm("Axis Asset Management") != S.norm("Axis Bank")


# ---------- AMFI ----------
def test_amfi_period_labels():
    assert amfi.period_end("July - September 2026") == date(2026, 9, 30)
    assert amfi.period_end("January - March 2026") == date(2026, 3, 31)
    assert amfi.period_end("October - December 2026") == date(2026, 12, 31)
    with pytest.raises(ValueError):
        amfi.period_end("Q2 2026")


def test_amfi_reads_the_recorded_quarter():
    reg = S.load_register()
    listed = S.listed_for(reg, "amfi", LISTED)
    label, figs, unmatched, seen_listed = amfi.parse(AMFI_JSON, "https://www.amfiindia.com/api/average-aum-fundwise?fyId=1&periodId=1",
                                                     S.source_names(reg, "amfi"), listed)
    assert label == "July - September 2026"
    by = {(f.company, f.measure): f for f in figs}
    tata = by[("tata-asset-management", "avg_aum_quarter")]
    assert float(tata.value) == 23619887.9 and tata.unit == "rupees lakh" and tata.period_end == date(2026, 9, 30)
    assert "Tata Mutual Fund" in tata.quote and "23619887.9" in tata.quote
    assert float(by[("sbi-funds-management", "avg_aum_quarter")].value) == 130960740.57
    assert float(by[("kotak-mahindra-asset-management", "avg_aum_fof_domestic_quarter")].value) == 1988422.18
    assert all(S.refusal(f, {**CO, "key": f.company}) is None for f in figs)
    # HDFC is listed (HDFCAMC in the universe): counted as listed, never stored and never "unmatched"
    assert "HDFC Mutual Fund" in seen_listed and "HDFC Mutual Fund" not in unmatched
    assert not any(f.company.startswith("hdfc") for f in figs)
    # a fund house the register does not hold is named, never guessed
    assert "AlphaGrep Mutual Fund" in unmatched
    assert len({f.company for f in figs}) == 40


def test_amfi_refuses_a_part_quarter_or_a_bad_label():
    with pytest.raises(BadAnswer):
        amfi.parse({**AMFI_JSON, "data": AMFI_JSON["data"][:10]}, "https://www.amfiindia.com/x", {}, {})
    with pytest.raises(BadAnswer):
        amfi.parse({**AMFI_JSON, "selectedPeriod": "Q2"}, "https://www.amfiindia.com/x", {}, {})
    with pytest.raises(BadAnswer):
        amfi.parse({"message": "error"}, "https://www.amfiindia.com/x", {}, {})


# ---------- TRAI ----------
def test_trai_finds_the_newest_release():
    assert trai.newest(TRAI_LIST) == ("October 2026", TRAI_PDF)
    with pytest.raises(BadAnswer):
        trai.newest("<html>maintenance</html>")
    assert trai.month_end("October 2026") == date(2026, 10, 31) and trai.month_end("December 2026") == date(2026, 12, 31)


def test_trai_reads_the_three_top_five_tables_of_the_october_2026_release():
    reg = S.load_register()
    figs, unmatched, seen_listed, refused = trai.parse(TRAI_PAGES, "October 2026", TRAI_PDF, S.source_names(reg, "trai"),
                                                      S.listed_for(reg, "trai", LISTED))
    assert refused == []
    by = {(f.company, f.measure): f for f in figs}
    assert float(by[("reliance-jio-infocomm", "broadband_subscribers")].value) == 544.15
    assert float(by[("bharat-sanchar-nigam", "broadband_subscribers")].value) == 28.56
    assert float(by[("atria-convergence-technologies", "wired_broadband_subscribers")].value) == 2.51
    assert float(by[("reliance-jio-infocomm", "wireless_broadband_subscribers")].value) == 529.13
    f = by[("reliance-jio-infocomm", "broadband_subscribers")]
    assert f.page == 2 and f.unit == "million subscribers" and f.period_end == date(2026, 10, 31) and f.source_kind == "regulator_table"
    assert "Top five Broadband (Wired & Wireless) Service providers at the end of October 2026" in f.quote
    assert len(figs) == 8
    assert set(seen_listed) == {"Bharti Airtel Ltd", "Vodafone Idea Ltd"}
    assert set(unmatched) == {"Kerala Vision Broadband Ltd", "IBus Virtual Network Services Private Limited"}
    assert all(S.refusal(x, {**CO, "key": x.company}) is None for x in figs)


def test_trai_refuses_a_table_that_is_not_whole_or_not_this_month():
    reg = S.load_register()
    names = S.source_names(reg, "trai")
    broken = [p.replace("4.  Bharat Sanchar Nigam Ltd. 28.56", "Bharat Sanchar Nigam Ltd. 28.56") for p in TRAI_PAGES]
    figs, _, _, refused = trai.parse(broken, "October 2026", TRAI_PDF, names, {})
    assert any(r.startswith("broadband_subscribers") for r in refused)
    assert not any(f.measure == "broadband_subscribers" for f in figs) and any(f.measure == "wired_broadband_subscribers" for f in figs)
    figs, _, _, refused = trai.parse(TRAI_PAGES, "November 2026", TRAI_PDF, names, {})
    assert figs == [] and len(refused) == 3


def _pdf(pages):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for text in pages:
        y = 800
        for line in text.splitlines():
            c.drawString(40, y, line[:110])
            y -= 12
            if y < 40:
                break
        c.showPage()
    c.save()
    return buf.getvalue()


def test_trai_reads_its_table_from_a_pdf(tmp_path):
    p = tmp_path / "r.pdf"
    p.write_bytes(_pdf(TRAI_PAGES[:3]))
    pages = trai.pdf_pages(str(p))
    figs, _, _, refused = trai.parse(pages, "October 2026", TRAI_PDF, S.source_names(S.load_register(), "trai"), {})
    assert any(f.company == "reliance-jio-infocomm" and float(f.value) == 544.15 for f in figs), refused


# ---------- the job's rhythm, the registry, the image ----------
def test_each_family_is_asked_on_its_rhythm():
    now = datetime(2026, 12, 18, 18, tzinfo=timezone.utc)
    fam = J.Family("trai", "monthly", 3)
    assert J.due(fam, None, now)
    assert not J.due(fam, {"state": "ok", "last_try": now - timedelta(days=2)}, now)
    assert J.due(fam, {"state": "ok", "last_try": now - timedelta(days=3)}, now)
    assert J.due(fam, {"state": "failed", "last_try": now - timedelta(hours=21)}, now)           # a failed read: asked again the next night
    assert not J.due(fam, {"state": "failed", "last_try": now - timedelta(hours=2)}, now)
    assert J.due(fam, {"state": "ok", "last_try": now}, now, force=True)
    assert {"amfi", "trai"} <= {f.name for f in J.BUILT}
    assert not set(J.NOT_BUILT) & {f.name for f in J.BUILT}
    assert all(why for _, why in J.NOT_BUILT.values())


def test_the_job_is_light_on_weekday_nights_and_says_how_it_stops():
    job = registry.by_name({})["unlisted"]
    assert job.cls == "light" and job.time_rule is registry.WEEKDAY_NIGHTS and job.max_runtime_min <= 15
    assert job.weight_mb == registry.UNLISTED_WEIGHT_MB <= 250
    assert "--max-minutes" in job.args and registry.LIMIT_POLICY["unlisted"].startswith("deadline")
    jobs_md = (ROOT / "docs" / "JOBS.md").read_text()
    assert "| unlisted (`refresh-unlisted" in jobs_md


def test_the_image_carries_the_per_industry_files():
    assert "COPY docs/learn-deep/unlisted ./finlit/unlisted/files" in (ROOT / "Dockerfile").read_text().replace("--chown=finlit:root ", "")
    assert (ROOT / "docs" / "learn-deep" / "unlisted").is_dir()


# ---------- the tables (Postgres) ----------
async def _fresh(s):
    async with s.pool.acquire() as conn:
        await conn.execute("TRUNCATE unlisted_flag, unlisted_figure, unlisted_source, unlisted_industry_total, unlisted_company CASCADE")
        await conn.execute("DELETE FROM companies WHERE symbol IN ('HDFCAMC', 'TESTAMC', 'BHARTIARTL', 'IDEA')")


@pg
async def test_figures_are_stored_with_their_source_never_changed_in_place_and_flag_their_documents(store):  # noqa: F811
    await _fresh(store)
    reg = S.load_register()
    assert await S.sync_companies(store.pool, reg["companies"], reg["basis"]) == len(reg["companies"])
    r = await S.put_figures(store.pool, [fig(), fig(company="nobody"), fig(quote="")])
    assert r["stored"] == 1 and len(r["refused"]) == 2
    assert (await S.put_figures(store.pool, [fig()]))["same"] == 1
    # an older quarter read for history: stored, documents not moved
    assert (await S.put_figures(store.pool, [fig(period="April - June 2026", period_end=date(2026, 6, 30), value=1.0)]))["stored"] == 1
    # AMFI revises the quarter: a new row, the old one kept as superseded, the documents flagged "changed"
    r = await S.put_figures(store.pool, [fig(value=23619999.0)])
    assert r["changed"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT value, superseded_at FROM unlisted_figure WHERE company = 'tata-asset-management' AND period_end = '2026-09-30' "
                                "ORDER BY id")
        flags = await conn.fetch("SELECT doc_id, kind, old_value, new_value FROM unlisted_flag ORDER BY id")
    assert [float(x["value"]) for x in rows] == [23619887.9, 23619999.0]
    assert rows[0]["superseded_at"] is not None and rows[1]["superseded_at"] is None
    sub = "A-B-financial-services--capital-markets--asset-management-company"
    assert [(f["doc_id"], f["kind"]) for f in flags] == [(sub, "new"), ("A-I-financial-services--capital-markets", "new"),
                                                         (sub, "changed"), ("A-I-financial-services--capital-markets", "changed")]
    assert float(flags[2]["old_value"]) == 23619887.9 and float(flags[2]["new_value"]) == 23619999.0
    # what the deep report fact builder reads: the newest current figure per measure, for the sub-industry and the industry document
    for doc in (sub, "A-I-financial-services--capital-markets"):
        got = {c["key"]: c for c in await S.figures_for_doc(store.pool, doc)}
        tata = got["tata-asset-management"]
        assert tata["listed"] is False and tata["ownership"] == ["private"]
        assert [(f["period"], f["value"]) for f in tata["figures"]] == [("July - September 2026", 23619999.0)]
        assert tata["figures"][0]["link"].startswith("https://www.amfiindia.com/")
    assert await S.figures_for_doc(store.pool, "A-I-telecommunication--telecom-services") and not any(
        c["key"] == "tata-asset-management" for c in await S.figures_for_doc(store.pool, "A-I-telecommunication--telecom-services"))
    cov = await S.coverage(store.pool)
    assert cov["companies"] == len(reg["companies"]) and cov["figures"] == 2 and cov["figure_rows"] == 3 and cov["open_flags"] == 4


@pg
async def test_a_company_listed_now_is_marked_and_never_shown_as_unlisted(store):  # noqa: F811
    await _fresh(store)
    reg = S.load_register()
    await S.sync_companies(store.pool, reg["companies"], reg["basis"])
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('TESTAMC', 'Tata Asset Management Pvt. Ltd.') ON CONFLICT (symbol) DO NOTHING")
    got = await S.mark_listed(store.pool)
    assert got["listed"] == ["tata-asset-management=TESTAMC"]
    assert not any(c["key"] == "tata-asset-management"
                   for c in await S.figures_for_doc(store.pool, "A-B-financial-services--capital-markets--asset-management-company"))
    assert "listed now" in (await S.put_figures(store.pool, [fig()]))["refused"][0]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM companies WHERE symbol = 'TESTAMC'")
    assert (await S.mark_listed(store.pool))["unlisted_again"] == ["tata-asset-management"]


@pg
async def test_the_per_industry_files_load_through_the_same_rules(store, tmp_path):  # noqa: F811
    await _fresh(store)
    reg = S.load_register()
    await S.sync_companies(store.pool, reg["companies"], reg["basis"])
    good = {"doc_id": "A-I-telecommunication--telecom-services", "checked_on": "2026-12-18",
            "companies": [{"key": "bharat-sanchar-nigam", "name": "Bharat Sanchar Nigam Limited", "cin": "U74899DL2000GOI107739",
                           "basic_industry": "Telecom - Cellular & Fixed line services", "ownership": ["government"], "parent": "Government of India",
                           "what": "Government-owned telecom operator.", "aliases": ["BSNL"], "site": "bsnl.co.in"}],
            "totals": [{"measure": "wireline_subscribers", "label": "Wireline subscribers, all providers", "period": "October 2026",
                        "period_end": "2026-10-31", "value": 49.18, "unit": "million subscribers", "source_kind": "regulator_table",
                        "link": TRAI_PDF, "page": 4, "quote": "to 49.18 million at the end of October 2026"},
                       {"measure": "refining_capacity", "label": "Refining capacity", "period": "FY2026", "period_end": "2026-03-31",
                        "value": 80.8, "unit": "million tonnes a year", "source_kind": "regulator_table", "link": "https://ppac.gov.in/x",
                        "quote": "IOCL 80.8", "symbol": "IOC"},                                      # a listed company's row: not a total
                       {"measure": "banks", "label": "Banks", "period": "FY2026", "period_end": "2026-03-31", "value": 1, "unit": "banks",
                        "source_kind": "rating_rationale", "link": "https://www.icra.in/x", "quote": "one bank"}],
            "figures": [{"company": "bharat-sanchar-nigam", "measure": "revenue_from_operations", "label": "Revenue from operations",
                         "period": "FY2026", "period_end": "2026-03-31", "value": 1000, "unit": "rupees crore", "source_kind": "annual_report",
                         "source": "BSNL Annual Report", "link": "https://www.bsnl.co.in/ar.pdf", "page": 40, "quote": "Revenue from operations 1,000"},
                        {"company": "bharat-sanchar-nigam", "measure": "net_profit", "label": "Net profit", "period": "FY2026",
                         "period_end": "2026-03-31", "value": 5, "unit": "rupees crore", "source_kind": "annual_report",
                         "link": "https://www.bsnl.co.in/ar.pdf", "quote": ""},                                   # no quote: refused
                        {"company": "bharat-sanchar-nigam", "measure": "market_value", "label": "Market value", "period": "FY2026",
                         "period_end": "2026-03-31", "value": 5, "unit": "rupees crore", "source_kind": "annual_report",
                         "link": "https://www.bsnl.co.in/ar.pdf", "quote": "x y z"}]}                             # no price figure: refused
    (tmp_path / "A-I-telecommunication--telecom-services.json").write_text(json.dumps(good))
    (tmp_path / "A-I-broken.json").write_text("{not json")
    out = await F.load(store.pool, tmp_path)
    assert out["files"] == 1 and out["stored"] == 1 and out["skipped"][0].startswith("A-I-broken.json")
    assert len(out["refused"]) == 3 and "total" in out["refused"][2] and "not rating_rationale" in out["refused"][2]
    assert out["totals"] == 1 and out["listed_company_rows"] == 1
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT cin, basis, website FROM unlisted_company WHERE key = 'bharat-sanchar-nigam'")
    assert row["cin"] == "U74899DL2000GOI107739" and row["basis"].startswith("file:A-I-telecommunication--telecom-services")
    assert row["website"] == "https://bsnl.co.in"                   # "site" as a bare domain: the annual report host check reads it
    tot = await S.totals_for_doc(store.pool, "A-I-telecommunication--telecom-services")
    assert [(t["measure"], t["value"], t["page"]) for t in tot] == [("wireline_subscribers", 49.18, 4)]
    assert (await S.coverage(store.pool))["industry_totals"] == 1
    # the editor's register never overwrites a row a sourced file wrote
    await S.sync_companies(store.pool, reg["companies"], reg["basis"])
    async with store.pool.acquire() as conn:
        assert (await conn.fetchval("SELECT basis FROM unlisted_company WHERE key = 'bharat-sanchar-nigam'")).startswith("file:")
    # in the repository the folder exists and holds no broken file
    assert (await F.load(store.pool, ROOT / "docs" / "learn-deep" / "unlisted"))["skipped"] == []


def _transport(calls):
    pdf = _pdf(TRAI_PAGES[:3])

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        calls.append(u)
        if u.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")
        if "average-aum-fundwise" in u:
            q = dict(req.url.params)
            label = {("1", "1"): "July - September 2026", ("1", "2"): "April - June 2026", ("2", "1"): "January - March 2026"}.get(
                (q.get("fyId"), q.get("periodId")))
            return httpx.Response(200, json={**AMFI_JSON, "selectedPeriod": label, "data": AMFI_JSON["data"] if label else []})
        if u.startswith(trai.LIST):
            return httpx.Response(200, text=TRAI_LIST)
        if u == TRAI_PDF:
            return httpx.Response(200, content=pdf, headers={"content-type": "application/pdf"})
        return httpx.Response(404)
    return httpx.MockTransport(handler)


@pg
async def test_the_job_reads_each_family_on_its_rhythm_and_records_the_rest(store, monkeypatch, tmp_path):  # noqa: F811
    await _fresh(store)
    monkeypatch.delenv("AMFI_RELAY_URL", raising=False)
    # the families' own rhythm and counts; the repository's per-industry files (A12a, which the job loads first) are tested on their own above
    monkeypatch.setattr(F, "folder", lambda: tmp_path)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('HDFCAMC', 'HDFC Asset Management Company Ltd.'), "
                           "('BHARTIARTL', 'Bharti Airtel Ltd.'), ('IDEA', 'Vodafone Idea Ltd.') ON CONFLICT (symbol) DO NOTHING")
    calls: list = []
    client = httpx.AsyncClient(transport=_transport(calls))
    http = Http(client=client, redis=None, gap_s=0, per_run=50)
    out = await J.run(store, http=http, families=["amfi", "trai"])
    assert out["status"] == "ok"                                    # AMFI's fourth quarter is empty: noted on its row, the three others read
    a, t = out["families"]["amfi"], out["families"]["trai"]
    assert a["stored"] == 3 * 80 and a["periods"] == ["July - September 2026", "April - June 2026", "January - March 2026"]
    assert t["stored"] == 8 and t["state"] == "ok"
    rows = {r["family"]: r for r in out["coverage"]["families"]}
    assert rows["trai"]["state"] == "ok" and rows["trai"]["last_period"] == "October 2026" and rows["trai"]["unmatched"] == 2
    assert rows["amfi"]["companies"] == 40 and "fyId 2 periodId 2" in rows["amfi"]["why"]
    assert rows["siam"]["state"] == "not_built" and "subscription" in rows["siam"]["why"]
    assert {r for r, v in rows.items() if v["state"] == "not_built"} == set(J.NOT_BUILT)
    assert out["coverage"]["figures"] == 3 * 80 + 8
    # only the newest period moves a document: AMFI's two older quarters flag nothing
    assert out["coverage"]["open_flags"] == (80 + 8) * 2
    # the next night: nothing is due, nothing is asked except nothing at all
    n = len(calls)
    out2 = await J.run(store, http=http, families=["amfi", "trai"])
    assert out2["families"]["amfi"]["state"] == "not_due" and out2["families"]["trai"]["state"] == "not_due" and len(calls) == n
    # three days later TRAI is due again; its newest release is the one read: the PDF is not downloaded again
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE unlisted_source SET last_try = last_try - interval '4 days' WHERE family = 'trai'")
    out3 = await J.run(store, http=http, families=["amfi", "trai"])
    assert out3["families"]["trai"]["state"] == "unchanged" and TRAI_PDF not in calls[n:]
    await client.aclose()
