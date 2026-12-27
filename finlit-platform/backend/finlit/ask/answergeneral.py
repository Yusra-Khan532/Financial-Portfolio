"""The general answer document (the coordinator, 27 Dec 2026): a question that names no company and that no other builder takes, answered from
what FinLit's own pages hold, as an answer document in answerdoc's schema, with no writer.

The composer (ask/explain.compose) picks what is said: its "pieces" (B7), each {role, kind, text, source, link, date, doc, rows?}. This module
decides only how it looks, and adds no words of its own beyond headings:

    line one     the lead piece's first sentence that answers (an FAQ's own answer, a definition's first sentence), at most 45 words
    definition   a definition or formula piece that is not the lead, with its formula
    the one thing to look at   a table piece (its rows), when the pieces hold one
    how to read it   each other piece under its own page's heading: short sentences as points, a longer passage as one block
    sources      each piece's page, once, by block
    follow-ups   the composer's, else FinLit's own related questions

No filler: one held sentence gives that sentence and its page, nothing more. A figure in a piece's words becomes a text cell of that page (the
document names every figure by its cell), dated as the page is. Pure: tests/test_answer_general.py."""
from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

LINE_ONE = 45                                    # words, as every document's line one
LINE_ONE_WHOLE = 60                              # a first sentence with no clean cut stands whole up to this (the coordinator, 27 Dec 2026)
SHORT = 6                                        # "Very." "Usually, yes." "No.": a first sentence this short is read with the next
HOW_MOST = 110                                   # words in one "how to read it" block (answerdoc's limit)
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹0-9\"'(])")
_FIG = re.compile(r"[" + D.RUPEE + r"]?\d[\d,.]*\s?(?:%|crore|lakh|bn|billion|million|trillion)?(?![\w])")
_HOST = re.compile(r"^(?:https?://)?(?:www\.)?finlitventures\.com", re.I)


_BOLD_ASK = re.compile(r"^\*\*([^*]{1,300}?)\*\*\s*")


def _plain(piece: Dict[str, Any]) -> str:
    """A piece's words without the page's own question in front of them ("**How does X work?** X is …": the question is the heading)."""
    text = " ".join(str(piece.get("text") or "").split())
    m = _BOLD_ASK.match(text)
    if m and m.group(1).strip().endswith("?"):
        text = text[m.end():]
    ask = _heading(piece.get("source") or "")
    if ask.endswith("?") and text.startswith(ask):
        text = text[len(ask):].lstrip()
    return text.replace("**", "")


_CITE_LINE = re.compile(r"^Sources?:|^[A-Z][^.;:]{0,80}(?:, [^.;:,]{1,80}){1,4}, (?:19|20)\d{2}\.?$")
_VERB = re.compile(r"\b(?:is|are|was|were|has|have|had|meets|meet|comes|come|lists|grew|fell|rose|made|says|said|holds|gives|takes|pays)\b")


def _sentences(text: str) -> List[str]:
    """The sentences that say something: a page's citation line ("Sources: …", "US Federal Reserve, FOMC, 2027.") is its source, already
    listed, and no sentence of the answer."""
    out = [s.strip() for s in _SENT.split(" ".join(str(text or "").split())) if s.strip()]
    return [s for s in out if not (_CITE_LINE.search(s) and (s.startswith("Source") or not _VERB.search(s)))]


_ORIGIN = re.compile(r"^\s*FinLit (?:Learn|Glossary|data|pages?)\s*:\s*", re.I)


def _levels(source: str) -> str:
    """A source's path with its levels split by ">": B7's pieces carry " \u203a " (and an escaped one " &gt; " reads the same); the origin
    ("FinLit Learn: ") is taken off by name, never at the first colon, since a page title can hold one ("Investing outside India: the routes")."""
    text = html.unescape(str(source or "")).replace("\u203a", ">")
    return _ORIGIN.sub("", text, count=1) if _ORIGIN.match(text) else text.split(":", 1)[-1]


def _heading(source: str) -> str:
    """"FinLit Learn: Bond arithmetic > Questions people ask > What is YTM?" -> "What is YTM?"; the Glossary's term; "" for none. A source
    carried HTML-escaped (" &gt; ") reads the same."""
    tail = _levels(source)
    return tail.split(">")[-1].strip()


