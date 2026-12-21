"""FinLit AI plan B2 (tasks #760 and #844): does a search of FinLit Learn's pieces reach the answer? The same questions every week, measured, not
guessed. Used by scripts/learn_piece_eval.py (which also compares older ways of reading) and by the weekly retrieval test (ask/passages.evaluate,
job doc-search-test), which records it beside the filings' modes.

Questions (no model writes them):
  topic         scripts/learn_piece_questions.json: 36 questions in an investor's own words about the five deep reports, each with its answer pieces;
  company-deep  one per company snapshot of the deep reports, and company: 60 company profiles of the other Full reports ("How did X do in its
                latest quarter?"), chosen by a fixed hash;
  item          one for each of ITEM_SAMPLE risks and drivers (a row of a pack page's table, or a deep report's <h3> and its text, task #844),
                chosen by a fixed hash ("What is the risk from imports for Metals &
                Mining, and who is most exposed?"); its answer is the row itself, every cell of it, so it scores the same whether the row is a
                piece of its own (since #844) or a row of a whole-table piece (before).
A question is answered when its answer's own words are inside the pieces returned (the best LIMIT); also counted: the answer in the FIRST piece,
and the words read (the cost and the noise).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

QUESTIONS = Path(__file__).resolve().parents[2] / "scripts" / "learn_piece_questions.json"
COMPANY_SAMPLE = 60
ITEM_SAMPLE = 60
LIMIT = 6


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%.₹]+", " ", (text or "").lower()).split())


def key_phrase(text: str) -> str:
    """Ten words from inside a piece's text (after its first five, which may be a shared lead), normalised."""
    w = norm(text).split()
    return " ".join(w[5:15] if len(w) >= 20 else w[:10])


def item_questions() -> List[Dict[str, Any]]:
    """One question for each of ITEM_SAMPLE risks and drivers, from the docs as published: a table row (its cells are the answer) or a deep report's
    headed item (its paragraphs and list items are the answer; an item with neither is skipped)."""
    from . import chunker, content, tree
    rows = []
    for d in tree.phase1():
        if d.get("canonical"):
            continue
        doc = content.stored(d["doc_id"], "full") or content.stored(d["doc_id"], "quick")
        if not doc:
            continue
        for sec in doc["sections"]:
            if sec["key"] not in chunker.ITEM_SECTIONS or sec.get("held") or sec.get("writing"):
                continue
            parts = chunker.parts_of(sec.get("body_html") or "")
            for heading, html in parts:
                got = chunker.item_rows(html)
                if got:
                    for name, tr in got[2]:
                        cells = [chunker._plain(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr, re.I)]
                        rows.append({"doc": d["doc_id"], "title": doc["title"], "key": sec["key"], "name": name, "cells": [c for c in cells if c]})
                elif heading and sum(1 for h, _ in parts if h) >= 2:
                    # a deep report's risk or driver: an <h3> and its text (one piece per heading, chunker.pieces); its answer is that text,
                    # paragraph by paragraph, as a row's answer is its cells
                    paras = [chunker._plain(x) for x in re.findall(r"<(?:p|li)\b[^>]*>([\s\S]*?)</(?:p|li)>", html, re.I)]
                    paras = [x for x in paras if x]
                    if paras:                   # an item with no text of its own has no answer to score (and answered() would read "gold")
                        rows.append({"doc": d["doc_id"], "title": doc["title"], "key": sec["key"], "name": chunker._plain(heading),
                                     "cells": paras})
    rows.sort(key=lambda r: hashlib.md5(f"{r['doc']}|{r['key']}|{r['name']}".encode(), usedforsecurity=False).hexdigest())
    out = []
    for r in rows[:ITEM_SAMPLE]:
        q = (f"What is the risk from {r['name'].lower()} for {r['title']}, and who is most exposed?" if r["key"] == "risk"
             else f"How is {r['name'].lower()} driving {r['title']}, and what is the evidence?")
        out.append({"q": q, "doc": r["doc"], "kind": "item", "cells": [norm(c) for c in r["cells"] if norm(c)]})
    return out


