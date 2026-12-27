"""Search every company document FinLit keeps, by keywords and by meaning (task #615; the owner, 7 Dec 2026: "see as multibag has its proper strategies
... what about multibag strategies").

Multibagg answers from passages found across all of a company's documents: each piece kept with a dense vector and a keyword (BM25) vector, both
searched in one query, fused, and the best pages handed to the model with their page numbers. FinLit AI read at most three whole documents a
question. This module gives FinLit AI the same:

- Passages (`split`): every page of every kept document (document_pages: 8 quarters of results filings, presentations and transcripts and the two
  newest annual reports, task #560), a long page in parts at paragraph breaks. They are written when a document is kept (docstore.put_pages) and by
  the doc-index job for documents kept before (`index_missing`).
- Keywords: Postgres full text on each passage (doc_passages.tsv), ready at once. A strict match first (every word), then any word, so a question
  phrased differently from the filing still finds it; figures and codes ("19.4%", "GNPA", "Q2FY27") are words of their own.
- Meaning: Perplexity's contextual embeddings (pplx-embed-v2-context-0.6b: each passage embedded in its whole document's context, 1,024 signed
  bytes, $0.02 per million tokens), filled by the doc-index job (`embed_pending`), the question embedded as a query. Without PERPLEXITY_API_KEY, or
  before a document is embedded, keywords alone answer.
- Fusion (`search`): the best 30 of each, fused by reciprocal rank (1 / (60 + rank)), grouped by page; the best pages come back whole (a table on
  the page stays whole), each with its document, date, page and link, and which search found it.
Nothing here ever stops an answer or a job: a fault is logged and the search answers with what it has."""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

from ..lazymod import lazy

import base64
import asyncio
import logging
import re
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx
np = lazy("numpy")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)

log = logging.getLogger("finlit.ask.passages")

EMBED_URL = "https://api.perplexity.ai/v1/embeddings"
EMBED_MODEL = "pplx-embed-v2-context-0.6b"
DIMS = 1024
PART_CHARS = 3000            # a page longer than this is kept in parts, split at paragraph breaks
MIN_CHARS = 40               # a near-empty page (a cover, a blank) is not a passage
CANDIDATES = 30              # from each search, as Multibagg's prefetch
RRF_K = 60
PAGE_CHARS = 3500            # a page handed to the model is cut at this length
REQ_CHARS = 200_000          # one embedding request: at most about 70,000 tokens even for figure-dense text (3 characters a token; the API allows 120,000)
DOC_CHARS = 60_000           # one "document" in a request: at most about 20,000 tokens (the API allows 32,768); a longer one is sent in windows
PENDING = "emb IS NULL AND emb_model IS NULL"   # waiting for its meaning (a passage Perplexity refused alone is marked 'skipped:<status>', never asked again)
DENSE_ROWS = 60_000          # a meaning search with no company named looks at the newest this many passages


# ---------------------------------------------------------------------------------------------------- passages
def split(pages: Sequence[Any]) -> List[Tuple[int, int, str]]:
    """(page, part, text) for every page worth searching; a long page in parts at paragraph breaks. Pure: tested."""
    out: List[Tuple[int, int, str]] = []
    for i, raw in enumerate(pages or [], 1):
        text = re.sub(r"[ \t]+", " ", str(raw or "")).strip()
        if len(text) < MIN_CHARS:
            continue
        if len(text) <= PART_CHARS:
            out.append((i, 0, text))
            continue
        parts, cur = [], ""
        for para in re.split(r"\n\s*\n|\n(?=[A-Z0-9•\-])", text):
            if cur and len(cur) + len(para) > PART_CHARS:
                parts.append(cur.strip())
                cur = ""
            while len(para) > PART_CHARS:                     # one very long paragraph: cut at a sentence end near the limit
                cut = para.rfind(". ", 0, PART_CHARS)
                cut = cut + 1 if cut > PART_CHARS // 2 else PART_CHARS
                parts.append((cur + " " + para[:cut]).strip())
                cur, para = "", para[cut:].strip()
            cur = (cur + "\n" + para) if cur else para
        if cur.strip():
            parts.append(cur.strip())
        out += [(i, n, p) for n, p in enumerate(parts, 1) if len(p) >= MIN_CHARS]
    return out


