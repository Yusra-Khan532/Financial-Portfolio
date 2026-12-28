"""Rule F on #2900 (the coordinator, 28 Dec 2026): "What is free cash flow, with an example?" asks what the term is. The Glossary's meaning is
line one; the worked figure of another question's FAQ (the DCF model's growth path, from Learn's Money arithmetic) is no example of it."""
from finlit.ask import answergeneral as G

Q = "What is free cash flow, with an example?"
DCF = {"role": "lead", "kind": "faq",
       "text": "**How does a discounted cash flow model work, step by step?** As a worked example on made-up figures: free cash flow is ₹100 crore "
               "next year and grows 10% a year to ₹146.41 crore in year five.",
       "source": "FinLit Learn: Money arithmetic: compounding, CAGR, EMI, present value and real return › Questions people ask › "
                 "How does a discounted cash flow model work, step by step?"}
FCF = {"role": "meaning", "kind": "definition",
       "text": "Free cash flow (FCF): Cash left after operating cash flow and capital expenditure; it indicates cash available for debt repayment "
               "or investors.", "source": "FinLit Glossary: Free cash flow (FCF)"}


def test_another_questions_worked_figure_never_leads_a_meaning_asked_with_an_example():
    assert G._example_of_another(Q, [DCF, FCF])
    assert G.general(Q, [DCF, FCF], []) is None                  # the composed text leads with the Glossary's meaning


def test_the_rule_is_only_for_a_meaning_asked_with_an_example():
    assert not G._example_of_another("How does a discounted cash flow model work, step by step?", [DCF, FCF])
    assert not G._example_of_another(Q, [DCF])                   # no meaning held: the FAQ's document stands


# ANSWER-FORMAT via the coordinator (28 Dec 2026): a company's margin names the company, a trading margin the exchange

import pytest  # noqa: E402

from finlit.ask import ladder  # noqa: E402


@pytest.mark.parametrize("text, sym", [("What is MCX's operating margin?", "MCX"), ("How is BSE margin trending?", "BSE"),
                                       ("What is the operating margin of BSE?", "BSE"), ("What was MCX's EBITDA margin last quarter?", "MCX")])
def test_a_companys_margin_keeps_the_company(text, sym):
    assert not ladder.exchange_as_exchange(text, sym)


@pytest.mark.parametrize("text, sym", [("What is the margin on MCX gold futures?", "MCX"), ("What is the MCX margin requirement for crude?", "MCX"),
                                       ("What is the difference between NSE and BSE?", "BSE")])
def test_a_trading_margin_stays_the_exchange(text, sym):
    assert ladder.exchange_as_exchange(text, sym)


# The coordinator (28 Dec 2026): "How long is ELSS money locked?" reaches the ELSS lock-in. The held branch's own sentence-figure pattern
# once took the answer branch's name (_HELD_FIGURE) and hid "locked in for three years" from held_answer.

ELSS = ("- Under the old regime, up to ₹1.5 lakh a year under section 123 of the Income-tax Act, 2025 (earlier Section 80C); the new regime has "
        "no such deduction; units are locked in for three years. (FinLit Learn: Mutual funds & ETFs › Common questions › How much tax can ELSS "
        "save? · 28 Dec 2026, finlitventures.com/learn/tools/mutual-funds-etfs#faq)")


@pytest.mark.parametrize("q", ["How long is ELSS money locked?", "What is the lock-in period for ELSS funds?"])
def test_the_elss_lock_in_is_reached(q):
    kept = ladder.held_answer(["From FinLit Learn:", ELSS], q) or ladder.pack_answer(q)
    assert any("three years" in x for x in kept), kept
