"""Build the question bank's training and evaluation files (task #538; the team's PDF of 4 Dec 2026, "Building the training and evaluation set").

    python scripts/qbank_build.py --out /tmp/qbank          (from backend/)

Writes, from finlit/ask/qbank.json (no model, no network, nothing in the database):
  qbank-all.jsonl          every item in the PDF's 16-field labelling schema (plus `refusal`, `turns`, `split`): each of the 596 questions with its
                           variants (entity swaps; formal, casual, typos, Hinglish; beginner and analyst; a follow-up turn), and advice and refusal cases
  qbank-train.jsonl        the 70% split, by question ID (never by variant, so near-copies never leak into the test set)
  qbank-dev.jsonl          the 15% check split
  qbank-test.jsonl         the 15% frozen test split (the Answer check's "Question bank" set asks its base wordings: qbank.test_set)
  openai-chat.jsonl        the PDF's record format, one line of OpenAI's chat-format JSONL per item (system = the answer rules: the "Describe,
                           never advise" and "Answer rules" sections of ask/service.SYSTEM)
  claude-messages.jsonl    the same as Claude Messages API request bodies
  gold-examples.jsonl      the 3 gold answers per intent and the refusal examples, in the same record format
  stats.json               the balance: items, advice and refusal share (at least 15%), live share (at least 30%), splits, buckets, intents
Gold answers for the other items are empty: the PDF has experts write the static ones and live ones retrieved at build time with their as-of
date (refreshed monthly); the Answer check grades every answer against the rubric meanwhile.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from finlit.ask import qbank
    from finlit.ask.service import SYSTEM
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="the folder to write into")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = qbank.dataset()
    start = SYSTEM.index("Describe, never advise")
    rules = SYSTEM[start:SYSTEM.index("Style and format")].strip()

    def write(name: str, items) -> int:
        n = 0
        with (out / name).open("w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
                n += 1
        return n

    write("qbank-all.jsonl", rows)
    for split in ("train", "dev", "test"):
        write(f"qbank-{split}.jsonl", [r for r in rows if r["split"] == split])
    write("openai-chat.jsonl", (qbank.messages_record(r, rules, "openai") | {"id": r["id"]} for r in rows))
    write("claude-messages.jsonl", (qbank.messages_record(r, rules, "claude") | {"id": r["id"]} for r in rows))
    b = qbank.bank()
    gold = [{"intent": k, "messages": [{"role": "user", "content": e["q"]}, {"role": "assistant", "content": e["a"]}]} for k, v in b["examples"].items() for e in v]
    gold += [{"intent": "REFUSE", "messages": [{"role": "user", "content": e["q"]}, {"role": "assistant", "content": e["a"]}]} for e in b["refuse_examples"]]
    write("gold-examples.jsonl", gold)
    st = qbank.stats(rows)
    (out / "stats.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in st.items() if k not in ("buckets", "intents")}))
    ok = 3000 <= st["items"] <= 6000 and st["advice_or_refusal"] >= 15 and st["live"] >= 30
    print("balance as the PDF asks" if ok else "balance NOT as the PDF asks")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
