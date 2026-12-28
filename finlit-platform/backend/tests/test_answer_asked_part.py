"""The part a question asked for, in line one or named as missing (the company run of 28 Dec 2026): where the revenue comes from (COM-01), a P/E
against its own past (COM-21), how a company earns and a report's subject on a plan whose reports are closed (COM-04, OWN-20)."""
import pytest
from test_answer_about import first
from test_answer_about import who as real
from test_answer_gate import asked, plan_lines
from test_answer_held import who as cedar
from test_answer_value import who as alpha

from finlit.ask import answerabout as A
from finlit.ask import answerdoc as D
from finlit.ask import answerheld as H
from finlit.ask import answerreport as R
from finlit.ask import answersend as S
from finlit.ask import answervalue as V

OWN = "Is Alpha Paints expensive compared with its own 10-year average P/E?"


@pytest.mark.parametrize("q,asks", [("What does Titan do, and where does most of its revenue come from?", True), ("What does ITC do and where does the money come from?", True),
                                    ("What brings in the largest share of its sales?", True), ("What does it do, and does most of its revenue come from abroad?", False), ("Tell me about Titan.", False), ("Where is Titan based?", False), ("Where did its shares go this year?", False)])
def test_which_questions_ask_where_the_revenue_comes_from(q, asks):
    assert A.asks_source(q) is asks


@pytest.mark.parametrize("main,line", [
    ({"held": True, "share": 81.4, "segment": "Passenger vehicles", "label": "Sep 2026"}, "Its largest segment is Passenger vehicles, with 81.4% of its segments' revenue in Sep 2026."),
    ({"held": False}, "FinLit hasn't read how its revenue splits by business."), ({"held": True, "share": None, "segment": None, "label": "Sep 2026"}, "FinLit hasn't read how its revenue splits by business."),
    ({"held": False, "broke": True}, "FinLit couldn't read how its revenue splits by business just now.")])
def test_the_split_or_its_absence_stands_in_line_one(main, line):
    doc = A.overview(real("MARUTI", main=main))
    assert D.validate(doc) == [] and line in first(doc) and D.words_in(doc["blocks"][0]["text"], doc["cells"]) <= 45
    assert "revenue by segment, from its own filing" in D.to_text(D.with_sources(doc)) if main.get("share") else "splits by business" in first(doc)
    assert "Sep 2026 quarter its net profit" in D.to_text(doc)          # the quarter keeps its place below
    assert "splits" not in first(A.overview(real("MARUTI")))


def test_its_own_past_is_said_first_when_it_is_not_there():
    doc = V.value(alpha(), OWN)
    # the coordinator, 28 Dec 2026, point 23: "It" read as the past P/E
    assert D.validate(doc) == [] and first(doc) == ("Alpha Paints trades at 52.0 times its yearly profit. FinLit doesn't hold its P/E of past years to set that against. "
                                                  "That P/E is above all four peers with a P/E (25.0 times to 41.0 times).")
    assert D.to_text(doc).count("past years") == 1
    free = V.value(alpha(shut=True), OWN)                  # held for another plan: never said not to be held
    assert D.validate(free) == [] and "doesn't hold" not in first(free) and "can't set that beside its own past years" in first(free)
    held = V.value(alpha({"FY22": 90.1, "FY23": 85.2, "FY25": 58.0, "FY26": 60.3}), OWN)
    assert "in the middle of its past year ends" in first(held) and "doesn't hold" not in first(held)
    assert "past years" not in first(V.value(alpha(), "Is Alpha Paints expensive beside its peers?"))


