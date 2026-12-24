"""The Knowledge Centre's P6 check before deploy (docs/finlit-ai/KNOWLEDGE-CENTRE.md section 4, P6): does each question a K document claims from the
question bank find that document among the Learn library's pieces?

    python scripts/knowledge_bank_check.py [K039 K062 ...]      (default: every written K document)
    python scripts/knowledge_bank_check.py path/to/K039.json    (a draft not yet in data/knowledge/: read in place of any written copy, in memory only)

It cuts every published Learn view (pack docs, concept docs, deep reports, written K documents) into the pieces FinLit AI searches
(learn/chunker.pieces), ranks them for each claimed bank question by BM25 over the pieces' words (the keyword list of learn/search.py, without the
database), and reports where the K document's first piece lands: hit@1, hit@3 and hit@6 (the weekly retrieval test's "page hit at 6"). The live
search adds companies and FinLit's own vectors on top; this is the floor, measured before the page goes live, and again after (the bank's pass
count must not fall). Exit 1 when a primary question (bank_primary in knowledge_docs.csv) misses the top 6; a miss on an 'also' question is only reported.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import chunker, content, knowledge, pack, tree   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STOP = set("what which who whom how why when where is are was were the a an of in on for to and or does do did it its this that these those with by "
           "about from as at be has have had much many me my i you your tell say says there their they can could should would will".split())


def words(t: str):
    out = []
    for w in re.findall(r"[a-z0-9]+", (t or "").lower()):
        if w in STOP:
            continue
        out.append(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def corpus():
    """Every published view's pieces, as (doc_id, path, words)."""
    out = []
    for d in tree.phase1():
        if d.get("canonical"):
            continue
        for view in ("quick", "full") if d.get("full_report") else ("quick",):
            raw = pack.doc(d["doc_id"], view)
            if not raw:
                continue
            for p in chunker.pieces(raw, raw.get("as_of") or ""):
                text = " ".join([p.get("section_title") or "", p.get("heading") or "", p.get("text") or ""] + list(p.get("table_rows") or []))
                out.append((d["doc_id"], d["slug"], words(raw.get("title", "") + " " + text)))
    return out


def main() -> int:
    drafts = {Path(a).stem: Path(a) for a in sys.argv[1:] if a.endswith(".json")}
    if drafts:
        written = knowledge.files
        knowledge.files = lambda: {**written(), **drafts}
    want = [Path(a).stem if a.endswith(".json") else a for a in sys.argv[1:]] or sorted(knowledge.files())
    bank = {}
    for f in ("qbank.json", "smoke.json"):
        bank.update({q["id"]: q["question"] for q in json.loads((ROOT / "finlit" / "ask" / f).read_text(encoding="utf-8"))["questions"]})
    pcs = corpus()
    n = len(pcs)
    df = Counter(w for _, _, ws in pcs for w in set(ws))
    avg = sum(len(ws) for _, _, ws in pcs) / max(1, n)
    tfs = [Counter(ws) for _, _, ws in pcs]
    misses = 0
    print(f"pieces {n}")
    for doc_id in want:
        doc = knowledge.load(doc_id)
        if not doc:
            print(f"{doc_id}: not written")
            continue
        home = set(knowledge.primaries(doc_id))
        for q in doc.get("questions") or []:
            for b in q.get("bank_ids") or []:
                qw = words(bank[b])
                scores = []
                for i, (did, _, ws) in enumerate(pcs):
                    tf, s = tfs[i], 0.0
                    for w in qw:
                        if w in tf:
                            idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                            s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(ws) / avg))
                    scores.append((s, did))
                ranked = []
                for s, did in sorted(scores, reverse=True):
                    if did not in ranked:
                        ranked.append(did)
                    if len(ranked) >= 6:
                        break
                rank = ranked.index(doc_id) + 1 if doc_id in ranked else None
                misses += rank is None and b in home
                print(f"{doc_id} {b} {'primary' if b in home else 'also'} rank {rank or '>6'} | {bank[b]} | top: {ranked[:3]}")
    return 1 if misses else 0


if __name__ == "__main__":
    sys.exit(main())