async def questions(conn: Any) -> List[Dict[str, Any]]:
    spec = json.loads(QUESTIONS.read_text())["questions"]
    out = []
    for s in spec:
        gold = []
        for sec, head in s["gold"]:
            r = await conn.fetchrow("SELECT piece_id, text FROM ai_piece WHERE doc_id = $1 AND view = 'full' AND section_key = $2 AND heading = $3",
                                    s["doc"], sec, head)
            if r is None:
                raise ValueError(f"no piece {s['doc']} {sec} {head!r}: the question set needs updating")
            gold.append((r["piece_id"], key_phrase(r["text"])))
        out.append({"q": s["q"], "doc": s["doc"], "kind": "topic", "gold": gold})
    rows = await conn.fetch("SELECT piece_id, doc_id, section_key, heading, text, symbols FROM ai_piece WHERE view = 'full' AND section_key IN ('cos', 'prof') "
                            "AND cardinality(symbols) = 1 ORDER BY piece_id")
    deep = {s["doc"] for s in spec}
    others = sorted((r for r in rows if r["doc_id"] not in deep), key=lambda r: hashlib.md5(r["piece_id"].encode(), usedforsecurity=False).hexdigest())
    picked, seen = [], set()
    for r in [r for r in rows if r["doc_id"] in deep] + others:
        sym = r["symbols"][0]
        if sym in seen:
            continue
        if r["doc_id"] not in deep and len([p for p in picked if p["doc_id"] not in deep]) >= COMPANY_SAMPLE:
            continue
        seen.add(sym)
        picked.append(r)
    for r in picked:
        name = r["heading"].split(" ₹")[0].strip()
        same = [g for g in rows if g["symbols"] == r["symbols"]]
        out.append({"q": f"How did {name} do in its latest quarter?", "doc": r["doc_id"], "kind": "company-deep" if r["doc_id"] in deep else "company",
                    "gold": [(g["piece_id"], key_phrase(g["text"])) for g in same]})
    return out + item_questions()


def answered(item: Dict[str, Any], read: str) -> bool:
    text = norm(read)
    if item.get("cells"):
        return all(c in text for c in item["cells"])
    return any(ph and ph in text for _, ph in item["gold"])


def read_of(got: List[Dict[str, Any]]) -> str:
    return " ".join(g["heading"] + " " + g["text"] + " " + " ".join(g["rows"]) for g in got)


async def measure(conn: Any, enc: Any = None, qs: Optional[List[Dict[str, Any]]] = None, max_seconds: float = 600.0) -> Dict[str, Any]:
    """The pieces search on every question: by keywords and companies, and (with `enc`, ask/ownvec.Encoder) with our own vectors too.
    {questions, kinds, keywords: {answered, sharePct, firstPct, wordsAvg, byKind}, meaning: {...} | None, seconds}."""
    from . import search
    t0 = time.monotonic()
    qs = qs if qs is not None else await questions(conn)
    ways = {"keywords": None} | ({"meaning": enc} if enc is not None else {})
    score = {w: {"answered": 0, "first": 0, "words": 0, "by": {}} for w in ways}
    asked = 0
    for item in qs:
        if time.monotonic() - t0 > max_seconds:
            break
        asked += 1
        for w, e in ways.items():
            qv = e.query(item["q"]) if e is not None else None
            got = await search.search(conn, item["q"], "plat", limit=LIMIT, qv=qv, model=e.version if e is not None else None)
            read = read_of(got)
            hit = answered(item, read)
            s = score[w]
            s["answered"] += hit
            s["first"] += bool(got) and answered(item, read_of(got[:1]))
            s["words"] += len(read.split())
            k = s["by"].setdefault(item["kind"], [0, 0])
            k[0] += hit
            k[1] += 1

    def out(s: Dict[str, Any]) -> Dict[str, Any]:
        return {"answered": s["answered"], "sharePct": round(100 * s["answered"] / asked, 1) if asked else None,
                "firstPct": round(100 * s["first"] / asked, 1) if asked else None, "wordsAvg": round(s["words"] / asked) if asked else None,
                "byKind": {k: f"{v[0]}/{v[1]}" for k, v in s["by"].items()}}
    return {"questions": asked, "of": len(qs), "kinds": {k: sum(1 for q in qs if q["kind"] == k) for k in ("topic", "company-deep", "company", "item")},
            "keywords": out(score["keywords"]), "meaning": out(score["meaning"]) if "meaning" in score else None,
            "seconds": round(time.monotonic() - t0, 1)}
