"""The doc list (spec sections 1 and 3; the pack's reference/build_doc_list.py).

Family A, the tree, is never typed by hand: it is read from FinLit's own copy of the NSE Indices classification (finlit/data/nse_classification.json,
the July 2023 structure that finlit/taxonomy.py already uses: 12 macro sectors, 22 sectors, 59 industries, 197 basic industries). Each node gets one
doc; ids come from the address (FinLit's own ids, decision of 11 Dec open item 2), the NSE code is kept in `code`. Families B to D come from the pack's
data/doc_list_non_tree.csv (pack v44: 41 economy docs B01-B41, 7 index docs C01-C07, 45 tool guides D01-D45). The loader refuses a file whose counts
are not 12 / 22 / 59 / 197, a duplicate address and a reserved slug.

Published (phase 1): every doc the team's Learn pack has written (task #723, pack v44: all 383 pages, pack.py). A doc the pack has not written stays
phase 2 (draft, not published). A doc has a Full report when the pack has its Full report file (227 of them, macro maps and sectors included).
"""
from __future__ import annotations

import csv
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import jsonx
from . import pack

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NSE_FILE = HERE.parent / "data" / "nse_classification.json"
EXPECTED = {"macro": 12, "sector": 22, "industry": 59, "sub": 197}
RESERVED = {"fno-academy", "sectors", "economy", "indices", "tools", "map", "search", "knowledge"}

# Task #640 Phase 1 published 15 economy docs and a 10-sub-industry pilot; since task #723 every doc the pack has written is published.
# Concept docs (data/concept_docs.csv, pack.CONCEPTS): economy docs B42 onwards written in the repo for what FinLit AI is asked and the pack holds.
# Family K (docs/finlit-ai/KNOWLEDGE-CENTRE.md): the Knowledge Centre documents K001-K199 at /learn/knowledge/<category>/<slug>, listed in
# data/knowledge_docs.csv; published (phase 1) only once its data/knowledge/<doc_id>.json is written and passes scripts/knowledge_audit.py.
EXPECTED_FAMILIES = {"A": 290, "B": 94, "C": 7, "D": 45, "K": 199}

# Rule O (spec section 4, templates.json order_driven_industries): the order-driven industries among NSE's 59.
ORDER_DRIVEN = {"Aerospace & Defense", "Construction", "Electrical Equipment", "Industrial Manufacturing", "Transport Infrastructure"}


def slug(s: Any) -> str:
    """Lower case, '&' and brackets dropped, other characters to '-' (the pack's reference slug rule)."""
    s = re.sub(r"\([^()]*\)", " ", str(s).lower().replace("&", " "))     # [^()]: linear on any input (no backtracking on many "(")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def nse_rows(path: Path = NSE_FILE) -> Tuple[List[Dict[str, str]], str]:
    data = jsonx.loads(path.read_text(encoding="utf-8"))
    return data["basic_industries"], f"NSE Indices {data.get('edition', '')}".strip()


