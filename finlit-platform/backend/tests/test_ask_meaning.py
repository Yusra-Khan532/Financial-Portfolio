"""FinLit AI's question-meaning search (finlit/ask/meaning.py, 29 Dec 2026, the coordinator).

- the arithmetic, on a tiny made-up model written in the exporter's format, against an independent float64 reference;
- the tokenizer (lower case, accents off, punctuation, WordPiece);
- the index builder and the source hash; a hash that does not match means no index;
- [] on every failure (switch off, files missing, another question being worked out, an error); never raises;
- where the real model is in the image (EMBED_MODEL_DIR / MEANING_MODEL_DIR, or /app/models), the exporter against onnxruntime on 40 questions
  and the private memory growth after 50 questions (skipped, and said so, where they are not)."""
import asyncio
import json
import math
import os
import shutil
from pathlib import Path

import numpy as np
import pytest

from finlit.ask import meaning

ROOT = Path(__file__).resolve().parents[1]
WORDS = ["[PAD]"] + [f"[unused{i}]" for i in range(99)] + ["[UNK]", "[CLS]", "[SEP]", "what", "is", "the", "rate", "repo", "?", "##s", "bank",
                                                           "interest", "neutral", "cafe", "a", "un", "##known", ",", "pe", "/", "e"]


def _tiny_model(folder: Path, hidden=24, inter=48, layers=2, seed=3):
    """A made-up model in export_meaning_model.py's format: int8 matrices with a scale, float32 biases and norms, uint8 embeddings."""
    rng = np.random.default_rng(seed)
    arrays, meta = {}, {}

    def put(name, arr, **extra):
        arrays[name] = np.ascontiguousarray(arr)
        meta[name] = {"dtype": str(arr.dtype), "shape": list(arr.shape), **extra}
    for L in range(layers):
        for part, shape in (("q", (hidden, hidden)), ("k", (hidden, hidden)), ("v", (hidden, hidden)), ("o", (hidden, hidden)),
                            ("i", (hidden, inter)), ("f", (inter, hidden))):
            w = rng.integers(-127, 128, size=shape, dtype=np.int8)
            if part == "v":       # one matrix with a scale per column, as an exporter may write
                put(f"l{L}.{part}", w)
                put(f"l{L}.{part}.scale", rng.uniform(0.002, 0.01, size=shape[1]).astype(np.float32))
            else:
                put(f"l{L}.{part}", w, scale=float(rng.uniform(0.002, 0.01)))
            put(f"l{L}.{part}.bias", rng.normal(0, 0.1, size=shape[1]).astype(np.float32))
        for key in ("ln1", "ln2"):
            put(f"l{L}.{key}.w", rng.uniform(0.5, 1.5, size=hidden).astype(np.float32))
            put(f"l{L}.{key}.b", rng.normal(0, 0.1, size=hidden).astype(np.float32))
    put("emb.ln.w", rng.uniform(0.5, 1.5, size=hidden).astype(np.float32))
    put("emb.ln.b", rng.normal(0, 0.1, size=hidden).astype(np.float32))
    put("emb.word", rng.integers(0, 256, size=(len(WORDS), hidden), dtype=np.uint8), scale=0.01, zero=70)
    put("emb.position", rng.integers(0, 256, size=(64, hidden), dtype=np.uint8), scale=0.008, zero=128)
    put("emb.type0", rng.normal(0, 0.05, size=hidden).astype(np.float32))
    folder.mkdir(parents=True, exist_ok=True)
    off = 0
    with (folder / "weights.bin").open("wb") as f:
        for name, arr in arrays.items():
            pad = (-off) % 64
            f.write(b"\0" * pad)
            off += pad
            meta[name]["offset"] = off
            f.write(arr.tobytes())
            off += arr.nbytes
    (folder / "vocab.txt").write_text("\n".join(WORDS) + "\n")
    (folder / "weights.json").write_text(json.dumps({"layers": layers, "hidden": hidden, "max_positions": 64, "source_sha256": "x",
                                                     "id": f"tiny{seed}", "arrays": meta}))
    return arrays, meta


