"""The management promise tracker (FinLit AI plan D3, task #839: "what each company said in its call against what it reported next, dated, from
transcripts and results; every claim quoted with its page; describe only").

Where the claims come from: the checked article of each call transcript (task #620, ask/articles.py, table doc_articles): its "Guidance and outlook"
and "Margins and costs" points, each in management's words with its quote verified on its page. Nothing here reads a transcript afresh and no model
is asked: a point becomes a claim only when its words say, by rules (parse), what is measured, the range and the period:

    metric   revenue growth (year on year), operating (EBITDA) margin, net profit growth; anything else (orders, capacity, volumes) is kept as said,
             with "FinLit's figures do not measure this"
    range    "15-18%", "15% to 18%", "about 20%" (± 1 point), "at least 25%" (no upper end)
    period   "FY27", "this year" / "full year" (the call's own fiscal year), "next year", "H2" / "second half", "next quarter", "Q3"
The claim is then checked against what the company reported next (its stored quarterly results, snapshots "financials", consolidated first), the
same way for every company (verdict):

    in line            the reported figure is inside the range (or within 1 point of a single figure)
    above / below      outside it, with the figure and its quarters
    not reported yet   the period's quarters are not all reported; the quarters so far are shown, never extrapolated
    not measured       no period or no measure FinLit's figures hold

Every row says what was said (the point, its quote and page, the call's date), what was reported (the figure, its quarters) and the verdict in
words. Describe only: "in line with what management said", never "kept its promise" or any judgement of the company.
Table promise_claims (migration 313), rebuilt nightly by the job "promise-tracker"; GET /api/stocks/{symbol}/promises."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..normalize.sanity import no_sales_section

RULES = "promises-1"
SECTIONS = ("guidance", "margins")
TOLERANCE = 1.0                  # points: a single figure ("about 20%") is in line within this
LABELS = {"revenue_growth": "revenue growth, year on year", "opm": "operating (EBITDA) margin", "profit_growth": "net profit growth, year on year"}

_PCT = r"(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent|percent)"
_RANGE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent|percent)?\s*(?:to|-|–|and)\s*" + _PCT, re.I)
_ONE = re.compile(_PCT, re.I)
_FLOOR = re.compile(r"\b(?:at least|more than|over|above|upwards of|in excess of|north of|minimum of)\s+(?:about\s+|around\s+)?" + _PCT, re.I)
_MARGIN = re.compile(r"\b(?:ebitda|operating|op\.?|opm)\s+margins?\b|(?<!pat )(?<!net )(?<!gross )(?<!profit )(?<!pbt )\bmargins?\b", re.I)
_OTHER_MARGIN = re.compile(r"\b(?:pat|net|gross|profit|pbt)\s+margins?\b", re.I)
# a promise looks forward; a sentence that reports what happened ("stood at", "improved from") is not one
_FUTURE = re.compile(r"\b(?:expect\w*|guid\w*|target\w*|aim\w*|anticipat\w*|envisag\w*|foresee\w*|plan(?:s|ning)? to|intend\w*|will|shall|should|"
                     r"would|going forward|outlook|confident|look(?:ing)? (?:to|at|for)|endeavou?r\w*|on track|estimate\w*|project\w*|see(?:s|ing)? .{0,20}(?:growth|margins?))\b", re.I)
_PAST = re.compile(r"\b(?:stood at|was|were|reported|recorded|registered|achieved|delivered|grew|improved|declined|fell|rose|came in|compared with|against)\b", re.I)
_REVENUE = re.compile(r"\b(?:revenue|revenues|top ?line|sales|turnover|income from operations)\b", re.I)
_PROFIT = re.compile(r"\b(?:pat|net profit|bottom ?line|profit after tax|earnings)\b", re.I)
_GROWTH = re.compile(r"\b(?:grow\w*|growth|increase\w*|rise|up by|cagr|expan\w*)\b", re.I)
_SHARE = re.compile(r"\b(?:share of|contribution|mix|of (?:total|our) (?:revenue|sales|turnover))\b", re.I)
_FY = re.compile(r"\bFY\s?'?(?:20)?(\d{2})\b", re.I)
_QN = re.compile(r"\bQ([1-4])\s?(?:FY\s?'?(?:20)?(\d{2}))?\b", re.I)
_THIS_YEAR = re.compile(r"\b(?:this|the current|current|full)\s+(?:financial\s+|fiscal\s+)?year\b|\bfull[- ]year\b", re.I)
_NEXT_YEAR = re.compile(r"\bnext\s+(?:financial\s+|fiscal\s+)?year\b", re.I)
_H2 = re.compile(r"\b(?:H2|second half)\b", re.I)
_NEXT_Q = re.compile(r"\bnext quarter\b", re.I)
_MULTI = re.compile(r"\b(?:next|over the next|coming)\s+(?:two|three|four|five|2|3|4|5)\s+years\b|\bby FY|\bbetween FY|\bCAGR\b", re.I)


@dataclass
class Claim:
    metric: Optional[str]          # revenue_growth | opm | profit_growth | None (not measured by FinLit's figures)
    low: Optional[float]
    high: Optional[float]          # None: no upper end ("at least")
    period: Optional[str]          # "FY27" | "H2 FY27" | "Q3 FY27" | None


def _fy_of(fy2: str) -> int:
    return 2000 + int(fy2)


def label(period: Tuple[str, int, int]) -> str:
    kind, fy, n = period
    return f"FY{fy % 100:02d}" if kind == "FY" else f"H{n} FY{fy % 100:02d}" if kind == "H" else f"Q{n} FY{fy % 100:02d}"


def call_quarter(filed: date) -> Tuple[int, int]:
    """The fiscal year and quarter a call speaks about: calls are held after the quarter they report (a call filed in Nov 2026 is about Jul-Sep 2026,
    Q2 FY27). Pure: tested."""
    m, y = filed.month, filed.year
    q_end_month = ((m - 1) // 3) * 3          # the last month of the previous calendar quarter (0 means December of the year before)
    if q_end_month == 0:
        y, q_end_month = y - 1, 12
    fy = y + 1 if q_end_month >= 4 else y      # Apr-Mar fiscal years
    q = {6: 1, 9: 2, 12: 3, 3: 4}[q_end_month]
    return fy, q


def period_of(text: str, filed: date) -> Optional[Tuple[str, int, int]]:
    """("FY", fy, 0) | ("H", fy, 2) | ("Q", fy, n): the period a claim is about, relative to its call; None when unclear or over several years. Pure:
    tested."""
    if _MULTI.search(text):
        return None
    fy, q = call_quarter(filed)
    m = _QN.search(text)
    if m and not _FY.search(text[: m.start()]):
        return ("Q", _fy_of(m.group(2)) if m.group(2) else fy, int(m.group(1)))
    years = {_fy_of(x) for x in _FY.findall(text)}
    if len(years) == 1:
        y = years.pop()
        return ("H", y, 2) if _H2.search(text) else ("FY", y, 0)
    if len(years) > 1:
        return None
    if _NEXT_Q.search(text):
        return ("Q", fy + (q == 4), 1 if q == 4 else q + 1)
    if _H2.search(text) and q <= 2:
        return ("H", fy, 2)
    if _NEXT_YEAR.search(text):
        return ("FY", fy + 1, 0)
    if _THIS_YEAR.search(text):
        return ("FY", fy, 0)
    return None


_CLAUSE = re.compile(r";|,?\s+(?:and|with|while|whereas|alongside)\s+(?=[^,;]*\d)", re.I)


def parse_all(text: str, filed: date) -> List[Claim]:
    """Every claim of a guidance point: each clause with a figure is one ("revenue growth of 15% with an EBITDA margin of 18-20% in FY27" is
    two), its period read from the clause or else from the whole point. A point with no figure is one unmeasured claim. Pure: tested."""
    t = " ".join((text or "").split())
    if not _FUTURE.search(t) or (_PAST.search(t) and not re.search(r"\b(?:expect|guid|target|aim|outlook|will|should)\w*", t, re.I)):
        return []                              # not a forward-looking statement: a reported result, not a claim
    whole = period_of(t, filed)
    out: List[Claim] = []
    numeric = False
    for part in _CLAUSE.split(t):
        if not _ONE.search(part):
            continue
        numeric = True
        c = parse(part, filed)
        if c.period is None and whole is not None and not _MULTI.search(part):
            c.period = label(whole)
        if c.metric is None and out and out[-1].metric and not (_MARGIN.search(part) or _REVENUE.search(part) or _PROFIT.search(part)):
            c.metric = out[-1].metric          # "15% in FY27 and 18% in FY28": the measure carries over
        if c.period and _ended(c.period, filed):
            continue                           # a period already over when the call was held: what happened, not what is expected
        out.append(c)
    if numeric:
        return out                             # every figure was about a period already over: nothing to check
    if whole is not None and _ended(label(whole), filed):
        return []
    return [Claim(None, None, None, label(whole) if whole else None)]


def _ended(period: str, filed: date) -> bool:
    """Whether a claim's period had ended by the quarter its call speaks about. Pure: tested."""
    m = re.match(r"(?:(H|Q)(\d) )?FY(\d{2})", period)
    if not m:
        return False
    fy, n = 2000 + int(m.group(3)), int(m.group(2) or 0)
    last_q = {"H": 4, "Q": n}.get(m.group(1) or "", 4)
    cfy, cq = call_quarter(filed)
    return (fy, last_q) <= (cfy, cq)