_STOP = set("what which when where does about with from that this have will there their much many most more than into over under year years "
            "today latest now last next india indian finlit learn the and for are how why who is it its of to in on a an do did can could would "
            "should my me i you your our".split())
_DIRECTION = [{"rise", "rises", "rising", "rose", "up", "increase", "increases", "gain", "gains", "higher", "hike", "hikes", "strong", "stronger",
               "buy", "buying", "above", "more", "inflow", "inflows"},
              {"fall", "falls", "falling", "fell", "down", "decrease", "decreases", "lose", "loses", "lower", "cut", "cuts", "weak", "weaker",
               "sell", "selling", "below", "less", "outflow", "outflows"}]


def _stems(text: str) -> set:
    return {w.lower()[:5] for w in re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", text or "") if w.lower() not in _STOP}


def _ways(text: str) -> Tuple[bool, bool]:
    words = set(re.findall(r"[a-z]+", str(text or "").lower()))
    return bool(words & _DIRECTION[0]), bool(words & _DIRECTION[1])


def asks_same(asked: str, held: str) -> bool:
    """Whether the page's own question is the question asked (the coordinator, 27 Dec 2026: line one answers the question ASKED): the same
    subject (three in four of the larger's content words shared), the same condition (the same figures named) and the same direction."""
    x, y = _stems(asked), _stems(held)
    if not x or not y or len(x & y) < 0.75 * max(len(x), len(y)):
        return False
    if set(re.findall(r"\d[\d.,]*", asked)) != set(re.findall(r"\d[\d.,]*", held)):
        return False
    return _ways(asked) == _ways(held)


def _asked_pair(question: str, piece: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An FAQ piece made of question-and-answer pairs ("qa", B7: words never changed): the piece as only the pair whose question is the one
    asked, its other pairs being answers to other questions; None when no pair is. A piece without pairs stands as it is."""
    pairs = [x for x in piece.get("qa") or [] if isinstance(x, dict) and str(x.get("q") or "").strip() and str(x.get("a") or "").strip()]
    if not pairs:
        return piece
    hit = next((x for x in pairs if _straight(question, str(x["q"]), str(x["a"]))), None)
    return None if hit is None else {**piece, "text": str(hit["a"]).strip(), "qa": None, "asked": str(hit["q"]).strip()}


def _answers(question: str, lead: Dict[str, Any]) -> bool:
    """A lead that answers the question asked: an FAQ whose own question is the one asked, or a definition of a term the question names."""
    heading = str(lead.get("asked") or "") or _heading(lead.get("source") or "")
    if lead.get("kind") in ("faq", "formula", "fact") or (lead.get("kind") == "definition" and heading.endswith("?")):
        return heading.endswith("?") and _straight(question, heading, _plain(lead))   # a formula or fact under the asked question's heading too
    if lead.get("kind") == "definition":
        term = re.sub(r"\s*\([^)]*\)", "", heading).strip().lower()
        return bool(term) and term not in ("the terms used here",) and term in question.lower()
    return False


def _path(link: str) -> str:
    p = _HOST.sub("", str(link or "").strip())
    return p if p.startswith("/") else ("/" + p if p else "")


class _Made:
    """The document being made: its sources (one per page) and the text cells of the figures its words carry."""

    def __init__(self) -> None:
        self.sources: List[Dict[str, str]] = []
        self.cells: Dict[str, Dict[str, Any]] = {}
        self.told: List[set] = []

    def fresh(self, sentences: Sequence[str]) -> List[str]:
        """The sentences that say something not said already (one point per fact: a sentence whose content words are, four in five, those of
        one already told stands once), each then counted as told."""
        out = []
        for x in sentences:
            w = _stems(x)
            if w and any(len(w & t) >= 0.8 * min(len(w), len(t)) for t in self.told):
                continue
            self.told.append(w)
            out.append(x)
        return out

    def source(self, piece: Dict[str, Any]) -> Optional[str]:
        name, link = str(piece.get("source") or "").strip(), _path(piece.get("link") or "")
        if not name or not link or link.rstrip("/") in ("/glossary", "/learn", "/stocks", ""):
            return None
        for s in self.sources:
            if s["link"] == link:
                return s["id"]
        sid = f"s{len(self.sources) + 1}"
        self.sources.append({"id": sid, "name": name, "link": link})
        return sid

    def count(self, n: int, sid: str, date: str) -> str:
        cid = f"held.{len(self.cells) + 1}"
        self.cells[cid] = {"value": n, "unit": "count", "period": f"as of {date}" if date else "as published", "basis": None, "source": sid,
                           "display": D.show(n, "count")}
        return "{" + cid + "}"

    def named(self, text: str, sid: str, date: str) -> str:
        """The words with each figure named by a text cell of its page, so that no figure stands typed."""
        def cell(m: "re.Match[str]") -> str:
            shown = m.group(0).strip()
            if not re.search(r"\d", shown) or D._PERIOD.fullmatch(shown):
                return m.group(0)
            cid = f"held.{len(self.cells) + 1}"
            self.cells[cid] = {"value": shown, "unit": "text", "period": f"as of {date}" if date else "as published", "basis": None,
                               "source": sid, "display": D.show(shown, "text")}
            return m.group(0).replace(shown, "{" + cid + "}")
        out = []
        for part in re.split(r"(\{[a-z][a-z0-9_.]*\})", text):        # never inside a mark already made
            out.append(part if D.REF.fullmatch(part or "") else _FIG.sub(cell, D._PERIOD.sub(lambda m: m.group(0).replace(" ", "\u00a0"), part)))
        return "".join(out).replace("\u00a0", " ")


_CONDITION = re.compile(r"^(?:but|except|unless|if|only|provided|subject to|up to|as long as|though|although|while|until|when|where|so long)\b", re.I)


def _cut(sentence: str) -> Tuple[str, str]:
    """(line one, the rest) for a first sentence over LINE_ONE words (the coordinator, 27 Dec 2026): its leading whole clauses, cut at a
    semicolon, within LINE_ONE words; never a cut that leaves a claim without its condition (the rest opening "but", "if", "except", "up to"
    and the like), and never inside a clause. No clean cut: the whole sentence up to LINE_ONE_WHOLE words, else nothing."""
    parts = sentence.split("; ")
    for k in range(len(parts) - 1, 0, -1):
        head, tail = "; ".join(parts[:k]), "; ".join(parts[k:])
        if len(head.split()) <= LINE_ONE and not _CONDITION.match(tail):
            return head.rstrip(",:") + ".", tail[:1].upper() + tail[1:]
    return (sentence, "") if len(sentence.split()) <= LINE_ONE_WHOLE else ("", "")


def _line_one(lead: Dict[str, Any]) -> Tuple[str, List[str]]:
    """(line one, the lead's other sentences): its first sentence, joined by the next while within LINE_ONE words (a definition, or a first
    sentence of a word or two: "Very.", "Usually, yes."); a longer first sentence is cut at a clause (_cut), its rest read next."""
    ss = _sentences(_plain(lead))
    if not ss:
        return "", ss
    if len(ss[0].split()) > LINE_ONE:
        line, more = _cut(ss[0])
        return line, ([more] if more else []) + ss[1:] if line else ss
    line, rest = ss[0], ss[1:]
    while rest and len((line + " " + rest[0]).split()) <= LINE_ONE and (lead.get("kind") == "definition" or len(line.split()) < SHORT):
        line, rest = line + " " + rest[0], rest[1:]
    return line, rest


TABLE_ROWS = 6                                   # the coordinator: at most six rows as first drawn


def _about(question: str, piece: Dict[str, Any]) -> bool:
    """A table about what is asked: its title or its header and first column share a content word with the question (a table from a
    neighbouring section can answer something else)."""
    rows = piece.get("rows") or []
    said = " ".join([str(piece.get("text") or ""), _heading(piece.get("source") or ""), *map(str, rows[0] if rows else []),
                     *(str(r[0]) for r in rows[1:] if r)])
    return bool(_stems(question) & _stems(said))


_GENERAL = {w[:5] for w in "growth grow grew sector sectors market markets economy economic economies rate rates price prices india indian world "
            "global change changed changes higher lower gain gains most least affect affects effect index data figure figures latest new".split()}
_NAMED = re.compile(r"\b[A-Z]{2,}\b|(?<=[a-z,;:] )[A-Z][a-z]+")


def _page(piece: Dict[str, Any]) -> str:
    """"FinLit Learn: Central bank meetings and the neutral rate > Meeting calendar" -> "Central bank meetings and the neutral rate"."""
    return _levels(piece.get("source") or "").split(">")[0].strip()


def _whose(piece: Dict[str, Any]) -> str:
    """A table's title that says whose it is (the coordinator, 27 Dec 2026): its own when it or its header names someone (an acronym or a
    name inside the words), else with its page's name in front."""
    title = _heading(piece.get("source") or "") or str(piece.get("text") or "").strip()
    if _NAMED.search(title) or any(_NAMED.search(str(h)) for h in ((piece.get("rows") or [[]])[0] or [])):
        return title
    page = _page(piece)
    return f"{page}: {title[:1].lower() + title[1:]}" if page and page != title else title


def _names_subject(question: str, piece: Dict[str, Any]) -> bool:
    """A table whose title, page or header names the question's subject: at least half the question's own words, the general ones (growth,
    sector, market ...) left aside, since any page shares them ("Other Bank: policy and regulation" does not name the People's Bank of China)."""
    head = " ".join(str(h) for h in ((piece.get("rows") or [[]])[0] or []))
    said = " ".join([_heading(piece.get("source") or ""), _page(piece), str(piece.get("text") or ""), head])
    asked = _stems(question) - _GENERAL
    return bool(asked) and len(asked & _stems(said)) >= max(1, len(asked) / 2)


def _table(piece: Dict[str, Any], made: _Made, sid: str) -> Optional[Dict[str, Any]]:
    rows = [r for r in piece.get("rows") or [] if isinstance(r, (list, tuple)) and r]
    if not str(piece.get("date") or "").strip() or len(rows) < 3 or len({len(r) for r in rows}) != 1 or not 2 <= len(rows[0]) <= 5:
        return None                                              # a table carries its date, or is not shown
    head, body = rows[0], rows[1:1 + TABLE_ROWS]
    keys = ["name"] + [chr(ord("a") + i) for i in range(len(head) - 1)]
    date = str(piece.get("date") or "")
    return {"kind": "table", "title": made.named(_whose(piece), sid, date),
            "columns": [{"key": k, "label": str(h).strip(), "type": "text", "priority": i + 1} for i, (k, h) in enumerate(zip(keys, head))],
            "rows": [{"good": "none", "cells": {k: {"text": made.named(str(v), sid, date)} for k, v in zip(keys, r)}} for r in body],
            "sources": [sid], **({"note": made.count(len(rows) - 1 - TABLE_ROWS, sid, date) + (" more row on the page" if len(rows) - 1 - TABLE_ROWS == 1 else
                                                                                       " more rows on the page")} if len(rows) - 1 > TABLE_ROWS else {})}


def _read(piece: Dict[str, Any], sentences: Sequence[str], made: _Made, sid: str, title: str = "") -> Optional[Dict[str, Any]]:
    """A piece as "how to read it": its sentences as points when each is short and there are two to five, else one passage."""
    date = str(piece.get("date") or "")
    title = made.named(title or _heading(piece.get("source") or "") or "How to read it", sid, date)
    ss = [s for s in sentences if s]
    if not ss:
        return None
    if 2 <= len(ss) <= 5 and all(len(s) <= D.CLAIM for s in ss) and all(len(re.findall(r"[A-Za-z]{2,}", s)) >= 3 for s in ss):
        return {"kind": "points", "title": title, "items": [{"claim": made.named(s, sid, date), "source": sid} for s in ss]}
    text = " ".join(ss)
    if len(text.split()) > HOW_MOST:
        keep: List[str] = []
        for s in ss:                                             # whole sentences only, never a cut-off one
            if len(" ".join(keep + [s]).split()) > HOW_MOST:
                break
            keep.append(s)
        text = " ".join(keep)
    return {"kind": "howtoread", "title": title, "text": made.named(text, sid, date), "source": sid} if text else None


def _dated(piece: Dict[str, Any]) -> Dict[str, Any]:
    """The piece with its date as the pages print it ("21 Dec 2026"); a raw "2026-12-21" is refused by the check."""
    d = str(piece.get("date") or "").strip()
    try:
        return {**piece, "date": datetime.strptime(d, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")}
    except ValueError:
        return piece


def general(question: str, pieces: Sequence[Dict[str, Any]], followups: Sequence[str] = ()) -> Optional[Dict[str, Any]]:
    """The answer document, or None: no lead piece, a lead with no sentence that answers within 45 words, a page with no link of its own, or a
    document the check refuses. The caller then keeps the composed text answer."""
    pieces = [_dated(p) for p in pieces or [] if isinstance(p, dict) and str(p.get("text") or "").strip()]
    lead = next((p for p in pieces if p.get("role") == "lead"), None)
    first = lead
    if lead is not None and lead.get("kind") == "faq":
        asked = _asked_pair(question, lead)
        pieces = [asked if p is lead else p for p in pieces] if asked else pieces
        lead = asked
    if lead is None or not _answers(question, lead):
        return closest(question, pieces) or neighbour(question, first)
    made = _Made()
    sid = made.source(lead)
    line, rest = _line_one(lead)
    if not sid or not line:
        return None
    made.fresh([line])
    rest = made.fresh(rest)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": made.named(line, sid, str(lead.get("date") or "")), "sources": [sid]}]
    others = [p for p in pieces if p is not lead]
    look = next((p for p in others if p.get("kind") == "table" and _about(question, p) and made.source(p)), None)
    others = [p for p in others if p.get("kind") != "table" or p is look]       # a table not about the question is left out, not read as words
    defs = [p for p in others if p.get("kind") in ("definition", "formula") and p is not look]
    if rest:                                                     # the lead's own further sentences: read first, under its heading
        b = _read(lead, rest, made, sid, "What it means")
        blocks += [b] if b else []
    for p in defs[:1]:
        s = made.source(p)
        if not s:
            continue
        date = str(p.get("date") or "")
        ss = made.fresh(_sentences(_plain(p)))
        if not ss:
            continue
        ff = [x for x in ss if re.search(r"\bdivided by\b|=|÷|×", x)] if p.get("kind") == "formula" else []
        tt = [x for x in ss if x not in ff]
        text, formula = (" ".join(tt), " ".join(ff)) if tt else (ff[0], " ".join(ff[1:])) if ff else (" ".join(ss), "")
        block = {"kind": "definition", "term": made.named(_heading(p.get("source") or ""), s, date), "text": made.named(text, s, date), "source": s}
        if formula:
            block["formula"] = made.named(formula, s, date)
        if D.words_in(block["text"], made.cells) + D.words_in(block.get("formula", ""), made.cells) <= 120:
            blocks.append(block)
    table = _table(look, made, made.source(look) or "") if look is not None else None
    placed = table is None
    for p in others:
        if p is look or p in defs[:1]:
            continue
        s = made.source(p)
        same = table is not None and s is not None and s == made.source(look)
        if same and not placed:                                  # the section's table, then its words under the same heading
            blocks.append(table)
            placed = True
        b = _read(p, made.fresh(_sentences(_plain(p))), made, s) if s else None
        if b and same and b["kind"] == "howtoread":
            b.pop("title", None)
        blocks += [b] if b else []
    if not placed:
        blocks.append(table)
    if made.cells:                                               # the figures' dates, said once: every document with figures has its scope
        dates = sorted({str(p.get("date")) for p in pieces if p.get("date")}, key=_day)
        learn = all(str(x["name"]).startswith("FinLit Learn:") for x in made.sources)
        where = "From FinLit's Learn pages" if learn else "From FinLit's own pages"
        blocks.insert(1, {"kind": "scope", "text": where + (f", as of {dates[-1]}." if len(dates) == 1 else
                                                            f", dated {dates[0]} to {dates[-1]}." if dates else ".")})
    if made.sources:
        blocks.append({"kind": "sources", "items": made.sources})
    asks = [{"text": q} for q in dict.fromkeys(str(x).strip() for x in followups or [] if str(x or "").strip()) if q.lower() != question.strip().lower()][:3]
    if len(asks) >= 2:
        blocks.append({"kind": "followups", "items": asks})
    doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(_heading(lead.get("source") or "") or question),
                                                          "name": _heading(lead.get("source") or "") or question.strip()},
           "private": False, "cells": made.cells, "blocks": blocks}
    return doc if not D.validate(doc) else None


def _day(text: str) -> Tuple[int, str]:
    try:
        return datetime.strptime(text.strip(), "%d %b %Y").toordinal(), text
    except ValueError:
        return 0, text


def closest(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """No sentence answers, but a table whose title, page or header names the question's subject is held (the coordinator, 27 Dec 2026):
    the document says so in the words of FinLit's closest-figure answers, shows that table and its page, and claims nothing else. None when
    no such table is held."""
    for p in pieces:
        if p.get("kind") != "table" or not _names_subject(question, p):
            continue
        made = _Made()
        sid = made.source(p)
        date = str(p.get("date") or "")
        t = _table(p, made, sid) if sid else None
        if t is None:
            continue
        title = _whose(p)
        blocks = [{"kind": "verdict", "text": made.named(f"FinLit doesn't hold a direct answer to this. The closest it holds is {title}, as of {date}.",
                                                         sid, date), "sources": [sid]}]
        if made.cells:
            blocks.append({"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}." if str(p.get("source") or "").startswith("FinLit Learn:")
                           else f"From FinLit's own pages, as of {date}."})
        doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(title), "name": title}, "private": False,
               "cells": made.cells, "blocks": [*blocks, t, {"kind": "sources", "items": made.sources}]}
        if not D.validate(doc):
            return doc
    return None


