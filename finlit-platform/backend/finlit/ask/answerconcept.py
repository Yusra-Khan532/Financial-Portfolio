"""Fills the answer document for a question about an idea: what a term means and how to read it, how two terms differ, and a company's results on
both bases ("standalone and consolidated, with Tata Steel as the example").

The words are FinLit's own Glossary entries (the page's data file) and, for the measures members ask about most, this file's table of how each kind
of company is read (READING). A sentence of an entry that holds a figure is used only inside the worked example, which is told as made up; one that
calls a price cheap or expensive is left out. Pure: tested (tests/test_answer_concept.py)."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

_JUDGES = re.compile(r"\b(?:cheap|expensive|undervalued|overvalued|good|bad|buy|sell)\b", re.I)
_EXAMPLE = re.compile(r"^(?:for example|for instance|e\.g\.)", re.I)
_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹])")

# id of the Glossary entry: (the opening line, [(kind of company, what the measure tells there, what to read with it)], [(a high one, ...), (a low one, ...)])
READING: Dict[str, Tuple[str, List[Tuple[str, str, str]], List[Tuple[str, str, str]]]] = {
    "price-to-earnings-ratio-p-e": (
        "The P/E ratio tells you how many rupees people pay for each rupee a company earns in a year. It says more about an IT company than about a bank, which needs a second measure beside it.",
        [("IT company", "A lot: it owes little, and most of its profit arrives as cash.", "Growth in sales, and the operating margin."),
         ("Bank or finance company", "Less: one bad year of loans can cut the profit sharply and make the P/E jump.", "Price-to-book (P/B), bad loans and return on assets."),
         ("Cement, metal or chemical company", "Little in one year alone: profit swings with prices, so a P/E can look low just when profit is at its highest.", "Profit over several years, and debt.")],
        [("A high P/E can mean", "People expect profit to grow quickly.", "Or that profit has just fallen, for now."),
         ("A low P/E can mean", "People expect slow growth or trouble.", "Or that last year's profit held a one-off gain.")]),
    "price-to-book-ratio-p-b": (
        "Price-to-book tells you how many rupees people pay for each rupee of the company's own net assets. It says most about banks and least about companies whose worth is in people and brands.",
        [("Bank or finance company", "A lot: its assets are loans, counted close to what they are worth.", "Return on equity, and bad loans."),
         ("Factory or plant owner", "Something: plant is counted at its old cost, less wear.", "Return on capital, and debt."),
         ("IT or consumer company", "Little: skills and brands built inside the company are not in its books.", "P/E, and growth in sales.")],
        [("A high P/B can mean", "The company earns a lot on its net assets.", "Or that its books leave out much of its worth."),
         ("A low P/B can mean", "People doubt the assets or what they will earn.", "Or that the business earns little on them.")]),
    "return-on-equity-roe": (
        "Return on equity tells you how much profit a company makes in a year on its owners' money. Borrowing can push it up, so it is read together with debt.",
        [("Bank or finance company", "A lot, though borrowing is part of the business and lifts it.", "Return on assets, and capital held against losses."),
         ("IT or consumer company", "A lot: it owes little, so the figure is its own work.", "Cash kept idle, which pulls it down."),
         ("Company with much debt", "Less: the same profit on less of the owners' money looks higher.", "Return on capital (ROCE), and interest cover.")],
        [("A high ROE can mean", "The business earns a lot on what it keeps.", "Or that it owes a lot, or its equity has shrunk."),
         ("A low ROE can mean", "The business earns little on what it keeps.", "Or that new money is not yet at work.")]),
    "return-on-capital-employed-roce": (
        "ROCE tells you how much operating profit a company makes on all the money put into the business, the owners' and the lenders'. It is not used for banks, whose borrowing is their raw material.",
        [("Factory or plant owner", "A lot: it shows what the plant earns, whoever paid for it.", "Plant being built, which earns nothing yet."),
         ("IT or consumer company", "It is often very high, as little plant is needed.", "Growth: a high return on little money adds little profit."),
         ("Bank or finance company", "Nothing useful: its borrowing is what it lends.", "Return on assets, and return on equity.")],
        [("A high ROCE can mean", "Each rupee in the business earns a lot.", "Or that the plant is old and counted at little."),
         ("A low ROCE can mean", "Each rupee in the business earns little.", "Or that new plant has not started to earn.")]),
    "debt-to-equity-ratio-d-e": (
        "Debt-to-equity tells you how much a company has borrowed for each rupee of its owners' money. The same figure means different things for a lender and for a factory.",
        [("Factory or plant owner", "A lot: interest has to be paid in weak years too.", "Interest cover, and cash from the business."),
         ("IT or consumer company", "Often close to nothing is owed.", "Rent owed on shops and offices, which can be counted as debt."),
         ("Bank or finance company", "Not the same thing: borrowing to lend is the business.", "Capital held against losses, and bad loans.")],
        [("A high figure can mean", "The company leans on lenders.", "Or that losses have eaten into its equity."),
         ("A low figure can mean", "The company pays its own way.", "Or that it has little to build.")]),
    "operating-margin-opm": (
        "The operating margin tells you how much of each rupee of sales is left after the costs of running the business. It is compared with the company's own past and with others in the same trade.",
        [("IT company", "A lot: most of its cost is pay, so it shows how well people are used.", "Growth in sales, and pay rises."),
         ("Retailer or trader", "It is thin by nature, so a small move matters.", "How fast goods are sold, and sales growth."),
         ("Cement, metal or chemical company", "It swings with selling prices and fuel.", "Several years together, never one quarter.")],
        [("A rising margin can mean", "Prices rose faster than costs.", "Or that a costly part of the business was sold."),
         ("A falling margin can mean", "Costs rose faster than prices.", "Or that new shops or plants have yet to fill.")]),
}
# two terms members ask to tell apart: (the opening line, [(what is set side by side, the first, the second)])
APART: Dict[Tuple[str, str], Tuple[str, List[Tuple[str, str, str]]]] = {
    ("return-on-equity-roe", "return-on-capital-employed-roce"): (
        "ROE asks how much profit the owners' own money makes; ROCE asks how much all the money in the business makes, borrowed money too.",
        [("Worked out as", "Net profit \u00f7 the owners' money (average of the year)", "Profit before interest and tax \u00f7 the owners' money and debt together"),
         ("What it counts", "Profit after interest and tax: what is left for the owners.", "Profit before interest and tax: what the business makes for everyone who put money in."),
         ("What it leaves out", "How much of the business runs on borrowed money.", "What the borrowing costs, and tax."),
         ("When they part", "Higher than ROCE when borrowed money earns more than its interest.", "Higher than ROE when tax and interest take much of the profit."),
         ("For a bank", "The one to read: borrowing money is its business.", "Not used."),
         ("For a factory", "Read it with debt beside it.", "The one to read first: it can't be lifted by borrowing.")])}
# large, widely known companies of three kinds, shown with the P/E of the day: a real case of a higher and a lower one, and no choice of a better one
REAL = (("TITAN", "Titan Company", "Consumer company"), ("INFY", "Infosys", "IT company"), ("HDFCBANK", "HDFC Bank", "Bank"))


_KINDS = ((re.compile(r"\bbanks?\b|\bnbfcs?\b|\blenders?\b|\bfinance compan", re.I), ("Bank or finance company",)),
          (re.compile(r"\b(?:IT|software|tech(?:nology)?) (?:compan|firm|stock|service)|\bIT\b", 0), ("IT company", "IT or consumer company")),
          (re.compile(r"\b(?:cement|metals?|steel|chemicals?)\b", re.I), ("Cement, metal or chemical company", "Factory or plant owner")),
          (re.compile(r"\b(?:retail\w*|fmcg|consumer)\b", re.I), ("Retailer or trader", "IT or consumer company")))


def _sentences(text: Any) -> List[str]:
    return [s for s in _SPLIT.split(" ".join(str(text or "").replace("**", "").split())) if s]


def _plain(text: Any) -> str:
    """An entry's sentences that hold no figure, no example and no judgement of a price."""
    return re.sub(r"\s*(?:\.\.\.|\u2026)(?=\))", " and so on", " ".join(s for s in _sentences(text) if not D.typed_figure(s) and not _EXAMPLE.match(s) and not _JUDGES.search(s)))


