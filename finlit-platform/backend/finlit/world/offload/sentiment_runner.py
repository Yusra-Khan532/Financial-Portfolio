"""Task #899 (the coordinator, 22 Dec 2026: the 2 GB server runs every job alone, and news-sentiment, 550 MB for up to 40 minutes, was the second
largest of the 55 waiting): the runner side of the offloaded task news-sentiment. The server's own model (finlit/sentiment.py: an int8 ONNX
DistilRoBERTa) is rebuilt on the free machine from the same pinned revision and the same pinned packages (scripts/export_sentiment_model.py, as the
Dockerfile's sentiment stage does), checked against the SHA-256 of the server's own model file, and reads the texts the server exported: the same
text, the same model, so the same scores. Only the model work runs here; the routine list, the content gate and the event facts stay on the server,
which re-reads each item on arrival and keeps a score only while the item's text is still the one scored.

This module prints nothing of its own (lint.QUIET_FILES): the client's counts are the only lines in the public log. The texts are news headlines and
exchange filings FinLit shows publicly; no member's data is ever exported.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

TASK = "news-sentiment"
SCORE_BUDGET_S = 600.0       # the model reads for at most ten minutes, so the whole run (setup, build, scoring, post) stays under 20 minutes
CHUNK = 256                  # texts per call to the model (it batches by 32 inside), between two looks at the clock


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def model_dir() -> Path:
    return Path(os.environ.get("SENTIMENT_MODEL_DIR") or Path(tempfile.gettempdir()) / "finlit-sentiment-model")


def build(where: Path) -> None:
    """The server's model, exported here from the pinned revision (scripts/export_sentiment_model.py), quietly: the export's own lines and the
    libraries' progress output never reach the log."""
    script = Path(__file__).resolve().parents[3] / "scripts" / "export_sentiment_model.py"
    spec = importlib.util.spec_from_file_location("finlit_export_sentiment_model", script)
    if spec is None or spec.loader is None:
        raise ValueError("the model export script is not in this checkout")
    mod = importlib.util.module_from_spec(spec)
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
    sink = io.StringIO()
    with _fds_silenced(), contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        spec.loader.exec_module(mod)
        mod.main(str(where))


@contextlib.contextmanager
def _fds_silenced() -> Any:
    """File descriptors 1 and 2 pointed at the null device while the export runs, so the libraries' native code (the ONNX exporter's own
    messages) cannot reach the log either."""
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


def ready(where: Path, sha: str) -> Path:
    """The model folder, built when it is not there yet; raises ValueError when the file built does not match the server's (then nothing is
    scored and the run is reported failed: the server's own job stays the fallback)."""
    onnx = where / "model.onnx"
    if not onnx.exists():
        build(where)
    if not onnx.exists() or _sha256(onnx) != sha:
        raise ValueError("the model built here does not match the server's model file")
    return where


def compute(export: Dict[str, Any], scorer: Optional[Any] = None, clock: Any = time.monotonic, budget_s: float = SCORE_BUDGET_S) -> Dict[str, Any]:
    """One row per item the model read, in the export's order, until the budget is spent; an item with no text to read comes back with no score
    (the server's gate decides what it is). `scorer` (texts -> [Score | None]) replaces the model in tests. The server's own fallback calls this with
    an export that holds nothing (dispatch.fallback): it answers with no rows and no model."""
    items = export.get("items") or []
    base = {"task": TASK, "asOf": export.get("asOf"), "items": len(items)}
    if export.get("nothing") or not items:
        return {**base, "fallback": True, "model": None, "rows": [], "scored": 0}
    sha = str(export.get("modelSha256") or "")
    if scorer is None:
        from ... import sentiment
        os.environ.setdefault("SENTIMENT_THREADS", str(max(1, os.cpu_count() or 1)))
        scorer = sentiment.Model(ready(model_dir(), sha)).score
    rows: List[Dict[str, Any]] = []
    todo = [it for it in items if str(it.get("t") or "").strip()]
    for it in items:
        if not str(it.get("t") or "").strip():
            rows.append({"id": it["id"], "h": it["h"], "score": None})
    start, read, hit = clock(), 0, False
    for i in range(0, len(todo), CHUNK):
        if clock() - start > budget_s:
            hit = True
            break
        chunk = todo[i:i + CHUNK]
        for it, s in zip(chunk, scorer([str(x["t"]) for x in chunk])):
            if s is None:
                rows.append({"id": it["id"], "h": it["h"], "score": None})
            else:
                rows.append({"id": it["id"], "h": it["h"], "score": s.score, "pos": s.pos, "neu": s.neu, "neg": s.neg})
                read += 1
    return {**base, "model": export.get("model"), "modelSha256": sha, "rows": rows, "scored": read, "toScore": len(todo), "budgetHit": hit}
