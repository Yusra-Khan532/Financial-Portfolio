"""Task #899 (the coordinator, 22 Dec 2026): the server side of the offloaded task own-embed-learn: FinLit's own vectors for the free Learn
pieces (task #759, docs/finlit-ai/PLAN.md B1) made on GitHub's free machines (embed_runner.py runs the model; everything else stays here).

  export    the free Learn pieces the server's own-embed job would make next (ownvec.pending_learn, access 'free' only: text every reader may
            open; never a paid section, never a member's data), at most MAX_ITEMS: each piece's id, the sha of the words the model reads
            (ai_piece.embed_sha), its context line and its text. The model version and the SHA-256 of the server's own model file go with it,
            so the free machine makes the vectors with exactly this model or not at all.
  validate  the shape, the model version and file, each window's 384 bytes and its length (a unit vector times 127).
  write     each piece read again on arrival: its vectors are kept only while the piece is free and its embed_sha is still the one read, and
            stored as the night job stores them (ownvec.store_packed: the piece's earlier rows replaced). The same run twice is one write.

The server's own-embed job is the fallback for these pieces (server_job_plan): it leaves the free pieces to the offload only while the
offload's last results are inside their promise (OFFLOAD_PROMISE_H) AND at most one offload run's pieces (MAX_ITEMS) wait; with more waiting it
reads every piece from the other end of its order; past the promise it reads them as before. The filing passages and the paid pieces stay
with the night job in every case. The offload-dispatch job's own fallback for this task stores nothing (no model in that light job).
"""
from __future__ import annotations

import base64
import binascii
import gzip
import hashlib
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

from . import embed_runner as R
from . import tasks as T
from .tasks import Rejected

TASK = R.TASK
MAX_ITEMS = 8000             # pieces exported per run: at the measured 22 pieces a second on one core, under the runner's ten minutes
OFFLOAD_PROMISE_H = 30.0     # one night and a margin, as the other offloaded tasks: older results than this, and the night job reads these too
DIMS = 384
NORM = (110.0, 140.0)        # a window is a unit vector times 127, rounded and clipped: its length is about 127
_SHA = re.compile(r"^[0-9a-f]{16}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 :#~._&()'/,+-]{0,200}$")
_SHA_CACHE: Dict[tuple, str] = {}

CURRENT_SQL = "SELECT piece_id, embed_sha FROM ai_piece WHERE piece_id = ANY($1::text[]) AND access = 'free'"
FREE_LEFT_SQL = ("SELECT count(*) FROM ai_piece p WHERE p.access = 'free' AND NOT EXISTS (SELECT 1 FROM own_vectors v WHERE v.src = 'learn' "
                 "AND v.model = $1 AND v.ref = p.piece_id AND v.win = 0 AND v.sha = p.embed_sha)")
FRESH_SQL = ("SELECT max(finished_at) FROM offload_runs WHERE task = $1 AND status = 'ok' AND runner <> 'server' AND scope = 'full' "
             "AND finished_at > $2")


def server_model() -> Optional[Dict[str, str]]:
    """{"version", "sha256"} of the server's own embedding model (ownvec.MODEL_DIR), or None when its files are not in this image."""
    from ...ask import ownvec
    folder = Path(ownvec.MODEL_DIR)
    onnx, meta = folder / "model.onnx", folder / "meta.json"
    if not (onnx.exists() and meta.exists()):
        return None
    st = onnx.stat()
    key = (str(onnx), st.st_size, st.st_mtime)
    if key not in _SHA_CACHE:
        h = hashlib.sha256()
        with onnx.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        _SHA_CACHE.clear()
        _SHA_CACHE[key] = h.hexdigest()
    return {"version": json.loads(meta.read_text())["version"], "sha256": _SHA_CACHE[key]}


