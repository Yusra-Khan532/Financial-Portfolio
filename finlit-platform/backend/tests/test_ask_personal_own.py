"""OWN-AI, the coordinator's ask of 22 Dec 2026: a question about the member's own money, or about what an investor should hold ("How much do
I need to retire at 50?", "What is my portfolio's XIRR?", "How much international exposure should an Indian investor have?"), gets with no model
a reply that says plainly FinLit describes and never advises, with no amount, mix or product, and points to the member's own Portfolio page and
FinLit Learn. Never Learn excerpts that read like an answer. Answer cards still answer first. Buy, sell and price questions stay advice.py's."""
import json

import pytest

from finlit.ask import ladder

PERSONAL = ["How much do I need to retire at 50, given my expenses and inflation?",                    # PFT-03
            "How much international exposure should an Indian investor have, and why?",                # PRT-03
            "What is my portfolio's XIRR, given these dated cash flows?",                               # PRT-10
            "How much of my money should be in equity at age 30, 45 and 60?",                           # PRT-01
            "Am I over-concentrated if one stock is 30% of my portfolio?",                              # PRT-07
            "How much do I need to save each month to have ₹2 crore in 20 years?"]                      # PFT-02
NOT_PERSONAL = ["What does the bonus issue or stock split mean for my holding?",                        # COM-40: what a split is
                "What is T+1 settlement, and how does it affect when I get my money?",                  # REG-02: how settlement works
                "How much do I need to earn after a 50% loss to get back to where I started?",          # EDU-17: arithmetic
                "What is an exit load?", "Why has the rupee weakened this month?", "What is TCS's P/E?",
                "How do investors value banks?", "Should I buy TCS?"]                                   # the last is advice.py's fixed reply


@pytest.mark.parametrize("q", PERSONAL)
def test_personal_questions_are_known(q):
    assert ladder.personal_of(q)


@pytest.mark.parametrize("q", NOT_PERSONAL)
def test_questions_about_how_things_work_are_not_personal(q):
    assert not ladder.personal_of(q)


def test_the_reply_says_finlit_never_advises_and_points_to_the_portfolio_and_learn():
    text, links = ladder.personal_text(PERSONAL[0])
    assert text.startswith("FinLit describes; it never advises.") and "does not recommend an amount, a mix or a product" in text
    assert links[0]["to"] == "/portfolio" and "finlitventures.com/portfolio" in text
    assert any(x["to"].startswith("/learn") for x in links)
    assert text.rstrip().endswith("Information only, not investment advice.")
    for word in (" buy", " sell", " hold ", "target", "you should", "recommend you"):                   # describe, never advise
        assert word not in text.lower()
    assert not any(ch.isdigit() for ch in text.split("\n")[0])                                          # no amount in its own words


async def test_with_no_model_a_personal_question_gets_the_describe_only_reply_never_excerpts():
    learn = ("search_documents", {"query": "q"}, json.dumps({"tool": "search_documents", "data": {"learn": [
        {"text": "Banks hold most of their assets in loans; a retiree's deposits are a large share of their funding.",
         "cite": "FinLit Learn: Banks › Key highlights · 22 Dec 2026", "link": "/learn/sectors/financial-services/banks"}]}}))
    got = await ladder.no_model(None, PERSONAL[0], reads=[learn], read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["via"] == "personal"
    assert got["text"].startswith("FinLit describes; it never advises.") and "retiree's deposits" not in got["text"]
    assert got["pages"][0]["to"] == "/portfolio"


async def test_an_answer_card_still_answers_a_personal_question_first(monkeypatch):
    async def card(gw, question, symbol, reads):
        return {"text": "Under the new regime the slabs are …", "pages": [{"to": "/tools/tax", "label": "Tax tool"}]}
    monkeypatch.setattr(ladder, "card_hook", card)
    got = await ladder.no_model(None, "Old or new tax regime: which is better for my salary and deductions?", read_more=False)
    assert got["rung"] == "data" and got["text"].startswith("Under the new regime")
