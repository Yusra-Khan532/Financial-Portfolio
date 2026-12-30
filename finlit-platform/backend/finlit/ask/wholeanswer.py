"""The whole held answer (the coordinator, 30 Dec 2026; the owner's rule: an answer explains, "not just the value"). A reply led by a Learn
FAQ row showed only the row's first sentence, the pack's line one. With the explained answers on (ladder.branch_rules), the rest of the
row's own answer on its page follows as a designed document:
line one (unchanged) -> "What it means" (the next sentences, one point each, whole and in their order) -> the worked example as its own block
("Example, on made-up figures"), holding only the example -> "What to watch", last -> sources and follow-ups.
- A sentence that does not stand alone (It, This, They ...) stays joined to the one before it.
- A point's bold part is only a whole clause of 3 to 14 words that says something by itself; a point without one has nothing bold, and when
  fewer than half the points of a box have one, none has.
- The example box ends at the last sentence that uses the example's own figures; its opener ("As a worked example on assumed figures,") goes,
  since the heading says it.
- Every pointer to another row's answer goes, whatever its form: the clause is cut, the sentence kept when it still stands, and the named row
  becomes the first follow-up. A follow-up that is no question, or is off the subject, goes.
- Each sentence goes through the advice guard; one pointing at the page ("above", "below", "here", "this page") is left out. Figures become
  text cells of the row's page, as line one's do; a minus never parts from its number.
A block or point the check refuses is left out; the reply never loses what it had. Pure apart from the Learn pack: tested."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

AUTO_ROWS = 6                      # points shown at once; the rest as detail, one press away
BOX = D.POINTS_MOST                # the most points a box holds (the document's own limit, 8: one box)
PARAGRAPH = 100                    # the most words of one text block's paragraph (the check allows 110; the cells' words may count more)
MEANS, EXAMPLE, WATCH = "What it means", "Example, on made-up figures", "What to watch"
SOURCE_NAME = 200                  # the most characters of a source's name the page draws
_JOINED = re.compile(r"^(?:It|Its|This|These|They|Their|That|Those|Such|So|Then|Both|Each|Either|Neither|Which|Thus|Hence)\b")
_OPENER = re.compile(r"^(?:As an? (?:worked |simple |round )?example(?: (?:on|using|with) [^,]{1,140})?|Example \([^()]{1,60}\)|"
                     r"For (?:example|instance)|In an? (?:made-up|worked|simple) example|On (?:assumed|made-up) figures|With made-up figures|"
                     r"As an illustration)\s{0,2}[,:]\s{0,2}")
_EXAMPLE = re.compile(r"^(?:Suppose|Imagine|Say|Take)\b|\bmade-up\b|\bassumed figures\b")
_WATCH_SAID = re.compile(r"^What to watch\s{0,2}[:\u2014-]\s{0,2}", re.I)
_WATCH = re.compile(r"^(?:Watch|The (?:catch|caveat)|One (?:caution|catch)|A caution)\b")
# A pointer at the page only (the coordinator, 30 Dec 2026, point 2): never "12.5% above ₹1.25 lakh", "a P/B below 1", "cash flow is below
# net profit" or "only 2 of 14 stocks were above their 50-day average", which compare.
_PAGE_WORDS = re.compile(r"\b(?:the|this|that|these) (?:[a-z-]{2,20} )?(?:table|chart|graph|list|figure|tables|charts|lists) (?:above|below|here|shows?|lists?)\b"
                         r"|\b(?:see|shown|listed|given|set out|linked|read) (?:above|below|here)\b|\b(?:above|below)(?=\s{0,2}(?:[.;:,)]|$|shows?\b))"
                         r"|\bthis (?:page|section)\b|\b(?:click|tap) here\b|^Here (?:is|are)\b", re.I)
_POINTED = re.compile(r"\banswers? on\b", re.I)
_ASIDE = re.compile(r"^(?:explained|covered|described|set out|discussed|detailed|shown|see|as (?:the|in|set out|explained))\b", re.I)
_NAMED = re.compile(r"\banswers? on (.{3,160}?)(?= (?:explains|explain|shows|works|covers|records|sets out|gives|details|is|are)\b|[,;]|\.?$)", re.I)
_FROM = re.compile(r"\bfrom ((?:[A-Z][\w&.-]{1,30}'s|the [A-Z][\w&.-]{1,30}'s?) (?:own )?(?:figures|data|numbers))")
_FIGURE = re.compile(r"\d[\d,.]{0,20}\d|\d{2,}")
_SUBORDINATE = re.compile(r"^(?:If|When|Whenever|While|Although|Though|Because|Since|Unless|Until|As|After|Before|Once|Under|In|At|On|For|With|"
                          r"From|By|To|Of|Than|Whether|Where|Who|Which|That|And|But|Or)\b")
_LOOSE_END = re.compile(r"\b(?:a|an|the|to|of|in|on|at|for|with|by|from|and|or|but|than|as|its|their|his|her|this|that|is|are|was|were|be)$", re.I)
_ASKS = re.compile(r"^(?:What|How|Why|When|Which|Who|Where|Is|Are|Can|Does|Do|Did|Will|Should|Would|Could)\b")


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


def _cap(s: str) -> str:
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


def unpointed(sentence: str) -> Tuple[str, List[str]]:
    """The sentence without its pointers to other rows' answers, and the rows they named. A clause holding a pointer goes, and every clause
    after it; a source it names stays ("from PPAC's figures"). Nothing is left when the first clause pointed."""
    if not _POINTED.search(sentence):
        return sentence, []
    named = [m.group(1).strip() for m in _NAMED.finditer(sentence)]
    clauses = re.split(r"(?<=[,;]) ", sentence.strip().rstrip("."))
    kept: List[str] = []
    for i, c in enumerate(clauses):
        if _POINTED.search(c):
            if i and i + 1 < len(clauses) and _ASIDE.match(c):
                kept[-1] = kept[-1].rstrip(",")
                continue                             # an aside between commas ("A limit order, explained in the answer on ..., sets"): only it goes
            src = _FROM.search(c)
            if i and src:
                kept.append(f"from {src.group(1)}")
            break
        kept.append(c)
    if kept and kept[-1].endswith(","):
        kept[-1] = kept[-1][:-1]
    if not kept:
        return "", named
    return " ".join(kept).rstrip(" ,;:") + ".", named


def _as_question(name: str) -> Optional[str]:
    """A row a pointer named, as its own question when the pack holds it (all its words, or most of them both ways); else none."""
    from .faqlead import _stems
    n = " ".join(name.strip(" \"'\u201c\u201d").split())
    aux = {"do", "does", "is", "are", "can", "the", "a", "an", "did", "will"}
    want = [w for w in re.findall(r"[a-z0-9']+", n.lower()) if w not in aux]
    best, score = None, 0.0
    for f in _rows():
        if [w for w in re.findall(r"[a-z0-9']+", f[3].lower()) if w not in aux] == want:
            return f[3]
        x, y = _stems(n), _stems(f[3])
        if x and y:
            s = min(len(x & y) / len(x), len(x & y) / len(y))
            if s > score:
                best, score = f[3], s
    return best if score >= 0.7 else None


def _form(text: str) -> str:
    """A sentence in one form for comparing line one with the row's own first sentence: units in full ("Cr" is "crore", as the document
    writes it), no no-break marks, one minus sign, figures without their commas, one space (the coordinator, 30 Dec 2026: without it a reply
    whose line one says "crore" lost the whole rest of its row)."""
    from .answergeneral import crore
    t = crore(str(text or "")).replace("\u2060", "").replace("\u00a0", " ").replace("\u2212", "-").replace("\u2013", "-")
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    return " ".join(t.split())


def figures(text: str) -> set:
    return {m.group(0).rstrip(".,") for m in _FIGURE.finditer(text)}


def parts(answer: str, shown: str) -> Optional[Dict[str, Any]]:
    """The held answer's sentences after line one, sorted into meaning, example and watch, with the rows its pointers name. None when line
    one is not the answer's own start (another row, or a reworded line)."""
    from .faqlead import _sentences
    from .answergeneral import _PACK
    from .service import reads_like_advice
    ss = [" ".join(s.split()) for s in _sentences(answer)]
    if len(ss) < 2:
        return None
    first = _form(shown)
    if first and not first.startswith(_form(ss[0])[:40]):
        return None
    lead = 2 if len(ss) > 2 and _form(ss[1])[:40] in first else 1   # line one already holds two sentences (two parts named)
    meaning: List[str] = []
    watch: List[str] = []
    follow: List[str] = []
    example: List[str] = []
    tail: List[str] = []                             # the sentences after the example began, in their order
    for s in ss[lead:]:
        s, named = unpointed(s)
        follow += [q for q in (_as_question(n) for n in named) if q]
        if not s or _PAGE_WORDS.search(s) or reads_like_advice(s) or _PACK.search(s):    # "pack" never reaches a member (no_pack)
            continue
        said = _WATCH_SAID.match(s)
        if said or _WATCH.match(s):
            watch.append(_cap(s[said.end():]) if said else s)
            continue
        if not example and (_OPENER.match(s) or _EXAMPLE.search(s)):
            example.append(_cap(_OPENER.sub("", s, count=1)))
            continue
        (tail if example else meaning).append(s)
    if example:                                      # the box ends at the last sentence using the example's own figures
        figs, last = figures(example[0]), -1
        for i, t in enumerate(tail):
            if figures(t) & figs:
                last = i
                figs |= figures(t)
        example += tail[:last + 1]
        meaning += tail[last + 1:]
    if not (meaning or example or watch):
        return None
    return {"meaning": groups(meaning), "example": [" ".join(example)] if example else [], "watch": [" ".join(watch)] if watch else [],
            "follow": list(dict.fromkeys(follow))}


