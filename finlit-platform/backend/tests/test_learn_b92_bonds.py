"""B92 (bond arithmetic): every worked figure a member reads is recomputed here from the bond-price formula, so no hand arithmetic reaches a
member (the coordinator's bar, 24 Dec 2026). The rating definitions are checked word for word against SEBI's FAQs on credit rating agencies
(2 Mar 2026, question 8)."""
import re

from finlit.learn import pack


def _price(coupon: float, y: float, years: int, per_year: int = 1, face: float = 100.0) -> float:
    c, r, n = coupon * face / per_year, y / per_year, years * per_year
    return sum(c / (1 + r) ** k for k in range(1, n + 1)) + face / (1 + r) ** n


def _mod_duration(coupon: float, y: float, years: int) -> float:
    p = _price(coupon, y, years)
    mac = (sum(k * coupon * 100 / (1 + y) ** k for k in range(1, years + 1)) + years * 100 / (1 + y) ** years) / p
    return mac / (1 + y)


def _ytm(p: float, coupon: float, years: int, per_year: int = 1) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _price(coupon, mid, years, per_year) > p else (lo, mid)
    return mid


def _faq(question: str) -> str:
    body = next(s for s in pack.doc("B92")["sections"] if s["key"] == "faq")["body_html"]
    i = body.index(question)
    return re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)]).replace("&quot;", '"')


def test_duration_estimate_and_the_worked_bond():
    a = _faq("If yields fall 1%, how much does a bond with a duration of 7 years gain?")
    assert "− 7 × (− 1%) = about + 7%" in a
    md, p = _mod_duration(0.07, 0.07, 10), _price(0.07, 0.06, 10)
    assert f"modified duration of {md:.2f}" in a and f"₹{p:.2f}" in a and f"gain of {p - 100:.2f}%" in a and p - 100 > md


def test_yield_to_maturity_exact_and_shortcut():
    a = _faq("What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?")
    assert f"y = {_ytm(98, 0.07, 5) * 100:.2f}% with yearly coupons" in a and f"({_ytm(98, 0.07, 5, 2) * 100:.2f}% a year with ₹3.50" in a
    assert f"gives {(7 + (100 - 98) / 5) / ((100 + 98) / 2) * 100:.2f}%" in a


def test_downgrade_definitions_and_repricing():
    a = _faq("What does a credit rating downgrade from AA to A mean for a bond?")
    assert '"high degree of safety regarding timely servicing of financial obligations"' in a and '"very low credit risk"' in a
    assert '"adequate degree of safety"' in a and '"low credit risk"' in a
    p = _price(0.08, 0.09, 5)
    assert f"₹{p:.2f}, {100 - p:.2f}% lower" in a and "assumed" in a


def test_target_maturity_duration_shrinks():
    a = _faq("What are target maturity funds, and how do they reduce interest-rate risk?")
    cuts = [100 - _price(0.07, 0.08, n) for n in (5, 3, 1)]
    assert cuts[0] > cuts[1] > cuts[2] > 0
    assert f"{cuts[0]:.2f}% with 5 years left, {cuts[1]:.2f}% with 3 years left and {cuts[2]:.2f}% with 1 year left" in a
