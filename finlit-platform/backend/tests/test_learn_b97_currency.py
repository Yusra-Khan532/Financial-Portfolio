"""B97 (currency hedging and rate gaps): every worked figure a member reads is recomputed here from FBIL's public forward premia of
16 Dec 2026 and reference rates of 17 Dec 2026, FinLit's FBIL rupee series and FinLit's H.15 reading (tests/fixtures/learn_b97_fx.json,
read 24 Dec 2026), so no hand arithmetic reaches a member (the coordinator's bar). Describes, never advises: bank rates, fees, option
prices and interest rates in a worked line are labelled assumptions."""
import html
import json
import re
from datetime import date
from pathlib import Path

from finlit.learn import pack

FX = json.loads((Path(__file__).parent / "fixtures" / "learn_b97_fx.json").read_text())
T = {r["tenor"]: r for r in FX["fbilForward"]["rows"]}
SPOT, S0 = T["Spot"]["rupees"], date.fromisoformat(T["Spot"]["settles"])
D = FX["usdinrDaily"]["rows"]


def _faq(question: str) -> str:
    body = html.unescape(next(s for s in pack.doc("B97")["sections"] if s["key"] == "faq")["body_html"])
    i = body.index(question)
    return " ".join(re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)]).split())


def _days(t):
    return (date.fromisoformat(T[t]["settles"]) - S0).days


def _ann(t):
    return T[t]["rupees"] / SPOT * 365 / _days(t)


def _inr(x, dp=0):
    whole, _, frac = f"{x:.{dp}f}".partition(".")
    s, w = whole[-3:], whole[:-3]
    while w:
        s, w = w[-2:] + "," + s, w[:-2]
    return "₹" + s + ("." + frac if frac else "")


def test_fbil_annualised_premium_is_recomputed_from_its_rupee_premium():
    for t in ("1M", "3M", "6M", "12M"):
        assert abs(_ann(t) * 100 - T[t]["pctYear"]) < 0.001, t


def test_forward_premium_and_hedge_cost():
    a = _faq("What is the forward premium on dollar-rupee, and what does it cost to hedge?")
    f6 = SPOT + T["6M"]["rupees"]
    assert f"₹{T['6M']['rupees']:.4f} ÷ ₹{SPOT:.4f} × 365 ÷ {_days('6M')} = {_ann('6M') * 100:.2f}% a year" in a
    assert f"one month (to 19 Jan 2027, {_days('1M')} days) ₹{T['1M']['rupees']:.4f}, {_ann('1M') * 100:.2f}% a year" in a
    assert f"twelve months ₹{T['12M']['rupees']:.4f}, {_ann('12M') * 100:.2f}%" in a and f"six-month forward rate was ₹{f6:.4f}" in a
    assert f"pays {_inr(1_00_000 * f6)}, {_inr(1_00_000 * T['6M']['rupees'])} more than at spot ({_inr(1_00_000 * SPOT)})" in a


def test_exporter_steps():
    a = _faq("How should an exporter hedge dollar receivables for the next six months?")
    f6 = SPOT + T["6M"]["rupees"]
    assert all(f"{n}. " in a for n in range(1, 6)) and "fbil.org.in" in a
    assert f"= ₹{f6:.4f}" in a and f"fixes the rupees: {_inr(1_00_000 * f6)} whatever the rupee does" in a
    assert f"bring {_inr(9_000_000)}; at ₹97.00, {_inr(9_700_000)}" in a
    assert "gives at least ₹93.00 net, and ₹96.00 net if the rupee is at ₹97.00" in a and "an assumption" in a and "assumed put" in a


def test_bank_markups():
    a = _faq("How do I compare bank exchange-rate markups when sending money abroad?")
    ref = FX["markets"]["usdinr"]["last"]
    ca, cb, cr = 5000 * 93.80 + 500, 5000 * 93.50 + 1000, 5000 * ref
    assert f"FBIL's US dollar rate was ₹{ref:.4f} on 23 Dec 2026" in a
    assert f"Bank A at ₹93.80 is {(93.80 / ref - 1) * 100:.2f}% above; Bank B at ₹93.50 is {(93.50 / ref - 1) * 100:.2f}% above" in a
    assert f"= {_inr(ca)}" in a and f"= {_inr(cb)}" in a and cb < ca
    assert f"against {_inr(cr, 1)} at the reference rate: Bank A {_inr(ca - cr, 1)} more, Bank B {_inr(cb - cr, 1)} more" in a


def test_rate_gap_and_parity():
    a = _faq("How do interest-rate differences between India and the US affect the rupee?")
    t = _days("6M") / 365
    cip = SPOT * (1 + 0.09 * t) / (1 + 0.04 * t)
    assert f"gives a forward of ₹{cip:.4f}" in a and f"six-month forward on 16 Dec 2026 was ₹{SPOT + T['6M']['rupees']:.4f}" in a
    gap = FX["gsec10"]["value"] - FX["markets"]["us10y"]["last"]
    assert f"a gap of {gap:.2f} points" in a
    assert f"from ₹{D[0][1]:.4f} to ₹{D[-1][1]:.4f} in FinLit's FBIL series, {(D[-1][1] / D[0][1] - 1) * 100:.2f}% more rupees" in a


def test_carry_trade():
    a = _faq("What is the carry trade, and why does it unwind suddenly?")
    v = dict(D)
    carry = 1.04 * v["2025-12-23"] / D[-1][1] - 1
    assert f"{abs(v['2025-12-23'] / D[-1][1] - 1) * 100:.2f}% less in dollars, so a year's carry netted about {carry * 100:.2f}%" in a
    w = max((D[i + 21][1] / D[i][1] - 1, i) for i in range(len(D) - 21))
    i = w[1]
    assert f"was {w[0] * 100:.2f}%, from ₹{D[i][1]:.4f} on 23 Feb 2026 to ₹{D[i + 21][1]:.4f} on 27 Mar 2026" in a
    assert f"twelve-month premium on 16 Dec 2026 was {_ann('12M') * 100:.2f}% a year" in a and "losses can exceed the amount put in" in a
