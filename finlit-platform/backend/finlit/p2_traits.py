"""Phase 2, pack 03: Stocks with similar traits (Superinvestor portfolios, flag `p2_traits`).

"I like the kind of companies this investor owns. Which other listed companies look like that on paper?" Five figures of the investor's named holdings
(holders of 1% or more in the latest filings) become five Stock screener filters; the companies that meet all five, from the same table and the same
figures the Stock screener uses, minus the investor's own named holdings, are listed. Describes, never advises: these are similar figures, not their picks.

    GET /api/superinvestors/traits/status      {"on": bool, "adminOnly": bool}: whether the page shows the part to this caller
    GET /api/superinvestors/{slug}/traits      the traits, the filters, every company that meets them and the Stock screener link

The Stock screener reads the same filters from its link (frontend p2/traits/screenerLink.ts) and leaves out the same holdings when the link carries
`not_held_by` (excluded() below, used by POST /api/screener/query), so it shows the same `count`.

Who sees what (the page's own gate, COMMON-RULES § 4: no new plan gate): Gold and administrators read every named holding of the investor. A plan that
sees only the three largest holdings of a filed name (the All named holders list, open to everyone) gets traits from those three, so the panel never
reveals a holding the plan hides; a tracked investor's holdings are Gold only, so other plans get plan_required, as /api/superinvestors/{key} does.
The flag is read from feature_flags at most every 20 seconds; while it is off only administrators see the part (as RELEASE.md's "staff first").
"""
from __future__ import annotations

import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import jsonx
from fastapi import APIRouter, Request, Response

from .auth.service import current

router = APIRouter()
FLAG = "p2_traits"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}
PRIVATE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}

# The five figures: the screener's key, the answer's key, the link's names, decimals, and which side of the range becomes a filter.
#   (screener key, trait key, link min, link max, digits)
FIGURES: Tuple[Tuple[str, str, Optional[str], Optional[str], int], ...] = (
    ("market_cap", "mcap_cr", "mcap_min", "mcap_max", 0),
    ("pe", "pe", "pe_min", "pe_max", 1),
    ("roce", "roce_pct", "roce_min", None, 1),
    ("debt_to_equity", "de", None, "de_max", 2),
    ("sales_cagr_3y", "sales_cagr3_pct", "sales_cagr3_min", None, 1),
)
LINK_PARAMS = tuple(p for f in FIGURES for p in (f[2], f[3]) if p)
MAX_ROWS = 1000


async def switched_on(store) -> bool:
    """Whether the part is switched on for everyone. Read from the database at most every 20 seconds."""
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with store.pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:   # no table yet (a database before the migration): the part stays off
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


def _admin(ctx) -> bool:
    return getattr(ctx, "role", None) == "admin"


async def shown_to(request: Request, ctx=None) -> Optional[str]:
    """"everyone" when switched on, "admin" for an administrator while it is off, None for anyone else."""
    if await switched_on(request.app.state.store):
        return "everyone"
    ctx = ctx or await current(request)
    return "admin" if _admin(ctx) else None


