"""Every Learn FAQ pair of the pack with two or more sentences, its line one fed as the reply's lead, through the whole held answer: the held
sentences that reach neither the document nor its follow-ups, by cause (the coordinator, 30 Dec 2026, point 6). A helper of the tests."""
import re
from collections import Counter
from datetime import date as _date
from typing import Dict, List, Tuple

from finlit.ask import answerdoc as D, ladder, wholeanswer as W
from finlit.ask.answergeneral import _PACK, _Made, crore
from finlit.ask.faqlead import _sentences
from finlit.ask.service import reads_like_advice

ALLOWED = ("pointer", "advice", "pack", "page words")


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.replace("\u2060", "").lower()).strip()


def _doc(first: str, sid_name: str, link: str, date: str) -> Dict:
    made = _Made()
    made.question = "x"
    text = made.named(first, "s1", date)
    return {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": "x", "name": "x"}, "private": False, "cells": made.cells,
            "blocks": [{"kind": "verdict", "text": text, "sources": ["s1"], **({"quoted": {"text": first}} if D.CAUSAL.search(first) else {})},
                       {"kind": "scope", "text": f"From FinLit's Learn pages, as of {date}."},
                       {"kind": "sources", "items": [{"id": "s1", "name": sid_name[:200], "link": link}]}]}


def _shown(iso: str) -> str:
    try:
        return _date.fromisoformat(str(iso)[:10]).strftime("%-d %b %Y")
    except ValueError:
        return "26 Dec 2026"


def run() -> Tuple[int, Counter, List[Tuple[str, str, str]]]:
    """(rows with two or more sentences, lost sentences by cause, [(row, sentence, cause)])."""
    causes: Counter = Counter()
    lost: List[Tuple[str, str, str]] = []
    rows = 0
    for title, path, date, q, a in ladder._pack_faqs():
        ss = [" ".join(s.split()) for s in _sentences(a)]
        if len(ss) < 2:
            continue
        rows += 1
        when = _shown(date)
        doc = _doc(ss[0], f"FinLit Learn: {title} \u203a Questions people ask \u203a {q}", path, when)
        if D.validate(doc):
            causes["line one refused"] += 1
            continue                                              # a line one the check refuses never reaches here
        out = W.extend(doc, q, {"link": path, "date": when}, q)
        said = _norm(D.to_text(out)) + " " + " ".join(_norm(i.get("text", "")) for b in out["blocks"] if b["kind"] == "followups" for i in b["items"])
        lead = 2 if len(ss) > 2 and ss[1][:40] in ss[0] else 1
        for s in ss[lead:]:
            kept, _named = W.unpointed(s)
            body = crore(W._OPENER.sub("", W._WATCH_SAID.sub("", kept), count=1))   # units in full, as the document says them
            causes["checked"] += 1
            if _norm(body)[:45] and _norm(body)[:45] in said:
                continue
            cause = ("pointer" if not kept else "page words" if W._PAGE_WORDS.search(kept) else "advice" if reads_like_advice(kept)
                     else "pack" if _PACK.search(kept) else "lost")
            causes[cause] += 1
            if cause not in ALLOWED:
                lost.append((q, s, cause))
    return rows, causes, lost
