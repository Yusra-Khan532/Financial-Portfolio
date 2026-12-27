"""Task #888 (docs/finlit-ai/UPGRADE-PLAN.md L1, facts for the new aspects): an industry's ownership and pledges, from what FinLit stores.

    GET /api/industry-facts/ownership?level=industry&name=Banks[&from=Jun 2026&to=Sep 2026]
    GET /api/industry-facts/insider?level=industry&name=Banks[&days=90]     (step c, below)
    GET /api/industry-facts/esg?level=industry&name=Cement%20%26%20Cement%20Products   (ESG from the BRSR, below)
    GET /api/industry-facts/guidance?level=industry&name=Banks[&days=400]  (step e: guidance in calls against what followed, below)

For every company NSE classifies at that level (company_classification: macro_sector, sector, industry or basic_industry), the holdings of the
last two quarters most of them have filed (or the two asked), each with its change:
  * promoters, foreign institutions (FII/FPI), domestic institutions (DII), retail & others, from each company's stored quarterly shareholding
    pattern (the `ownership` section, the same figures as the company page's Ownership section);
  * promoter shares pledged (% of promoter shares), from the kept ownership structure (the nightly ownership job), never mixed with lock-in;
and the industry's summary: how many companies' FII, DII and promoter holdings rose, fell or held, the median change, how many have promoter
shares pledged, the median pledge among them and the largest pledges. The reads, quarters and reasons are the shareholding screen's
(holdings_screen.py, task #561), shared, not copied.

Mutual funds alone are not stored apart from DII (task #892, A12b, adds them): the answer says so, and never puts DII under a mutual fund label.
A company with no filing for a quarter is never counted as 0: it is listed with its reason. Value-weighted holdings need market values: the fact
builder (scripts/deep_report_facts.py) works them out with the prices of its fact file and says so. Public: the filings are the same for everyone.
Describes what the filings show; not a recommendation.
"""
from __future__ import annotations

import hashlib
import time
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Query, Request, Response

from . import holdings_screen as H
from . import jsonx

router = APIRouter()
LEVELS = {"macro_sector": "macro_sector", "macro": "macro_sector", "sector": "sector", "industry": "industry", "basic_industry": "basic_industry",
          "sub": "basic_industry"}
HOLDERS = ("promoter", "fii", "dii", "public", "pledge")
CACHE = "public, max-age=900, stale-while-revalidate=3600"
MF_NOTE = ("Mutual funds alone are not in FinLit's data yet (task #892 adds each scheme's holdings): the filings' domestic institutions (DII) "
           "total holds mutual funds, insurers, banks and pension funds together, and is shown under its own name.")
WEIGHT_NOTE = ("Holdings weighted by company size need market values: the fact builder works them out with its own prices and says which day; "
               "here each company counts once.")


def _median(xs: List[float]) -> Optional[float]:
    return H._median(xs)


def summarise(syms: Sequence[str], names: Dict[str, str], owns: Dict[str, dict], structs: Dict[str, Tuple[Optional[dict], Optional[str]]],
              a: Tuple[int, int], b: Tuple[int, int]) -> Dict[str, Any]:
    """Each company's holdings at quarters a and b with the change (or why not), and the industry's summary. Pure: tested."""
    companies = []
    moves: Dict[str, List[float]] = {h: [] for h in HOLDERS}
    pledged: List[Tuple[float, str]] = []
    have_pledge = 0
    for s in syms:
        st, st_why = structs.get(s, (None, None))
        row: Dict[str, Any] = {"symbol": s, "name": names.get(s) or s, "holders": {}}
        for h in HOLDERS:
            pair, why = H.pair_of(h, owns.get(s), st, st_why, a, b)
            if pair is None:
                row["holders"][h] = {"from": None, "to": None, "change": None, "why": why}
                continue
            va, vb = pair
            ch = round(vb - va, 2)
            row["holders"][h] = {"from": va, "to": vb, "change": ch}
            moves[h].append(ch)
            if h == "pledge":
                have_pledge += 1
                if vb > 0:
                    pledged.append((vb, s))
        companies.append(row)
    summary: Dict[str, Any] = {}
    for h in HOLDERS:
        xs = moves[h]
        summary[h] = {"label": H.HOLDERS[h][0], "companies": len(xs), "rose": sum(1 for x in xs if x > 0), "fell": sum(1 for x in xs if x < 0),
                      "held": sum(1 for x in xs if x == 0), "medianChange": _median(xs), "noData": len(syms) - len(xs)}
    pledged.sort(reverse=True)
    summary["pledge"].update({"withPledge": len(pledged), "ofWithFigures": have_pledge,
                              "medianPledgeAmongPledged": _median([p for p, _ in pledged]),
                              "largest": [{"symbol": s, "name": names.get(s) or s, "pledgedPctOfPromoterShares": p} for p, s in pledged[:10]]})
    return {"companies": companies, "summary": summary}


