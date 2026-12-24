"""The companies FinLit Learn's industry docs need stored reports for (22 Dec 2026, the coordinator, from A3-odd-2's gap notes).

A company is judged by ITS OWN doc: the sub-industry doc whose group holds it (industry and basic industry; when that page redirects to its
industry, the industry doc), or the industry doc when no sub-industry doc holds it. Every macro and sector doc has a Full report, so "in some
Full-report doc's group" would be every classified company; the company's own doc says whether a report reads it:
  1. "report": its own doc has a Full report (a deep report reads each company's latest results from its stored report);
  2. "extra": its own doc is an A3-extra doc (queue "auto" of A3-RANKING.md, ranks 228-282: a Quick view only so far, written next by the A3-auto
     pipeline), such as Jute & Jute Products, Road Transport, Multi Utilities, Leisure Products and Cycles.

The nightly ingest (worker.ingest_all) gives the members with no stored report a share of each run (Store.learn_gap_symbols). The ingest process
reads the small packaged map (data/gap_groups.json, a few kB) instead of the doc tree, which costs about 57 MB to load in a fresh process and would
lift the ingest job above its 200 MB weight; tests/test_learn_gap_ingest.py keeps the map equal to the tree (build_map)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

REPORT, EXTRA, NAMED = "report", "extra", "named"
MAP = Path(__file__).resolve().parent / "data" / "gap_groups.json"
# 22 Dec 2026 (the coordinator: refills are C2's): companies a deep-report session named as having no stored report, by NSE symbol or BSE code,
# whatever their rank or doc group (data/gap_named.json, with each one's report). They go first while they have no stored summary.
NAMED_FILE = Path(__file__).resolve().parent / "data" / "gap_named.json"
SOURCE = ("learn/gapset.py build_map(): each family-A sub-industry doc (key 'industry|basic industry') and industry doc (key 'industry') with its "
          "own kind: 'report' (a Full report), 'extra' (an A3-extra doc) or null (neither); a redirected sub-industry page takes its industry doc's kind")


def extra_docs() -> List[Dict[str, Any]]:
    """The A3-extra docs (queue "auto" of the packaged ranking), in rank order; a doc the tree does not hold is skipped. Reads the doc tree."""
    from . import tree
    from .autowrite import queue
    by_id = tree.by_id()
    return [by_id[r["doc_id"]] for r in queue.ranking() if r["queue"] == "auto" and r["doc_id"] in by_id]


def build_map() -> Dict[str, Any]:
    """The map from the doc tree (for the packaged file and its test): {"source", "sub": {"industry|basic": kind}, "industry": {"industry": kind}}."""
    from . import groups, tree
    extra_ids = {d["doc_id"] for d in extra_docs()}
    by_id = tree.by_id()

    def own(d: Optional[Dict[str, Any]]) -> Optional[str]:
        if d is None:
            return None
        return EXTRA if d["doc_id"] in extra_ids else REPORT if d.get("full_report") else None

    sub: Dict[str, Optional[str]] = {}
    ind: Dict[str, Optional[str]] = {}
    for d in tree.doc_list():
        if d.get("family") != "A" or d["level"] not in ("sub", "industry"):
            continue
        g = groups.of(d)
        k = own(d) or own(by_id.get(d.get("canonical") or ""))   # None kept: a company whose own doc has neither is not in the set
        if d["level"] == "sub":
            sub[f"{g['industry']}|{g['value']}"] = k
        else:
            ind[g["value"]] = k
    return {"source": SOURCE, "sub": dict(sorted(sub.items())), "industry": dict(sorted(ind.items()))}


@lru_cache(maxsize=1)
def named() -> List[str]:
    """The named companies, in the file's order (by report)."""
    return list(json.loads(NAMED_FILE.read_text(encoding="utf-8"))["symbols"])


@lru_cache(maxsize=1)
def packaged() -> Dict[str, Any]:
    return json.loads(MAP.read_text(encoding="utf-8"))


def kind_of(cls: Optional[Dict[str, Any]], m: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """REPORT or EXTRA by the company's own doc (its company_classification row), else None (its own doc has neither, or no doc holds it)."""
    if not cls:
        return None
    m = m or packaged()
    sub_key = f"{cls.get('industry')}|{cls.get('basic_industry')}"
    if sub_key in m["sub"]:                       # its sub-industry doc decides, whatever it says
        return m["sub"][sub_key]
    return m["industry"].get(cls.get("industry") or "")
