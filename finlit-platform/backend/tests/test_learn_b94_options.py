"""B94 (options arithmetic and SEBI's F&O rules): every worked payoff and Greek a member reads is recomputed here, so no hand arithmetic reaches
a member (the coordinator's bar, 24 Dec 2026); the rules' dates are checked as SEBI's circulars state them, and the doc says plainly that a short
option can lose far more than its premium."""
import html
import math
import re

from finlit.learn import pack


def _faq(question: str) -> str:
    body = html.unescape(next(s for s in pack.doc("B94")["sections"] if s["key"] == "faq")["body_html"])
    i = body.index(question)
    return re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)])


def _bull_call(s: float) -> float:          # long 24,000 call for ₹300, short 24,500 call for ₹100
    return max(s - 24000, 0) - 300 - max(s - 24500, 0) + 100


def _condor(s: float) -> float:             # short 23,500 put ₹60, long 23,300 put ₹30, short 24,500 call ₹70, long 24,700 call ₹35
    return (60 - max(23500 - s, 0)) - (30 - max(23300 - s, 0)) + (70 - max(s - 24500, 0)) - (35 - max(s - 24700, 0))


def test_bull_call_spread_payoffs():
    a = _faq("Calculate the payoff of a bull call spread at expiry.")
    assert _bull_call(23800) == -200 and _bull_call(24200) == 0 and _bull_call(24400) == 200 and _bull_call(24800) == 300
    assert all(x in a for x in ("−₹200 with the index at 23,800", "₹0 at 24,200 (break-even)", "+₹200 at 24,400", "+₹300 at 24,800", "assumed"))


def test_iron_condor_maximum_loss_and_the_short_leg_alone():
    a = _faq("How does an iron condor work, and what is its maximum loss?")
    credit = 60 - 30 + 70 - 35
    worst = min(_condor(s) for s in range(22000, 26001, 5))
    best = max(_condor(s) for s in range(22000, 26001, 5))
    assert (credit, best, -worst, _condor(23435), _condor(24565)) == (65, 65, 135, 0, 0)
    assert f"give ₹{credit} received" in a and f"the most it can lose ₹200 − ₹{credit} = ₹{-worst}" in a and "23,435 and 24,565" in a
    naked = 70 - max(25500 - 24500, 0)
    assert f"would lose ₹{-naked} against the ₹70 received" in a and "its loss has no limit" in a


def test_greeks_from_black_scholes():
    s, k, t, r, v = 24000, 24000, 30 / 365, 0.065, 0.15
    nd = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))          # noqa: E731
    pdf = lambda x: math.exp(-x * x / 2) / math.sqrt(2 * math.pi)   # noqa: E731
    d1 = (math.log(s / k) + (r + v * v / 2) * t) / (v * math.sqrt(t))
    d2 = d1 - v * math.sqrt(t)
    price = s * nd(d1) - k * math.exp(-r * t) * nd(d2)
    delta, gamma = nd(d1), pdf(d1) / (s * v * math.sqrt(t))
    theta = (-s * pdf(d1) * v / (2 * math.sqrt(t)) - r * k * math.exp(-r * t) * nd(d2)) / 365
    vega = s * pdf(d1) * math.sqrt(t) / 100
    a = _faq("What do delta, gamma, theta and vega tell me about an option?")
    assert f"about ₹{price:.0f}: delta {delta:.2f}" in a and f"gamma {gamma:.4f}" in a and f"theta −₹{-theta:.2f} a day" in a
    assert f"vega ₹{vega:.2f}" in a


def test_sebis_rules_with_their_dates():
    a = _faq("What changed in SEBI's F&O rules for individual traders, and when do they apply?")
    for x in ("1 Oct 2024", "From 20 Nov 2024", "at least ₹15 lakh", "₹15 lakh to ₹20 lakh", "only one benchmark index", "extra 2% margin",
              "From 1 Feb 2025", "collected upfront", "from 1 Apr 2025", "26 May 2025", "Tuesday or Thursday", "about 90% of options buyers",
              "(44%)", "₹51.7 lakh", "indicative"):
        assert x in a, x
    what = next(s for s in pack.doc("B94")["sections"] if s["key"] == "what")["lead"]
    assert "a sold option can lose far more than the premium received" in what
