"""Task #664 (search pipeline S4, part 2): the day each page whose text lives in the repository last really changed, for the sitemap's `lastmod`.

Glossary terms (normalize/glossary_data.json), the F&O Academy's lessons and tools (data/fno_academy.json) and the investors FinLit's editors track
(data/tracked_investors.json) are written in the repository, not stored in the database. data/content_dates.json records, for each such page, a digest
of its own entry and the day that entry last changed (first filled from the git history of those files, backend/scripts/content_dates.py).

An entry whose text changed after the file was last brought up to date no longer matches its digest. It is dated by the day the running build was made
(the website's version.json), which is when its new text went live; never by "today". Bringing the file up to date (the script) keeps that day.
Nothing here fails a build: a stale file only means some pages carry their build's day until the script is run again.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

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


def build_day(dist: Optional[str]) -> Optional[date]:
    """The day the website build being served was made (version.json's builtAt), or None when there is no build (tests, the API alone)."""
    if not dist:
        return None
    try:
        built = json.loads((Path(dist) / "version.json").read_text(encoding="utf-8"))["builtAt"]
        return datetime.fromisoformat(str(built).replace("Z", "+00:00")).date()
    except (OSError, ValueError, KeyError, TypeError):
        return None


def dated(built: Optional[date]) -> Dict[str, Optional[date]]:
    """Each repository-written page's last change: the recorded day while its digest matches, else the build's day (None without a build)."""
    rec = _recorded()
    out: Dict[str, Optional[date]] = {}
    for path, d in _current().items():
        r = rec.get(path)
        out[path] = date.fromisoformat(r[0]) if isinstance(r, list) and len(r) == 2 and r[1] == d else built
    return out