def parse(text: str, filed: date) -> Claim:
    """One clause as a claim (see the module's notes). Pure: tested."""
    t = " ".join((text or "").split())
    metric: Optional[str] = None
    if _MARGIN.search(t) and not _OTHER_MARGIN.search(t):
        metric = "opm"
    elif _REVENUE.search(t) and _GROWTH.search(t) and not _SHARE.search(t):
        metric = "revenue_growth"
    elif _PROFIT.search(t) and _GROWTH.search(t):
        metric = "profit_growth"
    low = high = None
    f = _FLOOR.search(t)
    r = _RANGE.search(t)
    one = _ONE.search(t)
    if f:
        low, high = float(f.group(1)), None
    elif r:
        a, b = float(r.group(1)), float(r.group(2))
        low, high = min(a, b), max(a, b)
    elif one:
        v = float(one.group(1))
        low, high = v - TOLERANCE, v + TOLERANCE
    p = period_of(t, filed)
    if metric is None or low is None:
        return Claim(metric if low is not None else None, low, high, label(p) if p else None)
    return Claim(metric, low, high, label(p) if p else None)


# ------------------------------------------------------------------------------------------------ what was reported
def quarters_of(fin: Dict[str, Any]) -> Dict[Tuple[int, int], Dict[str, float]]:
    """{(fy, q): {revenue, operating_profit, net_profit}} from a snapshot's financials section (quarterly P&L, crore). Pure: tested."""
    qpl = ((fin or {}).get("quarterly") or {}).get("pl") or {}
    ends, rows = qpl.get("periodEnds") or [], qpl.get("rows") or {}
    out: Dict[Tuple[int, int], Dict[str, float]] = {}
    for i, end in enumerate(ends):
        try:
            d = date.fromisoformat(str(end)[:10])
        except ValueError:
            continue
        fy = d.year + 1 if d.month >= 4 else d.year
        q = {6: 1, 9: 2, 12: 3, 3: 4}.get(d.month)
        if not q:
            continue
        vals = {}
        for k in ("revenue", "operating_profit", "net_profit"):
            seq = rows.get(k) or []
            v = seq[i] if i < len(seq) else None
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                vals[k] = float(v)
        out[(fy, q)] = vals
    return out


