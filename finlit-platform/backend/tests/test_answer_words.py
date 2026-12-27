"""What a words request tells its writer about each figure and each sentence (ask/answerwords.py)."""
import pytest
from test_answer_about import who
from test_answer_compare import compare
from test_answer_fill import reason, results

from finlit.ask import answerabout as A
from finlit.ask import answerdoc as D
from finlit.ask import answerwords as W


def facts(doc):
    return {c["id"]: c for c in W.requests(doc)[0]["cells"]}


def test_a_figure_says_whose_it_is_what_it_measures_and_which_way_it_went():
    f = facts(results("ITC"))
    assert (f["np.now"]["company"], f["np.now"]["measure"], f["np.now"]["unit"], f["np.now"]["direction"], f["np.now"]["against"]) == ("ITC", "np", "inr_cr", "down", "np.then")
    assert f["rev.by"]["direction"] == "up" and f["op.by"]["direction"] == "down" and f["op.by"]["value"] > 0             # a size has no sign: its way is told
    assert "direction" not in f["np.then"] and "loss" not in f["np.now"]


def test_a_loss_says_whether_it_narrowed():
    f = facts(results("IDEA"))["np.now"]
    assert (f["direction"], f["loss"]) == ("down", "widened")
    assert facts(results("TMPV"))["np.now"]["loss"] == "from a profit"


def test_a_comparison_s_figure_belongs_to_its_company():
    f = facts(compare("MARUTI", "TMPV"))
    assert {c["company"] for i, c in f.items() if i.startswith("a.")} == {"MARUTI"} and {c["company"] for i, c in f.items() if i.startswith("b.")} == {"TMPV"}
    assert f["a.np.now"]["measure"] == f["b.np.now"]["measure"] == "np"


@pytest.mark.parametrize("make", [A.overview, A.change])
def test_a_place_is_given_only_its_own_measures_and_every_code_line_passes(make):
    doc = make(who("TITAN"))
    asks = W.requests(doc)
    row = next((a for a in asks if a["block"] == "table"), None)
    assert (row is None) == (make is A.change)                       # its table is a row for each year: figures alone, with no words to write
    if row:
        assert {c["measure"] for c in row["cells"]} == {"rev"} and {c["company"] for c in row["cells"]} == {"TITAN"}
    assert W.fill(doc, [{"slot": a["slot"], "text": a["now"]} for a in asks])[1] == []


def test_the_evidence_is_the_sentences_the_document_holds_and_a_line_may_name_only_those():
    doc = results("MARUTI", reasons=[reason()])
    got = W.evidence(doc)
    assert [(e["id"], e["company"]) for e in got] == [("e1", "MARUTI"), ("e2", "")] and got[0]["text"].startswith("Our margins were lower")
    assert got[1]["kind"] == "finlit" and str(W._sources(doc)[got[1]["source"]]["link"]).startswith("/glossary")          # a Glossary meaning can be cited, as a Learn page can
    slot = W.requests(doc)[0]["slot"]
    out, refused = W.fill(doc, [{"slot": slot, "text": "Net profit fell {np.by} [e1]."}])
    assert refused == [] and out["blocks"][0]["text"] == "Net profit fell {np.by}."
    assert "evidence" in W.fill(doc, [{"slot": slot, "text": "Net profit fell {np.by} [e9]."}])[1][0]["why"]
    assert W.evidence({**doc, "private": True}) == [] and len(W.evidence(A.lately(who("ETERNAL"), "2026-12-27"))) == 2 and D.validate(doc) == []


def test_a_writer_that_cites_by_id_gets_every_figure_every_sentence_and_their_sources():
    """The form agreed with the writer's side (#2724): figures by cell id, sentences by evidence id, and the badges both lead to."""
    from finlit.ask import answersector
    doc = answersector.sector("Explain the banking sector", ("free", "paid"))
    held = W.facts(doc)
    assert set(held) == set(doc["cells"]) and all({"value", "display", "unit", "period", "basis", "source", "measure", "company"} <= set(f) for f in held.values())
    lines = W.evidence(doc)
    assert lines and [e["id"] for e in lines] == [f"e{i + 1}" for i in range(len(lines))] and {e["kind"] for e in lines} == {"finlit"} and not any("{" in e["text"] for e in lines)
    cid = next(iter(held))
    ids = [s["id"] for s in next(b for b in doc["blocks"] if b["kind"] == "sources")["items"]]
    got = W.badges(doc, f"Loans grew {{{cid}}} [e1].")
    assert set(got) == {held[cid]["source"], lines[0]["source"]} and got == [i for i in ids if i in got] and W.badges(doc, "No figure here.") == []
    assert W.facts({**doc, "private": True}) == {} and W.evidence({**doc, "private": True}) == []
