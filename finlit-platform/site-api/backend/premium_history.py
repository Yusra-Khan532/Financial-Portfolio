"""Own valuation history completed from the model's own prices and statements (model 3.6.22, owner, 15 December 2026).

LTM Ltd (LTIMindtree, NSE symbol LTM since its rename) showed "P/E vs sector (history unavailable)": the provider's daily P/E rows under the current
symbol held only 3 of the 8 quarter-ends the own-history median needs, although the company has traded since 2016. The model already holds six years
of closing prices and 14 quarters of results, so the missing quarter-ends are rebuilt from them:

  * P/E at a quarter end = the closing price on (or up to 10 days before) that date / the EPS of the four quarters ending there;
  * P/B at a half-year end (June, December) = the closing price / book value per share of the latest balance sheet before it
    (total equity / the share count the year's own profit and EPS imply).

Rebuilt figures only fill quarter-ends (half-year ends) the provider left empty, inside the same five years, and never replace a provider figure.
Two checks keep them honest:
  * a stock split or bonus shows as a step in the implied share count (EPS_SPLIT_BONUS_RATIOS); figures from before the latest step are not
    rebuilt, so price and EPS are always on the same share basis;
  * where the provider and a rebuilt figure exist for the same date, they must agree within CROSS_CHECK_TOLERANCE (median of the ratios);
    otherwise no rebuilt figure is used and the reason is recorded.
Pure functions, no I/O."""
import statistics
from datetime import timedelta

try:
    from .premium_model_config import EPS_SPLIT_BONUS_RATIOS, EPS_SPLIT_BONUS_TOLERANCE
except ImportError:
    from premium_model_config import EPS_SPLIT_BONUS_RATIOS, EPS_SPLIT_BONUS_TOLERANCE

PRICE_DAYS = 10                 # the provider rows' own rule: an observation within 10 days before the period end
CROSS_CHECK_TOLERANCE = 0.25    # rebuilt vs provider figure for the same date (median of the ratios)
HISTORY_DAYS = 366 * 5
BALANCE_DAYS = 190              # the balance sheet a half-year end uses: at most about six months older
SHARES_DAYS = 400               # the year whose profit and EPS give the share count: its end at most about 13 months before the balance sheet


def _step(before, after):
    """True when after / before is a common split or bonus ratio (or a reverse split)."""
    if not before or not after or before <= 0 or after <= 0:
        return False
    ratio = after / before
    return any(abs(ratio / k - 1) <= EPS_SPLIT_BONUS_TOLERANCE or abs(ratio * k - 1) <= EPS_SPLIT_BONUS_TOLERANCE for k in EPS_SPLIT_BONUS_RATIOS)


def close_on(prices, day, days=PRICE_DAYS):
    """The last close on or up to `days` before `day` ((date, close, volume) rows, oldest first); None when there is none."""
    best = None
    for d, close, _ in prices:
        if d > day:
            break
        if close is not None and close > 0 and (day - d).days <= days:
            best = close
    return best


def _qindex(day):
    return day.year * 4 + (day.month - 1) // 3


def quarter_pe(quarters, prices, as_of):
    """{(year, month): P/E} at quarter ends, from (end date, EPS, net profit) rows oldest first. Only positive P/E values are returned
    (a loss makes no P/E). Quarters before the latest split/bonus step and windows with a missing or non-consecutive quarter are skipped."""
    rows = sorted((q for q in quarters if q[0] is not None), key=lambda q: q[0])
    shares = [p / e if p is not None and e is not None and p > 0 and e > 0 else None for _, e, p in rows]
    cut = 0
    for i in range(1, len(rows)):
        if _step(shares[i - 1], shares[i]):
            cut = i
    out = {}
    for i in range(cut + 3, len(rows)):
        window = rows[i - 3:i + 1]
        if any(_qindex(window[j + 1][0]) - _qindex(window[j][0]) != 1 for j in range(3)) or any(e is None for _, e, _ in window):
            continue
        end = rows[i][0]
        if end > as_of or (as_of - end).days > HISTORY_DAYS or end.month not in (3, 6, 9, 12):
            continue
        ttm = sum(e for _, e, _ in window)
        price = close_on(prices, end)
        if ttm > 0 and price is not None:
            out[(end.year, end.month)] = price / ttm
    return out


def half_year_pb(balances, annual, prices, as_of):
    """{(year, month): P/B} at June and December ends. balances: [(date, total equity in crore)]; annual: [(year end, EPS, net profit in crore)].
    Book value per share = equity / (profit / EPS) of the latest year ending on or before the balance sheet. Half-years before the year that shows
    the latest split/bonus step are skipped."""
    years = sorted((y for y in annual if y[0] is not None), key=lambda y: y[0])
    implied = [(end, p / e) for end, e, p in years if p is not None and e is not None and p > 0 and e > 0]
    since = None
    for i in range(1, len(implied)):
        if _step(implied[i - 1][1], implied[i][1]):
            since = implied[i][0]
    sheets = sorted((b for b in balances if b[0] is not None and b[1] is not None and b[1] > 0), key=lambda b: b[0])
    out = {}
    for year in range(as_of.year - 5, as_of.year + 1):
        for month, day in ((6, 30), (12, 31)):
            end = type(as_of)(year, month, day)
            if end > as_of or (as_of - end).days > HISTORY_DAYS or (since is not None and end < since):
                continue
            sheet = next((b for b in reversed(sheets) if b[0] <= end and (end - b[0]).days <= BALANCE_DAYS), None)
            if sheet is None:
                continue
            count = next((s for d, s in reversed(implied) if d <= sheet[0] and (sheet[0] - d).days <= SHARES_DAYS), None)
            price = close_on(prices, end)
            if count and price is not None:
                out[(year, month)] = price / (sheet[1] / count)
    return out


def complete(provider, rebuilt):
    """provider and rebuilt: {(year, month): value}. Returns (merged, info): the provider's figures, plus rebuilt figures for the dates the provider left
    empty, unless the cross-check fails. info: providerCount, rebuiltCount (used), check ("agrees" / "disagrees" / "no common date"), checkRatio."""
    common = [rebuilt[k] / provider[k] for k in provider if k in rebuilt and provider[k] > 0]
    ratio = statistics.median(common) if common else None
    check = "no common date" if ratio is None else "agrees" if abs(ratio - 1) <= CROSS_CHECK_TOLERANCE else "disagrees"
    merged = dict(provider)
    used = 0
    if check != "disagrees":
        for key, value in rebuilt.items():
            if key not in merged:
                merged[key] = value
                used += 1
    return merged, {"providerCount": sum(1 for v in provider.values() if v > 0), "rebuiltCount": used, "check": check,
                    **({"checkRatio": round(ratio, 4)} if ratio is not None else {})}