def _worked(t: Dict[str, Any]) -> str:
    """The entry's worked example up to its first result; else the "For example" sentence of how to read it."""
    ex = t.get("example")
    if isinstance(ex, list) and ex:
        steps: List[str] = []
        for x in ex:
            steps.append(" ".join(str(x).replace("**", "").split()))
            if "**" in str(x):
                break
        return " ".join(steps)
    return next((s[0].upper() + s[1:] for x in _sentences(t.get("how")) if _EXAMPLE.match(x) for s in [re.sub(r"^for (?:example|instance),?\s*", "", x, flags=re.I)] if s), "")


def _short_name(t: Dict[str, Any]) -> str:
    """"Price-to-earnings ratio (P/E)" is known as P/E."""
    m = re.search(r"\(([A-Z][A-Za-z/&-]{1,9})\)$", str(t.get("term") or ""))
    return m.group(1) if m else str(t.get("term") or "")


def _definition(t: Dict[str, Any], src: str, text: str, room: int = 120) -> Optional[Dict[str, Any]]:
    formula, ex = " ".join(str(t.get("formula") or "").split()), _worked(t)
    if D.typed_figure(formula):                    # "x 100" is part of the way it is worked out, told in words
        formula = re.sub(r"\s*[×x]\s*100\b", ", as a percentage", formula)
    if D.typed_figure(formula):
        formula = ""
    if D.words_in(f"{text} {formula} {ex}", {}) > room:
        ex = ""
    return {"kind": "definition", "term": t["term"], "text": text, "source": src, **({"formula": formula} if formula else {}), **({"example": ex} if ex else {})} if text else None


def _table(title: str, columns: Sequence[Tuple[str, str]], rows: Sequence[Sequence[str]]) -> Dict[str, Any]:
    return {"kind": "table", "title": title, "columns": [{"key": k, "label": n, "type": "text", "priority": i + 1} for i, (k, n) in enumerate(columns)],
            "rows": [{"good": "none", "cells": {k: {"text": v} if v else {"blank": "not shown"} for (k, _), v in zip(columns, r, strict=True)}} for r in rows]}


def _source(doc: F._Doc, t: Dict[str, Any]) -> str:
    return doc.source(f"FinLit Glossary: {t['term']}", link=f"/glossary#{t['id']}")


def _close(doc: F._Doc, kind_id: str, name: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
    kept = [b for b in blocks if b]
    return {"v": D.VERSION, "type": "concept", "subject": {"kind": "concept", "id": kind_id, "name": name}, "private": False, "cells": doc.cells,
            "blocks": [*kept, {"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": f} for f in follow]}]}


