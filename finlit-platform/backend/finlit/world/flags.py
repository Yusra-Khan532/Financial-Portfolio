"""The Global Desk's release switches (Part 16, task #645, docs/WORLD.md D106-D107).

Stored like the `world_desk` switch: one row each of feature_flags (migration 214 adds them, off), turned on by the owner in the Console (Data health
> Feature switches, and Console > World health > Release switches, each with a plain line of what it releases; PUT /api/admin/features/{name}),
read at most every 20 seconds. While a switch is off, what it gates is left out of the answers for everyone but administrators (who see it, so it
can be checked on the live site first), the same rule as every other feature switch. The state of each is in /api/jobs/status (`worldFlags`) and
Console > World health.

    world_company_stats   company-level statistics: Part 14a's per-company betas (GET /api/world/betas?entity=stock:...), Part 14b's company rows
                          (the pooled "named companies" figures and each company's own event figures in GET /api/world/events), and the company
                          rows of the statistics parts still to come (14, 15 and 18). Not Part 15's "companies with disclosed exposure" or Part
                          13's exposure page: those are facts each company disclosed, cited to its filing, not statistics (D106).
    world_alerts          alert wording (Part 19, not built yet): alerts_released() is the check Part 19 calls before it sends or shows an alert,
                          and its text passes world/wording.py's "alert" profile (alert_problems()).
    world_public_metrics  a new public metric: today Part 15's scores of the impact engine v2 on the gold set (event types, entity links after v2,
                          impact cards) on /world/methodology and in /api/world/methodology; any later public figure joins it. It never hides
                          what was already public: the world markets screen, the gauges, Part 12's three gold-set scores, the sources (D107).
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Request

from ..auth.service import current
from . import wording

COMPANY_STATS = "world_company_stats"
ALERTS = "world_alerts"
PUBLIC_METRICS = "world_public_metrics"
DESK = "world_desk"
NAMES = (COMPANY_STATS, ALERTS, PUBLIC_METRICS)

# What each switch releases, in plain words (the Console prints these beside the toggle).
RELEASES: Dict[str, Dict[str, str]] = {
    DESK: {"label": "Global Desk for members",
           "releases": "The World menu and the desk's pages for members: the desk, story pages, drivers, the calendar and the desk's answers. The "
                       "Sources, Markets, Gauges and Methodology pages are public whatever this switch says."},
    COMPANY_STATS: {"label": "Company-level statistics",
                    "releases": "Statistics about single companies: each company's co-movement with world series (betas) and its own event-study "
                                "figures, and the pooled figures of named companies. Sector figures are shown without it. Companies' disclosed "
                                "exposure (quoted from their filings) is not a statistic and is not behind this switch."},
    ALERTS: {"label": "Global Desk alerts",
             "releases": "Alerts from the Global Desk (saved feeds, exposure digests; Part 19). Nothing is sent or shown before this is on, and "
                         "every alert's words are checked against the desk's no-advice rules first."},
    PUBLIC_METRICS: {"label": "New public metrics",
                     "releases": "New figures FinLit publishes about the desk itself: today the impact engine v2's scores on the gold set (event "
                                 "types, entity links, impact cards) on the Methodology page. Figures already public (world markets, gauges, the "
                                 "gold set's three scores) stay public."},
}

_cache: Dict[str, Tuple[float, bool]] = {}
TTL_S = 20


async def public_now(store: Any, name: str) -> bool:
    """Whether the switch is on for everyone. A database that cannot be read counts as off (what it gates stays hidden)."""
    at, on = _cache.get(name, (float("-inf"), False))
    if time.monotonic() - at > TTL_S:
        try:
            async with store.pool.acquire() as conn:
                on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", name))
        except Exception:
            on = False
        _cache[name] = (time.monotonic(), on)
    return on


async def is_admin(request: Request) -> bool:
    try:
        return getattr(await current(request), "role", None) == "admin"
    except Exception:
        return False


async def shown(request: Request, name: str) -> bool:
    """True when this caller sees what the switch gates: the switch is on, or the caller is an administrator."""
    if await public_now(request.app.state.store, name):
        return True
    return await is_admin(request)


async def company_stats_shown(request: Request) -> bool:
    return await shown(request, COMPANY_STATS)


async def public_metrics_shown(request: Request) -> bool:
    return await shown(request, PUBLIC_METRICS)


async def alerts_released(store: Any) -> bool:
    """Part 19's check before it sends or shows an alert to a member: only once the owner has turned world_alerts on. (An administrator's
    preview is Part 19's to decide, with shown(request, ALERTS).)"""
    return await public_now(store, ALERTS)


def alert_problems(text: str) -> List[str]:
    """Part 19's wording check for an alert's text: world/wording.py's "alert" profile (advice, opening calls, forecasts, ranking, calls to act)."""
    return wording.check(text, "alert")


async def for_caller(request: Request) -> Dict[str, Any]:
    """What /api/world/status says about the release switches: each one shown to this caller, and whether only as an administrator."""
    store = request.app.state.store
    on = {n: await public_now(store, n) for n in NAMES}
    admin = False if all(on.values()) else await is_admin(request)
    return {"companyStats": on[COMPANY_STATS] or admin, "alerts": on[ALERTS] or admin, "publicMetrics": on[PUBLIC_METRICS] or admin,
            "adminOnly": sorted(n for n in NAMES if admin and not on[n])}


async def states(pool: Any) -> List[Dict[str, Any]]:
    """Every Global Desk switch with its state, who changed it and when, and what it releases (/api/jobs/status, Console > World health)."""
    rows: Dict[str, Any] = {}
    try:
        async with pool.acquire() as conn:
            rows = {r["name"]: r for r in await conn.fetch(
                "SELECT name, enabled, updated_at, updated_by FROM feature_flags WHERE name = ANY($1::text[])", [DESK, *NAMES])}
    except Exception:
        rows = {}
    out = []
    for n in (DESK, *NAMES):
        r: Optional[Any] = rows.get(n)
        out.append({"name": n, "label": RELEASES[n]["label"], "releases": RELEASES[n]["releases"], "enabled": bool(r and r["enabled"]),
                    "known": r is not None, "updatedAt": r["updated_at"].isoformat() if r and r["updated_at"] else None})
    return out


def reset() -> None:
    """Forget the cached switches (tests, and after an administrator changes one)."""
    _cache.clear()
