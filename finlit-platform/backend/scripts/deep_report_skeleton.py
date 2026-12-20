"""Task #862 (A3-auto, step a): a deep report's code-filled skeleton and its writer's brief, from its fact file.

    python scripts/deep_report_skeleton.py docs/learn-deep/facts/<doc_id>.json --out <dir> [--level industry]

Writes two files into <dir>:
  <doc_id>.brief.json      what the writer gets (step b, on the offload runner): each prose slot's id, brief, words, the aspects it is the
                           place for, and the handles it may use (id, the figure as written, what it means). No figure is typed by the writer.
  <doc_id>.facts-only.json the report with every table, list and figure filled by code and each slot's facts-only text (held: never published
                           as written prose; docs/finlit-ai/A3-AUTO.md)
and prints the counts. Nothing is written to the repo's reports or the database.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn.autowrite import handles, sections   # noqa: E402


def brief(rep: sections.Report, reg: handles.Registry) -> dict:
    out = []
    for slot in rep.slots():
        out.append({"id": slot.id, "brief": slot.brief, "words": list(slot.words), "aspects": list(slot.aspects),
                    "handles": [{"id": i, "text": t, "means": m} for i, t, m in reg.catalogue(slot.handles)]})
    return {"doc_id": rep.doc_id, "level": rep.level, "title": rep.title, "as_of": rep.as_of, "slots": out,
            "rules": "Write plain text only. Never type a digit: every figure, date and count is a handle {{id}} from the slot's list, with an "
                     "optional filter (|signed, |rose, |up, |grew, |higher, |widened, |gain, |above, |rise, |fixed). Describe, never advise: no "
                     "buy, sell, hold, target, cheap, expensive, attractive, undervalued, best. Never name another website."}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("facts")
    ap.add_argument("--out", required=True)
    ap.add_argument("--level")
    a = ap.parse_args()
    facts = json.loads(Path(a.facts).read_text(encoding="utf-8"))
    reg = handles.Registry(facts)
    rep = sections.skeleton(facts, reg, level=a.level)
    doc, held = sections.assemble(rep, reg, {})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{rep.doc_id}.brief.json").write_text(json.dumps(brief(rep, reg), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / f"{rep.doc_id}.facts-only.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tables = sum(s["body_html"].count("<table") for s in doc["sections"])
    print(json.dumps({"doc_id": rep.doc_id, "level": rep.level, "slots": len(rep.slots()), "handles": len(reg.handles), "tables": tables,
                      "aspects_by_code": sum(1 for v in rep.aspects.values() if v["status"] == "covered"), "held": len(held)}))


if __name__ == "__main__":
    main()