# ------------------------------------------------------------------ the arithmetic (pure)
def percentile(xs: Sequence[float], p: float) -> float:
    """Linear interpolation between the closest ranks, as the screener's own percentiles (screener/api.py _pct_of)."""
    v = sorted(xs)
    k = (len(v) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def spread(xs: Iterable[Optional[float]]) -> Optional[Tuple[float, float]]:
    """The range of the holdings: the 25th to 75th percentile of the holdings that have the figure; lowest to highest when fewer than 4 have it."""
    v = [float(x) for x in xs if x is not None and x == x]
    if not v:
        return None
    if len(v) < 4:
        return min(v), max(v)
    return percentile(v, .25), percentile(v, .75)


def widen(key: str, low: float, high: float) -> Dict[str, float]:
    """The filter each range becomes (README table): market cap half the low to twice the high; P/E 0.85 x low to 1.15 x high; ROCE and sales growth at
    least 0.85 x low; debt to equity at most 1.3 x high. A negative low (sales that shrank) is widened downwards by the same 15%, never narrowed."""
    def down(x: float) -> float:
        return x - 0.15 * abs(x)
    if key == "market_cap":
        return {"min": low / 2, "max": high * 2}
    if key == "pe":
        return {"min": down(low), "max": high + 0.15 * abs(high)}
    if key in ("roce", "sales_cagr_3y"):
        return {"min": down(low)}
    if key == "debt_to_equity":
        return {"max": high * 1.3 if high > 0 else 0.0}
    raise KeyError(key)


def _r(x: float, d: int) -> float:
    v = round(x, d)
    return float(int(v)) if d == 0 else v


def num_text(x: float, d: int) -> str:
    """121.0 -> "121", 0.44 -> "0.44", 4580.0 -> "4580": the link's own spelling."""
    s = f"{x:.{d}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def traits_of(t, symbols: Iterable[str]) -> Tuple[Dict[str, Optional[dict]], Dict[str, Dict[str, float]]]:
    """{trait key: {low, high, filter} | None} and the screener filters ({screener key: {min, max}}), from the screener table `t`'s own figures."""
    syms = [s for s in symbols if s in t.pos]
    traits: Dict[str, Optional[dict]] = {}
    filters: Dict[str, Dict[str, float]] = {}
    for key, tk, _a, _b, d in FIGURES:
        col = t.cols[key]
        rng = spread(col[t.pos[s]] for s in syms)
        if rng is None:
            traits[tk] = None
            continue
        f = {k: _r(v, d) for k, v in widen(key, *rng).items()}
        traits[tk] = {"low": _r(rng[0], d), "high": _r(rng[1], d), "filter": f}
        filters[key] = {"min": f.get("min"), "max": f.get("max")}
    return traits, filters


def link_of(filters: Dict[str, Dict[str, float]], slug: Optional[str] = None) -> str:
    parts: List[str] = []
    for key, _tk, pmin, pmax, d in FIGURES:
        f = filters.get(key)
        if not f:
            continue
        if pmin and f.get("min") is not None:
            parts.append(f"{pmin}={num_text(f['min'], d)}")
        if pmax and f.get("max") is not None:
            parts.append(f"{pmax}={num_text(f['max'], d)}")
    if slug:
        parts.append(f"not_held_by={slug}")
    return "/screener" + ("?" + "&".join(parts) if parts else "")


def sector_of(t, i: int) -> Optional[str]:
    """NSE's sector (22) of a company, as the Stock screener's Sector list files it; the company's own label when NSE's is not known."""
    return t.nsector[i] or t.sector[i]


def _v(x: float, d: int) -> Optional[float]:
    return None if x != x else round(x, d)


def similar(t, filters: Dict[str, Dict[str, float]], leave_out: Set[str], held_sectors: Set[str]) -> List[dict]:
    """Every company of the screener table that meets all the filters, minus `leave_out`, largest market cap first (the screener's own match and sort)."""
    idx = t.sort([i for i in t.match(filters, {}) if t.symbols[i] not in leave_out], "market_cap", True)
    rows = []
    for i in idx:
        sec = sector_of(t, i)
        rows.append({"symbol": t.symbols[i], "name": t.name[i], "sector": sec, "sector_held": bool(sec and sec in held_sectors),
                     "mcap_cr": _v(t.cols["market_cap"][i], 0), "pe": _v(t.cols["pe"][i], 1), "roce_pct": _v(t.cols["roce"][i], 1),
                     "de": _v(t.cols["debt_to_equity"][i], 2), "sales_cagr3_pct": _v(t.cols["sales_cagr_3y"][i], 1)})
    return rows


def build(t, used: List[str], leave_out: Set[str], slug: str) -> dict:
    """The answer for one investor: `used` the holdings the traits come from, `leave_out` the named holdings never listed (the same set when the plan
    shows every holding)."""
    traits, filters = traits_of(t, used)
    held_sectors = sorted({s for s in (sector_of(t, t.pos[x]) for x in used if x in t.pos) if s})
    rows = similar(t, filters, leave_out, set(held_sectors)) if filters else []
    return {"traits": traits, "sectors_held": held_sectors, "count": len(rows), "rows": rows[:MAX_ROWS],
            "screener_link": link_of(filters, slug), "holdings_used": len([x for x in used if x in t.pos])}


# ------------------------------------------------------------------ the investor's holdings
def _held(holdings: List[dict]) -> List[dict]:
    """Named today (1% or more in the latest filing), largest value first."""
    out = [h for h in holdings if (h.get("stakeNow") or 0) > 0 and h.get("status", h.get("move")) != "exited"]
    out.sort(key=lambda h: (-(h.get("valueCr") or -1), h["symbol"]))
    return out


def holdings_of(d: dict, slug: str) -> Optional[Tuple[str, str, List[dict]]]:
    """("tracked" | "name", the investor's name, named holdings) for a tracked investor's key or a filed name's key; None when unknown."""
    from .superinvestors import _pick
    built, _use, _info = _pick(d, None)
    inv = (built.get("investors") or {}).get(slug)
    if inv is not None:
        return "tracked", inv["name"], _held(inv.get("holdings") or [])
    inv = (d.get("investors") or {}).get(slug)
    if inv is not None:
        return "name", inv["name"], _held(inv.get("holdings") or [])
    return None


def visible(kind: str, held: List[dict], ctx) -> Optional[List[str]]:
    """The holdings this caller's plan shows: every one for Gold and administrators; the three largest of a filed name for other plans (the All named
    holders list shows those); none of a tracked investor's (Gold only), None meaning plan_required."""
    from .superinvestors import _allowed
    if _allowed(ctx):
        return [h["symbol"] for h in held]
    if kind == "name":
        return [h["symbol"] for h in held[:3]]
    return None


async def excluded(request: Request, slug: str) -> Set[str]:
    """For the Stock screener's `not_held_by`: the named holdings the traits panel leaves out for this caller (empty when the part is not shown)."""
    ctx = await current(request)
    if not slug or await shown_to(request, ctx) is None:
        return set()
    from .superinvestors import data
    found = holdings_of(await data(request.app), slug.lower()[:200])
    if not found:
        return set()
    seen = visible(found[0], found[2], ctx)
    return set(seen or [])


def _month(asof: Optional[str]) -> Optional[str]:
    from .superinvestors_tracked import period_key
    if not asof:
        return None
    y, m = period_key(asof)
    return f"{y:04d}-{m:02d}" if y and m else None


_cache: Dict[tuple, bytes] = {}
from .bytecap import Budget, exact_size  # noqa: E402
_budget = Budget("p2_traits", 8)   # 22 Dec 2026: also a byte cap (finlit/bytecap.py), CACHE_CAP_P2_TRAITS_MB; the oldest bodies go first


def _reply(body: Any, status: int = 200) -> Response:
    raw = body if isinstance(body, bytes) else jsonx.dumps(body)
    return Response(content=raw, status_code=status, media_type="application/json", headers=PRIVATE)


@router.get("/api/superinvestors/traits/status")
async def status(request: Request) -> Response:
    who = await shown_to(request)
    return _reply({"on": who is not None, "adminOnly": who == "admin"})


@router.get("/api/superinvestors/{slug}/traits")
async def traits(request: Request, slug: str) -> Response:
    ctx = await current(request)
    if await shown_to(request, ctx) is None:
        return _reply({"status": "not_found", "detail": "Not available."}, 404)
    from .screener.data import get_table
    from .superinvestors import PLAN, PLAN_DETAIL, data
    key = slug.lower()[:200]
    d = await data(request.app)
    found = holdings_of(d, key)
    if not found:
        return _reply({"status": "not_found", "detail": "No investor by that name in the stored filings."}, 404)
    kind, name, held = found
    used = visible(kind, held, ctx)
    if used is None:
        return _reply({"status": "plan_required", "detail": PLAN_DETAIL, "plan": PLAN}, 403)
    t = await get_table(request.app.state.store)
    ck = (key, tuple(used), t.loaded, d.get("builtAt"), d.get("asOf"))
    hit = _cache.get(ck)
    if hit is None:
        body = build(t, used, set(used), key)
        prices = (getattr(t, "sig", None) or {}).get("lat") or d.get("pricesAt")
        body = {"investor": {"key": key, "name": name, "kind": kind}, "as_of_filings": _month(d.get("asOf")), "as_of_prices": str(prices)[:10] if prices else None,
                "plan_view": "all" if len(used) == len(held) else "largest_three", "named_holdings": len(held), **body}
        hit = jsonx.dumps(body)
        if len(_cache) > 400:
            _cache.clear()
        _cache[ck] = hit
        _budget.record(_cache, ck, exact_size(hit))
    return _reply(hit)
