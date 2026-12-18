"""Task #830 (docs/finlit-ai/PLAN.md F5): answers from quoted sentences, measured. No model.

    DATABASE_URL=... python scripts/quoted_eval.py [--out result.json] [--show 20]

Runs against a database the Learn loader has written. Sets:
  learn  the 36 investor questions of scripts/learn_piece_questions.json (task #760), each with the pieces that answer it: answered when a quoted
         sentence comes from one of those pieces (right), or from another piece (other: read by hand with --show);
  bank   the team's question bank's explain questions (intent EXP, 168) and the rest of its questions: the share given a quoted answer.
Every answer's figures are checked against the pieces they were quoted from (an answer with a figure not found is never given), and no answer
reads like advice (service.reads_like_advice). Both tiers: Free (free pieces) and Gold/Platinum (all)."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
HERE = Path(__file__).resolve().parent


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    import asyncpg
    from finlit.ask import quoted, service
    from finlit.ask.qbank import bank
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    spec = json.loads((HERE / "learn_piece_questions.json").read_text())["questions"]
    gold: List[Dict[str, Any]] = []
    for s in spec:
        ids = set()
        for sec, head in s["gold"]:
            r = await conn.fetchval("SELECT piece_id FROM ai_piece WHERE doc_id = $1 AND view = 'full' AND section_key = $2 AND heading = $3", s["doc"], sec, head)
            if r:
                ids.add(r)
        gold.append({"q": s["q"], "doc": s["doc"], "gold": ids})
    out: Dict[str, Any] = {}
    shown: List[Dict[str, Any]] = []
    for tier, levels in (("free", ["free"]), ("paid", ["free", "paid"])):
        right = other = none = advice = 0
        for g in gold:
            c = await quoted.quoted_for(conn, g["q"], levels)
            if c is None:
                none += 1
                continue
            advice += service.reads_like_advice(c["text"])
            if set(c["pieces"]) & g["gold"]:
                right += 1
            else:
                other += 1
            if tier == "paid":
                shown.append({"set": "learn", "q": g["q"], "right": bool(set(c["pieces"]) & g["gold"]), "text": c["text"]})
        out[f"learn:{tier}"] = {"questions": len(gold), "answered": right + other, "fromGoldPiece": right, "fromOtherPieces": other, "none": none, "advice": advice}
        by: Dict[str, List[int]] = {}
        for q in bank()["questions"]:
            c = await quoted.quoted_for(conn, q["question"], levels)
            v = by.setdefault(q["intent"], [0, 0])
            v[1] += 1
            v[0] += bool(c)
            if c and tier == "paid" and q["intent"] in ("EXP",):
                shown.append({"set": "bank", "q": q["question"], "right": None, "text": c["text"]})
        tot = sum(v[1] for v in by.values())
        got = sum(v[0] for v in by.values())
        out[f"bank:{tier}"] = {"questions": tot, "answered": got, "share": round(100.0 * got / tot, 1), "byIntent": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by.items())}}
    await conn.close()
    print(json.dumps(out, indent=1))
    for x in shown[: a.show]:
        print(f"\n### [{x['set']}] {x['q']}  ->  {'gold piece' if x['right'] else 'other pieces' if x['right'] is False else ''}\n{x['text'][:900]}")
    if a.out:
        Path(a.out).write_text(json.dumps({"result": out, "answers": shown}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
