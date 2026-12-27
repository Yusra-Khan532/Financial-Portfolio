"""Rebuild the short answers ("ai_answers") of the Learn concept docs with the site's builder (finlit/learn/answers.py): an answer with a fault
(a cut sentence, under eight words, an abbreviation at its end) is rebuilt from the page's own "Questions people ask"; one without is kept.

    python scripts/learn_answers.py            # write the docs that change, and print each changed answer, old and new
    python scripts/learn_answers.py --check    # print only; exit 1 if any doc would change

Run it after writing or merging a concept doc (tests/test_learn_answers.py fails until it is run)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.learn import answers, pack  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    changed = 0
    for doc_id, path in sorted(pack.concept_files().items()):
        d = json.loads(path.read_text(encoding="utf-8"))
        new = answers.build(d)
        if new == d["ai_answers"]:
            continue
        for old, n in zip(d["ai_answers"], new):
            if old["a"] != n["a"]:
                changed += 1
                print(f"{doc_id} | {n['q']}\n  old: {old['a']}\n  new: {n['a']}")
        if not args.check:
            d["ai_answers"] = new
            path.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{changed} answer(s) {'to rebuild' if args.check else 'rebuilt'}")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
