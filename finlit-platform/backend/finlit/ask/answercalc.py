"""A sum worked out as a document: the result, what went in, the working, the formula in words and what changes the result most. Where the question
gives its figures the result is the FinLit calculator's own (ask/calc.py, the same card the text answer shows; tests/test_answer_calc.py holds the
two together). A question that gives none gets the same sum on made-up figures, said so in line one. A return nobody can know is always called
assumed. Describes, never advises. Pure: tested."""
from __future__ import annotations

import math
import re
from typing import Any, Callable, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple
from urllib.parse import urlencode

from . import answerdoc as D
from . import answerfill as F
from .calc import calc_card

Row = Tuple[str, str, float, str]          # id, what it is, its value, its unit ("money" is rupees, shown in crore where that is a round way to say it)


class Sum(NamedTuple):
    lead: str
    given: List[Row]
    steps: List[Row]
    formula: str
    changes: List[Tuple[str, float]]       # one input moved at a time, and the result then
    result: Tuple[str, str]                # the result's name over that column, and its unit
    points: List[Tuple[str, str]]
    follow: Tuple[str, str]
    link: str = "/tools"
    note: str = ""
    result_id: str = "v"                   # the step that is the result
    source: str = "FinLit tools and calculators"
    listed: str = ""                       # the last table's head, where its rows are outcomes in their own order and no inputs moved
    listed_detail: bool = False            # the picture shows those rows already: they stand in the detailed answer only
    more: Tuple[Tuple[str, float, str], ...] = ()          # figures named only in the last table's rows or the picture's title
    drawn: Optional[Dict[str, Any]] = None          # the picture: a chart block without its source


# ------------------------------------------------------------------------------------------------ the arithmetic
def sip(p: float, years: float, rate: float) -> float:
    """Paid at the start of each month, one twelfth of the yearly rate a month: as ask/calc.py, and as the SIP page with `t=start`."""
    n, i = years * 12, rate / 1200
    return p * n if not i else p * ((1 + i) ** n - 1) / i * (1 + i)


def emi(p: float, years: float, rate: float) -> float:
    n, i = years * 12, rate / 1200
    return p / n if not i else p * i * (1 + i) ** n / ((1 + i) ** n - 1)


def cagr(a: float, b: float, years: float) -> float:
    return ((b / a) ** (1 / years) - 1) * 100


def pv(f: float, years: float, rate: float) -> float:
    return f / (1 + rate / 100) ** years


def fv(p: float, years: float, rate: float) -> float:
    return p * (1 + rate / 100) ** years


def solve(f: Callable[[float], float], lo: float, hi: float) -> float:
    """The rate at which a falling function crosses zero."""
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def ytm(price: float, coupon: float, years: int) -> float:
    return solve(lambda y: sum(coupon / (1 + y) ** t for t in range(1, years + 1)) + 100 / (1 + y) ** years - price, -0.5, 1.0) * 100


def corpus(monthly: float, years: int, rate: float, inflation: float) -> float:
    """What pays a yearly expense that rises with prices, taken at the start of each year, for so many years."""
    return sum(monthly * 12 * ((1 + inflation / 100) / (1 + rate / 100)) ** t for t in range(years))


# ------------------------------------------------------------------------------------------------ the pictures
def _chart(title: str, x: Sequence[str], series: Sequence[Tuple[str, Sequence[float]]], unit: str = "money", form: str = "line", **more: Any) -> Optional[Dict[str, Any]]:
    """A chart block; amounts of a crore or more are drawn in crore. None with fewer than three points."""
    if len(x) < 3:
        return None
    div = 1.0
    if unit == "money":
        unit, div = ("inr_cr", 1e7) if max(abs(v) for _, vs in series for v in vs) >= 1e7 else ("inr0", 1.0)
    return {"kind": "chart", "form": form, "unit": unit, "title": title, "x": list(x), "series": [{"name": n, "values": [round(v / div, 2 if div > 1 or unit not in ("inr0",) else 0) for v in vs]} for n, vs in series], **more}


def _years(y: float, first: int = 0) -> List[int]:
    return list(range(first, int(y) + 1))


def _saved(p: float, y: float, r: float) -> Optional[Dict[str, Any]]:
    at = _years(y, 1)
    return _chart("The gap between what is paid in and its worth widens every year" if r > 0 else "Paid in, and what it would be worth, at the end of each year", [f"Year {n}" for n in at], [("Paid in", [p * 12 * n for n in at]), ("Worth", [sip(p, n, r) for n in at])])


def _owed(p: float, y: float, r: float) -> Dict[str, Any]:
    """How much of each year's payments is interest and how much repays the loan, as `drawn` and the year in its title as `more`."""
    e, left, interest, loan = emi(p, y, r), p, [], []
    for _ in _years(y, 1):
        paid = 0.0
        for _ in range(12):
            due = left * r / 1200
            paid, left = paid + due, left + due - e
        interest.append(paid)
        loan.append(12 * e - paid)
    turn = next((n for n, (a, b) in enumerate(zip(interest, loan, strict=True), 1) if b > a), 0)
    title = "Every payment repays the loan, for no interest is charged" if r <= 0 else "From year {turn}, more of each payment repays the loan than pays interest" if turn > 1 else "More of each payment repays the loan than pays interest from the start"
    return {"drawn": _chart(title, [f"Year {n}" for n in _years(y, 1)], [("Interest", interest), ("Repays the loan", loan)]), "more": (("turn", turn, "count"),) if turn > 1 and r > 0 and y >= 3 else ()}


def _sip_link(p: float, years: float, rate: float) -> str:
    return "/sip-calculator?" + urlencode({"p": f"{p:g}" if p < 1e6 else str(round(p)), "y": round(years), "r": f"{rate:g}", "t": "start"})


# ------------------------------------------------------------------------------------------------ with the question's own figures
def _of_sip(i: Mapping[str, float]) -> Sum:
    p, y, r = i["p"], i["years"], i["rate"]
    v, paid = sip(p, y, r), p * y * 12
    return Sum("A monthly SIP of {p} for {y} years grows to about {v}, if it earns an assumed {r} every year. You'd have paid in {paid}; the other {grown} is growth.",
               [("p", "Paid in each month", p, "money"), ("y", "Years", y, "count"), ("r", "Return a year, assumed", r, "pctn")],
               [("n", "Number of monthly payments", y * 12, "count"), ("i", "Return a month, one twelfth of the year's", r / 12, "pct2"), ("paid", "Paid in altogether", paid, "money"), ("v", "Value at the end", v, "money"), ("grown", "Growth: value less what was paid in", v - paid, "money")],
               "Each payment grows at the month's return for every month it stays in. The value is all the grown payments added up.",
               [("Five more years", sip(p, y + 5, r)), ("Two points more return", sip(p, y, r + 2)), ("Two points less return", sip(p, y, max(r - 2, 0))), ("A tenth more each month", sip(p * 1.1, y, r))], ("Value at the end", "money"),
               [("Time does much of the work.", "Early payments grow for longest, so the later years add more than the first ones."), ("The return is assumed, not expected.", "Markets rise and fall, and no fund earns the same figure every year."),
                ("Prices rise too.", "The money at the end will buy less than the same money today.")],
               ("What is a SIP?", "What is the real return after inflation?"), _sip_link(p, y, r), "Each payment is made at the start of the month.", drawn=_saved(p, y, r))


def _of_emi(i: Mapping[str, float]) -> Sum:
    p, y, r = i["p"], i["years"], i["rate"]
    e = emi(p, y, r)
    return Sum("The EMI on a loan of {p} at {r} a year for {y} years is about {e} a month. Over the whole term you'd pay {all}, of which {int} is interest.",
               [("p", "Loan", p, "money"), ("r", "Interest rate a year", r, "pctn"), ("y", "Years", y, "count")],
               [("n", "Number of monthly payments", y * 12, "count"), ("e", "EMI", e, "money"), ("all", "Paid altogether, worked out before the EMI is rounded", e * y * 12, "money"), ("int", "Interest: paid altogether less the loan", e * y * 12 - p, "money")],
               "The EMI is the equal monthly payment that clears the loan and its interest by the last month.",
               [("Five more years", emi(p, y + 5, r)), *([("Five fewer years", emi(p, y - 5, r))] if y > 5 else []), ("One point more interest", emi(p, y, r + 1)), ("One point less interest", emi(p, y, max(r - 1, 0)))], ("EMI", "money"),
               [("A longer loan has a lower EMI and costs more.", "The payments are smaller, but interest runs for more months."), ("Early payments are mostly interest.", "Interest is charged on what is still owed, and that is largest at the start."),
                ("Most home loans here have a rate that can change.", "When it does, the bank changes the EMI, the number of months, or both.")],
               ("What is a floating rate loan?", "What is the repo rate?"), note="The rate stays the same for the whole term, with no fees and no early payments.", result_id="e", **_owed(p, y, r))


