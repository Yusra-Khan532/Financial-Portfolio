"""A question that asks for a decision (ask/answeradvice.py): both sides in the company's own figures, and never a yes, a no or a price ahead."""
import json
import re

import pytest
from test_answer_about import HELD, NAMES, first, who
from test_answer_fill import block

from finlit.ask import answeradvice as V
from finlit.ask import answerdoc as D
from finlit.ask import companywords as W

ADVISES = re.compile(r"\b(?:you should|we recommend|good (?:buy|time|entry)|worth buying|undervalued|overvalued|cheap|expensive|attractive|avoid|accumulate|upside|downside)\b", re.I)


@pytest.mark.parametrize("sym", NAMES)
@pytest.mark.parametrize("q", ["Should I buy it now?", "Is this a good time to sell?", "What is the target price of this share?"])
def test_both_sides_are_told_and_nothing_is_advised(sym, q):
    doc = V.advice(who(sym), q)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and [b["kind"] for b in doc["blocks"]][:3] == ["verdict", "scope", "twosides"]
    # the substance first and the limit last: the wording asked for on 27 Dec 2026, before this file was merged
    assert (first(doc).startswith("FinLit gives no price target") if "target" in q else "advis" not in first(doc)) and block(doc, "nothold")["text"].startswith("This is not advice.")
    assert "figures don't show why" not in text and len(first(doc).split()) <= 45
    assert not ADVISES.search(text) and not D.CAUSAL.search(text)
    sides = block(doc, "twosides")
    assert (sides["left"]["title"], sides["right"]["title"]) == ("What stands for it", "What stands against it")
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))


def test_what_is_paid_is_said_without_a_judgement_and_a_bent_ratio_is_refused():
    rows = {r["cells"]["name"]["text"]: r for r in block(V.advice(who("TITAN")), "table")["rows"]}
    assert set(rows) == {"P/E", "Return on capital (ROCE)", "Debt against equity"} and all(r["good"] == "none" for r in rows.values())
    idea = V.advice(who("IDEA", ratios={"latest": {"pe": {"value": 3.18, "period": "TTM"}, "roce": {"value": 38.47, "period": "TTM"}}}))
    assert "3.2 times" not in D.to_text(idea) and "38.5%" not in D.to_text(idea)


def test_no_document_without_years():
    w = who("TITAN")
    w["fin"] = {"yearly": {}, "quarterly": HELD["TITAN"]["fin"]["quarterly"]}
    assert V.advice(w) is None


def told(sym, **more):
    w = {**who(sym), "words": W.company_words(sym, ("free", "paid")), **more}
    return w, V.advice(w, "Should I buy it?")


def side(doc, s):
    return [D.said(p, doc["cells"]) for p in block(doc, "twosides")[s]["points"]]


def test_line_one_is_what_it_is_best_at_the_price_and_the_main_point_against_it():
    w, doc = told("TITAN")
    assert first(doc) == ("Titan Company earned \u20b92,393 crore in the Sep 2026 quarter, up 113.7% on the year, or 54% without a one-time gain. Its price is 60.4 times a year's profit. "
                          "Against it: 27.2% of profit before tax came from other income, that gain included.")
    w["ratios"]["valuationHistory"] = {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"pe": [80.1, None, 61.0, 64.4]}}
    assert V._history(w) == (61.0, 80.1, "FY23 to FY26", 64.4) and V._history(who("DIXON")) is None
    doc = V.advice(w, "Should I buy Titan?")
    assert "since FY23" in first(doc) and "between 61.0 times and 80.1 times" in D.to_text(doc) and "Against it: 27.2% of profit before tax is other income." in first(doc) and D.validate(doc) == []


def test_each_side_is_specific_and_from_the_company_s_own_report():
    _, dixon = told("DIXON")
    against = side(dixon, "right")
    assert against[0] == "Dixon's phone incentive has ended, and its operating margin was 2.7% in Jul\u2013Sep 2026." and any("Aditya Infotech" in p for p in against)
    assert side(dixon, "left")[0] == "Sales in FY26 were 7.6 times the FY21 figure, and grew every year."
    _, titan = told("TITAN")
    assert any("27.2%, came from other income" in p for p in side(titan, "right")) and any("excluding a non-operating fair-value gain rose 54%" in p for p in side(titan, "left"))
    assert "Whether profit holds up without other income" in block(titan, "points")["items"][0]["claim"] and len(block(titan, "points")["items"]) == 3


