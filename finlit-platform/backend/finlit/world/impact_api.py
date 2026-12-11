"""The story impact card's route (Global Desk Part 10, docs/WORLD.md, task #592; D75, D76). The tagger and its job: finlit/world/impact.py.

    GET /api/world/stories/{id}/impact   "How this reaches India" for one story: the world drivers the story is about (at most MAX_DRIVERS, each
                                         with what matched: the phrases, the names, GDELT's themes or the publisher), the channels each reaches
                                         India through, and the NSE sectors, industries and basic industries Part 9's rules name, each with its
                                         mechanism line, why, caveat and the Sector Pulse link. "Companies classified in this sector" (from
                                         company_classification, the largest by market value first) is shown to signed-in members; a visitor
                                         sees the count. When nothing matches: "No India link found" with the reason. Caveats and as-of always.

Gated like the driver library (D76): 403 desk_closed for everyone but administrators until the owner turns the world_desk switch on. Cached in
Redis for a minute under the tag job's generation, per signed-in state; privately in the browser only.

Part 15 (task #643, D103): the answer carries `v2`, the evidenced card of the impact engine v2 when the story passed the importance gate and its
card is published or approved (world/impact_v2.py), trimmed to the reader's plan: everyone sees the sector part, the tiers and their criteria and
the AI label; company rows from the Equity plans up; the evidence detail on Gold and Platinum. `v2` is an "insufficient evidence" notice when no
statement passed the checks, and null otherwise (no card, a card waiting for review, rejected): the v1 card is then shown exactly as before.

Never a company-level direction (D75): the card lists the companies classified in a sector as names only; Part 9's company notes are not shown
here. Every line is FinLit's own and passes finlit.wording.problems. Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence

from .. import jsonx
from fastapi import APIRouter, Request, Response

from .. import taxonomy as tx
from ..auth.routes import fail
from ..auth.service import current
from . import impact as I
from . import impact_v2 as V2
from . import tag_data as T
from .api import desk_on
from .channels_api import CLOSED, lib
from .wording import check as _check   # Part 16: the desk's one wording module


def wording_problems(text: str) -> List[str]:
    return _check(text, "desk")


router = APIRouter(prefix="/api/world")

CACHE_S = 60
MAX_DRIVERS = 3
MAX_COMPANIES = 8
MAX_SHOWN = 6           # what matched: at most this many phrases, names, themes or publishers a line
TITLE = "How this reaches India"
NO_LINK = "No India link found"
NO_LINK_WHY = ("FinLit's rules did not match this story to any of the world drivers in the library, by its headlines, the names in its reports, "
               "GDELT's article themes or its publisher. A story can still matter; the rules only name the routes they know.")
PENDING_WHY = "This story has not been read by the tagging rules yet; they read new and changed stories every 10 minutes."
SIGN_IN_NOTE = "Sign in to see the companies classified in this sector."
COMPANIES_NOTE = ("Companies classified in this sector by FinLit's NSE classification, largest by market value first. A list of names, not a view on "
                  "any of them: how one company is affected depends on its own costs, prices, hedges and debt.")
CAVEATS = (
    "The links are matched by rules, not read by a person: a headline can name a driver without being about it, and a story about a driver can be missed.",
    "Each sector line reads for the move named on the driver; the story may be about a move the other way, or about no move yet.",
)
STRENGTH = {"strong": "Strong match", "clear": "Clear match", "some": "Some match"}


def _strength(score: float) -> str:
    return "strong" if score >= 0.85 else "clear" if score >= 0.7 else "some"


def _quote(xs: Sequence[str]) -> str:
    return ", ".join(f"“{x}”" for x in xs)


def because(row: Mapping[str, Any], names: Mapping[str, str], sources: Mapping[str, str]) -> List[Dict[str, Any]]:
    """What matched a driver, one line per kind of evidence, strongest method first: [{method, label, items}]."""
    out = []
    order = [row["method"]] + [m for m in I.METHODS if m != row["method"] and m in (row.get("methods") or ())]
    for m in order:
        if m == "keyword" and row.get("terms"):
            items = [str(t) for t in row["terms"]]
        elif m == "entity" and row.get("entities"):
            items = [names.get(e) or e.split(":", 1)[-1] for e in row["entities"]]
        elif m == "gdelt-theme" and row.get("themes"):
            items = [str(t) for t in row["themes"]]
        elif m == "provider" and row.get("providers"):
            items = [sources.get(p) or p for p in row["providers"]]
        else:
            continue
        items = list(dict.fromkeys(items))[:MAX_SHOWN]
        out.append({"method": m, "label": T.METHOD_LABEL[m], "items": items,
                    "line": f"{T.METHOD_LABEL[m]}: {_quote(items) if m == 'keyword' else ', '.join(items)}"})
    return out


def build(story: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], library: Mapping[str, Any], names: Mapping[str, str],
          sources: Mapping[str, str], companies: Mapping[str, List[Dict[str, str]]], signed_in: bool) -> Dict[str, Any]:
    """The card from the story, its stored tags (story_drivers rows), Part 9's library and the classified companies per rule (key: level|name)."""
    by_code = {d["code"]: d for d in library.get("drivers") or ()}
    drivers = []
    for r in sorted(rows, key=lambda r: (-float(r["score"]), r["driver"])):
        d = by_code.get(r["driver"])
        if d is None or float(r["score"]) < T.SHOW_MIN or len(drivers) >= MAX_DRIVERS:
            continue
        chans = []
        for c in d.get("channels") or ():
            rules = []
            for x in c.get("rules") or ():
                k = f"{x['level']}|{x['name']}"
                one = {"level": x["level"], "levelLabel": x["levelLabel"], "name": x["name"], "sector": x["sector"], "effect": x["effect"],
                       "effectLabel": x["effectLabel"], "strength": x["strength"], "strengthLabel": x["strengthLabel"], "line": x["line"],
                       "why": x["why"], "caveat": x["caveat"], "pulse": x.get("pulse"), "companies": x.get("companies")}
                if signed_in:
                    one["companyList"] = companies.get(k, [])
                rules.append(one)
            if rules:
                chans.append({"code": c["code"], "name": c["name"], "line": c["line"], "mechanismLabel": c["mechanismLabel"], "rules": rules})
        score = round(float(r["score"]), 2)
        st = _strength(score)
        drivers.append({"code": d["code"], "name": d["name"], "familyLabel": d["familyLabel"], "move": d["move"], "moveLine": d["moveLine"],
                        "score": score, "match": st, "matchLabel": STRENGTH[st], "items": int(r.get("items") or 0),
                        "because": because(r, names, sources), "channels": chans, "href": f"/world/drivers/{d['code']}",
                        "sectors": sorted({x["sector"] for c in chans for x in c["rules"]})})
    tagged = story.get("tagged_at")
    linked = bool(drivers)
    state = "linked" if linked else ("none" if tagged else "pending")
    return {"storyId": int(story["id"]), "title": TITLE, "state": state, "drivers": drivers,
            "noLink": None if linked else {"title": NO_LINK if tagged else "Not read yet", "why": NO_LINK_WHY if tagged else PENDING_WHY},
            "signedIn": signed_in, "companiesNote": COMPANIES_NOTE if signed_in else SIGN_IN_NOTE,
            "caveats": list(CAVEATS) + [library.get("reverseNote") or ""], "disclaimer": library.get("disclaimer") or "",
            "labels": library.get("labels") or {},
            "asOf": {"taggedAt": tagged.astimezone(timezone.utc).isoformat() if isinstance(tagged, datetime) else None,
                     "rules": story.get("tagged_rules"), "library": library.get("asOf")}}