async def index_document(conn: Any, link: str, symbol: str, kind: str, filed: Any, pages: Sequence[Any]) -> int:
    """Writes the document's passages (replacing any earlier ones): searchable by keyword at once, by meaning once the job has embedded them."""
    rows = split(pages)
    async with conn.transaction():
        await conn.execute("DELETE FROM doc_passages WHERE link = $1", link)
        if rows:
            await conn.executemany("INSERT INTO doc_passages (link, symbol, kind, filed, page, part, text) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                                   [(link, (symbol or "").upper(), kind, filed, p, n, t) for p, n, t in rows])
        await conn.execute("UPDATE document_pages SET passages_at = now() WHERE link = $1", link)   # done, even with no searchable page
    return len(rows)


async def index_missing(store: Any, limit: int = 200, deadline: Optional[float] = None) -> Dict[str, int]:
    """Passages for the kept documents that have none yet (kept before task #615), newest first."""
    done = made = failed = 0
    async with store.pool.acquire() as conn:
        todo = await conn.fetch("SELECT link FROM document_pages WHERE passages_at IS NULL ORDER BY filed DESC NULLS LAST LIMIT $1", limit)
        for r in todo:
            if deadline and time.monotonic() > deadline:
                break
            d = await conn.fetchrow("SELECT link, symbol, kind, filed, pages FROM document_pages WHERE link = $1", r["link"])
            if not d:
                continue
            pages = d["pages"]
            if isinstance(pages, str):
                import json
                pages = json.loads(pages)
            try:
                made += await index_document(conn, d["link"], d["symbol"], d["kind"], d["filed"], pages or [])
            except Exception as e:   # one unreadable document never stops the others: it is marked done without passages (keyword search skips it)
                log.warning("passages: a document could not be split (%s)", type(e).__name__)
                await conn.execute("UPDATE document_pages SET passages_at = now() WHERE link = $1", d["link"])
                failed += 1
            done += 1
    return {"documents": done, "passages": made, **({"failed": failed} if failed else {})}


# ---------------------------------------------------------------------------------------------------- meaning (Perplexity embeddings)
def header(symbol: str, kind: str, filed: Any, page: int) -> str:
    """The context line put before a passage for its meaning (and, in the database, for its keywords): Anthropic's contextual retrieval, a page
    that never names its company or period still carries them. Pure: tested."""
    when = filed.strftime("%d %b %Y") if hasattr(filed, "strftime") else ""
    return f"{symbol} | {kind}{' | ' + when if when else ''} | page {page}\n"

def decode(b64: str) -> bytes:
    """One embedding as Perplexity sends it (base64 of signed int8, one per dimension) -> the bytes kept in doc_passages.emb."""
    raw = base64.b64decode(b64)
    if len(raw) != DIMS:
        raise ValueError(f"an embedding of {len(raw)} values, not {DIMS}")
    return raw


def as_matrix(rows: Sequence[bytes]) -> np.ndarray:
    """Kept embeddings -> unit-length float32 rows (cosine = dot product). Pure: tested."""
    m = np.frombuffer(b"".join(rows), dtype=np.int8).reshape(len(rows), DIMS).astype(np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


SIM_CHUNK = 2048             # rows turned into float32 at a time by cosine(): 2048 x 1024 x 4 bytes = 8 MB (one passage vector each)


def cosine(rows: Sequence[bytes], qv: Any, dims: int = DIMS, chunk: int = SIM_CHUNK) -> np.ndarray:
    """Cosine of each kept int8 vector with the unit-length question vector `qv`, `chunk` rows at a time. Pure: tested.

    21 Dec 2026: as_matrix(rows) @ qv made the whole float32 matrix and two more of its size (the norm's square, the division): 60,000 passages
    (DENSE_ROWS) took the website about 469 MB above what it held (measured), inside the app container's 500 MB limit, which the kernel enforces
    by killing the website (its main process was killed at 466 and 482 MB on 20 Dec, 14:31 and 17:49 UTC; which request ran then was not recorded).
    The same figures, a chunk at a
    time: (m / |m|) . q = (m . q) / |m|, so the peak is one chunk (about 8 MB here) whatever the number of rows."""
    q = np.asarray(qv, dtype=np.float32).reshape(-1)
    out = np.empty(len(rows), dtype=np.float32)
    for i in range(0, len(rows), chunk):
        part = rows[i:i + chunk]
        m = np.frombuffer(b"".join(part), dtype=np.int8).reshape(len(part), dims).astype(np.float32)
        n = np.sqrt(np.einsum("ij,ij->i", m, m))
        n[n == 0] = 1.0
        out[i:i + len(part)] = (m @ q) / n
    return out


class EmbedError(RuntimeError):
    def __init__(self, status: int, text: str):
        super().__init__(f"embeddings answered {status}: {text[:200]}")
        self.status = status


async def _embed(client: httpx.AsyncClient, key: str, inputs: Any, kind: str) -> Any:
    r = await client.post(EMBED_URL, headers={"Authorization": f"Bearer {key}"},
                          json={"model": EMBED_MODEL, "input": inputs, "input_type": kind, "encoding_format": "base64_int8"})
    if r.status_code != 200:
        raise EmbedError(r.status_code, r.text)
    got = r.json()
    from ..ai import costlog   # 12 Dec 2026: what each embedding request cost, from the usage Perplexity returns (it was not kept anywhere)
    await costlog.log_call("doc-embed" if kind == "document" else "doc-query", "perplexity", EMBED_MODEL, costlog.perplexity_usage(got))
    return got


STOP = {401: "the Perplexity key was refused (401)", 403: "the Perplexity key may not use embeddings (403)", 429: "Perplexity asked for fewer requests (429)"}


def windows(passages: List[Tuple[int, str]], limit: int = DOC_CHARS) -> List[List[Tuple[int, str]]]:
    """A document's passages, in order, in windows small enough to embed as one document. Pure: tested."""
    out: List[List[Tuple[int, str]]] = [[]]
    size = 0
    for pid, text in passages:
        if out[-1] and size + len(text) > limit:
            out.append([])
            size = 0
        out[-1].append((pid, text))
        size += len(text)
    return [w for w in out if w]


async def embed_pending(store: Any, key: str, max_minutes: float = 20.0, max_docs: int = 400, client: Optional[httpx.AsyncClient] = None) -> Dict[str, Any]:
    """Embeds the passages not embedded yet, a document at a time (each passage in its document's context), newest documents first."""
    if not key:
        return {"embedded": 0, "skipped": "PERPLEXITY_API_KEY is not set"}
    deadline = time.monotonic() + max_minutes * 60
    own = client is None
    client = client or httpx.AsyncClient(timeout=120.0)
    embedded = requests = docs = skipped = 0
    error: Optional[str] = None
    try:
        async with store.pool.acquire() as conn:
            links = [r["link"] for r in await conn.fetch(
                f"SELECT link FROM doc_passages WHERE {PENDING} GROUP BY link ORDER BY max(filed) DESC NULLS LAST LIMIT $1", max_docs)]   # nosec B608 - a constant
        batch: List[List[Tuple[int, str]]] = []
        size = 0

        async def send(group: List[List[Tuple[int, str]]]) -> None:
            """One request; when Perplexity refuses a group of documents, each is sent alone, and one refused alone is marked skipped."""
            nonlocal embedded, requests, skipped
            try:
                got = await _embed(client, key, [[t for _, t in w] for w in group], "document")
            except EmbedError as e:
                requests += 1
                if e.status in STOP or e.status >= 500:
                    raise
                if len(group) > 1:
                    for w in group:
                        await send([w])
                    return
                async with store.pool.acquire() as conn2:
                    await conn2.executemany("UPDATE doc_passages SET emb_model = $1 WHERE id = $2", [(f"skipped:{e.status}", pid) for pid, _ in group[0]])
                skipped += len(group[0])
                log.warning("passages: Perplexity refused one document window (%s); its passages stay keyword-only", e.status)
                return
            requests += 1
            updates = []
            for i, item in enumerate(got.get("data") or []):
                vecs = item.get("data") if isinstance(item, dict) and isinstance(item.get("data"), list) else [item]
                for j, v in enumerate(vecs):
                    pid = group[i][j][0]
                    updates.append((decode(v["embedding"]), EMBED_MODEL, pid))
            async with store.pool.acquire() as conn2:
                await conn2.executemany("UPDATE doc_passages SET emb = $1, emb_model = $2 WHERE id = $3", updates)
            embedded += len(updates)

        async def flush() -> None:
            nonlocal batch, size
            if not batch:
                return
            group, batch, size = batch, [], 0
            await send(group)

        for link in links:
            if time.monotonic() > deadline:
                break
            async with store.pool.acquire() as conn:
                rows = await conn.fetch(f"SELECT id, symbol, kind, filed, page, text FROM doc_passages WHERE link = $1 AND {PENDING} ORDER BY page, part", link)   # nosec B608 - a constant
            for w in windows([(r["id"], header(r["symbol"], r["kind"], r["filed"], r["page"]) + r["text"]) for r in rows]):
                chars = sum(len(t) for _, t in w)
                if batch and (size + chars > REQ_CHARS or len(batch) >= 500):
                    await flush()
                batch.append(w)
                size += chars
            docs += 1
        await flush()
    except EmbedError as e:          # the key refused, too many requests, or Perplexity down: what is embedded stays; the next run continues
        error = STOP.get(e.status) or f"Perplexity answered {e.status}"
    except httpx.HTTPError as e:
        error = f"Perplexity could not be reached ({type(e).__name__})"
    finally:
        if own:
            await client.aclose()
    return {"embedded": embedded, "documents": docs, "requests": requests, "skipped": skipped, "model": EMBED_MODEL, **({"error": error} if error else {})}


_QCACHE: "OrderedDict[str, np.ndarray]" = OrderedDict()


@_ai_feature("query_vector")   # task #794 (F2): its outside AI calls follow this feature's mode
async def embed_query(key: str, text: str, client: Optional[httpx.AsyncClient] = None) -> Optional[np.ndarray]:
    """The question's meaning (a query embedding), unit length; None when it cannot be had (no key, a fault): keywords answer alone."""
    if not key or not text.strip():
        return None
    from .. import ai_modes
    if not ai_modes.outside("query_vector"):        # task #794 (F2): local mode: keywords and FinLit's own vectors answer
        return None
    q = text.strip()[:2000]
    if q in _QCACHE:
        _QCACHE.move_to_end(q)
        return _QCACHE[q]
    try:
        if client is None:
            async with httpx.AsyncClient(timeout=15.0) as c:
                got = await _embed(c, key, q, "query")
        else:
            got = await _embed(client, key, q, "query")
        v = as_matrix([decode(got["data"][0]["embedding"])])[0]
    except Exception:
        log.warning("passages: the question could not be embedded; keywords only", exc_info=True)
        return None
    _QCACHE[q] = v
    while len(_QCACHE) > 500:
        _QCACHE.popitem(last=False)
    return v


# ---------------------------------------------------------------------------------------------------- search
def fuse(*ranked: Sequence[int], k: int = RRF_K) -> List[Tuple[int, float]]:
    """Reciprocal rank fusion of ranked id lists: score = sum of 1 / (k + rank). Pure: tested."""
    score: Dict[int, float] = {}
    for ids in ranked:
        for rank, pid in enumerate(ids, 1):
            score[pid] = score.get(pid, 0.0) + 1.0 / (k + rank)
    return sorted(score.items(), key=lambda x: -x[1])


def _filters(symbols: Optional[Sequence[str]], kinds: Optional[Sequence[str]], since: Optional[Any], start: int,
             until: Optional[Any] = None, links: Optional[Sequence[str]] = None) -> Tuple[str, List[Any]]:
    where, args = [], []
    if symbols:
        args.append([s.upper() for s in symbols])
        where.append(f"symbol = ANY(${start + len(args) - 1})")
    if kinds:
        args.append(list(kinds))
        where.append(f"kind = ANY(${start + len(args) - 1})")
    if since:
        args.append(since)
        where.append(f"filed >= ${start + len(args) - 1}")
    if until:
        args.append(until)
        where.append(f"filed <= ${start + len(args) - 1}")
    if links is not None:
        args.append(list(links))
        where.append(f"link = ANY(${start + len(args) - 1})")
    return (" AND " + " AND ".join(where)) if where else "", args


KW_POOL = 300               # passages matching any word, scored by how rare each word is


def idf(n: int, df: int) -> float:
    """How much a word tells, BM25's way: rare words count more than common ones ("GNPA" over "quarter"). Pure: tested."""
    import math
    return math.log((n - df + 0.5) / (df + 0.5) + 1.0)


async def _keyword(conn: Any, q: str, flt: str, fargs: List[Any]) -> List[int]:
    """The best passages by keywords: those holding any of the question's words, each scored by the sum of the rarity (idf) of the words it holds,
    a passage holding them all first. Multibagg's lesson: without idf a common word weighs as much as a rare code."""
    words = [r["w"] for r in await conn.fetch("SELECT DISTINCT unnest(tsvector_to_array(to_tsvector('english', $1))) AS w", q)][:12]
    if not words:
        return []
    anyq = " | ".join("'" + w.replace("'", "''") + "'" for w in words)
    n = await conn.fetchval(f"SELECT count(*) FROM doc_passages WHERE length($1::text) >= 0{flt}", q, *fargs) or 1   # the filters number from $2   # nosec B608 - fixed fragments (the filters of _filters, constants), every value bound
    df = {}
    for w in words:
        df[w] = await conn.fetchval(f"SELECT count(*) FROM doc_passages WHERE tsv @@ to_tsquery('simple', $1){flt}", "'" + w.replace("'", "''") + "'", *fargs)   # nosec B608 - fixed fragments (the filters of _filters, constants), every value bound
    rows = await conn.fetch(f"SELECT id, tsvector_to_array(tsv) AS lex, ts_rank_cd(tsv, to_tsquery('simple', $1)) AS r FROM doc_passages "   # nosec B608 - fixed fragments (the filters of _filters, constants), every value bound
                            f"WHERE tsv @@ to_tsquery('simple', $1){flt} ORDER BY r DESC, filed DESC NULLS LAST, link, page, part LIMIT {KW_POOL}", anyq, *fargs)
    weight = {w: idf(int(n), int(df[w] or 0)) for w in words}
    scored = []
    for r in rows:
        held = set(r["lex"]) & set(words)
        score = sum(weight[w] for w in held) * (1.5 if len(held) == len(words) else 1.0) + float(r["r"]) * 0.01
        scored.append((score, r["id"]))
    # equal scores keep the query's order: the newest filing first, then reading order (document, page, part). Without that last part the
    # order of equal rows was Postgres's physical order, which moves as deletes free space: the same question listed a different first page
    # (OWN-AI, 22 Dec 2026, test_ask_615's flake). sort() is stable.
    scored.sort(key=lambda x: -x[0])
    return [pid for _, pid in scored[:CANDIDATES]]


async def latest_links(conn: Any, symbols: Optional[Sequence[str]], kinds: Optional[Sequence[str]]) -> List[str]:
    """The newest kept document of each company and kind (Multibagg's latest-document-per-group; task #618). Two filed the same day (a presentation
    and its revised copy) go to the one read last, then by link, so the answer never depends on the table's order (22 Dec 2026: the tie was left to
    Postgres, which sometimes picked an older copy and the search found nothing)."""
    flt, fargs = _filters(symbols, kinds, None, 1)
    rows = await conn.fetch(f"SELECT DISTINCT ON (symbol, kind) link FROM document_pages WHERE passages_at IS NOT NULL{flt} "   # nosec B608 - fixed fragments (the filters of _filters), every value bound
                            "ORDER BY symbol, kind, filed DESC NULLS LAST, read_at DESC NULLS LAST, link", *fargs)
    return [r["link"] for r in rows]


def _local(feature: str) -> bool:
    try:
        from .. import ai_modes
    except ImportError:                      # before task #794's switch is deployed: today's behaviour
        return False
    return not ai_modes.outside(feature)


def own_query_first() -> bool:
    """Task #808 (B1b): the question-vector AI mode (task #794, finlit/ai_modes.py) is local or off, or outside AI is off; task #809 (F4 part 3):
    also when the passage-vector mode is, since Perplexity's question vector cannot search passages that only have our vectors. Before that
    switch is deployed, never: Perplexity's vector stays whenever its key is set."""
    return _local("query_vector") or _local("passage_vectors")


def own_passages_only() -> bool:
    """Task #809 (F4 part 3, NO-API.md row 5): the passage-vector AI mode is local or off: doc-index no longer sends passages to Perplexity; our own
    vectors (job own-embed, B1) are the passages' meaning. Perplexity's stored vectors are kept as they are."""
    return _local("passage_vectors")


async def search(store: Any, query: str, symbols: Optional[Sequence[str]] = None, kinds: Optional[Sequence[str]] = None, since: Optional[Any] = None,
                 k: int = 6, key: str = "", qvec: Optional[np.ndarray] = None, until: Optional[Any] = None, latest: bool = False,
                 rerank_key: str = "", rerank_client: Any = None, redis: Any = None, env: Optional[Dict[str, str]] = None,
                 own_qv: Optional[np.ndarray] = None, own_model: Optional[str] = None, local_rerank: bool = False) -> Dict[str, Any]:
    """The best pages for the question across the kept documents: keyword and meaning searches fused, grouped by page, each page whole.
    With own_qv (the question's vector from our own model, task #759, ask/ownvec.py) the meaning comes from FinLit's own vectors instead of
    Perplexity's: the retrieval test's "own" modes, and the live search once that test shows ours are not worse.
    Narrowed first by company, kind of document, filing dates and (latest) the newest document of each company and kind (task #618).
    With the Anthropic key (rerank_key), the 30 best pages are re-ordered by a reader before the best k are kept (task #622, ask/rerank.py)."""
    from . import rerank as RR
    q = (query or "").strip()
    if store is None or not q:
        return {"pages": [], "searched": 0}
    kw: List[int] = []
    dense: List[int] = []
    async with store.pool.acquire() as conn:
        links = await latest_links(conn, symbols, kinds) if latest else None
        if links is not None and not links:
            return {"pages": [], "searched": 0, "keyword": 0, "meaning": 0}
        flt, fargs = _filters(symbols, kinds, since, 2, until, links)
        kw = await _keyword(conn, q, flt, fargs)
        if own_qv is None and qvec is None and (not key or own_query_first()):
            # task #808 (B1b, F4 part 2): our own question vector (bge-small, in the image) in place of Perplexity's when the question-vector AI
            # mode is local or there is no Perplexity key, while the server's memory switch OWN_QUERY_VECTORS is on (learn/search.query_vector)
            from ..learn.search import query_vector
            own_qv, own_model = await asyncio.to_thread(query_vector, q)
        qv = None if own_qv is not None else (qvec if qvec is not None else await embed_query(key, q))
        if own_qv is not None and own_model:
            from . import ownvec
            flt1, fargs1 = _filters(symbols, kinds, since, 1, until, links)
            ids = [str(r["id"]) for r in await conn.fetch(f"SELECT id FROM doc_passages WHERE true{flt1} ORDER BY filed DESC NULLS LAST LIMIT {DENSE_ROWS}", *fargs1)]   # nosec B608 - fixed fragments (the filters of _filters, constants), every value bound
            dense = [int(r) for r, _ in await ownvec.search(conn, "passage", own_qv, own_model, refs=ids)]
        if qv is not None:
            flt1, fargs1 = _filters(symbols, kinds, since, 1, until, links)
            rows = await conn.fetch(f"SELECT id, emb FROM doc_passages WHERE emb IS NOT NULL{flt1} ORDER BY filed DESC NULLS LAST LIMIT {DENSE_ROWS}", *fargs1)   # nosec B608 - fixed fragments (the filters of _filters, constants), every value bound
            if rows:
                sims = cosine([bytes(r["emb"]) for r in rows], qv)     # a chunk at a time (21 Dec 2026: the whole matrix took ~469 MB)
                top = np.argsort(-sims)[:CANDIDATES]
                dense = [rows[int(i)]["id"] for i in top]
        fused = fuse(kw, dense)
        if not fused:
            return {"pages": [], "searched": 0, "keyword": 0, "meaning": len(dense)}
        found_by = {pid: ("keywords and meaning" if pid in kw and pid in dense else "keywords" if pid in kw else "meaning") for pid, _ in fused}
        hits = await conn.fetch("SELECT id, link, symbol, kind, filed, page, text FROM doc_passages WHERE id = ANY($1)", [pid for pid, _ in fused])
        by_id = {r["id"]: r for r in hits}
        # task #800 (F4 = B5): our own re-ranker reads the pool when the re-ranker's AI mode is local (or the retrieval test asks for it)
        from . import ownrank
        local = (local_rerank or ownrank.mode_is_local()) and ownrank.available()
        reading = (rerank_key or rerank_client is not None or local) and RR.settings_of(env)["on"]
        pool = max(k, RR.POOL) if reading else k
        pages: "OrderedDict[Tuple[str, int], Dict[str, Any]]" = OrderedDict()
        best_text: Dict[Tuple[str, int], str] = {}
        for pid, sc in fused:
            r = by_id.get(pid)
            if r is None:
                continue
            key2 = (r["link"], r["page"])
            if key2 not in pages:
                if len(pages) >= pool:
                    continue
                pages[key2] = {"symbol": r["symbol"], "document": r["kind"], "filed": r["filed"].isoformat() if r["filed"] else None, "page": r["page"],
                               "link": r["link"], "score": round(sc, 4), "foundBy": found_by[pid]}
                best_text[key2] = r["text"] or ""
        reranked: Optional[Dict[str, Any]] = None
        if reading:      # task #622: the reader re-orders the pool; every page is kept in the order, the best k go on
            keys = list(pages)
            items = [{**pages[x], "excerpt": RR.excerpt(best_text[x], q)} for x in keys]
            new, reranked = await RR.rerank(q, items, k, rerank_key, client=rerank_client, env=env, redis=redis, local=local)
            if new is not None:
                for i in new:
                    pages[keys[i]]["fusedRank"] = i + 1      # where the fused search had put it
                pages = OrderedDict((keys[i], pages[keys[i]]) for i in new)
        pages = OrderedDict(list(pages.items())[:k])
        titles = {r["link"]: r["title"] for r in await conn.fetch("SELECT link, title FROM document_pages WHERE link = ANY($1)", list({l for l, _ in pages}))}
        for (link, page), p in pages.items():
            parts = await conn.fetch("SELECT text FROM doc_passages WHERE link = $1 AND page = $2 ORDER BY part", link, page)
            text = "\n".join(x["text"] for x in parts)
            p["title"] = titles.get(link)
            p["text"] = text[:PAGE_CHARS] + ("…" if len(text) > PAGE_CHARS else "")
    return {"pages": list(pages.values()), "searched": len(fused), "keyword": len(kw), "meaning": len(dense), **({"reranked": reranked} if reranked else {})}


async def stats(store: Any) -> Dict[str, Any]:
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT (SELECT count(*) FROM document_pages) AS documents, (SELECT count(*) FROM document_pages WHERE passages_at IS NOT NULL) AS indexed, "
                                "count(*) AS passages, count(*) FILTER (WHERE emb IS NOT NULL) AS embedded FROM doc_passages")
    return {k: int(v or 0) for k, v in dict(r).items()}


async def embedding_due(store: Any, key: str) -> bool:
    """True when (with the key) a passage waits for Perplexity's meaning. Never in the passage-vector local mode (task #809: our vectors come from
    own-embed, nothing is sent to Perplexity). Database only, milliseconds."""
    if own_passages_only() or not key:
        return False
    async with store.pool.acquire() as conn:
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 FROM doc_passages WHERE {PENDING})"))   # nosec B608 - a constant


