"""Alert and notification endpoints for signed-in members. Plan limits and metric access are enforced here, not in the browser."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field, field_validator

from . import alertengine as eng
from . import filingalerts as fa
from . import wake
from .alerts2.copyold import forget as alerts2_forget
from .auth.routes import NO_STORE, SYMBOL, Ctx, fail, limit, secure_ctx
from .auth.entitlements import part_of

router = APIRouter(prefix="/api")


class AlertIn(BaseModel):
    symbol: str = Field(default="", max_length=24)
    metric: str = Field(max_length=40)
    op: Literal["above", "below", "event"]
    value: Optional[float] = Field(default=None, ge=-1e9, le=1e12)
    keyword: Optional[str] = Field(default=None, max_length=40)
    channels: List[str] = Field(default_factory=lambda: ["app"], max_length=4)
    repeat: Literal["once", "every"] = "once"
    note: Optional[str] = Field(default=None, max_length=140)
    # task #272: "Applies to: A list" (filingalerts.LIST_REF) and the Discover kinds of a discover_filing alert; digest = one summary a day
    list: Optional[str] = Field(default=None, max_length=48)
    kinds: Optional[List[str]] = Field(default=None, max_length=8)
    digest: bool = False

    @field_validator("symbol")
    @classmethod
    def _sym(cls, v: str) -> str:
        v = v.strip().upper()
        if v and not SYMBOL.match(v):
            raise ValueError("bad symbol")
        return v


class AlertPatch(BaseModel):
    status: Optional[Literal["active", "paused"]] = None
    value: Optional[float] = Field(default=None, ge=-1e9, le=1e12)
    channels: Optional[List[str]] = Field(default=None, max_length=4)
    repeat: Optional[Literal["once", "every"]] = None
    note: Optional[str] = Field(default=None, max_length=140)


def alert_json(r: Any) -> Dict[str, Any]:
    meta = eng.METRICS.get(r["metric"], {})
    return {"id": str(r["id"]), "symbol": r["symbol"], "metric": r["metric"], "label": meta.get("label", r["metric"]), "unit": meta.get("unit", ""), "op": r["op"],
            "value": float(r["value"]) if r["value"] is not None else None, "keyword": r["keyword"], "channels": list(r["channels"]), "repeat": r["repeat"],
            "status": r["status"], "note": r["note"], "lastValue": float(r["last_value"]) if r["last_value"] is not None and r["op"] != "event" else None,
            "met": r["met"], "lastCheckedAt": r["last_checked"].isoformat() if r["last_checked"] else None,
            "lastFiredAt": r["last_fired_at"].isoformat() if r["last_fired_at"] else None, "firedCount": r["fired_count"], "createdAt": r["created_at"].isoformat(),
            "list": r["list_ref"], "kinds": list(r["kinds"]) if r["kinds"] else None, "digest": bool(r["digest"]),
            # task #283 PR D: what the one-time conversion changed ({on, was, text}: the page says the alert was converted) and why it paused one
            "converted": _jsonb(r, "converted"), "pausedReason": r["paused_reason"] if "paused_reason" in r.keys() else None,
            "retired": r["metric"] in eng.RETIRED}


def _jsonb(r: Any, col: str) -> Any:
    v = r[col] if col in r.keys() else None
    return json.loads(v) if isinstance(v, str) else v


def plan_text(metric: str) -> str:
    tier = eng.METRICS[metric]["tier"]
    return f"{eng.METRICS[metric]['label']} alerts are part of {part_of(tier)}."


def notification_json(r: Any) -> Dict[str, Any]:
    return {"id": r["id"], "alertId": str(r["alert_id"]) if r["alert_id"] else None, "symbol": r["symbol"], "kind": r["kind"], "title": r["title"], "body": r["body"],
            "link": r["link"], "push": r["push"], "read": r["read_at"] is not None, "createdAt": r["created_at"].isoformat()}


def clean_channels(ch: List[str]) -> List[str]:
    bad = [c for c in ch if c not in eng.CHANNELS]
    if bad:
        raise fail(422, "bad_channel", "Notify via in-app, email, browser or WhatsApp. The mobile app is not available yet.")
    return ["app"] + [c for c in eng.CHANNELS[1:] if c in ch]  # in-app is always on: it is where every alert is kept


def json_response(body: Any, status: int = 200) -> Response:
    return Response(content=json.dumps(body), media_type="application/json", headers=NO_STORE, status_code=status)


@router.get("/alerts")
async def list_alerts(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM alerts WHERE user_id = $1 ORDER BY created_at DESC", ctx.user_id)
        from .screener.basket_log import alert_slots_used   # task #621 part F: saved baskets' alerts that are on, each one of the plan's alerts
        baskets = await alert_slots_used(conn, ctx.user_id)
    return json_response({"alerts": [alert_json(r) for r in rows], "limit": eng.ALERT_LIMITS[ctx.plan], "basketAlerts": baskets})


@router.get("/alerts/value")
async def alert_value(request: Request, symbol: str = Query(max_length=24), metric: str = Query(max_length=40), ctx: Ctx = Depends(secure_ctx)):
    """Where a metric stands right now, so the form can say "currently 31.2" before the member picks a target."""
    symbol = symbol.strip().upper()
    if not SYMBOL.match(symbol) or metric not in eng.METRICS:
        raise fail(422, "bad_request")
    if not eng.allowed(ctx.plan, metric):
        raise fail(403, "plan_required", plan_text(metric), plan=eng.METRICS[metric]["tier"])
    async with request.app.state.store.pool.acquire() as conn:
        v = await eng.current_value(conn, symbol, metric)
    return json_response({"value": v})


@router.get("/alerts/lists")
async def alert_lists(request: Request, ctx: Ctx = Depends(secure_ctx)):
    """Task #272: the lists "Applies to: A list" offers (filingalerts.lists_of), with how many companies each holds. The ETFs' companies (task
    #276) are offered when the member holds ETFs; task #277 adds the companies you own (All my investments' look-through: direct, or 0.1% or more
    through funds and ETFs) once that page has been opened; the funds' own list comes with the MF page (task #275)."""
    async with request.app.state.store.pool.acquire() as conn:
        st = await conn.fetchrow("SELECT watchlist, portfolio, invest_list FROM user_state WHERE user_id = $1", ctx.user_id)
        etf = await fa.etf_list(conn, ctx.user_id)
        mf = await fa.mf_list(conn, ctx.user_id)                                                                 # task #275: the companies inside the funds
    lists = fa.lists_of(st["watchlist"] if st else None, st["portfolio"] if st else None, st["invest_list"] if st else None)
    for fl in (etf, mf):
        if fl:
            lists.insert(next((i for i, x in enumerate(lists) if x["ref"] == "mine"), len(lists)), fl)         # task #276 / #275: before "mine"
    return json_response({"lists": [{"ref": x["ref"], "label": x["label"], "count": len(x["symbols"])} for x in lists], "kinds": fa.KINDS})