def _span(period: Tuple[str, int, int]) -> List[Tuple[int, int]]:
    kind, fy, n = period
    return [(fy, q) for q in (1, 2, 3, 4)] if kind == "FY" else [(fy, 3), (fy, 4)] if kind == "H" else [(fy, n)]


def _sum(qs: Dict[Tuple[int, int], Dict[str, float]], span: Sequence[Tuple[int, int]], key: str) -> Optional[float]:
    vals = [qs.get(x, {}).get(key) for x in span]
    return sum(vals) if vals and all(v is not None for v in vals) else None  # type: ignore[misc]


def measure(metric: str, qs: Dict[Tuple[int, int], Dict[str, float]], span: Sequence[Tuple[int, int]]) -> Optional[float]:
    """The reported figure of a metric over the quarters given (all must be reported). Pure: tested."""
    if metric == "opm":
        rev, op = _sum(qs, span, "revenue"), _sum(qs, span, "operating_profit")
        return round(100 * op / rev, 2) if rev and op is not None else None
    key = "revenue" if metric == "revenue_growth" else "net_profit"
    now, before = _sum(qs, span, key), _sum(qs, [(fy - 1, q) for fy, q in span], key)
    if key == "revenue" and now is not None and now <= 0:   # task #940: no growth to a zero revenue (no revenue from operations)
        return None
    return round(100 * (now / before - 1), 2) if now is not None and before and before > 0 else None


