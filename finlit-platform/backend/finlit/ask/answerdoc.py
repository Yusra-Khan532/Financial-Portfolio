"""The answer document (docs/finlit-ai/ANSWER-PRESENTATION.md, sections 2, 3 and 5.1): an answer is a list of typed blocks. Code fills every
figure, table and chart; whoever writes the words writes only words and names a figure by its cell, "{np.now}", never by typing it.

    doc    {v, type, subject, private, cells: {id: cell}, blocks: [block]}
           private                                            false only for a document filled from public data alone; true, or not said, for one
                                                              that holds anything of the member's own: no writer is ever asked about it
    cell   {value, unit, period, basis, source, display}     display is made by show() alone, and validate() makes it again to compare
           short                                              an amount in Rs crore without its unit, for a table whose column names the unit
           derived {formula, op, inputs}                      a figure FinLit worked out: its formula in plain words and its input cells;
                                                              validate() works it out again
    words  a string in which "{cell id}" stands for that cell's display text. Every string of a block may hold one (titles, notes, table text,
           names, sources, follow-ups), so whoever shows a document fills them all; validate() refuses one that names no cell

`validate(doc)` returns what is wrong in words (empty: the document may be sent), `to_text(doc)` is the plain text for copy, share, history,
memory, the graders and older pages, `schema()` is the JSON schema the page checks against. Pure: tested (tests/test_answer_doc.py)."""
from __future__ import annotations

import functools
import re
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

VERSION = 1
POINTS_MOST = 8          # the most points one box holds (the coordinator, 30 Dec 2026: a held answer's points stay in one box; the page shows six)
TYPES = ("results", "overview", "change", "comparison", "valuation", "sector", "concept", "move", "lately", "ranking", "measure",
         "management", "advice", "howto", "figure", "report", "fund")
BLOCKS = ("verdict", "scope", "keyfigures", "table", "bridge", "chart", "points", "twosides", "definition", "timeline", "quote", "howtoread", "watch",
          "nothold", "plan", "sources", "followups")
UNITS = ("inr_cr", "inr", "inr0", "num", "pctn", "ppn", "pct", "pct2", "pp", "pp2", "pts2", "x", "x2", "count", "days", "text")
COLUMN_TYPES = ("text", "money", "percent", "multiple", "number", "date")
BASES = ("consolidated", "standalone")
GOOD = ("up", "down", "none")                 # which way is good for a measure; the page colours a change only for up or down
REF = re.compile(r"\{([a-z][a-z0-9_.]*)\}")
BRIDGE_GAP = 1.0                                # Rs crore: the rounding of the figures as filed
CELL_ID = re.compile(r"^[a-z][a-z0-9_.]*$")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MINUS = "\u2212"
RUPEE = "\u20b9"
# Scope 1, 2 and 3 and CO2 are names, in that exact form only (the emissions answer; the coordinator's ruling, 28 Dec 2026)
# a figure typed into the words: a digit that is no part of a period (Q2 FY27, Sep 2026, 30 Sep 2026, 2026) or of a name (52-week, 5-year)
_PERIOD = re.compile(r"\bQ[1-4](?:\s?FY\s?\d{2,4})?\b|\bFY\s?\d{2,4}(?:-\d{2,4})?\b|\b(?:\d{1,2}\s+)?(?:(?:" + "|".join(MONTHS) + r")[a-z]*[\u2013-])?(?:" + "|".join(MONTHS)
                     + r")[a-z]*\s+(?:19|20)\d{2}\b|\b(?:19|20)\d{2}(?:[\u2013-]\d{2})?\b|\b\d{1,2}[- ](?:year|quarter|month|week|day)s?\b|\bNifty (?:(?:Smallcap|Midcap|Next) )?\d+\b|\b(?:CET[- ]?1|(?:Additional )?Tier[- ]?[12]|(?-i:Scope [123]|CO2))\b(?![.,]?\d|\s?%)", re.I)


def is_private(doc: Any) -> bool:
    """Whether a document may hold a member's own data. Only a plain false says it does not."""
    return not (isinstance(doc, dict) and doc.get("private") is False)


# ------------------------------------------------------------------------------------------------ the one formatter
def grouped(v: float, places: int) -> str:
    """The size of a number in Indian grouping: 1234567.8 -> '12,34,567.8'. No sign."""
    whole, _, frac = f"{abs(v):.{places}f}".partition(".")
    if len(whole) > 3:
        whole = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", whole[:-3]) + "," + whole[-3:]
    return whole + ("." + frac if frac else "")


def show(value: Any, unit: str, signed: bool = False, loss: bool = False) -> str:
    """A cell's display text; the only place in an answer document where a number becomes text. `signed`: a change, "+5.6%". `loss`: a profit
    line, where below zero reads "loss of", never a bare minus. "pct2" is a ratio a filing prints to two decimals (net NPA 0.42%), where one
    decimal would lose the change; every other percentage has one. "num", "pctn" and "ppn" are for a sum's own figures, written as given ("12%"). "pts2" is percentage points under a column head that says so. "x2" is a multiple whose second decimal a reader needs to redo a sum ("1.63 times").
    Fewer than ten days have a decimal, or "1 day" would stand in every row."""
    if unit == "text":
        return " ".join(str(value).split())
    v = float(value)
    places = {"inr_cr": 0 if abs(v) >= 100 else 1, "inr": 2, "inr0": 0, "pct": 1, "pct2": 2, "pp": 1, "pp2": 2, "pts2": 2, "x": 1, "x2": 2, "count": 0, "days": 1 if abs(v) < 10 and v != int(v) else 0, "num": 2, "pctn": 2, "ppn": 2}[unit]
    if unit == "count" and v != int(v):
        places = 1
    n = grouped(v, places)
    if unit == "days":
        n = n.removesuffix(".0")
    if unit == "inr_cr":                                   # "₹84 crore": a decimal only when it says something
        n = n.removesuffix(".0")
    if unit in ("num", "pctn", "ppn"):                     # as a person writes it: "12%", "8.5%", "8.04"
        n = n.rstrip("0").rstrip(".")
    zero = not re.search(r"[1-9]", n)
    body = {"inr_cr": f"{RUPEE}{n} crore", "inr": f"{RUPEE}{n}", "inr0": f"{RUPEE}{n}", "pct": f"{n}%", "pct2": f"{n}%", "pp": f"{n} percentage points", "pp2": f"{n} percentage points", "pts2": n, "x": f"{n} times", "x2": f"{n[:-1] if n.endswith('0') else n} times", "num": n, "pctn": f"{n}%", "ppn": "1 percentage point" if n == "1" else f"{n} percentage points",
            "count": n, "days": "1 day" if n == "1" else f"{n} days"}[unit]
    if zero:
        return "nil" if unit == "inr_cr" else body
    if loss and v < 0:
        return f"loss of {body}"
    return (MINUS if v < 0 else "+" if signed else "") + body


