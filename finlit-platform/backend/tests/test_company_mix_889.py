"""Task #889: a company's revenue mix by segment and geography, read by rules from its own results filing (finlit/kpireg/segments.py).

The filings below are made up for the tests (their layout follows SEBI's Reg 33 segment table; no figure is any company's)."""
from datetime import date

from finlit.kpireg import segments as SG

HEAD_Q2 = """XYZ Consultancy Services Limited
Statement of Consolidated Audited Financial Results for the quarter and six months ended September 30, 2026
(Rs in crore)
Particulars Quarter ended Six months ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""

VERTICALS = HEAD_Q2 + """Segment wise revenue and results
Segment revenue
a) Banking, Financial Services and Insurance 20,000 19,500 18,000 39,500 35,800 74,000
b) Consumer Business 10,000 9,800 9,500 19,800 18,900 38,000
c) Life Sciences and Healthcare 6,000 6,100 5,500 12,100 10,900 22,500
d) Others 4,000 3,600 3,000 7,600 6,400 13,500
Total 40,000 39,000 36,000 79,000 72,000 148,000
Segment results
a) Banking, Financial Services and Insurance 5,400 5,200 4,900 10,600 9,700 20,000
"""


def test_a_vertical_table_gives_three_quarters_and_the_year_with_shares_that_add_to_100():
    rows, checks = SG.read([VERTICALS], date(2026, 10, 9))
    assert checks == {}
    q2 = [r for r in rows if r["period"] == "Q2 FY27"]
    assert [r["segment"] for r in q2] == ["Banking, Financial Services and Insurance", "Consumer Business", "Life Sciences and Healthcare", "Others"]
    assert q2[0]["share"] == 50.0 and q2[0]["revenue_cr"] == 20000.0 and q2[0]["unit"] == "crore" and q2[0]["kind"] == "business"
    assert q2[0]["basis"] == "consolidated" and q2[0]["total_basis"] == "segments add to the printed total" and q2[0]["page"] == 1
    assert q2[0]["quote"].startswith("a) Banking") and round(sum(r["share"] for r in q2), 1) == 100.0
    assert {r["period"] for r in rows} == {"Q2 FY27", "Q1 FY27", "Q2 FY26", "FY26"}           # the six months is neither a quarter nor a year
    fy = [r for r in rows if r["annual"]]
    assert fy[0]["period_end"] == date(2026, 3, 31) and fy[0]["revenue"] == 74000.0


GEO = """ABC Technologies Limited
Consolidated results for the quarter ended December 31, 2026 (Rs million)
Particulars Three months ended Nine months ended Year ended
December 31, 2026 September 30, 2026 December 31, 2025 December 31, 2026 December 31, 2025 March 31, 2026
Segment Revenue
Americas 1 30,000.5 29,000.0 27,500.0 88,000.0 80,000.0 108,000.0
Americas 2 25,000.0 24,500.0 23,000.0 73,000.0 68,000.0 92,000.0
Europe 20,000.0 21,000.0 19,000.0 61,000.0 57,000.0 76,000.0
APMEA 8,000.0 8,200.0 7,900.0 24,000.0 23,000.0 31,000.0
Total 83,000.5 82,700.0 77,400.0 246,000.0 228,000.0 307,000.0
Segment Result
"""


def test_a_geography_table_keeps_the_numbered_market_names_and_converts_millions_to_crore():
    rows, checks = SG.read([GEO], date(2027, 1, 15))
    assert checks == {}
    q3 = [r for r in rows if r["period"] == "Q3 FY27"]
    assert q3[0]["segment"] == "Americas 1" and q3[0]["kind"] == "geography" and q3[0]["revenue_cr"] == 3000.05
    assert q3[0]["unit"] == "million" and [r["segment"] for r in q3][-1] == "APMEA"


INTER = HEAD_Q2.replace("Rs in crore", "Rs in lakh") + """Segment Revenue
(a) IT and Business Services 7,000 6,900 6,500 13,900 12,800 26,000
(b) Engineering and R&D Services 2,000 1,950 1,800 3,950 3,600 7,300
(c) Software 1,500 1,400 1,300 2,900 2,600 5,400
Less: Inter Segment Revenue 500 450 400 950 800 1,700
Revenue from Operations 10,000 9,800 9,200 19,800 18,200 37,000
Segment Results
"""


def test_inter_segment_revenue_is_taken_off_before_the_segments_are_checked_against_revenue():
    rows, checks = SG.read([INTER], date(2026, 10, 15))
    assert checks == {}
    q = [r for r in rows if r["period"] == "Q2 FY27"]
    assert len(q) == 3 and q[0]["total_basis"] == "segments add to revenue from operations after inter-segment revenue"
    assert q[0]["revenue_cr"] == 70.0 and q[0]["unit"] == "lakh"                   # lakh / 100 = crore
    assert q[0]["share"] == round(100 * 7000 / 10500, 2)                            # a share of the sum of the segments, never of revenue


def test_a_table_running_over_two_pages_takes_its_dates_from_the_earlier_page():
    p1 = HEAD_Q2 + "Revenue from operations 40,000 39,000 36,000 79,000 72,000 148,000\nNet profit 8,000 7,800 7,100 15,800 14,200 29,000\n"
    p2 = """Segment information