def _of_growth(i: Mapping[str, float], deal: bool) -> Sum:
    a, b, y = i["start"], i["end"], i["years"]
    c = cagr(a, b, y)
    lead = "Bought at {a} and sold at {b} after {y} years, the deal returned {times} the money, an IRR of about {c} a year." if deal else "Growing from {a} to {b} in {y} years is a CAGR of about {c} a year. The money became {times} what it was."
    return Sum(lead, [("a", "Paid" if deal else "Start", a, "money"), ("b", "Sold for" if deal else "End", b, "money"), ("y", "Years", y, "count")],
               [("times", "Multiple: end over start", b / a, "x"), ("c", "IRR a year" if deal else "CAGR", c, "pct2")],
               "The yearly rate that, repeated every year, turns the start into the end." + (" With one payment in and one out, the IRR is the same as the CAGR." if deal else ""),
               [("Two more years for the same end", cagr(a, b, y + 2)), *([("Two fewer years for the same end", cagr(a, b, y - 2))] if y > 2 else []), ("A tenth more at the end", cagr(a, b * 1.1, y)), ("A tenth less at the end", cagr(a, b * 0.9, y))], ("Rate a year", "pct2"),
               [("The multiple ignores time; the yearly rate doesn't.", "The same multiple in fewer years is a higher rate."), ("It is an average path.", "The real years in between can be far above or below it."),
                *([("Fees and payments in between are not counted.", "Dividends taken early, or more money put in, would change the IRR.")] if deal else [])],
               ("What is IRR?" if deal else "What is CAGR?", "What is XIRR?"), result_id="c",
               drawn=_chart("The steady path from start to end", [f"Year {n}" for n in _years(y)], [("Worth", [fv(a, n, c) for n in _years(y)])], note="The real path rises and falls around this one."))


def _of_pv(i: Mapping[str, float]) -> Sum:
    f, y, r = i["fv"], i["years"], i["rate"]
    v = pv(f, y, r)
    return Sum("{f} received in {y} years is worth about {v} today, if money can earn an assumed {r} a year until then.", [("f", "Amount received later", f, "money"), ("y", "Years to wait", y, "count"), ("r", "Rate a year, assumed", r, "pctn")],
               [("g", "What one rupee grows to in that time, in rupees", (1 + r / 100) ** y, "inr"), ("v", "Value today: the amount over that", v, "money"), ("off", "Taken off for the wait", f - v, "money")],
               "The amount received later, divided by what one rupee would grow to in the same time.",
               [("Five more years to wait", pv(f, y + 5, r)), ("Two points more", pv(f, y, r + 2)), ("Two points less", pv(f, y, max(r - 2, 0)))], ("Value today", "money"),
               [("A higher rate makes later money worth less today.", "Money in hand could have earned more in the meantime."), ("The same sum prices bonds and companies.", "Each payment still to come is brought back to today, then all are added up.")], ("What is a DCF?", "What is a discount rate?"),
               drawn=_chart("The longer the wait, the less it is worth today" if r > 0 else "What it is worth today, by how long the wait is", [f"{n} years" for n in _years(y)], [("Value today", [pv(f, n, r) for n in _years(y)])]))


def _of_lump(i: Mapping[str, float]) -> Sum:
    p, y, r = i["p"], i["years"], i["rate"]
    v = fv(p, y, r)
    return Sum("{p} grows to about {v} in {y} years, if it earns an assumed {r} every year.", [("p", "Amount today", p, "money"), ("y", "Years", y, "count"), ("r", "Return a year, assumed", r, "pctn")],
               [("g", "What one rupee grows to, in rupees", (1 + r / 100) ** y, "inr"), ("v", "Value at the end", v, "money"), ("grown", "Growth", v - p, "money")], "The amount, multiplied by one plus the yearly return once for every year.",
               [("Five more years", fv(p, y + 5, r)), ("Two points more return", fv(p, y, r + 2)), ("Two points less return", fv(p, y, max(r - 2, 0)))], ("Value at the end", "money"),
               [("Growth earns growth.", "Each year's return is worked out on the year before's total, not on the first amount."), ("The return is assumed, not expected.", "Markets rise and fall, and prices rise too.")], ("What is compounding?", "What is the real return after inflation?"),
               drawn=_chart("Each year adds more than the one before" if r > 0 else "What it would be worth at the end of each year", [f"Year {n}" for n in _years(y)], [("Worth", [fv(p, n, r) for n in _years(y)])]))


def _of_double(i: Mapping[str, float]) -> Sum:
    r = i["rate"]
    exact = lambda x: math.log(2) / math.log(1 + x / 100)          # noqa: E731
    return Sum("At {r} a year, money doubles in about {q} years by the rule of {k}. Worked out exactly, it takes {t} years.", [("r", "Rate a year", r, "pctn"), ("k", "The rule's number", 72, "count")],
               [("q", "Quick answer: the rule's number over the rate", 72 / r, "num"), ("t", "Exact answer", exact(r), "num")], "The rule's number divided by the yearly rate. The exact answer is the number of years of that rate that turn one rupee into two.",
               [("Three points more", exact(r + 3)), *([("Three points less", exact(r - 3))] if r > 3 else [])], ("Exact years to double", "num"),
               [("It is a shortcut for the head.", "It works best for rates near eight in a hundred, and drifts at very high ones."), ("It works for prices too.", "At a steady rate of inflation it tells how long prices take to double.")], ("What is compounding?", "What is the real return after inflation?"), result_id="t",
               drawn=_chart("One hundred rupees at this rate, year by year", [f"Year {n}" for n in _years(min(math.ceil(exact(r)), 40))], [("Worth", [fv(100, n, r) for n in _years(min(math.ceil(exact(r)), 40))])]))


def _of_recover(i: Mapping[str, float]) -> Sum:
    x = i["loss"]
    need = lambda q: q / (100 - q) * 100          # noqa: E731
    return Sum("After a loss of {x}, it takes a gain of about {g} to get back to where you started.", [("x", "Loss", x, "pctn"), ("h", "Start, in rupees", 100, "inr0")],
               [("left", "Left after the loss", 100 - x, "inr"), ("g", "Gain needed on what is left", need(x), "pctn")], "The loss, divided by what is left after it.",
               [(f"A loss of {w}", need(q)) for w, q in (("a tenth", 10), ("a fifth", 20), ("a third", 100 / 3), ("half", 50), ("three quarters", 75)) if abs(q - x) > 0.5], ("Gain needed", "pct"),
               [("The gain is worked out on a smaller sum.", "That is why it is always larger than the loss."), ("Deep losses are far harder to undo.", "The gain needed rises faster and faster as the loss grows.")], ("What is maximum drawdown?", "What is diversification?"), result_id="g")


def _of_real(i: Mapping[str, float]) -> Sum:
    n, f = i["nominal"], i["inflation"]
    real = lambda a, b: ((1 + a / 100) / (1 + b / 100) - 1) * 100          # noqa: E731
    return Sum("A return of {n} with inflation at {f} is a real return of about {v} a year. That is how much more your money can buy.", [("n", "Return a year", n, "pctn"), ("f", "Inflation a year", f, "pctn")],
               [("m", "What a hundred rupees becomes in a year", 100 + n, "inr"), ("c", "What a hundred rupees of goods then costs", 100 + f, "inr"), ("v", "Real return: the first over the second, less one", real(n, f), "pct2"), ("q", "Quick answer: return less inflation", n - f, "ppn")],
               "One plus the return, divided by one plus inflation, less one.", [("Inflation one point higher", real(n, f + 1)), ("Inflation one point lower", real(n, f - 1)), ("Return two points lower", real(n - 2, f))], ("Real return", "pct2"),
               [("Taking one from the other is close, not exact.", "The gap between the two grows when prices rise fast."), ("Tax comes off first.", "This sum is before tax, which lowers the return but not the inflation.")], ("What is CPI inflation?", "What is compounding?"))


