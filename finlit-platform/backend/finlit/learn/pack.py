"""The analyst-written docs of the team's Learn pack (task #723: pack v44 of 14 Dec 2026, 383 pages, 610 views; it replaces every earlier pack in full).

The pack's docs/*.json are kept in one compact file, data/docs.jsonl.xz (scripts/learn_pack_build.py writes it): one line per doc and view,
"<doc_id>|<view>\\t<the pack's JSON>". At first use the file is decompressed once and each doc's JSON is kept as bytes (about 19 MB); a doc is parsed
only when it is asked for, and the last 64 parsed docs are kept. The stored shape is the pack's own: {doc_id, path, title, level, view, eb, sub,
meta, bc, type, as_of, reviewed, glossary, questions, ai_answers, sections: [{no, key, title, short, access, layer, lead, body_html, blocks, lenses,
lens_notes, words}]}. The returned dicts are shared: callers copy what they change.
"""
from __future__ import annotations

import json
import lzma
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

DATA = Path(__file__).resolve().parent / "data"
FILE = DATA / "docs.jsonl.xz"
MANIFEST = DATA / "docs_manifest.json"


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
    return out


@lru_cache(maxsize=1)
def manifest() -> Dict[str, Any]:
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"pack": None, "files": 0, "page": {}}


def version() -> Optional[str]:
    return manifest().get("pack")


def has(doc_id: str, view: str = "quick") -> bool:
    return (doc_id, view) in _index()


@lru_cache(maxsize=64)
def doc(doc_id: str, view: str = "quick") -> Optional[Dict[str, Any]]:
    """The pack's doc for one view, or None when the pack has no such file."""
    body = _index().get((doc_id, view))
    return json.loads(body) if body is not None else None


def keys() -> Tuple[Tuple[str, str], ...]:
    return tuple(_index().keys())