Segment revenue
Banking, Financial Services and Insurance 20,000 19,500 18,000 39,500 35,800 74,000
Consumer Business 20,000 19,500 18,000 39,500 36,200 74,000
Total 40,000 39,000 36,000 79,000 72,000 148,000
Segment results
"""
    rows, checks = SG.read([p1, p2], date(2026, 10, 9))
    assert checks == {} and {r["page"] for r in rows} == {2} and len([r for r in rows if r["period"] == "Q2 FY27"]) == 2


def test_rows_whose_cells_the_pdf_put_on_lines_of_their_own_and_a_wrapped_label_are_joined():
    page = HEAD_Q2 + """Segment Revenue
Banking, Financial Services
and Insurance 20,000 19,500 18,000 39,500 35,800 74,000
Consumer Business
20,000 19,500 18,000
39,500 36,200 74,000
Total 40,000 39,000 36,000 79,000 72,000 148,000
"""
    rows, checks = SG.read([page], date(2026, 10, 9))
    q = [r["segment"] for r in rows if r["period"] == "Q2 FY27"]
    assert checks == {} and q == ["Banking, Financial Services and Insurance", "Consumer Business"]


def test_segments_that_do_not_add_up_are_never_kept():
    bad = VERTICALS.replace("Total 40,000 39,000", "Total 41,000 39,000")
    rows, checks = SG.read([bad], date(2026, 10, 9))
    assert not [r for r in rows if r["period"] == "Q2 FY27"] and checks == {"segments do not add to the total": 1}
    assert [r for r in rows if r["period"] == "Q1 FY27"]                            # the other columns still add up


def test_no_dates_one_segment_a_short_row_and_an_open_block_are_counted_not_guessed():
    assert SG.read(["Segment revenue\nA 1 2 3\nB 4 5 6\nTotal 5 7 9\n"], None) == ([], {"no column dates": 1})
    one = HEAD_Q2 + "Segment revenue\nCement 4,000 3,900 3,700 7,900 7,300 15,000\nTotal 4,000 3,900 3,700 7,900 7,300 15,000\n"
    assert SG.read([one], None) == ([], {"one segment": 1})
    short = HEAD_Q2 + "Segment revenue\nCement 4,000 3,900 3,700\nPaint 1,000 900 800 1,700 1,500 3,000\nTotal 5,000 4,800 4,500\n"
    assert SG.read([short], None) == ([], {"figures do not match the columns": 1})
    open_ = HEAD_Q2 + "Segment revenue\nCement 4,000 3,900 3,700 7,900 7,300 15,000\nPaint 1,000 900 800 1,700 1,500 3,000\n"
    assert SG.read([open_], None) == ([], {"block not closed": 1})


def test_the_consolidated_block_is_kept_over_the_standalone_one_for_the_same_period():
    standalone = HEAD_Q2.replace("Consolidated", "Standalone") + """Segment revenue
Banking 15,000 14,500 13,000 29,500 26,000 55,000
Retail 5,000 4,500 4,000 9,500 8,000 17,000
Total 20,000 19,000 17,000 39,000 34,000 72,000
Segment results
"""
    rows, _ = SG.read([standalone, VERTICALS], date(2026, 10, 9))
    q = [r for r in rows if r["period"] == "Q2 FY27"]
    assert {r["basis"] for r in q} == {"consolidated"} and len(q) == 4


def test_a_march_quarter_gives_the_quarter_and_both_full_years():
    head = """Statement of Consolidated Audited Financial Results for the quarter and year ended March 31, 2027 (Rs crore)
Quarter ended Year ended
31.03.2027 31.12.2026 31.03.2026 31.03.2027 31.03.2026
"""
    page = head + """Segment revenue