def _of_ytm(i: Mapping[str, float]) -> Sum:
    p, c, y = i["price"], i["coupon"], int(i["years"])
    v = ytm(p, c, y)
    side = "below" if p < 100 else "above" if p > 100 else "at"
    return Sum("The bond's yield to maturity is about {v} a year: {p} paid today, a coupon of {c} a year, and {h} back after {y} years.",
               [("p", "Price", p, "inr0" if p == int(p) else "inr"), ("h", "Face value, paid back at the end", 100, "inr0"), ("c", "Coupon a year", c, "pctn"), ("y", "Years left", y, "count")],
               [("cy", "Current yield: coupon over price", c / p * 100, "pct2"), ("sum", "All coupons and the face value, added up", c * y + 100, "inr"), ("v", "Yield to maturity", v, "pct2")],
               "The one yearly rate at which all the coupons and the face value, brought back to today, add up to the price. It is found by trying rates until they do.",
               [("Price two rupees lower", ytm(p - 2, c, y)), ("Price two rupees higher", ytm(p + 2, c, y)), ("Coupon one point higher", ytm(p, c + 1, y))], ("Yield to maturity", "pct2"),
               [(f"The price is {side} the face value.", {"below": "So the yield is higher than the coupon: the buyer also gains the difference at the end.", "above": "So the yield is lower than the coupon: the buyer loses the difference at the end.", "at": "So the yield and the coupon are the same."}[side]),
                ("It holds only if the bond is kept to the end.", "Sold earlier, the return depends on the price that day. It also assumes that the issuer pays in full, and that coupons earn the same rate.")], ("What is a bond's duration?", "What is a credit rating?"), note="Coupons are taken as paid once a year.",
               drawn=_chart("What the buyer pays and gets, year by year", ["Today", *(f"Year {n}" for n in _years(y, 1))], [("Paid or received", [-p, *([c] * (y - 1)), c + 100])], "inr", "bar", note="The price is paid today, so it stands below zero. The last year brings the coupon and the face value."))


def _of_duration(i: Mapping[str, float]) -> Sum:
    d, x, up = i["duration"], i["change"], bool(i["up"])
    return Sum(f"If yields {'rise' if up else 'fall'} by {{x}}, a bond with a duration of {{d}} years {'loses' if up else 'gains'} about {{v}} of its price.", [("d", "Duration, in years", d, "num"), ("x", f"{'Rise' if up else 'Fall'} in yields", x, "ppn")],
               [("v", f"{'Loss' if up else 'Gain'} in price: duration times the change", d * x, "pct")], "Duration multiplied by the change in yields. Prices move the other way from yields.",
               [("A duration two years longer", (d + 2) * x), *([("A duration two years shorter", (d - 2) * x)] if d > 2 else []), ("Half the change in yields", d * x / 2)], (f"{'Loss' if up else 'Gain'} in price", "pct"),
               [("A longer duration means bigger swings.", "The same change in yields moves a long bond's price more."), ("It is an estimate.", "For a large change the real gain is a little larger, and the real loss a little smaller.")], ("What is a bond's yield to maturity?", "What is the repo rate?"),
               drawn=_chart("The bond's price falls when yields rise, and rises when they fall", [f"{abs(n)} {'point' if abs(n) == 1 else 'points'} {'lower' if n < 0 else 'higher'}" if n else "no change" for n in (-2, -1, 0, 1, 2)], [("Change in price", [-d * n for n in (-2, -1, 0, 1, 2)])], "pct", "bar"))


OWN: Dict[str, Callable[[Mapping[str, float]], Sum]] = {"sip": _of_sip, "emi": _of_emi, "cagr": lambda i: _of_growth(i, False), "deal": lambda i: _of_growth(i, True), "pv": _of_pv, "lump": _of_lump, "double": _of_double,
                                                        "recover": _of_recover, "real": _of_real, "ytm": _of_ytm, "duration": _of_duration}


# ------------------------------------------------------------------------------------------------ one figure missing: the return, assumed in the open
_GOAL = re.compile(r"\b(?:how much)\b.*\b(?:save|invest|put (?:in|away|aside)|sip)\b.*\b(?:month|monthly)\b.*\b(?:to have|to (?:get|reach|build)|for)\b", re.I)


def _goal(q: str) -> Optional[Sum]:
    from .calc import _PCT, _YRS, _amts
    amts, years, rates = _amts(q), [int(y) for y in re.findall(_YRS, q, re.I)], [float(x) for x in re.findall(_PCT, q, re.I)]
    if not _GOAL.search(q) or len(amts) != 1 or len(years) != 1 or len(rates) > 1 or not 0 < years[0] <= 60 or amts[0] <= 0:
        return None
    t, y, r = amts[0], years[0], rates[0] if rates else 10.0
    need = lambda yy, rr: t / sip(1, yy, rr)          # noqa: E731
    m = need(y, r)
    return Sum("To have {t} in {y} years takes about {m} a month, if the money earns an assumed {r} every year. You'd pay in {paid} in all.", [("t", "Amount wanted", t, "money"), ("y", "Years", y, "count"), ("r", "Return a year, assumed", r, "pctn")],
               [("n", "Number of monthly payments", y * 12, "count"), ("one", "What one rupee a month grows to, in rupees", sip(1, y, r), "inr"), ("m", "Each month: the amount wanted over that", m, "money"), ("paid", "Paid in altogether, worked out before the month's amount is rounded", m * y * 12, "money")],
               "The amount wanted, divided by what one rupee a month would grow to in the same time.",
               [("Two points less return", need(y, max(r - 2, 0))), ("Two points more return", need(y, r + 2)), ("Five more years", need(y + 5, r)), *([("Five fewer years", need(y - 5, r))] if y > 5 else [])], ("Each month", "money"),
               [("The return is assumed, not expected.", "Nobody knows it ahead of time. The table shows how much the answer moves with it."), ("Prices rise too.", "The amount wanted will buy less by then. A goal set in today's prices needs a larger sum.")],
               ("What is a SIP?", "What is the real return after inflation?"), _sip_link(m, y, r), "Each payment is made at the start of the month.", "m", drawn=_saved(m, y, r))


# ------------------------------------------------------------------------------------------------ no figures in the question: the same sum on made-up ones
def _spent(money: float, spend: float, f: float, r: float, years: int) -> List[float]:
    """What is left at the start and after each year, when each year's spending is taken at its start and the rest earns."""
    left = [money]
    for _ in range(years):
        money, spend = (money - spend) * (1 + r / 100), spend * (1 + f / 100)
        left.append(max(money, 0.0))
    return left


def _retire() -> Sum:
    m, wait, f, r, last = 50000.0, 20, 6.0, 8.0, 35
    then = fv(m, wait, f)
    total = lambda w=wait, ff=f, rr=r, ll=last, mm=m: corpus(fv(mm, w, ff), ll, rr, ff)          # noqa: E731
    return Sum("In a made-up example, someone who spends {m} a month today and stops work in {wait} years would need about {v} then. It assumes prices rise {f} a year and the money then earns {r}.",
               [("m", "Spending a month, today", m, "money"), ("wait", "Years until they stop work", wait, "count"), ("last", "Years the money must last after that", last, "count"), ("f", "Inflation a year, assumed", f, "pctn"), ("r", "Return a year after that, assumed", r, "pctn")],
               [("then", "The same spending a month by then", then, "money"), ("yr", "In the first year", then * 12, "money"), ("v", "Needed when they stop", total(), "money")],
               "Today's spending, raised by inflation until they stop work. Then the sum that can pay it every year, rising with prices, until the last year.",
               [("Inflation one point higher", total(ff=f + 1)), ("Return one point lower", total(rr=r - 1)), ("The money must last five more years", total(ll=last + 5)), ("A tenth less spending", total(mm=m * 0.9))], ("Needed when they stop", "money"),
               [("Prices do much of the work here.", "The spending is the same, but it costs more by the time they stop."), ("What is already saved comes off.", "So does any pension or rent that will go on being paid."), ("Health costs often rise faster.", "This sum uses one rate for everything.")],
               ("How much do I need to save each month to have \u20b92 crore in 20 years?", "What is the real return after inflation?"),
               drawn=_chart("What is left of the money, by years after they stop work", [f"Year {n}" for n in _years(last)], [("Left", _spent(total(), then * 12, f, r, last))]))


