"""Task #899 (the coordinator, 22 Dec 2026: the 2 GB server runs every job alone; own-embed, 350 MB for up to 50 minutes a night, was one of the
largest waiting): the runner side of the offloaded task own-embed-learn. The server's own embedding model (finlit/ask/ownvec.py: BAAI's
bge-small-en-v1.5, int8 ONNX) is rebuilt on the free machine from the same pinned revision with the same pinned packages
(scripts/export_embed_model.py, as the Dockerfile does), checked against the SHA-256 of the server's own model file, and makes each exported Learn
piece's vectors with the server's own code (ownvec.Encoder: the same windows, the same [CLS] vector, the same 384 signed bytes). Only the model
work runs here; the server checks each piece's words are still the ones read before it keeps the vectors.

This module prints nothing of its own (lint.QUIET_FILES): the client's counts are the only lines in the public log. The texts are FinLit Learn
pieces open to every reader (access 'free'); no member's data and no paid text is ever exported.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

TASK = "own-embed-learn"
EMBED_BUDGET_S = 600.0       # the model reads for at most ten minutes, so the whole run (setup, build, vectors, post) stays under 20 minutes


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def model_dir() -> Path:
    return Path(os.environ.get("EMBED_MODEL_DIR") or Path(tempfile.gettempdir()) / "finlit-embed-model")


@contextlib.contextmanager
def _fds_silenced() -> Any:
    """File descriptors 1 and 2 pointed at the null device while the export runs, so native code cannot reach the log either."""
    null = os.open(os.devnull, os.O_WRONLY)
    saved = [os.dup(1), os.dup(2)]
    try:
        os.dup2(null, 1)
        os.dup2(null, 2)
        yield
    finally:
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        for fd in (*saved, null):
            os.close(fd)


def build(where: Path) -> None:
    """The server's model, exported here from the pinned revision (scripts/export_embed_model.py), quietly."""
    script = Path(__file__).resolve().parents[3] / "scripts" / "export_embed_model.py"
    spec = importlib.util.spec_from_file_location("finlit_export_embed_model", script)
    if spec is None or spec.loader is None:
        raise ValueError("the model export script is not in this checkout")
    mod = importlib.util.module_from_spec(spec)
    sink = io.StringIO()
    with _fds_silenced(), contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        spec.loader.exec_module(mod)
        mod.main(str(where))


def ready(where: Path, sha: str) -> Path:
    """The model folder, built when it is not there yet; raises ValueError when the file built does not match the server's (then nothing is
    made and the run is reported failed: the server's own job stays the fallback)."""
    onnx = where / "model.onnx"
    if not onnx.exists():
        build(where)
    if not onnx.exists() or _sha256(onnx) != sha:
        raise ValueError("the model built here does not match the server's model file")
    return where


def compute(export: Dict[str, Any], encoder: Optional[Any] = None, clock: Any = time.monotonic, budget_s: float = EMBED_BUDGET_S) -> Dict[str, Any]:
    """One row per piece made, in the export's order, until the budget is spent: its id, the sha of the words read and its windows' vectors
    (ownvec.pack, base64). `encoder` replaces the model in tests. The server's own fallback calls this with an export that holds nothing
    (dispatch.fallback): it answers with no rows and no model."""
    items = export.get("items") or []
    base = {"task": TASK, "asOf": export.get("asOf"), "items": len(items)}
    if export.get("nothing") or not items:
        return {**base, "fallback": True, "model": None, "rows": [], "made": 0}
    from ...ask.ownvec import Encoder, pack
    sha = str(export.get("modelSha256") or "")
    if encoder is None:
        os.environ.setdefault("EMBED_THREADS", str(max(1, os.cpu_count() or 1)))
        encoder = Encoder(ready(model_dir(), sha))
    rows: List[Dict[str, Any]] = []
    start, windows, hit = clock(), 0, False
    for it in items:
        if clock() - start > budget_s:
            hit = True
            break
        ref = str(it["id"])
        seqs = encoder.windows_of(str(it.get("c") or ""), str(it.get("t") or "")) or encoder.windows_of("", ref)   # as ownvec.run
        vecs = encoder.embed_windows(seqs)
        rows.append({"id": ref, "sha": it["sha"], "v": [base64.b64encode(pack(v)).decode("ascii") for v in vecs]})
        windows += len(seqs)
    return {**base, "model": export.get("model"), "modelSha256": sha, "rows": rows, "made": len(rows), "windows": windows, "budgetHit": hit}
