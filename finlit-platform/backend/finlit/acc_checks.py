"""Three accounting checks (Phase 2 pack 05, flag `p2_checks`): Piotroski F (2000), Beneish M (1999, eight variables) and Altman Z (1968).

The formulas are the published studies' own, not FinLit's; they are applied to the yearly statements the company report shows (consolidated where
available), latest full year (FY) against the year before (FY-1). Where FinLit's data has no line a formula needs, the stand-in is named:
operating margin for gross margin (F and M), overheads held at 1.00 (M). Market value for Z is the latest close times the share count the site's
market cap uses, so Z moves with the share price.

A part that cannot be worked out makes its score None (never 0) and names the missing line(s). Banks and finance companies (the report's own lender
flag, dataQuality.isBank, or the Financial Services sector) get F only: M and Z were built for companies that make and sell things. FinLit's
balance sheet has no split of borrowings into long and short term, so "current liabilities plus long-term debt" (LVGI) is read as total
liabilities, "long-term borrowings" (F) as borrowings, and EBIT (Z) as profit before tax plus finance costs.

The checks never feed FinLit Prism or the section's red-flag counts. Describes; never advises.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

Num = Optional[float]
IST = timezone(timedelta(hours=5, minutes=30))
M_LINE = -1.78                 # the Beneish study's line
Z_LOW, Z_HIGH = 1.81, 2.99     # Altman's two lines
M_WEIGHTS = {"dsri": 0.92, "gmi": 0.528, "aqi": 0.404, "sgi": 0.892, "depi": 0.115, "sgai": -0.172, "lvgi": -0.327, "tata": 4.679}
M_CONST = -4.84
Z_WEIGHTS = {"wc_ta": 1.2, "re_ta": 1.4, "ebit_ta": 3.3, "mve_tl": 0.6, "s_ta": 1.0}
F_STANDINS = ["operating margin for gross margin"]
M_STANDINS = ["operating margin for gross margin", "overheads held at 1.00"]
# Plain names of the statement lines, for "Not enough figures: <line> FY25 is missing"
LINE = {"revenue": "Sales", "net_profit": "Net profit", "profit_before_tax": "Profit before tax", "finance_costs": "Finance costs", "operating_profit": "Operating profit", "depreciation": "Depreciation", "operating": "Cash from operations",
        "total_assets": "Total assets", "current_assets": "Current assets", "current_liabilities": "Current liabilities", "borrowings": "Borrowings",
        "fixed_assets": "Fixed assets", "receivables": "Receivables", "reserves": "Reserves", "total_liabilities": "Total liabilities",
        "shares": "Share count", "market_value": "Market value"}


def _n(v: Any) -> Num:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


class _Years:
    """The yearly statements by period label (FY24, FY25, FY26), so the cash-flow table (often shorter) lines up with the P&L and balance sheet."""

    def __init__(self, fin: Dict[str, Any]):
        yearly = (fin or {}).get("yearly") or {}
        self.t: Dict[str, Dict[str, Dict[str, Num]]] = {}
        for name in ("pl", "bs", "cf"):
            tab = yearly.get(name) or {}
            periods = list(tab.get("periods") or [])
            rows = tab.get("rows") or {}
            self.t[name] = {k: {p: _n(v) for p, v in zip(periods, vals or [])} for k, vals in rows.items()}
        pl = yearly.get("pl") or {}
        self.periods: List[str] = list(pl.get("periods") or [])

    def get(self, tab: str, key: str, fy: Optional[str]) -> Num:
        return (self.t.get(tab, {}).get(key) or {}).get(fy) if fy else None

    def has_row(self, tab: str, key: str) -> bool:
        return key in self.t.get(tab, {})


def _fy_minus(fy: str, k: int) -> Optional[str]:
    try:
        return f"FY{int(fy[2:]) - k:02d}"
    except (TypeError, ValueError):
        return None


def _div(a: Num, b: Num) -> Num:
    return None if a is None or b is None or b == 0 else a / b


def _r(v: Num, d: int = 4) -> Num:
    return None if v is None else round(v, d)


class _Need:
    """Collects the lines a score needs; a missing one is named once ("Receivables FY25")."""

    def __init__(self, y: _Years):
        self.y = y
        self.missing: List[str] = []

    def __call__(self, tab: str, key: str, fy: Optional[str], zero_if_absent: bool = False) -> Num:
        v = self.y.get(tab, key, fy)
        if v is None and zero_if_absent and self.y.get("bs", "total_assets", fy) is not None:
            return 0.0     # a balance sheet that lists no borrowings is a company with none (the same rule as the screener figures)
        if v is None:
            name = f"{LINE.get(key, key)} {fy}" if fy else LINE.get(key, key)
            if name not in self.missing:
                self.missing.append(name)
        return v


def _shares(y: _Years, fy: str) -> Num:
    s = y.get("pl", "diluted_shares_cr", fy)
    return s if s is not None and s > 0 else None


def piotroski(y: _Years, fy: str, finance: bool = False) -> Dict[str, Any]:
    """Nine points, FY against FY-1, as api.md states them: ROA, borrowing and asset turnover on average total assets (so FY-2's total assets are needed
    for FY-1's). A bank or finance company reports no current assets and liabilities (an insurer no operating profit either): those questions score no
    point and are listed in `not_reported`; every other company needs every line, or the score is None with the missing lines named."""
    p1, p2 = _fy_minus(fy, 1), _fy_minus(fy, 2)
    need = _Need(y)
    np0, np1 = need("pl", "net_profit", fy), need("pl", "net_profit", p1)
    cfo0 = need("cf", "operating", fy)
    ta0, ta1, ta2 = need("bs", "total_assets", fy), need("bs", "total_assets", p1), need("bs", "total_assets", p2)
    debt0, debt1 = need("bs", "borrowings", fy, True), need("bs", "borrowings", p1, True)
    rev0, rev1 = need("pl", "revenue", fy), need("pl", "revenue", p1)
    sh0, sh1 = _shares(y, fy), _shares(y, p1)
    if sh0 is None or sh1 is None:
        sh0, sh1 = y.get("bs", "equity_capital", fy), y.get("bs", "equity_capital", p1)
        if sh0 is None or sh1 is None:
            need.missing.append(f"{LINE['shares']} {fy if sh0 is None else p1}")
    soft = _Need(y) if finance else need       # for a bank or finance company these lines may be absent
    ca0, ca1 = soft("bs", "current_assets", fy), soft("bs", "current_assets", p1)
    cl0, cl1 = soft("bs", "current_liabilities", fy), soft("bs", "current_liabilities", p1)
    op0, op1 = soft("pl", "operating_profit", fy), soft("pl", "operating_profit", p1)
    if need.missing:
        return {"score": None, "points": None, "standins": F_STANDINS, "missing": need.missing}
    avg0, avg1 = (ta0 + ta1) / 2, (ta1 + ta2) / 2
    roa0, roa1 = _div(np0, avg0), _div(np1, avg1)
    lev0, lev1 = _div(debt0, avg0), _div(debt1, avg1)
    cr0, cr1 = _div(ca0, cl0), _div(ca1, cl1)
    om0, om1 = _div(op0, rev0), _div(op1, rev1)
    at0, at1 = _div(rev0, avg0), _div(rev1, avg1)
    not_reported: List[int] = []
    if finance:
        if cr0 is None or cr1 is None:
            not_reported.append(5)
        if om0 is None or om1 is None:
            not_reported.append(7)
    elif None in (cr0, cr1, om0, om1):
        return {"score": None, "points": None, "standins": F_STANDINS,
                "missing": ["Current liabilities" if None in (cr0, cr1) else "Sales"]}
    if None in (roa0, roa1, lev0, lev1, at0, at1):
        return {"score": None, "points": None, "standins": F_STANDINS, "missing": ["Total assets"]}
    pts = [
        np0 > 0,                                   # made a profit
        cfo0 > 0,                                  # cash from operations above zero
        roa0 > roa1,                               # return on assets higher than a year before
        cfo0 > np0,                                # cash from operations above profit
        lev0 <= lev1,                              # borrowing a smaller share of assets (no rise: no borrowing in either year scores the point)
        5 not in not_reported and cr0 > cr1,       # current ratio higher
        sh0 <= sh1,                                # no new shares issued
        7 not in not_reported and om0 > om1,       # operating margin higher (stand-in for gross margin)
        at0 > at1,                                 # sales per rupee of assets higher
    ]
    points = [1 if x else 0 for x in pts]
    out: Dict[str, Any] = {"score": sum(points), "points": points, "standins": F_STANDINS}
    if not_reported:
        out["not_reported"] = not_reported
    return out


def beneish(y: _Years, fy: str) -> Dict[str, Any]:
    p1 = _fy_minus(fy, 1)
    need = _Need(y)
    rec0, rec1 = need("bs", "receivables", fy), need("bs", "receivables", p1)
    rev0, rev1 = need("pl", "revenue", fy), need("pl", "revenue", p1)
    op0, op1 = need("pl", "operating_profit", fy), need("pl", "operating_profit", p1)
    ca0, ca1 = need("bs", "current_assets", fy), need("bs", "current_assets", p1)
    fa0, fa1 = need("bs", "fixed_assets", fy), need("bs", "fixed_assets", p1)
    ta0, ta1 = need("bs", "total_assets", fy), need("bs", "total_assets", p1)
    dep0, dep1 = need("pl", "depreciation", fy), need("pl", "depreciation", p1)
    tl0, tl1 = need("bs", "total_liabilities", fy), need("bs", "total_liabilities", p1)
    np0, cfo0 = need("pl", "net_profit", fy), need("cf", "operating", fy)
    if need.missing:
        return {"score": None, "parts": None, "standins": M_STANDINS, "missing": need.missing}
    try:
        dsri = (rec0 / rev0) / (rec1 / rev1)
        gmi = (op1 / rev1) / (op0 / rev0)
        aqi = (1 - (ca0 + fa0) / ta0) / (1 - (ca1 + fa1) / ta1)
        sgi = rev0 / rev1
        depi = (dep1 / (dep1 + fa1)) / (dep0 / (dep0 + fa0))
        lvgi = (tl0 / ta0) / (tl1 / ta1)   # current liabilities plus the non-current ones, where long-term debt sits (see the module note)
        tata = (np0 - cfo0) / ta0
    except ZeroDivisionError:
        return {"score": None, "parts": None, "standins": M_STANDINS, "missing": ["A line that is zero in one year (sales, receivables or margin)"]}
    parts = {"dsri": dsri, "gmi": gmi, "aqi": aqi, "sgi": sgi, "depi": depi, "sgai": 1.0, "lvgi": lvgi, "tata": tata}
    if not all(math.isfinite(v) for v in parts.values()):
        return {"score": None, "parts": None, "standins": M_STANDINS, "missing": ["A line that is zero in one year (sales, receivables or margin)"]}
    m = M_CONST + sum(M_WEIGHTS[k] * v for k, v in parts.items())
    return {"score": round(m, 2), "parts": {k: _r(v) for k, v in parts.items()}, "standins": M_STANDINS}


def altman(y: _Years, fy: str, market_value: Num, price_date: Optional[str]) -> Dict[str, Any]:
    need = _Need(y)
    ca, cl, ta = need("bs", "current_assets", fy), need("bs", "current_liabilities", fy), need("bs", "total_assets", fy)
    re_, tl = need("bs", "reserves", fy), need("bs", "total_liabilities", fy)
    pbt, fc, rev = need("pl", "profit_before_tax", fy), need("pl", "finance_costs", fy, True), need("pl", "revenue", fy)
    if market_value is None or market_value <= 0:
        need.missing.append(LINE["market_value"])
    if need.missing:
        return {"score": None, "parts": None, "price_date": price_date, "missing": need.missing}
    if not ta or ta <= 0 or not tl or tl <= 0:
        return {"score": None, "parts": None, "price_date": price_date, "missing": ["Total assets" if not ta or ta <= 0 else "Total liabilities"]}
    parts = {"wc_ta": (ca - cl) / ta, "re_ta": re_ / ta, "ebit_ta": (pbt + fc) / ta, "mve_tl": market_value / tl, "s_ta": rev / ta}
    z = sum(Z_WEIGHTS[k] * v for k, v in parts.items())
    return {"score": round(z, 2), "parts": {k: _r(v) for k, v in parts.items()}, "price_date": price_date}


def latest_fy(y: _Years) -> Optional[str]:
    """The latest full year that has both a P&L and a balance sheet."""
    bs_periods = set().union(*[set(v) for v in y.t.get("bs", {}).values()]) if y.t.get("bs") else set()
    for p in reversed(y.periods):
        if p in bs_periods and y.get("pl", "revenue", p) is not None:
            return p
    return y.periods[-1] if y.periods else None


def close_value(quote: Dict[str, Any], t: Sequence[Any], c: Sequence[Any], now: Optional[datetime] = None) -> Tuple[Num, Optional[str]]:
    """(market value at the latest close in ₹ crore, that close's date). The share count is the one behind the site's market cap (market cap ÷ price);
    the close is the last daily close that is a finished session: today's bar counts only after 15:30 IST. Without daily closes the quote's own market
    cap is used, dated by the quote."""
    q = quote or {}
    mcap, price = _n(q.get("marketCapCr")), _n(q.get("price"))
    as_of = str(q.get("asOf") or "")[:10] or None
    shares = mcap / price if mcap and price and price > 0 else None
    now = now or datetime.now(IST)
    today = now.astimezone(IST).date().isoformat()
    after_close = now.astimezone(IST).hour * 60 + now.astimezone(IST).minute >= 15 * 60 + 30
    if shares and t and c and len(t) == len(c):
        for ts, cl in zip(reversed(list(t)), reversed(list(c))):
            d, v = str(ts)[:10], _n(cl)
            if v is None or v <= 0 or (d == today and not after_close) or d > today:
                continue
            return shares * v, d
    return (mcap if mcap and mcap > 0 else None), as_of


def compute_checks(fin: Dict[str, Any], *, lender: bool, market_value: Num, price_date: Optional[str], basis: str) -> Dict[str, Any]:
    """The API body of GET /api/stocks/{symbol}/checks from one company's stored financials section."""
    y = _Years(fin)
    fy = latest_fy(y)
    if fy is None:
        miss = {"score": None, "missing": ["Yearly statements"]}
        return {"fy": None, "vs": None, "basis": basis, "f": {**miss, "points": None, "standins": F_STANDINS},
                "m": None if lender else {**miss, "parts": None, "standins": M_STANDINS},
                "z": None if lender else {**miss, "parts": None, "price_date": price_date}, "not_used": ["m", "z"] if lender else []}
    return {"fy": fy, "vs": _fy_minus(fy, 1), "basis": basis, "f": piotroski(y, fy, lender),
            "m": None if lender else beneish(y, fy),
            "z": None if lender else altman(y, fy, market_value, price_date),
            "not_used": ["m", "z"] if lender else []}


def is_finance(summary: Dict[str, Any]) -> bool:
    """A bank or finance company: the report's lender flag (dataQuality.isBank: banks and NBFCs), or a company in the Financial Services sector
    (insurers, asset managers, exchanges, lenders the flag misses). M and Z are not used for them."""
    dq = summary.get("dataQuality") or {}
    prof = summary.get("profile") or {}
    return bool(dq.get("isBank")) or (prof.get("macroSector") or "").strip().lower() == "financial services"


def from_sections(sections: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
    """The checks from a company's stored sections (summary, financials, and price or price-1Y for the closes)."""
    summary = sections.get("summary") or {}
    fin = sections.get("financials") or {}
    quote = summary.get("quote") or {}
    dq = summary.get("dataQuality") or {}
    lender = is_finance(summary)
    basis = (fin.get("meta") or {}).get("statement") or (summary.get("meta") or {}).get("statement") or dq.get("statement") or "consolidated"
    price = sections.get("price") or sections.get("price-1Y") or {}
    series = price.get("daily") or price.get("series") or {}
    mv, d = close_value(quote, series.get("t") or [], series.get("c") or [], now)
    return compute_checks(fin, lender=lender, market_value=mv, price_date=d, basis=basis)


def screener_fields(sections: Dict[str, Any]) -> Dict[str, Num]:
    """piotroski_f, beneish_m and altman_z for the screener and Query builder (the stored scores; None where a score cannot be worked out or is not used)."""
    c = from_sections(sections)
    out: Dict[str, Num] = {"piotroski_f": float(c["f"]["score"]) if c["f"] and c["f"].get("score") is not None else None}
    out["beneish_m"] = c["m"]["score"] if c["m"] else None
    out["altman_z"] = c["z"]["score"] if c["z"] else None
    return out
