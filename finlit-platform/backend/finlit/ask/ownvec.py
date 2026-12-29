"""FinLit's own vectors (task #759, FinLit AI plan B1; the owner, 18 Dec 2026: "we have to make a proper RAG pipeline and put all this data in
vectors, as ... we will be removing the API AI dependencies and will make our own AI system").

Every page of every kept company filing (doc_passages) and every piece of every FinLit Learn doc (ai_piece: the sections cut at their own
sub-headings, task #760) gets a vector made on our own
server, by the small open model already in the image for the Global Desk's stories (BAAI/bge-small-en-v1.5, int8 ONNX, 34 MB,
scripts/export_embed_model.py): no outside service, no key, no cost per word. Perplexity's vectors (ask/passages.py) stay until the weekly
retrieval test shows ours find the right page as often (docs/finlit-ai/PLAN.md, B1); then the live search switches (B1b).

Measured on 18 Dec 2026 with the image's own model file (one thread): loading it takes the process from 41 to 121 MB; a question (at most 64
tokens) takes 8 ms; passages of 512 tokens take about 263 ms each, 312 MB at the peak in batches of 4 (587 MB in batches of 8; 2 since 24 Dec, BATCH). The
server had 122 MB free at that hour (task #542), so the vectors are made by a job in the jobs container, in the night shift, under the supervisor's
memory gate, and a run pauses and then stops (to continue the next night) whenever the host's free memory falls below OWN_EMBED_MIN_FREE_MB.

- A text longer than the model's window is read in windows of WINDOW tokens with OVERLAP tokens shared, each window starting with the text's
  context line (company, kind of document, date, page; or the Learn doc, section and heading), so a window that never names its company still
  carries it.
- A window's vector is the model's [CLS] state, unit length, kept as 384 signed bytes (x 127): 384 bytes a window against Perplexity's 1,024.
- A question is read with the model's own retrieval instruction (QUERY_PREFIX), as its authors advise for short questions against passages.
- A text's score is its best window's (max over windows), so a long page is never diluted by its other half.
Nothing here ever stops an answer or a job: without the model's files `encoder()` is None and every caller goes on without our vectors."""
from __future__ import annotations

from ..lazymod import lazy

import hashlib
import json
import logging
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

np = lazy("numpy")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)

log = logging.getLogger("finlit.ask.ownvec")

MODEL_DIR = Path(os.environ.get("EMBED_MODEL_DIR", "/app/models/embed"))
DIMS = 384
WINDOW = 512                 # the model's own limit, [CLS] and [SEP] included
OVERLAP = 64                 # tokens shared by two windows of one text


def batch_from(env: Any) -> int:
    """Windows per model call: OWN_EMBED_BATCH, default 2, never below 1. Measured 18 Dec 2026 (one thread, the arena off): 312 MB at the peak in
    batches of 4, 587 MB in batches of 8, so about 69 MB a window over about 37 MB; 2 is about 175 MB. 24 Dec 2026 (for #899, the coordinator: on
    the 2 GB host every MB a job really holds is the website's to lose): 2. The same windows, the same vectors (the attention mask makes the batch
    invisible), about the same time per window on one thread, so a run's box and limit do the same work. MEM measures the first runs."""
    try:
        return max(1, int(env.get("OWN_EMBED_BATCH", "2")))
    except (TypeError, ValueError):
        return 2


BATCH = batch_from(os.environ)
MAX_WINDOWS = 6              # a passage is at most 3,000 characters (passages.PART_CHARS), about 2 windows; a Learn piece is about 1 (task #760)
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
QUERY_TOKENS = 64
CANDIDATES = 30              # as passages.CANDIDATES
DENSE_ROWS = 60_000          # as passages.DENSE_ROWS: a search with no company named looks at the newest this many passages
MIN_FREE_MB = int(os.environ.get("OWN_EMBED_MIN_FREE_MB", "300"))


