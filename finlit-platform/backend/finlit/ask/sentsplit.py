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
