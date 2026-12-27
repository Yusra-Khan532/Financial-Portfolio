"""The sector card (B3, 26 Dec 2026; the coordinator's train-36 queue, item 4; M9 O2 and Q7 of the owner's 25 Dec member run).

"Explain the aerospace and defence sector in India and the companies in it", "Explain India's defence and aerospace sector: the listed companies,
what drives their orders, and the main risks", "What are the risks and drivers of the cement industry?". FinLit's Learn doc on the industry
holds every part asked, but no card answered: the section card (cards.section_ask) takes one topic of one doc, and the doc is named
"Aerospace & Defense" while members write "defence".

This card takes one doc and two or more of its parts (the sector itself, its companies, its growth drivers, its risks, how it makes money,
policy, demand), and gives the doc's own lines in the answer shape, each with the doc's section and date, the doc linked:
    lead          the overview's answer line (else the first part asked)
    lead points   the company snapshots ("4 of the 9 company snapshots in FinLit's report", the companies section linked, when there are more)
    What it means the growth drivers and how companies make money
    Context       the risks, policy and demand
Each point starts with its part ("Growth driver (…): …", "Risk (…): …") so the member sees which is which, and each part asked gets at least one
point before any part gets a second (the coordinator's review of #2692, 26 Dec 2026); a part left out for space is named with its section linked.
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
LABEL = {"drivers": "Growth driver", "money": "How its companies make money", "risk": "Risk", "pol": "Policy", "demand": "Demand"}
NOT_HELD = {"drivers": "growth drivers", "money": "notes on how its companies make money", "risk": "risks", "pol": "policy notes", "demand": "demand notes"}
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


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9& ]+", " ", (text or "").lower()).split())


def _label(sentence: str, doc_name: str, section: str, heading: str) -> bool:
    """A sentence that is only a label: the point's own heading, the section's title, or the chunker's context line "<report>, <section>:
    <heading>." (task #844 puts it first in each risk or driver piece). Pure: tested."""
    n = _norm(sentence)
    if not n:
        return True
    forms = {_norm(heading), _norm(section), _norm(f"{doc_name}, {section}"), _norm(f"{doc_name}, {section}: {heading}"), _norm(f"{section}: {heading}")}
    return n in forms - {""}


def real_sentence(text: str, doc_name: str, section: str, heading: str) -> str:
    """The first sentence of a piece that says something: a label sentence (above) is skipped, up to three; "" when none is left (the coordinator,
    27 Dec 2026: "Risk (Execution and delivery): Aerospace & Defense, Risks and who is most exposed: Execution and delivery." never goes out).
    Pure: tested over every deep report in the repository."""
    rest = " ".join((text or "").split())
    for _ in range(4):
        first = sentences(rest, 1)
        if not first:
            return ""
        if not _label(first, doc_name, section, heading):
            return first
        cut = rest.find(first)
        rest = (rest[cut + len(first):] if cut >= 0 else rest[len(first):]).strip()
    return ""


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
    title = s["title"]
    lead = (s["answer_line"] or "").strip()
    if not lead or _label(lead, doc.name, title, ""):
        lead = real_sentence(pieces[0]["text"], doc.name, title, pieces[0]["heading"] or "")
    subs = [p for p in pieces if p["heading"] and p["heading"] != title and "(part " not in p["heading"] and (p["text"] or "").strip()]
    items = [(p["heading"], f"{t} [{cite(doc, title, p['heading'], p['as_of'])}]") for p in subs
             for t in [real_sentence(p["text"], doc.name, title, p["heading"])] if t and _norm(t) != _norm(lead)]   # never the lead again
    if not lead and not items:
        return None                                     # nothing real to quote: the card names the part as not held
    return {"title": s["title"], "view": s["view"], "access": s["access"], "key": key,
            "lead": f"{lead} [{cite(doc, s['title'], '', s['as_of'])}]" if lead else "",
            "points": [f"{h}: {t}" for h, t in items], "items": items}


def _fu(doc: Doc, asked: Sequence[str]) -> List[str]:
    ask = {"risk": f"What are the main risks for {doc.name}?", "drivers": f"What drives growth in {doc.name}?",
           "cos": f"Which companies lead {doc.name}?", "money": f"How do {doc.name} companies make money?",
           "pol": f"Which policies shape {doc.name}?", "demand": f"What drives demand in {doc.name}?"}     # always two left to offer
    return [q for k, q in ask.items() if k not in asked][:2]


def strictest(sections: Any) -> str:
    """The access of a card quoting several sections: the strictest of them all (learn/access.NEED), so a card kept in the shared cache for one
    tier never holds a section another tier does not open ("shared caches never mix people or plans"). Pure: tested."""
    from ..learn.access import NEED
    held = [str(s["access"]) for s in sections if s and s.get("access")]
    return max(held, key=lambda a: NEED.get(a, max(NEED.values()) + 1)) if held else "paid"