def test_a_debt_is_never_a_strength_and_a_fall_never_stands_for_it():
    for s in NAMES:
        _, doc = told(s)
        assert D.validate(doc) == [] and len(block(doc, "twosides")["left"]["points"]) <= 3
        assert not any(re.search(r"\b(?:owes?|fell|loss|negative|narrowed|exposed)\b", p) for p in side(doc, "left")), s
        assert not any(re.search(r"\b(?:largest|highest|not exposed)\b", p) for p in side(doc, "right")), s


def test_the_peers_middle_figure_stands_beside_each_ratio_with_its_day():
    peers = {"figures": {k: {"pe": v, "debt_to_equity": 0.5, "as_of": "2026-12-24"} for k, v in (("A", 30.2), ("B", 41.0), ("C", 55.0), ("TITAN", 60.0))}}
    _, doc = told("TITAN", peers=peers)
    rows = {r["cells"]["name"]["text"]: r["cells"]["peers"] for r in block(doc, "table")["rows"]}
    assert doc["cells"][rows["P/E"]["cell"]]["value"] == 41.0 and doc["cells"]["peer.pe"]["period"] == "as of 24 Dec 2026" and rows["Return on capital (ROCE)"] == {"blank": "not held"}
    peers["figures"].pop("C")
    _, doc = told("TITAN", peers=peers)                              # two are no group
    assert "peers" not in block(doc, "table")["rows"][0]["cells"]


def test_a_free_member_s_answer_holds_nothing_of_the_paid_report():
    free = V.advice({**who("DIXON"), "words": W.company_words("DIXON", ("free",))}, "Should I buy it?")
    assert D.validate(free) == [] and "incentive" not in D.to_text(free) and "FinLit Learn" not in D.to_text(free)


def test_a_one_time_gain_stands_beside_the_growth_in_line_one():
    _, doc = told("TITAN")
    assert D.validate(doc) == [] and first(doc).startswith("Titan Company earned \u20b92,393 crore in the Sep 2026 quarter, up 113.7% on the year, or 54% without a one-time gain.") and "27.2% of" in first(doc)


def test_line_one_gives_the_reason_the_other_answers_give_on_every_plan():
    paid, free = V.advice({**who("DIXON"), "words": W.company_words("DIXON", ("free", "paid"))}, ""), V.advice({**who("DIXON"), "words": W.company_words("DIXON", ("free",))}, "")
    assert "down 48.7% on the year, after a smaller fair-value gain on its Aditya Infotech stake than a year earlier." in first(paid)
    assert "down 48.7% on the year, and lower other income took away \u20b9427 crore." in first(free) and "Against it: operating margin 2.7%, down from 3.8%." in first(free)


def test_a_thin_side_is_filled_from_the_years_of_return_on_capital_and_never_with_a_debt():
    doc = V.advice({**who("DIXON"), "words": W.company_words("DIXON", ("free",))}, "")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "- In every year held from FY19 to FY26 it earned at least 19.4% on the money put into the business (ROCE)." in text and "owes little" not in text
    told = who("ETERNAL")
    assert "it earned at most 2.9% on the money put into the business (ROCE)" in D.to_text(V.advice(told, ""))
    told = {**told, "ratios": {**told["ratios"], "history": {"periods": ["FY25", "FY26"], "rows": {"roce": [2.0, 3.0]}}}}          # two years are no record
    assert "In every year held" not in D.to_text(V.advice(told, ""))


def test_a_median_says_whose_it_is_and_what_a_company_does_is_no_reason_for_it():
    text = D.to_text(V.advice({**who("RELIANCE"), "words": W.company_words("RELIANCE", ("free", "paid"))}, ""))
    assert "ROCE was 9.1%, below 13.8%, the median of the companies in FinLit's Energy report." in text and "refineries" not in text.split("What stands against it")[0]
    assert "- Its operating margin was 17.0% in the Sep 2026 quarter, against 17.7% a year earlier." in text
