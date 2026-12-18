"""The "What changed" lines in FinLit AI's search (FinLit AI plan A7 part 2, task #829).

A document's "What changed" section is built live from doc_change on every page view (learn/api._changes), so its stored text is empty and the
loader's pieces (ai_piece, learn/chunker.pieces) never held it: the filing-day lines (C2), the pack's own lines and the Global Desk's lines
(A7 part 1) reached the page but not FinLit AI's search (learn/search.py reads ai_piece only). This module makes one piece per line:

- the newest PAGE_LINES lines of each document that are not held (exactly what the page shows), each piece its own row of ai_piece in the
  "changed" section with the access, as-of and page version of the section's chunk (like every piece), the line's date in its heading, the company it links to (so a question about the company
  finds it), and the same embed_sha rule as every piece (the own-embed job gives it our vector);
- rebuilt per document, in one transaction: after the loader rewrites a document's pieces (which deletes them), and after the filing-day and
  world-lines jobs write lines. A line held or gone takes its piece with it; nothing else is touched.
Public Learn text only, as the page shows it."""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence

from . import chunker

SECTION = "changed"
PAGE_LINES = 40            # learn/api._changes shows the newest 40
PIECE_BASE = 1000          # piece_no of the line pieces (the loader's own pieces count from 1)
_SYM = re.compile(r"href=[\"']/stocks/([A-Za-z0-9&._-]{1,24})[\"'/?#]")


def piece_rows(doc_id: str, doc_title: str, section_title: str, access: str, page_version: int, lines: Sequence[Dict[str, Any]],
               as_of: datetime) -> List[tuple]:
    """The ai_piece rows of a document's lines, newest first. Pure: tested."""
    out = []
    for n, ln in enumerate(lines):
        text = chunker._plain(ln["text_html"])
        if not text:
            continue
        src = ln.get("source") or {}
        src = json.loads(src) if isinstance(src, str) else src
        syms = sorted({*_SYM.findall(ln["text_html"]), *([src["symbol"]] if isinstance(src, dict) and src.get("symbol") else [])})
        day = ln["happened_on"]
        heading = f"{section_title}, {day.strftime('%-d %b %Y')}"
        sha = chunker.embed_sha(chunker.embed_context(doc_title, section_title, heading), chunker.embed_text(text, []))
        out.append((f"{doc_id}#{SECTION}~c{ln['change_id']}", f"{doc_id}#{SECTION}", doc_id, "quick", SECTION, PIECE_BASE + n, heading, access, as_of,
                    text, [], syms, len(text.split()) * 4 // 3, page_version, f"{doc_title} {section_title} {heading}", "", sha))
    return out


async def sync(conn, doc_ids: Optional[Iterable[str]] = None) -> Dict[str, int]:
    """Rebuild the line pieces of these documents (all documents with a "What changed" section when None)."""
    ids = sorted(set(doc_ids)) if doc_ids is not None else None
    # the section's chunk (the loader writes one for every section, empty text for this one) gives the pieces' access, as-of and page version,
    # so a line piece agrees with its chunk like every other piece; a document without the chunk is skipped
    secs = await conn.fetch(
        "SELECT c.doc_id, c.access, c.as_of, c.page_version, s.title, d.name FROM ai_chunk c JOIN doc d USING (doc_id) "
        "JOIN doc_section s ON s.doc_id = c.doc_id AND s.view = c.view AND s.section_key = c.section_key AND s.is_current "
        "WHERE c.view = 'quick' AND c.section_key = $1 AND c.access IN ('free', 'paid') AND d.status = 'live' "
        "AND ($2::text[] IS NULL OR c.doc_id = ANY($2::text[]))", SECTION, ids)
    rep = {"docs": 0, "pieces": 0}
    for s in secs:
        lines = [dict(r) for r in await conn.fetch(
            "SELECT change_id, happened_on, text_html, source FROM doc_change WHERE doc_id = $1 AND NOT held ORDER BY happened_on DESC, change_id LIMIT $2",
            s["doc_id"], PAGE_LINES)]
        rows = piece_rows(s["doc_id"], s["name"], s["title"], s["access"], s["page_version"], lines, s["as_of"])
        async with conn.transaction():
            await conn.execute("DELETE FROM ai_piece WHERE doc_id = $1 AND view = 'quick' AND section_key = $2 AND piece_no >= $3", s["doc_id"], SECTION, PIECE_BASE)
            if rows:
                await conn.executemany(
                    """INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, table_rows, symbols,
                                             tokens_est, page_version, embed_sha, tsv)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$17,
                               setweight(to_tsvector('english', $15), 'A') || setweight(to_tsvector('english', $10), 'B')
                               || setweight(to_tsvector('english', $16), 'C'))
                       ON CONFLICT (piece_id) DO NOTHING""", rows)
        rep["docs"] += 1
        rep["pieces"] += len(rows)
    return rep


async def safe_sync(conn, doc_ids: Optional[Iterable[str]] = None, log=None) -> Optional[Dict[str, int]]:
    """sync() that never stops the job calling it: a fault is logged and the line pieces wait for the next call."""
    try:
        async with conn.transaction():      # a savepoint inside a caller's transaction: a fault here never aborts the caller's work
            return await sync(conn, doc_ids)
    except Exception as e:
        if log:
            log.warning("What changed pieces not rebuilt: %s", type(e).__name__)
        return None