class Encoder:
    """The image's bge-small model with its tokenizer, for windows of passages and for questions."""

    def __init__(self, folder: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((folder / "meta.json").read_text())
        self.version: str = meta["version"]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("EMBED_THREADS", "1"))
        opts.inter_op_num_threads = 1
        from ..ortopts import apply as _ort_apply
        _ort_apply(opts)                    # the memory arena off (finlit/ortopts.py, 22 Dec 2026)
        self._s = ort.InferenceSession(str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"])
        self._inputs = {i.name for i in self._s.get_inputs()}
        self._t = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._t.no_truncation()
        self._t.no_padding()
        self.cls = self._t.token_to_id("[CLS]")
        self.sep = self._t.token_to_id("[SEP]")
        self.pad = self._t.token_to_id("[PAD]") or 0

    def ids(self, text: str) -> List[int]:
        """The text's token ids without [CLS] and [SEP]."""
        return list(self._t.encode(text or "", add_special_tokens=False).ids)

    def _run(self, seqs: Sequence[List[int]]) -> np.ndarray:
        """Unit-length [CLS] vectors for token sequences that already carry [CLS] and [SEP]."""
        width = max(len(s) for s in seqs)
        ids = np.full((len(seqs), width), self.pad, dtype=np.int64)
        mask = np.zeros((len(seqs), width), dtype=np.int64)
        for i, s in enumerate(seqs):
            ids[i, :len(s)] = s
            mask[i, :len(s)] = 1
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self._inputs:
            feed["token_type_ids"] = np.zeros_like(ids)
        cls = self._s.run(None, feed)[0][:, 0, :]
        return cls / np.maximum(np.linalg.norm(cls, axis=1, keepdims=True), 1e-9)

    def windows_of(self, context: str, text: str) -> List[List[int]]:
        return windows(self.ids(context), self.ids(text), self.cls, self.sep)

    def embed_windows(self, seqs: Sequence[List[int]]) -> np.ndarray:
        out = [self._run(seqs[i:i + BATCH]) for i in range(0, len(seqs), BATCH)]
        return np.vstack(out) if out else np.zeros((0, DIMS), dtype=np.float32)

    def query(self, text: str) -> np.ndarray:
        """A question's vector (unit length, float32)."""
        ids = self.ids(QUERY_PREFIX + (text or "").strip())[:QUERY_TOKENS - 2]
        return self._run([[self.cls] + ids + [self.sep]])[0].astype(np.float32)


@lru_cache(maxsize=1)
def encoder() -> Optional[Encoder]:
    """The loaded model, or None when its files are not in the image (a local run, a failed export): callers go on without our vectors."""
    if not (MODEL_DIR / "model.onnx").exists():
        return None
    try:
        return Encoder(MODEL_DIR)
    except Exception:       # a damaged file: the same as no model
        log.warning("own vectors: the model could not be loaded", exc_info=True)
        return None


# ---------------------------------------------------------------------------------------------------- pure helpers (tested)
def windows(context_ids: List[int], ids: List[int], cls: int, sep: int, size: int = WINDOW, overlap: int = OVERLAP,
            most: int = MAX_WINDOWS) -> List[List[int]]:
    """[CLS] context text-slice [SEP] windows over a text: each window repeats the context line, consecutive slices share `overlap` tokens, at
    most `most` windows (the rest of a very long text is not read). An empty text gives no window."""
    if not ids:
        return []
    ctx = context_ids[: size // 4]                    # a context line never takes more than a quarter of the window
    room = size - 2 - len(ctx)
    step = max(1, room - overlap)
    out: List[List[int]] = []
    start = 0
    while start < len(ids) and len(out) < most:
        out.append([cls] + ctx + ids[start:start + room] + [sep])
        if start + room >= len(ids):
            break
        start += step
    return out


def pack(v: np.ndarray) -> bytes:
    """A unit vector -> 384 signed bytes (x 127, rounded)."""
    return np.clip(np.rint(np.asarray(v, dtype=np.float32) * 127.0), -127, 127).astype(np.int8).tobytes()


def unpack(rows: Sequence[bytes]) -> np.ndarray:
    """Kept vectors -> unit-length float32 rows (cosine = dot product)."""
    if not rows:
        return np.zeros((0, DIMS), dtype=np.float32)
    m = np.frombuffer(b"".join(rows), dtype=np.int8).reshape(len(rows), DIMS).astype(np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


def best_per_ref(refs: Sequence[str], sims: np.ndarray, top: int = CANDIDATES) -> List[Tuple[str, float]]:
    """Each text's best window, the best `top` texts first."""
    best: Dict[str, float] = {}
    for r, s in zip(refs, sims.tolist()):
        if s > best.get(r, -2.0):
            best[r] = s
    return sorted(best.items(), key=lambda x: -x[1])[:top]


def sha(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


def learn_context(doc_title: str, section_title: str, heading: str) -> str:
    """A Learn piece's context line (learn/chunker.embed_context, which the loader's embed_sha reads too)."""
    from ..learn.chunker import embed_context
    return embed_context(doc_title, section_title, heading)


def free_mb() -> Optional[int]:
    """The host's free memory (MemAvailable) in MB, or None when it cannot be read. The container sees the host's /proc/meminfo, which is the
    memory the website shares (hostwatch reads the same)."""
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------------------------------- the database
async def search(conn: Any, src: str, qv: np.ndarray, model: str, refs: Optional[Sequence[str]] = None, top: int = CANDIDATES) -> List[Tuple[str, float]]:
    """The texts of `src` nearest the question, best window each; limited to `refs` when given (the passages the filters let through)."""
    if refs is not None:
        if not refs:
            return []
        rows = await conn.fetch("SELECT ref, emb FROM own_vectors WHERE src = $1 AND model = $2 AND ref = ANY($3::text[])", src, model, list(refs))
    else:
        rows = await conn.fetch("SELECT ref, emb FROM own_vectors WHERE src = $1 AND model = $2", src, model)
    if not rows:
        return []
    # 21 Dec 2026: a chunk at a time (passages.cosine), never the whole float32 matrix: up to 60,000 passages of up to 6 windows each
    from .passages import cosine
    sims = cosine([bytes(r["emb"]) for r in rows], qv, dims=DIMS)
    return best_per_ref([r["ref"] for r in rows], sims, top)


async def stats(store: Any, model: Optional[str] = None) -> Dict[str, Any]:
    enc = encoder() if model is None else None
    model = model or (enc.version if enc else None)
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow(
            "SELECT (SELECT count(*) FROM doc_passages) AS passages, "
            "(SELECT count(DISTINCT ref) FROM own_vectors WHERE src = 'passage' AND model = $1) AS passages_done, "
            "(SELECT count(*) FROM ai_piece) AS learn, "
            "(SELECT count(DISTINCT ref) FROM own_vectors WHERE src = 'learn' AND model = $1) AS learn_done, "
            "(SELECT count(*) FROM own_vectors WHERE model = $1) AS windows", model or "")
    out = {k: int(v or 0) for k, v in dict(r).items()}
    out["model"] = model
    return out


async def _test_pages(conn: Any) -> List[Tuple[str, int]]:
    """The pages of the retrieval test's frozen questions (task #623): made first, so the weekly test compares both searches on the same pages."""
    from ..mf import _meta
    from .passages import TESTSET_KEY
    items = (await _meta(conn, TESTSET_KEY) or {}).get("items") or []
    return [(str(i["link"]), int(i["page"])) for i in items if i.get("link") and i.get("page") is not None]


# Task #899 (the coordinator, 22 Dec 2026): the free Learn pieces are also made on GitHub's free machines (world/offload/embed_tasks.py). Which
# pieces the night job reads (learn_mode): "all" as before; "no-free" while the offload covers the free pieces (its results inside their promise
# and at most one of its runs waiting); "reverse" while the offload is inside its promise but more waits: every piece, from the other end of
# the order, so the two rarely read the same piece (the write's sha check and the replace keep one set of rows if they do).
LEARN_MODES = ("all", "no-free", "reverse")
_LEARN_WHERE = {"all": "", "no-free": "AND p.access <> 'free' ", "reverse": "", "free-only": "AND p.access = 'free' "}
_LEARN_ORDER = {"all": "p.view = 'full' DESC, p.doc_id, p.piece_id", "no-free": "p.view = 'full' DESC, p.doc_id, p.piece_id",
                "reverse": "p.view = 'full' ASC, p.doc_id DESC, p.piece_id DESC", "free-only": "p.view = 'full' DESC, p.doc_id, p.piece_id"}


async def pending_learn(conn: Any, model: str, limit: int, mode: str = "all") -> List[Dict[str, Any]]:
    """Learn pieces (ai_piece, task #760) without our vector, or whose words changed since (the loader keeps each piece's embed_sha): the Full
    reports first, the deep reports among them, as FinLit AI reads those for the longest answers. Only the `limit` rows asked are read.
    `mode` (task #899): LEARN_MODES, or "free-only" (what the offload exports: public Learn text only)."""
    from ..learn.chunker import embed_sha, embed_text
    rows = await conn.fetch(
        "SELECT p.piece_id, p.doc_id, p.view, p.section_key, p.heading, p.text, p.table_rows, p.embed_sha, d.title AS doc_title, "
        "       s.title AS section_title "
        "FROM ai_piece p JOIN doc d ON d.doc_id = p.doc_id "
        "LEFT JOIN doc_section s ON s.doc_id = p.doc_id AND s.view = p.view AND s.section_key = p.section_key AND s.is_current "
        "WHERE NOT EXISTS (SELECT 1 FROM own_vectors v WHERE v.src = 'learn' AND v.model = $1 AND v.ref = p.piece_id AND v.win = 0 "
        f"                  AND v.sha = p.embed_sha) {_LEARN_WHERE[mode]}"     # nosec B608 - constants chosen by key
        f"ORDER BY {_LEARN_ORDER[mode]} LIMIT $2", model, limit)
    out = []
    for r in rows:
        context = learn_context(r["doc_title"], r["section_title"] or r["section_key"], r["heading"])
        text = embed_text(r["text"], list(r["table_rows"] or []))
        out.append({**dict(r), "context": context, "full": text, "sha": r["embed_sha"] or embed_sha(context, text)})
    return out


def learn_text(text: str, table_rows: Optional[Sequence[str]]) -> str:
    from ..learn.chunker import embed_text
    return embed_text(text, list(table_rows or []))


async def pending_passages(conn: Any, model: str, limit: int) -> List[Dict[str, Any]]:
    """Passages without our vector: the retrieval test's pages first, then those Perplexity has embedded (so the two compare on the same pages),
    then the rest, newest documents first."""
    out: List[Dict[str, Any]] = []
    test = await _test_pages(conn)
    if test:
        out += [dict(r) for r in await conn.fetch(
            "SELECT p.id, p.symbol, p.kind, p.filed, p.page, p.text FROM doc_passages p WHERE (p.link, p.page) IN "
            "(SELECT * FROM unnest($1::text[], $2::int[])) AND NOT EXISTS (SELECT 1 FROM own_vectors v WHERE v.src = 'passage' AND v.model = $3 "
            "AND v.ref = p.id::text) LIMIT $4", [l for l, _ in test], [p for _, p in test], model, limit)]
    for extra in ("p.emb IS NOT NULL", "true"):
        if len(out) >= limit:
            break
        seen = [r["id"] for r in out]
        out += [dict(r) for r in await conn.fetch(
            f"SELECT p.id, p.symbol, p.kind, p.filed, p.page, p.text FROM doc_passages p WHERE {extra} AND NOT (p.id = ANY($3::bigint[])) "   # nosec B608 - two constants
            "AND NOT EXISTS (SELECT 1 FROM own_vectors v WHERE v.src = 'passage' AND v.model = $1 AND v.ref = p.id::text) "
            "ORDER BY p.filed DESC NULLS LAST, p.id LIMIT $2", model, limit - len(out), seen)]
    return out[:limit]


async def _store(conn: Any, src: str, ref: str, model: str, vecs: np.ndarray, sha_: Optional[str] = None) -> None:
    await store_packed(conn, src, ref, model, [pack(v) for v in vecs], sha_)


async def store_packed(conn: Any, src: str, ref: str, model: str, embs: Sequence[bytes], sha_: Optional[str] = None) -> None:
    """A text's windows, already packed (pack()), in place of its earlier rows: the night job's write, and the offload's (task #899)."""
    async with conn.transaction():
        await conn.execute("DELETE FROM own_vectors WHERE src = $1 AND model = $2 AND ref = $3", src, model, ref)
        await conn.executemany("INSERT INTO own_vectors (src, ref, win, model, sha, emb) VALUES ($1, $2, $3, $4, $5, $6)",
                               [(src, ref, i, model, sha_, bytes(e)) for i, e in enumerate(embs)])


async def prune(conn: Any) -> int:
    """Rows whose passage or Learn piece is gone (a pruned document, a removed section, a section cut differently)."""
    a = await conn.execute("DELETE FROM own_vectors v WHERE v.src = 'passage' AND NOT EXISTS (SELECT 1 FROM doc_passages p WHERE p.id::text = v.ref)")
    b = await conn.execute("DELETE FROM own_vectors v WHERE v.src = 'learn' AND NOT EXISTS (SELECT 1 FROM ai_piece c WHERE c.piece_id = v.ref)")
    return sum(int(str(x).split()[-1] or 0) for x in (a, b))


async def has_work(store: Any, learn_mode: str = "all") -> bool:
    """True when the model is in the image and a Learn piece (of those `learn_mode` reads) or a passage waits for our vector. Database only."""
    enc = encoder()
    if enc is None:
        return False
    async with store.pool.acquire() as conn:
        if await pending_learn(conn, enc.version, 1, learn_mode):
            return True
        return bool(await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM doc_passages p WHERE NOT EXISTS (SELECT 1 FROM own_vectors v WHERE v.src = 'passage' "
            "AND v.model = $1 AND v.ref = p.id::text))", enc.version))


async def run(store: Any, max_minutes: float = 40.0, limit: int = 4000, min_free_mb: int = MIN_FREE_MB, enc: Optional[Encoder] = None,
              free: Any = free_mb, sleep: Any = None, learn_mode: str = "all") -> Dict[str, Any]:
    """The own-embed job: our vectors for the Learn pieces (at most half the run while passages wait), then the passages (the test's pages first),
    then the rest of the pieces, until the time box or `limit` texts. Before each batch the host's free memory is read; below `min_free_mb` the run waits (3 x 20 s) and then stops as
    partial, to continue the next night: the website comes first. Resumable: each text is stored as soon as it is made."""
    import asyncio
    sleep = sleep or asyncio.sleep
    started = time.monotonic()
    enc = enc or encoder()
    if enc is None:
        return {"status": "skipped", "reason": "the embedding model is not in this image (scripts/export_embed_model.py)"}
    deadline = started + max_minutes * 60
    done = {"learn": 0, "passage": 0, "windows": 0}
    reason: Optional[str] = None

    async def room() -> bool:
        for _ in range(3):
            mb = free()
            if mb is None or mb >= min_free_mb:
                return True
            await sleep(20)
        return False

    async with store.pool.acquire() as conn:
        removed = await prune(conn)
        # task #760: the Learn pieces are about 13,000, so they take at most half of a run while filing passages wait; the passages, then the
        # rest of the Learn pieces, use the other half (the run's limit and time box are unchanged)
        for src, cap in (("learn", limit // 2), ("passage", limit), ("learn", limit)):
            while time.monotonic() < deadline and sum((done["learn"], done["passage"])) < limit and (src == "passage" or done["learn"] < cap):
                todo = (await pending_learn(conn, enc.version, min(50, cap - done["learn"]), learn_mode) if src == "learn"
                        else await pending_passages(conn, enc.version, min(200, limit - done["learn"] - done["passage"])))
                if not todo:
                    break
                for t in todo:
                    if time.monotonic() >= deadline:
                        break
                    if not await room():
                        reason = f"the server's free memory stayed below {min_free_mb} MB: stopped to keep the website fast; the next run continues"
                        break
                    if src == "learn":
                        seqs = enc.windows_of(t["context"], t["full"])
                        ref, sha_ = t["piece_id"], t["sha"]
                    else:
                        from .passages import header
                        seqs = enc.windows_of(header(t["symbol"], t["kind"], t["filed"], t["page"]), t["text"])
                        ref, sha_ = str(t["id"]), None
                    if not seqs:
                        seqs = enc.windows_of("", ref)          # an empty text still gets a row, so it is never taken up again
                    vecs = await asyncio.get_running_loop().run_in_executor(None, enc.embed_windows, seqs)
                    await _store(conn, src, ref, enc.version, vecs, sha_)
                    done[src] += 1
                    done["windows"] += len(seqs)
                if reason:
                    break
            if reason:
                break
    secs = time.monotonic() - started
    left = await has_work(store, learn_mode)
    out: Dict[str, Any] = {"status": "partial" if reason else "ok", "made": done, "removed": removed,
                           **({"learnMode": learn_mode} if learn_mode != "all" else {}),
                           "seconds": round(secs, 1), "perText": round(secs / max(1, done["learn"] + done["passage"]), 3),
                           "totals": await stats(store, enc.version), "moreToDo": left}
    if reason:
        out["reason"] = reason
    return out
