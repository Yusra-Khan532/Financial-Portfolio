"""The FinLit MCP tools. Each one asks the website's own public route(s) in-process, as an anonymous visitor (see gateway.py), and reshapes
nothing but the layout: the numbers are the route's. Read-only: there are no tools that write, and no tool takes a login or a watchlist."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Awaitable, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

from .gateway import Gateway, ToolError
from .schema import SYMBOL_RE, SYMBOL_SCHEMA, clean_symbol

IST = ZoneInfo("Asia/Kolkata")
DISCLAIMER = ("Describes the company's financial health from its filings and prices; not a recommendation. "
              "FinLit Ventures is a technology company and is not registered with SEBI or AMFI.")
SOURCE_STOCKS = "FinLit Ventures research database: company filings and exchange prices, the same figures the FinLit website shows"
MAX_BATCH = 20


@dataclass
class Out:
    data: Any
    as_of: Any = None
    source: str = SOURCE_STOCKS
    routes: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


Handler = Callable[[Gateway, Dict[str, Any]], Awaitable[Out]]


@dataclass
class Tool:
    name: str
    title: str
    description: str
    properties: Dict[str, Any]
    handler: Handler
    required: List[str] = field(default_factory=list)

    def listing(self) -> Dict[str, Any]:
        schema: Dict[str, Any] = {"type": "object", "properties": self.properties, "additionalProperties": False}
        if self.required:
            schema["required"] = self.required
        return {"name": self.name, "title": self.title, "description": self.description, "inputSchema": schema,
                "annotations": {"title": self.title, "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}


# ------------------------------------------------------------------------------------------------------------- helpers
def _sym_prop(extra: str = "") -> Dict[str, Any]:
    return dict(SYMBOL_SCHEMA, description=SYMBOL_SCHEMA["description"] + extra)


async def _section(gw: Gateway, sym: str, section: str = "") -> Dict[str, Any]:
    path = f"/api/stocks/{sym}" + (f"/{section}" if section else "")
    return await gw.json(path, subject=f"The company {sym}")


def _tail(values: Any, n: int) -> Any:
    return values[-n:] if isinstance(values, list) else values


def _slim_lists(obj: Any, keep: int, hit: List[str], path: str = "") -> Any:
    """Long lists inside a detail answer (price series, NAV history) are cut to the newest `keep` entries; the cut is reported."""
    if isinstance(obj, dict):
        return {k: _slim_lists(v, keep, hit, f"{path}.{k}") for k, v in obj.items()}
    if isinstance(obj, list):
        if len(obj) > keep:
            hit.append(f"{path.lstrip('.') or 'list'}: newest {keep} of {len(obj)} entries")
            obj = obj[-keep:]
        return [_slim_lists(x, keep, hit, path) for x in obj]
    return obj


def _today_ist() -> date:
    return datetime.now(IST).date()


# ------------------------------------------------------------------------------------------------------------- tools
async def search_stocks(gw: Gateway, a: Dict[str, Any]) -> Out:
    q = a["query"].strip()
    if not q:
        raise ToolError("query is empty: give a company name or symbol.")
    body = await gw.json("/api/stocks/search-index", subject="The company list")
    fields = body.get("fields") or ["symbol", "name", "bse", "ready", "nse"]
    ix = {f: i for i, f in enumerate(fields)}
    needle = q.lower()
    scored = []
    for row in body.get("rows", []):
        sym, name = str(row[ix["symbol"]]), str(row[ix["name"]])
        bse = str(row[ix["bse"]]) if "bse" in ix and len(row) > ix["bse"] else ""
        s, n = sym.lower(), name.lower()
        if s == needle or bse == needle:
            rank = 0
        elif s.startswith(needle) or n.startswith(needle):
            rank = 1
        elif any(w.startswith(needle) for w in n.replace("&", " ").split()):
            rank = 3
        elif needle in n or needle in s:
            rank = 4
        else:
            continue
        ready = bool(row[ix["ready"]]) if "ready" in ix else False
        scored.append((rank, not ready, len(sym), sym, name, bse, ready))
    scored.sort()
    items = [{"symbol": s, "name": n, "bseCode": b or None, "reportReady": r} for _, _, _, s, n, b, r in scored[: a["limit"]]]
    notes = ["reportReady false means the company is listed but FinLit has not prepared its report yet."]
    if not items:
        notes.append("No company matched. Try a shorter part of the name, or the exchange symbol.")
    return Out({"query": q, "matches": len(scored), "returned": len(items), "companies": items}, routes=["/api/stocks/search-index"], notes=notes,
               as_of=_today_ist().isoformat())


async def get_stock_quote(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    s = await _section(gw, sym)
    q = s.get("quote")
    notes = [] if q else ["No price is available for this company yet."]
    return Out({"symbol": sym, "name": (s.get("profile") or {}).get("name"), "currency": "INR", "quote": q, "range52": s.get("range52")},
               as_of=(q or {}).get("asOf") or (s.get("dataQuality") or {}).get("priceAsOf"), routes=[f"/api/stocks/{sym}"], notes=notes)


async def get_batch_quotes(gw: Gateway, a: Dict[str, Any]) -> Out:
    syms: List[str] = []
    for raw in a["symbols"]:
        sym = clean_symbol(raw, "symbols[]")
        if sym not in syms:
            syms.append(sym)
    sem = asyncio.Semaphore(4)

    async def one(sym: str) -> Dict[str, Any]:
        async with sem:
            try:
                s = await _section(gw, sym)
            except ToolError as e:
                return {"symbol": sym, "name": None, "quote": None, "error": str(e)}
            return {"symbol": sym, "name": (s.get("profile") or {}).get("name"), "quote": s.get("quote")}

    rows = await asyncio.gather(*(one(s) for s in syms))
    stamps = [r["quote"]["asOf"] for r in rows if r.get("quote") and r["quote"].get("asOf")]
    return Out({"currency": "INR", "quotes": rows}, as_of=max(stamps) if stamps else None, routes=[f"/api/stocks/{s}" for s in syms],
               notes=[] if stamps else ["No prices were available."])


async def get_company_profile(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    s = await _section(gw, sym)
    meta = s.get("meta") or {}
    return Out({"symbol": sym, "profile": s.get("profile"), "statementBasis": meta.get("statement")}, as_of=meta.get("generatedAt"),
               routes=[f"/api/stocks/{sym}"])


# Task #557: the per-share figures come adjusted for every later split, bonus and rights issue (compare_classify: FinEdge's way), so FY21 and FY26
# compare directly. Said with every financials result, so a model never halves or doubles them again for a bonus the figures already reflect.
PER_SHARE = ("Per-share figures (eps) are already adjusted for every later split, bonus and rights issue, so any two periods compare directly. "
             "Never adjust them again for a split or bonus.")


async def get_financials(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    period, n = a["period"], a["limit"]
    f = await _section(gw, sym, "financials")
    block = (f.get("quarterly") if period == "quarterly" else f.get("yearly")) or {}
    out: Dict[str, Any] = {}
    for code, label in (("pl", "profitAndLoss"), ("bs", "balanceSheet"), ("cf", "cashFlow")):
        st = block.get(code)
        if not st:
            continue
        out[label] = {"periods": _tail(st.get("periods"), n), "periodEnds": _tail(st.get("periodEnds"), n),
                      "rows": {k: _tail(v, n) for k, v in (st.get("rows") or {}).items()}}
    notes = ["Amounts are in the unit given (Cr = crore rupees; eps is rupees per share). null means the figure is not available for that period.", PER_SHARE]
    missing = [name for code, name in (("pl", "profit and loss"), ("bs", "balance sheet"), ("cf", "cash flow")) if not block.get(code)]
    if missing:
        notes.append(f"Not available for the {period} view: {', '.join(missing)}.")
    eps_extra = eps_reported_view(f, n) if period != "quarterly" else {}
    if eps_extra:
        notes += eps_notes(eps_extra)
    last = ((out.get("profitAndLoss") or {}).get("periodEnds") or [None])[-1]
    return Out({"symbol": sym, "period": period, "unit": f.get("unit"), "statementBasis": (f.get("meta") or {}).get("statement"),
                "perShareBasis": "adjusted for every later split, bonus and rights issue", **out, **eps_extra},
               as_of=last, routes=[f"/api/stocks/{sym}/financials"], notes=notes)


# Task #896 (seen 20 Dec 2026, M5 Q5): beside the provider's eps row, the EPS each company reported in its own results filing or annual report
# (finlit/repeps), with the bonus and split adjustment named, and the provider's basis where FinLit can show it. Runtime result data and notes only:
# the tool's description and schema are unchanged (their hashes are pinned in tests/test_ask_sectors.py and test_world_ai_649.py).
def eps_reported_view(f: Dict[str, Any], n: int) -> Dict[str, Any]:
    rep, basis = f.get("epsReported"), f.get("epsBasis")
    if not isinstance(rep, dict) and not isinstance(basis, dict):
        return {}
    out: Dict[str, Any] = {}
    if isinstance(rep, dict):
        years = [{k: y.get(k) for k in ("fiscalYear", "basis", "epsBasic", "epsDiluted", "adjusted", "provider", "source")}
                 for y in (rep.get("years") or []) if isinstance(y, dict)][-n:]
        out["epsReported"] = {"years": years, "missing": (rep.get("missing") or [])[-n:]}
        if rep.get("error"):
            out["epsReported"]["error"] = rep["error"]
    if isinstance(basis, dict):
        out["epsBasis"] = {k: basis.get(k) for k in ("provider", "providerKind", "reported") if basis.get(k)}
    return out


def eps_notes(extra: Dict[str, Any]) -> List[str]:
    rep = extra.get("epsReported") or {}
    prov = (extra.get("epsBasis") or {}).get("provider")
    years = rep.get("years") or []
    notes: List[str] = []
    if years:
        shown = ", ".join(f"{y['fiscalYear']} Rs {y['epsBasic']:g} as reported ({y['basis']}"
                          + (f"; Rs {y['adjusted']['epsBasic']:g} after {' and '.join(y['adjusted']['actions'])}" if (y.get("adjusted") or {}).get("status") == "adjusted" else "")
                          + ")" for y in years[-3:] if isinstance(y.get("epsBasic"), (int, float)))
        notes.append("For EPS history and growth, use epsReported first: the EPS the company reported in its own results filing or annual report "
                     "(document, page and basis given), and its 'adjusted' figure, already divided by each bonus and split dated after that filing "
                     f"(never adjust it again). Name the basis of every EPS figure you give. Latest: {shown}.")
        notes.append("Work a growth rate from the adjusted reported figures of both years when both are in epsReported; otherwise from the eps row "
                     "of both years, saying it is the provider's figure. Never mix the two in one growth rate.")
    else:
        why = "; ".join(f"{m['fiscalYear']}: {m['reason']}" for m in (rep.get("missing") or [])[-2:] if isinstance(m, dict))
        notes.append("No EPS reported in the company's own filings is held for these years" + (f" ({why})" if why else "") +
                     "; the eps row is the provider's figure: say so when giving it.")
    if prov:
        notes.append(f"Basis of the eps row: {prov}")
    return notes


async def get_ratios(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    r = await _section(gw, sym, "ratios")
    latest = {k: {"label": v.get("label"), "value": v.get("value"), "unit": v.get("unit"), "period": v.get("period")} for k, v in (r.get("latest") or {}).items()}
    hist = r.get("history") or {}
    notes = list(r.get("notes") or [])
    notes.append("Only the ratios the website shows to a visitor without an account are included.")
    periods = [v["period"] for v in latest.values() if v.get("period")]
    return Out({"symbol": sym, "latest": latest, "history": {"periods": _tail(hist.get("periods"), 8), "rows": {k: _tail(v, 8) for k, v in (hist.get("rows") or {}).items()}}},
               as_of=(r.get("meta") or {}).get("generatedAt"), routes=[f"/api/stocks/{sym}/ratios"], notes=notes + ([f"Periods covered include: {sorted(set(periods))[:6]}"] if periods else []))


async def get_shareholding(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    o = await _section(gw, sym, "ownership")
    notes = [] if o.get("latest") else ["No shareholding pattern is available for this company."]
    return Out({"symbol": sym, "unit": "% of shares", "periods": o.get("periods"), "series": o.get("series"), "latest": o.get("latest"),
                "comparedWith": o.get("comparedWith")}, as_of=o.get("asOf"), routes=[f"/api/stocks/{sym}/ownership"], notes=notes)


RANGES = ((31, "1M"), (183, "6M"), (366, "1Y"), (1096, "3Y"), (1827, "5Y"))


def _weekly(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    key = None
    for r in rows:
        y, w, _ = date.fromisoformat(r["date"]).isocalendar()
        if (y, w) != key:
            key = (y, w)
            out.append(dict(r))
            continue
        cur = out[-1]
        cur["date"], cur["close"] = r["date"], r["close"]
        for f, fn in (("high", max), ("low", min)):
            if cur.get(f) is not None and r.get(f) is not None:
                cur[f] = fn(cur[f], r[f])
        if cur.get("volume") is not None and r.get("volume") is not None:
            cur["volume"] += r["volume"]
    return out


async def get_price_history(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym, days, interval = clean_symbol(a["symbol"]), a["days"], a["interval"]
    rng = next((name for limit, name in RANGES if days <= limit), "5Y")
    p = await _section(gw, sym, f"price-{rng}")
    s = p.get("series") or {}
    ts = s.get("t") or []
    if not ts:
        raise ToolError(f"No price history is stored for {sym}.")
    cut = (date.fromisoformat(ts[-1]) - timedelta(days=days)).isoformat()
    rows = []
    for i, t in enumerate(ts):
        if t < cut:
            continue
        rows.append({"date": t, **{name: (s[key][i] if key in s and i < len(s[key]) else None)
                                   for name, key in (("open", "o"), ("high", "h"), ("low", "l"), ("close", "c"), ("volume", "v"))}})
    notes = []
    grain = p.get("grain")
    if grain == "weekly" and interval == "daily":
        notes.append("Beyond about one year the website stores weekly candles only (first open, highest high, lowest low, last close), so daily prices are not available for this span; weekly rows are returned.")
        interval = "weekly"
    elif interval == "weekly" and grain == "daily":
        rows = _weekly(rows)
        notes.append("Weekly rows are worked out from the daily prices: first open, highest high, lowest low, last close, summed volume; dated by the last trading day of the week.")
    if grain == "weekly" and any(r["open"] is None or r["high"] is None or r["low"] is None for r in rows):
        notes.append("open, high and low are null for part of the weekly history: only the closing price and volume are stored for those weeks.")
    if p.get("provisionalLastBar"):
        notes.append("The last row may be provisional (the day's trading is not final).")
    if p.get("complete") is False:
        notes.append(f"Stored history starts {p.get('startsAt') or 'later'} and does not cover the whole span asked for.")
    return Out({"symbol": sym, "currency": "INR", "interval": interval, "from": rows[0]["date"] if rows else None, "to": rows[-1]["date"] if rows else None,
                "count": len(rows), "prices": rows}, as_of=ts[-1], routes=[f"/api/stocks/{sym}/price-{rng}"], notes=notes)


PRISM_NEEDS_PLAN = "The FinLit score of a company is FinLit Prism, FinLit's only company score. It needs a FinLit plan with FinLit Prism on the website."


async def get_finlit_score(gw: Gateway, a: Dict[str, Any]) -> Out:
    """FinLit Prism for one company where the caller's plan has it (task #283 PR C: FinLit Prism is FinLit's only company score; the FinLit IQ is
    retired). Anonymous (this server) gets it for the free showcase company only; any other company says it needs a plan with FinLit Prism."""
    sym = clean_symbol(a["symbol"])
    route = "/api/prism/reports/latest"
    try:
        p = await gw.json(route, {"symbol": sym, "view": "summary"}, subject=f"FinLit Prism for {sym}")
    except ToolError as e:
        msg = str(e)
        if "plan" in msg.lower() or "sign in" in msg.lower() or "not available through this free server" in msg:
            return Out({"symbol": sym, "locked": True, "score": None, "message": PRISM_NEEDS_PLAN}, routes=[route])
        if "not found" in msg:
            return Out({"symbol": sym, "locked": False, "score": None, "message": "FinLit Prism has not rated this company yet."}, routes=[route])
        raise
    s = (p or {}).get("summary") or {}
    rated = s.get("status") != "NOT RATED" and s.get("final") is not None
    return Out({"symbol": sym, "locked": False, "score": {"name": "FinLit Prism", "final": s.get("final") if rated else None, "scale": "0 to 100", "label": s.get("label"),
                                                           "status": s.get("status"), "parts": s.get("parts") if rated else None}},
               as_of=s.get("generatedAt"), routes=[route],
               notes=["FinLit Prism describes a company's financial health from its filings and prices. It is worked out mechanically and is not a recommendation."])


def _results_params(a: Dict[str, Any], limit: int) -> Dict[str, Any]:
    p: Dict[str, Any] = {"limit": limit}
    for k, dst in (("quarter", "quarter"), ("date", "date"), ("sector", "sector"), ("status", "status")):
        if a.get(k):
            p[dst] = a[k]
    return p


def _results_out(b: Dict[str, Any], path: str, extra_notes: Optional[List[str]] = None) -> Out:
    notes = list(extra_notes or [])
    if b.get("locked"):
        notes.append("Growth and margin figures for these results are a paid-plan feature on the website, so rows here carry dates, names and status only; figures are null because they are withheld, not because they are zero.")
    if not b.get("quarter"):
        notes.append("No quarter with declarations is loaded yet.")
    rows = [{k: r.get(k) for k in ("symbol", "name", "sector", "cap", "date", "status", "periodEnd", "hasNumbers", "revenue", "netProfit", "revenueYoY", "profitYoY") if k in r} for r in b.get("rows", [])]
    return Out({"quarter": (b.get("quarter") or {}).get("key") if isinstance(b.get("quarter"), dict) else b.get("quarter"),
                "quarterLabel": (b.get("quarter") or {}).get("label") if isinstance(b.get("quarter"), dict) else None,
                "total": b.get("total"), "returned": len(rows), "summary": {k: (b.get("summary") or {}).get(k) for k in ("companies", "declared", "due", "awaiting")},
                "dateMeaning": b.get("dateMeaning"), "rows": rows}, as_of=b.get("updatedAt") or b.get("today"), routes=[path], notes=notes)


async def get_quarter_results(gw: Gateway, a: Dict[str, Any]) -> Out:
    if a.get("date") and a.get("quarter"):
        raise ToolError("Give either date or quarter, not both.")
    b = await gw.json("/api/results/quarter", _results_params(a, a["limit"]), subject="Quarter results")
    return _results_out(b, "/api/results/quarter")


async def get_results_calendar(gw: Gateway, a: Dict[str, Any]) -> Out:
    today = _today_ist()
    last = (today + timedelta(days=a["days"])).isoformat()
    b = await gw.json("/api/results/quarter", {"status": "due", "sort": "date", "dir": "asc", "limit": 100}, subject="The results calendar")
    b = dict(b, rows=[r for r in b.get("rows", []) if today.isoformat() <= str(r.get("date")) <= last])
    return _results_out(b, "/api/results/quarter", [f"Companies with a result date from {today.isoformat()} to {last}, soonest first (at most 100). A date taken from the board-meeting calendar can move until the company files."])


def nse_names(raw: List[str], what: str) -> List[Dict[str, Any]]:
    """Task #895: names of NSE's levels (an industry, or a sector, macro sector or basic industry) as FinLit's classification spells them; a name that is
    none of them is refused with the nearest names, never guessed."""
    from .. import taxonomy
    out = []
    for name in raw:
        hit = taxonomy.resolve(name)
        if not hit:
            near = taxonomy.close_names(name)
            raise ToolError(f"'{str(name)[:60]}' is not one of NSE's industries, sectors, macro sectors or basic industries as FinLit classifies companies, so "
                            f"{what} was not run." + (f" Nearest names: {'; '.join(near)}." if near else ""))
        out.append(hit)
    return out


def _level_words(hit: Dict[str, Any]) -> str:
    from ..taxonomy import LABELS
    return " and ".join("an NSE " + LABELS[lv].lower() for lv in hit["levels"])


def _paid_refusal(paid: List[str], e: ToolError) -> ToolError:
    """Task #895: a screen naming a screener field the plan does not have is refused whole, in plain words: the fields, their tier and the plans that
    have them. Never a list screened on the other filters with the paid ones dropped."""
    from ..auth.entitlements import part_of
    from ..screener.catalog import BY_KEY, RANK
    tier = max((BY_KEY[k].tier for k in paid), key=lambda t: RANK[t])
    names = "; ".join(f"{k} ({BY_KEY[k].label})" for k in paid)
    one = len(paid) == 1
    text = str(e)
    tail = next((t for t in (" It is not included in this member's plan.", " It is not available through this free server.") if t in text), "")
    return ToolError(f"Refused, so nothing was screened: {names} {'is a screener field' if one else 'are screener fields'} of the {tier.title()} tier, "
                     f"part of {part_of(tier)}.{tail} Ask again without {'it' if one else 'them'} to screen on the other filters.")


async def screen_stocks(gw: Gateway, a: Dict[str, Any]) -> Out:
    from ..screener.catalog import BY_KEY
    filters = {k: {kk: vv for kk, vv in v.items() if kk in ("min", "max") and vv is not None} for k, v in (a.get("filters") or {}).items()}
    filters = {k: v for k, v in filters.items() if v}
    cats: Dict[str, Any] = {}
    for k in ("sector", "cap", "index"):
        if a.get(k):
            cats[k] = [a[k]] if isinstance(a[k], str) else a[k]
    notes = ["Values are in the units named in the filter list. The quarterly figures (q_*, ttm_*) are Silver-tier screener fields, part of every paid plan; "
             "a screen that names one on a plan without it is refused whole, never run without it."]
    hits = nse_names(a.get("industry") or [], "the screen")
    if hits:      # task #895: NSE's levels as FinLit's classification table (company_classification) places each company
        cats["nse"] = [h["name"] for h in hits]
        notes.append("Industry: " + "; ".join(f"{h['name']} ({_level_words(h)})" for h in hits) + ", as FinLit's classification table places each company "
                     "(NSE's industry classification); a company not yet placed there is not in the list.")
    sort_key = a["sort_by"]
    body = {"filters": filters, "cats": cats, "q": a.get("query", ""), "sort": {"key": sort_key, "dir": a["order"]},
            "columns": list(dict.fromkeys(["market_cap", "price", *filters, *([sort_key] if sort_key not in ("name", "symbol") else [])])),
            "limit": a["limit"]}
    try:
        r = await gw.json("/api/screener/query", method="POST", body=body, subject="The screener")
    except ToolError as e:
        paid = [k for k in dict.fromkeys([*filters, sort_key]) if k in BY_KEY and BY_KEY[k].tier != "basic"]
        if paid and "part of" in str(e):
            raise _paid_refusal(paid, e) from None
        raise
    if r.get("capped"):
        notes.append(f"The free screener shows at most {r.get('limit')} rows; {r.get('total')} companies matched.")
    quarterly = any(BY_KEY[c].group == "quarterly" for c in (r.get("columns") or []) if c in BY_KEY)
    if quarterly:
        notes.append("quarterEnd is the quarter each company's quarterly figures are for (from its quarterly results); companies can be on different quarters.")
    rows = [{"symbol": x.get("symbol"), "name": x.get("name"), "sector": x.get("sector"), "size": x.get("cap"), "values": x.get("v"),
             **({"quarterEnd": x.get("qEnd")} if quarterly else {})} for x in r.get("rows", [])]
    return Out({"matched": r.get("total"), "returned": len(rows), "columns": r.get("columns"), **({"industry": cats["nse"]} if hits else {}), "rows": rows},
               as_of=_today_ist().isoformat(), routes=["/api/screener/query"], notes=notes)


async def get_market_overview(gw: Gateway, a: Dict[str, Any]) -> Out:
    notes: List[str] = []
    headline = sectors = macro = None
    ix_asof = None
    pick = ("code", "name", "close", "changePct", "points", "pe", "pb", "divYield")
    try:
        ix = await gw.json("/api/indices", subject="Index levels")
        items = ix.get("items", [])
        keys = ix.get("key") or []
        headline = [{k: i.get(k) for k in pick} for i in items if i.get("code") in keys]
        sectors = [{k: i.get(k) for k in pick} for i in items if i.get("group") == "Sector" and i.get("code") not in keys]
        ix_asof = ix.get("asOf") or max([i["date"] for i in items if i.get("date")], default=None)
        notes.append(f"{len(items)} indices exist; the headline indices and the sector indices are returned. pe, pb and divYield are null where the index provider gives none.")
        if not ix.get("live"):
            notes.append("Index levels are the last close, not live prices.")
    except ToolError as e:
        notes.append(f"Index levels unavailable: {e}")
    try:
        m = await gw.json("/api/macro", subject="Economy figures")
        macro = [{k: c.get(k) for k in ("key", "label", "value", "unit", "period", "date", "prev", "prevPeriod", "change", "changeUnit", "yearAgo", "source")} for c in m.get("cards", [])]
    except ToolError as e:
        notes.append(f"India economy figures unavailable: {e}")
    if headline is None and macro is None:
        raise ToolError("Market data is not available right now.")
    return Out({"indices": headline, "sectorIndices": sectors, "economy": macro},
               as_of={"indices": ix_asof, "economy": max([c["date"] for c in (macro or []) if c.get("date")], default=None)},
               source="FinLit Ventures: index data from the data provider; economy figures from MoSPI, RBI and other official publishers (named on each item)",
               routes=["/api/indices", "/api/macro"], notes=notes)


async def get_fii_dii_flows(gw: Gateway, a: Dict[str, Any]) -> Out:
    """Task #564: every figure says where it comes from and every total what it sums. The page's own month and period totals are passed as they are,
    each with its basis (sessions, dates, sources), so a total is quoted, never added up from the daily list by the model."""
    f = await gw.json("/api/flows", subject="Institutional flows")
    days = _tail(f.get("days") or [], a["days"])
    months = f.get("monthly") or []
    want = a.get("month")
    notes = ["Rs crore, cash market (trades on the exchanges only; IPO and QIP allotments are not in these figures).",
             "Each day's figure is NSE's provisional FII/DII report for that trade day where FinLit could read it ('src': 'nse'), otherwise NSDL's figure for "
             "the same trades ('src': 'nsdl', 'rep' = the day NSDL reported it, the working day after the trades). Both are provisional and revised.",
             "Quote totals from 'monthly', 'periods' and 'last30' exactly as given, with their 'basis' (what is summed, the sessions and dates, the sources). "
             "Never add up the daily figures yourself. A total that is null has a session without a figure; say so and give the reason, never a part-sum.",
             "These totals can differ from NSDL's own monthly FPI figure (dated by reporting day, and it can include IPO and QIP allotments) and from NSE's "
             "published month on the sessions not taken from NSE ('reconcile' lists them); name the source when comparing with a figure in the news."]
    if want:
        months = [m for m in months if m.get("m") == want]
        if not months:
            notes.append(f"No session of {want} is held: FinLit's flows start on {(f.get('coverage') or {}).get('from') or 'a later date'}.")
        else:
            days = [d for d in f.get("days") or [] if d.get("d", "").startswith(want)]
    else:
        months = months[-13:]
    if not days:
        notes.append("No daily flow figures are loaded right now.")
    keep = ("m", "fii", "dii", "days", "from", "to", "basis")
    rec = [r for r in f.get("reconcile") or [] if not want or r.get("m") == want][:3]
    return Out({"unit": "Rs crore", "latest": f.get("latest"), "last30": f.get("last30"),
                "monthly": [{k: m.get(k) for k in keep} for m in months],
                "periods": [{k: p.get(k) for k in ("label", "from", "to", "days", "fii", "diiNet", "basis")} for p in f.get("periods") or []],
                "days": days, "method": f.get("method"),
                "bases": {k: v.get("basis") for k, v in (f.get("bases") or {}).items()},
                "reconcile": [{k: r.get(k) for k in ("m", "sessions", "matchesNse", "note")} for r in rec],
                "pending": {k: (f.get("coverage") or {}).get(k) for k in ("awaited", "awaitedReason", "gaps")},
                "sources": [{k: s.get(k) for k in ("label", "status", "lastDate")} for s in f.get("sources", [])]},
               as_of=(f.get("latest") or {}).get("d") or f.get("updatedAt"),
               source="FinLit FII & DII flows page: NSE's provisional FII/DII report (by trade date), and NSDL's daily FPI and DII reports where NSE's is missing",
               routes=["/api/flows"], notes=notes)


IPO_SOURCE = "FinLit Ventures IPO list (entered by FinLit from issue documents)"
IPO_RECORD_SOURCE = ("FinLit's record of every IPO: issue details from InvestorGain's IPO pages; listing-day and latest prices from NSE's and BSE's daily price "
                     "files, else FinLit's nightly quote; each company's NSE sector and industry from FinLit's classification table")
PRICE_FROM = {"NSE": "NSE's daily price file", "BSE": "BSE's daily price file", "exchange": "the exchange's daily price file", "quote": "FinLit's nightly quote",
              "daily": "FinLit's daily prices", "InvestorGain": "InvestorGain's IPO page"}
IPO_PAGE_MAX = 25         # a full page of listed issues with their change since listing stays under FinLit AI's result size for this tool (ask/tools.py)
IPO_NOT_PLACED_MAX = 10     # the issues with no NSE classification, listed by name on the first page (the count is always the full count)


def _listing_window(a: Dict[str, Any]) -> Optional[tuple]:
    """(from, to) listing dates asked, as ISO text; None when no listing date was asked."""
    lo, hi = a.get("listed_from"), a.get("listed_to")
    if a.get("listed_year"):
        y = int(a["listed_year"])
        lo, hi = max(lo or "", f"{y}-01-01"), min(hi or "9999", f"{y}-12-31")
    if not lo and not hi:
        return None
    for v in (lo, hi):
        if v:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise ToolError(f"'{v}' is not a date: use YYYY-MM-DD.")
    if lo and hi and lo > hi:
        raise ToolError(f"The listing window is empty: {lo} is after {hi}.")
    return lo or None, hi or None


def since_listing(i: Dict[str, Any]) -> Dict[str, Any]:
    """Task #895: a listed issue's change to the latest close, from the listing price (the base used) and from the issue price, each figure with its date
    and source; a base that is not stored is said to be missing, never filled in. Arithmetic on FinLit's stored figures only (finlit/ipoapi.py row)."""
    last, lp, issue = i.get("lastClose"), i.get("listingPrice"), i.get("issuePrice")
    out: Dict[str, Any] = {
        "latestClose": {"price": last, "date": i.get("lastDay"), "source": PRICE_FROM.get(i.get("lastSrc") or "", i.get("lastSrc"))} if last is not None else None,
        "listingPrice": {"price": lp, "date": i.get("listingDate"), "source": PRICE_FROM.get(i.get("listingSrc") or "", i.get("listingSrc"))} if lp is not None else None,
        "issuePrice": {"price": issue, "date": i.get("closeDate"), "source": "offer document (InvestorGain)"} if issue is not None else None,
        "changeFromListingPct": i.get("sinceListingPct"), "changeFromIssuePct": i.get("sinceIpoPct"),
        "base": "listing price" if i.get("sinceListingPct") is not None else "issue price" if i.get("sinceIpoPct") is not None else None,
    }
    why = []
    if last is None:
        why.append("no latest close is stored for this share (neither exchange's daily price file nor FinLit's quote has it yet)")
    if lp is None:
        why.append("the listing price is not stored")
    if issue is None:
        why.append("the issue price is not stored")
    if i.get("sinceAdjustedBy"):
        out["adjusted"] = (f"The issue and listing prices are multiplied by {i['sinceAdjustedBy']} to match the latest close after the splits and bonuses "
                           "since listing.")
    if why:
        out["blank"] = "; ".join(why) + "."
    return out


