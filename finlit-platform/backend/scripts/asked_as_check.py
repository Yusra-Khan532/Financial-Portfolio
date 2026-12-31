"""Check learn/data/asked_as.json, the other wordings members use for each concept FAQ row (the coordinator, 29 Dec 2026), with the small
sentence-embedding model FinLit already runs (BAAI/bge-small-en-v1.5 as int8 ONNX, made by scripts/export_embed_model.py; finlit/world/embed.py
reads it). Not a test: it needs the model's files, which a test may not download. Run from finlit-platform/backend:

    EMBED_MODEL_DIR=<folder with model.onnx> python scripts/asked_as_check.py [--json OUT] [--close 0.93]

Each row is embedded as its question and the first sentence of its answer. For every wording it reports the nearest row: a wording nearer to
another row than to its own is a "miss" (write it so that only its own row answers it, or drop it). It also lists pairs of rows whose own
vectors are closer than --close, so a reader can see which rows are hard to tell apart. Exit status 1 when any wording misses.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

DATA = HERE / "finlit" / "learn" / "data"


def concept_rows() -> dict:
    """{(page id, question): first sentence of the answer} for every concept page's FAQ."""
    out = {}
    for p in sorted((DATA / "concepts").glob("B*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        faq = next((s for s in d["sections"] if s["key"] == "faq"), None)
        if not faq:
            continue
        for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", faq["body_html"], re.S):
            q = html.unescape(re.sub(r"<[^>]+>", "", q)).strip()
            a = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", a)).split())
            out[(p.stem, q)] = re.split(r"(?<=[.?!])\s+(?=[A-Z₹])", a, maxsplit=1)[0]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the full report here")
    ap.add_argument("--asked", help="check this file in place of learn/data/asked_as.json (a draft)")
    ap.add_argument("--close", type=float, default=0.93, help="list row pairs whose vectors are at least this close")
    args = ap.parse_args()
    os.environ.setdefault("EMBED_MODEL_DIR", "/app/models/embed")
    from finlit.world import embed

    m = embed.model()
    if m is None:
        print("no embedding model in EMBED_MODEL_DIR; make one with scripts/export_embed_model.py", file=sys.stderr)
        return 2
    import numpy as np

    rows = concept_rows()
    keys = list(rows)
    asked = json.loads(Path(args.asked or DATA / "asked_as.json").read_text(encoding="utf-8"))
    glossary = asked.pop("glossary", None) or {}    # a Glossary term's wordings (30 Dec 2026): reported against the term's own name below
    # one sentence at a time: in a padded batch the int8 model's vectors move a little with the batch's other sentences, so a check made
    # in batches could pass for one file and fail for the same wordings in another; singly the result is the same on every run
    def vecs(texts):
        return np.array([m.embed([t])[0] for t in texts])

    rv = vecs([f"{q} {rows[(p, q)]}" for p, q in keys])
    wordings = [(p, q, w) for p, qs in asked.items() for q, ws in qs.items() for w in ws]
    wv = vecs([w for _, _, w in wordings])
    sims = wv @ rv.T
    index = {k: i for i, k in enumerate(keys)}
    misses = []
    for n, (p, q, w) in enumerate(wordings):
        own = index[(p, q)]
        best = int(sims[n].argmax())
        if best != own:
            misses.append({"page": p, "row": q, "wording": w, "own": round(float(sims[n][own]), 3),
                           "nearest_page": keys[best][0], "nearest_row": keys[best][1], "nearest": round(float(sims[n][best]), 3)})
    rr = rv @ rv.T
    close = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if rr[i][j] >= args.close:
                close.append({"a": list(keys[i]), "b": list(keys[j]), "cosine": round(float(rr[i][j]), 3)})
    close.sort(key=lambda x: -x["cosine"])
    report = {"rows": len(keys), "wordings": len(wordings), "misses": misses, "close_rows": close}
    print(f"{len(keys)} rows, {len(wordings)} wordings, {len(misses)} nearer another row, {len(close)} row pairs at {args.close} or closer")
    for x in misses[:40]:
        print(f"  MISS {x['page']} \"{x['wording']}\" -> {x['nearest_page']} \"{x['nearest_row']}\" ({x['nearest']} against {x['own']})")
    for x in close[:40]:
        print(f"  CLOSE {x['cosine']}: {x['a'][0]} \"{x['a'][1]}\" / {x['b'][0]} \"{x['b'][1]}\"")
    if glossary:                                  # each term's wordings against "What is <term>?" and the rows: a wording nearer a row is shown
        names = [f"What is {t}?" for t in glossary]
        nv = vecs(names)
        for i, (t, ws) in enumerate(glossary.items()):
            for w in ws:
                v = vecs([w])[0]
                own, near = float(v @ nv[i]), v @ rv.T
                j = int(near.argmax())
                if float(near[j]) > own:
                    print(f"  TERM {t} \"{w}\" -> {keys[j][0]} \"{keys[j][1]}\" ({float(near[j]):.3f} against {own:.3f})")
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if misses else 0


if __name__ == "__main__":
    sys.exit(main())