def _reference(arrays, meta, ids, hidden, layers):
    """The same forward written plainly in float64 (an independent check of the arithmetic)."""
    def deq(name):
        w = arrays[name].astype(np.float64)
        sc = meta[name].get("scale")
        return w * (sc if sc is not None else arrays[name + ".scale"].astype(np.float64))

    def ln(x, k):
        mu = x.mean(-1, keepdims=True)
        var = ((x - mu) ** 2).mean(-1, keepdims=True)
        return (x - mu) / np.sqrt(var + 1e-12) * arrays[k + ".w"] + arrays[k + ".b"]
    T = len(ids)
    wm, pm = meta["emb.word"], meta["emb.position"]
    x = (arrays["emb.word"][ids].astype(np.float64) - wm["zero"]) * wm["scale"] + (arrays["emb.position"][:T].astype(np.float64) - pm["zero"]) * pm["scale"]
    x = ln(x + arrays["emb.type0"], "emb.ln")
    heads, dh = 12, hidden // 12
    for L in range(layers):
        lin = lambda v, p: v @ deq(f"l{L}.{p}") + arrays[f"l{L}.{p}.bias"]   # noqa: E731
        q, k, v = (lin(x, p).reshape(T, heads, dh).transpose(1, 0, 2) for p in "qkv")
        s = q @ k.transpose(0, 2, 1) / math.sqrt(dh)
        s = np.exp(s - s.max(-1, keepdims=True))
        s /= s.sum(-1, keepdims=True)
        x = ln(lin((s @ v).transpose(1, 0, 2).reshape(T, hidden), "o") + x, f"l{L}.ln1")
        h = lin(x, "i")
        h = 0.5 * h * (1 + np.vectorize(math.erf)(h / math.sqrt(2)))
        x = ln(lin(h, "f") + x, f"l{L}.ln2")
    c = x[0]
    return c / np.linalg.norm(c)


def test_the_forward_equals_a_plain_float64_reference_on_a_tiny_model(tmp_path):
    arrays, meta = _tiny_model(tmp_path)
    m = meaning.Model(tmp_path)
    for text in ("What is the repo rate?", "neutral interest rates", "Café, a bank", "unknown pe/e"):
        ids = m.tokens(text)
        got = m.embed(text)
        want = _reference(arrays, meta, ids, 24, 2)
        assert abs(float(np.linalg.norm(got)) - 1) < 1e-5
        assert float(np.dot(got, want)) > 0.99999 and np.max(np.abs(got - want)) < 1e-4, text


def test_the_tokenizer_lowercases_strips_accents_splits_punctuation_and_uses_wordpiece(tmp_path):
    _tiny_model(tmp_path)
    m = meaning.Model(tmp_path)
    assert meaning.basic_tokens("Café, ÜBER-rates?") == ["cafe", ",", "uber", "-", "rates", "?"]
    v = {w: i for i, w in enumerate(WORDS)}
    assert m.tokens("What is the repo rates?") == [101, v["what"], v["is"], v["the"], v["repo"], v["rate"], v["##s"], v["?"], 102]
    assert m.tokens("xyzzy")[1] == 100                                                 # no piece fits: [UNK]
    assert m.tokens("unknown") == [101, v["un"], v["##known"], 102]
    assert len(m.tokens("rate " * 200)) == meaning.MAX_TOKENS                           # at most 48 tokens, [SEP] kept
    vocab = meaning.Vocab(WORDS)
    assert vocab["##s"] == v["##s"] and "nope" not in vocab and len(vocab) == len(WORDS)


def _tiny_sources(root: Path, asked=True):
    fin = root / "finlit"
    (fin / "learn/data/concepts").mkdir(parents=True)
    (fin / "normalize").mkdir(parents=True)
    if asked:
        (fin / "learn/data/asked_as.json").write_text(json.dumps({"B1": {"What is the repo rate?": ["repo rate", "the repo rates"]}}))
    (fin / "learn/data/concepts/B1.json").write_text(json.dumps({"doc_id": "B1", "questions": ["What is the neutral interest rate?"]}))
    (fin / "normalize/glossary_data.json").write_text(json.dumps({"terms": [{"term": "Bank", "id": "bank", "aliases": ["a bank"]}]}))
    return fin


def _built(tmp_path, monkeypatch, asked=True):
    import importlib.util
    folder = tmp_path / "model"
    _tiny_model(folder)
    fin = _tiny_sources(tmp_path / "src", asked)
    spec = importlib.util.spec_from_file_location("bmi", ROOT / "scripts" / "build_meaning_index.py")
    bmi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bmi)
    monkeypatch.setattr(meaning, "DATA_DIR", fin)
    info = bmi.build(str(fin), str(folder))
    monkeypatch.setattr(meaning, "MODEL_DIR", folder)
    monkeypatch.setattr(meaning, "source_hash", lambda data_dir=fin: meaning.__dict__["_real_hash"](fin))
    meaning._state.update(model=None, index=None, failed=False)
    return folder, fin, info


