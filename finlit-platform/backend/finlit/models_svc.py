"""FinLit's shared model process (22 Dec 2026, memory headroom; the owner's decision of 22 Dec: FinLit AI runs on our own models only).

One process holds ONE copy of each of our own models, for the website and the jobs alike:
  * bge-small (finlit/ask/ownvec.Encoder): question vectors for FinLit AI's search, and passage-window vectors for the own-embed job;
  * the MiniLM re-ranker (finlit/ask/ownrank.CrossEncoder): FinLit AI's page re-ranking in local mode.
Before this, every process that used them loaded its own copy (measured locally with the image's models: bge-small plus one query +113 MB, the
re-ranker +44 MB more, a passage batch kept 323 MB afterwards), inside the website's 500 MiB limit that it already lives above, twice over while a
deploy runs two website containers, and again in each job run.

The models are the very same classes, files and options as in-process, so a vector or a score from here is identical, bit for bit, to one computed
in the calling process (tests/test_models_svc.py). Loaded lazily, on the first request that needs each. ONNX Runtime's memory arena is off here
(ORT_CPU_ARENA=off): measured, a passage batch then hands its peak back (200 MB kept instead of 323), at the cost of slower batches only.

One inference at a time, in one worker thread (the models use one CPU thread each, as before): a member's request ("priority": "member", the
default) always runs before queued batch work ("batch": own-embed's passages), so an answer never waits behind a night job's batch.

HTTP on the private compose network only (no published port), JSON in and out; arrays travel as base64 float32 so nothing is rounded on the way:
  POST /query    {"texts": [...], "priority"}                    -> {"model", "vectors": ARRAY (n, 384)}
  POST /windows  {"items": [[context, text], ...], "priority"}   -> {"model", "vectors": [ARRAY (windows, 384), ...]}  (ownvec's windows)
  POST /rerank   {"question", "texts": [...], "priority"}        -> {"model", "scores": ARRAY (n,)}
  GET  /health                                                   -> which models are loaded, their versions, the queue, this process's memory
ARRAY = {"dtype": "float32", "shape": [...], "b64": "..."}. The client is finlit/models_client.py; run with
  python -m uvicorn finlit.models_svc:app --host 0.0.0.0 --port 8090 --workers 1
"""
from __future__ import annotations

import asyncio
import itertools
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .models_wire import decode_array, encode_array  # noqa: F401  (decode_array: re-exported for tests)

log = logging.getLogger("finlit.models_svc")

EMBED_DIR = Path(os.environ.get("EMBED_MODEL_DIR", "/app/models/embed"))
RERANK_DIR = Path(os.environ.get("RERANK_MODEL_DIR", "/app/models/rerank"))
MAX_TEXTS = 64            # texts in one /query or /rerank call
MAX_ITEMS = 16            # passages in one /windows call (each at most ownvec.MAX_WINDOWS windows)
MAX_CHARS = 20_000        # characters of one text
PRIORITY = {"member": 0, "batch": 1}


class Models:
    """The two models, each loaded once, on first use, under a lock. The factories can be replaced (tests)."""

    def __init__(self, embed_factory: Optional[Callable[[], Any]] = None, rerank_factory: Optional[Callable[[], Any]] = None):
        self._embed_factory = embed_factory or self._load_embed
        self._rerank_factory = rerank_factory or self._load_rerank
        self._embed: Any = None
        self._rerank: Any = None
        self.loads = {"embed": 0, "rerank": 0}
        self._lock = threading.Lock()

    @staticmethod
    def _load_embed() -> Any:
        from .ask import ownvec
        os.environ["ORT_CPU_ARENA"] = "off"      # this process only: a batch's peak goes back (see the module's note)
        return ownvec.Encoder(EMBED_DIR)

    @staticmethod
    def _load_rerank() -> Any:
        from .ask import ownrank
        os.environ["ORT_CPU_ARENA"] = "off"
        return ownrank.CrossEncoder(RERANK_DIR)

    def embed(self) -> Any:
        with self._lock:
            if self._embed is None:
                self._embed = self._embed_factory()
                self.loads["embed"] += 1
            return self._embed

    def rerank(self) -> Any:
        with self._lock:
            if self._rerank is None:
                self._rerank = self._rerank_factory()
                self.loads["rerank"] += 1
            return self._rerank

    def state(self) -> Dict[str, Any]:
        return {"embed": {"loaded": self._embed is not None, "model": getattr(self._embed, "version", None), "loads": self.loads["embed"]},
                "rerank": {"loaded": self._rerank is not None, "model": getattr(self._rerank, "version", None), "loads": self.loads["rerank"]}}


