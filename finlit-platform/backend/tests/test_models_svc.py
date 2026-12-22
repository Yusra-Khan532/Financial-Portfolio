"""FinLit's shared model process (finlit/models_svc.py) and its client (finlit/models_client.py), 22 Dec 2026, memory headroom.

  * arrays travel exactly (base64 float32), so a vector from the shared process equals one computed in-process, bit for bit;
  * each model loads ONCE however many requests come, and only when first needed;
  * a member's request runs before queued batch work;
  * the client returns None on every failure (no URL, the process down, a 503, a wrong answer) and never raises, so callers fall back as today;
  * a caller with MODELS_URL set never loads onnxruntime or tokenizers itself (a fresh interpreter);
  * with the real models (FINLIT_MODELS_DIR=<folder with embed/ and rerank/>, as the image builds them): the shared process's vectors and scores
    are identical to ownvec.Encoder's and ownrank.CrossEncoder's in-process, the arena switched off there included. Skipped where the files are
    not present (CI does not build the models); run locally with the export scripts' output."""
import asyncio
import os
import subprocess
import sys
import threading
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from finlit import models_client, models_svc, models_wire

BACKEND = Path(__file__).resolve().parents[1]


class FakeEncoder:
    version = "fake-bge-v1"

    def query(self, text):
        rng = np.random.default_rng(abs(hash(text)) % (2 ** 32))
        v = rng.standard_normal(384).astype(np.float32)
        return v / np.linalg.norm(v)

    def windows_of(self, context, text):
        return [[1, len(context)], [2, len(text)]] if text else []

    def embed_windows(self, seqs):
        return np.vstack([self.query(str(s)) for s in seqs]) if seqs else np.zeros((0, 384), dtype=np.float32)


class FakeRanker:
    version = "fake-rank-v1"

    def scores(self, question, texts):
        return np.array([float(len(t)) / 7.0 for t in texts], dtype=np.float32)


def fake_models():
    calls = {"embed": 0, "rerank": 0}

    def e():
        calls["embed"] += 1
        return FakeEncoder()

    def r():
        calls["rerank"] += 1
        return FakeRanker()
    return models_svc.Models(embed_factory=e, rerank_factory=r), calls


def test_arrays_travel_exactly():
    rng = np.random.default_rng(7)
    for shape in [(384,), (5, 384), (0, 384), (3,)]:
        a = rng.standard_normal(shape).astype(np.float32)
        b = models_wire.decode_array(models_wire.encode_array(a))
        assert b.dtype == np.float32 and b.shape == a.shape and np.array_equal(a.view(np.uint32), b.view(np.uint32))
    with pytest.raises(ValueError):
        models_wire.decode_array({"dtype": "float64", "shape": [1], "b64": ""})


def test_the_service_answers_and_loads_each_model_once():
    mods, calls = fake_models()
    with TestClient(models_svc.create_app(mods)) as c:
        h = c.get("/health").json()
        assert h["ok"] and h["embed"]["loaded"] is False and h["rerank"]["loaded"] is False      # lazy: nothing loaded before a request
        for _ in range(5):
            r = c.post("/query", json={"texts": ["what is nim", "roe of tcs"]}).json()
            v = models_wire.decode_array(r["vectors"])
            assert r["model"] == "fake-bge-v1" and v.shape == (2, 384)
            assert np.array_equal(v[0], FakeEncoder().query("what is nim"))
        w = c.post("/windows", json={"items": [["ctx", "some text"], ["c", ""]]}).json()
        mats = [models_wire.decode_array(m) for m in w["vectors"]]
        assert [m.shape for m in mats] == [(2, 384), (0, 384)]
        s = c.post("/rerank", json={"question": "q", "texts": ["a", "bbbb"]}).json()
        assert np.array_equal(models_wire.decode_array(s["scores"]), FakeRanker().scores("q", ["a", "bbbb"]))
        h = c.get("/health").json()
        assert h["embed"] == {"loaded": True, "model": "fake-bge-v1", "loads": 1} and h["rerank"]["loads"] == 1
    assert calls == {"embed": 1, "rerank": 1}


