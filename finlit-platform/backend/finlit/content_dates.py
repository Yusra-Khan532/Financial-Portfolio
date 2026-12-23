"""Task #664 (search pipeline S4, part 2): the day each page whose text lives in the repository last really changed, for the sitemap's `lastmod`.

Glossary terms (normalize/glossary_data.json), the F&O Academy's lessons and tools (data/fno_academy.json) and the investors FinLit's editors track
(data/tracked_investors.json) are written in the repository, not stored in the database. data/content_dates.json records, for each such page, a digest
of its own entry and the day that entry last changed (first filled from the git history of those files, backend/scripts/content_dates.py).

An entry whose text changed after the file was last brought up to date no longer matches its digest: the day it changed is not known here, so the page
has no date (the sitemap then leaves `lastmod` out) until the script is run again. Never "today" and never the build's day: every deploy would move
that on, and a page would say it changed when only the site was built again.
Nothing here fails a build or a test: a stale file only means some pages carry no day, and stale() names them.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

DATES_FILE = Path(__file__).parent / "data" / "content_dates.json"
GLOSSARY_FILE = Path(__file__).parent / "normalize" / "glossary_data.json"
FNO_FILE = Path(__file__).parent / "data" / "fno_academy.json"
INVESTORS_FILE = Path(__file__).parent / "data" / "tracked_investors.json"


def digest(entry: Any) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def entries(glossary: Mapping[str, Any], fno: Mapping[str, Any], investors: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Each repository-written page's own entry, by its address (no leading slash), from the files' parsed contents."""
    out: Dict[str, Any] = {f"glossary/{t['id']}": t for t in glossary.get("terms", []) if isinstance(t, dict) and t.get("id")}
    for m in fno.get("modules", []):
        for lesson in m.get("lessons", []):
            out[f"learn/fno-academy/{lesson['id']}"] = lesson
    for tool in fno.get("tools", []):
        out[f"learn/fno-academy/{tool['id']}"] = tool
    for inv in (investors or {}).get("investors", []):
        if isinstance(inv, dict) and inv.get("key"):
            out[f"superinvestors/{inv['key']}"] = inv
    return out


@lru_cache(maxsize=1)
def _current() -> Dict[str, str]:
    return {p: digest(e) for p, e in entries(*(json.loads(f.read_text(encoding="utf-8")) for f in (GLOSSARY_FILE, FNO_FILE, INVESTORS_FILE))).items()}


@lru_cache(maxsize=1)
def _recorded() -> Dict[str, Any]:
    try:
        return json.loads(DATES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def dated() -> Dict[str, Optional[date]]:
    """Each repository-written page's last change: the recorded day while its digest matches, else None (not known)."""
    rec = _recorded()
    out: Dict[str, Optional[date]] = {}
    for path, d in _current().items():
        r = rec.get(path)
        out[path] = date.fromisoformat(r[0]) if isinstance(r, list) and len(r) == 2 and r[1] == d else None
    return out


def stale() -> List[str]:
    """The pages whose text changed (or that are new) since the file was brought up to date: python scripts/content_dates.py dates them."""
    return [p for p, d in dated().items() if d is None]
