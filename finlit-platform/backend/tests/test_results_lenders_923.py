"""Task #923 step 1b (A13): the results reader reads a bank's and a lender's results filing with the lender readers (kpireg/bank_pl.py,
kpireg/nbfc_pl.py) by the company's NSE industry, in the same table shape the store keeps; every other company is read by pl.read as before.
A lender's filing carries its own reader version, so a new lender reader reads only the lenders' filings again."""
import asyncio
import json
from pathlib import Path

import pytest

from finlit.kpireg import bank_pl as BPL
from finlit.kpireg import nbfc_pl as NPL
from finlit.resultsread import pl
from finlit.resultsread import store as RS
from test_bank_pl_923 import FILED, HEAD, ROWS
from test_integration import store  # noqa: F401
from test_results_store_923 import _JobConn, _JobStore

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
LT_PAGES = json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


def test_each_industry_has_its_reader_version_and_the_lenders_extend_the_common_one():
    assert RS.reader_for("Banks") == f"{RS.JOB_READER}+{BPL.READER}" and RS.reader_for("Finance") == f"{RS.JOB_READER}+{NPL.READER}"
    assert RS.reader_for("IT - Software") == RS.reader_for(None) == RS.JOB_READER
    assert len({RS.reader_for(i) for i in ("Banks", "Finance", None)}) == 3


def test_a_banks_filing_is_read_by_the_bank_format_in_the_stores_table_shape():
    tabs = RS.tables_for("Banks", [HEAD + ROWS], FILED)
    assert tabs and {t["reader"] for t in tabs} == {BPL.READER}
    q = max((c for c in tabs[0]["columns"] if c["kind"] == "Q"), key=lambda c: c["periodEnd"])
    assert q["periodEnd"] == "2026-09-30" and q["row"]                          # what the store keeps: the row, FinEdge's bank fields in rupees
    assert pl.read([HEAD + ROWS]) == [] or all(t["reader"] != BPL.READER for t in pl.read([HEAD + ROWS]))


def test_any_other_company_and_a_finance_company_filing_division_ii_are_read_by_pl_read():
    assert RS.tables_for("Construction", LT_PAGES) == pl.read(LT_PAGES)
    assert NPL.nbfc_tables(LT_PAGES) == []                                     # no Division III table in it
    assert RS.tables_for("Finance", LT_PAGES) == pl.read(LT_PAGES) != []        # a holding company: read as before, never lost


class _LenderJobConn(_JobConn):
    async def execute(self, sql, *a):
        if sql.startswith("INSERT INTO filing_statement_reads"):
            self.reads[a[0]] = {"status": a[3], "kept": a[4], "dropped": a[5], "reader": a[2]}
            return
        return await super().execute(sql, *a)


def test_the_job_records_each_filing_with_its_industrys_reader_version():
    c = _LenderJobConn([{"link": "fin-sep-2026", "symbol": "ZZFIN", "filed": FILED, "industry": "Finance"},
                        {"link": "lt-sep-2026", "symbol": "LT", "filed": FILED, "industry": "Construction"}])
    res = asyncio.run(RS.run(_JobStore(c), max_minutes=2, limit=10, batch=5))
    assert res["read"] == 2 and res["failed"] == 0
    assert c.reads["fin-sep-2026"]["reader"] == RS.JOB_READER_NBFC and c.reads["lt-sep-2026"]["reader"] == RS.JOB_READER
    assert c.reads["fin-sep-2026"]["status"] == c.reads["lt-sep-2026"]["status"] == "ok"   # the Division II pages still give their rows


