"""The answer document's contract (ask/answerdoc.py): one formatter, a check in words, plain text that reads well."""
import copy
import json
from pathlib import Path

import pytest

from answer_rules import faults
from finlit.ask import answerdoc as D

SRC = {"id": "s1", "name": "Quarterly results", "date": "2026-10-20", "link": "/stocks/X"}


def doc():
    cells = {"rev.now": D.cell(97000.4, "inr_cr", "Sep 2026", "s1", "consolidated"),
             "rev.chg": D.change(97000.4, 100000.0, "Sep 2026 against Sep 2025", "s1", "consolidated"),
             "np.now": D.cell(-5975.0, "inr_cr", "Sep 2026", "s1", "consolidated", loss=True)}
    return {"v": 1, "type": "results", "subject": {"kind": "company", "id": "X", "name": "X Ltd"}, "cells": cells, "blocks": [
        {"kind": "verdict", "text": "Revenue was {rev.now}, and the quarter ended in a {np.now}."},
        {"kind": "scope", "text": "X Ltd, quarter ended 30 Sep 2026, consolidated."},
        {"kind": "keyfigures", "items": [{"name": "Revenue", "cell": "rev.now", "change": "rev.chg"}, {"name": "Net profit", "cell": "np.now"}]},
        {"kind": "sources", "items": [SRC]}]}


@pytest.mark.parametrize("args,want", [
    ((1234567.8, "inr_cr"), "\u20b912,34,568 crore"), ((45.25, "inr_cr"), "\u20b945.2 crore"), ((-5975, "inr_cr"), "\u2212\u20b95,975 crore"),
    ((-5975, "inr_cr", False, True), "loss of \u20b95,975 crore"), ((5.6, "pct", True), "+5.6%"), ((-26.4, "pct", True), "\u221226.4%"),
    ((3.1, "pct"), "3.1%"), ((0.0, "pct", True), "0.0%"), ((-0.01, "pct", True), "0.0%"), ((13.43, "inr"), "\u20b913.43"), ((22.4, "x"), "22.4 times"),
    ((1200, "count"), "1,200")])
def test_one_formatter(args, want):
    assert D.show(*args) == want


def test_a_percent_only_between_two_positive_figures():
    ch = lambda a, b: D.change(a, b, "p", "s1")                # noqa: E731
    assert ch(110, 100)["display"] == "+10.0%"
    assert ch(-5975, -5524.2)["display"] == "loss wider by \u20b9451 crore"
    assert ch(-3754, -6608.1)["display"].startswith("loss narrower by")
    assert ch(-10, 20)["display"] == "loss, from a profit" and ch(20, -10)["display"] == "profit, from a loss"
    assert ch(None, 1) is None and ch(5, 0)["display"] == "nil a year earlier"
    assert all("%" not in ch(a, b)["display"] for a in (-5, 0, 5) for b in (-5, 0, 5) if not (a > 0 and b > 0))


def test_a_sound_document_has_no_problems_and_reads_well():
    assert D.validate(doc()) == []
    text = D.to_text(doc())
    assert text.startswith("Revenue was \u20b997,000 crore, and the quarter ended in a loss of \u20b95,975 crore.")
    assert "- Revenue: \u20b997,000 crore (\u22123.0%)" in text and "1. Quarterly results, 20 Oct 2026" in text and "{" not in text


def _broken(change):
    d = copy.deepcopy(doc())
    change(d)
    return " | ".join(D.validate(d))


@pytest.mark.parametrize("change,word", [
    (lambda d: d.update(v=2), "version"),
    (lambda d: d["blocks"].reverse(), "verdict is not first"),
    (lambda d: d["blocks"].insert(1, {"kind": "poem"}), "unknown block"),
    (lambda d: d["blocks"][0].update(text="Revenue was 97,000 crore."), "typed, not a cell"),
    (lambda d: d["blocks"][0].update(text="Revenue was {rev.gone}."), "does not exist"),
    (lambda d: d["blocks"][0].update(text="word " * 46), "at most 45"),
    (lambda d: d["blocks"].pop(1), "no scope"),
    (lambda d: d["cells"]["rev.now"].update(display="\u20b998,000 crore"), "not what the formatter makes"),
    (lambda d: d["cells"]["rev.now"].update(period=""), "no period"),
    (lambda d: d["cells"]["rev.now"].update(source="s9"), "no source"),
    (lambda d: d["blocks"][2]["items"].pop(), "wants 2 to 4"),
    (lambda d: d["blocks"].insert(2, {"kind": "twosides", "left": {"title": "Went well", "points": []}, "right": {"title": "Did not", "points": ["a", "b"]}}),
     "no reason why"),
    (lambda d: d["blocks"].insert(2, {"kind": "chart", "title": "t", "form": "bar", "unit": "inr_cr", "x": ["a", "b"], "source": "s1",
                                      "series": [{"name": "R", "values": [1, 2]}]}), "fewer than 3"),
    (lambda d: d["blocks"].insert(2, {"kind": "points", "title": "What fell", "items": [{"claim": "{rev.now}"}, {"claim": "Sales fell this quarter"}]}), "only a figure")])
