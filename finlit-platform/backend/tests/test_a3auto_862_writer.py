"""Task #862 (FinLit AI plan A3-auto), step b: the writer's brief and the runner side of the deep report writer.

The brief offers each prose slot only its own figures, within the small model's context; the runner writes each slot, checks it (no digit
outside a handle, only the slot's handles, no markup, no advice or judgement, inside its word range), writes it once more with the reasons, and
sends back a held slot empty with its reasons. The server checks again in full (autowrite.handles.Registry.check) when it assembles the report.
The model itself is measured by scripts/deep_writer_measure.py on a free machine (numbers in docs/finlit-ai/A3-AUTO.md); here a stand-in writer.
"""

import json
import re
from pathlib import Path

import pytest

from finlit.learn import checks
from finlit.learn.autowrite import brief, handles, sections
from finlit.world.offload import deep_writer

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
PILOT = ("A-I-financial-services--banks", "A-I-construction-materials--cement-cement-products", "A-I-information-technology--it-software",
         "A-I-healthcare--pharmaceuticals-biotechnology", "A-I-automobile-and-auto-components--automobiles")


def _doc(doc_id="A-I-automobile-and-auto-components--automobiles"):
    f = json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg)
    return f, reg, rep, brief.doc_brief(rep, reg, f)


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_slot_brief_fits_the_context_and_offers_only_real_handles(doc_id):
    f, reg, rep, b = _doc(doc_id)
    assert [s["id"] for s in b["slots"]] == [s.id for s in rep.slots()]
    for s in b["slots"]:
        assert brief.size_of(s) <= brief.MAX_CHARS + len(s["brief"]) + len(brief.RULES)
        assert all(reg.has(h["id"]) and reg.handles[h["id"]].text == h["text"] for h in s["handles"])
        assert len({h["id"] for h in s["handles"]}) == len(s["handles"])
        assert any(h["id"] == "g.date" for h in s["handles"])          # every slot can name the day its figures are of


def test_a_company_paragraph_is_offered_that_companys_figures_only():
    f, reg, rep, b = _doc()
    s = next(x for x in b["slots"] if x["id"] == "cos.MARUTI")
    ids = [h["id"] for h in s["handles"]]
    assert "c.MARUTI.pe" in ids and "r.MARUTI.revenue" in ids
    assert not [i for i in ids if i.startswith(("c.", "r.")) and ".MARUTI." not in i]
    pack = [h for h in s["handles"] if h["id"].startswith("p.")]
    assert all("maruti" in h["means"].lower() for h in pack)


def test_a_policy_slot_draws_on_the_packs_policy_section_and_a_peer_reading_on_the_leaders():
    f, reg, rep, b = _doc()
    pol = next(x for x in b["slots"] if x["id"] == "policy.read")
    assert pol["handles"] and all(h["id"].startswith(("g.", "p.quick.pol.")) for h in pol["handles"])
    peer = next(x for x in b["slots"] if x["id"] == "peer.read")
    named = {h["id"].split(".")[1] for h in peer["handles"] if h["id"].startswith("c.")}
    assert named <= {c["symbol"] for c in sections.leaders(f)[:brief.PEERS]} and len(named) >= 5


def test_the_runners_words_lists_are_the_sites():
    assert [p for p, _why in checks.CALLS if "dhan" not in p] == list(deep_writer.CALLS)
    assert deep_writer.JUDGE.pattern == handles.JUDGE.pattern
    assert deep_writer.HANDLE.pattern == handles.HANDLE.pattern
    assert deep_writer.FILTERS == handles.FILTERS


def _slot(words=(20, 60)):
    return {"id": "peer.read", "brief": "b", "words": list(words), "aspects": [],
            "handles": [{"id": "g.median_roe", "text": "12.3%", "means": "m"}, {"id": "c.M&M.name", "text": "Mahindra & Mahindra", "means": "m"}]}


@pytest.mark.parametrize("text, why", [
    ("Returns rose 12% across the group while the median stayed " + "level " * 20, "digits typed"),
    ("The median is {{g.median_pe}} " + "and so on " * 10, "not in the list"),
    ("Investors should buy these shares now " + "word " * 20, "advice"),
    ("The shares look cheap against {{g.median_roe}} " + "word " * 20, "judgement"),
    ("<b>Bold</b> {{g.median_roe}} " + "word " * 20, "markup"),
    ("Short {{g.median_roe}}.", "too short"),
    ("{{g.median_roe}} " + "word " * 200, "too long"),
    ("{{g.median_roe|sideways}} " + "word " * 20, "not a filter"),
])
def test_the_runner_holds_a_slot_with_a_digit_a_stranger_handle_advice_or_the_wrong_length(text, why):
    assert any(why in w for w in deep_writer.check(text, _slot())), deep_writer.check(text, _slot())


