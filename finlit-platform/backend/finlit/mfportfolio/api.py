"""/api/me/mf-portfolio: a member's mutual fund holdings (Silver and Gold; Basic is refused as for Equity portfolio).

    GET     ""                 the holdings, valued with the latest NAV, with the summary, allocation and concentration note
    POST    ""                 add a holding (or a purchase to the same fund and folio)
    PUT     "/{id}"            replace a holding's folio and purchases
    DELETE  "/{id}"            remove a holding
    DELETE  ""                 remove every holding of the member (task #127: "Remove all"); their purchases go with them
    POST    "/import-preview"  rows read from a file -> each row matched / choose / not_found / ignored / invalid / duplicate, nothing stored
    POST    "/import-commit"   the rows the member confirmed (each with the scheme chosen) -> stored

Plan rules are applied here, never left to the page: the Health Score and its four parts are Gold (an admin sees everything). Below Gold every holding
still comes back with its value, gain and returns, but `score` is `{locked: true}` with null fields and the score tables are not even read.
The number of funds a plan may hold is entitlements.LIMITS[plan]["mf_holdings"]. Writes need a signed-in session from our own pages (Origin + CSRF) and
are rate limited per member. Every query filters on the member's id. Information only, not investment advice.
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .. import mf
from ..auth.entitlements import LIMITS, has, in_area, sees_all
from ..auth.routes import Ctx, fail, limit, secure_ctx
from ..mfscore.api import NOT_SCORED
from ..mfscreen.spec import NAV_IN_USE
from .. import mf_fill
from . import book, DISCLAIMER, SCORE_DISCLAIMER
from .calc import NO_RETURNS, allocation, concentration, num, summarize, value_holding
from .match import Index, match_row
from .parse import Clean, Rejected, clean_folio, clean_row, strict_lot

PF_QUERY = r"^(all|[a-z0-9]{1,16}(,[a-z0-9]{1,16}){0,9})$"   # task #248: one platform, or up to ten joined by commas

router = APIRouter(prefix="/api/me/mf-portfolio")
NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
MAX_IMPORT_ROWS = 2000
MAX_LOTS = 200
CELL_MAX = 300
# Task #183 (COMMON-RULES 9): a holding is stored with the scheme's ISIN (the exact plan and option); the AMFI code stays the key for NAVs and scores.
INSERT_HOLDING = "INSERT INTO mf_holdings (user_id, code, folio, isin) VALUES ($1, $2, $3, (SELECT NULLIF(isin, '') FROM mf_schemes WHERE code = $2)) RETURNING id"
SCHEME_COLS = mf.LIST_COLS + ", family, isin"


def reply(body: Dict[str, Any], status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers=NO_STORE)


async def member_ctx(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Ctx:
    if not in_area(ctx, "mf"):          # task #410: Mutual Fund + ETF, the combined plan, Gold and Platinum
        raise fail(403, "plan_required", "My mutual funds is part of the Mutual Fund + ETF, combined, Gold and Platinum plans.", plan="mfetf")
    return ctx


def is_gold(ctx: Ctx) -> bool:
    return sees_all(ctx) or has(ctx.plan, "gold")


def cap_for(ctx: Ctx) -> int:
    return LIMITS["gold" if sees_all(ctx) else ctx.plan if ctx.plan in LIMITS else "basic"]["mf_holdings"]


def uid_of(s: str) -> uuid.UUID:
    try:
        return uuid.UUID(s)
    except ValueError:
        raise fail(404, "not_found", "No such holding.")


# ------------------------------------------------------------------------------------------------------------------------ the scheme index

_index_cache: Dict[str, Any] = {"ver": None, "index": None}


async def scheme_index(request: Request) -> Index:
    """Every scheme, built once per data version (a refresh of the fund data changes the version)."""
    store = request.app.state.store
    ver = await mf._version(store.redis)
    if _index_cache["ver"] != ver or _index_cache["index"] is None:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT code, name, amc, plan, option_class, option_label, active, isin, isin_reinvest, category, nav_date FROM mf_schemes")
        _index_cache["index"], _index_cache["ver"] = Index(rows), ver
    return _index_cache["index"]


# ------------------------------------------------------------------------------------------------------------------------ reading

async def holdings_of(conn, user_id: str, pf: Optional[str] = None, raw: bool = False, sold: bool = False) -> List[Dict[str, Any]]:
    """The member's funds. Task #235: each holding's `lines` are every buy and sale as stored (platform, side); its `lots` are what is left of each buy,
    first in, first out within each platform (book.open_lots), so every figure follows the units still held. With `pf`, one platform: a fund held there,
    or (in the first platform) a fund only followed. A fund sold in full is left out unless `sold` (the list, for its Sold lines). `raw` keeps the stored
    lines as the lots (Clear portfolio's snapshot)."""
    rows = await conn.fetch(
        "SELECT h.id, h.code, h.folio, h.isin, h.first_bought, l.id AS lot_id, l.units, l.invested, l.bought_on, l.pf, l.side, l.pos FROM mf_holdings h LEFT JOIN mf_holding_lots l ON l.holding_id = h.id "
        "WHERE h.user_id = $1 ORDER BY h.created_at, h.id, l.pos, l.bought_on NULLS LAST, l.created_at, l.id", user_id)
    out: Dict[Any, Dict[str, Any]] = {}
    for r in rows:
        h = out.setdefault(r["id"], {"id": str(r["id"]), "code": r["code"], "folio": r["folio"], "isin": r["isin"],
                                         "first_bought": r["first_bought"], "lots": []})
        if r["lot_id"] is not None:        # a fund that is only followed (no units given) has no purchase lines
            h["lots"].append({"id": str(r["lot_id"]), "units": r["units"], "invested": r["invested"], "bought_on": r["bought_on"], "pf": r["pf"], "side": r["side"], "pos": r["pos"]})
    held = list(out.values())
    if raw:
        return held
    first = None
    if pf and pf != "all":
        accs = await book.platforms_of(conn, user_id)
        first = accs[0]["id"] if accs else book.DEFAULT_PF
    keep = []
    for h in held:
        h["lines"] = h["lots"]
        h["lots"] = book.open_lots(h["lines"], None if not pf or pf == "all" else pf)
        h["flows"] = book.cash_lines(h["lines"], None if not pf or pf == "all" else pf)   # task #629: the XIRR's buys and sales, in the same platform(s)
        if pf and pf != "all" and not h["lots"] and not (not h["lines"] and first in (book.pf_set(pf) or ())):
            continue
        if h["lines"] and not h["lots"]:
            if not sold:
                continue               # every unit sold (in this platform): out of the figures
            h["soldInFull"] = True     # kept for its lines: the Sold list
        keep.append(h)
    return keep


def _scheme_fields(s: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The fund's own facts for a row: name, house, plan, category, returns, expense ratio and size, each blank with its reason."""
    if s is None:
        return {"name": None, "amc": None, "plan": None, "option": None, "category": None, "categoryLabel": None, "active": False,
                "returns": {"r1y": None, "r3y": None, "r5y": None, "asOf": None, "why": "The scheme is no longer in the fund list."},
                "ter": None, "terDate": None, "terWhy": "The scheme is no longer in the fund list.", "aum": None, "aumAsOf": None, "aumWhy": "The scheme is no longer in the fund list.",
                "change": None, "changeWhy": "The scheme is no longer in the fund list."}
    item = mf.list_item(s)
    why = mf.why_no_returns(s)
    # Task #389 (developer file 32, fault 8): the day's NAV change, the same figure the public fund page shows (mf.day_change: against the previous NAV AMFI
    # gave, named by its date), so the page's Today tile reads from the NAV feed instead of saying it is not loaded.
    change = mf.day_change(s)
    return {
        "change": change, "changeWhy": None if change else "AMFI has not given a previous NAV for this scheme yet, so the day's change is not known.",
        "name": s["name"], "amc": s["amc"], "plan": s["plan"], "option": s["option_label"] or s["option_class"], "optionClass": s["option_class"],
        "category": s["category"], "categoryLabel": mf.classify(s["category"])[2], "active": bool(s["active"]), "isin": s["isin"],
        "returns": {"r1y": item["r1y"], "r3y": item["r3y"], "r5y": item["r5y"], "asOf": item["retDate"], "why": NO_RETURNS.get(why or "") if why else None,
                    "partialWhy": None if why or all(item[k] is not None for k in ("r1y", "r3y", "r5y")) else "Some periods are blank because the fund is younger than that."},
        "ter": item["ter"], "terDate": item["terDate"], "terWhy": None if item["ter"] is not None else "The expense ratio has not been published for this scheme in AMFI's file.",
        "aum": item["aum"], "aumAsOf": item["aumAsOf"], "aumKind": item["aumKind"],
        "aumWhy": None if item["aum"] is not None else "The fund size has not been published for this scheme in AMFI's files.",
    }


async def scores_for(conn, codes: List[int]) -> Dict[int, Dict[str, Any]]:
    """The Health Score of each scheme from mf_scores (an IDCW option carries its Growth plan's score, a scheme with none says why), with the API's word for
    each part (Strong / Fair / Weak, mfscore.part_word: the page never cuts the numbers itself) and its category rank."""
    from ..mfscore.api import rank_view, resolve_mf
    from ..mfscore.scorehist import part_word
    rows = {r["code"]: dict(r) for r in await conn.fetch("SELECT * FROM mf_scores WHERE key = ANY($1::text[])", [f"mf:{c}" for c in codes])}
    out: Dict[int, Dict[str, Any]] = {}
    for c in codes:
        row, inherited, why = (rows.get(c), None, None) if c in rows else await resolve_mf(conn, c)
        if row is None:
            out[c] = {"locked": False, "final": None, "label": None, "status": "NOT SCORED", "reason": NOT_SCORED.get(why or "not_yet", NOT_SCORED["not_yet"]), "parts": None,
                      "runDate": None, "inherited": None}
            continue
        rated = row["final"] is not None
        out[c] = {"locked": False, "final": round(float(row["final"]), 1) if rated else None, "label": row["label"] if rated else None, "status": row["status"],
                  "reason": row["reason"], "runDate": row["run_date"].isoformat(),
                  "parts": {k: (None if row[k] is None else round(float(row[k]), 1)) for k in ("perf", "risk", "cost", "quality")} if rated else None,
                  "inherited": inherited}
        if out[c]["parts"]:
            out[c]["parts"] = {"performance": out[c]["parts"]["perf"], "risk": out[c]["parts"]["risk"], "cost": out[c]["parts"]["cost"], "quality": out[c]["parts"]["quality"]}
            out[c]["words"] = {k: part_word(row[{"performance": "perf"}.get(k, k)]) for k in ("performance", "risk", "cost", "quality")}   # task #183: the API's words
        out[c]["rank"] = rank_view(row) if rated and "rank" in row else None
    return out


LOCKED_SCORE = {"locked": True, "final": None, "label": None, "status": None, "reason": None, "parts": None, "runDate": None, "inherited": None}


async def build_view(request: Request, ctx: Ctx, pf: Optional[str] = None) -> Dict[str, Any]:
    # Task #183 (COMMON-RULES 3): the Fund Health Score and its four parts are for every plan that has the MF portfolio ("Mutual Fund + ETF and up", which
    # is Silver and up until that plan exists). The page is Silver and up (member_ctx), so every member here sees them. Only the trend underneath stays Gold.
    gold = True
    async with request.app.state.store.pool.acquire() as conn:
        both = await holdings_of(conn, ctx.user_id, pf, sold=True)
        held = [h for h in both if not h.get("soldInFull")]
        codes = sorted({h["code"] for h in both})
        schemes = {r["code"]: dict(r) for r in await conn.fetch(f"SELECT {SCHEME_COLS} FROM mf_schemes WHERE code = ANY($1::int[])", codes)} if codes else {}  # nosec B608 - fixed column list; codes are bound
        data_date = await conn.fetchval(f"SELECT {NAV_IN_USE}")  # nosec B608 - a fixed SQL constant; task #542 (M62): the date of the NAV in use
        scores = await scores_for(conn, codes) if gold and codes else {}
    rows: List[Dict[str, Any]] = []
    for h in held:
        s = schemes.get(h["code"])
        row = {**value_holding(h, s, data_date), **_scheme_fields(s)}
        row["isin"] = h.get("isin") or row.get("isin")          # the stored ISIN (task #183); a scheme AMFI lists without one says so
        row["isinWhy"] = None if row["isin"] else "AMFI's NAV file gives no ISIN for this scheme."
        row["score"] = scores.get(h["code"]) if gold else LOCKED_SCORE
        row["lines"] = [_line(l) for l in h.get("lines", [])]      # task #235: every buy and sale as stored, for the page's buys and Sold list
        # task #493 (B1): the first purchase date a holdings summary gave; shown, never used as a buy date (no XIRR from it)
        row["firstBought"] = h["first_bought"].isoformat() if h.get("first_bought") else None
        rows.append(row)
    sold = [{"id": h["id"], "code": h["code"], "folio": h["folio"], "name": (schemes.get(h["code"]) or {}).get("name"), "lines": [_line(l) for l in h["lines"]]}
            for h in both if h.get("soldInFull")]
    total = sum((Decimal(str(r["current"])) for r in rows if r["current"] is not None), Decimal(0))   # weight = share of the value of all valued funds
    for r in rows:
        r["weight"] = num(Decimal(str(r["current"])) / total * 100, 1) if r["current"] is not None and total > 0 else None
        r["weightWhy"] = None if r["weight"] is not None else (r["currentWhy"] or "The portfolio has no value yet.")
    summary = summarize(rows, score_locked=not gold)
    for r in rows:
        r.pop("_flows", None)          # task #629: the XIRR's cash flows stay on the server; the page gets the rates
    return {"plan": "gold" if is_gold(ctx) else ctx.plan, "scoreLocked": not gold, "limit": cap_for(ctx), "count": len(rows), "dataDate": data_date.isoformat() if data_date else None,
            "holdings": rows, "sold": sold, "summary": summary, "allocation": allocation(rows), "concentration": concentration(rows),
            "disclaimer": DISCLAIMER, "scoreDisclaimer": SCORE_DISCLAIMER}


def _line(l: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": l["id"], "units": num(l["units"], 4), "invested": num(l["invested"]), "boughtOn": l["bought_on"].isoformat() if l["bought_on"] else None,
            "pf": l.get("pf") or book.DEFAULT_PF, "side": l.get("side") or "buy"}


@router.get("")
async def list_holdings(request: Request, ctx: Ctx = Depends(member_ctx), pf: Optional[str] = Query(None, pattern=PF_QUERY)):
    return reply(await build_view(request, ctx, pf))


# ------------------------------------------------------------------------------------------------------------------------ diversification

async def size_ranks(conn, isins: List[str]) -> Dict[str, str]:
    """Large / Mid / Small / Micro by the site's one ₹ rule on the company's market value (finlit/sizes.py, task #262: large above ₹75,000 Cr, mid ₹25,000-75,000 Cr, small ₹10,000-25,000 Cr, micro below;
    the same scale as portfolio_page.risk_sizes and lib/capBuckets.ts). Fund categories rank companies instead; the page says so."""
    from ..sizes import size_of   # task #262: the site's one rule (Large, Mid, Small, Micro)
    if not isins:
        return {}
    rows = await conn.fetch(
        """SELECT d.isin, COALESCE(NULLIF(l.market_cap, 0), x.market_cap) AS mc FROM disclosure_isin d JOIN companies c ON c.symbol = d.symbol
           LEFT JOIN listing_quotes l ON l.symbol = c.symbol
           LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = c.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) x ON true
           WHERE d.isin = ANY($1::text[])""", isins)
    out = {}
    for r in rows:
        k = size_of(float(r["mc"])) if r["mc"] is not None else None
        if k:
            out[r["isin"]] = k
    return out


async def company_names(conn, isins: List[str]) -> Dict[str, str]:
    """ISIN -> the listed-company master's name (companies.name through disclosure_isin), for the ISINs the master knows. Task #389 (fault 10)."""
    if not isins:
        return {}
    rows = await conn.fetch("SELECT d.isin, c.name FROM disclosure_isin d JOIN companies c ON c.symbol = d.symbol WHERE d.isin = ANY($1::text[]) AND c.name <> c.symbol", isins)
    return {r["isin"].upper(): r["name"].strip() for r in rows if r["name"] and r["name"].strip()}


async def nav_history(conn, r: Dict[str, Any]) -> Tuple[List[int], List[float]]:
    """Every stored daily NAV of a fund's Growth option (the same plan of the same fund; an IDCW option has no steady NAV line), as date ordinals and NAVs."""
    from ..mf import unpack_series
    if r["option_class"] == "Growth":
        gc = r["code"]
    else:
        gc = await conn.fetchval("SELECT code FROM mf_schemes WHERE family = $1 AND plan = $2 AND option_class = 'Growth' AND active ORDER BY code LIMIT 1", r["family"], r["plan"])
    h = await conn.fetchrow("SELECT blob, d0 FROM mf_history WHERE code = $1", gc) if gc else None
    return unpack_series(bytes(h["blob"]), h["d0"].toordinal()) if h is not None else ([], [])


async def growth_series(conn, rows: List[Dict[str, Any]]) -> Dict[int, Dict[str, List[Any]]]:
    """The last year of NAVs of each fund's Growth option."""
    out: Dict[int, Dict[str, List[Any]]] = {}
    for r in rows:
        days, navs = await nav_history(conn, r)
        if not days:
            continue
        cut = days[-1] - 371
        pairs = [(date.fromordinal(d).isoformat(), v) for d, v in zip(days, navs) if d >= cut]
        if len(pairs) > 30:
            out[r["code"]] = {"t": [p[0] for p in pairs], "v": [p[1] for p in pairs]}
    return out


async def trend_block(request: Request, funds: List[Dict[str, Any]], top: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Gold: the short- and long-term price trend of the stocks inside the funds (Prism technical scores), as words and shares; the stocks table also gets
    each large stock's Prism score and trend words. Companies without a stored rating are counted as not rated, never guessed."""
    from .. import prism_screen
    from . import trend
    syms = sorted({h["stockSymbol"] for f in funds for h in (f["holdings"] or []) if h.get("stockSymbol") and h.get("assetClass") == "equity"})
    cards = prism_screen.cards(await request.app.state.store.prism_cards(syms)) if syms else {}
    tech = {s: {"st": c.get("prism_st_score"), "lt": c.get("prism_lt_score"), "prismLabel": c.get("prism_label")} for s, c in cards.items()}
    ft = trend.fund_trends(funds, tech)
    for t in top:
        c = cards.get(t["symbol"] or "")
        t["prism"] = {"score": c.get("prism_final"), "label": c.get("prism_label"), "st": c.get("prism_st"), "lt": c.get("prism_lt")} if c else None
    return {"trend": {"all": trend.public(ft["all"]), "perFund": {str(k): trend.public(v) for k, v in ft["perFund"].items()}, "sharedWeakSpots": ft["sharedWeakSpots"]}}


@router.get("/diversification")
async def diversification(request: Request, ctx: Ctx = Depends(member_ctx), pf: Optional[str] = Query(None, pattern=PF_QUERY)):
    """How spread the member's funds are: words and plain figures only. The levels and bands that give the overall word stay here."""
    from .. import portfolios
    from .spread import master_names, public_view, spread
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        held = await holdings_of(conn, ctx.user_id, pf)
        codes = sorted({h["code"] for h in held})
        if not codes:
            return reply({"count": 0, "why": "Add funds to see how spread they are."})
        schemes = {r["code"]: dict(r) for r in await conn.fetch(f"SELECT {SCHEME_COLS} FROM mf_schemes WHERE code = ANY($1::int[])", codes)}  # nosec B608 - fixed column list; codes are bound
        series = await growth_series(conn, [schemes[c] for c in codes if c in schemes])
    units, rows_of = held_units(held)
    funds: List[Dict[str, Any]] = []
    for c in codes:
        s = schemes.get(c)
        if s is None:
            continue
        port = await portfolios.get_portfolio(store.pool, c)
        funds.append({"code": c, "name": s["name"], "amc": s["amc"], "category": mf.classify(s["category"])[2] if s["category"] else "", "units": float(units[c]) if units.get(c) else None,
                      "nav": float(s["nav"]) if s.get("nav") is not None else None, "holdings": (port or {}).get("holdings") or None,
                      "assetSplit": ((port or {}).get("summary") or {}).get("assetSplit"), "series": series.get(c), "asOf": (port or {}).get("asOf"),
                      # task #493 (C4): the scheme's family groups its plans and options; holdingCount = the member's rows (folios) of this code
                      "family": s.get("family"), "plan": s.get("plan"), "option": s.get("option_label") or s.get("option_class"), "holdingCount": rows_of.get(c, 1)})
    if not funds:
        return reply({"count": 0, "why": "None of your funds is in the fund list."})
    isins = sorted({h["isin"] for f in funds for h in (f["holdings"] or []) if h.get("isin") and h.get("assetClass") == "equity"})
    async with store.pool.acquire() as conn:
        sizes = await size_ranks(conn, isins)
        master_names(funds, await company_names(conn, isins))   # task #389 (fault 10): the listed-company master's name for every ISIN it knows
    full = spread(funds, lambda isin, sym: sizes.get(isin or ""))
    groups = full["_funds"]          # task #493: one row per scheme, funds with no units left out (unless none has units)
    out = public_view(full)
    out["funds"] = [{"code": f["code"], "codes": f["codes"], "name": f["name"], "label": f["label"], "holdingCount": f["holdingCount"], "plans": f["plans"],
                     "amc": f["amc"], "category": f["category"], "weight": round(f["w"] * 100, 1), "holdingsAsOf": f["asOf"], "assetSplit": f.get("assetSplit"),
                     "why": None if f["holdings"] else "The fund house's monthly portfolio disclosure is not loaded yet."} for f in groups]
    for t in out["topStocks"]:
        t["w"] = round(t["w"], 6)
    if is_gold(ctx):
        out.update(await trend_block(request, groups, out["topStocks"]))
    else:
        out["trendLocked"] = True
    out.update(count=len(groups), disclaimer=DISCLAIMER)
    return reply(out)


def held_units(held: List[Dict[str, Any]]) -> Tuple[Dict[int, Decimal], Dict[int, int]]:
    """Units still held per scheme code (open lots, every folio added up) and how many holding rows (folios) each code has."""
    units: Dict[int, Decimal] = defaultdict(Decimal)
    rows: Dict[int, int] = defaultdict(int)
    for h in held:
        rows[h["code"]] += 1
        for l in h["lots"]:
            if l["units"] is not None:
                units[h["code"]] += Decimal(str(l["units"]))
    return units, rows


def not_compared(f: Dict[str, Any]) -> Dict[str, Any]:
    """Task #389 (fault 6): a fund the own-benchmark step marks not compared (liquid, debt, overseas, gold) follows no share index, so its share of the Nifty
    500's falls is no reading (a liquid fund rises on those days and read "−4 per 100"): blank, with the reason, as its beta is. Other funds keep theirs.
    risk.fund_figures stays as it is (the ETF page and All my investments share it)."""
    if f.get("compared") is False and f.get("fallsTaken") is not None:
        f["fallsTaken"] = None
        f["fallsWhy"] = "Not compared: it follows no share index, so the Nifty 500's falls are no measure for it."
    return f


@router.get("/risk")
async def fund_risk(request: Request, ctx: Ctx = Depends(member_ctx), pf: Optional[str] = Query(None, pattern=PF_QUERY)):
    """Each fund's swing, worst fall, beta and share of the NIFTY 500's falls, from its daily NAV over the last three years, and the list's risk level against
    the NIFTY 500 (Silver and Gold, as the page). Plain figures and words only; the cut-offs behind the level stay in mfportfolio.risk."""
    from .. import indices
    from . import risk
    from .spread import counted, distinct_names, left_out_view
    store = request.app.state.store
    raw = await indices._cached(request.app, "idx:px:NIF500", 6 * 3600, lambda: indices._fetch_levels(request.app, "NIF500"))
    rows = indices.shape_levels(raw, risk.YEARS + 1)["rows"] if raw else []
    if len(rows) < risk.MIN_DAYS:
        raise fail(503, "bench_unavailable", "The NIFTY 500 history is not available right now, so the risk figures cannot be worked out. Please try again in a moment.")
    bench = {date.fromisoformat(r["d"]).toordinal(): float(r["c"]) for r in rows}
    end = max(bench)
    async with store.pool.acquire() as conn:
        held = await holdings_of(conn, ctx.user_id, pf)
        codes = sorted({h["code"] for h in held})
        if not codes:
            return reply({"count": 0, "why": "Add funds to see their risk figures."})
        schemes = {r["code"]: dict(r) for r in await conn.fetch(f"SELECT {SCHEME_COLS} FROM mf_schemes WHERE code = ANY($1::int[])", codes)}  # nosec B608 - fixed column list; codes are bound
        hist = {c: await nav_history(conn, schemes[c]) for c in codes if c in schemes}
    units, _rows = held_units(held)
    # task #493 (C3): a fund with no units is left out of every list figure as soon as one fund has units; value weights when every fund with units has a
    # NAV, equal weights (with the reason) otherwise. Each plan keeps its own row here (its own NAVs and costs), named apart when two share a name (C4).
    every = [{"code": c, "name": schemes[c]["name"], "plan": schemes[c].get("plan"), "option": schemes[c].get("option_label") or schemes[c].get("option_class"),
              "units": float(units[c]) if units.get(c) else None, "nav": float(schemes[c]["nav"]) if schemes[c].get("nav") is not None else None} for c in hist]
    kept, left, basis, basis_why = counted(every)
    hist = {f["code"]: hist[f["code"]] for f in kept}
    valued = basis == "value"
    names = distinct_names(kept)
    funds, parts = [], []
    for c, (days, navs) in hist.items():
        s = schemes[c]
        cat = mf.classify(s["category"])[2] if s["category"] else ""
        fig = risk.fund_figures(days, navs, bench, end)
        funds.append({"code": c, "name": s["name"], "short": names[c], "plan": s.get("plan"), "option": s.get("option_label") or s.get("option_class"), "category": cat, **fig})
        if fig["swing"] is not None:
            parts.append((days, navs, float(units[c] * Decimal(str(s["nav"]))) if valued else 1.0))
    ld, lv = risk.list_series(parts, end)
    bd, bv = risk.window(sorted(bench), [bench[d] for d in sorted(bench)], end)
    bench_swing = risk.swing(risk.returns(bv), risk.per_year(bd))
    list_swing = risk.swing(risk.returns(lv), risk.per_year(ld)) if len(lv) >= risk.MIN_DAYS else None
    risk.list_swing_ok(list_swing, [(f["swing"], w) for f, (_d, _n, w) in zip([f for f in funds if f["swing"] is not None], parts)], "fund list")   # number fix 3's check
    own = await own_benchmarks(request, schemes, hist, [f["code"] for f in funds], [float(units[c] * Decimal(str(schemes[c]["nav"]))) if valued else 1.0 for c in hist], end)
    if own is not None:
        by = {r["code"]: r for r in own.pop("funds")}
        for f in funds:
            f.update(by.get(f["code"], {}))
    for f in funds:
        not_compared(f)
    return reply({"count": len(funds), "basis": "value" if valued else "equal", "basisWhy": basis_why, "leftOut": left_out_view(left, every), "funds": funds, "own": own,
                  "bench": {"name": "NIFTY 500", "swing": risk.r1(bench_swing), "worstFall": risk.r1(risk.worst_fall(bv)), "from": date.fromordinal(bd[0]).isoformat(), "to": date.fromordinal(bd[-1]).isoformat()},
                  "list": {"swing": risk.r1(list_swing), "worstFall": risk.r1(risk.worst_fall(lv)) if len(lv) >= risk.MIN_DAYS else None,
                           "level": risk.list_level(list_swing, bench_swing, funds),
                           "why": None if list_swing is not None else "Your funds share less than a year of NAV days, so the whole list cannot be followed as one line yet."},
                  "disclaimer": DISCLAIMER})


# Task #183 part 2 (pack 02 "Benchmark for each SEBI category"): each fund against its own category's benchmark, from index closes (mfportfolio.bench).
GOLD_ETF_SQL = ("SELECT s.code FROM mf_schemes s JOIN mf_history h ON h.code = s.code WHERE s.active AND s.name ILIKE '%gold%' AND (s.name ILIKE '%etf%' OR s.name ILIKE '%bees%') "
                "ORDER BY s.aum_lakh DESC NULLS LAST, s.code LIMIT 1")


def type_of(tab: str, key: str, label: str) -> str:
    """The fund type the beta build groups by: Large cap, Mid cap, Small cap, Thematic, Hybrid, Liquid, Debt, Other."""
    if tab == "equity":
        return {"sectoral-thematic": "Thematic", "small-cap": "Small cap", "mid-cap": "Mid cap", "large-cap": "Large cap", "large-mid-cap": "Large & mid cap"}.get(key, "Diversified equity")
    if tab == "hybrid":
        return "Arbitrage" if key == "arbitrage" else "Hybrid"
    if tab == "debt":
        return "Liquid" if key in ("liquid", "overnight", "money-market") else "Debt"
    return "Index & other" if key in ("index-funds", "fof-domestic", "etf") else label or "Other"


async def own_benchmarks(request: Request, schemes: Dict[int, Dict[str, Any]], hist: Dict[int, Tuple[List[int], List[float]]], order: List[int],
                         weights: List[float], end: int) -> Optional[Dict[str, Any]]:
    """Each fund's beta, R² and down / up moves against its own benchmark over the past year of weekly closes, its share of the list's risk, and the list's
    own-benchmark beta (with and without liquid funds), its Nifty 500 beta and its 10 worst weeks. None when nothing could be read."""
    from .. import indices, portfolios
    from ..mf import unpack_series
    from . import bench
    funds, codes = [], set()
    for c in order:
        s = schemes[c]
        tab, key, label = mf.classify(s["category"]) if s.get("category") else ("other", "other", "")
        split = None
        if key == "multi-asset":
            port = await portfolios.get_portfolio(request.app.state.store.pool, c)
            split = ((port or {}).get("summary") or {}).get("assetSplit")
        b = bench.benchmark_for(tab, key, s["name"] or "", split)
        codes |= {leg for leg, _ in b["legs"] if leg not in ("DEBT", "GOLD")}
        days, navs = hist[c]
        funds.append({"code": c, "bench": b, "days": days, "navs": navs, "type": type_of(tab, key, label)})
    codes.add(bench.NIFTY500[0])
    closes: Dict[str, Tuple[List[int], List[float]]] = {}
    for code in sorted(codes):
        try:
            raw = await indices._cached(request.app, f"idx:px:{code}", 6 * 3600, lambda code=code: indices._fetch_levels(request.app, code))
        except Exception:
            raw = None
        rows = indices.shape_levels(raw, 2)["rows"] if raw else []
        if rows:
            closes[code] = ([date.fromisoformat(r["d"]).toordinal() for r in rows], [float(r["c"]) for r in rows])
    for f in funds:   # task #389 (fault 4): an index fund whose tracked index has no closes today is set against the Nifty 500, tagged Stand-in with the reason
        if f["bench"].get("tracks") and f["bench"]["tracks"] not in closes:
            f["bench"] = bench.stand_in_for(f["bench"])
    gold = None
    if any(leg == "GOLD" for f in funds for leg, _ in f["bench"]["legs"]):
        async with request.app.state.store.pool.acquire() as conn:
            gc = await conn.fetchval(GOLD_ETF_SQL)
            h = await conn.fetchrow("SELECT blob, d0 FROM mf_history WHERE code = $1", gc) if gc else None
        gold = unpack_series(bytes(h["blob"]), h["d0"].toordinal()) if h is not None else None
    out = bench.build(funds, closes, gold, end, weights)
    tw = sum(weights) or 1.0
    for f, row, w in zip(funds, out["funds"], weights):
        row.update(type=f["type"], listShare=round(w / tw * 100, 1))
    return out


# ------------------------------------------------------------------------------------------------------------------------ writing

class LotIn(BaseModel):
    units: Union[str, int, float, None] = None
    invested: Union[str, int, float, None] = None
    avgCost: Union[str, int, float, None] = None
    boughtOn: Union[str, None] = Field(default=None, max_length=40)
    pf: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]{1,16}$")      # task #235: the platform; task #493 (A2): required and checked against the list
    side: Literal["buy", "sell"] = "buy"                                         # task #235: a sale's amount is what it was sold for (units × sell NAV)

    @field_validator("units", "invested", "avgCost")
    @classmethod
    def short(cls, v: Any) -> Any:
        if isinstance(v, str) and len(v) > 40:
            raise ValueError("too long")
        return v


class AddIn(LotIn):
    code: int = Field(ge=1, lt=10 ** 7)
    folio: str = Field(default="", max_length=60)
    follow: bool = False       # true: only the fund is given (no units, cost or date): it is followed; a missing units figure without this is still refused


class UpdateIn(BaseModel):
    folio: Optional[str] = Field(default=None, max_length=60)
    lots: List[LotIn] = Field(min_length=0, max_length=MAX_LOTS)   # task #235: none left = the fund is followed, with no units


def lot_of(l: LotIn) -> Tuple[Decimal, Optional[Decimal], Optional[date]]:
    try:
        return strict_lot(l.units, l.invested, l.avgCost, l.boughtOn)
    except ValueError as e:
        raise fail(422, "invalid_holding", str(e))


async def lock_member(conn, user_id: str) -> None:
    """One write at a time per member, so two requests cannot both squeeze under the plan's limit."""
    await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", f"mfp:{user_id}")


async def ensure_scheme(conn, code: int) -> None:
    if not await conn.fetchval("SELECT 1 FROM mf_schemes WHERE code = $1", code):
        raise fail(404, "unknown_scheme", "No mutual fund scheme has this code.")


@router.post("", status_code=201)
async def add_holding(request: Request, body: AddIn, ctx: Ctx = Depends(member_ctx)):
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    follow = body.follow and body.units is None and body.invested is None and body.avgCost is None and body.boughtOn is None   # asked for, with nothing else given: the fund is followed, with no units or cost
    units, invested, bought = (None, None, None) if follow else lot_of(body)
    folio = clean_folio(body.folio)
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await lock_member(conn, ctx.user_id)
            await ensure_scheme(conn, body.code)
            pf = None if follow else await book.check_pf(conn, ctx.user_id, body.pf)     # task #493 (A2): "Add" and "Add several" name the platform
            hid = await conn.fetchval("SELECT id FROM mf_holdings WHERE user_id = $1 AND code = $2 AND folio = $3", ctx.user_id, body.code, folio)
            merged = hid is not None
            if hid is None:
                used = await conn.fetchval("SELECT count(*) FROM mf_holdings WHERE user_id = $1", ctx.user_id)
                if used >= cap_for(ctx):
                    raise fail(403, "plan_limit", f"Your plan includes {cap_for(ctx)} funds.", plan="gold")
                hid = await conn.fetchval(INSERT_HOLDING, ctx.user_id, body.code, folio)
            elif follow:
                return reply({"status": "saved", "id": str(hid), "merged": True}, 201)            # already in the list: nothing to add
            elif await conn.fetchval("SELECT count(*) FROM mf_holding_lots WHERE holding_id = $1", hid) >= MAX_LOTS:
                raise fail(403, "plan_limit", f"A holding keeps up to {MAX_LOTS} purchases.")
            if not follow:
                await conn.execute("INSERT INTO mf_holding_lots (holding_id, units, invested, bought_on, pf, side, pos) VALUES ($1, $2, $3, $4, $5, $6, "
                                   "(SELECT COALESCE(max(pos) + 1, 0) FROM mf_holding_lots WHERE holding_id = $1))", hid, units, invested, bought, pf, body.side)
            await conn.execute("UPDATE mf_holdings SET updated_at = now() WHERE id = $1", hid)
    mf_fill.fill_in_background(request.app.state.store, [body.code])    # a fund with no returns yet gets them now, not at the next nightly run
    return reply({"status": "saved", "id": str(hid), "merged": merged}, 201)


book.register(router, member_ctx, lock_member, reply)   # task #235: GET and PUT /book (the platforms), before "/{hid}" so "book" is not read as an id


@router.put("/{hid}")
async def update_holding(request: Request, hid: str, body: UpdateIn, ctx: Ctx = Depends(member_ctx)):
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    h = uid_of(hid)
    lots = [(*lot_of(l), l.pf, l.side) for l in body.lots]
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await lock_member(conn, ctx.user_id)
            row = await conn.fetchrow("SELECT id, code, folio FROM mf_holdings WHERE id = $1 AND user_id = $2", h, ctx.user_id)
            if row is None:
                raise fail(404, "not_found", "No such holding.")
            # task #493 (A2): "Record a sale" and Edit name a platform in the list. A line sent without one (the quick units edit) stays on the platform
            # the fund's first line is on, or goes to the member's only platform; with several platforms and no line to follow it is refused.
            home = await conn.fetchval("SELECT pf FROM mf_holding_lots WHERE holding_id = $1 ORDER BY pos, id LIMIT 1", h)
            if home is None:
                ok = await book.allowed_pfs(conn, ctx.user_id)
                home = ok[0] if len(ok) == 1 else None
            lots = [(u, i, d, p or home, sd) for u, i, d, p, sd in lots]
            for p in {l[3] for l in lots}:
                await book.check_pf(conn, ctx.user_id, p)
            folio = row["folio"] if body.folio is None else clean_folio(body.folio)
            if folio != row["folio"]:
                if await conn.fetchval("SELECT 1 FROM mf_holdings WHERE user_id = $1 AND code = $2 AND folio = $3 AND id <> $4", ctx.user_id, row["code"], folio, h):
                    raise fail(409, "duplicate_holding", "You already hold this fund under that folio. Edit that holding instead.")
                await conn.execute("UPDATE mf_holdings SET folio = $2 WHERE id = $1", h, folio)
            await conn.execute("DELETE FROM mf_holding_lots WHERE holding_id = $1", h)
            await conn.executemany("INSERT INTO mf_holding_lots (holding_id, units, invested, bought_on, pf, side, pos) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                                   [(h, u, i, d, p, sd, n) for n, (u, i, d, p, sd) in enumerate(lots)])
            await conn.execute("UPDATE mf_holdings SET updated_at = now() WHERE id = $1", h)
    return reply({"status": "saved", "id": str(h)})


@router.delete("")
async def delete_all_holdings(request: Request, ctx: Ctx = Depends(member_ctx)):
    """'Remove all' on the MF portfolio page: every holding of the signed-in member, and only theirs (their purchases go with them, ON DELETE CASCADE).
    Answers how many were removed, so the page can say so; an empty list is not an error."""
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    async with request.app.state.store.pool.acquire() as conn:
        n = int((await conn.execute("DELETE FROM mf_holdings WHERE user_id = $1", ctx.user_id)).split()[-1])
    return reply({"status": "deleted", "removed": n})


# ---- Task #183 (COMMON-RULES 10): Clear portfolio. The cleared funds (each by ISIN, with its folio and every purchase) are held on the server for the Undo
# window, then the clear is final. The equity portfolio, watchlists and alerts are never touched.
CLEAR_UNDO_SECONDS = 10
CLEAR_HOLD_SECONDS = CLEAR_UNDO_SECONDS + 5    # a little longer than the Undo button shows, so a click in its last second still lands


def _clear_key(user_id: str) -> str:
    return f"mfclear:{user_id}"


def _lot_json(l: Dict[str, Any]) -> Dict[str, Any]:
    return {"units": str(l["units"]) if l["units"] is not None else None, "invested": str(l["invested"]) if l["invested"] is not None else None,
            "boughtOn": l["bought_on"].isoformat() if l["bought_on"] else None, "pf": l.get("pf") or book.DEFAULT_PF, "side": l.get("side") or "buy", "pos": l.get("pos") or 0}


@router.post("/clear")
async def clear_holdings(request: Request, ctx: Ctx = Depends(member_ctx)):
    """Empty the member's MF portfolio, holding what was there for the Undo window."""
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await lock_member(conn, ctx.user_id)
            held = await holdings_of(conn, ctx.user_id, raw=True)
            snap = [{"code": h["code"], "isin": h.get("isin"), "folio": h["folio"], "lots": [_lot_json(l) for l in h["lots"]]} for h in held]
            await request.app.state.store.redis.set(_clear_key(ctx.user_id), json.dumps(snap), ex=CLEAR_HOLD_SECONDS)
            await conn.execute("DELETE FROM mf_holdings WHERE user_id = $1", ctx.user_id)
    return reply({"status": "cleared", "removed": len(snap), "undoSeconds": CLEAR_UNDO_SECONDS})


@router.post("/undo-clear")
async def undo_clear_holdings(request: Request, ctx: Ctx = Depends(member_ctx)):
    """Put back exactly what Clear portfolio removed (the same funds, folios and purchases), while the Undo window is open; after it the clear is final."""
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    held = await request.app.state.store.redis.getdel(_clear_key(ctx.user_id))
    if held is None:
        raise fail(410, "undo_expired", "The clear is final: Undo is only possible for 10 seconds.")
    snap = json.loads(held)
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await lock_member(conn, ctx.user_id)
            for h in snap:
                hid = await conn.fetchval("INSERT INTO mf_holdings (user_id, code, folio, isin) VALUES ($1, $2, $3, $4) ON CONFLICT (user_id, code, folio) DO NOTHING RETURNING id",
                                          ctx.user_id, h["code"], h["folio"], h.get("isin"))
                if hid is None:          # the member added the same fund again inside the window: theirs stays, nothing is doubled
                    continue
                for l in h["lots"]:
                    if l["units"] is None:
                        continue
                    await conn.execute("INSERT INTO mf_holding_lots (holding_id, units, invested, bought_on, pf, side, pos) VALUES ($1, $2, $3, $4, $5, $6, $7)", hid, Decimal(l["units"]),
                                       Decimal(l["invested"]) if l["invested"] is not None else None, date.fromisoformat(l["boughtOn"]) if l["boughtOn"] else None,
                                       l.get("pf") or book.DEFAULT_PF, l.get("side") or "buy", l.get("pos") or 0)
    return reply({"status": "restored", "restored": len(snap)})


@router.delete("/{hid}")
async def delete_holding(request: Request, hid: str, ctx: Ctx = Depends(member_ctx)):
    await limit(request, "mfpw", ctx.user_id, 120, 600)
    h = uid_of(hid)
    async with request.app.state.store.pool.acquire() as conn:
        n = int((await conn.execute("DELETE FROM mf_holdings WHERE id = $1 AND user_id = $2", h, ctx.user_id)).split()[-1])
    if not n:
        raise fail(404, "not_found", "No such holding.")
    return reply({"status": "deleted"})


# ------------------------------------------------------------------------------------------------------------------------ import

Cell = Union[str, int, float, None]


class RawRow(BaseModel):
    """One row of the file, the cells the browser mapped to our columns, as written. The server reads what they mean (parse.clean_row)."""
    row: int = Field(default=0, ge=0, le=10 ** 7)
    name: Cell = None
    isin: Cell = None
    amfi: Cell = None
    folio: Cell = None
    units: Cell = None
    avgCost: Cell = None
    invested: Cell = None
    current: Cell = None
    nav: Cell = None
    date: Cell = None
    kind: Cell = None

    @field_validator("name", "isin", "amfi", "folio", "units", "avgCost", "invested", "current", "nav", "date", "kind")
    @classmethod
    def cell(cls, v: Any) -> Any:
        if isinstance(v, str) and len(v) > CELL_MAX:
            raise ValueError("cell too long")
        return v


class PreviewIn(BaseModel):
    rows: List[RawRow] = Field(max_length=MAX_IMPORT_ROWS)
    pf: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]{1,16}$")      # task #493: the platform the funds would go to


class CommitItem(BaseModel):
    code: int = Field(ge=1, lt=10 ** 7)
    folio: str = Field(default="", max_length=60)
    units: Union[str, int, float, None] = None
    invested: Union[str, int, float, None] = None
    boughtOn: Optional[str] = Field(default=None, max_length=40)
    move: bool = False          # task #493 (C1): this folio has units in another platform: move its lines here first


class CommitIn(BaseModel):
    items: List[CommitItem] = Field(min_length=1, max_length=MAX_IMPORT_ROWS)
    existing: Literal["skip", "replace"] = "skip"
    pf: str = Field(pattern=r"^[a-z0-9]{1,16}$")                 # task #493 (A2): the platform the funds go to ("Add to"); required, checked against the list
    dates: Literal["first", "buy"] = "first"                     # task #493 (B1): "buy" for a transaction-level file (a CAS PDF)


async def units_by_pf(conn, user_id: str) -> Dict[Tuple[int, str], Dict[str, Decimal]]:
    """The units still held of each fund and folio in each platform (task #493: B2, B4 and C1 count a fund as held only where it has units)."""
    out: Dict[Tuple[int, str], Dict[str, Decimal]] = {}
    for h in await holdings_of(conn, user_id, raw=True):
        m = out.setdefault((h["code"], h["folio"]), {})
        for l in book.open_lots(h["lots"]):
            p = l.get("pf") or book.DEFAULT_PF
            m[p] = m.get(p, Decimal(0)) + Decimal(str(l["units"]))
    return out


async def pf_names(conn, user_id: str) -> Dict[str, str]:
    return {a["id"]: a["name"] for a in await book.platforms_of(conn, user_id)} or {book.DEFAULT_PF: "My funds"}


def fund_view(s) -> Dict[str, Any]:
    return s.view()


def held_notes(held: Dict[Tuple[int, str], Dict[str, Decimal]], names: Dict[str, str], target: str, code: int, folio: str, units: Decimal) -> Dict[str, Any]:
    """Task #493. B2: "already in your portfolio" only when the fund and folio has units in the platform imported into (an entry with no units left is
    not a holding). C1: the same folio with units in another platform is named, so the member can skip it or move it here. B4: a row with no folio
    whose units equal (to 3 decimals) a folio of the same fund held elsewhere may be the same holding counted twice. Both default to skip."""
    here = held.get((code, folio), {})
    out: Dict[str, Any] = {"existing": here.get(target, Decimal(0)) > 0, "elsewhere": [], "maybeSame": None}
    for p, u in here.items():
        if p != target and u > 0:
            out["elsewhere"].append({"pf": p, "name": names.get(p, "My funds"), "units": float(u),
                                     "note": f"Folio {folio} is already in {names.get(p, 'My funds')}." if folio else f"This fund (no folio) is already in {names.get(p, 'My funds')}."})
    if not folio:
        want = Decimal(str(units)).quantize(Decimal("0.001"))
        for (c2, f2), m in held.items():
            if c2 != code or not f2:
                continue
            for p, u in m.items():
                if u > 0 and u.quantize(Decimal("0.001")) == want:
                    out["maybeSame"] = {"folio": f2, "pf": p, "name": names.get(p, "My funds"),
                                        "note": f"This may be the same holding as folio {f2} in {names.get(p, 'My funds')}."}
                    break
            if out["maybeSame"]:
                break
    return out


@router.post("/import-preview")
async def import_preview(request: Request, body: PreviewIn, ctx: Ctx = Depends(member_ctx)):
    await limit(request, "mfpi", ctx.user_id, 30, 600)
    ix = await scheme_index(request)
    async with request.app.state.store.pool.acquire() as conn:
        have = {(r["code"], r["folio"]) for r in await conn.fetch("SELECT code, folio FROM mf_holdings WHERE user_id = $1", ctx.user_id)}
        held = await units_by_pf(conn, ctx.user_id)
        names = await pf_names(conn, ctx.user_id)
    target = body.pf if body.pf in names else next(iter(names))
    out: List[Dict[str, Any]] = []
    seen: Dict[Tuple, int] = {}
    counts = defaultdict(int)
    for i, raw in enumerate(body.rows):
        c = clean_row(raw.model_dump())
        if isinstance(c, Rejected):
            out.append({"i": i, "row": c.row, "name": c.name, "isin": c.isin, "status": c.status, "reason": c.reason, "fund": None, "candidates": [], "warnings": []})
            counts[c.status] += 1
            continue
        m = match_row(ix, c)
        item: Dict[str, Any] = {"i": i, "row": c.row, "name": c.name, "isin": c.isin, "amfi": c.amfi, "folio": c.folio, "units": float(c.units),
                                "invested": float(c.invested) if c.invested is not None else None, "boughtOn": c.bought_on.isoformat() if c.bought_on else None,
                                "status": m.status, "via": m.via, "reason": m.reason, "warnings": c.warnings,
                                "fund": fund_view(m.scheme) if m.scheme and m.status == "matched" else None,
                                "suggested": fund_view(m.scheme) if m.scheme and m.status == "choose" else None,
                                "candidates": [fund_view(s) for s in (m.candidates or [])], "existing": False}
        if m.status == "matched":
            key = (m.scheme.code, c.folio, c.units, c.invested, c.bought_on)
            if key in seen:
                item.update(status="duplicate", reason=f"The same line as row {seen[key]} of the file (same fund, folio, units, amount and date): counted once.", fund=None)
            else:
                seen[key] = c.row or i + 1
                item.update(held_notes(held, names, target, m.scheme.code, c.folio, c.units))
        counts[item["status"]] += 1
        out.append(item)
    used = len(have)
    return reply({"pf": target, "pfName": names[target], "rows": out, "counts": {k: counts.get(k, 0) for k in ("matched", "choose", "not_found", "ignored", "invalid", "duplicate")}, "total": len(out),
                  "capacity": {"limit": cap_for(ctx), "used": used, "room": max(0, cap_for(ctx) - used)}, "disclaimer": DISCLAIMER})


@router.post("/import-commit")
async def import_commit(request: Request, body: CommitIn, ctx: Ctx = Depends(member_ctx)):
    await limit(request, "mfpc", ctx.user_id, 20, 600)
    groups: Dict[Tuple[int, str], List[Tuple[Decimal, Optional[Decimal], Optional[date]]]] = {}
    dupes = 0
    for n, it in enumerate(body.items, 1):
        try:
            lot = strict_lot(it.units, it.invested, None, it.boughtOn)
        except ValueError as e:
            raise fail(422, "invalid_row", f"Line {n}: {e}")
        g = groups.setdefault((it.code, clean_folio(it.folio)), [])
        if lot in g:
            dupes += 1
            continue
        g.append(lot)
    if any(len(g) > MAX_LOTS for g in groups.values()):
        raise fail(422, "too_many_lots", f"A holding keeps up to {MAX_LOTS} purchases.")
    move = {(it.code, clean_folio(it.folio)) for it in body.items if it.move}
    added = replaced = skipped = moved = lines_added = lines_removed = 0
    funds: Dict[str, List[str]] = {"added": [], "replaced": [], "skipped": [], "moved": []}
    async with request.app.state.store.pool.acquire() as conn:
        async with conn.transaction():
            await lock_member(conn, ctx.user_id)
            pf = await book.check_pf(conn, ctx.user_id, body.pf)
            known = {r["code"]: r["name"] for r in await conn.fetch("SELECT code, name FROM mf_schemes WHERE code = ANY($1::int[])", sorted({c for c, _ in groups}))}
            bad = sorted({c for c, _ in groups} - set(known))
            if bad:
                raise fail(422, "unknown_scheme", f"Unknown scheme code {bad[0]}. Every row needs a fund chosen from the review.")
            have = {(r["code"], r["folio"]): r["id"] for r in await conn.fetch("SELECT id, code, folio FROM mf_holdings WHERE user_id = $1", ctx.user_id)}
            held = await units_by_pf(conn, ctx.user_id)
            fresh = [k for k in groups if k not in have]
            cap = cap_for(ctx)
            if len(have) + len(fresh) > cap:
                raise fail(403, "plan_limit", f"Your plan includes {cap} funds. You hold {len(have)} and this import adds {len(fresh)} more. Remove some rows from the review.", plan="gold")
            for key, lots in groups.items():
                name = known[key[0]] or f"Scheme {key[0]}"
                hid = have.get(key)
                if hid is not None and key in move:
                    n = int((await conn.execute("UPDATE mf_holding_lots SET pf = $2 WHERE holding_id = $1 AND pf <> $2", hid, pf)).split()[-1])
                    if n:
                        moved += 1
                        funds["moved"].append(name)
                        held.setdefault(key, {})[pf] = sum(held[key].values(), Decimal(0))
                here = held.get(key, {}).get(pf, Decimal(0)) > 0          # B2: held only where it has units
                if here and body.existing == "skip":
                    skipped += 1
                    funds["skipped"].append(name)
                    continue
                # B1: one dated row of a fund and folio in a holdings summary is its first purchase, not a buy date; several rows are buys (transactions)
                first = None
                if body.dates == "first" and len(lots) == 1 and lots[0][2] is not None:
                    first, lots = lots[0][2], [(lots[0][0], lots[0][1], None)]
                if hid is None:
                    hid = await conn.fetchval(INSERT_HOLDING, ctx.user_id, key[0], key[1])
                    added += 1
                    funds["added"].append(name)
                elif here:
                    lines_removed += int((await conn.execute("DELETE FROM mf_holding_lots WHERE holding_id = $1 AND pf = $2", hid, pf)).split()[-1])
                    replaced += 1
                    funds["replaced"].append(name)
                else:
                    added += 1                                            # an entry with no units here gets the file's units
                    funds["added"].append(name)
                if first is not None:
                    await conn.execute("UPDATE mf_holdings SET first_bought = LEAST(COALESCE(first_bought, $2), $2) WHERE id = $1", hid, first)
                await conn.execute("UPDATE mf_holdings SET updated_at = now() WHERE id = $1", hid)
                await conn.executemany("INSERT INTO mf_holding_lots (holding_id, units, invested, bought_on, pf, pos) VALUES ($1, $2, $3, $4, $5, "
                                       "(SELECT COALESCE(max(pos) + 1, 0) FROM mf_holding_lots WHERE holding_id = $1))", [(hid, u, i, d, pf) for u, i, d in lots])
                lines_added += len(lots)
    mf_fill.fill_in_background(request.app.state.store, sorted({k[0] for k in groups}))
    # task #493 (A3): what changed, every time: funds added, replaced, moved and skipped by name, and lines added and removed
    return reply({"status": "saved", "pf": pf, "added": added, "replaced": replaced, "skipped": skipped, "moved": moved, "duplicates": dupes,
                  "linesAdded": lines_added, "linesRemoved": lines_removed, "funds": funds}, 201)