def test_how_it_earns_where_the_reports_are_closed():
    w = {**cedar(), "words": {"does": None, "said": [], "beside": []}, "industry": "Consumer Durables", "more": True}
    doc = H.model(w, ("free",))
    assert D.validate(D.with_sources(doc)) == [] and first(doc).startswith("Cedar is listed under Consumer Durables. In FY26 it had sales of")
    assert "It doesn't have how a business of its kind is paid." in D.to_text(doc) and "from FinLit's report on it" not in D.to_text(doc)
    assert first(H.model({**w, "industry": None}, ("free",))).startswith("In FY26 Cedar had sales of")
    assert H.model({**w, "more": False}, ("free",)) is None          # nothing more is held on any plan: the answer takes another road


def test_a_report_s_subject_where_the_reports_are_closed():
    q = "How did Maruti's US business do in the latest year, and why does it matter?"
    doc = R.open_part(real("MARUTI"), q)
    # the coordinator, 28 Dec 2026, point 29: which plan has it, in place of "This answer doesn't have figures"
    assert D.validate(doc) == [] and first(doc).startswith("Figures on Maruti Suzuki") and "US business are part of the Gold and Platinum plans. All its sales came to \u20b9" in first(doc)
    assert "doesn't hold" not in D.to_text(doc) and "Why its US business matters" in D.to_text(doc)
    assert R.open_part(real("MARUTI"), "How were Maruti's results?") is None and R.open_part({**real("MARUTI"), "fin": None}, q) is None


US = "How did Titan's US business do in the latest year, and why does it matter?"


async def test_each_plan_gets_a_document_and_free_is_told_what_gold_adds(monkeypatch):
    """The reports' part stands in the paid sections only: Free gets the whole company's figures and one line, never a word of the closed part."""
    told = {"text": "Titan's US sales rose 61.5% in the Sep 2026 quarter.", "section": "x", "title": "x", "quarters": ["Sep 2026"], "report": "x", "date": "2026-12-20", "link": "/learn/x?view=full"}
    monkeypatch.setattr(S, "_words", lambda sym, levels: {"does": None, "said": [told] if "paid" in levels else [], "beside": []})
    free = await asked(US, "free", monkeypatch)
    # point 29 again
    assert first(free).startswith("Figures on Titan Company's US business are part of the Gold and Platinum plans. All its sales came to") and "61.5" not in D.to_text(free)
    assert plan_lines(free) == ["More on Titan Company from FinLit's industry reports is part of the Gold and Platinum plans."]
    for plan in ("gold", "platinum"):
        doc = await asked(US, plan, monkeypatch)
        assert "61.5%" in first(doc) and plan_lines(doc) == []
    monkeypatch.setattr(S, "_words", lambda sym, levels: {"does": None, "said": [], "beside": []})
    with pytest.raises(AssertionError):                    # no plan has it: no promise that Gold does
        await asked(US, "free", monkeypatch)


@pytest.mark.parametrize("plan", ["free", "gold", "platinum"])
async def test_the_split_asked_reaches_line_one_on_every_plan(plan, monkeypatch):
    doc = await asked("What does Titan do, and where does most of its revenue come from?", plan, monkeypatch)
    assert "how its revenue splits by business" in first(doc)


def test_line_one_says_how_it_earns_and_names_the_plan_for_the_rest(monkeypatch):
    line = {"text": "The firms sell directly to the client's technology or business heads, either for the hours worked or for an agreed outcome, and many contracts run for several years.", "section": "overview", "title": "t",
            "quarters": [], "report": "Software", "date": "2026-12-20", "link": "/learn/x?view=full"}
    monkeypatch.setattr(H, "paid", lambda sym, levels: [line])
    w = {**cedar(), "words": {"does": None, "said": [], "beside": []}, "industry": "IT - Software", "more": True}
    doc = H.model(w, ("free",))
    assert D.validate(D.with_sources(doc)) == [] and first(doc).startswith("Cedar is listed under IT - Software. The firms sell directly to the client's technology or business heads, either for the hours worked or for an agreed outcome.")
    assert first(doc).endswith("part of the Gold and Platinum plans.") and "many contracts run" in D.to_text(doc)          # the whole sentence stands below
    assert H._how_paid("A " + "very " * 40 + "long one.") == ""
