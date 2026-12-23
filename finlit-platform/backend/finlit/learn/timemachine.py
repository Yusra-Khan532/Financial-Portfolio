"""Task #813 (FinLit AI plan D6, "a time machine"): "what did the Banks report say a year ago, and what changed".

Every time a Learn section's text changes, the loader writes a new version of it (doc_section) and keeps the old one; task #764 (A5) keeps, per
section, the current version, the newest five, the newest of every calendar quarter and everything of the last 30 days (learn/versions.py), with a
verified archive of anything taken out. This module reads them back:

  GET /api/learn/versions?path=&view=          each section's versions (number, date, words, current), and the dates a reader can go back to
  GET /api/learn/as-of?path=&view=&date=        the document as it read on that day: each section's newest version of that day or before
  GET /api/learn/changes?path=&view=&since=     what changed since that day: per section, the sentences added and taken out, and the word counts

As the member reads the document today (learn/access.py): a section a plan cannot open shows its title and which plan opens it, never its text,
for any date. No migration: the versions are already kept (migration 230, 254). Text is given plain (tags taken out), so a sentence can be
compared; numbers stay as they were written then, with the date of that version.
"""
from __future__ import annotations

import difflib
import html as _html
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Request

from ..auth.routes import fail
from .sanitize import glue

router = APIRouter(prefix="/api/learn", tags=["learn"])
MAX_LINES = 12                  # sentences added or taken out shown per section
_TAG = re.compile(r"<[^>]+>")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9₹(\"'])")


def plain(body_html: str) -> str:
    """Section HTML as plain text: tags out, entities read, spaces folded. Pure: tested."""
    t = _TAG.sub(" ", glue(body_html).replace("</p>", "\n").replace("<br>", "\n").replace("</li>", "\n"))
    lines = (re.sub(r"[ \t]+", " ", x).strip() for x in _html.unescape(t).split("\n"))
    return "\n".join(x for x in lines if x)


def sentences(text: str) -> List[str]:
    out: List[str] = []
    for para in (text or "").split("\n"):
        out += [s.strip() for s in _SENT.split(para) if s.strip()]
    return out


def diff(old: str, new: str) -> Dict[str, Any]:
    """The sentences added and taken out between two texts, in order, and the word counts. Pure: tested."""
    a, b = sentences(old), sentences(new)
    added: List[str] = []
    removed: List[str] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            removed += a[i1:i2]
        if op in ("replace", "insert"):
            added += b[j1:j2]
    return {"changed": bool(added or removed), "added": added[:MAX_LINES], "removed": removed[:MAX_LINES], "addedCount": len(added),
            "removedCount": len(removed), "wordsBefore": len(old.split()), "wordsNow": len(new.split())}


def _day(s: Optional[str]) -> date:
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        raise fail(422, "bad_date", "Give the date as YYYY-MM-DD.")


def _end_of(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=timezone.utc)


async def _doc(request: Request, path: str, view: str) -> Tuple[Dict[str, Any], str, str]:
    """The doc of `path` (as /api/learn/doc finds it), the view, and the reader's plan."""
    from . import access, tree
    from .api import _open
    ctx = await _open(request)
    p = "/" + (path or "").strip().strip("/").split("?")[0].split("#")[0]
    d = tree.by_slug().get(p)
    if not d or d.get("phase") != 1:
        raise fail(404, "not_found", "There is no doc at this address yet.")
    view = "full" if view == "full" and d.get("full_report") else "quick"
    return d, view, access.doc_plan(ctx)


def _opens(plan: str, need: str) -> bool:
    from .access import NEED, RANK
    return RANK.get(plan, 0) >= NEED.get(need, 99)


def _locked(need: str) -> str:
    from .access import NEED, PLAN_NAME
    return f"This section is in the {PLAN_NAME.get(NEED.get(need, 2), 'Gold')} plan."