def _quarters_text(span: Sequence[Tuple[int, int]]) -> str:
    names = {1: "Apr–Jun", 2: "Jul–Sep", 3: "Oct–Dec", 4: "Jan–Mar"}
    def one(fy: int, q: int) -> str:
        return f"{names[q]} {fy if q == 4 else fy - 1}"
    return one(*span[0]) if len(span) == 1 else f"{one(*span[0])} to {one(*span[-1])}"


def verdict(claim: Claim, qs: Dict[Tuple[int, int], Dict[str, float]]) -> Dict[str, Any]:
    """What was reported against the claim, in words. Pure: tested."""
    if claim.metric is None or claim.low is None:
        return {"verdict": "not measured", "detail": "FinLit's quarterly figures do not measure this kind of statement."}
    if claim.period is None:
        return {"verdict": "not measured", "detail": "The statement gives no single period FinLit can check (or spans several years)."}
    m = re.match(r"(?:(H|Q)(\d) )?FY(\d{2})", claim.period)
    kind = m.group(1) or "FY"  # type: ignore[union-attr]
    period = (kind, 2000 + int(m.group(3)), int(m.group(2) or 0))  # type: ignore[union-attr]
    span = _span(period)
    got = measure(claim.metric, qs, span)
    if got is None:
        done = [x for x in span if x in qs and qs[x]]
        so_far = measure(claim.metric, qs, done) if done else None
        tail = f"; so far ({_quarters_text(done)}): {so_far:.1f}%" if so_far is not None else ""
        return {"verdict": "not reported yet", "detail": f"Not all of {claim.period} is reported yet{tail}.", "soFar": so_far}
    where = _quarters_text(span)
    rng = f"{claim.low:g}% or more" if claim.high is None else f"{claim.low:g}% to {claim.high:g}%"
    if got < claim.low:
        v = "below"
    elif claim.high is not None and got > claim.high:
        v = "above"
    else:
        v = "in line"
    words = {"in line": "within", "below": "below", "above": "above"}[v]
    return {"verdict": v, "actual": got, "actualPeriod": where,
            "detail": f"Reported {LABELS[claim.metric]} of {got:.1f}% for {where}, {words} the {rng} management spoke of."}


