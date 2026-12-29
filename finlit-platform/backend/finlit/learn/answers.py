"""The short answers a Learn doc stores for FinLit AI (its "ai_answers"), built from the doc's own "Questions people ask" answers (the coordinator,
27 Dec 2026: an answer was cut at the full stop of "Act No.", others at 300 characters in mid-word, and "Yes." or "No." stood alone).

The rules: an answer is whole sentences of the page's own answer, never a cut inside one; an abbreviation's full stop (No., Rs., Ltd., Dr.) does not
end a sentence; sentences are added until the answer has MIN_WORDS words; a question that compares two things, or asks two (an "and", an "or",
a colon), takes at least two sentences, so both are answered; and an answer that opens with a bare "Yes." or "No." takes the page's whole answer (up to WHOLE_WORDS words, else sentences
up to MIN_YES_WORDS), so the reason comes with it; and a "how" or "what" question is not met by a sentence that only names a law or a
section ("Under the Income-tax Act, 2025, as amended by Act No. 21 of 2026: each part keeps its nature (section 223)."), so sentences are added
until the law's names and references are less than LAW_SHARE of the words (the coordinator, 27 Dec 2026). A stored answer that already meets the rules is kept as written (many are summaries written for
FinLit AI); only one with a fault is rebuilt. Pure: tested (tests/test_learn_answers*.py); scripts/learn_answers.py rebuilds the docs.
"""
from __future__ import annotations

import html as _html
import re
from typing import Any, Dict, List

