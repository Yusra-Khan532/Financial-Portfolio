"""Task #923: the reader's quarter beside the exchange's own XBRL figures for the same filing, line by line, each difference with its cause.

The coordinator's ask (23 Dec 2026): a read-only check of the rule reader (pl.read) against the XBRL that companies file with their Reg 33
results, before either is relied on. This module:
- maps the XBRL instance's statement tags to the reader's fields (FinEdge's field names, rupees; EPS in rupees per share). The map follows the
  names of SEBI's Ind AS results taxonomy and is UNCONFIRMED (TAGMAP_CONFIRMED) until the #2174 probe shows the tags real filings carry; a tag
  not in the map is listed, never guessed;
- takes the quarter's facts: the three months ending on the column's date, without dimensions (a segment or a dimension is not the statement's
  own line);
- compares each line and gives the cause of any difference: match, rounding (within half the printed unit or the XBRL's own precision), scale
  (a power of ten), sign, missing-in-xbrl, missing-in-pdf, disagree;
- `run()` is the server command `results-reader-xbrl-compare`: the kept filings (document_pages) read with the reader, the same filing's XBRL
  fetched through the #2174 route under its conditions (existing route, robots.txt, budget, the first refusal stops the run, no retry). It writes
  nothing to the database or the cache.
Banks and NBFCs are read by their own readers through store.tables_for (A13's, #2461), as in the job; their XBRL uses SEBI's banking
taxonomy, which the tag map does not hold yet, so their tags show as unmapped.
"""
from __future__ import annotations

import json
import math
import re
import time
from datetime import date, datetime
from typing import Any, Dict, Optional, Sequence

from . import check as CHK
from . import store as ST
from . import xbrl as RX

TAGMAP_CONFIRMED = False
TAGMAP: Dict[str, str] = {
    "RevenueFromOperations": "revenueFromOperations",
    "OtherIncome": "otherIncome",
    "Income": "income",
    "CostOfMaterialsConsumed": "costOfMaterialsConsumed",
    "PurchasesOfStockInTrade": "purchasesOfStockInTrade",
    "ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade": "changesInInventories",
    "EmployeeBenefitExpense": "employeeBenefitExpense",
    "FinanceCosts": "financeCosts",
    "DepreciationDepletionAndAmortisationExpense": "depreciationAndAmortisation",
    "OtherExpenses": "otherExpenses",
    "Expenses": "expenses",
    "ExceptionalItemsBeforeTax": "exceptionalItemsBeforeTax",
    "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": "profitOrLossOfAssociates",
    "ProfitBeforeTax": "profitBeforeTax",
    "TaxExpense": "taxExpense",
    "ProfitLossFromDiscontinuedOperationsAfterTax": "profitLossFromDiscontinuedOperationsAfterTax",
    "ProfitLossForPeriod": "profitLossForPeriod",
    "ProfitOrLossAttributableToOwnersOfParent": "profitOrLossAttributableToOwners",
    "ProfitOrLossAttributableToNonControllingInterests": "nonControllingInterests",
    "BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations": "eps",
    "DilutedEarningsLossPerShareFromContinuingAndDiscontinuedOperations": "dilutedEps",
}
PER_SHARE = {"eps", "dilutedEps"}
UNITS = {"rupees": 1.0, "thousand": 1e3, "lakh": 1e5, "million": 1e6, "crore": 1e7, "billion": 1e9}
KIND = "Results filing"
_DMY = re.compile(r"^(\d{1,2})-([A-Za-z]{3})-(\d{4})$")


def _quarter_context(f: Dict[str, Any], end: date) -> bool:
    if f.get("dims") or f.get("end") != end or not f.get("start"):
        return False
    return 80 <= (end - f["start"]).days <= 95


def quarter_values(parsed: Dict[str, Any], end: date) -> Dict[str, Any]:
    """The quarter's statement lines from an XBRL instance (RX.facts): {values: {field: value}, decimals: {field: d}, unmapped: [tag]}. Pure."""
    values: Dict[str, float] = {}
    decimals: Dict[str, Optional[str]] = {}
    unmapped: set = set()
    for f in parsed.get("facts") or []:
        if not _quarter_context(f, end):
            continue
        field = TAGMAP.get(f["tag"])
        if field is None:
            unmapped.add(f["tag"])
            continue
        values.setdefault(field, f["value"])
        decimals.setdefault(field, f.get("decimals"))
    return {"values": values, "decimals": decimals, "unmapped": sorted(unmapped)}


