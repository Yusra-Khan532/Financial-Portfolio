"""The answer to a question FinLit's own industry reports answer about one company ("how did Sun Pharma's US business do", "L&T's order book"): the
sentence that answers it first, then what else the reports say of it, how large it is beside the company's sales when both are held, and what to
watch. Every sentence is the report's own, whole, with each figure a cell that keeps its period and its source; a part of a company no sentence
speaks of gives no document. Pure: tests/test_answer_report.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answerasset
from . import answerparts
from . import companywords as W

# (what is asked, how a question names it, how a report's sentence names it, the heading, what it means)
TOPICS: Tuple[Tuple[str, "re.Pattern[str]", "re.Pattern[str]", str, str], ...] = (
    ("orders", re.compile(r"\border ?(?:book|backlog|inflow|intake)s?\b", re.I), re.compile(r"\border(?:s\b| ?book| inflow)", re.I), "order book",
     "An order book is work already won and not yet done. It turns into sales over the coming years, as fast as the work is carried out and paid for."),
    ("us", re.compile(r"\b(?:US|U\.S\.|USA|America\w*|United States)\b"), re.compile(r"\b(?:US|United States|America\w*)\b"), "US business",
     "Sales abroad come in another currency and under another country's rules, so they can move for reasons the home business does not have."),
    ("exports", re.compile(r"\bexports?\b|\boverseas\b|\babroad\b", re.I), re.compile(r"\bexports?\b|\babroad\b|\boverseas\b|\boutside India\b", re.I), "business abroad",
     "Sales abroad come in another currency and under another country's rules, so they can move for reasons the home business does not have."),
    ("capacity", re.compile(r"\bcapacit(?:y|ies)\b|\bexpansion\b|\bnew plants?\b", re.I), re.compile(r"\bcapacit(?:y|ies)\b|\bnew plants?\b|\bexpan\w+\b", re.I), "capacity",
     "Capacity is the most a company can make. New capacity adds sales only when there are buyers for it."),
    ("share", re.compile(r"\bmarket share\b", re.I), re.compile(r"\bmarket share\b|\bshare of (?:the )?(?:market|sales|registrations)\b|\d% of [\w ]{0,30}(?:registrations|sales|market)\b", re.I), "market share",
     "Market share is a company's part of all that is sold in its market."),
    ("guidance", re.compile(r"\bguidance\b|\boutlook\b", re.I), re.compile(r"\bguid(?:ance|es|ed)\b|\boutlook\b", re.I), "guidance",
     "Guidance is what the company itself expects. It is not a promise, and FinLit does not add a forecast of its own."),
    ("npa", re.compile(r"\basset quality\b|\bbad loans?\b|\bnpas?\b|\bcredit costs?\b", re.I), re.compile(r"\bNPAs?\b|\bbad loans?\b|\bcredit costs?\b|\basset quality\b", re.I), "asset quality",
     "Bad loans are loans on which payments have stopped. The gross figure counts them all; the net one leaves out what has already been set aside for them."),
)
_BOOK = re.compile(r"order book[^.;,]{0,30}?\u20b9([\d,]{5,}) Cr\b")
_ABROAD = re.compile(r"(\d+(?:\.\d+)?)%(?: international| from abroad| of [^;.]{0,60}?(?:outside India|from abroad))")          # two reports may count orders from abroad differently: one count is told
_PRONOUN = re.compile(r"^(?:\w+ held at|They|Their|These|Those|Among them|This|That|Both|Each|Here|Such)\b")


def topic(question: str) -> Optional[Tuple[str, Any, Any, str, str]]:
    """The one part of a company the question asks about, or None: none named, or two."""
    hit = [t for t in TOPICS if t[1].search(question or "")]
    return hit[0] if len(hit) == 1 or (hit and {t[0] for t in hit} <= {"us", "exports"}) else None


def _numbers(text: str) -> List[float]:
    """The figures of a sentence as numbers, "\u20b91.48 lakh Cr" and "\u20b91,47,665 Cr" as the same one."""
    out = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)(\s?lakh Cr\b)?", D._PERIOD.sub("", W._QUARTER.sub("", text))):
        out.append(float(m[1].replace(",", "")) * (100000 if m[2] else 1))
    return out


def _same(a: str, b: str) -> bool:
    """Whether a sentence tells what another has told: half its figures, or most of its words."""
    x, y = _numbers(a), _numbers(b)
    if x and sum(any(abs(u - v) <= 0.01 * max(abs(v), 1e-9) for v in y) for u in x) * 2 >= len(x):
        return True
    p, q = (set(re.findall(r"\b[a-z]{4,}\b", t.lower())) for t in (a, b))
    return bool(p) and not x and len(p & q) * 2 >= len(p)


def _apart(a: str, b: str) -> bool:
    """Whether two sentences give the same share two different values."""
    x, y = _ABROAD.search(a), _ABROAD.search(b)
    return bool(x and y and x[1] != y[1])


def _named(text: str, name: str) -> str:
    """A snapshot's sentence that can stand by itself: "On 23 Oct 2026 it cut its guidance" is told with the company's name."""
    if name.split()[0] in text:
        return text
    if re.match(r"(?:India's|Asia's|The|An?) (?:\w+[- ])?(?:largest|biggest|only|first|second-largest|third-largest)\b", text):
        return f"{name} is {text[0].lower() + text[1:] if not text.startswith(('India', 'Asia')) else text}"
    if text.split()[0].lower() in W._VERBS:
        return f"{name} {text[0].lower() + text[1:]}"
    return re.sub(r"\b(?:it|the company)\b", name, text, count=1) if re.search(r"\b(?:it|the company)\b", text) else ""


def _part(text: str, rx: Any, name: str, when: str = "") -> str:
    """The part of a sentence that answers: "its US formulations fell 8.2% to $455 million" out of a longer one."""
    for c in re.split(r"; ", text.rstrip(".")):
        if rx.search(c) and len(rx.findall(text)) == len(rx.findall(c)) and c.startswith("its ") and _numbers(c):
            c = re.split(r", and (?=\u20b9|its |the )", c)[0]
            return f"{W._whose(name)}{c[3:]}" + (f" in {when}." if when and not W._QUARTER.search(c) else ".")
    return text


def _of(text: str, rx: Any, names: Sequence[str]) -> bool:
    """Whether, in a sentence about several companies, the part that speaks of the topic speaks of this one."""
    return any(rx.search(c) and (any(n in c for n in names) or re.match(r"\s*(?:and )?its\b", c)) for c in re.split(r"[;,] | and (?=[A-Z])", text))


def _held(words: Dict[str, Any], rx: Any, names: Sequence[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(the sentences that answer, what the reports say to watch): the company's own first, then those that name it with others; the newest
    quarter first; one sentence for one fact."""
    own = [s for s in words.get("said") or [] if rx.search(s["text"])]
    beside = [s for s in words.get("beside") or [] if rx.search(s["text"]) and (s["section"] == "watch" and s["text"].startswith(tuple(f"For {n}" for n in names)) or _of(s["text"], rx, names))]
    own, beside = ([s for s in part if not _PRONOUN.match(s["text"])] for part in (own, beside))
    watch = [s for s in own + beside if s["section"] == "watch"]

    def rank(i: int, s: Dict[str, Any]) -> Tuple[Any, ...]:
        at = rx.search(s["text"])
        return s not in own, not s["quarters"], not _numbers(s["text"]), s["section"] != "cos", at.start() if at else 0, i
    order = [s for _, s in sorted(enumerate([s for s in own + beside if s not in watch]), key=lambda t: rank(*t))]
    out: List[Dict[str, Any]] = []
    for s in order:
        if any(_same(s["text"], o["text"]) or _apart(s["text"], o["text"]) for o in out) or D.words_in(s["text"], {}) > 45:
            continue
        out.append(s)
    return out, watch