async def _rows(request: Request, doc_id: str, view: str, upto: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Each section's newest version made on or before `upto` (every section's current version when None)."""
    async with request.app.state.store.pool.acquire() as conn:
        if upto is None:
            rows = await conn.fetch("SELECT section_key, version, section_no, title, access, answer_line, body_html, as_of, word_count FROM doc_section "
                                    "WHERE doc_id = $1 AND view = $2 AND is_current ORDER BY section_no", doc_id, view)
        else:
            rows = await conn.fetch("SELECT DISTINCT ON (section_key) section_key, version, section_no, title, access, answer_line, body_html, as_of, "
                                    "word_count FROM doc_section WHERE doc_id = $1 AND view = $2 AND as_of <= $3 ORDER BY section_key, version DESC",
                                    doc_id, view, upto)
            rows = sorted(rows, key=lambda r: r["section_no"])
    return [dict(r) for r in rows]


def _section(r: Dict[str, Any], plan: str) -> Dict[str, Any]:
    out = {"key": r["section_key"], "title": r["title"], "version": r["version"], "asOf": r["as_of"].isoformat() if r.get("as_of") else None}
    if _opens(plan, r["access"]):
        out.update(answerLine=r["answer_line"], text=plain(r["body_html"]))
    else:
        out.update(locked=_locked(r["access"]))
    return out


@router.get("/versions")
async def versions(request: Request, path: str = "", view: str = "quick"):
    d, view, plan = await _doc(request, path, view)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT section_key, title, version, as_of, word_count, is_current, section_no FROM doc_section WHERE doc_id = $1 "
                                "AND view = $2 ORDER BY section_no, version DESC", d["doc_id"], view)
    secs: Dict[str, Dict[str, Any]] = {}
    days = set()
    for r in rows:
        s = secs.setdefault(r["section_key"], {"key": r["section_key"], "title": r["title"], "versions": []})
        s["versions"].append({"version": r["version"], "asOf": r["as_of"].isoformat(), "words": r["word_count"], "current": r["is_current"]})
        days.add(r["as_of"].date().isoformat())
    from .api import _json
    return _json({"doc": d["doc_id"], "view": view, "sections": list(secs.values()), "dates": sorted(days, reverse=True),
                  "kept": "the current version, the newest five, the newest of every quarter and every version of the last 30 days (task #764)"})


@router.get("/as-of")
async def as_of(request: Request, path: str = "", view: str = "quick", date: str = ""):
    d, view, plan = await _doc(request, path, view)
    day = _day(date)
    then = await _rows(request, d["doc_id"], view, _end_of(day))
    now = await _rows(request, d["doc_id"], view)
    gone = [r["title"] for r in now if r["section_key"] not in {x["section_key"] for x in then}]
    from .api import _json
    return _json({"doc": d["doc_id"], "view": view, "date": day.isoformat(), "sections": [_section(r, plan) for r in then],
                  "notYet": gone, "note": "Each section as it read on that day (its newest version then), with the date of its figures."})


@router.get("/changes")
async def changes(request: Request, path: str = "", view: str = "quick", since: str = ""):
    d, view, plan = await _doc(request, path, view)
    day = _day(since)
    then = {r["section_key"]: r for r in await _rows(request, d["doc_id"], view, _end_of(day))}
    out: List[Dict[str, Any]] = []
    for r in await _rows(request, d["doc_id"], view):
        old = then.get(r["section_key"])
        item: Dict[str, Any] = {"key": r["section_key"], "title": r["title"], "versionNow": r["version"], "versionThen": old["version"] if old else None,
                                "asOfNow": r["as_of"].isoformat(), "asOfThen": old["as_of"].isoformat() if old else None}
        if not _opens(plan, r["access"]):
            item["locked"] = _locked(r["access"])
        elif old is None:
            item.update(new=True, changed=True)
        elif old["version"] == r["version"]:
            item["changed"] = False
        else:
            item.update(diff(plain(old["body_html"]), plain(r["body_html"])))
        out.append(item)
    from .api import _json
    return _json({"doc": d["doc_id"], "view": view, "since": day.isoformat(), "sections": out,
                  "changedCount": sum(1 for x in out if x.get("changed")), "note": "Sentences added and taken out since that day, section by section."})
