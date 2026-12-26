"""Task #923: SME half-year results stored beside the quarters (migration 342): statement "pl_halfyear", only from a half-year table (an SME
filing's H1 / H2 columns; a quarterly filing's six-month column is never stored as one), ending 30 September or 31 March; the quarterly path
reads "pl_quarterly" only, so a half-year never fills a quarter slot. The reader version moves so every kept filing is read again."""
import json
from datetime import date
from pathlib import Path

import pytest

from finlit.resultsread import pl, store as ST
from test_integration import store  # noqa: F401  (fixture)

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
MIG = Path(__file__).resolve().parents[1] / "finlit" / "migrations"
RP = json.loads((FIX / "rajeshpower_h1fy27_stand_LAYOUT_FIXTURE.json").read_text(encoding="utf-8"))
LAKH = 1e5


def _rp_tables():
    return pl.read(RP["pages"])


def test_a_half_year_table_plans_half_year_rows_and_no_quarter():
    rows, changes = ST.plan(_rp_tables(), {"standalone": None, "consolidated": None})
    assert changes == []
    assert {r["statement"] for r in rows} == {"pl_halfyear"}
    assert [(r["period_end"], r["role"]) for r in rows] == [(date(2026, 9, 30), "current"), (date(2026, 3, 31), "comparative"),
                                                           (date(2025, 9, 30), "comparative")]
    assert rows[0]["row"]["revenueFromOperations"] == pytest.approx(92926.09 * LAKH)
    assert all(r["period_end"].month in (3, 9) for r in rows)


def test_a_quarterly_filings_six_month_column_is_never_stored_as_a_half_year():
    (tab,) = pl.read([(FIX / "xyz_q2fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")])
    assert "H1" in [c["kind"] for c in tab["columns"]]
    rows, _ = ST.plan([tab], {"standalone": None, "consolidated": None})
    assert rows and {r["statement"] for r in rows} == {"pl_quarterly"}
    assert [r["period_end"] for r in rows] == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30)]


def test_the_reader_version_moved_so_kept_filings_are_read_again():
    assert pl.READER == "results-pl-4" and ST.JOB_READER.startswith("results-pl-4+")   # 2: half years (342); 3: printed nils; 4: block status


def test_migration_342_widens_the_statement_check_and_holds_half_years_to_their_ends():
    mig = (MIG / "342_filing_halfyears.sql").read_text()
    assert "DROP CONSTRAINT IF EXISTS filing_statement_rows_statement_check" in mig
    assert "'pl_quarterly', 'pl_halfyear', 'bs', 'cf'" in mig


async def test_the_migration_runs_forward_on_a_copy_of_the_schema(store):  # noqa: F811
    """333 then 342 in a scratch schema: a quarterly row kept before stays; a half year is accepted at 30 Sep and 31 Mar only; 342 runs twice."""
    async with store.pool.acquire() as conn:
        await conn.execute("DROP SCHEMA IF EXISTS mig342_copy CASCADE; CREATE SCHEMA mig342_copy")
        try:
            async with conn.transaction():
                await conn.execute("SET LOCAL search_path TO mig342_copy")
                await conn.execute((MIG / "333_filing_statements.sql").read_text())
                ins = ("INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, role, source_link, reader) "
                       "VALUES ($1, 'standalone', $2, $3, '{}'::jsonb, 'current', 'x', 'r')")
                await conn.execute(ins, "OLDQ", "pl_quarterly", date(2026, 6, 30))
                with pytest.raises(Exception):
                    async with conn.transaction():
                        await conn.execute(ins, "SME", "pl_halfyear", date(2026, 9, 30))     # before 342: refused
                await conn.execute((MIG / "342_filing_halfyears.sql").read_text())
                await conn.execute((MIG / "342_filing_halfyears.sql").read_text())          # forward twice: no error
                await conn.execute(ins, "SME", "pl_halfyear", date(2026, 9, 30))
                await conn.execute(ins, "SME", "pl_halfyear", date(2026, 3, 31))
                with pytest.raises(Exception):
                    async with conn.transaction():
                        await conn.execute(ins, "SME", "pl_halfyear", date(2026, 6, 30))     # not a half year's end
                assert await conn.fetchval("SELECT count(*) FROM filing_statement_rows WHERE symbol = 'OLDQ'") == 1
                assert await conn.fetchval("SELECT count(*) FROM filing_statement_rows WHERE statement = 'pl_halfyear'") == 2
        finally:
            await conn.execute("DROP SCHEMA IF EXISTS mig342_copy CASCADE")


async def test_the_real_half_years_round_trip_and_never_fill_a_quarter(store):  # noqa: F811
    sym = "RPHALF923"
    rows, changes = ST.plan(_rp_tables(), {"standalone": None, "consolidated": None})
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM filing_statement_rows WHERE symbol = $1", sym)
        try:
            async with conn.transaction():
                added = await ST.keep(conn, sym, "https://x/rp-h1fy27.pdf", date(2026, 11, 2), rows, changes)
            assert added == 3
            async with conn.transaction():                                                   # the same reading again: nothing added
                assert await ST.keep(conn, sym, "https://x/rp-h1fy27.pdf", date(2026, 11, 2), rows, changes) == 0
            assert await ST.rows_for(conn, sym, "standalone") == []                          # the quarterly path sees no half year
            got = await conn.fetch("SELECT period_end, row, role, statement FROM filing_statement_rows WHERE symbol = $1 "
                                   "AND superseded_at IS NULL ORDER BY period_end DESC", sym)
            assert [(g["period_end"], g["role"], g["statement"]) for g in got] == [(r["period_end"], r["role"], "pl_halfyear") for r in rows]
            first = got[0]["row"]
            assert (json.loads(first) if isinstance(first, str) else dict(first)) == rows[0]["row"]
            # the provider holds no 30 Sep 2026 quarter: what the quarterly merge gets for this company fills nothing
            provider = [{"period_end": "2026-06-30", "revenueFromOperations": 1.0}]
            merged, done = ST.merge(provider, await ST.rows_for(conn, sym, "standalone"))
            assert done["filled"] == [] and [r["period_end"] for r in merged] == ["2026-06-30"]
        finally:
            await conn.execute("DELETE FROM filing_statement_rows WHERE symbol = $1", sym)