def test_a_slot_is_written_again_with_the_reasons_and_held_when_it_fails_twice():
    calls = []

    def writer(messages, max_tokens):
        calls.append(messages[-1]["content"])
        if len(calls) == 1:
            return "<think></think>The median return on equity was 12.4% " + "word " * 20, 30      # no handle's figure
        if len(calls) == 2:
            return "**The median** return on equity is {{g.median_roe}}, led by {{c.M&M.name}}. " + "word " * 20, 30
        return "Still 12% wrong " + "word " * 20, 30

    doc = {"doc_id": "d1", "title": "T", "level": "industry", "as_of": "2026-12-17", "rules": "r", "slots": [_slot(), dict(_slot(), id="val.read")]}
    out = deep_writer.compute({"docs": [doc]}, writer=writer, clock=iter(range(0, 10000)).__next__)
    res = out["docs"][0]
    assert res["slots"]["peer.read"].startswith("The median return on equity is {{g.median_roe}}")    # the second try, cleaned
    assert res["retried"] == 1 and res["first_try"] == 0
    assert "digits typed outside a handle" in calls[1] and "/no_think" in calls[0]
    assert "val.read" in res["held"] and res["held"]["val.read"][0].startswith("digits")
    assert out["task"] == "deep-writer" and out["tokensPerSecond"] is not None


def test_the_budget_stops_starting_new_docs_and_a_failing_writer_holds_the_slot():
    def boom(messages, max_tokens):
        raise RuntimeError("no model")
    docs = [{"doc_id": f"d{i}", "slots": [_slot()]} for i in range(3)]
    ticks = iter([0, 0, 0, 0, 0, 0, 0, 0, 5000, 5000, 5000, 5000, 5000, 5000])
    out = deep_writer.compute({"docs": docs}, writer=boom, clock=lambda: next(ticks, 9999), budget_s=100)
    assert out["docs"][0]["held"]["peer.read"] == ["the writer failed"]
    assert out["dropped"].get("time", 0) >= 1


def test_the_runner_module_prints_nothing_and_imports_only_the_standard_library():
    src = (ROOT / "backend" / "finlit" / "world" / "offload" / "deep_writer.py").read_text(encoding="utf-8")
    assert "print(" not in src
    top = [ln for ln in src.splitlines() if re.match(r"^(import|from) ", ln)]
    assert all(re.match(r"^(from __future__|import re|import time|from typing)", ln) for ln in top), top


def test_written_prose_passes_the_servers_full_check_and_assembles_traced():
    f, reg, rep, b = _doc()
    s = next(x for x in b["slots"] if x["id"] == "peer.read")
    text = ("The largest companies differ most in their returns. {{c.BAJAJ-AUTO.name}} earns a return on equity of {{c.BAJAJ-AUTO.roe}}, "
            "against a median of {{g.median_roe}} for the companies worth {{g.big}} or more. " + "The leaders also differ on growth. " * 22)
    assert deep_writer.check(text, s) == [] and reg.check(text) == []
    doc, held = sections.assemble(rep, reg, {"peer.read": text})
    assert "peer.read" not in held


def test_a_figure_the_model_copied_from_its_list_becomes_that_handle_and_a_stranger_stays():
    f, reg, rep, b = _doc()
    s = next(x for x in b["slots"] if x["id"] == "peer.read")
    text, problems = deep_writer.bind("The five largest hold 75.8% of the value. Mahindra & Mahindra trades at a P/E of 22.2×, and its value is "
                                      "₹4,31,287 Cr. Somebody else earns 99.9%.", s)
    assert "{{g.top5}}" in text and "{{c.M&M.pe}}" in text and "{{c.M&M.value}}" in text
    assert "99.9%" in text and problems == []                         # not a handle's figure: left for the check to hold
    assert any("digits typed" in w for w in deep_writer.check(text, s))


def test_two_handles_with_the_same_figure_are_told_apart_by_the_sentence_or_the_slot_is_held():
    slot = {"id": "val.read", "words": [0, 500], "handles": [
        {"id": "g.median_pe", "text": "31.6×", "means": "median"}, {"id": "c.MARUTI.pe", "text": "31.6×", "means": "Maruti's P/E"},
        {"id": "c.MARUTI.name", "text": "Maruti Suzuki India", "means": "name"}]}
    t1, p1 = deep_writer.bind("Maruti Suzuki India trades at 31.6×.", slot)
    t2, p2 = deep_writer.bind("The median P/E of the companies is 31.6×.", slot)
    assert t1 == "Maruti Suzuki India trades at {{c.MARUTI.pe}}." and p1 == []
    assert t2 == "The median P/E of the companies is {{g.median_pe}}." and p2 == []