QUARTERS = 5


def _bad_loans(who: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """A lender whose bad-loan figures FinLit does not hold: said first, then what is held for the same quarters, what the missing figures are and
    who prints them. None for any other company, and as soon as one of the figures is held."""
    if who.get("lender") not in ("bank", "nbfc") or not isinstance(who.get("fin"), dict):
        return None
    q = F.quarter_of(who["fin"], None, who["symbol"])
    if q is None:
        return None
    doc, sym, name = F._Doc(who["symbol"]), who["symbol"], who["name"]
    x = F._Lines(doc, q, who["lender"], doc.source(f"{F.RESULTS_SRC}, {name}", link=f"/stocks/{sym}#financials"))
    if x.main != "then" or any(r["key"] in F.BAD_LOANS for r in F._measure_rows(x, who.get("registry"), question, 9)) or F._at(q["rows"], "net_profit", q["i"]) is None:
        return None
    idx = [i for i in F._series(q, "net_profit")[0][-QUARTERS:] if i is not None]
    lines = [(k, label) for k, label in (("rev", x.names["rev"]), ("pbt", x.names["pbt"]), ("np", x.names["np"])) if x.v(k) is not None]
    rows = []
    for n, i in enumerate(idx):
        x.at[f"n{n}"] = i
        rows.append({"cells": {"when": {"text": str(q["periods"][i])}, **{k: {"cell": x.c(k, f"n{n}")[1:-1]} if x.v(k, f"n{n}") is not None else {"blank": "not held"} for k, _ in lines}}})
    if len(rows) < 3:
        return None
    many = F.NUMBERS[len(rows)]
    first = f"n{len(rows) - 1}"
    year = next((f"n{n}" for n, i in enumerate(idx) if i == x.at["then"]), "")
    lead = f"FinLit hasn't read {F.whose(name)} bad-loan figures for the last {many} quarters yet, so it can't show how its asset quality moved. It holds the profit left after money set aside for bad loans: {x.c('np', first)} in {x.period('now')}" + (
        f", against {x.c('np', year)} a year earlier." if year else ".")
    used = {i for r in rows for v in r["cells"].values() if "cell" in v for i in [v["cell"]]}
    doc.cells = {k: v for k, v in doc.cells.items() if k in used}
    ids = {c["source"] for c in doc.cells.values()}
    return {"v": D.VERSION, "type": "report", "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": doc.cells, "blocks": [
        {"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"{name}, {q['periods'][idx[0]]} to {q['periods'][idx[-1]]}; {q['basis']}."},
        {"kind": "table", "title": f"What FinLit holds for those {many} quarters", "columns": [{"key": "when", "label": "Quarter", "type": "text", "priority": 1}] + [
            {"key": k, "label": label, "type": "money", "priority": 1 if k != "pbt" else 2} for k, label in lines], "rows": rows},
        {"kind": "points", "title": "The figures that would answer it", "items": [
            {"claim": "Gross bad loans: gross NPA at a bank, gross stage three at a finance company.", "meaning": "The share of all loans on which payments have stopped. Rising quarter after quarter is the first warning."},
            {"claim": "Net bad loans: what is left after the money set aside.", "meaning": "It shows how much of the trouble is not yet covered."},
            {"claim": "Credit cost: the money set aside in the quarter, against all loans.", "meaning": "It comes straight out of profit."},
            {"claim": "The lender prints them itself.", "meaning": "Look in its results filing and its investor presentation each quarter."}]},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "Gross and net bad loans in the next results filing.", **({"date": who["next"]} if D.day(who.get("next")) else {})}]},
        {"kind": "sources", "items": [s for s in doc.sources if s["id"] in ids]},
        {"kind": "followups", "items": [{"text": "What is gross NPA?"}, {"text": f"What went well and what did not in {F.whose(name)} latest results?"}]}]}


