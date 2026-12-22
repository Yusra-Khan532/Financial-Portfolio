"""OWN-AI, the coordinator's ask of 22 Dec 2026: with no model, a money sum the question gives every number for is worked, the formula shown,
the matching FinLit calculator linked, and the return is the member's own figure or a labelled example, never a forecast. The SIP sums follow
FinLit's SIP calculator exactly (its formula sheet: end of month, monthly rate = annual ÷ 12)."""
import pytest

from finlit.ask import ladder, sums


def test_the_sip_figures_are_the_calculators():
    assert sums.future_value(10_000, 10, 12) == pytest.approx(2_300_386.89, abs=0.01)        # the calculator's own example: ₹23.00 lakh
    assert sums.future_value(1_000, 2, 0) == 24_000
    m = sums.needed_monthly(2e7, 20, 12)
    assert sums.future_value(m, 20, 12) == pytest.approx(2e7)                                  # the goal planner undoes the value
    assert sums.rupees(2e7) == "₹2.00 crore" and sums.rupees(4_996_000) == "₹49.96 lakh" and sums.rupees(20217.4) == "₹20,217"


def test_a_goal_with_no_return_shows_three_labelled_examples_never_a_forecast():
    text, pages = sums.answer("How much do I need to save each month to have ₹2 crore in 20 years?")        # PFT-02
    assert "To reach ₹2.00 crore in 20 years (240 monthly instalments" in text
    assert "At 12% a year (an example, not a forecast): ₹20,217 a month" in text
    assert text.count("(an example, not a forecast)") == 3
    assert "monthly amount = goal × i ÷ ((1 + i)^n − 1)" in text and "put your own in the calculator" in text
    assert pages == [sums.PAGE] and "finlitventures.com/sip-calculator" in text
    assert text.rstrip().endswith("Information only, not investment advice.")


def test_the_members_own_return_is_used_and_called_theirs():
    text, _ = sums.answer("How much will a ₹10,000 monthly SIP grow to in 15 years at 12% a year?")       # MFD-21
    assert "- At 12% a year: ₹49.96 lakh, of which ₹31.96 lakh is growth" in text
    assert "example" not in text and "value = P × ((1 + i)^n − 1) ÷ i" in text


@pytest.mark.parametrize("q, want", [
    ("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?", "compound annual growth rate of 14.72%"),                       # EDU-14
    ("Calculate the IRR and multiple for a deal bought at ₹500 crore and sold for ₹1,500 crore in 5 years.", "24.57% (one sum in, one out, so the IRR is the same), a multiple of 3.00x"),   # PEQ-14
    ("What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?", "has an EMI of ₹43,391"),                                         # EDU-15
    ("What is the present value of ₹10 lakh received in 10 years at 7%?", "is worth ₹5.08 lakh today"),                           # EDU-16
    ("How much do I need to earn after a 50% loss to get back to where I started?", "a gain of 100.0% is needed"),               # EDU-17
    ("What is the real return if my fund earned 12% and inflation was 6%?", "A return of 12% with inflation at 6% is a real return of 5.66%"),  # EDU-18
    ("Real return of a 4% FD with 6% inflation?", "real return of -1.89% a year (the quick estimate, 4% − 6% = -2%, runs a little low)"),
    ("Use the rule of 72: how long does money take to double at 9%?", "about 8.0 years by the rule of 72 (72 ÷ 9); compounded exactly, 8.04 years"),  # EDU-19
])
def test_the_textbook_sums_are_worked_with_their_formula(q, want):
    text, pages = sums.answer(q)
    assert want in text and "Formula" in text and text.rstrip().endswith("Arithmetic only, not a forecast or advice.")
    assert pages and pages[0]["to"] in ("/calculators", "/xirr-calculator") and f"finlitventures.com{pages[0]['to']}" in text


@pytest.mark.parametrize("q", [
    "How much do I need to retire at 50, given my expenses and inflation?",       # PFT-03: inputs the question does not give
    "What is a SIP?", "How does compounding work?", "What is an EMI?", "What is the rule of 72?",
    "What is TCS's CAGR over 5 years?",                                         # a company's figure, not a sum
    "What is the true interest rate on a \"no-cost EMI\" or credit card instalment?",
    "How do I start a SIP of ₹5,000?",
])
def test_questions_without_their_numbers_are_not_sums(q):
    assert sums.answer(q) is None


async def test_with_no_model_a_sum_is_answered_before_the_personal_reply_and_the_excerpts():
    got = await ladder.no_model(None, "How much do I need to save each month to have ₹2 crore in 20 years?", read_more=False)
    assert got["rung"] == "data" and got["via"] == "calc" and got["pages"] == [sums.PAGE]
    other = await ladder.no_model(None, "How much do I need to retire at 50, given my expenses and inflation?", read_more=False)
    assert other["via"] == "personal"