async def _classes(gw: Gateway, syms: List[str]) -> Dict[str, Dict[str, Any]]:
    """NSE's four levels of many companies from FinLit's classification table (/api/taxonomy/companies, 200 a call); a company not placed is left out."""
    out: Dict[str, Dict[str, Any]] = {}
    syms = [s for s in dict.fromkeys(x.upper() for x in syms if x) if SYMBOL_RE.fullmatch(s)]
    for n in range(0, len(syms), 200):
        b = await gw.json("/api/taxonomy/companies", {"symbols": ",".join(syms[n:n + 200])}, subject="FinLit's classification")
        out.update((b or {}).get("companies") or {})
    return out


def _cls_of(i: Dict[str, Any], cls: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for s in (i.get("nse"), i.get("bse"), i.get("symbol")):
        if s and str(s).upper() in cls:
            return cls[str(s).upper()]
    return None


def _not_placed_why(i: Dict[str, Any], c: Optional[Dict[str, Any]]) -> str:
    if not (i.get("nse") or i.get("bse") or i.get("symbol")):
        return "no NSE symbol or BSE code is stored for this issue, so it cannot be looked up in FinLit's classification"
    if not c:
        return "the company is not in FinLit's classification table yet (it is placed when FinLit builds its company report)"
    from ..taxonomy import LABELS, LEVELS
    known = [(lv, c[lv]) for lv in LEVELS if c.get(lv)]
    why = (f"FinLit's classification places it only as far as {known[-1][1]} ({LABELS[known[-1][0]].lower()})" if known
           else "FinLit's classification holds no name for this company at any level")
    return why + (f": {c['note']}" if c.get("note") else "")


async def get_ipo_calendar(gw: Gateway, a: Dict[str, Any]) -> Out:
    """Task #895: every issue that matches, paged (with the total), by status, NSE sector or industry (FinLit's classification) and listing date; a listed
    issue carries its change since listing. With only a status asked for an issue not listed yet, the calendar (/api/ipos) answers as before."""
    window = _listing_window(a)
    hit = nse_names([a["sector"]], "the IPO search")[0] if a.get("sector") else None
    status = a["status"]
    page, size = a["page"], a["page_size"]
    record = window is not None or hit is not None or status in ("listed", "not_listed", "withdrawn")
    notes = ["Status is worked out from the issue's open, close and listing dates in India time."]
    routes: List[str] = []
    hist: Optional[Dict[str, Any]] = None
    if record:
        hist = await gw.json("/api/ipos/history", subject="FinLit's IPO record")
        rows = list(hist.get("items") or [])
        routes.append("/api/ipos/history")
        source, as_of = IPO_RECORD_SOURCE, hist.get("asOf") or _today_ist().isoformat()
    else:
        b = await gw.json("/api/ipos", subject="The IPO list")
        rows = list(b.get("ipos", []))
        routes.append("/api/ipos")
        source, as_of = IPO_SOURCE, _today_ist().isoformat()
    if status != "all":
        rows = [i for i in rows if i.get("status") == status]
    if window:
        lo, hi = window
        rows = [i for i in rows if i.get("listingDate") and (not lo or i["listingDate"] >= lo) and (not hi or i["listingDate"] <= hi)]
        notes.append(f"Listing date from {lo or 'the first record'} to {hi or 'today'}; an issue not listed yet is in it only by its expected listing date.")
    not_placed: List[Dict[str, Any]] = []
    if hit:
        cls = await _classes(gw, [s for i in rows for s in (i.get("nse"), i.get("bse"), i.get("symbol")) if s])
        routes.append("/api/taxonomy/companies")
        from ..taxonomy import in_class, undecided
        keep = []
        for i in rows:
            c = _cls_of(i, cls)
            if in_class(c, hit["key"]):
                keep.append({**i, "_cls": c})
            elif undecided(c, hit):
                not_placed.append({"name": i.get("name"), "symbol": i.get("symbol"), "board": i.get("board"), "listingDate": i.get("listingDate"),
                                   "issueDocumentSector": i.get("sector"), "why": _not_placed_why(i, c)})
        rows = keep
        notes.append(f"Sector: {hit['name']} ({_level_words(hit)}), as FinLit's classification table places each company (NSE's industry classification), "
                     "not the issue document's own sector words.")
    if record:      # newest listing first; an issue with no listing date after those with one
        rows.sort(key=lambda i: (i.get("listingDate") or "", i.get("openDate") or ""), reverse=True)
    total = len(rows)
    pages = max(1, -(-total // size))
    chunk = rows[(page - 1) * size: page * size]
    by_id: Dict[Any, Dict[str, Any]] = {}
    if not record and any(i.get("status") == "listed" for i in chunk):     # the calendar's listed issues, with their change since listing from the record
        try:
            hist = await gw.json("/api/ipos/history", subject="FinLit's IPO record")
            by_id = {h.get("id"): h for h in hist.get("items") or []}
            routes.append("/api/ipos/history")
        except ToolError as e:
            notes.append(f"The change since listing could not be read: {e}")
    out_rows = []
    for i in chunk:
        if record:
            c = i.pop("_cls", None)
            listed_now = i.get("status") == "listed"     # a listed issue: its prices are in sinceListing, so the row stays small enough for a full page
            keys = ("id", "name", "symbol", "board", "status", "listingDate", "issueSizeCr", "subscription") if listed_now else \
                ("id", "name", "symbol", "board", "status", "openDate", "closeDate", "listingDate", "priceLow", "priceHigh", "issuePrice", "issueSizeCr", "subscription")
            r = {k: i.get(k) for k in keys}
            r["issueDocumentSector"] = i.get("sector")
            if hit:
                r["nseClassification"] = {k: (c or {}).get(k) for k in ("sector", "industry")}
            if listed_now:
                r["sinceListing"] = since_listing(i)
            out_rows.append(r)
        else:
            h = by_id.get(i.get("recordId")) if i.get("status") == "listed" else None
            if i.get("status") == "listed":
                i = {**i, "sinceListing": since_listing(h) if h else {"blank": "This issue is not matched to FinLit's IPO record, so no change since listing is "
                                                                                 "worked out."}}
            out_rows.append(i)
    data: Dict[str, Any] = {"status": status, "total": total, "page": page, "pageSize": size, "pages": pages, "returned": len(out_rows),
                            "nextPage": page + 1 if page < pages else None}
    if window:
        data["listedFrom"], data["listedTo"] = window
    if hit:
        data["sector"] = hit["name"]
    listed = [i for i in rows if i.get("status") == "listed"] if record else []
    if listed:
        up = sum(1 for i in listed if (i.get("sinceListingPct") or 0) > 0)
        down = sum(1 for i in listed if i.get("sinceListingPct") is not None and i["sinceListingPct"] < 0)
        data["listedSummary"] = {"listed": len(listed), "aboveListingPrice": up, "belowListingPrice": down,
                                 "flat": sum(1 for i in listed if i.get("sinceListingPct") == 0),
                                 "noChangeWorkedOut": sum(1 for i in listed if i.get("sinceListingPct") is None),
                                 "what": "Across every match, not only this page: the latest close against the listing price."}
    if hit and not_placed:
        shown = not_placed[:IPO_NOT_PLACED_MAX] if page == 1 else []
        data["notClassified"] = {"count": len(not_placed), "shown": len(shown), "issues": shown,
                                 "what": f"Issues that match every other filter but cannot be placed in {hit['name']} or outside it from FinLit's classification; "
                                         "each says why (listed by name on page 1). issueDocumentSector is the issue document's own words, not NSE's classification."}
    data["ipos"] = out_rows
    if total == 0:
        notes.append("No issue matches these filters in FinLit's data.")
    elif page > pages:
        notes.append(f"There are only {pages} page(s) for these filters.")
    elif page < pages:
        notes.append(f"{total} issues match; this is page {page} of {pages} ({size} a page). Ask for page {page + 1} for the next; quote the total, not the rows shown.")
    if any(r.get("sinceListing") for r in out_rows):
        notes.append("sinceListing: the latest close against the listing price (the open on the listing day; the base used, when stored) and against the issue "
                     "price (fixed in the offer document, dated the day bidding closed, as InvestorGain's IPO page records it), each with its date and source; "
                     "a missing base is named in 'blank'. Past prices only: it describes, it is not a recommendation.")
    return Out(data, as_of=as_of, source=source, routes=list(dict.fromkeys(routes)), notes=notes)


async def get_bulk_block_deals(gw: Gateway, a: Dict[str, Any]) -> Out:
    """NSE's bulk, block and short-selling deals (finlit/dealsapi.py): one share's deals, or the market's largest over a period."""
    sym = (a.get("symbol") or "").strip().upper()
    keep = ("day", "kind", "symbol", "name", "client", "side", "qty", "price", "valueCr", "pctEquity", "alsoBlock", "alsoBulk", "closeNow", "sinceDealPct")
    if sym:
        b = await gw.json(f"/api/deals/stock/{sym}", subject=f"The deals in {sym}")
        rows = [{k: r.get(k) for k in keep} for r in (b.get("rows") or [])][: a["limit"]]
        body = {"symbol": sym, "trades": b.get("trades"), "buyCr": b.get("buyCr"), "sellCr": b.get("sellCr"), "netCr": b.get("netCr"), "returned": len(rows), "deals": rows}
    else:
        b = await gw.json("/api/deals", {"days": a["days"], "kind": a["kind"], "sort": "value", "size": a["limit"]}, subject="Bulk and block deals")
        rows = [{k: r.get(k) for k in keep} for r in (b.get("rows") or [])]
        body = {"period": b.get("period"), "totals": b.get("totals"), "returned": len(rows), "deals": rows}
    cov = b.get("coverage") or {}
    notes = ["A block deal that NSE also lists as a bulk deal is counted once (alsoBlock marks the bulk copy). Values are in rupees crore.",
             f"Deals held from {cov.get('first_day')} to {cov.get('last_day')}." if cov.get("first_day") else "No deals are held yet.",
             "These describe what was traded and by whom; they are not a signal or a recommendation."]
    return Out(body, as_of=cov.get("last_day"), source="NSE bulk and block deal files and short-selling reports, as shown on FinLit",
               routes=[f"/api/deals/stock/{sym}" if sym else "/api/deals"], notes=notes)


async def search_funds(gw: Gateway, a: Dict[str, Any]) -> Out:
    q = a["query"].strip()
    if not q:
        raise ToolError("query is empty: give part of a fund name.")
    b = await gw.json("/api/mf", {"q": q, "size": a["limit"]}, subject="Mutual funds")
    items = [{k: i.get(k) for k in ("code", "name", "amc", "category", "plan", "optionClass", "nav", "navDate", "r1y", "r3y", "r5y", "aum", "ter")} for i in (b.get("items") or [])[: a["limit"]]]
    return Out({"query": q, "total": b.get("total"), "returned": len(items), "funds": items}, as_of=b.get("dataDate"), source=b.get("source") or "AMFI",
               routes=["/api/mf"], notes=["Returns are the fund's own past performance as computed by FinLit from AMFI NAVs; null means not available.", b.get("disclaimer") or ""])


async def get_fund_details(gw: Gateway, a: Dict[str, Any]) -> Out:
    code = a["code"]
    b = await gw.json(f"/api/mf/{code}", subject=f"The fund {code}")
    hit: List[str] = []
    b = _slim_lists(b, 60, hit)
    asof = (b.get("dataDate") or b.get("navDate") or (b.get("fund") or {}).get("navDate")) if isinstance(b, dict) else None
    return Out(b, as_of=asof, source="AMFI (Association of Mutual Funds in India), official NAV files, as shown on FinLit",
               routes=[f"/api/mf/{code}"], notes=[f"Long series are cut: {', '.join(hit)}."] if hit else [])


async def list_etfs(gw: Gateway, a: Dict[str, Any]) -> Out:
    params: Dict[str, Any] = {"limit": a["limit"]}
    if a.get("query"):
        params["q"] = a["query"]
    b = await gw.json("/api/etf", params, subject="ETFs")
    items = [{k: i.get(k) for k in ("symbol", "name", "fundHouse", "categoryLabel", "assetClass", "price", "changePct", "priceDate", "nav", "navDate", "premium", "ret1y", "cagr3y", "high52", "low52")} for i in b.get("items", [])]
    return Out({"total": b.get("total"), "returned": len(items), "etfs": items}, as_of=b.get("asOf"), source="Exchange prices and fund-house data, as shown on the FinLit ETF page",
               routes=["/api/etf"], notes=["null means the figure is not available."])


async def get_etf(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    b = await gw.json(f"/api/etf/{sym}", subject=f"The ETF {sym}")
    hit: List[str] = []
    b = _slim_lists(b, 60, hit)
    asof = None
    if isinstance(b, dict):
        asof = b.get("asOf") or b.get("priceDate") or (b.get("etf") or {}).get("priceDate")
    return Out(b, as_of=asof, source="Exchange prices and fund-house data, as shown on the FinLit ETF page", routes=[f"/api/etf/{sym}"],
               notes=[f"Long series are cut: {', '.join(hit)}."] if hit else [])


async def get_data_freshness(gw: Gateway, a: Dict[str, Any]) -> Out:
    parts: Dict[str, Any] = {}
    routes: List[str] = []
    if a.get("symbol"):
        sym = clean_symbol(a["symbol"])
        try:
            s = await _section(gw, sym)
            dq = s.get("dataQuality") or {}
            parts["company"] = {"symbol": sym, "reportBuilt": (s.get("meta") or {}).get("generatedAt"), "priceAsOf": (s.get("quote") or {}).get("asOf") or dq.get("priceAsOf"),
                                "fundamentalsAsOf": dq.get("fundamentalsAsOf")}
        except ToolError as e:
            parts["company"] = {"symbol": sym, "error": str(e)}
        routes.append(f"/api/stocks/{sym}")
    checks = (("indices", "/api/indices", lambda b: max([i["date"] for i in b.get("items", []) if i.get("date")], default=None)),
              ("fiiDiiFlows", "/api/flows", lambda b: (b.get("latest") or {}).get("d")),
              ("mutualFunds", "/api/mf?size=1", lambda b: b.get("dataDate")),
              ("etfs", "/api/etf?limit=1", lambda b: b.get("asOf")),
              ("economy", "/api/macro", lambda b: max([c["date"] for c in b.get("cards", []) if c.get("date")], default=None)))
    for key, path, pick in checks:
        base, _, qs = path.partition("?")
        try:
            b = await gw.json(base, dict(x.split("=") for x in qs.split("&")) if qs else None, subject=key)
            parts[key] = {"latestDataDate": pick(b)}
        except ToolError as e:
            parts[key] = {"latestDataDate": None, "error": str(e)}
        routes.append(base)
    return Out({"today": _today_ist().isoformat(), "datasets": parts}, as_of=_today_ist().isoformat(), routes=routes,
               notes=["Dates are the newest data point each dataset holds. Prices can lag the market; filings arrive after companies publish them."])


# ------------------------------------------------------------------------------------------------------------- registry
def _basic_filter_keys() -> List[str]:
    from ..screener.catalog import CATALOG, HIDDEN
    return [m.key for m in CATALOG if m.tier == "basic" and m.key not in HIDDEN]


def _quarter_filter_keys() -> List[str]:
    """Task #895: the latest quarter's figures the screener holds (its "Quarterly results" group, Silver tier): offered to every caller, so the tool list is
    one list; the screener route refuses them on a plan without them, and the tool says so in plain words."""
    from ..screener.catalog import CATALOG, HIDDEN
    return [m.key for m in CATALOG if m.group == "quarterly" and m.key not in HIDDEN]


def build_tools() -> List[Tool]:
    keys = _basic_filter_keys()
    qkeys = [k for k in _quarter_filter_keys() if k not in keys]
    lim = lambda default, hi, text="How many to return": {"type": "integer", "minimum": 1, "maximum": hi, "default": default, "description": text}  # noqa: E731
    sym = {"symbol": _sym_prop()}
    return [
        Tool("search_stocks", "Search companies", "Find listed Indian companies by name or symbol. Returns symbol, name and BSE code.",
             {"query": {"type": "string", "maxLength": 60, "description": "Part of a company name, or an NSE/BSE symbol"}, "limit": lim(10, 25)}, search_stocks, ["query"]),
        Tool("get_stock_quote", "Stock quote", "Latest price, day change, day range, 52-week range, volume and market cap of one company, with the time of the price.", sym, get_stock_quote, ["symbol"]),
        Tool("get_batch_quotes", "Quotes for several stocks", f"Latest prices for up to {MAX_BATCH} companies in one call. A company without data comes back with an error text and no price.",
             {"symbols": {"type": "array", "items": _sym_prop(), "minItems": 1, "maxItems": MAX_BATCH, "description": f"Up to {MAX_BATCH} NSE symbols"}}, get_batch_quotes, ["symbols"]),
        Tool("get_company_profile", "Company profile", "Name, sector, industry, website, employees, market capitalisation and business description of one company.", sym, get_company_profile, ["symbol"]),
        Tool("get_financials", "Financial statements", "Profit and loss, balance sheet and cash flow rows for one company, annual or quarterly, in crore rupees. The quarterly view is the profit and loss of the latest "
             "quarters: revenue, expenses, operating profit, net profit and EPS for each quarter, with the quarter-end date (balance sheet and cash flow are annual only).",
             {**sym, "period": {"type": "string", "enum": ["quarterly", "annual"], "default": "annual", "description": "quarterly or annual"},
              "limit": lim(8, 20, "How many of the latest periods to return")}, get_financials, ["symbol"]),
        Tool("get_ratios", "Financial ratios", "Margins, returns (ROE, ROCE) and the other ratios the FinLit website shows to a visitor, with the period each one is for, plus a short history.", sym, get_ratios, ["symbol"]),
        Tool("get_shareholding", "Shareholding pattern", "Share of promoters, foreign institutions, domestic institutions, government and the public over recent quarters.", sym, get_shareholding, ["symbol"]),
        Tool("get_price_history", "Price history", "Daily or weekly open, high, low, close and volume. Beyond about one year only weekly candles are stored.",
             {**sym, "days": {"type": "integer", "minimum": 5, "maximum": 1825, "default": 90, "description": "How many calendar days back, up to 1825"},
              "interval": {"type": "string", "enum": ["daily", "weekly"], "default": "daily", "description": "daily or weekly"}}, get_price_history, ["symbol"]),
        Tool("get_finlit_score", "FinLit Prism score", "FinLit Prism, FinLit's only company score (0 to 100, with its label and four parts), where the caller's plan has it. Otherwise it says the score needs a plan with FinLit Prism.", sym, get_finlit_score, ["symbol"]),
        Tool("get_quarter_results", "Quarter results", "Which companies announced results for a quarter or on a date, with each announcement's status: a list of announcements, without the "
             "companies' figures. Growth figures are withheld, as on the free website.",
             {"quarter": {"type": "string", "pattern": r"^\d{4}-(03|06|09|12)$", "maxLength": 7, "description": "Quarter-end month, for example 2026-09"},
              "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "maxLength": 10, "description": "Announcement date, YYYY-MM-DD"},
              "sector": {"type": "string", "maxLength": 80, "description": "Sector name, for example Banks"},
              "limit": lim(25, 100)}, get_quarter_results),
        Tool("get_results_calendar", "Results calendar", "Companies due to announce quarterly results in the next few days, soonest first.",
             {"days": {"type": "integer", "minimum": 1, "maximum": 60, "default": 7, "description": "How many days ahead"}}, get_results_calendar),
        Tool("screen_stocks", "Stock screener", "Filter listed companies on the free FinLit screener metrics (market cap, price, P/E, ROE, ROCE, margins, growth, debt, returns), "
             "by NSE industry as FinLit's classification places each company, and on the latest quarter's results (sales and profit against the same quarter a "
             "year ago and the quarter before, quarterly margins, the last 12 months), which are part of every paid plan: this free server refuses those, saying "
             "why. Each filter is {min, max} in the metric's unit; a quarterly figure comes with the quarter it is for.",
             {"filters": {"type": "object", "propertyNames": {"enum": keys + qkeys}, "additionalProperties": {"type": "object", "properties": {"min": {"type": "number"}, "max": {"type": "number"}}, "additionalProperties": False},
                          "description": "Metric name to {min, max}. Metrics: " + ", ".join(keys) + ". Latest quarter (every paid plan): " + ", ".join(qkeys)},
              "industry": {"type": "array", "items": {"type": "string", "maxLength": 80}, "maxItems": 10,
                           "description": "NSE industries as FinLit's classification places each company, for example [\"Electrical Equipment\"]; a sector, macro sector "
                                          "or basic industry name also works (every company placed in it)"},
              "sector": {"type": "string", "maxLength": 80, "description": "Sector name"}, "cap": {"type": "string", "enum": ["Large", "Mid", "Small", "Micro"], "description": "Company size by full market value at the last close: Large above ₹75,000 Cr, Mid ₹25,000-75,000 Cr, Small ₹10,000-25,000 Cr, Micro below ₹10,000 Cr"},
              "query": {"type": "string", "maxLength": 60, "description": "Part of a name or symbol"},
              "sort_by": {"type": "string", "enum": ["market_cap", "price", "pe", "roe", "roce", "name", "symbol", *[k for k in keys + qkeys if k not in ("market_cap", "price", "pe", "roe", "roce")]], "default": "market_cap"},
              "order": {"type": "string", "enum": ["asc", "desc"], "default": "desc"}, "limit": lim(10, 25, "How many rows (the free screener shows at most 25)")}, screen_stocks),
        Tool("get_market_overview", "Market overview", "Index levels and day change (Nifty, Sensex, sector indices) with their P/E and P/B, and the India economy headline figures (inflation, GDP, and others) the website shows.", {}, get_market_overview),
        Tool("get_fii_dii_flows", "FII and DII flows", "Daily net buying and selling by foreign (FII) and domestic (DII) institutions in the cash market, in Rs crore, "
             "with ready month and period totals; each figure names its source (NSE provisional or NSDL) and each total what it sums.",
             {"days": {"type": "integer", "minimum": 1, "maximum": 90, "default": 10, "description": "How many recent sessions"},
              "month": {"type": "string", "pattern": r"^\d{4}-(0[1-9]|1[0-2])$", "maxLength": 7, "description": "One calendar month, for example 2026-11: its total and every session in it"}},
             get_fii_dii_flows),
        Tool("get_ipo_calendar", "IPO calendar", "Upcoming, open, closed and listed public issues with price band, dates and issue size, filtered by NSE sector or "
             "industry (as FinLit's classification places each company) and by listing year or dates. Every match is returned, a page at a time, with the total "
             "count. A listed issue carries its change since listing: the latest close against the listing price and against the issue price, each with its "
             "date and source.",
             {"status": {"type": "string", "enum": ["upcoming", "open", "closed", "listed", "not_listed", "withdrawn", "all"], "default": "all", "description": "Which issues"},
              "sector": {"type": "string", "maxLength": 80, "description": "An NSE sector, industry, macro sector or basic industry, for example Capital Goods"},
              "listed_year": {"type": "integer", "minimum": 1990, "maximum": 2100, "description": "Calendar year of listing, for example 2025"},
              "listed_from": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "maxLength": 10, "description": "Listed on or after, YYYY-MM-DD"},
              "listed_to": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "maxLength": 10, "description": "Listed on or before, YYYY-MM-DD"},
              "page": {"type": "integer", "minimum": 1, "maximum": 200, "default": 1, "description": "Which page of the matches"},
              "page_size": lim(20, IPO_PAGE_MAX, "Issues a page")}, get_ipo_calendar),
        Tool("get_bulk_block_deals", "Bulk and block deals", "NSE's bulk, block and short-selling deals: one share's deals (when a symbol is given), or the largest deals in the market over the last N days. Each trade counted once.",
             {"symbol": _sym_prop(" (optional)"), "days": {"type": "integer", "minimum": 1, "maximum": 365, "default": 7, "description": "Period for the market-wide list"},
              "kind": {"type": "string", "enum": ["all", "bulk", "block", "short"], "default": "all", "description": "Which deals"}, "limit": lim(20, 50)}, get_bulk_block_deals),
        Tool("search_funds", "Search mutual funds", "Find mutual fund schemes by name. Returns code, fund house, category, NAV and returns.",
             {"query": {"type": "string", "maxLength": 60, "description": "Part of a scheme name"}, "limit": lim(10, 25)}, search_funds, ["query"]),
        Tool("get_fund_details", "Mutual fund details", "One mutual fund scheme in full, by its AMFI scheme code: NAV, returns, fees, size, and the facts FinLit shows.",
             {"code": {"type": "integer", "minimum": 1, "maximum": 9999999, "description": "AMFI scheme code (a whole number)"}}, get_fund_details, ["code"]),
        Tool("list_etfs", "List ETFs", "Exchange-traded funds listed on NSE with price, NAV, premium and returns.",
             {"query": {"type": "string", "maxLength": 60, "description": "Part of an ETF name or symbol"}, "limit": lim(20, 50)}, list_etfs),
        Tool("get_etf", "ETF details", "One ETF in full: price, NAV, premium or discount, returns, risk figures and recent history.", sym, get_etf, ["symbol"]),
        Tool("get_data_freshness", "Data freshness", "The date of the newest data held for prices, flows, funds, ETFs and economy figures, and optionally for one company.",
             {"symbol": _sym_prop(" (optional)")}, get_data_freshness),
    ]


TOOLS: List[Tool] = build_tools()
BY_NAME: Dict[str, Tool] = {t.name: t for t in TOOLS}
