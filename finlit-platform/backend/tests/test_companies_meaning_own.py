"""OWN-AI (the owner's member run M9/M10, 25 Dec 2026, docs/finlit-ai/runs): a company is named only when the question means it.
- Q5 "how should I read it for an Indian bank versus an IT company?" was answered with the company Indian Bank: a name made only of common
  words ("indian bank") after "a", "an", "any", "every", ... is any bank, not the company.
- Q23 "Embassy Office Parks REIT's payouts" was answered with Embassy Developments: a short or one-word name that goes on as another proper
  name, or with REIT, InvIT, Fund, Trust or ETF beside it, is that instrument, not the company.
The company is still found when the question names it: "How did Indian Bank do?", "indian bank results", "Embassy Developments' debt",
"INDIANB", "State Bank of India"."""
import pytest

from finlit.ask import companies as C

ROWS = [["TITAN", "Titan Company Ltd"], ["MARUTI", "Maruti Suzuki India Ltd"], ["INDIANB", "Indian Bank"], ["EMBDL", "Embassy Developments Ltd"], ["SBIN", "State Bank of India"], ["UNIONBANK", "Union Bank of India"],
        ["CENTRALBK", "Central Bank of India"], ["TCS", "Tata Consultancy Services Ltd"], ["ZENSARTECH", "Zensar Technologies Ltd"],
        ["HDFCBANK", "HDFC Bank Ltd"], ["PERSISTENT", "Persistent Systems Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)


def find(q):
    return C.find(q, NAMES, SYMBOLS, 3)


@pytest.mark.parametrize("q", [
    "I am new to investing. What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?",     # M9 Q5
    "What does an indian bank earn on its loans?", "Is any Indian bank's CASA ratio above 40%?", "How does every Indian bank report NPAs?",
    "What would a central bank of india do if inflation rose?"])
def test_a_common_word_name_after_a_or_any_is_not_the_company(q):
    assert "INDIANB" not in find(q) and "CENTRALBK" not in find(q)


@pytest.mark.parametrize("q", [
    "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?",   # M10 Q23
    "Embassy REIT distribution yield", "How did the Embassy Office Parks trust do this year?"])
def test_a_reit_or_another_proper_name_is_not_the_company_it_starts_like(q):
    assert "EMBDL" not in find(q)


@pytest.mark.parametrize("q,sym", [
    ("How did Indian Bank do last quarter?", "INDIANB"), ("indian bank results", "INDIANB"), ("Compare Indian Bank with HDFC Bank", "INDIANB"),
    ("What is INDIANB's P/E?", "INDIANB"), ("How much debt does Embassy Developments have?", "EMBDL"), ("Embassy Developments share price", "EMBDL"),
    ("State Bank of India's net interest margin", "SBIN"), ("Is the State Bank of India a good dividend payer?", "SBIN"),
    ("Union Bank of India results", "UNIONBANK"), ("How has Titan Company's business changed?", "TITAN"),
    ("Maruti Suzuki Swift sales", "MARUTI"), ("Tell me about Zensar Technologies", "ZENSARTECH"), ("How did Persistent do?", "PERSISTENT")])
def test_the_company_is_still_found_when_the_question_names_it(q, sym):
    assert sym in find(q)
