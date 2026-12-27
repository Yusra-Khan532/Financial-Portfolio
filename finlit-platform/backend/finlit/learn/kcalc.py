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


def amount_for(units: float, per_unit: float) -> float:
    """A number of shares or units times a price or a per-share amount: sale proceeds (2 crore shares at ₹151), a discount over a number of
    shares, a price gap over a lot. A document uses this, not market_cap(), which is only a company's market value (KC-3, 24 Dec 2026)."""
    return units * per_unit


def slab_charge(amount: float, slabs: Sequence[Sequence[object]]) -> Dict[str, float]:
    """A charge by slabs: slabs [[size, rate], ..., [None, rate]] in order, each `size` the width of that slab (the last, None, takes the rest);
    the charge is Σ (the part of amount in each slab × its rate), and `rate` the blended rate, charge ÷ amount. For a cap by scheme size
    (MF Regulations, Reg 52(6) / 66(7) tables), graded tax slabs or graded loads; a document names the table it uses (KC-2, 24 Dec 2026)."""
    left, charge = float(amount), 0.0
    for size, rate in slabs:
        part = left if size is None else min(left, float(size))
        charge += part * float(rate)
        left -= part
        if left <= 0:
            break
    if left > 1e-9:
        raise ValueError("the slabs end before the amount does: give the last slab a size of None")
    return {"charge": charge, "rate": charge / amount if amount else 0.0}


def share_of(amount: float, share: float) -> float:
    """A part of an amount: share (a fraction, 0.35 for 35%) of amount, e.g. the part of an excess to be cut in a glide-path year. Not for a tax,
    levy or charge (charge_at) and not for units times a price (amount_for) (KC-1 review, 26 Dec 2026)."""
    return amount * share


def total(values: Sequence[float]) -> float:
    """The sum of a list: a scheme's options added up (units × NAV for each), the parts of a total (KC-2, 24 Dec 2026)."""
    return float(sum(values))


def less(amount: float, minus: float) -> float:
    """`amount` less `minus`: a gain after a loss set off against it, a price less its cost. Used instead of nav(units=1) for a difference."""
    return amount - minus


# --- withdrawals (SWP) and lots (KC-2's request, 24 Dec 2026) ------------------------------------------------------------------------------
def swp_path(withdrawal: float, navs: Sequence[float], units: float = 0.0, amount: float = 0.0, nav: float = 0.0,
             exit_load: float = 0.0) -> Dict[str, float]:
    """A fixed withdrawal at each NAV of a list, paid by redeeming units: the holding starts as `units`, or as amount ÷ nav. Each withdrawal
    redeems withdrawal ÷ (NAV × (1 − exit_load)) units, so the investor receives `withdrawal` after the load. When the units left cannot pay
    a full withdrawal, all of them are redeemed and that period is `exhausted_at` (1 = the first NAV; 0 = never exhausted). value_left is the
    units left at the last NAV used; withdrawn is the total received."""
    u = units if units else amount / nav
    withdrawn, exhausted, last = 0.0, 0, None
    for k, n in enumerate(navs, start=1):
        last = n
        net_per_unit = n * (1 - exit_load)
        need = withdrawal / net_per_unit
        if need >= u - 1e-12:
            withdrawn += u * net_per_unit
            u, exhausted = 0.0, k
            break
        u -= need
        withdrawn += withdrawal
    return {"units_left": u, "value_left": u * (last or 0.0), "withdrawn": withdrawn, "exhausted_at": float(exhausted)}


def fifo_gain(lots: Sequence[Sequence[float]], sell_units: float, sell_nav: float) -> Dict[str, float]:
    """The gain on selling `sell_units` at `sell_nav` from lots [[units, cost per unit], ...] taken first in, first out (the oldest lot is
    redeemed first): the proceeds, the cost of the units sold, the gain (proceeds − cost) and the units left. Raises ValueError when the lots
    hold fewer units than are sold."""
    left, cost = float(sell_units), 0.0
    held = sum(float(u) for u, _ in lots)
    if sell_units > held + 1e-9:
        raise ValueError("the lots hold fewer units than are sold")
    for u, c in lots:
        take = min(float(u), left)
        cost += take * float(c)
        left -= take
        if left <= 1e-12:
            break
    proceeds = sell_units * sell_nav
    return {"proceeds": proceeds, "cost": cost, "gain": proceeds - cost, "units_left": held - sell_units}


