"""The coordinator (27 Dec 2026, reading the owner's 35 questions on live figures): no answer carries a sentence about FinLit's own holding or how
the answer was made ("No plain-words reading of X's figures is held beside them", "No earlier period, peer or driver is held beside X's
figures", "Here is what FinLit's own data shows on this ... (answered from FinLit's data, without a written answer)"), in any path, with the
explained answers on or off; a heading with nothing under it is not printed. The one honest "does not hold" gap line is the exception. Invented
companies and figures only."""
import re

import pytest

from finlit.ask import companyexplain as X
from finlit.ask import explain, explainswitch, ladder
from test_ask_explain_composer import GST
from test_ask_explain_off_pinned_own import GW as LearnGW
from test_ask_explain_off_pinned_own import PIECE
from test_company_default import GW, ROUTES, three  # noqa: F401  (three: the fixture)

HOLDING = re.compile(r"is held beside|own data shows on this|answered from FinLit's data|without a written answer", re.I)


def clean(text):
    assert not HOLDING.search(text or ""), text
    lines = (text or "").split("\n")
    for i, x in enumerate(lines):
        if re.fullmatch(r"\d+\. [A-Z].*", x):
            nxt = next((y for y in lines[i + 1:] if y.strip()), None)
            assert nxt is not None and not re.fullmatch(r"\d+\. [A-Z].*", nxt), f"a heading with nothing under it: {x!r}\n{text}"


@pytest.mark.parametrize("on", [False, True])
async def test_the_learn_data_answer_has_no_intro_about_how_it_was_made(monkeypatch, on):
    if on:
        monkeypatch.setenv(explain.ENV, "on")
    else:
        monkeypatch.delenv(explain.ENV, raising=False)
    got = await ladder.no_model(LearnGW([PIECE]), "How is cement demand doing?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and got["text"]
    clean(got["text"])


async def test_the_model_failed_intro_still_says_why_the_answer_is_not_written(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    got = await ladder.no_model(LearnGW([PIECE]), "How is cement demand doing?")      # DATA_INTRO: the writer failed, said once
    assert got["text"].startswith(ladder.DATA_INTRO)


def test_the_explained_shape_prints_no_reason_line_and_no_empty_heading(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    got = explain.compose("How much GST did the government collect last month?", GST)
    clean("\n".join(got["lines"]))
    assert got["parts"]["missing"]                                        # the reason stays as data for the page and the graders


async def test_the_company_explainer_prints_no_reason_line_and_no_empty_heading(three):
    made = 0
    for q in ("Tell me about Freshfield Power.", "How has Freshfield Power done recently?", "Why did Freshfield Power's profit fall?"):
        card = await X.default_card(GW(ROUTES), q, "FRPOWER")
        if card:
            made += 1
            clean(card["text"])
    assert made >= 2


def test_a_pack_with_nothing_for_meaning_or_context_prints_neither_heading():
    pack = {"company": "Vega Foods", "items": [{"part": "about", "text": "Vega Foods makes packaged snacks. (invented)", "source": "x", "date": None}]}
    got = X.render(pack, "Tell me about Vega Foods.")
    clean(got["text"])
    assert "What it means" not in got["text"] and "Context" not in got["text"]
    assert set(got["parts"]["missing"]) == {"meaning", "context"}


async def test_the_honest_does_not_hold_line_is_the_one_exception(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    got = await ladder.no_model(LearnGW([]), "What is the implied volatility of Vega Foods options before results?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and "doesn't hold" in got["text"]   # the coordinator (27 Dec 2026): one honest sentence on every path, "FinLit doesn't hold …"; the check stays
    clean(got["text"])


def test_the_switch_is_cleared(three):
    explainswitch._request.set(None)
