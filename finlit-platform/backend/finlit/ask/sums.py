"""OWN-AI, the coordinator's ask of 22 Dec 2026: a money sum with its own numbers, worked with no model, the formula shown, the matching FinLit
calculator linked. First a SIP question with its own numbers ("How much do I need to save each month to have ₹2 crore
in 20 years?", "What will ₹10,000 a month for 15 years at 12% become?") is answered with no model by the arithmetic of FinLit's SIP calculator
(/sip-calculator, its formula sheet: instalments at the end of each month, monthly rate = annual return ÷ 12), the formula shown and the
calculator linked. Arithmetic is description, not advice: the return is the member's own figure when the question gives one, else three
labelled examples (8%, 10%, 12% a year, the calculator's own example is 12%), never a forecast. Then the textbook sums a member gives every
number for: CAGR (and a deal's multiple), a loan's EMI, a present value, the gain that undoes a loss, a real return and the rule of 72. Each
says what was assumed. Pure: tested."""
from __future__ import annotations

import math

import re
from typing import Dict, List, Optional, Tuple

EXAMPLES = (8.0, 10.0, 12.0)
PAGE = {"to": "/sip-calculator", "label": "FinLit SIP calculator (goal planner, step-up, inflation, every step shown)"}
NOTE = ("Arithmetic only, not a forecast or advice: returns are not assured and differ year to year. Information only, not investment advice.")

_UNIT = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5, "k": 1e3, "thousand": 1e3,
         "million": 1e6, "mn": 1e6}
_MONEY = re.compile(r"(?:₹|rs\.?|inr|rupees?)\s*(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l|k|thousand|million|mn)?\b"
                    r"|(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|thousand|million|mn)\b", re.I)
_YEARS = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:years?|yrs?)\b", re.I)
_RATE = re.compile(r"(\d{1,2}(?:\.\d+)?)\s*(?:%|per ?cent)(?:\s*(?:a|per|p\.?a\.?|annual(?:ly)?|yearly|return|cagr))?", re.I)
_MONTHLY = re.compile(r"\b(?:each|every|per|a) month\b|\bmonthly\b|\bsip\b|\bper mo\b", re.I)
_GOAL = re.compile(r"\b(?:to (?:have|get|reach|build|accumulate|make)|need(?:ed)? to (?:save|invest)|for a (?:goal|corpus|target) of|goal of|"
                   r"corpus of|target of)\b", re.I)
_FUTURE = re.compile(r"\b(?:what will|how much will|become|grow to|will i have|worth after|future value|end up with|turn into)\b", re.I)
_NOT_CALC = re.compile(r"\b(?:retire|retirement|inflation-adjusted|expenses|education|tax|xirr|lump ?sum|one[- ]time|step[- ]?up)\b", re.I)


def _amount(num: str, unit: Optional[str]) -> float:
    return float(num.replace(",", "")) * _UNIT.get((unit or "").lower(), 1.0)


def rupees(x: float) -> str:
    """₹ in the Indian way: crore and lakh for large sums, else with Indian commas. Pure: tested."""
    if x >= 1e7:
        return f"₹{x / 1e7:,.2f} crore"
    if x >= 1e5:
        return f"₹{x / 1e5:,.2f} lakh"
    s = f"{round(x):d}"
    head, tail = s[:-3], s[-3:]
    head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head) if head else ""
    return "₹" + (head + "," + tail if head else tail)


def monthly_rate(annual_pct: float) -> float:
    return annual_pct / 1200.0


def future_value(monthly: float, years: float, annual_pct: float) -> float:
    """The calculator's Normal SIP, end of month: P × ((1 + i)^n − 1) ÷ i (P × n at 0%). Pure: tested."""
    n, i = round(years * 12), monthly_rate(annual_pct)
    return monthly * n if i == 0 else monthly * ((1 + i) ** n - 1) / i


def needed_monthly(goal: float, years: float, annual_pct: float) -> float:
    """The goal planner: the monthly amount that reaches `goal`, goal × i ÷ ((1 + i)^n − 1) (goal ÷ n at 0%). Pure: tested."""
    n, i = round(years * 12), monthly_rate(annual_pct)
    return goal / n if i == 0 else goal * i / ((1 + i) ** n - 1)


