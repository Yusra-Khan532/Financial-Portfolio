"""The analyst-written docs of the team's Learn pack (task #723: pack v44 of 14 Dec 2026, 383 pages, 610 views; it replaces every earlier pack in full).

The pack's docs/*.json are kept in one compact file, data/docs.jsonl.xz (scripts/learn_pack_build.py writes it): one line per doc and view,
"<doc_id>|<view>\\t<the pack's JSON>". At first use the file is decompressed once and each doc's JSON is kept as bytes (about 19 MB); a doc is parsed
only when it is asked for, and the last 64 parsed docs are kept. The stored shape is the pack's own: {doc_id, path, title, level, view, eb, sub,
meta, bc, type, as_of, reviewed, glossary, questions, ai_answers, sections: [{no, key, title, short, access, layer, lead, body_html, blocks, lenses,
lens_notes, words}]}. The returned dicts are shared: callers copy what they change.
"""
from __future__ import annotations

import hashlib
import json
import lzma
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

DATA = Path(__file__).resolve().parent / "data"
FILE = DATA / "docs.jsonl.xz"
MANIFEST = DATA / "docs_manifest.json"
# Task #754 (18 Dec 2026, the deep sector reports): an industry's Full report written to the deeper standard (docs/learn-deep/STANDARD.md) is kept as
# data/deep/<doc_id>.json in the pack's own shape and replaces the pack's Full report of that industry; the Quick view stays the pack's. Every number
# in it comes from the fact file named in its "facts" field (scripts/deep_report_audit.py checks it before it is added here).
DEEP = DATA / "deep"
# Concept docs (AI-CONTENT, 22 Dec 2026): what FinLit AI is asked and no pack doc holds (the neutral rate, state development loans, ...), written
# in the pack's own shape (Quick view only) as data/concepts/<doc_id>.json and listed in data/concept_docs.csv beside the pack's economy docs.
# They never replace a pack doc: a pack line with the same id wins, and the tests fail on such a clash.
CONCEPTS = DATA / "concepts"


# Task #862 (A3-auto, docs/finlit-ai/A3-AUTO.md): a deep report the pipeline wrote and published (table deep_auto_doc) is laid over the repo seed
# by the nightly learn-docs run (loader.sync -> set_overlay); the repo's data/deep files stay the seed. Empty until something is published.
OVERLAY: Dict[str, Dict[str, Any]] = {}
_OVERLAY_DIGEST = {"v": ""}


def set_overlay(docs: Dict[str, Dict[str, Any]]) -> str:
    """Lay the published pipeline reports over the seed (a report for a doc with a repo deep file is ignored: a session's report stays its
    session's). Returns their digest, which content.content_hash adds, so a newly published version is written on the next run."""
    seeds = _deep_files()
    keep = {k: v for k, v in (docs or {}).items() if k not in seeds}
    OVERLAY.clear()
    OVERLAY.update(keep)
    _OVERLAY_DIGEST["v"] = hashlib.sha1(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode("utf-8"),
                                        usedforsecurity=False).hexdigest()[:16] if keep else ""
    deep_ids.cache_clear()
    doc.cache_clear()
    return _OVERLAY_DIGEST["v"]


def overlay_digest() -> str:
    return _OVERLAY_DIGEST["v"]


@lru_cache(maxsize=None)
def deep_ids() -> Tuple[str, ...]:
    return tuple(sorted(set(_deep_files()) | set(OVERLAY)))


def _deep_files() -> Dict[str, Path]:
    """Each deep report's id and its file, from the folder's own listing: a doc id from a request only picks a listed file, never builds a path."""
    return {p.stem: p for p in DEEP.glob("*.json")} if DEEP.is_dir() else {}


@lru_cache(maxsize=1)
def _index() -> Dict[Tuple[str, str], bytes]:
    out: Dict[Tuple[str, str], bytes] = {}
    if not FILE.exists():
        return out
    for line in lzma.decompress(FILE.read_bytes()).split(b"\n"):
        if not line:
            continue
        key, _, body = line.partition(b"\t")
        doc_id, _, view = key.decode("utf-8").partition("|")
        out[(doc_id, view)] = body
    for doc_id, path in concept_files().items():
        out.setdefault((doc_id, "quick"), path.read_bytes())
    for doc_id, path in knowledge_files().items():         # family K: the source file turned into the pack's shape (learn/knowledge.to_pack)
        from . import knowledge
        out.setdefault((doc_id, "quick"), json.dumps(knowledge.to_pack(json.loads(path.read_text(encoding="utf-8"))),
                                                     ensure_ascii=False).encode("utf-8"))
    return out


def knowledge_files() -> Dict[str, Path]:
    """The written Knowledge Centre documents (family K), by doc id (learn/knowledge.files)."""
    from . import knowledge
    return knowledge.files()


def concept_files() -> Dict[str, Path]:
    """The repo's concept docs (Quick view only), by doc id."""
    return {p.stem: p for p in sorted(CONCEPTS.glob("*.json"))} if CONCEPTS.is_dir() else {}


@lru_cache(maxsize=1)
def manifest() -> Dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"pack": None, "files": 0, "page": {}}


def version() -> Optional[str]:
    return manifest().get("pack")


def has(doc_id: str, view: str = "quick") -> bool:
    return (doc_id, view) in _index() or (view == "full" and doc_id in deep_ids())


@lru_cache(maxsize=64)
def doc(doc_id: str, view: str = "quick") -> Optional[Dict[str, Any]]:
    """The pack's doc for one view (a deep report in place of its Full report, task #754), or None when the pack has no such file."""
    if view == "full" and doc_id in OVERLAY:
        return json.loads(json.dumps(OVERLAY[doc_id]))
    path = _deep_files().get(doc_id) if view == "full" else None
    if path is not None:
        return json.loads(path.read_text(encoding="utf-8"))
    body = _index().get((doc_id, view))
    return json.loads(body) if body is not None else None


def team_doc(doc_id: str, view: str = "quick") -> Optional[Dict[str, Any]]:
    """Task #777: the team's own analyst-written doc of the pack, never a deep report in its place (the fact builder reads this, so a deep
    report's fact file never holds the report's own text: a figure is traced to the team's text and FinLit's data, not to itself)."""
    body = _index().get((doc_id, view))
    return json.loads(body) if body is not None else None


def keys() -> Tuple[Tuple[str, str], ...]:
    return tuple(_index().keys())
