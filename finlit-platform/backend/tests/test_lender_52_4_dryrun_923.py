"""Task #923: the read-only dry run of the lenders' Regulation 52(4) ratios (scripts/lender_52_4_dryrun.py) carries the reader inline; it
must be the reader as it is, and it must read stored filings one at a time and end with a count."""
import json
import pathlib
import runpy
from datetime import date

from test_integration import store  # noqa: F401  (fixture)
from test_lender_52_4_923 import BLOCKS, HEAD, LINES

HERE = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = HERE / "scripts" / "lender_52_4_dryrun.py"


def _script():
    return runpy.run_path(str(SCRIPT), run_name="dry")


def test_the_reader_carried_inline_is_the_reader_as_it_is():
    g = _script()
    for name in ("periods", "bank_results", "lender_ratios", "nbfc_results"):
        assert g["SOURCES"][name] == (HERE / "finlit" / "kpireg" / f"{name}.py").read_text(), \
            f"{name}.py changed: run scripts/build_lender_52_4_dryrun.py"


def test_the_dry_run_only_selects():
    text = SCRIPT.read_text()
    code = text[text.index("\n\ndef load_reader"):]
    assert "default_transaction_read_only" in code and "statement_timeout" in code
    for word in ("INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "TRUNCATE", ".write", "open("):
        assert word not in code, word


async def test_the_dry_run_reads_each_stored_filing_and_ends_with_a_count(store, capsys):  # noqa: F811
    g = _script()
    async with store.pool.acquire() as conn:
        for link, filed, text in (("zz-dry-q2", date(2026, 10, 19), HEAD + LINES), ("zz-dry-q1", date(2026, 7, 30), BLOCKS)):
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'BAJFINANCE', 'Results filing', 'r', "
                               "$2, $3::jsonb)", link, filed, json.dumps(["cover", text]))
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('zz-dry-pfc', 'PFC', 'Investor presentation', "
                           "'deck', $1, '[\"a\"]'::jsonb)", date(2026, 11, 10))
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('zz-dry-old', 'BAJFINANCE', 'Results filing', "
                           "'r', $1, '[]'::jsonb)", date(2025, 4, 29))
        assert await g["main"](conn=conn, gate=False) == 0
    raw = capsys.readouterr().out
    lines = [json.loads(ln) for ln in raw.splitlines()[:-1]]
    vals = [x for x in lines if "kpi" in x]
    assert {(v["quarter"], v["kpi"], v["value"]) for v in vals if v["link"] == "zz-dry-q1" and v["kpi"] == "gnpa"} == {("Q1 FY27", "gnpa", 1.2),
                                                                                                                    ("Q1 FY26", "gnpa", 1.28)}
    assert all(v["basis"] == "standalone" and v["page"] == 2 and v["quote"] for v in vals)
    assert [x["filing"] for x in lines if "filing" in x] == ["zz-dry-q2", "zz-dry-q1"]                     # newest first, the old one not read
    assert [x["kept_document"] for x in lines if "kept_document" in x] == ["PFC"]


async def test_the_dry_run_closes_with_the_number_of_filings(store, capsys):  # noqa: F811
    g = _script()
    async with store.pool.acquire() as conn:
        assert await g["main"](conn=conn, gate=False) == 0
    assert capsys.readouterr().out.splitlines()[-1].startswith("END, 0 filings")
