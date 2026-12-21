"""F7 step 3b (task #848): score our model against the outside model on the held-out pairs, feature by feature.

    python scripts/f7/evaluate.py DATA_DIR OWN.jsonl EVAL.json [--min-n 30]

The same checks for both (finlit/ai/own_model.checks: every figure traced to the input, no advice word, no judgement of value, every quote found
in the input, not empty). A feature is "go" only when ours passes at least as often as the outside model on at least --min-n held-out pairs;
"no_go" otherwise; "too_few" below --min-n. A held-out input our model did not answer counts as a fail. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from finlit.ai import own_model as M  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("own")
    ap.add_argument("out")
    ap.add_argument("--min-n", type=int, default=M.MIN_HELDOUT)
    a = ap.parse_args()
    with open(os.path.join(a.data, "heldout.jsonl"), encoding="utf-8") as f:
        held = [json.loads(x) for x in f if x.strip()]
    with open(a.own, encoding="utf-8") as f:
        own = {r["sha"]: r["output"] for r in (json.loads(x) for x in f if x.strip())}
    ev = M.evaluate(held, own, a.min_n)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(ev, f, indent=1)
    print(json.dumps({k: {kk: v[kk] for kk in ("n", "outsideRate", "ownRate", "verdict")} for k, v in ev["features"].items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
