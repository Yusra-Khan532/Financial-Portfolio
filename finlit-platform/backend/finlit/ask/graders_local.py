"""The Answer check's grades and the correctness test's judge without an outside model (FinLit AI plan F3, docs/finlit-ai/NO-API.md rows 13 and
14: "code checks and numeric tolerance"). Used only when no grader model can be asked (no key, or the grade failed for want of one); every grade
made here says so (grader "code"), so a run graded by code is never mistaken for one graded by a model.

  answer_grade(question, answer)  the Answer check's three grades (direct, specific, clear: 1 to 5), from the answer's own shape (ask/shape.measure):
                                  direct = the first line names the question's subject and enough of what it asks (direct_of: never a
                                  source, header, table or FAQ line, never "FinLit does not hold...", and a figure alone is not enough); specific = the share of figure lines with
                                  a source mark and a date; clear = short points, no long paragraph, a length in reason.
  bank_grade(row, answer)         the question bank's four grades (rules, dated, direct, clear): rules from the bank's code checks already scored
                                  (bankcheck.fixed), the other three as above.
  fact_judge(row, answer)         a written right answer's figures (amounts, percentages, multiples, read with Indian units) looked for in the
                                  answer within the test's own tolerances (factcheck.matches): all found correct, some partial, none wrong; a right
                                  answer with no figure is left unjudged (words cannot be judged fairly without a model)."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

from .cards import content

_DATE = re.compile(r"\b(?:\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[ –-]+"
                   r"(?:\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4})|FY ?\d{2,4}|Q[1-4] ?FY ?\d{2,4}|TTM|20\d\d)\b")


def _scale(x: float) -> int:
    """0..1 -> 1..5."""
    return max(1, min(5, 1 + round(4 * max(0.0, min(1.0, x)))))


def honest_gap(answer: str) -> bool:
    """The coordinator's decision (22 Dec 2026): an answer whose first line is FinLit's "does not hold a figure that answers this directly" line
    (ask/ladder.HAVE_INTRO) is an honest gap, not an answer: it repeats the question, so it scored as direct, and the head-to-head overstated
    FinLit's own path. Pure: tested."""
    from .ladder import HAVE_INTRO
    first = next((l.strip() for l in (answer or "").split("\n") if l.strip()), "")
    return first.lower().startswith(HAVE_INTRO.lower())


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
    least); a figure then lifts it to 0.8. A line that names the subject but little of the topic gets half its share. Pure: tested."""
    lead = _SENTENCE.split(first.strip(), maxsplit=1)[0]          # the lead is the first sentence: a paragraph matches words by chance
    if _NOT_LEAD.search(lead) or _NOT_LEAD.search(first.strip()):
        return 0.0
    first = lead
    said = _words(first)
    subject = subject_of(question)
    distinct = subject - _GENERIC_SUBJECT or subject
    if distinct and not distinct & said:
        return 0.0
    topic = _words(question) - subject
    if not topic:
        return 0.8 if re.search(r"\d", first) else 0.6
    hits = len(topic & said)
    share = hits / len(topic)
    if hits < max(1, -(-len(topic) // 4)):
        return 0.5 * share
    return max(share, 0.8 if re.search(r"\d", first) else 0.0)


def _three(question: str, answer: str) -> Dict[str, int]:
    from .shape import measure
    m = measure(answer)
    lines = [l.strip() for l in (answer or "").split("\n") if l.strip()]
    first = lines[0] if lines else ""
    direct = direct_of(question, first) if first and not honest_gap(answer) else 0.0   # "FinLit does not hold...": never direct
    figs = m["figures"]
    dated = sum(1 for l in lines if re.search(r"\d", l) and _DATE.search(l))
    specific = 0.5 if not figs else 0.5 * (m["citedFigures"] / figs) + 0.5 * min(1.0, dated / figs)     # no figure at all: neither rewarded nor faulted
    clear = 1.0
    if m["paragraphs"]:
        clear -= 0.25 * m["paragraphs"]
    if m["leadWords"] > 60:                    # a first line that is a whole paragraph
        clear -= 0.5
    if m["longestPoint"] > 45:
        clear -= 0.25
    if m["words"] > 450 or m["words"] < 8:
        clear -= 0.25
    return {"direct": _scale(direct), "specific": _scale(specific), "clear": _scale(clear)}


def answer_grade(question: str, answer: str) -> Optional[Dict[str, Any]]:
    """The Answer check's grade by code (see the module's notes); None for no answer. Pure: tested."""
    if not (answer or "").strip():
        return None
    g = _three(question, answer)
    return {**g, "why": "graded by code (no grader model): first line, sources and dates on figures, length and points", "grader": "code"}


def bank_grade(row: Dict[str, Any], answer: str, fixed_score: float) -> Optional[Dict[str, Any]]:
    """The question bank's grade by code: rules from its code checks' score, the rest as answer_grade. Pure: tested."""
    if not (answer or "").strip():
        return None
    g = _three(row.get("question") or "", answer)
    return {"rules": _scale(fixed_score / 100.0), "dated": g["specific"], "direct": g["direct"], "clear": g["clear"],
            "why": "graded by code (no grader model)", "grader": "code", "model": None}


def fact_judge(row: Dict[str, Any], answer: str) -> Dict[str, Any]:
    """A written right answer judged by its figures, within the test's tolerances. Pure: tested."""
    from .factcheck import amounts_crore, matches, multiples, percents
    gold = str(row.get("goldText") or "")
    want = [("amount", v) for v in amounts_crore(gold)] + [("percent", v) for v in percents(gold)] + [("multiple", v) for v in multiples(gold)]
    if not want:
        return {"verdict": "unjudged", "why": "the right answer has no figure to compare without a model", "by": "code"}
    found = sum(1 for kind, v in want if matches(kind, v, answer or ""))
    verdict = "correct" if found == len(want) else "partial" if found else "wrong"
    return {"verdict": verdict, "why": f"{found} of the right answer's {len(want)} figures stated within tolerance (judged by code, no model)", "by": "code"}
