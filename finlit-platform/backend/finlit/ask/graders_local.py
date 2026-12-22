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


# The strict on-topic test (22 Dec 2026) lives in ask/ontopic.py, shared with the serve path; re-exported here for the grader and its tests.
from .ontopic import (ON_TOPIC, _body, direct_of, honest_gap, on_topic, subject_of, _words)  # noqa: E402,F401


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
