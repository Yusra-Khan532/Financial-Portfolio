"""Calculations as tools, part 2: sensitivity, every step shown (FinLit AI plan D2, task #835).

"If crude rises 10%, what happens to Asian Paints' margin?" "What does a 25 bp repo cut do to HDFC Bank's interest income?" The honest answer is a
sum with two kinds of input: what the company's own filing measures, and what no filing states. These tools keep them apart:

  measured (FinLit's stored statements, the latest full year): revenue, operating profit, the cost lines (materials, employees, other expenses,
           interest), a lender's loans (advances), deposits, borrowings, interest earned and interest paid;
  assumed  (given in the question, never guessed by the tool): which share of a cost line follows the input (for paint makers the crude-linked
           share of raw materials), how much of a cost change the company passes on in prices, which share of a lender's loans and of its
           deposits and borrowings reprice within the year.

cost_sensitivity   the cost line's share of revenue, the change in that cost (cost x linked share x change), the price change passed on, the new
                   operating profit and margin, the change in operating profit (%) and in margin (basis points); all else held equal.
rate_sensitivity   the change in a year's interest earned (loans x repricing share x change) and paid ((deposits + borrowings) x repricing share x
                   change), the change in net interest income (% of the year's), with the yield and cost the filing implies as a cross-check.

Every step is listed with its figure and where it came from. A scenario's arithmetic on one year's figures, all else equal: never a forecast.
Pure sums, checked by hand in tests/test_sensitivity_835.py."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import ArgError, clean_symbol
from ..mcp.tools import Out, Tool

COST_LINES = {"materials": ("materials_cost", "Materials (materials consumed, goods bought for resale and the change in inventories)"),
              "employees": ("employee_cost", "Employee costs"), "other": ("other_expenses", "Other expenses"),
              "interest": ("finance_costs", "Interest paid (finance costs)")}
SOURCE = "FinLit's stored financial statements (the company's annual results as filed, in ₹ crore)"
NOT_A_FORECAST = ("A scenario's arithmetic on the latest full year's figures, all else held equal: not a forecast. The measured figures come from the "
                  "company's filing; the assumed ones were given in the question and are stated as assumptions.")


def _r(x: Optional[float], nd: int = 2) -> Optional[float]:
    return None if x is None else round(x, nd)


def latest(table: Dict[str, Any], keys: List[str]) -> Tuple[Optional[str], Dict[str, Optional[float]]]:
    """The latest period whose figures for `keys` are all present, and those figures. Pure: tested."""
    periods = table.get("periods") or []
    rows = table.get("rows") or {}
    for i in range(len(periods) - 1, -1, -1):
        vals = {k: (rows.get(k) or [])[i] if i < len(rows.get(k) or []) else None for k in keys}
        if all(v is not None for v in vals.values()):
            return periods[i], vals
    return None, {k: None for k in keys}


def cost_sums(revenue: float, op: float, cost: float, change_pct: float, linked_pct: float, pass_pct: float) -> Dict[str, Any]:
    """The cost sensitivity, step by step. Pure: tested by hand."""
    d_cost = cost * linked_pct / 100 * change_pct / 100
    d_price = d_cost * pass_pct / 100
    new_rev, new_op = revenue + d_price, op - d_cost + d_price
    m0, m1 = op / revenue * 100, new_op / new_rev * 100
    return {"costSharePct": _r(cost / revenue * 100), "costChangeCr": _r(d_cost), "pricePassedOnCr": _r(d_price), "newRevenueCr": _r(new_rev),
            "newOperatingProfitCr": _r(new_op), "operatingProfitChangePct": _r((new_op / op - 1) * 100) if op else None,
            "marginBeforePct": _r(m0), "marginAfterPct": _r(m1), "marginChangeBps": _r((m1 - m0) * 100, 0)}


def rate_sums(loans: float, funds: float, earned: float, paid: float, bps: float, loans_pct: float, funds_pct: float) -> Dict[str, Any]:
    """The rate sensitivity, step by step. Pure: tested by hand."""
    d = bps / 10000
    d_earned, d_paid = loans * loans_pct / 100 * d, funds * funds_pct / 100 * d
    nii = earned - paid
    return {"interestEarnedChangeCr": _r(d_earned), "interestPaidChangeCr": _r(d_paid), "netInterestIncomeCr": _r(nii),
            "netInterestIncomeChangeCr": _r(d_earned - d_paid), "netInterestIncomeChangePct": _r((d_earned - d_paid) / nii * 100) if nii else None,
            "impliedYieldPct": _r(earned / loans * 100) if loans else None, "impliedCostOfFundsPct": _r(paid / funds * 100) if funds else None}


async def _yearly(gw: Gateway, sym: str) -> Dict[str, Any]:
    f = await gw.json(f"/api/stocks/{sym}/financials", subject=f"The company {sym}")
    return (f or {}).get("yearly") or {}


def _pct(a: Dict[str, Any], key: str, lo: float, hi: float, what: str, required: bool = True, default: float = 0.0) -> float:
    v = a.get(key)
    if v is None:
        if required:
            raise ArgError(f"{key} is needed: {what}. It is an assumption FinLit's data cannot measure, so it must come from the question; ask the member "
                           "or state the assumption you use.")
        return default
    v = float(v)
    if not lo <= v <= hi:
        raise ArgError(f"{key} is from {lo:g} to {hi:g}.")
    return v


async def cost_sensitivity(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    line = a.get("cost_line") or "materials"
    if line not in COST_LINES:
        raise ArgError("cost_line is one of: " + ", ".join(COST_LINES) + ".")
    change = _pct(a, "change_pct", -90, 300, "the input's change in percent")
    linked = _pct(a, "linked_share_pct", 0, 100, "the share (%) of this cost line that moves with the input (for example the crude-linked share of a paint maker's raw materials)")
    passed = _pct(a, "pass_through_pct", 0, 100, "", required=False)
    key, label = COST_LINES[line]
    pl = (await _yearly(gw, sym)).get("pl") or {}
    period, v = latest(pl, ["revenue", "operating_profit", key])
    if period is None:
        raise ToolError(f"FinLit has no full year of {sym} with revenue, operating profit and {label.lower()} stored yet "
                        "(the cost lines are kept from this release on, as each company's statements are loaded again).")
    rev, op, cost = v["revenue"], v["operating_profit"], v[key]
    if not rev or rev <= 0:
        raise ToolError(f"{sym}'s revenue for {period} is not a positive figure: the sum would mean nothing.")
    res = cost_sums(rev, op, cost, change, linked, passed)
    steps = [f"Measured ({period}, the filing): revenue ₹{rev:,.2f} cr, operating profit ₹{op:,.2f} cr (margin {res['marginBeforePct']}%), "
             f"{label.lower()} ₹{cost:,.2f} cr ({res['costSharePct']}% of revenue).",
             f"Assumed (the question): {linked:g}% of that cost moves with the input; the input moves {change:+g}%; {passed:g}% of the cost change is passed on in prices.",
             f"Cost change = ₹{cost:,.2f} cr x {linked:g}% x {change:+g}% = ₹{res['costChangeCr']:,.2f} cr.",
             f"Passed on = ₹{res['costChangeCr']:,.2f} cr x {passed:g}% = ₹{res['pricePassedOnCr']:,.2f} cr (added to revenue).",
             f"Operating profit = ₹{op:,.2f} cr - ₹{res['costChangeCr']:,.2f} cr + ₹{res['pricePassedOnCr']:,.2f} cr = ₹{res['newOperatingProfitCr']:,.2f} cr "
             f"({res['operatingProfitChangePct']:+}%); margin {res['marginBeforePct']}% -> {res['marginAfterPct']}% ({res['marginChangeBps']:+g} bp)."]
    data = {"symbol": sym, "period": period, "costLine": label, "measured": {"revenueCr": rev, "operatingProfitCr": op, "costCr": cost},
            "assumed": {"changePct": change, "linkedSharePct": linked, "passThroughPct": passed}, "result": res, "steps": steps}
    return Out(data, as_of=period, source=SOURCE, routes=[f"/api/stocks/{sym}/financials"], notes=[NOT_A_FORECAST])


async def rate_sensitivity(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    bps = float(a.get("change_bps") or 0)
    if not -500 <= bps <= 500 or bps == 0:
        raise ArgError("change_bps is the rate change in basis points, from -500 to 500 (25 = a quarter of a percentage point).")
    loans_pct = _pct(a, "loans_repricing_pct", 0, 100, "the share (%) of the lender's loans whose rate resets within the year (for example the share linked to the repo rate or MCLR)")
    funds_pct = _pct(a, "funds_repricing_pct", 0, 100, "the share (%) of its deposits and borrowings whose rate resets within the year")
    y = await _yearly(gw, sym)
    p1, pl = latest(y.get("pl") or {}, ["interest_earned", "finance_costs"])
    p2, bs = latest(y.get("bs") or {}, ["advances"])
    if p1 is None or p2 is None:
        raise ToolError(f"FinLit has no full year of {sym} with loans (advances), interest earned and interest paid stored: this sum is for banks "
                        "and other lenders (the lines are kept from this release on, as each company's statements are loaded again).")
    _, extra = latest(y.get("bs") or {}, ["deposits"])
    _, bor = latest(y.get("bs") or {}, ["borrowings"])
    funds = (extra["deposits"] or 0) + (bor["borrowings"] or 0)
    res = rate_sums(bs["advances"], funds, pl["interest_earned"], pl["finance_costs"], bps, loans_pct, funds_pct)
    steps = [f"Measured ({p1} income, {p2} balance sheet; the filing): loans ₹{bs['advances']:,.2f} cr, deposits and borrowings ₹{funds:,.2f} cr, "
             f"interest earned ₹{pl['interest_earned']:,.2f} cr, interest paid ₹{pl['finance_costs']:,.2f} cr, net interest income ₹{res['netInterestIncomeCr']:,.2f} cr "
             f"(implied yield on loans {res['impliedYieldPct']}%, implied cost of funds {res['impliedCostOfFundsPct']}%).",
             f"Assumed (the question): the rate moves {bps:+g} bp; {loans_pct:g}% of loans and {funds_pct:g}% of deposits and borrowings reprice within the year.",
             f"Interest earned changes by ₹{bs['advances']:,.2f} cr x {loans_pct:g}% x {bps:+g} bp = ₹{res['interestEarnedChangeCr']:,.2f} cr.",
             f"Interest paid changes by ₹{funds:,.2f} cr x {funds_pct:g}% x {bps:+g} bp = ₹{res['interestPaidChangeCr']:,.2f} cr.",
             f"Net interest income changes by ₹{res['netInterestIncomeChangeCr']:,.2f} cr ({res['netInterestIncomeChangePct']:+}% of the year's)."]
    notes = [NOT_A_FORECAST, "The sum treats a year's repricing as immediate and the balance sheet as unchanged; deposits reprice as they mature, so the "
             "change spreads over the following quarters."]
    if not extra["deposits"]:
        notes.append("No deposits are stored for this lender: its funds are its borrowings alone.")
    data = {"symbol": sym, "period": {"income": p1, "balanceSheet": p2}, "measured": {"loansCr": bs["advances"], "fundsCr": funds,
            "interestEarnedCr": pl["interest_earned"], "interestPaidCr": pl["finance_costs"]},
            "assumed": {"changeBps": bps, "loansRepricingPct": loans_pct, "fundsRepricingPct": funds_pct}, "result": res, "steps": steps}
    return Out(data, as_of=p1, source=SOURCE, routes=[f"/api/stocks/{sym}/financials"], notes=notes)


_SYM = {"type": "string", "maxLength": 24, "description": "NSE symbol"}
TOOLS = [
    Tool("cost_sensitivity", "Cost sensitivity (every step shown)",
         "What a change in an input cost does to a company's operating profit and margin, on its latest full year as filed, all else equal: the cost "
         "line's share of revenue measured from the filing (materials, employees, other expenses or interest), times the share of it that moves with "
         "the input and the input's change, less what is passed on in prices. The linked share is an assumption the filing does not state: take it "
         "from the question or say which you use. Every step is listed. Not a forecast.",
         {"symbol": _SYM, "cost_line": {"type": "string", "enum": list(COST_LINES), "default": "materials"},
          "change_pct": {"type": "number", "minimum": -90, "maximum": 300, "description": "The input's change in percent, e.g. 10 for crude up 10%"},
          "linked_share_pct": {"type": "number", "minimum": 0, "maximum": 100, "description": "Assumed: the share (%) of the cost line that moves with the input"},
          "pass_through_pct": {"type": "number", "minimum": 0, "maximum": 100, "default": 0, "description": "Assumed: the share (%) of the cost change passed on in prices"}},
         cost_sensitivity, ["symbol", "change_pct", "linked_share_pct"]),
    Tool("rate_sensitivity", "Interest-rate sensitivity of a lender (every step shown)",
         "What a change in interest rates (for example a repo rate cut) does to a bank's or lender's net interest income over a year, on its latest "
         "full year as filed, all else equal: loans, deposits and borrowings, interest earned and paid measured from the filing, times the shares that "
         "reprice within the year (assumptions the filing does not state: take them from the question or say which you use). Every step is listed, "
         "with the yield and cost of funds the filing implies. Not a forecast.",
         {"symbol": _SYM, "change_bps": {"type": "number", "minimum": -500, "maximum": 500, "description": "The rate change in basis points, e.g. -25"},
          "loans_repricing_pct": {"type": "number", "minimum": 0, "maximum": 100, "description": "Assumed: the share (%) of loans that reprice within the year"},
          "funds_repricing_pct": {"type": "number", "minimum": 0, "maximum": 100, "description": "Assumed: the share (%) of deposits and borrowings that reprice within the year"}},
         rate_sensitivity, ["symbol", "change_bps", "loans_repricing_pct", "funds_repricing_pct"]),
]
DOING = {"cost_sensitivity": "Working out the cost sensitivity", "rate_sensitivity": "Working out the rate sensitivity"}