# ------------------------------------------------------------------------------------------------ nightly
async def run(store: Any, max_minutes: float = 10.0) -> Dict[str, Any]:
    """Job "promise-tracker": every checked call-transcript article's guidance and margin points as claims, checked against the company's reported
    quarters, written to promise_claims (each company's rows replaced in one transaction)."""
    started = time.monotonic()
    counts = {"calls": 0, "claims": 0, "inLine": 0, "above": 0, "below": 0, "notYet": 0, "notMeasured": 0}
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT link, symbol, filed, article FROM doc_articles WHERE kind = 'Call transcript' AND status = 'ok' AND filed IS NOT NULL "
                                "AND filed >= now() - interval '800 days' ORDER BY symbol, filed")
        by_sym: Dict[str, List[Any]] = {}
        for r in rows:
            by_sym.setdefault(r["symbol"], []).append(r)
        for sym, calls in by_sym.items():
            if time.monotonic() - started > max_minutes * 60:
                break
            body = await conn.fetchval("SELECT body FROM snapshots WHERE symbol = $1 AND section = 'financials' ORDER BY (statement = 'consolidated') DESC LIMIT 1", sym)
            qs = quarters_of(no_sales_section(json.loads(body) if isinstance(body, str) else (body or {})))     # tasks #940 and #944
            out = []
            for r in calls:
                art = r["article"] if isinstance(r["article"], dict) else json.loads(r["article"] or "{}")
                counts["calls"] += 1
                for sec in SECTIONS:
                    for pt in ((art.get("sections") or {}).get(sec) or []):
                        text = str(pt.get("point") or "")
                        for c in parse_all(text, r["filed"]):
                            v = verdict(c, qs)
                            out.append((sym, r["link"], r["filed"], int(pt.get("page") or 0) or None, text[:600], str(pt.get("quote") or "")[:400], sec,
                                        c.metric, c.low, c.high, c.period, v["verdict"], v.get("actual"), v.get("actualPeriod"), v["detail"][:400], RULES))
                            counts["claims"] += 1
                            counts[{"in line": "inLine", "above": "above", "below": "below", "not reported yet": "notYet"}.get(v["verdict"], "notMeasured")] += 1
            async with conn.transaction():
                await conn.execute("DELETE FROM promise_claims WHERE symbol = $1", sym)
                if out:
                    await conn.executemany(
                        "INSERT INTO promise_claims (symbol, link, filed, page, point, quote, section, metric, low, high, period, verdict, actual, actual_period, "
                        "detail, rules) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16) ON CONFLICT DO NOTHING", out)
    counts.update(status="ok", seconds=round(time.monotonic() - started, 1), companies=len(by_sym), at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    try:
        await store.redis.set(LAST_KEY, json.dumps(counts), ex=8 * 86400)
    except Exception:   # nosec B110 - the summary is a convenience
        pass
    return counts


async def for_symbol(conn: Any, symbol: str, limit: int = 40) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT filed, page, point, quote, section, metric, low, high, period, verdict, actual, actual_period, detail, link FROM promise_claims "
                            "WHERE symbol = $1 ORDER BY filed DESC, verdict = 'not measured', page LIMIT $2", symbol, limit)
    return [{**{k: r[k] for k in ("page", "point", "quote", "section", "metric", "low", "high", "period", "verdict", "actual", "detail", "link")},
             "filed": r["filed"].isoformat() if r["filed"] else None, "actualPeriod": r["actual_period"]} for r in rows]


def as_dict(c: Claim) -> Dict[str, Any]:
    return asdict(c)


# ------------------------------------------------------------------------------------------------ the route and the job's probe
from fastapi import APIRouter, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

router = APIRouter()
_SYM = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
LAST_KEY = "promises:last"
DISCLAIMER = ("What management said in its earnings calls, beside what the company reported next. Describes the record; not a recommendation. "
              "Information only, not investment advice.")


@router.get("/api/stocks/{symbol}/promises")
async def promises_route(request: Request, symbol: str):
    """The company's claims and how what it reported next compares (the same for every visitor: kept 10 minutes)."""
    sym = symbol.strip().upper()
    if not _SYM.match(sym):
        return JSONResponse({"status": "invalid_symbol"}, status_code=400, headers={"Cache-Control": "no-store"})
    async with request.app.state.store.pool.acquire() as conn:
        rows = await for_symbol(conn, sym)
    measured = [r for r in rows if r["verdict"] in ("in line", "above", "below")]
    body = {"symbol": sym, "claims": rows, "counts": {v: sum(1 for r in rows if r["verdict"] == v) for v in ("in line", "above", "below", "not reported yet", "not measured")},
            "measured": len(measured), "source": "FinLit's checked articles of the company's call transcripts (each point's quote verified on its page) and "
            "its reported quarterly results", "rules": RULES, "disclaimer": DISCLAIMER,
            **({} if rows else {"reason": "No checked call-transcript article holds guidance for this company yet."})}
    return JSONResponse(body, headers={"Cache-Control": "public, max-age=600"})


async def has_work(store: Any) -> Optional[bool]:
    """Probe: no run in the last 20 hours."""
    try:
        raw = await store.redis.get(LAST_KEY)
    except Exception:
        return None
    if not raw:
        return True
    try:
        at = datetime.fromisoformat(json.loads(raw)["at"])
    except (ValueError, KeyError, TypeError):
        return True
    return (datetime.now(timezone.utc) - at).total_seconds() > 20 * 3600
