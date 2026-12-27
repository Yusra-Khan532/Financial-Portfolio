"""Data quality gate. Every snapshot is checked before it is published.

- critical: the data is very likely wrong (units, parsing, identities broken). The worker refuses to
  publish and keeps serving the last good snapshot, so users never see a broken page.
- warning:  publishable, but the page shows a "data note" and the issue is logged for review.
- The accounting identities below hold exactly on real FinEdge data (RELIANCE FY26: assets 1,165,809 =
  equity 566,235 + liabilities 599,574; price × shares = market cap within 0.01%), so they make good
  tripwires for unit and parsing bugs like the ones on the current site.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional

from .normalize.common import parse_date

CRITICAL, WARNING = "critical", "warning"


def _latest(table: dict, key: str) -> Optional[float]:
    values = [v for v in ((table or {}).get("rows", {}).get(key) or []) if v is not None]
    return values[-1] if values else None


def _unit_apart(a: float, b: float) -> bool:
    """True when two counts differ by about a power of ten (10x, 100x, 1000x, within 20%). Read as a crore/lakh/rupee slip, so such a quarter's
    count is not used. Not always one: a 10-for-1 split (face value 10 to 1) since the last annual accounts is exactly 10x too, and such a company
    is still refused here, as it was before task #938. What clears it is a known corporate action explaining the ratio (task #935's split and
    bonus clause, claude/share-ex-day-935), meant to sit on top of this rule. Pure."""
    if not a or not b:
        return False
    ratio = max(abs(a), abs(b)) / min(abs(a), abs(b))
    return any(abs(ratio / 10 ** k - 1) <= 0.2 for k in (1, 2, 3, 5, 7))


def _latest_with_end(table: dict, key: str):
    """(period, period end ISO or None, value) of the latest period with a value for `key`; None when there is none."""
    periods = (table or {}).get("periods") or []
    ends = (table or {}).get("periodEnds") or []
    values = (table or {}).get("rows", {}).get(key) or []
    for i in range(min(len(periods), len(values)) - 1, -1, -1):
        if values[i] is not None and values[i] > 0:
            return periods[i], (str(ends[i])[:10] if i < len(ends) and ends[i] else None), values[i]
    return None


def _share_counts(yearly_pl: dict, quarterly_pl: dict) -> List[dict]:
    """The diluted share counts the statements state, newest period end first: the latest quarter's (only when it ends on or after the latest
    year's end, and is not a power of ten off the year's: read as a unit slip; a 10-for-1 split also looks so, see _unit_apart) and the latest
    year's. Pure: tested."""
    y = _latest_with_end(yearly_pl, "diluted_shares_cr")
    q = _latest_with_end(quarterly_pl, "diluted_shares_cr")
    out: List[dict] = []
    if q and (not y or (q[1] and y[1] and q[1] >= y[1])) and not (y and _unit_apart(q[2], y[2])):
        out.append({"sharesPeriod": q[0], "sharesEnd": q[1], "sharesCr": q[2], "sharesSource": "the latest quarter's results (diluted shares)"})
    if y:
        out.append({"sharesPeriod": y[0], "sharesEnd": y[1], "sharesCr": y[2], "sharesSource": "the latest annual accounts (diluted shares)"})
    return out


def _share_action_since(events: Any, end: Any) -> bool:
    """Task #935, C5: a bonus or split on record after `end` (the newest held count's period end): in the corporate actions, or a notice of its record
    date or allotment among the announcements; a notice that one is only planned does not count. Pure: tested."""
    day = parse_date(end) if end else None
    if not day or not isinstance(events, dict):
        return False
    for a in events.get("actions") or []:
        d = parse_date(a.get("date"))
        if a.get("type") in ("bonus", "split") and d and d > day:
            return True
    for a in events.get("announcements") or []:
        d, text = parse_date(a.get("date")), str(a.get("description") or "")
        if d and d > day and re.search(r"record date|allotment", text, re.I) and re.search(r"\bbonus\b|\bsplit\b|sub-?\s?division", text, re.I):
            return True
    return False


def _aligned_latest(table: dict, *keys: str):
    """Latest period where every key has a value."""
    rows = (table or {}).get("rows", {})
    columns = [rows.get(k) or [] for k in keys]
    for i in range(min((len(c) for c in columns), default=0) - 1, -1, -1):
        values = [c[i] for c in columns]
        if all(v is not None for v in values):
            return (table.get("periods") or [None] * (i + 1))[i], values
    return None, None


def _dividends_per_share(r: dict, end_close: Optional[float]) -> Optional[float]:
    """Rupees of dividend per share paid in a return period: the dividend return applied to the start price (latest close / (1 + price return))."""
    if not end_close or r.get("price") is None or r["price"] <= -100:
        return None
    return r["dividend"] / 100 * end_close / (1 + r["price"] / 100)