PAGE = re.compile(r"^[a-z0-9-]{1,32}$")
VISIT_ROLL_MINUTES = 30


@router.post("/visits/{page}")
async def page_visit(request: Request, page: str, ctx: Ctx = Depends(secure_ctx)):
    """Task #272: the member's last visit to a page, for "Nothing new since your last visit on 12 Nov", the filing chips and the new-order-win notice.
    Returns the visit before this one (null on a first visit). Opening the page again inside 30 minutes keeps the same answer, so a reload or a second
    tab does not wipe what is new."""
    if not PAGE.match(page):
        raise fail(422, "bad_page")
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow(
            "INSERT INTO page_visits (user_id, page) VALUES ($1, $2) ON CONFLICT (user_id, page) DO UPDATE SET "
            "prev_at = CASE WHEN page_visits.seen_at < now() - make_interval(mins => $3) THEN page_visits.seen_at ELSE page_visits.prev_at END, "
            "seen_at = CASE WHEN page_visits.seen_at < now() - make_interval(mins => $3) THEN now() ELSE page_visits.seen_at END RETURNING prev_at",
            ctx.user_id, page, VISIT_ROLL_MINUTES)
    return json_response({"previous": row["prev_at"].isoformat() if row and row["prev_at"] else None})


@router.post("/alerts", status_code=201)
async def create_alert(request: Request, body: AlertIn, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "alertw", ctx.user_id, 60, 600)
    meta = eng.METRICS.get(body.metric)
    if not meta or body.op not in meta["ops"]:
        raise fail(422, "bad_metric", "That condition does not apply to this metric.")
    if body.metric in eng.RETIRED:   # task #283: FinLit Prism is FinLit's only company score
        raise fail(422, "retired_metric", "That score has been retired. Set the alert on the FinLit Prism score instead.")
    if not eng.allowed(ctx.plan, body.metric):
        raise fail(403, "plan_required", plan_text(body.metric), plan=meta["tier"])
    keyword = (body.keyword or "").strip().lower() or None
    if body.metric in eng.FIXED_TARGET:   # "hits the upper circuit" has no number to choose: the target is set here, whatever was sent
        body.value = eng.FIXED_TARGET[body.metric][body.op]
    if body.op == "event":
        if body.metric == "news_keyword" and (keyword is None or len(keyword) < 2):
            raise fail(422, "keyword_required", "Type the word or phrase to watch for (at least 2 characters).")
        if body.metric == "result_soon" and not (body.value and 1 <= body.value <= 60):
            raise fail(422, "bad_value", "Choose between 1 and 60 days.")
    elif body.value is None:
        raise fail(422, "value_required", "Enter the target value.")
    if body.metric != "news_keyword":
        keyword = None
    # task #272: a list alert ("Applies to: A list") is a discover_filing alert on one of the member's lists; it is one alert however long the list is
    list_ref, kinds, digest = None, None, False
    if body.metric == fa.METRIC:
        kinds = [k for k in fa.KINDS if k in set(body.kinds or [])]
        if not kinds:
            raise fail(422, "kinds_required", "Pick at least one kind of filing.")
        digest = bool(body.digest)
        body.value = None
        if body.list:
            if not fa.LIST_REF.match(body.list):
                raise fail(422, "bad_list", "That list could not be found.")
            list_ref = body.list
            body.symbol = ""
    elif body.list:
        raise fail(422, "bad_list", "Only a filing alert can apply to a whole list.")
    if not list_ref and not body.symbol:
        raise fail(422, "symbol_required", "Pick a company.")
    channels = clean_channels(body.channels)
    pool = request.app.state.store.pool
    async with pool.acquire() as conn:
        if list_ref:
            st = await conn.fetchrow("SELECT watchlist, portfolio, invest_list FROM user_state WHERE user_id = $1", ctx.user_id)
            ok = (await fa.fund_list(conn, ctx.user_id, list_ref) if list_ref in ("etf", "mf")   # tasks #276 / #275: the companies inside the ETFs / funds
                  else fa.resolve(st["watchlist"] if st else None, st["portfolio"] if st else None, list_ref, st["invest_list"] if st else None))
            if not ok:
                raise fail(404, "unknown_list", "That list could not be found. Open the page again and retry.")
        elif not await conn.fetchval("SELECT EXISTS(SELECT 1 FROM companies WHERE symbol = $1) OR EXISTS(SELECT 1 FROM scores WHERE symbol = $1)", body.symbol):
            raise fail(404, "unknown_stock", "We could not find that company.")
        if await conn.fetchval("SELECT EXISTS(SELECT 1 FROM alerts WHERE user_id = $1 AND symbol = $2 AND metric = $3 AND op = $4 AND status <> 'done' "
                               "AND value IS NOT DISTINCT FROM $5::numeric AND keyword IS NOT DISTINCT FROM $6 AND list_ref IS NOT DISTINCT FROM $7 "
                               "AND kinds IS NOT DISTINCT FROM $8::text[] AND digest = $9)",
                               ctx.user_id, body.symbol, body.metric, body.op, body.value, keyword, list_ref, kinds, digest):
            raise fail(409, "duplicate", "You already have this alert.")
        cap = eng.ALERT_LIMITS[ctx.plan]
        from .sector_alerts import groups_alerted   # task #333: each sector or industry with a Sector Pulse "Alert me" counts as one alert
        sector_n = groups_alerted(await conn.fetchval("SELECT prefs FROM user_state WHERE user_id = $1", ctx.user_id))
        from .screener.basket_log import alert_slots_used   # task #621 part F: a saved basket's alert that is on counts as one alert
        sector_n += await alert_slots_used(conn, ctx.user_id)
        from .presets.listalerts import count as lists_alerted   # task #621 (pack 01): each ready-made list with "Tell me when this list changes" counts as one alert
        sector_n += await lists_alerted(conn, ctx.user_id)
        from .alerts2.copyold import added as new_alerts   # task #958: alerts added on the new Alerts page count too (none while it is switched off)
        sector_n += await new_alerts(conn, ctx.user_id)
        if await conn.fetchval("SELECT count(*) FROM alerts WHERE user_id = $1 AND status <> 'done'", ctx.user_id) + sector_n >= cap:
            raise fail(403, "plan_limit", f"Your plan includes {cap} alerts at a time. Remove one that has finished, or upgrade.", plan="gold" if ctx.plan == "silver" else "silver")
        met, current, seen = None, None, None
        if body.metric == fa.METRIC:
            seen = await fa.newest_signal(conn)     # only filings Discover sorts from now on count
        elif body.op == "event":
            seen = await eng.newest_feed_id(conn, body.symbol)  # only things published from now on count
        else:
            current = await eng.current_value(conn, body.symbol, body.metric)
            if current is not None:
                met = current >= body.value if body.op == "above" else current <= body.value
            else:
                met = False
        row = await conn.fetchrow(
            "INSERT INTO alerts (user_id, symbol, metric, op, value, keyword, channels, repeat, note, met, last_value, list_ref, kinds, digest) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14) RETURNING *",
            ctx.user_id, body.symbol, body.metric, body.op, body.value, keyword, channels, "every" if list_ref else body.repeat, (body.note or "").strip() or None, met,
            current if current is not None else seen, list_ref, kinds, digest)
    await wake.set_alerts_flag(request.app.state.store.redis, True)   # an alert exists: the market-hours check must run (the next DB window corrects a false alarm)
    out = alert_json(row)
    out["alreadyMet"] = bool(met) if body.op != "event" else False
    out["current"] = current
    return json_response(out, 201)


