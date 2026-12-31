"""Launch pipeline L9 (task #675): daily data checks, each with its result in Console > Data health, beside the canary and the integrity audit.

Why: the canary compares a few fixed large companies with the provider they came from (FinEdge against FinEdge), corporate actions were covered by unit
tests only, and nobody checked that the dates a page shows agree with the stored data's own dates. These checks only READ: they never change a stored
figure, they report.

1. Twenty companies against a second source (`check_sources`). A fresh draw each day, seeded by the date (md5(symbol || date)), so a day's run can be
   repeated with --date. The second sources are ones the backend already reads; no new paid or keyed source:
     close         FinLit's stored close (price_daily) against the exchange's own close for the same day (daily_candles: NSE/BSE bhavcopy or Dhan
                   candles, loaded by the candles job). Tolerance CLOSE_TOL. On the latest day both hold, an adjusted and a raw close are the same.
     market cap    the market value FinLit shows (listing_quotes) against the exchange close times the diluted share count of the company's latest
                   annual accounts. Tolerance MCAP_TOL: share counts move with buybacks, ESOPs and fresh issues, and the two figures can be a day apart.
     quarter       the latest quarter's revenue and net profit on the company report (the financials snapshot) against Upstox's quarterly income
                   statement for the same quarter end, when the server holds an Upstox token. Tolerances REV_TOL and NP_TOL. What Upstox calls
                   revenue is TOTAL INCOME, other income included, so it is compared with our total income (27 Dec 2026: on the 22 latest years of 11
                   companies with large other income its "Total Revenue" was our total income every time, never our revenue). Without a token the line
                   says "not checked" and why.
     A close that differs and equals the exchange's LAST TRADE of that day says so ("last trade, not the close"): the day's NSE and BSE files are
     read again for it, only when a close differs (`explain_closes`).
2. Splits and bonuses end to end (`check_action`). For up to ACTION_SAMPLE companies whose stored corporate actions hold a split or a bonus in the last
   ACTION_YEARS years (the same date-seeded order):
     its size f    the stored ratio; without one (the provider sends none), the exchange's price jump, the share count or the adjusted dividend before
                   it (`known_factor`). The result says which; where none shows it, the action is "not checked" with the reason.
     price history FinLit's adjusted history must not jump across the ex-date (its ratio near 1), nor on a day near it. A stored jump close to f means
                   the history before the date was not adjusted.
     per share     EPS per rupee of profit is 1 / shares. Across the action the quarter before and the quarter after must agree (adjusted EPS); a ratio
                   close to f means the older EPS was not restated.
     the page      the company page's 52-week high, when the action is within the year, against the stored adjusted history's highest close: a high
                   close to f times the history's means the page shows an unadjusted figure.
   A date where the exchange's own closes jump by some other size is reported as "not checkable" (the stored date or ratio may be wrong). No jump at
   all is what an exchange history loaded again after the action shows (candles.py), and is fine.
3. "Last updated" consistency (`check_dates_company`, `check_dates_fund`), for the same twenty companies and twenty date-seeded funds:
     company page  its price date (dataQuality.priceAsOf) is a day FinLit holds a close for, never after the newest stored close, and the newest close
                   on or before the day the report was built; its fundamentals date matches the financials section; its build time matches the
                   stored snapshot time.
     sitemap       a company's lastmod (companies.updated_at) is never in the future; one older than its page's build by more than LASTMOD_STALE_DAYS
                   is amber (search stage S4 gives real lastmod dates).
     fund page     its NAV date (mf_schemes.nav_date) agrees with the end of the stored NAV history (mf_history.d1), the previous NAV is older, and the
                   returns' date is not after the NAV date.

4. The market value of EVERY company against the newest share count held (task #935, 26 Dec 2026): finlit/sharecheck.py, amber only.

Levels: green (nothing found), amber (a difference to look at, or a check that could not run), red (a figure or date that is wrong). A red result is
also raised as an admin alert by the supervisor (jobs/cli.py). The run is small: about 60 companies and funds, a few rows each, at most 2 Upstox calls a
company, a time limit, once a night (jobs/registry.py "data-checks").
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from . import settled_shares

log = logging.getLogger("finlit.datachecks")

META_LAST = "datachecks:last"
SAMPLE, FUND_SAMPLE, ACTION_SAMPLE = 20, 20, 20
KEEP = 100               # findings, and parts not checked, kept by name in each check's result
CLOSE_TOL, MCAP_TOL, REV_TOL, NP_TOL = 0.005, 0.10, 0.02, 0.05
ADJ_TOL = 0.15           # a ratio within 15% of 1 reads as "adjusted"; within 15% of f as "not adjusted"
MIN_FACTOR = 1.4         # a split or bonus smaller than this (e.g. 1:10 bonus, 1.1) cannot be told apart from a market move: not checked
FACTORS = (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 11.0, 15.0, 20.0, 50.0, 100.0)   # the usual sizes, for an action stored without its ratio
FALL_DAYS = 15           # days either side of the recorded date in which a fall of the action's size is taken for the action
ACTION_YEARS = 3
LASTMOD_STALE_DAYS = 7
NAV_GAP_DAYS = 4         # the page's NAV date may lead the stored history by a weekend and a holiday, no more
LEVELS = ("green", "amber", "red")
SHARE_BUDGET_S = 180.0    # check 4 starts no new batch of companies after this long, nor after the run's own limit
LABELS = {"sources": "Twenty companies against a second source", "actions": "Splits and bonuses end to end", "dates": "Last-updated dates agree",
          "closes": "Official closes, NSE against BSE"}
IST = timezone(timedelta(hours=5, minutes=30))


# ---------------------------------------------------------------- pure helpers

def _f(v: Any) -> Optional[float]:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def diff(ours: Optional[float], second: Optional[float]) -> Optional[float]:
    """|ours - second| / |second|, or None when either is missing or the second is 0."""
    if ours is None or second is None or second == 0:
        return None
    return abs(ours - second) / abs(second)


def action_factor(kind: str, ratio: Any) -> Optional[float]:
    """How many shares one becomes. A split 'a:b' (old face value to new, e.g. 10:2 or 1:5) is the larger over the smaller; a bonus 'a:b' (a new
    shares for every b held, e.g. 1:1) is (a + b) / b. None when the ratio cannot be read."""
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(ratio or ""))][:2]
    if len(nums) != 2 or min(nums) <= 0:
        return None
    if kind == "bonus":
        return (nums[0] + nums[1]) / nums[1]
    return max(nums) / min(nums)


def near(x: Optional[float], target: float, tol: float = ADJ_TOL) -> bool:
    return x is not None and target > 0 and abs(x - target) / target <= tol


def finding(check: str, symbol: str, field: str, level: str, message: str, ours: Any = None, second: Any = None, pct: Optional[float] = None) -> Dict[str, Any]:
    return {"check": check, "symbol": symbol, "field": field, "level": level, "message": message, "ours": ours, "second": second,
            "diffPercent": None if pct is None else round(pct * 100, 2)}


def latest_quarter(financials: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The newest quarter the company report shows: {periodEnd, revenue, totalIncome, netProfit} in Rs crore, from the financials section."""
    pl = ((financials or {}).get("quarterly") or {}).get("pl") or {}
    ends, rows = pl.get("periodEnds") or [], pl.get("rows") or {}
    rev, np_, tot = rows.get("revenue") or [], rows.get("net_profit") or [], rows.get("total_income") or []
    for i in range(len(ends) - 1, -1, -1):
        r = _f(rev[i]) if i < len(rev) else None
        n = _f(np_[i]) if i < len(np_) else None
        if r is not None or n is not None:
            return {"periodEnd": str(ends[i])[:10], "revenue": r, "totalIncome": _f(tot[i]) if i < len(tot) else None, "netProfit": n}
    return None