def withhold_unbelievable(summary: dict, checks: dict) -> None:
    """Blank the return figures the checks could not stand behind (dividend, total, yearly rate of that period), with the reason, so the report is shown
    without them instead of not at all."""
    held = {i.get("withhold"): i["message"] for i in checks.get("issues", []) if i.get("withhold")}
    for r in summary.get("returns", []):
        if r.get("period") in held:
            r.update(dividend=None, total=None, annualised=None, withheld=held[r["period"]])


def _gap(a: float, b: float) -> float:
    return abs(a - b) / max(abs(a), abs(b), 1e-9) * 100


def run(sections: Dict[str, dict], today: Optional[date] = None) -> dict:
    today = today or date.today()
    issues: List[dict] = []
    passed: List[str] = []

    def check(key: str, ok: bool, severity: str, message: str, **detail):
        if ok:
            passed.append(key)
        else:
            issues.append({"key": key, "severity": severity, "message": message, **detail})

    summary = sections.get("summary", {})
    yearly = sections.get("financials", {}).get("yearly", {})
    pl, bs = yearly.get("pl", {}), yearly.get("bs", {})
    quote = summary.get("quote", {})
    price = quote.get("price")
    is_bank = summary.get("dataQuality", {}).get("isBank")

    # ---- prices
    if price is not None:
        check("price_positive", price > 0, CRITICAL, "Share price is zero or negative.", value=price)
    daily = sections.get("price", {}).get("daily", {})
    closes, days = daily.get("c") or [], daily.get("t") or []
    if price and closes:
        gap = _gap(price, closes[-1])
        check("quote_matches_history", gap <= 20, WARNING,
              f"Live price differs from the last daily close by {gap:.1f}%.", value=round(gap, 2))
    if days:
        age = (today - parse_date(days[-1])).days
        check("price_fresh", age <= 7, WARNING, f"Latest daily price is {age} days old.", value=age)
        removed = len(daily.get("removedBadTicks") or [])
        check("few_bad_ticks", removed <= max(3, len(days) // 100), WARNING,
              f"{removed} bad price points were removed from the chart.", value=removed)

    # ---- accounting identities
    period, values = _aligned_latest(bs, "total_assets", "total_equity", "total_liabilities")
    if values:
        assets, equity, liabilities = values
        minority = _latest(bs, "minority_interest") or 0
        candidates = [_gap(assets, equity + liabilities), _gap(assets, equity + liabilities + minority)]
        gap = min(candidates)
        check("balance_sheet_balances", gap <= 2, CRITICAL if gap > 10 else WARNING,
              f"{period}: assets differ from equity + liabilities by {gap:.1f}%.", value=round(gap, 2), period=period)

    period, values = _aligned_latest(pl, "eps", "diluted_shares_cr", "net_profit")
    if values and values[2] > 0 and values[0] > 0:
        eps, shares, profit = values
        gap = _gap(eps * shares, profit)
        check("eps_matches_profit", gap <= 15, WARNING,
              f"{period}: EPS × shares differs from net profit by {gap:.1f}%.", value=round(gap, 2), period=period)

    # 26 Dec 2026 (task #938): the share counts the report holds, newest period end first: the latest quarter's diluted shares when that quarter
    # ends on or after the latest year's end, and the latest year's. After a large allotment since the last annual accounts the year's count is
    # stale while the market cap is right (probably RBL Bank's case; not confirmed from FinLit's data), and the whole report was refused. Never a
    # count worked back from the market cap (it would always agree). The verdict:
    #   - fine when every held count agrees within 25%;
    #   - a WARNING naming the counts otherwise, while any held count agrees within 60%: the latest quarter's count explaining a stale year's
    #     (the report is shown with the data note, as task #935's ex-day branch also does), or a quarterly cell that disagrees while the year's
    #     agrees (a quarterly cell is less reliable than the year's, so a company the year's count passes is never refused because of its quarter);
    #   - CRITICAL only when no held count and no bonus or split on record since explains the gap, which a unit slip (10x, 100x) never does against either count.
    counts = _share_counts(pl, (sections.get("financials", {}).get("quarterly", {}) or {}).get("pl", {}))
    market_cap = quote.get("marketCapCr")
    if price and counts and market_cap:
        gaps = [(_gap(price * c["sharesCr"], market_cap), c) for c in counts]
        newest_gap, newest = gaps[0]
        best_gap = min(g for g, _ in gaps)
        named = "; ".join(f"{c['sharesPeriod']} count ({c['sharesSource']}): {g:.1f}%" for g, c in gaps)
        # task #935, C5: a bonus or split since the newest held count makes that count the old one (a 2:1 bonus is 67% apart, a 10:1 split 90%)
        action = best_gap > 60 and _share_action_since(sections.get("events"), newest["sharesEnd"])
        severity = CRITICAL if best_gap > 60 and not action else WARNING
        # A 10x or 100x gap means a crore/lakh/rupee unit slip somewhere.
        explains = newest_gap <= 25 < max(g for g, _ in gaps)
        check("market_cap_consistent", max(g for g, _ in gaps) <= 25, severity,
              f"Price × shares differs from market cap ({named})." + (" The latest quarter's share count explains it." if explains else
                                                                               " A bonus or split since that count may explain it." if action else ""),
              value=round(newest_gap, 2), sharesPeriod=newest["sharesPeriod"],
              sharesCr=newest["sharesCr"], sharesSource=newest["sharesSource"],
              counts=[{**c, "gap": round(g, 2)} for g, c in gaps])

    # ---- statements present and plausible
    revenue = _latest(pl, "revenue")
    check("has_revenue", revenue is not None and (revenue > 0 or is_bank), WARNING, "No positive revenue in the latest year.")
    profit, income = _latest(pl, "net_profit"), _latest(pl, "total_income")
    if profit is not None and income:
        check("profit_below_income", profit <= income * 1.05 or profit < 0, WARNING,
              "Net profit is larger than total income (possible exceptional gain or parsing issue).")
    fy = summary.get("dataQuality", {}).get("fundamentalsAsOf")
    if fy and fy.startswith("FY"):
        fy_end = date(2000 + int(fy[2:]), 3, 31)
        months = (today.year - fy_end.year) * 12 + today.month - fy_end.month
        check("fundamentals_fresh", months <= 18, WARNING, f"Latest annual results are {fy} ({months} months old).", value=months)

    # ---- ratios and returns within believable ranges
    metrics = {m["key"]: m["value"] for m in summary.get("keyMetrics", [])}
    bounds = {"pe": (0, 1000), "pb": (0, 200), "dividend_yield": (0, 20), "roe": (-200, 200), "roce": (-200, 200),
              "dividend_payout": (0, 300), "debt_to_equity": (0, 50)}
    for key, (low, high) in bounds.items():
        value = metrics.get(key)
        if value is not None:
            check(f"range_{key}", low <= value <= high, WARNING, f"{key} = {value} is outside the believable range.", value=value)
    eps_years = [v for v in (pl.get("rows", {}).get("eps") or []) if v is not None]
    end_close = closes[-1] if closes else price
    for r in summary.get("returns", []):
        if r.get("dividend") is not None:
            # The current site showed 89% dividend return at every horizon; a real one is a few % a year.
            years = {"1M": 1 / 12, "3M": 0.25, "6M": 0.5, "1Y": 1, "2Y": 2, "3Y": 3, "5Y": 5}.get(r["period"], 1)
            if r["period"] == "Since listing" and r.get("from"):      # the whole time since the first trading day, not one year: a long-listed dividend payer adds up to far more than 15%
                try:
                    years = (today - date.fromisoformat(str(r["from"])[:10])).days / 365.25
                except ValueError:
                    pass
            ok = r["dividend"] <= 15 * max(years, 1)
            if not ok:
                # 14 Nov 2026: Chennai Petroleum (5Y 147%) and Coal India (5Y 81%) were refused their whole report although the figure is real: their shares
                # were cheap five years ago and they paid large dividends since. A figure over 15% a year still passes when the company's own earnings over the
                # same years could have paid it (dividends per share in the period at most 1.5 x the EPS of those years, plus one, added up).
                dps = _dividends_per_share(r, end_close)
                n = int(years) + 2 if years >= 1 else 2
                earned = sum(max(e, 0.0) for e in eps_years[-n:])
                ok = dps is not None and earned > 0 and dps <= 1.5 * earned
            # A figure that still fails is held back alone (the snapshot blanks that period's dividend, total and yearly rate with this reason); the rest
            # of the report is shown. It used to be critical and hid the whole report for one return figure.
            check(f"dividend_return_{r['period']}", ok, WARNING,
                  f"{r['period']} dividend return of {r['dividend']}% is not believable against the company's earnings, so it is not shown.",
                  value=r["dividend"], withhold=r["period"])

    # ---- composition data adds up
    holdings = sections.get("ownership", {}).get("latest") or []
    if holdings:
        total = sum(h.get("value") or 0 for h in holdings)
        check("shareholding_sums_to_100", abs(total - 100) <= 1.5, WARNING, f"Shareholding adds up to {total:.2f}%.", value=round(total, 2))
    segments = sections.get("segments", {}).get("latest") or []
    if segments:
        total = sum(s.get("sharePct") or 0 for s in segments)
        check("segments_sum_to_100", abs(total - 100) <= 1, WARNING, f"Segment shares add up to {total:.2f}%.", value=round(total, 2))

    critical = [i for i in issues if i["severity"] == CRITICAL]
    return {
        "status": "rejected" if critical else ("warnings" if issues else "ok"),
        "passed": len(passed),
        "total": len(passed) + len(issues),
        "issues": issues,
    }
