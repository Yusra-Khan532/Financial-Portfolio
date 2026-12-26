"""The corrections to the Learn pack's text (scripts/learn_pack_errata.py, data/pack_errata.json) are in the committed pack, and the pack's B25
(mutual fund and SIP flows) prints November 2026's "All funds" net as AMFI's Grand Total.

Found by KC-1 (24 Dec 2026): the page showed -Rs 4,093 Cr; AMFI's report prints a Grand Total of -4,178.72 crore. The pack's figure is the Grand
Total without the close-ended ELSS row (net -86.01, its mobilised cell "-"). FinLit's stored series (mf_industry_months, from
mf_insights.parse_report) already held AMFI's figure; only the pack's written text was wrong."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import learn_pack_errata as errata  # noqa: E402

from finlit import mf_insights  # noqa: E402
from finlit.learn import content, loader  # noqa: E402
from test_integration import store  # noqa: E402,F401  (the database fixture)
from test_learn_640 import _seed, pg  # noqa: E402

OLD_LINE = "6e265f8f45d04e4407dd"         # B25's 10 Dec line as the pack v44 had it: "... a net outflow of ₹4,093 Cr."
NEW_LINE = "28de56d74f6d5a64dbe3"         # the corrected line: "... a net outflow of ₹4,179 Cr."

# AMFI's monthly report for November 2026 (portal.amfiindia.com/spages/amnov2026repo.xls, released 10 Dec 2026): the net inflow of each part as
# mf_insights.parse_report reads it, in crore, and the Grand Total AMFI prints.
NOV_2026 = {("open", "equity"): 6929.26, ("open", "debt"): -28667.24, ("open", "hybrid"): 2783.43, ("open", "solution"): 185.05,
            ("open", "other"): 13920.6, ("close", "debt"): 756.20, ("close", "equity"): -86.01, ("interval", "debt"): 0.0}
NOV_2026_GRAND_TOTAL = -4178.72


def _b25() -> str:
    return next(ln for ln in errata.read_lines() if ln.startswith("B25|quick\t"))


def test_every_correction_is_in_the_committed_pack():
    _lines, done = errata.apply(errata.read_lines(), errata.load_errata())
    assert done and all(d.endswith("already applied") for d in done), done


def test_the_manifest_sha_is_the_packs_own():
    raw = errata.raw_of(errata.read_lines())
    assert json.loads(errata.MANIFEST.read_text(encoding="utf-8"))["sha256"] == hashlib.sha256(raw).hexdigest()


def test_amfis_parts_add_up_to_its_grand_total_only_with_the_close_ended_elss_row():
    tol = 0.006 * len(NOV_2026)                                        # each part is printed to 2 decimals (mf_insights._tolerance)
    assert sum(NOV_2026.values()) == pytest.approx(NOV_2026_GRAND_TOTAL, abs=tol)
    assert sum(v for k, v in NOV_2026.items() if k != ("close", "equity")) == pytest.approx(-4092.71, abs=tol)   # the pack's old -Rs 4,093 Cr
    assert mf_insights._num("-") is None and mf_insights._num("86.00729204") == pytest.approx(86.007, abs=1e-3)   # "-" is no figure, not zero


def test_b25_prints_amfis_grand_total_for_all_funds():
    b25 = json.loads(_b25().split("\t", 1)[1])
    text = json.dumps(b25, ensure_ascii=False)
    want = f"−₹{abs(round(NOV_2026_GRAND_TOTAL)):,} Cr"                 # −₹4,179 Cr
    assert "4,093" not in text
    assert text.count("4,179") == 3                                    # the tile, What changed and the category table
    glance = next(s for s in b25["sections"] if s["key"] == "glance")["body_html"]
    assert f"<small>All funds, net</small><b>{want}</b>" in glance
    brk = next(s for s in b25["sections"] if s["key"] == "brk")["body_html"]
    assert f"<b>{want}</b>" in brk and "do not add up to the total for all funds" in brk     # the table's rows are a selection, and it says so


def test_a_correction_applies_once_and_refuses_what_it_cannot_find():
    lines = ['X1|quick\t{"t":"net −₹4,093 Cr"}', 'X2|quick\t{"t":"other"}']
    e = [{"doc": "X1|quick", "old": "−₹4,093 Cr", "new": "−₹4,179 Cr", "why": "test"}]
    out, done = errata.apply(lines, e)
    assert out[0] == 'X1|quick\t{"t":"net −₹4,179 Cr"}' and out[1] == lines[1] and done == ["X1|quick: applied"]
    assert errata.apply(out, e)[1] == ["X1|quick: already applied"]
    with pytest.raises(ValueError):
        errata.apply(['X1|quick\t{"t":"something else"}'], e)
    with pytest.raises(ValueError):
        errata.apply(['X1|quick\t{"t":"−₹4,093 Cr and −₹4,093 Cr"}'], e)


def test_the_old_b25_line_is_retired_and_the_corrected_one_is_in_the_feed():
    assert ("B25", OLD_LINE) in content.RETIRED_LINES
    rows = [r for r in content.all_changes() if r["doc_id"] == "B25"]
    assert not any("4,093" in r["text_html"] for r in rows)
    new = [r for r in rows if r["line_key"] == NEW_LINE]
    assert len(new) == 1 and "a net outflow of ₹4,179 Cr" in new[0]["text_html"] and new[0]["happened_on"].isoformat() == "2026-12-10"


@pg
async def test_a_sync_holds_the_old_b25_line_already_in_the_database(store):  # noqa: F811
    """A live database written before this fix shows the old line (published, not held). The next sync holds it, never deletes it."""
    from datetime import date
    await _seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("""INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at)
                              VALUES ('B25', $1, $2, 'release', 2, '{"doc": "B25"}'::jsonb, false, $3, now())
                              ON CONFLICT (doc_id, line_key) DO UPDATE SET held = false""",
                           date(2026, 12, 10), "Gold ETFs drew ₹9,077 Cr and liquid funds ₹23,945 Cr; the industry overall saw a net outflow of ₹4,093 Cr.",
                           OLD_LINE)
    got = await loader.sync(store.pool, force=True)
    assert got["retired"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT line_key, held, text_html FROM doc_change WHERE doc_id = 'B25'")
    old = [r for r in rows if r["line_key"] == OLD_LINE]
    assert len(old) == 1 and old[0]["held"]                                          # kept for the record, never shown
    shown = [r["text_html"] for r in rows if not r["held"]]
    assert any("a net outflow of ₹4,179 Cr" in t for t in shown) and not any("4,093" in t for t in shown)


INDEX_TABLES = {"C01": "Nifty 50", "C03": "Nifty Next 50", "C04": "Nifty Bank", "C05": "Nifty Midcap 150", "C06": "Nifty Smallcap 250",
                "C07": "Nifty 500"}


def _doc(doc_id: str) -> dict:
    return json.loads(next(ln for ln in errata.read_lines() if ln.startswith(f"{doc_id}|quick\t")).split("\t", 1)[1])


@pytest.mark.parametrize("doc_id,name", sorted(INDEX_TABLES.items()))
def test_an_index_returns_table_names_its_index_above_its_date_columns(doc_id, name):
    """Two date columns of one index under "Total return", above volatility and beta rows, were read as two indices (AI-CONTENT, C06)."""
    ret = next(s for s in _doc(doc_id)["sections"] if s["key"] == "ret")["body_html"]
    assert f'<thead><tr><th>{name}</th><th class="kd-r">To 30 Nov 2026</th><th class="kd-r">To 31 Oct 2026</th>' in ret
    assert "<th>Total return</th>" not in ret and "Volatility, 1 year" in ret


def test_c06s_volatility_answer_dates_both_figures_and_c01_holds_the_nifty_50s():
    faq = next(s for s in _doc("C06")["sections"] if s["key"] == "faq")["body_html"]
    assert "One-year volatility was 18.25% against 14.88% for the Nifty 50 (both to 30 Nov 2026)." in faq
    c01 = re.sub(r"<[^>]+>", " ", next(s for s in _doc("C01")["sections"] if s["key"] == "ret")["body_html"])
    assert re.search(r"Volatility, 1 year\s+14\.88%\s+13\.90%", c01)                   # the Nifty 50's own table, to 30 Nov and to 31 Oct