@router.patch("/alerts/{aid}")
async def patch_alert(request: Request, aid: str, body: AlertPatch, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "alertw", ctx.user_id, 60, 600)
    fields = body.model_dump(exclude_unset=True)
    if not fields:
        raise fail(422, "nothing_to_change")
    if "channels" in fields:
        fields["channels"] = clean_channels(fields["channels"] or [])
    async with request.app.state.store.pool.acquire() as conn:
        a = await conn.fetchrow("SELECT * FROM alerts WHERE id::text = $1 AND user_id = $2", aid, ctx.user_id)
        if not a:
            raise fail(404, "not_found")
        if "value" in fields and a["metric"] in eng.FIXED_TARGET:
            raise fail(422, "bad_value", "This alert has no target value to change.")
        if a["metric"] in eng.RETIRED and (fields.get("status") == "active" or "value" in fields):   # task #283: kept paused, with its reason
            raise fail(422, "retired_metric", "This alert watched a retired score, so it stays paused. Delete it, or set a new alert on the FinLit Prism score.")
        sets, args = [], []
        for k, v in fields.items():
            args.append(v)
            sets.append(f"{k} = ${len(args) + 2}")  # nosec B608 - names come from the AlertPatch model, never from the request
        if fields.get("status") == "active" or "value" in fields:
            sets.append("met = NULL")  # re-learn which side of the target we are on, so resuming never fires by itself
        if fields.get("status") == "active" and a["status"] == "done":
            sets.append("fired_count = 0")
        row = await conn.fetchrow(f"UPDATE alerts SET {', '.join(sets)} WHERE id = $1 AND user_id = $2 RETURNING *", a["id"], ctx.user_id, *args)  # nosec B608
        if row["op"] != "event" and row["met"] is None:
            cur = await eng.current_value(conn, row["symbol"], row["metric"])
            met = None if cur is None else (cur >= float(row["value"]) if row["op"] == "above" else cur <= float(row["value"]))
            row = await conn.fetchrow("UPDATE alerts SET met = $2, last_value = $3 WHERE id = $1 RETURNING *", row["id"], bool(met), cur)
        await alerts2_forget(conn, row["id"])   # task #958: its copy on the new Alerts page is made again from what it says now
    return json_response(alert_json(row))


