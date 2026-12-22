"""ONNX Runtime's memory arena is off for every model FinLit runs (finlit/ortopts.py, 22 Dec 2026, memory headroom).

  * each of the four session builders (ask/ownvec.Encoder, ask/ownrank.CrossEncoder, world/embed.Model, sentiment.Model) creates its session with
    enable_cpu_mem_arena False; ORT_CPU_ARENA=on restores the old behaviour (checked with a stand-in session, so no model file is needed);
  * the answers do not change: with the real models (FINLIT_MODELS_DIR=<folder with embed/ and rerank/>, as the image builds them) the vectors and
    scores with the arena off are identical, bit for bit, to those with it on. Skipped where the files are not present (CI does not build them).
    The sentiment model is not built locally (its export needs PyTorch): it uses the same onnxruntime call, checked by the option test."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

from finlit import ortopts


class Stop(Exception):
    pass


@pytest.fixture
def captured(monkeypatch, tmp_path):
    import onnxruntime as ort
    seen = []

    def fake_session(path, opts, providers=None):
        seen.append(opts.enable_cpu_mem_arena)
        raise Stop()
    monkeypatch.setattr(ort, "InferenceSession", fake_session)
    (tmp_path / "meta.json").write_text(json.dumps({"version": "test-v1", "labels": ["positive", "neutral", "negative"]}))
    (tmp_path / "model.onnx").write_bytes(b"")
    (tmp_path / "tokenizer.json").write_text("{}")
    return seen, tmp_path


def builders():
    from finlit import sentiment
    from finlit.ask import ownrank, ownvec
    from finlit.world import embed
    return {"ownvec": ownvec.Encoder, "ownrank": ownrank.CrossEncoder, "world.embed": embed.Model, "sentiment": sentiment.Model}


@pytest.mark.parametrize("name", ["ownvec", "ownrank", "world.embed", "sentiment"])
def test_every_session_is_built_with_the_arena_off(captured, monkeypatch, name):
    seen, folder = captured
    monkeypatch.delenv("ORT_CPU_ARENA", raising=False)
    with pytest.raises(Stop):
        builders()[name](folder)
    assert seen == [False], name


@pytest.mark.parametrize("name", ["ownvec", "ownrank", "world.embed", "sentiment"])
def test_the_environment_can_switch_it_back_on(captured, monkeypatch, name):
    seen, folder = captured
    monkeypatch.setenv("ORT_CPU_ARENA", "on")
    with pytest.raises(Stop):
        builders()[name](folder)
    assert seen == [True], name


def test_the_switch_itself():
    class Opts:
        enable_cpu_mem_arena = True
    for value, want in ((None, False), ("off", False), ("OFF", False), ("on", True), (" On ", True), ("yes", False)):
        if value is None:
            os.environ.pop("ORT_CPU_ARENA", None)
        else:
            os.environ["ORT_CPU_ARENA"] = value
        try:
            assert ortopts.apply(Opts()).enable_cpu_mem_arena is want, value
        finally:
            os.environ.pop("ORT_CPU_ARENA", None)


REAL = Path(os.environ.get("FINLIT_MODELS_DIR", "/app/models"))
needs_real = pytest.mark.skipif(not ((REAL / "embed" / "model.onnx").exists() and (REAL / "rerank" / "model.onnx").exists()),
                                reason="the image's model files are not here (set FINLIT_MODELS_DIR)")


def same(a, b):
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return a.shape == b.shape and np.array_equal(a.view(np.uint32), b.view(np.uint32))


@needs_real
def test_real_models_give_identical_answers_with_the_arena_off(monkeypatch):
    from finlit.ask import ownrank, ownvec
    from finlit.world import embed
    questions = ["What is the net interest margin of HDFC Bank?", "roe trend for tcs over five years", ""]
    passage = ("HDFC Bank | Q2 FY27 results", "Net interest margin was 3.4 per cent and deposits grew 15 per cent. " * 80)
    texts = [("The bank reported net interest margin of 3.4 percent " * 12)[:900], "unrelated text about cement", "NIM fell to 3.2%"]
    heads = ["RBI holds the repo rate at 6.5%", "Crude oil rises on supply cuts", ""]
    out = {}
    for mode in ("on", "off"):
        monkeypatch.setenv("ORT_CPU_ARENA", mode)
        enc, ce, wm = ownvec.Encoder(REAL / "embed"), ownrank.CrossEncoder(REAL / "rerank"), embed.Model(REAL / "embed")
        assert enc._s.get_session_options().enable_cpu_mem_arena is (mode == "on")
        out[mode] = ([enc.query(q) for q in questions], enc.embed_windows(enc.windows_of(*passage)), ce.scores("net interest margin", texts),
                     wm.embed(heads))
    for a, b in zip(out["on"][0], out["off"][0]):
        assert same(a, b)
    assert same(out["on"][1], out["off"][1]) and same(out["on"][2], out["off"][2])
    assert out["on"][3] == out["off"][3]                                                   # world/embed returns rounded lists: equal as values
