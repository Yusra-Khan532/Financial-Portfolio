"""Can FinLit AI's general explanation reach it? (OWN-AI, 26 Dec 2026, for the content lanes)

For each question in a list, this prints what finlit/ask/general.py would build its answer from, with no database and no model:
  PAGE      a Learn page is picked (its doc_id and name), so the answer leads with that page's pieces
  SIDES     both sides of a difference have their own Glossary entry, so the answer sets them side by side
  CARD      the Glossary's definition card answers it first (cards.define_term: "What is EPS?"), before general.py is asked
  ONE SIDE  only one side of a difference is held (named), so the answer says the other is not set side by side
  NOTHING   general, but neither a page nor the Glossary reaches it: write a page, a synonym or a Glossary entry
  -         not read as a general question (a company, a figure, the member's own holding, today's news)

Run it before handing in a Learn or Knowledge Centre doc or a Glossary entry: a new page that no plain question reaches shows as NOTHING. It reads
the Learn index (tree.phase1(): published docs only, so the doc's quick pack must be written) and the Glossary from this checkout. It checks the
pick, not the pieces: whether the page's FAQ items open on the question's words without a figure is the audit's and the bench's to see.

  python scripts/explain_reach.py                      # the 161 questions in scripts/explain_reach_questions.csv
  python scripts/explain_reach.py --only NOTHING       # just the gaps
  python scripts/explain_reach.py "What is a stop-loss?" "Why do companies buy back shares?"
  python scripts/explain_reach.py --csv my_questions.csv   # a file with a "question" column

Not a gate: it exits 0 whatever it finds.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.ask import cards  # noqa: E402
from finlit.ask import general as G  # noqa: E402

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "explain_reach_questions.csv"
VERDICTS = ("CARD", "PAGE", "SIDES", "ONE SIDE", "NOTHING", "-")


def reach(question: str) -> Dict[str, str]:
    """What general.answer would build from, for one question: its verdict and what it found. Pure over the Learn index and the Glossary."""
    card = cards.define_term(question)
    if card:
        return {"verdict": "CARD", "kind": "what", "found": str(card.get("term"))}
    kind = G.kind_of(question)
    if kind is None or G.unheld_name(question) and not G.sides_of(question):
        return {"verdict": "-", "kind": "", "found": ""}
    page = G.pick_page(question, kind=kind)
    names = G.sides_of(question) if kind in ("diff", "choice") else None
    sides = G.side_meanings(names) if names else None
    if page:
        return {"verdict": "PAGE", "kind": kind, "found": f"{page.get('doc_id')} {page.get('name')}"}
    if sides and sides[0] and sides[1]:
        a, b = sides
        found = a["term"] if a is b else f"{a['term']} | {b['term']}"
        return {"verdict": "SIDES", "kind": kind, "found": found}
    if sides and (sides[0] or sides[1]):
        held = sides[0] or sides[1]
        miss = names[1] if sides[0] else names[0]
        return {"verdict": "ONE SIDE", "kind": kind, "found": f"{held['term']}; not held: {miss}"}
    return {"verdict": "NOTHING", "kind": kind, "found": ""}


def read_questions(path: Path) -> List[Dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if (r.get("question") or "").strip()]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("questions", nargs="*", help="questions to check; none means the list file")
    ap.add_argument("--csv", type=Path, default=QUESTIONS, help="a CSV with a 'question' column")
    ap.add_argument("--only", choices=VERDICTS, help="print only this verdict")
    a = ap.parse_args(argv)
    rows = [{"id": f"Q{i + 1}", "question": q} for i, q in enumerate(a.questions)] if a.questions else read_questions(a.csv)
    count: Counter = Counter()
    for r in rows:
        got = reach(r["question"])
        count[got["verdict"]] += 1
        if a.only and got["verdict"] != a.only:
            continue
        planned = f" [{r['planned']}]" if r.get("planned") else ""
        print(f"{r.get('id', '')}\t{got['verdict']:8}\t{got['kind']:6}\t{r['question']}{planned}\t{got['found']}")
    print("\n" + " · ".join(f"{v} {count[v]}" for v in VERDICTS) + f" · of {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
