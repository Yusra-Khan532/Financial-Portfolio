"""What crawlers and the sitemap get from FinLit Learn (task #640; finlit/seo.py and web.py call these).

A doc's HTML is exactly what a signed-out visitor receives (api.doc_payload with no member): the free sections, never a paid one. With the learn_docs
switch off, a doc address answers 404 and the sitemap lists no doc.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Optional, Tuple

from .. import p2a_flags, seo
from ..auth.service import Ctx
from . import tree

FLAG = "learn_docs"
log = logging.getLogger(__name__)


async def seo_page(request, base: str, path: str) -> "seo.Rendered":
    store = request.app.state.store
    if not await p2a_flags.public_now(store, FLAG):
        return seo.not_found(base)
    d = tree.by_slug().get("/" + seo.clean(path))
    if not d or d.get("phase") != 1:
        return seo.not_found(base)
    if d.get("canonical"):
        return seo.moved(d["canonical"])
    from .api import doc_payload
    async with store.pool.acquire() as conn:
        page = await doc_payload(conn, d, "quick", Ctx(), record=False)
    return seo.render_learn_doc(base, page) if page else seo.not_found(base)


# Task #664 part 2: a doc's sitemap day, the day the text a signed-out visitor reads last changed. A new version of a section is written only when its
# text changes (loader.py), stamped with that moment; the sections that read live data are stamped again every night, so they are left out, as are the
# paid and held ones, whose text is never in the page's HTML. A deep report's Quick view carries its Full report's text (learn/quickview.py), so its
# Full report's sections count too.
TEXT_DAYS = ("SELECT doc_id, max(as_of)::date AS day FROM doc_section "
             "WHERE is_current AND NOT held AND NOT writing AND access = 'free' AND cardinality(live_block_ids) = 0 "
             "AND (view = 'quick' OR doc_id = ANY($1::text[])) GROUP BY doc_id")


async def sitemap_paths(store) -> Tuple[Tuple[str, Optional[date]], ...]:
    """(address, the day its open text last changed) of every published doc; a doc whose day is not known has None."""
    async with store.pool.acquire() as conn:   # read here, not with p2a_flags.public_now: that counts a busy database as "off", and every doc would leave the sitemap
        if not await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG):
            return ()
    from . import pack
    try:
        async with store.pool.acquire() as conn:
            days = {r["doc_id"]: r["day"] for r in await conn.fetch(TEXT_DAYS, list(pack.deep_ids()))}
    except Exception:   # the days could not be read: the docs are still listed, without a day
        log.warning("sitemap: the Learn docs' days could not be read", exc_info=True)
        days = {}
    return tuple((d["slug"], days.get(d["doc_id"])) for d in tree.phase1() if not d.get("canonical"))
