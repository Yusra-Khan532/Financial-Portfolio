"""Task #646 stage 2 (docs/WORLD.md D138-D141): trains the market gate's learned check (finlit/world/gate_model.py) on the hand-judged headlines
and writes finlit/world/gate_model.json. Numpy only; no paid service and no model call.

usage: python scripts/train_gate_model.py TRAIN.jsonl[.gz] EMBED_DIR [OUT.json] [--cv-only]

TRAIN rows: {title, source, outlet, round, y (1 market-moving, 0 not), kept (the rule gate's decision)}; the judged headlines of
docs/tasks/646-sample.md and the training rows in scripts/gate_train.jsonl.gz. EMBED_DIR holds the bge-small int8 model the world-cluster job
uses (scripts/export_embed_model.py makes it), so the vectors are the ones the server stores.

The model: L2-regularised logistic regression (Newton steps, in the sample space when there are more weights than rows) over the vector
(scaled by VEC_SCALE), the words and word pairs seen at least MIN_COUNT times, the outlet token, and the structural cues (gate_model.SHAPES).
Cross-validation is grouped by fetch round (FOLDS: every fetch is in one fold only), so the model is never tested on a fetch it was trained on.
The threshold is chosen on the out-of-fold scores of the kept items before any new sample is drawn: the one with the smallest total shortfall
from the two targets (kept precision 0.90, wrongly left out 0.05).
"""
from __future__ import annotations

import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.world import gate_model as GM  # noqa: E402

VEC_SCALE = 0.2 * float(np.sqrt(384))
SHAPE_SCALE = 1.0
LAMBDA = 1.0
MIN_COUNT = 2
TARGET_P, TARGET_W = 0.90, 0.05
GOLD_WEIGHT = 3.0      # the gold driver stories count three times in the fit: they are the stories that must never be left out (D140)
PRUNE = 0.01           # token weights smaller than this are left out of the file (a smaller file; no score moves by more than a few hundredths)
# fetch rounds in time order, one fold each block (the 48 hours, the next fetch, the next five, the next nine, then the two fresh samples
# of the rule follow-up, then any later round on its own)
FOLDS = {"a": 0, "b1": 1, "b2": 2, "b3": 2, "c0": 2, "c1": 2, "c2": 3, "c3": 3, "d0": 3, "d1": 3, "d2": 3, "d3": 3, "d4": 3, "e0": 3,
         "e1": 4, "e2": 4, "e3": 4, "f0": 4, "f1": 4, "f2": 4, "f3": 5, "f4": 5, "g0": 5, "g1": 5, "h0": 5, "h1": 5,
         "n2": 6, "n3": 6, "n4": 6, "n5": 6, "n6": 7, "n7": 7, "n8": 7, "n9": 7, "n10": 7}


def read(path: str) -> List[Dict[str, Any]]:
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def gold_rows() -> List[Dict[str, Any]]:
    """Part 12's gold set: the stories labelled India-yes with a world driver, as market-moving rows of their own group ("gold"). They teach the
    check what a driver story reads like, and their out-of-fold recall is reported; they are not in the threshold's precision or wrongly-left-out
    figures (they are not a sample of the feed)."""
    from finlit.world import gold
    return [{"title": s.title, "source": s.source_id or "", "outlet": "", "round": "gold", "y": 1, "kept": True}
            for s in gold.load() if s.drivers and s.india]