def test_importing_the_service_changes_no_setting_of_the_caller():
    env = dict(os.environ, PYTHONPATH=str(BACKEND))
    env.pop("ORT_CPU_ARENA", None)
    probe = "import os; from finlit import models_svc; models_svc.create_app(); print(os.environ.get('ORT_CPU_ARENA', 'unset'))"
    out = subprocess.run([sys.executable, "-c", probe], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and out.stdout.strip().splitlines()[-1] == "unset", out.stderr[-1500:]


def test_bad_requests_are_refused_and_failures_answer_503():
    def broken():
        raise RuntimeError("no model file")
    mods = models_svc.Models(embed_factory=broken, rerank_factory=broken)
    with TestClient(models_svc.create_app(mods)) as c:
        assert c.post("/query", json={"texts": []}).status_code == 422
        assert c.post("/query", json={"texts": ["x"] * (models_svc.MAX_TEXTS + 1)}).status_code == 422
        assert c.post("/query", json={"texts": ["x"]}).status_code == 503
        assert c.post("/rerank", json={"question": "q", "texts": ["x"]}).status_code == 503
        assert c.get("/health").json()["ok"] is True                                     # the process itself stays up


def test_a_member_runs_before_queued_batch_work():
    async def scenario():
        runner = models_svc.Runner()
        gate = threading.Event()
        first = asyncio.create_task(runner.run("batch", lambda: gate.wait(5)))        # occupies the one worker
        await asyncio.sleep(0.05)
        b1 = asyncio.create_task(runner.run("batch", lambda: "b1"))
        b2 = asyncio.create_task(runner.run("batch", lambda: "b2"))
        await asyncio.sleep(0.01)
        m = asyncio.create_task(runner.run("member", lambda: "m"))
        await asyncio.sleep(0.01)
        gate.set()
        assert await asyncio.gather(first, b1, b2, m) == [True, "b1", "b2", "m"]
        assert runner.order == ["batch", "member", "batch", "batch"]                    # the member jumped the two queued batches
    asyncio.run(scenario())


def _asgi_client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://models")


def test_the_client_decodes_and_never_raises(monkeypatch):
    monkeypatch.delenv("MODELS_URL", raising=False)
    assert models_client.enabled() is False
    assert asyncio.run(models_client.query_vectors(["x"])) is None                     # no URL: today's in-process path
    assert models_client.query_vector_sync("x") is None
    monkeypatch.setenv("MODELS_URL", "http://models")
    mods, _ = fake_models()
    app = models_svc.create_app(mods)

    async def ok():
        async with _asgi_client(app) as c:
            vecs, model = await models_client.query_vectors(["what is nim"], client=c)
            assert model == "fake-bge-v1" and np.array_equal(vecs[0], FakeEncoder().query("what is nim"))
            mats, _ = await models_client.window_vectors([("ctx", "text")], client=c)
            assert mats[0].shape == (2, 384)
            scores, _ = await models_client.rerank_scores("q", ["a", "bb"], client=c)
            assert scores.tolist() == pytest.approx([1 / 7, 2 / 7])
    asyncio.run(ok())

    def broken():
        raise RuntimeError("down")
    bad = models_svc.create_app(models_svc.Models(embed_factory=broken, rerank_factory=broken))

    async def failing():
        async with _asgi_client(bad) as c:
            assert await models_client.query_vectors(["x"], client=c) is None          # 503 -> None
            assert await models_client.rerank_scores("q", ["x"], client=c) is None
    asyncio.run(failing())
    monkeypatch.setenv("MODELS_URL", "http://127.0.0.1:9")                                 # nothing listens: None, quickly
    assert asyncio.run(models_client.query_vectors(["x"])) is None
    assert models_client.query_vector_sync("x") is None


def test_a_wrong_answer_is_refused(monkeypatch):
    monkeypatch.setenv("MODELS_URL", "http://models")
    assert models_client._query_result({"model": "m", "vectors": models_wire.encode_array(np.zeros((1, 384)))}, 2) is None   # 1 vector, 2 asked
    assert models_client._query_result({"model": "m"}, 1) is None


PROBE = """
import sys
from finlit import models_client
assert models_client.enabled()
assert models_client.query_vector_sync("what is the net interest margin") is None
print(",".join(m for m in ("onnxruntime", "tokenizers") if m in sys.modules))
"""


def test_a_caller_with_the_service_never_loads_a_model_itself():
    env = dict(os.environ, PYTHONPATH=str(BACKEND), MODELS_URL="http://127.0.0.1:9")
    out = subprocess.run([sys.executable, "-c", PROBE], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1:] in ([], [""]), out.stdout


# ------------------------------------------------------------------ with the real models (local runs; CI has no model files)
REAL = Path(os.environ.get("FINLIT_MODELS_DIR", "/app/models"))
needs_real = pytest.mark.skipif(not ((REAL / "embed" / "model.onnx").exists() and (REAL / "rerank" / "model.onnx").exists()),
                                reason="the image's model files are not here (set FINLIT_MODELS_DIR)")


@needs_real
def test_real_models_give_identical_answers_through_the_service(monkeypatch):
    from finlit.ask import ownrank, ownvec
    monkeypatch.delenv("ORT_CPU_ARENA", raising=False)
    enc, ranker = ownvec.Encoder(REAL / "embed"), ownrank.CrossEncoder(REAL / "rerank")          # in-process, arena on (today)
    monkeypatch.setenv("ORT_CPU_ARENA", "off")                                                 # the shared process runs with the arena off
    mods = models_svc.Models(embed_factory=lambda: ownvec.Encoder(REAL / "embed"), rerank_factory=lambda: ownrank.CrossEncoder(REAL / "rerank"))
    questions = ["What is the net interest margin of HDFC Bank?", "roe trend for tcs over five years", "", "PAT growth Q2 FY27 vs Q2 FY26 " * 6]
    passages = [("HDFC Bank | Q2 FY27 results", "Net interest margin was 3.4 per cent. " * 60), ("Note", "Short text."), ("Empty", "")]
    texts = [("The bank reported net interest margin of 3.4 percent and loan growth of 12 percent " * 8)[:900], "unrelated text about cement",
             "NIM fell to 3.2% as deposit costs rose", ""]
    monkeypatch.setenv("MODELS_URL", "http://models")
    app = models_svc.create_app(mods)

    async def run():
        async with _asgi_client(app) as c:
            vecs, model = await models_client.query_vectors(questions, client=c)
            assert model == enc.version
            for q, v in zip(questions, vecs):
                assert np.array_equal(v.view(np.uint32), enc.query(q).astype(np.float32).view(np.uint32)), q
            mats, _ = await models_client.window_vectors(passages, client=c)
            for (ctx, t), m in zip(passages, mats):
                ref = enc.embed_windows(enc.windows_of(ctx, t)).astype(np.float32)
                assert m.shape == ref.shape and np.array_equal(m.view(np.uint32), ref.view(np.uint32)), ctx
            scores, rmodel = await models_client.rerank_scores("net interest margin", texts, client=c)
            ref = np.asarray(ranker.scores("net interest margin", texts), dtype=np.float32)
            assert rmodel == ranker.version and np.array_equal(scores.view(np.uint32), ref.view(np.uint32))
    asyncio.run(run())
    assert mods.loads == {"embed": 1, "rerank": 1}