async def has_work(store: Any, key: str) -> bool:
    """True when a kept document has no passages, or (with the key) a passage waits for its meaning. Database only, milliseconds."""
    async with store.pool.acquire() as conn:
        if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM document_pages WHERE passages_at IS NULL)"):
            return True
    return await embedding_due(store, key)


@_ai_feature("passage_vectors")   # task #794 (F2): its outside AI calls follow this feature's mode
async def run(store: Any, key: str, max_minutes: float = 25.0, limit: int = 400) -> Dict[str, Any]:
    """The doc-index job: passages for documents without them, then the meaning of passages without it; resumable (each run continues)."""
    started = time.monotonic()
    made = await index_missing(store, limit=limit, deadline=started + max_minutes * 60 * 0.4)
    left = max(1.0, max_minutes - (time.monotonic() - started) / 60)
    if own_passages_only():
        # task #809 (F4 part 3): the passage-vector mode is local: the passages are cut (the keyword search's step) and their meaning comes
        # from FinLit's own vectors (job own-embed); nothing is sent to Perplexity
        emb: Dict[str, Any] = {"skipped": "the passage-vector AI mode is local: FinLit's own vectors (job own-embed) are the passages' meaning"}
    else:
        emb = await embed_pending(store, key, max_minutes=left, max_docs=limit)
    status = "partial" if emb.get("error") else "ok"     # the passages (keyword search) are the essential step; their meaning is the optional one
    return {"status": status, **({"reason": emb["error"]} if emb.get("error") else {}), "indexed": made, "embedded": emb, "totals": await stats(store),
            "seconds": round(time.monotonic() - started, 1)}