def test_each_fault_is_said_in_words(change, word):
    assert word in _broken(change)


def test_periods_are_no_typed_figures():
    for t in ("In Q2 FY27 it rose", "since Sep 2025", "on 30 Sep 2026", "its 5-year median", "the 52-week high", "in 2026", "{np.now} in FY26"):
        assert D.typed_figure(t) is None, t
    assert D.typed_figure("rose 12%") == "12%" and D.typed_figure("about 40 stores") == "40"


def test_the_schema_names_every_block_and_type():
    s = D.schema()
    assert sorted(b["properties"]["kind"]["const"] for b in s["properties"]["blocks"]["items"]["oneOf"]) == sorted(D.BLOCKS) == sorted(D.CHECKS)
    assert s["properties"]["type"]["enum"] == list(D.TYPES)


# ------------------------------------------------------------------------------------------------ worked-out figures, links and findings
def _held():
    from test_answer_fill import results
    return results("ITC")


@pytest.mark.parametrize("change,why", [
    (lambda d: d["cells"]["opm.now"].update(value=19.9, display="19.9%"), "opm.now"),
    (lambda d: d["cells"]["pbx.now"]["derived"].update(inputs=["pbt.now", "gone.now"]), "pbx.now"),
    (lambda d: next(b for b in d["blocks"] if b["kind"] == "sources")["items"][0].pop("link"), "link"),
    (lambda d: next(b for b in d["blocks"] if b["kind"] == "sources")["items"][0].update(link="/glossary"), "link"),
    (lambda d: d["blocks"][0].update(text="Net profit was {np.now} because costs rose."), "cause"),
    (lambda d: d["blocks"][0].update(text="Net profit moved {np.chg}."), "signed"),
    (lambda d: d["blocks"][1].update(text="Quarter ended 2026-09-30."), "raw date"),
    (lambda d: next(b for b in d["blocks"] if b["kind"] == "twosides")["left"]["points"].__setitem__(0, "Revenue was {rev.now}, against {rev.then}."), "only repeats a row")])
def test_the_contract_refuses(change, why):
    d = _held()
    assert D.validate(d) == []
    change(d)
    assert any(why in p for p in D.validate(d)), D.validate(d)


def _examples():
    """Every committed example: the contract's own, and the fund answer's (fund/, built from that day's reads, not by the examples script)."""
    root = Path(__file__).parents[2] / "docs" / "finlit-ai" / "answer-doc"
    return [*root.glob("*.json"), *(root / "fund").glob("*.json")]


def test_every_example_reads_with_no_mark_left_and_a_mark_naming_no_cell_is_refused():
    for f in sorted(_examples()):
        d = json.loads(f.read_text())
        if "blocks" in d:
            assert D.validate(d) == [] and not [w for w in D._strings(d["blocks"]) if "{" in D.said(w, d["cells"])] and "{" not in D.to_text(d), f.name
            d["blocks"][-1]["items"][0]["text"] = "What is {no.such}?"
            assert any("names no cell" in p for p in D.validate(d))


def test_every_example_keeps_to_the_row_limit_and_names_its_sources_without_a_web_address():
    seen = 0
    for f in sorted((Path(__file__).parents[2] / "docs" / "finlit-ai" / "answer-doc").rglob("*.json")):          # the fund documents too
        d = json.loads(f.read_text())
        if isinstance(d, dict) and "blocks" in d:
            assert faults(d) == [], f.name
            seen += 1
    assert seen > 80


