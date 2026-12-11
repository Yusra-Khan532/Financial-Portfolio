"""The Global Desk's quality harness on the web (Part 12, docs/WORLD.md D77 to D80, task #637).

Public, free for everyone, cached (this process for a minute, Redis for 5 minutes, dropped when an administrator adds a correction or scores the
gold set):

    GET  /api/world/methodology                     how the desk works, as figures: each lane's promise and its state at the last freshness check,
                                                    the gold set (size, version, labellers, floors, the last score with its time and N) and the
                                                    corrections log (entries not withdrawn).

Console > World health, administrators only (role, sign-in code, Origin and CSRF checked by admin_ctx):

    GET  /api/world/admin/health                    every lane with its detail, the gold-set runs and agreement, the corrections (withdrawn ones
                                                    too), the AI router's counts for today and the offloaded tasks' last results.
    GET  /api/world/admin/gold                      the stories to label. Blind: the first label of a part is shown only once this person has
                                                    saved their own label for it.
    POST /api/world/admin/gold/{story}/label        save this person's label for one part of one story (replaces their own earlier label).
    POST /api/world/admin/gold/check                score the gold set now (the same run as the nightly world-gold job); audited.
    POST /api/world/admin/corrections               add an entry to the corrections log; audited.
    POST /api/world/admin/corrections/{id}/withdraw take an entry added in error off the public page (it stays in the Console); audited.

The AI usage part shows counts only: calls, fallbacks and calls left per provider for its own day, and the calls that ended on the facts-only
result. Key names, key states and model ids stay in Console > AI quotas.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import wording   # Part 16: the desk's one wording module
from ..auth.routes import NO_STORE, Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit
from . import entity_data as ED
from . import gold

log = logging.getLogger("finlit.world.quality_api")
router = APIRouter(prefix="/api/world")

CACHE_KEY = "world:methodology:v1"
CACHE_SECONDS = 300
MEM_SECONDS = 60
HEADERS = {"Cache-Control": "public, max-age=300"}
KINDS = ("story", "item", "driver", "rule", "gauge", "calendar", "market", "source", "page", "other")
KIND_NAME = {"story": "Story", "item": "Item", "driver": "Driver tag", "rule": "Tagging rule", "gauge": "Gauge", "calendar": "Calendar",
             "market": "Market figure", "source": "Source", "page": "Page", "other": "Other"}
_mem: Tuple[float, Optional[dict]] = (0.0, None)
_lock = asyncio.Lock()

# The provider states in words for the usage panel. A missing key reads "not set up": its name stays in Console > AI quotas.
STATE_WORD = {"ready": "Ready", "off": "Switched off", "not-built": "Not built yet", "no-key": "Not set up", "no-model": "No model chosen",
              "exhausted": "Day's calls used", "reserve": "Brief's reserve only", "quota": "Paused by the provider's quota",
              "error": "Paused after errors", "invalid": "Paused after invalid answers"}


def _now() -> datetime:
    """The clock the answers use (tests set their own)."""
    return datetime.now(timezone.utc)


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat(timespec="seconds") if v else None


def _reply(body: Any, status: int = 200, headers: Optional[Dict[str, str]] = None) -> Response:
    return Response(content=jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=headers or NO_STORE)


# ------------------------------------------------------------------------------------------------ the parts
async def freshness_report(store: Any) -> Optional[Dict[str, Any]]:
    """The supervisor's last freshness report (jobs:freshness in Redis, written every few minutes)."""
    redis = getattr(store, "redis", None)
    if redis is None:
        return None
    try:
        raw = await redis.get("jobs:freshness")
    except Exception:   # the report is a convenience; the page says "not checked yet"
        return None
    return jsonx.loads(raw) if raw else None


def lanes(report: Optional[Dict[str, Any]], public_view: bool) -> Dict[str, Any]:
    from ..jobs.freshness import lanes_public
    from .offload.ledger import public
    by_key = {d["key"]: d for d in (report or {}).get("datasets", [])}
    out = []
    for x in lanes_public():
        d = by_key.get(x["key"])
        detail = (d or {}).get("detail") or ""
        out.append({**x, "status": d["status"] if d else None, "actual": d.get("actual") if d else None, "lag": d.get("lag") if d else None,
                    "lagUnit": d.get("lagUnit") if d else None, "detail": (public(detail) if public_view else detail)[:400]})
    return {"checkedAt": (report or {}).get("checkedAt"), "lanes": out}