def _study() -> Sum:
    c, y, f, r = 4000000.0, 15, 8.0, 10.0
    then = lambda yy=y, ff=f, cc=c: fv(cc, yy, ff)          # noqa: E731
    need = lambda yy=y, ff=f, rr=r, cc=c: then(yy, ff, cc) / sip(1, yy, rr)          # noqa: E731
    return Sum("In a made-up example, a course abroad that costs {c} today costs about {then} in {y} years if its price rises {f} a year. Saving for it takes about {m} a month at an assumed {r}.",
               [("c", "Cost today, in rupees", c, "money"), ("y", "Years until it starts", y, "count"), ("f", "Rise in its rupee cost a year, assumed", f, "pctn"), ("r", "Return a year, assumed", r, "pctn")],
               [("then", "Cost when it starts", then(), "money"), ("m", "Each month until then", need(), "money"), ("paid", "Paid in altogether, worked out before the month's amount is rounded", need() * y * 12, "money")],
               "Today's cost, raised every year. Then that amount, divided by what one rupee a month would grow to in the same time.",
               [("The cost rises two points faster", need(ff=f + 2)), ("The return is two points lower", need(rr=r - 2)), ("Five fewer years to save", need(yy=y - 5)), ("A tenth off the cost", need(cc=c * 0.9))], ("Each month", "money"),
               [("Two things raise the cost in rupees.", "Colleges raise their fees, and a weaker rupee makes the same fee dearer."), ("The return is assumed, not expected.", "Money needed on a fixed date has less time to recover from a fall."), ("Put your own figures in.", "The calculator opens with this example's monthly amount.")],
               ("How much will rupee depreciation add to my US education costs?", "What is a SIP?"), _sip_link(need(), y, r), result_id="m",
               drawn=_chart("The cost, and the money saved for it, at the end of each year", [f"Year {n}" for n in _years(y, 1)], [("Cost of the course", [then(n) for n in _years(y, 1)]), ("Saved", [sip(need(), n, r) for n in _years(y, 1)])]))


def _no_cost() -> Sum:
    price, off, fee, n = 30000.0, 1500.0, 236.0, 6
    each = price / n
    rate = lambda o, k=n, e=fee: solve(lambda i: sum(price / k / (1 + i) ** t for t in range(1, k + 1)) - (price - o - e), 0.0, 1.0) * 1200          # noqa: E731
    return Sum("A \u201cno-cost\u201d EMI has a cost when paying at once would have been cheaper. In a made-up example, a phone at {p} in {n} instalments works out to about {v} a year.",
               [("p", "Price, paid in instalments", price, "money"), ("off", "Discount lost by not paying at once", off, "money"), ("fee", "Processing fee, tax included", fee, "money"), ("n", "Monthly instalments", n, "count")],
               [("each", "Each instalment", each, "money"), ("got", "What is really borrowed: the price less the discount and the fee", price - off - fee, "money"), ("cost", "Cost of borrowing: discount and fee", off + fee, "money"), ("v", "True rate a year", rate(off), "pct")],
               "The monthly rate at which the instalments, brought back to today, add up to what is really borrowed. The year's rate is twelve times that.",
               [("No discount lost, fee only", rate(0.0)), ("Twice the discount lost", rate(off * 2)), ("The same costs over twelve months", rate(off, 12))], ("True rate a year", "pct"),
               [("Look for the price for paying at once.", "If it is lower, the difference is interest under another name."), ("The same cost over fewer months is a higher rate.", "The money is borrowed for less time."), ("Tax can add a little.", "Tax may be charged on the interest part of a card's instalments, which this example leaves out.")],
               ("What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?", "What is a credit score?"),
               drawn=_chart("What is really borrowed, and what is paid back", ["Really borrowed", "Paid back in instalments", "Cost of borrowing"], [("Amount", [price - off - fee, price, off + fee])], form="bar"))


def _fund_cost() -> Sum:
    p, y, g, hi, lo = 100000.0, 20, 10.0, 1.5, 0.5
    end = lambda e, yy=y, gg=g: p * ((1 + gg / 100) * (1 - e / 100)) ** yy          # noqa: E731
    return Sum("The expense ratio comes off the fund's value every year. In a made-up example, {p} left for {y} years ends {v} lower at a cost of {hi} a year than at {lo}.",
               [("p", "Amount put in", p, "money"), ("y", "Years", y, "count"), ("g", "Return a year before costs, assumed", g, "pctn"), ("hi", "Higher expense ratio", hi, "pctn"), ("lo", "Lower expense ratio", lo, "pctn")],
               [("eh", "Value at the higher cost", end(hi), "money"), ("el", "Value at the lower cost", end(lo), "money"), ("v", "Difference", end(lo) - end(hi), "money")], "The amount grows at the return, less the expense ratio, every year. The difference is between the two values at the end.",
               [("Ten years, not twenty", end(lo, 10) - end(hi, 10)), ("Thirty years", end(lo, 30) - end(hi, 30)), ("A gap of half a point, not one", end(lo) - end(1.0))], ("Difference at the end", "money"),
               [("A small yearly cost adds up.", "It is taken from the whole value each year, not only from the gain."), ("The return shown for a fund is after this cost.", "It is already taken out of the fund's daily price (NAV)."), ("Regular and direct plans of one fund differ here.", "The regular plan's ratio includes the seller's commission.")],
               ("What is the difference between regular and direct plans?", "What is an expense ratio?"), note="A fund's own expense ratio is on its page and its factsheet.",
               drawn=_chart("The same money at the two costs, year by year", [f"Year {n}" for n in _years(y)], [("At the lower cost", [end(lo, n) for n in _years(y)]), ("At the higher cost", [end(hi, n) for n in _years(y)])]))


def _cover() -> Sum:
    inc, years, loan, goals, have = 900000.0, 15, 3000000.0, 2000000.0, 1500000.0
    v = lambda a=inc, n=years, ln=loan, h=have: a * n + ln + goals - h          # noqa: E731
    return Sum("Term cover is worked out from what a family would have to pay without your income. In a made-up example it comes to about {v}.", [("inc", "Family spending a year", inc, "money"), ("y", "Years it is needed", years, "count"), ("loan", "Loans still to repay", loan, "money"), ("goals", "Other goals, such as education", goals, "money"), ("have", "Savings and cover already held", have, "money")],
               [("spend", "Spending over those years", inc * years, "money"), ("need", "All that must be paid", inc * years + loan + goals, "money"), ("v", "Cover: that, less what is already held", v(), "money")], "Yearly spending times the years, plus loans and goals, less what is already saved.",
               [("Five more years of spending", v(n=years + 5)), ("A tenth more spending a year", v(a=inc * 1.1)), ("The loan already repaid", v(ln=0.0))], ("Cover", "money"),
               [("This is one simple way.", "It takes prices and the money's own growth as cancelling out, so it is a rough figure."), ("The need changes with time.", "It falls as loans are repaid and children grow up, and rises with a new loan."), ("Term cover pays only on death in the term.", "It has no value at the end, which is why it costs less than plans that also save.")], ("What is term insurance?", "What is a claim settlement ratio?"),
               drawn=_chart("What the cover is made of", ["Spending over those years", "Loans still to repay", "Other goals", "Already held", "Cover"], [("Amount", [inc * years, loan, goals, -have, v()])], form="bar", note="What is already held comes off, so it stands below zero."))


def _dilution() -> Sum:
    s, a, b = 20.0, 20.0, 15.0
    left = lambda *r: 100 * math.prod(1 - x / 100 for x in r)          # noqa: E731
    return Sum("Each round leaves you with your old share of what the new investors don't take. In a made-up example, a founder with all of a company owns {v} after three rounds.", [("s", "Sold in the seed round", s, "pctn"), ("a", "Sold in Series A", a, "pctn"), ("b", "Sold in Series B", b, "pctn")],
               [("one", "Left after the seed round", left(s), "pct"), ("two", "Left after Series A", left(s, a), "pct"), ("v", "Left after Series B", left(s, a, b), "pct"), ("all", "The three sales simply added up", s + a + b, "pct")], "What is left after one round, times what is left after the next, and so on.",
               [("Shares also set aside for staff, a tenth", left(s, a, b, 10)), ("No Series B", left(s, a)), ("A tenth sold in the seed round, not a fifth", left(10, a, b))], ("Still owned", "pct"),
               [("A smaller share can be worth more.", "What counts in rupees is the share times what the company is valued at."), ("Two founders split what is left.", "This example gives all of it to one person."), ("Terms can matter as much as the share.", "Some investors are paid back first when a company is sold.")], ("What is private equity, and how is it different from venture capital?", "What is dilution?"),
               drawn=_chart("The founder's share after each round", ["At the start", "After the seed round", "After Series A", "After Series B"], [("Founder's share", [100.0, left(s), left(s, a), left(s, a, b)])], "pct", "bar"))


