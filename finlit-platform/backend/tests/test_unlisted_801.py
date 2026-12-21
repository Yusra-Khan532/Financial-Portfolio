"""Task #801 (FinLit AI plan A12b part 3, part of #790): unlisted companies' figures from the offer documents they file with SEBI.

The reader reads only the SEBI-prescribed "Summary of Restated ... Financial Information" of each draft abridged prospectus. Proved on five real
documents recorded on 18 Dec 2026: three read (Razorpay Software, MSEDCL, NLC India Renewables: three column layouts, row and section units,
labels that wrap, a table that runs onto the next page), two refused for a stated reason (Navi: no unit in the section; South Eastern
Coalfields: its table has no text). A document whose first pages do not name the company is refused; the CIN printed on its first page fills a
company's empty CIN (MCA refuses automated readers).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from finlit.unlisted import job as J
from finlit.unlisted import store as S
from finlit.unlisted.readers import sebi
from finlit.world.adapters.base import BadAnswer
from finlit.world.adapters.http import Http
from test_integration import store  # noqa: F401
from test_unlisted_791 import _fresh
from test_unlisted_797 import _pdf

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "unlisted"
AP = {k: (FIX / f"sebi_ap_{k}.txt").read_text().split("\n\f\n") for k in ("razorpay", "msedcl", "nlcir", "navi", "secl_mislinked")}
NAMES = {"razorpay": "Razorpay Software Limited", "msedcl": "Maharashtra State Electricity Distribution Company Limited",
         "nlcir": "NLC India Renewables Limited", "navi": "Navi Limited", "secl_mislinked": "South Eastern Coalfields Limited"}
LINK = "https://www.sebi.gov.in/sebi_data/commondocs/dec-2026/x_p.pdf"


def _read(k: str):
    return {(f.measure, f.period): f for f in sebi.parse(AP[k], k, LINK, company=NAMES[k])}


def test_the_listing_gives_each_filer_and_its_abridged_prospectus():
    got = dict(sebi.listing((FIX / "sebi_list.html").read_text()))
    assert got["Razorpay Software Limited"].endswith("Razorpay%20Software%20Limited-p_p.pdf")
    assert "Maharashtra State Electricity Distribution Company Limited" in got           # "...Limited- DRHP": the suffix is cut
    assert "South Eastern Coalfields Limited" in got and "Carlsberg India Limited" in got
    assert all(u.startswith("https://www.sebi.gov.in/sebi_data/commondocs/") for u in got.values())


def test_periods_from_each_column_layout():
    assert [p for p, _ in sebi.periods("Particulars Units As at and for the six months ended September 30, 2026# As at and for six months "
                                       "ended September 30, 2025# As at and for the Financial Year ended 2026 As at and for the Financial "
                                       "Year 2025 As at and for the Financial Year 2024")] == [
        "six months ended September 30, 2026", "six months ended September 30, 2025", "financial year ended March 31, 2026",
        "financial year ended March 31, 2025", "financial year ended March 31, 2024"]
    grouped = sebi.periods("S. No. Metric As of September 30, As of March 31, 2026 2025 2026 2025 2024")
    assert [d for _, d in grouped] == [date(2026, 9, 30), date(2025, 9, 30), date(2026, 3, 31), date(2025, 3, 31), date(2024, 3, 31)]
    assert grouped[0][0] == "period ended September 30, 2026"                          # the headings do not say six months: not claimed
    assert sebi.periods("Particulars three-month period ended June 30, 2026 Financial Year ended March 31, 2026")[0][0] == \
        "three months ended June 30, 2026"


def test_razorpay_row_units_and_wrapped_labels():
    r = _read("razorpay")
    assert r[("revenue_from_operations_interim", "six months ended September 30, 2026")].value == Decimal("24079.65")
    assert r[("revenue_from_operations", "financial year ended March 31, 2024")].value == Decimal("22961.88")
    assert r[("profit_after_tax", "financial year ended March 31, 2025")].value == Decimal("-12252.50")      # "(12,252.50)"
    assert r[("net_worth", "as at March 31, 2026")].value == Decimal("28062.02")                          # a balance: "as at"
    f = r[("ebitda", "financial year ended March 31, 2025")]
    assert f.value == Decimal("-11628.38") and f.unit == "rupees million" and f.page == 8 and f.source_kind == "offer_document"
    assert "EBITDA" in f.quote and "(11,628.38)" in f.quote
    # the segment rows ("Revenue from operations - India B2B Segment") are not the company's revenue
    assert r[("revenue_from_operations", "financial year ended March 31, 2026")].value == Decimal("44007.33")


def test_msedcl_three_months_and_a_table_that_runs_onto_the_next_page():
    r = _read("msedcl")
    assert r[("revenue_from_operations_interim", "three months ended June 30, 2026")].value == Decimal("380835.31")
    assert r[("profit_after_tax", "financial year ended March 31, 2024")].value == Decimal("-45677.17")
    assert r[("total_borrowings", "as at March 31, 2025")].value == Decimal("906641.60")                   # on the section's second page
    assert r[("net_worth", "as at June 30, 2026")].unit == "rupees million"                                 # "(₹ in million, unless specified)"


def test_nlc_india_renewables_full_dates_and_empty_cells():
    r = _read("nlcir")
    assert r[("profit_after_tax_interim", "six months ended September 30, 2026")].value == Decimal("1516.08")
    assert ("revenue_from_operations_interim", "six months ended September 30, 2025") not in r                     # printed "-": nothing stored
    assert r[("total_borrowings", "as at September 30, 2026")].value == Decimal("33246.47")


def test_documents_these_rules_cannot_read_are_refused():
    with pytest.raises(BadAnswer, match="no unit"):
        sebi.parse(AP["navi"], "navi", LINK, company=NAMES["navi"])                                       # never assumed
    with pytest.raises(BadAnswer):
        sebi.parse(AP["secl_mislinked"], "secl", LINK, company=NAMES["secl_mislinked"])                   # its table has no text
    with pytest.raises(BadAnswer, match="do not name"):
        sebi.parse(AP["razorpay"], "x", LINK, company="South Eastern Coalfields Limited")


def test_every_figure_passes_the_store_rules():
    for k in ("razorpay", "msedcl", "nlcir"):
        for f in sebi.parse(AP[k], k, LINK, company=NAMES[k]):
            assert S.refusal(f, {"status": "unlisted"}) is None


def test_the_cin_printed_on_the_first_page():
    assert sebi.cin(AP["msedcl"], NAMES["msedcl"]) == "U40109MH2005SGC153645"
    assert sebi.cin(AP["secl_mislinked"], NAMES["secl_mislinked"]) == "U10102CT1985GOI003161"
    assert sebi.cin(AP["msedcl"], "Some Other Company Limited") is None


def test_the_job_family_and_the_register():
    assert "sebi" in {f.name for f in J.BUILT} and "offer_documents" not in J.NOT_BUILT
    names = S.source_names(S.load_register(), "sebi")
    for n in ("Razorpay Software Limited", "Maharashtra State Electricity Distribution Company Limited", "NLC India Renewables Limited",
              "South Eastern Coalfields Limited"):
        assert S.norm(n) in names
    reg = {c["key"]: c for c in S.load_register()["companies"]}
    assert all("ipo_candidate" in reg[k]["ownership"] for k in names.values())                           # filing proves it


@pg
async def test_the_job_reads_new_filings_once_stores_cins_and_never_downloads_a_refused_one_again(store):  # noqa: F811
    await _fresh(store)
    listed = sebi.listing((FIX / "sebi_list.html").read_text())
    docs = {listed[i][1]: k for i, k in ((1, "razorpay"), (2, "msedcl"), (5, "nlcir"), (12, "secl_mislinked"))}
    # reportlab's built-in font has no rupee sign: the test documents write "Rs.", which the unit rule reads the same way
    pdfs = {u: _pdf([p.replace("₹", "Rs.") for p in AP[k]]) for u, k in docs.items()}
    calls: list = []

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        calls.append(u)
        if u.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /js\n")
        if u == sebi.LIST:
            return httpx.Response(200, text=(FIX / "sebi_list.html").read_text())
        if u in pdfs:
            return httpx.Response(200, content=pdfs[u])
        return httpx.Response(404)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    http = Http(client=client, redis=None, gap_s=0, per_run=50)
    out = await J.run(store, http=http, families=["sebi"])
    res = out["families"]["sebi"]
    assert res["state"] == "ok" and res["stored"] > 50 and res["cins"] == 3, res              # at most 3 documents a run
    async with store.pool.acquire() as conn:
        cin = await conn.fetchval("SELECT cin FROM unlisted_company WHERE key = 'msedcl'")
    assert cin == "U40109MH2005SGC153645"
    power = {c["key"]: c for c in await S.figures_for_doc(store.pool, "A-I-power--power")}
    pat = {f["measure"]: f for f in power["msedcl"]["figures"]}
    assert pat["profit_after_tax"]["period"] == "financial year ended March 31, 2026"            # the newest full year, not the stub
    assert pat["profit_after_tax_interim"]["period"] == "three months ended June 30, 2026"

    async def later():
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE unlisted_source SET last_try = last_try - interval '3 days' WHERE family = 'sebi'")
        n = len(calls)
        o = await J.run(store, http=http, families=["sebi"])
        return o["families"]["sebi"], calls[n:]

    # two days later: the other registered filers' documents do not download here (404: asked again another run, never remembered), and
    # South Eastern Coalfields is tried (its table has no text: refused, said why); nothing read before is fetched again
    res2, new_calls = await later()
    assert res2["state"] == "partial"
    assert [u for u in new_calls if u in pdfs] == [listed[12][1]], (res2, new_calls)
    async with store.pool.acquire() as conn:
        why = await conn.fetchval("SELECT why FROM unlisted_source WHERE family = 'sebi'")
    assert "South Eastern Coalfields Limited" in why and "HTTP 404" in why
    async with store.pool.acquire() as conn:
        assert len(await conn.fetchval("SELECT seen_links FROM unlisted_source WHERE family = 'sebi'")) == 4
        assert await conn.fetchval("SELECT cin FROM unlisted_company WHERE key = 'south-eastern-coalfields'") == "U10102CT1985GOI003161"
    # and after that, no document already tried, read or refused, is downloaded again
    _, new_calls = await later()
    assert not any(u in pdfs for u in new_calls)
    await client.aclose()