def tree_docs(rows: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """One doc per node, parents before children. Raises ValueError on a slug collision or a reserved slug."""
    docs: List[Dict[str, Any]] = []
    seen: Dict[str, Dict[str, Any]] = {}
    paths: Dict[str, str] = {}
    for r in rows:
        m, s, i, b = r["macro_sector"].strip(), r["sector"].strip(), r["industry"].strip(), r["basic_industry"].strip()
        ms, ss, ins, bs = slug(m), slug(s), slug(i), slug(b)
        nodes = (
            ("macro", "A-M-" + ms, r["macro_sector_code"], m, None, "/learn/sectors/map/" + ms, "T1-M"),
            ("sector", "A-S-" + ss, r["sector_code"], s, "A-M-" + ms, "/learn/sectors/" + ss, "T1"),
            ("industry", f"A-I-{ss}--{ins}", r["industry_code"], i, "A-S-" + ss, f"/learn/sectors/{ss}/{ins}", "T1"),
            ("sub", f"A-B-{ss}--{ins}--{bs}", r["basic_industry_code"], b, f"A-I-{ss}--{ins}", f"/learn/sectors/{ss}/{ins}/{bs}", "T1"),
        )
        for level, doc_id, code, name, parent, path, tpl in nodes:
            if doc_id in seen:
                continue
            if path in paths:
                raise ValueError(f"slug collision: {path} for {doc_id} and {paths[path]}")
            last = path.rstrip("/").split("/")[-1]
            if level in ("sector", "macro") and last in RESERVED:
                raise ValueError(f"reserved slug: {path}")
            paths[path] = doc_id
            d = {"doc_id": doc_id, "family": "A", "template": tpl, "level": level, "code": code, "name": name, "slug": path,
                 "parent_id": parent, "full_report": pack.has(doc_id, "full"), "canonical": None,
                 "order_driven": (i in ORDER_DRIVEN) if level in ("industry", "sub") else False,
                 "macro": m, "sector": s, "industry": i if level in ("industry", "sub") else None, "sub": b if level == "sub" else None}
            seen[doc_id] = d
            docs.append(d)
    # One page when an industry has a single sub-industry with the same name (Aerospace & Defense): the sub-industry address redirects to it.
    kids: Dict[str, List[Dict[str, Any]]] = {}
    for d in docs:
        if d["level"] == "sub":
            kids.setdefault(d["parent_id"], []).append(d)
    for d in docs:
        if d["level"] == "industry":
            k = kids.get(d["doc_id"], [])
            if len(k) == 1 and slug(k[0]["name"]) == slug(d["name"]):
                k[0]["canonical"] = d["slug"]
    return docs


def counts(docs: List[Dict[str, Any]]) -> Dict[str, int]:
    c = {k: 0 for k in EXPECTED}
    for d in docs:
        if d["family"] == "A":
            c[d["level"]] += 1
    return c


def non_tree(path: Path = DATA / "doc_list_non_tree.csv", concepts: Optional[Path] = DATA / "concept_docs.csv") -> List[Dict[str, Any]]:
    rows: List[Dict[str, str]] = []
    for p in (path, concepts):
        if p is not None and p.exists():
            with open(p, newline="", encoding="utf-8") as f:
                rows += list(csv.DictReader(f))
    out = []
    for r in rows:
        words = [x.strip() for x in (r.get("synonyms") or "").split(";") if x.strip()]
        out.append({"doc_id": r["doc_id"], "family": r["family"], "template": r["template"], "level": r["level"], "code": r["code"], "name": r["name"],
                    "slug": r["slug"], "parent_id": r["parent_id"] or None, "full_report": pack.has(r["doc_id"], "full"), "canonical": None,
                    "order_driven": False, "refresh": r.get("refresh") or None, "publisher": r.get("publisher") or None,
                    "phase": int(r["phase"]) if (r.get("phase") or "").isdigit() else None,
                    # a tool guide's last column is its area on the landing page (Discover, Company 360, ...): the hub groups the guides by it, and
                    # search finds them by it too
                    "group": words[0] if r["family"] == "D" and words else None,
                    "synonyms": words})
    return out


def knowledge_docs() -> List[Dict[str, Any]]:
    """Family K, from data/knowledge_docs.csv (finlit/learn/knowledge.registry): one doc per row, its category as its group."""
    from . import knowledge
    out = []
    for r in knowledge.registry():
        out.append({"doc_id": r["doc_id"], "family": "K", "template": "T-K", "level": "knowledge", "code": r["doc_id"], "name": r["title"],
                    "slug": r["path"], "parent_id": None, "full_report": False, "canonical": None, "order_driven": False,
                    "refresh": None, "publisher": None, "phase": None, "group": r["category"], "category_slug": r["category_slug"],
                    "wave": int(r["wave"]) if (r.get("wave") or "").isdigit() else None,
                    # the words members type for the page, English and Hinglish, ';'-separated (FinLit AI's explanation path finds a page by them)
                    "synonyms": [x.strip() for x in (r.get("synonyms") or "").split(";") if x.strip()]})
    return out


# Written docs kept unpublished on purpose (phase 2, as a draft: no page, no hub link, no search, no sitemap), each with its reason.
UNPUBLISHED = {
    "D45": "21 Dec 2026, the owner: Connect AI assistants (/mcp) is for administrators only until its plan is decided",
}


@lru_cache(maxsize=1)
def doc_list() -> Tuple[Dict[str, Any], ...]:
    """Every doc (290 tree + 93 others = 383) with its phase: 1 (published) when the pack has written it. Raises ValueError when the tree or the
    addresses are not sound."""
    rows, version = nse_rows()
    tree = tree_docs(rows)
    c = counts(tree)
    if c != EXPECTED:
        raise ValueError(f"classification counts {c} differ from {EXPECTED}: check the file version before loading")
    for d in tree:
        d["classification_version"] = version
        d["synonyms"] = []
        d["group"] = None
    out = tree + non_tree() + knowledge_docs()
    for d in out:
        d["phase"] = 1 if pack.has(d["doc_id"], "quick") and d["doc_id"] not in UNPUBLISHED else 2
    slugs = [d["slug"] for d in out]
    dup = sorted({s for s in slugs if slugs.count(s) > 1})
    if dup:
        raise ValueError(f"duplicate addresses: {dup}")
    return tuple(out)


@lru_cache(maxsize=1)
def by_id() -> Dict[str, Dict[str, Any]]:
    return {d["doc_id"]: d for d in doc_list()}


@lru_cache(maxsize=1)
def by_slug() -> Dict[str, Dict[str, Any]]:
    return {d["slug"]: d for d in doc_list()}


@lru_cache(maxsize=1)
def _phase1() -> Tuple[Dict[str, Any], ...]:
    return tuple(d for d in doc_list() if d.get("phase") == 1)


def phase1() -> List[Dict[str, Any]]:
    return list(_phase1())


def chain(doc_id: str) -> List[Dict[str, Any]]:
    """The doc and the docs above it, top first (macro, sector, industry, sub-industry)."""
    ix = by_id()
    out: List[Dict[str, Any]] = []
    x: Optional[str] = doc_id
    while x and x in ix:
        out.append(ix[x])
        x = ix[x].get("parent_id")
    return list(reversed(out))