India 600 580 550 2,300 2,100
USA 400 420 450 1,700 1,900
Total 1,000 1,000 1,000 4,000 4,000
Segment results
"""
    rows, checks = SG.read([page], date(2027, 4, 20))
    assert checks == {}
    got = {(r["period"], r["segment"]): r["share"] for r in rows}
    assert got[("Q4 FY27", "India")] == 60.0 and got[("FY27", "India")] == 57.5 and got[("FY26", "USA")] == 47.5
    assert {r["kind"] for r in rows} == {"geography"}
    assert [r for r in rows if r["period"] == "Q4 FY27"][0]["annual"] is False


def test_unit_words_and_place_names():
    assert SG.unit_of("(Rs in crore)") == ("crore", 1.0) and SG.unit_of("Rs. in Lakhs") == ("lakh", 0.01)
    assert SG.unit_of("All amounts in Rs million") == ("million", 0.1) and SG.unit_of("no unit here") == (None, None)
    assert SG.unit_of("Rs crore ... Rs lakh") == (None, None)                     # two units named: not clear
    assert SG.kind_of(["North America", "Europe", "India", "Rest of the World"]) == "geography"
    assert SG.kind_of(["Banking", "Retail", "Europe"]) == "business"


def test_a_hostile_line_is_read_in_linear_time():
    import time
    junk = HEAD_Q2 + "Segment revenue\n" + ("1 " * 60000) + "x\nTotal 1 2 3 4 5 6\n"
    t = time.perf_counter()
    SG.read([junk], None)
    assert time.perf_counter() - t < 1.0


# ---------------------------------------------------------------------------------------------------- the table and its reasons (pure)
from finlit.kpireg import mix as MX  # noqa: E402


def _rows(link, filed, page=VERTICALS):
    rows, _ = SG.read([page], filed)
    return [dict(r, link=link, filed=filed) for r in rows]


def test_the_table_gives_each_segment_five_quarters_with_their_source_or_reason():
    vals = _rows("https://x/q2.pdf", date(2026, 10, 9))
    docs = [{"link": "https://x/q2.pdf", "kind": "Results filing", "filed": date(2026, 10, 9), "title": "Q2"},
            {"link": "https://x/q4.pdf", "kind": "Results filing", "filed": date(2026, 4, 10), "title": "Q4"}]
    t = MX.mix_table("XYZ", vals, docs, {"https://x/q2.pdf": "rules"}, date(2026, 12, 21))
    b = t["mix"]["business"]
    assert b["quarters"] == ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26", "Q2 FY26"] and b["years"] == ["FY26"]
    first = b["segments"][0]
    assert first["segment"] == "Banking, Financial Services and Insurance" and first["quarters"][0]["share"] == 50.0
    assert first["quarters"][0]["document"] == {"kind": "Results filing", "filed": "2026-10-09", "page": 1, "link": "https://x/q2.pdf"}
    assert first["quarters"][0]["shareText"] == "50.0%" and first["quarters"][0]["src"]["page"] == 1
    assert first["quarters"][2]["reason"] == "not_read" and first["quarters"][3]["reason"] == "no_document"   # Q4 kept, not read; Q3 none
    assert first["quarters"][4]["share"] is not None                                                          # Q2 FY26 from the Q2 FY27 filing
    assert first["years"][0]["period"] == "FY26" and first["years"][0]["share"] == round(100 * 74000 / 148000, 2)
    assert "never 0" not in str(t) and all(c.get("share") != 0 for s in b["segments"] for c in s["quarters"])
    assert t["missing"]["geography"]["reason"] == "not_printed" and "annual report" in t["missing"]["geography"]["why"]


def test_a_segment_one_quarter_does_not_name_says_so_and_the_newest_filing_wins():
    old = _rows("https://x/q1.pdf", date(2026, 7, 10), VERTICALS.replace("Consumer Business", "Retail and Consumer"))
    new = _rows("https://x/q2.pdf", date(2026, 10, 9))
    t = MX.mix_table("XYZ", old + new, [], {}, date(2026, 12, 21))
    segs = {s["segment"]: s for s in t["mix"]["business"]["segments"]}
    assert segs["Consumer Business"]["quarters"][0]["share"] == 25.0
    # Q2 FY27 is printed only by the newer filing, which names Consumer Business: Retail and Consumer has no Q2 FY27 figure
    assert segs["Retail and Consumer"]["quarters"][0]["reason"] == "segment_not_printed"
    assert segs["Consumer Business"]["quarters"][1]["document"]["link"] == "https://x/q2.pdf"


def test_no_filing_kept_or_not_read_gives_the_reason_for_both_kinds():
    t = MX.mix_table("XYZ", [], [], {}, date(2026, 12, 21))
    assert t["mix"] == {} and t["missing"]["business"]["reason"] == "no_document" and t["missing"]["geography"]["reason"] == "no_document"
    docs = [{"link": "https://x/q2.pdf", "kind": "Results filing", "filed": date(2026, 10, 9)}]
    t = MX.mix_table("XYZ", [], docs, {"https://x/q2.pdf": "rules"}, date(2026, 12, 21))
    assert t["missing"]["business"]["reason"] == "not_printed" and "one reportable segment" in t["missing"]["business"]["why"]


# ---------------------------------------------------------------------------------------------------- the job and the routes (database)
import json  # noqa: E402
import socket  # noqa: E402

import pytest  # noqa: E402

from test_auth import app, new_client  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401

ZZ = ("ZZMIXA", "ZZMIXB")


@pytest.fixture
async def unseed889(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("company_segment_values", "company_segment_reads", "document_pages", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - test constants


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("unseed889")(f))


async def _seed(st):
    async with st.pool.acquire() as c:
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING",
                            [("ZZMIXA", "ZZ Mix A"), ("ZZMIXB", "ZZ Mix B")])
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, 'Results filing', $3, $4, $5::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", [
                                ("https://x/zzmixa-q2.pdf", "ZZMIXA", "Q2 FY27 results", date(2026, 10, 9), json.dumps(["cover", VERTICALS])),
                                ("https://x/zzmixb-q2.pdf", "ZZMIXB", "Q2 FY27 results", date(2026, 10, 20), json.dumps(["one segment only"])),
                            ])


@pg
async def test_the_job_reads_results_filings_by_rules_once_and_never_calls_out(store, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    await _seed(store)
    assert await MX.has_work(store) is True
    res = await MX.run(store, limit=5000)
    assert res["read"] >= 2 and res["withSegments"] >= 1 and res["byKind"].get("business", 0) >= 16
    async with store.pool.acquire() as c:
        n = await c.fetchval("SELECT count(*) FROM company_segment_values WHERE symbol = 'ZZMIXA'")
        st = dict(await c.fetch("SELECT link, status FROM company_segment_reads WHERE symbol = ANY($1::text[])", list(ZZ)))
        pg2 = await c.fetchval("SELECT min(page) FROM company_segment_values WHERE symbol = 'ZZMIXA'")
    assert n == 16 and pg2 == 2 and st == {"https://x/zzmixa-q2.pdf": "ok", "https://x/zzmixb-q2.pdf": "none"}
    assert await MX.has_work(store) is False                                     # nothing read twice
    assert (await MX.run(store))["read"] == 0


@pg
async def test_the_public_route_gives_the_mix_and_the_reader_counts(app):  # noqa: F811
    st = app.state.store
    await _seed(st)
    await MX.run(st, limit=5000)
    async with new_client(app) as out:                                           # a visitor: the filings are the same for everyone
        r = await out.get("/api/company-mix/ZZMIXA")
        assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
        b = r.json()
        assert b["name"] == "ZZ Mix A" and "not a recommendation" in b["disclaimer"]
        seg = b["mix"]["business"]["segments"][0]
        q = {c["period"]: c for c in seg["quarters"]}
        assert seg["segment"].startswith("Banking") and q["Q2 FY27"]["share"] == 50.0 and q["Q2 FY27"]["document"]["page"] == 2
        assert b["missing"]["geography"]["reason"] == "not_printed"
        zb = (await out.get("/api/company-mix/ZZMIXB")).json()
        assert zb["mix"] == {} and zb["missing"]["business"]["reason"] == "not_printed"
        assert (await out.get("/api/company-mix/bad%20sym")).status_code == 400
        rd = (await out.get("/api/company-mix/reader")).json()
        assert rd["reader"] == SG.READER and rd["files"].get("ok", 0) >= 1 and rd["rows"]["business"]["companies"] >= 1


# ---------------------------------------------------------------------------------------------------- part 2: the annual report's geography
AR_GEO = """Notes to Consolidated Financial Statements
for the year ended March 31, 2026
(All amounts are in Rs crore, except where otherwise stated)
45 SEGMENT INFORMATION
The Group has one business segment. The geographic information analyses the Group's revenues by the location of the customer.
Geographical information
a) Revenue from external customers
Particulars For the year ended March 31, 2026 For the year ended March 31, 2025
India 3,600.0 3,400.0
USA 14,500.0 14,000.0
Europe 9,200.0 7,500.0
Rest of the world 4,400.0 4,100.0
31,700.0 29,000.0
b) Non-current assets
India 9,000.0 8,000.0
USA 2,000.0 1,900.0
"""


def test_the_annual_report_geography_gives_both_years_with_shares_and_the_page():
    rows, checks = SG.read_annual(["cover", AR_GEO], date(2026, 7, 20))
    assert checks == {}
    fy26 = [r for r in rows if r["period"] == "FY26"]
    assert [r["segment"] for r in fy26] == ["USA", "Europe", "Rest of the world", "India"]               # largest first
    assert fy26[0]["share"] == round(100 * 14500 / 31700, 2) and fy26[0]["annual"] is True and fy26[0]["kind"] == "geography"
    assert fy26[0]["page"] == 2 and fy26[0]["total_basis"] == "geographies add to the printed total" and fy26[0]["revenue_cr"] == 14500.0
    assert fy26[0]["basis"] == "consolidated"
    assert {r["period"] for r in rows} == {"FY26", "FY25"} and not any(r["segment"].startswith("India") and r["revenue"] == 9000.0 for r in rows)


def test_annual_geography_that_does_not_add_up_or_names_businesses_is_not_kept():
    bad = AR_GEO.replace("31,700.0 29,000.0", "31,900.0 29,000.0")
    rows, checks = SG.read_annual([bad], None)
    assert {r["period"] for r in rows} == {"FY25"} and checks == {"geographies do not add to the total": 1}
    biz = AR_GEO.replace("India 3,600.0", "Formulations 3,600.0").replace("USA 14,500.0", "API 14,500.0").replace("Europe 9,200.0", "Biosimilars 9,200.0")
    assert SG.read_annual([biz], None)[0] == []
    assert SG.read_annual(["Geographical information\nIndia 1 2\nUSA 3 4\n"], None) == ([], {"no year columns": 1})


def test_year_range_heads_and_an_india_outside_india_split():
    page = """Standalone financial statements (Rs in lakh)