def swp_level(corpus: float, annual_rate: float, months: int, withdrawal: float, compounding: str = "monthly") -> Dict[str, float]:
    """A corpus earning a steady return, period_rate(annual_rate, compounding) a month (default annual ÷ 12), with `withdrawal` taken at the
    end of each month after that month's growth, for up to `months` months: the balance left and the months a full withdrawal was paid
    (months_lasted < months when the corpus runs out; the balance is then what was left, less than one withdrawal)."""
    i = period_rate(annual_rate, compounding)
    bal, lasted = float(corpus), 0
    for _ in range(months):
        grown = bal * (1 + i)
        if grown < withdrawal:
            bal = grown
            break
        bal = grown - withdrawal
        lasted += 1
    return {"balance": bal, "months_lasted": float(lasted)}


# --- return and risk statistics over a series ---------------------------------------------------------------------------------------------
# A series is a list of period returns as decimals (0.012 = 1.2% in the period) unless a function says `levels` (index or NAV values).
# `periods` is the periods in a year (12 for monthly returns, 52 weekly, 252 trading days).
def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def stdev(values: Sequence[float], sample: bool = True) -> float:
    """The standard deviation: the sample form (n − 1) by default, the population form (n) with sample=False."""
    m = mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - (1 if sample else 0)))


def annualised(sd: float, periods: float) -> float:
    """A per-period standard deviation scaled to a year: sd × √periods."""
    return sd * math.sqrt(periods)


def period_returns(levels: Sequence[float]) -> List[float]:
    """The return of each period from a list of levels: levels[i] ÷ levels[i − 1] − 1 (a calc picks one with key "0", "1", ...)."""
    return [levels[i] / levels[i - 1] - 1 for i in range(1, len(levels))]


def max_drawdown(levels: Sequence[float]) -> Dict[str, float]:
    """The largest fall from a peak to a later trough, as trough ÷ peak − 1 (negative), with the indices of that peak and trough and the first
    later index where the level is back at the peak (recovery_i = −1 when it never is)."""
    peak_i, best = 0, (0.0, 0, 0)
    for i, v in enumerate(levels):
        if v > levels[peak_i]:
            peak_i = i
        dd = v / levels[peak_i] - 1
        if dd < best[0]:
            best = (dd, peak_i, i)
    dd, p, t = best
    rec = next((j for j in range(t + 1, len(levels)) if levels[j] >= levels[p]), -1) if dd < 0 else -1
    return {"drawdown": dd, "peak_i": float(p), "trough_i": float(t), "recovery_i": float(rec)}


def beta_alpha_r2(fund: Sequence[float], bench: Sequence[float], rf: float = 0.0) -> Dict[str, float]:
    """The regression of the fund's period returns on the benchmark's, both less a per-period risk-free return rf: beta (covariance ÷ the
    benchmark's variance), alpha (the fund's mean excess return less beta × the benchmark's, per period, not annualised) and R² (the
    correlation squared)."""
    f = [x - rf for x in fund]
    b = [x - rf for x in bench]
    mf, mb = mean(f), mean(b)
    cov = sum((x - mf) * (y - mb) for x, y in zip(f, b))
    vb = sum((y - mb) ** 2 for y in b)
    vf = sum((x - mf) ** 2 for x in f)
    beta = cov / vb
    return {"beta": beta, "alpha": mf - beta * mb, "r2": cov * cov / (vb * vf)}


def tracking(fund: Sequence[float], bench: Sequence[float], periods: float) -> Dict[str, float]:
    """Tracking error: the sample standard deviation of the period differences (fund − benchmark), annualised; tracking difference: their mean
    × periods (the yearly gap, arithmetic)."""
    d = [x - y for x, y in zip(fund, bench)]
    return {"te": annualised(stdev(d), periods), "td": mean(d) * periods}


def information_ratio(fund: Sequence[float], bench: Sequence[float], periods: float) -> float:
    """The yearly mean difference (fund − benchmark) ÷ the tracking error."""
    t = tracking(fund, bench, periods)
    return t["td"] / t["te"]


