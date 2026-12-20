"""Task #890 (FinLit AI A14, step d): "What changed since the last version" on a deep report (finlit/learn/whatchanged.py), built by code from
the section versions and the night's check of the written figures. A locked section is named without its figures."""
import asyncio
from datetime import datetime, timezone

from finlit.learn import whatchanged as wc


def ts(day: str) -> datetime:
    return datetime.fromisoformat(day + "T05:00:00+00:00").astimezone(timezone.utc)


def row(key, title, version, on, body="", prev=None, prev_on=None, line="", prev_line="", access="paid"):
    return {"section_key": key, "title": title, "version": version, "access": access, "as_of": ts(on), "body_html": body, "answer_line": line,
            "prev_version": (version - 1) if prev is not None else None, "prev_as_of": ts(prev_on) if prev_on else None, "prev_body": prev, "prev_line": prev_line}


def test_figures_in_reads_the_reports_figures_once_each():
    html = ('<p>Interest earned was ₹6,27,938 Cr, up 12.1%; P/E <span class="lv" data-lv="a:median_pe:1">9.4</span>× and credit grew 19.3% to '
            '₹231.12 lakh Cr. Again 12.1%. A fall of -3.5% and 25 bps.</p>')
    assert wc.figures_in(html) == ["₹6,27,938 Cr", "12.1%", "9.4×", "19.3%", "₹231.12 lakh Cr", "−3.5%", "25 bps"]
    assert wc.figures_in(None) == []


def test_the_latest_revision_lists_its_sections_and_the_figures_that_changed():
    rows = [
        row("key", "Key highlights", 1, "2026-12-11", "<p>41 banks</p>", access="free"),
        row("quarter", "The latest quarter in numbers", 3, "2026-12-18", "<p>Profit ₹1,22,534 Cr, up 22.0%; interest ₹6,27,938 Cr.</p>",
            prev="<p>Profit ₹1,11,785 Cr, up 18.3%; interest ₹6,27,938 Cr.</p>", prev_on="2026-12-11"),
        row("val", "Valuation in context", 2, "2026-12-18", "<p>Median 9.4×.</p>", prev="<p>Median 9.2×.</p>", prev_on="2026-12-11"),
        row("risk", "Risks", 2, "2026-12-14", "<p>x</p>", prev="<p>y</p>", prev_on="2026-12-11"),
        row("watch", "What to watch next", 1, "2026-12-18", "<p>The RBI's next meeting.</p>"),
    ]
    got = wc.build(rows, {"key": True, "quarter": True, "val": False, "risk": True, "watch": True})
    assert got["latest"] == "2026-12-18" and got["first_published"] == "2026-12-11"
    assert [(s["key"], s["kind"]) for s in got["sections"]] == [("quarter", "rewritten"), ("val", "rewritten"), ("watch", "added")]
    q = got["sections"][0]
    assert q["before"] == "2026-12-11" and q["on"] == "2026-12-18"
    assert q["figures_new"] == ["₹1,22,534 Cr", "22.0%"] and q["figures_gone"] == ["₹1,11,785 Cr", "18.3%"]     # the unchanged ₹6,27,938 Cr is neither
    v = got["sections"][1]
    assert v["locked"] is True and "figures_new" not in v and "figures_gone" not in v                              # paid text stays out
    assert got["earlier"] == 1                                                                                       # risks changed on 14 Dec
    assert got["data_moved"] == [] and got["data_moved_on"] is None


def test_the_nights_moved_check_is_listed_with_its_day():
    rows = [row("key", "Key highlights", 1, "2026-12-11", "<p>x</p>")]
    got = wc.build(rows, {"key": True}, {"moved": ["a new quarter for 3 of the largest companies (HDFCBANK, ICICIBANK, SBIN)"], "moved_at": ts("2026-12-19")})
    assert got["sections"] == [] and got["data_moved"][0].startswith("a new quarter") and got["data_moved_on"] == "2026-12-19"


