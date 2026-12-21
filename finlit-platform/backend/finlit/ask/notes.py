"""Task #866 (FinLit AI plan B7, never a dead end; the owner's Multibagg and FinLit member run of 20 Dec 2026, M6): an answer never ends as a
working note or planning text.

Seen that day: two final replies were only a note the model wrote to itself ("SBI's presentation search timed out", Q5 and Q6), and one answer
kept planning text in it ("One last web search ...", Q3). Pure checks, no model, used in four places:

  - ask/engine.no_answer: a reply that is only a working note, a plan or a timeout message (`only_note`) is no answer, reason "working_note".
    It falls to the next rung exactly like an empty answer: the stand-in engine, then FinLit's own data (the B3 cards, the figures read), then
    "what FinLit has on this" (ask/ladder.py). Its words are cleared from the member's screen.
  - ask/api.py: a full answer keeps its content and loses the plan and timeout sentences (`cut`), counted as "notes_cut".
  - ask/drill.py (the daily drill) and ask/check.py (the Answer check): an answer that still holds a note (`found`) is counted (target 0) and
    a drill answer that is only a note is a dead end.

Three kinds of sentence:
  NOTE       a plan of the model's next step ("Let me search ...", "I'll now check ...", "One last web search ...", "Searching filings...") or a
             tool's timeout or failure ("SBI's presentation search timed out"). Never part of an answer: cut.
  NARRATION  the model telling its own steps in the past ("I found ...", "I searched ...", "I couldn't find ..."). Kept in a full answer (it may
             carry a figure), but not counted as substance when judging whether a reply is only a note.
  substance  everything else.

A CORRECTION counts as a NOTE (the owner's signed-in check of 21 Dec 2026): a sentence or heading about an earlier answer, a draft or a page
correction ("My earlier answer cited this remark as p.5; the correct page is p.6.", "1. Why the earlier answer changes", "My earlier answer named
RBL without establishing it was the highest; that was incorrect."). The member reads one finished answer and never saw a draft, so it is cut;
the rewrite passes are also told so (CLEAN_REWRITE, ask/api.py).
"""
from __future__ import annotations

import re
from typing import List, Tuple

_LEAD = r"^[\s>*_\-•·]*(?:\d+[.)]\s+)?(?:(?:ok(?:ay)?|now|next|first|then|finally|alright|so|right|great),?\s+)?"
# Retrieval steps only: "Let's look at three ratios" or "Let me explain" frames an answer and is kept; "Let me search ..." is a plan.
_STEP = (r"(?:search|check|find|pull|fetch|read|try|get|gather|verify|confirm|compile|dig|query|call|run|open|retrieve|grab|scan|browse|hunt|"
         r"look\s+(?:up|for|into|through)|searching|checking|trying|fetching|pulling|reading|gathering|digging|querying|running|opening|retrieving|"
         r"scanning|browsing|looking\s+(?:up|for|into|through))")
PLAN = re.compile(
    _LEAD + r"(?:let me|i'll|i will|i'm going to|i am going to|i'm gonna|i need to|i should|i must|i have to|i want to|we'll|we will|"
    r"we need to|i'm|i am)\s+(?:now\s+|also\s+|first\s+|quickly\s+|just\s+|then\s+|next\s+|still\s+|try\s+to\s+|going\s+to\s+)*" + _STEP + r"\b",
    re.I)
ONE_MORE = re.compile(_LEAD + r"(?:one|a|another)\s+(?:last|more|final|quick|further|second|third)\s+(?:quick\s+)?(?:web\s+|google\s+|online\s+)?"
                      r"(?:search|look|check|lookup|look-up|try|attempt|query|pass|read)\b", re.I)
STATUS = re.compile(_LEAD + r"(?:searching|looking up|looking for|checking|trying|fetching|pulling|reading|gathering|querying|retrieving|scanning)\b"
                    r"[^.!?]{0,120}(?:\.\.\.|…|:)\s*$", re.I)
TIMEOUT = re.compile(r"\b(?:timed[\s-]?out|times out|returned (?:nothing|no results?|an error|empty)|came back (?:empty|with nothing)|errored(?: out)?|"
                     r"failed to (?:load|return|respond|open|fetch)|did not (?:load|return anything|respond)|didn't (?:load|return anything|respond)|"
                     r"no results? (?:came back|were returned))\b", re.I)
# The model's own tools only (a market outage, "NSE's website timed out on 24 Feb 2021", is a fact and stays).
TOOLISH = re.compile(r"\b(?:search(?:es)?|look-?ups?|fetch(?:es)?|tools?|tool calls?|quer(?:y|ies)|downloads?|pdfs?|links?|urls?|api calls?)\b", re.I)
NARRATION = re.compile(_LEAD + r"(?:i|i've|i have|i had|i was|we|we've)\s+(?:also\s+|now\s+|already\s+|just\s+|then\s+)*"
                       r"(?:found|searched|tried|checked|looked|pulled|fetched|read|got|gathered|retrieved|queried|ran|opened|scanned|"
                       r"could(?:n't| not) (?:find|get|retrieve|access|open|load|locate)|was(?:n't| not) able to|been unable|unable to|"
                       r"still need|need(?:ed)? to)\b", re.I)
