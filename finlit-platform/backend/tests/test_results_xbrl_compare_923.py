"""Task #923: the reader's quarter beside the exchange's own XBRL figures for the same filing, line by line, each difference with its cause
(finlit/resultsread/xbrlcmp.py). Pure parts here; the server command is read-only and is only checked for its shape."""
from datetime import date

from finlit.resultsread import xbrl as RX
from finlit.resultsread import xbrlcmp as C
from test_integration import store  # noqa: F401  (fixture)

END = date(2026, 9, 30)


def _xml(facts, unit_decimals="-5"):
    ctx = ('<xbrli:context id="Q"><xbrli:entity><xbrli:identifier scheme="x">A</xbrli:identifier></xbrli:entity>'
           '<xbrli:period><xbrli:startDate>2026-07-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>'
           '<xbrli:context id="H"><xbrli:entity><xbrli:identifier scheme="x">A</xbrli:identifier></xbrli:entity>'
           '<xbrli:period><xbrli:startDate>2026-04-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>'
           '<xbrli:context id="QS"><xbrli:entity><xbrli:identifier scheme="x">A</xbrli:identifier><xbrli:segment>'
           '<xbrldi:explicitMember dimension="in-capmkt:SegmentsAxis">in-capmkt:Seg1</xbrldi:explicitMember></xbrli:segment></xbrli:entity>'
           '<xbrli:period><xbrli:startDate>2026-07-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>'
           '<xbrli:unit id="INR"><xbrli:measure>iso4217:INR</xbrli:measure></xbrli:unit>')
    body = "".join(f'<in-capmkt:{t} contextRef="{c}" unitRef="INR" decimals="{unit_decimals}">{v}</in-capmkt:{t}>' for t, c, v in facts)
    return ('<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" '
            f'xmlns:in-capmkt="http://www.sebi.gov.in/xbrl/2020-03-31/in-capmkt">{ctx}{body}</xbrli:xbrl>').encode()


def _facts(rows, **kw):
    return RX.facts(_xml(rows, **kw))


def test_the_quarter_facts_are_the_ones_for_the_three_months_without_dimensions():
    f = _facts([("RevenueFromOperations", "Q", "1000000000"), ("RevenueFromOperations", "H", "2100000000"),
                ("RevenueFromOperations", "QS", "400000000")])
    got = C.quarter_values(f, END)
    assert got["values"] == {"revenueFromOperations": 1000000000.0}


def test_matching_lines_rounding_and_each_kind_of_difference():
    f = _facts([("RevenueFromOperations", "Q", "1000000000"), ("OtherIncome", "Q", "20030000"), ("ProfitBeforeTax", "Q", "150000000"),
                ("TaxExpense", "Q", "-40000000"), ("FinanceCosts", "Q", "5000000"), ("EmployeeBenefitExpense", "Q", "70000000"),
                ("SomethingNewInTheTaxonomy", "Q", "1")])
    row = {"revenueFromOperations": 1000000000.0,                 # the same
           "otherIncome": 20000000.0,                             # 2.003 crore printed as 200.00 lakh: within half the PDF's unit
           "profitBeforeTax": 1500000000.0,                       # ten times: a scale slip
           "taxExpense": 40000000.0,                              # the sign
           "financeCosts": 5600000.0,                             # a real difference
           "depreciationAndAmortisation": 9000000.0}              # the XBRL has no such fact
    out = C.compare(row, C.quarter_values(f, END), unit=100000.0)
    by = {d["field"]: d["cause"] for d in out["lines"]}
    assert by == {"revenueFromOperations": "match", "otherIncome": "rounding", "profitBeforeTax": "scale", "taxExpense": "sign",
                  "financeCosts": "disagree", "depreciationAndAmortisation": "missing-in-xbrl", "employeeBenefitExpense": "missing-in-pdf"}
    assert out["unmappedTags"] == ["SomethingNewInTheTaxonomy"]
    assert out["counts"]["match"] == 1 and out["counts"]["disagree"] == 1


def test_eps_compares_in_rupees_per_share_with_two_decimals():
    f = _facts([("BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations", "Q", "12.34")], unit_decimals="2")
    assert C.compare({"eps": 12.34}, C.quarter_values(f, END), unit=100000.0)["lines"][0]["cause"] == "match"
    assert C.compare({"eps": 12.40}, C.quarter_values(f, END), unit=100000.0)["lines"][0]["cause"] == "disagree"


