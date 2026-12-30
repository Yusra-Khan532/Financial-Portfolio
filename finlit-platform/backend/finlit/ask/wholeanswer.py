"""The whole held answer (the coordinator, 30 Dec 2026; the owner's rule: an answer explains, "not just the value"). A reply led by a Learn
FAQ row showed only the row's first sentence, the pack's line one. With the explained answers on (ladder.branch_rules), the rest of the
row's own answer on its page follows as a designed document:
line one (unchanged) -> "What it means" (the next sentences, one point each, whole and in their order) -> the worked example as its own block
("Example, on made-up figures") -> what to watch or the limit, last -> sources and follow-ups.
A sentence that does not stand alone (It, This, They, That is why ...) stays joined to the one before it. A sentence pointing to another
row ("as the answer on X explains") is never printed: that row becomes the first follow-up. Each sentence goes through the advice guard, and
one pointing at the page ("above", "below", "here", "this page") is left out. Figures become text cells of the row's page, as line one's
do. A document the check refuses is never sent: the reply stands as it was. Pure apart from the Learn pack: tested."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

AUTO_ROWS = 6                      # rows shown at once; the rest as detail, one press away
_JOINED = re.compile(r"^(?:It|Its|This|These|They|Their|That|Those|Such|So|Then|Here|Both|Each|Either|Neither|Which|Thus|Hence)\b")
_EXAMPLE = re.compile(r"^(?:As an? (?:worked )?example|For example|For instance|As an illustration|Illustration|In an? (?:made-up|worked|simple) "
                      r"example|Take|Say|Suppose|Imagine|On assumed figures|On made-up figures|With made-up figures)\b|\bmade-up\b|\bassumed figures\b")
_WATCH = re.compile(r"^(?:But|However|The (?:catch|limit|risk|caveat|danger)|One (?:caution|limit|catch|risk)|Watch|Note that|A caution|"
                    r"The figures? (?:are|is) (?:made up|assumed))\b")
_PAGE_WORDS = re.compile(r"\b(?:above|below|here|this page|this section|the table|the chart|see the)\b", re.I)
_POINTER = re.compile(r",? (?:as|which) the (?:answer|question) on ([^,.;]{3,120}?) (?:explains|shows|sets out|covers)(?=[,.;])|"
                      r"^(?:[^.]{0,160}?) (?:is|are) (?:in|covered in|explained in) the (?:answer|question) on ([^,.;]{3,120}?)\.$", re.I)


def _rows() -> Tuple[Tuple[str, str, str, str, str], ...]:
    from .ladder import _pack_faqs
    return _pack_faqs()


def held_answer(row_question: str, link: str = "") -> Optional[Tuple[str, str, str, str, str]]:
    """The FAQ pair whose question is the row's, word for word, on the row's page when the link names one."""
    want = " ".join(str(row_question or "").split()).lower()
    if not want:
        return None
    path = re.sub(r"^(?:https?://)?[^/]*", "", str(link or "")).split("#")[0].rstrip("/")
    found = [f for f in _rows() if " ".join(f[3].split()).lower() == want]
    on_page = [f for f in found if path and f[1].rstrip("/") == path]
    return (on_page or found or [None])[0]


def _pointer_rows(sentence: str) -> Tuple[str, List[str]]:
    """The sentence without its pointer to another row's answer, and the rows it named."""
    named: List[str] = []

    def cut(m: "re.Match[str]") -> str:
        named.append((m.group(1) or m.group(2) or "").strip())
        return "" if m.group(1) else "\0"
    out = _POINTER.sub(cut, sentence)
    return ("" if "\0" in out else out.strip()), [n for n in named if n]


def _as_question(name: str) -> str:
    """A row named by a pointer, as a follow-up question: its own question when the pack holds it."""
    n = " ".join(name.strip(" \"'\u201c\u201d").split())
    aux = {"do", "does", "is", "are", "can", "the", "a", "an", "did", "will"}
    want = [w for w in re.findall(r"[a-z0-9']+", n.lower()) if w not in aux]
    for f in _rows():
        if [w for w in re.findall(r"[a-z0-9']+", f[3].lower()) if w not in aux] == want:
            return f[3]
    return n[:1].upper() + n[1:] + ("" if n.endswith("?") else "?")


def split_claim(text: str, most: int = D.CLAIM - 4) -> Tuple[str, str]:
    """A point's bold claim and the rest of its words, the whole sentence read in order: the claim ends at the last clause break (a colon, a
    semicolon or a comma) within `most` characters, else at the last space."""
    t = " ".join(text.split())
    if len(t) <= most:
        return t, ""
    cut = max((m.end() for m in re.finditer(r"[;:,](?= )", t[:most]) if m.end() >= 25), default=0) or t[:most].rfind(" ")
    return t[:cut].strip(), t[cut:].strip()


