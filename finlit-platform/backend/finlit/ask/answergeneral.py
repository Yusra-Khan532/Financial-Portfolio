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
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from .sentsplit import drop_brackets, sentences
from .faqlead import (CLOSEST_QUESTION, _GENERAL, _STOP, _heading, _page, _pairs, _sentences, _stems, asked_with_a_stop, asks_same,  # noqa: F401
                      faq_lead, strict_match)
from .asksubject import _FIRST_CLAUSE
from .faqlead import _names as _qnames
from .faqlead import _plain as _page_text
from .faqlead import ANSWERED_AS, answer_line, shares_subject, subject_of, unframed
from .faqlead import straight as _straight

LINE_ONE = 45                                    # words, as every document's line one
LINE_ONE_WHOLE = 60
BLANK = "Not given on the page"                              # a cell the page itself leaves blank (TRD-17's "Put price if volatility had not risen")                              # a first sentence with no clean cut stands whole up to this (the coordinator, 27 Dec 2026)
SHORT = 6                                        # "Very." "Usually, yes." "No.": a first sentence this short is read with the next
HOW_MOST = 110                                   # words in one "how to read it" block (answerdoc's limit)
_SENT = re.compile(r"(?<=[.!?])(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)(?<!\bNo\.)(?<!U\.S\.)"           # an abbreviation ends no sentence
                   r"(?<!\b[ap]\.m\.(?=\s(?:Eastern|Pacific|Central|IST|ET|EST|EDT|GMT|UTC|India|Indian|local|Tokyo|London|New York)\b))"
                   r"\s+(?=[A-Z₹0-9\"'(])")
_FRAC = "¼½¾⅓⅔⅛⅜⅝⅞"                                 # "1¾–2¼%": a fraction is part of its figure, and a range is one figure
_FIG = re.compile(r"[" + D.RUPEE + r"]?\d[\d,.]*[" + _FRAC + r"]?(?:[–-]\d[\d,.]*[" + _FRAC + r"]?)?\s?(?:%|crore|lakh|bn|billion|million|trillion|cc|kg|km|mt|gw|mw|gb|x)?"
                  r"[\u00b2\u00b3]?(?![\w])")        # a power kept with its figure ("1.058\u00b2"), never a figure cut inside
_HOST = re.compile(r"^(?:https?://)?(?:www\.)?finlitventures\.com", re.I)