class Runner:
    """One inference at a time in one worker thread; members first. Work is (priority, arrival, function); a future answers each request."""

    def __init__(self) -> None:
        self._q: Optional[asyncio.PriorityQueue] = None
        self._seq = itertools.count()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="models")
        self._task: Optional[asyncio.Task] = None
        self.done = {"member": 0, "batch": 0}
        self.order: List[str] = []            # the priorities in the order they ran (tests; the last 100)

    def _ensure(self) -> asyncio.PriorityQueue:
        if self._q is None or self._task is None or self._task.done():
            self._q = asyncio.PriorityQueue()
            self._task = asyncio.get_running_loop().create_task(self._work())
        return self._q

    async def _work(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            prio, _, name, fn, fut = await self._q.get()
            if fut.cancelled():
                continue
            try:
                res = await loop.run_in_executor(self._pool, fn)
            except Exception as e:   # noqa: BLE001     # the request gets the error; the runner goes on
                if not fut.done():
                    fut.set_exception(e)
            else:
                if not fut.done():
                    fut.set_result(res)
            self.done[name] += 1
            self.order = (self.order + [name])[-100:]

    async def run(self, priority: str, fn: Callable[[], Any]) -> Any:
        name = priority if priority in PRIORITY else "member"
        q = self._ensure()
        fut = asyncio.get_running_loop().create_future()
        await q.put((PRIORITY[name], next(self._seq), name, fn, fut))
        return await fut

    def waiting(self) -> int:
        return self._q.qsize() if self._q is not None else 0


class QueryIn(BaseModel):
    texts: List[str] = Field(..., min_length=1, max_length=MAX_TEXTS)
    priority: str = "member"


class WindowsIn(BaseModel):
    items: List[Tuple[str, str]] = Field(..., min_length=1, max_length=MAX_ITEMS)
    priority: str = "batch"


class RerankIn(BaseModel):
    question: str = Field(..., max_length=2000)
    texts: List[str] = Field(..., min_length=1, max_length=MAX_TEXTS)
    priority: str = "member"


def _rss_mb() -> Optional[int]:
    try:
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def create_app(models: Optional[Models] = None) -> FastAPI:
    app = FastAPI(title="FinLit models", docs_url=None, redoc_url=None, openapi_url=None)
    mods = models or Models()
    runner = Runner()
    app.state.models, app.state.runner = mods, runner
    started = time.time()

    def clip(texts: List[str]) -> List[str]:
        return [(t or "")[:MAX_CHARS] for t in texts]

    @app.post("/query")
    async def query(body: QueryIn) -> Dict[str, Any]:
        texts = clip(body.texts)

        def work():
            import numpy as np
            enc = mods.embed()
            return enc.version, np.vstack([enc.query(t) for t in texts]).astype(np.float32)
        try:
            version, vecs = await runner.run(body.priority, work)
        except Exception as e:   # noqa: BLE001
            log.warning("models: query failed", exc_info=True)
            raise HTTPException(503, f"query failed: {type(e).__name__}")
        return {"model": version, "vectors": encode_array(vecs)}

    @app.post("/windows")
    async def windows(body: WindowsIn) -> Dict[str, Any]:
        items = [((c or "")[:MAX_CHARS], (t or "")[:MAX_CHARS]) for c, t in body.items]

        def work():
            enc = mods.embed()
            return enc.version, [enc.embed_windows(enc.windows_of(c, t)) for c, t in items]
        try:
            version, mats = await runner.run(body.priority, work)
        except Exception as e:   # noqa: BLE001
            log.warning("models: windows failed", exc_info=True)
            raise HTTPException(503, f"windows failed: {type(e).__name__}")
        return {"model": version, "vectors": [encode_array(m) for m in mats]}

    @app.post("/rerank")
    async def rerank(body: RerankIn) -> Dict[str, Any]:
        texts = clip(body.texts)

        def work():
            m = mods.rerank()
            return m.version, m.scores(body.question, texts)
        try:
            version, scores = await runner.run(body.priority, work)
        except Exception as e:   # noqa: BLE001
            log.warning("models: rerank failed", exc_info=True)
            raise HTTPException(503, f"rerank failed: {type(e).__name__}")
        return {"model": version, "scores": encode_array(scores)}

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        return {"ok": True, **mods.state(), "waiting": runner.waiting(), "done": runner.done, "rssMb": _rss_mb(),
                "upMin": round((time.time() - started) / 60), "files": {"embed": (EMBED_DIR / "model.onnx").exists(),
                                                                         "rerank": (RERANK_DIR / "model.onnx").exists()}}

    return app


app = create_app()
