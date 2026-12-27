"""The seam for words (ANSWER-PRESENTATION.md, 5.4 and 5.5): a filled answer document lists its places for words, whoever writes replies by
place, and each reply is checked alone. A document leaves the filler with a plain line from code in every place, so an answer is whole before any
writer runs, and a reply that fails its check changes nothing.

    request  {slot, block, ask, limit, cells: [cell], now}                      now: the line that stands if no reply passes
             cell      {id, period, display, unit, value, measure, company?, direction?, against?, loss?}
                       direction "up" | "down" | "flat" from the earlier figure `against` (a cell id; its value, not its size: a loss that grows
                       goes down); loss "narrowed" | "widened" | "from a profit" | "to a profit" where either figure is a loss
             question                                                           the member's question, on the verdict's request when it is given
    reply    {slot, text}                                                       a figure in text is "{cell id}", from this request's cells;
                                                                                "[e1]" names the evidence a line rests on, and is taken out
    evidence(doc)  [{id, text, source, company}]                                the sentences the document holds: the company's own words and
                                                                                its filings; the only ones a line that is no figure may rest on

A document that may hold a member's own data (answerdoc.is_private: true, or not said) has no requests and takes no replies: it can never reach
an outside writer, and the code's own lines stand.

Pure: tested (tests/test_answer_fill.py)."""
from __future__ import annotations

import copy
import re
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
    stems = {c.rsplit(".", 1)[0] for c in own}
    return [c for c in doc["cells"] if c in own or c.rsplit(".", 1)[0] in stems]


_COMPANY = re.compile(r"^/stocks/([A-Za-z0-9&._-]+)")
_WHEN = re.compile(r"\.(?:now|then|prev|peak|chg|qchg|by|qby|times|ytimes|y\d?|sizenow|sizethen|sizeprev|eff|effby)$")


def _measure(cid: str) -> str:
    """The measure a cell is about: "a.np.chg" and "np.now" are both "np"."""
    return re.sub(r"^[a-cqyz]\.", "", _WHEN.sub("", cid))


def _sources(doc: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {s["id"]: s for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]}


def _company(doc: Dict[str, Any], source: Optional[Dict[str, Any]]) -> str:
    """The company a source is about: its own page's; a filing's is the document's one company."""
    m = _COMPANY.match(str((source or {}).get("link") or ""))
    return m.group(1) if m else doc["subject"].get("id", "") if doc["subject"].get("kind") == "company" and str((source or {}).get("link") or "").startswith("https://") else ""