Information about geographical areas
Revenue from operations 2025-26 2024-25
Within India 60,000 55,000
Outside India 40,000 45,000
Total 1,00,000 1,00,000
Major customers
"""
    rows, checks = SG.read_annual([page], date(2026, 8, 1))
    assert checks == {} and [(r["period"], r["segment"], r["share"]) for r in rows if r["period"] == "FY26"] == [("FY26", "Within India", 60.0), ("FY26", "Outside India", 40.0)]
    assert rows[0]["unit"] == "lakh" and rows[0]["basis"] == "standalone"


def test_the_table_shows_the_annual_geography_by_year_beside_the_quarterly_business_mix():
    biz = _rows("https://x/q2.pdf", date(2026, 10, 9))
    ar, _ = SG.read_annual([AR_GEO], date(2026, 7, 20))
    geo = [dict(r, link="https://x/ar26.pdf", filed=date(2026, 7, 20), kind_doc="Annual report") for r in ar]
    t = MX.mix_table("XYZ", biz + geo, [], {}, date(2026, 12, 21))
    g = t["mix"]["geography"]
    assert g["quarters"] == [] and g["years"] == ["FY26", "FY25"] and g["from"] == ["Annual report"]
    assert [s["segment"] for s in g["segments"]][0] == "USA" and g["segments"][0]["quarters"] == []
    y = g["segments"][0]["years"][0]
    assert y["document"]["kind"] == "Annual report" and y["src"]["kind"] != "results" and y["share"] == round(100 * 14500 / 31700, 2)
    assert "geography" not in t["missing"] and t["mix"]["business"]["from"] == ["Results filing"]


@pg
async def test_the_job_reads_an_annual_report_with_the_annual_reader(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as c:
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'ZZMIXA', 'Annual report', 'AR 2025-26', $2, "
                        "$3::jsonb) ON CONFLICT (link) DO NOTHING", "https://x/zzmixa-ar26.pdf", date(2026, 7, 20), json.dumps(["cover", AR_GEO]))
    res = await MX.run(store, limit=5000)
    assert res["byKind"].get("geography", 0) >= 8
    async with store.pool.acquire() as c:
        r = await c.fetchrow("SELECT reader, status FROM company_segment_reads WHERE link = 'https://x/zzmixa-ar26.pdf'")
        g = await c.fetch("SELECT kind_doc, period, annual FROM company_segment_values WHERE link = 'https://x/zzmixa-ar26.pdf'")
    assert dict(r) == {"reader": SG.READER_AR, "status": "ok"} and {x["kind_doc"] for x in g} == {"Annual report"} and all(x["annual"] for x in g)
    assert await MX.has_work(store) is False
