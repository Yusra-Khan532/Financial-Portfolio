"""Task #760 (docs/finlit-ai/PLAN.md B2): does FinLit AI reach the answer in the Learn docs, before and after the pieces? Measured, not guessed.

    DATABASE_URL=... python scripts/learn_piece_eval.py [--meaning] [--out result.json]

Runs against a database the Learn loader has written (ai_chunk and ai_piece). Questions: scripts/learn_piece_questions.json (36 questions in an
investor's own words about the five deep reports, each with the pieces that answer it) plus one question per company profile: every company snapshot
of the deep reports and 60 company profiles of the other Full reports (chosen by a fixed hash, so every run asks the same ones).

Three ways of reading, each scored on the same questions:
  today     what /api/learn/ai gives FinLit AI now: the Quick view of the right doc (the test even hands it the right doc), the sections its
            question words pick (chunker.route) or all of them, at most 220 words and 2 to 4 table rows of each;
  sections  a search of whole sections (ai_chunk, both views, the same keyword method as the pieces), the best 3, read whole;
  pieces    learn/search.search: the best 6 pieces (keywords + companies, and with --meaning our own vectors, ask/ownvec.py).
A question is answered when a gold piece's own words (ten words from its text) are inside what was read. Also counted: the words FinLit AI had to
read, which is the cost and the noise of each way, and (pieces) whether the answer is in the FIRST piece returned.

Task #844 (B2, each risk and each driver its own piece) adds the "item" questions: one for each of ITEM_SAMPLE rows of the risk and driver tables
(chosen by a fixed hash), asked in plain words ("What is the risk from imports for Metals & Mining, and who is most exposed?"). Its answer is the
row itself: answered when every cell of the row is inside what was read, so it scores the same whether the row is a piece of its own or a row of
a whole-table piece (before #844).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))



from finlit.learn.evaluate import answered, questions  # noqa: E402  (shared with the weekly retrieval test, task #844)


def today_read(doc_id: str, q: str) -> str:
    """What /api/learn/ai hands FinLit AI for this doc and question now (learn/api.py ai_read, Platinum: every section open)."""
    from finlit.learn import chunker, content, loader
    built = content.stored(doc_id, "quick")
    if not built:
        return ""
    doc = loader.checked(built)[0]
    _, hint = chunker.route(q)
    keys = [s["key"] for s in doc["sections"]]
    pick = [k for k in hint if k in keys]
    parts = []
    for s in doc["sections"]:
        if s.get("held") or s.get("writing"):
            continue
        parts.append(s.get("lead") or "")
        if s["key"] in pick or not pick:
            prose, rows = chunker._text(s.get("body_html") or "")
            parts.append(" ".join(prose.split()[:220]))
            parts += rows[:4] if s["key"] in pick else rows[:2]
    return " ".join(re.sub(r"<[^>]+>", " ", p) for p in parts)


async def sections_read(conn, q: str) -> str:
    from finlit.learn import search
    tq = search.or_query(q)
    if not tq:
        return ""
    rows = await conn.fetch(
        "WITH c AS (SELECT c.*, setweight(to_tsvector('english', d.title || ' ' || c.section_key), 'A') || setweight(to_tsvector('english', c.answer_line || ' ' "
        "|| c.text), 'B') || setweight(to_tsvector('english', array_to_string(c.table_rows, ' ')), 'C') AS tsv FROM ai_chunk c JOIN doc d USING (doc_id)) "
        "SELECT c.answer_line, c.text, c.table_rows FROM c, to_tsquery('english', $1) q WHERE c.tsv @@ q ORDER BY ts_rank_cd(c.tsv, q, 1) DESC LIMIT 3", tq)
    return " ".join(r["answer_line"] + " " + r["text"] + " " + " ".join(r["table_rows"]) for r in rows)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--meaning", action="store_true", help="also search by our own vectors (needs the model and the own-embed vectors)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    import asyncpg
    from finlit.learn import search
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    qs = await questions(conn)
    enc = None
    if a.meaning:
        from finlit.ask import ownvec
        enc = ownvec.encoder()
        if enc is None:
            raise SystemExit("--meaning: no model (EMBED_MODEL_DIR)")
    ways = ["today", "sections", "pieces"] + (["pieces+meaning"] if enc else [])
    score = {w: {"answered": 0, "words": 0, "first": 0, "by_kind": {}} for w in ways}
    misses: Dict[str, List[str]] = {w: [] for w in ways}
    for item in qs:
        for w in ways:
            if w == "today":
                read = today_read(item["doc"], item["q"])
            elif w == "sections":
                read = await sections_read(conn, item["q"])
            else:
                qv = enc.query(item["q"]) if w == "pieces+meaning" else None
                got = await search.search(conn, item["q"], "plat", limit=6, qv=qv, model=enc.version if qv is not None else None)
                read = " ".join(g["heading"] + " " + g["text"] + " " + " ".join(g["rows"]) for g in got)
                if got:
                    score[w]["first"] += answered(item, got[0]["heading"] + " " + got[0]["text"] + " " + " ".join(got[0]["rows"]))
            hit = answered(item, read)
            s = score[w]
            s["answered"] += hit
            s["words"] += len(read.split())
            k = s["by_kind"].setdefault(item["kind"], [0, 0])
            k[0] += hit
            k[1] += 1
            if not hit:
                misses[w].append(item["q"])
    n = len(qs)
    report = {"questions": n, "kinds": {k: sum(1 for q in qs if q["kind"] == k) for k in ("topic", "company-deep", "company", "item")},
              "ways": {w: {"answered": s["answered"], "share": round(s["answered"] / n, 3), "words_read_avg": round(s["words"] / n),
                           **({"first": s["first"]} if w.startswith("pieces") else {}),
                           "by_kind": {k: f"{v[0]}/{v[1]}" for k, v in s["by_kind"].items()}} for w, s in score.items()},
              "missed_topics": {w: [q for q in m if q in {x["q"] for x in qs if x["kind"] == "topic"}] for w, m in misses.items()}}
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
