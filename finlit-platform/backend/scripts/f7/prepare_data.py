"""F7 step 1 (task #848): F1's exported pairs -> train.jsonl and heldout.jsonl, with no leak and no member data.

    python scripts/f7/prepare_data.py PAIRS.jsonl OUT_DIR [--share 0.15] [--cutoff 2027-02-01]

PAIRS.jsonl is F1's export (GET /api/admin/ai-costs/pairs/export, or scripts/export_training_pairs.py). Writes OUT_DIR/train.jsonl (chat format),
OUT_DIR/heldout.jsonl (the held-out pairs as exported: input, the outside model's output, refs) and OUT_DIR/data.json (the report: counts per
feature, member data found and left out, the cut-off, both leak counts, which must be 0, and each file's SHA-256). Standard library only;
runs anywhere (a laptop, Kaggle). Never on FinLit's server: no model is loaded here, but the files can be large.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from finlit.ai import own_model as M  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs")
    ap.add_argument("out")
    ap.add_argument("--share", type=float, default=M.HELDOUT_SHARE)
    ap.add_argument("--cutoff", type=date.fromisoformat, default=None)
    a = ap.parse_args()
    with open(a.pairs, encoding="utf-8") as f:
        got = M.prepare((json.loads(line) for line in f if line.strip()), a.share, a.cutoff)
    os.makedirs(a.out, exist_ok=True)
    paths = {"train": os.path.join(a.out, "train.jsonl"), "heldout": os.path.join(a.out, "heldout.jsonl")}
    with open(paths["train"], "w", encoding="utf-8") as f:
        for p in got["train"]:
            f.write(json.dumps(M.to_chat(p), ensure_ascii=False) + "\n")
    with open(paths["heldout"], "w", encoding="utf-8") as f:
        for p in got["heldout"]:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    rep = {**got["report"], "leaks": M.leaks(got["train"], got["heldout"]), "files": {k: M.sha256_file(v) for k, v in paths.items()}}
    with open(os.path.join(a.out, "data.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps({k: rep[k] for k in ("read", "train", "heldout", "notPassed", "duplicates", "memberData", "dropped", "cutoff", "leaks")}))
    if any(rep["leaks"].values()):
        print("a held-out pair shares a company or an input with the training set: stop", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
