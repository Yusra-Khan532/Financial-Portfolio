"""How the price of a material reaches one company's margin (CMD-16, 28 Dec 2026): "how do aluminium prices on the LME feed through to Hindalco's
margins?". Line one is the mechanism as FinLit's own reports tell it and the company's newest operating margin beside a year earlier; then those
reports' sentences, the margin's years and quarters (answermeasure's own table), the largest part of its business where its segments are read, and
the material's price where FinLit holds one, else that it does not. It says what happened, never what a price will do. Pure: tests/test_answer_pass.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answermeasure
from . import companywords as W

# (key, how a question or a report names it, its name in a sentence, the series of FinLit's India economy page that holds its price, that price in words)
MATERIALS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("aluminium", r"alumini?um", "aluminium", "aluminium_m", "the LME's monthly average for aluminium, from the World Bank"),
    ("copper", r"copper", "copper", "copper_m", "the LME's monthly average for copper, from the World Bank"),
    ("crude", r"crude(?: oil)?|brent|oil", "crude oil", "brent_d", "the Brent crude price, from the U.S. EIA"),
    ("gas", r"natural gas|lng", "natural gas", "", ""),    # the series held is the US price: not what an Indian maker pays
    ("fuel", r"jet fuel|aviation fuel|atf|fuel", "fuel", "", ""), ("gold", r"gold", "gold", "", ""), ("silver", r"silver", "silver", "", ""),
    ("zinc", r"zinc", "zinc", "", ""), ("nickel", r"nickel", "nickel", "", ""), ("lead", r"lead", "lead", "", ""),
    ("iron", r"iron ore", "iron ore", "", ""), ("coal", r"coking coal|coal|petcoke|pet coke", "coal", "", ""), ("steel", r"steel", "steel", "", ""),
    ("palm", r"palm oil", "palm oil", "", ""), ("cotton", r"cotton", "cotton", "", ""), ("sugar", r"sugar", "sugar", "", ""), ("rubber", r"rubber", "rubber", "", ""),
    ("milk", r"milk", "milk", "", ""), ("wheat", r"wheat", "wheat", "", ""), ("raw", r"raw[- ]materials?|commodit(?:y|ies)|input", "raw material", "", ""))
_ORDER = ("palm", "iron", "gas", "crude", "fuel")          # two words before the one inside them: "palm oil" is no crude oil
_REACH = r"(?:feed|flow|pass|filter)(?:s|es|ed|ing)?(?:[- ]| \w+ ){0,1}(?:through|on|into)|reach\w*|affect\w*|impact\w*|influenc\w+|hurt\w*|help\w*|hit\w*|squeez\w+|show up|move|matter|mean for|do to"
_MARGIN = re.compile(r"\bmargins?\b|\bprofit(?:s|ability)?\b|\bearnings\b", re.I)
_REASONS = re.compile(r"\bmargins?\b|\bprofits?\b|\brevenue\b|\bcosts?\b|\bprices? passe?s?\b", re.I)
_HOW = re.compile(r"\bso\b|\bbecause\b|\bas (?:prices|their|its)\b|\bpass(?:es|ed)?\b|\bfollows?\b|\bmoves?\b|\bwhen\b|\bthinner\b|\bfixed\b|\bpriced? off\b|\bprices? (?:its|their)\b", re.I)
_QUARTER = re.compile(r"\b(?:rose|fell|grew|widened|narrowed)\b.*\d", re.I)


def _named(text: str) -> Optional[Tuple[str, str, str, str, str]]:
    for m in sorted(MATERIALS, key=lambda m: _ORDER.index(m[0]) if m[0] in _ORDER else len(_ORDER)):
        if re.search(rf"\b(?:{m[1]})(?:'s)?(?: and [\w ]{{3,15}}?| oil)? prices?\b|\bprices? of (?:the )?(?:{m[1]})\b|\bcost of (?:the )?(?:{m[1]})\b", text, re.I):
            return m
    return None


def asked(question: str) -> Optional[Tuple[str, str, str, str, str]]:
    """The material whose price the question follows into a company's margin or profit, else None: a price alone, a share's own price, or a view of
    where a price goes is another question."""
    q = " ".join((question or "").split())
    m = _named(q)
    if not m or not _MARGIN.search(q) or not re.search(rf"\b(?:{_REACH})\b", q, re.I) or re.search(r"\bshare price|\bstock price|\bshould i\b|\bwill\b.*\b(?:rise|fall|go)\b", q, re.I):
        return None
    return m


def _whole(text: str) -> str:
    """A report's answer without the reader's question printed before it."""
    return text.rsplit("?", 1)[1].strip() if re.search(r"\?(?=[A-Z])", text) else text


def _told(words: Mapping[str, Any], m: Tuple[str, str, str, str, str]) -> List[Dict[str, Any]]:
    """The reports' sentences on how this material's price reaches the company, the plainest first: they say how, not only how much."""
    out: List[Dict[str, Any]] = []
    rows = [w for k in ("facts", "beside", "said") for w in words.get(k) or []]
    for n, w in enumerate(rows):
        text = _whole(w["text"])
        price = re.search(rf"\b(?:{m[1]}|metal)\b[^.;]*\bprices?\b|\bprices?\b[^.;]*\b(?:{m[1]}|metal)\b", text, re.I)
        near = n > 0 and rows[n - 1]["title"] == w["title"] and re.search(m[1], rows[n - 1]["text"], re.I)          # "the metal price" of the sentence before
        if price and (re.search(m[1], text, re.I) or near) and _REASONS.search(text) and _HOW.search(text) and not re.match(r"(?:This|That|These|It|They)\b", text):
            out.append({**w, "text": text})
    seen: List[set] = []
    kept = []
    for w in sorted(out, key=lambda w: (", so " not in w["text"], bool(_QUARTER.search(w["text"])), len(w["text"]))):
        mine = _words(w["text"])
        if all(len(mine & s) * 2 < len(mine) for s in seen):
            seen.append(mine)
            kept.append(w)
    return kept[:3]


def _line(short: str, text: str) -> str:
    """The sentence's own conclusion, where it draws one: "At Hindalco, the metal price passes through revenue without all of it becoming margin."."""
    m = re.search(r", so (the [^,;:]{20,160}|(?:its|their) [^,;:]{20,160})\.$", text)
    if m and not re.search(r"\d", m[1]) and not m[1].startswith("their"):
        return f"At {short}, {m[1]}."
    return text if len(text.split()) <= 28 and not re.search(r"\d", text) else ""


