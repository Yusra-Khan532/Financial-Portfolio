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
from .faqlead import (CLOSEST_QUESTION, _GENERAL, _STOP, _heading, _page, _pairs, _plain, _sentences, _stems, asks_same,  # noqa: F401
                      faq_lead, strict_match)
from .faqlead import straight as _straight

LINE_ONE = 45                                    # words, as every document's line one
LINE_ONE_WHOLE = 60
BLANK = "Not given on the page"                              # a cell the page itself leaves blank (TRD-17's "Put price if volatility had not risen")                              # a first sentence with no clean cut stands whole up to this (the coordinator, 27 Dec 2026)
SHORT = 6                                        # "Very." "Usually, yes." "No.": a first sentence this short is read with the next
HOW_MOST = 110                                   # words in one "how to read it" block (answerdoc's limit)
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹0-9\"'(])")
_FRAC = "¼½¾⅓⅔⅛⅜⅝⅞"                                 # "1¾–2¼%": a fraction is part of its figure, and a range is one figure
_FIG = re.compile(r"[" + D.RUPEE + r"]?\d[\d,.]*[" + _FRAC + r"]?(?:[–-]\d[\d,.]*[" + _FRAC + r"]?)?\s?(?:%|crore|lakh|bn|billion|million|trillion)?(?![\w])")
_HOST = re.compile(r"^(?:https?://)?(?:www\.)?finlitventures\.com", re.I)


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


# Digits that are part of a name, never figures (the coordinator, 27 Dec 2026, narrow): digits hyphen-joined to a capitalised word
# (Nasdaq-100, Covid-19); an ISIN by its exact form; the number of an index in FinLit's own list (Nasdaq 100, BSE 500; Nifty's are periods
# already, answerdoc); an ordinal (216th board meeting; "5th" answering a rank is one cell too, a figure never cut from its "th"). "Nifty 26,120", "Sensex 85,000", "Reliance 1,420
# crore" and "Titan 552" stay figures.
_HYPHEN_NAME = re.compile(r"\b[A-Z][A-Za-z]+-\d+\b")
_ISIN = re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}\d\b")
_INDEX_NAME = re.compile(r"\b(?:Nasdaq|NASDAQ) 100\b|\bBSE (?:100|200|500)\b|\bS&P (?:500|BSE 500|BSE 100)\b|\bFTSE (?:100|250)\b|\bRussell (?:1000|2000|3000)\b|"
                         r"\bNikkei 225\b|\b(?:Euro )?Stoxx (?:50|600)\b|\bCAC 40\b|\bDAX(?: 40)?\b|\bMSCI World\b|\bDow Jones 30\b")
_ORDINAL = re.compile(r"\b\d+(?:st|nd|rd|th)\b")
# a period, never one that runs on into a figure ("Nifty 26,120" is a level, not "Nifty 26")
_PERIOD_WHOLE = re.compile("(?:" + D._PERIOD.pattern + r")(?![,.]?\d)", re.I)
_HIDE = str.maketrans("0123456789", "".join(chr(0xE000 + i) for i in range(10)))
_SHOW = str.maketrans("".join(chr(0xE000 + i) for i in range(10)), "0123456789")


def _names(text: str, question: str, mark: Any) -> str:
    rxs = (_HYPHEN_NAME, _ISIN, _INDEX_NAME, _ORDINAL)
    return re.sub("|".join(f"(?:{rx.pattern})" for rx in rxs), mark, text)


def _show(text: str) -> str:
    return text.translate(_SHOW)


def _shown_name(source: Any) -> str:
    """A source as the member reads it: its levels split by "›", never by an escaped "&gt;" (the coordinator, 27 Dec 2026)."""
    return re.sub(r"\s+>\s+", " \u203a ", html.unescape(" ".join(str(source or "").split())))


class _Made:
    """The document being made: its sources (one per page) and the text cells of the figures its words carry."""

    def __init__(self) -> None:
        self.sources: List[Dict[str, str]] = []
        self.cells: Dict[str, Dict[str, Any]] = {}
        self.told: List[set] = []
        self.question = ""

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
        name, link = _shown_name(piece.get("source")), _path(piece.get("link") or "")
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

        def whole(m: "re.Match[str]") -> str:
            cid = f"held.{len(self.cells) + 1}"
            self.cells[cid] = {"value": m.group(0), "unit": "text", "period": f"as of {date}" if date else "as published", "basis": None,
                               "source": sid, "display": m.group(0)}
            return cid
        out = []
        for part in re.split(r"(\{[a-z][a-z0-9_.]*\})", text):        # never inside a mark already made
            if D.REF.fullmatch(part or ""):
                out.append(part)
                continue
            part = _names(part, self.question, lambda m: "{" + whole(m) + "}")     # a name with digits: one cell, the whole name
            bits = []
            for bit in re.split(r"(\{[a-z][a-z0-9_.]*\})", part):
                bits.append(bit if D.REF.fullmatch(bit or "") else
                            _show(_FIG.sub(cell, _PERIOD_WHOLE.sub(lambda m: m.group(0).translate(_HIDE), bit))))   # a date is never cut
            out.append("".join(bits))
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