@D.finished
def company(who: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """The document, or None when the question names no such part or the reports the member may read say nothing of it."""
    t = topic(question)
    words = who.get("words") or {}
    if t is None:
        return None
    key, _, rx, heading, means = t
    whole = answerparts.orders(who) if key == "orders" else answerparts.us(who, question) if key == "us" else None
    whole = answerasset.loans(who) if key == "npa" else whole          # the ratios filed for each quarter come before a report's sentence on one of them
    if whole is not None:
        return whole
    if key == "orders":                                   # with no order book held in rupees, sentences around it do not answer
        return None
    name, short = who["name"], who.get("short") or who["name"]
    names = sorted({name, short, " ".join(name.split()[:2]), str((words.get("does") or {}).get("name") or name)}, key=len, reverse=True)
    called = str((words.get("does") or {}).get("name") or name)
    said, watch = _held(words, rx, names)
    about = str((words.get("does") or {}).get("text") or "")
    said = [{**s, "text": t} for n, s in enumerate(said) for t in [_named(_part(s["text"], rx, called, (s["quarters"] or [""])[0]) if not n else s["text"], called)] if t and (not n or not _same(t, about))]
    if len(said) < 1 or not _numbers(said[0]["text"]):
        return _bad_loans(who, question) if key == "npa" else None                                        # a sentence with no figure says the part exists, not how it did
    doc = F._Doc(who["symbol"])
    lines = [(s, line) for n, s in enumerate(said) for line in [W.carried(doc, s, f"r{n}.")] if line]
    if not lines or lines[0][0] is not said[0]:
        return None
    first, verdict = lines[0]
    points: List[Dict[str, Any]] = [{"claim": line, "about": "report"} for _, line in lines[1:4]]
    # the order book beside a year's sales: how many years of work it is, when both are held in rupees
    book = next((m for s in words.get("said", []) + words.get("beside", []) for m in [_BOOK.search(s["text"])] if m), None)
    if key == "orders" and book and isinstance(who.get("fin"), dict):
        from .answercompare import _Side
        side = _Side(doc, "q", who, None)
        if side.q is not None:
            side.open()
            year = side.year("rev")
            at = next(s for s in words["said"] + words["beside"] if _BOOK.search(s["text"]))
            if year:
                doc.put("book", D.cell(float(book.group(1).replace(",", "")), "inr_cr", (at["quarters"] or [f"report of {D.day(at['date'])}"])[0], W.sourced(doc, at)))
                side.close()
                doc.put("years", D.derive("times", "the order book divided by the last 12 months' sales", ["book", year], doc.cells, "x", doc.cells[year]["period"]))
                points.insert(0, {"claim": "The order book is {years} the company's sales of the last 12 months.", "meaning": f"It stood at {{book}}, against sales of {{{year}}}. That is work in hand, not a forecast: orders can be delayed or cancelled.", "about": "size"})
    points.append({"claim": means.split(". ")[0].rstrip(".") + ".", **({"meaning": means.split(". ", 1)[1]} if ". " in means else {}), "about": "meaning"})
    does = words.get("does")
    if len(points) < 5 and does and does["text"] not in verdict:
        W.sourced(doc, does)
        points.append({"claim": does["text"], "about": "business"})
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": f"{name}: its {heading}, from FinLit's own reports" + (f"; {first['quarters'][0]}" if first["quarters"] else f" of {D.day(first['date'])}") + "."}]
    if len(points) >= 2:
        blocks.append({"kind": "points", "title": f"What to know about its {heading}", "items": points[:5]})
    risk = [(s, line) for n, s in enumerate(W.risks(words, 3)) if s["text"] not in {x["text"] for x in said} for line in [W.carried(doc, s, f"k{n}.")] if line][:2]
    ahead = [line for n, s in enumerate(watch[:2]) for line in [W.carried(doc, s, f"w{n}.")] if line]
    items = [{"measure": line} for line in ahead] or [{"measure": f"What the next results say of its {heading}.", **({"date": who["next"]} if D.day(who.get("next")) else {})}]
    if risk:
        blocks.append({"kind": "points", "title": "What could change it", "items": [{"claim": line, "about": "risk"} for _, line in risk]}) if len(risk) >= 2 else points.append({"claim": risk[0][1], "about": "risk"}) if len(points) < 5 else None
    blocks.append({"kind": "watch", "title": "What to watch next", "items": items})
    used = {i for b in blocks for i in D._cell_ids(b)} | set(D.refs(verdict))
    todo = list(used)
    while todo:
        new = [i for i in ((doc.cells.get(todo.pop()) or {}).get("derived") or {}).get("inputs", []) if i not in used]
        used.update(new)
        todo += new
    cells = {k: v for k, v in doc.cells.items() if k in used}
    told = {c["source"] for c in cells.values()} | ({W.sourced(doc, does)} if does and any(p["claim"] == does["text"] for p in points[:5]) else set())
    ask = [f"What went well and what did not in {F.whose(short)} latest results?", f"What are {F.whose(short)} strengths and risks?", f"How has {short} changed over the last five years?"]
    return {"v": D.VERSION, "type": "report", "subject": {"kind": "company", "id": who["symbol"], "name": name}, "private": False, "cells": cells,
            "blocks": [*blocks, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in told]}, {"kind": "followups", "items": [{"text": x} for x in ask]}]}