def on_subject(question: str, piece: Dict[str, Any]) -> bool:
    """A piece that speaks of what was asked: half the question's own words (general ones left aside) in its page, heading or words."""
    said = " ".join([_heading(piece.get("source") or ""), _page(piece), str(piece.get("text") or "")])
    asked = _stems(question) - _GENERAL
    return bool(asked) and len(asked & _stems(said)) >= max(1, len(asked) / 2)


CLOSEST_QUESTION = 'The closest question FinLit answers is: "{ask}"'
# The coordinator, 27 Dec 2026: an FAQ lead whose question is not the one asked opens with this sentence, true whether its answer is the
# point asked in other words or another question: it says which question is answered and claims nothing about what is not held.

_MONTHS = set("january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct "
              "nov dec monday tuesday wednesday thursday friday saturday sunday".split())
_HOME = {"india", "indian", "india's", "us", "uk", "usa", "i"}
_TITLE = re.compile(r"(?<![\w'])([A-Z][a-z][\w'&-]*)")


def names_other(question: str, faq_question: str) -> List[str]:
    """The names an FAQ's question carries that the question asked does not: its title-case words after the first, months, days and home
    names left aside ("Who owns La Opala?" for "What is the promoter holding?": La, Opala). An FAQ about a company or thing the member did not
    name never leads (B7's rule 1, the coordinator, 27 Dec 2026). Acronyms are left out: RBI, FOMC and SEBI are subjects, not companies."""
    asked = {w.lower().removesuffix("'s").rstrip("'") for w in re.findall(r"[A-Za-z][\w'&-]*", question or "")}
    out = []
    for m in _TITLE.finditer(faq_question or ""):
        w = m.group(1).removesuffix("'s").rstrip("'")
        if m.start() == 0 or w.lower() in _MONTHS or w.lower() in _HOME or w.lower() in asked:
            continue
        out.append(w)
    return out