def sharpe(returns: Sequence[float], rf: float, periods: float) -> float:
    """(mean period return − rf ÷ periods) ÷ the sample standard deviation, × √periods; rf is a yearly rate."""
    return (mean(returns) - rf / periods) / stdev(returns) * math.sqrt(periods)


def sortino(returns: Sequence[float], mar: float, periods: float) -> float:
    """(mean period return − mar ÷ periods) ÷ the downside deviation, × √periods. The downside deviation is √(Σ min(0, r − mar ÷ periods)² ÷ n)
    over all n periods; mar is a yearly rate (0 for losses only)."""
    m = mar / periods
    dd = math.sqrt(sum(min(0.0, r - m) ** 2 for r in returns) / len(returns))
    return (mean(returns) - m) / dd * math.sqrt(periods)


def capture(fund: Sequence[float], bench: Sequence[float]) -> Dict[str, float]:
    """Up and down capture, arithmetic: the fund's mean return in the periods the benchmark rose ÷ the benchmark's mean in them (up), and the
    same for the periods it fell (down)."""
    up = [(x, y) for x, y in zip(fund, bench) if y > 0]
    dn = [(x, y) for x, y in zip(fund, bench) if y < 0]
    return {"up": mean([x for x, _ in up]) / mean([y for _, y in up]) if up else 0.0,
            "down": mean([x for x, _ in dn]) / mean([y for _, y in dn]) if dn else 0.0}


def rolling_cagr(levels: Sequence[float], window: int, per_year: float) -> Dict[str, float]:
    """The CAGR over every window of `window` periods in a list of levels (per_year periods a year, so each spans window ÷ per_year years):
    the least, the most, the mean, the median, the share of windows below zero, and their number n."""
    yrs = window / per_year
    xs = sorted(cagr(levels[i], levels[i + window], yrs) for i in range(len(levels) - window))
    n = len(xs)
    med = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
    return {"min": xs[0], "max": xs[-1], "mean": mean(xs), "median": med, "share_negative": sum(1 for x in xs if x < 0) / n, "n": float(n)}


# --- portfolio make-up ------------------------------------------------------------------------------------------------------------------
# Weights are decimals (0.08 = 8%); `overlap` takes {holding: weight} maps, the others a list or a map.
def _w(weights) -> List[float]:
    return [float(v) for v in (weights.values() if isinstance(weights, dict) else weights)]


def overlap(w1: Dict[str, float], w2: Dict[str, float]) -> float:
    """The portfolio overlap of two funds: the sum, over holdings both hold, of the smaller of the two weights."""
    return sum(min(float(w1[k]), float(w2[k])) for k in w1 if k in w2)


def hhi(weights) -> float:
    """The Herfindahl-Hirschman index of concentration: the sum of the squared weights (1 = one holding; 1 ÷ n for n equal holdings)."""
    return sum(v * v for v in _w(weights))


def top_n(weights, n: int) -> float:
    """The combined weight of the n largest holdings."""
    return sum(sorted(_w(weights), reverse=True)[:n])


def turnover(purchases: float, sales: float, avg_assets: float) -> float:
    """Portfolio turnover: the lesser of purchases and sales over the period ÷ the average net assets."""
    return min(purchases, sales) / avg_assets

FUNCS: Dict[str, Callable[..., object]] = {f.__name__: f for f in (
    lumpsum_fv, monthly_rate, sip_fv, step_up_sip_fv, invested, cagr, absolute_return, xirr, sip_xirr, units_bought, rupee_cost_average,
    expense_drag, nav, real_return, listing_gain, subscription_times, lots_for, allotment_chance, dilution, market_cap, pe, period_rate, ratio,
    after_charge, charge_at, less, amount_for, slab_charge, total, share_of, swp_path, fifo_gain, swp_level, mean, stdev, annualised, period_returns, max_drawdown, beta_alpha_r2,
    tracking, information_ratio, sharpe, sortino, capture, rolling_cagr, overlap, hhi, top_n, turnover)}


def run(fn: str, args: Dict[str, object], key: str = "") -> float:
    """fn(**args), and `key` of its result when it returns a dict (or item int(key) of a list). Raises KeyError for a function not in FUNCS
    (only these run)."""
    out = FUNCS[fn](**args)
    if isinstance(out, dict):
        out = out[key]
    elif isinstance(out, (list, tuple)):
        out = out[int(key)]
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
