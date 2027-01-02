"""Task #921 (internal links, PR B): one page per mutual fund house, /funds/house/<slug>, listing its Direct plan Growth funds, each a link.

Measured 22 Dec 2026: 1,733 of the 1,734 fund pages in the sitemap were linked from no page a crawler could reach. The funds listed here are exactly the
sitemap's (active, Direct plan, Growth option, not an ETF: an ETF has its own page). The largest house had 113 that day, so a house is one page.

One read of names and categories, kept an hour in the process and shared by the server's HTML, the page's data and the list of houses on /funds. No return,
rank or score is in it, and every list is A to Z.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional, Sequence

from fastapi import APIRouter, Request, Response

from . import fundnames, jsonx
from .mf import DISCLAIMER, ETF_OF_SCHEME, TABS, classify

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/mf/houses")

FRESH_S = 3600.0
RETRY_S = 60.0            # after a failed read the older copy is served this long before the next try
SQL = (f"SELECT code, name, amc, category FROM mf_schemes s WHERE active AND plan = 'Direct' AND option_class = 'Growth' AND ({ETF_OF_SCHEME}) IS NULL "  # nosec B608 - a fixed sub-query
       "ORDER BY lower(name), code")
# Task #922: a fund with live plans but no Direct Growth one was linked from no page. One plan of each (Growth before the others, Regular before the rest);
# its page links the fund's other plans.
OTHERS_SQL = (f"SELECT DISTINCT ON (COALESCE(s.family, s.code::text)) s.code, s.name, s.amc, s.category, s.plan, s.option_class, s.option_label FROM mf_schemes s "  # nosec B608 - a fixed sub-query
              "WHERE s.active AND COALESCE(s.family, s.code::text) NOT IN (SELECT COALESCE(g.family, g.code::text) FROM mf_schemes g WHERE g.active AND g.plan = 'Direct' "
              f"AND g.option_class = 'Growth') AND ({ETF_OF_SCHEME}) IS NULL "
              "ORDER BY COALESCE(s.family, s.code::text), (s.option_class = 'Growth') DESC, (s.plan = 'Regular') DESC, s.code")
_lock = asyncio.Lock()


def slug_of(amc: str) -> str:
    """"ICICI Prudential Mutual Fund" -> "icici-prudential"."""
    s = re.sub(r"\bmutual\s+fund\b", " ", unicodedata.normalize("NFKD", amc).encode("ascii", "ignore").decode().lower())
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or re.sub(r"[^a-z0-9]+", "-", amc.lower()).strip("-")


def houses_of(rows: List[Any], others: Sequence[Any] = ()) -> Dict[str, Dict[str, Any]]:
    """slug -> {slug, name, count, groups: [{label, funds: [{code, name, category}]}], others: [the same]}, houses A to Z; the groups in the fund list's own
    tab order. `count` and `groups` are the Direct plan Growth funds; `others` is one plan, named, of each fund that has none."""
    more: Dict[str, List[Dict[str, Any]]] = {}
    for r in others:
        more.setdefault(r["amc"], []).append({"code": int(r["code"]), "name": fundnames.heading(int(r["code"]), dict(r)), "category": classify(r["category"])[2]})
    by: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for r in rows:
        tab, _, label = classify(r["category"])
        by.setdefault(r["amc"], {}).setdefault(tab, []).append({"code": int(r["code"]), "name": " ".join(str(r["name"]).split()), "category": label})
    out: Dict[str, Dict[str, Any]] = {}
    for amc in sorted(by, key=str.lower):
        slug = slug_of(amc)
        if not slug or slug in out:         # two houses never share an address: the later one waits for a name of its own, and the log says so
            log.error("fund house %r has no address of its own (%r)", amc, slug)
            continue
        groups = [{"label": label, "funds": by[amc][key]} for key, label in TABS if by[amc].get(key)]
        out[slug] = {"slug": slug, "name": amc, "count": sum(len(g["funds"]) for g in groups), "groups": groups,
                     "others": sorted(more.get(amc, []), key=lambda f: (f["name"].lower(), f["code"]))}
    return out


async def held(app: Any) -> Dict[str, Dict[str, Any]]:
    """The houses, read once an hour; when a read fails, the older copy. Raises only when there has never been one."""
    kept = getattr(app.state, "fund_houses", None)
    if kept and time.monotonic() < kept["until"]:
        return kept["houses"]
    async with _lock:
        kept = getattr(app.state, "fund_houses", None)
        if kept and time.monotonic() < kept["until"]:
            return kept["houses"]
        try:
            async with app.state.store.pool.acquire() as conn:
                houses = houses_of(await conn.fetch(SQL), await conn.fetch(OTHERS_SQL))
            if not houses and kept:
                raise LookupError("no fund came back")
            wait = FRESH_S if houses else RETRY_S
        except Exception:
            if not kept:
                raise
            log.warning("fund houses not read again; the older list stays", exc_info=True)
            houses, wait = kept["houses"], RETRY_S
        app.state.fund_houses = {"until": time.monotonic() + wait, "houses": houses}
        return houses


async def house_of(app: Any, amc: str) -> Optional[Dict[str, Any]]:
    """The page of a fund's house ({slug, name}), for the link up from the fund; None when it has none or the list is not at hand (never raises)."""
    try:
        h = (await held(app)).get(slug_of(amc or ""))
    except Exception:
        log.warning("fund houses not at hand; the fund page is served without its house", exc_info=True)
        return None
    return {"slug": h["slug"], "name": h["name"]} if h and h["name"] == amc else None


def brief(houses: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{k: h[k] for k in ("slug", "name", "count")} for h in houses.values()]


def _json(body: Any, status: int = 200) -> Response:
    return Response(jsonx.dumps(body), status_code=status, media_type="application/json",
                    headers={"Cache-Control": "public, max-age=600, stale-while-revalidate=3600" if status == 200 else "no-store"})


@router.get("")
async def list_houses(request: Request) -> Response:
    """Every fund house with how many Direct plan Growth funds it has, A to Z. Public."""
    return _json({"houses": brief(await held(request.app)), "disclaimer": DISCLAIMER})


@router.get("/{slug}")
async def one_house(request: Request, slug: str) -> Response:
    """One fund house and its Direct plan Growth funds by type, A to Z. Public."""
    h = (await held(request.app)).get(slug)
    return _json({**h, "disclaimer": DISCLAIMER}) if h else _json({"status": "not_found", "detail": "No fund house has this address."}, 404)