def test_the_rules_find_a_long_table_an_address_and_an_empty_bracket():
    row = {"cells": {"a": {"text": "x"}}}
    table = {"kind": "table", "title": "T", "columns": [{"key": "a"}], "rows": [row] * 7}
    assert faults({"blocks": [table]}) and not faults({"blocks": [{**table, "rows": [row] * 6 + [{**row, "detail": True}]}]})
    for name, bad in (("AMFI fund performance (amfiindia.com/otherdata)", True), ("AMFI fund performance (, 23 Dec 2026", True), ("AMFI list (NAVs)", False)):
        assert bool(faults({"blocks": [{"kind": "sources", "items": [{"name": name}]}]})) is bad


def test_a_table_of_companies_keeps_six_the_ones_named_and_the_middle_among_them():
    from finlit.ask import answerfill as F
    value = {"P1": 60.0, "P2": 41.0, "P3": 35.0, "P4": 33.5, "P5": None, "P6": 20.0, "P7": 34.0}
    rows = [{"cells": {"name": {"text": n}}} for n in ("Own", *value, "Middle of the peers")]
    F.short_table(rows, ("P1", "P6"), value, 34.5)
    assert [r["cells"]["name"]["text"] for r in rows if r.get("detail")] == ["P3", "P5", "P7"]          # none held, then the two nearest the middle
    few = [{"cells": {"name": {"text": n}}} for n in ("Own", "P1", "P2", "P3", "P4", "Middle of the peers")]
    assert not any(r.get("detail") for r in F.short_table(few, (), value, 34.5))


def test_a_table_column_without_a_label_is_refused_here_as_on_the_page():
    doc = {"kind": "table", "columns": [{"key": "a", "label": " ", "type": "text", "priority": 1}, {"key": "b", "label": "B", "type": "text", "priority": 1}],
           "rows": [{"cells": {"a": {"text": "x"}, "b": {"text": "y"}}}] * 2}
    assert any("no label" in p for p in D._check_table(doc, {}, set()))


def test_a_difference_agrees_with_the_figures_shown():
    cells = {"a": D.cell(27825.4, "inr_cr", "Q", "s1"), "b": D.cell(25905.6, "inr_cr", "Q", "s1")}
    made = D.derive("difference", "a less b", ["a", "b"], cells, "inr_cr", "Q", signed=True)
    assert (cells["a"]["display"], cells["b"]["display"], made["display"]) == ("\u20b927,825 crore", "\u20b925,906 crore", "+\u20b91,919 crore") and D._derived_faults("c", made, cells) == []