def _asked_pair(question: str, piece: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An FAQ piece made of question-and-answer pairs ("qa", B7: words never changed): the piece as only the pair whose question is the one
    asked, its other pairs being answers to other questions; None when no pair is. A piece without pairs stands as it is."""
    pairs = [x for x in piece.get("qa") or [] if isinstance(x, dict) and str(x.get("q") or "").strip() and str(x.get("a") or "").strip()]
    if not pairs and piece.get("kind") == "faq" and "qa" not in piece:
        pairs = _pairs(piece)                             # no pairs given: made from the text as faqlead makes them (B7, ECO-04)
    if not pairs:
        return piece
    hit = next((x for x in pairs if _straight(question, str(x["q"]), str(x["a"]))), None)
    return None if hit is None else {**piece, "text": str(hit["a"]).strip(), "qa": None, "asked": str(hit["q"]).strip()}


def _part_not_held(question: str, lead: Dict[str, Any]) -> str:
    """The later clause a straight FAQ pair leaves unanswered (ladder.part_not_held: ECO-04's "how reliable are the figures?"), or ""."""
    asked = str(lead.get("asked") or "")
    if lead.get("kind") != "faq" or not asked.endswith("?"):
        return ""
    from .ladder import part_not_held
    return part_not_held(question, {"q": asked, "a": _plain(lead)}) or ""


def _row_first_lead(question: str, lead: Dict[str, Any]) -> bool:
    """An FAQ lead that is the held row the question asks, as its own question or a wording listed under it (askedas.row_first; the coordinator,
    30 Dec 2026): it answers, like its own question asked word for word."""
    from . import askedas
    from .ladder import branch_rules as _rules
    if lead.get("kind") != "faq" or not _rules() or not askedas.row_first(question):
        return False
    got = askedas.find(question)
    return bool(got) and " ".join(got[1].split()).lower() == " ".join((_pair_q(lead) or _heading(lead.get("source") or "")).split()).lower()


def _answers(question: str, lead: Dict[str, Any]) -> bool:
    """A lead that answers the question asked: an FAQ whose own question is the one asked, or a definition of a term the question names."""
    heading = str(lead.get("asked") or "") or _heading(lead.get("source") or "")
    if lead.get("kind") == "faq" and asked_with_a_stop(str(lead.get("source") or "")) and heading == _heading(lead.get("source") or ""):
        heading = heading[:-1] + "?"                         # BND-18: its own FAQ asks with a full stop; read as the question it is
    if lead.get("kind") in ("fact", "series") and not heading.endswith("?"):
        return _says_the_subject(question, _plain(lead))   # B7 (the coordinator's point 8, 27 Dec 2026): a section's lead that speaks of all of it
    if lead.get("kind") in ("faq", "formula", "fact") or (lead.get("kind") == "definition" and heading.endswith("?")):
        return heading.endswith("?") and _straight(question, heading, _plain(lead))   # a formula or fact under the asked question's heading too
    if lead.get("kind") == "definition":
        term = re.sub(r"\s{0,3}\([^)]{0,300}\)", "", heading).strip().lower()
        return bool(term) and term not in ("the terms used here",) and term in question.lower()
    return False


_LENDING = ("loans", "credit", "advances")
_LENDER = re.compile(r"\b(?:banks?|lenders?|NBFCs?|bank credit)\b", re.I)
_OUTLOOK = ("projections", "projection", "forecasts", "forecast", "outlook", "projected", "expects")
_CENTRAL = re.compile(r"\b(?:RBI|Reserve Bank|Fed|Federal Reserve|ECB|central bank|MPC|BoJ|Bank of Japan|Bank of England)\b(?!'s? (?:critics|watchers))")


def _one_word(question: str, text: str) -> str:
    """The question in the page's own word when the two say one thing (the coordinator, 27 Dec 2026, 12:12, these two sets only): beside a
    bank or lender, "loans", "credit" and "advances" (BNK-01: bank loans are the page's bank credit), but never a loan rate, a loan's EMI
    or a loan's interest; beside the central bank's own, "projections", "forecast" and "outlook" (CBK-08: the RBI's projections are its
    forecasts), never a broker's or an economist's forecast."""
    q = str(question or "")
    low = str(text or "").lower()
    if _LENDER.search(q) and _LENDER.search(text or "") and not re.search(r"\b(?:interest|rates?|EMIs?|repay\w*)\b", q, re.I):
        said = next((w for w in _LENDING if w in set(re.findall(r"[a-z]+", low))), "")         # word sets (CodeQL, #2873)
        if said:
            q = re.sub(r"\b(loans?|credit|advances)\b(?!\s(?:rates?|EMIs?|interest|apps?|cards?|scores?))",
                       lambda m: said if not re.search(r"\b(?:rate|EMI|interest)\b", q[m.end():m.end() + 12]) else m.group(0), q, flags=re.I)
    if _CENTRAL.search(q) and _CENTRAL.search(text or "") and not re.search(r"\b(?:brokers?|economists?|analysts?|banks')\b", q, re.I):
        said = next((w for w in _OUTLOOK if w in set(re.findall(r"[a-z]+", low))), "")
        if said:
            q = re.sub(r"\b(?:projections?|forecasts?|outlook|project(?:ed)?)\b", said, q, flags=re.I)
    return q


# where the figure comes from, asking no other thing (the coordinator, 27 Dec 2026, 12:22: CBK-08's "in its latest policy", like ladder's
# "in the latest labour force survey")
_POLICY_TAIL = re.compile(r"\s{1,3}in\s{1,3}(?:its|the|their)\s{1,3}(?:latest|last|most recent)\s{1,3}(?:monetary\s{1,3})?"
                          r"(?:policy|policy statement|policy review|review|meeting)\s{0,3}\?$", re.I)


def _says_the_subject(question: str, text: str) -> bool:
    """Whether a fact line with no question of its own answers the question: every word of the question's subject (asksubject) stands in it
    (FIS-12's capital-gains tax and MAC-04's IMF outlook are answered by the section's own lead line; ACC's fuel cost is not cement's
    concentration)."""
    from .asksubject import speaks_of, stem, subject, words
    q = _one_word(_POLICY_TAIL.sub("?", question or ""), text)
    subj = subject(q)
    if not subj:
        return False
    if speaks_of(text, type(subj)(subj.words, False, subj.also)):
        return True
    # the rarest words come from the Learn pack's FAQ counts, so which of two joined parts gives the third word moves as the pack grows: a line
    # that carries every rare word but one, the missing one standing in the other part of "X and Y", answers the part it speaks of
    pair = re.search(r"\b([a-z]{2,20}) and ([a-z]{2,20}) [a-z]{2,20}\b", q.lower())     # "gross and net NPA": two qualifiers of one noun
    joined = bool(pair) and stem(pair.group(1)) in subj.words and stem(pair.group(2)) in subj.words
    if not (subj.any or joined) or len(subj.words) < 3:
        return False
    have = {stem(w) for w in words(text)} | {stem(w.rstrip("s")) for w in words(text)}
    missing = [w for w in subj.words if w not in have]
    parts = [{stem(w) for w in words(c)} for c in re.split(r"\sand\s", q, maxsplit=3)]
    return (len(missing) == 1 and len(parts) >= 2 and any(missing[0] in c for c in parts)
            and any(w in have and missing[0] not in c and w in c for c in parts for w in subj.words))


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


# A law's own number with a letter, after "section", "regulation" or "rule" (77A, 80C, 115BAC, 194-I), and a name with a digit (3M India, M3M
# India, E2E Networks, NBFC-P2P): one cell each, by exact form, never a typed figure (the coordinator, 30 Dec 2026, points 1 and 3)
_LAW_NUMBER = re.compile(r"(?<=\b[Ss]ection )\d{1,4}(?:[A-Z]{1,4}(?:-[A-Z]{1,3})?|-[A-Z]{1,3})\b|(?<=\b[Ss]ections )\d{1,4}(?:[A-Z]{1,4}(?:-[A-Z]{1,3})?|-[A-Z]{1,3})\b"
                         r"|(?<=\b[Rr]egulation )\d{1,4}(?:[A-Z]{1,4}(?:-[A-Z]{1,3})?|-[A-Z]{1,3})\b|(?<=\b[Rr]ule )\d{1,4}(?:[A-Z]{1,4}(?:-[A-Z]{1,3})?|-[A-Z]{1,3})\b")
_DIGIT_NAME = re.compile(r"\b(?:M3M India|3M India|E2E Networks|7seas Entertainment|NBFC-P2P)\b")
_LAW_ALONE = re.compile(r"(?<![\w{])\d{2,4}[A-Z]{1,4}(?:\(\d{1,2}[A-Z]{0,2}\))?(?![\w}])")     # "earlier 80C" in a sentence on a section


_LAW_LIST = re.compile(r"\b(?:[Ss]ections?|[Rr]egulations?|[Rr]ules?) \d{1,4}[A-Z]{0,4}(?:-[A-Z]{1,3})?(?:(?:, | and | or |/)\d{1,4}[A-Z]{1,4}"
                       r"(?:-[A-Z]{1,3})?(?:\(\d{1,2}[A-Z]{0,2}\))?){1,8}")
_LAW_ITEM = re.compile(r"(?<![\w{])\d{1,4}(?:[A-Z]{1,4}(?:-[A-Z]{1,3})?|-[A-Z]{1,3})(?:\(\d{1,2}[A-Z]{0,2}\))?(?![\w}])")


def _names(text: str, question: str, mark: Any) -> str:
    text = _LAW_LIST.sub(lambda m: _LAW_ITEM.sub(mark, m.group(0)), text)     # "sections 80C, 80D and 80CCD": each its cell
    if re.search(r"\b(?:[Ss]ections?|[Rr]egulations?)\b", text):
        text = _LAW_ALONE.sub(mark, text)                                      # a sentence on a law: its numbers with a letter
    rxs = (_LAW_NUMBER, _DIGIT_NAME, _HYPHEN_NAME, _ISIN, _INDEX_NAME, _ORDINAL)
    listed = [n for names in D._DIGIT_NAMES.values() for n in names if n]       # FinLit's own list's names with a digit (companies.load)
    out = re.sub("|".join(f"(?:{rx.pattern})" for rx in rxs), mark, text)
    for n in sorted(set(listed), key=len, reverse=True):
        if n in out and not re.search(r"\{[a-z][a-z0-9_.]*\}", n):
            out = re.sub(r"(?<![\w{])" + re.escape(n) + r"(?![\w}])", mark, out)
    return out


def _show(text: str) -> str:
    return text.translate(_SHOW)


def _shown_name(source: Any) -> str:
    """A source as the member reads it: its levels split by "›", never by an escaped "&gt;" (the coordinator, 27 Dec 2026)."""
    return html.unescape(" ".join(str(source or "").split())).replace(" > ", " \u203a ")    # blanks collapsed: one blank each side


# FinLit's own talk about its reading is never said to the member (B7's hand-over, point 6): "NPCI's own monthly page could not be read as
# text", "their sites refuse FinLit's reader"; a circular's file number is the source's business, not line one's (REG-01).
_OWN_TALK = re.compile(r"could not be read|not be read as text|FinLit's reader|refuses? FinLit|FinLit could not (?:read|open|reach)"
                       r"|\b(?:common|key|frequent|everyday) questions\b[^.]{0,120}\banswered\b", re.I)   # the page's own blurb (XIM-25)
_OTHER_PART = re.compile(r"\s?FinLit does not hold the other part asked \(\"[^\"]{1,200}\"\)\.?")   # said in a block of its own, never in line one
_FILE_NO = re.compile(r"\s?\((?:SEBI|RBI|IRDAI|PFRDA)/[A-Z0-9][A-Za-z0-9/._-]{4,80}\)")


def _plain(piece: Dict[str, Any]) -> str:
    """A piece's words as the member may read them: without FinLit's own talk about reading, and without a circular's file number."""
    text = _OTHER_PART.sub("", _FILE_NO.sub("", _page_text(piece))).strip()
    if not _OWN_TALK.search(text):
        return text
    return " ".join(x for x in _sentences(text) if not _OWN_TALK.search(x))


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
        """The words with each figure named by a text cell of its page, so that no figure stands typed; units in full (crore, billion)."""
        text = crore(text)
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


_CITED = re.compile(r"\s?\(([^()]{3,90}?(?:\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* 20\d\d|\bread\b|\bprovisional\b)[^()]{0,40})\)"
                    r"(?=\.?$)")
_CLAUSE_AT = re.compile(r"(?:,\s(?=(?:while|with|and|though|which|as|so|after|before|but)\b)|:\s|\s\u2014\s|"
                        r"\s(?=(?:while|whereas)\s(?:the|its|their|his|her)\s))")     # M6-13: "... rose 12.7% while their net profit fell 8.6%"


_STRONG_IF = re.compile(r"^(?:except|unless|only if|but only|provided|subject to|as long as|so long as|if)\b", re.I)
_COUNTED = re.compile(r"\b(?:two|three|four|five|six|both)\s(?:\w+\s)?(?:reasons|ways|things|factors|parts|steps|causes|changes|measures)\b", re.I)


def _cut(sentence: str, question: str = "") -> Tuple[str, str]:
    """(line one, the rest) for a first sentence over LINE_ONE words (the coordinator, 27 Dec 2026): (1) a trailing citation moves out of
    line one ("(BOJ statement, 18 Dec 2026)" follows as "Source: ..."); (2) else a cut at a semicolon or a clause, where what stands before
    is a whole sentence within LINE_ONE words that answers every part the whole sentence answers of the question asked, and the rest
    follows at once, no word lost; never a cut that leaves a claim without its condition ("only if", "except", "before tax"). (3) No such
    cut: nothing (the FAQ's first sentence is for AI-CONTENT to rewrite)."""
    cited = _CITED.search(sentence)
    if cited:
        line = sentence[:cited.start()].rstrip(" ,") + "."
        if len(line.split()) <= LINE_ONE:
            said = cited.group(1).strip()
            return line, (f"The figures are {said}." if said[:1].islower() else f"Source: {said}.")    # "provisional, read 23 Dec 2026"
        sentence = line
    want = _answering(question, sentence) if question else 0
    cuts = [m.start() for m in re.finditer(r";\s", sentence)] + [m.start() for m in _CLAUSE_AT.finditer(sentence)]
    for at in sorted(set(cuts), reverse=True):
        head, tail = sentence[:at].rstrip(",:;— "), sentence[at:].lstrip(",:;— ").strip()
        if not head or not tail or len(head.split()) > LINE_ONE or re.search(r"\b(?:before|after) tax\b", tail, re.I):
            continue
        contrast = re.match(r"(?:while|whereas)\s(?=(?:the|its|their|his|her)\s)", tail)
        if not contrast and (_CONDITION.match(tail) or any(_STRONG_IF.match(x.strip()) for x in re.split(r";\s|,\s|:\s", tail))):
            continue                                              # a condition in the rest belongs to the claim: never cut before it
        if re.search(r"\bwhat it holds$", head) or re.match(r"what it holds:", tail, re.I):
            continue                                              # ladder.share_lead's "...; what it holds: <figure>" stays whole
        if contrast:
            tail = tail[contrast.end():]                          # "while their net profit fell 8.6%" -> "Their net profit fell 8.6%"
        elif re.match(r"(?:as|because|since|though|although|after|before)\s", tail, re.I) and not sentence[at:at + 2].startswith(";"):
            continue                                              # M6-13: "as one-time items ... offset growth" is no sentence alone
        if question and _answering(question, head) < want:
            continue                                              # the cut would leave a part asked in the rest
        if _COUNTED.search(head) and not _COUNTED.search(tail):
            continue                                              # "gives two reasons ...": both stay in line one, or no cut
        return head + ".", tail[:1].upper() + tail[1:]           # no word lost: "So they miss out ..." follows at once
    return "", ""


def _answering(question: str, sentence: str) -> int:
    return len((_stems(question) - _GENERAL) & _stems(sentence))


def _line_one(lead: Dict[str, Any], question: str = "") -> Tuple[str, List[str]]:
    """(line one, the lead's other sentences): its first sentence, joined by the next while within LINE_ONE words (a definition, or a first
    sentence of a word or two: "Very.", "Usually, yes."); a longer first sentence is cut at a clause (_cut), its rest read next."""
    ss = _sentences(_plain(lead))
    if not ss:
        return "", ss
    from .ladder import _LEAD_FRAGMENT, branch_rules
    if len(ss) > 1 and branch_rules() and _LEAD_FRAGMENT.match(ss[0] + " " + ss[1][:1]):   # #2900 B3: "Most of it." answers the row's own
        ss = ss[1:]                                                                       # wording, not the member's: the full sentence
    if len(ss[0].split()) > LINE_ONE:
        line, more = _cut(ss[0], question)
        return line, ([more] if more else []) + ss[1:] if line else ss
    line, rest = ss[0], ss[1:]
    while rest and len((line + " " + rest[0]).split()) <= LINE_ONE and (lead.get("kind") == "definition" or len(line.split()) < SHORT):
        line, rest = line + " " + rest[0], rest[1:]
    if question and rest and not _formula_like(line) and _answering(question, rest[0]) > _answering(question, line) and len((line + " " + rest[0]).split()) <= LINE_ONE:   # B7: the check's 45
        line, rest = line + " " + rest[0], rest[1:]   # the sentence that answers stays in line one (the coordinator, PRT-17: 50.2% and 11.3%)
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


def asked_rows(question: str, piece: Dict[str, Any]) -> Dict[str, Any]:
    """A table of several events or things keeps only the rows the question names (the coordinator, 27 Dec 2026, E: COM-40 and DEA-16,
    SEBI's rules on IPOs, open offers and delisting beside a question on a bonus issue or a QIP): a row whose name's words all stand in
    the question. A table with no such row, or every row such, stands as it is."""
    rows = [r for r in piece.get("rows") or [] if isinstance(r, (list, tuple)) and r]
    if len(rows) < 3:
        return piece
    asked = _stems(question) | {w.lower() for w in re.findall(r"\b[A-Z][A-Z&]{1,6}\b", question)}
    def named(label: str) -> bool:
        words = _stems(label) | {w.lower() for w in re.findall(r"\b[A-Z][A-Z&]{1,6}\b", label)}
        return bool(words) and words <= asked
    keep = [r for r in rows[1:] if named(str(r[0]))]
    if not keep or len(keep) == len(rows) - 1:
        return piece
    return {**piece, "rows": [rows[0], *keep], "asked_rows": True}


def _table(piece: Dict[str, Any], made: _Made, sid: str) -> Optional[Dict[str, Any]]:
    rows = [r for r in piece.get("rows") or [] if isinstance(r, (list, tuple)) and r]
    if piece.get("asked_rows") and len(rows) == 2 and str(piece.get("date") or "").strip():
        head, row = rows[0], rows[1]                              # one row asked: said in words under the table's title
        said = crore(f"{row[0]}: " + "; ".join(f"{h} {v}" if i else str(v) for i, (h, v) in enumerate(zip(head[1:], row[1:])) if str(v).strip()) + ".")
        date = str(piece.get("date") or "")
        return {"kind": "howtoread", "title": made.named(_whose(piece), sid, date), "text": made.named(said, sid, date), "source": sid}
    least = 2 if piece.get("asked_rows") else 3                  # the rows asked: two or more stay a table
    if not str(piece.get("date") or "").strip() or len(rows) < least or len({len(r) for r in rows}) != 1 or not 2 <= len(rows[0]) <= 5:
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


_CALC_ASKED = re.compile(r"\b(?:how much|how many|calculate|calculated|work(?:ed)? out|what will|becomes?|would (?:i|it|my)|need to (?:save|invest)|"
                         r"per month|a month|emi)\b|\d", re.I)


def _calculation_asked(question: str) -> bool:
    """A member asked for a figure to be worked out (the result leads), not what a thing is ("What is compounding, explained with a simple
    example?": the definition leads, the worked figure follows; the coordinator, EDU-01)."""
    q = re.sub(r"\bexplained with (?:a|an) (?:simple |easy |short )?example\b|\bwith (?:a|an) (?:simple )?example\b", " ", question or "", flags=re.I)
    return bool(_CALC_ASKED.search(q))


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


def _with_subject(line: str, asked: str, question: str = "") -> str:
    """Line one is a sentence (the coordinator, 27 Dec 2026): an answer that opens with a bare figure ("$19.2 bn, 2.0% of GDP, …") takes its
    subject from the FAQ's own question when that is a plain "What is X?" ("What is India's current account deficit?" -> "India's current
    account deficit is $19.2 bn, …"); any other question leaves the line as it stands."""
    m = _ASKS_WHAT.match(str(asked or "").strip())
    if not _BARE.match(line or "") or not m or " and " in m.group(2):
        return line
    from .faqlead import _subject_asked
    subject = _subject_asked(question, asked) or m.group(2)    # B7: the FAQ asks a part of the question: what the member asked, more fully
    return subject[:1].upper() + subject[1:] + " " + m.group(1) + " " + line


_WHEN_ASKED = re.compile(r"\b(?:in|for|during|of)\s((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s)?20\d\d(?:-\d\d)?|"
                         r"Q[1-4]\s(?:FY)?\d{2,4}(?:-\d\d)?)\b", re.I)
_HAS_WHEN = re.compile(r"\b20\d\d\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s\d|\bQ[1-4]\b|\bFY\d", re.I)


def _with_period(line: str, asked: str) -> str:
    """An answer that names no period takes the FAQ's own question's (the coordinator, MKT-17: "They bought a net ₹1,35,912 Cr on the exchanges"
    under "Did foreign investors buy or sell in November 2026?" -> "... on the exchanges in November 2026.")."""
    m = _WHEN_ASKED.search(str(asked or ""))
    if not m or _HAS_WHEN.search(line or "") or not line.rstrip().endswith("."):
        return line
    return line.rstrip()[:-1] + f" in {m.group(1)}."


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
    term = re.sub(r"\s{0,3}\([^)]{0,300}\)", "", heading).strip()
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


_ONE_COMPANY = re.compile(r"^(?:(?!\b(?:if|when|once|after|before|whether)\b).){0,40}?\b(?:the|this|that) (?:stock|share|company|bank|firm|business|"
                          r"insurer|lender|scrip)(?:'s)?\b(?! (?:market|sector|industry|index|exchange|stock|share|compan|bank|fund)\w*\b)", re.I)
_OWN_MEASURE = re.compile(r"\b(?:promoter (?:holding|stake)|pledged?|CRAR|CET1|capital adequacy|record date|order book|management guidance|"
                          r"contingent liabilit\w+|related[- ]party)\b", re.I)
_MANY = re.compile(r"\b(?:companies|banks|stocks|shares|firms|sectors?|industr\w+|indices|index|funds|market|in India|rules?|SEBI|RBI)\b", re.I)


def one_company_unnamed(question: str) -> bool:
    """A question about one company that names none (the coordinator, 27 Dec 2026, point 3): "Why did the stock fall 8% today?", "How much
    capital does the bank hold above the minimum?", "What is the promoter holding, and how much of it is pledged?". FinLit asks which
    company; no industry or page's company leads. "What happens to my shares if the company delists?" is about any company: not this."""
    q = " ".join(str(question or "").split())
    if {n for n in _qnames(q) if n[:5] not in _GENERAL} - {"crar", "cet1"}:
        return False                                              # a name is given
    return bool(_ONE_COMPANY.search(q)) or (bool(_OWN_MEASURE.search(q)) and not _MANY.search(q))


_CHANGE_ASKED = re.compile(r"\b(?:how (?:did|has|have) [^?]{0,60}?\b(?:change|changed|revise|revised|move|moved)|what (?:has )?changed|"
                           r"what (?:changes|revisions)|(?:raise|raised|cut|revised|lowered|upgraded|downgraded) its)\b", re.I)
_CHANGE_SAID = re.compile(r"\b(?:from|raised|rais\w+|cut|cuts|revis\w+|lower\w*|upgrad\w+|downgrad\w+|chang\w+|ros[e]|fell|up|down|increas\w+|"
                          r"decreas\w+|higher|lift\w*|trimm\w+|replac\w+|new|now|was|were|earlier|set|introduc\w+|tighten\w*|eas(?:e|ed|es|ing)|brought)\b", re.I)
_KINDS_ASKED = re.compile(r"\b(?:categories|types|kinds|classes|forms) of\b", re.I)
_KINDS_SAID = re.compile(r"\b(?:categor\w+|types?|kinds?|class(?:es)?|forms?|Category I)\b", re.I)


def answers_asked(question: str, line: str, piece: Dict[str, Any], ranks: bool = True) -> bool:
    """Line one speaks of what was asked, by rule (the coordinator, 27 Dec 2026, points 1 and 2): every Glossary term the question's first
    clause names stands in it (an exit load is not the expense ratio: MFD-17); a place the question names (the world, a country abroad) stands
    in it or its page (the largest ETFs in the world are not India's factor ETFs: ETF-16; the world's exposure is not China's output: MAC-08);
    (India is every page's own place, so it is never asked for); a change asked is answered by a change said (how the IMF changed its forecasts, not the forecasts: MAC-04); kinds asked by kinds named
    (the three categories of AIFs, not their commitments: ALT-15)."""
    from .faqlead import _places, abroad, subject_terms
    lead_sentence = (_SENT.split(line, maxsplit=1) or [line])[0]                # the term asked stands in line one's own first sentence
    said = f"{lead_sentence} {_heading(piece.get('source') or '')}"
    first = _FIRST_CLAUSE.split(question or "", maxsplit=1)[0]
    low = said.lower()
    if _HOW_BIG.match(first) and not _SIZE_SAID.search(lead_sentence):
        return False                                              # MFD-27: how big the industry is, never the cap on its overseas investment
    if ranks and RANKING.search(first) and not _RANKS_SAID.search(lead_sentence):
        return False                                              # XIM-07: the top 10 asked, never the total
    if re.search(r"\bdifference between\b", first, re.I) and not _CONTRAST.search(lead_sentence):
        return False                                              # REG-06: both named, the difference never said
    for t in subject_terms(first):
        words = _stems(t)
        if words and not words <= _stems(said) and t.lower() not in low:
            return False
    if ("world" in _places(first) and "world" not in _places(f"{line} {said} {_page(piece)}")) or not abroad(first) <= abroad(f"{line} {said} {_page(piece)}"):
        return False
    if _CHANGE_ASKED.search(first) and not _CHANGE_SAID.search(line):
        return False
    if _KINDS_ASKED.search(first) and not _KINDS_SAID.search(line):
        return False
    if _SHARE_ASKED.search(first) and not re.search(r"\d|\{", line):
        return False                                              # "what share ... lose money": a line with no figure is no answer (TRD-20)
    own = _POSSESSED.search(first)
    if own and not (_stems(own.group(1)) & _stems(lead_sentence)):
        return False                                              # "TSMC's largest customers": its customers, not its weight (COM-03)
    if _NOW_ASKED.search(first) and _stale(line, str(piece.get("date") or "")):
        return False                                              # "the Brent price today": not October's average (CMD-01)
    if piece.get("kind") in ("fact", "series") and not piece.get("asked"):
        subject = subject_of(re.split(r",\s|;\s|:\s", _one_word(first, line))[0].rstrip("?") + "?")
        words = _stems(re.sub(r"(?:'s|\u2019s)\b", "", subject)) - _GENERAL - _stems("India India's Indian the industry industries sector sectors companies")
        clause = re.split(r";\s|,\s(?:but|and)\s", lead_sentence)[0]
        where = _stems(f"{clause} {_heading(piece.get('source') or '')} {_page(piece)}")
        if words and not words <= where:
            return False                                          # a section's line on another subject: XIM-22's seafood, BNK-13's repo rate
        asked = _stems(first) - _GENERAL - _stems("India India's Indian which what how")
        if not words and asked and not _HOW_MANY.search(first) and len(asked & (where | _stems(lead_sentence))) * 2 < len(asked):
            return False                                          # MAC-28: ferro alloy producers for supply chains leaving China
    return True


_SHARE_ASKED = re.compile(r"\b(?:what|which) (?:share|percentage|proportion|fraction|per ?cent)\b|\bhow many\b", re.I)
_POSSESSED = re.compile(r"\b[A-Z][\w&.-]*(?:'s|\u2019s)\s(?:(?:largest|biggest|main|top|key|major|latest|own|current|five|ten|three)\s)*"
                        r"(customers|clients|suppliers|competitors|rivals|owners|shareholders|promoters|products|brands|partners|buyers|"
                        r"subsidiaries|plants|factories|executives|management|board|directors|lenders|creditors)\b")
_NOW_ASKED = re.compile(r"\b(?:today|right now|now|currently|at present|this week)\b", re.I)
_MONTH_YEAR = re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
                         r"Nov(?:ember)?|Dec(?:ember)?) (20\d\d)\b")


def _stale(line: str, date: str) -> bool:
    """Every month a line names is two months or more before its page's date: no answer to "now" (a month behind is the latest data)."""
    due = _when(date)
    months = [(int(y), ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(m[:3].lower()) + 1)
              for m, y in _MONTH_YEAR.findall(line)]
    if not due or not months or re.search(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* 20\d\d\b", line):
        return False                                              # a day named is a dated figure: it stands as dated
    newest = max(y * 12 + m for y, m in months)
    return due[0] * 12 + due[1] - newest >= 2


_LISTED = re.compile(r"\b(?:for|of|in|on|across) ((?:[A-Za-z&'-]+ ){0,2}[A-Za-z&'-]+(?:, (?:[A-Za-z&'-]+ ){0,2}[A-Za-z&'-]+){1,4},? and "
                     r"(?:[A-Za-z&'-]+ ){0,2}[A-Za-z&'-]+)\s{0,2}\?")


_HOW_MANY = re.compile(r"\bhow many ([a-z][\w -]{2,40}?|[A-Z]{2,6} [a-z][\w -]{2,30}?) (?:are|is|were|was|have|has|did|do|does|will)\b", re.I)


_INVERTED = re.compile(r"^(how(?:\s(?:much|many|far|fast|big|large|high|low|long|often|well|deep|exposed|reliable|likely|safe|risky|"
                       r"accurate|different|common|important|good|bad|strong|weak|volatile|expensive|cheap)\w*)?|why|when|where|what)\s"
                       r"(are|is|was|were|has|have|can|will|do)\s(.{3,120})$", re.I)
_PRONOUN = re.compile(r"^(they|it|them|these|those)\b", re.I)


def later_part(question: str) -> str:
    """The part a two-part question asks after its first ("How deep is China's property crisis, and how exposed are banks ...?" -> "how exposed
    are banks and local governments"), or "" for a one-part question."""
    q = " ".join(str(question or "").split()).rstrip("?").strip()
    m = re.search(r",\s(?:and|but)\s((?:how|why|when|where|what|which|who|does|do|is|are|can|will)\b.{3,160})$", q, re.I)
    return m.group(1).strip() if m else ""


_REASON_SAID = re.compile(r"\b(?:because|as a result|due to|after|on the back of|driven by|led by|helped by|thanks to|on hopes|"
                          r"the reason|reasons?)\b", re.I)
_PAST = {"fall": "fell", "rise": "rose", "beat": "beat", "cut": "cut", "hit": "hit", "lead": "led", "win": "won", "lose": "lost", "sell": "sold",
         "buy": "bought", "drop": "dropped", "slip": "slipped", "jump": "jumped", "go": "went", "do": "did"}


def _why_unanswered(question: str, later: str, shown: str) -> str:
    """A first part asking why (the coordinator's C, CTY-JP-01: "Why did Japanese stocks rally, and what are ...?") is answered only by a
    reason given; none given: "FinLit doesn't hold an answer on why Japanese stocks rallied." ("" when answered, or not such a question)."""
    if not later:
        return ""
    at = question.lower().find(later.lower()[:20])
    first = re.sub(r",?\s(?:and|but)\s?$", "", question[:at].strip().rstrip(",")) if at > 0 else ""
    m = re.match(r"^\s{0,3}why\s(did|do|does)\s(.{3,60}?)\s([a-z]+)$", first, re.I)
    if not m or _REASON_SAID.search(shown):
        return ""
    aux, who, verb = m.group(1).lower(), m.group(2), m.group(3).lower()
    if aux == "did":
        verb = _PAST.get(verb) or (verb[:-1] + "ied" if verb.endswith("y") and verb[-2:-1] not in "aeiou" else verb + ("d" if verb.endswith("e") else "ed"))
    elif aux == "does":
        verb = verb + ("es" if verb.endswith(("s", "sh", "ch", "x")) else "s")
    return f"FinLit doesn't hold an answer on why {who} {verb}."


_JUDGED = re.compile(r"(?:does|do|did|is|are|was|were|can|will|has|have|should)\s|how\s(?:much|many)\b|which\b[^?]{0,40}\b(?:\w+est|most|least)\b|"
                     r"what\sdoes\s(?:it|this|that|they)\ssay\b", re.I)


def _covered(part: str, question: str, shown: str) -> bool:
    first = question[:question.lower().find(part.lower()[:20])] if part.lower()[:20] in question.lower() else ""
    one = lambda ws: {w[:-2] + "y" if w.endswith("ie") else w for w in ws}                                  # noqa: E731  duties: duty
    words = one(_stems(part) - _GENERAL - _stems(first) - _stems("India India's Indian them they it this these those"))
    if not words:
        return True
    _said = one(_stems(shown))
    if not _JUDGED.match(part.strip()):
        return len(words & _said) * 2 >= len(words)                  # a plain "what is / how are / why" part: half its words said
    need = len(words) if len(words) <= 2 else len(words) - 1      # the coordinator's C: a judgement or a pick asked is held in one sentence,
    return any(len(words & one(_stems(x))) >= need for x in _sentences(shown))   # never its words scattered (CUR-17, CTY-EU-01, CTY-US-03)


def _same_words(a: str, b: str) -> bool:
    """Two questions in the same words, case and spacing aside. Pure."""
    return bool(a) and " ".join(str(a).split()).lower().rstrip("?") == " ".join(str(b or "").split()).lower().rstrip("?")


def _branch_on() -> bool:
    from .ladder import branch_rules
    return branch_rules()


SECOND_PART = "FinLit doesn't hold an answer on the second part of this question."
_COST_WORDS = frozenset({"pay", "paid", "payin", "charg", "cost", "costs", "fee", "fees", "levy", "levie", "deduc"})
_PART_STOP = frozenset({"when", "what", "why", "how", "who", "where", "which", "do", "does", "did", "i", "my", "me", "it", "its", "they",
                        "them", "is", "are", "can", "should", "will", "the", "a", "an", "and", "of", "to", "on", "in", "for", "be"})


def rest_line(rest: str, subject: str, meaning: str) -> str:
    """The line for the second part of "What is X and ...?" under X's meaning (the coordinator, 30 Dec 2026, point 5): "" when its subject words
    stand in the meaning led ("when do i pay it" under Exit load's "a fee ... if you sell units within a stated period": a fee is paid), else
    "FinLit doesn't hold an answer on the second part of this question." (never a clause quoted back half-turned). Pure: tested."""
    from .faqlead import _GENERAL, _stems
    words = {w for w in _stems(" ".join(x for x in re.findall(r"[A-Za-z][A-Za-z'-]{0,30}", str(rest or "")) if x.lower() not in _PART_STOP))}
    words -= _GENERAL | _stems(subject)
    if re.search(r"\bone\s{0,2}\??$", str(rest or ""), re.I):
        words.discard("one")                              # "how do I open one": the thing itself
    said = _stems(meaning)
    said |= {w for w in words if len(w) >= 4 and any(x.startswith(w) for x in said)}     # "open" in "opened"
    good = re.match(r"^\s{0,3}what level of it counts as good(?P<y>[^?]{0,60})", str(rest or ""), re.I)
    if good:                                          # no good level is held (the coordinator, 30 Dec 2026, 12:09 IST, point 4)
        name = re.sub(r"\s*\([^()]*\)\s*$", "", str(subject or "")).strip()
        name = name if re.search(r"[A-Z]{2}", name) else name[:1].lower() + name[1:]
        return f"FinLit doesn't hold what level of {name} counts as good{good.group('y').rstrip()}."
    if _HOW_WORKED.match(str(rest or "")):
        return "" if _FORMULA_SAID.search(str(meaning or "")) else SECOND_PART      # "how is it calculated": a formula or a worked figure (point B)
    if _HOW_MUCH.match(str(rest or "")):
        return "" if _PRICED.search(str(meaning or "")) else SECOND_PART      # "how much": an amount, in rupees or a rate
    if words and all(w in said or (w in _COST_WORDS and said & _COST_WORDS) for w in words):
        return ""
    return SECOND_PART


_HOW_WORKED = re.compile(r"^\s{0,3}how (?:is|are|do you|does one|can i|do i|to)\s(?:it |they |this |that |one |its value )?(?:calculated|computed|"
                         r"worked out|measured|arrived at|derived|calculate|compute|work out|measure|set|fixed|decided)\b", re.I)
_HOW_MUCH = re.compile(r"^\s{0,3}how much\b", re.I)
_FORMULA_SAID = re.compile(r"[\u00f7\u00d7=]|\b(?:divided by|minus|multiplied by|times|less|plus|subtract\w{0,3}|for example|example|worked)\b", re.I)
_PRICED = re.compile(r"[\u20b9%]|\b(?:rs\.?|inr) ?\d|\d ?(?:per ?cent|percent|bps|basis points)\b", re.I)


_ASKED_WORD = re.compile(r"^\s{0,3}what (?:is|are) (?:an? |the )?([A-Za-z][A-Za-z0-9&.-]{0,20}(?: [A-Za-z0-9&.-]{1,20}){0,3}?)\s{0,2}(?:,|\?|$| and )", re.I)


def _bigger_entry(question: str, piece: Dict[str, Any]) -> bool:
    """A Glossary entry that only lists the word asked inside its brackets ("Trading charges (brokerage, STT, ...)" for "What is STT ...?") is
    not that word's meaning, where a Learn row asks of the word itself (the coordinator, 30 Dec 2026, point C). Explained answers on."""
    from .cards import listed_inside
    m = _ASKED_WORD.match(str(question or ""))
    name = re.sub(r"^FinLit Glossary:\s{0,3}", "", str(piece.get("source") or ""))
    if not m or not str(piece.get("source") or "").startswith("FinLit Glossary"):
        return False
    return listed_inside(m.group(1), {"term": name})


def rest_row(rest: str, word: str) -> Optional[Tuple[str, str, str, str, str]]:
    """The Learn row that holds the second part of "What is X and ...?", asked with X in place of its pronoun ("how is it calculated" ->
    "how is NAV calculated?"), by the asked-as layer's word matching: (page title, path, date, the row's question, its answer), or None. Never
    a Glossary row: the meaning already leads (the coordinator, 30 Dec 2026, point B). Pure over the data files: tested."""
    from .askedas import GLOSSARY, find
    from .wholeanswer import held_answer
    w = " ".join(str(word or "").split())
    r = " ".join(str(rest or "").split()).rstrip("?")
    if not w or not r:
        return None
    asked = re.sub(r"\b(?:it|them|they)\b", w, r, count=1)
    asked = re.sub(r"\b(?:one)\b(?=\s*$)", "a " + w, asked, count=1) if asked == r else asked     # "how do I open one"
    got = find(asked + "?")
    if not got and _HOW_WORKED.match(r):
        got = find(f"how is {w} calculated?")             # "how is it worked out", "how is it measured": the row on how it is worked out
    if not got or got[0] == GLOSSARY or got[0].startswith(GLOSSARY + ":"):
        return None
    return held_answer(got[1])


def part_line(part: str, question: str) -> str:
    """ "FinLit doesn't hold an answer on how reliable the figures are." for a part not held, in reported form, its pronoun naming the
    question's subject; a part that doesn't turn plainly is not quoted back: "FinLit doesn't hold an answer to the other part asked." """
    p = " ".join(str(part or "").split()).rstrip("?").strip()
    p = p[:1].lower() + p[1:]
    named = subject_of(re.split(r",\s(?:and|but)\s", question)[0].rstrip("?") + "?")
    if named:                                                       # "why do companies use it" -> "... use a QIP"; "from them" -> the Magnificent Seven
        p = re.sub(r"(?<=\s)(?:it|them)\b(?!\s(?:is|are|was|were)\b)", named, p, count=1)
    m = _INVERTED.match(p)
    if m:
        wh, aux, rest = m.group(1), m.group(2).lower(), m.group(3)
        subject = subject_of(re.split(r",\s(?:and|but)\s", question)[0].rstrip("?") + "?")
        pro = _PRONOUN.match(rest)
        if pro and subject:
            rest = subject + rest[pro.end():]
            head, _, tail = rest.partition(subject)
            p = f"{wh} {subject} {aux} {tail.strip()}".strip() if aux != "do" else f"{wh} {subject} {tail.strip()}".strip()
        elif aux == "do" and not pro:
            p = f"{wh} {rest}"                                      # "why do companies use it ..." -> "why companies use it ..."
        elif named and rest.lower().startswith(named.lower() + " ") and _branch_on():
            p = f"{wh} {named} {aux} {rest[len(named):].strip()}"   # "why is it riskier" -> "why a sector fund is riskier" (explained answers)
        elif not pro and not re.search(r"\b(?:in|on|by|from|to|with|for|of|after|before|\w+ed|\w+ing)\b", rest):
            p = f"{wh} {rest} {aux}"                                # "how reliable are the figures" -> "how reliable the figures are"
        else:
            p = ""
    elif _PRONOUN.search(p) or re.search(r"\b(?:them|it|they)\b", p) or re.match(r"(?:does|do|did|is|are|was|were|can|will|has|have)\b", p) \
            or re.match(r"(?:why|how|what|when|where|which|who)\s(?:does|do|did|is|are|was|were|can|will|has|have)\b", p):
        p = ""                                                      # a yes-or-no part ("does a low NAV make a fund cheap") isn't turned
    return f"FinLit doesn't hold an answer on {p}." if p else "FinLit doesn't hold an answer to the other part asked."


def missing_count(question: str, said: str) -> str:
    """The things a question asks the number of when the document never names them (MFD-29: "How many SIP accounts are active ...?" answered
    with the monthly SIP flow): "SIP accounts", else ""."""
    m = _HOW_MANY.search(" ".join(str(question or "").split()))
    if not m:
        return ""
    words = _stems(m.group(1)) - _GENERAL
    return m.group(1).strip() if words and not words <= _stems(said) else ""


def missing_parts(question: str, said: str) -> str:
    """The things a question lists that the document does not speak of (the coordinator, 27 Dec 2026: "the FDI caps for insurance, defence and
    banking" answered for insurance only names the two missing parts): "defence and banking", or "" when it speaks of all, or of none."""
    m = _LISTED.search(" ".join(str(question or "").split()))
    if not m:
        return ""
    items = [x.strip() for x in re.split(r",\s{0,2}(?:and\s)?|\sand\s", m.group(1)) if x.strip()]
    held = _stems(said)
    gone = [x for x in items if not (_stems(x) & held)]
    if not gone or len(gone) == len(items):
        return ""
    return gone[0] if len(gone) == 1 else ", ".join(gone[:-1]) + " and " + gone[-1]


_YES_NO_ASKED = re.compile(r"(?:is|are|am|do|does|did|can|could|will|would|should|shall|has|have|had|was|were|may|might|must)\b", re.I)


_IT_HELD = re.compile(r"\b((?:do|does|did) not (?:measure|show|track|record|hold|split|give|say))\s(it|them)\b(?=[:;,.])")


def _its_subject(line: str, held: str) -> str:
    """ "FinLit's sources do not measure it: ..." names what it is, from the FAQ's own question (XIM-25: the "China plus one" shift)."""
    m = _IT_HELD.search(line)
    if not m:
        return line
    subject = subject_of(held) if held.endswith("?") else ""
    return line[:m.start(2)] + subject + line[m.end(2):] if subject else line


def _whole(text: str) -> str:
    """A piece cut off mid-sentence ("... From 1 Feb 2025, an option….") keeps its whole sentences only; nothing is added or changed."""
    if not re.search(r"(?:\u2026|\.\.\.)\.?$", text.rstrip()):
        return text
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s[A-Z(\u20b9$0-9])", text)]            # one blank: linear (CodeQL)
    return text[:ends[-1]] if ends else ""


def _whole_qa(piece: Dict[str, Any]) -> Dict[str, Any]:
    qa = piece.get("qa")
    if not isinstance(qa, list):
        return piece
    kept = [{**x, "a": _whole(str(x.get("a") or ""))} if isinstance(x, dict) and "a" in x else x for x in qa]
    return {**piece, "qa": [x for x in kept if not isinstance(x, dict) or "a" not in x or str(x["a"]).strip()]}


def _direct(doc: Optional[Dict[str, Any]]) -> bool:
    """A document that answers outright: no closest question's frame, nothing it says it doesn't hold."""
    return doc is not None and not any(b.get("kind") == "nothold" or str(b.get("text") or "").startswith("FinLit answers this as")
                                       for b in doc.get("blocks") or [])


def _first_answers(question: str, piece: Dict[str, Any], than: int = 1) -> bool:
    """A piece whose saying sentence has a figure and answers more of the question than the lead's (TRD-20's 87.7%)."""
    ss = _sentences(_plain(piece))
    if len(ss) > 1 and re.fullmatch(r"(?:Yes|No|Mostly|Partly|Not yet|Rarely|Often)[.!]", ss[0]):
        ss = [ss[1]]                                              # "Yes. SEBI found that 87.7% ...": the sentence that says it
    return (bool(ss) and re.search(r"\d", ss[0]) is not None and _answering(question, ss[0]) >= max(2, than + 1)
            and answers_asked(question, ss[0], piece))


_BANKS = (("RBI", r"\bRBI\b|\bReserve Bank\b", r"RBI's (?:MPC|Monetary Policy Committee) meets on ([^;]+?) and announces (?:its decision )?on ([^;,.]+)"),
          ("Fed", r"\bFed\b|\bFederal Reserve\b|\bFOMC\b", r"FOMC meets on ([^;]+?) and announces on ([^;,.]+)"),
          ("ECB", r"\bECB\b", r"ECB's Governing Council meets on ([^;]+?) and announces on ([^;,.]+)"))
_WILL = re.compile(r"^(?:will|is|are|would)\b[^?]{0,60}\b(?:cut|raise|hike|hold|change|lower|ease|tighten)\b", re.I)
_EXPECT = re.compile(r"\b(?:markets?|traders?|investors?)\s(?:expect|price|see)\b", re.I)


def _decision_day(meets: str, announces: str) -> str:
    """ "26–27 Jan 2027", "27 Jan" -> "27 Jan 2027": the announcement takes its meeting's year; "the last day" is the meeting's last day."""
    year = re.search(r"\b(20\d\d)\b", meets)
    if re.search(r"last day", announces):
        m = re.search(r"(\d{1,2}) ([A-Z][a-z]{2})\w* (20\d\d)$", meets.strip())
        return f"{m.group(1)} {m.group(2)} {m.group(3)}" if m else ""
    a = announces.strip()
    if not re.fullmatch(r"\d{1,2} [A-Z][a-z]{2}\w*(?: 20\d\d)?", a):
        return ""
    return a if re.search(r"20\d\d", a) or not year else f"{a} {year.group(1)}"


def forecast(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """A forecast asked (the coordinator, 27 Dec 2026, 12:12, ruling 3): "Will the RBI cut rates at the next meeting?" is "FinLit doesn't
    forecast the RBI's next decision; the next meeting's outcome is due on 5 Feb 2027."; "How many cuts do markets expect from the Fed,
    ECB and RBI?" is "FinLit doesn't hold what markets expect from the Fed, the ECB and the RBI; the next decisions are due on ...". The
    dates only from the held calendar among the pieces; None when no central bank is asked or no date is held."""
    q = " ".join(str(question or "").split())
    asked = [(name, rx) for _, name, rx in sorted((re.search(who, q).start(), name, rx) for name, who, rx in _BANKS if re.search(who, q))]
    will, expect = _WILL.match(q), _EXPECT.search(q)
    if not asked or not (will or expect):
        return None
    for p in pieces:
        text = _plain(p) if isinstance(p, dict) else ""
        days = []
        for name, rx in asked:
            m = re.search(rx, text)
            day = _decision_day(m.group(1), m.group(2)) if m else ""
            if day:
                days.append((name, day))
        if len(days) != len(asked):
            continue
        made = _Made()
        made.question = question
        sid = made.source(p)
        if not sid:
            continue
        the = lambda n: "the " + n if n in ("Fed", "ECB", "RBI") else n          # noqa: E731
        if will and len(days) == 1:
            line = f"FinLit doesn't forecast {the(days[0][0])}'s next decision; the next meeting's outcome is due on {days[0][1]}."
        else:
            names = [the(n) for n, _ in days]
            who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            when = [f"{d} ({n})" for n, d in days]
            line = (f"FinLit doesn't hold what markets expect from {who}; the next decisions are due on "
                    + (when[0] if len(when) == 1 else ", ".join(when[:-1]) + " and " + when[-1]) + ".")
        date = str(p.get("date") or "")
        blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": made.named(line, sid, date), "sources": [sid]}]
        if made.cells:
            blocks.append({"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}." if date else "From FinLit's Learn pages."})
        blocks.append({"kind": "sources", "items": made.sources})
        doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(q), "name": q[:80]}, "private": False,
               "cells": made.cells, "blocks": blocks}
        if not D.validate(doc):
            return doc
    return None


def general(question: str, pieces: Sequence[Dict[str, Any]], followups: Sequence[str] = (), other_company: bool = False,
            _second: bool = False) -> Optional[Dict[str, Any]]:
    """The answer document (_general), never one that says "not held" over a piece of the reply that holds the asked subject with a figure or
    a date (the coordinator, 28 Dec 2026, #2873 review, point 2, rule i): then None, and the composed text, which leads with it, stands."""
    doc = _general(question, pieces, followups, other_company, _second)
    if doc is not None and _example_of_another(question, pieces) and not _meaning_leads(doc, pieces):
        return None                       # rule F: the Glossary's meaning leads the text; another question's worked figure is no example of it
    row_led = any(_row_first_lead(question, p) for p in pieces[:1] if isinstance(p, dict))     # the held row asked leads (askedas.row_first)
    if doc is not None and _two_compared(question) and not _lead_names_both(question, pieces) and not row_led:
        side = meanings_document(question)
        if side is not None and any(b.get("kind") == "nothold" for b in side.get("blocks") or []):
            return None                   # "Rights issue vs bonus issue?": both meanings side by side (meanings_instead), never a line on one side (#2900)
    if doc is not None and _lead_is_another_thing(question, pieces):
        made = meanings_document(question)
        if made is not None:
            return made                   # "What is the coupon of a bond?": the Glossary's meaning, never a yield sum (#2900)
    if (doc is not None and _NOW_LEVEL.search(question or "") and not re.search(r",\s|;\s|\band\s(?:what|how|why|which|is|are|does|do|did)\b", question or "", re.I)
            and not _line_one_figure(doc) and held_piece(question, pieces)):
        return None                       # rule iv: "What is X now?" takes the held level before the meaning (#2873 point F)
    if doc is not None and _meaning_then_figures(question, doc, pieces):
        return None                       # #2900 i: "What is NPA in banking?": the meaning leads the text, then the figures, never "beyond this meaning"
    if doc is not None and _says_not_held(doc) and not RANKING.search(question) and held_piece(question, pieces):
        return None                       # a ranking asked is held only as a ranking: its own rule (ranking_line) stands
    if doc is not None and _drops_asked_part(question, doc, pieces):
        return None                       # #2900 (29 Dec, points 2 and 5): the second part's line, or the meaning after a level, stands in the text
    if doc is not None:
        doc = _shown_not_unheld(question, doc)
    return _whole_held(question, doc, pieces)


def _whole_held(question: str, doc: Optional[Dict[str, Any]], pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """With the explained answers on: a reply whose line one is a Learn FAQ row's first sentence shows the rest of the row's held answer
    (wholeanswer; the coordinator, 30 Dec 2026). Never fails the reply: any trouble leaves the document as it was."""
    from .ladder import branch_rules as _rules
    if doc is None or not _rules():
        return doc
    lead = next((p for p in pieces or [] if isinstance(p, dict) and p.get("role") == "lead" and p.get("kind") == "faq"), None)
    row = _pair_q(lead) if lead else ""
    if not row:
        return doc
    try:
        from . import wholeanswer
        return wholeanswer.extend(doc, question, lead, row)
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger(__name__).warning("ask: the whole held answer could not be added; the reply stands", exc_info=True)
        return doc


def _drops_asked_part(question: str, doc: Dict[str, Any], pieces: Sequence[Dict[str, Any]]) -> bool:
    """With the explained answers on: "What is the CRR and why does the RBI use it?" whose document leaves out the piece that answers the
    second part ("Why it matters: ..."), "What is India's fiscal deficit?" whose document leaves out the meaning after the level, or a
    question whose own row was found under everyday equal words (ladder.equal_row) whose document leaves that row out: True, so the composed
    text, which keeps them, stands. Pure apart from the switch and the pack."""
    from .ladder import _TWO_PARTS, branch_rules, level_row
    if not branch_rules():
        return False
    told = " ".join(str(v) for b in doc.get("blocks") or [] for v in (b.get("text"), b.get("term"), b.get("detail")) if v)
    def shown(p: Dict[str, Any]) -> bool:
        words = str(p.get("text") or "").split(": ", 1)[-1][:60]
        return bool(words) and words in told
    said = lambda p: re.sub(r"^\*\*[^*]{1,300}\*\*", "", str(p.get("text") or "")).strip()[:40]          # noqa: E731
    if any(_row_first_lead(question, p) and said(p) and said(p) in told for p in pieces[:1] if isinstance(p, dict)):
        return False              # the held row asked leads: it answers both parts (askedas.row_first; the coordinator, 30 Dec 2026)
    if _TWO_PARTS.match(" ".join(str(question or "").split())) or level_row(question):
        if any(p.get("kind") == "definition" and not shown(p) for p in pieces if isinstance(p, dict)):
            return True
    from .ladder import equal_row, faq_question_of
    row = faq_question_of(next(iter(equal_row(question)[1:]), "")) or ""
    if row:                       # the row asked under everyday equal words ("Is the Nifty overvalued?"), left out: the composed text stands
        lead = f"**{row}**"
        return any(p.get("kind") == "faq" and str(p.get("text") or "").startswith(lead) and not shown(p) for p in pieces if isinstance(p, dict))
    return False


def _meaning_then_figures(question: str, doc: Dict[str, Any], pieces: Sequence[Dict[str, Any]]) -> bool:
    """For "What is X in Y?" whose meaning the Glossary gives in that context (ladder.meaning_in_context_leads), a document that says a part
    is not held while a piece of the reply holds a figure on X: the text, meaning then figures, stands instead. Pure apart from the Glossary."""
    from .ladder import _term_in_context, asked_x_on_y
    xy = asked_x_on_y(question)
    if not xy or _term_in_context(f"{xy[0]} in {xy[1]}") is None:
        return False
    if not (_says_not_held(doc) or any(b.get("kind") == "nothold" for b in doc.get("blocks") or [])):
        return False
    x = xy[0].lower()
    return any(isinstance(p, dict) and p.get("kind") != "definition" and x in str(p.get("text") or "").lower()
               and re.search(r"\d", str(p.get("text") or "")) for p in pieces)


def _shown_not_unheld(question: str, doc: Dict[str, Any]) -> Dict[str, Any]:
    """The coordinator (28 Dec 2026, #2873 review, point 2 b): a document never says a part is not held when its own other blocks show that
    part with a figure or a date ("the next RBI meeting": the What to watch next block's 5 Feb). The part is the one the "nothold" block
    names ("an answer on X"), or each later clause for "the other part asked" and "the rest". Pure: tested."""
    blocks = list(doc.get("blocks") or [])
    gone = []
    for b in blocks:
        said = str(b.get("text") or "")
        if b.get("kind") != "nothold" or not said.startswith("FinLit doesn't hold"):
            continue
        m = re.match(r"^FinLit doesn't hold an answer on (.{2,200}?)\.$", said)
        parts = [m.group(1)] if m else ([c.strip(" ,") for c in _FIRST_CLAUSE.split(" ".join(question.split()))[1:] if c.strip(" ?.,")]
                                        if re.search(r"the other part asked|the rest of this question", said) else [])
        shown = D.to_text({**doc, "blocks": [x for x in blocks if x is not b and x.get("kind") not in ("sources", "scope")]})
        if parts and all(_holds_part(c.rstrip("?") + "?", shown, "") for c in parts):
            gone.append(b)
    return {**doc, "blocks": [x for x in blocks if not any(x is g for g in gone)]} if gone else doc


def _holds_part(part: str, text: str, source: str) -> bool:
    """Whether a piece holds a later part asked, with a figure or a date, and every one of the part's own words but one in four (stricter
    than held_score alone: "does it predict exchange rates?" is not held by a line on the rupee's level). Pure."""
    asked = asked_words_of(part)
    need = len(asked) - len(asked) // 4
    return any(held_score(part, sent, source) and asked_words_held(part, sent + " " + source) >= need     # one sentence holds it (the rule
               for sent in sentences(text, lines=True, bars=True))           # of 27 Dec: never words scattered)


def _measure_ok(question: str, p: Dict[str, Any]) -> bool:
    """Whether a piece speaks of the verb or measure the question asks (ladder.measure_rule: earns, the price, owns the most), or none is asked."""
    from .ladder import measure_rule, measure_said
    rule = measure_rule(question)
    return rule is None or measure_said(rule, unframed(str(p.get("text") or "")))


def _measure_leads(question: str, pieces: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The coordinator (28 Dec 2026, #2873 review, point 3): when the asked verb or measure is not in the lead piece, it doesn't lead; the first
    fact or FAQ piece that holds it leads instead, or no piece does. Pure: tested."""
    out = [dict(p) for p in pieces]
    lead = next((p for p in out if p.get("role") == "lead"), None)
    if lead is None or _measure_ok(question, lead):
        return out
    instead = next((p for p in out if p is not lead and p.get("kind") in ("faq", "fact") and p.get("role") != "meaning" and _measure_ok(question, p)), None)
    several = len([c for c in _FIRST_CLAUSE.split(" ".join(str(question or "").split())) if c.strip(" ?.,")]) > 1
    if instead is None and several:
        return out                             # another clause asked: its lead stands
    lead["role"] = "context"
    if instead is not None:
        instead["role"] = "lead"
        out = [instead] + [p for p in out if p is not instead]
    return out


_EXAMPLE_ASKED = re.compile(r"^\s{0,3}(?:what\s(?:is|are)|explain|define)\s(?:an?\s|the\s)?([^?,]{2,60}?),?\s(?:explained\s)?with\s(?:an?\s)"
                            r"(?:[a-z]{2,20}\s){0,2}example\b", re.I)


def _example_of_another(question: str, pieces: Sequence[Dict[str, Any]]) -> bool:
    """Rule F (the coordinator, 28 Dec 2026, #2900): "What is free cash flow, with an example?" asks what the term is. When the Glossary's
    meaning is among the pieces and the lead is an FAQ written for another question ("How does a discounted cash flow model work?"), that
    FAQ's worked figure is a growth path of its own, never an example of the term: the meaning leads (the composed text), not the FAQ. Pure."""
    if not _EXAMPLE_ASKED.match(question or ""):
        return False
    meaning = any(isinstance(p, dict) and (p.get("role") == "meaning" or p.get("kind") == "definition") for p in pieces or [])
    lead = next((p for p in pieces or [] if isinstance(p, dict) and p.get("role") == "lead"), None)
    return bool(meaning and lead is not None and lead.get("kind") == "faq" and faq_lead(question, lead)[0] != "straight")


def _two_compared(question: str) -> bool:
    """Whether the question sets two Glossary terms side by side (the card's own finder). Pure apart from the Glossary."""
    try:
        from . import cards as _cards
        return bool(_cards.two_terms(question or ""))
    except Exception:  # noqa: BLE001
        return False


def _lead_names_both(question: str, pieces: Sequence[Dict[str, Any]]) -> bool:
    """Whether the lead piece's first sentence names both things compared (a comparison in its own words stands). Pure apart from the
    Glossary."""
    from . import cards as _cards
    pair = _cards.two_terms(question or "") or ()
    lead = next((p for p in pieces or [] if isinstance(p, dict) and p.get("role") == "lead"), None)
    if lead is None or len(pair) < 2:
        return True
    first = re.sub(r"^\*\*[^*]{1,300}\*\*\s*", "", str(lead.get("text") or ""))
    first = (_sentences(first) or [""])[0].lower()
    return all(_bare_name(str(t.get("term") or "")).lower() in first or str(t.get("term") or "").lower() in first for t in pair)


def _lead_is_another_thing(question: str, pieces: Sequence[Dict[str, Any]]) -> bool:
    """A plain "What is X?" whose X is a Glossary term (the card's own finder), when the lead piece is no Glossary meaning and neither its
    first sentence nor its own question's head names X: the lead is about another thing ("What is the yield to maturity of a bond priced
    at 98 with a 7% coupon?" for "What is the coupon of a bond?"). Pure apart from the Glossary: tested."""
    if not re.match(r"^\s{0,3}(?:what\s(?:is|are)|what\sdoes\s.{1,60}\smean\b)", question or "", re.I) or RANKING.search(question or ""):
        return False
    try:
        from . import cards as _cards
        from .asksubject import head_noun
        term = _cards.define_term(question or "")
    except Exception:  # noqa: BLE001
        return False
    lead = next((p for p in pieces or [] if isinstance(p, dict) and p.get("role") == "lead"), None)
    if not term or lead is None or lead.get("role") == "meaning" or lead.get("kind") == "definition":
        return False
    names = [str(term.get("term") or "")] + [str(a) for a in term.get("aliases") or []]
    stems = {w.lower().rstrip("s")[:5] for n in names for w in re.findall(r"[A-Za-z][A-Za-z&/-]{1,30}", re.sub(r"\([^)]{0,80}\)", " ", n))
             if w.lower() not in _GENERAL and len(w) >= 3 or w.isupper()}
    text = str(lead.get("text") or "")
    first = (_sentences(text) or [""])[0]
    has = lambda t: bool(stems & {w.lower().rstrip("s")[:5] for w in re.findall(r"[A-Za-z][A-Za-z&/-]{1,30}", t)})   # noqa: E731
    own = re.search(r"›\s([^›]{3,300}\?)\s{0,2}$", str(lead.get("source") or ""))     # "… › Questions people ask › What is …?"
    asks = str(lead.get("question") or lead.get("heading") or (own.group(1) if own else ""))
    head = head_noun(asks) if asks.endswith("?") else ""
    return not has(first) and not (head and has(head))


def _meaning_leads(doc: Dict[str, Any], pieces: Sequence[Dict[str, Any]]) -> bool:
    """Whether the document's line one already gives the Glossary's meaning (its term's words), so rule F has nothing to undo. Pure."""
    blocks = doc.get("blocks") or []
    first = D.said(blocks[0].get("text") or "", doc.get("cells") or {}) if blocks else ""
    for p in pieces or []:
        if isinstance(p, dict) and (p.get("role") == "meaning" or p.get("kind") == "definition"):
            words = re.findall(r"[a-z]{4,}", str(p.get("text") or "").lower())[:6]
            if words and sum(w in first.lower() for w in words) >= max(1, len(words) - 1):
                return True
    return False


_NOW_LEVEL = re.compile(r"\b(?:now|right now|currently|current|latest|today|at present)\b", re.I)


def _line_one_figure(doc: Dict[str, Any]) -> bool:
    """Whether the document's line one says a figure (a level, a share, an amount). Pure."""
    from .ladder import _HELD_FIGURE
    blocks = doc.get("blocks") or []
    return bool(blocks) and bool(_HELD_FIGURE.search(D.said(blocks[0].get("text") or "", doc.get("cells") or {})))


def _says_not_held(doc: Dict[str, Any]) -> bool:
    """Whether a document's first block says FinLit doesn't hold the answer, or a part of it."""
    said = str(((doc or {}).get("blocks") or [{}])[0].get("text") or "")
    return said.startswith(("FinLit doesn't hold", "FinLit does not hold")) or "FinLit doesn't hold an answer to the rest" in D.to_text(doc)


def held_piece(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The first piece of the reply, a meaning aside, with a sentence that holds the asked subject with a figure or a date (held_score); None
    when none does. Pure: tested."""
    for p in pieces or []:
        if not isinstance(p, dict) or p.get("role") == "meaning" or p.get("kind") == "definition":
            continue
        text = unframed(str(p.get("text") or ""))
        source = str(p.get("source") or "")
        asks = re.match(r"^\*\*([^*]{3,300}\?)\*\*", text) or re.search(r"›\s([^›]{3,300}\?)(?:\s·[^›]*)?$", source)
        faq = bool(asks) and _faq_names_it(question, asks.group(1))
        if not re.match(r"^\s{0,3}FinLit (?:doesn't|does not) hold\b", text) and held_score(question, text, source, faq):
            return p
    return None


def _faq_names_it(question: str, asks: str) -> bool:
    """An FAQ whose own question holds the asked head noun, or, when the question has none ("What does a rate cut do to my home loan
    EMI?"), every asked word but one in three: its answer explains it, figure or not (the same waiver as ladder.held_answer's)."""
    from .asksubject import head_noun, holds_head
    head = head_noun(question)
    return holds_head(asks, head) if head else asked_words_in(question, asks.replace("-", " "))


def held_score(question: str, text: str, source: str = "", faq: bool = False) -> int:
    """How well a text holds what was asked (the coordinator, 28 Dec 2026, #2873 review, point 2): its best sentence that holds a figure or a
    date (any sentence of an FAQ answer, faq), with the source's words, speaks of the question's whole subject (asksubject), holds its head
    noun and the question's own words (asked_words_in); the score is how many asked words it holds, 0 when no sentence does. Pure: tested."""
    from .asksubject import head_noun, holds_head, speaks_of, subject
    from .ladder import _HELD_FIGURE
    subj = subject(question)
    if not subj:
        return 0
    whole = type(subj)(subj.words, False, subj.also)
    head = head_noun(question)
    best = 0
    for sent in sentences(text):
        said = sent + " " + source
        if (faq or _near_head(sent, head)) and speaks_of(said, whole) and (not head or holds_head(said, head)) and asked_words_in(question, said):
            best = max(best, asked_words_held(question, said))
    return best


def _near_head(sent: str, head: str) -> bool:
    """Whether a sentence holds a figure or a date, within 120 characters of the asked head noun, when one is asked ("capped ... from 2.10%",
    never "₹50 lakh" said of a PMS's minimum in a sentence that ends on the cap). Pure."""
    from .asksubject import holds_head
    from .ladder import _HELD_FIGURE
    figs = [m.start() for m in _HELD_FIGURE.finditer(sent)]
    if not figs:
        return False
    if not head:
        return True
    at = [m.start() for m in re.finditer(r"[A-Za-z][A-Za-z-]{1,30}", sent) if holds_head(m.group(0), head)]
    return any(abs(f - a) <= 120 for f in figs for a in at)


def asked_words_in(question: str, text: str) -> bool:
    """Whether a text holds the question's own words, general words aside, all but one in three at most (at least one may be missing): "What
    happens to my mutual fund if the fund house shuts down?" is not held by a line on perpetual bonds that names mutual funds. Pure: tested."""
    from .asksubject import holds_head
    asked = asked_words_of(question)
    missing = [w for w in asked if not holds_head(text, w)]
    return len(missing) <= max(1, (len(asked) + 1) // 3)


def asked_words_of(question: str) -> set:
    """The question's own words, lower case: general words, question words and the asker's own ("my", "I") aside."""
    from .asksubject import GENERAL, words
    from .ladder import _CLAUSE_STOP
    return {w.lower() for w in words(question) if w.lower() not in GENERAL and w.lower() not in _CLAUSE_STOP and not w.isdigit()
            and w.lower() not in ("my", "me", "i", "mine", "your", "if", "should")}


def asked_words_held(question: str, text: str) -> int:
    """How many of the question's own words (asked_words_of) a text holds."""
    from .asksubject import holds_head
    return sum(1 for w in asked_words_of(question) if holds_head(text, w))


def _general(question: str, pieces: Sequence[Dict[str, Any]], followups: Sequence[str] = (), other_company: bool = False,
             _second: bool = False) -> Optional[Dict[str, Any]]:
    """The answer document, or None: no lead piece, a lead with no sentence that answers within 45 words, a page with no link of its own, or a
    document the check refuses. The caller then keeps the composed text answer."""
    if one_company_unnamed(question):
        return None                                               # which company? FinLit asks; no document leads with another one
    told = forecast(question, pieces or [])
    if told is not None:
        return told                                               # CBK-04, MAC-17: no forecast; the next decisions' dates, from the held calendar
    pieces = [_dated(_whole_qa({**p, "text": _whole(unframed(str(p.get("text") or "")))})) for p in pieces or [] if isinstance(p, dict)
              and _whole(unframed(str(p.get("text") or ""))).strip()]
    pieces = [{**p, "text": no_heading(p["text"], p)} if p.get("kind") == "fact" and p is not None else p for p in pieces]
    pieces = [p for p in pieces if str(p.get("text") or "").strip()]        # "Fintech, growth drivers: UPI ..." reads "UPI ..." (point 6)
    pieces = _measure_leads(question, pieces)
    lead = next((p for p in pieces if p.get("role") == "lead"), None)
    own = next((p for p in pieces if p is not lead and faq_lead(question, p)[0] == "straight"), None)
    if own is not None and (lead is None or faq_lead(question, lead)[0] != "straight"):
        lead = own                    # the coordinator, 27 Dec 2026: the FAQ that answers every part asked leads, before a definition
    if not _second and lead is not None and lead.get("kind") == "faq" and not RANKING.search(question) and faq_lead(question, lead)[0] != "straight":
        mine = max([_answering(question, x) for x in _sentences(_plain(lead))[:2]] or [0])
        for alt in (p for p in pieces if p is not lead and p.get("kind") in ("faq", "fact") and _measure_ok(question, p)
                    and _first_answers(question, p, mine)):
            doc = general(question, [{**alt, "role": "lead"}, *[{**p, "role": "context"} for p in pieces if p is not alt]], followups,
                          other_company, _second=True)     # TRD-20: the pair that holds the share asked leads, before a closest question
            if _direct(doc):
                return doc
    first = lead
    if lead is not None and lead.get("kind") == "faq":
        asked = _asked_pair(question, lead)
        pieces = [asked if p is lead else p for p in pieces] if asked else pieces
        lead = asked
    from .ladder import branch_rules as _rules, which_unanswered
    if lead is not None and _rules() and which_unanswered(question, str(lead.get("text") or "")):
        return honest(question, [])                               # #2900 B3: "Which countries ...?" and no row names them: not held
    if lead is None or not (_answers(question, lead) or _row_first_lead(question, lead)):
        # an FAQ about a company the member did not name never leads (B7's company_faq_lead, the caller's, on the gateway's company list)
        return closest(question, pieces) or (None if other_company else
                                             (None if RANKING.search(question) and _MEANING_PAIR.match(_pair_q(first)) else neighbour(question, first))
                                             or not_held(question, pieces)
                                             or refused(question, pieces))   # MFD-07, ALT-02
    made = _Made()
    made.question = question
    sid = made.source(lead)
    line, rest = _line_one(lead, question)
    rest = _own_pair(rest)
    line, rest = _figures_in_line_one(line, rest)
    worked = None
    if line and _formula_like(line) and _calculation_asked(question):  # a calculation: the result leads, the formula follows under "How it's worked out" (the coordinator)
        worked = _worked(rest, [p for p in pieces if p is not lead and _same_page(p, lead)])
        if worked is not None:
            formula, line = line, worked[0]
            rest = [x for x in rest if x != line]
    if line:
        line = no_heading(line, lead)                             # "Finance, policy and regulation: ..." is no line one (the coordinator)
        held = str(lead.get("asked") or "") or _heading(lead.get("source") or "")
        line = _with_subject(line, held, question)
        line = answer_line(line, held, question) if held.endswith("?") else line    # They, It, Its ... take the FAQ's own subject, or no document
        said = _sentences(line) if line else []
        if len(line.split()) > LINE_ONE and len(said) > 1:      # B7: the subject put in front took a joined line past the check's 45 words
            line, rest = said[0], said[1:] + list(rest)        # (CMD-12): the joined sentence goes back to the rest
        line = _with_period(line, held) if line else line
        if len(line.split()) > LINE_ONE and worked is None:      # the answering sentence joined made line one too long: the first stands
            line, rest = _line_one(lead)
            rest = _own_pair(rest)
            line = _with_subject(line, held)
            line = answer_line(line, held) if held.endswith("?") else line
            line = _with_period(line, held) if line else line
    line = yours(crore(line), question, str(lead.get("asked") or "")) if line else line   # "You still own them" -> "your shares"
    line = _its_subject(line, str(lead.get("asked") or "") or _heading(lead.get("source") or "")) if line else line
    if line and not _YES_NO_ASKED.match(question.strip()):
        line = re.sub(r"^(?:Yes|No)[.,!]\s(?=\S)", "", line)  # "Yes." answers another question's yes or no, never "what share" (TRD-20)
        line = line[:1].upper() + line[1:]
    if line and not lead.get("asked") and not answers_asked(question, line, lead):   # a straight FAQ asks the same question already
        if not _second:                                           # TRD-20: the context pair that holds the share asked leads instead
            for alt in (p for p in pieces if p is not first and p.get("kind") in ("faq", "fact") and _measure_ok(question, p)
                        and _first_answers(question, p, _answering(question, line))):
                doc = general(question, [{**alt, "role": "lead"}, *[{**p, "role": "context"} for p in pieces if p is not alt]], followups,
                              other_company, _second=True)
                if _direct(doc):
                    return doc
        doc = closest(question, pieces) or not_held(question, pieces) or refused(question, pieces)   # another subject or measure leads
        said = str(((doc or {}).get("blocks") or [{}])[0].get("text") or "")
        if said.startswith("FinLit doesn't hold") and _fact_on_the_question(question, lead):
            return None               # run 8 (FIS-07): the text's own lead holds the figure asked; never "not held" over it
        return doc
    if not sid or not line:
        return None
    line = _together(line, question)                              # M6-6: the group together, never bank by bank
    made.fresh([line])
    rest = made.fresh(rest)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": made.named(line, sid, str(lead.get("date") or "")), "sources": [sid]}]
    if D.CAUSAL.search(line):         # a cause in line one: only the page's own sentence, quoted from the page (answerdoc's rule, a5a7f74ac)
        blocks[0]["quoted"] = {"source": sid, "text": _plain(lead)}
    own_row = _rules() and _same_words(_pair_q(first), question)   # a row asked word for word answers all of itself (#2900, asked-as)
    rest_asked = _part_not_held(question, lead) if not own_row else ""
    if rest_asked:                                               # the coordinator (27 Dec 2026, 1a and 3): the next line, never the question quoted
        blocks.append({"kind": "nothold", "text": part_line(rest_asked, question)})
    if worked is not None:
        wsid = made.source(worked[1]) if worked[1] is not None else sid
        blocks.append({"kind": "definition", "term": "How it's worked out", "text": made.named(formula, wsid or sid, str(lead.get("date") or "")),
                       "source": wsid or sid})
    others = [p for p in pieces if p is not lead and p.get("kind") != "faq"       # another question's pair never stands as a block, and a
              and not _CUT_OFF.search(str(p.get("text") or ""))]                    # piece cut off in the middle is left out, not the document
    if worked is not None and worked[1] is not None:
        others = [p for p in others if p is not worked[1]]
    said_above = " ".join([line, *rest])
    look = next((p for p in others if p.get("kind") == "table" and _about(question, p) and _table_subject(question, p) and made.source(p)), None)
    others = [p for p in others if p.get("kind") != "table" or p is look]       # a table not about the question is left out, not read as words
    defs = [p for p in others if p.get("kind") in ("definition", "formula") and p is not look and not _repeats(p, said_above, question, lead)
            and not _bigger_entry(question, p)]
    others = [p for p in others if p.get("kind") not in ("definition", "formula") or p in defs[:1]]
    if rest:                                                     # the lead's own further sentences: read first, under its heading
        example = re.search(r"\bexample\b", question, re.I) and any(_WORKED.search(x) for x in rest)
        b = _read(lead, rest, made, sid, "An example" if example else "What it means")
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
        term = _heading(p.get("source") or "")
        if term.rstrip().endswith("?"):         # a heading that asks is no term (B7, FIS-10): a worked figure under it is the page's example
            term = "A worked example" if _WORKED.search(text) else "How it is worked out" if formula else ""
        if not term:
            continue
        block = {"kind": "definition", "term": made.named(term, s, date), "text": made.named(text, s, date), "source": s}
        if formula:
            block["formula"] = made.named(formula, s, date)
        if D.words_in(block["text"], made.cells) + D.words_in(block.get("formula", ""), made.cells) <= 120:
            blocks.append(block)
    table = _table(asked_rows(question, look), made, made.source(look) or "") if look is not None else None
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
    shown = " ".join([line, *rest, said_above])
    later = later_part(question)
    alone = not any(b["kind"] in ("howtoread", "table", "definition", "keyfigures", "twosides", "bridge") for b in blocks)
    reason = re.match(r"why\b", later or "", re.I) is not None    # a reason asked is answered only by a reason given (DEA-16)
    judged = _JUDGED.match((later or "").strip()) is not None     # the coordinator's C: a judgement or a pick asked is never left silent
    why_first = _why_unanswered(question, later, shown)
    if why_first and not any(b["kind"] == "nothold" for b in blocks):
        blocks.append({"kind": "nothold", "text": why_first})     # CTY-JP-01: why Japanese stocks rallied, not held
    if later and not own_row and (alone or reason or judged) and not any(b["kind"] == "nothold" for b in blocks) and not _covered(later, question, shown):
        blocks.append({"kind": "nothold", "text": part_line(later, question)})     # DEA-16: why a QIP and not a rights issue, not held
    gone, count = missing_parts(question, shown), missing_count(question, shown)
    if gone or count:                                            # REG-12: three sectors asked, one held; the two others named, never left silent
        said = f"FinLit doesn't hold an answer for {gone}." if gone else f"FinLit doesn't hold the number of {count}."   # MFD-29: SIP accounts
        joined = line.rstrip(".") + "; " + said[:1].lower() + said[1:] if said.startswith("FinLit") else ""
        if joined and D.words_in(joined, {}) <= LINE_ONE and blocks[0]["kind"] == "verdict":
            blocks[0] = {**blocks[0], "text": blocks[0]["text"].rstrip(".") + "; " + said}    # the coordinator's B: line one names what isn't held
        else:
            blocks.append({"kind": "nothold", "text": said})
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


_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_YEAR = re.compile(r"\b(20\d\d)(?:-(\d\d))?\b")


def _when(label: str) -> Optional[Tuple[int, int, int]]:
    """A row's period as (year, end month, months spanned), or None when the label is no period: "Nov 2026" (2026, 11, 1), "Jul–Sep 2026"
    (2026, 9, 3), "Q1 2027-28" and "2026-27 (full year)" by the Indian year (Apr to Mar)."""
    low = label.lower()
    y = _YEAR.search(low)
    if not y:
        return None
    year = int(y.group(1))
    months = [_MON[m] for m in re.findall(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", low)]
    q = re.search(r"\bq([1-4])\b", low)
    if months:
        end = months[-1]
        span = (end - months[0]) % 12 + 1 if len(months) > 1 else 1
        return year, end, span
    if q and y.group(2):                                          # an Indian-year quarter: Q1 is Apr to Jun of its first year
        k = int(q.group(1))
        return (year, 3 * k + 3, 3) if k < 4 else (year + 1, 3, 3)
    if y.group(2):
        return year + 1, 3, 12
    return year, 12, 12


def _period_only(label: str) -> bool:
    """A label that is a period and nothing else: "2026", "Nov 2026", "Q1 2027-28", "2026-27 (full year)"; not "Apr–Oct 2026, US$ mn"."""
    rest = re.sub(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\bq[1-4]\b|\bfy\b|\bfull year\b|\b20\d\d(?:-\d\d)?\b", " ",
                  label.lower())
    return _when(label) is not None and not re.search(r"[a-z0-9]", rest)


def _figure(text: str) -> bool:
    """A cell that is one figure: a number with its unit, a few words at most ("₹2.17 lakh Cr", "+27.2%", "11.1%")."""
    return bool(re.search(r"\d", text)) and len(text.split()) <= 4 and not re.search(r"[;:]", text)


def _amount(text: str) -> Optional[float]:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    return float(m.group(0).replace(",", "")) if m else None


def _unit_of(text: str) -> str:
    """What a shown figure is counted in, its number left aside: two cells compare only when this is the same."""
    return re.sub(r"[\d,.\s≈~+]+", " ", text).strip()


def _year_before(label: str) -> str:
    return _YEAR.sub(lambda m: str(int(m.group(1)) - 1) + (f"-{int(m.group(2)) - 1:02d}" if m.group(2) else ""), label)


_BARE_NOUN = set("revenue revenues margin margins profit profits sales demand volumes prices output exports imports earnings growth costs".split())


def no_heading(line: str, piece: Dict[str, Any]) -> str:
    """Line one without the page's heading in front of it (the coordinator, 27 Dec 2026, point 5): "Finance, policy and regulation: The RBI
    raised ..." is "The RBI raised ..."; "Banks, Risks and who is most exposed: 5. Rising bond yields. Banks are ..." is "Banks are ...";
    "Growth drivers :: ..." too. The sentence left names its own subject; a line that is nothing but its heading is no line."""
    text = str(line or "")
    page = _page(piece)
    section = r"(?:[a-z][a-z ,&'-]{2,60}?|Risks and who is most exposed|Growth drivers|Policy and regulation|Demand and market size)"
    m = re.match(r"^" + re.escape(page) + r", " + section + r":\s{1,3}", text) if page else None   # the page's own name, then a section
    m = m or re.match(r"^[A-Z][A-Za-z &'-]{2,60}?\s::\s{1,3}", text)
    m = m or re.match(r"^[A-Z][A-Za-z &'-]{2,40}?:\s\d{1,3}\sanswers?:\s{1,3}(?=[a-z])", text)      # BNK-01: "Bank loans: 8 answers: loans grew ..."
    if not m:
        return text
    rest = text[m.end():]
    heading = _heading(piece.get("source") or "")
    t = re.match(r"^(?:\d{1,2}\.\s{1,3})?([^.]{2,80}?)\.\s{1,3}(?=[A-Z₹0-9])", rest)
    if t and (not re.search(r"\d", t.group(1)) and len(t.group(1).split()) <= 8
              and (t.group(1).strip().lower() in heading.lower() or re.match(r"^\d{1,2}\.", rest))):
        rest = rest[t.end():]                                     # "5. Rising bond yields." / "How banking is changing.": the section's title
    rest = rest.strip()
    first = rest.split()[0].lower() if rest.split() else ""
    if page and first in _BARE_NOUN and page.lower() not in rest.lower():
        return f"In {page}, {rest[:1].lower()}{rest[1:]}"            # "Margins fell to 13%." names no subject: "In Cement, margins fell ..."
    return rest[:1].upper() + rest[1:] if rest else ""


def yours(line: str, question: str, held: str = "") -> str:
    """A line that speaks to the member names what is theirs in the question's words (the coordinator, 27 Dec 2026, point 6): "You still own
    them" to "What happens to my shares ...?" is "You still own your shares"; "Neither is known in advance" to "SIP or lump sum: which works
    better ...?" is "Which works better, SIP or lump sum, isn't known in advance". Else the line as it is."""
    asked = " ".join(str(question or "").split())
    m = re.match(r"^(You\b[^.;:]{0,60}?\b)(them|it)\b", line)
    mine = re.search(r"\bmy ((?:[a-z-]+ ){0,2}?[a-z-]+?)(?= if\b| when\b| after\b| in\b| on\b| for\b|[?,]|$)", asked, re.I)
    if m and mine:
        return f"{m.group(1)}your {mine.group(1)}{line[m.end():]}"
    n = re.match(r"^Neither is (known|certain|clear)( in advance)?\b", line)
    alt = re.search(r"\b([A-Za-z][\w -]{1,30}?) or ([A-Za-z][\w -]{1,30}?)(?=[:?,])", asked)
    which = re.search(r"\bwhich (\w+(?: \w+)?)(?= when\b| if\b| for\b| in\b|\?)", asked, re.I)
    if n and alt and which:
        return f"Which {which.group(1)}, {alt.group(1)} or {alt.group(2)}, isn't {n.group(1)}{n.group(2) or ''}{line[n.end():]}"
    return line


def crore(line: str) -> str:
    """Units in full in what the document says (the coordinator, 27 Dec 2026): "Cr" is "crore" ("₹2.17 lakh crore"), "bn" is "billion",
    "pts" is "points"."""
    end = r"(?=\.(?:\s{1,3}[A-Z" + D.RUPEE + r"0-9(]|\s{0,3}$))"          # a sentence's own full stop stays ("₹10,000 crore.")
    line = str(line or "")
    for short, full in (("Cr", "crore"), ("pts", "points"), ("bn", "billion")):
        line = re.sub(r"(?<=[\d\s])" + short + end, full, line)
        line = re.sub(r"(?<=[\d\s])" + short + r"\b\.?(?=[\s,;:)]|$)", full, line)   # "Cr." inside a sentence is the short form
    return line


def table_line(question: str, piece: Dict[str, Any]) -> str:
    """Line one made from a table that answers (the coordinator, 27 Dec 2026), in words of its cells only, or "" when no sentence can be
    made. The row is the one the question names, else the newest: the last when the rows run oldest first, else the first (a page puts its
    headline or newest row on top). Its subject, its period and its cells, then the change on a year in words when the same period a year
    earlier is shown ("up from ... in Jul–Sep 2025"): no figure is worked out."""
    rows = [[str(c).strip() for c in r] for r in piece.get("rows") or [] if isinstance(r, (list, tuple)) and r]
    if len(rows) < 2 or len({len(r) for r in rows}) != 1 or len(rows[0]) < 2:
        return ""
    head, body = rows[0], rows[1:]
    title = _whose(piece)
    heading = _heading(piece.get("source") or "") or str(piece.get("text") or "").strip()
    subject = heading if _NAMED.search(heading) else (_page(piece) or title)      # "RBI's forecasts"; else the page: "Automobiles", "GST collections"
    asked = _stems(question)
    named = [r for r in body if _stems(r[0]) and _stems(r[0]) <= asked]
    whens = [_when(r[0]) if _period_only(r[0]) else None for r in body]
    if named:
        row = named[0]
    elif all(whens) and len(body) > 1:
        keys = [(w[0], w[1]) for w in whens]                      # type: ignore[index]
        row = body[-1] if keys == sorted(keys) and len(set(keys)) == len(keys) else body[0]
    else:
        row = body[0]
    cells = [(h, v) for h, v in zip(head[1:], row[1:]) if h and _figure(v)]
    if not cells:
        return ""                                                 # no figure to say: the line says what FinLit holds instead
    when = _when(row[0]) if all(whens) else None
    if when is None and not all(_period_only(h) for h, _ in cells):
        return ""                                                 # rows by name need their columns to be periods: "World 3.1% in 2026"
    if when is not None:
        said = [f"{h[:1].lower() + h[1:] if not h[:2].isupper() else h} {v}" for h, v in cells]
        before = _year_before(row[0])
        then = next((r for r in body if r[0] == before), None) if before != row[0] else None
        if then is not None:
            a, b = _amount(row[1]), _amount(then[1])
            if a is not None and b is not None and row[1] and then[1] and _unit_of(row[1]) == _unit_of(then[1]) and a != b:
                said[0] += f", {'up' if a > b else 'down'} from {then[1]} in {before}"
        due = _when(str(piece.get("date") or "")) or (0, 0, 0)
        ahead = (when[0], when[1]) > (due[0], due[1])               # a forecast's period is still ahead: "for", else "in"
        line = f"{subject} {'for' if ahead else 'in'} {row[0]}: " + "; ".join(said) + "."
    else:                                                         # a row by name, the columns its periods: "World: 3.5% in 2025, ..."
        parts = [f"{v} in {h}" if _when(h) else f"{h} {v}" for h, v in cells]
        line = f"{title}: {row[0]} " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + "."
    line = crore(line)
    return line if len(line.split()) <= LINE_ONE else ""


def _table_subject(question: str, piece: Dict[str, Any]) -> bool:
    """A table on the question's subject, by faqlead's one rule (the coordinator, 27 Dec 2026, point C): "services exports" is not answered
    by a table of engineering exports by market, nor a fresh issue by the IPO timetable."""
    rows = piece.get("rows") or []
    words = " ".join([str(piece.get("text") or ""), *(str(c) for r in rows[:1] for c in r), *(str(r[0]) for r in rows[1:] if r)])
    return shares_subject(question, _heading(piece.get("source") or ""), words, _page(piece))


_BODY = re.compile(r"\b(?:the\s)?(GST [Cc]ouncil|MPC|FOMC|Monetary Policy Committee|Governing Council|board|council|committee)\b")


_EACH_OF = re.compile(r"\b(?:the\s)?(?:(?:two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\s(?:largest|biggest|top|leading)|top\s(?:\d{1,2}|"
                      r"two|three|four|five|ten)|each(?:\sof\sthe)?|individual)\s((?:[a-z-]{2,20}\s){0,3}?(banks|lenders|insurers|companies|NBFCs|funds|AMCs))\b")


def _together(line: str, question: str) -> str:
    """The coordinator's ruling 4 (27 Dec 2026, 12:12): asked of each of a group's largest members, a line one that holds the group as a
    whole says so (M6-6: "...; these are for the public sector banks together, and FinLit doesn't hold them bank by bank here."). Only when
    the line speaks of that group and names no member."""
    m = _EACH_OF.search(question or "")
    if not m:
        return line
    group, kind = m.group(1).strip(), m.group(2)
    if not re.search(rf"\b{re.escape(group)}\b", line, re.I):
        return line
    one = {"companies": "company", "NBFCs": "NBFC", "AMCs": "AMC"}.get(kind, kind[:-1])
    longer = line.rstrip(".") + f"; these are for the {group} together, and FinLit doesn't hold them {one} by {one} here."
    return longer if len(longer.split()) <= LINE_ONE else line


def _and_not_held(line: str, question: str, shown: str) -> str:
    """The coordinator's ruling 4 (27 Dec 2026, 12:12): a line one that says what is held also names the later part that isn't, within 45
    words (FIS-14: "...; FinLit doesn't hold what changed at the last GST Council meeting."). A meeting the question's first part names
    by its body is named with it."""
    later = later_part(question)
    if not later or _covered(later, question, shown):
        return line
    said = part_line(later, question)
    if not said.startswith("FinLit doesn't hold an answer on "):
        return line
    what = said[len("FinLit doesn't hold an answer on "):].rstrip(".")
    body = _BODY.search(re.split(r",\s(?:and|but)\s", question)[0])
    if body and re.search(r"\bthe (?:last|latest|next) meeting\b", what):
        what = re.sub(r"\bthe (last|latest|next) meeting\b", lambda m: f"the {m.group(1)} {body.group(1)} meeting", what, count=1)
    tail = tidy_not_held(f"FinLit doesn't hold {what}.")
    if tail == "FinLit doesn't hold an answer to this question.":
        return line                                               # a part cut mid-phrase is not named (#2873 review, point 4)
    longer = line.rstrip(".") + "; " + tail
    return longer if len(longer.split()) <= LINE_ONE else line


def _page_claim(question: str, table: Dict[str, Any], pieces: Sequence[Dict[str, Any]]) -> str:
    """A table with no line of its own leads with its page's own first claim that answers what was asked (FIS-12: "Income tax slabs are
    unchanged for 2026-27: ..."), else ""."""
    page = _page(table)
    for x in pieces:
        if x is table or x.get("kind") not in ("fact", "faq") or _page(x) != page:
            continue
        text = no_heading(unframed(str(x.get("text") or "")), x) if x.get("kind") == "fact" else unframed(str(x.get("text") or ""))
        first = (_sentences(_plain({**x, "text": text})) or [""])[0]
        if first and re.search(r"\d|\b(?:unchanged|no\s)", first) and D.words_in(first, {}) <= LINE_ONE and answers_asked(question, first, x):
            return first
    return ""


def closest(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """No sentence answers, but a table whose title, page or header names the question's subject is held (the coordinator, 27 Dec 2026):
    line one is made from the table (table_line): the asked or newest row in one sentence. When no such sentence can be made, line one says
    "Here is what FinLit holds on ...". Never a denial over the answer the table holds. None when no such table is held."""
    for p in pieces:
        if p.get("kind") != "table" or not _names_subject(question, p) or not _table_subject(question, p):
            continue
        made = _Made()
        sid = made.source(p)
        date = str(p.get("date") or "")
        t = _table(p, made, sid) if sid else None
        if t is None:
            continue
        title = _whose(p)
        line = table_line(question, p) or ("" if later_part(question) else _page_claim(question, p, pieces))   # FIS-14: two parts, what isn't held leads
        shown = " ".join([str(p.get("text") or ""), *(str(c) for r in (p.get("rows") or []) for c in r)])
        if line:
            line = _and_not_held(line, question, f"{line} {shown}")
        else:                                                    # the coordinator's C: "Here is what FinLit holds on ..." is no answer
            gap = _and_not_held("", question, shown).lstrip("; ").strip()
            line = gap[:1].upper() + gap[1:] if gap.startswith("FinLit") or gap.startswith("finLit") else ""
            if not line:
                continue                                         # no claim, nothing named: no document from this table
        blocks = [{"kind": "verdict", "text": made.named(line, sid, date), "sources": [sid]}]
        if made.cells:
            blocks.append({"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}." if str(p.get("source") or "").startswith("FinLit Learn:")
                           else f"From FinLit's own pages, as of {date}."})
        doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(title), "name": title}, "private": False,
               "cells": made.cells, "blocks": [*blocks, t, {"kind": "sources", "items": made.sources}]}
        if not D.validate(doc):
            return doc
    return None


NOT_HELD = "FinLit doesn't hold an answer to the rest of this question."


RANKING = re.compile(r"\b(?:which|what)\b[^?]{0,60}?\b(?:highest|lowest|largest|biggest|smallest|most|least|best|worst|top|beaten|beat|"
                     r"outperform\w*|leading|cheapest|costliest)\b|\btop \d{1,3}\b|\brank(?:ed|ing|s)?\b", re.I)


_RANKED = re.compile(r"^(?:which|what)\s{1,3}(?:are\s{1,3}the\s{1,3})?([a-z][\w &'-]{1,40}?)\s{1,3}(?:have|has|had|are|is|was|were|saw|gave|posted|did|got|"
                     r"pay|offer|charge)\b", re.I)


_ON = "FinLit doesn't hold an answer on "
_FIGURE_CUE = re.compile(r"\b(?:now|today(?:'s)?|current(?:ly)?|latest|last\s(?:month|quarter|year|week)|this\s(?:month|quarter|year|week)|"
                         r"how\s(?:far|much|high|low|big|large))\b", re.I)


def _figure_asked(question: str, term: str, later: str = "") -> str:
    """A2's part not held, when the first part asks a figure rather than the meaning (the coordinator, 27 Dec 2026: "one sentence naming the
    part not held"): "What is the Nifty's P/E now" -> "FinLit doesn't hold an answer on what the Nifty's P/E is now."; "" for a meaning asked,
    or a part that does not turn plainly."""
    at = question.lower().find(later.lower()[:20]) if later else -1
    first = question[:at] if at > 0 else question
    first = re.sub(r",?\s{0,2}(?:and|but)?\s{0,2}$", "", first.strip().rstrip("?").strip()) + "?"
    if _asks_meaning(first, [term]) or not re.match(r"^\s{0,3}(?:what|how|when|where|which|who)\b", first, re.I):
        return ""
    m = re.match(r"^\s{0,3}((?i:what|how\s(?:far|much|high|low|big|large)|where)\s)(is|are|was|were)\s(the\s[^,?]{1,60}?|[A-Z][^,?\s]{1,30}(?:'s)?\s[^,?]{1,40}?)"
                 r"(\s(?:from|in|at|on|against|compared|versus|now|today|currently|right now|this year)\b[^?]{0,60})?\?$", first)
    if m and re.search(r"\b\w{3,}ing\b|\b(?:headed|going|likely|expected)\b", m.group(3), re.I):
        return ""                                                 # "what is the put-call ratio telling us": a reading asked, not turned (MKT-23)
    if not m or not _FIGURE_CUE.search(first):                  # only a figure asked is named: a meaning or a method stays general
        return ""
    wh, aux, what, tail = m.group(1).lower(), m.group(2), m.group(3), (m.group(4) or "")
    now = re.search(r"\s(now|today|currently)\b", what)
    if now:                                                     # "how large India's reserves now are" -> "how large India's reserves are now"
        what, tail = (what[:now.start()] + what[now.end():]).strip(), f" {now.group(1)}{tail}"
    return f"{_ON}{wh}{what} {aux}{tail}."                      # "what is the Nifty's P/E now" -> "what the Nifty's P/E is now"


_NOT_SUBJECT_BEFORE = {"the", "a", "an", "is", "are", "was", "were", "what", "whats", "how", "of", "on", "in", "for", "and", "or", "does", "do",
                       "explain", "define", "about", "its", "their", "his", "her", "our", "my", "your", "this", "that", "these", "those", "to",
                       "by", "with", "from", "current", "latest", "today's", "india's", "two", "three", "four", "five", "both", "all", "main",
                       "key", "each", "every"}


def _is_the_subject(question: str, written: str) -> bool:
    """A Glossary term matched inside a longer phrase is not the subject asked (the coordinator, 27 Dec 2026, 15:28, point 4): "the real
    effective exchange rate" asks REER, not the exchange rate; "call and put open interest" asks open interest, not options. The word just
    before the term must be a small word, a possessive or a name in capitals; the word just after must not carry the noun on."""
    m = re.search(r"(\S{1,40})?\s{0,2}" + re.escape(written) + r"(?:\s\([^)]{1,30}\))?\s{0,2}(\S{1,40})?", question, re.I)
    if not m:
        return True
    before = (m.group(1) or "").strip(",;:()\"'").lower()
    after = (m.group(2) or "").strip(",;:?.()\"'").lower()
    ok_before = not before or before in _NOT_SUBJECT_BEFORE or before.endswith(("'s", "\u2019s")) or (m.group(1) or "")[:1].isupper() \
        or not before.isalpha()
    noun_after = bool(after) and after.isalpha() and after not in _NOT_SUBJECT_BEFORE and after not in {
        "now", "today", "rise", "rises", "fall", "falls", "mean", "means", "work", "works", "matter", "matters", "affect", "affects", "change",
        "changes", "be", "been", "being", "reach", "telling", "saying", "rate", "rates", "cut", "cuts", "hike", "hikes", "and", "or", "in",
        "at", "if", "when", "as", "than", "vs", "versus", "under", "over", "against", "between", "deducted", "taxed", "required", "set",
        "do", "does", "did", "is", "are", "was", "were", "has", "have", "had", "can", "will", "would", "should", "could", "may", "might"}
    return ok_before and not (noun_after and after in _NOUN_ON)


_NOUN_ON = {"interest", "ratio", "yield", "spread", "index", "premium", "fund", "funds", "account", "accounts", "price", "prices", "value",
            "volume", "flows", "flow", "growth", "share", "shares", "market", "markets", "bond", "bonds", "curve", "reserves", "limit", "cap"}


def _fact_on_the_question(question: str, lead: Dict[str, Any]) -> bool:
    """A fact lead under a section heading that is no question, whose first sentence is on the question (ontopic, at least 0.5) and
    holds a figure (run 8, FIS-07: "India's deficit was 7.8% and its debt 76.5% of GDP in 2019." for India's general government debt to
    GDP): the composed text answers, so no document says "not held" over it. Pure: tested."""
    from .ontopic import on_topic
    if lead.get("kind") not in ("fact", "series"):
        return False
    first = (_sentences(_plain(lead)) or [""])[0]
    return bool(re.search(r"\d", first) and D.typed_figure(first)) and on_topic(question, first) >= 0.5


def _meanings_listed(question: str, terms: Sequence[str]) -> bool:
    """Several meanings asked as one list ("What are the Sharpe ratio, standard deviation and maximum drawdown?", "What are contango and
    backwardation?"): the question is that one clause, "what is/are", "explain" or "define" and a list whose words are the terms' own, at
    most one other word beside them ("maximum"); a further part asked ("..., and why can IRR mislead?") keeps the honest line. Pure: tested."""
    clauses = [x for x in _FIRST_CLAUSE.split(" ".join(str(question or "").split()), maxsplit=1) if x and x.strip(" ?.,")]
    if len(clauses) != 1:
        return False                                                # PEQ-12: "..., and why can IRR mislead?": a part beyond the meanings
    first = clauses[0]
    m = re.match(r"^\s{0,3}(?:what\s(?:is|are)|explain|define)\s(?:an?\s|the\s)?([^?]{2,200})", first, re.I)
    names = [n for t in terms for n in [t, _bare_name(t)] + [a.strip() for x in re.findall(r"\(([^)]*)\)", t) for a in x.split("/")] if n]
    if not m or len([t for t in terms if t]) < 2:
        return False
    known = set().union(*(_stems(n) for n in names))
    parts = [x for x in re.split(r",\s{0,2}(?:and\s|or\s)?|\s(?:and|or)\s", m.group(1)) if x.strip()]
    if len(parts) < 2 or any(not ((_stems(x) - _GENERAL) & known) for x in parts):
        return False                  # MKT-09: "the market cap to GDP ratio for India and the US": "the US" is no meaning asked
    extra = _stems(m.group(1)) - _GENERAL - known
    return len(extra) <= 1


_EXAMPLE_TAIL = re.compile(r",?\s{0,3}(?:with|and give|giving|using) (?:an |a simple |one )?examples?\b|,?\s{0,3}for example\b", re.I)


def _only_meaning(question: str, term: str) -> bool:
    """#2900 c: the question asks the term's meaning and nothing else ("What is exit load?", "What is EBITDA, with an example?"): its
    meaning is the answer, so no "beyond this meaning" line follows. Pure: tested."""
    q = _EXAMPLE_TAIL.sub("", " ".join(str(question or "").split())).strip()
    if not re.match(r"^(?:what\s(?:is|are)|define|explain)\s(?:an?\s|the\s)?[^,;?]{2,80}\??$", q, re.I):
        return False
    return _meaning_asked(q, term)


_COMPARED_CLAIM = re.compile(r"\sand\swhy\s(?:is|are)\s(?:it|they)\s(?:more\s|less\s)?[a-z]{3,20}(?:er)?\b", re.I)   # "and why is it riskier":
                                                                         # a claim the meaning doesn't state, named as not held
_HOW_OFTEN = re.compile(r"^\s{0,3}how\s(?:often|frequently|many\stimes)\b", re.I)
_FIRST_ASKED = re.compile(r",?\s(?:and|but)\s(?=(?:why|how|what|when|where|which|who|is|are|does|do|can)\b)", re.I)


def _meaning_in_setting(question: str, term: str) -> bool:
    """The explained answers only (the coordinator, 29 Dec 2026, B): "What is a circuit breaker in the stock market?", "the face value of a
    share", "the exit load on a mutual fund" ask the held term's meaning, its setting a general one; "What is a sector fund and why is it
    riskier?" asks it first. Judged by the Glossary opener's own reading of the first part (nearest.opener_leads); never "how often"."""
    from .ladder import branch_rules
    if not branch_rules() or not re.match(r"^\s{0,3}what\s(?:is|are)\s", question or "", re.I):
        return False                                            # "What is X ...": never "how is it decided", "what does SEBI say"
    if _FIRST_ASKED.search(question or "") and not _COMPARED_CLAIM.search(question or ""):
        return False                                            # a second part ("and how is it different from ...") keeps today's reply
    from .nearest import _match, opener_leads
    first = _FIRST_ASKED.split(" ".join(str(question or "").split()), maxsplit=1)[0].rstrip("?") + "?"
    if "," in first or re.search(r"\s(?:and|or|vs\.?|versus)\s", first, re.I):
        return False                                            # a list or a comparison ("What are IRR, TVPI, DPI and PME?") is no one meaning
    got = _match(first)
    if not got or str(got[0].get("term") or "").strip() != term.strip() or not opener_leads(first):
        return False
    t = got[0]
    names = [str(t.get("term") or ""), _bare_name(str(t.get("term") or "")), *[str(x) for x in t.get("aliases") or []],
             *[a.strip() for x in re.findall(r"\(([^)]*)\)", str(t.get("term") or "")) for a in x.split("/")]]
    rest = first[got[1]:].rstrip("?")
    said = max((n for n in names if n and re.match(re.escape(n) + r"s?\b", rest, re.I)), key=len, default="")
    if not said:
        return False
    after = re.sub(r"^s\b", "", rest[len(said):]).strip()
    return not after or bool(_SETTING.match(after) and not _SETTING_NAMED.search(after))


# A general setting after the term ("in the stock market", "of a share", "on a mutual fund", "in an IPO", "in banking"), never one thing's
# figure ("of the company", "of all listed companies", "set by SEBI", "deficit")
_SETTING = re.compile(r"^(?:in|of|on|for|under)\s(?!the\s(?!(?:stock\s|share\s|bond\s|equity\s)?markets?\b))"
                      r"(?:an?\s|the\s)?[A-Za-z][\w&'-]{1,30}"
                      r"(?:\s[A-Za-z][\w&'-]{1,30}){0,2}$", re.I)
_SETTING_NAMED = re.compile(r"\b(?:all|every|each|this|that|my|our|its|their|today|now|current|latest)\b|(?-i:\b[A-Z][a-z]+\b)", re.I)


def _meaning_unasked(question: str, defs: Sequence[Dict[str, Any]]) -> bool:
    """With the explained answers on: one term's meaning is shown, but the question asks something else of it ("is interest from a savings
    account taxed"), so line one is the honest line and the meaning follows (the coordinator, 30 Dec 2026: a meaning leads only when the
    meaning is asked). Pure: tested."""
    from . import ladder as _ladder
    if not _ladder.branch_rules() or len(defs) != 1:
        return False
    from .askedas import _meaning_asked as asks_a_meaning
    return not _meaning_asked(question, str(defs[0].get("term") or "")) and not asks_a_meaning(question)


def _meaning_asked(question: str, term: str) -> bool:
    """The meaning is asked ("What is X", "explain X", "How does X work", "What is X, and ..."): only then does the meaning lead."""
    if not term:
        return False
    if _meaning_in_setting(question, term):
        return True
    names = [term, _bare_name(term)] + [a.strip() for x in re.findall(r"\(([^)]*)\)", term) for a in x.split("/")]
    if _asks_meaning(question, names):
        return True
    try:                                                        # the card's own finder reads it as this term's meaning ("What is the
        from . import cards as _cards                           # coupon of a bond?": Coupon rate; "What is GMP in an IPO?") (#2900)
        found = _cards.define_term(question)
        if found and str(found.get("term") or "").strip() == term.strip() and re.match(r"^\s{0,3}what\s(?:is|are)\s", question, re.I):
            return True
    except Exception:  # noqa: BLE001
        pass
    plain = re.sub(r"\s(?:in\s(?:plain|simple)\s(?:words|terms|english)|simply|explained|for\sa\sbeginner)\b", "", question, flags=re.I)
    m = re.match(r"^\s{0,3}(?:what\s(?:is|are)|explain|define)\s(?:an?\s|the\s)?([^,?]{2,80})", plain, re.I)
    if m:                                                       # "What are the Basel III capital rules in plain words?": the meaning, in other words
        extra = _stems(m.group(1)) - _GENERAL - set().union(*(_stems(n) for n in names if n))
        if extra <= _stems("rule rules norms framework regime concept idea meaning requirements capital"):
            return True
    m = re.match(r"^\s{0,3}how\s(?:does|do)\s(?:an?\s|the\s)?(.{2,60}?)\swork\b", question, re.I) or \
        re.match(r"^\s{0,3}what\s(?:does|do)\s(?:an?\s|the\s)?(?:three\s|two\s|four\s)?(.{2,60}?)\s(?:show|mean|measure|tell\sus)\b", question, re.I)   # EDU-04
    return bool(m) and (_stems(m.group(1)) - _GENERAL) <= set().union(*(_stems(n) for n in names if n))


_AUX = r"(?:is|are|was|were|do|does|did|has|have|can|will|should)"
_BASE_VERBS = frozenset("say take expect show mean raise get make pay matter affect reach lend borrow earn charge require allow tell tend "
                        "intend aim keep spend collect predict see think define treat apply decide give lose owe invest buy sell depend differ "
                        "grow protect handle calculate compare hold need plan want".split())   # plain verbs only: never "report", "price"


def _third_person(rest: str) -> str:
    """"the report say about X" -> "the report says about X": the first known base verb after the subject takes its -s; "" when none is
    found within six words (the sentence would not be clean)."""
    words = rest.split(" ")
    for i, w in enumerate(words[:7]):
        if i and w.lower() in _BASE_VERBS:
            v = w.lower()
            words[i] = "has" if v == "have" else (v[:-1] + "ies" if v.endswith("y") and v[-2:-1] not in "aeiou" else
                                                  v + ("es" if v.endswith(("s", "sh", "ch", "x", "o")) else "s"))
            return " ".join(words)
    return ""


_STRAY_LETTER = re.compile(r"(?<![\w'\u2019])(?![AI]\b)[A-Z](?![\w'\u2019&.-])")      # "the yen carry F trade": a typed slip, never echoed


def reported(clause: str) -> str:
    """A question's clause in reported form, for "FinLit doesn't hold <it>." (the coordinator, 27 Dec 2026, 15:28, point 2); "" when it does
    not turn plainly. "How quickly do repo rate cuts reach X" -> "how quickly repo rate cuts reach X"; "What are the current rates on PPF"
    -> "the current rates on PPF"; "How is crypto taxed in India" -> "how crypto is taxed in India"; "How much TDS is deducted on X" stays."""
    c = " ".join(str(clause or "").split()).rstrip("?").strip()
    if not c:
        return ""
    m = re.match(r"^(?i:what)\s(?:is|are|was|were)\s((?:the|an?|India's|[A-Z][\w&.-]*'s)\s.+)$", c)
    if m and not re.search(r"\b\w{3,}ing\b", m.group(1)) and not re.search(r"\s" + _AUX + r"\s", m.group(1)):
        return m.group(1)                                          # "the Nifty's P/E now", "the current interest rates on PPF ..."
    m = re.match(r"^((?i:how\s(?:quickly|fast|often|much|many|far|long|soon)(?:\s[^?]{1,60}?)??|what|which|where|when|who|why))\s(do|does)\s(.+)$", c)
    if m:
        rest = m.group(3)
        if m.group(2) == "does":                                   # the coordinator (17:48, point 2): "what the report says", never "say"
            rest = _third_person(rest)
            if not rest:
                return ""                                          # the verb is not found: the old sentence, never broken English
        return f"{m.group(1)[:1].lower()}{m.group(1)[1:]} {rest}"        # "how quickly repo rate cuts reach ..."
    m = re.match(r"^((?i:how|when|where|why))\s(is|are|was|were)\s([^,?]{1,40}?)\s(\w{1,30}ed)\b(.*)$", c)
    if m:
        return f"{m.group(1).lower()} {m.group(3)} {m.group(2)} {m.group(4)}{m.group(5)}"   # "how crypto is taxed in India"
    m = re.match(r"^((?i:how\s(?:far|much|high|low|big|large)|where|what))\s(is|are|was|were)\s(the\s[^,?]{1,60}?|[A-Z][^,?\s]{1,30}(?:'s)?\s[^,?]{1,40}?)"
                 r"(\s(?:from|in|at|on|for|of|against|compared|versus|now|today|currently|this year)\b[^?]{0,80})?$", c)
    if m and not re.search(r"\b\w{3,}ing\b|\b(?:headed|going|likely|expected)\b", m.group(3), re.I):
        return f"{m.group(1).lower()} {m.group(3)} {m.group(2)}{m.group(4) or ''}"
    m = re.match(r"^((?i:how\s(?:much|many)\s(?!" + _AUX + r"\b)[^?\s]{1,30}|which\s[^?]{1,40}?|what\s(?!" + _AUX + r"\b)[a-z]{3,}))\s(?!" + _AUX + r"\b)(\w+)\b(.*)$", c)
    if m and not re.match(_AUX + r"$", m.group(2)) and not re.search(r"\s(?:did|do|does)\s", c):   # VCS-01: "how much X did Y raise" is not reported order
        return c[:1].lower() + c[1:]                               # already in reported order: "how much TDS is deducted ...", "which companies saw ..."
    if re.match(r"^(?i:how\s(?:much|many))\s\S+(?:\s\S+){0,3}?\s(?:is|are|was|were)\s\w+ed\b", c):
        return c[:1].lower() + c[1:]                               # "how much TDS is deducted on ...": already in reported order
    m = re.match(r"^((?i:how\s(?:much|many)))\s(is|are|was|were)\s(the\s[^,?]{1,40}?|[A-Z][\w&.-]*(?:'s)?(?:\s[^,?]{1,30}?)?)\s(\w{3,30}ing)\b(.*)$", c)
    if m and not re.search(r"\b\w{3,}ing\b", m.group(3)):
        return f"{m.group(1).lower()} {m.group(3)} {m.group(2)} {m.group(4)}{m.group(5)}"   # FIS-03: "how much the government is spending on ..."
    m = re.match(r"^((?i:which)\s[a-z][^?,]{1,40}?)\sdid\s((?:a|an)\s[^?]{2,80})$", c)
    if m and m.group(2).split()[-1].lower() not in _BASE_VERBS:   # "which company did a fund buy": "did" is an auxiliary there, never turned
        return c[:1].lower() + c[1:]                               # VCS-15: "which startups did a down round": "did" is the verb, reported as asked
    m = re.match(r"^(?i:should)\s(?i:i|we|one)\s(\w+)\s(.+)$", c)
    if m:
        return f"whether to {m.group(1)} {m.group(2)}"
    return ""


def reported_line(question: str) -> str:
    """Line one naming the asked part that isn't held, with its subject; "" when the first part does not turn plainly."""
    first = re.split(r",\s{0,2}(?:and|but)\s", " ".join(str(question or "").split()), maxsplit=1)[0].rstrip("?")
    said = reported(first)
    unit = r"(?:\s?%|\s(?:percentage\spoints?|per\scent|points?|bp|basis\spoints?|crore|lakh|times|x))?"
    said = re.sub(r"\s(?:by\s|of\s)?(?:more|less|fewer)\sthan\s[\d.,]{1,20}" + unit, "", said)
    said = re.sub(r"\s(?:above|below|over|under)\s(?:₹\s?)?[\d.,]{1,20}" + unit + r"(?!\s(?:years?|months?|weeks?|days?|quarters?|sessions?)\b)", "", said)   # M5-Q9: a threshold is no figure FinLit holds
    if not said or D.typed_figure(said) or _STRAY_LETTER.search(said):
        return ""                                                  # a figure in the line needs a source: none is named
    if not said:
        return ""
    if said.startswith("whether to "):
        return f"FinLit doesn't say {said}."                     # advice asked: described, never given
    return tidy_not_held(f"FinLit doesn't hold {said}.")


def _difference_row_held(question: str) -> bool:
    """With the explained answers on: whether the Learn pack holds the row that asks this very difference ("FD vs debt fund": "What is a
    fixed deposit, and how is it different from a debt fund?"); that row answers, never the two meanings with "no text compares them"."""
    from .ladder import branch_rules, diff_row
    return bool(branch_rules() and diff_row(question))


def _equal_row_led(question: str, pieces: Sequence[Dict[str, Any]]) -> bool:
    """With the explained answers on: whether a piece is the row found for the question under everyday equal words (ladder.equal_row: "Are
    domestic institutional investors net buyers?": "Are DIIs net buyers or net sellers now?"). Pure apart from the switch and the pack."""
    from .ladder import branch_rules, equal_row, faq_question_of
    if not branch_rules():
        return False
    row = faq_question_of(next(iter(equal_row(question)[1:]), "")) or ""
    return bool(row) and any(isinstance(p, dict) and str(p.get("text") or "").startswith(f"**{row}**") for p in pieces or [])


def meanings_document(question: str) -> Optional[Dict[str, Any]]:
    """The honest document when it leads with what the Glossary holds (a meaning, or the meanings side by side), never with what is not held:
    the designed answer for a meaning asked when the FinLit-data pieces make none (EDU-02: no Learn line on the subject). None otherwise."""
    doc = honest(question)
    first = next((b for b in (doc or {}).get("blocks") or [] if b.get("kind") == "verdict"), None)
    if not first or str(first.get("text") or "").startswith("FinLit "):
        return None
    return doc


def meanings_instead(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The meanings document in place of a reply whose lead pieces never speak of the term asked (BNK-19: Basel III asked, an Automobiles
    risk line led; EDU-02); None when a lead piece names the term (that reply stands) or the Glossary holds no meaning asked. Pure: tested."""
    doc = meanings_document(question)
    from .ladder import branch_rules
    if doc is not None and branch_rules() and any(_same_words(_pair_q(p), question) for p in pieces or [] if isinstance(p, dict)):
        return None                                                 # the row asked word for word stands (#2900 A: "What is a promoter pledge, ...")
    if doc is None or _difference_row_held(question) or _equal_row_led(question, pieces):
        return None                                                 # (the row asking this very difference, or the row found under everyday
                                                                    # equal words, stands: explained answers on)
    if _meaning_then_figures(question, doc, pieces):
        return None                                                 # "What is NPA in banking?": meaning, then the figures, as the text (#2900 i)
    if _lead_is_another_thing(question, pieces):
        return doc                                                  # "What is the coupon of a bond?" led by a yield sum (#2900)
    if _two_compared(question) and not _lead_names_both(question, pieces) and any(b.get("kind") == "nothold" for b in doc["blocks"]):
        return doc                                                  # two compared, the lead on one side only: both meanings (#2900)
    terms = [str(b.get("term") or "") for b in doc["blocks"] if b.get("kind") == "definition"]
    terms += [str(b["text"]).split(":", 1)[0] for b in doc["blocks"][:1] if ":" in str(b.get("text") or "")]
    lead = " ".join(str(p.get("text") or "") for p in pieces if p.get("role") == "lead" or p.get("kind") in ("faq", "definition")
                    and p.get("role") == "lead")
    said = _stems(lead)
    names = [n for n in (_stems(re.sub(r"\([^)]{0,300}\)", " ", t)) - _GENERAL for t in dict.fromkeys(terms)) if n]
    named = [n for n in names if n <= said]
    if named and (len(names) < 2 or len(named) == len(names)):
        return None                                                 # the lead speaks of the term (of every term compared): the reply stands
    return doc                                                      # EDU-02: one of four terms named in another sector's line is no comparison


_CARD_HEADING = re.compile(r"^(?:key highlights|highlights|summary|overview)\b[^.]{0,80}:|\(FinLit Learn, Full report\)\s{0,2}$|"
                           r"\bside by side from the FinLit Glossary\b", re.I)


_CARD_MEANING = re.compile(r"^- (?:What it measures|What it means|How to read it|Basis|Note|Source)s?:", re.I)
_CARD_POINT = re.compile(r"^- ([^:\[\]]{2,80}):\s(.+)$")


_INDIA_OWN = ("gdp growth", "industrial production", "unemployment rate", "cpi inflation", "wpi inflation")
_ONE_DECIMAL = ("GDP growth", "Industrial production", "Unemployment rate")     # published to one decimal (NSO, MoSPI, PLFS)


def _as_published(point: str) -> str:
    """GDP growth, industrial production and unemployment with one decimal, as published ("4.90%" -> "4.9%"); other points as they are."""
    m = _CARD_POINT.match(point)
    if not m or m.group(1) not in _ONE_DECIMAL:
        return point
    return re.sub(r"(?<![\d.])(-?\d+\.\d)\d%", lambda x: f"{round(float(x.group(0)[:-1]), 1):.1f}%", point)


def _card_sentence(point: str) -> str:
    """A card point as a sentence with its subject (the coordinator, 28 Dec 2026, point 8): "- Unemployment rate: 4.90% (Oct 2026); ...
    [PLFS / MoSPI]" is "India's unemployment rate was 4.9% in Oct 2026; ... [PLFS / MoSPI]."; a point that is a sentence already keeps its
    words. Pure."""
    point = _as_published(point)
    m = _CARD_POINT.match(point)
    if m and re.match(r"[-+−]?[₹$€£]?\s?\d", m.group(2)):
        label, value = m.group(1), m.group(2)
        value = re.sub(r"^([-+−]?[₹$€£]?\s?[\d.,]+%?)(?:,\s|\s\()((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}|Q\d FY\d{2}(?: \([^()]{3,30}\))?)\)?",
                       r"\1 in \2", value, count=1)                   # "4.9% (Oct 2026)" -> "4.9% in Oct 2026"
        low = label[:1].lower() + label[1:] if label[1:2].islower() else label       # "GDP growth" keeps its capitals
        subject = f"India's {low}" if label.lower() in _INDIA_OWN else f"The {low}"
        said = f"{subject} was {value}"
    else:
        said = point[2:]
    core = re.sub(r"\s\[[^\]]{1,300}\]$", "", said.rstrip())          # "... +32.0%. [FinLit price history]" ends a sentence already
    return said if core.rstrip().endswith((".", "!", "?")) else said.rstrip() + "."


def card_line_one(card: Optional[Dict[str, Any]], question: str) -> Optional[Dict[str, Any]]:
    """The coordinator (28 Dec 2026, point 2): a card's header ending in ":" ("From FinLit's India economy page:") never stands in line one.
    The card's first point that answers the question leads, as a sentence with its subject and date, and the header follows as the scope line;
    a versus card leads with the point that compares both sides, never one side alone; when no point answers, the card stays as it was.
    Applied by the answer layer (api), behind ASK_EXPLAIN. Pure: tested."""
    if not isinstance(card, dict) or not isinstance(card.get("text"), str):
        return card
    lines = card["text"].split("\n")
    at = next((k for k, x in enumerate(lines) if x.strip()), None)
    if at is None or not lines[at].rstrip().endswith(":") or lines[at].startswith("- "):
        return card
    end = at + 1
    while end < len(lines) and lines[end].startswith("- "):
        end += 1
    points = lines[at + 1:end]
    header = lines[at].rstrip()
    sides = re.match(r"^(.{2,60}?) (?:against|versus|vs\.?) (?:the )?(.{2,60}?)(?:,|:)", header, re.I)
    if card.get("kind") == "versus" or sides:
        names = [re.sub(r"^the\s", "", x.strip().lower()) for x in sides.groups()] if sides else []
        pick = next((x for x in points if names and all(n in x.lower() for n in names) and x.count("%") >= 2), None)
    else:
        asked = _stems(question) - _GENERAL
        scored = [(len(asked & _stems((_CARD_POINT.match(x) or re.match(r"(.*)", x)).group(1))), k) for k, x in enumerate(points)
                  if not _CARD_MEANING.match(x)]
        best = max(scored, default=(0, -1))
        pick = points[best[1]] if best[0] > 0 else None
    if not pick:
        return card
    scope = header[:-1].rstrip() + "."
    rest = [_as_published(x) for x in points if x is not pick]
    text = "\n".join(lines[:at] + [_card_sentence(pick), "", scope] + rest + lines[end:])
    return {**card, "text": text}


_LEARN_ASKS: Optional[frozenset] = None


def _learn_asks() -> frozenset:
    """The questions FinLit Learn's pages list as the ones they answer (the pack's concept pages, "questions"), in plain words; read once.
    The coordinator (28 Dec 2026, PFT-17): with the explained answers on, such a page's own answer leads and a card never beats it."""
    global _LEARN_ASKS
    if _LEARN_ASKS is None:
        from pathlib import Path
        found = set()
        for f in sorted((Path(__file__).resolve().parent.parent / "learn" / "data" / "concepts").glob("*.json")):
            try:
                qs = json.loads(f.read_text(encoding="utf-8")).get("questions") or []
            except (OSError, ValueError, AttributeError):
                continue
            found.update(" ".join(re.findall(r"[a-z0-9]+", str(q).lower())) for q in qs if isinstance(q, str))
        _LEARN_ASKS = frozenset(x for x in found if x)
    return _LEARN_ASKS


def card_gives_way(card: Optional[Dict[str, Any]], question: str) -> bool:
    """With the explained answers on, a designed answer wins over a plain card (the coordinator, 27 Dec 2026, 16:01): a Glossary card (one
    meaning, or meanings side by side) gives way, and so does any card whose line one repeats the question, is a heading ("Key highlights:
    Banks (FinLit Learn, Full report)") or says "side by side from the FinLit Glossary". A card with a held figure the question asks (the
    Nifty's 52-week high, MKT-03), a worked sum or a comparison in its own words stays. Pure: tested."""
    if not card:
        return False
    if str(card.get("kind") or "") in ("define", "terms"):
        return True
    first = next((x for x in str(card.get("text") or "").splitlines() if x.strip()), "")
    first = re.sub(r"^[-*#>\s]{0,6}|\*\*", "", first).strip()
    norm = lambda t: " ".join(re.findall(r"[a-z0-9]+", t.lower()))   # noqa: E731
    if norm(first) and norm(first) == norm(question):
        return True                                                 # CUR-10, ECO-10, REG-03, ALT-17: the question said back
    if norm(question) in _learn_asks():
        return True                                                 # PFT-17: a Learn page asks this question word for word (B82)
    return bool(_CARD_HEADING.search(first))                        # DEEP-banks, M6-7; EDU-07, FIS-04


_PACK_CLAUSE = re.compile(r",?\s(?:as\s)?(?:FinLit's|the team's|the)\spack\srecords(?:\sthem|\sit)?\b", re.I)
_PACK_NAME = re.compile(r"\b(?:FinLit's|the team's)\spack\b", re.I)
_PACK = re.compile(r"\b(?:the|FinLit's|team's|data|our|its|a|this)\s(?:\w+\s)?pack\b(?!\s(?:of|and)\b)|\bpack\srecords\b", re.I)   # never the verb (DEA-03: "packs")


# the coordinator (27 Dec 2026, 17:48, point 4): FinLit's own bookkeeping is never member text: how a job fills a figure ("the world-screen job
# reads it every few minutes"), what the server lacks ("needs a market-data key on the server (Twelve Data)") or "nothing is guessed". The
# lines that say them are on main and tested as they are; with the explained answers on, the member's text is cleaned here, in one place.
_SCREEN_NONE = re.compile(r"FinLit's market screen holds no current ([^:;.\n]{1,60}?) figure(?:: (?:No figure stored yet; the [\w-]{1,30} job reads it"
                          r"[^;(\n]{0,40}|Not connected yet: [^;(\n]{0,120}(?:\([^()\n]{0,40}\))?|[^;(\n]{0,120}on the server[^;(\n]{0,40}"
                          r"(?:\([^()\n]{0,40}\))?))?", re.I)
_COMMON_NAME = re.compile(r"(?:gold|silver|copper|platinum|palladium|bitcoin|ether|natural gas|crude oil|aluminium|zinc|nickel)$", re.I)
_GUESSED = re.compile(r"[;,] nothing is guessed\b|\s{0,2}\bNothing is guessed\.|\bnothing is guessed[;,.]\s{0,2}", re.I)
_RATE_WORD = re.compile(r"(?:yield|rate|ratio|spread|index|pmi)\b", re.I)


def member_words(text: str) -> str:
    """The member's text without FinLit's bookkeeping: "FinLit's market screen holds no current Gold figure: Not connected yet: ... (Twelve
    Data); nothing is guessed (link)." is "FinLit has no current gold price (link)."; "; nothing is guessed" goes everywhere. Pure: tested."""
    if not text:
        return text

    def none(m: "re.Match[str]") -> str:
        label = m.group(1).strip()
        named = label.lower() if _COMMON_NAME.match(label) else label
        return f"FinLit has no current {named}" + ("" if _RATE_WORD.search(label) else " price")
    out = _SCREEN_NONE.sub(none, text)
    out = _GUESSED.sub(lambda m: "." if m.group(0).endswith(".") and not m.group(0).lstrip().startswith("Nothing") else "", out)
    out = _ISO_DAY.sub(_day_words, out)                       # run 6 (NEW-12): "28 Dec 2026", never "2026-12-28", in any member line
    out = "\n".join(_whole_brackets(x) for x in out.split("\n"))
    out = re.sub(r" {2,}", " ", out)
    out = re.sub(r" (?=[,;)]|\.(?!\.))", "", out)            # an ellipsis ("TCS ...") keeps its space and its three dots
    return re.sub(r"(?<!\.)\.\.(?!\.)", ".", out)


_ISO_DAY = re.compile(r"(?<![\w/-])(20\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?![\w/-])")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day_words(m: "re.Match[str]") -> str:
    return f"{int(m.group(3))} {_MONTHS[int(m.group(2)) - 1]} {m.group(1)}"


# a citation's served form ends on FinLit's own link, after a space or comma ("(..., 27 Dec 2026, finlitventures.com/learn/x#faq)"): the
# host is matched at its place, never anywhere in the text (CodeQL: no substring test on an address)
_OWN_LINK_END = re.compile(r"(?:^|[\s,])finlitventures\.com/[^\s()]{0,300}$")


def _whole_brackets(line: str) -> str:
    """A bracket opened and not closed before its sentence ends is dropped whole (run 6, PRT-14: "FinLit doesn't hold factor exposures
    (value." -> "FinLit doesn't hold factor exposures."); a closed bracket, or one closed later in the line, stays. Pure: tested."""
    out, i = line, 0
    while True:
        at = out.find("(", i)
        if at < 0:
            return out
        close = out.find(")", at)
        if close > at and (out.startswith("(FinLit", at) or _OWN_LINK_END.search(out[at + 1:close])):
            i = close + 1                      # a citation is never a sentence: its FAQ's question may end in "." (BND-18, ALT-06)
            continue
        stop = next((k for k in range(at, len(out)) if out[k] == "." and (k + 1 == len(out) or out[k + 1] in " \n")
                     and not re.search(r"\b(?:e\.g|i\.e|etc|vs|no|Rs|approx)$", out[at:k], re.I)), -1)
        if stop >= 0 and (close < 0 or close > stop) and "(" not in out[at + 1:stop]:
            out = out[:at].rstrip() + out[stop:]
            i = at
        else:
            i = at + 1


def no_pack(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """"Pack" is FinLit's own word for its gathered sources, never member text (the coordinator, 27 Dec 2026, 15:28, point 6: XIM-14's
    "..., FinLit's pack records."). ", as FinLit's pack records (them)" is dropped, "FinLit's pack" or "the team's pack" is "FinLit's
    sources"; a document that still says "pack" anywhere a member reads is refused (None: the text stands). Pure: tested."""
    if not doc:
        return doc

    def fix(x: Any) -> Any:
        if isinstance(x, str):
            return member_words(_PACK_NAME.sub("FinLit's sources", _PACK_CLAUSE.sub("", x)))
        if isinstance(x, list):
            return [fix(y) for y in x]
        if isinstance(x, dict):
            return {k: (fix(v) if k not in ("id", "kind", "type", "v", "link", "to") else v) for k, v in x.items()}
        return x
    out = fix(doc)
    shown = json.dumps({k: v for k, v in out.items() if k != "subject"}, ensure_ascii=False)
    return None if _PACK.search(shown) else out


def ranking_line(question: str, term: str = "") -> str:
    """Line one for a ranking FinLit does not hold, naming its subject (the coordinator, 27 Dec 2026): "FinLit doesn't hold a ranking of
    private banks by CASA ratio." (M6-5); "FinLit doesn't hold a ranking of flexi-cap funds." (MFD-07); with no subject read, "FinLit
    doesn't hold this ranking."."""
    q = " ".join(str(question or "").split())
    m = _RANKED.match(q)
    what = m.group(1).strip() if m else ""
    at = q.lower().find(term.lower()) if term else -1
    by = q[at:at + len(term)] if at >= 0 and term.lower() not in what.lower() else ""          # as the member wrote it: "rolling returns"
    if not what:
        return "FinLit doesn't hold this ranking."
    if re.fullmatch(r"[a-z]{3,20}", what) and not what.endswith("s"):
        what += "s"                                                # "which bank has ...": a ranking of banks, never "of bank" (point 4)
    return f"FinLit doesn't hold a ranking of {what}{' by ' + by if by else ''}."


def _asks_meaning(question: str, names: Sequence[str]) -> bool:
    """ "What is opportunity cost, with an investing example?" asks what the term is; "What is India's unemployment rate in the latest
    labour force survey?" and "What is Bajaj Finance's ROE?" ask a figure: words beyond the term in the asked thing."""
    m = re.match(r"^(?:what\s(?:is|are|does)|define|explain)\s(?:an?\s|the\s)?(.+?)(?:\smean)?(?=[,?;]|\sand\s|$)", _FIRST_CLAUSE.match(question.strip()).group(0)
                 if _FIRST_CLAUSE.match(question.strip()) else question.strip(), re.I)
    if not m:
        return False
    asked = _stems(m.group(1)) - _GENERAL
    return any(asked <= (_stems(n) | {"a", "an", "the"}) for n in names if n)


def not_held(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """No FAQ, table or sentence on the question's subject (the coordinator, 27 Dec 2026, point C): the Glossary's meaning of the term the
    question names comes first, then one line on what is not held; no document is made of something else. None when the question names no
    Glossary term FinLit holds."""
    low = " " + " ".join(re.findall(r"[a-z0-9/&-]+", question.lower())) + " "
    for p in pieces:
        if p.get("kind") != "definition" or not _shown_name(p.get("source")).startswith("FinLit Glossary"):
            continue
        term = re.sub(r"\s{0,3}\([^)]{0,300}\)", "", _heading(p.get("source") or "")).strip()
        inner = re.findall(r"\(([^)]*)\)", _heading(p.get("source") or ""))
        names = [x for x in [term, *inner] if x]
        if not any(f" {' '.join(re.findall(r'[a-z0-9/&-]+', n.lower()))} " in low for n in names):
            continue
        if not RANKING.search(question) and not _asks_meaning(question, names):
            doc = honest(question, [])          # a figure or a judgement asked (ECO-13, COM-11): line one says what isn't held, the meaning below
            if doc is not None:
                return doc
        made = _Made()
        made.question = question
        sid, date = made.source(p), str(p.get("date") or "")
        line, _ = _line_one(p)
        if not sid or not line:
            continue
        blocks = [{"kind": "verdict", "text": made.named(line, sid, date), "sources": [sid]}, {"kind": "nothold", "text": NOT_HELD},
                  {"kind": "sources", "items": made.sources}]
        if RANKING.search(question):          # a ranking asked: line one says it is not held, the meaning below (the coordinator, point 4)
            blocks = [{"kind": "verdict", "text": ranking_line(question, term)},
                      {"kind": "definition", "term": _heading(p.get("source") or "").strip() or term, "text": made.named(line, sid, date), "source": sid},
                      {"kind": "sources", "items": made.sources}]
        doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(term), "name": term}, "private": False, "cells": {},
               "blocks": blocks}
        doc["cells"] = made.cells
        if made.cells:
            doc["blocks"].insert(1, {"kind": "scope", "text": "From FinLit's Glossary" + (f", as of {date}." if date else ".")})
        if not D.validate(doc):
            return doc
    return None


def on_subject(question: str, piece: Dict[str, Any]) -> bool:
    """A piece that speaks of what was asked: half the question's own words (general ones left aside) in its page, heading or words."""
    said = " ".join([_heading(piece.get("source") or ""), _page(piece), str(piece.get("text") or "")])
    asked = _stems(question) - _GENERAL
    return bool(asked) and len(asked & _stems(said)) >= max(1, len(asked) / 2)


_WHEN_WORDS = re.compile(r"\s(?:last|this|next|in the (?:last|latest)|over the last)\s(?:month|week|year|quarter|meeting)s?\b.*$", re.I)


# a line that already says FinLit can't answer (CTY-IN-05: "... do not split sales into rural and urban, so it cannot say") is never told so twice
_SAYS_NOT_HELD = re.compile(r"\b(?:cannot|can't|can not)\s(?:say|tell|give|compare|name|measure)|\b(?:doesn't|does not)\shold\b|\bholds no\b|"
                            r"\bnot held\b|\bno figure is given\b", re.I)


def _neighbour_named(line: str, question: str, held: str, said: str, page: str = "") -> str:
    """The coordinator's ruling 4 (27 Dec 2026, 12:12) for a closest question's line one: it names the pair's own subject when the pair asks
    of one group the line leaves unnamed ("In FMCG, ...": M6-20), and what was asked and isn't held ("Taiwan's exports grew ...; FinLit
    doesn't hold Taiwan's export orders.": XIM-06) when a word of the asked subject stands nowhere in the answer; within 45 words."""
    caps = [t for t in dict.fromkeys(re.findall(r"\b[A-Z]{2,6}\b", held)) if t not in line and (re.search(rf"\b{re.escape(t)}\b", page) or t == "".join(w[0] for w in page.split() if w[:1].isupper()))]   # the page's own group
    if len(caps) == 1 and len(re.findall(r"\b[A-Z]{2,6}\b", held)) == 1:
        first = line.split()[0] if line.split() else ""
        lower = line[:1].lower() + line[1:] if first[:1].isupper() and first[1:2].islower() and first not in _PROPER else line
        line = f"In {caps[0]}, {lower}"
    subject = _WHEN_WORDS.sub("", subject_of(re.split(r",\s|;\s", question)[0].rstrip("?") + "?")).strip()
    if re.search(r"\b\w+(?:ed|ing)\b", subject):
        subject = ""                                              # "the CPI basket changed": no subject that reads as one
    plain = lambda t: _stems(re.sub(r"(?:'s|\u2019s)\b", "", t))                                     # noqa: E731
    missing = plain(subject) - _GENERAL - plain(f"{said} {line}") - _stems("India Indian the")
    from .ladder import _ATTRIBUTES
    for asked, cue in _ATTRIBUTES:                                # "ppf interest rate" with "PPF at 7.1% a year" in the line: the rate is said
        if asked.search(subject) and cue.search(f"{said} {line}"):
            missing -= plain(" ".join(m.group(0) for m in asked.finditer(subject)) + " period rate")
    squash = lambda t: re.sub(r"[^a-z0-9]", "", re.sub(r"\b(?:an?|the|funds?|shares?|stocks?|schemes?)\b", "", t.lower()))   # noqa: E731
    if subject and len(squash(subject)) >= 4 and squash(subject) in squash(f"{said} {line}"):
        missing = set()                                           # "a multicap fund" is the "Multi Cap" the line explains (19:35 IST)
    if subject and missing and len(missing) < len(_stems(subject) - _GENERAL) and not _SAYS_NOT_HELD.search(line):
        tail = tidy_not_held(f"FinLit doesn't hold {subject}.")
        longer = line.rstrip(".") + "; " + tail
        if len(longer.split()) <= LINE_ONE and tail != "FinLit doesn't hold an answer to this question.":
            line = longer                                         # a subject cut mid-phrase is not named (#2873 review, point 4)
    return line


_MEANING_PAIR = re.compile(r"^\s{0,3}(?:what\s(?:is|are)\s(?:an?\s|the\s)?(?:difference|meaning)\b|what\s(?:is|are)\s(?:an?\s)?[\w -]{2,40}\?$)", re.I)


def _pair_q(lead: Optional[Dict[str, Any]]) -> str:
    """The question of an FAQ lead's own pair, "" for any other piece."""
    if not lead or lead.get("kind") != "faq":
        return ""
    m = re.match(r"\*\*(.+?\?)\*\*", str(lead.get("text") or "").strip())
    return m.group(1) if m else ""


_COMPARED = re.compile(r"^\s{0,3}compare\s(?:the\s)?([a-z][\w -]{2,40}?)\s(?:of|for|across|between|among)\b", re.I)
_HOW_BIG = re.compile(r"^\s{0,3}how\s(?:big|large)\s(?:is|are|was|were)\b", re.I)
_SIZE_SAID = re.compile(r"\b(?:assets?|AUM|size|sized|worth|valued?|value|market\scap\w*|revenues?|sales|turnover|output|GDP|employs?|users|"
                        r"customers|accounts|investors|folios)\b", re.I)


_RANKS_SAID = re.compile(r"\b(?:largest|biggest|top|highest|lowest|leading|first|second|third|most|least|best|worst|smallest|led by|followed by|"
                         r"ahead of|behind|rank\w*|beat\w*|outperform\w*)\b", re.I)


_CONTRAST = re.compile(r"\b(?:whereas|while|but|unlike|differ\w*|instead|only\s(?:an?|the)\b|not\s(?:an?|the)\b|than)\b", re.I)


def _bare_name(term: str) -> str:
    return re.sub(r"\s{0,2}\([^)]{0,300}\)", "", term or "").strip().lower()


def _what_asked(question: str) -> str:
    """What a "Compare the X of Y" or "How big is X" question asks, said as a thing: "the distribution yields of India's listed REITs",
    "the size of the Indian mutual fund industry"; "" for any other question."""
    q = " ".join(str(question or "").split())
    m = _COMPARED.match(q)
    if m:
        rest = re.split(r"[?.,;]", q[m.end():], maxsplit=1)[0].strip()
        return f"the {m.group(1).strip()} of {rest}" if rest and len(rest.split()) <= 8 else ""
    if _HOW_BIG.match(q):
        subject = subject_of(re.split(r",\s|;\s", q)[0].rstrip("?") + "?")
        if not subject:
            m = re.match(r"\s{0,3}how\s(?:big|large)\s(?:is|are|was|were)\s([^,?;]{3,80})", q, re.I)
            subject = m.group(1).strip() if m else ""
        return f"the size of {subject}" if subject and len(subject.split()) <= 8 else ""
    return ""


def refused(question: str, pieces: Sequence[Dict[str, Any]] = ()) -> Optional[Dict[str, Any]]:
    """The coordinator's B (27 Dec 2026, 12:33): a lead about something else refused, line one names what isn't held: a ranking ("FinLit
    doesn't hold a ranking of ..."), the measure compared or the size asked; None for any other question (the text stands)."""
    if page_holding(question or ""):
        return honest(question, [])                               # MKT-04: the live page that ranks them, said with its link
    if RANKING.search(question or "") and not any(_RANKS_SAID.search(str(p.get("text") or "")) or
                                                  (p.get("kind") in ("faq", "fact", "series", "table") and on_subject(question, p)) for p in pieces or []):
        doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(question), "name": str(question)[:80]},
               "private": False, "cells": {}, "blocks": [{"kind": "verdict", "text": ranking_line(question)}]}
        return None if D.validate(doc) else doc
    if re.search(r"\bdifference between\b", question or "", re.I):
        if _difference_row_held(question):
            return None                                           # explained answers on: the row asking this very difference stands
        return honest(question, [])                               # REG-06: the meanings side by side, or no text on the difference
    what = _what_asked(question)
    return honest(question, [], what=what) if what else None


def neighbour(question: str, lead: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """An FAQ lead whose question is not the one asked (faq_lead's "closest_question"). Line one is that pair's answer itself, with its
    subject (faqlead.answer_line); the scope line says which question FinLit answers (ANSWERED_AS); the rest of the answer follows, its
    words unchanged (the coordinator, 27 Dec 2026: line one is never a frame). None for any other lead, an FAQ that is off (faqlead), a
    line one whose subject cannot be read, or a document the check refuses."""
    how, pair = faq_lead(question, lead)
    if how != "closest_question" or pair is None or lead is None:
        return None
    made = _Made()
    made.question = question
    sid, date = made.source(lead), str(lead.get("date") or "")
    if not sid or not date:
        return None
    compared = _COMPARED.match(question or "")
    if compared and not (_stems(compared.group(1)) - _GENERAL) & _stems(pair["q"]):
        return None                                               # ALT-02: the yields compared, never what a payout is made of
    said = no_heading(unframed(pair["a"]), lead)                   # BNK-01: "Bank loans: 8 answers: ..." is a heading, never line one
    said = said[:1].upper() + said[1:]
    line, rest = _line_one({**lead, "text": said}, question)
    line = _its_subject(crore(answer_line(_with_subject(line, pair["q"]), pair["q"])), pair["q"]) if line else ""
    line = line if line and answers_asked(question, line, lead, ranks=False) else ""     # MFD-17, MAC-08: another subject never leads
    if line and not re.search(r"\d", line) and not _answering(question, line):
        line = ""                                                 # ECO-14: "The US figures point in different directions." answers nothing asked
    line = _with_period(line, pair["q"]) if line else ""
    line = _neighbour_named(line, question, pair["q"], " ".join([said, *rest]), _page(lead)) if line else ""
    if not line:
        return None
    where = "its Learn pages" if str(lead.get("source") or "").startswith("FinLit Learn:") else "its own pages"
    blocks = [{"kind": "verdict", "text": made.named(line, sid, date), "sources": [sid]},
              {"kind": "scope", "text": ANSWERED_AS.format(ask=pair["q"]) + f", from {where}, as of {date}."}]
    rest = made.fresh(_own_pair(rest))
    b = _read({**lead, "text": said}, rest, made, sid, "What it means") if rest else None
    blocks += [b] if b else []
    doc = {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": _slug(pair["q"]), "name": pair["q"]}, "private": False,
           "cells": made.cells, "blocks": [*blocks, {"kind": "sources", "items": made.sources}]}
    return doc if not D.validate(doc) else None


def _slug(text: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(text).lower())).strip("-")[:80] or "general"


def _terms_named(question: str) -> List[Tuple[int, Dict[str, Any], str]]:
    """Every Glossary term the question names, in its order: (where, term, the words as the member wrote them); a longer name before a
    shorter one inside it, one entry per term."""
    from .nearest import _index
    got: List[Tuple[int, int, Dict[str, Any]]] = []
    for pat, t, _n in _index():
        m = pat.search(question)
        if m and question[max(0, m.start() - 1):m.start()] == "-":
            continue                                                # "anti-dilution" is not dilution
        if m and not any(a < m.end() and m.start() < b for a, b, _ in got) and not any(t is x for _, _, x in got):
            got.append((m.start(), m.end(), t))
    return [(a, t, question[a:b]) for a, b, t in sorted(got, key=lambda x: x[0])]


def _term_phrase(term: Dict[str, Any], written: str, at: int) -> str:
    """A Glossary name as it stands mid-sentence: lower case when the member wrote it so ("the put-call ratio (PCR)"), as written in capitals
    otherwise ("Basel III", "India VIX"), its long name in lower case when only the acronym was written ("GDP"); a bracket that lists several names is left out."""
    name = drop_brackets(str(term.get("term") or ""), comma=True).strip()
    first = name.split()[0] if name.split() else ""
    if (at > 0 and written[:1].islower() or written.isupper()) and first[:1].isupper() and first[1:2].islower():
        name = first[:1].lower() + name[1:]
    return ("the " if name[:1].islower() and len(name.split()) > 1 else "") + name


_PROPER = {"India", "Indian", "Nifty", "Sensex", "Reserve", "Brent", "Dow", "Nasdaq", "Bharat", "Sovereign", "Basel", "SEBI", "RBI"}


_SAYS_ITSELF = re.compile(r"^(?:the |an? )?[A-Za-z0-9()/&' -]{1,40}? (?:is|are|means|refers to) ", re.I)


def _side_said(b: Dict[str, Any]) -> str:
    """One term's side of "X is ...; Y is ...": its first clause after "X is", or as it stands when it already says what something is ("The
    LTP is the price of the most recent trade", never "the last traded price ... is the LTP is ..."). Pure: tested."""
    clause = _sentences(b["text"])[0].split("; ")[0].rstrip(".")
    if _SAYS_ITSELF.match(clause):
        return clause
    return f"{_short(b['term'])} is {_lower_first(clause)}"


def _short(term: str) -> str:
    """"Gross domestic product (GDP)" is GDP; "Fiscal deficit" is the fiscal deficit."""
    m = re.search(r"\(([A-Z][A-Za-z/&-]{1,9})\)$", str(term or ""))
    if m:
        return m.group(1)
    t = drop_brackets(str(term or "")).strip()
    return "the " + t[:1].lower() + t[1:] if t[:1].isupper() and t[1:2].islower() else t


def _figures_in_line_one(line: str, rest: List[str]) -> Tuple[str, List[str]]:
    """A short line one with no figure and no subject matter ("The US figures point in different directions.") takes the figures that
    follow it (the coordinator's read of run 8, CTY-US-01): joined as one sentence within 45 words, else the next sentence leads and the
    short one follows it; words unchanged. Pure: tested."""
    if not line or not rest or re.search(r"\d", line) or len(line.split()) > 10 or not line.rstrip().endswith("."):
        return line, rest
    nxt = str(rest[0] or "")
    if not re.search(r"\d", nxt) or not nxt[:1].isupper():
        return line, rest
    joined = f"{line.rstrip().rstrip('.')}: {_lower_first(nxt)}"
    if D.words_in(joined, {}) <= LINE_ONE:
        return joined, list(rest[1:])
    late = re.search(r"\s(?:after|when)\s(?=[A-Z][a-z]+(?:\s(?:and|or)\s[A-Z][a-z]+)?\s(?:were|was|had|have|has)\s)(.{8,400}[.!?])$", joined)
    if late and D.words_in(joined[:late.start()], {}) <= LINE_ONE:       # the coordinator (28 Dec 2026, point 5): the verdict keeps its figures;
        return joined[:late.start()] + ".", [late.group(1), *rest[1:]]   # "... after X were revised ..." follows as "X were revised ..."
    #                                                                     follows as "X were revised ..."
    if D.words_in(nxt, {}) <= LINE_ONE:
        return nxt, [line, *rest[1:]]
    return line, rest


def _lower_first(text: str) -> str:
    w = text.split()[0] if text.split() else ""
    plain = w in ("A", "An", "The") or (w[:1].isupper() and w[1:2].islower() and w not in _PROPER)
    return text[:1].lower() + text[1:] if plain else text


_TIME_WORDS = re.compile(r"\b(?:now|today|current(?:ly)?|latest|this (?:year|month|week|quarter)|right now|recent(?:ly)?)\b", re.I)


def explanation_line(question: str, line: str) -> str:
    """The coordinator (27 Dec 2026, 17:48, point 2): for "What is X?" (or "What is X, and ...") with X a thing to explain, not a figure of
    now, line one is "FinLit doesn't hold an explanation of X." (VCS-12, CTY-KR-01, CUR-09, BND-05, CMD-19, REG-16); any other line stands."""
    m = re.match(r"^FinLit doesn't hold (?:what )?(.{2,80}?)(?: is| are)?\.$", line or "")
    q = " ".join(str(question or "").split())
    if not m or m.group(1).startswith(("an explanation", "an answer", "a text", "a ranking", "how ", "which ", "whether ", "why ", "when ")):
        return line
    x = m.group(1)
    w = re.match(r"^(?i:what)\s(?:is|are)\s(.{2,80}?)\s{0,2}(?:\?$|,\s{0,2}(?:and|but)\b)", q)
    if not w or w.group(1).strip().lower() != x.strip().lower() or _TIME_WORDS.search(x) or "'s " in x or "\u2019s " in x \
            or re.search(r"\b(?:top|biggest|largest|smallest|main|key|leading|best|worst|highest|lowest|most|least|outlook|forecasts?|prospects?|next \d{1,2}|next (?:year|month|quarter))\b", x, re.I):
        return line
    return _asking_plain(f"FinLit doesn't hold an explanation of {x}.")


def _asking_plain(line: str) -> str:
    """With the explained answers on (#2900, 29 Dec 2026, point 6): a "not held" line quoting the asking back reads "FinLit doesn't hold an
    answer to this question." (ladder.plain_unheld); with them off, the line as it is."""
    from .ladder import branch_rules, plain_unheld
    return plain_unheld(line) if branch_rules() else line


_CUT_END = frozenset("what why how which who whom when where whether set decide decides decided do does did make makes use uses mean means work "
                     "works happen happens and or of to for by with from in on at the a an its their this that".split())
_NOT_HELD_SAID = re.compile(r"^FinLit doesn't hold (.{2,240}?)\.$")


def tidy_not_held(line: str) -> str:
    """_tidy_not_held, then, with the explained answers on, the asking never quoted back (point 6, #2900)."""
    return _asking_plain(_tidy_not_held(line))


def _tidy_not_held(line: str) -> str:
    """The coordinator (28 Dec 2026, #2873 review, point 4): "FinLit doesn't hold X." only when X is a whole phrase. Cut mid-phrase (it ends
    on a question word, a bare verb, "and why", a preposition or an article: "the fund manager decide what", "the expense ratio cap set", "a
    stock buyback and why") or holding the asker ("I", "me"), the line falls back to "FinLit doesn't hold an answer to this question."; "which
    bank has the lowest NPA" is a ranking ("a ranking of banks by NPA"); a question's "my" never comes back as a thing held: "FinLit doesn't
    hold an answer on what happens to a mutual fund if its fund house shuts down." Any other line stands. Pure: tested."""
    m = _NOT_HELD_SAID.match(str(line or "").strip())
    if not m:
        return line
    x = m.group(1).strip()
    if x.startswith(("an answer", "a text", "an explanation of an")) or x == "this ranking":
        return line
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", x)
    if not words or words[-1].lower() in _CUT_END or re.search(r"\b(?:I|me|mine)\b", x) \
            or re.search(r"\b(?:and|or)\s(?:why|how|what|when|where|who)\b", x, re.I):
        return "FinLit doesn't hold an answer to this question."
    m = re.match(r"which\s([a-z]{3,20})\s(?:has|have|had|is|are|was|were)\sthe\s(?:lowest|highest|largest|smallest|biggest|best|worst|most|least)"
                 r"\s(.{2,60})$", x, re.I)
    if m:                                                          # "which bank has the lowest NPA": a ranking of banks by NPA
        noun = m.group(1).lower()
        return f"FinLit doesn't hold a ranking of {noun if noun.endswith('s') else noun + 's'} by {m.group(2)}."
    if _branch_on() and re.match(r"(?:which|whose|whom|who|is|are|was|were|can|could|should|would|will|does|do|did|has|have|better|best|worse|worst|safer|riskier|cheaper|costlier)\s", x, re.I) \
            and not re.search(r"\bmy\b", x, re.I):
        return "FinLit doesn't hold an answer to this question."   # the subject is no noun phrase ("which is better for tax, ELSS or PPF";
                                                                   # the coordinator, 30 Dec 2026, point 9); a ranking is said as one above
    if re.search(r"\bmy\b", x, re.I):
        x = re.sub(r"\bif the\b", "if its", x)
        x = re.sub(r"\b[Mm]y\s(?=[aeiouAEIOU])", "an ", x)
        x = re.sub(r"\b[Mm]y\b", "a", x)
        if re.match(r"(?:what|how|why|when|where|who|whether)\s", x, re.I):
            return f"FinLit doesn't hold an answer on {x[:1].lower() + x[1:]}."
    return f"FinLit doesn't hold {x}."


_HOW_ASKED = re.compile(r"^\s{0,3}(?:how\s(?:long|soon|do|does|did)|when|why)\b", re.I)
_LOCK_ASKED = re.compile(r"\block-?\s?in\b|\blocked\b", re.I)


def plain_gap_asked(question: str) -> bool:
    """The coordinator (28 Dec 2026, #2873, point 3): a "how long / how do / when / why" question not held gets "FinLit doesn't hold an
    answer to this question."; "FinLit doesn't hold <subject>." is only for a figure or a thing asked with what / how much / how many ("How
    long does an IPO refund take?" never "FinLit doesn't hold an IPO refund."). How long a lock-in is asks a figure. Pure: tested."""
    q = str(question or "")
    return bool(_HOW_ASKED.search(q)) and not (re.match(r"^\s{0,3}how long\b", q, re.I) and _LOCK_ASKED.search(q))


def plain_gap(question: str, line: str) -> str:
    """The line, or the plain sentence where plain_gap_asked holds and the line names a subject not held. Pure: tested."""
    line = str(line or "")
    if plain_gap_asked(question) and line.startswith("FinLit doesn't hold ") and not line.startswith("FinLit doesn't hold an answer"):
        return "FinLit doesn't hold an answer to this question."
    return _asking_plain(line)


def held_line(question: str, phrase: str, between: bool = False) -> str:
    """Line one of the honest document (the coordinator, 27 Dec 2026, 12:12): "FinLit doesn't hold <subject>.", never the old "does not
    hold a figure that answers this directly ...; nothing is guessed."; a difference: "FinLit doesn't hold a text on <it>."; no subject read:
    "FinLit doesn't hold an answer to this question." A series FinLit keeps (answerseries: CPI, unemployment, the gold price ...) is never
    said not held: its builder went first and could not read it, so "FinLit couldn't read <subject> just now." (ECO-13)."""
    from .answerseries import asked as series_asked
    if series_asked(question):
        return f"FinLit couldn't read {phrase or 'this figure'} just now; ask again in a few minutes."
    if not phrase:
        return "FinLit doesn't hold an answer to this question."
    phrase = _with_setting(question, phrase)
    return f"FinLit doesn't hold a text on {phrase}." if between else plain_gap(question, tidy_not_held(f"FinLit doesn't hold {phrase}."))


def _with_setting(question: str, phrase: str) -> str:
    """The subject with the setting the question gives it ("the risk" in "What is the risk in futures trading?" is "the risk in futures
    trading"): a bare "FinLit doesn't hold the risk." names nothing (the coordinator, 29 Dec 2026, 19:35 IST). The explained answers only."""
    from .ladder import branch_rules
    q = " ".join(str(question or "").split()).rstrip("?").strip()
    at = q.lower().find(phrase.lower())
    if not branch_rules() or at < 0:
        return phrase
    m = re.match(r"\s(?:for|in|of|on|from|under)\s(?:an?\s|the\s)?[\w&'-]{2,30}(?:\s[\w&'-]{2,30}){0,3}$", q[at + len(phrase):])
    if not m:
        return phrase
    setting = re.sub(r"\b(ipo|etf|sip|nav|f&o|nps|ppf|elss|reit|invit|rbi|sebi|nse|bse|gst|fd)s?\b", lambda x: x.group(0).upper().replace("S", "s") if x.group(0).endswith("s") else x.group(0).upper(), m.group(0))
    return phrase + setting


# The coordinator's A4 (27 Dec 2026, 12:33): where a live FinLit page holds what is asked, the honest document gives that page and says so.
# Narrower than the pages' cue words (site_pages), which only point near: these name the very thing the page shows.
# The live page that shows what is asked, and what it shows, named in line one (the coordinator, 27 Dec 2026, 15:28, point 5: "name the
# subject", never "shows this"). The Trading lab's "market mood" is the tone of news headlines, not a fear-or-greed reading of investors,
# so MKT-22 has no page here.
_PAGE_HOLDS = (
    ("indices", r"\bwhich (?:indices|indexes)\b[^?]{0,30}\b(?:did|have done|performed|returned)\b[^?]{0,12}\b(?:best|worst)\b",       # MKT-04
     "Every NSE index's returns, with its P/E and P/B against its own five years, are"),
    ("fund_insights", r"\bcategor(?:y|ies)\b[^?]{0,40}\b(?:inflows?|outflows?)\b|\b(?:inflows?|outflows?)\b[^?]{0,40}\bcategor(?:y|ies)\b",  # MFD-28
     "Mutual fund inflows and outflows by category, with the month before, are"),
    ("fund_insights", r"\bhow (?:big|large) is the (?:indian\s)?mutual fund industry\b|\bmutual fund (?:industry(?:'s)?\s)?(?:aum|assets)\b",  # MFD-27
     "The mutual fund industry's assets (AUM) and SIP flows each month, with the month before, are"),
    ("results", r"\b(?:report|declare|announce)s?\s(?:their\s)?results\b[^?]{0,20}\b(?:this|next) week\b|\bresults? (?:calendar|dates?)\b",  # NEW-13
     "The days companies declare their quarterly results, this week and next, are"),
    # the coordinator (27 Dec 2026, 17:48, point 1): MKT-14 and MKT-16 were "not held", though Sector Pulse shows each NSE sector's moves and
    # state, and its Sector Rotation view which industries lead the market and which lag; on the Gold and Platinum plans
    ("sector_map", r"\b(?:which|what) (?:nse |indian )?sectors?\b[^?]{0,40}\b(?:led|lagg?(?:ed|ing)|leaders?|laggards?|best|worst)\b",   # MKT-14
     # run 6 (the coordinator, 19:37, d): "this week" is held: the page ranks each week and shows the places each group moved on the week
     "Which industries lead the market and which lag, ranked each week with the places each moved on the week, are", "Sector Rotation",
     "/sectors/rotation", "Gold and Platinum plans"),
    ("sector_map", r"\bsectors?\b[^?]{0,40}\b(?:relative strength|outperform\w*|underperform\w*|beat(?:ing)?)\b[^?]{0,30}\b(?:nifty|market|index)\b",
     "Which industries lead and lag the average industry group are", "Sector Rotation",   # MKT-16: the page's yardstick, never the Nifty
     "/sectors/rotation", "Gold and Platinum plans", "FinLit doesn't hold each sector's strength against the Nifty; "),
    # CTY-IN-01: the sweep (the coordinator, 28 Dec 2026, point 2) found the comparison held: FinLit Learn's "Global growth and China" page
    # gives the IMF's forecasts and India's place among the major economies in its table, so that page is named, never "not held"
    ("learn_docs", r"\bfastest[- ]growing (?:large |major |big )?econom(?:y|ies)\b",
     "Where India stands among the fastest-growing large economies this year, on the IMF's numbers (its growth forecasts for the world, China and "
     "India), is",
     "Global growth and China", "/learn/economy/global-growth-and-china", "", ""),
    # FIS-14 (the same sweep): how the GST Council changes rates, and its latest meeting's changes FinLit records, are on Learn
    ("learn_docs", r"\bGST council\b[^?]{0,80}\b(?:last|latest|recent|previous) meeting\b|\b(?:last|latest|recent) GST council meeting\b",
     "How the GST Council changes rates, and the changes from the latest meeting FinLit records, are", "GST rates and the GST Council",
     "/learn/economy/gst-rates-and-council", "", ""),
)


def page_holding(question: str) -> Optional[Dict[str, str]]:
    """{"to", "label"} of the live FinLit page that shows what the question asks, else None. Pure apart from site_pages' list: tested."""
    from . import site_pages
    for key, rx, what, *own in _PAGE_HOLDS:
        page = site_pages.BY_KEY.get(key)
        if page is not None and re.search(rx, question or "", re.I):
            label, to, plan, before = (own + ["", "", "", ""])[:4]
            return {"to": to or site_pages.link_of(page, {}), "label": label or page.title, "what": what, "plan": plan, "before": before}
    return None


_BACK_REF = re.compile(r"^\s{0,3}(?:please\s|can you\s|could you\s)?(?:explain|simplify|expand on|elaborate on|tell me more about|say more about|"
                       r"go deeper on|break down)\s(?:that|this|it|them|those|these)\b|"
                       r"^\s{0,3}(?:please\s|can you\s|could you\s)?break\s(?:that|this|it|them)\sdown\b", re.I)


NOT_ADVICE = ("This is not advice. FinLit doesn't know your goals, your other money or how much of a loss you could take; a SEBI-registered "
              "investment adviser can look at those with you.")        # the advice document's own line (answeradvice)


def not_advice_last(doc: Optional[Dict[str, Any]], question: str) -> Optional[Dict[str, Any]]:
    """For a question on investing in general that asks for a decision ("is now a good time to invest"; advice.general_moment), the no-advice
    line closes what is said, before the sources and follow-ups (the coordinator, 30 Dec 2026, point 6). Any other question, or a document the
    check refuses with it: as it was. Pure: tested."""
    from .advice import advice_intent, general_moment
    if not doc or not general_moment(question, advice_intent(question)):
        return doc
    blocks = list(doc.get("blocks") or [])
    if any(b.get("kind") == "nothold" and b.get("text") == NOT_ADVICE for b in blocks):
        return doc
    at = next((i for i, b in enumerate(blocks) if b.get("kind") in ("sources", "followups")), len(blocks))
    out = {**doc, "blocks": [*blocks[:at], {"kind": "nothold", "text": NOT_ADVICE}, *blocks[at:]]}
    return doc if D.validate(out) else out


def offered(doc: Optional[Dict[str, Any]], asks: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The honest document with the nearest held questions as its follow-ups (2 or 3; the coordinator, 30 Dec 2026, point 2), when it has
    none; the document as it was if they are too few or the check refuses them. Pure: tested."""
    if not doc or len(asks) < 2 or any(b.get("kind") == "followups" for b in doc.get("blocks") or []):
        return doc
    out = {**doc, "blocks": [*doc["blocks"], {"kind": "followups", "items": [{"text": str(a)} for a in list(asks)[:3]]}]}
    return doc if D.validate(out) else out


def honest(question: str, links: Sequence[Dict[str, Any]] = (), what: str = "") -> Optional[Dict[str, Any]]:
    """The honest document for what FinLit doesn't hold (the coordinator, 27 Dec 2026): line one says what is not held, by its subject
    (ladder's own line: the Glossary term the question asks about, or the X of a clean "What is X?", else no subject); the Glossary's
    meaning of that term follows where the Glossary holds it; then the pages on the question's subject only, as the honest reply already
    chose them (ladder.have_text), else none. Nothing else is said. None for an empty question or a document the check refuses."""
    from . import ladder
    from .nearest import glossary_term
    q = " ".join(str(question or "").split())
    if not q or _BACK_REF.match(q):
        return None                                               # "Explain that to me" with nothing before it asks about no subject
    made = _Made()
    made.question = q
    subject = ladder.asked_subject(q)
    named = _terms_named(_FIRST_CLAUSE.split(q, maxsplit=1)[0])
    several = len(named) >= 2                                       # "What are IRR, TVPI, DPI and PME": each meaning, no one term as subject
    if several and ladder.branch_rules():
        first_term = glossary_term(q)
        several = not (first_term and _meaning_in_setting(q, str(first_term.get("term") or "")))   # "the exit load on a mutual fund": one asked
    terms: List[Dict[str, Any]] = []
    rejected = False
    phrase = subject
    m = re.search(r"\bdifference between ([^?;]{3,160}?)(?:,? and (?=why|how|what|which|when|who|where|is|are|do|does)|,\s{0,2}(?=why|how|what|which)|\?|$)",
                  q, re.I)
    if not m:                                                       # "Rights issue vs bonus issue?", "How is A different from B?" (#2900)
        vs = re.match(r"^\s{0,3}(?:(?:what\sis\s)?(?:an?\s|the\s)?([a-z][\w/&-]{0,30}(?:\s[\w/&-]{1,30}){0,3})\s(?:vs\.?|versus)\s"
                      r"(?:an?\s|the\s)?([\w/&-]{1,30}(?:\s[\w/&-]{1,30}){0,3})|how\s(?:is|are)\s(?:an?\s|the\s)?([\w/&-]{1,30}(?:\s[\w/&-]{1,30}){0,3})"
                      r"\sdifferent\sfrom\s(?:an?\s|the\s)?([\w/&-]{1,30}(?:\s[\w/&-]{1,30}){0,3}))\s{0,2}\??$", q, re.I)
        if vs:
            a, b = (vs.group(1), vs.group(2)) if vs.group(1) else (vs.group(3), vs.group(4))
            m = re.search(r"\bdifference between (.{3,160})$", f"the difference between {a.lower()} and {b.lower()}")
    between = f"the difference between {m.group(1).strip()}" if m and len(m.group(1).split()) <= 12 else ""
    if several or between:                                          # a difference asked is the subject, never one of its terms (GDP / GVA)
        terms = [t for _, t, _ in named[:3]]
        try:                                                        # FIS-04, EDU-02: the side-by-side card's own finder sees every side
            from . import cards as _cards
            alt = (_cards.many_terms(q) or _cards.two_terms(q) or []) if between else []
        except Exception:  # noqa: BLE001
            alt = []
        if len(alt) > len(terms) or (between and len(alt) >= 2 and len(alt) == len(terms)):
            terms = list(alt)                                       # the card's sides are the two compared (rights v bonus issue, #2900)
        if between and not len(alt) == len(terms) > 0:                                                 # REG-06: a term that only qualifies a thing compared ("SEBI-registered") is no thing
            sides = [x.strip().lower() for x in re.split(r",\s{0,2}(?:and\s|or\s)?|\s(?:and|or)\s", m.group(1)) if x.strip()]
            terms = [t for t in terms if any(_bare_name(str(t.get("term") or "")) and x.endswith(_bare_name(str(t.get("term") or ""))) or
                                             x.endswith(str(t.get("term") or "").lower()) for x in sides)]
        phrase = between
    elif what:
        phrase = what                                               # B: the size asked or the measure compared is the subject, never a term in it
    else:
        term = glossary_term(q) if subject else None
        if term is None and subject:
            try:                                                    # "What is the coupon of a bond?": the card's own finder (#2900)
                from . import cards as _cards
                term = _cards.define_term(q)
                subject = phrase = str(term.get("term") or "").strip() if term else subject
            except Exception:  # noqa: BLE001
                term = None
        if not subject and re.match(r"^(?:what|who)\s(?:is|are)\s(?:an?\s)?[^,?]{2,60}(?:,|\?|$)", q, re.I):
            term = glossary_term(q)                                 # DEA-20: "What is a demerger, and ...": the Glossary's term is the subject
            subject = str((term or {}).get("term") or "").strip() if term and _meaning_asked(q, str(term.get("term") or "")) else subject
        if term and _meaning_in_setting(q, str(term.get("term") or "")):
            subject = str(term.get("term") or "").strip()               # "What is book building in an IPO?": the term is the subject (B)
        written0 = next((w for a, t, w in named if t is term), "") if term else ""
        if term and written0 and not _is_the_subject(q, written0):
            term, rejected = None, True                                            # CUR-09: "real effective exchange rate" asks REER, not the exchange rate
        if term and re.sub(r"^the\s", "", subject or "", flags=re.I) == str(term.get("term") or "").strip():   # PFT-05: "the 50/30/20 ... rule"
            terms = [term]
            at = next((a for a, t, _ in named if t is term), -1)
            written = next((w for a, t, w in named if t is term), "")
            phrase = _term_phrase(term, written, at)
            owner = re.search(r"\b((?:[A-Z][\w&.-]*\s){0,3}[A-Z][\w&.-]*(?:'s|\u2019s))\s" + re.escape(written), q) if written else None
            phrase = f"{owner.group(1)} {re.sub(r'^the ', '', phrase)}" if owner else phrase   # "Bajaj Finance's ROE", not "the ROE" (COM-11)
    if what and not phrase:
        phrase = what                                               # B: the measure compared, the size asked
    if phrase and D.typed_figure(phrase):
        phrase = ""                                                 # "the 50/30/20 budgeting rule": a figure needs a source, so no subject
    verdict = held_line(q, phrase, bool(between))
    # the coordinator (27 Dec 2026, 16:33, point C): the line naming the asked part is a stronger claim than the old sentence: only when no
    # page found for the question speaks of its subject (the honest reply's links are those pages); else the old sentence, the page linked
    on_subject = [x for x in links or [] if str((x or {}).get("to") or "").startswith("/") and str((x or {}).get("label") or "").strip()
                  and str(x.get("to")).rstrip("/") not in ("/glossary", "/learn", "/stocks")]
    fed = bool(ladder.value_ask(q) or ladder.index_ask(q))          # a feed route FinLit keeps answers it (MKT-07: the index feed's P/E)
    report = (lambda question: "" if on_subject or fed else reported_line(question))   # noqa: E731
    from .answerseries import asked as _series_asked
    one_term = len(terms) == 1 and not several and not _meaning_asked(q, str(terms[0].get("term") or ""))
    listed = several and not between and _meanings_listed(q, [str(t.get("term") or "") for t in terms])
    if not between and not listed and not _series_asked(q) and (rejected or one_term or verdict == "FinLit doesn't hold an answer to this question."):
        verdict = report(q) or verdict                            # the asked part with its subject (CUR-09, TRD-08, M5-Q9), never a term's name
    if not terms:                                                    # no meaning held follows: "What is X?" unheld is its explanation
        verdict = explanation_line(q, verdict)
    named_x = re.match(r"FinLit doesn't hold (?:an explanation of |an answer on )?(.{2,200}?)\.$", verdict)
    found = ladder.found_on_pages(q, named_x.group(1)) if named_x and not verdict.startswith("FinLit doesn't hold an answer to") else None
    if found:                                                        # the Glossary or a Learn FAQ holds something on it: never "doesn't
        verdict = "FinLit doesn't hold an answer to this question."  # hold X", the plain sentence with that page linked (#2873 point B)
        made.source({"source": f"FinLit {found['label']}" if not found["label"].startswith("FinLit") else found["label"], "link": found["to"]})
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": verdict}]
    academy = ladder.academy_risk(q) if ladder.branch_rules() and verdict.startswith("FinLit doesn't hold") else ""
    if academy:                                                      # the F&O Academy holds the risk: never "doesn't hold" (29 Dec 2026)
        sid = made.source({"source": "FinLit F&O Academy", "link": "/learn/fno-academy"})
        blocks = [{"kind": "verdict", "text": academy, "sources": [sid]}]
        terms = []
    kind, name = "concept", subject
    page = page_holding(q)
    if page:                                                         # A4: the live page holds it; said, with its link, never "not held"
        learn = page["to"].startswith("/learn/")                       # a dated Learn page: named as Learn's, never "kept up to date"
        sid = made.source({"source": f"FinLit {'Learn' if learn else ''}: {page['label']}".replace(" :", ":"), "link": page["to"]})
        plan = f" (on the {page['plan']})" if page.get("plan") else ""
        named = re.match(r"(?:India|FinLit|SEBI|RBI|NSE|BSE)\b", page["what"])         # a name keeps its capital after "; " (CTY-IN-01)
        what = page["what"] if not page.get("before") or named else page["what"][:1].lower() + page["what"][1:]
        where = f"on FinLit Learn's page \"{page['label']}\"" if learn else f"on FinLit's {page['label']} page{plan}, kept up to date"
        blocks = [{"kind": "verdict", "text": f"{page.get('before') or ''}{what} {where}: finlitventures.com{page['to']}.", "sources": [sid]}]
        terms = []
    for term in terms:
        if not (str(term.get("term") or "").strip() and str(term.get("meaning") or "").strip() and term.get("id")):
            continue
        meaning = " ".join(str(term["meaning"]).split())
        if D.words_in(meaning, {}) > 120:
            continue                                                # a meaning not shown is no source (M5-Q9's two terms)
        sid = made.source({"source": f"FinLit Glossary › {term['term']}", "link": f"/glossary#{term['id']}"})
        if D.typed_figure(str(term["term"])) and not _meaning_asked(q, str(term["term"])):
            continue                                                # TRD-03: "Moving average (50-day, 200-day)" as a term name stands only in line one
        if D.typed_figure(meaning) and len(terms) > 1 and not between:
            continue                                                # several terms (M5-Q9): a meaning with figures is not shown, as before;
                                                                    # two compared are side by side, each figure a Glossary cell (#2900)
        if sid and D.typed_figure(meaning):
            meaning = made.named(meaning, sid, "")                  # PFT-05: "about 50% for needs": each figure a cell of the Glossary entry
            if D.typed_figure(meaning):
                continue
        if sid:
            blocks.append({"kind": "definition", "term": str(term["term"]), "text": meaning, "source": sid})
    for x in links or []:
        to, label = str((x or {}).get("to") or ""), str((x or {}).get("label") or "").strip()
        if to.startswith("/") and to.rstrip("/") not in ("/glossary", "/learn", "/stocks") and label:
            made.source({"source": label, "link": to})
    defs = [b for b in blocks if b["kind"] == "definition"]
    if listed and len(defs) >= 2:                                   # MFD-12: "What are the Sharpe ratio, standard deviation and maximum
        first = defs[0]                                             # drawdown?": the meanings asked lead, each with its term; nothing "not held"
        line = f"{first['term']}: {_sentences(first['text'])[0].rstrip('.')}."
        if D.words_in(line, {}) <= LINE_ONE:
            blocks = [{"kind": "verdict", "text": line, "sources": [first["source"]]},
                      *([{**first, "text": " ".join(_sentences(first["text"])[1:])}] if _sentences(first["text"])[1:] else []),
                      *[{**b, "text": f"{b['term']}: {b['text']}"} for b in defs[1:]]]
            defs = [b for b in blocks if b["kind"] == "definition"]
    things = [x for x in re.split(r",\s{0,2}(?:and\s|or\s)?|\s(?:and|or)\s", m.group(1)) if x.strip()] if between and m else []
    if between and len(defs) >= 2 and len(defs) == len(things):     # every term held: the meanings side by side, then only that no text compares them
        side = "; ".join(x if not i else _lower_first(x) for i, x in enumerate(_side_said(b) for b in defs)) + "."
        side = side[:1].upper() + side[1:]
        if D.words_in(side, {}) <= LINE_ONE:
            blocks = [{"kind": "verdict", "text": side, "sources": [b["source"] for b in defs]},
                      {"kind": "nothold", "text": "FinLit holds no text comparing them."}]
        else:                                                       # the coordinator (27 Dec 2026, 16:01, FIS-04): the meanings side by side
            first = defs[0]
            line = f"{first['term']}: {_sentences(first['text'])[0].rstrip('.')}."
            blocks = [{"kind": "verdict", "text": line, "sources": [first["source"]]},
                      *([{**first, "text": " ".join(_sentences(first["text"])[1:])}] if _sentences(first["text"])[1:] else []),
                      *[{**b, "text": f"{b['term']}: {b['text']}"} for b in defs[1:]],   # run 6, EDU-02: each meaning says whose it is
                      {"kind": "nothold", "text": "FinLit holds no text comparing them."}]
    if terms and not defs and not between and not several and not page:
        blocks[0] = {"kind": "verdict", "text": held_line(q, "", False)}   # A2: a held term whose meaning can't be shown is still never "not held" (TRD-03)
    from .answerseries import asked as _series
    asked_line = "" if _meaning_asked(q, defs[0]["term"] if len(defs) == 1 else "") else \
        (report(q) or (held_line(q, "", False) if on_subject or fed or (ladder.branch_rules() and _HOW_OFTEN.match(q))
                       or _meaning_unasked(q, defs) else ""))
    # "How often does the RBI change the repo rate?" asks how often: never the meaning first (the coordinator, 29 Dec 2026, B)
    if not between and not several and len(defs) == 1 and (_series(q) or asked_line):
        # the coordinator (27 Dec 2026, 15:28, points 2 and 3): the meaning leads only when the meaning is asked; a figure or a judgement
        # asked is named first, by its subject ("FinLit doesn't hold how quickly repo rate cuts reach home-loan rates."), and a series that
        # could not be read stays "FinLit couldn't read ... just now": a definition never hides a failure. The meaning follows.
        later = later_part(q)
        rest = part_line(later, q) if later else ""
        first = blocks[0]["text"] if _series(q) else asked_line
        named = [{**d, "text": f"{d['term']}: {d['text']}"} for d in defs] if _meaning_unasked(q, defs) and not _series(q) else defs
        blocks = [{"kind": "verdict", "text": first}, *named,      # a meaning not asked follows, saying whose it is ("Repo rate: ...")
                  *([{"kind": "nothold", "text": rest}] if rest and not rest.endswith("the other part asked.") and not _series(q) else [])]
    elif not between and not several and len(defs) == 1 and "{held." in defs[0]["text"] and not _meaning_asked(q, str(defs[0]["term"])):
        blocks = [{"kind": "verdict", "text": held_line(q, "", False)}, *defs]   # TRD-03: "which stocks crossed ...": the meaning follows, never leads
    elif not between and not several and len(defs) == 1:          # the coordinator's A2 (27 Dec 2026): a held term is never "not held"
        b = defs[0]
        first = _sentences(b["text"])[0].rstrip(".")
        line = f"{b['term']}: {first}."                         # the Glossary's own line: "Inflation: the rate at which prices ..."
        if D.words_in(line, {}) <= LINE_ONE:
            q2 = _FIRST_ASKED.sub(", and ", q, count=1) if (ladder.branch_rules() and _FIRST_ASKED.search(q) and "," not in q
                                                             and _COMPARED_CLAIM.search(q) and _meaning_in_setting(q, str(b["term"]))) else q
            later = later_part(q2)
            rest = part_line(later, q2) if later else ""
            rest = "" if rest.endswith("the other part asked.") else rest
            asked = _figure_asked(q, str(b["term"]), later)          # MKT-07: "the Nifty's P/E now" is what isn't held, named
            if asked:
                rest = asked[:-1] + (", or on " + rest[len(_ON):] if rest.startswith(_ON) else ".")
            if not rest and not _only_meaning(q, str(b["term"])):    # #2900 c: the meaning that was asked is the whole answer
                rest = "Beyond this meaning, FinLit doesn't hold an answer to this question."
            more = _sentences(b["text"])[1:]
            blocks = [{"kind": "verdict", "text": line, "sources": [b["source"]]},
                      *([{**b, "text": " ".join(more)}] if more else []),
                      *([{"kind": "nothold", "text": rest}] if rest else [])]
    for b in blocks:                                                # PFT-05: "50/30/20" in a Glossary name is the entry's own figure, named by it
        sid = b.get("source") or (b.get("sources") or [None])[0]
        if sid and isinstance(b.get("text"), str) and D.typed_figure(b["text"]):
            b["text"] = made.named(b["text"], sid, "")
    if made.cells and not any(b["kind"] == "scope" for b in blocks):
        blocks.insert(1, {"kind": "scope", "text": "From FinLit's Glossary."})
    if made.sources:
        blocks.append({"kind": "sources", "items": made.sources})
    doc = {"v": D.VERSION, "type": kind, "subject": {"kind": "concept", "id": _slug(name or "not-held"), "name": name or q[:80]},
           "private": False, "cells": made.cells, "blocks": blocks}
    return None if D.validate(doc) else doc
