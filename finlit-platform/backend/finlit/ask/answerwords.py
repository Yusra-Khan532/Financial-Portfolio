"""The seam for words (ANSWER-PRESENTATION.md, 5.4 and 5.5): a filled answer document lists its places for words, whoever writes replies by
place, and each reply is checked alone. A document leaves the filler with a plain line from code in every place, so an answer is whole before any
writer runs, and a reply that fails its check changes nothing.

    request  {slot, block, ask, limit, cells: [{id, period, display}], now}     now: the line that stands if no reply passes
             question                                                           the member's question, on the verdict's request when it is given
    reply    {slot, text}                                                       a figure in text is "{cell id}", from this request's cells

A document that may hold a member's own data (answerdoc.is_private: true, or not said) has no requests and takes no replies: it can never reach
an outside writer, and the code's own lines stand.

Pure: tested (tests/test_answer_fill.py)."""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

LIMITS = {"verdict": 45, "says": 14, "means": 22, "title": 14, "point": 28, "claim": 20, "meaning": 28, "howtoread": 110, "why": 24}
ASKS = {"verdict": "The direct answer in one or two sentences, with the weaker side in the same breath.",
        "says": "A few words on what this figure says.", "means": "What this row means, in one plain sentence.",
        "title": "A heading that states the finding.", "point": "One point for this side: the claim, its figure, what it means.",
        "claim": "The claim, with its figure.", "meaning": "What the claim means for the business.",
        "howtoread": "The method behind the answer in two to four sentences, from the Glossary or FinLit Learn.",
        "why": "Why this measure will show the next change."}


def _places(doc: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """(slot, block, kind of place) for every place whose words may be written. Scope, sources, quotes and reasons for a gap are code's."""
    out: List[Tuple[str, str, str]] = []
    for i, b in enumerate(doc["blocks"]):
        k, at = b["kind"], f"blocks.{i}"
        if k in ("verdict", "howtoread"):
            out.append((f"{at}.text", k, k))
        if k in ("chart", "points"):
            out.append((f"{at}.title", k, "title"))
        for f, what in {"keyfigures": (("says", "says"),), "points": (("claim", "claim"), ("meaning", "meaning")), "watch": (("why", "why"),)}.get(k, ()):
            out += [(f"{at}.items.{n}.{f}", k, what) for n, x in enumerate(b["items"]) if f in x]
        if k == "table":
            out += [(f"{at}.rows.{n}.cells.means.text", k, "means") for n, r in enumerate(b["rows"]) if (r["cells"].get("means") or {}).get("text")]
        if k == "twosides":
            out += [(f"{at}.{s}.points.{n}", k, "point") for s in ("left", "right") for n, _ in enumerate(b[s]["points"])]
    return out


def _at(doc: Any, slot: str) -> Tuple[Any, Any]:
    """The holder of a slot and its last key."""
    *path, last = slot.split(".")
    here = doc
    for p in path:
        here = here[int(p)] if isinstance(here, list) else here[p]
    return here, int(last) if isinstance(here, list) else last


def _near(doc: Dict[str, Any], slot: str, kind: str, now: str) -> List[str]:
    """The cells a place may name: its own tile's, row's or point's; the whole document's for the verdict and a heading."""
    if kind in ("verdict", "title", "howtoread", "why"):
        return list(doc["cells"])
    own = D.refs(now)
    if kind in ("says", "means"):
        parts = slot.split(".")
        item = doc["blocks"][int(parts[1])][parts[2]][int(parts[3])]
        own += [item[f] for f in ("cell", "change") if f in item] + [v["cell"] for v in (item.get("cells") or {}).values() if "cell" in v]
    stems = {c.split(".")[0] for c in own}
    return [c for c in doc["cells"] if c.split(".")[0] in stems]


def requests(doc: Dict[str, Any], question: str = "") -> List[Dict[str, Any]]:
    """What the writer is asked for, place by place; nothing for a private document."""
    if D.is_private(doc):
        return []
    out: List[Dict[str, Any]] = []
    for slot, block, kind in _places(doc):
        holder, key = _at(doc, slot)
        out.append({"slot": slot, "block": block, "ask": ASKS[kind], "limit": LIMITS[kind], "now": holder[key],
                    "cells": [{"id": c, "period": doc["cells"][c]["period"], "display": doc["cells"][c]["display"]} for c in _near(doc, slot, kind, holder[key])],
                    **({"question": question} if question and kind == "verdict" else {})})
    return out


def fill(doc: Dict[str, Any], replies: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """(the document with each sound reply in its place, [{slot, why}] for each reply left out). The document passed in is not changed."""
    asked = {r["slot"]: r for r in requests(doc)}
    out, refused = copy.deepcopy(doc), []
    before = set(D.validate(doc))
    for r in replies or []:
        slot = str((r or {}).get("slot") or "") if isinstance(r, dict) else ""
        text = " ".join(str(r.get("text") or "").split()) if slot else ""
        why: Optional[str] = None
        ask = asked.get(slot)
        if ask is None:
            why = "a private document takes no replies" if D.is_private(doc) else "no such place"
        elif not text:
            why = "empty"
        elif D.words_in(text, out["cells"]) > ask["limit"]:
            why = f"{D.words_in(text, out['cells'])} words, at most {ask['limit']}"
        elif set(D.refs(text)) - {c["id"] for c in ask["cells"]}:
            why = "names a cell that is not this place's"
        else:
            holder, key = _at(out, slot)
            was, holder[key] = holder[key], text
            new = [p for p in D.validate(out) if p not in before]
            if new:
                holder[key], why = was, new[0]
        if why:
            refused.append({"slot": slot, "why": why})
    return out, refused
