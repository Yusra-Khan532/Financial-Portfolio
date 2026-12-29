"""Contradictions an answer's own words make with its own figures, caught by code in the answer check (B3, grader owner; the owner's check of
22 Dec 2026). Used by the answer check's fixed checks for every set (ask/bankcheck.py fixed() for the bank, Iris and members' sets; ask/check.py
fixed_score() for the fixed questions), with or without a grader model. Describes what the text says; changes no answer.

  unchanged_mismatch(text)  "unchanged" (flat, the same as, steady, held at ...) said of two different figures of the same kind in the same
                            clause: "The FY27 interim of ₹12 is unchanged from FY26's ₹11". A rounding is not a change (within 1%, or 0.1 points
                            for percentages); a clause break ("while", "but", "whereas", a semicolon, a new sentence) separates two subjects.
Pure: tested in tests/test_consistency_unchanged.py."""
from __future__ import annotations

import re
from typing import List, Tuple

UNCHANGED = re.compile(r"\b(?:unchanged|flat|the same as|same as|steady|held (?:at|steady)|no change|kept at|maintained at|identical to|"
                       r"stayed at|remained at|stable at)\b", re.I)
CLAUSE = re.compile(r";\s+|(?<=[.!?])\s+|\s+(?:while|but|whereas|although|though|versus|vs\.?|compared with|even as)\s+", re.I)
MAX_CLAUSE = 300    # a longer run without a break is a table or a page, not one statement
_RS = re.compile(r"(?:₹|Rs\.?\s?|INR\s?)\s?(\d[\d,]*(?:\.\d+)?)\s*(lakh crore|lakh|crore|cr\b|bn|billion|mn|million)?", re.I)
_PCT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?%")
_SCALE = {"lakh crore": 1e5, "lakh": 0.01, "crore": 1.0, "cr": 1.0, "bn": 100.0, "billion": 100.0, "mn": 0.1, "million": 0.1}


def _figures(clause: str) -> List[Tuple[str, float, str]]:
    """(kind, value in a common unit, as written) of the rupee amounts and percentages in a clause."""
    out: List[Tuple[str, float, str]] = []
    for m in _RS.finditer(clause):
        unit = (m.group(2) or "").lower()
        out.append(("rs:" + ("amount" if unit else "plain"), float(m.group(1).replace(",", "")) * _SCALE.get(unit, 1.0), m.group(0).strip()))
    for m in _PCT.finditer(clause):
        out.append(("pct", float(m.group(1).replace(",", "")), m.group(0).strip()))
    return out


def _differ(kind: str, a: float, b: float) -> bool:
    if kind == "pct":
        return abs(a - b) > 0.1 + 1e-9
    return abs(a - b) > 0.01 * max(abs(a), abs(b)) + 1e-9


# 24 Dec 2026 (#862, the coordinator; AI-CONTENT's scan of the deep reports): the word binds to its own figure and its own comparison, not to
# every figure in the clause. "Promoters held 54.80%, unchanged over the year, foreign institutions 8.08%" and "Bosch's margin stayed between
# 12.1% and 13.2%: steady" are right; "₹12 is unchanged from FY26's ₹11" and "flat at 24.1% from 22.0%" are not.
STRICT = re.compile(r"\b(?:unchanged|the same as|same as|no change|kept at|maintained at|identical to)\b", re.I)
NOUN = re.compile(r"\bflat(?:-rolled)?\s+(?:steel|products?|rolled|sheets?|panels?|screens?|glass|rate|fee|tax|duty|charge|amount|sum|"
                  r"structure|bottom|bed|file|world|white)\b", re.I)     # flat steel, a flat fee: a kind of thing, not a change
_AT = re.compile(r"^\s*(?:at|of|to|on|near|around|about|roughly|close to|:|,)?\s*(?:at|about|around|roughly|nearly)?\s*$", re.I)
_CMP = re.compile(r"^(?:\s*[\w/]+){0,3}?\s*,?\s*(?:from|on|against|versus|vs\.?|compared with|than|over|(?<=,\s)after|(?<=,)after)\s+(?:(?:\w+'s|the|a|an|its|their|[A-Z]{2}\d{2}|"
                  r"FY\d{2}|\w+)\s+){0,4}?$", re.I)
_LEFT_GAP = 60      # the figure a word is said of sits right before it ("₹12 is unchanged"), with no other figure between


def _all_figures(text: str) -> List[Tuple[int, int, str, float, str]]:
    """(start, end, kind, value, as written) of every rupee amount and percentage, in reading order."""
    out = []
    for m in _RS.finditer(text):
        unit = (m.group(2) or "").lower()
        out.append((m.start(), m.end(), "rs:" + ("amount" if unit else "plain"), float(m.group(1).replace(",", "")) * _SCALE.get(unit, 1.0),
                    m.group(0).strip()))
    taken = [(a, b) for a, b, *_ in out]
    for m in _PCT.finditer(text):
        if not any(a <= m.start() < b for a, b in taken):
            out.append((m.start(), m.end(), "pct", float(m.group(1).replace(",", "")), m.group(0).strip()))
    return sorted(out)