@router.delete("/alerts/{aid}")
async def delete_alert(request: Request, aid: str, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        gone = await conn.fetchval("DELETE FROM alerts WHERE id::text = $1 AND user_id = $2 RETURNING id", aid, ctx.user_id)
        if gone:
            await alerts2_forget(conn, gone)   # task #958: and its copy on the new Alerts page
    if not gone:
        raise fail(404, "not_found")
    return json_response({"status": "deleted"})


def previewing(ctx: Ctx) -> bool:
    """Task #631 M1 (UI/UX audit, 9 Dec 2026: "Internal job alerts ('FinLit job failing: concalls') appear as a pop-up on every page and fill the
    bell", seen while "Previewing the Platinum plan: the site shows exactly what a Platinum member sees"): job and data-health alerts go only to
    administrators (jobs/alerts.py, kind 'system'); a member never gets one. While an administrator previews a plan the bell, its pop-up, "mark all
    read" and "clear" leave them out, as a member would see it. Without a preview the administrator's bell is unchanged."""
    return bool((ctx.extra or {}).get("view_as"))


@router.get("/notifications")
async def list_notifications(request: Request, limit_: int = Query(30, alias="limit", ge=1, le=100), before: Optional[int] = Query(None, ge=0), unread: bool = False,
                             kind: Optional[str] = Query(None, pattern=r"^[a-z_]{1,20}$"), ctx: Ctx = Depends(secure_ctx)):
    """`kind` (task #616 rework, 11 Dec 2026): only that kind, and the unread count of that kind (the dashboard's Alerts section asks for kind=alert, so
    newer screen or system notices never push its alerts out of the list, and its count is the alerts' own). Without it, every kind, as before."""
    pv = previewing(ctx)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM notifications WHERE user_id = $1 AND (NOT $2 OR kind <> 'system') AND ($3::bigint IS NULL OR id < $3) AND (NOT $4 OR read_at IS NULL) "
                                "AND ($6::text IS NULL OR kind = $6) ORDER BY id DESC LIMIT $5", ctx.user_id, pv, before, unread, limit_, kind)
        count = await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1 AND (NOT $2 OR kind <> 'system') AND read_at IS NULL AND ($3::text IS NULL OR kind = $3)",
                                    ctx.user_id, pv, kind)
    return json_response({"notifications": [notification_json(r) for r in rows], "unread": count})


class ReadIn(BaseModel):
    ids: Optional[List[int]] = Field(default=None, max_length=200)


@router.post("/notifications/read")
async def mark_read(request: Request, body: ReadIn, ctx: Ctx = Depends(secure_ctx)):
    pv = previewing(ctx)
    async with request.app.state.store.pool.acquire() as conn:
        if body.ids is None:
            await conn.execute("UPDATE notifications SET read_at = now() WHERE user_id = $1 AND (NOT $2 OR kind <> 'system') AND read_at IS NULL", ctx.user_id, pv)
        else:
            await conn.execute("UPDATE notifications SET read_at = now() WHERE user_id = $1 AND (NOT $2 OR kind <> 'system') AND id = ANY($3::bigint[]) AND read_at IS NULL", ctx.user_id, pv, body.ids)
        count = await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1 AND (NOT $2 OR kind <> 'system') AND read_at IS NULL", ctx.user_id, pv)
    return json_response({"unread": count})


@router.delete("/notifications")
async def clear_notifications(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM notifications WHERE user_id = $1 AND (NOT $2 OR kind <> 'system')", ctx.user_id, previewing(ctx))   # a preview keeps the job alerts
    return json_response({"unread": 0})
