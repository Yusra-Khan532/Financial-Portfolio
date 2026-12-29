"""Task #754 (deep sector reports, pilot): the fact file a deep report is written from.

    python scripts/deep_report_facts.py <doc_id> [--base https://finlitventures.com] [--top 25] [--out ../docs/learn-deep/facts]

For one industry doc of FinLit Learn it collects, from FinLit's own public data (no other site):
  - every company FinLit classifies in that NSE industry (/api/screener/universe): size, valuation, returns, ratios;
  - the quarterly results of the largest `--top` companies (/api/stocks/<symbol>/financials): the last five quarters and five years;
  - the sums, medians, shares and growth rates a report quotes, worked out here so the writer copies a figure instead of computing it;
  - the text of the doc's current Quick view and Full report (the team's analyst-written pack v44: dated official figures and company statements).
Task #766 (the team's comparison of 18 Dec 2026) added, so a writer never has to guess a basis or a sum:
  - `measures`: what each results line means for this industry (a bank's revenue is its interest earned; other and total income are given beside
    it), from finlit/learn/measures.py;
  - `pe_ttm` per company (market value ÷ the last four quarters' profit attributable to shareholders, from the stored financials, the formula the
    nightly figures use) and `aggregate.pe_stored_differs` (where the screener's stored P/E differs by more than 2%: task #770);
  - `aggregate.split`: the industry by NSE's basic industry, with a "Not classified" row, adding up to the total;
  - `aggregate.overlap`: the companies left out of every sum because another listed company of the industry already includes them;
  - `--prices-from <old facts>`: the companies and prices of the day a report was written, with today's results.
Each figure carries the period it belongs to. A deep report may quote a number only if it appears in this file (scripts/deep_report_audit.py
checks it). Read-only: GET requests to the public site, one a second.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

UA = "FinLit-deep-report-facts/1.0"


PACE_S = 15.0            # the builder's own pace: at most one call to the live site every 15 s (--pace; all sessions, 21 Dec 13:16Z)
_LAST = [0.0]


_SLEEP: List[Any] = [None]    # the wait fetch_json was given, used by `get`'s pace (tests pass their own)


def pace(sleep: Any = None, clock: Any = None) -> None:
    """Waits until PACE_S has passed since the builder's last call to the live site (every call, the retries included, goes through here)."""
    sleep, clock = sleep or time.sleep, clock or time.monotonic
    wait = PACE_S - (clock() - _LAST[0])
    if _LAST[0] and wait > 0:
        sleep(wait)
    _LAST[0] = clock()


def get(base: str, path: str, tries: int = 3) -> Any:
    for i in range(tries):
        pace(_SLEEP[0])
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:   # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    return None


def inr(v: Optional[float], dec: int = 0) -> Optional[str]:
    """Indian grouping: 1,33,940 (crore figures), 2 decimals at most."""
    if v is None:
        return None
    neg = v < 0
    s = f"{abs(v):.{dec}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = head + "," + tail
    return ("−" if neg else "") + whole + ("." + frac if frac else "")


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0 or (b < 0):
        return None
    return round((a / b - 1) * 100, 1)


def med(xs: List[Optional[float]]) -> Optional[float]:
    v = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(v), 1) if v else None


def plain(h: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", h or ""))
    return re.sub(r"\s+", " ", t).strip()


def pack_text(doc_id: str) -> Dict[str, Any]:
    from finlit.learn import pack
    out = {}
    for view in ("quick", "full"):
        d = pack.team_doc(doc_id, view)       # task #777: the team's own text, never the deep report that replaced it
        if not d:
            continue
        out[view] = {"as_of": d.get("as_of"), "sections": [{"key": s["key"], "title": s["title"], "lead": plain(s.get("lead") or ""),
                                                             "text": plain(s.get("body_html") or "")} for s in d["sections"]]}
    return out


NOT_SPLIT = "Not classified"


def split_of(companies: List[Dict[str, Any]], industry: str, by: str = "basic_industry") -> Optional[Dict[str, Any]]:
    """Task #766 (point 3: "41 listed banks" over a split of 19+12+9): the group's split by the next level of NSE's classification down (task
    #776, learn/groups.SPLIT: a macro sector by sector, a sector by industry, an industry by basic industry, from FinLit's classification
    table), from the same companies the total counts, so the rows always add up to it. A company without that level (blank, or the group's own
    name) is in a "Not classified" row. None when fewer than two labels split the group."""
    from finlit.learn import figures
    field = {"sector": "cls_sector", "industry": "cls_industry", "basic_industry": "basic_industry"}[by]
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for c in companies:
        # only a blank label is "Not classified": NSE reuses a name across levels (sector and industry "Construction", industry and basic
        # industry "Cement & Cement Products"), and such a label is a real part of the split (A3 batch 1: Industrials lost Construction)
        lab = (c.get(field) or "").strip()
        groups.setdefault(lab or NOT_SPLIT, []).append(c)
    real = [k for k in groups if k != NOT_SPLIT]
    if len(real) < 2:
        return None
    from finlit.learn import measures
    summed = {c["symbol"] for c in measures.counted(companies)}     # task #776: values and shares leave out a company inside another's results
    total = sum(c.get("market_cap") or 0 for c in companies if c["symbol"] in summed)
    rows = []

    def value(cs):
        return sum(c.get("market_cap") or 0 for c in cs if c["symbol"] in summed)
    for lab in sorted(real, key=lambda k: -value(groups[k])) + ([NOT_SPLIT] if NOT_SPLIT in groups else []):
        cs = groups[lab]
        v = value(cs)
        big = [c for c in cs if (c.get("market_cap") or 0) >= figures.BIG_CR]
        rows.append({"label": lab, "companies": len(cs), "value_cr": round(v), "value_text": inr(v), "share_of_value_pct": round(100 * v / total, 1) if total else None,
                     "median_pe_ttm": med([c.get("pe_ttm") for c in big]), "with_pe_ttm": sum(1 for c in big if c.get("pe_ttm") is not None),
                     "symbols": [c["symbol"] for c in cs], "left_out_of_value": [c["symbol"] for c in cs if c["symbol"] not in summed]})
    assert sum(r["companies"] for r in rows) == len(companies)
    return {"by": f"NSE's {by.replace('_', ' ')} (FinLit's classification table)", "total": len(companies), "rows": rows,
            "rule": "The rows add up to the total. A table or sentence splitting the industry uses these rows, the 'Not classified' one included."}


MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}


def apart(a: str, b: str, months: int) -> bool:
    """Are two quarter labels ("Sep 2025", "Sep 2026") exactly `months` apart? False when either cannot be read."""
    try:
        (ma, ya), (mb, yb) = (str(a).split()[:2]), (str(b).split()[:2])
        return (int(yb) * 12 + MONTHS[mb[:3]]) - (int(ya) * 12 + MONTHS[ma[:3]]) == months
    except Exception:   # noqa: BLE001
        return False