def lines(card: Mapping[str, Any]) -> List[str]:
    """Every line of FinLit's own text on the card (for the wording check)."""
    out = [card["title"], card["companiesNote"], card["disclaimer"], *card["caveats"]]
    if card.get("noLink"):
        out += [card["noLink"]["title"], card["noLink"]["why"]]
    for d in card["drivers"]:
        out += [d["name"], d["moveLine"], d["matchLabel"]] + [b["label"] for b in d["because"]]
        for c in d["channels"]:
            out += [c["name"], c["line"], c["mechanismLabel"]]
            for x in c["rules"]:
                out += [x["line"], x["why"], x["caveat"], x["effectLabel"], x["strengthLabel"]]
    return [s for s in out if s]


_STORY = """
SELECT s.id, s.tagged_at, s.tagged_rules FROM news_stories s JOIN news_items li ON li.id = s.lead_item
WHERE s.id = $1 AND s.status IN ('open', 'closed') AND NOT li.tip_flag
"""

_COMPANIES = """
SELECT c.symbol, COALESCE(co.name, c.symbol) AS name
FROM company_classification c
LEFT JOIN companies co ON co.symbol = c.symbol
LEFT JOIN listing_quotes q ON q.symbol = c.symbol
WHERE regexp_replace(replace(lower(CASE $1::text WHEN 'sector' THEN c.sector WHEN 'industry' THEN c.industry ELSE c.basic_industry END), ' and ', ' & '),
                     '[^a-z0-9&]', '', 'g') = $2
ORDER BY q.market_cap DESC NULLS LAST, c.symbol
LIMIT $3
"""


