"""HS chapters to FinLit's Learn industries (task #884), from the checked file hs_chapters.json. A chapter not in the file stays unmapped."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

FILE = Path(__file__).with_name("hs_chapters.json")


@lru_cache(maxsize=1)
def chapters() -> Dict[int, Dict[str, object]]:
    raw = json.loads(FILE.read_text(encoding="utf-8"))["chapters"]
    return {int(k): {"title": v["title"], "industries": tuple(v["industries"])} for k, v in raw.items()}


def for_chapters(chs: Iterable[int]) -> List[str]:
    """The Learn doc ids the chapters map to, in the chapters' order, each once; unmapped chapters add nothing."""
    out: List[str] = []
    m = chapters()
    for c in chs:
        for d in m.get(int(c), {}).get("industries", ()):          # type: ignore[union-attr]
            if d not in out:
                out.append(d)
    return out


def all_doc_ids() -> Tuple[str, ...]:
    return tuple(sorted({d for v in chapters().values() for d in v["industries"]}))  # type: ignore[union-attr]


def match_patterns(doc_id: str) -> Tuple[str, str]:
    """(exact, LIKE pattern) for the notices that describe a Learn doc: an industry (A-I-...) also takes its sub-industries' notices
    (A-B-<same address>--...); a sub-industry takes only its own (a chapter mapped to the whole industry, such as cereals, is not every
    sub-industry's)."""
    if doc_id.startswith("A-I-"):
        return doc_id, "A-B-" + doc_id[4:] + "--%"
    return doc_id, doc_id
