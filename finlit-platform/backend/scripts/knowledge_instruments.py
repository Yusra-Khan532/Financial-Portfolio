"""The instrument register (the coordinator, 26 Dec 2026): list every distinct instrument (circular, regulation, act, notification) that a
written Knowledge Centre document's rules rest on, with the documents and rules that use it, and merge the list into
finlit/learn/data/knowledge_instruments.csv without touching the answers already there.

    python scripts/knowledge_instruments.py [DIR_OR_FILE ...]      # default: finlit/learn/data/knowledge
    python scripts/knowledge_instruments.py --check                # print the rows not yet checked, by owner

One row per source address (finlit.learn.knowledge.instrument_key). Columns: url, title, published, publisher, docs, rules, owner, status,
now_carried_by, evidence, checked_by, checked_on, tried. status is one of finlit.learn.knowledge.INSTRUMENT_STATUS, or empty (not yet
checked); now_carried_by names what carries the duty now (for amended, consolidated, replaced); now_cite, for consolidated, the
form(s) a rule must name ('|'-separated, e.g. 'ICDR Regulations, 2018|Regulations 2018'; default now_carried_by); evidence is the primary source and the
paragraph that settles it; tried, for cant_tell, says what was tried. owner: KC-PLAN for an instrument two or more documents cite or that a
pilot cites; otherwise the lane of the one document that cites it (knowledge_docs.csv wave and lane map below).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.learn import knowledge  # noqa: E402

COLUMNS = ["url", "title", "published", "publisher", "docs", "rules", "owner", "status", "now_carried_by", "now_cite", "evidence", "checked_by",
           "checked_on", "tried"]
PILOTS = {"K039", "K062", "K084", "K190", "K194", "K196"}
LANES = (("KC-1", 40, 61, {"K188", "K198"}), ("KC-2", 63, 83, {"K197"}), ("KC-3", 85, 98, {"K195"}))


def lane(doc_id: str) -> str:
    if doc_id in PILOTS:
        return "KC-PLAN"
    n = int(doc_id[1:])
    for name, lo, hi, extra in LANES:
        if lo <= n <= hi or doc_id in extra:
            return name
    return "KC-PLAN"


def collect(paths: list[Path]) -> dict[str, dict]:
    files: dict[str, Path] = {}
    for p in paths:
        for f in ([p] if p.is_file() else sorted(p.glob("K*.json"))):
            files[f.stem] = f                                   # a later path wins: pass the freshest copies last
    out: dict[str, dict] = {}
    for did, f in sorted(files.items()):
        d = json.loads(f.read_text(encoding="utf-8"))
        srcs = {s.get("id"): s for s in d.get("sources") or []}
        for r in d.get("rules") or []:
            s = srcs.get(r.get("source"))
            if not s or not s.get("url"):
                continue
            k = knowledge.instrument_key(s["url"])
            e = out.setdefault(k, {"url": k, "title": s.get("document", ""), "published": s.get("published", ""),
                                   "publisher": s.get("publisher", ""), "docs": set(), "rules": []})
            e["docs"].add(did)
            e["rules"].append(f"{did}:{r.get('id')}")
    return out


def merge(found: dict[str, dict], path: Path) -> list[dict]:
    old = knowledge.instruments(path)
    rows = []
    for k in sorted(set(old) | set(found)):
        row = {c: "" for c in COLUMNS}
        row.update(old.get(k, {}))
        if k in found:
            f = found[k]
            docs = sorted(set(f["docs"]) | set(filter(None, (row.get("docs") or "").split(";"))))
            row.update(url=k, docs=";".join(docs), rules=";".join(sorted(set(f["rules"]) | set(filter(None, (row.get("rules") or "").split(";"))))))
            for c in ("title", "published", "publisher"):
                row[c] = row[c] or f[c]
            row["owner"] = "KC-PLAN" if len(docs) > 1 or any(lane(x) == "KC-PLAN" for x in docs) else lane(docs[0])
        rows.append(row)
    return rows


def main(argv: list[str]) -> int:
    if argv[:1] == ["--check"]:
        reg = knowledge.instruments()
        todo = [r for r in reg.values() if not (r.get("status") or "").strip()]
        for owner in sorted({r["owner"] for r in todo}):
            mine = [r for r in todo if r["owner"] == owner]
            print(f"{owner}: {len(mine)} not yet checked")
        dead = [r for r in reg.values() if r.get("status") in knowledge.INSTRUMENT_DEAD]
        print(f"replaced or withdrawn: {len(dead)}")
        return 0
    paths = [Path(a) for a in argv] or [knowledge.KDIR]
    rows = merge(collect(paths), knowledge.INSTRUMENTS)
    with knowledge.INSTRUMENTS.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} instruments in {knowledge.INSTRUMENTS.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
