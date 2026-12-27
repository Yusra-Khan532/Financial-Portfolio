"""How a company is valued (ask/answervalue.py): beside its peers, beside its own years, and never a judgement. The companies and figures are made up."""
import re

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answervalue as V

NAMES = {"BETAPNT": "Beta Paints", "GAMMAPNT": "Gamma Coatings", "DELTAPNT": "Delta Colours", "EPSPNT": "Epsilon Paints", "ZETAPNT": "Zeta Paints"}


def f(pe, roe, growth):
    return {"pe": pe, "roe": roe, "sales_cagr": growth, "as_of": "2026-12-26"}


def who(past=None, **more):
    ratios = {"latest": {"pe": {"value": 52.0, "period": "TTM"}}, **({"valuationHistory": {"periods": list(past), "rows": {"pe": list(past.values())}}} if past else {})}
    return {"symbol": "ALPHAPNT", "name": "Alpha Paints", "names": NAMES, "ratios": ratios, "peers": {"figures": {
        "ALPHAPNT": f(52.0, 24.0, 11.0), "BETAPNT": f(41.0, 18.0, 12.0), "GAMMAPNT": f(25.0, 9.0, 9.5), "DELTAPNT": f(33.0, 15.0, 8.0), "EPSPNT": f(None, None, None), "ZETAPNT": f(35.0, 13.0, 9.0)}}, **more}


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def test_beside_its_peers_highest_first_with_the_middle_and_the_limit_once():
    doc = V.value(who())
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc).startswith("Alpha Paints trades at 52.0 times its yearly profit, above all four peers with a P/E (25.0 times to 41.0 times).")
    assert [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]][:2] == ["Alpha Paints", "Beta Paints"] and "34.0 times" in text
    assert text.count("FinLit doesn't hold its own P/E of past years") == 1 and "past years" in D.to_text(doc).split("\n\n")[1] and doc["links"]["Beta Paints"] == "/stocks/BETAPNT"
    assert not re.search(r"\b(?:cheap|expensive|attractive|fair|overvalued|undervalued)\b", text, re.I)


def test_beside_its_own_years_when_they_are_held():
    past = {"FY22": 90.1, "FY23": 85.2, "FY24": None, "FY25": 58.0, "FY26": 60.3}
    doc = V.value(who(past))
    assert D.validate(doc) == [] and "below its own range of 58.0 times to 90.1 times at the year ends from FY22 to FY26" in first(doc)
    assert block(doc, "chart")["x"] == ["FY22", "FY23", "FY25", "FY26"] and "doesn't hold its own P/E" not in D.to_text(doc)
    alone = V.value(who(past, peers=None))
    assert D.validate(alone) == [] and block(alone, "table") is None and "peers" not in D.to_text(alone)


def test_nothing_to_set_it_beside_or_a_loss_gives_no_document():
    assert V.value(who(peers=None)) is None
    w = who()
    w["peers"]["figures"]["ALPHAPNT"]["pe"] = -4.0
    assert V.value(w) is None
    assert V.value(who(names={"BETAPNT": "Beta Paints"})) is None                         # peers FinLit's list does not name are not shown by their code


@pytest.mark.parametrize("level", ["most", "unproven"])
def test_a_p_e_that_rests_on_one_off_items_is_not_answered_with(level):
    w = who()
    w["ratios"]["oneOff"] = {"pe": {"kind": "gain", "level": level}}
    assert V.value(w) is None


def test_a_smaller_one_off_is_named_beside_the_figure_and_an_unknown_one_is_not_denied():
    w = who()
    w["ratios"]["oneOff"] = {"pe": {"kind": "gain", "level": "some", "exceptionalCr": 640.0, "period": "the four quarters to Sep 2026", "pbtWithoutCr": 2100.0}}
    doc = V.value(w)
    assert D.validate(doc) == [] and "holds a one-off gain of \u20b9640 crore, so without it the P/E would be higher" in D.to_text(doc)
    w["ratios"]["oneOff"] = {"pe": {"level": "unknown"}}
    assert "one-off" not in D.to_text(V.value(w))