MIN_WORDS = 15
WHOLE_WORDS = 80
MIN_YES_WORDS = 40
LAW_SHARE = 0.4      # at or above this share of an answer's words in law names and references, it only names the law
# a full stop after one of these does not end a sentence; matched on the word before the stop, case ignored
ABBREVIATIONS = ("no", "nos", "rs", "ltd", "pvt", "dr", "mr", "mrs", "ms", "co", "inc", "vs", "st", "sl", "sec", "art", "cl", "para", "approx",
                 "e.g", "i.e", "u.s", "u.k", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec")
ABBR_END = re.compile(r"(?:^|[\s(])(?:" + "|".join(re.escape(a) for a in ABBREVIATIONS) + r")\.$", re.I)
COMPARES = re.compile(r"\b(?:differen\w*|compared?|comparison|versus|vs\.?|against|unlike)\b", re.I)
# a question of two parts ("What is NAV, and does a low NAV make a fund cheap?", "SIP or lump sum: which works better ...?") is answered in both
TWO_PARTS = re.compile(r"\band\b|\bor\b|:", re.I)
_BREAK = re.compile(r"</p>|<br\s*/?>|</li>|</h\d>", re.I)
_TAG = re.compile(r"<[^>]+>")
HOW_WHAT = re.compile(r"^\s*(?:how|what)\b", re.I)
# the words that only name a law: a reference in brackets ("(section 223)", "(Sch. V, s.393)", "(21 Aug 2025)"), "under/as amended by/as per
# the ... Act, 2025", "Act No. 21 of 2026", and a bare "section 223" or "regulation 18(4)"
_LAW = re.compile(
    r"\([^()]*(?:\bsections?\b|\bs\.\s?\d|\bSch\.|\bSchedule\b|\bpara\b|\bregulations?\b|\bAct\b|\bRules\b|\bcircular\b|\b\d{1,2} [A-Z][a-z]{2} \d{4}\b)[^()]*\)"
    r"|\b(?:[Uu]nder|[Aa]s amended by|[Aa]s per|[Ii]n terms of)\s+(?:the\s+)?(?:[A-Z][\w'-]*[\s,]+){0,6}?(?:Act|Regulations|Rules|Code|Circular)\b"
    r"(?:\s+No\.\s?\d+ of \d{4})?(?:,?\s+\d{4})?"
    r"|\bAct No\.\s?\d+ of \d{4}"
    r"|\b(?:sections?|regulations?|paras?|rules?)\s+\d+[\w()]*(?:\s*(?:,|and|to)\s*\d+[\w()]*)*")
_FAQ = re.compile(r"<summary>(.*?)</summary>\s*<div>(.*?)</div>\s*</details>", re.S)


def plain(html_text: str) -> List[str]:
    """The text of an answer's HTML, one string per paragraph or list item."""
    parts = _BREAK.split(html_text or "")
    out = [re.sub(r"\s+", " ", _html.unescape(_TAG.sub("", p))).strip() for p in parts]
    return [p for p in out if p]


def sentences(text: str) -> List[str]:
    """A paragraph's sentences: a stop (. ! ?) ends one when a space and a capital, digit, currency sign or quote follow, unless the stop is an
    abbreviation's."""
    out: List[str] = []
    start = 0
    for m in re.finditer(r"[.!?][\"')\]]?(?=\s+[\"'(\[]?[A-Z0-9₹$€£])", text):
        piece = text[start:m.end()].strip()
        if m.group(0).startswith(".") and ABBR_END.search(text[start:m.start() + 1].strip()):
            continue
        if piece:
            out.append(piece)
            start = m.end()
    rest = text[start:].strip()
    if rest:
        out.append(rest)
    return out


def law_share(text: str) -> float:
    """The share of a text's words that only name a law or point to a section (0 for no words). Pure."""
    words = len((text or "").split())
    return sum(len(m.group(0).split()) for m in _LAW.finditer(text or "")) / words if words else 0.0


def short_answer(question: str, answer_html: str) -> str:
    """Whole sentences from the start of the page's answer: enough for MIN_WORDS words, and two at least when the question compares two things."""
    sents = [s for p in plain(answer_html) for s in sentences(p)]
    if not sents:
        return ""
    need, least = (2 if COMPARES.search(question or "") or TWO_PARTS.search(question or "") else 1), MIN_WORDS
    if len(sents[0].split()) < 8:                       # a bare "Yes." or "No.": the reason comes with it
        if len(" ".join(sents).split()) <= WHOLE_WORDS:
            return " ".join(sents)
        need, least = max(need, 2), MIN_YES_WORDS
    how_what = bool(HOW_WHAT.search(question or ""))
    out: List[str] = []
    for s in sents:
        out.append(s)
        if len(out) >= need and len(" ".join(out).split()) >= least and not (how_what and law_share(" ".join(out)) >= LAW_SHARE):
            break
    return " ".join(out)


def faq_answers(doc: Dict[str, Any]) -> Dict[str, str]:
    """Each question of a doc's "Questions people ask" -> its answer's HTML."""
    body = " ".join(s.get("body_html") or "" for s in doc.get("sections") or [])
    return {re.sub(r"\s+", " ", _html.unescape(_TAG.sub("", q))).strip(): a for q, a in _FAQ.findall(body)}


def build(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The doc's ai_answers: same questions, order and sources; an answer with a fault is rebuilt from the page's own answer by short_answer, one
    without is kept."""
    faq = faq_answers(doc)
    return [dict(a, a=short_answer(a["q"], faq[a["q"]])) if faults(a.get("a") or "", a["q"]) else dict(a) for a in doc.get("ai_answers") or []]


def faults(answer: str, question: str = "") -> List[str]:
    """What is wrong with a stored answer, in the coordinator's words: [] when it ends in a whole sentence, has eight words or more, does not end
    in an abbreviation and, for a "how" or "what" question, says more than the law's name."""
    t = (answer or "").strip()
    out = []
    if not re.search(r"[.!?][\"')\]]?$", t):
        out.append("does not end in a whole sentence")
    if len(t.split()) < 8:
        out.append("fewer than eight words")
    if ABBR_END.search(t):
        out.append("ends in an abbreviation")
    if HOW_WHAT.search(question or "") and law_share(t) >= LAW_SHARE:
        out.append("only names a law or a section")
    return out
