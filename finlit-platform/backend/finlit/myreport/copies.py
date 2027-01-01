"""The month-end copies of My investments report (task #957): made once by the job report-copies, never changed, cut to the member's plan on reading.

  make(app, user_id, plan, month)   one member's copy for a month; False when it is there already or fewer than five holdings have a value
  run(app, ...)                     the job: every member with a portfolio plan, one at a time, those done skipped, stops at its limit
  listed / read / remove            the member's own copies
  marks(answer, before)             each score's value in the copy before (`was`), for the ▲ ▼ marks

A member's holdings are never logged.
"""
from __future__ import annotations

import gzip
import json
import logging
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence

from ..auth.entitlements import AREAS
from . import build
from . import sentences as say

log = logging.getLogger("finlit.myreport")
FLAG = "my_report"
READY_BY = (7, 30)         # from this time the copies go on with the NAVs that are there; the dates are in as_of

MEMBERS_SQL = """
SELECT u.id, u.plan, COALESCE(s.prefs, '{}'::jsonb) AS prefs
FROM users u LEFT JOIN user_state s ON s.user_id = u.id
WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND ((u.plan = ANY($2::text[]) AND (u.plan_until IS NULL OR u.plan_until > now())) OR u.role = 'admin')
  AND ($3::boolean OR u.role = 'admin') AND NOT EXISTS (SELECT 1 FROM report_copies c WHERE c.user_id = u.id AND c.month = $1)
  AND (SELECT count(DISTINCT h->>'symbol') FROM jsonb_array_elements(CASE WHEN jsonb_typeof(s.portfolio->'holdings') = 'array' THEN s.portfolio->'holdings' ELSE '[]'::jsonb END) h)
    + (SELECT count(DISTINCT m.code) FROM mf_holdings m WHERE m.user_id = u.id) + (SELECT count(*) FROM etf_holdings e WHERE e.user_id = u.id) >= 5
ORDER BY u.id"""


def _obj(v: Any) -> Dict[str, Any]:
    v = json.loads(v) if isinstance(v, (str, bytes)) else v
    return v if isinstance(v, dict) else {}


def last_month(today: date) -> date:
    """The 1st of the month before `today`'s."""
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