async def export_own_embed(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The next free Learn pieces to embed as one gzip JSON file (see the module's text). `limit` 0 (the offload-dispatch job's fallback):
    nothing; the night job reads these by its promise instead."""
    from ...ask import ownvec
    m = server_model()
    body: Dict[str, Any] = {"task": TASK, "asOf": date.today().isoformat(), **(meta or {})}
    if limit == 0:
        body.update(items=[], symbols=0, nothing="the server's own-embed job makes these once the offload is older than its promise")
    elif m is None:
        body.update(items=[], symbols=0, nothing="no embedding model on the server to pin the version to")
    else:
        rows = await ownvec.pending_learn(conn, m["version"], min(limit or MAX_ITEMS, MAX_ITEMS), "free-only")
        items = [{"id": r["piece_id"], "sha": r["sha"], "c": r["context"], "t": r["full"]} for r in rows]
        body.update(model=m["version"], modelSha256=m["sha256"], items=items, symbols=len(items))
        if not items:
            body["nothing"] = "no free Learn piece waits for its vectors"
    return gzip.compress(json.dumps(body, ensure_ascii=False).encode(), compresslevel=6, mtime=0), {"symbols": len(body["items"]), "days": 1}


def _window(b64: Any, where: str) -> bytes:
    if not isinstance(b64, str) or len(b64) > 600:
        raise Rejected(f"{where}: a window must be base64 text")
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise Rejected(f"{where}: a window is not base64") from None
    if len(raw) != DIMS:
        raise Rejected(f"{where}: a window must be {DIMS} bytes")
    n = math.sqrt(sum(x * x for x in memoryview(raw).cast("b")))
    if not NORM[0] <= n <= NORM[1]:
        raise Rejected(f"{where}: a window is not a unit vector")
    return raw


def validate_own_embed(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    """The shape, the model, the windows. Rows: (piece id, sha, [384-byte windows]). The server's own empty fallback is 'reduced'."""
    from ...ask import ownvec
    rows = p.get("rows")
    if not isinstance(rows, list) or len(rows) > MAX_ITEMS:
        raise Rejected(f"rows must be a list of at most {MAX_ITEMS}")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if p.get("fallback"):
        if rows:
            raise Rejected("the server's fallback for this task stores nothing")
        return [], as_of, "reduced"
    m = server_model()
    if m is None:
        raise Rejected("there is no embedding model on the server to check the results against")
    if p.get("model") != m["version"] or p.get("modelSha256") != m["sha256"]:
        raise Rejected("results from another model or model file than the server's")
    items = p.get("items")
    if inputs_n is not None and (isinstance(items, bool) or not isinstance(items, int) or items != int(inputs_n)):
        raise Rejected("the items answered are not the items exported to this run")
    out, seen = [], set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise Rejected(f"row {i}: not an object")
        ref, sha, v = r.get("id"), r.get("sha"), r.get("v")
        if not isinstance(ref, str) or not _ID.fullmatch(ref) or ref in seen:
            raise Rejected(f"row {i}: id missing, malformed or repeated")
        if not isinstance(sha, str) or not _SHA.fullmatch(sha):
            raise Rejected(f"row {i}: sha malformed")
        if not isinstance(v, list) or not 1 <= len(v) <= ownvec.MAX_WINDOWS:
            raise Rejected(f"row {i}: 1 to {ownvec.MAX_WINDOWS} windows")
        out.append((ref, sha, [_window(b, f"row {i}") for b in v]))
        seen.add(ref)
    return out, as_of, "full"


async def write_own_embed(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Inside the results transaction: each piece read again; its vectors stored as the night job stores them (ownvec.store_packed), only
    while it is free and its words are the ones read. Returns the pieces stored."""
    from ...ask import ownvec
    if not rows:
        return 0
    m = server_model()
    if m is None:
        return 0
    cur = {r["piece_id"]: r["embed_sha"] for r in await conn.fetch(CURRENT_SQL, [r[0] for r in rows])}
    n = 0
    for ref, sha, embs in rows:
        if cur.get(ref) != sha:                 # gone, paid now, or rewritten since it was exported: made again by a later run
            continue
        await ownvec.store_packed(conn, "learn", ref, m["version"], embs, sha)
        n += 1
    return n


async def summary_own_embed(conn: Any) -> Dict[str, Any]:
    m = server_model()
    last = await conn.fetchrow("SELECT run_id, finished_at, rows FROM offload_runs WHERE task = $1 AND status = 'ok' AND runner <> 'server' "
                               "ORDER BY finished_at DESC LIMIT 1", TASK)
    left = await conn.fetchval(FREE_LEFT_SQL, m["version"]) if m else None
    return {"rows": last["rows"] if last else 0, "computedAt": last["finished_at"].isoformat() if last and last["finished_at"] else None,
            "asOf": last["finished_at"].date().isoformat() if last and last["finished_at"] else None, "lastRun": last["run_id"] if last else None,
            "left": int(left) if left is not None else None, "model": m["version"] if m else None, "perRun": MAX_ITEMS,
            "note": "FinLit's own vectors for the free Learn pieces, made on GitHub's free machines by the server's own model (the same pinned "
                    "model, checked by its file's SHA-256) and code; each piece's vectors kept only while its words are the ones read. The "
                    "filing passages and the paid pieces stay with the server's own-embed job, which also makes these when the offload's results "
                    f"are older than {OFFLOAD_PROMISE_H:g} hours or more wait than one run makes."}


async def offload_fresh(store: Any, now: Optional[datetime] = None) -> Optional[datetime]:
    """When the free machine last delivered full results inside the promise (OFFLOAD_PROMISE_H), or None. Never raises (a fault: not fresh)."""
    now = now or datetime.now(timezone.utc)
    try:
        async with store.pool.acquire() as conn:
            return await conn.fetchval(FRESH_SQL, TASK, now - timedelta(hours=OFFLOAD_PROMISE_H))
    except Exception:
        return None


async def pending_free(store: Any) -> Optional[int]:
    """How many free Learn pieces wait for the server model's vectors, or None when there is no model or the count fails."""
    m = server_model()
    if m is None:
        return None
    try:
        async with store.pool.acquire() as conn:
            return int(await conn.fetchval(FREE_LEFT_SQL, m["version"]))
    except Exception:
        return None


async def server_job_plan(store: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Which Learn pieces the server's own-embed job reads this run (ownvec.LEARN_MODES; the coordinator's rule of 22 Dec 2026):
      no-free   the offload's last full results are inside the promise AND at most one of its runs (MAX_ITEMS) of free pieces waits: the
                free pieces are left to the offload (the job still makes the passages and the paid pieces).
      reverse   inside the promise but more waits than one offload run makes: every piece, from the other end of the order.
      all       the results are older than the promise (or there are none): as before (the fallback).
    A count that cannot be read never leaves the free pieces out."""
    at = await offload_fresh(store, now)
    if at is None:
        return {"learnMode": "all", "why": f"no offload results inside the {OFFLOAD_PROMISE_H:g}-hour promise"}
    left = await pending_free(store)
    if left is not None and left <= MAX_ITEMS:
        return {"learnMode": "no-free", "left": left, "offloadAt": at.isoformat(timespec="seconds"),
                "why": f"the offload (own-embed-learn) is inside its promise and the {left} free pieces waiting fit in its next run"}
    return {"learnMode": "reverse", "left": left,
            "why": f"the offload is inside its promise but {left if left is not None else 'an unknown number of'} free pieces wait, more than "
                   f"one of its runs ({MAX_ITEMS}) makes: this job reads every piece too, from the other end"}


# ------------------------------------------------------------------------------------------------ the task (added to tasks.TASKS)
T.register(T.OffloadTask(
    name=TASK, title="Own vectors: free Learn pieces",
    what="FinLit's own vectors (task #759) for the Learn pieces every reader may open, by the server's own model (BAAI's bge-small-en-v1.5, "
         "int8 ONNX, rebuilt on the free machine from the same pinned revision and checked against the server's model file) and its own code; "
         "each piece's vectors kept only while its words are the ones read",
    runner="github", workflow="offload-own-embed.yml",
    export=export_own_embed, validate=validate_own_embed, write=write_own_embed, summary=summary_own_embed,
    compute=R.compute, every_h=20.0, deadline_min=60, fresh_h=OFFLOAD_PROMISE_H, stale_h=54.0, fallback_limit=0,
    fallback_text=f"no vectors here (the server's own-embed job makes these pieces itself once these results are older than {OFFLOAD_PROMISE_H:g} hours)",
    min_coverage=0.0, part=24, job="offload-dispatch",
    when="Sent from 23:00 IST in the NIGHT window (the quietest hour of the repository's Actions inside it) by the offload-dispatch job"))