PAIR = "return-on-equity-roe-return-on-capital-employed-roce"[:80]


def wants_real(doc: Optional[Dict[str, Any]]) -> bool:
    """Whether the idea is one shown on the known companies' own figures."""
    return bool(doc) and doc["subject"]["id"] in ("price-to-earnings-ratio-p-e", PAIR)          # type: ignore[index]


def _borrowing(doc: F._Doc) -> Dict[str, Any]:
    """The same made-up business with and without borrowing: ROE moves and ROCE does not."""
    src, rows = doc.source("FinLit's worked example, on made-up figures", link="/glossary#return-on-equity-roe"), []
    put, before, rate, tax = 100.0, 20.0, 0.08, 0.25
    for key, debt in (("no", 0.0), ("half", 50.0)):
        interest, own = debt * rate, put - debt
        profit = (before - interest) * (1 - tax)
        for name, v, unit in (("own", own, "inr_cr"), ("debt", debt, "inr_cr"), ("ebit", before, "inr_cr"), ("int", interest, "inr_cr"), ("np", profit, "inr_cr"), ("roe", 100 * profit / own, "pctn"), ("roce", 100 * before / put, "pctn")):
            doc.put(f"ex.{key}.{name}", D.cell(round(v, 4), unit, "a made-up example", src))
    doc.put("ex.rate", D.cell(100 * rate, "pctn", "a made-up example", src))
    doc.put("ex.tax", D.cell(100 * tax, "pctn", "a made-up example", src))
    for name, label in (("own", "The owners' money"), ("debt", "Borrowed money"), ("ebit", "Profit before interest and tax"), ("int", "Interest paid"), ("np", "Net profit, after interest and tax"), ("roe", "ROE: net profit for the owners' money"),
                        ("roce", "ROCE: profit before interest and tax for all the money")):
        rows.append({"good": "none", "cells": {"name": {"text": label}, "a": {"cell": f"ex.no.{name}"}, "b": {"cell": f"ex.half.{name}"}}, **({"detail": True} if name in ("ebit", "int") else {})})          # five rows at first sight
    return {"kind": "table", "title": "The same made-up business, with and without borrowing", "columns": [{"key": "name", "label": "Figure", "type": "text", "priority": 1}, {"key": "a", "label": "Nothing borrowed", "type": "number", "priority": 1},
                                                                                                          {"key": "b", "label": "Half borrowed", "type": "number", "priority": 1}], "rows": rows}


