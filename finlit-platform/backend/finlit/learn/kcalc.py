"""Worked examples for the Knowledge Centre documents (family K, docs/finlit-ai/KNOWLEDGE-CENTRE.md, stage P2): every formula result a K document
quotes is computed here, never by hand. A document lists its examples in `calcs` ({id, fn, args, result, places}); the audit
(finlit/learn/knowledge.audit) runs fn(**args), rounds to `places` and fails the document when the stored result or the figure in the text differs.

Pure functions, standard library only. Money is in rupees, rates as decimals (0.12 = 12% a year), periods in months or years as named.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Callable, Dict, List, Sequence, Tuple


def lumpsum_fv(amount: float, annual_rate: float, years: float) -> float:
    """A single amount grown at a yearly compound rate: amount × (1 + r)^years."""
    return amount * (1 + annual_rate) ** years


def monthly_rate(annual_rate: float) -> float:
    """The monthly rate equivalent to a yearly compound rate: (1 + r)^(1/12) − 1 (so 12 months at it give exactly r)."""
    return (1 + annual_rate) ** (1 / 12) - 1


def period_rate(annual_rate: float, compounding: str = "effective") -> float:
    """The monthly rate a SIP example uses. "effective": the rate that compounds to exactly annual_rate over 12 months; "monthly": annual ÷ 12
    (the formula sheet's convention and the FinLit SIP calculator's default, /tools/sip-calculator). A document names the one it uses."""
    if compounding == "monthly":
        return annual_rate / 12
    if compounding == "effective":
        return monthly_rate(annual_rate)
    raise ValueError(f"compounding is 'effective' or 'monthly', not {compounding!r}")


def sip_fv(monthly: float, annual_rate: float, months: int, at_start: bool = True, compounding: str = "effective") -> float:
    """The value after `months` of equal monthly instalments, each compounding at period_rate(annual_rate, compounding). at_start: each
    instalment is invested at the start of its month (one month's growth on the last instalment); False: at the end (the calculator's
    default)."""
    i = period_rate(annual_rate, compounding)
    if i == 0:
        return monthly * months
    fv = monthly * (((1 + i) ** months - 1) / i)
    return fv * (1 + i) if at_start else fv


def step_up_sip_fv(monthly: float, annual_rate: float, years: int, step_up: float, at_start: bool = True,
                   compounding: str = "effective") -> float:
    """A SIP whose instalment rises by `step_up` (0.10 = 10%) once a year: year k's twelve instalments are monthly × (1 + step_up)^k, each
    compounded to the end of the last month at period_rate(annual_rate, compounding)."""
    i = period_rate(annual_rate, compounding)
    total = 0.0
    n = years * 12
    for m in range(n):
        inst = monthly * (1 + step_up) ** (m // 12)
        grow = n - m if at_start else n - m - 1
        total += inst * (1 + i) ** grow
    return total


def invested(monthly: float, years: int, step_up: float = 0.0) -> float:
    """The rupees put in by a SIP (stepped up once a year when step_up > 0)."""
    return sum(monthly * (1 + step_up) ** k * 12 for k in range(years))


def cagr(start: float, end: float, years: float) -> float:
    """The yearly compound rate from start to end over `years`: (end / start)^(1/years) − 1."""
    return (end / start) ** (1 / years) - 1


def absolute_return(start: float, end: float) -> float:
    return end / start - 1


def xirr(flows: Sequence[Tuple[str, float]], lo: float = -0.99, hi: float = 10.0) -> float:
    """The yearly rate r at which Σ CFᵢ ÷ (1 + r)^(daysᵢ ÷ 365) = 0, by bisection (flows: [(ISO date, amount)], money in negative). Raises
    ValueError when the flows do not change sign."""
    pts = [(date.fromisoformat(d), float(a)) for d, a in flows]
    if not (any(a < 0 for _, a in pts) and any(a > 0 for _, a in pts)):
        raise ValueError("XIRR needs money in and money out")
    t0 = min(d for d, _ in pts)

    def npv(r: float) -> float:
        return sum(a / (1 + r) ** ((d - t0).days / 365) for d, a in pts)
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        raise ValueError("no rate in range")
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-9:
            return mid
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def sip_xirr(monthly: float, months: int, final_value: float, start: str) -> float:
    """XIRR of a monthly SIP started on `start` (ISO date, same day each month) and valued at final_value one month after the last instalment."""
    d0 = date.fromisoformat(start)

    def add(k: int) -> date:
        y, m = divmod(d0.month - 1 + k, 12)
        return date(d0.year + y, m + 1, min(d0.day, 28))
    flows = [(add(k).isoformat(), -monthly) for k in range(months)] + [(add(months).isoformat(), final_value)]
    return xirr(flows)


def units_bought(amount: float, nav: float, stamp_duty: float = 0.0) -> float:
    """Units allotted for an amount at a NAV, after stamp duty (0.00005 = 0.005%) is taken from the amount."""
    return amount * (1 - stamp_duty) / nav


def rupee_cost_average(amount_each: float, navs: Sequence[float]) -> Dict[str, float]:
    """Equal amounts invested at each NAV: the units, the average cost per unit (harmonic mean of the NAVs) and the plain average NAV."""
    units = sum(amount_each / n for n in navs)
    return {"units": units, "avg_cost": amount_each * len(navs) / units, "avg_nav": sum(navs) / len(navs)}


def expense_drag(amount: float, annual_rate: float, years: float, ter_a: float, ter_b: float) -> Dict[str, float]:
    """The same gross return under two expense ratios (taken off the yearly return): the two end values and their gap."""
    a = amount * (1 + annual_rate - ter_a) ** years
    b = amount * (1 + annual_rate - ter_b) ** years
    return {"value_a": a, "value_b": b, "gap": a - b}


def nav(assets: float, liabilities: float, units: float) -> float:
    """Net asset value per unit: (assets − liabilities) ÷ units outstanding."""
    return (assets - liabilities) / units


def real_return(nominal: float, inflation: float) -> float:
    """The inflation-adjusted yearly return: (1 + nominal) ÷ (1 + inflation) − 1."""
    return (1 + nominal) / (1 + inflation) - 1


def listing_gain(issue_price: float, listing_price: float) -> float:
    return listing_price / issue_price - 1


def subscription_times(bid_shares: float, offered_shares: float) -> float:
    return bid_shares / offered_shares


def lots_for(amount: float, price: float, lot: int) -> int:
    """Whole lots an amount buys at a price (an IPO bid is in lots)."""
    return int(amount // (price * lot))


def allotment_chance(applications: float, lots_available: float) -> float:
    """The chance of one lot when lots are drawn by lottery among valid applications (each applicant gets at most one lot)."""
    return min(1.0, lots_available / applications)


def dilution(pre_shares: float, new_shares: float) -> float:
    """The share of the company the existing holders give up when new shares are issued: new ÷ (pre + new)."""
    return new_shares / (pre_shares + new_shares)


def market_cap(shares: float, price: float) -> float:
    return shares * price


def pe(price: float, eps: float) -> float:
    return price / eps


def ratio(part: float, whole: float) -> float:
    """part ÷ whole: a share (an offer for sale's part of an issue, 0.5464 = 54.64%) or a plain ratio. A document uses this, not pe(), for a
    share, so the example reads as what it is."""
    return part / whole


def after_charge(amount: float, charge: float) -> float:
    """What is left of `amount` after a charge of `charge` (0.01 = 1%): an exit load on a redemption, a fee taken from a sum."""
    return amount * (1 - charge)


def charge_at(amount: float, rate: float) -> float:
    """A rate applied to an amount (0.125 = 12.5%): a tax on a gain, TDS on a dividend, a transaction tax on a turnover. A document uses
    this, not market_cap(), for a tax or a levy, so the example reads as what it is."""
    return amount * rate


def less(amount: float, minus: float) -> float:
    """`amount` less `minus`: a gain after a loss set off against it, a price less its cost. Used instead of nav(units=1) for a difference."""
    return amount - minus


FUNCS: Dict[str, Callable[..., object]] = {f.__name__: f for f in (
    lumpsum_fv, monthly_rate, sip_fv, step_up_sip_fv, invested, cagr, absolute_return, xirr, sip_xirr, units_bought, rupee_cost_average,
    expense_drag, nav, real_return, listing_gain, subscription_times, lots_for, allotment_chance, dilution, market_cap, pe, period_rate, ratio,
    after_charge, charge_at, less)}


def run(fn: str, args: Dict[str, object], key: str = "") -> float:
    """fn(**args), and `key` of its result when it returns a dict. Raises KeyError for a function not in FUNCS (only these run)."""
    out = FUNCS[fn](**args)
    if isinstance(out, dict):
        out = out[key]
    return float(out)


def shown(value: float, places: int, pct: bool = False) -> str:
    """How the text writes the result: rounded to `places`, as a percentage when pct (0.1234 -> '12.34' at 2 places)."""
    v = value * 100 if pct else value
    s = f"{v:,.{places}f}" if places >= 0 else f"{round(v, places):,.0f}"
    return s


def indian(value: float, places: int = 0) -> str:
    """Indian digit grouping (12,34,567): how the documents write rupee amounts."""
    neg = value < 0
    s = f"{abs(value):.{places}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts: List[str] = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


def finite(x: float) -> bool:
    return isinstance(x, float) and math.isfinite(x)