def classify(base: str, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
    """Task #776: NSE's four levels of each company from FinLit's classification table (/api/taxonomy/companies, 200 a call), the table the
    nightly figures read, so the fact file and the night count the same companies."""
    out: Dict[str, Dict[str, Any]] = {}
    for i in range(0, len(symbols), 200):
        time.sleep(0.5)
        got = get(base, "/api/taxonomy/companies?symbols=" + urllib.parse.quote(",".join(symbols[i:i + 200]), safe=","))
        out.update(got.get("companies") or {})
    return out


class FetchFailed(Exception):
    """A call that did not answer (429, a 5xx, a timeout, a broken connection, a reply that is not JSON) after its tries: never an empty answer."""


class FactBuildFailed(SystemExit):
    """The fact file is not written: companies whose results could not be fetched (named), so no sum or median is ever made without them."""


RATE_WAIT_S = 900.0      # after a 429: at least 15 minutes (longer when the server says so in Retry-After); still at most 3 tries
RETRY_WAIT_S = 5.0       # after a 5xx, a timeout or a broken reply: at least this long, more each try


def fetch_json(base: str, path: str, tries: int = 3, sleep: Any = None) -> Optional[Any]:
    """For #789: one GET told apart three ways. A reply is returned; a 404 is an answer ("nothing here", None); a 429, a 5xx, a timeout, a
    broken connection or a reply that is not JSON is a failure, tried again after a wait (a 429: at least RATE_WAIT_S or the server's
    Retry-After; else RETRY_WAIT_S more each try), at most `tries` times, then FetchFailed. Never loosens the callers' own pace."""
    sleep = sleep or time.sleep
    _SLEEP[0] = sleep
    why = ""
    for i in range(tries):
        wait = RETRY_WAIT_S * (i + 1)
        try:
            return get(base, path, tries=1)                  # the module's `get` (paced): a runner that wraps it (A3-auto's) is obeyed
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            why = f"HTTP {exc.code}"
            if exc.code == 429:
                try:
                    wait = max(RATE_WAIT_S, float(exc.headers.get("Retry-After") or 0))
                except (TypeError, ValueError, AttributeError):
                    wait = RATE_WAIT_S
            elif exc.code < 500:
                raise FetchFailed(why) from None             # a refusal (400, 401, 403): asking again would not change it
        except ValueError:
            why = "a reply that is not JSON"
        except (urllib.error.URLError, OSError) as exc:      # a timeout or a broken connection; anything else (a runner's refusal) goes up
            why = type(exc).__name__
        if i < tries - 1:
            sleep(wait)
    raise FetchFailed(why)




def _stored(got: Any) -> Optional[bool]:
    """The single route's answer: True when it holds the statements, False when it says they are not ready ("busy", "preparing", "queued", or no
    statements at all), None for an empty answer (nothing to give: a real "no results")."""
    if not got:
        return None
    if isinstance(got, dict) and (got.get("quarterly") or got.get("yearly")):
        return True
    return False


SINGLE_ROUTE = False     # single-company calls (/api/stocks/<symbol>/financials) are off: the sessions share one address, and the site's build
                         # queue allows 30 an hour per address (the coordinator, 21 Dec 13:55Z); --single-route turns them on


def fetch_financials(base: str, symbols: List[str], prepare: List[str], sleep: Any = None,
                     single_route: Optional[bool] = None) -> Dict[str, Any]:
    """The stored financials of many companies, as a dict (the shape A3-auto's runner, finlit/world/offload/deep_writer.py, reads): the first
    part of fetch_financials_all."""
    return fetch_financials_all(base, symbols, prepare, sleep=sleep, single_route=single_route)[0]


def fetch_financials_all(base: str, symbols: List[str], prepare: List[str], sleep: Any = None,
                         single_route: Optional[bool] = None) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, str]]:
    """The stored financials (consolidated, as /api/stocks/<symbol>/financials serves them) of many companies: one batch call per 150 (stored
    copies only, nothing prepared); only with --single-route (off: the site's build queue allows 30 single-company calls an hour per address),
    the single route for every company the batch left out, the `prepare` companies (the largest) first.
    For #789: returns (financials, failed, not_stored). A company whose call failed after its tries is in `failed` with the reason (the build
    then writes nothing); a company the single route says is not ready ("busy", not stored at build time) is in `not_stored`, named in the fact
    file, never treated as having no results; only an empty answer (a 404 or nothing) is a real "no results"."""
    sleep = sleep or time.sleep
    out: Dict[str, Any] = {}
    failed: Dict[str, str] = {}
    not_stored: Dict[str, str] = {}
    for i in range(0, len(symbols), 150):
        part = symbols[i:i + 150]
        try:
            got = fetch_json(base, "/api/batch/stocks/financials?symbols=" + urllib.parse.quote(",".join(part), safe=","), sleep=sleep) or {}
            out.update({k: v for k, v in (got.get("items") or {}).items() if v})
            # C2 (on #2179): the site's own lender flag (summary iqInputs.lender) beside the items, {"lenders": {SYMBOL: {"lender": bool, ...}}};
            # copied onto the company's financials, where lender_by reads it first
            for k, v in (got.get("lenders") or {}).items():
                if isinstance(v, dict) and isinstance(v.get("lender"), bool) and isinstance(out.get(k), dict):
                    out[k] = dict(out[k], lender=v["lender"])
        except FetchFailed as exc:
            failed.update({s: f"the batch call failed: {exc}" for s in part})
    rest = [s for s in dict.fromkeys(list(prepare) + list(symbols)) if s not in out and s not in failed]
    if not (SINGLE_ROUTE if single_route is None else single_route):
        for sym in rest:            # no single-company call: a company the batch left out is named, never counted as having no results
            not_stored[sym] = "not in FinLit's stored copies when the file was built (single-company calls are off)"
        return _guarded(out), failed, not_stored
    for sym in rest:
        try:
            got = fetch_json(base, f"/api/stocks/{urllib.parse.quote(sym, safe='')}/financials", sleep=sleep)
        except FetchFailed as exc:
            failed[sym] = f"its results call failed: {exc}"
            continue
        failed.pop(sym, None)
        st = _stored(got)
        if st:
            out[sym] = got
        elif st is False:
            not_stored[sym] = ("not stored at build time: FinLit's copy of its statements was being prepared "
                               f"({(got or {}).get('status') or 'no statements in the answer'})")
    return _guarded(out), {s: w for s, w in failed.items() if s not in out}, not_stored


def _guarded(out: Dict[str, Any]) -> Dict[str, Any]:
    """Task #907: a period whose figures equal an earlier period's is blank with its reason, also when the site read is older than the check (the
    route serves it guarded since #907); no quarter, growth rate or four-quarter profit below is worked out from it."""
    from finlit.normalize.duplicates import guard_financials
    from finlit.normalize import sanity

    def both(f: Dict[str, Any]) -> Dict[str, Any]:
        f = guard_financials(f)[0]
        # 22 Dec 2026: and a likely unit slip either way (IMPAL's Apr-Jun 2026 at 1/100), as the route serves it since this change
        for part in ("yearly", "quarterly"):
            t = (f.get(part) or {}).get("pl") if isinstance(f.get(part), dict) else None
            if isinstance(t, dict):
                g = sanity.guard_pl(t)[0]
                if g is not t:
                    f = {**f, part: {**f[part], "pl": g}}
        y = f.get("yearly") if isinstance(f.get("yearly"), dict) else None
        if y and isinstance(y.get("bs"), dict):   # and rule 4: a balance-sheet year in the wrong unit
            b = sanity.guard_bs(y["bs"], y.get("pl"))[0]
            if b is not y["bs"]:
                f = {**f, "yearly": {**y, "bs": b}}
        return f
    return {k: (both(v) if isinstance(v, dict) and not v.get("error") else v) for k, v in out.items()}


STANDALONE_RULE = ("These companies' results are their STANDALONE statements: FinLit uses the standalone set when a company has no consolidated "
                   "statements, or its consolidated ones stop a year or more earlier (finedge.stale_reason). A company's consolidated results (its "
                   "subsidiaries, a business sold through a subsidiary) can differ: say 'standalone' when quoting them, and never set one beside a "
                   "consolidated figure from a filing.")


def basis_of(f: Any) -> Optional[str]:
    """22 Dec 2026 (A3-odd-2, Kaya: a standalone FY25 loss set against the consolidated filing): the basis of one company's stored figures
    ("consolidated" or "standalone", from the route's meta), or None when it is not given."""
    return ((f or {}).get("meta") or {}).get("statement") or None if isinstance(f, dict) else None