def strict_match(asked: str, held: str, answer: str = "") -> bool:
    """The FAQ's question is the question asked, by words alone (measured on 39 hand-labelled pairs and 20 fresh ones, 27 Dec 2026): three in
    four of the FAQ question's own content words stand in the question, two in five of the question's in the FAQ's; every figure the question
    names is the FAQ's; the same direction; and of the question's words the FAQ's question lacks (an aside in brackets left out), at most one
    is missing from its answer too ("What fees do AIFs charge?" is not "How large are AIFs?" though the words meet)."""
    asked = re.sub(r"\([^)]*\)", " ", asked or "")
    x, y = _stems(asked) - _GENERAL - _WHEN, _stems(held) - _GENERAL - _WHEN
    if not x or not y:
        return False
    shared = len(x & y)
    figures = set(re.findall(r"\d+(?:\.\d+)?", asked)) <= set(re.findall(r"\d+(?:\.\d+)?", held))
    unsaid = (x - y) - _stems(answer)
    return shared / len(y) >= 0.75 and shared / len(x) >= 0.4 and figures and _ways(asked) == _ways(held) and len(unsaid) <= 1


_WHEN = {"month", "week", "quart", "today"}


def _places(text: str) -> set:
    """India or the world, which the content words leave aside: "How fast is India growing?" is not "How fast is the world growing?"."""
    words = set(re.findall(r"[a-z]+", str(text or "").lower()))
    return {k for k, v in (("india", {"india", "indian", "india's"}), ("world", {"world", "global", "worldwide"})) if words & v}