def groups(sentences: Sequence[str]) -> List[str]:
    """One point per thought: a sentence that leans on the one before it stays joined to it."""
    out: List[str] = []
    for s in sentences:
        if out and _JOINED.match(s):
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


def bold_clause(text: str) -> Tuple[str, str]:
    """A point's bold part and the rest: the first whole clause (ending at a comma, colon, semicolon or the sentence's end) of 3 to 14 words
    that says something by itself, or ("", text) when there is none."""
    t = " ".join(text.split())
    m = re.match(r"[^,;:]{1,120}?(?:[,;:](?= )|[.!?]$)", t)
    if not m:
        return "", t
    head = m.group(0)
    words = re.findall(r"[\w'\u20b9%$.-]+", head)
    bare = head.rstrip(",;:.!? ")
    from .answergeneral import crore
    if not 3 <= len(words) <= 14 or len(re.findall(r"[A-Za-z]{2,}", bare)) < 3 or _SUBORDINATE.match(bare) or _LOOSE_END.search(bare) \
            or bare.count("(") != bare.count(")") or len(crore(head)) > D.CLAIM or not re.search(r"\b(?:is|are|was|were|has|have|had|can|cannot|may|must|does|do|did|will|would|could|"
                                                     r"should|means?|shows?|counts?|needs?|pays?|gives?|makes?|takes?|keeps?|falls?|rises?|"
                                                     r"\w+(?:s|ed))\b", bare):
        return "", t
    return head.strip(), t[len(head):].strip()