async def card(store, story_id: int, library: Mapping[str, Any], signed_in: bool) -> Optional[Dict[str, Any]]:
    """The card of one story; None when there is no such story (or its lead is a held-back tip)."""
    async with store.pool.acquire() as conn:
        story = await conn.fetchrow(_STORY, story_id)
        if story is None:
            return None
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM story_drivers WHERE story_id = $1", story_id)]
        ents = sorted({e for r in rows for e in (r["entities"] or ())})
        names = {r["id"]: r["name"] for r in await conn.fetch("SELECT id, name FROM entities WHERE id = ANY($1::text[])", ents)} if ents else {}
        provs = sorted({p for r in rows for p in (r["providers"] or ())})
        sources = {r["id"]: r["name"] for r in await conn.fetch("SELECT id, name FROM world_sources WHERE id = ANY($1::text[])", provs)} if provs else {}
        out = build(dict(story), rows, library, names, sources, {}, signed_in)
        if signed_in:
            comp: Dict[str, List[Dict[str, str]]] = {}
            for d in out["drivers"]:
                for c in d["channels"]:
                    for x in c["rules"]:
                        k = f"{x['level']}|{x['name']}"
                        if k not in comp:
                            try:
                                comp[k] = [{"symbol": r["symbol"], "name": r["name"], "href": f"/stocks/{r['symbol']}"}
                                           for r in await conn.fetch(_COMPANIES, x["level"], tx.key(x["name"]), MAX_COMPANIES)]
                            except Exception:   # the classification is a convenience here: the count still shows
                                comp[k] = []
                        x["companyList"] = comp[k]
    for s in lines(out):
        if wording_problems(s):   # FinLit's own lines are checked when written (Part 9's editor refuses them); this only reports a slip
            I.log.warning("world impact: a line reads as advice: %s", s[:80])
    return out


async def _who(request: Request) -> tuple:
    """(desk open to this caller, signed in, administrator, the v2 card's plan level)."""
    try:
        me = await current(request)
        signed, admin = me.user_id is not None, me.role == "admin"
        level = V2.plan_level(me)
    except Exception:   # an unreadable session is a visitor
        signed, admin, level = False, False, "free"
    return await desk_on(request.app.state.store), signed, admin, level


async def v2_part(store, story_id: int, level: str) -> Optional[Dict[str, Any]]:
    """The v2 card for this plan level (cached a minute under the engine's generation), or None."""
    try:
        gen = int(await store.redis.get(V2.GEN_KEY) or 0)
    except Exception:
        gen = 0
    key = f"world:impact:v2:{gen}:{story_id}"
    full: Any = None
    try:
        raw = await store.redis.get(key)
        full = jsonx.loads(raw) if raw else None
    except Exception:
        full = None
    if full is None:
        try:
            async with store.pool.acquire() as conn:
                full = {"card": V2.reader_view(await V2.latest(conn, story_id))}
        except Exception:   # the v2 table not readable: the v1 card alone, exactly as before
            I.log.warning("world impact: the v2 card could not be read", exc_info=True)
            return None
        try:
            await store.redis.set(key, jsonx.dumps(full), ex=CACHE_S)
        except Exception:   # nosec B110 - the cache is a convenience
            pass
    card = full.get("card")
    return V2.for_plan(card, level) if card else None


@router.get("/stories/{story_id}/impact")
async def impact_route(story_id: int, request: Request) -> Response:
    on, signed, admin, level = await _who(request)
    if not (on or admin):
        raise fail(403, "desk_closed", CLOSED)
    if story_id <= 0:
        raise fail(404, "not_found", "No such story.")
    store = request.app.state.store
    try:
        gen = int(await store.redis.get(I.GEN_KEY) or 0)
    except Exception:
        gen = 0
    key = f"world:impact:v1:{gen}:{story_id}:{int(signed)}"
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        out = await card(store, story_id, await lib(request), signed)
        if out is None:
            raise fail(404, "not_found", "No such story.")
        body = jsonx.dumps(out)
        try:
            await store.redis.set(key, body, ex=CACHE_S)
        except Exception:   # nosec B110 - the cache is a convenience
            pass
    v2 = await v2_part(store, story_id, level)
    body = jsonx.dumps({**jsonx.loads(body), "v2": v2})
    return Response(content=body, media_type="application/json",
                    headers={"Cache-Control": "private, max-age=60" if on else "private, no-store", "Vary": "Cookie"})
