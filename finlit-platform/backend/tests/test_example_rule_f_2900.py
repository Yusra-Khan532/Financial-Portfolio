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