_NAMED = re.compile(r"\b[A-Z]{2,}\b|(?<=[a-z,;:] )[A-Z][a-z]+")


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
    if not all(str(h).strip() for h in head):
        return None                                              # a column with no name: the page leaves such a table out, and so do we
    keys = ["name"] + [chr(ord("a") + i) for i in range(len(head) - 1)]
    date = str(piece.get("date") or "")
    return {"kind": "table", "title": made.named(_whose(piece), sid, date),
            "columns": [{"key": k, "label": str(h).strip(), "type": "text", "priority": i + 1} for i, (k, h) in enumerate(zip(keys, head))],
            "rows": [{"good": "none", "cells": {k: ({"text": made.named(str(v), sid, date)} if str(v).strip() else {"blank": BLANK})
                                                for k, v in zip(keys, r)}} for r in body],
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


_FORMULA = re.compile(r"[÷×=^Σ√]|\bdivided by\b|\(1 \+ [a-z]\)|\b[a-z] [×x*] [a-z]\b")
_WORKED = re.compile(r"[" + D.RUPEE + r"$]\s?\d|\d[\d,.]*\s?(?:%|crore|lakh)")


def _formula_like(text: str) -> bool:
    """A formula, not its result ("goal × i ÷ ((1 + i)^n − 1)"): a member asked a calculation wants the result first."""
    return bool(_FORMULA.search(text or ""))


def _same_page(p: Dict[str, Any], lead: Dict[str, Any]) -> bool:
    return bool(_page(p)) and _page(p) == _page(lead)


def _worked(rest: Sequence[str], near: Sequence[Dict[str, Any]]) -> Optional[Tuple[str, Optional[Dict[str, Any]]]]:
    """The page's worked figure for a formula lead: the first held sentence, of the lead or of a piece of the same page, that states an amount
    and is no formula itself; with the piece it comes from (None: the lead's own)."""
    for x in rest:
        if _WORKED.search(x) and not _formula_like(x) and len(x.split()) <= LINE_ONE:
            return x, None
    for p in near:
        for x in _sentences(_plain(p)):
            if _WORKED.search(x) and not _formula_like(x) and len(x.split()) <= LINE_ONE:
                return x, p
    return None


def _own_pair(rest: Sequence[str]) -> List[str]:
    """The lead's answer only: a later sentence that asks a question opens another pair, which is another question's answer (BND-20)."""
    out: List[str] = []
    for x in rest:
        if x.rstrip().endswith("?"):
            break
        out.append(x)
    return out


_BARE = re.compile(r"^[" + D.RUPEE + r"$€£−-]?\s?\d")
_ASKS_WHAT = re.compile(r"^What (is|was|are|were) (the [^?,;]{3,60}?|[A-Z][^?,;]{2,60}?)(?: now| today| currently| at present)?\?$")


def _with_subject(line: str, asked: str) -> str:
    """Line one is a sentence (the coordinator, 27 Dec 2026): an answer that opens with a bare figure ("$19.2 bn, 2.0% of GDP, …") takes its
    subject from the FAQ's own question when that is a plain "What is X?" ("What is India's current account deficit?" -> "India's current
    account deficit is $19.2 bn, …"); any other question leaves the line as it stands."""
    m = _ASKS_WHAT.match(str(asked or "").strip())
    if not _BARE.match(line or "") or not m or " and " in m.group(2):
        return line
    subject = m.group(2)
    return subject[:1].upper() + subject[1:] + " " + m.group(1) + " " + line


def _explained(term: str, other: str, text: str) -> bool:
    """Whether the words above already say what the term is: the term, or its other name in brackets, followed by is / are / means / stands
    for, or with the other name beside it ("NAV (net asset value)", "an EMI, the equal monthly instalment")."""
    for t in [x for x in (term, other) if x]:
        if re.search(r"\b" + re.escape(t) + r"\b(?:\s*\([^)]{2,60}\))?(?:,\s*(?:or|the|a|an)\b[^,.;]{2,60},?)?\s+(?:is|are|means|stands for|refers to)\b",
                     text, re.I):
            return True
        if term and other and re.search(re.escape(term) + r"\s*\(\s*" + re.escape(other) + r"\s*\)|" + re.escape(other) + r"\s*\(\s*" + re.escape(term)
                                        + r"\s*\)", text, re.I):
            return True
    return False


def _repeats(p: Dict[str, Any], said: str, question: str, lead: Dict[str, Any]) -> bool:
    """A definition left out (the coordinator, 27 Dec 2026): a Glossary piece whose term the words above already explain, or that the answer
    never uses; any definition every one of whose own words stands above already (with words of its own left, it may be the only place the term is explained)."""
    heading = _heading(p.get("source") or "")
    other = (re.findall(r"\(([^)]{2,60})\)", heading) or [""])[0].strip()
    term = re.sub(r"\s*\([^)]*\)", "", heading).strip()
    glossary = _shown_name(p.get("source")).startswith("FinLit Glossary")
    if term and glossary and (_explained(term, other, said) or not re.search(r"\b(?:" + "|".join(re.escape(x) for x in (term, other) if x) + r")\b", said, re.I)):
        return True
    own = _stems(_plain(p)) - _GENERAL
    return bool(own) and own <= _stems(said)


_CUT_OFF = re.compile(r"\u2026|\.\.\.|\bNot\s*$")


def _new_figures(sentences: Sequence[str], said: str) -> List[str]:
    """No figure twice (the coordinator, 27 Dec 2026): a sentence whose figures all stand above already is left out."""
    seen = set(re.findall(r"\d[\d,.]*\d|\d", said))
    out = []
    for x in sentences:
        figs = set(re.findall(r"\d[\d,.]*\d|\d", x))
        if figs and figs <= seen:
            continue
        out.append(x)
        seen |= figs
    return out


def general(question: str, pieces: Sequence[Dict[str, Any]], followups: Sequence[str] = (), other_company: bool = False) -> Optional[Dict[str, Any]]:
    """The answer document, or None: no lead piece, a lead with no sentence that answers within 45 words, a page with no link of its own, or a
    document the check refuses. The caller then keeps the composed text answer."""
    pieces = [_dated(p) for p in pieces or [] if isinstance(p, dict) and str(p.get("text") or "").strip()]
    lead = next((p for p in pieces if p.get("role") == "lead"), None)
    own = next((p for p in pieces if p is not lead and faq_lead(question, p)[0] == "straight"), None)
    if own is not None and (lead is None or faq_lead(question, lead)[0] != "straight"):
        lead = own                    # the coordinator, 27 Dec 2026: the FAQ that answers every part asked leads, before a definition
    first = lead
    if lead is not None and lead.get("kind") == "faq":
        asked = _asked_pair(question, lead)
        pieces = [asked if p is lead else p for p in pieces] if asked else pieces
        lead = asked
    if lead is None or not _answers(question, lead):
        # an FAQ about a company the member did not name never leads (B7's company_faq_lead, the caller's, on the gateway's company list)
        return closest(question, pieces) or (None if other_company else neighbour(question, first))
    made = _Made()
    made.question = question
    sid = made.source(lead)
    line, rest = _line_one(lead)
    rest = _own_pair(rest)
    worked = None
    if line and _formula_like(line):  # a calculation: the result leads, the formula follows under "How it's worked out" (the coordinator)
        worked = _worked(rest, [p for p in pieces if p is not lead and _same_page(p, lead)])
        if worked is not None:
            formula, line = line, worked[0]
            rest = [x for x in rest if x != line]
    if line:
        line = _with_subject(line, str(lead.get("asked") or "") or _heading(lead.get("source") or ""))
    if not sid or not line:
        return None
    made.fresh([line])
    rest = made.fresh(rest)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": made.named(line, sid, str(lead.get("date") or "")), "sources": [sid]}]
    if D.CAUSAL.search(line):         # a cause in line one: only the page's own sentence, quoted from the page (answerdoc's rule, a5a7f74ac)
        blocks[0]["quoted"] = {"source": sid, "text": _plain(lead)}
    if worked is not None:
        wsid = made.source(worked[1]) if worked[1] is not None else sid
        blocks.append({"kind": "definition", "term": "How it's worked out", "text": made.named(formula, wsid or sid, str(lead.get("date") or "")),
                       "source": wsid or sid})
    others = [p for p in pieces if p is not lead and p.get("kind") != "faq"       # another question's pair never stands as a block, and a
              and not _CUT_OFF.search(str(p.get("text") or ""))]                    # piece cut off in the middle is left out, not the document
    if worked is not None and worked[1] is not None:
        others = [p for p in others if p is not worked[1]]
    said_above = " ".join([line, *rest])
    look = next((p for p in others if p.get("kind") == "table" and _about(question, p) and made.source(p)), None)
    others = [p for p in others if p.get("kind") != "table" or p is look]       # a table not about the question is left out, not read as words
    defs = [p for p in others if p.get("kind") in ("definition", "formula") and p is not look and not _repeats(p, said_above, question, lead)]
    others = [p for p in others if p.get("kind") not in ("definition", "formula") or p in defs[:1]]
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
        b = _read(p, _new_figures(made.fresh(_sentences(_plain(p))), said_above), made, s) if s else None
        said_above += " " + " ".join(_sentences(_plain(p)))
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


def neighbour(question: str, lead: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """An FAQ lead whose question is not the one asked (faq_lead's "closest_question"): line one says which question FinLit answers
    (CLOSEST_QUESTION), then that pair's answer, its words unchanged. None for any other lead, an FAQ that is off (faqlead), or a document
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