def plain(parts: A.Parts) -> str:
    """The card with ASK_EXPLAIN off: the doc's own lines in the plain card form the section card uses (the lead, then one point a line, a part
    not held said in its reason line), no numbered parts, so the answer shape stays an ASK_EXPLAIN-on form (tests/test_answer_shape.py). Pure:
    tested."""
    lines = [parts.lead.strip()]
    for x in list(parts.lead_points) + list(parts.meaning) + list(parts.context):
        if x and x.strip():
            lines.append(f"- {x.strip()}")
    for key in ("meaning", "context"):
        reason = (parts.missing.get(key) or "").strip()
        if reason:
            lines.append(f"- {reason}")
    return "\n".join(lines)


def _link(doc: Doc, sec: Dict[str, Any], label: str) -> Dict[str, str]:
    return {"to": f"{doc.slug}{'?view=full' if sec['view'] == 'full' else ''}#{sec['key']}", "label": f"Learn: {doc.name}, {label}"[:60]}


def _part(doc: Doc, keys: Sequence[str], got: Dict[str, Optional[Dict[str, Any]]], most: int) -> Tuple[List[str], List[str], List[Dict[str, str]], str]:
    """(the points, the lead points naming a part asked but not held or left out, their links, the reason line when none is held) for one
    part of the answer. Each part asked gets one point before any gets a second, each point labelled with its part. Pure: tested."""
    asked = [k for k in keys if k]
    held = [k for k in asked if (got.get(k) or {}).get("items")]
    if not held:
        return [], [], [], (f"No {' or '.join(NOT_HELD[k] for k in asked)} are held in FinLit's report on {doc.name}." if asked else "")
    queues = {k: [f"{LABEL[k]} ({h}): {t}" for h, t in got[k]["items"]] for k in held}
    points: List[str] = []
    used = {k: 0 for k in held}
    while len(points) < most and any(used[k] < len(queues[k]) for k in held):
        for k in held:
            if len(points) < most and used[k] < len(queues[k]):
                points.append(queues[k][used[k]])
                used[k] += 1
    notes = [f"No {NOT_HELD[k]} are held in FinLit's report on {doc.name}." for k in asked if k not in held]
    links = []
    for k in held:
        if not used[k]:
            sec = got[k]
            notes.append(f"{LABEL[k]}: left out here for space; FinLit's report on {doc.name} has it in its section \"{sec['title']}\" (linked).")
            links.append(_link(doc, sec, sec["title"]))
    return points, notes, links, ""


async def sector_card(conn: Any, keys: Sequence[str], doc: Doc, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The card for the parts asked of one doc, or None (none of them held)."""
    got = {k: await _section(conn, doc, HELD_KEY.get(k, k), levels) for k in keys}
    if not any(got.values()):
        return None
    first = got.get("overview") or next(v for k in keys for v in [got.get(k)] if v)
    lead = first["lead"]
    if not lead:
        return None
    links: List[Dict[str, str]] = []
    lead_points: List[str] = []
    if "cos" in keys:
        cos = got.get("cos")
        every = (cos or {}).get("points", [])
        lead_points = every[:POINTS] or [f"No company snapshots are held in FinLit's report on {doc.name}."]
        if len(every) > POINTS:
            lead_points.append(f"{POINTS} of the {len(every)} company snapshots in FinLit's report on {doc.name}; all {len(every)} are in its section "
                               f"\"{cos['title']}\" (linked).")
            links.append(_link(doc, cos, "companies"))
    missing: Dict[str, str] = {}
    meaning, m_notes, m_links, m_reason = _part(doc, [k for k in MEANING_FROM if k in keys], got, A.MOST["meaning"])
    context, c_notes, c_links, c_reason = _part(doc, [k for k in CONTEXT_FROM if k in keys], got, A.MOST["context"])
    if m_reason:
        missing["meaning"] = m_reason
    if c_reason:
        missing["context"] = c_reason
    lead_points += m_notes + c_notes
    links += m_links + c_links
    parts = A.Parts(lead=lead, lead_points=lead_points, meaning=meaning, context=context, followups=_fu(doc, keys), missing=missing)
    view = first["view"]
    shaped = A.enabled()
    card = {"kind": "sector", "text": A.render(parts) if shaped else plain(parts),
            "pages": [{"to": f"{doc.slug}{'?view=full' if view == 'full' else ''}", "label": f"Learn: {doc.name}"[:60]}] + links,
            "sources": ["search_documents"], "shared": True, "access": strictest(got.values()), "subject": doc_subject(doc)}
    if shaped:
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
