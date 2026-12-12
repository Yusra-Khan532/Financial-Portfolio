"""GET /api/screener/selfcheck: the 12 Nov acceptance checks of the screens (live_check.py C1 to C7), run inside the server on the lists it serves, so they can be
checked on the live site without a Gold account. Only pass or fail, how many screens fail and their ids come out: never a company, a price or a score.
The answer is kept five minutes."""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date
from typing import Any, Dict, List

from fastapi import APIRouter, Request, Response

from ..auth.routes import NO_STORE
from . import engine, history as hist_mod, patterns as pat_mod, service
from .registry import ALL

router = APIRouter(prefix="/api/screener/selfcheck")
KEY = "presets:selfcheck:v2"
TTL = 300
# the same words live_check.py treats as model detail in a screen's texts
# (task #555: a rupee amount, "priced ₹30 or more", is a plain rule like "Rs 1,000 Cr or more", not model detail;
#  task #659: the Prism score a list asks for, "a Prism score of 55 or more", is said on the card in the pack's own words, and so are the places an industry climbed)
LEAK = re.compile(r"cut-?off|percentile|weighted|\bfrom \d+ to \d+\b|view is -?\d+ or more|(?<!₹)(?<!score of )\b\d+ or more\b(?! ?(Cr|crore|%|companies|years|quarters|sessions|days|places))", re.I)


def _check(cid: str, name: str, failing: List[str]) -> Dict[str, Any]:
    return {"id": cid, "name": name, "ok": not failing, "failing": len(failing), "examples": failing[:6]}


async def run(request: Request) -> Dict[str, Any]:
    """C1 to C7 over every live screen of both pages, with its default options."""
    from .api import _body          # the very function the screen pages are served by
    served = [p for p in ALL if p.status == "live" and p.kind != "gainers"]
    store = request.app.state.store
    not_server = [p.id for p in served if p.kind == "quickview"]
    n_uni = 0
    try:
        from ..screener.data import get_table
        n_uni = (await get_table(store)).n
    except Exception:
        pass
    cnt_bad: List[str] = []; no_add: List[str] = []; no_bench: List[str] = []; leftout: List[str] = []; leaks: List[str] = []
    asofs = set()
    for p in served:
        if p.kind == "quickview":
            continue
        active = [c.id for c in p.chips if c.default]
        try:
            card = await service.read_cached(store, p.id, engine.chip_key(active))
            body = await _body(request, p, active)
        except Exception as exc:
            cnt_bad.append(f"{p.id}: {type(exc).__name__}")
            continue
        rows = body.get("exportRows") or body.get("rows") or []
        if not p.fresh_sectors:     # task #555 (SPEC B3): a list held back for an old sector reading keeps its own date on purpose ("List as on")
            asofs.add(body.get("asOf"))
        if card is not None and card.get("count") != body.get("count"):
            cnt_bad.append(f"{p.id}: card {card.get('count')} vs served {body.get('count')}")
        if p.kind not in ("themes",):
            miss = sum(1 for r in rows if not r.get("added_on"))
            if miss:
                no_add.append(f"{p.id}: {miss}/{len(rows)}")
        nb = sum(1 for r in rows if r.get("since_added_pct") is not None and r.get("bench_since_added_pct") is None)
        if nb:
            no_bench.append(f"{p.id}: {nb}")
        lo = body.get("leftOutCount") or 0
        if n_uni and lo > 0.02 * n_uni:
            leftout.append(f"{p.id}: {lo}")
        texts = [body.get("rankScoreNote") or ""] + list(body.get("howItWorks") or []) + [c.description for c in p.chips]
        hit = sorted({m.group(0) for t in texts for m in [LEAK.search(t or "")] if m})
        if hit:
            leaks.append(f"{p.id}: {hit}")
    checks = [
        _check("C1", "Every live screen is served by the API", not_server),
        _check("C2", "Served list = stored list (card count equals served count)", cnt_bad),
        _check("C3", "Every served row has Added", no_add),
        _check("C4", "NIFTY 500 change filled wherever Since added is", no_bench),
        _check("C5", "One build: every screen carries the same asOf", [] if len({a for a in asofs if a}) <= 1 else sorted(a for a in asofs if a)),
        _check("C6", "Pattern scans covered the whole market (left out under 2%)", leftout),
        _check("C7", "No model detail in screen texts", leaks),
        _check("C8", "The lists are on the newest complete session in the exchange candles", await _behind(store, asofs)),
    ]
    return {"screens": len(served), "asOf": sorted(a for a in asofs if a), "checks": checks, "passed": sum(1 for c in checks if c["ok"]), "of": len(checks),
            "diagnostics": await diagnostics(store)}


