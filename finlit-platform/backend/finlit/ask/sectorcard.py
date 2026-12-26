"""The sector card (B3, 26 Dec 2026; the coordinator's train-36 queue, item 4; M9 O2 and Q7 of the owner's 25 Dec member run).

"Explain the aerospace and defence sector in India and the companies in it", "Explain India's defence and aerospace sector: the listed companies,
what drives their orders, and the main risks", "What are the risks and drivers of the cement industry?". FinLit's Learn doc on the industry
holds every part asked, but no card answered: the section card (cards.section_ask) takes one topic of one doc, and the doc is named
"Aerospace & Defense" while members write "defence".

This card takes one doc and two or more of its parts (the sector itself, its companies, its growth drivers, its risks, how it makes money,
policy, demand), and gives the doc's own lines in the answer shape, each with the doc's section and date, the doc linked:
    lead          the overview's answer line (else the first part asked)
    lead points   the company snapshots
    What it means the growth drivers (or how companies make money)
    Context       the risks (then policy, demand)
A part asked that the doc does not hold is said in one reason line, never filled. Describes the industry from FinLit's own report; never advises.
Pure helpers tested in tests/test_sector_card_m9.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from . import answershape as A
from .cards import (FILLER, GENERIC, SOFT, TOPICS, Doc, Library, _LIVE, _stem, cite, content, doc_subject, one_doc, sentences)

# Members write the British spelling; FinLit's doc names may use the American (the doc "Aerospace & Defense")
SPELLING = {"defence": "defense", "defences": "defense"}
OVERVIEW = re.compile(r"^(?:please\s+)?(?:explain|describe|tell me about|give me an overview of|an overview of|overview of|what is)\b", re.I)
SECTORISH = re.compile(r"\b(?:sector|industry|industries|space)\b", re.I)
COS = re.compile(r"\b(?:the )?(?:listed |main |key |largest |biggest |top )?(?:companies|players)(?: in it)?\b", re.I)
ADVICE = re.compile(r"\b(?:should|buy|sell|invest\w*|best|worth|target|forecast\w*|will|good|bad)\b", re.I)
PART_WORDS = {_stem(w) for w in """india indian sector sectors industry industries space list listed main key largest biggest top company companies
player players order orders their its it explain describe overview tell give me what what's is are the and of in on""".split()}
MEANING_FROM = ("drivers", "money")
CONTEXT_FROM = ("risk", "pol", "demand")
HELD_KEY = {"pol": "policy"}            # the topic word's key and the doc's section key, where they differ
POINTS = 4


def _words(text: str) -> Set[str]:
    return {SPELLING.get(w, w) for w in content(text)}


def sector_ask(question: str, lib: Library) -> Optional[Tuple[List[str], Doc]]:
    """(the parts asked, in order, the sector itself first; the doc) for a question naming one doc and two or more of its parts; None otherwise
    (one part: the section card's; advice; another doc named too; a word the doc's lines do not answer). Pure over the library: tested."""
    q = " ".join((question or "").split())
    if not q or len(q) > 220 or _LIVE.search(q) or ADVICE.search(q):
        return None
    found: List[Tuple[int, str]] = []
    rest = q
    if OVERVIEW.search(q) and SECTORISH.search(q):
        found.append((-1, "overview"))
        rest = OVERVIEW.sub(" ", rest)
    m = COS.search(rest)
    if m:
        found.append((m.start(), "cos"))
        rest = COS.sub(" ", rest)
    for key, rx in TOPICS:
        if key in ("cos", "cal", "ind", "gloss", "changed"):
            continue
        m = rx.search(rest)
        if m:
            found.append((m.start(), key))
            rest = rx.sub(" ", rest)
    keys = [k for _, k in sorted(found)]
    if len(keys) < 2:
        return None
    words = _words(rest)
    doc = one_doc(words, lib)
    if doc is None:
        return None
    if any(d.doc_id != doc.doc_id and (d.keys & words) - doc.keys - SOFT - PART_WORDS for d in lib.docs.values()):
        return None                                     # another doc named too ("compare cement and aerospace"): never one of them silently
    left = {w for w in words - doc.keys if w not in FILLER and w not in SOFT and w not in GENERIC and w not in PART_WORDS}
    if left:
        return None
    return keys, doc


