"""Task #844 (FinLit AI plan B2, better pieces): each risk and each driver of FinLit Learn its own piece, read with its industry and its column names;
a section's Quick view and Full report count as one section in the search's spread; the Learn measure shared by scripts/learn_piece_eval.py and the
weekly retrieval test (ask/passages.evaluate)."""
import pytest

from finlit.ask import passages as DP
from finlit.learn import chunker, content, evaluate, loader, search
from test_integration import store  # noqa: F401  (fixture)

TABLE = ('<div class="kd-tw"><table class="kd-t"><thead><tr><th>Risk</th><th>Most exposed</th><th>Why</th></tr></thead><tbody>'
         '<tr><td>Imports</td><td><a href="/stocks/TATASTEEL">Tata Steel</a></td><td>Imports +28.9%</td></tr>'
         '<tr><td>World prices</td><td>Aluminium, zinc</td><td>Prices set abroad</td></tr></tbody></table></div>')


def doc(body, key="risk", lead="Steel is most exposed to imports.", title="Risks, and who is most exposed"):
    return {"doc_id": "A-X", "title": "Metals & Mining", "sections": [{"key": key, "title": title, "access": "free", "lead": lead, "body_html": body}]}


def test_each_risk_row_is_its_own_piece_with_its_industry_and_its_column_names():
    ps = chunker.pieces(doc(TABLE), "2026-12-18")
    assert [p["heading"] for p in ps] == ["Imports", "World prices"]
    assert [p["piece_id"] for p in ps] == ["A-X#risk~1", "A-X#risk~2"] and all(p["pieces_in_section"] == 2 for p in ps)
    assert ps[0]["text"] == "Steel is most exposed to imports. Metals & Mining, Risks, and who is most exposed: Imports."      # the lead on the first
    assert ps[1]["text"] == "Metals & Mining, Risks, and who is most exposed: World prices."
    assert ps[0]["table_rows"] == ["Risk · Most exposed · Why", "Imports · Tata Steel · Imports +28.9%"]                  # the row as written
    assert ps[1]["table_rows"] == ["Risk · Most exposed · Why", "World prices · Aluminium, zinc · Prices set abroad"]
    assert ps[0]["symbols"] == ["TATASTEEL"] and ps[1]["symbols"] == []                                                   # each row's own companies


def test_drivers_split_the_same_way_and_other_sections_stay_whole():
    drv = TABLE.replace("Risk</th>", "Driver</th>")
    assert len(chunker.pieces(doc(drv, key="drivers", title="Key growth drivers"), "d")) == 2
    assert len(chunker.pieces(doc(TABLE, key="inside", title="What is inside"), "d")) == 1       # a table elsewhere stays one piece


def test_only_a_section_that_is_one_table_of_items_is_split():
    # a deep report's driver under its own sub-heading is already one driver, and its table lists companies, not drivers
    deep = "<h3>1. Lower GST and rural demand</h3><p>Rural sales grew faster than city sales after the tax cut.</p>" + TABLE + \
           "<h3>2. Exports</h3><p>Two-wheeler exports rose to Africa and Latin America this year, with Bajaj and TVS shipping more scooters and motorcycles than in any year before.</p>"
    ps = chunker.pieces(doc(deep, key="drivers"), "d")
    assert [p["heading"] for p in ps] == ["1. Lower GST and rural demand", "2. Exports"]
    assert chunker.item_rows("<p>no table</p>") is None
    assert chunker.item_rows(TABLE + TABLE) is None                                             # two tables: not one list of items
    one = TABLE.replace('<tr><td>World prices</td><td>Aluminium, zinc</td><td>Prices set abroad</td></tr>', "")
    assert chunker.item_rows(one) is None                                                       # a single row is not worth cutting
    outside, head, items = chunker.item_rows("<p>Before.</p>" + TABLE)
    assert outside == "Before." and "<th>Risk</th>" in head and [n for n, _ in items] == ["Imports", "World prices"]


def test_the_library_gains_one_piece_per_risk_and_driver_row_and_loses_no_word():
    # Each risk or driver table becomes one piece per row, in every section where the split applies. Checked section by section, not as a
    # fixed total: the total moves whenever a report is rewritten (measured 18 Dec 2026: 12,931 -> 15,041; 20 Dec: 14,117 -> 16,114, 692 tables).
    from collections import Counter
    keep = chunker.ITEM_SECTIONS
    split = gain = 0
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        after = Counter(p["section_key"] for p in chunker.pieces(d, "d"))
        try:
            chunker.ITEM_SECTIONS = ()
            before = Counter(p["section_key"] for p in chunker.pieces(d, "d"))
        finally:
            chunker.ITEM_SECTIONS = keep
        assert sum(after.values()) - sum(before.values()) == sum(after[k] - before[k] for k in keep), (doc_id, view)   # no other section moves
        for s in d["sections"]:
            if s["key"] not in keep or after[s["key"]] == before[s["key"]]:
                continue
            got = chunker.item_rows(s.get("body_html") or "")
            assert got and after[s["key"]] == len(got[2]), (doc_id, view, s["key"])                 # one piece per row, no more, no fewer
            split += 1
            gain += after[s["key"]] - before[s["key"]]
    assert split >= 600 and gain > split, (split, gain)


def test_a_sections_quick_view_and_full_report_count_as_one_in_the_spread():
    got = search.spread(["a:quick#risk~1", "a:full#risk~1", "a:full#risk~2", "b:full#cos~1", "a:quick#drivers~1"], 6)
    assert got == ["a:quick#risk~1", "a:full#risk~1", "b:full#cos~1", "a:quick#drivers~1"]
    assert search.spread(["a:full#cos~1", "a:full#cos~2", "a:full#cos~3"], 6) == ["a:full#cos~1", "a:full#cos~2"]


def test_the_item_questions_are_fixed_and_scored_by_every_cell_of_their_row():
    qs = evaluate.item_questions()
    assert len(qs) == evaluate.ITEM_SAMPLE and qs == evaluate.item_questions()                # the same questions every week
    assert all(q["kind"] == "item" and q["cells"] and q["q"].endswith("?") for q in qs)
    q = {"cells": ["imports", "tata steel", "imports 28.9%"]}
    assert evaluate.answered(q, "Imports · Tata Steel · Imports +28.9%") and not evaluate.answered(q, "Imports · Tata Steel")
    assert evaluate.answered({"gold": [("x", "a b c")]}, "zz A b c zz")


@pytest.mark.asyncio
async def test_the_weekly_retrieval_test_measures_the_learn_pieces_too(store):  # noqa: F811
    await loader.sync(store.pool, force=True)
    async with store.pool.acquire() as conn:
        r = await evaluate.measure(conn, None, max_seconds=600)
    assert r["questions"] == r["of"] > 150 and r["meaning"] is None
    assert r["kinds"]["item"] == evaluate.ITEM_SAMPLE and r["keywords"]["answered"] > 0.8 * r["questions"]
    assert r["keywords"]["byKind"]["item"].split("/")[1] == str(evaluate.ITEM_SAMPLE)
    res = await DP.evaluate(store, "", "", n=2)
    assert "learn" in res and res["learn"]["keywords"]["answered"] > 0                        # beside the filings' modes, every week
