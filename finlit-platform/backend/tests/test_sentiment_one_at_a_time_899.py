"""22 Dec 2026 (for #899, the coordinator: market-mood needs about 520 MB, measured p95 465 MB, more than the jobs container has free with nothing
running). Measured on a local export of the same model (scripts/export_sentiment_model.py, int8 DistilRoBERTa, onnxruntime 1.20.1):

- The int8 model quantizes each input's activations with one scale for the whole batch (dynamic quantization), so a headline's score depended
  on the other headlines in its batch of 32: of 256 headlines, 8 changed band and one moved 1.83 (positive to negative) between being scored
  alone and in a batch. Scored one at a time, the same text always gets the same score.
- Peak memory of loading and scoring 100 texts of 128 tokens: 492 MB in batches of 32 with onnxruntime's memory arena, 174 MB one at a time
  with the arena and the memory pattern off; 1,000 texts took 35.8 s (one thread), faster per text than the padded batches.

So the model reads one text per call (BATCH 1) with the arena and the memory pattern off (session_options)."""
from types import SimpleNamespace

import numpy as np

from finlit import sentiment as S


def test_one_text_per_call():
    assert S.BATCH == 1


def test_session_options_turn_the_arena_and_the_memory_pattern_off():
    o = S.session_options()
    assert o.enable_cpu_mem_arena is False and o.enable_mem_pattern is False
    assert o.intra_op_num_threads == 1 and o.inter_op_num_threads == 1


class _Enc:
    def __init__(self, n):
        self.ids = list(range(n))
        self.attention_mask = [1] * n


def test_score_runs_the_model_once_per_text_and_keeps_empty_texts_unscored():
    calls = []

    class Sess:
        def run(self, names, feeds):
            calls.append(feeds["input_ids"].shape)
            b = feeds["input_ids"].shape[0]
            return [np.tile(np.array([[0.0, 0.0, 2.0]]), (b, 1))]

    m = object.__new__(S.Model)
    m._s, m._np, m._i = Sess(), np, (2, 1, 0)
    m._t = SimpleNamespace(encode_batch=lambda xs: [_Enc(len(x.split())) for x in xs])
    out = m.score(["profit rose", "", "  ", "revenue fell sharply", "orders up"])
    assert [c[0] for c in calls] == [1, 1, 1]                                            # three texts with words: three calls of one
    assert out[1] is None and out[2] is None and all(s is not None for s in (out[0], out[3], out[4]))
    assert out[0] == out[3] == out[4] and out[0].pos > 0.7                                # each read alone: the same logits, the same score
