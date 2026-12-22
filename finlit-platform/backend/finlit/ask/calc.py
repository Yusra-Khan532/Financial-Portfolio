"""Answer cards that work out a calculation from the question's own figures (task #767 follow-up, FinLit AI plan B3/Track F: more questions answered
with no model). Only the shapes below, only when every figure the formula needs is in the question; the formula, the inputs and the result are
shown, with the assumption stated (monthly compounding, payments at the start of each month ...). Never a forecast and never an assumed return:
"how much should I save" without a rate gets no card.

    sip       "How much will a ₹10,000 monthly SIP grow to in 15 years at 12% a year?"
    lump      "What will ₹1 lakh be worth in 10 years at 8%?"
    emi       "What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?"
    cagr      "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?"
    pv        "What is the present value of ₹10 lakh received in 10 years at 7%?"
    double    "How long does money take to double at 9%?" (the rule of 72 and the exact years)
    recover   "How much do I need to earn after a 50% loss to get back to where I started?"
    real      "What is the real return if my fund earned 12% and inflation was 6%?"
    deal      "Calculate the IRR and multiple for a deal bought at ₹500 crore and sold for ₹1,500 crore in 5 years."
    ytm       "What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?" (yearly coupons, face 100)
    duration  "If yields fall 1%, how much does a bond with a duration of 7 years gain?" (the first-order estimate, said as such)

calc_card(question) -> a card dict (kind "calc") or None. Pure: tested."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional

from ..report_format import nf

SOURCE = "FinLit calculator, worked out from the figures in your question"
_AMT = r"(?:₹|rs\.?\s?|inr\s?)\s?(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr\b|lakhs?|lacs?|l\b|k\b|thousand)?"
_PCT = r"(\d{1,2}(?:\.\d+)?)\s*(?:%|per ?cent|percent)"
_YRS = r"(\d{1,2})\s*(?:years?|yrs?)"


def _amount(num: str, unit: Optional[str]) -> float:
    v = float(num.replace(",", ""))
    u = (unit or "").lower()
    if u.startswith("cr"):
        return v * 1e7
    if u.startswith(("lakh", "lac")) or u == "l":
        return v * 1e5
    if u in ("k", "thousand"):
        return v * 1e3
    return v


def rupees(v: float) -> str:
    """'₹23,79,657 (about ₹23.80 lakh)'; a round figure as written: '₹50 lakh', '₹500 crore'. Pure: tested."""
    for size, unit in ((1e7, "crore"), (1e5, "lakh")):          # a round figure as people write it: "₹50 lakh", "₹2 crore"
        if abs(v) >= size and abs(v / size - round(v / size)) < 1e-9:
            return f"₹{nf(round(v / size), 0)} {unit}"
    if abs(v) >= 1e9:
        return f"₹{nf(v / 1e7, 2)} crore"
    s = "₹" + nf(round(v), 0)
    if abs(v) >= 1e7:
        return f"{s} (about ₹{nf(v / 1e7, 2)} crore)"
    if abs(v) >= 1e5:
        return f"{s} (about ₹{nf(v / 1e5, 2)} lakh)"
    return s


def _card(shape: str, inputs: Dict[str, float], result: float, lead: str, lines: List[str]) -> Dict[str, Any]:
    src = f"[{SOURCE}]"
    text = "\n".join([f"{lead} {src}"] + [f"- {x}" for x in lines] +
                     ["- This works the figures you gave through the formula; it is not a forecast of what any investment will return."])
    return {"kind": "calc", "text": text, "pages": [{"to": "/sip-calculator", "label": "SIP calculator"} if shape == "sip" else
                                                {"to": "/tools", "label": "FinLit tools and calculators"}], "sources": [], "shared": True,
            "subject": {"kind": "concept", "id": "calculation"}, "calc": {"shape": shape, "inputs": inputs, "result": result}}


def _amts(q: str) -> List[float]:
    return [_amount(m.group(1), m.group(2)) for m in re.finditer(_AMT, q, re.I)]


def calc_card(question: str) -> Optional[Dict[str, Any]]:
    """The calculation card for a question of one of the shapes above, or None. Pure: tested."""
    q = " ".join((question or "").split())
    if len(q) > 200 or re.search(r"\b(should|which is better|better|best|my portfolio|my salary|tax)\b", q, re.I):
        return None
    pcts = [float(x) for x in re.findall(_PCT, q, re.I)]
    yrs = [int(x) for x in re.findall(_YRS, q, re.I)]
    amts = _amts(q)

    if re.search(r"\bsip\b", q, re.I) and re.search(r"\bmonth", q, re.I) and len(amts) == 1 and len(yrs) == 1 and len(pcts) == 1:
        p, n, r = amts[0], yrs[0] * 12, pcts[0] / 100 / 12
        fv = p * ((1 + r) ** n - 1) / r * (1 + r)
        paid = p * n
        return _card("sip", {"p": p, "years": yrs[0], "rate": pcts[0]}, fv, f"A monthly SIP of {rupees(p)} for {yrs[0]} years at {pcts[0]:g}% a year grows to about {rupees(fv)}.",
                     [f"Paid in: {rupees(paid)}; growth: {rupees(fv - paid)}.",
                      f"Formula: FV = P × ((1 + i)^n − 1) ÷ i × (1 + i), with P = {rupees(p)}, i = {pcts[0]:g}% ÷ 12 a month, n = {n} months.",
                      "Assumes the same return every month, compounded monthly, each instalment paid at the start of the month (how SIP calculators work)."])

    if re.search(r"\bemi\b", q, re.I) and len(amts) == 1 and len(yrs) == 1 and len(pcts) == 1:
        p, n, r = amts[0], yrs[0] * 12, pcts[0] / 100 / 12
        emi = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
        return _card("emi", {"p": p, "years": yrs[0], "rate": pcts[0]}, emi, f"The EMI on a loan of {rupees(p)} at {pcts[0]:g}% a year for {yrs[0]} years is about {rupees(emi)} a month.",
                     [f"Total paid over {n} months: {rupees(emi * n)}; interest: {rupees(emi * n - p)}.",
                      f"Formula: EMI = P × i × (1 + i)^n ÷ ((1 + i)^n − 1), with i = {pcts[0]:g}% ÷ 12 a month and n = {n} months.",
                      "Assumes a fixed rate for the whole term and no fees or prepayments."])

    m = re.search(_AMT + r".{0,25}?\b(?:grew|grows|rose|went|turned)\s+(?:in)?to\s+" + _AMT + r".{0,15}?" + _YRS, q, re.I) or \
        re.search(r"\bfrom\s+" + _AMT + r"\s+to\s+" + _AMT + r".{0,15}?" + _YRS, q, re.I)
    if m and re.search(r"\b(cagr|annual|a year|per year|growth rate)\b", q, re.I):
        a, b, n = _amount(m.group(1), m.group(2)), _amount(m.group(3), m.group(4)), int(m.group(5))
        if a > 0 and b > 0 and n > 0:
            c = (b / a) ** (1 / n) - 1
            return _card("cagr", {"start": a, "end": b, "years": n}, c * 100, f"Growing from {rupees(a)} to {rupees(b)} in {n} years is a CAGR of about {c * 100:.2f}% a year.",
                         [f"Formula: CAGR = (end ÷ start)^(1 ÷ years) − 1 = ({rupees(b)} ÷ {rupees(a)})^(1 ÷ {n}) − 1.",
                          f"The total gain is {(b / a - 1) * 100:.1f}%, spread evenly as if it grew by the same rate each year."])

    if re.search(r"\bpresent value\b", q, re.I) and len(amts) == 1 and len(yrs) == 1 and len(pcts) == 1:
        f, n, r = amts[0], yrs[0], pcts[0] / 100
        pv = f / (1 + r) ** n
        return _card("pv", {"fv": f, "years": n, "rate": pcts[0]}, pv, f"{rupees(f)} received in {n} years, discounted at {pcts[0]:g}% a year, is worth about {rupees(pv)} today.",
                     [f"Formula: PV = FV ÷ (1 + r)^n = {rupees(f)} ÷ (1 + {r:g})^{n}.", "Assumes yearly compounding at the same rate throughout."])

    if re.search(r"\b(?:worth|grow to|become)\b", q, re.I) and not re.search(r"\bsip|month", q, re.I) and len(amts) == 1 and len(yrs) == 1 and len(pcts) == 1:
        p, n, r = amts[0], yrs[0], pcts[0] / 100
        fv = p * (1 + r) ** n
        return _card("lump", {"p": p, "years": n, "rate": pcts[0]}, fv, f"{rupees(p)} growing at {pcts[0]:g}% a year for {n} years becomes about {rupees(fv)}.",
                     [f"Formula: FV = P × (1 + r)^n = {rupees(p)} × (1 + {r:g})^{n}.", "Assumes the same return every year, compounded yearly."])

    if re.search(r"\b(?:double|rule of 72)\b", q, re.I) and len(pcts) == 1 and not amts:
        r = pcts[0]
        exact = math.log(2) / math.log(1 + r / 100)
        return _card("double", {"rate": r}, exact, f"At {r:g}% a year, money doubles in about {exact:.1f} years.",
                     [f"The rule of 72 gives 72 ÷ {r:g} = {72 / r:.1f} years, a quick estimate.",
                      f"Exact: years = ln 2 ÷ ln(1 + {r / 100:g}) = {exact:.2f}, with yearly compounding."])

    m = re.search(_PCT + r"\s+(?:loss|fall|drop|decline)\b", q, re.I)
    if m and re.search(r"\b(?:get back|recover|break ?even|back to)\b", q, re.I):
        l = float(m.group(1))
        if 0 < l < 100:
            need = l / (100 - l) * 100
            return _card("recover", {"loss": l}, need, f"After a {l:g}% loss, a gain of about {need:.1f}% is needed to get back to where you started.",
                         [f"Formula: gain needed = loss ÷ (100% − loss) = {l:g} ÷ {100 - l:g}.",
                          f"For example, ₹100 falls to ₹{100 - l:g}, and ₹{100 - l:g} must grow by {need:.1f}% to reach ₹100 again."])

    if re.search(r"\breal return\b", q, re.I) and len(pcts) == 2 and re.search(r"\binflation\b", q, re.I):
        nom, inf = pcts[0], pcts[1]
        real = ((1 + nom / 100) / (1 + inf / 100) - 1) * 100
        return _card("real", {"nominal": nom, "inflation": inf}, real, f"A return of {nom:g}% with inflation at {inf:g}% is a real return of about {real:.2f}% a year.",
                     [f"Formula: real = (1 + nominal) ÷ (1 + inflation) − 1 = {1 + nom / 100:g} ÷ {1 + inf / 100:g} − 1.",
                      f"The quick estimate, nominal minus inflation, gives {nom - inf:g}%."])

    m = re.search(r"\bbought (?:at|for)\s+" + _AMT + r".{0,30}?\bsold (?:at|for)\s+" + _AMT + r".{0,15}?" + _YRS, q, re.I)
    if m and re.search(r"\b(irr|multiple|return)\b", q, re.I):
        a, b, n = _amount(m.group(1), m.group(2)), _amount(m.group(3), m.group(4)), int(m.group(5))
        if a > 0 and b > 0 and n > 0:
            irr = (b / a) ** (1 / n) - 1
            return _card("deal", {"start": a, "end": b, "years": n}, irr * 100, f"Bought at {rupees(a)} and sold at {rupees(b)} after {n} years: a multiple of {b / a:.2f}x and an IRR of about {irr * 100:.2f}% a year.",
                         [f"Multiple = sale ÷ cost = {rupees(b)} ÷ {rupees(a)}.",
                          f"IRR with one payment in and one out = (sale ÷ cost)^(1 ÷ {n}) − 1; with no cash flows in between it equals the CAGR.",
                          "Fees, interim dividends or extra investments would change the IRR; none are counted here."])

    m = re.search(r"\bpriced at\s+(\d{2,3}(?:\.\d+)?)\b.{0,20}?" + _PCT + r"\s+coupon.{0,20}?" + _YRS, q, re.I)
    if m and re.search(r"\byield to maturity|\bytm\b", q, re.I):
        price, cpn, n = float(m.group(1)), float(m.group(2)), int(m.group(3))
        def pv(y: float) -> float:
            return sum(cpn / (1 + y) ** t for t in range(1, n + 1)) + 100 / (1 + y) ** n
        lo, hi = -0.5, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if pv(mid) > price else (lo, mid)
        y = (lo + hi) / 2
        return _card("ytm", {"price": price, "coupon": cpn, "years": n}, y * 100, f"A bond priced at {price:g} (face 100) with a {cpn:g}% coupon and {n} years left has a yield to maturity of about {y * 100:.2f}% a year.",
                     [f"The yield is the rate r that makes the coupons and the face value worth the price: {price:g} = Σ {cpn:g} ÷ (1 + r)^t + 100 ÷ (1 + r)^{n}, solved step by step.",
                      f"Below face value, so the yield is above the {cpn:g}% coupon; the current yield (coupon ÷ price) is {cpn / price * 100:.2f}%.",
                      "Assumes yearly coupons, held to maturity, and coupons reinvested at the same yield."])

    m = re.search(r"\bduration of\s+(\d{1,2}(?:\.\d+)?)", q, re.I)
    mv = re.search(r"\byields?\s+(fall|falls|drop|drops|rise|rises|go up|go down)\s+(?:by\s+)?" + _PCT, q, re.I)
    if m and mv:
        d, x = float(m.group(1)), float(mv.group(2))
        up = mv.group(1).lower() in ("rise", "rises", "go up")
        chg = d * x
        return _card("duration", {"duration": d, "change": x, "up": float(up)}, -chg if up else chg, f"If yields {'rise' if up else 'fall'} by {x:g} percentage point, a bond with a duration of {d:g} years "
                     f"{'loses' if up else 'gains'} about {chg:g}% in price.",
                     [f"Estimate: price change ≈ − duration × change in yield = −{d:g} × ({'+' if up else '−'}{x:g} point) = {'−' if up else '+'}{chg:g}%.",
                      "This first-order estimate uses modified duration; for large moves convexity makes the real gain a little larger and the loss a little smaller."])
    return None
