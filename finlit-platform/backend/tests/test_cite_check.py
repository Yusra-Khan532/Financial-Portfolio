"""The writer's lines checked by the ids they cite (finlit/ask/citecheck.py; the coordinator's terms of 27 Dec 2026, #2724).

A made-up cables maker, Kalinga Cables Ltd (KALCAB), with one quarter against the same quarter a year before."""
import pytest

from finlit.ask import answerdoc as D
from finlit.ask import citecheck as C

SRC = "kalcab_results"
LEARN = "learn_volume"


def _doc():
    cells = {
        "kalcab.rev.q2fy27": D.cell(2410.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.rev.q2fy26": D.cell(2150.0, "inr_cr", "Q2 FY26", SRC, "consolidated"),
        "kalcab.np.q2fy27": D.cell(196.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.np.q2fy26": D.cell(214.0, "inr_cr", "Q2 FY26", SRC, "consolidated"),
        "kalcab.copper.q2fy27": D.cell(812.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.wirevol.q2fy27": D.cell(41.0, "count", "Q2 FY27", SRC, "consolidated"),
        "kalcab.exportrev.q2fy27": D.cell(530.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.domrev.q2fy27": D.cell(1880.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.order.q2fy27": D.cell(9640.0, "inr_cr", "Q2 FY27", SRC, "consolidated"),
        "kalcab.rev.fy26": D.cell(8820.0, "inr_cr", "FY26", SRC, "consolidated"),
    }
    cells["kalcab.obr.q2fy27"] = D.derive("times", "order book at the end of Q2 FY27 over FY26 revenue", ["kalcab.order.q2fy27", "kalcab.rev.fy26"],
                                          cells, "x", "Q2 FY27")
    cells["kalcab.rev.growth"] = D.derive("growth", "this quarter's sales against the same quarter a year before",
                                          ["kalcab.rev.q2fy27", "kalcab.rev.q2fy26"], cells, "pct", "Q2 FY27", signed=True)
    cells["kalcab.np.growth"] = D.derive("growth", "this quarter's net profit against the same quarter a year before",
                                         ["kalcab.np.q2fy27", "kalcab.np.q2fy26"], cells, "pct", "Q2 FY27", signed=True)
    cells["kalcab.np.growth.size"] = D.derive("size", "the size of that change", ["kalcab.np.growth"], cells, "pct", "Q2 FY27")
    cells["kalcab.npm.q2fy27"] = D.derive("share", "net profit as a share of sales", ["kalcab.np.q2fy27", "kalcab.rev.q2fy27"], cells, "pct", "Q2 FY27")
    blocks = [
        {"kind": "quote", "items": [
            {"text": "Net profit fell because copper prices rose faster than the company could pass them on to buyers.", "source": SRC},
            {"text": "Managing director Ravi Sahu said orders from power utilities were the highest in the company's history.", "source": SRC},
            {"text": "The board approved a new plant at Cuttack, and the company's export orders fell.", "source": SRC},
            {"text": "We expect copper prices to settle by the end of the year.", "speaker": "Meera Pattnaik, Chief Financial Officer", "source": SRC}]},
        {"kind": "definition", "text": "Wire volume is the length of wire sold in the period, in thousand kilometres.", "source": LEARN},
        {"kind": "sources", "items": [{"id": SRC, "name": "Kalinga Cables results filing", "link": "https://www.nseindia.com/x", "date": "2026-10-28"},
                                      {"id": LEARN, "name": "FinLit Learn: wire volume", "link": "/learn/wire-volume"}]},
    ]
    return {"subject": {"kind": "company", "id": "KALCAB"}, "private": False, "cells": cells, "blocks": blocks}


NAMES = {"KALCAB": ["Kalinga Cables Ltd", "Kalinga Cables", "Kalinga"], "PARAMWIRE": ["Paramount Wires Ltd", "Paramount Wires"]}


def faults(text):
    return C.check_lines(_doc(), [text], NAMES)[0].faults


RIGHT = [
    "Kalinga Cables' sales were {kalcab.rev.q2fy27} in Q2 FY27, against {kalcab.rev.q2fy26} a year earlier.",
    "Sales rose {kalcab.rev.growth} to {kalcab.rev.q2fy27} in the September 2026 quarter.",
    "Net profit fell {kalcab.np.growth.size} to {kalcab.np.q2fy27} from {kalcab.np.q2fy26}.",
    "Net profit was {kalcab.np.q2fy27}, down from {kalcab.np.q2fy26} a year before.",
    "Copper cost of {kalcab.copper.q2fy27} was about a third of sales of {kalcab.rev.q2fy27}.",
    "The net margin was {kalcab.npm.q2fy27} in Q2 FY27.",
    "Net profit fell because copper prices rose faster than the company could pass them on to buyers [e1].",
    "Managing director Ravi Sahu said orders from power utilities were the highest in the company's history [e2].",
    "The board approved a new plant at Cuttack [e3].",
    "Wire volume is the length of wire sold in the period, in thousand kilometres [e5].",
    "Net profit was a twelfth of sales in the quarter ({kalcab.npm.q2fy27}).",                          # a share named by its part and its whole
    "The order book is {kalcab.obr.q2fy27} the revenue of FY26.",                                     # a worked-out figure's input period
    "Chief financial officer Meera Pattnaik expects copper prices to settle by the end of the year [e4].",  # the quote's speaker
    "Export revenue was 530 crore in Q2 FY27.",                                                        # typed, a measure the table does not know
    "Export revenue was {kalcab.exportrev.q2fy27} in Q2 FY27.",
    "Here is how the two quarters compare.",
    "**Kalinga Cables' quarter**",
    "## What Kalinga Cables said",
    "Sales were 2,410 crore in the quarter.",                                       # typed: exactly one cell holds it
    "Consolidated net profit was {kalcab.np.q2fy27}.",
]

WRONG = [
    ("Sales were {kalcab.np.q2fy27} in Q2 FY27.", "named as revenue"),
    ("Paramount Wires' net profit was {kalcab.np.q2fy27}.", "said of PARAMWIRE"),
    ("Net profit was {kalcab.np.q2fy27} in Q1 FY27.", "said for Q1 FY27"),
    ("Standalone net profit was {kalcab.np.q2fy27}.", "said as standalone"),
    ("Net profit rose {kalcab.np.growth.size} to {kalcab.np.q2fy27}.", "said to rise"),
    ("Net profit was {kalcab.np.q2fy27} crore.", "written after a figure"),
    ("Sales growth stood at about {kalcab.rev.q2fy27}.", "said as a change"),
    ("Sales rose to {kalcab.rev.growth}.", "said as a level"),
    ("Sales rose by {kalcab.rev.q2fy27}.", "said as a change"),
    ("Net profit fell because the board approved a new plant at Cuttack [e3].", "does not state as a cause"),
    ("Copper cost of {kalcab.copper.q2fy27} was about half of sales of {kalcab.rev.q2fy27}.", "not 0.50"),
    ("Managing director Ravi Sahu said export orders were the highest ever [e1].", "rank or comparison"),
    ("Sales were 2,500 crore in the quarter.", "no held figure fits"),
    ("Kalinga Cables won a large order from a railway company.", "a claim with no sentence cited"),
    ("Net profit was {kalcab.np.q3fy27}.", "no such figure"),
    ("A higher net margin means more of each rupee of sales is kept as profit.", "a definition with no Glossary or Learn sentence cited"),
    ("Wire volume is the weight of copper bought in the period.", "a definition with no Glossary or Learn sentence cited"),
    ("Domestic revenue was {kalcab.exportrev.q2fy27} in Q2 FY27.", "the words name another held figure"),
    ("Net profit was nearly double the year before's {kalcab.np.q2fy26} at {kalcab.np.q2fy27}.", "not 2.00"),
    ("Managing director Ravi Sahu said orders from power utilities were not the highest in the company's history [e2].", "the opposite"),
]


@pytest.mark.parametrize("text", RIGHT)
def test_a_right_line_passes(text):
    assert faults(text) == []


@pytest.mark.parametrize("text,why", WRONG)
def test_a_wrong_line_is_cut_for_its_reason(text, why):
    got = faults(text)
    assert got and any(why in f for f in got), got


def test_a_typed_figure_is_attached_to_the_one_cell_that_holds_it():
    line = C.check_lines(_doc(), ["Net profit was Rs 196 crore in Q2 FY27."], NAMES)[0]
    assert line.faults == [] and line.attached == ["kalcab.np.q2fy27"] and line.text == "Net profit was {kalcab.np.q2fy27} in Q2 FY27."


def test_one_cut_line_never_takes_the_others_with_it():
    got = C.check_lines(_doc(), [RIGHT[0], WRONG[0][0], RIGHT[1]], NAMES)
    assert [bool(x.faults) for x in got] == [False, True, False]


def test_a_word_the_check_does_not_know_is_no_contradiction():
    assert faults("Wire volume was {kalcab.wirevol.q2fy27} thousand kilometres in Q2 FY27.") == []



def test_a_finer_measure_named_that_the_figure_is_not_is_a_wrong_figure_under_a_right_number():
    # the coordinator, 27 Dec 2026: "the most important" of the narrow fixes
    assert any("same-store sales" in f for f in faults("Same-store sales of {kalcab.copper.q2fy27} in the quarter."))
    assert any("export" in f for f in faults("Export revenue was {kalcab.rev.q2fy27} in Q2 FY27."))
    assert faults("Export revenue was {kalcab.exportrev.q2fy27} in Q2 FY27.") == []


def test_periods_read_in_their_usual_forms():
    assert C.periods_in("Q2 FY27") == C.periods_in("the September 2026 quarter") == C.periods_in("quarter ended 30 Sep 2026") == {("q", 27, 2)}
    assert C.periods_in("FY27") == {("y", 27, 0)} and C.periods_in("in 2026") == set()


def test_ids_never_reach_the_member_and_the_badges_come_from_them():
    shown, marks = C.member_text(_doc(), "Net profit fell to {kalcab.np.q2fy27} because copper prices rose [e1].")
    assert shown == "Net profit fell to \u20b9196 crore because copper prices rose."
    assert "{" not in shown and "[e" not in shown and marks == [SRC]


def test_a_private_document_holds_nothing_to_cite():
    doc = {**_doc(), "private": True}
    assert C.check_lines(doc, ["Net profit was {kalcab.np.q2fy27}."], NAMES)[0].faults == ["{kalcab.np.q2fy27}: no such figure"]


def test_how_often_figures_were_typed_and_could_not_be_attached():
    got = C.check_lines(_doc(), [RIGHT[0], "Sales were 2,500 crore in the quarter.", "Sales were 2,410 crore in the quarter."], NAMES)
    assert C.uncited_share(got) == pytest.approx(1 / 3)


def test_an_uncited_definition_that_is_the_glossary_sentence_gets_its_badge_not_a_cut():
    line = C.check_lines(_doc(), ["Wire volume is the length of wire sold in the period, in thousand kilometres."], NAMES)[0]
    assert line.faults == [] and line.cites == ["e5"]


def test_a_figure_the_writer_read_with_a_tool_in_this_answer_is_left_to_the_figure_check():
    line = "Free cash flow was 312 crore in FY26."
    assert C.check_lines(_doc(), [line], NAMES)[0].faults
    assert C.check_lines(_doc(), [line], NAMES, tool_text="Free cash flow, FY26: Rs 312 crore")[0].faults == []


# the ruling of 27 Dec 2026: ordinary words are free; the hard content of a claim stands in what it cites
def test_a_claim_in_other_everyday_words_passes():
    assert faults("Margins were squeezed as copper got dearer faster than Kalinga could raise its prices [e1].") == []
    assert faults("Ravi Sahu, the managing director, said utility orders hit a record in the company's history [e2].") == []


def test_a_name_or_place_not_in_the_cited_sentence_is_cut():
    assert any('"Bhubaneswar" is not in the source' in f for f in faults("The board approved a new plant at Bhubaneswar [e3]."))
    assert any('"Anil"' in f for f in faults("Managing director Anil Sahu said utility orders were the highest in the company's history [e2]."))


def test_a_plan_stays_a_plan():
    assert any("said as done" in f for f in faults("Copper prices have settled, the CFO said [e4]."))
    assert faults("The CFO expects copper prices to settle by the end of the year [e4].") == []


def test_a_rank_the_source_does_not_give_is_cut():
    assert any("rank or comparison" in f for f in faults("Kalinga Cables is the largest cable maker in Odisha [e3]."))


def test_the_direction_of_a_cited_sentence_is_kept():
    assert any("opposite" in f for f in faults("Kalinga Cables' export orders rose [e3]."))


def test_a_sentence_about_something_else_is_cut():
    assert any("about something else" in f for f in faults("Kalinga Cables cut its debt sharply [e4]."))


def test_narrow_wording_read_as_it_is_meant():
    assert faults("Net profit made up {kalcab.npm.q2fy27} of revenue in Q2 FY27.") == []
    assert not any("worked out" in f for f in faults("The CFO expects copper prices to settle in the second half [e4]."))
    assert faults("With that, on to what management said on the call.") == []
    assert any("said as a level" in f for f in faults("Kalinga had {kalcab.np.growth.size} of net profit at the end of Q2 FY27."))


def test_a_part_of_a_measure_named_beside_the_whole_is_cut_by_default():
    # not a list of known parts: any word before the name that the figure's id does not carry
    assert any("Utility revenue" in f for f in faults("Utility revenue was {kalcab.rev.q2fy27} in Q2 FY27."))
    assert faults("Kalinga Cables' revenue was {kalcab.rev.q2fy27} in Q2 FY27.") == []
    assert faults("Quarterly revenue was {kalcab.rev.q2fy27} in Q2 FY27.") == []
    assert any("operating" in f for f in faults("Kalinga Cables reported an operating {kalcab.np.q2fy27} in Q2 FY27."))


def test_a_plan_paraphrased_as_done_is_cut_and_a_plant_is_no_plan():
    assert any("said as done" in f for f in faults("The CFO has seen copper prices settle [e4]."))
    assert any("said as done" in f for f in faults("Kalinga Cables has built the new plant at Cuttack [e3]."))


def test_an_uncited_plan_of_the_company_is_a_claim_and_a_short_label_is_not():
    assert any("no sentence cited" in f for f in faults("The company plans to list its wire arm next year."))
    assert faults("Q2 FY27 at a glance") == []


def test_a_count_shown_bare_takes_its_scale_word_and_a_level_said_by_is_cut():
    doc = _doc()
    doc["cells"]["kalcab.km.q2fy27"] = D.cell(48.6, "count", "Q2 FY27", SRC, "consolidated")
    got = lambda t: C.check_lines(doc, [t], NAMES)[0].faults        # noqa: E731
    assert got("Kalinga Cables sold {kalcab.km.q2fy27} thousand kilometres of wire in Q2 FY27.") == []
    assert any("said as a change" in f for f in got("Wire sold grew by {kalcab.km.q2fy27} thousand kilometres in the quarter."))


def test_a_loss_that_shrank_is_a_figure_that_rose():
    doc = _doc()
    cells = doc["cells"]
    cells["kalcab.np.q2fy27"] = D.cell(-50.0, "inr_cr", "Q2 FY27", SRC, "consolidated")
    cells["kalcab.np.q2fy26"] = D.cell(-80.0, "inr_cr", "Q2 FY26", SRC, "consolidated")
    cells["kalcab.np.diff"] = D.derive("difference", "the change", ["kalcab.np.q2fy27", "kalcab.np.q2fy26"], cells, "inr_cr", "Q2 FY27")
    cells["kalcab.np.diff.size"] = D.derive("size", "its size", ["kalcab.np.diff"], cells, "inr_cr", "Q2 FY27")
    got = lambda t: C.check_lines(doc, [t], NAMES)[0].faults        # noqa: E731
    assert got("The net loss shrank by {kalcab.np.diff.size} from a year ago.") == []
    assert got("The net loss widened by {kalcab.np.diff.size} from a year ago.")