async def ownership(pool: Any, level: str, name: str, frm: Optional[str] = None, to: Optional[str] = None) -> Tuple[int, Dict[str, Any]]:
    col = LEVELS.get(level)
    if not col:
        return 400, {"detail": f"level is one of: {', '.join(sorted(set(LEVELS)))}"}
    b = H.quarter_key(to) if to else None
    a = H.quarter_key(frm) if frm else None
    if (to and b is None) or (frm and a is None):
        return 400, {"detail": "from and to are quarter ends, such as Jun 2026 or 2026-06 (March, June, September or December)."}
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT c.symbol, co.name FROM company_classification c LEFT JOIN companies co ON co.symbol = c.symbol "   # nosec B608 - col is one of four constants
                                f"WHERE c.{col} = $1 ORDER BY c.symbol", name)
        syms = [r["symbol"] for r in rows]
        names = {r["symbol"]: r["name"] for r in rows if r["name"]}
        if not syms:
            return 404, {"detail": f"No company is classified under {name!r} at the {col.replace('_', ' ')} level."}
        owns, structs, newest = await H.load_symbols(conn, syms)
    if b is None:
        b = H.default_quarters(owns)
        if b is None:
            return 200, {"level": col, "name": name, "companies": [], "why": "No shareholding filing of these companies is in FinLit's data yet."}
    a = a or H.previous_quarter(b)
    body = summarise(syms, names, owns, structs, a, b)
    return 200, {"level": col, "name": name, "from": H.quarter_label(a), "to": H.quarter_label(b),
                 "readAt": newest.date().isoformat() if newest else None, **body, "mutualFunds": MF_NOTE, "weighting": WEIGHT_NOTE,
                 "source": H.SOURCE, "notes": [H.ENCUMBRANCE_NOTE, H.ZERO_NOTE], "disclaimer": H.DESCRIBE_NOTE}