def _position() -> Sum:
    c, x, e, s = 100000.0, 1.0, 200.0, 190.0
    qty = lambda xx=x, ss=s: c * xx / 100 / (e - ss)          # noqa: E731
    return Sum("Traders work backwards to the number of shares to buy: first the loss they could bear on one trade, then how many shares that allows. In a made-up example it comes to {v} shares.",
               [("c", "Capital", c, "money"), ("x", "Share of it that may be lost, chosen by the trader", x, "pctn"), ("e", "Buying price", e, "inr"), ("s", "Price at which the trade is closed (stop)", s, "inr")],
               [("loss", "Most to lose on the trade", c * x / 100, "money"), ("per", "Loss on each share at the stop", e - s, "inr"), ("v", "Shares: the first over the second", qty(), "count"), ("cost", "Cost of those shares", qty() * e, "money")], "The rupees that may be lost, divided by the loss on each share.",
               [("Twice the share of capital", qty(xx=2 * x)), ("A stop half as far away", qty(ss=195.0)), ("A stop twice as far away", qty(ss=180.0))], ("Shares", "count"),
               [("The share of capital is a choice, not a rule.", "FinLit doesn't give a figure for you: it depends on what you could bear to lose."), ("A stop isn't a promise.", "A price can open below it, and the loss is then larger than planned."), ("Costs come on top.", "Brokerage and taxes are paid whether the trade wins or loses.")], ("What is a stop-loss?", "What is maximum drawdown?"))


def _spread(k1: float = 24000.0, p1: float = 300.0, k2: float = 24500.0, p2: float = 120.0, given: bool = False) -> Sum:
    """The bull call spread's sum: on made-up strikes and premiums, or on the asker's own (`given`: the coordinator, 30 Dec 2026, from C2)."""
    pay = lambda x: max(x - k1, 0) - max(x - k2, 0) - (p1 - p2)          # noqa: E731
    step = max(1.0, float(round((k2 - k1) / 5)))
    xs = [k1 - 4 * step + i * step for i in range(14)]
    said = "With the strikes and premiums in your question" if given else "In a made-up example"
    return Sum(f"In a bull call spread the most you can lose and the most you can gain are both fixed at the start. {said} they are {{lose}} and {{gain}} for each unit.", [("k1", "Call bought at a strike of", k1, "inr0"), ("p1", "Premium paid for it", p1, "inr0"), ("k2", "Call sold at a strike of", k2, "inr0"), ("p2", "Premium received for it", p2, "inr0")],
               [("lose", "Most to lose: premium paid less premium received", p1 - p2, "inr0"), ("gain", "Most to gain: gap between the strikes less that", k2 - k1 - (p1 - p2), "inr0"), ("be", "Breaks even at: lower strike plus the cost", k1 + p1 - p2, "inr0")], "What the bought call pays, less what the sold call costs, less the net premium.",
               [(f"The index ends at {w}", pay(x)) for w, x in (("the lower strike or below", k1), ("the middle of the two strikes", (k1 + k2) / 2), ("the higher strike or above", k2))], ("Profit for each unit", "inr0"),
               [("Selling the higher call pays part of the cost.", "In return, any rise above that strike brings nothing more."), ("An order is for a whole lot.", "Multiply by the lot size to get the rupees on one trade."), ("Costs are left out.", "Brokerage, taxes and exchange charges lower every figure here.")], ("What is a call option?", "What is implied volatility?"), note="Both calls have the same expiry, and this is the position on that day.", result_id="gain", listed="What it pays on the last day",
               drawn=_chart("Below the lower strike the loss stops growing, and above the higher one the gain does", [D.show(x, "count") for x in xs], [("Profit or loss", [pay(x) for x in xs])], "inr0"))


_NUM = r"(\d{1,3}(?:,\d{2,3}){1,3}|\d{2,6})(?:\.\d{1,2})?"
_BOUGHT = re.compile(r"\b" + _NUM + r" (?:strike )?call (?:option )?(?:is |was )?(?:bought|purchased|long)(?: at| for| @)?(?: a premium of| premium)?(?: rs\.?| \u20b9| inr)? ?" + _NUM
                     + r"|\b(?:buy|bought|buying|long)(?: a| one| the)? " + _NUM + r" (?:strike )?call(?: option)?(?: at| for| @)(?: a premium of)?(?: rs\.?| \u20b9| inr)? ?" + _NUM, re.I)
_SOLD = re.compile(r"\b" + _NUM + r" (?:strike )?call (?:option )?(?:is |was )?(?:sold|written|short)(?: at| for| @)?(?: a premium of| premium)?(?: rs\.?| \u20b9| inr)? ?" + _NUM
                   + r"|\b(?:sell|sold|selling|write|short)(?: a| one| the)? " + _NUM + r" (?:strike )?call(?: option)?(?: at| for| @)(?: a premium of)?(?: rs\.?| \u20b9| inr)? ?" + _NUM, re.I)


def spread_given(question: str) -> Optional[Tuple[float, float, float, float]]:
    """(lower strike, its premium, higher strike, its premium) the question gives for a bull call spread ("a 24000 call bought at 300 and a
    24500 call sold at 100"), or None when it does not give all four or they are no bull call spread (the higher strike sold, its premium the
    smaller). Each pattern is bounded."""
    q = " ".join(str(question or "").split())[:400]
    b, s = _BOUGHT.search(q), _SOLD.search(q)
    if not b or not s:
        return None
    num = lambda m: [float(x.replace(",", "")) for x in m.groups() if x is not None]          # noqa: E731
    (k1, p1), (k2, p2) = num(b)[:2], num(s)[:2]
    return (k1, p1, k2, p2) if k2 > k1 and p1 > p2 >= 0 else None


def _rupee() -> Sum:
    d, r, w, y = 40000.0, 90.0, 3.0, 2
    cost = lambda ww=w, yy=y: d * fv(r, yy, ww)          # noqa: E731
    return Sum("The extra cost is the dollars you will pay times the rise in the rupee price of a dollar. In a made-up example it adds {v} to a cost of {now}.", [("d", "Cost in dollars", d, "count"), ("r", "Rupees for a dollar today, made up", r, "inr"), ("w", "Rise in that price a year, assumed", w, "pctn"), ("y", "Years until it is paid", y, "count")],
               [("now", "Cost at today's rate", d * r, "money"), ("rate", "Rupees for a dollar when it is paid", fv(r, y, w), "inr"), ("then", "Cost then", cost(), "money"), ("v", "Added by the weaker rupee", cost() - d * r, "money")], "The cost in dollars, times the rupees a dollar will cost, less the same at today's rate.",
               [("The dollar rises two points a year more", cost(ww=w + 2) - d * r), ("Two more years until it is paid", cost(yy=y + 2) - d * r), ("The rupee doesn't move", 0.0)], ("Added cost", "money"),
               [("The rate is assumed, not expected.", "The rupee has had years when it rose as well as years when it fell."), ("Fees rise too.", "A college's own rise in dollars comes on top of this."), ("Banks charge for the exchange.", "The rate you pay is above the published one, and tax may be collected on money sent abroad.")], ("What is the dollar-rupee rate today?", "How should I plan for my child's education abroad in 15 years?"))


def _implied() -> Sum:
    s, c, p = 1500.0, 34.0, 32.0
    move = lambda t, ss=s: t / ss * 100          # noqa: E731
    return Sum("Traders read the move that options expect from the price of a call and a put together, at the strike nearest the share price. In a made-up example that points to a move of about {v}, up or down.", [("s", "Share price", s, "inr"), ("c", "Price of the call", c, "inr"), ("p", "Price of the put", p, "inr")],
               [("t", "The two together (a straddle)", c + p, "inr"), ("v", "Move priced in: that over the share price", move(c + p), "pct")], "The price of the call plus the price of the put, divided by the share price.",
               [("Both options a half dearer", move((c + p) * 1.5)), ("Both options a half cheaper", move((c + p) * 0.5))], ("Move priced in", "pct"),
               [("It has a size and no direction.", "It says how much is being paid for a move, not which way it will go."), ("It covers every day until the options expire.", "Results day is only one of them, so an expiry close to it tells more."), ("Option prices often fall after results.", "The unknown is gone, so the options can lose value even when the share moves.")], ("What is implied volatility?", "What is a call option?"),
               note="FinLit doesn't hold this figure for a company here.",
               drawn=_chart("The share price today, and after a move of that size either way", ["After a fall", "Today", "After a rise"], [("Share price", [s - c - p, s, s + c + p])], "inr", "bar"))


