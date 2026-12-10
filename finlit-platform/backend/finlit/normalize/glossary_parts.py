"""Task #621, pack 06 (Glossary parts): the save check for a term's two optional parts, "Where to find it on FinLit" (`where`) and
"Worked example" (`example`), kept in glossary_data.json. backend/scripts/sync_glossary.py refuses to write the website copy while any
term fails it, and names the term and the words that failed, so an editor sees what to change.

- where: 1 to 3 places, each {label, text, href} plus an optional `code` (a Query builder line); href is a FinLit address ("/..."),
  where "{company}" stands for the company the reader last opened (TCS when none).
- example: 3 to 5 numbered steps with made-up round numbers; "**x**" marks a result.
- Neither part may judge a level (the pack's save check): no cheap, expensive, fairly priced, undervalued, overvalued, healthy level,
  ideal ratio/level, and no "above 20 is good" style rules.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

JUDGING = re.compile(r"\b(cheap|expensive|fairly priced|undervalued|overvalued|healthy level|ideal (ratio|level))\b"
                     r"|\b(above|below|over|under) \d+(\.\d+)? (is|means) (good|bad)", re.I)
KEYS_WHERE = {"label", "text", "href", "code"}


def judging_words(text: str) -> list[str]:
    """Every match of the pack's save-check pattern in `text`, as written."""
    return [m.group(0) for m in JUDGING.finditer(text or "")]


def _texts(term: dict[str, Any]) -> Iterable[str]:
    for w in term.get("where") or []:
        yield from (str(w.get(k) or "") for k in ("label", "text", "code"))
    yield from (str(s) for s in term.get("example") or [])


def check_term(term: dict[str, Any]) -> list[str]:
    """Problems with one term's two parts, in plain words; [] when both are fine or absent (an absent part is hidden on the page)."""
    tid, out = term.get("id", "?"), []
    where, example = term.get("where"), term.get("example")
    if where is not None:
        if not isinstance(where, list) or not 1 <= len(where) <= 3:
            out.append(f"{tid}: Where to find it needs 1 to 3 places")
        else:
            for i, w in enumerate(where, 1):
                if not isinstance(w, dict) or set(w) - KEYS_WHERE or not all(str(w.get(k) or "").strip() for k in ("label", "text", "href")):
                    out.append(f"{tid}: place {i} needs a label, a text and a link (and nothing else but an optional code)")
                elif not str(w["href"]).startswith("/") or str(w["href"]).startswith("//"):
                    out.append(f"{tid}: place {i} links outside FinLit ({w['href']})")
    if example is not None:
        if not isinstance(example, list) or not 3 <= len(example) <= 5 or not all(isinstance(s, str) and s.strip() for s in example):
            out.append(f"{tid}: Worked example needs 3 to 5 steps")
        elif "**" not in " ".join(example):
            out.append(f"{tid}: Worked example never marks its result (**x**)")
    for t in _texts(term):
        bad = judging_words(t)
        if bad:
            out.append(f"{tid}: judging words not allowed: {', '.join(bad)}")
    return out


def check_all(terms: Iterable[dict[str, Any]]) -> list[str]:
    return [p for t in terms for p in check_term(t)]