def corrections_json(rows: List[Any], public_view: bool) -> List[Dict[str, Any]]:
    out = []
    for r in rows:
        if public_view and r["withdrawn_at"] is not None:
            continue
        e = {"id": r["id"], "createdAt": _iso(r["created_at"]), "wrongSince": _iso(r["wrong_since"]), "whatWrong": r["what_wrong"],
             "whatChanged": r["what_changed"], "concernsKind": r["concerns_kind"], "concernsName": KIND_NAME.get(r["concerns_kind"], r["concerns_kind"]),
             "concernsRef": r["concerns_ref"], "concernsUrl": r["concerns_url"], "byName": r["by_name"]}
        if not public_view:
            e.update(withdrawnAt=_iso(r["withdrawn_at"]), withdrawnReason=r["withdrawn_reason"])
        out.append(e)
    return out


async def corrections(conn: Any, public_view: bool, limit: int = 200) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT * FROM world_corrections ORDER BY created_at DESC, id DESC LIMIT $1", limit)
    return corrections_json(list(rows), public_view)


def gold_summary(last: Optional[Dict[str, Any]], stories: List[gold.Story]) -> Dict[str, Any]:
    """The gold set as figures: its size and versions, who labelled it, the floors, the figures CI measured, and the last live score."""
    from .impact import rules_version
    live = None
    if last:
        live = {k: last[k] for k in ("runAt", "goldVersion", "rulesVersion", "taxonomyVersion", "dictionary", "stories", "metrics", "below", "startedBy")}
    return {"version": gold.VERSION, "taxonomyVersion": gold.taxonomy_version(), "rulesVersion": rules_version(), "stories": len(stories),
            "drivers": len(ED.DRIVERS), "labellers": gold.labellers(stories), "floors": gold.FLOORS, "measured": gold.MEASURED, "live": live,
            "india": sum(1 for s in stories if s.india), "withDriver": sum(1 for s in stories if s.drivers)}


async def ai_usage(store: Any, now: datetime, env: Any = None) -> Dict[str, Any]:
    """Counts only, per provider for its own day: calls made, how many ended in a fallback (the provider's quota, an error or an answer the
    checks refused, so the router moved on), the day's cap and what is left; and today's calls that ended on the facts-only result."""
    from ..ai import providers
    from ..ai.quota import IST, Quota
    env = env if env is not None else providers.env_now()
    rows = await providers.load(store.pool)
    q = Quota(getattr(store, "redis", None))
    brief_last = await q.brief_last() if q.redis is not None else None
    items = []
    for r in rows:
        u = await q.usage(r, now, brief_last)
        state, _ = providers.readiness(r, env)
        if state == "ready" and u.get("blocked"):
            state = u["blocked"]["outcome"]
        elif state == "ready" and u.get("cap") and u.get("left") == 0:
            state = "exhausted"
        k = providers.kind_of(r)
        oc = u.get("outcomes") or {}
        items.append({"id": r["id"], "label": r["label"], "kind": k.label if k else r["provider"], "state": state,
                      "stateWord": STATE_WORD.get(state, state.replace("-", " ").capitalize()), "used": u.get("used"),
                      "ok": oc.get("ok"), "fallbacks": (sum(oc.get(x, 0) for x in ("quota", "error", "invalid")) if u.get("counters") else None),
                      "quota": oc.get("quota"), "errors": oc.get("error"), "invalid": oc.get("invalid"), "cap": u.get("cap"), "left": u.get("left"),
                      "day": u.get("day"), "nextReset": u.get("nextReset"), "counters": bool(u.get("counters"))})
    fo = await q.facts_only_today(now) if q.redis is not None else None
    return {"asOf": now.isoformat(timespec="seconds"), "istDay": now.astimezone(IST).date().isoformat(), "providers": items,
            "factsOnly": fo, "factsOnlyTotal": sum(fo.values()) if fo else (0 if fo is not None else None),
            "calls": sum(i["used"] or 0 for i in items), "fallbacks": sum(i["fallbacks"] or 0 for i in items)}