def _pair(cid: str, cells: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """(the later figure's cell, the earlier one's) that a cell compares, or None when it compares nothing."""
    d = cells[cid].get("derived") or {}
    got = d.get("inputs") or []
    if d.get("op") == "size" and len(got) == 1:
        return _pair(got[0], cells)
    if d.get("op") in ("growth", "change", "difference", "times") and len(got) == 2 and _measure(got[0]) == _measure(got[1]) and got[0].rsplit(".", 1)[0] == got[1].rsplit(".", 1)[0]:
        return got[0], got[1]
    if cid.endswith(".now"):
        return next(((cid, cid[:-3] + w) for w in ("then", "prev") if cid[:-3] + w in cells), None)
    return None


def _facts(doc: Dict[str, Any], cid: str, sources: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A cell as its writer, and whoever checks the reply, needs it: nothing has to be read back from the display."""
    cells = doc["cells"]
    c = cells[cid]
    out = {"id": cid, "period": c["period"], "display": c["display"], "unit": c["unit"], "value": c["value"], "measure": _measure(cid)}
    who = _company(doc, sources.get(c["source"]))
    if who:
        out["company"] = who
    pair = _pair(cid, cells)
    a, b = (cells[i]["value"] for i in pair) if pair else (None, None)
    if pair and isinstance(a, (int, float)) and isinstance(b, (int, float)):
        out["direction"], out["against"] = "up" if a > b else "down" if a < b else "flat", pair[1]
        if a < 0 or b < 0:
            out["loss"] = ("narrowed" if a > b else "widened" if a < b else "unchanged") if a < 0 and b < 0 else "from a profit" if a < 0 else "to a profit"
    return out


def evidence(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The sentences the document holds that a line may rest on, each under its id ("e1", ...): a company's own words and its filings ("filing"),
    then the sentences of FinLit's own reports ("finlit"), also where they are drawn as points or as a paragraph; `cells` are the figures inside
    one, by id. None for a private document."""
    if D.is_private(doc):
        return []
    sources, out = _sources(doc), []
    cells = doc.get("cells") or {}

    def add(text: str, source: str, kind: str, about: Any = None) -> None:
        ids = list(dict.fromkeys(D.refs(text)))
        out.append({"id": f"e{len(out) + 1}", "text": D.said(text, cells), "source": source, "company": _company(doc, sources.get(source)), "kind": kind,
                    **({"cells": ids} if ids else {}), **({"about": about} if about else {})})
    for b in doc["blocks"]:
        for x in b["items"] if b["kind"] in ("quote", "timeline") else []:
            add(x["text"] if b["kind"] == "quote" else x["what"], x["source"], "filing", x.get("about"))
    for b in doc["blocks"]:
        for x in b["items"] if b["kind"] == "points" else [b] if b["kind"] in ("howtoread", "definition") else []:
            if str((sources.get(x.get("source")) or {}).get("link") or "").startswith(("/learn/", "/glossary")):
                add(" ".join(str(x[k]) for k in ("claim", "text", "meaning") if x.get(k)), x["source"], "finlit")
    return out


def facts(doc: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Every figure of the document by its cell id, for a writer that names figures by id: {value, display, unit, period, measure, company, basis,
    source}, also those inside points and paragraphs. Nothing for a private document."""
    if D.is_private(doc):
        return {}
    sources = _sources(doc)
    return {cid: {**{k: c.get(k) for k in ("value", "display", "unit", "period", "basis", "source")}, "measure": _measure(cid), "company": _company(doc, sources.get(c.get("source"))),
                  **({"derived": c["derived"]} if c.get("derived") else {})} for cid, c in (doc.get("cells") or {}).items()}


def badges(doc: Dict[str, Any], text: str) -> List[str]:
    """The ids of the sources a written line rests on, in the order of the document's list: those of its "{cell}" figures, of the figures they
    were worked out from, and of the "[eN]" sentences it names."""
    named = {e["id"]: e["source"] for e in evidence(doc)}
    held = {*D._block_sources({"kind": "verdict", "text": text}, doc.get("cells") or {}), *(named[i] for i in re.findall(r"\[(e\d+)\]", text or "") if i in named)}
    return [i for i in _sources(doc) if i in held]


def requests(doc: Dict[str, Any], question: str = "") -> List[Dict[str, Any]]:
    """What the writer is asked for, place by place; nothing for a private document."""
    if D.is_private(doc):
        return []
    out: List[Dict[str, Any]] = []
    sources = _sources(doc)
    for slot, block, kind in _places(doc):
        holder, key = _at(doc, slot)
        out.append({"slot": slot, "block": block, "ask": ASKS[kind], "limit": LIMITS[kind], "now": holder[key],
                    "cells": [_facts(doc, c, sources) for c in _near(doc, slot, kind, holder[key])],
                    **({"question": question} if question and kind == "verdict" else {})})
    return out


def fill(doc: Dict[str, Any], replies: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """(the document with each sound reply in its place, [{slot, why}] for each reply left out). The document passed in is not changed."""
    asked = {r["slot"]: r for r in requests(doc)}
    out, refused = copy.deepcopy(doc), []
    before, known = set(D.validate(doc)), {e["id"] for e in evidence(doc)}
    for r in replies or []:
        slot = str((r or {}).get("slot") or "") if isinstance(r, dict) else ""
        text = " ".join(str(r.get("text") or "").split()) if slot else ""
        why: Optional[str] = None
        ask = asked.get(slot)
        cited = re.findall(r"\[(e\d+)\]", text)
        text = re.sub(r"\s*\[e\d+\]", "", text)
        if ask is None:
            why = "a private document takes no replies" if D.is_private(doc) else "no such place"
        elif not text:
            why = "empty"
        elif set(cited) - known:
            why = "rests on evidence that is not there"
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