@pytest.mark.integration
async def test_the_pending_query_runs_on_postgres_and_reads_a_lenders_filing_again_only_for_its_own_version(store):  # noqa: F811
    links = ["https://x/zzbank-q2.pdf", "https://x/zzit-q2.pdf"]
    async with store.pool.acquire() as c:
        try:
            await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                                "VALUES ($1, 'x', 'x', $2, $3, 'test', 1) ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry",
                                [("ZZ923BANK", "Banks", "Private Sector Bank"), ("ZZ923IT", "IT - Software", "Computers - Software & Consulting")])
            await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, 'r', $4, '[]'::jsonb) "
                                "ON CONFLICT (link) DO NOTHING", [(links[0], "ZZ923BANK", RS.KIND, FILED), (links[1], "ZZ923IT", RS.KIND, FILED)])
            # both read by the common version: the bank's is pending again (its version adds the bank reader), the IT company's is not
            await c.executemany("INSERT INTO filing_statement_reads (link, symbol, reader, status, kept, dropped, not_read, read_at) "
                                "VALUES ($1, $2, $3, 'none', 0, 0, '{}'::jsonb, now()) ON CONFLICT (link) DO UPDATE SET reader = EXCLUDED.reader",
                                [(links[0], "ZZ923BANK", RS.JOB_READER), (links[1], "ZZ923IT", RS.JOB_READER)])
            rows = await c.fetch(f"SELECT d.link, c.industry {RS.PENDING} AND d.symbol LIKE 'ZZ923%' ORDER BY d.link LIMIT $3",   # nosec B608
                                 RS.KIND, RS.JOB_READER, 10, RS.JOB_READER_BANK, RS.JOB_READER_NBFC)
            assert [(r["link"], r["industry"]) for r in rows] == [(links[0], "Banks")]
            await c.execute("UPDATE filing_statement_reads SET reader = $2 WHERE link = $1", links[0], RS.JOB_READER_BANK)
            rows = await c.fetch(f"SELECT d.link {RS.PENDING} AND d.symbol LIKE 'ZZ923%' LIMIT $3",   # nosec B608
                                 RS.KIND, RS.JOB_READER, 10, RS.JOB_READER_BANK, RS.JOB_READER_NBFC)
            assert rows == []
        finally:
            await c.execute("DELETE FROM filing_statement_reads WHERE link = ANY($1::text[])", links)
            await c.execute("DELETE FROM document_pages WHERE link = ANY($1::text[])", links)
            await c.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ923%'")


# ------------------------------------------------------------------------------------------- insurers (kpireg/insurer_pl.py)
def test_an_insurers_filing_is_read_by_irdais_formats_with_its_own_reader_version():
    from finlit.kpireg import insurer_pl as IPL
    from test_insurer_pl_923 import FILED as IFILED, GENERAL, GHEAD, HEAD as IHEAD, LIFE
    assert RS.reader_for("Insurance") == RS.JOB_READER_INS == f"{RS.JOB_READER}+{IPL.READER}"
    assert len({RS.reader_for(i) for i in ("Banks", "Finance", "Insurance", None)}) == 4
    for pages in ([IHEAD + LIFE], [GHEAD + GENERAL]):
        tabs = RS.tables_for("Insurance", pages, IFILED)
        assert tabs and {t["reader"] for t in tabs} == {IPL.READER}
        q = max((c for c in tabs[0]["columns"] if c["kind"] == "Q"), key=lambda c: c["periodEnd"])
        assert q["periodEnd"] == "2026-09-30" and q["row"]["profitLossAfterTaxAndExtraordinaryItems"] > 0
    # an insurance company without IRDAI's formats (a broker, a claims administrator) is read by pl.read as before, never lost
    assert RS.tables_for("Insurance", LT_PAGES) == pl.read(LT_PAGES) != []


@pytest.mark.integration
async def test_the_pending_query_reads_an_insurers_filing_again_only_for_the_insurer_version(store):  # noqa: F811
    links = ["https://x/zzins-q2.pdf"]
    async with store.pool.acquire() as c:
        try:
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ('ZZ923INS', 'x', 'x', 'Insurance', 'Life Insurance', 'test', 1) ON CONFLICT (symbol) DO UPDATE SET "
                            "industry = EXCLUDED.industry")
            await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'ZZ923INS', $2, 'r', $3, '[]'::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", links[0], RS.KIND, FILED)
            await c.execute("INSERT INTO filing_statement_reads (link, symbol, reader, status, kept, dropped, not_read, read_at) "
                            "VALUES ($1, 'ZZ923INS', $2, 'none', 0, 0, '{}'::jsonb, now()) ON CONFLICT (link) DO UPDATE SET reader = EXCLUDED.reader",
                            links[0], RS.JOB_READER)
            q = f"SELECT d.link, c.industry {RS.PENDING} AND d.symbol LIKE 'ZZ923%' LIMIT $3"   # nosec B608 - a constant fragment
            rows = await c.fetch(q, RS.KIND, RS.JOB_READER, 10, RS.JOB_READER_BANK, RS.JOB_READER_NBFC)
            assert [(r["link"], r["industry"]) for r in rows] == [(links[0], "Insurance")]
            await c.execute("UPDATE filing_statement_reads SET reader = $2 WHERE link = $1", links[0], RS.JOB_READER_INS)
            assert await c.fetch(q, RS.KIND, RS.JOB_READER, 10, RS.JOB_READER_BANK, RS.JOB_READER_NBFC) == []
        finally:
            await c.execute("DELETE FROM filing_statement_reads WHERE link = ANY($1::text[])", links)
            await c.execute("DELETE FROM document_pages WHERE link = ANY($1::text[])", links)
            await c.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ923%'")