def _tolerance(field: str, unit: float, dec: Optional[str]) -> float:
    try:
        d = int(dec) if dec not in (None, "INF") else None
    except ValueError:
        d = None
    xbrl_half = 0.5 * 10 ** (-d) if d is not None else 0.0
    printed_half = 0.005 if field in PER_SHARE else 0.5 * unit
    return max(xbrl_half, printed_half) + 1e-9


def _cause(field: str, pdf: float, xb: float, unit: float, dec: Optional[str]) -> str:
    tol = _tolerance(field, unit, dec)
    if abs(pdf - xb) <= 1e-9 * max(1.0, abs(xb)):
        return "match"
    if abs(pdf - xb) <= tol:
        return "rounding"
    if pdf and xb and abs(pdf + xb) <= tol:
        return "sign"
    if pdf and xb:
        r = abs(pdf / xb)
        k = round(math.log10(r)) if r > 0 else 0
        if k != 0 and abs(r / 10 ** k - 1) <= 0.005:
            return "scale"
    return "disagree"


def compare(row: Dict[str, Any], xq: Dict[str, Any], unit: float) -> Dict[str, Any]:
    """The reader's kept row for a quarter (rupees; EPS per share) beside the XBRL quarter (quarter_values), with `unit` the PDF's printed unit
    in rupees. {lines: [{field, pdf, xbrl, cause}], counts, unmappedTags}. Pure."""
    xv, xd = xq.get("values") or {}, xq.get("decimals") or {}
    fields = [f for f in dict.fromkeys(list(row) + list(xv)) if f in set(TAGMAP.values())]
    lines = []
    for f in fields:
        p, x = row.get(f), xv.get(f)
        if p is None and x is None:
            continue
        if x is None:
            cause = "missing-in-xbrl"
        elif p is None:
            cause = "missing-in-pdf"
        else:
            cause = _cause(f, float(p), float(x), unit, xd.get(f))
        lines.append({"field": f, "pdf": p, "xbrl": x, "cause": cause})
    counts: Dict[str, int] = {}
    for ln in lines:
        counts[ln["cause"]] = counts.get(ln["cause"], 0) + 1
    return {"lines": lines, "counts": counts, "unmappedTags": list(xq.get("unmapped") or [])}


def _dmy(text: str) -> Optional[date]:
    m = _DMY.match(text.strip())
    if not m:
        return None
    try:
        return datetime.strptime(f"{m.group(1)}-{m.group(2).title()}-{m.group(3)}", "%d-%b-%Y").date()
    except ValueError:
        return None


def pick_xbrl(listing: Any, end: date, basis: str) -> Optional[str]:
    """The XBRL link of the results list row for this period end and basis, or None (never the nearest period). Pure."""
    rows = listing if isinstance(listing, list) else (listing.get("data") or [] if isinstance(listing, dict) else [])
    for row in rows:
        if not isinstance(row, dict):
            continue
        vals = [v for v in row.values() if isinstance(v, str)]
        if end not in {_dmy(v) for v in vals}:
            continue
        standalone = any(re.search(r"non[-\s]?consolidated|standalone", v, re.I) for v in vals)
        consolidated = not standalone and any(re.search(r"\bconsolidated\b", v, re.I) for v in vals)
        if (basis == "standalone" and standalone) or (basis == "consolidated" and consolidated):
            links = RX.xbrl_links([row])
            if links:
                return links[0]
    return None


SCAN_CHARS_PER_PAGE = 200      # a filing whose pages average fewer characters than this is a scan with little or no text layer


async def scanned(store: Any, n: int) -> list:
    """The companies whose newest kept results filing is a scan (its pages average under SCAN_CHARS_PER_PAGE characters), newest first, at most
    n. One SELECT; for the check's mix ("a scanned PDF"), so the owner need not know one."""
    if n <= 0:
        return []
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "WITH newest AS (SELECT DISTINCT ON (symbol) symbol, link, filed, pages FROM document_pages WHERE kind = $1 AND symbol IS NOT NULL "
            "ORDER BY symbol, filed DESC NULLS LAST, link) "
            "SELECT symbol FROM newest n WHERE jsonb_typeof(n.pages) = 'array' AND jsonb_array_length(n.pages) > 0 "
            "AND (SELECT avg(length(p #>> '{}')) FROM jsonb_array_elements(n.pages) p) < $2 "
            "ORDER BY filed DESC NULLS LAST, symbol LIMIT $3", KIND, SCAN_CHARS_PER_PAGE, n)
    return [r["symbol"] for r in rows]