# how a derived cell is worked out from its inputs' values, in order
OPS: Dict[str, Callable[..., Any]] = {
    "difference": lambda a, b: a - b, "sum": lambda *v: sum(v), "share": lambda a, b: a / b * 100, "growth": lambda a, b: (a / b - 1) * 100, "times": lambda a, b: a / b, "rest": lambda total, *parts: total - sum(parts),
    "size": abs, "change": lambda a, b: change(a, b, "-", "-")["value"]}       # type: ignore[index]
CAUSAL = re.compile(r"\b(?:because|due to|owing to|thanks to|led by|driven by|as a result|caused by|on account of|resulted in)\b", re.I)


def as_shown(v: Any, unit: str) -> Any:
    """An amount as its display rounds it: a difference is worked out from the figures the reader sees."""
    return round(v, 0 if abs(v) >= 100 else 1) if unit == "inr_cr" and isinstance(v, (int, float)) else v


def _gap_shown(c: Dict[str, Any], cells: Dict[str, Any]) -> Optional[str]:
    """How a gap between two amounts, or its size, is shown: worked out from the two as shown, so that a reader who takes one from the other gets
    the same figure. Its value stays exact. None for every other cell."""
    d = c.get("derived") or {}
    held = [cells.get(i) for i in d.get("inputs") or []]
    if c.get("unit") != "inr_cr" or not held or any(h is None or h["unit"] != "inr_cr" for h in held):
        return None
    if d.get("op") == "difference" and c.get("signed"):
        return show(round(as_shown(held[0]["value"], "inr_cr") - as_shown(held[1]["value"], "inr_cr"), 1), "inr_cr", True)       # type: ignore[index]
    if d.get("op") == "size" and _gap_shown(held[0], cells):                       # type: ignore[arg-type]
        return str(held[0]["display"]).lstrip("+" + MINUS)                          # type: ignore[index]
    return None


def derive(op: str, formula: str, inputs: Sequence[str], cells: Dict[str, Any], unit: str, period: str, **kw: Any) -> Dict[str, Any]:
    """A cell worked out from other cells, with its formula in plain words; its source and basis are its first input's."""
    first = cells[inputs[0]]
    places = 1 if unit in ("pct", "pp", "x") else 2
    value = OPS[op](*(cells[i]["value"] for i in inputs))
    out = cell(value if isinstance(value, str) else round(value, places), unit, period, first["source"], first["basis"], **kw)
    out = {**out, "derived": {"formula": formula, "op": op, "inputs": list(inputs)}}
    seen = _gap_shown(out, cells)
    return {**out, "display": seen, "short": short(seen)} if seen else out


def _derived_faults(cid: str, c: Dict[str, Any], cells: Dict[str, Any]) -> List[str]:
    d = c["derived"]
    inputs = d.get("inputs") or []
    if d.get("op") not in OPS or not d.get("formula") or not inputs or any(i not in cells or i == cid for i in inputs):
        return [f"cell {cid}: worked out from cells or by a rule that is not there"]
    try:
        made = OPS[d["op"]](*(cells[i]["value"] for i in inputs))
        same = made == c["value"] if isinstance(made, str) else abs(made - c["value"]) <= 0.0501 if c["unit"] in ("pct", "pp", "x") else abs(made - c["value"]) <= 0.00501
    except (TypeError, ValueError, ZeroDivisionError):
        same = False
    return [] if same else [f"cell {cid}: its formula does not give {c.get('value')}"]


