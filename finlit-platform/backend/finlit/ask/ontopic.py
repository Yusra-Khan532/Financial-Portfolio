"""Is an answer on the question? The strict test the head-to-head grader uses (22 Dec 2026), shared with the serve path so a member is never
given an answer none of whose lines is on the question's subject and topic (the coordinator: "an off-topic excerpt is worse than an honest
'not held'").

  direct_of(question, first)   0..1, the first line read as the answer's lead: never a source, header, table, FAQ, pronoun-led or fragment line,
                               never a company the question did not name; it must name the question's subject and enough of what it asks.
  on_topic(question, answer)   0..1, the best stretch of the answer (any sentence, or two side by side) read the same way, without the lead's
                               own rules about the first line; below ON_TOPIC the answer says nothing on the question.
  honest_gap(answer)           the answer opens with one of FinLit's honest not-held lines.

All pure, fast (no I/O, no model), and tested against hand-read answers (docs/finlit-ai/H2H-HANDREAD.md)."""
from __future__ import annotations

import re

from .cards import content


def _body(answer: str) -> list:
    """The answer's lines without the fixed no-model intros (ask/ladder DATA_INTRO, DATA_INTRO_NO_MODEL) and list marks."""
    from .ladder import DATA_INTRO, DATA_INTRO_NO_MODEL
    out = []
    for l in (answer or "").split("\n"):
        l = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", l.strip()).strip()
        if l and l not in (DATA_INTRO, DATA_INTRO_NO_MODEL):
            out.append(l)
    return out


def honest_gap(answer: str) -> bool:
    """The coordinator's decision (22 Dec 2026): an answer that opens (after the fixed no-model intro) with one of FinLit's honest not-held
    lines is an honest gap, not an answer: "does not hold a figure that answers this directly" (ask/ladder.HAVE_INTRO), "holds nothing on X"
    (ladder.UNHELD) or "does not keep" (ask/nodata). They repeat the question, so they scored as direct, and the head-to-head overstated FinLit's
    own path. Pure: tested."""
    from .ladder import HAVE_INTRO, UNHELD
    leads = (HAVE_INTRO, UNHELD.split("{")[0].rstrip(), "FinLit does not keep")
    body = _body(answer)
    return bool(body) and body[0].lower().startswith(tuple(x.lower() for x in leads))


ON_TOPIC = 0.1          # below this on every line, an answer says nothing on the question (the hand-read of 22 Dec 2026)


def _lead_of(line: str) -> str:
    """A line's first sentence, a short label ("Profit.", "Income.") joined to the sentence it heads."""
    parts = [p for p in _SENTENCE.split(line.strip()) if p.strip()]
    if len(parts) > 1 and len(parts[0].split()) <= 2 and parts[0].rstrip().endswith("."):
        return parts[0] + " " + parts[1]
    return parts[0] if parts else ""


def on_topic(question: str, answer: str, named: str = "") -> float:
    """0..1: the best line of the answer, each read by its first sentence as a lead is (a later sentence of a pasted paragraph matches words by
    chance: measured on the hand-read, 22 Dec 2026), without the first line's rules about pronouns and fragments. `named`: the company or
    scheme the page is about, for a question that says "the company" or "this fund" (the serve path knows it; the head-to-head asks without a
    page). Pure: tested."""
    best = 0.0
    for line in _body(answer):
        tail = ""
        src = _SOURCE_LINE.search(line)
        if src:          # "... Source: SEBI circular, 26 Feb 2026.": the text before it is read; its source names the subject, never the topic
            line, tail = line[:src.start()].strip(), line[src.end():]
        lead = _lead_of(line)
        if lead and not _NOT_LEAD.search(lead) and len(_TABLE_RUN.findall(lead)) < 2:
            cite = _CITE.search(line + " " + tail)
            best = max(best, _score(question, lead, named, ((cite.group(1) if cite else "") + " " + tail).strip()))
    return best


