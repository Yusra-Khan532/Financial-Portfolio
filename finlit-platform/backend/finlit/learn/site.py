"""What crawlers and the sitemap get from FinLit Learn (task #640; finlit/seo.py and web.py call these).

A doc's HTML is exactly what a signed-out visitor receives (api.doc_payload with no member): the free sections, never a paid one. With the learn_docs
switch off, a doc address answers 404 and the sitemap lists no doc.
"""
from __future__ import annotations

from typing import Tuple

from .. import p2a_flags, seo
from ..auth.service import Ctx
from . import tree

FLAG = "learn_docs"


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


async def sitemap_paths(store) -> Tuple[str, ...]:
    try:
        if not await p2a_flags.public_now(store, FLAG):
            return ()
    except Exception:
        return ()
    return tuple(d["slug"] for d in tree.phase1() if not d.get("canonical"))
