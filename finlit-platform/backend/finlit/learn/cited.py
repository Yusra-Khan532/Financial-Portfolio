"""The companies a live deep report cites (22 Dec 2026, for #899, the coordinator): data-even found 152 of the 483 companies that A3's even
batches' reports count reading null (80 of them worth ₹1,000 Cr or more, MANIPALHOS, FINEORG, NEOGEN ...). The rebuild order
(store.pending_symbols, first=) takes an unbuilt company a live report cites before everything else, by rank (market value), so these come
back first.

A report cites a company by linking its page, /stocks/<SYMBOL>, in its sections (a symbol with & is written &amp; in the HTML). The live
reports are the repo's deep reports (learn/data/deep, read once) and the pipeline's published ones (deep_auto_doc, status 'published', for a
doc with no repo file, as pack.set_overlay lays them). No model and no outside request.
"""
from __future__ import annotations

import html as htmllib
import logging
import re
from functools import lru_cache
from typing import Any, FrozenSet, Iterable, List
from urllib.parse import unquote

from . import pack

log = logging.getLogger(__name__)

STOCK_LINK = re.compile(r"/stocks/([^\"'\\\s<>?#/]+)")
SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9&._-]*$")


def symbols_in(text: str) -> FrozenSet[str]:
    """The companies one report's text links (/stocks/<SYMBOL>), HTML and URL escapes undone, trailing punctuation dropped."""
    out = set()
    for raw in STOCK_LINK.findall(text or ""):
        sym = unquote(htmllib.unescape(raw)).rstrip(",.;:)").upper()
        if SYMBOL.match(sym):
            out.add(sym)
    return frozenset(out)


@lru_cache(maxsize=1)
def seed_cited() -> FrozenSet[str]:
    """The companies the repo's deep reports cite (read once a process: the files change only with a release)."""
    out: set = set()
    for path in pack._deep_files().values():
        try:
            out |= symbols_in(path.read_text(encoding="utf-8"))
        except OSError:
            log.exception("cited: %s could not be read", path.name)
    return frozenset(out)


def merge(seed: Iterable[str], published: Iterable[tuple]) -> List[str]:
    """The seed's companies and those of the published reports whose doc has no repo file (a session's report stays its session's)."""
    seeds = set(pack._deep_files())
    out = set(seed)
    for doc_id, text in published:
        if doc_id not in seeds:
            out |= symbols_in(text)
    return sorted(out)


async def live_cited(conn: Any, timeout: float = 30) -> List[str]:
    """Every company a live deep report cites. Never raises: when the published reports cannot be read, the repo's reports alone."""
    seed = seed_cited()
    try:
        rows = await conn.fetch("SELECT doc_id, report::text AS body FROM deep_auto_doc WHERE status = 'published'", timeout=timeout)
    except Exception:
        log.exception("cited: the published deep reports could not be read; the repo's reports alone")
        return sorted(seed)
    return merge(seed, [(r["doc_id"], r["body"]) for r in rows])
