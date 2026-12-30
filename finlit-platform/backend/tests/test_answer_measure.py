"""One measure of one, two or three companies (ask/answermeasure.py), on the figures the site served on 27 Dec 2026."""
import re

import pytest
from test_answer_about import NAMES, first, who
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answermeasure as M
from finlit.ask import answerplan as P
from finlit.ask import companywords as W

WHY = "Why has its profit margin been so low? (about Dixon Technologies)"


def of(q, *syms, level=("free", "paid")):
    return M.measure([{**who(s), "words": W.company_words(s, level)} for s in syms], q)


@pytest.mark.parametrize("q, want", [
    (WHY, "margin"), ("How do Dixon and Amber compare on margin?", "margin"), ("What is Eternal's net profit margin?", "net margin"), ("How has Titan's debt changed over five years?", "debt"),
    ("Compare the growth, margins and debt of Maruti and Tata Motors", None), ("What went well in Dixon's results and why did the margin fall?", None), ("Tell me about Dixon", None),
    ("What is HDFC Bank's net interest margin?", None), ("What are Titan's strengths and risks, and its debt?", None), ("", None)])
def test_only_a_question_on_that_one_measure_is_taken(q, want):
    assert M.asked(q) == want


def test_the_plan_gives_the_measure_and_leaves_the_other_kinds_alone():
    def typ(q, n=1):
        return (P.plan(q, ["company"], named=n) or {}).get("type")
    assert typ(WHY) == typ("How has Titan's debt changed over five years?") == typ("How does Dixon compare with Amber on margin?", 2) == "measure"
    assert typ("How has Titan changed over five years?") == "change" and typ("Compare Maruti and Tata Motors", 2) == "comparison" and typ("How were Dixon's latest results?") == "results"


def test_a_comparison_that_points_back_is_on_the_measure_asked_before():
    q = "How does that compare with Amber Enterprises? (about Dixon Technologies)"
    assert M.carried(q, ["Why has its profit margin been so low?", "Tell me about Dixon Technologies."]) == "How does that compare with Amber Enterprises? on operating margin (about Dixon Technologies)"
    assert M.carried(q, ["Tell me about Dixon Technologies."]) == q == M.carried(q, [])
    assert M.carried("Compare Maruti with Tata Motors", ["Why is its margin low?"]) == "Compare Maruti with Tata Motors"


@pytest.mark.parametrize("sym", [s for s, (_, lender) in NAMES.items() if not lender])
@pytest.mark.parametrize("q", [WHY, "What is its net margin?", "How much debt does it have?"])
def test_every_company_gives_a_sound_document(sym, q):
    doc = of(q, sym)
    if sym == "TITAN" and "debt" in q:                       # its gold on loan may stand outside its borrowings: nothing is concluded from them
        assert doc is None
        return
    assert doc is not None and D.validate(doc) == [] and D.words_in(first(doc), {}) <= 45


def test_the_answer_leads_with_the_measure_and_carries_the_reason_the_report_gives():
    doc = of(WHY, "DIXON")
    # a "why" is answered in line one, by the reason; our own reports are told, never quoted (both asked for on 27 Dec 2026, before this file was merged)
    # when, never why; the figure first and one sentence (the coordinator, 27 Dec 2026)
    assert first(doc) == ("Dixon's operating margin was 2.7% in the Sep 2026 quarter, against 3.8% a year earlier, after its phone incentive ended; margins are thin in this work: it makes smartphones, "
                          "televisions, lighting and appliances for other brands, which leaves a few paise in the rupee.")
    assert {"FinLit Learn: Consumer Durables, risks and who is most exposed", "FinLit Learn: Consumer Durables, policy and regulation"} <= {s["name"] for s in block(doc, "sources")["items"] if s["id"] in D.with_sources(doc)["blocks"][0]["sources"]}
    assert block(doc, "quote") is None
    told = next(b for b in doc["blocks"] if b.get("title") == "What lies behind the margin")
    items = told.get("items") or [{"claim": told["text"], "source": told["source"]}]          # one sentence left stands as a paragraph
    said = [D.said(f"{i['claim']} {i.get('meaning', '')}", doc["cells"]) for i in items]
    assert all(i["source"] in {s["id"] for s in block(doc, "sources")["items"]} for i in items) and not any("a few paise" in t or "incentive" in t for t in said)
    # line one has said what kind of business it is: only what adds a figure to it stands here (the coordinator, 27 Dec: a fact is said once)
    assert said and not any("for other brands" in t and "thin" in t for t in said) and all(re.search(r"\d", t) for t in said) and not any("Whirlpool" in t for t in said)
    assert [r["cells"]["when"]["text"] for r in block(doc, "table")["rows"]][-2:] == ["Sep 2025 quarter", "Sep 2026 quarter"]


def test_why_with_no_reason_held_says_so():
    doc = of(WHY, "DIXON", level=("free",))
    assert block(doc, "quote") is None or block(doc, "quote")["items"]
    bare = M.measure([who("DIXON")], WHY)
    assert "FinLit holds no stated reason for it." in first(bare) and block(bare, "quote") is None


def test_two_companies_stand_in_one_table_and_a_loss_has_no_margin():
    doc = of("How do they compare on margin?", "DIXON", "TITAN")
    assert first(doc).startswith("Titan Company keeps more of each rupee of sales than Dixon Technologies.") and D.validate(doc) == []
    assert [c["label"] for c in block(doc, "table")["columns"]] == ["Period", "Dixon Technologies", "Titan Company"]
    assert "none, a loss" in D.to_text(of("What is its operating margin?", "ETERNAL"))


def test_a_lender_and_a_question_on_more_are_not_answered_here():
    assert of("Why is its margin low?", "HDFCBANK") is None and of("Why is its margin low?", "DIXON", "HDFCBANK") is None and of("Tell me about it", "DIXON") is None
