"""One linear sentence splitter for question and reply text (CodeQL, #2873: a split on a whitespace run between look-arounds was flagged as
polynomial on text a member types). Whitespace is collapsed first, then the text is split on a single space with the same look-behind and
look-ahead, so no pattern ever walks a run of blanks. Pure."""
import re
from functools import lru_cache
from typing import List

STARTS = "A-Z₹$0-9*("


@lru_cache(maxsize=16)
def _splitter(ends: str, starts: str) -> "re.Pattern[str]":
    return re.compile(r"(?<=[" + re.escape(ends) + r"]) (?=[" + starts + r"])")


def drop_brackets(text: str, comma: bool = False) -> str:
    """The text without its bracketed parts "( ... )" (no bracket inside), each with the blanks before it; with comma, only those holding a
    comma. Linear: found by position, never by a pattern that walks a run of blanks (CodeQL, #2873). Pure."""
    s = str(text or "")
    out, at = [], 0
    while True:
        i = s.find("(", at)
        j = s.find(")", i + 1) if i >= 0 else -1
        if i < 0 or j < 0:
            break
        inner = s[i + 1:j]
        if "(" in inner:                   # an opening bracket inside: the later one is the group's start
            out.append(s[at:i + 1])
            at = i + 1
            continue
        if comma and "," not in inner:
            out.append(s[at:j + 1])
        else:
            out.append(s[at:i].rstrip())
        at = j + 1
    out.append(s[at:])
    return "".join(out)


def sentences(text: str, starts: str = STARTS, ends: str = ".!?…", lines: bool = False, bars: bool = False) -> List[str]:
    """The sentences of a text: a sentence ends at one of `ends` followed by a blank and one of `starts`. With lines, each line is split on
    its own (a line break always ends a sentence); with bars, " | " also ends one. Blank pieces are dropped when lines or bars are asked."""
    chunks = str(text or "").split("\n") if lines else [str(text or "")]
    out: List[str] = []
    rx = _splitter(ends, starts)
    for chunk in chunks:
        flat = " ".join(chunk.split())
        for part in (flat.split(" | ") if bars else [flat]):
            out.extend(rx.split(part))
    return [s for s in out if s] if (lines or bars) else out
