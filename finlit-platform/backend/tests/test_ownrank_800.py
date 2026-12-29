"""Task #800 (FinLit AI plan F4 = B5): FinLit's own re-ranker, a small open cross-encoder (ask/ownrank.py) in place of the outside reader when the
re-ranker's AI mode is local, and measured weekly beside it ("local-reranked", "own-local-reranked"). Tested with a stand-in for the model (the
CI has no image model); the real model's order and its memory and speed were measured on the development machine (docs/ASK-AI.md)."""
import numpy as np
import pytest

from finlit.ask import ownrank, passages as DP, rerank as RR
from test_integration import store  # noqa: F401

pytestmark = pytest.mark.usefixtures("learn_measure_sample")   # the Learn part of passages.evaluate on a sample: see tests/conftest.py

pg = pytest.mark.integration


class FakeModel:
    version = "fake-rank-v1"

    def __init__(self, words=("margin",)):
        self.words, self.calls = words, 0

    def scores(self, question, texts):
        self.calls += 1
        return np.array([sum(t.lower().count(w) for w in self.words) for t in texts], dtype=np.float32)


def test_scores_order_the_pages_best_first_and_ties_keep_the_fused_order():
    assert ownrank.order_of([0.1, 2.0, 2.0, -1.0]) == [1, 2, 0, 3]
    assert ownrank.order_of([]) == []


async def test_the_local_reader_keeps_every_page_and_never_needs_a_key(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(ownrank, "model", lambda: fake)
    items = [{"excerpt": "contents page"}, {"excerpt": "net interest margin 3.4%, margin up"}, {"excerpt": "margin"}]
    order, info = await RR.rerank("What was the margin?", items, 2, "", local=True)
    assert order == [1, 2, 0] and info["used"] is True and info["model"] == "fake-rank-v1" and info["costUsd"] == 0.0 and fake.calls == 1


async def test_no_model_a_fault_or_one_page_keeps_the_fused_order(monkeypatch):
    monkeypatch.setattr(ownrank, "model", lambda: None)
    order, info = await ownrank.rank("q", [{"excerpt": "a"}, {"excerpt": "b"}])
    assert order is None and "no re-ranker model" in info["why"]

    class Broken(FakeModel):
        def scores(self, question, texts):
            raise RuntimeError("bad")
    monkeypatch.setattr(ownrank, "model", lambda: Broken())
    order, info = await ownrank.rank("q", [{"excerpt": "a"}, {"excerpt": "b"}])
    assert order is None and "fused order kept" in info["why"]
    assert (await ownrank.rank("q", [{"excerpt": "a"}]))[0] is None


def test_without_the_model_files_it_is_not_available_and_the_mode_stays_outside_until_the_switch_is_in(monkeypatch, tmp_path):
    monkeypatch.setattr(ownrank, "MODEL_DIR", tmp_path)
    assert ownrank.available() is False
    assert isinstance(ownrank.mode_is_local(), bool)


def test_the_weekly_test_has_the_local_modes_and_the_image_builds_the_model():
    assert {"local-reranked", "own-local-reranked"} <= set(DP.MODES)
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    assert "export_rerank_model.py /models/rerank" in docker and "./models/rerank" in docker
    script = (Path(__file__).resolve().parents[1] / "scripts" / "export_rerank_model.py").read_text()
    assert 'REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"' in script and "Apache-2.0" in script     # pinned, open licence


@pg
async def test_the_search_reads_with_our_reranker_when_asked_and_the_weekly_test_measures_it(store, monkeypatch):
    from test_ask_623 import Reader, Writer, _docs
    await _docs(store)
    fake = FakeModel(words=("margin", "nim"))
    monkeypatch.setattr(ownrank, "model", lambda: fake)
    monkeypatch.setattr(ownrank, "available", lambda: True)
    monkeypatch.setattr(RR, "client_for", lambda key: Reader())
    from finlit.ask import ownvec
    monkeypatch.setattr(ownvec, "encoder", lambda: None)
    got, _ = await DP.funnel_search(store, "HDFC Bank net interest margin", {}, k=3, local_rerank=True)
    assert got["pages"] and got["reranked"]["used"] is True and got["reranked"]["model"] == "fake-rank-v1"
    res = await DP.evaluate(store, "key", "", n=4, client=Writer())
    assert {"keywords", "funnel", "reranked", "local-reranked"} == set(res["summary"]) and res["summary"]["local-reranked"]["asked"] == res["tested"]