def _straight(asked: str, held: str, answer: str = "") -> bool:
    """The page's own question is the one asked: asks_same or strict_match, never across India and the world."""
    return _places(asked) == _places(held) and (asks_same(asked, held) or strict_match(asked, held, answer))


def faq_lead(question: str, piece: Optional[Dict[str, Any]]) -> Tuple[str, Optional[Dict[str, str]]]:
    """How an FAQ leads the answer to a question, one rule for the text answer and the document (the coordinator, 27 Dec 2026):
    ("straight", pair) when a pair's question is the one asked (asks_same or strict_match);
    ("off", None) when the nearest pair's question names a company or thing the question does not (names_other): the honest reply with the
    near page, as is an FAQ sharing no content word with the question in any pair or its page title (the coordinator's floor: on the 60 labelled
    pairs it loses no SAME); else ("closest_question", pair): CLOSEST_QUESTION, then that pair's answer. ("", None) for a piece that is no FAQ or has no pair."""
    if piece is None or piece.get("kind") != "faq":
        return "", None
    pairs = [{"q": str(x["q"]).strip(), "a": str(x["a"]).strip()} for x in _pairs(piece)]
    if not pairs:
        return "", None
    hit = next((x for x in pairs if _straight(question, x["q"], x["a"])), None)
    if hit is not None:
        return "straight", hit
    want = _stems(question) - _GENERAL                              # the pair nearest the question, the first on a tie
    near = max(pairs, key=lambda x: (len(want & _stems(x["q"] + " " + x["a"])), -pairs.index(x)))
    said = " ".join(x["q"] + " " + x["a"] for x in pairs) + " " + _page(piece)
    if not near["q"].endswith("?") or names_other(question, near["q"]) or not (want & _stems(said)):
        return "off", None                                          # another company's FAQ, or not one word of the question in it
    return "closest_question", near


