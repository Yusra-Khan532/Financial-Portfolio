"""B90 (money arithmetic): every worked number a member reads is recomputed here from its formula, so no hand arithmetic reaches a member
(the coordinator's bar, 24 Dec 2026). Each figure is computed, formatted as the doc writes it, and found in the FAQ answer for its question."""
import math
import re

from finlit.learn import pack


def _inr(x: float) -> str:
    n = f"{x:.0f}"
    s, n = n[-3:], n[:-3]
    while n:
        s, n = n[-2:] + "," + s, n[:-2]
    return "₹" + s


def _faq(question: str) -> str:
    """The text of the FAQ entry whose heading is the question (as the doc escapes it)."""
    doc = pack.doc("B90")
    body = next(s for s in doc["sections"] if s["key"] == "faq")["body_html"]
    q = question.replace('"', "&quot;")
    i = body.index(q if q in body else question)
    return re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)])


def test_compounding():
    a = _faq("What is compounding, explained with a simple example?")
    assert all(_inr(v) in a for v in (100000 * 1.1, 100000 * 1.1 ** 2, 100000 * 1.1 ** 10))


def test_cagr():
    assert f"{(3 ** (1 / 8) - 1) * 100:.2f}% a year" in _faq("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?")


def test_emi_and_its_totals():
    p, r, n = 5_000_000, 0.085 / 12, 240
    emi = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    a = _faq("What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?")
    assert _inr(emi) in a and _inr(emi * n) in a and _inr(emi * n - p) in a


def test_present_value():
    assert _inr(1_000_000 / 1.07 ** 10) in _faq("What is the present value of ₹10 lakh received in 10 years at 7%?")


def test_rule_of_72_and_the_exact_doubling_time():
    a = _faq("Use the rule of 72: how long does money take to double at 9%?")
    assert "72 ÷ 9 = 8 years" in a and f"{math.log(2) / math.log(1.09):.2f} years" in a


def test_monthly_saving_for_a_goal_at_each_assumed_return():
    a = _faq("How much do I need to save each month to have ₹2 crore in 20 years?")
    for yearly in (0.12, 0.08):
        i = yearly / 12
        assert _inr(2e7 * i / ((1 + i) ** 240 - 1)) in a
    assert "assumed" in a


def test_no_cost_emi_true_rate():
    price, m = 60000, 0.15 / 12
    bal = sum(10000 / (1 + m) ** k for k in range(1, 7))
    ints = []
    for _ in range(6):
        ints.append(bal * m)
        bal = bal + bal * m - 10000
    fee = 199 * 1.18
    flows = [price - fee] + [-(10000 + 0.18 * i) for i in ints]
    lo, hi = 0.0, 0.1
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(c / (1 + mid) ** t for t, c in enumerate(flows)) < 0 else (lo, mid)
    a = _faq('What is the true interest rate on a "no-cost EMI" or credit card instalment?')
    assert _inr(0.18 * sum(ints) + fee) in a and f"{((1 + mid) ** 12 - 1) * 100:.1f}% a year" in a and "assumed" in a


def test_real_return():
    assert f"{(1.12 / 1.06 - 1) * 100:.2f}%" in _faq("What is the real return if my fund earned 12% and inflation was 6%?")