def cell(value: Any, unit: str, period: str, source: str, basis: Optional[str] = None, signed: bool = False, loss: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {"value": value, "unit": unit, "period": period, "basis": basis, "source": source}
    if signed:
        out["signed"] = True
    if loss:
        out["loss"] = True
    out["display"] = show(value, unit, signed, loss)
    if unit == "inr_cr":
        out["short"] = short(out["display"])
    return out


def short(display: str) -> str:
    """An amount's display without its unit: "loss of \u20b91,404 crore" -> "loss of 1,404"."""
    return display.replace(RUPEE, "").replace(" crore", "")


FAR = 11                   # from this many times the earlier figure up, the change is told in words: "+11,311.8%" says only that the base was next to nothing


def change(now: Optional[float], then: Optional[float], period: str, source: str, basis: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The change between two figures in Rs crore. A percent only between two positive figures; with a loss on either side, what happened in
    words, with its size in rupees where both are losses. None when either is not held."""
    if now is None or then is None:
        return None
    if now > 0 and then > 0 and now / then >= FAR:
        return cell("up from a very small figure", "text", period, source, basis)
    if now > 0 and then > 0:
        return cell(round((now / then - 1) * 100, 1), "pct", period, source, basis, signed=True)
    if now < 0 and then < 0:
        gap = abs(now) - abs(then)
        said = "loss unchanged" if not gap else f"loss {'wider' if gap > 0 else 'narrower'} by {show(abs(gap), 'inr_cr')}"
    elif now < 0:
        said = "loss, from a profit" if then > 0 else "loss, from nil"
    elif then < 0:
        said = "profit, from a loss" if now > 0 else "nil, from a loss"
    else:
        said = "no change" if now == then else "nil a year earlier" if then == 0 else "now nil"
    return cell(said, "text", period, source, basis)


def day(iso: Any) -> str:
    """'22 Oct 2026' from '2026-10-22'; '' when it is not a date."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


# ------------------------------------------------------------------------------------------------ words
def refs(text: Any) -> List[str]:
    return REF.findall(str(text or ""))


def said(text: Any, cells: Dict[str, Any]) -> str:
    """The words with each "{cell id}" replaced by its display text."""
    return REF.sub(lambda m: str((cells.get(m.group(1)) or {}).get("display", m.group(0))), str(text or ""))


CLAIM = 90                                                  # the most characters a point's claim may have as shown: it is drawn bold, the rest is its meaning
_BREAKS = (r"; ", r", but ", r", while ", r", so ", r", and (?=its |the |a |net |operating |sales |revenue |profit )", r": ", r", (?=although |though |after )", r" and (?=its )", r" while ")


def claimed(text: str, cells: Dict[str, Any], lead: str = "How FinLit's report puts it") -> Dict[str, str]:
    """A sentence as a point: {claim, meaning?}, the claim short enough to be drawn bold. A long one is parted where a new clause begins, words and
    figures unchanged; one that cannot be parted stands whole as the meaning under `lead`."""
    text = text.strip()
    if len(said(text, cells)) <= CLAIM:
        return {"claim": text}
    for rx in _BREAKS:
        for m in re.finditer(rx, text):
            head, rest = text[:m.start()].rstrip(" ,;:"), text[m.end():].strip()
            if 20 <= len(said(head, cells)) < CLAIM and len(rest.split()) >= 3 and head.count("(") == head.count(")") and not re.search(r"\b(?:In|From|After|When|While|If|As) [^,]*$", head):
                return {"claim": head + ".", "meaning": ("So " + rest) if rx == r", so " else rest[0].upper() + rest[1:]}
    return {"claim": lead + ".", "meaning": text}


def short_claims(blocks: Sequence[Any], cells: Dict[str, Any]) -> None:
    """Each point whose claim is too long to be drawn bold, parted in place; what it had as its meaning follows."""
    for b in blocks:
        for x in (b.get("items") or []) if isinstance(b, dict) and b.get("kind") == "points" else []:
            if len(said(x.get("claim"), cells)) > CLAIM:
                got = claimed(str(x["claim"]), cells, "What the figures say")
                x["claim"], x["meaning"] = got["claim"], " ".join(t for t in (got.get("meaning"), x.get("meaning")) if t)


def finished(make: Any) -> Any:
    """A filler whose document leaves with every point's claim short enough to be drawn bold."""
    @functools.wraps(make)
    def made(*a: Any, **kw: Any) -> Any:
        doc = make(*a, **kw)
        if isinstance(doc, dict):
            short_claims(doc.get("blocks") or [], doc.get("cells") or {})
        return doc
    return made


def typed_figure(text: Any) -> Optional[str]:
    """The first figure typed into the words instead of named by its cell, or None. Periods and dates are no figures."""
    left = _PERIOD.sub(" ", REF.sub(" ", str(text or "")))
    m = re.search(r"[" + RUPEE + r"]?\d[\d,.]*\s?%?", left)
    return m.group(0).strip() if m else None


# FinLit's company list, only its names with a digit in them (360 One Wam, 3M India): {symbol: the full name, as listed and as the page shows it}.
# companies.load fills it. A document that named such a company was not sent, its name read as a typed figure (the coordinator's ruling, 28 Dec 2026)
_DIGIT_NAMES: Dict[str, Tuple[str, ...]] = {}


def shown_name(name: str) -> str:
    """A listed name as the page shows it: "3M India Ltd" is 3M India, "Dixon Technologies (India) Limited" is Dixon Technologies."""
    name = " ".join(str(name).split())
    for end in (" Limited", " Ltd.", " Ltd", " (India)"):
        name = name.removesuffix(end)
    return name


def know_names(listed: Dict[str, str]) -> None:
    """Takes the company list {symbol: name}."""
    names = {str(s).upper(): tuple(dict.fromkeys((" ".join(str(n).split()), shown_name(n)))) for s, n in listed.items() if re.search(r"\d", str(n))}
    _DIGIT_NAMES.clear()
    _DIGIT_NAMES.update(names)


def _names_of(doc: Dict[str, Any]) -> Optional[re.Pattern]:
    """The full names with a digit of the companies in this document (its subject, its links, its sources' pages), or None."""
    subject = doc.get("subject") or {}
    syms = set(str(subject.get("id") or "").split(",")) if subject.get("kind") in ("company", "companies") else set()
    pages = [*(doc.get("links") or {}).values(), *(x.get("link") for b in doc.get("blocks") or [] if b.get("kind") == "sources" for x in b.get("items") or [] if isinstance(x, dict))]
    syms |= {m[1] for m in (re.match(r"/stocks/([A-Z0-9&_-]+)", str(p or "")) for p in pages) if m}
    names = sorted({n for s in syms for n in _DIGIT_NAMES.get(s, ())}, key=len, reverse=True)
    return re.compile(r"(?<![\w.,])(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.I) if names else None


def words_in(text: Any, cells: Dict[str, Any]) -> int:
    return len(said(text, cells).split())


# ------------------------------------------------------------------------------------------------ within its length, never dropped for it
LINE_WORDS = 45                                             # line one and the scope line, as shown
_STOPS = re.compile(r"(?<=[.?!])(?<!\bNo\.)(?<!\bvs\.)(?<!\bLtd\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bInc\.)(?<!\bCo\.)(?<!\bSt\.)(?<!\b[A-Z]\.)\s+(?=[A-Z0-9{\u20b9\"\u201c(])")
_CLAUSES = (r"; ", r", (?:and|but|while|so) ", r": ")


def _whole(text: str, cells: Dict[str, Any], most: int = LINE_WORDS) -> Tuple[str, List[str]]:
    """(the whole sentences that fit in `most` words, those that do not), in order. A first sentence too long by itself is parted where a new
    clause begins; one that cannot be parted stands as it is."""
    parts = [t.strip() for t in _STOPS.split(text.strip()) if t.strip()]
    kept: List[str] = []
    while parts and words_in(" ".join([*kept, parts[0]]), cells) <= most:
        kept.append(parts.pop(0))
    if kept or not parts:
        return " ".join(kept), parts
    for rx in _CLAUSES:
        for m in reversed(list(re.finditer(rx, parts[0]))):
            head, rest = parts[0][:m.start()].rstrip(" ,;:"), parts[0][m.end():].strip()
            if 6 <= words_in(head, cells) <= most and len(rest.split()) >= 3 and head.count("(") == head.count(")"):
                return head + ".", [rest[0].upper() + rest[1:], *parts[1:]]
    return parts[0], parts[1:]


def fitted(doc: Any) -> Any:
    """The document with its line one and its scope within LINE_WORDS (COM-37 was lost for its 46th word, 28 Dec 2026): the whole sentences that fit
    stay, and what does not fit is told first under them, no word and no figure left out. A document within its length is returned as it is."""
    if not isinstance(doc, dict):
        return doc
    cells, blocks = doc.get("cells") or {}, list(doc.get("blocks") or [])
    moved: List[str] = []
    first = blocks[0] if blocks and isinstance(blocks[0], dict) else {}
    if first.get("kind") == "verdict" and str(first.get("text")).rstrip().endswith(":"):          # line one stands alone: it never leads into the next block
        blocks[0] = {**first, "text": str(first["text"]).rstrip().rstrip(":").rstrip() + "."}
        doc = {**doc, "blocks": blocks}
    for i, b in enumerate(blocks[:2]):
        if isinstance(b, dict) and b.get("kind") in ("verdict", "scope") and words_in(b.get("text"), cells) > LINE_WORDS:
            kept, rest = _whole(str(b["text"]), cells)
            blocks[i] = {**b, "text": kept}
            moved += rest
    if not moved:
        return doc
    at = next((i for i, b in enumerate(blocks) if b.get("kind") == "points" and len(b.get("items") or []) < 5), None)
    if at is not None and len(moved) == 1:                 # beside what stands out already, first
        blocks[at] = {**blocks[at], "items": [claimed(moved[0], cells, "What goes with it"), *blocks[at]["items"]]}
    else:
        after = 1 + max(i for i, b in enumerate(blocks) if b.get("kind") in ("verdict", "scope"))
        blocks.insert(after, {"kind": "howtoread", "title": "What goes with it", "text": " ".join(moved)})
    return {**doc, "blocks": blocks}


# ------------------------------------------------------------------------------------------------ the check
def _texts(b: Dict[str, Any]) -> List[Tuple[str, str]]:
    """(where, words) for every string of a block in which a cell may be named."""
    k, out = b.get("kind"), []
    for f in ("title", "text", "detail", "note", "term", "formula", "example", "emptyWhy", "claim"):
        if isinstance(b.get(f), str):
            out.append((f, b[f]))
    for i, x in enumerate(b.get("items") or []):
        if k in ("sources", "followups", "quote") or not isinstance(x, dict):
            continue
        out += [(f"items.{i}.{f}", x[f]) for f in ("claim", "meaning", "says", "what", "why", "measure") if isinstance(x.get(f), str)]
    for s in ("left", "right"):
        side = b.get(s)
        if isinstance(side, dict):
            out += [(f"{s}.{f}", side[f]) for f in ("title", "emptyWhy") if isinstance(side.get(f), str)]
            out += [(f"{s}.{i}", x) for i, x in enumerate(side.get("points") or []) if isinstance(x, str)]
    for i, r in enumerate(b.get("rows") or []):
        out += [(f"rows.{i}.{c}", v["text"]) for c, v in (r.get("cells") or {}).items() if isinstance(v, dict) and isinstance(v.get("text"), str)]
    return out


def _cell_ids(b: Dict[str, Any]) -> List[str]:
    """Every cell a block shows: in its tiles and table by id, in its words by reference."""
    out = [r for _, t in _texts(b) for r in refs(t)]
    for x in b.get("items") or []:
        if isinstance(x, dict):
            out += [x[f] for f in ("cell", "change") if isinstance(x.get(f), str)]
    for r in b.get("rows") or []:
        out += [v["cell"] for v in (r.get("cells") or {}).values() if isinstance(v, dict) and isinstance(v.get("cell"), str)]
    if isinstance(b.get("total"), dict) and isinstance(b["total"].get("cell"), str):
        out.append(b["total"]["cell"])
    return out


def _between(n: int, lo: int, hi: int, what: str) -> List[str]:
    return [] if lo <= n <= hi else [f"{what}: {n}, wants {lo} to {hi}"]


def _check_table(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    cols, rows = b.get("columns") or [], b.get("rows") or []
    p = _between(len(rows), 2, 10, "table rows") + _between(len(cols), 2, 5, "table columns")
    keys = [c.get("key") for c in cols]
    if len(set(keys)) != len(keys):
        p.append("table: two columns share a key")
    for c in cols:
        if c.get("type") not in COLUMN_TYPES:
            p.append(f"table column {c.get('key')}: unknown type {c.get('type')}")
        if not str(c.get("key") or "").strip() or not str(c.get("label") or "").strip():
            p.append(f"table column {c.get('key')}: no key or no label (the page leaves such a table out)")
        if c.get("changeOf") is not None and (c["changeOf"] not in keys or c["changeOf"] == c.get("key")):
            p.append(f"table column {c.get('key')}: the change of a column that is not there")
        if not isinstance(c.get("priority"), int):
            p.append(f"table column {c.get('key')}: no priority")
    for i, r in enumerate(rows):
        got = r.get("cells") or {}
        if set(got) - set(keys):
            p.append(f"table row {i + 1}: a cell with no column")
        for k in keys:
            v = got.get(k)
            if r.get("best") is not None and k == keys[0] and (r.get("good") not in ("up", "down") or not {"cell", "text"} & set(got.get(r["best"]) or {})):
                p.append(f"table row {i + 1}: a best value on a row that is not ranked")
            if not isinstance(v, dict) or not (v.get("cell") or v.get("text") or v.get("blank")):
                p.append(f"table row {i + 1}, {k}: empty with no reason")
    return p


def _check_bridge(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    """What each line added to a total or took from it: signed amounts in Rs crore that add up to it, give or take the last printed decimal."""
    p = _items(2, 9, ("name", "cell"))(b, cells, src)
    total = b.get("total") if isinstance(b.get("total"), dict) else {}
    held = [cells.get(str(x.get("cell"))) for x in [*(b.get("items") or []), total] if isinstance(x, dict)]
    if not b.get("title") or not total.get("name"):
        p.append("bridge: no title or no name for its total")
    if any(c is None or c["unit"] != "inr_cr" or not c.get("signed") for c in held):
        return p + ["bridge: every part and the total are signed amounts in Rs crore"]
    gap = sum(c["value"] for c in held[:-1]) - held[-1]["value"]                 # type: ignore[index]
    return p + ([f"bridge: its parts miss the total by {show(abs(gap), 'inr_cr')}"] if abs(gap) > BRIDGE_GAP else [])


def _check_chart(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    x, series = b.get("x") or [], b.get("series") or []
    p = _between(len(series), 1, 3, "chart series")
    if b.get("form") not in ("bar", "line"):
        p.append(f"chart: unknown form {b.get('form')}")
    if b.get("unit") not in UNITS:
        p.append("chart: no unit")
    if b.get("source") not in src:
        p.append("chart: no source")
    if any(not isinstance(m, int) or not 0 <= m < len(x) or any((s.get("values") or [None] * len(x))[m] is None for s in series) for m in b.get("marks") or []):
        p.append("chart: a mark on a bar that is not there")
    if b.get("at") is not None and (len(b["at"]) != len(x) or any(v <= u for u, v in zip(b["at"], b["at"][1:]))):
        p.append("chart: its places on the time axis don't fit its periods")
    for s in series:
        vals = s.get("values") or []
        if len(vals) != len(x):
            p.append(f"chart {s.get('name')}: {len(vals)} values for {len(x)} periods")
        if sum(v is not None for v in vals) < 3:
            p.append(f"chart {s.get('name')}: fewer than 3 points")
    return p


def _check_sides(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    p: List[str] = []
    filled = 0
    for s in ("left", "right"):
        side = b.get(s) or {}
        n = len(side.get("points") or [])
        filled += bool(n)
        if not side.get("title"):
            p.append(f"twosides {s}: no title")
        if n > 4:
            p.append(f"twosides {s}: {n} points, at most 4")
        if not n and not side.get("emptyWhy"):
            p.append(f"twosides {s}: no points and no reason why")
    return p if filled else p + ["twosides: both sides empty"]


def _items(lo: int, hi: int, needs: Sequence[str]) -> Callable[..., List[str]]:
    def check(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
        items = b.get("items") or []
        p = _between(len(items), lo, hi, b["kind"])
        for i, x in enumerate(items):
            p += [f"{b['kind']} {i + 1}: no {f}" for f in needs if not (isinstance(x, dict) and x.get(f))]
            if isinstance(x, dict) and "source" in x and x["source"] not in src:
                p.append(f"{b['kind']} {i + 1}: source {x['source']} is not listed")
        return p
    return check


def _check_points(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    p = _items(2, POINTS_MOST, ("claim",))(b, cells, src)
    if not b.get("title"):
        p.append("points: no heading")
    for i, x in enumerate(b.get("items") or []):
        if len(re.findall(r"[A-Za-z]{2,}", REF.sub(" ", str(x.get("claim") or "")))) < 3:
            p.append(f"points {i + 1}: only a figure, no claim")
        if len(said(x.get("claim"), cells)) > CLAIM and x.get("plain") is not True:     # a plain point draws nothing bold: no claim to keep short
            p.append(f"points {i + 1}: a claim of {len(said(x.get('claim'), cells))} characters, at most {CLAIM}: the rest is its meaning")
    return p


def _text_block(most: int, fields: Sequence[str] = ("text",)) -> Callable[..., List[str]]:
    def check(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
        n = sum(words_in(b.get(f), cells) for f in fields)
        return ([] if str(b.get("text") or "").strip() else [f"{b['kind']}: empty"]) + ([f"{b['kind']}: {n} words, at most {most}"] if n > most else [])
    return check


PLAN_NAMES = {"silver": "every paid plan", "gold": "Gold", "platinum": "Platinum"}


def _check_plan(b: Dict[str, Any], cells: Dict[str, Any], src: set) -> List[str]:
    """What the member's plan leaves out, in one line that names the plan: no figure, and never that FinLit has none."""
    p = _text_block(45)(b, cells, src)
    text = str(b.get("text") or "")
    if PLAN_NAMES.get(str(b.get("plan")), "\0") not in text:
        p.append("plan: the line doesn't name its plan")
    if refs(text) or re.search(r"\b(?:not held|doesn't hold|don't hold|holds no)\b", text):
        p.append("plan: a figure, or a claim that FinLit has none")
    return p


CHECKS: Dict[str, Callable[..., List[str]]] = {
    "verdict": _text_block(LINE_WORDS), "scope": _text_block(LINE_WORDS), "howtoread": _text_block(110), "nothold": _text_block(60),
    "plan": _check_plan,
    "definition": _text_block(120, ("text", "detail", "formula", "example")),
    "keyfigures": _items(2, 4, ("name", "cell")), "table": _check_table, "bridge": _check_bridge, "chart": _check_chart, "points": _check_points,
    "twosides": _check_sides, "timeline": _items(2, 6, ("date", "what", "source")), "quote": _items(1, 3, ("text", "speaker", "source")),
    "watch": _items(1, 3, ("measure",)), "sources": _items(1, 30, ("id", "name")), "followups": _items(2, 3, ("text",)),
}


def _own_figures(ids: Sequence[str], cells: Dict[str, Any]) -> set:
    """The cells behind some shown ones: a change's size stands for the change."""
    out = set()
    for i in ids:
        d = (cells.get(i) or {}).get("derived") or {}
        out.add(d["inputs"][0] if d.get("op") == "size" and d.get("inputs") else i)
    return out


def _repeats(blocks: Sequence[Dict[str, Any]], cells: Dict[str, Any]) -> List[str]:
    """A side's point whose figures all stand in one table row says nothing the table does not."""
    rows = [_own_figures([v["cell"] for v in (r.get("cells") or {}).values() if isinstance(v, dict) and "cell" in v], cells) for b in blocks if b["kind"] == "table" for r in b.get("rows") or []]
    out = []
    for b in blocks:
        for s in ("left", "right") if b["kind"] == "twosides" else ():
            for i, t in enumerate((b.get(s) or {}).get("points") or []):
                got = _own_figures(refs(t), cells)
                if got and any(got <= r for r in rows):
                    out.append(f"twosides {s} {i + 1}: only repeats a row of the table")
    return out


def _strings(x: Any) -> List[str]:
    """Every string in a block, wherever it stands."""
    if isinstance(x, str):
        return [x]
    inner = x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()
    return [w for v in inner for w in _strings(v)]


class Source(dict):                                       # type: ignore[type-arg]
    """One item of a document's source list, with the words it was read from: a report's line often holds no figure, so no cell says which block
    rests on it. The words stay with the server; they are no part of the document."""
    words: Tuple[str, ...] = ()


def _runs(text: Any, n: int = 5) -> set:
    """Every run of n words in a text, as a reader sees them."""
    w = re.findall(r"[\w\u20b9%.,&'-]*\w%?", re.sub(r"\bCr\b", "crore", str(text or "")).lower())
    w = [x.strip(".,'") for x in w]
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))} if w else set()


def _told_words(b: Any) -> List[str]:
    if isinstance(b, dict):
        return [t for k, v in b.items() if k not in ("kind", "source", "sources", "cell", "id", "link") for t in _told_words(v)]
    return [t for v in b for t in _told_words(v)] if isinstance(b, list) else [b] if isinstance(b, str) else []


def _block_sources(b: Dict[str, Any], cells: Dict[str, Any]) -> List[str]:
    """Every source a block rests on: its cells', those of the figures a cell was worked out from, and those its items name."""
    out: List[str] = []
    todo, seen = _cell_ids(b), set()
    while todo:
        cid = todo.pop(0)
        c = cells.get(cid) or {}
        if cid in seen:
            continue
        seen.add(cid)
        if c.get("source"):
            out.append(c["source"])
        todo += (c.get("derived") or {}).get("inputs") or []
    out += [x["source"] for x in [b, *(b.get("items") or [])] if isinstance(x, dict) and isinstance(x.get("source"), str)]
    return list(dict.fromkeys(out))


def _opens(text: str) -> bool:
    """Whether a point opens with a short claim and goes on: "Costs outran income. Total expenses rose 9.6%, ..."."""
    m = re.match(r"(.+?[.!?:]) (?=[A-Z0-9\u20b9\u201c])", text)
    return bool(m) and len(m[1]) <= 90          # type: ignore[index]


def with_sources(doc: Any) -> Any:
    """The document with each block's whole source list on it (`sources`, in the order of the list at the end), so that whoever draws a block shows
    all of them: one rule for every block, with one source or several. A block whose words name no source of their own stands on the document's opening."""
    if not isinstance(doc, dict):
        return doc
    short_claims(doc.get("blocks") or [], doc.get("cells") or {})
    listed = [x for b in doc.get("blocks") or [] if b.get("kind") == "sources" for x in b.get("items") or []]
    order, cited = [x["id"] for x in listed], set()
    known = {x["id"]: [_runs(w) for w in x.words] for x in listed if isinstance(x, Source) and x.words}
    for b in doc.get("blocks") or []:
        if b.get("kind") not in ("sources", "followups"):
            held = {*_block_sources(b, doc.get("cells") or {}), *(b.get("sources") or [])}
            runs = set().union(*(_runs(said(t, doc.get("cells") or {})) for t in _told_words(b))) if known else set()
            held |= {i for i, told in known.items() if any(w & runs for w in told)}
            cited |= held
            if held:
                b["sources"] = [i for i in order if i in held]
            if b.get("kind") not in ("howtoread", "definition", "chart"):          # one place for a block's sources
                b.pop("source", None)
            for x in b.get("items") or [] if b.get("kind") == "watch" else []:
                x.pop("source", None)
    opening = next((b.get("sources") for b in doc.get("blocks") or [] if b.get("kind") == "verdict"), None) or [i for i in order if i in cited or i not in known][:1]
    for b in doc.get("blocks") or []:
        if b.get("kind") == "twosides":                    # in one box every point opens with its claim, or none does
            b["claims"] = all(_opens(said(p, doc.get("cells") or {})) for s in ("left", "right") for p in (b.get(s) or {}).get("points") or [])
        if b.get("kind") in ("table", "chart", "points", "twosides", "watch", "howtoread") and not b.get("sources") and opening:
            b["sources"] = list(opening)
    for b in doc.get("blocks") or []:                      # a report whose line was left out in the end is no source of this document
        if b.get("kind") == "sources":
            b["items"] = [x for x in b["items"] if x["id"] in cited or x["id"] not in known]
    return doc


def validate(doc: Any) -> List[str]:
    """What is wrong with a document, in words; [] when it may be sent."""
    if not isinstance(doc, dict):
        return ["not a document"]
    p: List[str] = []
    if doc.get("v") != VERSION:
        p.append(f"version {doc.get('v')}, this is {VERSION}")
    if doc.get("type") not in TYPES:
        p.append(f"unknown type {doc.get('type')}")
    if not isinstance(doc.get("private", True), bool):
        p.append("private is not true or false")
    cells, blocks = doc.get("cells") or {}, doc.get("blocks") or []
    kinds = [b.get("kind") if isinstance(b, dict) else None for b in blocks]
    if any(k not in BLOCKS for k in kinds):
        return p + [f"unknown block {k}" for k in kinds if k not in BLOCKS]
    if not kinds or kinds[0] != "verdict":
        p.append("the verdict is not first")
    elif str((doc["blocks"][0] or {}).get("text") or "").rstrip().endswith(":"):
        p.append("line one ends in a colon")
    for k in ("verdict", "scope", "sources", "followups"):
        if kinds.count(k) > 1:
            p.append(f"more than one {k}")
    left = [w for b in blocks for w in _strings(b) if "{" in said(w, cells)]
    if left:
        p.append(f"words left with a mark that names no cell: {left[0][:60]}")
    listed = [x.get("id") for b in blocks if b["kind"] == "sources" for x in b.get("items") or [] if isinstance(x, dict)]
    src = set(listed)
    if len(src) != len(listed):
        p.append("a source is listed twice")
    for b in blocks:
        for x in (b.get("items") or []) if b["kind"] == "sources" else []:
            if isinstance(x, dict) and (not x.get("link") or str(x["link"]).rstrip("/") in ("/glossary", "/learn", "/stocks")):
                p.append(f"source {x.get('id')}: no link to its own place")
    for cid, c in cells.items():
        if not CELL_ID.match(cid):
            p.append(f"cell {cid}: not a cell name")
        if not isinstance(c, dict) or c.get("unit") not in UNITS:
            p.append(f"cell {cid}: no unit")
            continue
        if not c.get("period"):
            p.append(f"cell {cid}: no period")
        if c.get("source") not in src:
            p.append(f"cell {cid}: no source")
        if c.get("basis") not in (None, *BASES):
            p.append(f"cell {cid}: unknown basis {c.get('basis')}")
        try:
            made = show(c.get("value"), c["unit"], bool(c.get("signed")), bool(c.get("loss")))
        except (TypeError, ValueError):
            made = None
        if c.get("short") is not None and c["short"] != short(str(c.get("display"))):
            p.append(f"cell {cid}: its short form is not its display's")
        made = _gap_shown(c, cells) or made
        if made is None or made != c.get("display"):
            p.append(f"cell {cid}: display {c.get('display')!r} is not what the formatter makes ({made!r})")
        if "derived" in c:
            p += _derived_faults(cid, c, cells)
    shown = [i for b in blocks for i in _cell_ids(b)]
    p += [f"cell {i} is named and does not exist" for i in dict.fromkeys(shown) if i not in cells]
    if shown and "scope" not in kinds and doc.get("type") != "figure":
        p.append("figures and no scope")
    p += _repeats(blocks, cells)
    for b in blocks:
        if "sources" in b:
            if set(b["sources"]) - src:
                p.append(f"{b['kind']}: a source that is not listed")
            if set(_block_sources(b, cells)) - set(b["sources"]):
                p.append(f"{b['kind']}: a figure without its own source among the block's")
    if any(not re.match(r"/stocks/[A-Z0-9&_-]+$", str(v)) for v in (doc.get("links") or {}).values()):
        p.append("a name's link that is no company page")
    names = _names_of(doc)
    for b in blocks:
        p += CHECKS[b["kind"]](b, cells, src)
        for where, text in _texts(b):
            if b["kind"] == "verdict":
                text = _without_said(doc, b, text)
            fig = typed_figure(names.sub(" ", text) if names else text) if not (b["kind"] == "definition" and where == "example") else None
            if fig:
                p.append(f"{b['kind']} {where}: the figure {fig} is typed, not a cell")
            if re.search(r"https?://|www\.|\u2026|\.\.\.", text):
                p.append(f"{b['kind']} {where}: a web address or cut-off text")
            if re.search(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", text):
                p.append(f"{b['kind']} {where}: a raw date")
            if b["kind"] in ("verdict", "twosides", "table", "keyfigures", "bridge"):
                if CAUSAL.search(text) and not (b["kind"] == "verdict" and _taught(doc, b, text)):
                    p.append(f"{b['kind']} {where}: a cause, which figures alone do not show")
                if where not in ("title",) and any((cells.get(r) or {}).get("signed") for r in refs(text)):
                    p.append(f"{b['kind']} {where}: a signed change inside a sentence (name its size)")
    return p


def _without_said(doc: Dict[str, Any], b: Dict[str, Any], text: str) -> str:
    """Line one of what a management said may hold the speaker's own words, a figure or a cause among them, between quotation marks after "said" or
    "told": they are the company's, not FinLit's. The block's `quoted` gives the passage and its source, and the same passage stands with its
    speaker in a quote block below. The line without those words is what the rules on figures and causes are held against."""
    q = b.get("quoted") or {}
    held = " ".join(str(q.get("text") or "").split())
    shown = any(i.get("source") == q.get("source") and " ".join(str(i.get("text") or "").split()) == held and i.get("speaker")
                for x in doc.get("blocks") or [] if x.get("kind") == "quote" for i in x.get("items") or [])
    if doc.get("type") != "management" or not held or not shown:
        return text
    return re.sub(r"(\b(?:said|told)\b[^\u201c\u201d.]{0,80})\u201c([^\u201c\u201d]+)\u201d", lambda m: m[1] if " ".join(m[2].split()).rstrip(".,") in held else m[0], text)


def _taught(doc: Dict[str, Any], b: Dict[str, Any], text: str) -> bool:
    """Line one of an idea or a how-to may say why something is so only in a FinLit page's own words. The block's `quoted` names the page (a Learn or
    Glossary source of this document) and gives its passage as it stands there: each sentence with a cause must be a whole sentence of it, word for
    word, and line one holds no figure. Whoever fills `quoted` reads it from the page, never from the line it wrote."""
    q = b.get("quoted") or {}
    page: Dict[str, Any] = next((s for x in doc.get("blocks") or [] if x.get("kind") == "sources" for s in x.get("items") or [] if s.get("id") == q.get("source")), {})
    if doc.get("type") not in ("concept", "howto") or not re.match(r"/(?:learn|glossary)\b", str(page.get("link") or "")) or re.search(r"\d", str(text)) or refs(text):
        return False
    parts = lambda t: [" ".join(s.split()) for s in re.split(r"(?<=[.!?])\s+", str(t or ""))]          # noqa: E731
    held = parts(q.get("text"))
    return all(s in held for s in parts(text) if CAUSAL.search(s))


# ------------------------------------------------------------------------------------------------ as plain text
def _table_text(b: Dict[str, Any], cells: Dict[str, Any]) -> List[str]:
    cols = b["columns"]

    def one(v: Dict[str, Any]) -> str:
        return said("{" + v["cell"] + "}", cells) if v.get("cell") else said(v.get("text") or v.get("blank"), cells)
    return ["| " + " | ".join(c["label"] for c in cols) + " |", "|" + "---|" * len(cols)] + \
           [line for r, before in zip(b["rows"], [{}, *b["rows"]]) for line in
            ([f"| **{r['group']}** |" + " |" * (len(cols) - 1)] if r.get("group") and r.get("group") != before.get("group") else [])
            + ["| " + " | ".join(one(r["cells"][c["key"]]).replace("|", "/") for c in cols) + " |"]]


def _block_text(b: Dict[str, Any], cells: Dict[str, Any]) -> List[str]:
    k, s = b["kind"], lambda t: said(t, cells)       # noqa: E731
    head = [s(b["title"])] if b.get("title") else []
    if k in ("verdict", "scope", "howtoread", "nothold", "plan"):
        return head + [s(b["text"])]
    if k == "keyfigures":
        return head + ["- " + x["name"] + ": " + s("{" + x["cell"] + "}") + (f" ({s('{' + x['change'] + '}')})" if x.get("change") else "")
                       + (f", {s(x['says'])}" if x.get("says") else "") for x in b["items"]]
    if k == "bridge":
        return head + [f"- {x['name']}: " + s("{" + x["cell"] + "}") for x in [*b["items"], b["total"]]]
    if k == "table":
        return head + _table_text(b, cells) + ([s(b["note"])] if b.get("note") else [])
    if k == "chart":       # the drawing has no plain form: its finding, then its first and last points
        x = b["x"]
        out = []
        for r in b["series"]:
            held = [(q, v) for q, v in zip(x, r["values"]) if v is not None]
            out.append(f"- {r['name']}: " + " to ".join(f"{show(v, b['unit'], loss=bool(r.get('loss')))} ({q})" for q, v in (held[0], held[-1])))
        return head + out + ([s(b["note"])] if b.get("note") else [])
    if k == "points":
        return head + ["- " + s(x["claim"]) + (" " + s(x["meaning"]) if x.get("meaning") else "") for x in b["items"]]
    if k == "twosides":
        out = []
        for side in (b["left"], b["right"]):
            out += [s(side["title"])] + ["- " + s(x) for x in side.get("points") or []] + (["- " + s(side["emptyWhy"])] if side.get("emptyWhy") else [])
        return head + out
    if k == "definition":
        return head + [s(b["text"]) + (f" {s(b['detail'])}" if b.get("detail") else "")] + ([f"How it is worked out: {s(b['formula'])}"] if b.get("formula") else []) \
            + ([f"Example (made-up figures): {s(b['example'])}"] if b.get("example") else [])
    if k == "timeline":
        return head + [f"- {day(x['date']) or x['date']}: {s(x['what'])}" + (f" {s(x['why'])}" if x.get("why") else "") for x in b["items"]]
    if k == "quote":
        return head + [f"- {'On the ' + x['about'] + ': ' if x.get('about') else ''}\u201c{x['text']}\u201d ({x['speaker']})" for x in b["items"]]
    if k == "watch":
        return head + ["- " + s(x["measure"]) + (f" {s(x['why'])}" if x.get("why") else "") + (f" Next: {day(x['date'])}." if x.get("date") else "")
                       for x in b["items"]]
    if k == "sources":
        return ["Sources: " + "; ".join(f"{i}. " + ", ".join(str(v) for v in (x["name"], day(x.get("date")), f"p.{x['page']}" if x.get("page") else "") if v)
                                         for i, x in enumerate(b["items"], 1)) + "."]
    return []              # followups are chips, never part of the answer's text


def to_text(doc: Dict[str, Any]) -> str:
    """The document as plain text that reads well by itself. Follow-up questions are left out: they are chips, not the answer."""
    parts = [_block_text(b, doc.get("cells") or {}) for b in doc.get("blocks") or []]
    return "\n\n".join("\n".join(x) for x in parts if x)


# ------------------------------------------------------------------------------------------------ the schema for the page
def schema() -> Dict[str, Any]:
    """The JSON schema (draft 2020-12) of a document. What a schema cannot say (a cell named but missing, a typed figure) is validate()'s."""
    text = {"type": "string", "minLength": 1}

    def obj(req: Sequence[str], **props: Any) -> Dict[str, Any]:
        return {"type": "object", "additionalProperties": False, "required": list(req), "properties": props}

    def arr(items: Any, lo: int, hi: int) -> Dict[str, Any]:
        return {"type": "array", "minItems": lo, "maxItems": hi, "items": items}

    def block(kind: str, req: Sequence[str], **props: Any) -> Dict[str, Any]:
        own = {} if kind in ("sources", "followups") else {"sources": {"type": "array", "minItems": 1, "items": text}}
        return obj(["kind", *req], kind={"const": kind}, **own, **props)
    ref = {"type": "string", "pattern": CELL_ID.pattern}
    side = obj(["title", "points"], title=text, points=arr(text, 0, 4), emptyWhy=text)
    value = {"oneOf": [obj(["cell"], cell=ref), obj(["text"], text=text), obj(["blank"], blank=text)]}
    column = obj(["key", "label", "type", "priority"], key=text, label=text, type={"enum": list(COLUMN_TYPES)}, unit=text, changeOf=text,
                 priority={"type": "integer", "minimum": 1})
    series = obj(["name", "values"], name=text, values={"type": "array", "items": {"type": ["number", "null"]}}, loss={"type": "boolean"})
    blocks = [
        block("verdict", ["text"], text=text, quoted=obj(["source", "text"], source=text, text=text)), block("scope", ["text"], text=text), block("nothold", ["text"], text=text), block("plan", ["plan", "text"], plan={"enum": list(PLAN_NAMES)}, text=text),
        block("howtoread", ["text"], text=text, title=text, source=text),
        block("keyfigures", ["items"], items=arr(obj(["name", "cell"], name=text, cell=ref, change=ref, says=text, good={"enum": list(GOOD)}), 2, 4)),
        block("bridge", ["title", "items", "total"], title=text, note=text, items=arr(obj(["name", "cell"], name=text, cell=ref), 2, 9), total=obj(["name", "cell"], name=text, cell=ref)),
        block("table", ["columns", "rows"], title=text, note=text, columns=arr(column, 2, 5),
              rows=arr(obj(["cells"], group=text, solo={"type": "boolean"}, when=text, best=text, detail={"type": "boolean"}, good={"enum": list(GOOD)}, cells={"type": "object", "additionalProperties": value}), 2, 10)),
        block("chart", ["title", "form", "unit", "x", "series", "source"], title=text, form={"enum": ["bar", "line"]}, unit={"enum": list(UNITS)},
              x={"type": "array", "minItems": 3, "items": text}, series=arr(series, 1, 3), source=text, note=text, at={"type": "array", "items": {"type": "number", "minimum": 0}}, stacked={"type": "boolean"}, marks={"type": "array", "items": {"type": "integer", "minimum": 0}}),
        block("points", ["title", "items"], title=text, items=arr(obj(["claim"], claim=text, meaning=text, about=text, row=text, source=text, detail={"type": "boolean"},
                                                                         plain={"type": "boolean"}), 2, POINTS_MOST)),   # `plain`: no bold part
        block("twosides", ["left", "right"], title=text, claims={"type": "boolean"}, left=side, right=side),
        block("definition", ["text"], term=text, text=text, detail=text, formula=text,          # `detail`: the rest of the text, one press away
               example=text, source=text),
        block("timeline", ["items"], title=text, items=arr(obj(["date", "what", "source"], date=text, what=text, why=text, source=text), 2, 6)),
        block("quote", ["items"], items=arr(obj(["text", "speaker", "source"], text=text, speaker=text, source=text, about=text), 1, 3)),
        block("watch", ["items"], title=text, items=arr(obj(["measure"], measure=text, why=text, date=text), 1, 3)),
        block("sources", ["items"], items=arr(obj(["id", "name", "link"], id=text, name=text, date=text, page={"type": "integer"}, link=text), 1, 30)),
        block("followups", ["items"], items=arr(obj(["text"], text=text), 2, 3)),
    ]
    one = obj(["value", "unit", "period", "basis", "source", "display"], value={"type": ["number", "string"]}, unit={"enum": list(UNITS)}, period=text,
              basis={"enum": [None, *BASES]}, source=text, display=text, short=text, derived=obj(["formula", "op", "inputs"], formula=text, op={"enum": sorted(OPS)}, inputs=arr(ref, 1, 8)), signed={"type": "boolean"}, loss={"type": "boolean"})
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "FinLit answer document",
            **obj(["v", "type", "subject", "cells", "blocks"], v={"const": VERSION}, type={"enum": list(TYPES)}, private={"type": "boolean"},
                  subject=obj(["kind"], kind={"enum": ["company", "companies", "sector", "concept", "market", "fund", "general"]}, id=text, name=text),
                  links={"type": "object", "additionalProperties": {"type": "string", "pattern": "^/stocks/"}},
                  cells={"type": "object", "propertyNames": {"pattern": CELL_ID.pattern}, "additionalProperties": one},
                  blocks={"type": "array", "minItems": 1, "items": {"oneOf": blocks}})}