def _pairs(piece: Dict[str, Any]) -> List[Dict[str, str]]:
    """An FAQ piece's question-and-answer pairs: B7's "qa" when given; else made as B7 makes them, words unchanged: the first question is the
    page's heading, and each later sentence ending in "?" opens the next pair."""
    given = [x for x in piece.get("qa") or [] if isinstance(x, dict) and str(x.get("q") or "").strip() and str(x.get("a") or "").strip()]
    if given:
        return given
    out: List[Dict[str, str]] = []
    ask, said = _heading(piece.get("source") or ""), []
    for x in _sentences(_plain(piece)):
        if x.endswith("?"):
            if said:
                out.append({"q": ask, "a": " ".join(said)})
            ask, said = x, []
        else:
            said.append(x)
    if said:
        out.append({"q": ask, "a": " ".join(said)})
    return [x for x in out if x["q"].endswith("?")]


def neighbour(question: str, lead: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """An FAQ lead whose question is not the one asked (faq_lead's "closest_question"): line one says which question FinLit answers
    (CLOSEST_QUESTION), then that pair's answer, its words unchanged. None for any other lead, an FAQ that is off (names_other), or a document
    the check refuses."""
    how, pair = faq_lead(question, lead)
    if how != "closest_question" or pair is None or lead is None:
        return None
    made = _Made()
    sid, date = made.source(lead), str(lead.get("date") or "")
    if not sid or not date:
        return None
    said = pair["a"]
    b = _read({**lead, "text": said}, _sentences(said), made, sid, "FinLit's answer")
    if b is None:
        return None
    blocks = [{"kind": "verdict", "text": made.named(CLOSEST_QUESTION.format(ask=pair["q"]), sid, date), "sources": [sid]}]
    if made.cells:
        blocks.append({"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}." if str(lead.get("source") or "").startswith("FinLit Learn:")
                       else f"From FinLit's own pages, as of {date}."})
    doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(pair["q"]), "name": pair["q"]}, "private": False,
           "cells": made.cells, "blocks": [*blocks, b, {"kind": "sources", "items": made.sources}]}
    return doc if not D.validate(doc) else None


def _slug(text: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(text).lower())).strip("-")[:80] or "general"