def parse(question: str) -> Optional[Dict[str, object]]:
    """{"kind": "goal" | "future", "amount", "years", "rate" (None when not given)} for a plain SIP question with its own numbers, else None.
    A retirement, inflation, tax, lump-sum or step-up question is left to the calculator page and the personal reply. Pure: tested."""
    q = " ".join((question or "").replace("\u2019", "'").split())[:400]
    if not q or _NOT_CALC.search(q) or not _MONTHLY.search(q):
        return None
    money = [_amount(m.group(1) or m.group(3), m.group(2) or m.group(4)) for m in _MONEY.finditer(q)]
    years = [float(m.group(1)) for m in _YEARS.finditer(q)]
    rates = [float(m.group(1)) for m in _RATE.finditer(q)]
    if len(money) != 1 or len(years) != 1 or len(rates) > 1 or not (0 < years[0] <= 60) or not (100 <= money[0] <= 1e11):
        return None
    rate = rates[0] if rates else None
    if rate is not None and not (0 <= rate <= 30):
        return None
    if _GOAL.search(q) and not _FUTURE.search(q):
        kind = "goal"
    elif _FUTURE.search(q):
        kind = "future"
    else:
        return None
    return {"kind": kind, "amount": money[0], "years": years[0], "rate": rate}


def sip_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """The worked SIP answer with its formula and the calculator's link, or None when the question is not a plain SIP sum. Pure: tested."""
    p = parse(question)
    if p is None:
        return None
    amount, years, rate = float(p["amount"]), float(p["years"]), p["rate"]
    n = round(years * 12)
    yrs = f"{years:g} years"
    rates = [float(rate)] if rate is not None else list(EXAMPLES)
    lines: List[str] = []
    if p["kind"] == "goal":
        lines.append(f"To reach {rupees(amount)} in {yrs} ({n} monthly instalments, paid at the end of each month), the monthly amount works out as:")
        for r in rates:
            m = needed_monthly(amount, years, r)
            lines.append(f"- At {r:g}% a year{'' if rate is not None else ' (an example, not a forecast)'}: {rupees(m)} a month, "
                         f"{rupees(m * n)} put in over the period")
        lines.append("Formula (FinLit's goal planner): monthly amount = goal × i ÷ ((1 + i)^n − 1), where i is the annual return ÷ 12 and n the "
                     "number of months.")
    else:
        lines.append(f"{rupees(amount)} a month for {yrs} ({n} instalments, paid at the end of each month, {rupees(amount * n)} put in) "
                     "works out as:")
        for r in rates:
            v = future_value(amount, years, r)
            lines.append(f"- At {r:g}% a year{'' if rate is not None else ' (an example, not a forecast)'}: {rupees(v)}, of which "
                         f"{rupees(v - amount * n)} is growth")
        lines.append("Formula (FinLit's SIP calculator): value = P × ((1 + i)^n − 1) ÷ i, where P is the monthly amount, i the annual return ÷ 12 "
                     "and n the number of months.")
    if rate is None:
        lines.append("The question gives no return, so three example rates are shown; put your own in the calculator.")
    lines.append("Paid at the start of each month instead, every figure grows by one month's return (× (1 + i)); the calculator also adds a "
                 "step-up, a lump sum and inflation.")
    lines.append(f"- {PAGE['label']}: finlitventures.com{PAGE['to']}")
    lines.append(NOTE)
    return "\n".join(lines), [dict(PAGE)]


HUB = {"to": "/calculators", "label": "FinLit calculators (the formula each one uses)"}
XIRR = {"to": "/xirr-calculator", "label": "FinLit XIRR calculator (returns from dated cash flows)"}
_PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent)", re.I)


def _one(q: str) -> str:
    return " ".join((q or "").replace("\u2019", "'").split())[:400]


def _close(text: str, page: Dict[str, str]) -> Tuple[str, List[Dict[str, str]]]:
    return text + f"\n- {page['label']}: finlitventures.com{page['to']}\nArithmetic only, not a forecast or advice.", [dict(page)]