def groups(sentences: Sequence[str]) -> List[str]:
    """One point per thought: a sentence that leans on the one before it stays joined to it."""
    out: List[str] = []
    for s in sentences:
        if out and _JOINED.match(s):
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def parts(answer: str, shown: str) -> Optional[Dict[str, Any]]:
    """The held answer's sentences after line one, sorted into meaning, example and watch, with the rows its pointers name. None when line
    one is not the answer's own start (another row, or a reworded line)."""
    from .faqlead import _sentences
    from .service import reads_like_advice
    ss = [" ".join(s.split()) for s in _sentences(answer)]
    if len(ss) < 2:
        return None
    first = " ".join(str(shown or "").split())
    lead = 1
    if first and not first.startswith(ss[0][:40]):
        return None
    if len(ss) > 2 and ss[1][:40] in first:          # line one already holds two sentences (two parts named)
        lead = 2
    meaning: List[str] = []
    example: List[str] = []
    watch: List[str] = []
    follow: List[str] = []
    for s in ss[lead:]:
        s, named = _pointer_rows(s)
        follow += [_as_question(n) for n in named]
        if not s or _PAGE_WORDS.search(s) or reads_like_advice(s):
            continue
        if _EXAMPLE.search(s) or (example and _JOINED.match(s)):
            example.append(s)
        elif _WATCH.match(s):
            watch.append(s)
        elif example and not watch and re.search(r"\d", s) and not meaning[-1:] == []:
            example.append(s)                        # the sum carried on, on the same figures
        else:
            (watch if watch and _JOINED.match(s) else meaning).append(s)
    if not (meaning or example or watch):
        return None
    return {"meaning": groups(meaning), "example": [" ".join(example)] if example else [], "watch": groups(watch), "follow": follow}


def extend(doc: Dict[str, Any], question: str, lead: Dict[str, Any], row_question: str) -> Dict[str, Any]:
    """The document with the rest of the row's held answer after line one, or the document as it was."""
    from .answergeneral import _Made
    pair = held_answer(row_question, str(lead.get("link") or ""))
    blocks = [dict(b) for b in doc.get("blocks") or []]
    verdict = next((b for b in blocks if b.get("kind") == "verdict"), None)
    if not pair or verdict is None:
        return doc
    shown = str((verdict.get("quoted") or {}).get("text") or "") or D.to_text({**doc, "blocks": [verdict]}).split("\n")[0]
    got = parts(pair[4], shown)
    if not got:
        return doc
    made = _Made()
    made.cells = dict(doc.get("cells") or {})
    made.question = question
    sid = (verdict.get("sources") or [None])[0]
    if not sid:
        return doc
    date = str(lead.get("date") or pair[2] or "")
    told = D.to_text(doc)
    added: List[Dict[str, Any]] = []
    n = 0

    def item(text: str) -> Dict[str, Any]:
        nonlocal n
        n += 1
        claim, rest = split_claim(text)
        return {"claim": made.named(claim, sid, date), **({"meaning": made.named(rest, sid, date)} if rest else {}),
                **({"detail": True} if n > AUTO_ROWS else {})}
    meaning = [m for m in got["meaning"] if m[:50] not in told]
    if len(meaning) >= 2:
        for i in range(0, len(meaning), 5):
            added.append({"kind": "points", "title": "What it means" if i == 0 else "More on what it means",
                          "items": [item(m) for m in meaning[i:i + 5]], "sources": [sid]})
        if len(added[-1]["items"]) < 2:              # a lone last point joins the block before
            last = added.pop()["items"][0]
            added[-1]["items"][-1]["claim"] += " " + last["claim"]
    elif meaning:
        n += 1
        added.append({"kind": "howtoread", "title": "What it means", "text": made.named(meaning[0], sid, date), "sources": [sid]})
    for ex in got["example"]:
        n += 1
        added.append({"kind": "howtoread", "title": "Example, on made-up figures", "text": made.named(ex, sid, date), "sources": [sid]})
    if got["watch"]:
        n += 1
        added.append({"kind": "howtoread", "title": "What to watch", "text": made.named(" ".join(got["watch"]), sid, date), "sources": [sid]})
    if not added:
        return doc
    if made.cells and not any(b.get("kind") == "scope" for b in blocks):
        blocks.insert(blocks.index(verdict) + 1, {"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}." if date else "From FinLit's Learn pages."})
    at = next((i for i, b in enumerate(blocks) if b.get("kind") in ("sources", "followups")), len(blocks))
    at = max(at, next((i + 1 for i, b in enumerate(blocks) if b.get("kind") == "scope"), 0))
    kept: List[Dict[str, Any]] = []
    for blk in added:                                # a block, or a point, the check refuses is left out; the rest stand
        trial = {**doc, "cells": made.cells, "blocks": blocks[:at] + kept + [blk] + blocks[at:]}
        if not D.validate(trial):
            kept.append(blk)
            continue
        if blk["kind"] == "points":
            items = [x for x in blk["items"]
                     if not D.validate({**doc, "cells": made.cells, "blocks": blocks[:at] + kept + [{**blk, "items": [x, x]}] + blocks[at:]})]
            if len(items) >= 2:
                kept.append({**blk, "items": items})
            elif items:
                kept.append({"kind": "howtoread", "title": blk["title"], "text": " ".join(x for x in (items[0]["claim"], items[0].get("meaning")) if x),
                             "sources": blk["sources"]})
    if not kept:
        return doc
    if kept[-1]["kind"] == "howtoread" and D.validate({**doc, "cells": made.cells, "blocks": blocks[:at] + kept + blocks[at:]}):
        return doc
    blocks[at:at] = kept
    if got["follow"]:
        old = next((b for b in blocks if b.get("kind") == "followups"), None)
        asks = list(dict.fromkeys([*got["follow"], *[str(x.get("text")) for x in (old or {}).get("items") or []]]))
        asks = [a for a in asks if a.lower().rstrip("?") != question.lower().strip().rstrip("?")][:3]
        if old is not None:
            old["items"] = [{"text": a} for a in asks]
        elif len(asks) >= 2:
            blocks.append({"kind": "followups", "items": [{"text": a} for a in asks]})
        if old is not None and len(asks) < 2:
            blocks.remove(old)
    out = {**doc, "cells": made.cells, "blocks": blocks}
    return doc if D.validate(out) else out