def _both(doc: F._Doc, held: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """ROE and ROCE of the known companies that are no bank, for one span; None with fewer than two."""
    rows, spans = [], set()
    for sym, name, kind in REAL:
        latest = (held.get(sym) or {}).get("latest") if isinstance(held.get(sym), dict) else None
        got = {k: (latest or {}).get(k) or {} for k in ("roe", "roce")}
        if kind == "Bank" or not all(isinstance(g.get("value"), (int, float)) and g.get("period") for g in got.values()):
            continue
        src = doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")
        for k, g in got.items():
            spans.add(str(g["period"]))
            doc.put(f"real.{sym.lower()}.{k}", D.cell(round(float(g["value"]), 1), "pct", "last 12 months" if g["period"] == "TTM" else str(g["period"]), src))
        rows.append({"good": "none", "cells": {"name": {"text": name}, **{k: {"cell": f"real.{sym.lower()}.{k}"} for k in got}}})
    if len(rows) < 2 or len(spans) != 1:
        for cid in [c for c in doc.cells if c.startswith("real.")]:
            doc.cells.pop(cid)
        doc.sources[:] = [s for s in doc.sources if "company report" not in s["name"]]
        return None
    return {"kind": "table", "title": "Real companies" + (", last 12 months" if spans == {"TTM"} else f", {next(iter(spans))}"), "columns": [
        {"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "roe", "label": "ROE", "type": "number", "priority": 1}, {"key": "roce", "label": "ROCE", "type": "number", "priority": 1}], "rows": rows}


def _real(doc: F._Doc, held: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The P/E today of companies everyone knows as bars, the highest first; None with fewer than two held for the same span."""
    got = []
    for sym, name, kind in REAL:
        r = (((held.get(sym) or {}).get("latest") or {}).get("pe") or {}) if isinstance(held.get(sym), dict) else {}
        if isinstance(r.get("value"), (int, float)) and r["value"] > 0 and r.get("period"):
            got.append((round(float(r["value"]), 1), sym, name, kind, str(r["period"])))
    if len(got) < 2 or len({g[4] for g in got}) != 1:
        return None
    got.sort(reverse=True)
    for v, sym, name, kind, span in got:
        cid = f"real.{sym.lower()}"
        doc.cells[cid] = D.cell(v, "x", "last 12 months" if span == "TTM" else span, doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios"))
    (_, top, first, _, _), (_, low, last, _, _) = got[0], got[-1]
    return {"kind": "chart", "form": "bar", "unit": "x", "title": f"P/E at the latest price: from {{real.{low.lower()}}} at {last} to {{real.{top.lower()}}} at {first}",
            "x": [f"{name} ({(kind if kind[:2].isupper() else kind.lower()).removesuffix(' company')})" for _, _, name, kind, _ in got], "series": [{"name": "P/E", "values": [v for v, *_ in got]}], "source": doc.cells[f"real.{top.lower()}"]["source"],
            "sources": [doc.cells[f"real.{sym.lower()}"]["source"] for _, sym, *_ in got]}


_PRICE_JUDGED = re.compile(r"\b(?:cheap|expensive|undervalued|overvalued)\b", re.I)
_ILLUSTRATED = re.compile(r"\s?\((?:for example|for instance|e\.g\.|such as|say)\b[^()]{0,160}\)|,\s(?:such as|for example|for instance|e\.g\.|like)\s[^.;()]{1,160}(?=[.;]|$)",
                          re.I)
_FIGURE_BRACKET = re.compile(r"\s?\([^()]{0,160}\)")


def _first_meaning(text: Any) -> str:
    """The first sentence of a Glossary meaning, which says what the term is (the coordinator, 28 Dec 2026, #2900 j: "Face value: it has nothing to do
    with the market price" had lost "The nominal value of a share ..."). An example it gives ("such as ₹1, ₹2 or ₹10", "(for example 5%, 10% or
    20%)") or a bracket with a figure is taken out, never the sentence; "buy" or "sell" in a meaning describes, it judges no price. "" when a figure or
    a judgement of a price is left. Pure: tested."""
    parts = _sentences(text)
    if not parts:
        return ""
    first = _ILLUSTRATED.sub(lambda m: "" if D.typed_figure(m.group(0)) else m.group(0), parts[0])
    first = _FIGURE_BRACKET.sub(lambda m: "" if D.typed_figure(m.group(0)) else m.group(0), first)
    first = " ".join(first.split()).replace(" ,", ",").replace(" .", ".")
    if D.typed_figure(first) or _EXAMPLE.match(first) or _PRICE_JUDGED.search(first):
        return ""
    return first if first.endswith((".", "!", "?")) else first.rstrip(",;: ") + "."


def _after_colon(text: str) -> str:
    """A meaning after "Term: ", its first letter small ("Nifty 50 and Sensex: the two ...") unless it starts an abbreviation; with the
    explained answers on, a name keeps its capital too (#2900 B6: "India's two headline indices"): a possessive, or a word the text
    capitalises again later. Pure."""
    t = str(text or "")
    if not t or t[:2].isupper():
        return t
    from .ladder import branch_rules
    word = re.match(r"[A-Za-z]{1,30}(?:'s|\u2019s)?", t)
    w = word.group(0) if word else ""
    if branch_rules() and w:
        base, toks = w.split("'")[0].split("\u2019")[0], t[len(w):].split()
        later = any(toks[i].strip(".,;:()") in (base, base + "'s") for i in range(1, len(toks)) if not toks[i - 1].endswith((".", "!", "?")))
        if w.endswith(("'s", "\u2019s")) or later:      # string work only: no pattern from the text
            return t
    return t[0].lower() + t[1:]


_CALC_ASKED = re.compile(r"^how (?:is|are|do (?:you|i|we)|does one|can i|to) (?:the )?[a-z0-9/&().' -]{1,60}? (?:calculated|computed|worked out|"
                         r"measured|derived|calculate|compute|work out|measure)\b", re.I)


def calc_asked(question: str) -> bool:
    """#2900 (the coordinator, 29 Dec 2026, B4): "How is P/E calculated?" asks the way a measure is worked out. Explained answers on only.
    Pure: tested."""
    from .ladder import branch_rules
    return bool(branch_rules() and _CALC_ASKED.match(" ".join(str(question or "").split())))


def term(t: Dict[str, Any], question: str = "", real: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """What a term means: the answer in one line, the way it is worked out with an example, how to read it, and for the best-known measures how each
    kind of company is read. None when the entry has no line without a figure."""
    doc = F._Doc()
    src, short = _source(doc, t), _short_name(t)
    held = READING.get(str(t.get("id")))
    meaning, why, how = _plain(t.get("meaning")), _plain(t.get("why")), _plain(t.get("how"))
    first = _first_meaning(t.get("meaning"))
    if not first:                                          # the sentence that says what it is cannot be shown: no document of ours; the
        return None                                        # meaning is answered whole elsewhere (answergeneral), never without it (#2900 j)
    if not meaning.startswith(first):                      # the sentence that says what it is always leads its meaning (#2900 j)
        rest = [x for x in _sentences(meaning) if x != _sentences(t.get("meaning"))[0]]
        meaning = " ".join([first] + rest)
    if not meaning:
        return None
    table = None
    if held:
        lead, kinds, ends = held
        asked = {n for rx, names in _KINDS if rx.search(question) for n in names}
        rows = [r for r in kinds if r[0] in asked]
        table = _table("How to read it", (("kind", "Company"), ("tells", f"What {short} tells you"), ("with", "What to read with it")), rows if len(rows) >= 2 else kinds)
        both = _table(f"What a high or a low {short} can mean" if short != "OPM" else "What a rising or a falling margin can mean", (("kind", "It can mean"), ("one", "One reading"), ("two", "Another reading")), ends)
    else:
        lead, both = f"{t['term']}: {_after_colon(meaning)}", None
    if D.words_in(lead, {}) > F.VERDICT_WORDS:
        lead = _sentences(lead)[0]
    if D.words_in(lead, {}) > F.VERDICT_WORDS:
        return None
    quoted = None
    if D.CAUSAL.search(lead):                              # a cause stands in line one only as the page's own sentence
        lead, quoted = _sentences(meaning)[0], {"source": src, "text": " ".join(str(t.get("meaning")).split())}
    # the entry's own meaning where the opening line is ours; else why it matters, as the meaning is already said
    given = _definition(t, src, meaning if held else why or how)
    read = " ".join(x for x in ((why, how) if held else (how,)) if x and x != (given or {}).get("text"))
    if given and given.get("formula") and not quoted and calc_asked(question):   # #2900 B4, switch on only: "How is P/E calculated?" opens
        formula = f"{t['term']}: {given['formula']}."                             # on the way it is worked out; the line that led follows
        if D.words_in(formula, {}) <= F.VERDICT_WORDS:
            read = " ".join(x for x in (lead, read) if x)
            lead, given = formula, {k: v for k, v in given.items() if k != "formula"}
    case = _real(doc, real) if real and t.get("id") == "price-to-earnings-ratio-p-e" else None
    return _close(doc, str(t["id"]), str(t["term"]), [{"kind": "verdict", "text": lead, **({"quoted": quoted} if quoted else {})}, {"kind": "scope", "text": "The real companies' figures are for the last 12 months, at the latest price."} if case else None, given, table, case, both, {"kind": "howtoread", "text": read} if read else None],
                  [f"Show {short} over five years for a company", f"Which other measures are read with {short}?"] if held else [f"Show me an example of {short} from a listed company", f"Why does {short} matter to an investor?"])


# Line one where the two meanings together are too long for it: what sets them apart, in the Glossary's own facts.
LEADS = {
    frozenset(("nre account", "nro account")): "Both are rupee accounts in India for people who live abroad. An NRE account holds money earned outside India; an NRO account holds income earned in India, such as rent or a pension.",
    frozenset(("contango", "backwardation")): "Both compare a futures price with today's price. In contango, later delivery costs more than buying now; in backwardation, it costs less.",
    frozenset(("private equity", "venture capital")): "Both put money into companies that are not listed. Private equity usually takes a large stake in a company and works to improve it; venture capital takes a share of a young, fast-growing one.",
    frozenset(("growth option", "idcw")): "With the growth option a fund keeps its earnings invested, so its price (NAV) rises. With IDCW it pays part of its value out, and the NAV falls by what it pays.",
    frozenset(("trailing return", "rolling returns")): "A trailing (point-to-point) return covers one period, ending today. Rolling returns cover every period of the same length, so they show the range and not one lucky or unlucky date.",
}


def _lead(names: Sequence[str]) -> str:
    return LEADS.get(frozenset(re.sub(r"\s*\(.*", "", n).lower() for n in names), "")


def difference(a: Dict[str, Any], b: Dict[str, Any], real: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Two terms side by side, with a worked example of each that has one."""
    doc = F._Doc()
    pair = (a, b)
    for ids, (lead, told) in APART.items():
        if {a.get("id"), b.get("id")} == set(ids):
            flip = a.get("id") != ids[0]
            names = [_short_name(t) for t in pair]
            both = [_source(doc, t) for t in pair]
            example, case = _borrowing(doc), _both(doc, real) if real else None
            return _close(doc, PAIR, f"{names[0]} and {names[1]}", [{"kind": "verdict", "text": lead, "sources": both},
                          {"kind": "scope", "text": "The example's figures are made up: interest is taken as {ex.rate} a year and tax as {ex.tax} of profit." + (" The real companies' are their own, for the span each table names." if case else "")},
                          _table(f"{names[0]} and {names[1]}, side by side", (("name", "Question"), ("a", names[0]), ("b", names[1])), [(n, y, x) if flip else (n, x, y) for n, x, y in told]), example, case],
                          [f"What is {names[0]}?", f"What is {names[1]}?"])
    means = [_plain(t.get("meaning")) for t in pair]
    if a.get("id") == b.get("id") or not all(means):
        return None
    srcs, names = [_source(doc, t) for t in pair], [_short_name(t) for t in pair]

    def said(n: int) -> str:
        first = _sentences(means[n])[0].rstrip(".")
        return f"{names[n]}: {_after_colon(first)}."
    lead = f"{said(0)} {said(1)}"
    if D.words_in(lead, {}) > F.VERDICT_WORDS:
        lead = _lead(names) or f"{names[0]} and {names[1]} are not the same thing. The table sets out what each one is and how it is read."
    rows = [("What it is", *means)]
    rows += [r for r in (("Worked out as", *(str((_definition(t, s, "x") or {}).get("formula") or "") for t, s in zip(pair, srcs, strict=True))),
                         ("Why it matters", *(_plain(t.get("why")) for t in pair)), ("How to read it", *(_plain(t.get("how")) for t in pair))) if all(r[1:])]
    if len(rows) < 2:
        return None
    # the table says what each is; under it only the examples, so nothing is told twice
    shown = [{"kind": "definition", "term": t["term"], "text": f"{n}, worked through once.", "source": s, "example": _worked(t)}
             for t, s, n in zip(pair, srcs, names, strict=True) if _worked(t) and len(_worked(t).split()) <= 90]
    return _close(doc, f"{a['id']}-{b['id']}"[:80], f"{names[0]} and {names[1]}", [
        {"kind": "verdict", "text": lead, "sources": srcs}, _table(f"{names[0]} and {names[1]}, side by side", (("name", "Question"), ("a", names[0]), ("b", names[1])), rows),
        *shown], [f"What is {names[0]}?", f"What is {names[1]}?"])


_ASKS = re.compile(r"\bwhat (?:is|are|does|do) (?:an? |the )?(?P<t>[\w/&' ()-]{2,50}?)(?: mean| tell (?:me|you|us))?(?:\?|,| and (?=how|why))(?P<rest>[^?]*)\??$", re.I)
_READS = re.compile(r"^(?:\s*(?:and )?(?:how|why) (?:should|do|does|is|are|can|must) (?:i|you|we|it|one|an investor)\b.{0,120})?\s*$", re.I)


def about(question: str, real: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The document for a question about one term or two; None when it asks for anything the Glossary does not answer (dated cases, a company)."""
    from . import cards
    q = " ".join((question or "").split())
    pair = cards.two_terms(q)
    if pair:
        from .ladder import branch_rules, diff_row
        if branch_rules() and diff_row(q):
            return None                    # explained answers on: the Learn row that asks this very difference answers it (#2900, 29 Dec;
    if pair and pair[0].get("id") != pair[1].get("id"):   # B6: also when the Glossary holds both under one entry, "Nifty 50 and Sensex")
        return difference(*pair, real)
    if not pair:
        from .ladder import meaning_first
        if meaning_first(q):                  # "What is NAV and how is it calculated?": the meaning, then the later part answered or named
            doc = _first_part(q, real)        # (the coordinator, 30 Dec 2026, point B), before the plain card that reads it as a meaning
            if doc:
                return doc
    t = pair[0] if pair else cards.define_term(q)
    if t is None:
        m = _ASKS.search(q)
        t = cards.term_of(m.group("t")) if m and _READS.match(m.group("rest")) else None
    if t is None:
        return _first_part(q, real)
    return term(t, q, real) if t else None


def _first_part(question: str, real: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """"What is a T-bill and who can buy it?": the term's meaning leads, and the later part, which the Glossary does not answer, is named
    not held under it (the coordinator, 30 Dec 2026, point 5). Explained answers on (ladder.meaning_first); None for any other question."""
    from . import cards
    from .answergeneral import part_line
    from .ladder import meaning_first
    split = meaning_first(question)
    if split:
        from .askedas import asked_as
        from .ladder import row_answer
        if asked_as(split[0]) != split[0] or row_answer(split[0]):
            return None                                    # a Learn row asks the first part: its answer leads, as today
    t = cards.define_term(split[0]) if split else None
    doc = term(t, split[0], real) if t else None
    if not doc or not split:
        return None
    blocks = doc.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return None
    from .answergeneral import rest_line
    from .ladder import branch_rules
    line = rest_line(split[1], str(t.get("term") or ""), str(t.get("meaning") or "")) if branch_rules() else part_line(split[1], question)
    if line and branch_rules():
        held = _rest_from_row(doc, split[1], split[0], t)
        if held:
            return held
    if line:
        blocks.insert(1, {"kind": "scope", "text": line})
    return doc


def _rest_from_row(doc: Dict[str, Any], rest: str, first: str, t: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The second part answered from the Learn row that holds it, under the meaning ("What is NAV and how is it calculated?": the row "What is
    NAV, ...?" says it is net assets divided by the units), when that row answers it (the coordinator, 30 Dec 2026, point B); None otherwise."""
    from . import answerdoc as D
    from .answergeneral import _Made, _sentences, rest_line, rest_row
    word = re.sub(r"^\s{0,3}what (?:is|are) (?:an? |the )?", "", first, flags=re.I).strip(" ?")
    row = rest_row(rest, word)
    if not row:
        return None
    title, path, date, rq, answer = row
    said = [x for x in _sentences(answer)[:3] if len(x.split()) >= 4 and not rest_line(rest, str(t.get("term") or ""), x)][:1]
    if not said:
        return None                                        # the row does not answer it either: named not held, as before
    made = _Made()
    made.cells = dict(doc.get("cells") or {})
    made.question = rq
    blocks = list(doc.get("blocks") or [])
    srcs = next((b for b in blocks if b.get("kind") == "sources"), None)
    have = list((srcs or {}).get("items") or [])
    sid = f"s{len(have) + 1}"
    head = re.sub(r"^how (is|are) (it|they)\b", r"how \2 \1", rest.strip(" ?"), flags=re.I)
    head = re.sub(r"^how do (?:i|you|we)\b", "how to", head, flags=re.I)
    head = (head[:1].upper() + head[1:]) if len(head) <= 60 else "The other part asked"
    text = made.named(" ".join(said), sid, date)
    try:
        day = datetime.strptime(str(date), "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
    except ValueError:
        day = ""
    scope = [{"kind": "scope", "text": f"From FinLit's Glossary and Learn pages, as of {day}." if day else "From FinLit's Glossary and Learn pages."}]
    new = blocks[:1] + (scope if made.cells else []) + [{"kind": "howtoread", "title": head, "text": text, "sources": [sid]}] + blocks[1:]
    if srcs is not None:
        at = new.index(srcs)
        new[at] = {**srcs, "items": have + [{"id": sid, "name": f"FinLit Learn: {title} › Questions people ask › {rq}", "link": f"{path}#faq"}]}
    out = {**doc, "cells": made.cells, "blocks": new}
    return out if not D.validate(out) else None


# ------------------------------------------------------------------------------------------------ one company's results on both bases
BASES = re.compile(r"\bstandalone\b.*\bconsolidated\b|\bconsolidated\b.*\bstandalone\b", re.I)
_LINES = (("rev", "Sales", "What was sold: by the parent alone, and by the whole group."), ("op", "Operating profit", "What is left after running costs."),
          ("fin", "Interest paid", "The cost of what each has borrowed."), ("np", "Net profit", "What is left for the owners after everything."))


def bases(name: str, sym: str, alone: Any, whole: Any, t: Dict[str, Any], lender: Any = False) -> Optional[Dict[str, Any]]:
    """Standalone against consolidated for one company and one quarter; None when either is not held or they are not the same quarter."""
    qs = [F.quarter_of(f) for f in (alone, whole)]
    if not qs[0] or not qs[1] or (qs[0]["basis"], qs[1]["basis"]) != D.BASES[::-1] or qs[0]["ends"][qs[0]["i"]] != qs[1]["ends"][qs[1]["i"]]:
        return None
    doc = F._Doc(sym)
    end, kind = D.day(qs[1]["ends"][qs[1]["i"]]), "bank" if lender == "bank" else "nbfc" if lender else "company"
    parts = []
    for q, key in zip(qs, ("one", "all"), strict=True):
        own = F._Doc(sym)
        x = F._Lines(own, q, kind, doc.source(f"FinLit company report, quarterly results, {name}, {q['basis']}, quarter ended {end}", date=q["ends"][q["i"]], link=f"/stocks/{sym}"))
        parts.append((key, x, own))
    a, b = parts[0][1], parts[1][1]
    rows, gap = [], {}
    for key, label, means in _LINES:
        if a.v(key) is None or b.v(key) is None or (key in ("op", "fin") and lender):
            continue
        for k, x, own in parts:
            x.c(key)
            doc.cells[f"{k}.{key}.now"] = own.cells[f"{key}.now"]
        ids = [f"all.{key}.now", f"one.{key}.now"]
        doc.cells[f"rest.{key}"] = D.derive("difference", "consolidated less standalone", ids, doc.cells, "inr_cr", b.period("now"), signed=True)
        gap[key] = doc.cells[f"rest.{key}"]["value"]
        rows.append({"good": "none", "cells": {"name": {"text": b.names["rev"] if key == "rev" and lender else label}, "one": {"cell": ids[1]}, "all": {"cell": ids[0]}, "rest": {"cell": f"rest.{key}"}, "means": {"text": means}}})
    if len(rows) < 2 or "np" not in gap or "rev" not in gap:
        return None
    sales = b.names["rev"].lower() if lender else "sales"
    lead = (f"Standalone results count {name} alone; consolidated results add its subsidiaries. In the {b.period('now')} quarter its {sales} were {{one.rev.now}} standalone "
            f"and {{all.rev.now}} consolidated.")
    items = []
    if gap["np"] < 0:
        items.append({"claim": "The group's profit is lower than the parent's own.", "meaning": "Adding the subsidiaries took profit away in this quarter. FinLit's figures don't show which of them did."})
    elif gap["np"] > 0:
        items.append({"claim": "The group's profit is higher than the parent's own.", "meaning": "Adding the subsidiaries added profit in this quarter. FinLit's figures don't show which of them did."})
    items.append({"claim": "The gap is not simply what the subsidiaries sold or earned.", "meaning": "Sales between group companies are taken out of the consolidated figure, and dividends a subsidiary pays the parent count only in the standalone one."})
    src = _source(doc, t)
    return _close(doc, str(t["id"]), str(t["term"]), [
        {"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"{name}: quarter ended {end}, both bases."}, _definition(t, src, _plain(t.get("meaning"))),
        {"kind": "table", "title": f"{name}, {b.period('now')} quarter", "columns": [
            {"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "one", "label": "Standalone", "type": "money", "priority": 1},
            {"key": "all", "label": "Consolidated", "type": "money", "priority": 1}, {"key": "rest", "label": "Gap", "type": "money", "priority": 2},
            {"key": "means", "label": "What it means", "type": "text", "priority": 3}], "rows": rows},
        {"kind": "points", "title": "How to read the gap", "items": items},
        {"kind": "howtoread", "text": " ".join(x for x in (_plain(t.get("why")), _plain(t.get("how"))) if x)},
        {"kind": "nothold", "text": f"FinLit doesn't hold each subsidiary's own results, so it can't say which part of the group makes up the gap. The segment note in {F.whose(name)} results filing does."}],
        [f"How did {F.whose(name)} latest quarter go?", "Which results should I read for a company with many subsidiaries?"])


# ------------------------------------------------------------------------------------------------ how a business earns its money
# Cement first: the parts are those of FinLit's own industry page, in this file's words. A made-up tonne, then what the companies filed.
EARNS: Dict[str, Dict[str, Any]] = {"cement": {
    "is": re.compile(r"\bcement\b", re.I),
    "real": re.compile(r"\bEBITDA per tonne (?:was )?\u20b9"),
    "name": "Cement and cement products", "page": "/learn/sectors/construction-materials/cement-cement-products",
    # large listed makers, in a fixed order whatever they filed; Ambuja's figures hold ACC's, so ACC is not beside it
    "companies": (("ULTRACEMCO", "UltraTech Cement"), ("AMBUJACEM", "Ambuja Cements"), ("SHREECEM", "Shree Cement"), ("JKCEMENT", "JK Cement"), ("DALBHARAT", "Dalmia Bharat")),
    "lead": "A cement company sells tonnes: what it earns on each one is the price it gets less what it costs to make and deliver. Fuel, power and freight are the large costs, so they decide most of it.",
    "text": "Profit per tonne is the operating profit on each tonne sold, before interest, depreciation and tax. Filings call it EBITDA per tonne, and the price per tonne realisation.",
    "formula": "Profit per tonne = price per tonne \u2212 cost per tonne",
    "example": "A maker gets \u20b95,000 for a tonne. Fuel and power take \u20b91,400, freight \u20b91,200, raw materials \u20b9800, staff and the rest \u20b9800: \u20b94,200 in all. Profit per tonne = \u20b95,000 \u2212 \u20b94,200 = \u20b9800.",
    "parts": (("Price", "It is set region by region, as cement is costly to move.", "Rises when a region's plants run close to full; softens when new plants open faster than demand."),
              ("Fuel and power", "The kiln needs a great deal of heat.", "Coal, pet coke and power prices, and power made from the kiln's own waste heat."),
              ("Freight", "Bags go by road or rail to the market.", "Distance from plant to buyer, and diesel."),
              ("Raw materials", "Limestone is mostly the maker's own; fly ash and slag are bought.", "How much fly ash or slag is ground in with the clinker."),
              ("Staff, upkeep and the rest", "Much of it is paid whether the plant runs or not.", "How full the plants run: the same cost over more tonnes is less on each.")),
    "measures": (("realisation", "Price per tonne"), ("cost_per_tonne", "Cost per tonne"), ("ebitda_per_tonne", "Profit per tonne")),
    "note": "Each maker counts its tonnes its own way (with or without clinker, freight in or out), so read each against its own past and don't rank them.",
    "follow": ("How did UltraTech Cement's latest quarter go?", "What moves cement prices in India?")}}


def business(question: str) -> Optional[str]:
    """The business a "how does a ... company make money" question is about, when this file explains it."""
    return next((k for k, e in EARNS.items() if e["is"].search(question or "")), None)


def _example(doc: F._Doc, e: Dict[str, Any], words: Any) -> Optional[Dict[str, Any]]:
    """One company's own figure for it, from FinLit's report: the sentence that names its quarter."""
    held = next((s for s in (words or {}).get("said") or [] if e["real"].search(s["text"]) and s["quarters"] and s["section"] == "cos"), None)
    line = W.carried(doc, held, "real.") if held else ""
    return {"kind": "howtoread", "title": f"A real case: {e['companies'][0][1]}, {held['quarters'][0]}", "text": line, "source": W.sourced(doc, held)} if held and line else None


def earns(key: str, filed: Dict[str, Any], words: Any = None) -> Dict[str, Any]:
    """How one kind of company earns: the sum, a made-up example, what moves each part, and what the companies filed. `filed` is the KPI registry's
    answer by symbol; only a figure with its quarter, its document and its link is shown."""
    e = EARNS[key]
    doc = F._Doc()
    src = doc.source(f"FinLit Learn: {e['name']}", link=e["page"])
    rows = []
    for n, (sym, name) in enumerate(e["companies"]):
        reg = filed.get(sym)
        kpis = ((reg or {}).get("company") or {}).get("kpis") or {} if isinstance(reg, dict) else {}
        held = {m: [c for c in F.B._filed(kpis.get(m), sym, m) if (c.get("document") or {}).get("link") and c.get("periodEnd") and c.get("quoteHasLabel") is not False] for m, _ in e["measures"]}
        last = e["measures"][-1][0]
        end = max((str(c["periodEnd"])[:10] for c in held[last]), default="")
        if not end:
            continue
        cells: Dict[str, Any] = {"name": {"text": name}}
        for m, _ in e["measures"]:
            c = next((c for c in held[m] if str(c["periodEnd"])[:10] == end), None)
            if c is None:
                cells[m] = {"blank": "not filed"}
                continue
            paper = c["document"]
            s = doc.source(f"{name}: {paper.get('title') or paper.get('kind') or 'company filing'}", date=str(paper.get("filed") or "")[:10], page=paper.get("page"), link=paper["link"])
            doc.cells[f"{'abcde'[n]}.{m}"] = D.cell(D.RUPEE + D.grouped(float(c["value"]), 0), "text", str(c.get("quarter") or end), s)
            cells[m] = {"cell": f"{'abcde'[n]}.{m}"}
        cells["when"] = {"text": D.day(end)}
        rows.append({"good": "none", "cells": cells})
    table = {"kind": "table", "title": "What companies filed, for each tonne", "columns": [
        {"key": "name", "label": "Company", "type": "text", "priority": 1}, *({"key": m, "label": label, "type": "number", "priority": 1 if m == e["measures"][-1][0] else 2} for m, label in e["measures"]),
        {"key": "when", "label": "Quarter ended", "type": "text", "priority": 2}], "rows": rows[:3]} if len(rows) >= 2 else None
    if table is None:
        doc.cells.clear()
        doc.sources = doc.sources[:1]
    else:
        used = {v["cell"] for r in rows[:3] for v in r["cells"].values() if "cell" in v}
        doc.cells = {k: c for k, c in doc.cells.items() if k in used}
        doc.sources = [s for s in doc.sources if s["id"] == src or s["id"] in {c["source"] for c in doc.cells.values()}]
    real = _example(doc, e, words) if table is None else None
    return _close(doc, f"earns-{key}", e["name"], [
        {"kind": "verdict", "text": e["lead"]}, {"kind": "scope", "text": "The newest quarter each company has filed; figures as each company prints them."} if table else {"kind": "scope", "text": f"The real case is {e['companies'][0][1]}'s newest quarter in FinLit's report."} if real else None,
        {"kind": "definition", "term": e["measures"][-1][1], "text": e["text"], "source": src, "formula": e["formula"], "example": e["example"]},
        _table("What moves each part", (("part", "Part"), ("is", "What it is"), ("moves", "What moves it")), e["parts"]), table, real,
        {"kind": "howtoread", "text": e["note"]} if table else None], e["follow"])