def standalone_basis(companies: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The aggregate's note of the companies whose results are standalone: {} when there are none."""
    stand = [c["symbol"] for c in companies if c.get("basis") == "standalone"]
    return {"standalone_basis": stand, "standalone_basis_rule": STANDALONE_RULE} if stand else {}


def blanked_periods(f: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The periods shown blank in one company's financials (task #907), as the facts file names them."""
    from finlit.normalize.duplicates import blanked_of
    return [{k: b.get(k) for k in ("table", "period", "sameAs", "reason")} for b in blanked_of(f)]


# For the coordinator's launch fix (22 Dec 2026, found by A3-odd-2: 243 lender operating margins of 67-97% in 7 reports): a lender other than a
# bank is a lender too. The site's own test (summary iqInputs.lender, normalize/statements.is_bank: interest earned at least half of revenue) is
# read from the stored financials when they carry it ("lender", or meta.lender); no public batch route carries it yet (checked 22 Dec 2026), so
# until then a company is a lender when its NSE industry is Banks or its NSE basic industry is one whose companies lend. Investment Company,
# Holding Company and Other Financial Services are mixed (some lend, some hold shares or broke), so they are never marked by name alone.
LENDER_BASIC = ("Non Banking Financial Company (NBFC)", "Housing Finance Company", "Financial Institution", "Microfinance Institutions")


def lender_by(c: Dict[str, Any], f: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Why a company counts as a lender (its operating profit after interest, its margin over total income), or None. Pure: tested."""
    from finlit.learn import measures
    f = f or {}
    own = f.get("lender") if isinstance(f.get("lender"), bool) else (f.get("meta") or {}).get("lender")
    if isinstance(own, bool):
        return "FinLit's own lender test (interest earned at least half of revenue)" if own else None
    if measures.is_lender(c.get("cls_industry") or ""):
        return "NSE industry: " + (c.get("cls_industry") or "")
    if (c.get("basic_industry") or "") in LENDER_BASIC:
        return "NSE basic industry: " + c["basic_industry"]
    return None


def margin(num: Optional[float], base: Optional[float]) -> Optional[float]:
    """An operating margin, % to one place, on the site's own rule (analytics/derived._latest_ratio): none without a figure, on a zero base, or on a
    negative revenue or total income ("not meaningful with negative revenue"). Pure: tested."""
    if num is None or not base or base < 0:
        return None
    return round(100 * num / base, 1)


STATEMENT_YEARS = 5


# the capex plausibility rule (A3-odd's, adopted by the coordinator on 22 Dec 2026 so the builder and every writer use one rule; refined the same
# day): a stored capex is not the company's when, with both the year-end fixed assets and capital work in progress stored, it is larger than
# their sum by ASSET_MARGIN_CR or more; where either is not stored (a builder's plant under construction then sits outside fixed assets), the
# fallback is capex larger than the year's revenue; and capex of 0, or under ZERO_SHARE of the investing outflow while that outflow is over
# ZERO_SHARE of revenue, is not stated. "Capex above revenue" is no general test: renewable builders spend more than a year's revenue
# (Adani Green, NTPC Green, Acme, SJVN, KPI Green, GIPCL). The net investing outflow is net of investment sales, so it is no test either.
ZERO_SHARE = 0.01
ASSET_MARGIN_CR = 10.0
DAYS_MIN_REVENUE_CR = 1.0     # C2, 22 Dec 2026 (GLOBUSCON FY24: revenue 0.04 against receivables 9.53 gave 86,688 days): no days under ₹1 Cr revenue
DAYS_MAX = 3650               # a balance above ten years of revenue is no trade working capital (NKIND: receivables 1,620 against revenue 12-20)


def _month(d: Any) -> Optional[str]:
    return str(d)[5:7] if d and len(str(d)) >= 7 else None


def statements_of(f: Dict[str, Any], lender: bool) -> Optional[Dict[str, Any]]:
    """The coordinator, 21 Dec 2026 (the owner's depth rule): one company's stored yearly balance sheet and cash flow, the last five years, as
    FinLit's own financials serve them (/api/batch/stocks/financials, consolidated; the same tables the company page shows, ₹ crore, a period
    blank with its reason when task #907 found it copied), so a report can quote working capital, cash conversion, capex and debt from the fact
    file. Plus a few figures worked out here from those rows only, each named for what it is: capex as a share of revenue, and (not for a
    lender, whose cash flow and balance sheet are its deposits and loans) cash conversion (cash from operations / net profit), net debt against
    cash only (borrowings less cash) and receivable and inventory days. None when nothing is stored.

    Guards (A3-odd's dry run, 21 Dec 2026), each withheld figure blank with its reason in `withheld`:
      - the capex plausibility rule (above the function): capex larger than the year-end fixed assets plus CWIP (both stored), or, where
        either is not stored, than revenue, is not the company's (HEROMOTOCO FY26, MPHASIS, SUMICHEM, BERGEPAINT FY26); capex of 0, or under
        1% of an investing outflow over 1% of revenue, is not stated, never zero (OIL FY26, SONACOMS FY22): capex, free cash flow and
        capex/revenue withheld for that year;
      - a year whose end month differs from the company's usual year end is a changed or partial period (SIEMENS: Sep then Mar): named in
        `periods`, and its revenue-based ratios (capex/revenue, receivable and inventory days) withheld;
      - a missing borrowings row is borrowings not stated, never zero: no net debt for that year, with the reason."""
    yr = f.get("yearly") or {}
    out: Dict[str, Any] = {}
    for key, name in (("bs", "balance_sheet"), ("cf", "cash_flow")):
        t = yr.get(key) or {}
        per, rows = (t.get("periods") or [])[-STATEMENT_YEARS:], t.get("rows") or {}
        if not per:
            continue
        n = len(per)
        out[name] = {"years": per, "year_ends": (t.get("periodEnds") or [])[-n:] or None,
                     "rows": {k: [round(x, 1) if isinstance(x, (int, float)) else None for x in (v or [])[-n:]] for k, v in rows.items() if v}}
    if not out:
        return None
    pl = yr.get("pl") or {}
    pyears, prow = pl.get("periods") or [], pl.get("rows") or {}

    def series(table: str, key: str, years: List[str]) -> List[Optional[float]]:
        if table == "pl":
            at = {y: v for y, v in zip(pyears, prow.get(key) or [])}
        else:
            t = out.get(table) or {}
            at = dict(zip(t.get("years") or [], (t.get("rows") or {}).get(key) or []))
        return [at.get(y) for y in years]

    main = out.get("cash_flow") or out.get("balance_sheet")
    years = main["years"]
    withheld: List[Dict[str, str]] = []

    def withhold(table: str, row: str, y: str, why: str) -> None:
        t = out.get(table) or {}
        vals = (t.get("rows") or {}).get(row)
        if vals and y in t.get("years", []):
            vals[t["years"].index(y)] = None
        withheld.append({"table": table, "row": row, "year": y, "reason": why})

    # changed or partial periods: a year end in another month than the company's usual one
    ends = main.get("year_ends") or []
    months = [m for m in (_month(e) for e in ends) if m]
    usual = max(set(months), key=months.count) if months else None
    odd: Dict[str, str] = {}
    for y, e in zip(years, ends):
        if usual and _month(e) and _month(e) != usual:
            odd[y] = (f"{y} ends on {e}, not in the company's usual year-end month ({usual}): a changed or partial period, never compared as a "
                      f"full fiscal year")
    periods = [{"year": y, "end": e, "changed": y in odd} for y, e in zip(years, ends)] if ends else []

    # capex guards: the plausibility rule above
    cfo, npf, rev = series("cash_flow", "operating", years), series("pl", "net_profit", years), series("pl", "revenue", years)
    capex, inv_cf = series("cash_flow", "capex", years), series("cash_flow", "investing", years)
    fa, cw = series("balance_sheet", "fixed_assets", years), series("balance_sheet", "cwip", years)
    for k, (y, c, r, iv, a_, w_) in enumerate(zip(years, capex, rev, inv_cf, fa, cw)):
        if c is None:
            continue
        out_flow = abs(iv) if (iv is not None and iv < 0) else 0.0
        why = None
        if a_ is not None and w_ is not None:
            if abs(c) > a_ + w_ and abs(c) - (a_ + w_) >= ASSET_MARGIN_CR:
                why = f"capex {abs(c):,.1f} is larger than the year-end fixed assets plus capital work in progress {a_ + w_:,.1f}: not the company's capex as stored"
        elif r and r > 0 and abs(c) > r:
            why = (f"capex {abs(c):,.1f} is larger than the year's revenue {r:,.1f} (fixed assets or capital work in progress not stored, so the "
                   f"revenue test applies): not the company's capex as stored")
        if why is None and r and r > 0 and out_flow > ZERO_SHARE * r and abs(c) < ZERO_SHARE * out_flow:
            why = f"capex is stored as {abs(c):,.1f} beside an investing outflow of {out_flow:,.1f}: not stated, never zero"
        if why:
            capex[k] = None
            withhold("cash_flow", "capex", y, why)
            withhold("cash_flow", "free_cash_flow", y, "free cash flow is worked from that capex: " + why)

    worked: Dict[str, Any] = {"years": years, "rule": "worked out here from the stored rows above only (FinLit's statements), never estimated"}
    if not lender:                  # a lender's cash from operations moves with its deposits and loans: no "cash conversion" for it
        worked["cash_conversion_pct"] = [round(100 * c / p_, 1) if (c is not None and p_ and p_ > 0) else None for c, p_ in zip(cfo, npf)]
    # the coordinator, 21 Dec 2026: the company's finance costs (its stored P&L line) and its effective tax rate (tax over profit before tax),
    # each year; no rate where profit before tax is nil or a loss, or the tax is a credit (negative): the reason is named instead
    fin_c = series("pl", "finance_costs", years)
    worked["finance_costs"] = [round(x, 1) if x is not None else None for x in fin_c]
    tax, pbt = series("pl", "tax", years), series("pl", "profit_before_tax", years)
    etr, etr_why = [], []
    for y, t, b_ in zip(years, tax, pbt):
        if t is None or b_ is None:
            etr.append(None)
            etr_why.append(f"{y}: tax or profit before tax not in the stored statements")
        elif b_ <= 0:
            etr.append(None)
            etr_why.append(f"{y}: no tax rate, profit before tax was nil or a loss")
        elif t < 0:
            etr.append(None)
            etr_why.append(f"{y}: no tax rate, the tax line is a credit")
        else:
            etr.append(round(100 * t / b_, 1))
    worked["effective_tax_rate_pct"] = etr
    if etr_why:
        worked["effective_tax_rate_blank"] = etr_why
    worked["capex_to_revenue_pct"] = [round(100 * abs(x) / r, 1) if (x is not None and r and r > 0 and y not in odd) else None
                                      for y, x, r in zip(years, capex, rev)]
    if not lender and "balance_sheet" in out:
        bor, cash = series("balance_sheet", "borrowings", years), series("balance_sheet", "cash", years)
        rec, inv = series("balance_sheet", "receivables", years), series("balance_sheet", "inventories", years)
        nd = []
        for y, b, c in zip(years, bor, cash):
            if b is None:
                nd.append(None)
                withheld.append({"table": "worked_out", "row": "net_debt_cash_only", "year": y,
                                 "reason": "borrowings are not stated in the stored balance sheet: not zero, so no net debt"})
            else:
                nd.append(round(b - c, 1) if c is not None else None)
        # FinLit's stored balance sheet holds cash, not current investments, so this is net debt against cash only, and named so
        worked["net_debt_cash_only"] = nd
        def days(bal: List[Optional[float]], row: str) -> List[Optional[int]]:
            got: List[Optional[int]] = []
            for y, x, r in zip(years, bal, rev):
                if x is None or r is None or y in odd:
                    got.append(None)
                elif r < DAYS_MIN_REVENUE_CR:
                    got.append(None)
                    withheld.append({"table": "worked_out", "row": row, "year": y, "reason": "revenue under ₹1 Cr: days not meaningful"})
                elif 365 * x / r > DAYS_MAX:
                    got.append(None)
                    withheld.append({"table": "worked_out", "row": row, "year": y,
                                     "reason": f"the balance {x:,.1f} is more than ten years of the year's revenue {r:,.1f}: not trade working "
                                               f"capital, days not meaningful"})
                else:
                    got.append(round(365 * x / r))
            return got
        worked["receivable_days"] = days(rec, "receivable_days")
        worked["inventory_days"] = days(inv, "inventory_days")
    for y, why in odd.items():
        withheld.append({"table": "worked_out", "row": "revenue ratios", "year": y, "reason": why})
    out["worked_out"] = worked
    if periods:
        out["periods"] = periods
    if withheld:
        out["withheld"] = withheld
    out["source"] = "FinLit's stored financials (/api/batch/stocks/financials, consolidated), ₹ crore, fiscal years"
    return out


def q_rows(f: Dict[str, Any]) -> Any:
    q = ((f.get("quarterly") or {}).get("pl") or {})
    return q.get("periods") or [], q.get("rows") or {}


KPI_KEY = {"Banks": "banks", "Cement & Cement Products": "cement", "IT - Software": "it", "Pharmaceuticals & Biotechnology": "pharma",
           "Automobiles": "autos"}      # task #763's industries (finlit/ask/kpis.py INDUSTRY)


def registry_kpis(base: str, name: str, symbols: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """Task #887 (UPGRADE-PLAN.md L1a): the Industry KPI registry's per-company table (public, /api/kpi-registry/industry/<slug>): every listed
    company of the industry or basic industry, five quarters, each figure with its document, page and line, each blank with its reason. None when
    the registry does not cover the industry (or the route is not live yet), so the older source is used."""
    from finlit.kpireg import registry as kreg
    from finlit.kpireg import report as krep
    if kreg.find(name) is None:
        return None
    path = f"/api/kpi-registry/industry/{kreg.slug(name)}"
    try:
        body = get(base, path, tries=1)
    except Exception:   # noqa: BLE001 - not live yet: the older source
        return None
    return krep.fact_block(body, base + path, symbols)


def ops_kpis(base: str, name: str, symbols: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """Task #887 (A14): for an industry the KPI registry does not cover, each company's operating figures (installed capacity, production, sales
    volume, capacity utilisation) read by rules from its own annual report or presentation (/api/kpi-registry/ops/industry/<slug>, public), in
    the shape of the registry's `companies` rows. None when the route answers nothing (not live yet, or the group is unknown)."""
    from finlit.kpireg import registry as kreg
    path = f"/api/kpi-registry/ops/industry/{kreg.slug(name)}"
    try:
        body = get(base, path, tries=1)
    except Exception:   # noqa: BLE001 - not live yet: the older status stands
        return None
    rows = [c for c in body.get("companies") or [] if symbols is None or c.get("symbol") in symbols]
    return {"status": "ok" if rows else "no values read yet", "source": base + path, "reader": body.get("reader"),
            "measures": body.get("measures") or [], "companies": rows, "rule": body.get("rule")}


def kpis_of(base: str, industry: str, level: str = "industry", symbols: Optional[List[str]] = None, group: Optional[str] = None) -> Dict[str, Any]:
    """Task #766 (the comparison's items 1 and 6): each company's operating figures from its own filings, as task #763 keeps them (each value with
    its document, page and quote). Never worked out here; when FinLit cannot give them yet, the reason is recorded so the writer says so.
    Task #887: an industry the KPI registry covers takes its table (its basic industry's, for a sub-industry report: `group`)."""
    if level in ("macro", "sector"):
        return {"status": f"not at the {level} level: the KPIs from filings are read per industry (task #763); the industry reports carry them"}
    reg = registry_kpis(base, group if level == "sub" and group else industry, symbols)
    if reg is not None:
        return reg
    key = KPI_KEY.get(industry)
    if not key:
        ops = ops_kpis(base, group if level == "sub" and group else industry, symbols)
        if ops is not None:
            return ops
        return {"status": "no KPI list for this industry yet (task #763 covers banks, cement, IT, pharma and autos)"}
    try:
        got = get(base, f"/api/kpis/industry/{key}", tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: /api/kpis/industry/{key} answered {exc.code} (task #763 not live, or the route needs a sign-in)"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    rows = [c for c in (got.get("companies") or []) if c.get("values") and (symbols is None or c.get("symbol") in symbols)]
    return {"status": "ok" if rows else "no values read yet", "source": f"{base}/api/kpis/industry/{key}", "measures": got.get("measures") or [],
            "companies": rows, "rule": "Each figure is the company's own, from the document and page given with it; quote it with its period and source."}


# the coordinator, 21 Dec 2026: the industry's own input or output price series among those FinLit stores (/api/macro: Brent, natural gas,
# copper, aluminium), one code table, each with why; an industry not here gets none (its main input is not a series FinLit stores: coal,
# petcoke, steel, natural rubber), never a guess. Keyed by NSE industry or basic industry (a sub-industry report's group value).
COMMODITIES: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "Oil": (("brent_d", "output: the crude these companies produce is priced off Brent"),),
    "Petroleum Products": (("brent_d", "input: crude oil is the refiners' raw material"),),
    "Refineries & Marketing": (("brent_d", "input: crude oil is the refiners' raw material"),),
    "Gas": (("natgas_m", "the natural gas these companies transmit, distribute and sell"),),
    "Fertilizers & Agrochemicals": (("natgas_m", "input: natural gas is the feedstock for ammonia and urea"),),
    "Chemicals & Petrochemicals": (("brent_d", "input: petrochemical feedstocks come from crude oil"),),
    "Non - Ferrous Metals": (("aluminium_m", "output: aluminium producers sell at its price"), ("copper_m", "output: copper producers sell at its price")),
    "Diversified Metals": (("aluminium_m", "output: aluminium is among these companies' metals"), ("copper_m", "output: copper is among these companies' metals")),
    "Aluminium": (("aluminium_m", "output: these companies sell aluminium at its price"),),
    "Copper": (("copper_m", "output: these companies sell copper at its price"),),
    "Aluminium, Copper & Zinc Products": (("aluminium_m", "input: aluminium is the metal these products are made from"),
                                          ("copper_m", "input: copper is the metal these products are made from")),
    "Paints": (("brent_d", "input: paint resins and solvents are crude derivatives"),),
    "Airline": (("brent_d", "input: jet fuel is priced off crude oil"),),
}
RATE_SERIES = ("usdinr", "repo", "real_rate", "fx_reserves", "credit_yoy")


def _year_ago(points: List[List[Any]], latest: str) -> Optional[List[Any]]:
    """The point a year before `latest` (YYYY-MM-DD): the same month a year earlier for a monthly series, else the last point on or before that
    day; None when the series does not reach back."""
    want = f"{int(latest[:4]) - 1}{latest[4:]}"
    same = [p for p in points if p[0][:7] == want[:7]]
    if same:
        return same[-1]
    back = [p for p in points if p[0] <= want]
    return back[-1] if back else None


def macro_of(base: str, level: str, value: str, industry: Optional[str] = None) -> Dict[str, Any]:
    """The coordinator, 21 Dec 2026 (currency and rates; energy and inputs): the rupee, the repo rate, the real rate, the reserves and credit
    growth, and the group's own commodity series (COMMODITIES), each with its latest value, date, period, source and the value a year before,
    as FinLit's macro page serves them (/api/macro). Worked out here only: the change over the year (points for a rate, % for a level)."""
    path = "/api/macro"
    try:
        got = get(base, path, tries=1)
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}", "source": base + path}
    series = got.get("series") or {}
    want = [(k, "rates") for k in RATE_SERIES]
    inputs = COMMODITIES.get(value) or (COMMODITIES.get(industry or "") if level == "sub" else None) or ()
    want += [(k, why) for k, why in inputs]
    out: Dict[str, Any] = {}
    for key, why in want:
        sr = series.get(key) or {}
        pts = [p for p in sr.get("points") or [] if isinstance(p, list) and len(p) == 2 and isinstance(p[1], (int, float))]
        if not pts:
            continue
        last, ago = pts[-1], _year_ago(pts, pts[-1][0])
        e = {"label": sr.get("label"), "unit": sr.get("unit"), "source": sr.get("source"), "source_url": sr.get("sourceUrl"),
             "latest": {"date": last[0], "value": last[1]}, "year_ago": {"date": ago[0], "value": ago[1]} if ago else None}
        if ago:
            if (sr.get("unit") or "") in ("%", "pp"):          # a rate or a spread: the change in points, never a percent of a percent
                e["change_pp"] = round(last[1] - ago[1], 2)
            elif ago[1]:
                e["change_pct"] = round(100 * (last[1] - ago[1]) / abs(ago[1]), 1)
        if why != "rates":
            e["why"] = why
        out[key] = e
    if not out:
        return {"status": "no series in FinLit's macro data yet", "source": base + path}
    return {"status": "ok", "source": base + path, "as_of": got.get("updatedAt"), "series": out,
            "inputs": [k for k, _ in inputs], "rule": "Each value is the series' own on its date; the change is worked out here from the two "
            "dated points shown. A commodity is listed only where COMMODITIES names it for this group, with why."}


def schemes_of(base: str, level: str, value: str, industry: Optional[str] = None) -> Dict[str, Any]:
    """The coordinator, 21 Dec 2026: the central schemes that touch the group, from FinLit's scheme table (/api/schemes, the gov-schemes job:
    official releases): each with its ministry, what it pays for, and its outlay and period only with the release that states them."""
    path = "/api/schemes"
    try:
        got = get(base, path, tries=1)
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}", "source": base + path}
    names = {x.lower() for x in (value, industry) if x}
    rows = [s_ for s_ in got.get("schemes") or [] if any(n in i.lower() or i.lower() in n for i in s_.get("industries") or [] for n in names)]
    if not rows:
        st = got.get("status") or {}
        why = ("FinLit's scheme table is empty (the gov-schemes job has read no release yet)" if not st.get("schemes") else
               "no central scheme in FinLit's scheme table names this group's industry")
        return {"status": why, "source": base + path}
    keep = []
    for s_ in rows:
        e = {k: s_.get(k) for k in ("key", "name", "ministry", "what", "industries")}
        if s_.get("outlayCrore") is not None and s_.get("outlaySource"):
            e["outlay_cr"], e["outlay_source"] = s_["outlayCrore"], s_["outlaySource"]
        if s_.get("period") and s_.get("periodSource"):
            e["period"], e["period_source"] = s_["period"], s_["periodSource"]
        e["releases"] = s_.get("releases") or []
        keep.append(e)
    return {"status": "ok", "source": base + path, "schemes": keep,
            "rule": "An outlay or a period is quoted only with the release that states it (outlay_source, period_source)."}


def ownership_of(base: str, level: str, name: str, companies: List[Dict[str, Any]], as_of: Optional[str]) -> Dict[str, Any]:
    """Task #888 (UPGRADE-PLAN.md L1): the group's ownership and pledges (/api/industry-facts/ownership): each company's promoter, FII, DII and
    retail holdings and promoter pledge in the last two quarters, the counts that rose and fell, the medians; plus, worked out here, the
    holdings weighted by market value with this fact file's prices (`weighted`), over the companies with both quarters. When FinLit cannot give
    them, the reason is recorded so the writer says so."""
    path = f"/api/industry-facts/ownership?level={urllib.parse.quote(level)}&name={urllib.parse.quote(name)}"
    try:
        got = get(base, path, tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: {path} answered {exc.code}"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    if not got.get("companies"):
        return {"status": got.get("why") or "no shareholding filings in FinLit's data for this group yet", "source": base + path}
    return {"status": "ok", "source": base + path, **got, "weighted": weighted_holdings(got, companies, as_of)}


def weighted_holdings(got: Dict[str, Any], companies: List[Dict[str, Any]], as_of: Optional[str]) -> Dict[str, Any]:
    """The group's holdings weighted by each company's market value (this fact file's prices), at both quarters, over the companies with both
    figures and a market value; the companies left out are counted. Pure: tested."""
    mcap = {c["symbol"]: c.get("market_cap") for c in companies if c.get("market_cap")}
    out: Dict[str, Any] = {"basis": f"weighted by market value at the prices of {as_of or 'this fact file'} (the same weights for both quarters), "
                                    f"over the companies with both quarters' figures", "from": got.get("from"), "to": got.get("to")}
    for h in ("promoter", "fii", "dii", "public"):
        num_a = num_b = den = 0.0
        used = 0
        for c in got.get("companies") or []:
            x = (c.get("holders") or {}).get(h) or {}
            w = mcap.get(c["symbol"])
            if x.get("from") is None or x.get("to") is None or not w:
                continue
            num_a += w * x["from"]
            num_b += w * x["to"]
            den += w
            used += 1
        out[h] = ({"from": round(num_a / den, 2), "to": round(num_b / den, 2), "change": round((num_b - num_a) / den, 2), "companies": used}
                  if den else {"why": "no company with both quarters and a market value"})
    return out


def fpi_flows_of(base: str, level: str, name: str, companies: List[Dict[str, Any]], fortnights: int = 6) -> Dict[str, Any]:
    """Task #888 (UPGRADE-PLAN.md L1), step b: foreign portfolio investors' net buying of the group's sector, from NSDL's fortnightly sector
    report (/api/flows/sectors). NSDL reports by the exchanges' 22 sectors (NSE's sector names), never by industry: an industry or sub-industry
    report gets its sector's figures, said as the sector's (`scope`), never as the industry's own. The last `fortnights` reports NSDL posted,
    each with its net equity investment and the holdings at its end, their sum, and the holdings' change; a fortnight NSDL has not posted keeps
    its reason. DIIs are not published by sector by anyone, and the block says so. Pure apart from the one GET."""
    if level in ("macro",):
        sectors = sorted({c.get("cls_sector") or c.get("nse_sector") for c in companies if c.get("cls_sector") or c.get("nse_sector")})
    elif level == "sector":
        sectors = [name]
    else:
        seen: Dict[str, int] = {}
        for c in companies:
            sec = c.get("cls_sector") or c.get("nse_sector")
            if sec:
                seen[sec] = seen.get(sec, 0) + 1
        sectors = [max(seen, key=lambda k: seen[k])] if seen else []
    if not sectors:
        return {"status": "no NSE sector for these companies in the fact file, so no NSDL sector to read"}
    try:
        got = get(base, "/api/flows/sectors", tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: /api/flows/sectors answered {exc.code}"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    return {"status": "ok", "source": base + "/api/flows/sectors", **fpi_summary(got, sectors, level, name, fortnights)}


def fpi_summary(got: Dict[str, Any], sectors: List[str], level: str, name: str, fortnights: int = 6) -> Dict[str, Any]:
    """The NSDL block of the fact file from /api/flows/sectors' payload. Pure: tested."""
    ok = [f for f in got.get("fortnights") or [] if f.get("status") == "ok"]
    ok.sort(key=lambda f: f["end"], reverse=True)
    last = ok[:fortnights]
    missing = [{"label": f.get("label"), "reason": f.get("reason")} for f in got.get("fortnights") or []
               if f.get("status") != "ok" and (not last or f.get("end", "") >= last[-1]["end"])]
    out: Dict[str, Any] = {"nsdlSource": (got.get("source") or {}).get("url"), "sectors": {}, "missing": missing,
                           "dii": (got.get("dii") or {}).get("reason"),
                           "scope": (f"NSDL reports FPI investment by sector only: these are the figures of the {', '.join(sectors)} sector"
                                     f"{'s' if len(sectors) > 1 else ''}{'' if level in ('macro', 'sector') else ', of which ' + name + ' is a part'}; "
                                     f"never quote them as {name}'s own."),
                           "rule": "Net investment is what FPIs bought minus what they sold in the fortnight (Rs crore, as NSDL prints it); "
                                   "holdings are the market value of FPIs' shares at the fortnight's end, so their change includes price moves, not only buying."}
    for sec in sectors:
        rows = []
        for f in last:
            hit = next((x for x in f.get("sectors") or [] if (x.get("sector") or "").lower() == sec.lower()), None)
            if hit:
                rows.append({"fortnight": f["label"], "end": f["end"], "equityNetCr": hit.get("equityNetCr"),
                             "equityHoldingsCr": hit.get("equityHoldingsCr"), "url": f.get("url")})
        if not rows:
            out["sectors"][sec] = {"why": f"NSDL's reports name no sector {sec!r}"}
            continue
        nets = [r["equityNetCr"] for r in rows if r["equityNetCr"] is not None]
        first, newest = rows[-1], rows[0]
        out["sectors"][sec] = {
            "fortnights": rows, "netCrSum": round(sum(nets), 1) if nets else None,
            "netCrSumText": inr(sum(nets)) if nets else None, "period": f"{first['fortnight']} to {newest['fortnight']}",
            "boughtIn": sum(1 for x in nets if x > 0), "soldIn": sum(1 for x in nets if x < 0),
            "holdingsCrLatest": newest.get("equityHoldingsCr"),
            "holdingsChangeCr": (round(newest["equityHoldingsCr"] - first["equityHoldingsCr"], 1)
                                 if newest.get("equityHoldingsCr") is not None and first.get("equityHoldingsCr") is not None else None)}
    return out


def esg_of(base: str, level: str, name: Optional[str]) -> Dict[str, Any]:
    """Task #888 (ESG): the group's BRSR figures (/api/industry-facts/esg): per measure the companies that printed it, their sum or median and
    each company's figure with its annual report, page and year; the companies without a figure named with their reason."""
    if not name:
        return {"status": "no group name in the fact file"}
    col = {"macro": "macro_sector", "macro_sector": "macro_sector", "sector": "sector", "industry": "industry", "basic": "basic_industry",
           "basic_industry": "basic_industry"}.get(level, "industry")
    path = f"/api/industry-facts/esg?level={col}&name={urllib.parse.quote(name)}"
    try:
        got = get(base, path, tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: {path.split('?')[0]} answered {exc.code}"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    return {"status": "ok" if got.get("measures") else "no BRSR figure read for these companies yet", "source": base + path, **got}


def insider_of(base: str, level: str, name: str, days: int = 90) -> Dict[str, Any]:
    """Task #888 (UPGRADE-PLAN.md L1), step c: the group's insider (Form C) and SAST (Regulation 29) trades over the last `days`, counted by
    /api/industry-facts/insider from the filings FinLit has read; when FinLit cannot give them, the reason is recorded."""
    path = f"/api/industry-facts/insider?level={urllib.parse.quote(level)}&name={urllib.parse.quote(name)}&days={days}"
    try:
        got = get(base, path, tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: {path} answered {exc.code}"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    return {"status": "ok" if got.get("trades") else "no insider or SAST trade read for these companies in the period", "source": base + path, **got}


# ---------------------------------------------------------------------------------------------------- task #889: the companies' revenue mix
MIX_TOP = 10          # the group's largest companies by market value (one GET each, paced like every other call)
MIX_RULE = ("Each share is the company's own, from the document and page given with it (its quarterly results' segment table, or for geography "
            "its annual report, a full year at a time); shares are of the sum of the company's segments. Quote a share with its period and "
            "document; a company with no figure keeps its reason.")


def _newest(table: Dict[str, Any], columns: str) -> Optional[Tuple[str, Dict[str, Dict[str, Any]]]]:
    """The newest column of a mix table that holds a share, and each segment's cell in it. Pure."""
    labels = table.get(columns) or []
    for i, label in enumerate(labels):
        cells = {s["segment"]: (s.get(columns) or [])[i] for s in table.get("segments") or [] if i < len(s.get(columns) or [])}
        if any(c.get("share") is not None for c in cells.values()):
            return label, cells
    return None


def _shares_at(table: Dict[str, Any], columns: str, label: str) -> Optional[Dict[str, float]]:
    labels = table.get(columns) or []
    if label not in labels:
        return None
    i = labels.index(label)
    got = {s["segment"]: s[columns][i]["share"] for s in table.get("segments") or []
           if i < len(s.get(columns) or []) and s[columns][i].get("share") is not None}
    return got or None


def mix_summary(answer: Dict[str, Any]) -> Dict[str, Any]:
    """One company's newest mix from /api/company-mix/<symbol>: per kind, the newest period with a share (a quarter, else a full year), each
    segment's share with its document, largest first; for a quarter the same quarter a year ago when the table holds it, for a year the year
    before; the kinds with no table keep their reason. Pure: tested."""
    out: Dict[str, Any] = {"symbol": answer.get("symbol"), "name": answer.get("name"), "missing": answer.get("missing") or {}}
    for kind in ("business", "geography"):
        table = (answer.get("mix") or {}).get(kind)
        if not table:
            out[kind] = None
            continue
        got = _newest(table, "quarters")
        columns = "quarters"
        if got is None:
            got, columns = _newest(table, "years"), "years"
        if got is None:
            out[kind] = None
            continue
        label, cells = got
        segs = sorted(({"segment": name, "share": c["share"], "document": c.get("document")} for name, c in cells.items() if c.get("share") is not None),
                      key=lambda x: -x["share"])
        block: Dict[str, Any] = {"period": label, "segments": segs, **({"source": table["source"]} if table.get("source") else {})}
        if columns == "quarters":
            q, fy = label.split(" ")
            ago = f"{q} FY{int(fy[2:]) - 1:02d}"
            shares = _shares_at(table, "quarters", ago)
            block["yearAgo"] = {"period": ago, "shares": shares} if shares else None
        else:
            prev = f"FY{int(label[2:]) - 1:02d}"
            shares = _shares_at(table, "years", prev)
            block["previous"] = {"period": prev, "shares": shares} if shares else None
        out[kind] = block
    return out


def mix_of(base: str, companies: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Task #889: the revenue mix of the group's MIX_TOP largest companies (/api/company-mix/<symbol>), each summarised by mix_summary; a company
    the route cannot answer is named with why; when the route answers none, the reason is recorded so the writer says so."""
    if not companies:
        return {"status": "no companies in the fact file", "companies": []}
    top = sorted(companies, key=lambda c: -(c.get("market_cap") or 0))[:MIX_TOP]
    rows: List[Dict[str, Any]] = []
    failed: List[Dict[str, str]] = []
    for c in top:
        path = f"/api/company-mix/{urllib.parse.quote(c['symbol'])}"
        try:
            rows.append(mix_summary(get(base, path, tries=1)))
        except urllib.error.HTTPError as exc:
            failed.append({"symbol": c["symbol"], "why": f"{path} answered {exc.code}"})
        except Exception as exc:   # noqa: BLE001
            failed.append({"symbol": c["symbol"], "why": f"not available: {type(exc).__name__}"})
    if not rows:
        return {"status": "not available: " + (failed[0]["why"] if failed else "no answer"), "companies": [], "notFetched": failed}
    return {"status": "ok", "source": base + "/api/company-mix/<symbol>", "companies": rows, "notFetched": failed, "rule": MIX_RULE}
def guidance_of(base: str, level: str, name: Optional[str]) -> Dict[str, Any]:
    """Task #888 (UPGRADE-PLAN.md L1), step e: the group's guidance in its calls against what followed (/api/industry-facts/guidance, from the
    promise tracker's claims): counts by verdict and measure, each claim with its call date, page and quote. When FinLit cannot give it, the
    reason is recorded so the writer says so."""
    if not name:
        return {"status": "no group name in the fact file"}
    col = {"macro": "macro_sector", "macro_sector": "macro_sector", "sector": "sector", "industry": "industry", "basic": "basic_industry",
           "basic_industry": "basic_industry"}.get(level, "industry")
    path = f"/api/industry-facts/guidance?level={col}&name={urllib.parse.quote(name)}"
    try:
        got = get(base, path, tries=1)
    except urllib.error.HTTPError as exc:
        return {"status": f"not available: {path.split('?')[0]} answered {exc.code}"}
    except Exception as exc:   # noqa: BLE001
        return {"status": f"not available: {type(exc).__name__}"}
    return {"status": "ok" if got.get("claims") else "no guidance with a figure in these companies' checked call articles yet", "source": base + path,
            **got}


def unlisted_of(doc_id: str) -> Dict[str, Any]:
    """Task #792 (plan A12a): the industry's unlisted players from their checked, source-cited file (docs/learn-deep/unlisted/<doc_id>.json),
    each figure with its period, link, page and exact quote; never a price figure. Without a file, the reason, so the report says it."""
    from finlit.learn import unlisted
    data = unlisted.load(doc_id)
    if not data:
        return {"status": f"no unlisted file yet (docs/learn-deep/unlisted/{doc_id}.json)", "companies": [], "figures": []}
    errors = unlisted.validate(data)
    if errors:
        raise SystemExit("unlisted file refused: " + "; ".join(errors[:5]))
    return dict(data, status="ok", rule="Unlisted companies: reported figures only, each with its period and source; never a market value, "
                                        "P/E, P/B or return; listed-only sums and medians stay listed-only and say so; never marked live.")


def build(doc_id: str, base: str, top: int, prices_from: Optional[Path] = None) -> Dict[str, Any]:
    from finlit.learn import figures, groups, measures, tree
    d = tree.by_id().get(doc_id)
    if not d:
        raise SystemExit(f"no Learn doc {doc_id}")
    industry = d.get("industry") or d["name"]
    g = groups.of(d)          # task #776: the doc's own group, by the classification table the nightly figures read
    uni = get(base, "/api/screener/universe")
    field = {"macro": "cls_macro", "sector": "cls_sector", "industry": "cls_industry", "sub": "cls_industry"}[g["level"]]
    want = g["industry"] if g["level"] == "sub" else g["value"]
    near = [r for r in uni["rows"] if r.get(field) == want]
    cls = classify(base, [r["symbol"] for r in near])
    now_rows = {}
    for r in near:
        k = cls.get(r["symbol"]) or {}
        if groups.member(g, k) and not r.get("not_trading"):      # task #789: a listing that no longer trades is not a company of the group
            now_rows[r["symbol"]] = dict(r, basic_industry=k.get("basic_industry"))
    as_of = uni.get("as_of")
    if prices_from:        # task #766: the results and measures of today over the prices of the fact file the report was written from
        old = json.loads(prices_from.read_text(encoding="utf-8"))
        rows = [dict(now_rows.get(c["symbol"]) or {}, **{k: v for k, v in c.items() if v is not None or k not in (now_rows.get(c["symbol"]) or {})})
                for c in old["companies"]]
        as_of = old["as_of"]
    else:
        rows = list(now_rows.values())
    twice = measures.listed_twice(rows)        # task #776: one company under its BSE code and its NSE symbol (same ISIN) counts once
    if prices_from:     # task #817: the old file's companies are already counted once; its own record of the pairs carries over
        have = {r["symbol"] for r in rows}
        for e in (old.get("aggregate") or {}).get("listed_twice") or []:
            if e.get("kept") in have and e.get("left_out") not in twice:
                twice[e["left_out"]] = e["kept"]
    rows = [r for r in rows if r["symbol"] not in twice]
    no_longer = measures.gone(r["symbol"] for r in rows)       # A3 batch 1: a listing left after a merger is not a company of the group
    if prices_from:     # task #817: the old file's companies were already filtered; its record of the listings left out carries over
        seen = {e["symbol"] for e in no_longer}
        no_longer += [e for e in (old.get("aggregate") or {}).get("no_longer_listed") or [] if e.get("symbol") not in seen]
    rows = [r for r in rows if r["symbol"] not in {e["symbol"] for e in no_longer}]
    rows.sort(key=lambda r: -(r.get("market_cap") or 0))
    cols = ("symbol", "isin", "name", "market_cap", "pe", "pb", "roe", "roce", "dividend_yield", "debt_to_equity", "sales_cagr", "profit_cagr",
            "operating_margin", "return_1y", "ret_3m", "ret_6m", "pct_from_high", "sector")
    companies = []
    for r in rows:
        c = {k: r.get(k) for k in cols}
        c["market_cap_text"] = inr(r.get("market_cap"))
        c.update({k: now_rows.get(r["symbol"], r).get(k) for k in ("cls_macro", "cls_sector", "nse_sector", "cls_industry", "nse_industry", "basic_industry")})
        companies.append(c)

    # the results of every company worth ₹100 Cr or more (their last four quarters' profit gives the P/E basis of point 4), in full for the largest `top`
    big_syms = [c["symbol"] for c in companies if (c["market_cap"] or 0) >= figures.BIG_CR]
    fin, failed, not_stored = fetch_financials_all(base, list(dict.fromkeys([c["symbol"] for c in companies[:top]] + big_syms)),
                                               [c["symbol"] for c in companies[:top]])
    if failed:      # for #789: never a sum or median without a company whose results could not be fetched; the file is not written
        names = {c["symbol"]: c.get("name") or c["symbol"] for c in companies}
        raise FactBuildFailed("not written: the results of " + str(len(failed)) + " companies could not be fetched (try again later): "
                              + "; ".join(f"{names.get(s, s)} ({s}): {w}" for s, w in sorted(failed.items())))
    for c in companies:
        per, qr = q_rows(fin.get(c["symbol"]) or {})
        ends = (((fin.get(c["symbol"]) or {}).get("quarterly") or {}).get("pl") or {}).get("periodEnds")
        c["ttm_net_profit"] = figures.ttm_rows(qr, ends) if per else None     # continuing operations where material (task #770); four quarters in a row only (task #789)
        c["ttm_quarters"] = per[-4:] if c["ttm_net_profit"] is not None else None
        c["pe_ttm"] = figures.pe_ttm(c)
        # the stored P/E (the screener's, often the data provider's own on its own date: task #770) beside the report's basis
        c["pe_stored_vs_ttm_pct"] = pct(c["pe"], c["pe_ttm"]) if c["pe"] and c["pe_ttm"] else None
        c["pe_stored_differs"] = bool(c["pe_stored_vs_ttm_pct"] is not None and abs(c["pe_stored_vs_ttm_pct"]) > 2)
        # 22 Dec 2026 (A3-odd-2, Kaya): the basis of the company's stored figures, so a writer never sets a standalone loss against a consolidated result
        c["basis"] = basis_of(fin.get(c["symbol"]))

    # the price-moved figures with the nightly formulas themselves (learn/figures.py), so the fact file and the night agree by construction
    grp, per_co = figures.group_of(companies), figures.companies_of(companies)
    for c in companies:
        c["share_of_value_pct"] = per_co[c["symbol"]]["share_of_value_pct"]
    big = [c for c in companies if (c["market_cap"] or 0) >= figures.BIG_CR]
    total, gross = grp["total_value_cr"], grp["total_value_cr_gross"]
    agg = {"listed_twice": [{"left_out": k, "kept": v, "why": "the same company (one ISIN) under its BSE code and its NSE symbol; counted once"}
                            for k, v in sorted(twice.items())],
           "companies": grp["companies"], "companies_100cr_plus": grp["companies_100cr_plus"], "total_value_cr": total, "total_value_text": inr(total),
           "top5_share_pct": grp["top5_share_pct"], "top10_share_pct": grp["top10_share_pct"]}
    if no_longer:
        agg["no_longer_listed"] = no_longer
        agg["no_longer_listed_rule"] = ("These symbols are still on FinLit's list but no longer trade (merged and delisted): left out of every count, "
                                        "median and sum; the method names them with the source.")
    overlap = measures.left_out(c["symbol"] for c in companies)
    if overlap:
        agg.update({"total_value_cr_with_overlap": gross, "total_value_text_with_overlap": inr(gross), "overlap": overlap,
                    "overlap_rule": "Sums, shares and top-5/top-10 leave out the companies named here (their value and results are inside another "
                                    "listed company of this industry). '_with_overlap' figures are the plain sums, named so; never quote them as the total."})
    for k in ("pe", "pb", "roe", "roce", "operating_margin", "sales_cagr", "profit_cagr", "return_1y", "dividend_yield", "debt_to_equity"):
        agg[f"median_{k}"] = med([c[k] for c in big])
    agg["median_pe_ttm"], agg["with_pe_ttm"] = grp["median_pe_ttm"], grp["with_pe_ttm"]
    agg["rose_1y"], agg["fell_1y"], agg["with_return_1y"] = grp["rose_1y"], grp["fell_1y"], grp["with_return_1y"]
    agg["scope"] = ("Medians and rose/fell counts: companies worth ₹100 Cr or more; each median over those with the figure (P/E: those with a "
                    "profit over the last four quarters).")
    agg["with_pe"] = grp["with_pe"]
    agg.update(standalone_basis(companies))
    agg["pe_stored_differs"] = [{"symbol": c["symbol"], "pe_stored": c["pe"], "pe_ttm": c["pe_ttm"], "differs_pct": c["pe_stored_vs_ttm_pct"]}
                                for c in big if c["pe_stored_differs"]]
    split = None
    for by in groups.splits(g):     # the next level down that splits the group in two or more (a macro sector with one sector: by industry)
        split = split_of(companies, g["value"], by)
        if split:
            split["level"] = by
            break
    if split:
        agg["split"] = split

    why_lender = {c["symbol"]: lender_by(c, fin.get(c["symbol"])) for c in companies}
    lender_of = {k: bool(v) for k, v in why_lender.items()}
    lender = bool(companies) and all(lender_of.values())
    results = []
    for c in companies[:top]:
        f = fin.get(c["symbol"]) or {}
        if f.get("error"):
            results.append({"symbol": c["symbol"], "error": f["error"]})
            continue
        per, qr = q_rows(f)
        y = ((f.get("yearly") or {}).get("pl") or {})
        yper, yr = y.get("periods") or [], y.get("rows") or {}

        def last(rows_, key, n):
            v = rows_.get(key) or []
            return v[-n:] if v else []

        def r1(xs):
            return [round(x, 1) if x is not None else None for x in xs]
        qp = per[-5:]
        rev, op, npf = last(qr, "revenue", 5), last(qr, "operating_profit", 5), last(qr, "net_profit", 5)
        oth, tot = last(qr, "other_income", 5), last(qr, "total_income", 5)
        item = {"symbol": c["symbol"], "name": c["name"], "unit": "₹ Cr", "lender": bool(lender_of.get(c["symbol"])), "quarters": qp,
                **({"lender_by": why_lender[c["symbol"]]} if why_lender.get(c["symbol"]) else {}),
                "revenue": r1(rev), "operating_profit": r1(op),
                "net_profit": r1(npf), "other_income": r1(oth), "total_income": r1(tot)}
        if len(rev) == 5:
            item["latest_quarter"] = qp[-1]
            # task #810 (found by A3 batch 3: Timken's stored quarters skipped Sep 2025, so its "year on year" compared with Jan-Mar 2025):
            # a growth rate only between quarters exactly a year (or a quarter) apart; otherwise None and the gap named
            yoy_ok, qoq_ok = apart(qp[0], qp[-1], 12), apart(qp[-2], qp[-1], 3)
            if not (yoy_ok and qoq_ok):
                item["quarters_gap"] = "the stored quarters are not consecutive: " + ", ".join(qp)
            item["revenue_yoy_pct"] = pct(rev[-1], rev[0]) if yoy_ok else None
            item["revenue_qoq_pct"] = pct(rev[-1], rev[-2]) if qoq_ok else None
            item["net_profit_yoy_pct"] = pct(npf[-1], npf[0]) if len(npf) == 5 and yoy_ok else None
            is_l = lender_of.get(c["symbol"])
            base_ = tot if (is_l and len(tot) == 5) else rev        # the margin's base is the measures': a lender's is its total income
            item["op_margin_pct"] = [margin(o, r) for o, r in zip(op, base_)] if len(op) == 5 else None
            item["revenue_text"] = [inr(x) for x in rev]
            item["net_profit_text"] = [inr(x) for x in npf]
            if len(tot) == 5 and all(x is not None for x in tot):
                item["other_income_text"], item["total_income_text"] = [inr(x) for x in oth], [inr(x) for x in tot]
                item["total_income_yoy_pct"] = pct(tot[-1], tot[0]) if yoy_ok else None
        yp = yper[-5:]
        yrev, ynp = last(yr, "revenue", 5), last(yr, "net_profit", 5)
        item["years"] = yp
        item["revenue_yearly"] = [round(x) if x is not None else None for x in yrev]
        item["net_profit_yearly"] = [round(x) if x is not None else None for x in ynp]
        # task #777 (A11 "margins over five years"): the yearly operating profit and its margin beside revenue (a bank's over total income)
        yop, ytot = last(yr, "operating_profit", 5), last(yr, "total_income", 5)
        ybase = ytot if (lender_of.get(c["symbol"]) and len(ytot) == len(yop)) else yrev
        item["operating_profit_yearly"] = [round(x) if x is not None else None for x in yop]
        item["op_margin_yearly_pct"] = ([margin(o, b) for o, b in zip(yop, ybase)]
                                        if yop and len(yop) == len(ybase) else None)
        if len(yrev) == 5 and yrev[0] and yrev[-1] and yrev[0] > 0:
            item["revenue_cagr_4y_pct"] = round(((yrev[-1] / yrev[0]) ** (1 / 4) - 1) * 100, 1)
        item["ttm_net_profit"], item["pe_ttm"] = c["ttm_net_profit"], c["pe_ttm"]
        st = statements_of(f, bool(lender_of.get(c["symbol"])))
        if st:
            item["statements"] = st             # the coordinator, 21 Dec 2026: balance sheet and cash flow, five years, dated, with their source
        if blanked_periods(f):
            item["blanked"] = blanked_periods(f)
        results.append(item)

    left = {e["leave_out"] for e in overlap}
    full = [r for r in results if len(r.get("revenue") or []) == 5 and all(x is not None for x in r["revenue"] + r["net_profit"])]
    if full:
        qp = full[0]["quarters"]
        same_all = [r for r in full if r["quarters"] == qp]
        same = [r for r in same_all if r["symbol"] not in left]          # point 6: a company inside another's results is not added twice
        keys = ("revenue", "net_profit") + (("other_income", "total_income") if lender else ())
        def at(r, k, i):    # a company whose other income or total income is not stored (an empty list, e.g. BSE 523465) adds nothing, as a null does
            v = r.get(k) or []
            return v[i] if i < len(v) else None
        sums = {k: [round(sum((at(r, k, i) or 0) for r in same), 1) for i in range(5)] for k in keys}
        def mb(r):      # the margin's base, company by company (task #776: a group of banks and others): a bank's total income
            return r["total_income"] if r.get("lender") and all(x is not None for x in (r.get("total_income") or [None])) else r["revenue"]
        ops = [r for r in same if len(r["operating_profit"]) == 5 and all(x is not None for x in r["operating_profit"]) and len(mb(r)) == 5]
        qs = {"quarters": qp, "companies": len(same), "revenue": sums["revenue"], "net_profit": sums["net_profit"],
              "revenue_text": [inr(x) for x in sums["revenue"]], "net_profit_text": [inr(x) for x in sums["net_profit"]],
              "revenue_yoy_pct": pct(sums["revenue"][-1], sums["revenue"][0]),
              "revenue_qoq_pct": pct(sums["revenue"][-1], sums["revenue"][-2]),
              "net_profit_yoy_pct": pct(sums["net_profit"][-1], sums["net_profit"][0]),
              "net_profit_qoq_pct": pct(sums["net_profit"][-1], sums["net_profit"][-2]),
              "op_margin_pct": [round(100 * sum(r["operating_profit"][i] for r in ops) / sum((mb(r)[i] or 0) for r in ops), 1)
                                for i in range(5)] if ops and all(sum((mb(r)[i] or 0) for r in ops) for i in range(5)) else None}
        if lender:
            qs.update({"other_income": sums["other_income"], "total_income": sums["total_income"],
                       "total_income_text": [inr(x) for x in sums["total_income"]], "other_income_text": [inr(x) for x in sums["other_income"]],
                       "total_income_yoy_pct": pct(sums["total_income"][-1], sums["total_income"][0])})
        if left & {r["symbol"] for r in same_all}:
            qs["left_out"] = sorted(left & {r["symbol"] for r in same_all})
            gs = {k: [round(sum(r[k][i] for r in same_all), 1) for i in range(5)] for k in ("revenue", "net_profit")}
            qs["with_overlap"] = {"companies": len(same_all), "revenue_text": [inr(x) for x in gs["revenue"]], "net_profit_text": [inr(x) for x in gs["net_profit"]],
                                  "note": "The plain sums, with the companies left out above counted twice; never quote them as the industry's."}
        agg["quarter_sums"] = qs
        yoy = [r.get("net_profit_yoy_pct") for r in same if r.get("net_profit_yoy_pct") is not None]
        agg["quarter_profit_grew"] = sum(1 for x in yoy if x > 0)
        agg["quarter_profit_fell"] = sum(1 for x in yoy if x <= 0)
        agg["quarter_in_loss"] = sum(1 for r in same if (r["net_profit"][-1] or 0) < 0)
    return {"doc_id": doc_id, "industry": industry, "path": d.get("slug"), "as_of": as_of,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": base,
            "rules": "Every number a deep report quotes must appear here (figures, display texts or the pack text). Companies in "
                     "results_not_stored had no stored statements when the file was built: their results are left out of every sum and median "
                     "and the report says so by name; they never count as companies with no results. Quarter labels name the quarter's "
                     "last month (Sep 2026 = Jul-Sep 2026). market_cap and all ₹ figures are ₹ crore. FinLit describes, never advises. "
                     "'measures' says what each results line means for this group: use its words (a result item marked 'lender' is a bank or another "
                     "lender, lender_by says why: its revenue is its interest earned, its operating profit is after interest and its operating "
                     "margin is over total income).",
            "group": {"level": g["level"], "word": g["word"], "name": g["name"], "column": g["column"], "value": g["value"],
                      "industry": g["industry"], "split_by": ((agg.get("split") or {}).get("level")),
                      "rule": "The companies are those FinLit's classification table places in this group (learn/groups.py), the same the nightly "
                              "figures count. Call the group by its word (macro sector, sector, industry, sub-industry)."},
            "measures": measures.of_group(c.get("cls_industry") for c in companies) if g["level"] in ("macro", "sector") else measures.of(industry),
            "kpis": kpis_of(base, industry, g["level"], [c["symbol"] for c in companies], g.get("value")),
            "ownership": ownership_of(base, g["level"], g["value"], companies, as_of),
            "fpi_flows": fpi_flows_of(base, g["level"], g["value"], companies),
            "macro": macro_of(base, g["level"], g["value"], g.get("industry")),
            "schemes": schemes_of(base, g["level"], g["value"], g.get("industry")),
            "results_not_stored": [{"symbol": sym, "name": next((c.get("name") for c in companies if c["symbol"] == sym), sym), "why": why}
                                   for sym, why in sorted(not_stored.items())],
            "insider": insider_of(base, g["level"], g["value"]),
            "esg": esg_of(base, g["level"], g["value"]),
            "guidance": guidance_of(base, g["level"], g["value"]),
            "mix": mix_of(base, companies),
            "unlisted": unlisted_of(doc_id), "aggregate": agg, "companies": companies, "results_top": results, "pack": pack_text(doc_id)}


REFRESHABLE = ("kpis", "ownership", "statements", "macro", "schemes", "fpi_flows", "insider", "esg", "guidance", "mix")


def refresh(path: Path, base: str, keys: List[str]) -> Dict[str, Any]:
    """Task #887: rewrite only the named blocks of an existing fact file (`kpis`: the KPI registry's per-company table), over the same companies,
    so a report written from it keeps every other figure, price and date as it was. Returns the file's new content."""
    facts = json.loads(path.read_text(encoding="utf-8"))
    g = facts.get("group") or {"level": "industry", "value": facts.get("industry")}
    symbols = [c["symbol"] for c in facts.get("companies") or []]
    for key in keys:
        if key == "kpis":
            facts["kpis"] = kpis_of(base, facts.get("industry") or g.get("value"), g.get("level") or "industry", symbols, g.get("value"))
        elif key == "ownership":           # task #888: the group's ownership and pledges, weighted with this file's own prices
            facts["ownership"] = ownership_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"),
                                              facts.get("companies") or [], facts.get("as_of"))
        elif key == "macro":               # the coordinator, 21 Dec 2026: the rupee, rates and the group's own commodity series
            facts["macro"] = macro_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"), g.get("industry"))
        elif key == "schemes":             # the central schemes that touch the group (FinLit's scheme table)
            facts["schemes"] = schemes_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"), g.get("industry"))
        elif key == "fpi_flows":           # task #888 b: NSDL's flows for the group's sector, from this file's own companies and their sectors
            facts["fpi_flows"] = fpi_flows_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"), facts.get("companies") or [])
        elif key == "insider":             # task #888 c: the group's insider and SAST trades
            facts["insider"] = insider_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"))
        elif key == "esg":                 # task #888: the group's BRSR figures
            facts["esg"] = esg_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"))
        elif key == "guidance":            # task #888 e: the group's guidance in its calls against what followed
            facts["guidance"] = guidance_of(base, g.get("level") or "industry", g.get("value") or facts.get("industry"))
        elif key == "mix":                 # task #889: the largest companies' revenue mix by segment and geography
            facts["mix"] = mix_of(base, facts.get("companies") or [])
        elif key == "statements":          # the coordinator, 21 Dec 2026: the stored balance sheet and cash flow of the companies with results
            tops = facts.get("results_top") or []
            fin, failed, _ns = fetch_financials_all(base, [r["symbol"] for r in tops if not r.get("error")], [])
            if failed:                     # #789: never a half-refreshed file
                raise FactBuildFailed("not refreshed: the statements of " + str(len(failed)) + " companies could not be fetched: "
                                      + "; ".join(f"{s_} ({w})" for s_, w in sorted(failed.items())))
            for r in tops:
                st = statements_of(fin.get(r["symbol"]) or {}, bool(r.get("lender"))) if not r.get("error") else None
                if st:
                    r["statements"] = st
                else:
                    r.pop("statements", None)
        else:
            raise SystemExit(f"--refresh takes {', '.join(REFRESHABLE)}, not {key!r}")
    facts.setdefault("refreshed", {}).update({k: datetime.now(timezone.utc).isoformat(timespec="seconds") for k in keys})
    return facts


def main() -> None:
    global PACE_S, SINGLE_ROUTE
    ap = argparse.ArgumentParser()
    ap.add_argument("doc_id")
    ap.add_argument("--base", default="https://finlitventures.com")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"))
    ap.add_argument("--prices-from", help="keep the companies and prices of this fact file (the date a report was written on); results are fetched now")
    ap.add_argument("--pace", type=float, default=PACE_S, help="seconds between calls to the live site (at least 15 unless told otherwise)")
    ap.add_argument("--single-route", action="store_true", help="also ask each company the batch left out on its own route (off: the site's "
                                                                    "build queue allows 30 single-company calls an hour per address)")
    ap.add_argument("--refresh", help="rewrite only these blocks of the existing fact file, comma-separated (" + ", ".join(REFRESHABLE) + "); "
                                      "every other figure, price and date stays as it was")
    a = ap.parse_args()
    PACE_S = max(0.0, a.pace)
    SINGLE_ROUTE = bool(a.single_route)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.refresh:
        p = out / f"{a.doc_id}.json"
        facts = refresh(p, a.base.rstrip("/"), [k.strip() for k in a.refresh.split(",") if k.strip()])
        p.write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
        k = facts.get("kpis") or {}
        print(p, "kpis:", k.get("status"), json.dumps(k.get("coverage") or {}))
        return
    facts = build(a.doc_id, a.base.rstrip("/"), a.top, Path(a.prices_from) if a.prices_from else None)
    p = out / f"{a.doc_id}.json"
    p.write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p, len(facts["companies"]), "companies,", len(facts["results_top"]), "with results")


if __name__ == "__main__":
    main()
