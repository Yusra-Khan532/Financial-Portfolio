"""Task #862 (A3-auto), step f: the coverage loop's measure (docs/finlit-ai/A3-AUTO.md, point 10). Pure (no database, no network).

    doc_score(doc)      one deep report: which of its questions it answers, and each gap with what would close it
    all_scores()        every deep report Learn serves (the sessions' and, once published, the pipeline's), with the totals
    weekly_change(a, b) what moved between two runs (posted on task #862)

Questions are the test. A report is asked two sets:
  - the standard's own questions for each aspect that applies to it (learn/aspect_meta.py META, task #871), answered when the aspect is
    covered with its evidence (learn/aspects.check, the audit's rule);
  - FinLit's question bank (596, ask/qbank.py), counted by bucket: a bank question is the report's when its bucket is one of the applicable
    aspects' buckets, answered when an aspect of that bucket is covered. Counts only: never a member's words.
Each gap is one of: a fact the fact builder must add (an aspect owed for want of data), a rewrite (an aspect whose writer text was held or not
written yet), or unaccounted (the audit already fails the report on it). Bank buckets no aspect answers are listed once, for the standard: a
new aspect is proposed only with the questions it answers.
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Any, Dict, Iterable, Optional

from .. import aspects as aspects_mod

REWRITE_MARK = "the writer's text for this part"     # the reason sections._slot_aspects gives a held or unwritten slot's aspect


def _meta() -> Dict[str, Any]:
    from ..aspect_meta import META
    return META


def _bank_buckets() -> Counter:
    from ...ask import qbank
    return Counter(q["bucket"] for q in qbank.bank().get("questions") or [])


def _kind(a: Optional[Dict[str, Any]]) -> str:
    if not isinstance(a, dict) or a.get("status") not in aspects_mod.STATUSES:
        return "unaccounted"
    return "rewrite" if REWRITE_MARK in (a.get("reason") or "") else "fact"


def doc_score(doc: Dict[str, Any], buckets: Optional[Counter] = None) -> Dict[str, Any]:
    """The report's questions answered and its gaps. `buckets`: the bank's question count per bucket (read once by all_scores)."""
    from . import queue  # noqa: F401  (keeps the package import order: queue reads pack, which reads the loader)
    from .. import tree
    meta = _meta()
    buckets = _bank_buckets() if buckets is None else buckets
    errs, _cov = aspects_mod.of_doc(doc)
    node = tree.by_id().get(doc.get("doc_id") or "") or {}
    level = node.get("level") if node.get("level") in ("macro", "sector", "industry", "sub") else "industry"
    want = aspects_mod.applicable(level, node.get("industry"), int(doc.get("standard") or 1))
    got = doc.get("aspects") or {}
    failed = {e.split(":")[1].strip().split(" ")[0] for e in errs if e.startswith("aspects: ")}
    covered = {aid for aid in want if (got.get(aid) or {}).get("status") == "covered" and aid not in failed}
    asked = sum(len(meta[aid][1]) for aid in want if aid in meta)
    answered = sum(len(meta[aid][1]) for aid in covered if aid in meta)
    mine = {b for aid in want if aid in meta for b in meta[aid][2]}
    hit = {b for aid in covered if aid in meta for b in meta[aid][2]}
    bank_asked = sum(buckets.get(b, 0) for b in mine)
    bank_answered = sum(buckets.get(b, 0) for b in hit)
    gaps = []
    for aid in sorted(set(want) - covered):
        a = got.get(aid)
        gaps.append({"aspect": aid, "title": want[aid]["title"], "section": want[aid]["section"], "kind": _kind(a),
                     "reason": (a or {}).get("reason") if isinstance(a, dict) else None,
                     "questions": list(meta[aid][1]) if aid in meta else []})
    return {"doc_id": doc.get("doc_id"), "standard": int(doc.get("standard") or 1), "aspects": {"applicable": len(want), "covered": len(covered)},
            "questions": {"asked": asked, "answered": answered, "pct": round(100 * answered / asked, 1) if asked else None},
            "bank": {"asked": bank_asked, "answered": bank_answered, "pct": round(100 * bank_answered / bank_asked, 1) if bank_asked else None},
            "gaps": gaps, "gap_kinds": dict(Counter(g["kind"] for g in gaps))}


def all_scores(doc_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Every deep report's score, the totals, and the bank buckets no aspect answers (for the standard)."""
    from .. import pack
    meta = _meta()
    buckets = _bank_buckets()
    docs = []
    for d in sorted(doc_ids if doc_ids is not None else pack.deep_ids()):
        doc = pack.doc(d, "full")
        if doc:
            docs.append(doc_score(doc, buckets))
    q_asked = sum(x["questions"]["asked"] for x in docs)
    q_ans = sum(x["questions"]["answered"] for x in docs)
    answered_by_some = {b for v in meta.values() for b in v[2]}
    return {"docs": len(docs), "questions": {"asked": q_asked, "answered": q_ans, "pct": round(100 * q_ans / q_asked, 1) if q_asked else None},
            "gap_kinds": dict(sum((Counter(x["gap_kinds"]) for x in docs), Counter())),
            "unanswered_buckets": {b: n for b, n in sorted(buckets.items()) if b not in answered_by_some},
            "lowest": sorted(({"doc_id": x["doc_id"], "pct": x["questions"]["pct"]} for x in docs),
                             key=lambda r: (r["pct"] if r["pct"] is not None else 101, r["doc_id"]))[:10],
            "by_doc": {x["doc_id"]: x for x in docs}}


def weekly_change(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    """What moved between two all_scores() runs: the total, each doc's change in questions answered, docs added."""
    b, a = before.get("by_doc") or {}, after.get("by_doc") or {}
    moved = {d: round((a[d]["questions"]["pct"] or 0) - (b[d]["questions"]["pct"] or 0), 1) for d in a if d in b
             and a[d]["questions"]["pct"] != b[d]["questions"]["pct"]}
    return {"total_pct": [(before.get("questions") or {}).get("pct"), (after.get("questions") or {}).get("pct")],
            "added": sorted(set(a) - set(b)), "moved": dict(sorted(moved.items(), key=lambda kv: kv[1]))}


_CACHE: Dict[str, Any] = {"key": None, "at": 0.0, "value": None}
TTL_S = 3600.0


def summary() -> Dict[str, Any]:
    """all_scores() without the per-doc detail, for the Console panel: kept an hour and while the same reports are served (a deploy or the
    nightly overlay changes the set), so the panel never recomputes 1.7 s of checks on each visit."""
    from .. import pack
    key = "|".join(sorted(pack.deep_ids())) + "#" + "|".join(sorted(pack.OVERLAY))
    if _CACHE["key"] != key or time.monotonic() - _CACHE["at"] > TTL_S:
        s = all_scores()
        _CACHE.update(key=key, at=time.monotonic(), value={k: v for k, v in s.items() if k != "by_doc"})
    return _CACHE["value"]
