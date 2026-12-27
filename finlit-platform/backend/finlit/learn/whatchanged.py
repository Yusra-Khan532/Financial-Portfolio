"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step d): "What changed since the last version" on a deep report, for every reader.

Built by code from what FinLit already keeps, no model:
  - the section versions (doc_section: every rewrite is a new version, the old ones kept; learn/versions.py keeps the newest few of each): the
    sections rewritten or added in the report's latest revision (the newest day any section changed), each with the day it changed and the day
    of the version before it, and the figures that appear in the new text and not the old, and the other way round;
  - the night's check of the written figures (doc_facts.moved, learn/nightfacts.py): what in the data has moved since the text was written, so a
    reader knows which written figures a coming rewrite will change.
A section the reader's plan does not open is named, but its figures are not listed (they are paid text). Live figures (prices, P/E, shares) follow
the night by themselves (learn/figures.py) and are not "changes": the stored text keeps the written value inside each mark, so only a rewrite moves
them here. Describes, never advises.
"""
from __future__ import annotations

import html as _html
import logging
import re
from typing import Any, Dict, List, Optional

from .. import jsonx

log = logging.getLogger(__name__)

MAX_FIGS = 6                 # figures listed per side of one section
TAG = re.compile(r"<[^>]+>")
# a figure as the reports write it: a rupee amount with its unit, a percentage, a multiple, a count of points
FIG = re.compile(r"(?:₹\s?[\d,]+(?:\.\d+)?(?:\s?(?:lakh crore|lakh Cr|lakh|crore|Cr|bn|billion|mn|million))?|"
                 r"[+−-]?\d[\d,]*(?:\.\d+)?\s?(?:%|×|x\b| points?\b| bps\b))")

CURRENT_SQL = """
SELECT c.section_key, c.title, c.version, c.access, c.as_of, c.body_html, c.answer_line,
       p.version AS prev_version, p.as_of AS prev_as_of, p.body_html AS prev_body, p.answer_line AS prev_line
FROM doc_section c
LEFT JOIN LATERAL (SELECT version, as_of, body_html, answer_line FROM doc_section
                   WHERE doc_id = c.doc_id AND view = c.view AND section_key = c.section_key AND version < c.version
                   ORDER BY version DESC LIMIT 1) p ON true
WHERE c.doc_id = $1 AND c.view = $2 AND c.is_current AND NOT c.held AND NOT c.writing
ORDER BY c.section_no
"""


def figures_in(html_text: Optional[str]) -> List[str]:
    """The figures of a text, in order, each once, written the way the text writes them."""
    text = _html.unescape(TAG.sub(" ", html_text or ""))
    out: List[str] = []
    for m in FIG.finditer(text):
        f = re.sub(r"\s+(?=[%×])", "", re.sub(r"\s+", " ", m.group(0)).strip())      # a live mark's tag leaves a space before × or %
        f = "−" + f[1:] if f.startswith("-") else f
        if f not in out:
            out.append(f)
    return out


def _day(ts: Any) -> Optional[str]:
    return ts.date().isoformat() if hasattr(ts, "date") else (str(ts)[:10] if ts else None)


def build(rows: List[Dict[str, Any]], opens: Dict[str, bool], moved: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The panel from the current section rows (CURRENT_SQL), which sections the reader opens (key -> bool) and the night's moved check
    ({moved: [...], moved_at}). None when the report has had no revision since it was first published and nothing has moved."""
    changed = [r for r in rows if r.get("prev_version") is not None]
    first = min((_day(r["as_of"]) for r in rows if r.get("as_of")), default=None)
    added = [r for r in rows if r.get("prev_version") is None and first and _day(r["as_of"]) and _day(r["as_of"]) > first]
    days = [_day(r["as_of"]) for r in changed + added if r.get("as_of")]
    latest = max(days) if days else None
    out_secs: List[Dict[str, Any]] = []
    for r in rows:
        if r not in changed and r not in added:
            continue
        if _day(r["as_of"]) != latest:
            continue
        item: Dict[str, Any] = {"key": r["section_key"], "title": r["title"], "on": _day(r["as_of"]), "kind": "added" if r in added else "rewritten",
                                "before": _day(r.get("prev_as_of"))}
        if opens.get(r["section_key"]):
            new = figures_in((r.get("answer_line") or "") + " " + (r.get("body_html") or ""))
            old = figures_in((r.get("prev_line") or "") + " " + (r.get("prev_body") or ""))
            item["figures_new"] = [f for f in new if f not in old][:MAX_FIGS]
            item["figures_gone"] = [f for f in old if f not in new][:MAX_FIGS]
            item["more_new"] = max(0, len([f for f in new if f not in old]) - MAX_FIGS)
            item["more_gone"] = max(0, len([f for f in old if f not in new]) - MAX_FIGS)
        elif r["section_key"] in opens:
            item["locked"] = True
        # a section this view does not carry (the Quick view leaves the company snapshots, glossary and method to the Full report, step e): its
        # name and day only, neither its figures nor a lock
        out_secs.append(item)
    earlier = len({r["section_key"] for r in changed + added if _day(r["as_of"]) != latest})
    mv = moved or {}
    from .nightfacts import tidy                 # here: lines stored before the count's noun agreed read as moved() writes them now (#862)
    lines = [tidy(str(x)) for x in (mv.get("moved") or []) if x]
    if not out_secs and not lines:
        return None
    return {"latest": latest, "sections": out_secs, "earlier": earlier, "first_published": first,
            "data_moved": lines, "data_moved_on": _day(mv.get("moved_at")) if lines else None}


async def for_doc(conn, doc_id: str, view: str, sections: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The panel for one doc and view; `sections` are the payload's (access.payload), so a locked one is known. Never raises."""
    try:
        rows = [dict(r) for r in await conn.fetch(CURRENT_SQL, doc_id, view)]
        mrow = await conn.fetchrow("SELECT moved, moved_at FROM doc_facts WHERE doc_id = $1", doc_id)
    except Exception:
        log.exception("what changed: %s not read", doc_id)
        return None
    moved = None
    if mrow and mrow["moved_at"] is not None:
        m = mrow["moved"]
        moved = {"moved": jsonx.loads(m) if isinstance(m, (str, bytes)) else (m or []), "moved_at": mrow["moved_at"]}
    opens = {s["key"]: not s.get("locked") for s in sections}
    return build(rows, opens, moved)