# ---------------------------------------------------------------------------------------------------- the tool
KINDS = ("Results filing", "Investor presentation", "Call transcript", "Annual report", "Investor day")
SOURCE = ("FinLit's Documents: the companies' own results filings, investor presentations, call transcripts and annual reports as filed, kept "
          "by FinLit (finlitventures.com/documents)")


async def funnel_search(store: Any, query: str, given: Dict[str, Any], key: str = "", k: int = 6, qvec: Optional[np.ndarray] = None,
                        rerank_key: str = "", rerank_client: Any = None, env: Optional[Dict[str, str]] = None,
                        own_qv: Optional[np.ndarray] = None, own_model: Optional[str] = None, local_rerank: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The metadata-first funnel (task #618): the documents the question is about (ask/funnel.py), searched; when nothing matches there, wider
    one step at a time (the period, then the kind of document; never another company). Returns the pages and what the search was narrowed by."""
    from . import funnel as FN
    p = FN.plan(query, given, await FN.known_companies(store))
    got: Dict[str, Any] = {"pages": [], "searched": 0}
    used, widened = p, []
    for step, q in FN.steps(p):
        if step:
            widened.append(step)
        used = q
        got = await search(store, query, q["symbols"] or None, q["kinds"] or None, q["since"], k=k, key=key, qvec=qvec, until=q["until"],
                           latest=q["latest"], rerank_key=rerank_key, rerank_client=rerank_client, redis=getattr(store, "redis", None), env=env,
                           own_qv=own_qv, own_model=own_model, local_rerank=local_rerank)
        if got["pages"]:
            break
    out = FN.describe(used, widened if got["pages"] else [])
    out["askedPeriod"] = p.get("period")
    return got, out


async def search_documents(gw: Any, a: Dict[str, Any]) -> Any:
    from ..mcp.tools import Out
    from . import docstore
    store = docstore.store_of(gw)
    settings = getattr(getattr(getattr(gw, "app", None), "state", None), "settings", None)
    key = str(getattr(settings, "perplexity_api_key", "") or "")
    reader = str(getattr(settings, "anthropic_api_key", "") or "")       # task #622: the reranker uses the key FinLit already has
    query = str(a.get("query") or "")
    try:
        got, funnel = await funnel_search(store, query, a, key=key, k=int(a.get("limit") or 6), rerank_key=reader)
    except Exception:
        log.warning("passages: the search failed", exc_info=True)
        got, funnel = {"pages": [], "searched": 0}, None
    arts: List[Dict[str, Any]] = []
    if got["pages"] and store is not None:
        try:     # task #620: the checked article of the documents the best pages come from, read before the pages
            from .articles import articles_for
            async with store.pool.acquire() as conn:
                arts = await articles_for(conn, list(dict.fromkeys(p["link"] for p in got["pages"])), limit=2)
        except Exception:
            log.warning("passages: the articles could not be read", exc_info=True)
    kpi_list: List[Dict[str, Any]] = []
    if got["pages"] and store is not None:
        try:     # task #763 (FinLit AI A2): the industry KPIs of the companies the best pages come from (at most two), each with its page
            from . import kpis
            async with store.pool.acquire() as conn:
                for sym in list(dict.fromkeys(str(p.get("symbol") or "") for p in got["pages"] if p.get("symbol")))[:2]:
                    c = kpis.compact_company(await kpis.for_company(conn, sym))
                    if c["measures"]:
                        kpi_list.append(c)
        except Exception:
            log.warning("passages: the KPIs could not be read", exc_info=True)
    learn: List[Dict[str, Any]] = []
    if len(query.strip()) >= 2 and hasattr(gw, "json"):
        try:     # task #760 (plan B2): the Learn docs join the same search: the best pieces of FinLit's sector and industry docs this member's plan opens
            syms = ",".join(x for x in [str(a.get("symbol") or "")] + str(a.get("symbols") or "").split(",") if x.strip())
            lr = await gw.json("/api/learn/pieces", {"q": query, "symbols": syms, "limit": 3})
            learn = list((lr or {}).get("pieces") or [])[:3]
        except Exception:
            log.info("passages: the Learn pieces could not be read", exc_info=True)
    period = (funnel or {}).get("askedPeriod")
    notes = ["Each page is the company's own text, as filed. Cite it as [<document>, <filed date>, p.<page>]. A figure is taken from the page, never "
             "worked out from memory."]
    if funnel and funnel["widened"]:
        notes.append("Nothing matched within " + ", ".join({"period": f"the period asked ({period})", "document": "the kind of document asked"}[w]
                                                            for w in funnel["widened"])
                     + "; these pages are from other documents. Say so in the answer and give each page's own date; never present them as the period asked.")
    if arts:
        notes.append("articles: FinLit's article of each document the pages come from, in sections, every point checked word for word against its "
                     "page. Use them for the document's overview, guidance, segments and risks; cite a point as [<document>, <filed date>, p.<page>] "
                     "like a page.")
    if kpi_list:
        from .kpis import RULE as KPI_RULE
        notes.append(KPI_RULE)
    if not got["pages"]:
        notes.append("No kept page matches; read_company_document reads a document whole, search_company_filings lists the filings by quarter.")
    if learn:
        notes.append("learn: the parts of FinLit Learn's sector and industry docs that match (FinLit's own description of the industry and its "
                     "companies, with its as-of date), for context around the filings. Cite each by its cite line, never as a company filing; a "
                     "figure from the filing pages above wins over one from a Learn piece.")
    return Out({"query": query, "companies": (funnel or {}).get("companies", "all"), "narrowedBy": funnel, **({"articles": arts} if arts else {}),
                **got, **({"kpis": kpi_list} if kpi_list else {}), **({"learn": learn} if learn else {})},
               source=SOURCE, routes=["/documents"], notes=notes)


def tool() -> Any:
    from ..mcp.tools import Tool
    return Tool("search_documents", "Search company documents",
                "Searches every company document FinLit keeps (8 quarters of results filings, investor presentations and earnings-call transcripts, "
                "and the two newest annual reports of each company) by keywords and by meaning, and returns the best pages whole, each with its "
                "document, date and page number. Use it first for anything a company said or disclosed: guidance, segment figures, asset quality, "
                "orders, capex, management commentary, risks, a number inside a filing; for one company (symbol), a few (symbols) or the whole "
                "market (neither). It narrows first to the documents asked about (company, kind of document, quarter or year, or the latest), read "
                "from the query when not given, and says when it had to look wider. Then read_company_document for a whole document if needed.",
                {"query": {"type": "string", "minLength": 2, "maxLength": 300, "description": "What to find, in the words a filing would use"},
                 "symbol": {"type": "string", "maxLength": 24, "description": "One company's NSE symbol"},
                 "symbols": {"type": "string", "maxLength": 130, "description": "Up to 5 NSE symbols, comma separated, to search several companies"},
                 "document": {"type": "string", "enum": list(KINDS), "description": "Only this kind of document"},
                 "period": {"type": "string", "maxLength": 40, "description": "The quarter or year asked about, as investors write it: Q2 FY27, FY26, "
                            "H1 FY27, or latest (the newest document of each company and kind). Read from the query when left out"},
                 "since": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "Only documents filed on or after this day (YYYY-MM-DD)"},
                 "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 6, "description": "How many pages"}},
                search_documents, ["query"])


# ---------------------------------------------------------------------------------------------------- the retrieval test (Multibagg's "page hit")
EVAL_PROMPT = ("Below is one page of a company filing. Write ONE question an investor might ask that this page answers and that names the company "
               "{symbol}, in the investor's own words (do not copy a long phrase from the page). Reply with the question only.\n\nPAGE:\n{text}")


def sample_pages(rows: List[Dict[str, Any]], n: int) -> List[Dict[str, Any]]:
    """Pages for the test, Multibagg's way: from each document, pages a sixth, a half and five sixths of the way in (never page one of a document
    of three pages or more), spread over the kinds of document. Pure: tested."""
    by_doc: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        by_doc.setdefault(r["link"], []).append(r)
    picks: List[Dict[str, Any]] = []
    for doc in by_doc.values():
        doc.sort(key=lambda r: (r["page"], r.get("part", 0)))
        pages = sorted({r["page"] for r in doc})
        if len(pages) >= 3:
            pages = pages[1:]
        for frac in (1 / 6, 1 / 2, 5 / 6):
            pg = pages[min(len(pages) - 1, int(len(pages) * frac))]
            hit = next(r for r in doc if r["page"] == pg)
            if hit not in picks:
                picks.append(hit)
    by_kind: Dict[str, List[Dict[str, Any]]] = {}
    for p in picks:
        by_kind.setdefault(p["kind"], []).append(p)
    out: List[Dict[str, Any]] = []
    while len(out) < n and any(by_kind.values()):
        for k in list(by_kind):
            if by_kind[k] and len(out) < n:
                out.append(by_kind[k].pop(0))
    return out


TESTSET_KEY = "doc-search-testset"       # mf_meta: the frozen questions, so one week's numbers compare with the last (task #623)
HISTORY_KEY = "doc-search-history"       # mf_meta: the summary of the last HISTORY_RUNS runs
HISTORY_RUNS = 26
SEARCH_SECONDS = 30.0      # one search of the retrieval test at most (task #623): a slow call is cut and named a timeout
MODES = ("keywords", "both", "funnel", "reranked", "own", "own-funnel", "own-reranked", "local-reranked", "own-local-reranked")   # task #800: *local-reranked: our own re-ranker   # own*: FinLit's own vectors (task #759) in place of Perplexity's


async def _write_question(client: Any, model: str, p: Dict[str, Any]) -> Optional[str]:
    try:
        msg = await client.messages.create(model=model, max_tokens=120, messages=[{"role": "user", "content": EVAL_PROMPT.format(symbol=p["symbol"], text=p["text"][:3000])}])
        from ..ai import costlog   # 12 Dec 2026: the weekly test's question-writing cost
        await costlog.log_call("doc-search-test", "claude", model, costlog.anthropic_usage(msg))
    except Exception:
        log.warning("retrieval test: no question for %s p.%s", p["link"], p["page"], exc_info=True)
        return None
    q = " ".join("".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "text") == "text").split())
    return q[:400] or None


async def frozen_questions(store: Any, client: Any, model: str, n: int, deadline: Optional[float] = None) -> Tuple[List[Dict[str, Any]], int]:
    """The frozen questions (task #623): those kept from earlier runs whose page still exists, topped up to n with questions written for newly
    sampled pages. Pages are sampled from passages that have their meaning when any has (the test then measures the search, not how far the
    embedding job has got), spread over documents by a stable hash of the link (not the alphabet). Returns (items, how many were new)."""
    from ..mf import _meta, _set_meta
    async with store.pool.acquire() as conn:
        saved = (await _meta(conn, TESTSET_KEY) or {}).get("items") or []
        live = set()
        if saved:
            live = {(r["link"], r["page"]) for r in await conn.fetch(
                "SELECT DISTINCT link, page FROM doc_passages WHERE (link, page) IN (SELECT * FROM unnest($1::text[], $2::int[]))",
                [x["link"] for x in saved], [int(x["page"]) for x in saved])}
    keep = [x for x in saved if (x["link"], int(x["page"])) in live][:n]
    made = 0
    if len(keep) < n and client is not None:      # task #794 (F2): with no writer (no key, local mode) only the frozen questions are asked
        async with store.pool.acquire() as conn:
            dense = bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM doc_passages WHERE emb IS NOT NULL)"))
            rows = [dict(r) for r in await conn.fetch(
                "SELECT * FROM (SELECT DISTINCT ON (link, page) link, symbol, kind, page, part, text FROM doc_passages WHERE length(text) > 400 "
                "AND ($1 = false OR emb IS NOT NULL) ORDER BY link, page, part) x ORDER BY md5(link), page LIMIT 20000", dense)]
        used = {(x["link"], int(x["page"])) for x in keep}
        for p in sample_pages(rows, 3 * n):
            if len(keep) >= n or (deadline is not None and time.monotonic() > deadline):
                break
            if (p["link"], p["page"]) in used:
                continue
            q = await _write_question(client, model, p)
            if q:
                keep.append({"link": p["link"], "page": int(p["page"]), "symbol": p["symbol"], "kind": p["kind"], "question": q})
                used.add((p["link"], p["page"]))
                made += 1
    if made or len(keep) != len(saved):
        async with store.pool.acquire() as conn:
            await _set_meta(conn, TESTSET_KEY, {"items": keep, "model": model})
    return keep, made


@_ai_feature("retrieval_test")   # task #794 (F2): its outside AI calls follow this feature's mode
async def evaluate(store: Any, anthropic_key: str, perplexity_key: str, n: int = 60, model: str = "claude-haiku-5-5", k: int = 6,
                   max_minutes: Optional[float] = None, client: Any = None) -> Dict[str, Any]:
    """The retrieval test: for each frozen question (written for one page), the search in each mode; how often that page comes back first and
    within k, by kind of document: keywords alone, keywords and meaning, the funnel (#618: the company, kind and period read from the question,
    nothing given) and the funnel re-ranked by the reader (#622). No answer is written; only the search is tested. Kept with the last runs'
    summaries so a change shows week on week (task #623)."""
    from ..mf import _meta, _set_meta
    started = time.monotonic()
    deadline = started + max_minutes * 60 if max_minutes else None
    from .. import ai_modes
    if not ai_modes.outside("retrieval_test"):   # task #794 (F2, NO-API.md row 6): local mode: the frozen set, no writer, no outside reader
        anthropic_key, perplexity_key, client = "", "", None
    elif client is None and anthropic_key:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=anthropic_key, max_retries=2, timeout=60.0)
    items, made = await frozen_questions(store, client, model, n, deadline)
    from . import ownvec
    enc = ownvec.encoder()
    res: Dict[str, Dict[str, int]] = {}
    errors, tested, stopped = 0, 0, None
    errors_by: Dict[str, Dict[str, int]] = {}
    seconds_by: Dict[str, float] = {}
    vecs: Dict[int, Tuple[Any, Any]] = {}

    def wanted(mode: str, ov: Any) -> bool:
        if mode == "both" and not perplexity_key:
            return False
        if mode.startswith("own") and ov is None:
            return False
        if mode.endswith("local-reranked"):      # task #800: only when the image has our re-ranker
            from . import ownrank
            return ownrank.available()
        if mode.endswith("reranked") and not anthropic_key:     # task #794: no reader, so no re-ranked mode (never the funnel under its name)
            return False
        return True

    async def one(mode: str, p: Dict[str, Any], qv: Any, ov: Any) -> Dict[str, Any]:
        if mode == "own":
            return await search(store, p["question"], symbols=[p["symbol"]], k=k, own_qv=ov, own_model=enc.version)
        if mode == "own-funnel":
            return (await funnel_search(store, p["question"], {}, k=k, own_qv=ov, own_model=enc.version))[0]
        if mode == "own-local-reranked":     # task #800: our vectors, then our own re-ranker (no outside call at all)
            return (await funnel_search(store, p["question"], {}, k=k, own_qv=ov, own_model=enc.version, local_rerank=True))[0]
        if mode == "local-reranked":         # task #800: the funnel with Perplexity's vectors when there, then our own re-ranker
            return (await funnel_search(store, p["question"], {}, key=perplexity_key, k=k, qvec=qv, local_rerank=True))[0]
        if mode == "own-reranked":
            return (await funnel_search(store, p["question"], {}, k=k, own_qv=ov, own_model=enc.version, rerank_key=anthropic_key))[0]
        if mode == "funnel":
            return (await funnel_search(store, p["question"], {}, key=perplexity_key, k=k, qvec=qv))[0]
        if mode == "reranked":
            return (await funnel_search(store, p["question"], {}, key=perplexity_key, k=k, qvec=qv, rerank_key=anthropic_key))[0]
        return await search(store, p["question"], symbols=[p["symbol"]], k=k, key=perplexity_key if mode == "both" else "",
                            qvec=qv if mode == "both" else None)

    async def ask(i: int, p: Dict[str, Any], modes: Sequence[str]) -> None:
        nonlocal errors
        if i not in vecs:
            qv = await embed_query(perplexity_key, p["question"]) if perplexity_key else None     # the question's meaning once, for every mode
            ov = enc.query(p["question"]) if enc is not None else None                            # and once from our own model (task #759)
            vecs[i] = (qv, ov)
        qv, ov = vecs[i]
        target = (p["link"], int(p["page"]))
        for mode in modes:
            if not wanted(mode, ov):
                continue
            t0 = time.monotonic()
            try:     # one search is cut at SEARCH_SECONDS, so a slow call never eats the run (task #623, 22 Dec 2026)
                got = await asyncio.wait_for(one(mode, p, qv, ov), timeout=SEARCH_SECONDS)
            except Exception as e:
                name = "timeout" if isinstance(e, asyncio.TimeoutError) else type(e).__name__
                log.warning("retrieval test: the %s search failed (%s)", mode, name, exc_info=name != "timeout")
                errors += 1
                errors_by.setdefault(mode, {})[name] = errors_by.get(mode, {}).get(name, 0) + 1
                continue
            finally:
                seconds_by[mode] = seconds_by.get(mode, 0.0) + (time.monotonic() - t0)
            pages = [(x["link"], x["page"]) for x in got["pages"]]
            t = res.setdefault(f"{mode}:{p['kind']}", {"asked": 0, "first": 0, "within": 0})
            t["asked"] += 1
            t["first"] += int(bool(pages) and pages[0] == target)
            t["within"] += int(target in pages)

    # Task #623 (22 Dec 2026): the run stopped at its limit with 12 of 60 asked (about 16 s a search, nine modes), so the measure was not real.
    # Every question gets the core modes first; the re-ranked modes (a reader or our re-ranker on every candidate: the slow ones) follow while
    # time is left, each mode's share counted over the questions it was asked.
    core = [m for m in MODES if not m.endswith("reranked")]
    slow = [m for m in MODES if m.endswith("reranked")]
    for i, p in enumerate(items):
        if deadline is not None and time.monotonic() > deadline:
            stopped = f"time: {tested} of {len(items)} questions tested"
            break
        tested += 1
        await ask(i, p, core)
    reranked_tested, reranked_stopped = 0, None
    if not stopped:
        for i, p in enumerate(items):
            if deadline is not None and time.monotonic() > deadline:
                reranked_stopped = f"time: {reranked_tested} of {len(items)} questions re-ranked"
                break
            reranked_tested += 1
            await ask(i, p, slow)
    summary = {}
    for mode in MODES:
        rows_ = [v for kk, v in res.items() if kk.startswith(mode + ":")]
        asked = sum(v["asked"] for v in rows_)
        if asked:
            summary[mode] = {"asked": asked, "firstPct": round(100 * sum(v["first"] for v in rows_) / asked, 1),
                             f"within{k}Pct": round(100 * sum(v["within"] for v in rows_) / asked, 1)}
    learn: Optional[Dict[str, Any]] = None       # task #844 (B2): FinLit Learn's pieces on their own question set, keywords and our vectors
    try:
        from ..learn import evaluate as learn_eval
        left = 300.0 if deadline is None else max(0.0, min(300.0, deadline - time.monotonic()))
        if left > 30:
            async with store.pool.acquire() as conn:
                learn = await learn_eval.measure(conn, enc, max_seconds=left)
    except Exception as e:      # the Learn part never fails the filings' test
        log.warning("retrieval test: the Learn pieces could not be measured", exc_info=True)
        learn = {"error": f"{type(e).__name__}"}
    out: Dict[str, Any] = {"status": "ok" if tested else "partial", "summary": summary, "byKind": res, "questions": len(items), "tested": tested,
                           **({"learn": learn} if learn is not None else {}),
                           "newQuestions": made, "errors": errors, "errorsByMode": errors_by,
                           "secondsByMode": {m: round(v, 1) for m, v in seconds_by.items()}, "rerankedTested": reranked_tested,
                           **({"rerankedStopped": reranked_stopped} if reranked_stopped else {}),
                           "coverage": await stats(store), "seconds": round(time.monotonic() - started, 1),
                           "ownCoverage": (await ownvec.stats(store, enc.version)) if enc is not None else {"model": None, "reason": "the embedding model is not in this image"},
                           **({"stopped": stopped} if stopped else {})}
    if not items:
        out["reason"] = "no page to test yet (the doc-index job has not split any document)"
    try:
        async with store.pool.acquire() as conn:
            hist = (await _meta(conn, HISTORY_KEY) or {}).get("runs") or []
            if hist:
                out["previous"] = hist[-1]
            if summary:
                from datetime import datetime, timezone
                lsum = {w: {k: (learn.get(w) or {}).get(k) for k in ("sharePct", "firstPct", "wordsAvg")} for w in ("keywords", "meaning")
                        if isinstance(learn, dict) and learn.get(w)}
                hist = (hist + [{"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tested": tested, "summary": summary,
                                 **({"learn": lsum} if lsum else {})}])[-HISTORY_RUNS:]
                await _set_meta(conn, HISTORY_KEY, {"runs": hist})
    except Exception:
        log.warning("retrieval test: the history could not be kept", exc_info=True)
    return out