def flows_rate(flows: List[Tuple[float, float]]) -> float:
    """XIRR for dated amounts: (years from the first, rupees; money put in is below zero)."""
    return -solve(lambda i: -sum(a / (1 - i) ** t for t, a in flows), -10.0, 0.99) * 100


def _xirr() -> Sum:
    a, b, v = 100000.0, 100000.0, 230000.0
    rate = lambda end=v, second=1.0: flows_rate([(0, -a), (second, -b), (2, end)])          # noqa: E731
    return Sum("XIRR is the one yearly rate that fits every date on which money went in or came out. In a made-up example it is about {v}; put your own dates in FinLit's calculator.",
               [("a", "Put in on the first day", a, "money"), ("b", "Put in a year later", b, "money"), ("e", "Worth after two years", v, "money")],
               [("in", "Put in altogether", a + b, "money"), ("plain", "Plain gain on that, time left out", (v / (a + b) - 1) * 100, "pct"), ("v", "XIRR a year", rate(), "pct")],
               "The yearly rate at which everything put in, grown from its own date, adds up to what the holding is worth now. It is found by trying rates until they do.",
               [("Worth a tenth more", rate(v * 1.1)), ("Worth a tenth less", rate(v * 0.9)), ("The second amount put in half a year later", rate(second=1.5))], ("XIRR a year", "pct"),
               [("Money that went in late had less time.", "XIRR allows for that; a plain gain doesn't."), ("Put in every amount and date.", "Include money taken out and dividends paid to you, then today's value as the last line."), ("Under a year, read it with care.", "XIRR stretches a short gain to a full year, which can look very large.")],
               ("What is CAGR?", "What is the Sharpe, Sortino and maximum drawdown of my portfolio?"), "/xirr-calculator?m=flows", source="FinLit XIRR calculator")


def _risk() -> Sum:
    g, f, w, d, hi, lo = 14.0, 6.0, 16.0, 10.0, 125.0, 100.0
    sharpe = lambda gg=g, ww=w: (gg - f) / ww          # noqa: E731
    return Sum("Each measure needs your portfolio's value month by month. In a made-up example the Sharpe ratio is {v}, the Sortino ratio {so} and the maximum drawdown {dd}.",
               [("g", "Return a year", g, "pctn"), ("f", "Return with no risk, a year", f, "pctn"), ("w", "Volatility: how widely returns swing", w, "pctn"), ("d", "Swing of the falls alone", d, "pctn"), ("hi", "Highest value reached", hi, "inr0"), ("lo", "Lowest value after it", lo, "inr0")],
               [("ex", "Return above the no-risk rate", g - f, "ppn"), ("v", "Sharpe ratio: that over volatility", sharpe(), "num"), ("so", "Sortino ratio: that over the swing of the falls", (g - f) / d, "num"), ("dd", "Maximum drawdown: fall from the high to the low", (1 - lo / hi) * 100, "pct")],
               "The first two divide the return above a no-risk rate by a measure of risk. The third is the largest fall from a high before a new high was reached.",
               [("Volatility a quarter higher", sharpe(ww=w * 1.25)), ("Return two points lower", sharpe(gg=g - 2)), ("Return two points higher", sharpe(gg=g + 2))], ("Sharpe ratio", "num"),
               [("A higher Sharpe or Sortino means more return for the risk taken.", "They are read against another portfolio over the same months, not alone."), ("Sortino counts only the falls.", "Sharpe treats a sharp rise as risk too."), ("Few months say little.", "All three can change a lot when a bad month is added.")],
               ("What is a good Sharpe ratio?", "How would my portfolio have done in 2008 and 2020?"), "/sharpe-ratio-calculator", source="FinLit Sharpe ratio calculator")


def _crash() -> Sum:
    a, b, fa, fb = 60.0, 40.0, 50.0, 5.0
    v = lambda x=a, m=fa: x * m / 100 - (100 - x) * fb / 100          # noqa: E731
    return Sum("A portfolio's fall in a crisis is worked out holding by holding: each one's share of the portfolio times what it did in those months. In a made-up example the portfolio falls {v}.",
               [("a", "Share of the portfolio in shares", a, "pctn"), ("b", "Share in deposits", b, "pctn"), ("fa", "Fall in the shares, made up", fa, "pctn"), ("fb", "Rise in the deposits, made up", fb, "pctn")],
               [("one", "Taken off by the shares", a * fa / 100, "ppn"), ("two", "Added by the deposits", b * fb / 100, "ppn"), ("v", "Fall in the portfolio", v(), "pct"), ("up", "Rise then needed to get back", v() / (100 - v()) * 100, "pct")],
               "Each holding's share times its own rise or fall, all added up.",
               [("Ten points more in shares", v(a + 10)), ("Ten points less in shares", v(a - 10)), ("The shares fall a fifth less", v(m=fa * 0.8))], ("Fall in the portfolio", "pct"),
               [("Many of today's companies were not listed in 2008.", "They have no record of that fall, so a stand-in such as an index has to be used."), ("The next fall won't copy the last.", "The two falls had different causes and hit different kinds of company."), ("FinLit's Stress Lab asks another question.", "It shows what a fall in sales or margins would do to one company's profit.")],
               ("What is maximum drawdown?", "What is the Sharpe, Sortino and maximum drawdown of my portfolio?"), "/research/stress-lab", source="FinLit Stress Lab, one company at a time")


def _prepay() -> Sum:
    p, y, r, g = 100000.0, 10, 8.5, 10.0
    kept = round(p * (1 + r / 1200) ** (y * 12))
    even = ((1 + r / 1200) ** 12 - 1) * 100                # the loan's rate, charged month by month, over a whole year
    gap = lambda gg=g: round(fv(p, y, gg)) - kept          # noqa: E731 (from the amounts as shown, so the reader's own sum agrees)
    return Sum("Prepaying and investing come out equal if the investment earns about {be} a year after tax, in a made-up example with a loan at {r}. Prepaying gives a known saving. Investing gives a return nobody knows.",
               [("p", "Spare money today", p, "money"), ("y", "Years left on the loan", y, "count"), ("r", "Loan's interest rate a year", r, "pctn"), ("g", "Return a year if invested, assumed", g, "pctn")],
               [("be", "The loan's rate over a whole year, as it is charged each month: the return at which both are equal", round(even, 1), "pct"), ("kept", "Worth of prepaying: loan and interest no longer owed", kept, "money"),
                ("inv", "Worth of investing at the assumed return", round(fv(p, y, g)), "money"), ("v", "Investing less prepaying, at that return", gap(), "money")],
               "The spare money grown at the loan's rate, month by month, against the same money grown at the assumed return.",
               [(f"The investment earns {{at{n}}} a year", gap(n)) for n in (6, 8, 10, 12)], ("Investing less prepaying", "money"),
               [("Prepaying has no market risk.", "The interest saved is certain while the rate stays the same."), ("Investing keeps the money within reach.", "Money paid into a loan can't usually be taken back out."), ("Tax changes both sides.", "Some home loan interest lowers tax under the old rules, and gains on investments are taxed. Neither is counted here.")],
               ("What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?", "What is the real return after inflation?"), result_id="be", listed="How far ahead investing ends at each return (a minus: prepaying ends ahead)", listed_detail=True, more=tuple((f"at{n}", n, "pctn") for n in (6, 8, 10, 12)),
               drawn=_chart("Investing ends ahead only if it earns more than about {be} a year", [f"{n}%" for n in range(5, 13)], [("Investing less prepaying", [gap(n) for n in range(5, 13)])], form="bar"))


def dcf_value(cash: float, growth: float, rate: float, last: float, years: int = 10) -> float:
    """Cash per share grown for so many years, then for ever at `last`, all brought back to today."""
    now = sum(cash * ((1 + growth / 100) / (1 + rate / 100)) ** t for t in range(1, years + 1))
    return now + cash * (1 + growth / 100) ** years * (1 + last / 100) / ((rate - last) / 100) / (1 + rate / 100) ** years