def pct(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}%"


def cagr_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?", "IRR and multiple for a deal bought at ₹500 crore and sold for ₹1,500 crore in
    5 years": (end ÷ start)^(1 ÷ years) − 1, with one sum in and one out. Pure: tested."""
    q = _one(question)
    if not re.search(r"\b(?:cagr|irr|annual(?:ised|ized)? (?:return|growth)|compound(?:ed)? (?:annual )?(?:growth|return))\b", q, re.I):
        return None
    money = [_amount(m.group(1) or m.group(3), m.group(2) or m.group(4)) for m in _MONEY.finditer(q)]
    years = [float(m.group(1)) for m in _YEARS.finditer(q)]
    if len(money) != 2 or len(years) != 1 or not money[0] > 0 or not 0 < years[0] <= 100:
        return None
    a, b, y = money[0], money[1], years[0]
    rate = (b / a) ** (1 / y) - 1
    deal = bool(re.search(r"\b(?:irr|multiple|moic|deal|bought|sold)\b", q, re.I))
    lines = [f"{rupees(a)} becoming {rupees(b)} in {y:g} years is a compound annual growth rate of {pct(rate * 100)}"
             + (f" (one sum in, one out, so the IRR is the same), a multiple of {b / a:.2f}x." if deal else ".")]
    lines.append(f"Formula: CAGR = (end ÷ start)^(1 ÷ years) − 1 = ({rupees(b)} ÷ {rupees(a)})^(1 ÷ {y:g}) − 1.")
    if deal:
        lines.append("With cash in or out between the two dates, the IRR differs: use dated cash flows.")
    return _close("\n".join(lines), XIRR if deal else HUB)


def emi_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?": P × i × (1 + i)^n ÷ ((1 + i)^n − 1), i the yearly rate ÷ 12. Pure: tested."""
    q = _one(question)
    if not re.search(r"\bemi\b|\bmonthly (?:instal\w*|repayment|payment)\b", q, re.I) or re.search(r"no[- ]cost|credit card", q, re.I):
        return None
    money = [_amount(m.group(1) or m.group(3), m.group(2) or m.group(4)) for m in _MONEY.finditer(q)]
    years, rates = [float(m.group(1)) for m in _YEARS.finditer(q)], [float(m.group(1)) for m in _PCT.finditer(q)]
    if len(money) != 1 or len(years) != 1 or len(rates) != 1 or not 0 < rates[0] <= 40 or not 0 < years[0] <= 40:
        return None
    p, y, r = money[0], years[0], rates[0]
    n, i = round(y * 12), r / 1200
    emi = p * i * (1 + i) ** n / ((1 + i) ** n - 1)
    lines = [f"A loan of {rupees(p)} at {r:g}% a year for {y:g} years ({n} monthly instalments) has an EMI of {rupees(emi)}; "
             f"in all {rupees(emi * n)} is repaid, of which {rupees(emi * n - p)} is interest.",
             "Formula: EMI = P × i × (1 + i)^n ÷ ((1 + i)^n − 1), where i is the yearly rate ÷ 12 and n the number of months (a fixed rate, "
             "reducing balance)."]
    return _close("\n".join(lines), HUB)