meaning.__dict__.setdefault("_real_hash", meaning.source_hash)


def test_the_index_holds_every_kind_and_nearest_gives_one_best_score_per_row(tmp_path, monkeypatch):
    folder, fin, info = _built(tmp_path, monkeypatch)
    texts = meaning.index_texts(fin)
    assert {t[0] for t in texts} == {"asked_as", "faq", "glossary"} and info["texts"] == len(texts) == 3 + 1 + 2
    assert ("glossary", "bank", "What is Bank?", "What is a bank?") in texts
    assert meaning.available() is True
    rows = asyncio.run(meaning.nearest("What is the repo rate?", n=5))
    assert rows and rows[0][:3] == ("asked_as", "B1", "What is the repo rate?") and rows[0][3] > 0.99
    assert len({r[:3] for r in rows}) == len(rows)                                     # one score per row (the wordings fold into their row)
    assert all(isinstance(r[3], float) for r in rows) and rows == sorted(rows, key=lambda r: -r[3])


def test_a_source_change_means_no_index(tmp_path, monkeypatch):
    folder, fin, info = _built(tmp_path, monkeypatch)
    before = meaning._real_hash(fin)
    (fin / "learn/data/concepts/B1.json").write_text(json.dumps({"doc_id": "B1", "questions": ["Changed?"]}))
    assert meaning._real_hash(fin) != before
    assert asyncio.run(meaning.nearest("What is the repo rate?")) == []                 # hash differs: no index, word matching goes on
    assert meaning._state["failed"] is True


def test_empty_on_every_failure_and_never_raises(tmp_path, monkeypatch):
    folder, fin, info = _built(tmp_path, monkeypatch)
    monkeypatch.setenv(meaning.SWITCH_ENV, "0")
    assert meaning.available() is False and asyncio.run(meaning.nearest("What is the repo rate?")) == []
    monkeypatch.delenv(meaning.SWITCH_ENV)
    assert asyncio.run(meaning.nearest("")) == []
    meaning._busy.acquire()                                                             # another question is being worked out
    try:
        assert asyncio.run(meaning.nearest("What is the repo rate?")) == []
    finally:
        meaning._busy.release()

    def boom(*a, **k):
        raise RuntimeError("broken")
    monkeypatch.setattr(meaning, "search", boom)
    assert asyncio.run(meaning.nearest("What is the repo rate?")) == []
    monkeypatch.undo()
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr(meaning, "MODEL_DIR", empty)
    assert meaning.available() is False and asyncio.run(meaning.nearest("What is the repo rate?")) == []
    bad = tmp_path / "bad"
    shutil.copytree(folder, bad)
    (bad / "weights.json").write_text("{not json")
    monkeypatch.setattr(meaning, "MODEL_DIR", bad)
    meaning._state.update(model=None, index=None, failed=False)
    assert asyncio.run(meaning.nearest("What is the repo rate?")) == []                 # a broken file: [] and logged, never raised


def test_the_accept_rule():
    assert meaning.accept([]) is None
    assert meaning.accept([("faq", "B1", "q", 0.86)]) == ("faq", "B1", "q", 0.86)
    assert meaning.accept([("faq", "B1", "q", 0.84)]) is None
    assert meaning.accept([("faq", "B1", "q", 0.90), ("faq", "B2", "r", 0.889)]) is None   # gap under 0.02
    assert meaning.accept([("faq", "B1", "q", 0.90), ("faq", "B2", "r", 0.87)]) == ("faq", "B1", "q", 0.90)


# ------------------------------------------------------------------------------------------------ with the real model (image or local copy)
def _real_dirs():
    embed = Path(os.environ.get("EMBED_MODEL_DIR", "/app/models/embed"))
    mean = Path(os.environ.get("MEANING_MODEL_DIR", "/app/models/meaning"))
    return embed, mean