# FinLit's own lines that can stand under any answer (ask/service.py markers): never substance, never a note.
CORRECTION = re.compile(
    r"\b(?:my|our)\s+(?:earlier|previous|prior|first|original|initial)\s+(?:answer|reply|response)s?\b"
    r"|\b(?:the|this|that)\s+(?:earlier|previous|prior|first|original|initial)\s+answers?\b"
    r"|\b(?:my|our)\s+(?:earlier\s+|previous\s+|first\s+)?draft\b"
    r"|\b(?:i|we)\s+(?:earlier|previously|initially)\s+(?:said|stated|cited|named|gave|wrote|quoted|answered|reported)\b"
    r"|\b(?:i|we)\s+(?:was|were|had been)\s+(?:wrong|incorrect|mistaken)\b"
    r"|\bthe\s+correct\s+(?:page|figure|citation|source)\s+is\b|^\W*(?:correction|erratum)\s*:", re.I)
# The rewrite passes (ask/api.py: the summary stance, growth and "not disclosed" checks) end their request with this, so the rewrite reads as
# one finished answer (task #866, the owner's check of 21 Dec 2026).
CLEAN_REWRITE = ("\n\nThe member never saw the first answer: write one finished answer as if it were the first. Never mention an earlier answer, "
                 "a draft, a correction, a corrected page or that anything was checked again.")
OWN = ("(cut short; ask for the rest)", "(incomplete: FinLit AI ran out of time", "(stopped early: FinLit AI could not finish")
SPLIT = re.compile(r"(?<=[.!?…])\s+(?=\S)")
MIN_WORDS = 12          # a reply with less substance than this (or MIN_WORDS_NO_FIGURE words and no figure) is only a note
MIN_WORDS_NO_FIGURE = 25


def kind(sentence: str) -> str:
    """"note", "narration" or "substance" for one sentence. Pure: tested."""
    s = sentence.strip()
    if not s:
        return "substance"
    if PLAN.search(s) or ONE_MORE.search(s) or STATUS.search(s):
        return "note"
    if TIMEOUT.search(s) and TOOLISH.search(s):
        return "note"
    if CORRECTION.search(s):
        return "note"
    if NARRATION.search(s):
        return "narration"
    return "substance"


def _sentences(line: str) -> List[str]:
    return [p for p in SPLIT.split(line) if p.strip()]


def _skip(line: str) -> bool:
    """A line never split into sentences: a table row, a code fence, a link-only line, a "Sources:" line, FinLit's own marker."""
    s = line.strip()
    return (not s or s.startswith("|") or s.startswith("```") or s.lower().startswith(("sources:", "source:")) or s.startswith(OWN)
            or bool(re.fullmatch(r"[\s\-*•]*(?:\[[^\]]*\]\()?https?://\S+\)?\s*", s)))


def cut(text: str) -> Tuple[str, int]:
    """The answer without its NOTE sentences (plans, timeouts), and how many were cut. A line left empty goes; the rest of a line keeps its
    words and order. Pure: tested."""
    out: List[str] = []
    n = 0
    for line in (text or "").split("\n"):
        if _skip(line):
            out.append(line)
            continue
        m = re.match(r"^(\s*(?:[-*•]|\d+[.)])\s+|\s*#+\s+|\s*>\s*)?", line)
        head = m.group(1) or "" if m else ""
        parts = _sentences(line[len(head):])
        kept = [p for p in parts if kind(p) != "note"]
        if len(kept) == len(parts):
            out.append(line)
            continue
        n += len(parts) - len(kept)
        if kept:
            out.append(head + " ".join(p.strip() for p in kept))
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return cleaned, n


def _substance(text: str) -> Tuple[int, bool]:
    words, figure = 0, False
    for line in (text or "").split("\n"):
        s = line.strip()
        if not s or s.startswith(OWN) or s.lower().startswith(("sources:", "source:")) or s.startswith("```"):
            continue
        for p in ([s] if s.startswith("|") else _sentences(s)):
            if kind(p) != "substance":
                continue
            p = re.sub(r"https?://\S+", " ", p)
            w = re.findall(r"[^\W_]+(?:[.,'’%][^\W_]+)*%?", p)
            words += len(w)
            figure = figure or bool(re.search(r"\d", p))
    return words, figure


def only_note(text: str) -> bool:
    """True when a reply is no answer for the member: it holds a note or the model's own narration, and too little else (fewer than MIN_WORDS
    words of substance, or fewer than MIN_WORDS_NO_FIGURE with no figure). A short plain answer with no note is an answer. Pure: tested."""
    t = (text or "").strip()
    if not t:
        return False
    marked = False
    for line in t.split("\n"):
        if _skip(line):
            continue
        if any(kind(p) != "substance" for p in _sentences(line.strip())):
            marked = True
            break
    if not marked:
        return False
    words, figure = _substance(t)
    return words < MIN_WORDS or (words < MIN_WORDS_NO_FIGURE and not figure)


def found(text: str) -> bool:
    """True when an answer shown to a member still holds a working note or planning text (a NOTE sentence), or is only a note. The drill's
    and the Answer check's count, target 0. Pure: tested."""
    return cut(text or "")[1] > 0 or only_note(text or "")