# A pasted Learn piece's subject is its doc ("(FinLit Learn: RBI monetary policy › ..."): CBK-03's "the next meeting on 3–5 Feb 2027" names RBI
# only there. The doc name counts for the subject, never for the topic (taken as topic words it let off-topic excerpts through).
_CITE = re.compile(r"\((?:FinLit Learn|FinLit)\s*:?\s*([^›·)]+)")


_SOURCE_LINE = re.compile(r"\bsources?\s*:", re.I)
# A regulator or agency asked about (OWN-AI's measure, 22 Dec 2026: MFD-03 "SEBI's fund categories" hid a line that named the categories): a soft
# subject, not needed when the line carries at least half of what is asked, three words at least.
_AGENCIES = {"sebi", "rbi", "amfi", "imf", "nse", "bse", "mospi", "cbic", "irdai", "pfrda", "fbil", "nsdl", "cdsl", "gstn", "dgft", "nasscom", "siam",
             "fada"}


# The coordinator's decision (22 Dec 2026, 04:10Z): "direct" is not fooled by a lead on another subject, a source or header line, or a figure alone
# (the lead-sentence v1's off-topic leads each scored 4 of 5 for their digit).
_NOT_LEAD = re.compile(r"^(?:#|\||>|q\s*[:.]\s|\(finlit learn)|\bsources?\s*:|:\s*$|\?\s*$|^\*\*[^*]+\*\*[.:]?\s*$|"
                       r"^[\w ,&']{0,40}\b(?:are|is|come|comes) (?:all )?(?:taken )?from\b|^\d*\s*short answers\b|"
                       r"^[\w ,&']{0,40}\b(?:are|is) [\w ]{0,30}'s (?:circulars?|notifications?|releases?|data|reports?)\b|"
                       # a lead that opens on a pronoun points at something the answer never named ("Its net profit rose 5.6%...")
                       r"^(?:its|it|they|their|these|those|this(?! (?:month|week|year|quarter|financial|fiscal|calendar)\b))\b|"
                       # a fragment of a longer text: an enumeration or a continuation ("Third, rates rose:", "SEBI also cut..."), or a list's intro
                       r"^(?:first|second|third|fourth|fifth|finally|also|and|but|so|then|moreover|besides)\b|^\S+ also\b|^\d+ (?:short )?answers\b|"
                       r"^(?:plain |short )?definitions? of\b", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9₹(\"'])|\s*;\s+")
_PAST = {"sold": "sell", "bought": "buy", "grew": "grow", "rose": "rise", "fell": "fall", "paid": "pay", "won": "win", "spent": "spend",
         "held": "hold", "cut": "cut", "raised": "rais", "lost": "los"}
_NOT_SUBJECT = {"india", "indian", "i"}
_GENERIC_SUBJECT = {"bank", "banks", "life", "insurance", "financ", "finance", "fund", "funds", "group", "ltd", "limited", "industri", "industries",
                    "motor", "motors", "company", "corporation", "corp", "services", "servic"}


# A flattened table read as a sentence ("Nil tax up to ₹12 lakh New regime, after rebate Top slab 30% Above ₹24 lakh"): a figure then a capitalised
# word with no punctuation between, more than once.
_TABLE_RUN = re.compile(r"(?:\d%?|lakh|crore|Cr|bn)\s+(?!(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b)[A-Z][a-z]")   # a date is not a cell
# "the company's", "this stock", "this fund": the question is about the page's company or scheme; a lead that names one the question never named
# has assumed it (COM-10 answered as Hindustan Unilever).
_DEICTIC = re.compile(r"\b(?:the|this|that)\s+(?:company|stock|bank|fund|scheme|merger|ipo|insurer|share)(?:'s)?\b", re.I)
_NAME = re.compile(r"\b[A-Z][A-Za-z&.'-]*")
_NOT_NAME = {w.lower() for w in """Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec January February March April June July August September October
November December FY Q1 Q2 Q3 Q4 Cr L Rs India Indian RBI SEBI GST GDP NSE BSE US IST TTM The A An It In On At From For Of By To And Or But""".split()}


def _assumes_a_name(question: str, lead: str) -> bool:
    if not _DEICTIC.search(question) or subject_of(question):
        return False
    asked = {w.lower() for w in re.findall(r"[A-Za-z]+", question)}
    names = _NAME.findall(lead)
    for i, w in enumerate(names):
        base = re.sub(r"(?:'s|[.'&-])+$", "", w).lower()
        if not base or base in _NOT_NAME or base in asked or base.rstrip("s") in asked:
            continue
        if lead.startswith(w) and not (w.isupper() and len(w) > 1) and not re.match(re.escape(w) + r"\s+(?:&\s+)?[A-Z]", lead):
            continue                       # a sentence's first word, alone: an ordinary word written with a capital
        return True
    return False


def _words(text: str) -> set:
    """The text's content words as written (singular, past forms of common verbs mapped), not stemmed: a stem joins words that mean different
    things ("funded" and "Mutual Fund" both stem to "fund")."""
    keep = content(text)
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:[&.-][a-z0-9]+)*", (text or "").lower().replace("'s", "")):
        if keep & content(w):
            w = _PAST.get(w, w)
            out.add(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def subject_of(question: str) -> set:
    """The question's subject words: the ones written with a capital (a company, index, scheme, agency or named concept), not the sentence's
    first word and not "India". Pure: tested."""
    out = set()
    for i, w in enumerate(re.findall(r"[A-Za-z][\w'&.-]*", question or "")):
        if i and (w[0].isupper() or any(c.isupper() for c in w[1:])):
            out |= _words(w)
    return out - _NOT_SUBJECT


def direct_of(question: str, first: str) -> float:
    """0..1: how far the first line's first sentence answers the question. Never a source, header, table or FAQ line; it must name the question's subject (its
    distinctive capitalised words, any one of them) and enough of what is asked (at least a quarter of the other content words, and one at
    least); a figure then lifts it to 0.8. Never a flattened table, and never a company the question did not name when it asks about "the company". A line that names the subject but little of the topic gets half its share. Pure: tested."""
    lead = _SENTENCE.split(first.strip(), maxsplit=1)[0]          # the lead is the first sentence: a paragraph matches words by chance
    if _NOT_LEAD.search(lead) or _NOT_LEAD.search(first.strip()) or len(_TABLE_RUN.findall(lead)) >= 2 or _assumes_a_name(question, lead):
        return 0.0
    return _score(question, lead)


def _score(question: str, text: str, named: str = "", context: str = "") -> float:
    """The core of the test: the text names the question's subject (any distinctive capitalised word of it; a word the text starts the same way
    counts, "Fed" for "Federal") and enough of what it asks (a quarter of the other content words, one at least); a figure lifts it to 0.8."""
    said = _words(text)
    subject = subject_of(question) | (_words(named) if named and _DEICTIC.search(question) else set())
    distinct = subject - _GENERIC_SUBJECT or subject
    around = said | _words(context)
    topic = _words(question) - subject - _NOT_SUBJECT
    hits = len(topic & said)
    share = hits / len(topic) if topic else 1.0
    soft = bool(distinct) and distinct <= _AGENCIES and share >= 0.5 and hits >= 3      # "SEBI's fund categories": a line naming the categories need not name SEBI
    if distinct and not soft and not any(w in around or (len(w) >= 3 and any(x.startswith(w) for x in said)) for w in distinct):
        return 0.0
    if not topic:
        return 0.8 if re.search(r"\d", text) else 0.6
    if hits < max(1, -(-len(topic) // 4)):
        if not subject and hits < 2:      # nothing named to anchor it, one shared word: chance ("world" for "the football world cup in 1966")
            return 0.0
        return 0.5 * share
    return max(share, 0.8 if re.search(r"\d", text) else 0.0)