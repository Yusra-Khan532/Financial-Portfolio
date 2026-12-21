"""Replay an answer on the same data (task #840 part 2, docs/finlit-ai/PLAN.md D7: "every answer can be replayed on the same data").

When the Console switch "ask_trace" is on (migration 316, off by default), each written answer keeps what it read, so the team can open it later
and see exactly the data it was written from, and check its figures again against that data (the same check as B4, ask/figcheck.py):

  - a filing read (read_company_document, search_documents, search_company_filings) is kept as references to the filing pages it held (the kept
    filing's link and page: document_pages never changes a page under the same link), not as a copy;
  - every other read (company sections, ratios, the economy, the Learn search ...) is overwritten by the nightly jobs, so its text is kept, compressed,
    once per distinct content (ask_trace_blob, by sha256), shared by every answer that read the same thing;
  - a read of the member's own lists (get_my_*) is never kept: no member data in the trace; the answer says how many were left out;
  - no member id is kept; the panel gets the answer's trace id with the answer.

Measured on 18 Dec 2026 (the live site's public routes, 20 large companies, the tools' own output): a company card 7.6 KB raw / 2.9 KB compressed, ratios
4.2 / 1.3 KB, financials 3.9 / 1.9 KB, shareholding 2.4 / 1.0 KB, a quote 0.6 / 0.4 KB, the India economy page 11.7 / 3.9 KB; a filing read is a
reference of about 100 bytes a page. An answer that reads three company cards and three other sections keeps about 12 KB before sharing.
Kept 30 days; pruned as answers are written, at most once an hour (traces older than 30 days, then blobs no trace uses)."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import time
import zlib
from typing import Any, Dict, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.replay")
FLAG = "ask_trace"
KEEP_DAYS = 30
PRUNE_KEY = "ask:trace:pruned"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}


def reset() -> None:
    _flag["at"] = 0.0


async def is_on(pool: Any) -> bool:
    if time.monotonic() - _flag["at"] > 20:
        try:
            async with pool.acquire() as conn:
                _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        except Exception:
            _flag["on"] = False
        _flag["at"] = time.monotonic()
    return bool(_flag["on"])


def _text(res: Any) -> str:
    return res if isinstance(res, str) else json.dumps(res, default=str, ensure_ascii=False) if res is not None else ""


def plan(reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, bytes], int]:
    """(the trace's reads, the blobs to keep by sha, reads left out): references for filing pages, a sha for every other read, the member's own
    lists left out. Pure: tested."""
    from .figcheck import DOC_READS, doc_pages
    out: List[Dict[str, Any]] = []
    blobs: Dict[str, bytes] = {}
    left = 0
    for name, args, res in reads:
        if str(name).startswith("get_my_"):
            left += 1
            continue
        pages = doc_pages(res) if name in DOC_READS else []
        if pages:
            out.append({"name": name, "args": args or {}, "pages": [{"link": p["link"], "page": p["page"]} for p in pages]})
            continue
        t = _text(res).encode("utf-8")
        sha = hashlib.sha256(t).hexdigest()
        blobs[sha] = t
        out.append({"name": name, "args": args or {}, "sha": sha})
    return out, blobs, left


async def keep(store: Any, question: str, answer: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]], engine: Optional[str], model: Optional[str],
               figures: Optional[Dict[str, Any]]) -> Optional[str]:
    """Keep one answer's trace when the switch is on; its id, or None. Never breaks an answer."""
    try:
        if not await is_on(store.pool):
            return None
        rows, blobs, left = plan(reads)
        tid = secrets.token_hex(8)
        async with store.pool.acquire() as conn:
            async with conn.transaction():
                if blobs:
                    await conn.executemany("INSERT INTO ask_trace_blob (sha, body) VALUES ($1, $2) ON CONFLICT (sha) DO NOTHING",
                                           [(sha, zlib.compress(b, 6)) for sha, b in blobs.items()])
                await conn.execute("INSERT INTO ask_trace (id, question, answer, engine, model, reads, left_out, figures) VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8::jsonb)",
                                   tid, question[:2000], answer[:20000], engine, model, json.dumps(rows, default=str), left,
                                   json.dumps({k: figures.get(k) for k in ("figures", "found", "notFound")}) if figures else None)
            if await store.redis.set(PRUNE_KEY, "1", ex=3600, nx=True):
                await prune(conn)
        return tid
    except Exception:
        log.warning("ask trace: not kept", exc_info=True)
        return None


async def prune(conn: Any, days: int = KEEP_DAYS) -> Tuple[int, int]:
    a = await conn.execute(f"DELETE FROM ask_trace WHERE at < now() - interval '{int(days)} days'")  # nosec B608 - an int
    b = await conn.execute("DELETE FROM ask_trace_blob b WHERE b.first_at < now() - interval '1 day' AND NOT EXISTS "
                           "(SELECT 1 FROM ask_trace t, jsonb_array_elements(t.reads) r WHERE r->>'sha' = b.sha)")
    return int(a.split()[-1]), int(b.split()[-1])


async def replay(conn: Any, tid: str) -> Optional[Dict[str, Any]]:
    """The answer, the data it read (references resolved to the kept pages, copies decompressed), and its figures checked again on that data."""
    from . import figcheck
    t = await conn.fetchrow("SELECT id, at, question, answer, engine, model, reads, left_out, figures FROM ask_trace WHERE id = $1", tid)
    if t is None:
        return None
    rows = t["reads"] if isinstance(t["reads"], list) else json.loads(t["reads"] or "[]")
    reads: List[Tuple[str, Dict[str, Any], Any]] = []
    shown: List[Dict[str, Any]] = []
    missing = 0
    for r in rows:
        if r.get("sha"):
            body = await conn.fetchval("SELECT body FROM ask_trace_blob WHERE sha = $1", r["sha"])
            text = zlib.decompress(body).decode("utf-8") if body is not None else None
        else:
            texts = []
            for p in r.get("pages") or []:
                page = await conn.fetchval("SELECT pages -> ($2 - 1) FROM document_pages WHERE link = $1", p["link"], int(p["page"]))
                page = json.loads(page) if isinstance(page, str) and page.startswith('"') else page
                if page is None:
                    missing += 1
                    continue
                texts.append({"link": p["link"], "page": p["page"], "text": page})
            text = json.dumps({"pages": texts}, ensure_ascii=False) if texts else None
        if text is None:
            missing += 1
            continue
        reads.append((r["name"], r.get("args") or {}, text))
        shown.append({"name": r["name"], "args": r.get("args") or {}, "chars": len(text), "kept": "reference" if r.get("pages") else "copy"})
    fc = figcheck.check(t["answer"], reads)
    then = t["figures"] if isinstance(t["figures"], dict) else json.loads(t["figures"]) if t["figures"] else None
    return {"id": t["id"], "at": t["at"].isoformat(), "question": t["question"], "answer": t["answer"], "engine": t["engine"], "model": t["model"],
            "reads": shown, "leftOut": t["left_out"], "notKeptAnyMore": missing,
            "figures": {"then": then, "now": {k: fc[k] for k in ("figures", "found", "notFound")}, "items": fc["items"]},
            "same": bool(then) and then.get("found") == fc["found"] and not missing}


def size_of(rows: Sequence[Dict[str, Any]], blobs: Dict[str, bytes]) -> Dict[str, int]:
    """Bytes one answer adds: its reads list and its compressed blobs (before sharing). Pure: tested."""
    return {"reads": len(json.dumps(rows, default=str)), "blobs": sum(len(zlib.compress(b, 6)) for b in blobs.values()),
            "raw": sum(len(b) for b in blobs.values())}
