"""Task #923: the read-only count of the 30 Sep 2026 balance sheets for companies above Rs 1,000 crore, and where the rest would come from."""
import pathlib
import runpy
from datetime import date

from test_integration import store  # noqa: F401  (fixture)

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "sep_sheets_count.py"


def _script():
    return runpy.run_path(str(SCRIPT), run_name="count")


def test_it_only_selects():
    code = SCRIPT.read_text()
    assert "default_transaction_read_only" in code and "statement_timeout" in code
    for word in ("INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "TRUNCATE", "open("):
        assert word not in code, word


def test_each_company_falls_in_one_group():
    g = _script()["groups"]([
        {"st": True, "co": True, "kept": True, "states": "kept"}, {"st": True, "co": None, "kept": False, "states": None},
        {"st": None, "co": None, "kept": True, "states": "pending"}, {"st": None, "co": None, "kept": False, "states": "pending"},
        {"st": None, "co": None, "kept": False, "states": "failed"}, {"st": None, "co": None, "kept": False, "states": None}])
    assert (g["companies"], g["held"], g["held_both"], g["held_standalone_only"], g["from_kept_filing"], g["with_doc_history"],
            g["needs_exchange_file"]) == (6, 2, 1, 1, 1, 1, 2)
    assert g["needs_by_doc_history_state"] == {"failed": 1, "not listed": 1}


async def test_it_counts_from_the_database(store, capsys):  # noqa: F811
    g = _script()
    async with store.pool.acquire() as conn:
        for sym, cap in (("ZZS1", 5000), ("ZZS2", 2000), ("ZZS3", 1500), ("ZZS4", 1200), ("ZZSMALL", 10)):
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2", sym, cap)
        await conn.execute("INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, role, source_link, reader) "
                           "VALUES ('ZZS1', 'consolidated', 'bs', $1, '{}'::jsonb, 'current', 'l1', 'r')", date(2026, 9, 30))
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('zz-s2', 'ZZS2', 'Results filing', 'r', "
                           "$1, '[]'::jsonb)", date(2026, 11, 5))
        await conn.execute("INSERT INTO doc_history (link, symbol, kind, filed, fy, quarter, source, state) VALUES "
                           "('zz-h3', 'ZZS3', 'Results filing', $1, 2027, 2, 'feed', 'pending'), "
                           "('zz-h4', 'ZZS4', 'Results filing', $1, 2027, 2, 'feed', 'scan')", date(2026, 11, 7))
        assert await g["main"](conn=conn) == 0
    out = capsys.readouterr().out
    assert "1 held today (a 30 Sep 2026 balance sheet row): 1 (both bases 0, standalone only 0, consolidated only 1)" in out
    assert "2 not held, its results filing for the quarter kept: 1" in out and "3 not kept, doc-history lists it as pending: 1" in out
    assert "4 none of these, needs the exchange's structured results file: 1 (doc-history's state: scan 1)" in out
    assert out.splitlines()[-1] == "END"