QUESTIONS = ["What is the neutral interest rate?", "next RBI MPC meeting kab hai", "How does fiscal policy affect inflation and interest rates?",
             "What is a P/E ratio?", "Is ITC a good dividend stock?", "What is CASA ratio for banks?", "Explain EBITDA margin in simple words",
             "What's the difference between SIP and lumpsum?", "Café prices in Zürich — résumé", "What is quantitative tightening?",
             "How do I read a balance sheet?", "What is free cash flow?", "Why do bond yields rise when prices fall?", "What is an IPO grey market premium?",
             "repo rate kya hai", "What is book value per share?", "Can promoters pledge shares?", "What does ROCE mean?", "What is a stock split?",
             "What is the Nifty 50?", "How is GST collected?", "What is dollar index DXY?", "What are T-bills?", "Define working capital",
             "What is gross NPA?", "What is a hedge fund 2 and 20?", "What is carried interest?", "What is the current account deficit?",
             "How does the RBI manage liquidity with VRRR?", "What is an ETF expense ratio?", "What is XIRR?", "What is a debenture?",
             "Why did the rupee fall?", "What is a bonus issue?", "What is a buyback?", "What is market capitalisation?", "What is beta of a stock?",
             "What is the PEG ratio?", "What is dividend yield?", "What is a circuit breaker on NSE?"]


def test_the_exported_weights_match_onnxruntime_on_40_questions(tmp_path):
    embed, _ = _real_dirs()
    if not (embed / "model.onnx").is_file():
        pytest.skip(f"no model.onnx at {embed} (set EMBED_MODEL_DIR): the exporter is checked against onnxruntime only where the model is")
    pytest.importorskip("onnx", reason="onnx is needed only in the image's model stage")
    pytest.importorskip("onnxruntime")
    import importlib.util
    spec = importlib.util.spec_from_file_location("emm", ROOT / "scripts" / "export_meaning_model.py")
    emm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(emm)
    emm.export(str(embed), str(tmp_path))
    from finlit.world.embed import Model as OrtModel
    ours, ref = meaning.Model(tmp_path), OrtModel(embed)
    want = ref.embed(QUESTIONS)
    cos = [float(np.dot(ours.embed(q), np.asarray(w, dtype=np.float32))) for q, w in zip(QUESTIONS, want)]
    assert min(cos) >= 0.99 and sum(cos) / len(cos) >= 0.996, (min(cos), sum(cos) / len(cos))
    assert all(ours.tokens(q) == ref._t.encode(q).ids for q in QUESTIONS)               # the same token ids as the tokenizer library


def test_private_memory_grows_under_15_mb_after_50_questions():
    _, mean = _real_dirs()
    if not all((mean / n).is_file() for n in ("weights.bin", "index.bin")):
        pytest.skip(f"no meaning model and index at {mean} (set MEANING_MODEL_DIR): memory is measured only where they are")
    import ctypes

    def anon():
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass
        for line in open("/proc/self/status"):
            if line.startswith("RssAnon"):
                return int(line.split()[1]) / 1024
    model = meaning.Model(mean)
    model.embed("warm up numpy and its BLAS")
    del model
    before = anon()
    m = meaning.Model(mean)
    for q in (QUESTIONS * 2)[:50]:
        m.embed(q)
    assert anon() - before < 15


def test_the_image_builds_the_model_and_index_fail_soft_and_ships_them():
    text = (ROOT.parent / "Dockerfile").read_text()
    assert "python /tmp/export_meaning_model.py /models/embed /models/meaning && python /tmp/build_meaning_index.py /tmp/fl/finlit /models/meaning" in text
    assert 'echo "meaning model or index failed; shipping without them" && rm -f /models/meaning/*' in text     # a failure never stops a deploy
    assert "COPY --from=sentiment /models/meaning ./models/meaning" in text
    assert '"/app/models/meaning"' in Path(meaning.__file__).read_text()                                     # where the image puts it (WORKDIR /app)
    for rel in meaning.SOURCES:                                                                              # the stage holds the index's sources
        assert f"backend/finlit/{rel.split('/')[0]}" in text


def test_a_learn_page_question_that_is_already_an_asked_as_row_folds_into_that_row(tmp_path):
    """The same text under two kinds would score twice and fail the gap rule (measured: 51% taken before, 75% after)."""
    fin = _tiny_sources(tmp_path)
    (fin / "learn/data/concepts/B1.json").write_text(json.dumps({"doc_id": "B1", "questions": ["What is the repo rate?", "What is the neutral interest rate?"]}))
    texts = meaning.index_texts(fin)
    assert ("faq", "B1", "What is the repo rate?", "What is the repo rate?") not in texts
    assert ("asked_as", "B1", "What is the repo rate?", "What is the repo rate?") in texts
    assert ("faq", "B1", "What is the neutral interest rate?", "What is the neutral interest rate?") in texts