def open_part(who: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """What stands open to every plan where the reports' own part on the subject is not (OWN-20 on Free): that it is part of another plan, the
    company's sales and profit for its newest quarter, and why such a part matters. The line on the plan is added by answergate."""
    from .answercompare import _Side
    from .answergate import PLANS
    t = topic(question)
    if t is None:
        return None
    _, _, _, heading, means = t
    name, short = who["name"], who.get("short") or who["name"]
    doc = F._Doc(who["symbol"])
    side = _Side(doc, "q", who, None)
    if side.q is None:
        return None
    side.open()
    x = side.x
    top = "rev" if x.kind == "company" else "nii"
    if x.v(top) is None or x.v("np") is None:
        return None
    rows = [{"good": "none", "cells": {"name": {"text": label}, "now": side.cell(key), "chg": side.chg(key)}} for key, label in ((top, "All sales" if top == "rev" else "Income from lending"), ("np", "Net profit"))]
    move = f"{F._moved(side.pct(top) or 0)} {side.by(top)}" if side.pct(top) is not None else ""
    side.close()
    verdict = f"Figures on {F.whose(short)} {heading} are part of {PLANS}. " + \
        f"{'All its sales' if top == 'rev' else 'All its income from lending'} came to {{{rows[0]['cells']['now']['cell']}}} in the {x.period('now')} quarter" + (f"; that {move} on a year earlier." if move else ".")
    end = D.day(side.q["ends"][side.q["i"]])
    blocks = [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": f"{name}: the whole company, quarter ended {end}; {x.basis or side.q['basis']}."},
              {"kind": "table", "title": "The whole company", "columns": [{"key": "name", "label": "Line", "type": "text", "priority": 1}, {"key": "now", "label": x.period("now"), "type": "money", "priority": 1},
                                                                       {"key": "chg", "label": "Change on the year", "type": "percent", "priority": 1}], "rows": rows},
              {"kind": "howtoread", "title": f"Why its {heading} matters", "text": means}]
    used = {i for b in blocks for i in D._cell_ids(b)} | set(D.refs(verdict))
    todo = list(used)
    while todo:
        new = [i for i in ((doc.cells.get(todo.pop()) or {}).get("derived") or {}).get("inputs", []) if i not in used]
        used.update(new)
        todo += new
    cells = {k: v for k, v in doc.cells.items() if k in used}
    ask = [f"How were {F.whose(short)} latest results?", f"How has {short} changed over the last five years?", f"What are {F.whose(short)} strengths and risks?"]
    return {"v": D.VERSION, "type": "report", "subject": {"kind": "company", "id": who["symbol"], "name": name}, "private": False, "cells": cells,
            "blocks": [*blocks, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in {c["source"] for c in cells.values() if c.get("source")}]}, {"kind": "followups", "items": [{"text": a} for a in ask]}]}