def _apart(kind: str, a: float, b: float, strict: bool) -> bool:
    """Two figures a word calls the same are apart: beyond a rounding for "unchanged" and "the same as" (1%, or 0.1 points), beyond what
    "flat", "steady" or "held" cover, or a hedged "almost unchanged" (3%, or 0.5 points)."""
    if kind == "pct":
        return abs(a - b) > (0.1 if strict else 0.5) + 1e-9
    return abs(a - b) > (0.01 if strict else 0.03) * max(abs(a), abs(b)) + 1e-9


def _bound_pair(clause: str, m: re.Match[str]):
    """The figure the word is said of and the figure it is compared with, when the clause gives both; else None.
    - said of: the figure just after it ("unchanged at ₹11", "flat at 24.1%", "the same as last year: ₹28"), else the one just before it
      ("₹12 is unchanged", "₹240 Cr, flat");
    - compared with: the next figure of the same kind joined to it by "from", "on", "against", "after", "versus" or "than" ("from FY26's ₹11",
      "on FY25's ₹243 Cr", ", after ₹24"). A comparison the word already names without a figure ("the same as a year earlier, after 14.3% in
      Jan–Mar") ends the phrase."""
    figs = _all_figures(clause)
    after = [f for f in figs if f[0] >= m.end()]
    before = [f for f in figs if f[1] <= m.start()]
    said = None
    if after and (_AT.match(clause[m.end():after[0][0]]) or re.match(r"^\s*[\w\s]{0,20}:\s*$", clause[m.end():after[0][0]])):
        said = after[0]
        rest, anchor = after[1:], said[1]
    elif before and m.start() - before[-1][1] <= _LEFT_GAP and not re.search(r"[;()]|\band\b", clause[before[-1][1]:m.start()]):
        # "7.7% more than the ₹2,702 Cr of Jul–Sep 2025 and flat on the ₹2,910 Cr": after "and" the word is said of the sentence's subject
        said = before[-1]
        tail = clause[m.end():]
        if re.match(r"^\s*(?:(?:as|over|in|on|for|since|from)\s+)?(?:a|the|last|its|their)\s+(?:year|quarter|month)", tail, re.I):
            return None                     # "unchanged over the year", "the same as a year earlier": the comparison is named, no figure
        rest, anchor = after, m.end()
    else:
        return None
    if rest and rest[0][2] == said[2] and re.fullmatch(r"\s+and\s+", clause[said[1]:rest[0][0]]) and said[0] > m.end() \
            and not re.search(r"\band\b|\btheir\b|\beach\b|\bboth\b", clause[:m.start()], re.I):
        return said, rest[0]            # "its operating profit held at ₹30.7 Cr and ₹28.7 Cr": one subject, two periods (two subjects say "and")
    for f in rest:
        between = clause[anchor:f[0]]
        if f[2] == said[2] and _CMP.match(between):
            return said, f
        if len(between) > 40 or re.search(r"[;()]", between):
            break
    return None


def _bracketed_pair(clause: str, m: re.Match[str]):
    """A "(28.8% from 28.6%)" after the word, each bracket the word's own figure and its comparison: "It held at NTPC (28.8% from 28.6%) and
    JSW Energy (56.8% from 57.9%)". The first pair apart from the other is returned (the caller applies the tolerance)."""
    tail = clause[m.end():]
    chain = re.match(r"\s+(?:(?:at|for|in)\s+)?(?:[^\s(),;]+\s+){0,4}?[^\s(),;]+\s*\([^()]{0,60}\)(?:\s*(?:,|and|,\s*and)\s+(?:[^\s(),;]+\s+){0,4}?"
                     r"[^\s(),;]+\s*\([^()]{0,60}\))*", tail)
    if not chain:                       # the brackets name what the word is said of: "held at NTPC (…) and JSW Energy (…)", nothing else
        return None
    for b in re.finditer(r"\(([^()]{0,60})\)", chain.group(0)):
        figs = _all_figures(b.group(1))
        if (len(figs) == 2 and figs[0][2] == figs[1][2] and re.fullmatch(r"\s*(?:from|against|vs\.?|versus)\s+", b.group(1)[figs[0][1]:figs[1][0]])
                and _apart(figs[0][2], figs[0][3], figs[1][3], False)):
            return figs[0], figs[1]
    return None


def unchanged_mismatch(text: str) -> List[str]:
    """Each statement that says "unchanged" (flat, steady, held at ...) of a figure and the different figure it is compared with, as
    "₹12 and ₹11". Pure: tested."""
    found: List[str] = []
    for line in (text or "").splitlines():
        for clause in CLAUSE.split(line):
            if not clause or len(clause) > MAX_CLAUSE:
                continue
            for m in UNCHANGED.finditer(clause):
                if NOUN.match(clause, m.start()):
                    continue
                pair = _bound_pair(clause, m) or _bracketed_pair(clause, m)
                hedged = re.search(r"\b(?:almost|nearly|broadly|roughly|about|little|largely|virtually)\s+$", clause[max(0, m.start() - 12):m.start()], re.I)
                if pair and _apart(pair[0][2], pair[0][3], pair[1][3], bool(STRICT.match(m.group(0))) and not hedged):
                    found.append(f"{pair[0][4]} and {pair[1][4]}")
                    break
    return found
