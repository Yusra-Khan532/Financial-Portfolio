"""A question that asks for a decision (ask/answeradvice.py): both sides in the company's own figures, and never a yes, a no or a price ahead."""
import json
import re

import pytest
from test_answer_about import HELD, NAMES, first, who
from test_answer_fill import block

from finlit.ask import answeradvice as V
from finlit.ask import answerdoc as D

ADVISES = re.compile(r"\b(?:you should|we recommend|good (?:buy|time|entry)|worth buying|undervalued|overvalued|cheap|expensive|attractive|avoid|accumulate|upside|downside)\b", re.I)


@pytest.mark.parametrize("sym", NAMES)
@pytest.mark.parametrize("q", ["Should I buy it now?", "Is this a good time to sell?", "What is the target price of this share?"])
def test_both_sides_are_told_and_nothing_is_advised(sym, q):
    doc = V.advice(who(sym), q)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and [b["kind"] for b in doc["blocks"]][:3] == ["verdict", "scope", "twosides"]
    assert first(doc).startswith("FinLit gives no price target" if "target" in q else "FinLit describes and doesn't advise") and "This is not advice." in text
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