def test_every_example_passes_the_contract_and_the_schema():
    import json
    from pathlib import Path
    jsonschema = pytest.importorskip("jsonschema")
    root = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "answer-doc"
    check = jsonschema.Draft202012Validator(D.schema())
    for f in sorted(root.glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        if f.stem != "schema" and isinstance(doc, dict) and "blocks" in doc:
            assert D.validate(doc) == [], f.stem
            check.validate(doc)


def test_a_change_column_names_a_column_that_stands_beside_it():
    import json
    from pathlib import Path
    doc = json.loads((Path(__file__).parents[2] / "docs" / "finlit-ai" / "answer-doc" / "report-bank-owners.json").read_text())
    cols = next(b for b in doc["blocks"] if b["kind"] == "table")["columns"]
    assert [c.get("changeOf") for c in cols] == [None, None, "f", None, "d"] and D.validate(doc) == []
    cols[2]["changeOf"] = "gone"
    assert any("the change of a column that is not there" in p for p in D.validate(doc))


def test_every_source_an_example_lists_is_cited_by_a_block_and_every_figure_shown_has_its_own_beside_it():
    for f in sorted(_examples()):
        d = json.loads(f.read_text())
        if "blocks" not in d:
            continue
        listed = {s["id"] for b in d["blocks"] if b["kind"] == "sources" for s in b["items"]}
        assert listed == {i for b in d["blocks"] for i in b.get("sources") or []}, f.name
        for b in d["blocks"]:
            if b["kind"] not in ("sources", "followups"):
                assert set(D._block_sources(b, d["cells"])) <= set(b.get("sources") or []), (f.name, b["kind"])


def test_a_line_with_no_figure_still_names_the_report_it_came_from_and_a_report_no_line_kept_is_not_listed():
    kept, dropped = D.Source({"id": "s2", "name": "A report", "link": "/learn/a"}), D.Source({"id": "s3", "name": "Another"})
    kept.words, dropped.words = ("Alpha makes phones for other brands.",), ("Beta runs hotels in the hills.",)
    d = doc()
    d["blocks"][0]["text"] += " Alpha makes phones for other brands."
    d["blocks"][-1]["items"] = [SRC, kept, dropped]
    out = D.with_sources(d)
    assert out["blocks"][0]["sources"] == ["s1", "s2"] and [s["id"] for s in out["blocks"][-1]["items"]] == ["s1", "s2"] and D.validate(out) == []


PAGE = "Bonds pay a fixed sum. A bond's price falls when yields rise because new bonds pay more. The price can fall by 5% because yields rose."


def test_a_page_s_own_sentence_may_say_why_in_line_one_and_nothing_else_may():
    def faults(text="A bond's price falls when yields rise because new bonds pay more.", kind="concept", link="/learn/bonds", quoted=PAGE, source="s1"):
        cells = {"np.by": D.cell(5.0, "pct", "Sep 2026", "s1")}
        line = {"kind": "verdict", "text": text, **({"quoted": {"source": source, "text": quoted}} if quoted else {})}
        doc = {"v": 1, "type": kind, "subject": {"kind": "concept", "id": "x", "name": "X"}, "private": False, "cells": cells, "blocks": [
            line, {"kind": "scope", "text": "From FinLit's Learn page."}, {"kind": "sources", "items": [{"id": "s1", "name": "FinLit Learn", "link": link}]}]}
        return [f for f in D.validate(doc) if "a cause" in f]
    assert faults() == [] and faults(kind="howto") == [] and faults(link="/glossary#bond") == []
    assert faults(text="The price can fall by 5% because yields rose.")                                    # the page's own, with a figure in it
    assert faults(text="A bond's price drops when yields rise because new bonds pay more.")                # one word changed
    assert faults(text="A bond's price falls when yields rise because new bonds pay")                      # and one cut short
    assert faults(text="Profit fell because sales fell.") and faults(text="Profit fell {np.by} because sales fell.")          # our own code's
    assert faults(text="It is {np.by} here. A bond's price falls when yields rise because new bonds pay more.")               # a figure beside it
    assert faults(quoted="") and faults(source="s2") and faults(kind="results") and faults(link="/stocks/ITC")


def test_line_one_may_hold_the_management_s_own_words_only_as_they_are_quoted_below():
    said = "Rural demand grew 6% because crop incomes improved, and we see it holding."

    def faults(text, kind="management", quoted=said, shown=said, source="s1", speaker="The chief executive"):
        doc = {"v": 1, "type": kind, "subject": {"kind": "company", "id": "ITC", "name": "ITC"}, "private": False, "cells": {}, "blocks": [
            {"kind": "verdict", "text": text, "quoted": {"source": source, "text": quoted}},
            {"kind": "quote", "items": [{"text": shown, "speaker": speaker, "source": "s1"}]},
            {"kind": "sources", "items": [{"id": "s1", "name": "Earnings call, 28 Oct 2026", "link": "https://nsearchives.nseindia.com/a.pdf"}]}]}
        return [f for f in D.validate(doc) if f.startswith("verdict")]
    line = "ITC's chief executive said on the call: \u201cRural demand grew 6% because crop incomes improved\u201d."
    assert faults(line) == []
    assert faults(line.replace("6%", "9%")) and faults(line.replace("\u201c", "").replace("\u201d", ""))          # another figure, or no quotation marks
    assert faults(line, kind="results") and faults(line, shown="Something else.") and faults(line, source="s2") and faults(line, speaker="")
    assert faults(line + " It rose because prices fell.") and faults(line + " Sales rose 4%.")          # FinLit's own words keep the rules
    assert faults(line.replace("said on the call: ", "is right: "))


@pytest.mark.parametrize("words,typed", [("Its CET1 ratio is {a.b}.", None), ("Tier 1 and Tier-2 capital", None), ("Additional Tier 1 bonds", None), ("CET1 of 12.5%", "12.5%"), ("Tier 1.5%", "1.5%"), ("CET 14", "14"), ("Tier 3 towns", "3")])
def test_the_names_of_a_bank_s_capital_are_no_typed_figures(words, typed):
    assert D.typed_figure(words) == typed