def latest_shares_cr(financials: Dict[str, Any]) -> Optional[float]:
    """The diluted share count (crore) of the latest annual accounts that state one."""
    pl = ((financials or {}).get("yearly") or {}).get("pl") or {}
    for v in reversed((pl.get("rows") or {}).get("diluted_shares_cr") or []):
        if _f(v):
            return _f(v)
    return None


def shares_of(sym: str, close: Optional[float], financials: Dict[str, Any]) -> Dict[str, Any]:
    """The count check 1 multiplies the exchange close by, and where it is from. Task #935: a count settled from the company's filing (none while it is
    being checked) goes before the annual accounts, which keep the count from before the bonus or split. Pure."""
    settled = settled_shares.count(sym, close)
    if settled:
        return {"shares_cr": settled[0], "shares_from": "the company's filing"}
    return {"shares_cr": latest_shares_cr(financials), "shares_from": "the annual accounts"}


# ---------------------------------------------------------------- check 1: second source

def check_sources(sym: str, v: Dict[str, Any], upstox: Optional[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Findings and the parts not checked (with why) for one company. `v` is company_view(); `upstox` is {periodEnd, totalIncome, netProfit} in crore,
    {"why": ...} when the second source could not answer, or None when no token is set."""
    out: List[Dict[str, Any]] = []
    skipped: List[str] = []
    ex = v.get("exchange")            # {"day", "close", "exch"}
    ours = v.get("stored_close_on")   # FinLit's close on the exchange row's day
    if not ex:
        skipped.append(f"{sym} close: the exchange's candles hold no close for it")
    elif ours is None:
        skipped.append(f"{sym} close: FinLit holds no close for {ex['day']}, the exchange's latest day")
    else:
        d = diff(ours, ex["close"])
        if d is not None and d > CLOSE_TOL:
            out.append(finding("sources", sym, "close", "red", f"{sym} close on {ex['day']}: FinLit ₹{ours:,.2f}, the exchange ({ex.get('exch') or 'NSE/BSE'}) "
                               f"₹{ex['close']:,.2f}, {d * 100:.2f}% apart (tolerance {CLOSE_TOL * 100:.1f}%)", ours, ex["close"], d))
            out[-1]["day"] = str(ex["day"])[:10]
    mcap, shares = v.get("market_cap"), v.get("shares_cr")
    if ex and mcap and shares:
        implied = ex["close"] * shares
        d = diff(mcap, implied)
        if d is not None and d > MCAP_TOL:
            out.append(finding("sources", sym, "marketCap", "amber", f"{sym} market cap: FinLit ₹{mcap:,.0f} Cr, the exchange close times the {shares:,.2f} crore shares of "
                               f"{v.get('shares_from') or 'the annual accounts'} ₹{implied:,.0f} Cr, {d * 100:.1f}% apart (tolerance {MCAP_TOL * 100:.0f}%)", mcap, round(implied, 2), d))
    elif ex:
        skipped.append(f"{sym} market cap: " + ("FinLit shows no market cap" if not mcap else "no share count in the annual accounts"))
    q = v.get("quarter")
    if upstox is None:
        skipped.append(f"{sym} quarter: no Upstox token on the server, so no second source for quarterly results")
    elif upstox.get("why"):
        skipped.append(f"{sym} quarter: {upstox['why']}")
    elif not q:
        skipped.append(f"{sym} quarter: the company report shows no quarter")
    elif upstox.get("periodEnd") != q["periodEnd"]:
        skipped.append(f"{sym} quarter: FinLit's latest is {q['periodEnd']}, the second source's {upstox.get('periodEnd')}")
    else:
        for field, tol, label in (("totalIncome", REV_TOL, "total income"), ("netProfit", NP_TOL, "net profit")):
            a, b = q.get(field), upstox.get(field)
            d = diff(a, b)
            if d is None:
                skipped.append(f"{sym} {label}: " + (f"the company report shows none for the quarter to {q['periodEnd']}" if a is None else "the second source sent none, or zero"))
            if d is not None and d > tol:
                out.append(finding("sources", sym, field, "red", f"{sym} {label}, quarter to {q['periodEnd']}: FinLit ₹{a:,.2f} Cr, Upstox ₹{b:,.2f} Cr, "
                                   f"{d * 100:.1f}% apart (tolerance {tol * 100:.0f}%)", a, b, d))
    return out, skipped


def explain_closes(findings: List[Dict[str, Any]], lasts: Dict[str, Dict[str, float]], codes: Dict[str, Dict[str, Any]]) -> None:
    """Adds to each close finding what kind of figure ours is, when the exchanges' own files tell: the last trade of the day. `lasts` is
    eod_bhav.last_trades(); `codes` {symbol: {"NSE": nse_code, "BSE": bse_code}}. Changes the findings in place."""
    for f in findings:
        if f["field"] != "close" or f["ours"] is None:
            continue
        for exch in ("NSE", "BSE"):
            last = (lasts.get(exch) or {}).get(str((codes.get(f["symbol"]) or {}).get(exch) or "").upper())
            if last is not None and abs(last - f["ours"]) < 0.005:
                f["message"] += f". Ours is {exch}'s last trade of that day, not the close"
                f["kind"] = "last trade, not the close"
                break


# ---------------------------------------------------------------- check 2: splits and bonuses

def simple_factor(x: Optional[float], tol: float) -> Optional[float]:
    """The usual split or bonus size `x` stands for (1.5, 2, 2.5, 3, 4, 5, 6, 10, ...), or None when it is near none of them."""
    if x is None or x < MIN_FACTOR:
        return None
    f = min(FACTORS, key=lambda k: abs(x / k - 1))
    return f if abs(x / f - 1) <= tol else None


def known_factor(act: Dict[str, Any], prices: Dict[str, Any]) -> Tuple[Optional[float], str]:
    """(how many shares one became, how that is known), or (None, why it is not). The provider sends a split or bonus without its ratio (all six looked at
    on 27 Dec 2026), so without one the size is taken from the first of these that shows it:
      price jump   the exchange's own closes fall by a usual size across the date
      share count  the diluted shares of the results on either side of the date
      dividend     what the provider divided the last dividend before the date by. It comes from the source of the history itself, so it gives the size
                   only; whether the history was adjusted is judged from the closes."""
    f = act.get("factor") or action_factor(act.get("type") or "", act.get("ratio"))
    if f is not None:
        return f, "the stored ratio"
    for key, tol, how in (("raw_jump", 0.08, "the exchange's price jump"), ("shares_jump", 0.05, "the share count"), ("dividend_factor", 0.02, "the adjusted dividend before it")):
        f = simple_factor(prices.get(key), tol)
        if f is not None:
            return f, how
    return None, "no ratio is stored, and neither the exchange's closes, the share count nor an earlier dividend shows its size"


def check_action(sym: str, act: Dict[str, Any], prices: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str]]:
    """(findings, the reason the action could not be checked, how its size is known). `act` is {date, type, ratio}; `prices` is action_view(): the stored
    and the exchange closes either side of the ex-date, the steepest one-day fall of the stored history near it, the EPS per profit and the share count
    of the quarters either side, the page's 52-week high and the history's highest close."""
    when = act.get("date")
    raw_b, raw_a = prices.get("raw_before"), prices.get("raw_after")
    st_b, st_a = prices.get("stored_before"), prices.get("stored_after")
    raw_jump = raw_b / raw_a if raw_b and raw_a else None
    f, how = known_factor(act, {**prices, "raw_jump": raw_jump})
    if f is None:
        return [], f"{sym} {act.get('type')} on {when}: {how}", None
    if f < MIN_FACTOR:
        return [], f"{sym} {act.get('type')} {act.get('ratio')} on {when}: a factor of {f:.2f} is too small to tell apart from a market move", None
    label = f"{sym} {act.get('type')}" + (f" {act['ratio']}" if act.get("ratio") else "") + f" on {when} ({f:g}x, from {how})"
    # the exchange's candles are loaded again, already adjusted, after an action (candles.py): then they show no fall, which is as good as the full one
    if raw_jump is not None and not near(raw_jump, f, 0.35) and not near(raw_jump, 1.0, 0.35):
        return [], f"{label}: the exchange's own closes moved {raw_jump:.2f}x, neither {f:g}x nor 1x (the stored date or ratio may be wrong)", None
    if not st_b or not st_a:
        return [], f"{label}: FinLit holds no close either side", None
    out: List[Dict[str, Any]] = []
    st_jump = st_b / st_a
    shown = f"the exchange's {raw_jump:.2f}x, " if raw_jump is not None else ""
    if near(st_jump, f) or not near(st_jump, 1.0, 0.35):
        out.append(finding("actions", sym, "priceHistory", "red", f"{label}: FinLit's price history jumps {st_jump:.2f}x across the date ({shown}"
                           f"near 1 when adjusted): the history before the date is not adjusted, or adjusted by another factor", round(st_jump, 3), round(f, 3)))
    else:
        fall = prices.get("steepest_fall") or {}
        if near(fall.get("jump"), f):      # adjusted on another day than the recorded one, or not at all and the date is wrong
            out.append(finding("actions", sym, "priceHistory", "red", f"{label}: FinLit's price history jumps {fall['jump']:.2f}x on {fall.get('day')}, near the "
                               "recorded date: it is not adjusted for the action", round(fall["jump"], 3), round(f, 3)))
    eb, ea = prices.get("eps_per_profit_before"), prices.get("eps_per_profit_after")
    if eb and ea:
        r = eb / ea
        if near(r, f):
            out.append(finding("actions", sym, "perShare", "red", f"{label}: EPS per rupee of profit is {r:.2f}x higher in the quarter before the date "
                               f"than after: the older EPS is not restated for the {f:.2f}x share count", round(r, 3), round(f, 3)))
    hi, hist_hi = prices.get("page_high52"), prices.get("history_high52")
    if prices.get("within_year") and hi and hist_hi:
        r = hi / hist_hi
        if near(r, f):
            out.append(finding("actions", sym, "page52wHigh", "red", f"{label}: the company page's 52-week high ₹{hi:,.2f} is {r:.2f}x the adjusted "
                               f"history's highest close ₹{hist_hi:,.2f}: the page shows an unadjusted high", hi, hist_hi))
    return out, None, f"{f:g}x from {how}"


# ---------------------------------------------------------------- check 3: dates

def _day(v: Any) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.astimezone(IST).date() if v.tzinfo else v.date()
    if isinstance(v, date):
        return v
    s = str(v)
    try:
        if "T" in s or " " in s.strip():
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return d.astimezone(IST).date() if d.tzinfo else d.date()
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def check_dates_company(sym: str, v: Dict[str, Any], today: date) -> List[Dict[str, Any]]:
    """`v` holds the summary snapshot (its page dates), the stored snapshot time, the newest stored closes and the sitemap's lastmod."""
    out: List[Dict[str, Any]] = []
    summ = v.get("summary") or {}
    dq = summ.get("dataQuality") or {}
    built_stored = v.get("summary_at")
    shown = _day(dq.get("priceAsOf"))
    newest = v.get("newest_close_day")
    as_built = v.get("close_day_at_build")
    if shown and newest and shown > newest:
        out.append(finding("dates", sym, "priceAsOf", "red", f"{sym}: the page's price date {shown} is after FinLit's newest stored close ({newest})", str(shown), str(newest)))
    elif shown and as_built and shown != as_built:
        out.append(finding("dates", sym, "priceAsOf", "amber", f"{sym}: the page's price date {shown} is not the newest close stored when the page was built ({as_built})",
                           str(shown), str(as_built)))
    fy_page, fy_fin = dq.get("fundamentalsAsOf"), v.get("financials_fy")
    if fy_page and fy_fin and str(fy_page) != str(fy_fin):
        out.append(finding("dates", sym, "fundamentalsAsOf", "red", f"{sym}: the page's fundamentals date {fy_page} differs from its financials section's {fy_fin}", fy_page, fy_fin))
    gen = _day((summ.get("meta") or {}).get("generatedAt"))
    if gen and built_stored and gen != _day(built_stored):
        out.append(finding("dates", sym, "generatedAt", "amber", f"{sym}: the page says it was built on {gen}, the stored report on {_day(built_stored)}", str(gen), str(_day(built_stored))))
    lastmod = _day(v.get("lastmod"))
    if lastmod and lastmod > today:
        out.append(finding("dates", sym, "sitemapLastmod", "red", f"{sym}: the sitemap's lastmod {lastmod} is in the future", str(lastmod), str(today)))
    elif lastmod and built_stored and (_day(built_stored) - lastmod).days > LASTMOD_STALE_DAYS:
        out.append(finding("dates", sym, "sitemapLastmod", "amber", f"{sym}: the sitemap's lastmod {lastmod} is {(_day(built_stored) - lastmod).days} days older than "
                           f"the page ({_day(built_stored)})", str(lastmod), str(_day(built_stored))))
    return out


def check_dates_fund(code: int, r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """`r` is one mf_schemes row with its history's last day (d1)."""
    out: List[Dict[str, Any]] = []
    name = f"fund {code}"
    nav, d1, prev, ret = _day(r.get("nav_date")), _day(r.get("d1")), _day(r.get("prev_date")), _day(r.get("metrics_date"))
    if nav and d1 and d1 > nav:
        out.append(finding("dates", name, "navDate", "red", f"{name}: the page's NAV date {nav} is older than its stored NAV history ({d1})", str(nav), str(d1)))
    elif nav and d1 and (nav - d1).days > NAV_GAP_DAYS:
        out.append(finding("dates", name, "navDate", "amber", f"{name}: the NAV history ends {d1}, {(nav - d1).days} days before the page's NAV date {nav}", str(nav), str(d1)))
    if nav and prev and prev >= nav:
        out.append(finding("dates", name, "prevDate", "red", f"{name}: the previous NAV's date {prev} is not before the NAV date {nav}", str(prev), str(nav)))
    if nav and ret and ret > nav:
        out.append(finding("dates", name, "returnsDate", "red", f"{name}: the returns are dated {ret}, after the NAV date {nav}", str(ret), str(nav)))
    return out


def summarise(key: str, checked: int, findings: List[Dict[str, Any]], skipped: List[str]) -> Dict[str, Any]:
    level = max((f["level"] for f in findings), key=LEVELS.index, default="green")
    if level == "green" and checked == 0:
        level = "amber"                     # nothing could be checked: that is itself worth a look
    bad = len({f["symbol"] for f in findings})
    msg = (f"{checked} checked, nothing found" if not findings else f"{checked} checked, {bad} with a difference") + (f"; {len(skipped)} parts not checked" if skipped else "")
    return {"key": key, "label": LABELS[key], "level": level, "checked": checked, "bad": bad, "message": msg,
            "findings": findings[:KEEP], "notChecked": skipped[:KEEP], "examples": [f["message"] for f in findings[:3]]}


def overall(checks: List[Dict[str, Any]]) -> str:
    return max((c["level"] for c in checks), key=LEVELS.index, default="green")


# ---------------------------------------------------------------- reading the database (read-only)

SAMPLE_SQL = ("SELECT c.symbol, c.name FROM companies c WHERE EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') "
              "ORDER BY md5(c.symbol || $1) LIMIT $2")
FUND_SQL = ("SELECT s.code, s.nav_date, s.prev_date, s.metrics_date, h.d1 FROM mf_schemes s LEFT JOIN mf_history h ON h.code = s.code "
            "WHERE s.active ORDER BY md5(s.code::text || $1) LIMIT $2")
ACTION_SQL = ("SELECT symbol FROM snapshots WHERE section = 'events' AND body ~ '\"type\":\\s*\"(split|bonus)\"' "
              "GROUP BY symbol ORDER BY md5(symbol || $1) LIMIT $2")


def _json(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return None


async def _section(conn, sym: str, section: str) -> Tuple[Optional[dict], Optional[datetime]]:
    r = await conn.fetchrow("SELECT body, generated_at FROM snapshots WHERE symbol = $1 AND section = $2 ORDER BY (statement = 'consolidated') DESC LIMIT 1", sym, section)
    return (_json(r["body"]), r["generated_at"]) if r else (None, None)


async def company_view(conn, sym: str) -> Dict[str, Any]:
    summ, summ_at = await _section(conn, sym, "summary")
    fin, _ = await _section(conn, sym, "financials")
    ex = await conn.fetchrow("SELECT day, close, exch FROM daily_candles WHERE symbol = $1 ORDER BY day DESC LIMIT 1", sym)
    stored_on = await conn.fetchval("SELECT close FROM price_daily WHERE symbol = $1 AND day = $2", sym, ex["day"]) if ex else None
    newest = await conn.fetchval("SELECT max(day) FROM price_daily WHERE symbol = $1", sym)
    at_build = await conn.fetchval("SELECT max(day) FROM price_daily WHERE symbol = $1 AND day <= $2", sym, _day(summ_at)) if summ_at else None
    lq = await conn.fetchrow("SELECT market_cap FROM listing_quotes WHERE symbol = $1", sym)
    lastmod = await conn.fetchval("SELECT updated_at FROM companies WHERE symbol = $1", sym)
    fy = (((fin or {}).get("yearly") or {}).get("pl") or {}).get("periods") or []
    return {"summary": summ or {}, "summary_at": summ_at, "exchange": {"day": ex["day"], "close": float(ex["close"]), "exch": ex["exch"]} if ex else None,
            "stored_close_on": _f(stored_on), "newest_close_day": newest, "close_day_at_build": at_build,
            "market_cap": _f(lq["market_cap"]) if lq else None, **shares_of(sym, float(ex["close"]) if ex else None, fin or {}), "quarter": latest_quarter(fin or {}),
            "financials_fy": fy[-1] if fy else None, "lastmod": lastmod}


def recent_actions(events: Any, today: date) -> List[Dict[str, Any]]:
    """Splits and bonuses of the last ACTION_YEARS years, at least five days old (so the exchange holds closes after the date), newest first."""
    out = []
    for a in (events or {}).get("actions") or []:
        d = _day(a.get("date")) if isinstance(a, dict) else None
        if d and a.get("type") in ("split", "bonus") and today - timedelta(days=365 * ACTION_YEARS) <= d <= today - timedelta(days=5):
            out.append({"date": d.isoformat(), "type": a["type"], "ratio": a.get("ratio")})
    days: Dict[str, List[Dict[str, Any]]] = {}
    for a in sorted(out, key=lambda x: x["date"], reverse=True):
        days.setdefault(a["date"], []).append(a)
    return [_one_day(v) for v in days.values()]


def _one_day(acts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A bonus and a split on one day (Bajaj Finance, 16 Jun 2025) move the price once: one action, its factor the product when every ratio is stored."""
    if len(acts) == 1:
        return acts[0]
    f: Optional[float] = 1.0
    for a in acts:
        x = action_factor(a["type"], a.get("ratio"))
        f = f * x if f is not None and x is not None else None
    return {"date": acts[0]["date"], "type": " and ".join(sorted({a["type"] for a in acts})), "ratio": None, "factor": f}


def dividend_factor(events: Any, when: date) -> Optional[float]:
    """What the provider divided the last dividend before `when` by, over what it divided the first one from `when` on by (later actions). None without
    a dividend before `when`, and when a later split or bonus cannot be told apart from this one."""
    acts = [(d, a) for a in (events or {}).get("actions") or [] if isinstance(a, dict) for d in [_day(a.get("date"))] if d]
    divs = sorted((d, x / y) for d, a in acts if str(a.get("type") or "").endswith("dividend")
                  for x, y in [(_f(a.get("amount")), _f(a.get("adjustedAmount")))] if x and y and x > 0 and y > 0)
    before, after = [k for d, k in divs if d < when], [(d, k) for d, k in divs if d >= when]
    changes = sorted(d for d, a in acts if a.get("type") in ("split", "bonus") and d != when)
    last = max((d for d, _ in divs if d < when), default=None)
    if last is None or any(last <= d < when for d in changes):        # another action lies between that dividend and this one
        return None
    if any(d > when and not (after and after[0][0] < d) for d in changes):
        return None
    return before[-1] / (after[0][1] if after else 1.0)


def share_jump(fin: Dict[str, Any], when: date) -> Optional[float]:
    """Diluted shares of the first quarter ending on or after `when` over those of the last quarter before it. Near 1 when the older counts are restated."""
    pl = ((fin or {}).get("quarterly") or {}).get("pl") or {}
    vals = [(d, _f(v)) for e, v in zip(pl.get("periodEnds") or [], (pl.get("rows") or {}).get("diluted_shares_cr") or []) for d in [_day(e)] if d]
    before = next((v for d, v in reversed(vals) if d < when and v), None)
    after = next((v for d, v in vals if d >= when and v), None)
    return after / before if before and after else None


def eps_per_profit(fin: Dict[str, Any], when: date) -> Tuple[Optional[float], Optional[float]]:
    """EPS / net profit of the last quarter ending before `when` and of the first ending on or after it (both profits positive), else None."""
    pl = ((fin or {}).get("quarterly") or {}).get("pl") or {}
    ends, rows = pl.get("periodEnds") or [], pl.get("rows") or {}
    eps, np_ = rows.get("eps") or [], rows.get("net_profit") or []
    vals = []
    for i, e in enumerate(ends):
        d, a, b = _day(e), _f(eps[i]) if i < len(eps) else None, _f(np_[i]) if i < len(np_) else None
        vals.append((d, a / b if a is not None and b and b > 0 and a > 0 else None))
    before = next((x for d, x in reversed(vals) if d and d < when and x), None)
    after = next((x for d, x in vals if d and d >= when and x), None)
    return before, after


def steepest_fall(closes: List[Tuple[date, float]]) -> Optional[Dict[str, Any]]:
    """The largest close-to-close fall of a run of days, as {day, jump}: jump is the earlier close over the later one."""
    falls = [{"day": b[0].isoformat(), "jump": a[1] / b[1]} for a, b in zip(closes, closes[1:]) if a[1] and b[1]]
    return max(falls, key=lambda x: x["jump"], default=None)


async def action_view(conn, sym: str, act: Dict[str, Any], fin: Dict[str, Any], summ: Dict[str, Any], today: date, events: Any = None) -> Dict[str, Any]:
    when = date.fromisoformat(act["date"])
    raw_b = await conn.fetchval("SELECT close FROM daily_candles WHERE symbol = $1 AND day < $2 ORDER BY day DESC LIMIT 1", sym, when)
    raw_a = await conn.fetchval("SELECT close FROM daily_candles WHERE symbol = $1 AND day >= $2 ORDER BY day LIMIT 1", sym, when)
    st_b = await conn.fetchval("SELECT close FROM price_daily WHERE symbol = $1 AND day < $2 ORDER BY day DESC LIMIT 1", sym, when)
    st_a = await conn.fetchval("SELECT close FROM price_daily WHERE symbol = $1 AND day >= $2 ORDER BY day LIMIT 1", sym, when)
    hist_hi = await conn.fetchval("SELECT max(close) FROM price_daily WHERE symbol = $1 AND day > $2", sym, today - timedelta(days=365))
    around = await conn.fetch("SELECT day, close FROM price_daily WHERE symbol = $1 AND day BETWEEN $2 AND $3 ORDER BY day", sym,
                              when - timedelta(days=FALL_DAYS), when + timedelta(days=FALL_DAYS))
    eb, ea = eps_per_profit(fin, when)
    return {"steepest_fall": steepest_fall([(r["day"], _f(r["close"]) or 0.0) for r in around]), "shares_jump": share_jump(fin, when),
            "dividend_factor": dividend_factor(events, when),
            "raw_before": _f(raw_b), "raw_after": _f(raw_a), "stored_before": _f(st_b), "stored_after": _f(st_a),
            "eps_per_profit_before": eb, "eps_per_profit_after": ea, "page_high52": _f(((summ or {}).get("range52") or {}).get("high")),
            "history_high52": _f(hist_hi), "within_year": when > today - timedelta(days=365)}


# ---------------------------------------------------------------- the second source for quarters (Upstox, when a token is set)

async def upstox_quarter(client: Any, sym: str, name: Optional[str], isin: Optional[str], statement: str = "consolidated") -> Dict[str, Any]:
    """{periodEnd, totalIncome, netProfit} (Rs crore; what Upstox calls revenue is total income) of Upstox's newest quarter, or {"why": ...}. At most two calls (search, statement), or three when the
    company publishes standalone accounts only."""
    from .upstox import CRORE, income_rows
    try:
        inst = await client.resolve(sym, [name] if name else [], isin)
        if not inst:
            return {"why": "the second source does not list this company under the same ISIN, code or name"}
        rows = income_rows(await client.statement(inst["isin"], "income-statement", statement, "quarterly"))
        if not rows and statement == "consolidated":
            rows = income_rows(await client.statement(inst["isin"], "income-statement", "standalone", "quarterly"))
        if not rows:
            return {"why": "the second source sent no quarterly results"}
        r = rows[-1]
        total, np_ = _f(r.get("income")), _f(r.get("profitLossForPeriod"))   # upstox.income_rows stores its "revenue" as what it is (#944)
        return {"periodEnd": str(r["period_end"])[:10], "totalIncome": total / CRORE if total is not None else None, "netProfit": np_ / CRORE if np_ is not None else None}
    except Exception as exc:   # a refused token or a timeout: this company's quarter is not checked tonight, and the line says why
        return {"why": f"the second source did not answer ({type(exc).__name__})"}


# ---------------------------------------------------------------- the run

async def run(store: Any, upstox: Any = None, day: Optional[date] = None, budget_s: float = 360.0) -> Dict[str, Any]:
    """All four checks; stored in mf_meta (META_LAST) for Console > Data health. `upstox` is an UpstoxClient with a token, or None."""
    t0 = time.monotonic()
    now = datetime.now(timezone.utc)
    today = day or now.astimezone(IST).date()
    seed = today.isoformat()
    src_find: List[Dict[str, Any]] = []
    src_skip: List[str] = []
    date_find: List[Dict[str, Any]] = []
    act_find: List[Dict[str, Any]] = []
    act_skip: List[str] = []
    act_how: List[str] = []
    src_n = date_n = act_n = 0
    stopped = False
    async with store.pool.acquire() as conn:
        companies = [(r["symbol"], r["name"]) for r in await conn.fetch(SAMPLE_SQL, seed, SAMPLE)]
        isins = {r["symbol"]: r["isin"] for r in await conn.fetch("SELECT symbol, isin FROM company_classification WHERE symbol = ANY($1::text[])", [s for s, _ in companies])}
        for sym, name in companies:
            if time.monotonic() - t0 > budget_s:
                stopped = True
                break
            v = await company_view(conn, sym)
            up = None
            if upstox is not None and getattr(upstox, "enabled", False):
                stmt = ((v["summary"].get("dataQuality") or {}).get("statement")) or "consolidated"
                up = await upstox_quarter(upstox, sym, name, isins.get(sym), stmt)
            f, s = check_sources(sym, v, up)
            src_find += f
            src_skip += s
            src_n += 1
            date_find += check_dates_company(sym, v, today)
            date_n += 1
        for r in await conn.fetch(FUND_SQL, seed, FUND_SAMPLE):
            date_find += check_dates_fund(r["code"], dict(r))
            date_n += 1
        for (sym,) in [(r["symbol"],) for r in await conn.fetch(ACTION_SQL, seed, ACTION_SAMPLE)]:
            if time.monotonic() - t0 > budget_s:
                stopped = True
                break
            events, _ = await _section(conn, sym, "events")
            acts = recent_actions(events, today)
            if not acts:
                continue
            fin, _ = await _section(conn, sym, "financials")
            summ, _ = await _section(conn, sym, "summary")
            for act in acts[:2]:
                f, why, how = check_action(sym, act, await action_view(conn, sym, act, fin or {}, summ or {}, today, events))
                act_find += f
                if why:
                    act_skip.append(why)
                else:
                    act_n += 1
                    act_how.append(f"{sym} {act['type']} on {act['date']}: {how}")
    await _name_last_trades(store, src_find)
    checks = [summarise("sources", src_n, src_find, src_skip), summarise("actions", act_n, act_find, act_skip), summarise("dates", date_n, date_find, [])]
    if act_how:
        checks[1]["howKnown"] = act_how[:KEEP]
        kinds = Counter(x.rsplit("x from ", 1)[1] for x in act_how)
        checks[1]["message"] += "; sizes known from " + ", ".join(f"{k} ({n})" for k, n in kinds.most_common())
    checks.append(await _share_counts(store, today, min(SHARE_BUDGET_S, max(0.0, budget_s - (time.monotonic() - t0)))))
    checks.append(await _closes_apart(store))
    result = {"at": now.isoformat(), "date": seed, "level": overall(checks), "checks": checks, "stoppedAtLimit": stopped,
              "secondSource": "Upstox quarterly results" if upstox is not None and getattr(upstox, "enabled", False) else None,
              "seconds": round(time.monotonic() - t0, 1), "readOnly": True}
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO mf_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()",
                           META_LAST, json.dumps(result, default=str))
    return result


async def _name_last_trades(store: Any, findings: List[Dict[str, Any]]) -> None:
    """explain_closes with the files of each day a close differed on (at most two days, two files a day). A failure only loses the explanation."""
    closes = [f for f in findings if f["field"] == "close"]
    if not closes:
        return
    from . import eod_bhav
    try:
        async with store.pool.acquire() as conn:
            codes = {r["symbol"]: {"NSE": r["nse_code"], "BSE": r["bse_code"]} for r in await conn.fetch(
                "SELECT symbol, nse_code, bse_code FROM companies WHERE symbol = ANY($1::text[])", [f["symbol"] for f in closes])}
        for d in sorted({f["day"] for f in closes}, reverse=True)[:2]:
            explain_closes([f for f in closes if f["day"] == d], await asyncio.wait_for(eod_bhav.last_trades(date.fromisoformat(d)), 60), codes)
    except Exception:   # noqa: BLE001
        log.exception("the closes that differ were not explained")


def closes_apart(note: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Check 5 (task #942), from what the end-of-day files said (eod_bhav.APART_KEY): the companies whose official closes at NSE and BSE differ by over 5%.
    Over 25% a person looks: a wrong code would show another company's price, and the page keeps the price it held. Pure."""
    rows = (note or {}).get("rows") or []
    found = []
    for sym, nse, bse, nv, bv in rows:
        d = bse / nse - 1
        found.append(finding("closes", sym, "close", "amber" if abs(d) > 0.25 else "green", f"{sym} close on {note['day']}: NSE ₹{nse:,.2f} ({nv or 0:,} shares traded), "       # type: ignore[index]
                             f"BSE ₹{bse:,.2f} ({bv or 0:,}), {d * 100:+.1f}%. FinLit shows NSE's.", nse, bse, d))
    wide = sum(f["level"] == "amber" for f in found)
    msg = "no end-of-day file of both exchanges in the last days" if note is None else f"{len(rows)} companies' closes differ by over 5% between NSE and BSE on {note['day']}, {wide} by over 25%"
    return {"key": "closes", "label": LABELS["closes"], "level": "amber" if wide or note is None else "green", "checked": len(rows), "bad": wide, "message": msg,
            "findings": found[:40], "notChecked": [], "examples": [f["message"] for f in found[:3]]}


async def _closes_apart(store: Any) -> Dict[str, Any]:
    from .eod_bhav import APART_KEY
    try:
        raw = await store.redis.get(APART_KEY)
        return closes_apart(json.loads(raw) if raw else None)
    except Exception:
        log.exception("the closes of the two exchanges could not be compared")
        return closes_apart(None)


async def _share_counts(store: Any, today: date, budget_s: float) -> Dict[str, Any]:
    """Check 4 (task #935). It never takes the other checks' results with it: a failure is its own amber line, and keeps what was known before."""
    from . import sharecheck
    prev = next((c for c in ((await last_result(store.pool)) or {}).get("checks") or [] if c.get("key") == sharecheck.KEY), None)
    try:
        async with store.pool.acquire() as conn:
            return await sharecheck.run(conn, today, prev, budget_s)
    except Exception as exc:
        log.exception("the share count check did not run")
        return {**(prev or {"findings": [], "checked": 0, "bad": 0, "examples": []}), "key": sharecheck.KEY, "label": sharecheck.LABEL, "level": "amber",
                "message": f"could not run tonight ({type(exc).__name__}); what is listed is from the last run", "notChecked": []}


async def last_result(pool) -> Optional[dict]:
    """The stored result for the admin panel; None if the checks have never run or the table is missing."""
    try:
        async with pool.acquire() as conn:
            return _json(await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", META_LAST))
    except Exception:   # fresh database: show nothing rather than fail the whole panel
        return None


def alert_text(result: Dict[str, Any]) -> str:
    """The admin alert: the red findings first, at most six."""
    reds = [f["message"] for c in result.get("checks") or [] for f in c.get("findings") or [] if f.get("level") == "red"]
    return " | ".join(reds[:6])