def _reverse() -> Sum:
    price, cash, r, last = 1000.0, 30.0, 12.0, 5.0
    g = lambda p=price, rr=r, ll=last: -solve(lambda x: dcf_value(cash, -x, rr, ll) - p, -60.0, 50.0)          # noqa: E731
    return Sum("A reverse DCF starts from the price and finds the growth that would justify it. In a made-up example, a share at {p} needs cash flow to grow about {v} a year for {n} years.",
               [("p", "Share price", price, "inr0"), ("cash", "Free cash flow a share, last year", cash, "inr0"), ("r", "Return wanted a year", r, "pctn"), ("n", "Years of that growth", 10, "count"), ("last", "Growth a year after that", last, "pctn")],
               [("mult", "Price over cash flow", price / cash, "x"), ("flat", "Worth of a share if cash flow grew only at the later rate", dcf_value(cash, last, r, last), "inr0"), ("v", "Growth a year in the price", g(), "pct")],
               "The yearly growth at which all the cash flow still to come, brought back to today at the return wanted, adds up to the price.",
               [("Return wanted one point higher", g(rr=r + 1)), ("Later growth one point lower", g(ll=last - 1)), ("Price a fifth lower", g(p=price * 0.8))], ("Growth in the price", "pct"),
               [("It says what the price assumes, not what will happen.", "Set it beside how fast the company has really grown."), ("The return wanted is a choice.", "A small change in it moves the answer a lot."), ("It fits steady cash makers best.", "For banks, and for companies whose cash flow is below zero, the sum doesn't work.")],
               ("What is a DCF?", "What is free cash flow?"), "/dcf-calculator", source="FinLit DCF and reverse valuation calculator")


def _dcf() -> Sum:
    cash, g, r, last, n = 30.0, 12.0, 12.0, 5.0, 10
    v = lambda gg=g, rr=r, ll=last: round(dcf_value(cash, gg, rr, ll, n))          # noqa: E731
    after = cash * (1 + g / 100) ** n * (1 + last / 100) / ((r - last) / 100) / (1 + r / 100) ** n
    return Sum("A DCF adds up the cash a business may still make, each year's cut back to today's worth. In a made-up example, free cash flow of {cash} a share, growing {g} a year for {n} years, comes to about {v}.",
               [("cash", "Free cash flow a share, last year", cash, "inr0"), ("g", "Growth a year, assumed", g, "pctn"), ("n", "Years of that growth", n, "count"), ("last", "Growth a year after that, assumed", last, "pctn"), ("r", "Return wanted a year", r, "pctn")],
               [("near", "Worth today of those years' cash", v() - round(after), "inr0"), ("after", "Worth today of all the cash after them", round(after), "inr0"), ("v", "Worth of a share on these assumptions", v(), "inr0"), ("part", "Share of it that lies after those years", after / v() * 100, "pct")],
               "Each year's cash is divided by the return wanted, once for every year of waiting. The cash after the last year is counted as one sum that grows for ever at the later rate.",
               [("Growth two points lower", v(gg=g - 2)), ("Return wanted one point higher", v(rr=r + 1)), ("Later growth one point lower", v(ll=last - 1))], ("Worth of a share", "inr0"),
               [("Much of the answer lies far away.", "Here {part} of it comes after the first {n} years, which nobody can see."), ("The answer is only as good as its assumptions.", "A small change in the growth or in the return wanted moves it a lot."), ("Your own figures give your own answer.", "FinLit's calculator takes them, and also works backwards from a share's price.")],
               ("What growth is built into the current share price (a reverse DCF)?", "What is free cash flow?"), "/dcf-calculator", source="FinLit DCF and reverse valuation calculator")


def _parts() -> Sum:
    a, b, ma, mb, stake, owed, shares = 500.0, 200.0, 20.0, 10.0, 3000.0, 1000.0, 100.0          # rupees crore, times, crore of shares
    v = lambda x=ma, y=mb, s=stake: (a * x + b * y + s - owed) / shares          # noqa: E731
    return Sum("A sum of the parts values each business on its own, adds them up and takes off the debt. In a made-up example, two businesses and a stake in another company come to {total}, or {v} a share.",
               [("a", "First business: profit a year", a * 1e7, "money"), ("ma", "First business: times its profit, assumed", ma, "x"), ("b", "Second business: profit a year", b * 1e7, "money"), ("mb", "Second business: times its profit, assumed", mb, "x"),
                ("stake", "Stake in a listed company, at its market price", stake * 1e7, "money"), ("owed", "Debt less cash", owed * 1e7, "money"), ("shares", "Shares, in crore", shares, "count")],
               [("va", "First business", a * ma * 1e7, "money"), ("vb", "Second business", b * mb * 1e7, "money"), ("vs", "Plus the stake", stake * 1e7, "money"), ("vo", "Less debt, after cash", owed * 1e7, "money"), ("total", "All the parts, less the debt", v() * shares * 1e7, "money"), ("v", "Worth of a share on these assumptions", v(), "inr0")],
               "Each business's profit is multiplied by what companies like it sell for. The stake is added at its market price, the debt comes off, and the rest is divided by the number of shares.",
               [("First business at five times less", v(x=ma - 5)), ("Second business at five times more", v(y=mb + 5)), ("Stake counted a fifth lower", v(s=stake * 0.8))], ("Worth of a share", "inr0"),
               [("The multiple for each part is a choice.", "Two people can pick different companies to compare with and reach different answers."), ("Such companies often trade below the sum.", "The market may allow for costs shared by the parts, tax on a sale, or money moved between them."), ("Profit by part comes from the segment note.", "It leaves out some shared costs, so the parts can look better than the whole.")],
               ("What is enterprise value?", "What does P/E mean?"), "/tools")


# a company's value is asked by these two sums: FinLit shows the sum on made-up figures and says that they are not the company's
_VALUED = re.compile(r"\bdcf\b|\bsum[- ]of[- ](?:the[- ])?parts\b", re.I)


def valued(question: str) -> bool:
    """A DCF or a sum of the parts asked for by name: its example may stand beside a company's name, plainly marked as not its value."""
    got = worked(question) if _VALUED.search(question or "") else None
    return bool(got and got[0] in ("dcf", "parts"))


# The rates of the F&O Academy's charges calculator (frontend lib/fnoCosts.ts, which gives each one's source and date); a test holds the two together.
FUTURES = {"stt": 0.0005, "exchange": 183 / 1e7, "sebi": 10 / 1e7, "stamp": 0.00002, "gst": 0.18}


def _intraday() -> Sum:
    buy, sell, q, each = 1000.0, 1005.0, 500, 20.0

    def all_in(qty: float = q, order: float = each) -> Dict[str, float]:
        b, s = buy * qty, sell * qty
        out = {"brokerage": order * 2, "stt": round(s * FUTURES["stt"], 2), "exchange": round((b + s) * FUTURES["exchange"], 2), "sebi": round((b + s) * FUTURES["sebi"], 2), "stamp": round(b * FUTURES["stamp"], 2)}
        out["gst"] = round((out["brokerage"] + out["exchange"] + out["sebi"]) * FUTURES["gst"], 2)
        return {**out, "total": round(sum(out.values()), 2)}
    c = all_in()
    return Sum("On a made-up futures trade of {b}, bought and sold the same day, the charges come to {total}. STT is the largest part. Shares bought and sold in a day have other rates, which FinLit doesn't hold.",
               [("b", "Value bought", buy * q, "money"), ("s", "Value sold", sell * q, "money"), ("o", "Brokerage an order, made up", each, "inr"), ("gross", "Gain before charges", (sell - buy) * q, "inr")],
               [("k1", "Brokerage, two orders", c["brokerage"], "inr"), ("k2", "Securities Transaction Tax (STT), on the sale", c["stt"], "inr"), ("k3", "Exchange charges, both sides", c["exchange"], "inr"), ("k4", "SEBI fee, both sides", c["sebi"], "inr"),
                ("k5", "Stamp duty, on the purchase", c["stamp"], "inr"), ("k6", "GST on brokerage, exchange charges and SEBI fee", c["gst"], "inr"), ("total", "All charges", c["total"], "inr"), ("net", "Gain after charges", (sell - buy) * q - c["total"], "inr")],
               "Each charge is a rate on the value bought, the value sold or both. GST is then charged on three of them.",
               [("Twice the value traded", all_in(q * 2)["total"]), ("Brokerage twice as high", all_in(order=each * 2)["total"]), ("No brokerage", all_in(order=0)["total"])], ("All charges", "inr"),
               [("Charges are paid on a losing trade too.", "The price has to move by more than the charges before there is any gain."), ("Many small trades add up.", "Tax and exchange charges depend on the value traded, not on the gain."), ("Your contract note is the final word.", "Brokers can add fees of their own, and the rates change.")],
               ("What is STT?", "What is the difference between intraday and delivery trading?"), "/learn/fno-academy", "STT here is the rate from 1 April 2026.", "total", "FinLit F&O Academy, trading charges")