def pv_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"What is the present value of ₹10 lakh received in 10 years at 7%?": amount ÷ (1 + r)^years, compounded yearly. Pure: tested."""
    q = _one(question)
    if not re.search(r"\bpresent value\b|\bworth (?:today|now)\b|\btoday's (?:value|money)\b|\bdiscount(?:ed)? (?:back|to today)\b", q, re.I):
        return None
    money = [_amount(m.group(1) or m.group(3), m.group(2) or m.group(4)) for m in _MONEY.finditer(q)]
    years, rates = [float(m.group(1)) for m in _YEARS.finditer(q)], [float(m.group(1)) for m in _PCT.finditer(q)]
    if len(money) != 1 or len(years) != 1 or len(rates) != 1 or not 0 <= rates[0] <= 50:
        return None
    a, y, r = money[0], years[0], rates[0]
    v = a / (1 + r / 100) ** y
    lines = [f"{rupees(a)} received in {y:g} years, discounted at {r:g}% a year, is worth {rupees(v)} today.",
             f"Formula: present value = amount ÷ (1 + r)^years = {rupees(a)} ÷ (1 + {r / 100:g})^{y:g}, compounded once a year."]
    return _close("\n".join(lines), HUB)


def recovery_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"How much do I need to earn after a 50% loss to get back to where I started?": 1 ÷ (1 − loss) − 1. Pure: tested."""
    q = _one(question)
    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*(?:%|per ?cent)\s*(?:loss|fall|drop|decline|crash)", q, re.I)
    if not m or not re.search(r"\b(?:get back|back to|recover|break ?even|make (?:it|up)|undo)\b", q, re.I):
        return None
    loss = float(m.group(1)) / 100
    if not 0 < loss < 1:
        return None
    need = 1 / (1 - loss) - 1
    lines = [f"After a {loss * 100:g}% loss, a gain of {pct(need * 100, 1)} is needed to get back to the start: ₹100 falls to "
             f"₹{100 * (1 - loss):g}, and ₹{100 * (1 - loss):g} has to grow by {pct(need * 100, 1)} to reach ₹100 again.",
             "Formula: gain needed = 1 ÷ (1 − loss) − 1."]
    return _close("\n".join(lines), HUB)


def real_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"What is the real return if my fund earned 12% and inflation was 6%?": (1 + nominal) ÷ (1 + inflation) − 1. Pure: tested."""
    q = _one(question)
    if not re.search(r"\breal return\b|\binflation[- ]adjusted return\b|\breturn after inflation\b", q, re.I):
        return None
    rates = [float(m.group(1)) for m in _PCT.finditer(q)]
    tied = (re.search(r"inflation(?: rate)?\s*(?:was|is|of|at|=|running at|averaged|stood at|:)?\s*(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent)", q, re.I)
            or re.search(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent)\s*(?:a year\s*)?inflation", q, re.I))
    if len(rates) != 2 or not tied:
        return None
    infl = float(tied.group(1))
    rest = list(rates)
    rest.remove(infl)
    nominal = rest[0]
    real = (1 + nominal / 100) / (1 + infl / 100) - 1
    quick = "" if nominal == infl else (f" (the quick estimate, {nominal:g}% − {infl:g}% = {nominal - infl:g}%, runs a little "
                                         f"{'high' if nominal > infl else 'low'})")
    lines = [f"A return of {nominal:g}% with inflation at {infl:g}% is a real return of {pct(real * 100)} a year{quick}.",
             "Formula: real return = (1 + return) ÷ (1 + inflation) − 1."]
    return _close("\n".join(lines), HUB)


def double_answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """"Use the rule of 72: how long does money take to double at 9%?": 72 ÷ rate, beside the exact ln 2 ÷ ln(1 + r). Pure: tested."""
    q = _one(question)
    if not re.search(r"\brule of 72\b|\b(?:take|takes|long) to double\b|\bdoubl(?:e|ing) (?:time|my money|money)\b", q, re.I):
        return None
    rates = [float(m.group(1)) for m in _PCT.finditer(q)]
    if len(rates) != 1 or not 0 < rates[0] <= 72:
        return None
    r = rates[0]
    exact = math.log(2) / math.log(1 + r / 100)
    lines = [f"At {r:g}% a year, money doubles in about {72 / r:.1f} years by the rule of 72 (72 ÷ {r:g}); compounded exactly, "
             f"{exact:.2f} years.",
             "Formula: years to double ≈ 72 ÷ rate; exactly, ln 2 ÷ ln(1 + rate)."]
    return _close("\n".join(lines), HUB)


SUMS = (sip_answer, cagr_answer, emi_answer, pv_answer, recovery_answer, real_answer, double_answer)


def answer(question: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """The first sum that fits the question, worked, or None. Never raises. Pure: tested."""
    for f in SUMS:
        try:
            got = f(question)
        except (ValueError, ZeroDivisionError, OverflowError):
            got = None
        if got is not None:
            return got
    return None