def test_no_revision_and_nothing_moved_means_no_panel():
    rows = [row("key", "Key highlights", 1, "2026-12-11", "<p>x</p>"), row("quarter", "Q", 1, "2026-12-11", "<p>y</p>")]
    assert wc.build(rows, {"key": True, "quarter": True}) is None
    assert wc.build([], {}) is None


def test_a_long_list_is_cut_and_counted():
    new = "<p>" + " ".join(f"{i}.5%" for i in range(10)) + "</p>"
    rows = [row("quarter", "Q", 2, "2026-12-18", new, prev="<p>none</p>", prev_on="2026-12-11")]
    s = wc.build(rows, {"quarter": True})["sections"][0]
    assert len(s["figures_new"]) == wc.MAX_FIGS and s["more_new"] == 10 - wc.MAX_FIGS


class FakeConn:
    def __init__(self, rows, moved=None):
        self.rows, self.moved = rows, moved

    async def fetch(self, sql, *a):
        assert "is_current" in sql and "NOT c.held" in sql and a[1] == "full"
        return self.rows

    async def fetchrow(self, sql, *a):
        return self.moved


def test_for_doc_reads_the_versions_and_the_moved_check():
    rows = [row("quarter", "Q", 2, "2026-12-18", "<p>5.0%</p>", prev="<p>4.0%</p>", prev_on="2026-12-11")]
    got = asyncio.run(wc.for_doc(FakeConn(rows, {"moved": '["companies counted: 41 -> 42"]', "moved_at": ts("2026-12-19")}), "A-I-financial-services--banks",
                                 "full", [{"key": "quarter", "locked": False}]))
    assert got["sections"][0]["figures_new"] == ["5.0%"] and got["data_moved"] == ["companies counted: 41 -> 42"]
    locked = asyncio.run(wc.for_doc(FakeConn(rows), "A-I-financial-services--banks", "full", [{"key": "quarter", "locked": True}]))
    assert locked["sections"][0]["locked"] is True


# ------------------------------------------------------------------------------------------------ the real tables (Postgres, as in CI)
import pytest  # noqa: E402

from finlit.auth.routes import Ctx  # noqa: E402
from finlit.learn import api as learn_api, loader, tree  # noqa: E402
from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401

BANKS = "A-I-financial-services--banks"


async def _rewrite(conn, key: str, old: str, new: str) -> None:
    """A rewrite as the loader makes one: the current row stops being current and the next version, a day later, is current."""
    r = await conn.fetchrow("SELECT * FROM doc_section WHERE doc_id = $1 AND view = 'full' AND section_key = $2 AND is_current", BANKS, key)
    await conn.execute("UPDATE doc_section SET is_current = false WHERE doc_id = $1 AND view = 'full' AND section_key = $2", BANKS, key)
    await conn.execute("""INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html, as_of, is_current)
                          VALUES ($1, 'full', $2, $3, $4, $5, $6, $7, $8, $9, $10::timestamptz + interval '1 day', true)""",
                       BANKS, key, r["version"] + 1, r["section_no"], r["title"], r["layer"], r["access"], r["answer_line"].replace(old, new),
                       r["body_html"].replace(old, new), r["as_of"])


@pytest.mark.integration
async def test_the_panel_from_the_stored_versions_keeps_paid_figures_from_a_signed_out_reader(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    async with pool.acquire() as conn:
        await _rewrite(conn, "key", "22.0%", "23.4%")           # Key highlights: free
        await _rewrite(conn, "quarter", "22.0%", "23.4%")       # The latest quarter in numbers: Gold and up
        out = await learn_api.doc_payload(conn, tree.by_id()[BANKS], "full", Ctx(), record=False)
    ch = out["changed"]
    assert [s["key"] for s in ch["sections"]] == ["key", "quarter"]
    key, quarter = ch["sections"]
    assert key["kind"] == "rewritten" and key["before"] and key["on"] > key["before"]
    assert "23.4%" in key["figures_new"] and "22.0%" in key["figures_gone"]
    assert quarter.get("locked") is True and "figures_new" not in quarter