async def _section(conn: Any, doc: Doc, key: str, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The section's title, view, answer line and its sub-points, each with its cite; None when the doc does not hold it for this plan."""
    secs = await conn.fetch(
        "SELECT view, section_key, title, access, as_of, answer_line FROM doc_section WHERE doc_id = $1 AND section_key = $2 AND is_current "
        "AND NOT coalesce(held, false) AND access = ANY($3::text[]) ORDER BY (view = 'full') DESC LIMIT 1", doc.doc_id, key, list(levels))
    if not secs:
        return None
    s = secs[0]
    pieces = await conn.fetch(
        "SELECT heading, text, table_rows, as_of FROM ai_piece WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND access = ANY($4::text[]) "
        "ORDER BY piece_no", doc.doc_id, s["view"], key, list(levels))
    if not pieces:
        return None
    lead = (s["answer_line"] or "").strip() or sentences(pieces[0]["text"], 1)
    subs = [p for p in pieces if p["heading"] and p["heading"] != s["title"] and "(part " not in p["heading"] and (p["text"] or "").strip()]
    points = [f"{p['heading']}: {sentences(p['text'], 1)} [{cite(doc, s['title'], p['heading'], p['as_of'])}]" for p in subs]
    return {"title": s["title"], "view": s["view"], "access": s["access"], "lead": f"{lead} [{cite(doc, s['title'], '', s['as_of'])}]" if lead else "",
            "points": points}


def _fu(doc: Doc, asked: Sequence[str]) -> List[str]:
    ask = {"risk": f"What are the main risks for {doc.name}?", "drivers": f"What drives growth in {doc.name}?",
           "cos": f"Which companies lead {doc.name}?", "money": f"How do {doc.name} companies make money?"}
    return [q for k, q in ask.items() if k not in asked][:2]


async def sector_card(conn: Any, keys: Sequence[str], doc: Doc, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The card for the parts asked of one doc, or None (none of them held)."""
    got = {k: await _section(conn, doc, HELD_KEY.get(k, k), levels) for k in keys}
    if not any(got.values()):
        return None
    first = got.get("overview") or next(v for k in keys for v in [got.get(k)] if v)
    lead = first["lead"]
    if not lead:
        return None
    lead_points = (got.get("cos") or {}).get("points", [])[:POINTS] if "cos" in keys else []
    missing: Dict[str, str] = {}
    meaning_key = next((k for k in MEANING_FROM if k in keys), None)
    meaning = (got.get(meaning_key) or {}).get("points", [])[:A.MOST["meaning"]] if meaning_key else []
    if meaning_key and not meaning:
        missing["meaning"] = f"No {('growth drivers' if meaning_key == 'drivers' else 'note on how its companies make money')} are held in FinLit's report on {doc.name}."
    context: List[str] = []
    for k in CONTEXT_FROM:
        if k in keys:
            context += (got.get(k) or {}).get("points", [])
    context = context[:A.MOST["context"]]
    if any(k in keys for k in CONTEXT_FROM) and not context:
        missing["context"] = f"No risks or policy notes are held in FinLit's report on {doc.name}."
    if "cos" in keys and not lead_points:
        lead_points = [f"No company snapshots are held in FinLit's report on {doc.name}."]
    parts = A.Parts(lead=lead, lead_points=lead_points, meaning=meaning, context=context, followups=_fu(doc, keys), missing=missing)
    view = first["view"]
    card = {"kind": "sector", "text": A.render(parts), "pages": [{"to": f"{doc.slug}{'?view=full' if view == 'full' else ''}", "label": f"Learn: {doc.name}"[:60]}],
            "sources": ["search_documents"], "shared": True, "access": first["access"], "subject": doc_subject(doc)}
    if A.enabled():
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