def fold_of(r: Dict[str, Any]) -> int:
    if r["round"] == "gold":
        return -1
    return FOLDS.get(r["round"], 6 + int("".join(ch for ch in r["round"] if ch.isdigit()) or 0) // 6)


def fit(X: np.ndarray, y: np.ndarray, lam: float, s: np.ndarray | None = None) -> np.ndarray:
    n, d = X.shape
    s = np.ones(n) if s is None else s
    Xb = np.hstack([X, np.ones((n, 1))])
    w = np.zeros(d + 1)
    reg = np.full(d + 1, lam)
    reg[-1] = 1e-3
    for _ in range(60):
        p = 1 / (1 + np.exp(-(Xb @ w)))
        g = Xb.T @ (s * (p - y)) + reg * w
        dd = np.clip(s * p * (1 - p), 1e-9, None)
        if d + 1 <= n:
            step = np.linalg.solve((Xb * dd[:, None]).T @ Xb + np.diag(reg), g)
        else:
            XL = Xb / reg
            gl = g / reg
            step = gl - XL.T @ np.linalg.solve(np.diag(1 / dd) + XL @ Xb.T, Xb @ gl)
        w -= step
        if np.abs(step).max() < 1e-5:
            break
    return w


def design(rows: List[Dict[str, Any]], V: np.ndarray, vocab: Dict[str, int]) -> np.ndarray:
    T = np.zeros((len(rows), len(vocab)))
    for i, r in enumerate(rows):
        for t in toks_of(r):
            j = vocab.get(t)
            if j is not None:
                T[i, j] = 1.0
    S = np.array([GM.shapes(r["title"]) for r in rows]) * SHAPE_SCALE
    return np.hstack([V * VEC_SCALE, T, S])


def toks_of(r: Dict[str, Any]) -> set:
    return GM.tokens(r["title"]) | ({GM.outlet_token(r["source"], r.get("outlet") or "")} - {""})


def vocab_of(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    c = Counter(t for r in rows for t in toks_of(r))
    return {t: j for j, t in enumerate(sorted(t for t, n in c.items() if n >= MIN_COUNT))}


def rates(p: np.ndarray, y: np.ndarray, kept: np.ndarray, t: float) -> Dict[str, float]:
    k2 = kept & (p >= t)
    d2 = ~k2
    return {"kept": int(k2.sum()), "precision": float(y[k2].mean()) if k2.any() else 0.0, "left": int(d2.sum()),
            "wrong": float(y[d2].mean()) if d2.any() else 0.0}


def main(argv: List[str]) -> None:
    rows = read(argv[1]) + gold_rows()
    from finlit.world.embed import Model
    em = Model(Path(argv[2]))
    V = np.array(em.embed([r["title"] for r in rows]), dtype=float)
    y = np.array([float(r["y"]) for r in rows])
    kept = np.array([bool(r["kept"]) for r in rows])
    fold = np.array([fold_of(r) for r in rows])
    sw = np.where(fold == -1, GOLD_WEIGHT, 1.0)
    p = np.zeros(len(rows))
    for k in sorted(set(fold)):
        tr, te = fold != k, fold == k
        voc = vocab_of([r for r, m in zip(rows, tr) if m])
        X = design(rows, V, voc)
        w = fit(X[tr], y[tr], LAMBDA, sw[tr])
        p[te] = 1 / (1 + np.exp(-(np.hstack([X[te], np.ones((te.sum(), 1))]) @ w)))
    if "--oof" in argv:
        json.dump([{"title": r["title"], "round": r["round"], "y": r["y"], "kept": r["kept"], "p": float(q)} for r, q in zip(rows, p)],
                  open(argv[argv.index("--oof") + 1], "w"))
    grid = [round(x, 2) for x in np.arange(0.0, 0.61, 0.05)]
    table = []
    feed = fold >= 0
    for t in grid:
        r = rates(p[feed], y[feed], kept[feed], t)
        r["goldRecallOOF"] = float((p[fold == -1] >= t).mean())
        r["t"] = t
        r["shortfall"] = max(0.0, TARGET_P - r["precision"]) + max(0.0, r["wrong"] - TARGET_W)
        r["byFold"] = {int(k): rates(p[fold == k], y[fold == k], kept[fold == k], t) for k in sorted(set(fold)) if k >= 0}
        table.append(r)
    best = min(table, key=lambda r: (round(r["shortfall"], 4), r["t"]))
    print(json.dumps({"rows": len(rows), "threshold": best["t"], "cv": table}, indent=1))
    if "--cv-only" in argv:
        return
    voc = vocab_of(rows)
    X = design(rows, V, voc)
    w = fit(X, y, LAMBDA, sw)
    d = V.shape[1]
    inv = {j: t for t, j in voc.items()}
    toks = {inv[j]: round(float(w[d + j]), 4) for j in range(len(voc)) if abs(w[d + j]) >= PRUNE}
    out = {"version": f"gate-lr-{len(rows)}-{best['t']:.2f}", "embedding": em.version, "threshold": best["t"],
           "bias": round(float(w[-1]), 5), "vector": [round(float(x) * VEC_SCALE, 5) for x in w[:d]],
           "shapes": {k: round(float(w[d + len(voc) + i]) * SHAPE_SCALE, 5) for i, k in enumerate(GM.SHAPES)}, "tokens": toks,
           "trained": {"rows": len(rows), "marketMoving": int(y.sum()), "lambda": LAMBDA, "minCount": MIN_COUNT, "goldWeight": GOLD_WEIGHT, "vecScale": VEC_SCALE,
                       "cvThreshold": {k: best[k] for k in ("t", "kept", "precision", "left", "wrong")}}}
    dst = Path(argv[3]) if len(argv) > 3 and not argv[3].startswith("--") and not argv[3].endswith(".oof.json") else Path(GM.__file__).with_name("gate_model.json")
    dst.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("wrote", dst, dst.stat().st_size, "bytes,", len(toks), "tokens")


if __name__ == "__main__":
    main(sys.argv)