def month_end(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def scores_of(views: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Every score of a copy by its name or code (the shares' view alone carries the portfolio score)."""
    out: Dict[str, Dict[str, Any]] = {"scores": {}, "rows": {}}
    for a in views.values():
        for x in (a.get("full") or {}).get("scores") or []:
            if x["key"] in ("portfolio", "strength", "spread", "funds"):
                out["scores"][x["key"]] = x["v"]
        for x in (a.get("all") or {}).get("rows") or []:
            v = x.get("pr") if x["k"] == "Share" else x.get("sc")
            if v is not None:
                out["rows"][str(x.get("s") or x.get("c"))] = v
    return out


def marks(a: Dict[str, Any], before: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """`was`: the same score in the copy before, where both have one. The page prints ▲ 1, ▼ 3 or "same"."""
    if not before:
        return a
    b = before["scores"]
    for x in (a.get("full") or {}).get("scores") or []:
        if (b.get("scores") or {}).get(x["key"]) is not None:
            x["was"] = b["scores"][x["key"]]
    for x in (a.get("all") or {}).get("rows") or []:
        w = (b.get("rows") or {}).get(str(x.get("s") or x.get("c")))
        if w is not None and ("pr" in x or "sc" in x):
            x["was"] = w
    return a


# ------------------------------------------------------------------------------------------------ the member's own

def view_in(views: Sequence[str], view: str) -> Optional[str]:
    """Which of a copy's views a plan opens. A plan with everything opens the only one there is when the lists held one kind that month."""
    return view if view in views else next(iter(views), None) if view == "all" else None


AS_OF = {"all": ("shares", "etfs", "funds"), "eq": ("shares",), "fd": ("etfs", "funds")}


async def listed(conn, user_id: str, view: str) -> List[Dict[str, Any]]:
    """The copies this plan can open, newest first, each with the latest price day of the part it opens."""
    rows = await conn.fetch("SELECT month, as_of, scores FROM report_copies WHERE user_id = $1 ORDER BY month DESC", user_id)
    out = []
    for r in rows:
        d = _obj(r["as_of"])
        v = view_in(d.get("views") or [], view)
        if v:
            out.append({"month": r["month"].isoformat()[:7], "asOf": latest(d, v), "scores": _obj(r["scores"])})
    return out


def latest(as_of: Dict[str, Any], view: str) -> Optional[str]:
    return max((as_of[k] for k in AS_OF[view] if as_of.get(k)), default=None)


async def read(conn, user_id: str, month: date, view: str, gold: bool) -> Optional[Dict[str, Any]]:
    """The copy as it was that day, in the view this plan opens. None: no copy, or none of this view (a copy of shares only, read with a funds plan)."""
    r = await conn.fetchrow("SELECT body FROM report_copies WHERE user_id = $1 AND month = $2", user_id, month)
    if r is None:
        return None
    views = json.loads(gzip.decompress(bytes(r["body"])))["views"]
    v = view_in(list(views), view)
    return build.cut(views[v], gold) if v else None


async def remove(conn, user_id: str) -> int:
    return len(await conn.fetch("DELETE FROM report_copies WHERE user_id = $1 RETURNING month", user_id))


# ------------------------------------------------------------------------------------------------ making them

async def make(app, user_id: str, plan: str, month: date) -> Optional[Dict[str, Any]]:
    """One member's copy of a month, written once. Made with every right, in each view a plan could open. None: too few holdings with a value. `asOf` is for
    the member's own plan: None when it opens no part of this copy (four funds and three shares, read with the shares' plan)."""
    end = month_end(month)
    async with app.state.store.pool.acquire() as conn:
        shares, funds = await build.has_kinds(conn, user_id)
    main = build.view_of(True, True, shares, funds) or "eq"
    first = await build.report(app, user_id, main, True, upto=end)
    if not first["ready"]:
        return None
    views = {main: first}
    if main == "all":
        for v in ("eq", "fd"):
            a = await build.report(app, user_id, v, True, upto=end)
            if a["ready"]:
                views[v] = a
    as_of = {**{k: first["dates"].get(k) for k in ("shares", "etfs", "funds", "files")}, "views": sorted(views)}
    body = gzip.compress(json.dumps({"views": views}, separators=(",", ":"), ensure_ascii=False, default=float).encode(), 9)
    async with app.state.store.pool.acquire() as conn:
        new = await conn.fetchval("INSERT INTO report_copies (user_id, month, as_of, plan, scores, body, version) VALUES ($1,$2,$3::jsonb,$4,$5::jsonb,$6,$7) "
                                  "ON CONFLICT (user_id, month) DO NOTHING RETURNING 1", user_id, month, json.dumps(as_of), plan, json.dumps(scores_of(views)), body, build.VERSION)
    areas = AREAS.get(plan) or {"eq", "mf"}                       # no portfolio plan and still here: an administrator, who sees every part
    v = view_in(list(views), build.view_of("eq" in areas, "mf" in areas, True, True) or "all")
    return {"opens": v is not None, "asOf": {k: as_of[k] for k in AS_OF[v] if as_of.get(k)} if v else {}, "bytes": len(body), "new": bool(new)}


async def navs_in(conn, end: date) -> bool:
    """The NAVs of the month's last trading day are stored."""
    last = await conn.fetchval("SELECT max(day) FROM daily_candles WHERE day <= $1 AND day > $1 - 15", end)
    nav = await conn.fetchval("SELECT max(nav_date) FROM mf_schemes WHERE active")
    return last is None or (nav is not None and nav >= last)


async def run(app, now: Optional[datetime] = None, max_minutes: float = 15.0, clock=time.monotonic) -> Dict[str, Any]:
    """The job. Counts only in what it returns: no member, no holding."""
    t0 = clock()
    now = now or datetime.now(build.IST)
    month = last_month(now.date())
    out: Dict[str, Any] = {"month": month.isoformat()[:7], "due": 0, "made": 0, "few": 0, "failed": 0, "bytes": 0}
    plans = sorted(k for k, v in AREAS.items() if v)
    async with app.state.store.pool.acquire() as conn:
        everyone = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        if (now.hour, now.minute) < READY_BY and not await navs_in(conn, month_end(month)):
            return {**out, "status": "ok", "waiting": "the NAVs of the last trading day are not in yet"}
        members = await conn.fetch(MEMBERS_SQL, month, plans, everyone)
    out["due"] = len(members)
    for m in members:
        if (clock() - t0) / 60 >= max_minutes:
            out["stopped"] = f"time budget of {max_minutes:g} min used; the next run continues"
            break
        try:
            c = await make(app, str(m["id"]), m["plan"], month)
        except Exception as exc:
            out["failed"] += 1
            log.warning("report-copies: one copy failed: %s", type(exc).__name__)
            continue
        if c is None:
            out["few"] += 1
            continue
        if not c["new"]:
            continue
        out["made"] += 1
        out["bytes"] += c["bytes"]
        if c["opens"] and _obj(m["prefs"]).get("reportNotice") is not False:
            await _tell(app, m["id"], month, c["asOf"])
    out["minutes"] = round((clock() - t0) / 60, 2)
    out["status"] = "partial" if out["failed"] else "ok"
    return out


async def _tell(app, user_id: Any, month: date, as_of: Dict[str, str]) -> None:
    title = f"Your {say.MONTHS[month.month - 1]} report is ready"
    days = sorted(set(as_of.values()))
    body = (f"All prices of {say.day(days[0])}. " if len(days) == 1 else f"Prices of {say.day(days[0])} to {say.day(days[-1])}. " if days else "") + "A copy is kept."
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link, push) VALUES ($1, 'report', $2, $3, $4, false)", user_id, title, body, f"/my-investments/report?copy={month.isoformat()[:7]}")