def test_a_figure_in_a_sentence_about_another_company_and_the_wrong_direction_are_held():
    slot = {"id": "peer.read", "words": [0, 500], "handles": [
        {"id": "c.A.name", "text": "Alpha Motors", "means": "n"}, {"id": "c.B.name", "text": "Beta Cars", "means": "n"},
        {"id": "c.A.roe", "text": "20.1%", "means": "A's ROE"}, {"id": "c.A.ret_1y", "text": "5.0%", "means": "A's return", "sign": "−"},
        {"id": "g.median_roe", "text": "12.0%", "means": "median"}]}
    assert any("Alpha Motors's figure" in w for w in deep_writer.attribution("Beta Cars earns a return on equity of {{c.A.roe}}.", slot))
    assert deep_writer.attribution("Alpha Motors earns {{c.A.roe}}. Its shares {{c.A.ret_1y|rose}} {{c.A.ret_1y}}.", slot) == []
    assert any("wrong direction" in w for w in deep_writer.attribution("Alpha Motors' shares rose {{c.A.ret_1y}} over the year.", slot))
    assert any("group's figure" in w for w in deep_writer.attribution("Alpha Motors earns {{g.median_roe}}.", slot))
    assert deep_writer.attribution("Alpha Motors earns {{c.A.roe}} against a median of {{g.median_roe}}.", slot) == []


def test_names_with_a_digit_and_the_labels_years_are_not_figures_but_other_years_are():
    slot = {"id": "x", "words": [0, 500], "handles": [{"id": "q.label", "text": "Jul–Sep 2026", "means": "q"},
                                                       {"id": "p.quick.pol.1", "text": "18%", "means": "a"}, {"id": "p.quick.pol.5", "text": "18%", "means": "b"}]}
    assert deep_writer.bare_figures("2/3-wheelers near their 52-week high in 2026.", ["Jul–Sep 2026"]) == []
    assert deep_writer.bare_figures("Sales doubled since 2019.", ["Jul–Sep 2026"]) == ["2019."]
    text, problems = deep_writer.bind("GST on small cars is 18%.", slot)
    assert text == "GST on small cars is {{p.quick.pol.1}}." and problems == []          # the same pack figure twice: either handle
    reg = handles.Registry(json.loads((FACTS / "A-I-automobile-and-auto-components--automobiles.json").read_text(encoding="utf-8")))
    assert reg.check("Two-wheeler and 2/3-wheelers makers reported in 2026 near their 52-week highs.") == []
    assert any("2019" in e for e in reg.check("They have grown since 2019."))


def test_a_false_highest_or_lowest_is_held_and_a_true_one_passes():
    f, reg, rep, b = _doc()
    s = next(x for x in b["slots"] if x["id"] == "peer.read")
    bad = "Maruti Suzuki India has the highest P/E at {{c.MARUTI.pe}}. Maruti Suzuki India showed the highest return, {{c.MARUTI.ret_1y}}."
    why = deep_writer.superlatives(bad, s)
    assert len(why) == 2 and "TVS Motor Company's is higher" in why[0]
    assert deep_writer.superlatives("TVS Motor Company has the highest P/E at {{c.TVSMOTOR.pe}}.", s) == []
    assert deep_writer.superlatives("Hero MotoCorp has the lowest P/E, {{c.HEROMOTOCO.pe}}.", s) == []
    assert deep_writer.superlatives("Mahindra & Mahindra leads at {{c.M&M.value}}, followed by Maruti Suzuki India at {{c.MARUTI.value}}.", s) == []
    assert deep_writer.superlatives("Mahindra & Mahindra is the largest, and Maruti Suzuki India is the second largest at {{c.MARUTI.value}}.", s) == []
    assert deep_writer.capitalise("the median is high. it rose.") == "The median is high. It rose."


def test_a_comparison_must_agree_with_the_two_figures_it_sits_between():
    f, reg, rep, b = _doc()
    s = next(x for x in b["slots"] if x["id"] == "peer.read")
    # 1.7B's error of 20 Dec 2026: Maruti's 12.3% called higher than Mahindra & Mahindra's 19.8%
    assert deep_writer.comparisons("Maruti Suzuki India earns {{c.MARUTI.roe}}, higher than the {{c.M&M.roe}} of Mahindra & Mahindra.", s)
    assert deep_writer.comparisons("Mahindra & Mahindra earns {{c.M&M.roe}}, higher than Maruti Suzuki India's {{c.MARUTI.roe}}.", s) == []
    assert deep_writer.comparisons("Maruti Suzuki India's {{c.MARUTI.roe}} is lower than the {{c.M&M.roe}} of Mahindra & Mahindra.", s) == []
    assert deep_writer.comparisons("Mahindra & Mahindra has a return on equity of {{c.M&M.roe}}, while Maruti Suzuki India has a higher return "
                                   "on equity of {{c.MARUTI.roe}}.", s)                       # the 1.7B sentence of 20 Dec 2026
    q = next(x for x in b["slots"] if x["id"] == "quarter.read")
    assert deep_writer.comparisons("The combined margin widened from {{q.op_margin_yago}} to {{q.op_margin}}.", q) == []   # 10.4% to 11.1%
    assert deep_writer.comparisons("The combined margin narrowed from {{q.op_margin_yago}} to {{q.op_margin}}.", q)
