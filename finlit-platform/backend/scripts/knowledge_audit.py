"""The Knowledge Centre's P5 audit (docs/finlit-ai/KNOWLEDGE-CENTRE.md section 4): check one K document, or all of them, before it is added.

    python scripts/knowledge_audit.py finlit/learn/data/knowledge/K039.json [--no-review]     exit 0 = PASS, 1 = an error
    python scripts/knowledge_audit.py --all

It fails on: a missing section; a figure absent from the fact file; a source without a date; advice wording; an AI model or provider name; a dead
internal link; a paragraph duplicated across the library; a missing "data as of"; a formula result not computed in code (finlit/learn/knowledge.audit
lists every rule). --no-review skips only the "reviewed" rule, for a draft before the independent checker has read it; a document is never added
without it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import knowledge, tree   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT.parent / "frontend" / "src" / "App.tsx"


def link_checker():
    paths = {d["slug"] for d in tree.doc_list()} | {r["path"] for r in knowledge.registry()}
    roots = {"/" + p.split("/")[0].split(":")[0] for p in re.findall(r'<Route path="([^"*]+)', APP.read_text(encoding="utf-8"))} \
        if APP.exists() else set()

    def ok(p: str) -> bool:
        if p.startswith("/learn/"):
            return p in paths
        return "/" + p.strip("/").split("/")[0] in roots
    return ok


def bank_ids():
    out = set()
    for f in ("qbank.json", "smoke.json"):
        out |= {q["id"] for q in json.loads((ROOT / "finlit" / "ask" / f).read_text(encoding="utf-8"))["questions"]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--no-review", action="store_true")
    a = ap.parse_args()
    files = [Path(f) for f in a.files] or (list(knowledge.files().values()) if a.all else [])
    if not files:
        ap.error("name a K document or --all")
    ok, bank, failed = link_checker(), bank_ids(), 0
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        lib = knowledge.library_paragraphs(skip_k=doc.get("doc_id", ""))
        err, warn, stats = knowledge.audit(doc, link_ok=ok, bank_ids=bank, library=lib, require_reviewed=not a.no_review)
        print(f"== {doc.get('doc_id')} {doc.get('title')}")
        for e in err:
            print("ERROR", e)
        for w in warn:
            print("warn ", w)
        print("stats", json.dumps(stats, ensure_ascii=False))
        print("PASS" if not err else f"FAIL ({len(err)} errors)")
        failed += bool(err)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