def _halves(text: str, most: int = 280) -> Tuple[str, str]:
    """A plain point's words in two parts the page draws whole (each at most `most` characters), parted at a clause break; short: one part."""
    if len(text) <= most:
        return text, ""
    cut = max((m.end() for m in re.finditer(r"[;,:](?= )", text[:most]) if len(text) - m.end() <= most), default=0) or text[:most].rfind(" ")
    return text[:cut].strip(), text[cut:].strip()


def _nobreak(text: str) -> str:
    """A minus never parts from its number at a line end."""
    return re.sub("\u2212(?=[\\d{\u20b9$])", "\u2212\u2060", text)


def _short_source(name: str) -> str:
    """A source's name the page can draw: the page's own name and the row's question when the whole is too long."""
    if len(name) <= SOURCE_NAME:
        return name
    page, _, rest = name.partition(" \u203a ")
    q = rest.rsplit(" \u203a ", 1)[-1]
    head = ":".join(page.split(":")[:2]).strip()
    out = f"{head} \u203a {q}"
    return out if len(out) <= SOURCE_NAME else (q if len(q) <= SOURCE_NAME else name)


def _on_subject(ask: str, question: str, row: str) -> bool:
    """A follow-up that is a question and shares a subject word with the question or the row's own question, never only the page's name
    (the coordinator, 30 Dec 2026: "How much have DIIs bought this year?" is not on free cash flow; "Monetary and fiscal policy?" is no
    question)."""
    from .faqlead import _GENERAL, _stems
    return bool(_ASKS.match(ask.strip())) and ask.strip().endswith("?") and \
        bool((_stems(ask) - _GENERAL) & ((_stems(question) | _stems(row)) - _GENERAL))