# ------------------------------------------------------------------------------------------------ the public page
async def build(app: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    store = app.state.store
    stories = gold.load()
    async with store.pool.acquire() as conn:
        last = await gold.latest(conn)
        corr = await corrections(conn, public_view=True)
        lbl = await gold.labels(conn)
    # the team's second labels as figures only (how many, and how often they agree with the first); never who wrote them
    second = {"rows": len(lbl), "stories": len({r["story_id"] for r in lbl}), "people": len({r["labellerId"] for r in lbl}),
              "agreement": gold.agreement(stories, lbl)}
    return {"asOf": now.isoformat(timespec="seconds"), "freshness": lanes(await freshness_report(store), public_view=True),
            "gold": {**gold_summary(last, stories), "second": second}, "corrections": corr}


async def forget(store: Any = None) -> None:
    global _mem
    _mem = (0.0, None)
    redis = getattr(store, "redis", None) if store is not None else None
    if redis is not None:
        try:
            await redis.delete(CACHE_KEY)
        except Exception:   # nosec B110 - the copy expires within 5 minutes anyway
            pass


async def data(app: Any) -> Dict[str, Any]:
    global _mem
    if _mem[1] is not None and time.time() - _mem[0] < MEM_SECONDS:
        return _mem[1]
    async with _lock:
        if _mem[1] is not None and time.time() - _mem[0] < MEM_SECONDS:
            return _mem[1]
        redis = getattr(app.state.store, "redis", None)
        raw = None
        try:
            raw = await redis.get(CACHE_KEY) if redis is not None else None
        except Exception:   # the cache is a convenience
            raw = None
        out = jsonx.loads(raw) if raw else await build(app)
        if not raw and redis is not None:
            try:
                await redis.set(CACHE_KEY, jsonx.dumps(out), ex=CACHE_SECONDS)
            except Exception:
                log.warning("world methodology: cache write failed", exc_info=True)
        _mem = (time.time(), out)
        return out


def public_metrics(body: Dict[str, Any], shown: bool, admin_only: bool = False) -> Dict[str, Any]:
    """Part 16 (D107): the gold set's new public metrics, Part 15's scores of the impact engine v2 (event types, links after v2, cards; every
    part of FLOORS that is not one of Part 12's three), only once the world_public_metrics switch is on. Part 12's three scores were public
    before the switch existed and stay public. The shared copy holds everything; this trims it per caller."""
    if shown:
        return {**body, "publicMetrics": {"shown": True, "adminOnly": admin_only}}
    extra = set(gold.FLOORS) - set(gold.FIELDS)
    g = dict(body.get("gold") or {})
    for k in ("floors", "measured"):
        if isinstance(g.get(k), dict):
            g[k] = {f: v for f, v in g[k].items() if f not in extra}
    if isinstance(g.get("live"), dict):
        live = dict(g["live"])
        live["metrics"] = {f: v for f, v in (live.get("metrics") or {}).items() if f not in extra}
        live["below"] = [b for b in live.get("below") or [] if b.split(".")[0] not in extra]
        g["live"] = live
    return {**body, "gold": g, "publicMetrics": {"shown": False, "adminOnly": False}}


@router.get("/methodology")
async def methodology(request: Request) -> Response:
    from . import flags
    if await flags.public_now(request.app.state.store, flags.PUBLIC_METRICS):
        return _reply(public_metrics(await data(request.app), True), headers=HEADERS)
    # switch off: everyone gets the trimmed copy (shareable as before); an administrator the whole one, never stored by a shared cache
    admin = await flags.is_admin(request)
    return _reply(public_metrics(await data(request.app), admin, admin), headers={"Cache-Control": "private, no-store", "Vary": "Cookie"} if admin else HEADERS)


# ------------------------------------------------------------------------------------------------ Console > World health
async def _flag_states(store: Any) -> List[Dict[str, Any]]:
    from .flags import states
    return await states(store.pool)


async def _retention(store: Any) -> Dict[str, Any]:
    from .retention import describe, last
    return {"rules": describe(), "last": await last(store.pool)}


async def health(store: Any, now: datetime, env: Any = None) -> Dict[str, Any]:
    from .offload import ledger
    from .offload.tasks import TASKS
    stories = gold.load()
    async with store.pool.acquire() as conn:
        runs = [gold.run_json(r) for r in await conn.fetch("SELECT * FROM world_gold_runs ORDER BY run_at DESC, id DESC LIMIT 14")]
        corr = await corrections(conn, public_view=False)
        lbl = await gold.labels(conn)
    offload = await ledger.status_rows(store.pool, now)
    titles = {t.name: t.title for t in TASKS.values()}
    for o in offload:
        o["title"] = titles.get(o["name"], o["name"])
    people = sorted({r["labeller"] for r in lbl})
    return {"asOf": now.isoformat(timespec="seconds"), "freshness": lanes(await freshness_report(store), public_view=False),
            "gold": {**gold_summary(runs[0] if runs else None, stories), "runs": [{**r, "misses": None} for r in runs],
                     "misses": runs[0]["misses"] if runs else [], "agreement": gold.agreement(stories, lbl),
                     "secondLabels": {"rows": len(lbl), "people": people, "stories": len({r["story_id"] for r in lbl})}},
            "corrections": corr, "kinds": [{"code": k, "name": KIND_NAME[k]} for k in KINDS],
            "ai": await ai_usage(store, now, env),
            "flags": await _flag_states(store),   # Part 16: the release switches, each with what it releases
            "retention": await _retention(store),  # Part 16: how long the desk's audit rows and run logs are kept, and the last prune
            "offload": [{k: o.get(k) for k in ("name", "title", "runner", "state", "reason", "lastSuccessAt", "ageHours", "slaHours", "late",
                                               "lastStatus", "lastScope", "rows")} for o in offload]}


@router.get("/admin/health")
async def admin_health(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    return _reply(await health(request.app.state.store, _now()))


def _who(ctx: Ctx) -> str:
    return str(ctx.name or ctx.email or ctx.user_id or "admin")[:80]


async def gold_board(conn: Any, user_id: str) -> Dict[str, Any]:
    stories = gold.load()
    lbl = await gold.labels(conn)
    mine: Dict[str, Dict[str, List[str]]] = {}
    others: Dict[str, int] = {}
    for r in lbl:
        if r["labellerId"] == str(user_id):
            mine.setdefault(r["story_id"], {})[r["field"]] = r["value"]
        else:
            others[r["story_id"]] = others.get(r["story_id"], 0) + 1
    out = []
    for s in stories:
        m = mine.get(s.id, {})
        first = {f: sorted(gold._value(s, f)) for f in gold.FIELDS if f in m}   # revealed only after this person's own label
        out.append({"id": s.id, "title": s.title, "indiaOutlet": s.india_outlet, "source": s.source_id, "mine": m, "first": first,
                    "firstBy": {f: s.by[f] for f in first}, "others": others.get(s.id, 0)})
    return {"version": gold.VERSION, "taxonomyVersion": gold.taxonomy_version(), "stories": out,
            "drivers": [{"code": d["code"], "name": d["name"]} for d in ED.DRIVERS], "done": sum(1 for s in out if len(s["mine"]) == len(gold.FIELDS)),
            "agreement": gold.agreement(stories, lbl)}


@router.get("/admin/gold")
async def admin_gold(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    async with request.app.state.store.pool.acquire() as conn:
        return _reply(await gold_board(conn, str(ctx.user_id)))


class LabelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str = Field(max_length=12)
    value: List[str] = Field(default_factory=list, max_length=12)
    note: str = Field(default="", max_length=300)


@router.post("/admin/gold/{story_id}/label")
async def admin_label(story_id: str, body: LabelIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    if story_id not in {s.id for s in gold.load()}:
        raise fail(404, "not_found", "No such story in the gold set.")
    vals = sorted({v.strip() for v in body.value if v and v.strip()})
    async with store.pool.acquire() as conn:
        async def known(eid: str) -> bool:
            return bool(await conn.fetchval("SELECT 1 FROM entities WHERE id = $1", eid))
        ents_ok = {v: await known(v) for v in vals} if body.field == "entities" else {}
        errs = gold.check_value(body.field, vals, [d["code"] for d in ED.DRIVERS], (lambda e: ents_ok.get(e, False)) if body.field == "entities" else None)
        if errs:
            return _reply({"status": "invalid", "detail": "; ".join(errs)}, 422)
        await conn.execute(
            "INSERT INTO world_gold_labels (gold_version, story_id, field, value, labeller_id, labeller, note, labelled_at) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, now()) ON CONFLICT (gold_version, story_id, field, labeller_id) "
            "DO UPDATE SET value = EXCLUDED.value, labeller = EXCLUDED.labeller, note = EXCLUDED.note, labelled_at = now()",
            gold.VERSION, story_id, body.field, vals, str(ctx.user_id), _who(ctx), body.note.strip())
        board = await gold_board(conn, str(ctx.user_id))
    story = next(s for s in board["stories"] if s["id"] == story_id)
    return _reply({"status": "ok", "story": story, "done": board["done"], "agreement": board["agreement"]})


@router.post("/admin/gold/check")
async def admin_gold_check(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    res = await gold.check(store, now=_now(), started_by=f"console:{_who(ctx)}")
    await audit(store.pool, str(ctx.user_id), "world_gold_check", gold.VERSION, ip_of(request), below=res["below"], run=res["run"])
    await forget(store)
    return _reply({"result": res, **(await health(store, _now()))})


class CorrectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    whatWrong: str = Field(min_length=8, max_length=600)
    whatChanged: str = Field(min_length=8, max_length=600)
    concernsKind: str = Field(max_length=12)
    concernsRef: str = Field(default="", max_length=120)
    concernsUrl: str = Field(default="", max_length=400)
    wrongSince: Optional[datetime] = None
    byName: str = Field(default="", max_length=80)


def correction_problems(body: CorrectionIn, now: datetime) -> List[str]:
    """What is wrong with a new entry (empty when it is sound): the kind, the link (a FinLit path or an https address), the time it was wrong
    from (not in the future), and FinLit's own words (they describe, never advise)."""
    out: List[str] = []
    if body.concernsKind not in KINDS:
        out.append(f"The kind is one of: {', '.join(KINDS)}.")
    url = body.concernsUrl.strip()
    if url:
        p = urlparse(url)
        if url.startswith("/"):
            if url.startswith("//") or p.netloc:
                out.append("A FinLit link starts with a single / (for example /world/sources).")
        elif p.scheme != "https" or not p.hostname:
            out.append("A link is a FinLit path (/world/...) or an https:// address.")
    if body.wrongSince is not None:
        ws = body.wrongSince if body.wrongSince.tzinfo else body.wrongSince.replace(tzinfo=timezone.utc)
        if ws > now:
            out.append("The time it was wrong from cannot be in the future.")
    for label, text in (("What was wrong", body.whatWrong), ("What changed", body.whatChanged)):
        bad = wording.check(text, "desk")
        if bad:
            out.append(f"{label} reads as advice ({', '.join(bad[:3])}); describe what happened instead.")
    return out


@router.post("/admin/corrections")
async def admin_add_correction(body: CorrectionIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    now = _now()
    errs = correction_problems(body, now)
    if errs:
        return _reply({"status": "invalid", "detail": " ".join(errs)}, 422)
    by = (body.byName.strip() or _who(ctx))[:80]
    if len(by) < 2:
        by = "FinLit desk"
    async with store.pool.acquire() as conn:
        cid = await conn.fetchval(
            "INSERT INTO world_corrections (created_at, wrong_since, what_wrong, what_changed, concerns_kind, concerns_ref, concerns_url, by_user, by_name) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING id",
            now, body.wrongSince, body.whatWrong.strip(), body.whatChanged.strip(), body.concernsKind, body.concernsRef.strip(),
            body.concernsUrl.strip(), str(ctx.user_id) if ctx.user_id else None, by)
    await audit(store.pool, str(ctx.user_id), "world_correction_add", str(cid), ip_of(request), kind=body.concernsKind, ref=body.concernsRef[:120])
    await forget(store)
    return _reply({"status": "ok", "id": cid, **(await health(store, now))})


class WithdrawIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=4, max_length=300)


@router.post("/admin/corrections/{cid}/withdraw")
async def admin_withdraw_correction(cid: int, body: WithdrawIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    now = _now()
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, withdrawn_at FROM world_corrections WHERE id = $1", cid)
        if row is None:
            raise fail(404, "not_found", "No such entry.")
        if row["withdrawn_at"] is not None:
            return _reply({"status": "invalid", "detail": "This entry is already withdrawn."}, 409)
        await conn.execute("UPDATE world_corrections SET withdrawn_at = $2, withdrawn_reason = $3, withdrawn_by = $4 WHERE id = $1",
                           cid, now, body.reason.strip(), str(ctx.user_id) if ctx.user_id else None)
    await audit(store.pool, str(ctx.user_id), "world_correction_withdraw", str(cid), ip_of(request), reason=body.reason[:300])
    await forget(store)
    return _reply({"status": "ok", **(await health(store, now))})