def test_the_listing_row_for_a_filing_is_picked_by_its_period_and_basis():
    rows = [{"toDate": "30-Sep-2026", "consolidated": "Non-Consolidated", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/S.xml"},
            {"toDate": "30-Sep-2026", "consolidated": "Consolidated", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/C.xml"},
            {"toDate": "30-Jun-2026", "consolidated": "Consolidated", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/J.xml"}]
    assert C.pick_xbrl(rows, END, "consolidated") == "https://nsearchives.nseindia.com/corporate/xbrl/C.xml"
    assert C.pick_xbrl(rows, END, "standalone") == "https://nsearchives.nseindia.com/corporate/xbrl/S.xml"
    assert C.pick_xbrl(rows, date(2026, 3, 31), "standalone") is None             # no filing for that period: never the nearest one


def test_the_tag_map_is_marked_unconfirmed_until_the_probe_shows_the_real_tags():
    assert C.TAGMAP_CONFIRMED is False
    assert set(C.TAGMAP.values()) <= {f for _, f, _ in __import__("finlit.resultsread.pl", fromlist=["FIELDS"]).FIELDS if f}


def test_the_worker_command_is_read_only():
    import inspect

    from finlit import worker
    src = inspect.getsource(worker)
    assert "results-reader-xbrl-compare" in src
    body = inspect.getsource(C)
    assert "INSERT" not in body and "UPDATE " not in body and "DELETE" not in body and ".set(" not in body


# ------------------------------------------------------------------------------------------------ the server command, end to end (no network)
import asyncio  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402

import httpx  # noqa: E402

LT = json.loads((Path(__file__).parent / "fixtures" / "results_reader_923" / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


class _Conn:
    def __init__(self, seen):
        self.seen = seen

    async def fetchrow(self, sql, *a):
        self.seen.append(sql)
        if "company_classification" in sql:
            return None                                                  # no classification: read by pl.read
        return {"link": "https://x/lt.pdf", "filed": date(2026, 10, 30)} if a[0] == "LT" else None

    async def fetchval(self, sql, *a):
        self.seen.append(sql)
        return json.dumps(LT)                      # as asyncpg gives a jsonb column without a codec: text


class _Pool:
    def __init__(self, seen):
        self.seen = seen

    def acquire(self):
        conn = _Conn(self.seen)

        class Ctx:
            async def __aenter__(self_):
                return conn

            async def __aexit__(self_, *e):
                return False
        return Ctx()


class _Store:
    def __init__(self):
        self.seen = []
        self.pool = _Pool(self.seen)


async def _nosleep(_):
    return None


def _lt_xml():
    from finlit.resultsread import pl as PL
    tab = next(t for t in PL.read(LT) if t["basis"] == "consolidated")
    col = next(c for c in tab["columns"] if c["kind"] == "Q")
    back = {v: k for k, v in C.TAGMAP.items()}
    rows = [(back[f], "Q", repr(v)) for f, v in col["row"].items() if f in back]
    return _xml(rows), col["row"]


def test_the_command_reads_the_kept_filing_and_compares_it_with_its_xbrl_and_writes_nothing():
    xml, row = _lt_xml()

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(200, json=[{"toDate": "30-Sep-2026", "consolidated": "Consolidated", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/LT_C.xml"}])
        if req.url.path.endswith(".xml"):
            return httpx.Response(200, content=xml)
        return httpx.Response(200, text="home")

    fake = _Store()
    res = asyncio.run(C.run(fake, ["LT", "NOFILING"], budget=20, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep))
    assert res["status"] == "ok" and res["writes"] == 0 and res["tagMapConfirmed"] is False
    lt = res["companies"]["LT"]["consolidated 2026-09-30"]
    assert lt["status"] == "compared" and set(lt["counts"]) == {"match"} and lt["counts"]["match"] == len([f for f in row if f in C.TAGMAP.values()])
    assert res["companies"]["LT"]["standalone 2026-09-30"]["status"] == "no XBRL listed for this period and basis"   # never the other basis's file
    assert res["companies"]["NOFILING"]["status"] == "no filing kept"
    assert all(s.lstrip().upper().startswith("SELECT") for s in fake.seen)


def test_the_command_stops_at_the_first_refusal():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(429)
        return httpx.Response(200, text="home")

    res = asyncio.run(C.run(_Store(), ["LT", "TCS"], budget=20, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep))
    assert res["status"] == "stopped" and "429" in res["stoppedAt"] and "TCS" not in res["companies"]



async def test_the_queries_run_on_the_real_document_pages_table(store):  # noqa: F811
    """The same run on the migrated database (tests/test_integration.py's store): the SQL matches document_pages as it is, and nothing is written."""
    xml, _ = _lt_xml()

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(200, json=[{"toDate": "30-Sep-2026", "consolidated": "Consolidated", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/LT_C.xml"}])
        if req.url.path.endswith(".xml"):
            return httpx.Response(200, content=xml)
        return httpx.Response(200, text="home")

    link = "https://x/lt-923.pdf"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, filed, pages) VALUES ($1, 'LT', 'Results filing', $2, $3::jsonb) "
                           "ON CONFLICT (link) DO NOTHING", link, date(2026, 10, 30), json.dumps(LT))
        before = await conn.fetchval("SELECT md5(string_agg(link || coalesce(filed::text, ''), ',' ORDER BY link)) FROM document_pages")
    try:
        res = await C.run(store, ["LT"], budget=20, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep)
        async with store.pool.acquire() as conn:
            after = await conn.fetchval("SELECT md5(string_agg(link || coalesce(filed::text, ''), ',' ORDER BY link)) FROM document_pages")
        assert after == before
        assert res["companies"]["LT"]["consolidated 2026-09-30"]["status"] == "compared"
        assert set(res["companies"]["LT"]["consolidated 2026-09-30"]["counts"]) == {"match"}
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM document_pages WHERE link = $1", link)


async def test_the_scanned_filings_are_found_by_their_thin_text(store):  # noqa: F811
    """--scans: the companies whose newest kept filing averages under 200 characters a page; an older scan behind a newer text filing is not one."""
    rows = [("https://x/scan-a.pdf", "SCANA", date(2026, 11, 10), ["", "  ", "Page 3"]),
            ("https://x/text-b.pdf", "TEXTB", date(2026, 11, 9), LT),
            ("https://x/scan-c-old.pdf", "TEXTB", date(2026, 8, 1), ["", ""])]
    async with store.pool.acquire() as conn:
        for link, sym, filed, pages in rows:
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, filed, pages) VALUES ($1, $2, 'Results filing', $3, $4::jsonb) "
                               "ON CONFLICT (link) DO NOTHING", link, sym, filed, json.dumps(pages))
    try:
        got = await C.scanned(store, 5)
        assert "SCANA" in got and "TEXTB" not in got
        assert await C.scanned(store, 0) == []
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM document_pages WHERE link = ANY($1::text[])", [r[0] for r in rows])
