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


def test_the_dry_run_only_selects_and_writes_only_its_own_file():
    text = SCRIPT.read_text()
    code = text[text.index("\n\ndef load_reader"):]
    assert "default_transaction_read_only" in code and "statement_timeout" in code
    for word in ("INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "TRUNCATE"):
        assert word not in code, word
    # the one file it writes is its own result, in the jobs container's /tmp; it reads that file back for --show
    assert _script()["JSONL"] == "/tmp/lender524.jsonl"
    assert code.count("open(") == 2 and code.count('open(path, "w")') == 1 and code.count("open(path)") == 1
    assert code.count(".write(") == 1 and "fh.write(json.dumps(" in code


async def _store_three(conn):
    for link, filed, text in (("zz-dry-q2", date(2026, 10, 19), HEAD + LINES), ("zz-dry-q1", date(2026, 7, 30), BLOCKS)):
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'BAJFINANCE', 'Results filing', 'r', "
                           "$2, $3::jsonb)", link, filed, json.dumps(["cover", text]))
    await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('zz-dry-pfc', 'PFC', 'Investor presentation', "
                       "'deck', $1, '[\"a\"]'::jsonb)", date(2026, 11, 10))
    await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('zz-dry-old', 'BAJFINANCE', 'Results filing', "
                       "'r', $1, '[]'::jsonb)", date(2025, 4, 29))


async def test_the_dry_run_reads_each_stored_filing_into_its_file_and_a_short_screen(store, capsys, tmp_path):  # noqa: F811
    g = _script()
    path = str(tmp_path / "out.jsonl")
    async with store.pool.acquire() as conn:
        await _store_three(conn)
        assert await g["main"](conn=conn, gate=False, path=path) == 0
    screen = capsys.readouterr().out.splitlines()
    rows = [json.loads(ln) for ln in open(path)]
    vals = [x for x in rows if "kpi" in x]
    assert {(v["quarter"], v["kpi"], v["value"]) for v in vals if v["link"] == "zz-dry-q1" and v["kpi"] == "gnpa"} == {("Q1 FY27", "gnpa", 1.2),
                                                                                                                    ("Q1 FY26", "gnpa", 1.28)}
    assert all(v["basis"] == "standalone" and v["page"] == 2 and v["quote"] for v in vals)
    assert [x["filing"] for x in rows if "filing" in x] == ["zz-dry-q2", "zz-dry-q1"]                       # newest first, the old one not read
    assert [x["kept_document"] for x in rows if "kept_document" in x] == ["PFC"]
    assert len(screen) <= 120 and max(len(ln) for ln in screen) <= 160
    assert screen[-1].startswith("END, 2 filings")
    assert any(ln.startswith("BAJFINANCE: 2 filings") for ln in screen)
    assert "  filed 2026-10-19: p.2 standalone 7 rows" in screen[4] and screen[5] == "  filed 2026-07-30: p.2 read by its shape"
    gross = next(ln for ln in screen if ln.lstrip().startswith("gross S3")).split()
    assert gross[2:] == ["stand", "1.59", "?", "?", "1.20", "1.33"]                    # Q3, Q4 FY26: no filing stored covers them
    assert next(ln for ln in screen if ln.lstrip().startswith("PCR")).split()[1:] == ["stand", "-", "?", "?", "-", "-"]   # not printed
    assert any(ln.startswith("Quarters shown 12, blank 18;") for ln in screen)
    assert "TATACAP: no results filing stored" in "\n".join(screen)
    assert any(ln.startswith("Kept documents") and "PFC 1" in ln for ln in screen)


async def test_the_dry_run_closes_with_the_number_of_filings(store, capsys, tmp_path):  # noqa: F811
    g = _script()
    async with store.pool.acquire() as conn:
        assert await g["main"](conn=conn, gate=False, path=str(tmp_path / "o.jsonl")) == 0
    assert capsys.readouterr().out.splitlines()[-1].startswith("END, 0 filings")


async def test_show_prints_one_company_with_quotes_and_links(store, capsys, tmp_path):  # noqa: F811
    g = _script()
    path = str(tmp_path / "out.jsonl")
    async with store.pool.acquire() as conn:
        await _store_three(conn)
        await g["main"](conn=conn, gate=False, path=path)
    capsys.readouterr()
    assert g["show"]("BAJFINANCE", path) == 0
    out = capsys.readouterr().out.splitlines()
    assert any(ln.startswith("gnpa Q1 FY27 standalone: 1.2 (page 2") for ln in out) and any("zz-dry-q1 page 2" in ln for ln in out)
    assert len(out) <= 120 and out[-1].startswith("END, ")
    assert g["show"]("BAJFINANCE", str(tmp_path / "none.jsonl")) == 1


async def test_while_a_long_job_runs_it_waits_then_says_nothing_was_read(capsys):
    g = _script()
    answers = iter([["ingest"], ["ingest"], []])

    async def probe():
        return next(answers)
    assert await g["wait_quiet"](probe, pause=0) is True
    assert capsys.readouterr().out.startswith("A long job is running (ingest): waiting")

    async def always():
        return ["ingest"]
    assert await g["wait_quiet"](always, pause=0) is False
    out = capsys.readouterr().out.splitlines()
    assert out[-1].startswith("A long job is running (ingest): nothing was read; try again after it ends")
    assert [ln for ln in out if ln.startswith("Still waiting")] == [f"Still waiting: a long job is running (ingest), {m} of 30 minutes." for m in (10, 20)]

    async def unknown():
        return None
    assert await g["wait_quiet"](unknown, pause=0) is False
    assert capsys.readouterr().out.startswith("Nothing was read: the supervisor's heartbeat could not be read")


def test_a_blank_quarter_says_why():
    mark = _script()["mark"]
    assert mark("car", {"held: car under 10%, Q2 FY27 standalone": 1}) == "H"
    assert mark("gnpa", {"held: nnpa above gnpa, Q2 FY27 standalone": 1}) == "H" and mark("nnpa", {"held: nnpa above gnpa, Q2 FY27 x": 1}) == "H"
    assert mark("pcr", {"52(4) table: pcr not in it": 1}) == "-"
    assert mark("pcr", {"52(4) table: pcr line not read": 1}) == "E" and mark("car", {"car: a garbled figure": 1}) == "E"
    assert mark("car", {"car: figures inside its label": 1}) == "H"
    assert mark("gnpa", {"52(4) table: basis not printed, its page not read": 1}) == "E"
    assert mark("gnpa", {"52(4) table: head taken from the standalone table, its order proven by its own statement": 1}) is None
    assert mark("gnpa", {"52(4) table: pcr not in it": 1}) is None
