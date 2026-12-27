"""Sort the composer's pieces by what the general answer document makes of them (the coordinator, 27 Dec 2026): for each question, one of
  document      line one answers the question asked
  closest       no sentence answers; a table naming the question's subject is shown as the closest FinLit holds
  neighbour     no sentence answers; the lead is an FAQ of another question on the subject, shown as that question
  plain-on      no document; the composer's lead speaks of what was asked (half the question's own words in its page, heading or words)
  plain-off     no document; the lead speaks of something else: the worst a member can meet
Run from finlit-platform/backend:  python scripts/answer_general_sort.py pieces.json [--docs]
pieces.json is {id: {"question": ..., "pieces": [...]}} as explain.compose gives them. Prints one line per id and the counts; reads nothing
else and changes nothing."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.ask import answerdoc as D  # noqa: E402
from finlit.ask import answergeneral as G  # noqa: E402


def sort_one(question, pieces):
    """(kind, why, document or None)."""
    doc = G.general(question, pieces, [])
    if doc is not None:
        first = D.said(doc["blocks"][0]["text"], doc["cells"])
        kind = "closest-question" if first.startswith(G.CLOSEST_QUESTION.split("{")[0]) else \
            "closest" if first.startswith("FinLit doesn't hold a direct answer") else "document"
        return kind, _lead_of(pieces), doc
    lead = next((p for p in pieces if isinstance(p, dict) and p.get("role") == "lead"), None)
    if lead is None:
        return "plain-off", "no lead piece", None
    how, _ = G.faq_lead(question, lead)
    if how == "off":
        return "faq-off", f"the FAQ names what the question does not: {', '.join(G.names_other(question, G._heading(lead.get('source') or '')))} " \
                          f"[{_lead_of(pieces)}]", None
    on = G.on_subject(question, lead)
    head = G._heading(lead.get("source") or "") or "(no heading)"
    if on:
        why = "the lead is another question on the same subject" if head.endswith("?") else f"a {lead.get('kind')} lead, no sentence that answers"
        return "plain-on", f"{why}: {head} [{_lead_of(pieces)}]", None
    return "plain-off", f"lead off the question ({lead.get('kind')}): {G._page(lead)} > {head} [{_lead_of(pieces)}]", None


def _lead_of(pieces):
    lead = next((p for p in pieces if isinstance(p, dict) and p.get("role") == "lead"), None) or {}
    return f"lead: {lead.get('kind')}, {lead.get('source') or 'a non-Learn line'}" if lead else "no lead"


def main(argv):
    data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    counts = Counter()
    for qid, v in data.items():
        kind, why, doc = sort_one(v["question"], v.get("pieces") or [])
        counts[kind] += 1
        print(f"{qid} | {kind} | {v['question']} | {why}")
        if doc is not None and "--docs" in argv:
            print("    " + D.to_text(D.with_sources(doc)).replace("\n", "\n    "))
    print(" ".join(f"{k} {counts[k]}" for k in ("document", "closest", "closest-question", "faq-off", "plain-on", "plain-off")), f"of {sum(counts.values())}")


if __name__ == "__main__":
    main(sys.argv)