@router.get("/api/industry-facts/ownership")
async def industry_ownership(request: Request, level: str = Query("industry", max_length=20), name: str = Query(..., min_length=2, max_length=120),
                             from_: Optional[str] = Query(None, alias="from", max_length=20), to: Optional[str] = Query(None, max_length=20)) -> Response:
    """An industry's ownership and pledges: each company's holdings in the last two quarters with the change, and the summary."""
    started = time.perf_counter()
    status, body = await ownership(request.app.state.store.pool, level, name, from_, to)
    raw = jsonx.dumps(body)
    headers = {"Cache-Control": CACHE if status == 200 else "no-store", "ETag": '"' + hashlib.sha1(raw).hexdigest()[:20] + '"',   # nosec B324 - cache validator
               "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    return Response(content=raw, media_type="application/json", status_code=status, headers=headers)


# ---------------------------------------------------------------------------------------------------- step c: insider and SAST trades
INSIDER_NOTE = ("Insider trades (SEBI's Form C: promoters, directors, key managerial persons) and changes in large holdings under the takeover "
                "regulations (Regulation 29), as filed with the exchanges and read by FinLit (task #820): each row checked by the form's own sum. "
                "Values are the ones the filers wrote, added as written; FinLit works out nothing from a price. Counts cover only the filings "
                "FinLit has read (the reader's start date is given).")


def insider_summary(rows: Sequence[Dict[str, Any]], names: Dict[str, str], syms: Sequence[str]) -> Dict[str, Any]:
    """Counts of an industry's insider and SAST trades: by form and direction, the promoters' own, the companies with the most, and the values
    as filed. Pure: tested."""
    by_form: Dict[str, Dict[str, int]] = {}
    per_co: Dict[str, Dict[str, int]] = {}
    promoter = {"acquired": 0, "disposed": 0}
    value = {"acquired": 0.0, "disposed": 0.0}
    valued = 0
    for r in rows:
        f = by_form.setdefault(r["form"], {"acquired": 0, "disposed": 0})
        f[r["direction"]] += 1
        c = per_co.setdefault(r["symbol"], {"acquired": 0, "disposed": 0})
        c[r["direction"]] += 1
        if r.get("promoter"):
            promoter[r["direction"]] += 1
        if r.get("value_rs") is not None:
            value[r["direction"]] += float(r["value_rs"])
            valued += 1
    top = sorted(per_co.items(), key=lambda kv: -(kv[1]["acquired"] + kv[1]["disposed"]))[:10]
    return {"trades": len(rows), "companiesWithTrades": len(per_co), "companies": len(syms), "byForm": by_form, "promoters": promoter,
            "valueAsFiledRs": {"acquired": round(value["acquired"]), "disposed": round(value["disposed"]), "tradesWithAValue": valued},
            "most": [{"symbol": s, "name": names.get(s) or s, **v} for s, v in top]}


async def insider(pool: Any, level: str, name: str, days: int = 90) -> Tuple[int, Dict[str, Any]]:
    from datetime import date, timedelta
    col = LEVELS.get(level)
    if not col:
        return 400, {"detail": f"level is one of: {', '.join(sorted(set(LEVELS)))}"}
    since = date.today() - timedelta(days=days)
    async with pool.acquire() as conn:
        cos = await conn.fetch(f"SELECT c.symbol, co.name FROM company_classification c LEFT JOIN companies co ON co.symbol = c.symbol "   # nosec B608 - col is one of four constants
                               f"WHERE c.{col} = $1", name)
        syms = [r["symbol"] for r in cos]
        if not syms:
            return 404, {"detail": f"No company is classified under {name!r} at the {col.replace('_', ' ')} level."}
        names = {r["symbol"]: r["name"] for r in cos if r["name"]}
        rows = [dict(r) for r in await conn.fetch(
            "SELECT symbol, form, direction, promoter, value_rs FROM insider_trade WHERE symbol = ANY($1::text[]) AND filed >= $2", syms, since)]
        start = await conn.fetchval("SELECT min(filed) FROM insider_trade")
    return 200, {"level": col, "name": name, "from": since.isoformat(), "to": date.today().isoformat(), "days": days,
                 "readerSince": start.isoformat() if start else None, "forms": {
                     "pit_form_c": "Insider trade (Form C)", "sast_29_1": "Holding crossed 5% (Regulation 29(1))",
                     "sast_29_2": "Change of 2% or more in a holding of 5% or more (Regulation 29(2))"},
                 **insider_summary(rows, names, syms), "note": INSIDER_NOTE, "disclaimer": H.DESCRIBE_NOTE}


@router.get("/api/industry-facts/insider")
async def industry_insider(request: Request, level: str = Query("industry", max_length=20), name: str = Query(..., min_length=2, max_length=120),
                           days: int = Query(90, ge=7, le=400)) -> Response:
    """An industry's insider and SAST trades over the last `days`: counts by form and direction, the promoters' own, values as filed."""
    started = time.perf_counter()
    status, body = await insider(request.app.state.store.pool, level, name, days)
    raw = jsonx.dumps(body)
    headers = {"Cache-Control": CACHE if status == 200 else "no-store", "ETag": '"' + hashlib.sha1(raw).hexdigest()[:20] + '"',   # nosec B324 - cache validator
               "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    return Response(content=raw, media_type="application/json", status_code=status, headers=headers)


# ---------------------------------------------------------------------------------------------------- ESG: the companies' BRSR figures
async def esg(pool: Any, level: str, name: str) -> Tuple[int, Dict[str, Any]]:
    """An industry's ESG block from the BRSR figures read by rules (kpireg/esg.py): the newest year most companies printed, per measure the
    companies, their sum or median and each company's figure with its report, page and year; the others named with their reason."""
    from .kpireg import brsr as B
    from .kpireg import esg as E
    col = LEVELS.get(level)
    if not col:
        return 400, {"detail": f"level is one of: {', '.join(sorted(set(LEVELS)))}"}
    async with pool.acquire() as conn:
        cos = await conn.fetch(f"SELECT c.symbol, co.name FROM company_classification c LEFT JOIN companies co ON co.symbol = c.symbol "   # nosec B608 - col is one of four constants
                               f"WHERE c.{col} = $1", name)
        syms = [r["symbol"] for r in cos]
        if not syms:
            return 404, {"detail": f"No company is classified under {name!r} at the {col.replace('_', ' ')} level."}
        names = {r["symbol"]: r["name"] for r in cos if r["name"]}
        values = [dict(r) for r in await conn.fetch(
            "SELECT symbol, kpi, period, period_end, value, unit, link, filed, page, quote FROM kpi_rule_values "
            "WHERE reader = $1 AND symbol = ANY($2::text[])", B.READER, syms)]
        from .kpireg import service as KS
        values = KS.shown(values, B.READER)          # the one door: a withdrawn or withheld BRSR figure, or a withheld reader, never shown
        kept = {r["symbol"]: r["filed"] for r in await conn.fetch(
            "SELECT symbol, max(filed) AS filed FROM document_pages WHERE kind = $1 AND symbol = ANY($2::text[]) GROUP BY symbol", E.ANNUAL, syms)}
    return 200, {"level": col, "name": name, **E.summary(syms, names, values, kept), "source": "BRSR in each company's annual report",
                 "disclaimer": H.DESCRIBE_NOTE}


@router.get("/api/industry-facts/esg")
async def industry_esg(request: Request, level: str = Query("industry", max_length=20), name: str = Query(..., min_length=2, max_length=120)) -> Response:
    """An industry's ESG figures from its companies' BRSR: energy (with the renewable share), Scope 1 and 2 emissions, water, employees and the
    share of women, each with its report, page and year."""
    started = time.perf_counter()
    status, body = await esg(request.app.state.store.pool, level, name)
    raw = jsonx.dumps(body, default=str)
    headers = {"Cache-Control": CACHE if status == 200 else "no-store", "ETag": '"' + hashlib.sha1(raw).hexdigest()[:20] + '"',   # nosec B324 - cache validator
               "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    return Response(content=raw, media_type="application/json", status_code=status, headers=headers)


# ---------------------------------------------------------------------------------------------------- step e: guidance against what followed
# UPGRADE-PLAN.md L1: "guidance given in filings and calls vs the results that followed (from D3's promise tracker)". The claims are the promise
# tracker's (ask/promises.py, table promise_claims, rebuilt nightly): each a guidance or margin point of a checked call article, read by rules as a
# measure, a range and a period and set against the company's reported quarters. Nothing is read afresh here and no model is asked.
GUIDANCE_DAYS = 400
GUIDANCE_ROWS = 60
VERDICTS = ("in line", "above", "below", "not reported yet", "not measured")
NO_GUIDANCE = "no guidance point with a figure in a checked call article of the period"
GUIDANCE_NOTE = ("What management said in its calls (each point in its own words, its quote checked on the transcript's page) set against what "
                 "the company reported next, by FinLit's promise tracker: in line, above or below the range, not reported yet (the period's "
                 "quarters are not all out; never extrapolated) or not measured (a statement FinLit's quarterly figures cannot check). Revenue "
                 "growth, the operating margin and profit growth are measured; anything else is kept as said. A company with no such point is "
                 "listed with its reason, never counted as anything.")
GUIDANCE_SOURCE = "FinLit's management promise tracker (call transcripts and the reported quarterly results; ask/promises.py)"


def _range_text(low: Optional[float], high: Optional[float]) -> Optional[str]:
    if low is None:
        return None
    return f"{low:g}% or more" if high is None else f"{low:g}% to {high:g}%"


def guidance_summary(rows: Sequence[Dict[str, Any]], names: Dict[str, str], syms: Sequence[str]) -> Dict[str, Any]:
    """An industry's guidance claims: counts by verdict and by measure, how many could be set against a reported figure, the newest claims
    first (at most GUIDANCE_ROWS, each with its call date, page, quote, range, period, verdict and the figure reported), and the companies with
    no claim, with the reason. Pure: tested."""
    from .ask.promises import LABELS
    by_verdict = {v: 0 for v in VERDICTS}
    by_measure: Dict[str, Dict[str, Any]] = {}
    with_claims = set()
    for r in rows:
        v = r["verdict"] if r["verdict"] in by_verdict else "not measured"
        by_verdict[v] += 1
        with_claims.add(r["symbol"])
        if r.get("metric"):
            m = by_measure.setdefault(r["metric"], {**{x: 0 for x in VERDICTS if x != "not measured"}, "label": LABELS.get(r["metric"], r["metric"])})
            if v in m:
                m[v] += 1
    ordered = sorted(rows, key=lambda r: (r.get("filed") or date.min, r["symbol"], -(r.get("page") or 0)), reverse=True)
    out_rows = [{"symbol": r["symbol"], "name": names.get(r["symbol"]) or r["symbol"],
                 "filed": r["filed"].isoformat() if hasattr(r.get("filed"), "isoformat") else r.get("filed"), "page": r.get("page"),
                 "point": r.get("point"), "quote": r.get("quote"), "section": r.get("section"), "measure": r.get("metric"),
                 "measureLabel": LABELS.get(r.get("metric") or "", None), "range": _range_text(r.get("low"), r.get("high")), "period": r.get("period"),
                 "verdict": r["verdict"], "actual": r.get("actual"), "actualPeriod": r.get("actual_period"), "detail": r.get("detail"),
                 "link": r.get("link")} for r in ordered[:GUIDANCE_ROWS]]
    return {"companies": len(syms), "companiesWithGuidance": len(with_claims), "claims": len(rows), "byVerdict": by_verdict,
            "checked": by_verdict["in line"] + by_verdict["above"] + by_verdict["below"], "byMeasure": by_measure, "rows": out_rows,
            "rowsShown": len(out_rows),
            "without": [{"symbol": s, "name": names.get(s) or s, "why": NO_GUIDANCE} for s in sorted(syms) if s not in with_claims]}


async def guidance(pool: Any, level: str, name: str, days: int = GUIDANCE_DAYS) -> Tuple[int, Dict[str, Any]]:
    from datetime import timedelta
    col = LEVELS.get(level)
    if not col:
        return 400, {"detail": f"level is one of: {', '.join(sorted(set(LEVELS)))}"}
    since = date.today() - timedelta(days=days)
    async with pool.acquire() as conn:
        cos = await conn.fetch(f"SELECT c.symbol, co.name FROM company_classification c LEFT JOIN companies co ON co.symbol = c.symbol "   # nosec B608 - col is one of four constants
                               f"WHERE c.{col} = $1", name)
        syms = [r["symbol"] for r in cos]
        if not syms:
            return 404, {"detail": f"No company is classified under {name!r} at the {col.replace('_', ' ')} level."}
        names = {r["symbol"]: r["name"] for r in cos if r["name"]}
        rows = [dict(r) for r in await conn.fetch(
            "SELECT symbol, link, filed, page, point, quote, section, metric, low, high, period, verdict, actual, actual_period, detail "
            "FROM promise_claims WHERE symbol = ANY($1::text[]) AND filed >= $2", syms, since)]
        checked = await conn.fetchval("SELECT max(checked_at) FROM promise_claims WHERE symbol = ANY($1::text[])", syms)
    return 200, {"level": col, "name": name, "from": since.isoformat(), "to": date.today().isoformat(), "days": days,
                 "checkedAt": checked.isoformat() if checked else None, **guidance_summary(rows, names, syms), "note": GUIDANCE_NOTE,
                 "source": GUIDANCE_SOURCE, "disclaimer": H.DESCRIBE_NOTE}


@router.get("/api/industry-facts/guidance")
async def industry_guidance(request: Request, level: str = Query("industry", max_length=20), name: str = Query(..., min_length=2, max_length=120),
                            days: int = Query(GUIDANCE_DAYS, ge=30, le=800)) -> Response:
    """An industry's guidance from its companies' calls against what they reported next: counts by verdict and measure, each claim quoted with
    its page and call date, and the companies with no such point."""
    started = time.perf_counter()
    status, body = await guidance(request.app.state.store.pool, level, name, days)
    raw = jsonx.dumps(body, default=str)
    headers = {"Cache-Control": CACHE if status == 200 else "no-store", "ETag": '"' + hashlib.sha1(raw).hexdigest()[:20] + '"',   # nosec B324 - cache validator
               "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    return Response(content=raw, media_type="application/json", status_code=status, headers=headers)