async def run(store: Any, symbols: Sequence[str], budget: int = 60, max_minutes: float = 10.0, transport: Any = None, relay: Any = None,
              sleep: Any = None) -> Dict[str, Any]:
    """For each company: its newest kept results filing read by the reader; for each basis read, the quarter column beside the same filing's
    XBRL. Read-only: SELECT on document_pages only; the XBRL through the #2174 route, which stops at the first refusal. One JSON."""
    from ..earnings.transcripts import NSE_BROWSER_UA, NSE_HOME, Blocked, BudgetSpent, FetchFailed
    f = RX.one_try_fetcher(budget=budget, transport=transport, relay=relay, sleep=sleep)
    hdr = {"Accept": "application/json, text/plain, */*", "Referer": RX.NSE_RESULTS_PAGE}
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "tagMapConfirmed": TAGMAP_CONFIRMED, "companies": {}, "stoppedAt": None, "writes": 0}
    totals: Dict[str, int] = {}
    unmapped: Dict[str, int] = {}
    try:
        await f._get(NSE_HOME, NSE_BROWSER_UA, hdr)
        for sym in [s.strip().upper() for s in symbols if s.strip()]:
            if time.monotonic() - started > max_minutes * 60:
                res["status"] = "time"
                break
            one: Dict[str, Any] = {}
            res["companies"][sym] = one
            async with store.pool.acquire() as conn:   # as check.py reads them: one row a document, its pages a list
                doc = await conn.fetchrow("SELECT link, filed FROM document_pages WHERE symbol = $1 AND kind = $2 "
                                          "ORDER BY filed DESC NULLS LAST, link LIMIT 1", sym, KIND)
                pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", doc["link"]) if doc else None
                industry = await CHK.industry_of(conn, sym) if doc else None
            if not doc:
                one["status"] = "no filing kept"
                continue
            if isinstance(pages, str):
                pages = json.loads(pages)
            one["link"], one["filed"], one["reader"] = doc["link"], doc["filed"], ST.reader_for(industry)
            try:
                tabs = ST.tables_for(industry, pages or [], doc["filed"])     # the way the job reads it
            except Exception as e:      # a reader fault on one filing is reported, never the end of the run
                one["status"] = f"reader error: {type(e).__name__}"
                continue
            if not tabs:
                one["status"] = "no results table read (a scan may hold no text)"
                continue
            r = await f._get(f"{RX.NSE_RESULTS}?index=equities&symbol={sym}&period=Quarterly", NSE_BROWSER_UA, hdr)
            if r.status_code != 200:
                one["status"] = f"results list answered {r.status_code}"
                continue
            listing = r.json()
            for tab in tabs:
                col = next((c for c in tab["columns"] if c["kind"] == "Q"), None)
                if not col:
                    continue
                end = date.fromisoformat(col["periodEnd"])
                link = pick_xbrl(listing, end, tab["basis"])
                key = f"{tab['basis']} {end}"
                if not link:
                    one[key] = {"status": "no XBRL listed for this period and basis"}
                    continue
                x = await f._get(f.canonical(link), NSE_BROWSER_UA, {"Accept": "application/xml, text/xml, */*"}, RX.MAX_XBRL_BYTES)
                if x.status_code != 200:
                    one[key] = {"status": f"XBRL answered {x.status_code}"}
                    continue
                cmp = compare(col["row"], quarter_values(RX.facts(x.content), end), UNITS.get(tab.get("unit") or "", 1e5))
                one[key] = {"status": "compared", "page": tab.get("page"), "unit": tab.get("unit"), **cmp}
                for k, v in cmp["counts"].items():
                    totals[k] = totals.get(k, 0) + v
                for t in cmp["unmappedTags"]:
                    unmapped[t] = unmapped.get(t, 0) + 1
    except (Blocked, FetchFailed, BudgetSpent) as e:
        res["status"] = "stopped"
        res["stoppedAt"] = f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        res["totals"], res["unmappedTags"] = totals, dict(sorted(unmapped.items(), key=lambda kv: -kv[1]))
        res["requests"], res["seconds"] = getattr(f, "requests", None), round(time.monotonic() - started, 1)
        await f.aclose()
    return res
