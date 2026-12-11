"""Global Desk Part 20 (task #649, docs/WORLD.md D122): GET /api/world/stories/{id}/questions, a story's pre-answered questions.

Open like the story itself: 403 desk_closed while the desk is closed to the caller (administrators always), then every plan and visitors alike
(D4: pre-answered story questions for every plan). The answers are built by world/questions.py from the story (world/stories_view.py) and its
impact card (Part 10's card and Part 15's v2 card at the caller's plan level, impact_api.py). No AI is asked and nothing is counted. One copy per
story, plan level and sign-in state in Redis for a minute under the clusterer's, the tagger's and the v2 engine's generations."""
from __future__ import annotations

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.routes import fail
from . import cluster, impact as I, impact_v2 as V2, questions as Q, stories_view, wire
from . import api as wapi
from .channels_api import CLOSED
from .impact_api import _who, card, lib, v2_part

router = APIRouter(prefix="/api/world")
CACHE_S = 60


async def _gen(store) -> str:
    try:
        return ".".join(str(int(await store.redis.get(k) or 0)) for k in (cluster.GEN_KEY, wire.GEN_KEY, I.GEN_KEY, V2.GEN_KEY))
    except Exception:
        return "0"


@router.get("/stories/{story_id}/questions")
async def story_questions(story_id: int, request: Request) -> Response:
    on, signed, admin, level = await _who(request)
    if not (on or admin):
        raise fail(403, "desk_closed", CLOSED)
    if story_id <= 0:
        raise fail(404, "not_found", "No such story.")
    store = request.app.state.store
    key = f"world:questions:v1:{await _gen(store)}:{story_id}:{int(signed)}:{level}"
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        one = await stories_view.latest(store, story_id=story_id, limit=1, members=12, now=wapi.clock())
        stories = one.get("stories") or []
        if not stories:
            raise fail(404, "not_found", "No such story.")
        impact = await card(store, story_id, await lib(request), signed)
        if impact is not None:
            impact = {**impact, "v2": await v2_part(store, story_id, level)}
        body = jsonx.dumps(Q.build(stories[0], impact))
        try:
            await store.redis.set(key, body, ex=CACHE_S)
        except Exception:   # nosec B110 - the copy is a convenience
            pass
    return Response(content=body, media_type="application/json",
                    headers={"Cache-Control": "private, max-age=60" if on else "private, no-store", "Vary": "Cookie"})
