"""24 Dec 2026 (for #899, the coordinator's decision at 00:38 UTC): on the 2 GB host every MB a job really holds is the website's to lose. own-embed's
peak is the model call: 312 MB in batches of 4 windows, 587 MB in batches of 8 (measured 18 Dec, ask/ownvec.py). It now calls the model with 2
windows at a time (about 175 MB by those two measurements; MEM measures the first runs), with the same work: the same windows, the same vectors,
the same run box and limit. The declared weight stays 350 MB until that measurement (the gate keeps its margin)."""
import numpy as np

from finlit.ask import ownvec as OV
from finlit.jobs.registry import build_jobs


class FakeSession:
    """A stand-in for the ONNX model: each row's [CLS] state depends only on that row's own unmasked tokens, as in the real model (attention
    never reads a padded position), and every call's batch size is recorded."""

    def __init__(self):
        self.sizes = []

    def get_inputs(self):
        return []

    def run(self, _outs, feed):
        ids, mask = feed["input_ids"], feed["attention_mask"]
        self.sizes.append(ids.shape[0])
        rows = []
        for r, m in zip(ids, mask):
            toks = r[m == 1].astype(np.float64)
            rows.append([toks.sum() % 97 + 1, len(toks), (toks * np.arange(1, len(toks) + 1)).sum() % 89 + 1] + [1.0] * (OV.DIMS - 3))
        out = np.zeros((ids.shape[0], ids.shape[1], OV.DIMS), dtype=np.float32)
        out[:, 0, :] = np.array(rows, dtype=np.float32)
        return [out]


def encoder():
    e = object.__new__(OV.Encoder)
    e._s, e._inputs, e.pad = FakeSession(), {"input_ids", "attention_mask"}, 0
    return e


SEQS = [[101] + list(range(5, 5 + n)) + [102] for n in (10, 300, 3, 510, 47)]


def test_the_model_is_called_with_two_windows_at_a_time():
    assert OV.BATCH == 2
    e = encoder()
    out = e.embed_windows(SEQS)
    assert e._s.sizes == [2, 2, 1] and out.shape == (5, OV.DIMS)


def test_the_vectors_are_the_same_as_one_window_at_a_time():
    e = encoder()
    together = e.embed_windows(SEQS)
    alone = np.vstack([e._run([s]) for s in SEQS])
    assert np.allclose(together, alone, atol=1e-6)                    # batching (and its padding) changes no vector


def test_the_batch_can_be_tuned_but_never_below_one(monkeypatch):
    assert OV.batch_from({}) == 2
    assert OV.batch_from({"OWN_EMBED_BATCH": "1"}) == 1 and OV.batch_from({"OWN_EMBED_BATCH": "4"}) == 4
    assert OV.batch_from({"OWN_EMBED_BATCH": "0"}) == 1 and OV.batch_from({"OWN_EMBED_BATCH": "x"}) == 2


def test_the_job_keeps_its_declared_weight_and_the_same_run():
    j = {x.name: x for x in build_jobs({})}["own-embed"]
    assert j.weight_mb == 350                                            # lowered only once MEM has measured a batch-of-2 run
    assert j.args == ("own-embed", "--max-minutes", "40", "--limit", "4000") and j.max_runtime_min == 50     # the same box and limit
    assert [w.window for w in j.windows] == ["NIGHT"] and j.resumable and j.sla.kind == "none"                # the same hours and promise
    assert OV.MIN_FREE_MB == 300                                                                               # the website still comes first