EXAMPLES: Tuple[Tuple[str, "re.Pattern[str]", Callable[[], Sum]], ...] = (
    ("retire", re.compile(r"\bhow much\b.*\bretire\b.*\b(?:expenses?|inflation|spend\w*)\b", re.I), _retire),
    ("study", re.compile(r"\b(?:plan|save|saving)\b.*\b(?:child\w*|son|daughter)\b.*\b(?:education|college|stud\w+)\b", re.I), _study),
    ("nocost", re.compile(r"\bno[- ]cost emi\b", re.I), _no_cost),
    ("fundcost", re.compile(r"\bexpense ratio\b.*\b(?:cost me|over \d+ years)\b", re.I), _fund_cost),
    ("cover", re.compile(r"\bhow much\b.*\b(?:term|life)\b.*\b(?:cover|insurance)\b", re.I), _cover),
    ("dilution", re.compile(r"\bhow much\b.*\bmy (?:company|startup|start-up)\b.*\b(?:own|left|keep)\b.*\b(?:seed|series|rounds?)\b", re.I), _dilution),
    ("position", re.compile(r"\bhow much\b.*\bcapital\b.*\brisk\b.*\btrade\b", re.I), _position),
    ("spread", re.compile(r"\b(?:payoff|pay-off)\b.*\bbull call spread\b|\bbull call spread\b.*\b(?:payoff|pay-off)\b", re.I), _spread),
    ("rupee", re.compile(r"\brupee\b.*\b(?:depreciat\w*|fall\w*|weak\w*)\b.*\b(?:education|travel|college|trip)\b.*\bcosts?\b", re.I), _rupee),
    ("xirr", re.compile(r"\bmy\b.*\bxirr\b", re.I), _xirr),
    ("risk", re.compile(r"\b(?:sharpe|sortino)\b.*\bmy portfolio\b|\bmy portfolio\W?s?\b.*\b(?:sharpe|sortino)\b", re.I), _risk),
    ("crash", re.compile(r"\bmy portfolio\b.*\b(?:2008|2020|crash)\b", re.I), _crash),
    ("prepay", re.compile(r"\bprepay\b.*\bloan\b.*\binvest\b", re.I), _prepay),
    ("reverse", re.compile(r"\breverse dcf\b", re.I), _reverse),
    ("dcf", re.compile(r"\b(?:build|make|do|run|show|give|work out|prepare|simple)\b.*\bdcf\b", re.I), _dcf),
    ("parts", re.compile(r"\bsum[- ]of[- ](?:the[- ])?parts (?:value|valuation) (?:of|for)\b", re.I), _parts),
    ("intraday", re.compile(r"\bbrokerage\b.*\bstt\b.*\b(?:charges|costs?)\b", re.I), _intraday),
    ("implied", re.compile(r"\boptions? market\b.*\bimpl(?:y|ying|ies)\b.*\bmove\b", re.I), _implied),
)


# ------------------------------------------------------------------------------------------------ the document
def worked(question: str) -> Optional[Tuple[str, Sum, bool]]:
    """(its kind, the sum, whether its figures are made up), or None when the question is no such sum."""
    q = " ".join((question or "").split())
    card = calc_card(q)
    if card and card["calc"]["shape"] in OWN:
        return card["calc"]["shape"], OWN[card["calc"]["shape"]](card["calc"]["inputs"]), False
    goal = _goal(q)
    if goal:
        return "goal", goal, False
    if dict((k, rx) for k, rx, _ in EXAMPLES)["spread"].search(q):
        given = spread_given(q)
        if given:
            return "spread", _spread(*given, given=True), False          # the asker's strikes and premiums, worked
        if re.search(r"\d{2,}", q):
            return None                              # figures given that the sum cannot read: never another example as if it were theirs
    if re.search(r"\d\s*(?:%|lakh|crore)|\u20b9\s?\d", q):          # figures of the member's own in a sum FinLit does not work from them: an example would pass them over
        return None
    return next(((k, make(), True) for k, rx, make in EXAMPLES if rx.search(q)), None)


def _cell(v: float, unit: str, src: str, period: str, about: bool = False) -> Dict[str, Any]:
    """`about`: an example's sum from a crore up is said in crore, for its last rupee tells nobody anything."""
    if unit == "money":
        cr = abs(v) / 1e7
        unit, v = ("inr_cr", v / 1e7) if cr >= 1 and (about or abs(round(cr, 1) - cr) < 1e-9) or cr >= 100 else ("inr0", v)
    return D.cell(round(v, 6), unit, period, src)


@D.finished
def document(question: str, company: str = "") -> Optional[Dict[str, Any]]:
    got = worked(question)
    if got is None:
        return None
    kind, s, made_up = got
    doc = F._Doc()
    src = doc.source("FinLit SIP calculator, opened with these figures" if s.link.startswith("/sip") else s.source, link=s.link)
    period = "a made-up example" if made_up else "the figures in the question"
    for cid, _, v, unit in [*s.given, *s.steps]:
        doc.put(cid, _cell(v, unit, src, period, made_up))
    for cid, v, unit in s.more:
        doc.put(cid, _cell(v, unit, src, period, made_up))
    cols = lambda a, b: [{"key": "name", "label": a, "type": "text", "priority": 1}, {"key": "v", "label": b, "type": "number", "priority": 1}]          # noqa: E731
    row = lambda name, cid: {"good": "none", "cells": {"name": {"text": name}, "v": {"cell": cid}}}          # noqa: E731
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": s.lead}]
    blocks.append({"kind": "scope", "text": (f"The figures are made up to show the sum. They are not {F.whose(company)}, and the result says nothing about its shares." if made_up and company else "The figures are made up to show the sum; your own will give another result." if made_up else "Worked out from the figures in your question." + (" It is a sum, not a forecast of what any investment will return." if any("assumed" in n for _, n, *_ in s.given) else "")) + (f" {s.note}" if s.note else "")})
    blocks.append({"kind": "table", "title": "What goes in", "columns": cols("Figure", "Value"), "rows": [{**row(n, c), **({"detail": True} if i >= F.SHORT_ROWS else {})} for i, (c, n, *_) in enumerate(s.given)]})
    blocks.append({"kind": "definition", "term": "How it is worked out", "text": s.formula, "source": src})
    if s.drawn:
        blocks.append({**s.drawn, "source": src})
    if len(s.steps) >= 2:
        # the smallest steps stand in the detailed answer only; the last two, the total and what is left, always stay
        small = sorted(s.steps[:-2], key=lambda x: abs(x[2]))[:max(0, len(s.steps) - F.SHORT_ROWS)]
        blocks.append({"kind": "table", "title": "Step by step", "columns": cols("Step", "Value"), "rows": [{**row(x[1], x[0]), **({"detail": True} if x in small else {})} for x in s.steps],
                       **({"note": f"The smallest are counted too: {' and '.join(x[1] for x in s.steps if x in small)}."} if small else {})})
    base = next(v for c, _, v, _ in s.steps if c == s.result_id)
    rows = []
    for n, (name, v) in enumerate(s.changes if s.listed else sorted(s.changes, key=lambda c: -abs(c[1] - base))):
        doc.put(f"if.{n}", _cell(v, s.result[1], src, period, made_up))
        rows.append(row(name, f"if.{n}"))
    if len(rows) >= 2:
        blocks.append({"kind": "table", "title": s.listed or "What changes it most, one change at a time, largest first", "columns": cols("If", s.result[0]), "rows": [{**r, "detail": True} for r in rows] if s.listed_detail else rows})
    blocks.append({"kind": "points", "title": "What to know", "items": [{"claim": c, "meaning": m} for c, m in s.points]})
    if kind in ("dcf", "parts"):
        blocks.append({"kind": "nothold", "text": f"FinLit doesn't give a value of its own for {company or 'any company'}. A sum like this rests on growth, returns or multiples that somebody has to choose."})
    blocks += [{"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": t} for t in s.follow]}]
    # the figures are the member's own words, so the document is theirs; an example holds nothing of theirs
    return {"v": D.VERSION, "type": "howto", "subject": {"kind": "concept", "id": "calculation", "name": "Calculation"}, "private": not made_up, "cells": doc.cells, "blocks": blocks}