def paragraphs(text: str, most: int = PARAGRAPH) -> List[str]:
    """A text block's words in paragraphs of at most `most` words, parted at a sentence or a semicolon, so a long example is never dropped
    (the coordinator, 30 Dec 2026, point 4); one paragraph when it fits."""
    count = lambda t: len(re.findall(r"\S+", t))          # noqa: E731
    if count(text) <= most:
        return [text]
    bits = [b for b in re.split(r"(?<=[.!?;]) (?=\S)", text) if b]
    out: List[str] = []
    for b in bits:
        if out and count(out[-1]) + count(b) <= most:
            out[-1] = out[-1] + " " + b
        else:
            out.append(b)
    return [(_cap(o[:-1] + ".") if o.endswith(";") else _cap(o)) for o in out]


def _texts(title: str, text: str, name: Any, sid: str) -> List[Dict[str, Any]]:
    """A text block, in paragraphs when long: the first under the heading, the rest under none (one box, read on)."""
    out = []
    for n, para in enumerate(paragraphs(text)):
        out.append({"kind": "howtoread", **({"title": title} if n == 0 else {}), "text": name(para), "sources": [sid]})
    return out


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
    sid = (verdict.get("sources") or [None])[0]
    if not got or not sid:
        return doc
    made = _Made()
    made.cells = dict(doc.get("cells") or {})
    made.question = question
    date = str(lead.get("date") or pair[2] or "")
    told = D.to_text(doc)
    name = lambda t: _nobreak(made.named(t, sid, date))          # noqa: E731
    meaning = [m for m in got["meaning"] if m[:50] not in told]
    had = next((b for b in blocks if b.get("kind") in ("points", "howtoread") and b.get("title") == MEANS), None)
    if had is not None:                              # one heading once: the reply's own box takes the points too
        blocks.remove(had)
        before = [had["text"]] if had.get("kind") == "howtoread" else [" ".join(x for x in (i.get("claim"), i.get("meaning")) if x) for i in had["items"]]
        meaning = [*before, *meaning]
    added: List[Dict[str, Any]] = []
    if len(meaning) > BOX * 2:
        meaning = meaning[:BOX * 2]                  # never more than two boxes' worth (none in the pack comes near)
    if len(meaning) >= 2:
        cut = [bold_clause(m) for m in meaning]
        bold = sum(1 for c, _ in cut if c) * 2 >= len(cut)
        items = []
        for n, (m, (c, rest)) in enumerate(zip(meaning, cut, strict=True), 1):
            if bold and c:
                item = {"claim": name(c), **({"meaning": name(rest)} if rest else {})}
            else:
                head, tail = _halves(m)
                item = {"claim": name(head), **({"meaning": name(tail)} if tail else {}), "plain": True}
            items.append({**item, **({"detail": True} if n > AUTO_ROWS else {})})
        for i in range(0, len(items), BOX):
            added.append({"kind": "points", "title": MEANS, "items": items[i:i + BOX], "sources": [sid]})
    elif meaning:
        added += _texts(MEANS, meaning[0], name, sid)
    for ex in got["example"]:
        added += _texts(EXAMPLE, ex, name, sid)
    for w in got["watch"]:
        added += _texts(WATCH, w, name, sid)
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
            elif items:                              # the points that pass always show: one left is the box's text (point 1)
                one = {"kind": "howtoread", "title": blk["title"], "text": " ".join(str(items[0].get(k) or "") for k in ("claim", "meaning")).strip(),
                       "sources": blk.get("sources") or [sid]}
                if not D.validate({**doc, "cells": made.cells, "blocks": blocks[:at] + kept + [one] + blocks[at:]}):
                    kept.append(one)
    if not kept:
        return doc
    blocks[at:at] = kept
    for b in blocks:
        if b.get("kind") == "sources":
            b["items"] = [{**s, "name": _short_source(str(s.get("name") or ""))} for s in b.get("items") or []]
    old = next((b for b in blocks if b.get("kind") == "followups"), None)
    asks = [*got["follow"], *[a for a in (str(x.get("text")) for x in (old or {}).get("items") or []) if _on_subject(a, question, row_question)]]
    asks = [a for a in dict.fromkeys(asks) if a.lower().rstrip("?") != question.lower().strip().rstrip("?")
            and a.lower().rstrip("?") != row_question.lower().rstrip("?")][:3]          # a row a pointer named is a real next question
    if old is not None:
        blocks.remove(old)
    if len(asks) >= 2:
        blocks.append({"kind": "followups", "items": [{"text": a} for a in asks]})
    out = {**doc, "cells": made.cells, "blocks": blocks}
    return doc if D.validate(out) else out