BEHIND = "What lies behind"                                 # answermeasure's own heading


def _once(b: Dict[str, Any], told: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """A block of the margin's document without the sentences told above it; None when nothing is left of it."""
    if not str(b.get("title")).startswith(BEHIND):
        return b
    mine = [_words(w["text"]) for w in told]

    def again(x: Mapping[str, Any]) -> bool:
        own = _words(" ".join(str(x.get(k) or "") for k in ("claim", "meaning", "text")))
        return any(len(own & s) * 2 >= min(len(s), len(own)) for s in mine)
    if b["kind"] != "points":
        return None if again(b) else b
    left = [x for x in b["items"] if not again(x)]
    if len(left) != 1:
        return {**b, "items": left} if left else None
    x = left[0]                                            # one sentence is no list
    return {"kind": "howtoread", "title": b["title"], "text": " ".join(t for t in (x["claim"], x.get("meaning")) if t), **({"source": x["source"]} if x.get("source") else {})}


def _words(text: str) -> set:
    return set(re.findall(r"\b[A-Za-z]{5,}\b", text.lower()))


def tell(who: Mapping[str, Any], question: str, macro: Any = None, main: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The document, or None: no material named, a lender, or no margin held. `macro`: the India economy page (/api/macro); `main`: the company's
    largest segment (answerfacts.main_part)."""
    m = asked(question)
    name, short = who["name"], who.get("short") or who["name"]
    base = answermeasure.measure([dict(who)], f"What is {F.whose(name)} operating margin?") if m else None
    if not m or not base:
        return None
    base = {**base, "blocks": [dict(b) for b in base["blocks"]], "cells": dict(base["cells"])}
    doc = F._Doc(who["symbol"])                            # the parts added here; their cells and sources are renamed as they join the margin's
    told = _told(who.get("words") or {}, m)
    how = next((t for w in told if (t := _line(short, w["text"]))), "")
    margin = re.split(r"(?<=[a-z]\.) (?=It was between|The two)", base["blocks"][0]["text"])[0]
    note = "" if how else f"FinLit's reports don't say how the price of {m[2]} reaches {F.whose(short)} margin."
    lead = f"{how or note} {margin.replace(F.whose(name), 'Its', 1) if margin.startswith(F.whose(name)) else margin}"
    base["blocks"] = [b for b in (_once(b, told) for b in base["blocks"]) if b]
    blocks: List[Dict[str, Any]] = []
    said = W.told(doc, f"How the price reaches {short}", [("", w) for w in told], stem="pass") if told else None
    if said:
        blocks.append(said)
    items: List[Dict[str, Any]] = []
    line = (((macro or {}).get("series") or {}).get(m[3]) or {}) if m[3] and isinstance(macro, dict) else {}
    pts = [(str(d)[:10], float(v)) for d, v in line.get("points") or [] if isinstance(v, (int, float))]
    lack = ""
    if pts:
        (d, v), daily = pts[-1], line.get("freq") == "D"
        when = (lambda x: str(D.day(x))) if daily else (lambda x: str(D.day(x)).split(" ", 1)[1])
        src = doc.source(f"FinLit India economy page: {m[4]}", link="/macro", date=d if daily else None)
        doc.put("price", D.cell(round(v, 2 if daily else 0), "num" if daily else "count", when(d), src))
        year = f"{int(d[:4]) - 1}{d[4:7]}"
        was = [p for p in pts if p[0][:7] == year]
        unit = "US dollars a barrel" if daily else "US dollars a tonne"
        then = ""
        if was:
            b = min(was, key=lambda p: abs(int(p[0][8:10]) - int(d[8:10])))
            doc.put("price.then", D.cell(round(b[1], 2 if daily else 0), "num" if daily else "count", when(b[0]), src))
            then = f", against {{price.then}} in {when(b[0])}" if not daily else f", against {{price.then}} on {when(b[0])}"
        items.append({"claim": f"{m[2][0].upper()}{m[2][1:]} was at {{price}} {unit} {'on' if daily else 'in'} {when(d)}.", "meaning": f"That is {m[4]}{then}."})
    else:
        lack = f"FinLit doesn't hold a price for {m[2]} that it can set beside this margin." if not m[3] else f"FinLit couldn't read the price of {m[2]} just now."
    if main and main.get("held") and main.get("share") and main.get("segment"):
        src = doc.source(f"{name}, revenue by segment, from its own filing", link=f"/stocks/{who['symbol']}")
        doc.put("main", D.cell(float(main["share"]), "pct", str(main.get("label") or ""), src))
        items.append({"claim": f"Its largest part is {main['segment']}.", "meaning": f"It brought in {{main}} of its segments' revenue in {main.get('label')}."})
    end = str(((((who.get("fin") or {}).get("quarterly") or {}).get("pl") or {}).get("periodEnds") or [""])[-1])[:10]
    held = [w for w in W.behind(who.get("words") or {}, end) if re.search(r"\bmargins?\b", w["text"], re.I)][:1] if end else []
    text = W.carried(doc, held[0], "why.") if held else ""
    if text:                                               # what the reports say of the newest quarter's margin, in their words
        items.append({**D.claimed(text, doc.cells), "about": "report", "source": W.sourced(doc, held[0])})
    elif not who.get("more") and not any(str(b.get("title")).startswith(BEHIND) for b in base["blocks"]):
        items.append({"claim": "FinLit's reports give no reason for the newest quarter's margin.", "meaning": "So this answer doesn't tie it to the price."})
    items.append({"claim": "A margin moves with more than one price.", "meaning": "Volumes, other costs and what the company sells move it as well, so the two need not move together."})
    if len(items) >= 2:
        blocks.append({"kind": "points", "title": "The price and the business", "items": items})
    last = [{"kind": "nothold", "text": lack}] if lack else []
    _join(base, doc, blocks, last)
    base["blocks"][0]["text"] = lead
    return base


def _join(base: Dict[str, Any], doc: Any, blocks: List[Dict[str, Any]], end: List[Dict[str, Any]]) -> None:
    """Blocks made on their own page of cells and sources, joined to a finished document after its scope (`end` before its sources)."""
    listed = next(b for b in base["blocks"] if b["kind"] == "sources")
    listed["items"] = list(listed["items"])
    ids: Dict[str, str] = {}
    for s in doc.sources:
        same = next((o["id"] for o in listed["items"] if (o["name"], o.get("link")) == (s["name"], s.get("link"))), None)
        ids[s["id"]] = same or f"m{s['id']}"
        if not same:
            new = D.Source({**s, "id": ids[s["id"]]})
            new.words = getattr(s, "words", ())
            listed["items"].append(new)
    for cid, c in doc.cells.items():
        base["cells"][cid] = {**c, "source": ids[c["source"]]}

    def renamed(b: Any) -> Any:
        return {k: ids.get(v, v) if k == "source" else [ids.get(i, i) for i in v] if k == "sources" else renamed(v) for k, v in b.items()} if isinstance(b, dict) else [renamed(x) for x in b] if isinstance(b, list) else b
    at = 1 + max(i for i, b in enumerate(base["blocks"]) if b["kind"] in ("verdict", "scope"))
    base["blocks"][at:at] = [renamed(b) for b in blocks]
    z = next(i for i, b in enumerate(base["blocks"]) if b["kind"] == "sources")
    base["blocks"][z:z] = [renamed(b) for b in end]