async def _behind(store, asofs) -> List[str]:
    """C8 (26 Nov 2026): the lists' day against the newest complete candle session (the day a rebuild now would carry). Every screen said "after the
    23 Nov close" on 26 Nov while C1 to C7 all passed; this is the check that would have failed."""
    from datetime import datetime, timezone
    from ..prism_candles import expected_session
    from . import listday
    try:
        async with store.pool.acquire() as conn:
            newest = await listday.newest_day(conn, expected_session(datetime.now(timezone.utc)))
    except Exception as exc:
        return [f"candles not read: {type(exc).__name__}"]
    days = sorted(str(a)[:10] for a in asofs if a)
    if newest is None or not days:
        return []
    return [f"lists on {d}, candles complete to {newest.isoformat()}" for d in days if d < newest.isoformat()]


LAST_RUN_KEYS = ("asOf", "patternsAsOf", "finishedAt", "results", "benchReady", "patternsHeld", "patternCoverage", "patternsChecked", "patternsLeftOut", "patternsSuspended", "patternsError",
                 "historyScreens", "spellsOpened", "spellsClosed", "historyError", "closesRepaired")


async def diagnostics(store) -> Dict[str, Any]:
    """Why a check fails, in counts and dates only: the NIFTY 500 closes on hand (C4), the saved pattern run and how old the left-out companies' candles are (C6),
    and the last nightly run's own summary. Each part has its own guard."""
    out: Dict[str, Any] = {}
    try:
        bench = await hist_mod._bench(store, date.today())
        out["nifty500"] = {"days": len(bench), "first": min(bench) if bench else None, "last": max(bench) if bench else None}
    except Exception as exc:
        out["nifty500"] = {"error": type(exc).__name__}
    try:
        run = await pat_mod.load(store) or {}
        lo = run.get("left_out") or []
        ends = Counter((re.search(r"candles end (\d+ \w+)", str(r[1] if isinstance(r, (list, tuple)) and len(r) > 1 else r)) or [None, "?"])[1] for r in lo)
        out["patterns"] = {"asOf": run.get("as_of"), "checked": run.get("checked"), "leftOut": len(lo), "suspended": run.get("suspended"),
                           "candlesEnd": dict(ends.most_common(8))}
    except Exception as exc:
        out["patterns"] = {"error": type(exc).__name__}
    try:
        async with store.pool.acquire() as conn:
            v = await conn.fetchval("SELECT value FROM preset_meta WHERE key = 'last_run'")
        last = (json.loads(v) if isinstance(v, str) else v) or {}
        out["lastRun"] = {k: last[k] for k in LAST_RUN_KEYS if k in last} or None
        if last.get("failed"):
            out["lastRun"]["failed"] = len(last["failed"])
    except Exception as exc:
        out["lastRun"] = {"error": type(exc).__name__}
    return out


@router.get("")
async def selfcheck(request: Request):
    store = request.app.state.store
    try:
        hit = await store.redis.get(KEY)
        if hit:
            return Response(content=hit, media_type="application/json", headers=NO_STORE)
    except Exception:
        pass
    out = json.dumps(await run(request), default=str)
    try:
        await store.redis.set(KEY, out, ex=TTL)
    except Exception:
        pass
    return Response(content=out, media_type="application/json", headers=NO_STORE)
