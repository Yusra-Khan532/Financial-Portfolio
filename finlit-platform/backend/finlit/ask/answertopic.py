"""The answer to a question about the market that names no company and that FinLit's own Learn pages answer: crude oil and the businesses it
reaches, the risks of small companies, a REIT beside a bank deposit. Each figure is read from the Learn page when the answer is made, with the
page's own date; a page that no longer holds one of them gives no document, never an old figure. The words that explain are this file's own and
hold no figure. Only sections open to the member's plan are read. Pure: tests/test_answer_topic.py."""
from __future__ import annotations

import html
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F

CRUDE, SMALL, STATE, RATES, LOSS = "B26", "C06", "B29", "B04", "B76"
REIT = "A-B-realty--realty--real-estate-investment-trusts"
_FOLLOWS = re.compile(r"^(?:and )?(?:which|what) (?:listed )?(?:companies|stocks)\b.{0,30}\b(?:exposed|affected|hit)\b[^,;]{0,12}\??$|\b(?:explain|simplify|say|tell me) (?:that|this|it)\b.*\b(?:beginner|simple|simply|simpler|new to|easy)\b", re.I)
_SIMPLE = re.compile(r"\b(?:beginner|simple|simply|simpler|new to|easy)\b", re.I)
_COMPANIES = re.compile(r"\b(?:companies|stocks)\b", re.I)
_ASKED: Tuple[Tuple[str, "re.Pattern[str]", "re.Pattern[str]"], ...] = (
    ("crude", re.compile(r"\b(?:crude|brent|oil prices?)\b", re.I), re.compile(r"\b(?:happening|affect\w*|sectors?|impact\w*|explain|exposed|mean|matter\w*|hit|benefit\w*)\b", re.I)),
    ("small", re.compile(r"\bsmall[- ]?caps?\b|\bsmall companies\b", re.I), re.compile(r"\brisk\w*\b", re.I)),
    ("reit", re.compile(r"\bREITs?\b", re.I), re.compile(r"\bwhat (?:is|are)\b|\bexplain\b|\bdeposits?\b|\bfds?\b|\bhow do\b", re.I)),
)


class _Gone(Exception):
    """A Learn page no longer holds a figure the answer needs."""


class _Page:
    """A Learn page's tiles, table rows and answered questions, from the sections a member's plan opens."""

    def __init__(self, doc_id: str, levels: Sequence[str]) -> None:
        d = pack.doc(doc_id, "quick")
        if d is None:
            raise _Gone(doc_id)
        self.title, self.path, self.as_of = d["title"], d["path"], str(d["as_of"])[:10]
        self.body = {s["key"]: s.get("body_html") or "" for s in d["sections"] if s.get("access") in levels}

    def tiles(self) -> List[Tuple[str, str, str]]:
        return [(_text(a), _text(b), _text(c)) for a, b, c in re.findall(r'<div class="kd-tile"><small>(.*?)</small><b>(.*?)</b><span>(.*?)</span>', self.body.get("glance", ""), re.S)]

    def tile(self, label: str) -> Tuple[str, str, str]:
        hit = [t for t in self.tiles() if t[0].startswith(label)]
        if len(hit) != 1:
            raise _Gone(label)
        return hit[0]

    def said(self, key: str, pattern: str) -> "re.Match[str]":
        """The one place in a section where a pattern stands."""
        hit = list(re.finditer(pattern, _text(self.body.get(key, ""))))
        if len(hit) != 1:
            raise _Gone(f"{key}: {pattern}")
        return hit[0]

    def rows(self, key: str) -> List[List[str]]:
        """The rows of a section's first table."""
        table = re.search(r"<tbody>(.*?)</tbody>", self.body.get(key, ""), re.S)
        return [[_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", table[1], re.S)] if table else []

    def when(self, part: str) -> str:
        """A label's date with its year: "Oct" on a page of December 2026 is "Oct 2026", and on one of January 2027 too."""
        m = re.search(r"(?:(\d{1,2}) )?(" + "|".join(D.MONTHS) + r")\b", part)
        if not m:
            raise _Gone(part)
        year = int(self.as_of[:4]) - (D.MONTHS.index(m[2]) + 1 > int(self.as_of[5:7]))
        return f"{m[1] + ' ' if m[1] else ''}{m[2]} {year}"


def _text(raw: str) -> str:
    raw = re.sub(r"<button.*?</button>", "", raw, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split()).replace(" ,", ",")


def _number(printed: str) -> float:
    m = re.search(r"[\d,]+(?:\.\d+)?", printed)
    if not m:
        raise _Gone(printed)
    return float(m[0].replace(",", "")) * (-1 if printed.strip()[:1] in ("-", D.MINUS) else 1)


class _Made:
    """The document as it is put together."""

    def __init__(self) -> None:
        self.doc = F._Doc()

    def source(self, p: _Page) -> str:
        return self.doc.source(f"FinLit Learn: {p.title}", date=p.as_of, link=p.path)

    def cell(self, p: _Page, cid: str, printed: str, period: str) -> str:
        """A figure as the page prints it, "₹1,879 Cr" written out as crore."""
        self.doc.cells[cid] = D.cell(re.sub(r"\bCr\b", "crore", printed), "text", period, self.source(p))
        return "{" + cid + "}"

    def close(self, key: str, name: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
        return {"v": D.VERSION, "type": "report", "subject": {"kind": "market", "id": key, "name": name}, "private": False, "cells": self.doc.cells,
                "blocks": [*(b for b in blocks if b), {"kind": "sources", "items": self.doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}


def _table(title: str, columns: Sequence[Tuple[str, str]], rows: Sequence[Sequence[Any]], note: str = "") -> Dict[str, Any]:
    """Rows of words, and of figures given as "{cell}"."""
    def one(v: str) -> Dict[str, str]:
        m = re.fullmatch(r"\{([a-z0-9_.]+)\}", v)
        return {"cell": m[1]} if m else {"text": v}
    return {"kind": "table", "title": title, **({"note": note} if note else {}),
            "columns": [{"key": k, "label": label, "type": "text", "priority": 1 if i < 2 else 2} for i, (k, label) in enumerate(columns)],
            "rows": [{"cells": {k: one(v) if v else {"blank": "not held"} for (k, _), v in zip(columns, r, strict=True)}} for r in rows]}


# ------------------------------------------------------------------------------------------------ crude oil
# (the business, its Learn page, what a dearer barrel does there): this file's own words, no figure; turned round, a cheaper barrel does the opposite
_REACHED = (
    ("Oil producers", "A-B-oil-gas-consumable-fuels--oil--oil-exploration-production", "They sell crude, so each barrel brings in more."),
    ("Refiners and fuel sellers", "A-B-oil-gas-consumable-fuels--petroleum-products--refineries-marketing", "They buy crude. They earn less if petrol and diesel prices don't rise with it."),
    ("Airlines", "A-B-services--transport-services--airline", "Jet fuel is made from crude and is one of their largest costs."),
    ("Paint makers", "A-B-consumer-durables--consumer-durables--paints", "Solvents and resins are made from oil."),
    ("Tyre makers", "A-B-automobile-and-auto-components--auto-components--tyres-rubber-products", "Synthetic rubber and carbon black are made from oil."),
)


def _crude_price(m: _Made, p: _Page) -> Tuple[str, str, bool, str]:
    """(the Indian basket now, a year earlier, whether it rose, its month)."""
    label, now, note = p.tile("Indian basket")
    then = re.fullmatch(r"(\$[\d.]+) a year ago", note)
    if not then:
        raise _Gone(note)
    month = p.when(label)
    was = f"{month[:-4]}{int(month[-4:]) - 1}"
    return m.cell(p, "basket.now", now, month), m.cell(p, "basket.then", then[1], was), _number(now) > _number(then[1]), month


def _crude(question: str, levels: Sequence[str]) -> Dict[str, Any]:
    m, p = _Made(), _Page(CRUDE, levels)
    now, then, up, month = _crude_price(m, p)
    was = m.doc.cells["basket.then"]["period"]
    label, share, _ = p.tile("Import dependence")
    abroad = m.cell(p, "abroad", share, p.when(label))
    if _COMPANIES.search(question):
        return _crude_companies(m, p, levels, up, f"{now} a barrel in {month}, against {then} in {was}")
    if _SIMPLE.search(question):
        return _crude_simply(m, p, up, now, then, month, was, abroad)
    day = p.said("changed", r"(\d{1,2} \w{3}) Brent was (\$[\d.]+) a barrel")
    avg = p.said("changed", r"Brent averaged (\$\d+\.\d+)")
    brent, mean = m.cell(p, "brent.day", day[2], p.when(day[1])), m.cell(p, "brent.month", avg[1], month)
    lower = _number(day[2]) < _number(avg[1])
    bill = p.tile("Crude import bill")
    paid, grew = m.cell(p, "bill", bill[1], p.when(bill[0])), m.cell(p, "bill.chg", bill[2], p.when(bill[0]))
    points = [{"claim": f"The daily price has {'come down' if lower else 'gone up'} since.", "meaning": f"Brent, the price the world follows, was {brent} on {p.when(day[1])}, against an average of {mean} in {month}."},
              {"claim": f"India buys {abroad} of the crude it uses from abroad.", "meaning": f"The bill for it was {paid} in {p.when(bill[0])}, {grew} on a year earlier."}]
    why = re.search(r"Why are prices high\? (.{20,200}?), as reported\.", _text(p.body.get("faq", "")))
    if why and up and not D.typed_figure(why[1]):
        points.insert(0, {"claim": "Reports put the high price down to supply.", "meaning": f"They name {why[1][0].lower() + why[1][1:]}."})
    points.append({"claim": "The rupee counts too.", "meaning": "Crude is paid for in dollars, so a weaker rupee makes the same barrel cost more here."})
    for _, page, _ in _REACHED:
        m.source(_Page(page, levels))
    lead = f"Crude oil is {'much dearer' if _number(m.doc.cells['basket.now']['value']) > 1.25 * _number(m.doc.cells['basket.then']['value']) else 'dearer' if up else 'cheaper'} than a year ago: the crude India buys averaged {now} a barrel in {month}, against {then} in {was}. " + (
        "Oil producers gain; refiners, airlines and makers of paints and tyres face higher costs." if up else "Oil producers earn less a barrel; refiners, airlines and makers of paints and tyres face lower costs.")
    return m.close("crude-oil", "Crude oil", [
        {"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"Prices in dollars a barrel; FinLit's Learn page of {D.day(p.as_of)}."},
        _table("Where a dearer barrel is felt", (("who", "Business"), ("how", "What it does there")), [(a, c) for a, _, c in _REACHED]),
        {"kind": "points", "title": "What is behind it", "items": points},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "The Indian basket's average for each month.", "why": "It is what refiners here pay."},
                                                                   {"measure": "Whether petrol and diesel prices move with it.", "why": "That decides who bears the cost: the fuel sellers or their customers."}]}],
        ["Which listed companies are most exposed to crude oil prices?", "Explain crude oil prices to me as a beginner."])


def _crude_companies(m: _Made, p: _Page, levels: Sequence[str], up: bool, price: str) -> Dict[str, Any]:
    """The largest listed companies of each business crude reaches, with what its profit did; no order of exposure, for none is held."""
    rows = []
    for who, page, how in _REACHED:
        q = _Page(page, levels)
        names = [n for r in q.rows("inside")[:2] for n in re.split(r", ", r[1])][:4]
        label, profit, _ = q.tile("Net profit")
        quarter = label.partition(", ")[2]
        only = q.rows("inside")
        loss = re.fullmatch(r"Loss (\u20b9[\d,]+ Cr)", only[0][4]) if len(only) == 1 and len(only[0]) > 4 else None
        cell = m.cell(q, f"{who.split()[0].lower()}.np", f"loss of {loss[1]}" if loss else profit, quarter) if loss or re.search(r"\d", profit) else ""
        m.source(q)
        if not names or not quarter:
            raise _Gone(page)
        rows.append((who, ", ".join(names), how, cell))
    quarter = m.doc.cells[next(iter(k for k in m.doc.cells if k.endswith(".np")))]["period"]
    return m.close("crude-oil-companies", "Crude oil: listed companies", [
        {"kind": "verdict", "text": "The most direct links are the oil producers, which sell crude, and the refiners and airlines, which buy it or its fuel. FinLit does not hold how much of each company's cost is crude, so this is a list by business, not a ranking."},
        {"kind": "scope", "text": f"The crude India buys averaged {price}. Profit is each industry's, {quarter} against a year earlier."},
        _table("Listed companies in the businesses crude reaches", (("who", "Business"), ("names", "Largest listed companies"), ("how", "What a dearer barrel does"), ("np", "Industry's profit")), rows),
        {"kind": "points", "title": "How to read the list", "items": [
            {"claim": "The same price helps one side and hurts the other.", "meaning": "A producer is paid more for each barrel, while a buyer pays more for it."},
            {"claim": "A buyer that can raise its own prices feels it less.", "meaning": "Look at whether its margin held after its costs rose."},
            {"claim": "One quarter's profit has other causes too.", "meaning": "The last column shows what happened in the industry, not how much of it came from crude."}]}],
        ["What is happening with crude oil prices, and which sectors does it affect?", "Explain crude oil prices to me as a beginner."])


def _crude_simply(m: _Made, p: _Page, up: bool, now: str, then: str, month: str, was: str, abroad: str) -> Dict[str, Any]:
    return m.close("crude-oil-simply", "Crude oil, simply", [
        {"kind": "verdict", "text": f"Crude oil is what petrol, diesel and jet fuel are made from. India buys most of it from abroad, so when the world price {'rises, many companies here pay more' if up else 'falls, many companies here pay less'} and a few that sell oil earn {'more' if up else 'less'}."},
        {"kind": "scope", "text": f"FinLit's Learn page of {D.day(p.as_of)}."},
        {"kind": "points", "title": "Step by step", "items": [
            {"claim": f"The price {'went up' if up else 'came down'}.", "meaning": f"A barrel cost India {now} on average in {month}. A year earlier, in {was}, it was {then}."},
            {"claim": "Most of it comes from other countries.", "meaning": f"{abroad} of the crude India used in {m.doc.cells['abroad']['period']} was bought abroad, so the world price is India's price too."},
            {"claim": "Companies that sell oil earn more when it is dear.", "meaning": "They are paid more for the same barrel."},
            {"claim": "Companies that need oil pay more.", "meaning": "Airlines burn it as jet fuel. Paint and tyre makers use materials made from it."},
            {"claim": "Then it is about who can pass it on.", "meaning": "A company that raises its prices keeps its profit. One that can't earns less."}]},
        {"kind": "definition", "term": "Passing a cost on", "text": "Raising your own price when what you buy gets dearer, so that your profit stays the same.", "source": m.source(p),
         "example": "An airline sells a ticket for \u20b9100. Fuel costs it \u20b940 and everything else \u20b955, so it keeps \u20b95. If fuel goes to \u20b948 and the ticket stays at \u20b9100, it loses \u20b93. If it can charge \u20b9108, it still keeps \u20b95."}],
        ["Which listed companies are most exposed to crude oil prices?", "What is operating margin?"])


# ------------------------------------------------------------------------------------------------ small companies
def _small(question: str, levels: Sequence[str]) -> Dict[str, Any]:
    m, p, loss = _Made(), _Page(SMALL, levels), _Page(LOSS, levels)
    pe, r1, r5 = p.tile("P/E"), p.tile("Total return \u00b7 1 year"), p.tile("Total return \u00b7 5 years")
    end = p.when(pe[0])
    swing = p.said("faq", r"One-year volatility was ([\d.]+%) against ([\d.]+%) for the Nifty 50")
    big = [re.fullmatch(r"Nifty 50: (\S+)", t[2]) for t in (pe, r1, r5)]
    if not all(big):
        raise _Gone("Nifty 50 beside")
    rows, held = [], {}
    for key, name, a, b in (("pe", "P/E: price for \u20b91 of yearly profit", pe[1], big[0][1]), ("vol", "Volatility: how much the index swings, over a year", swing[1], swing[2]),          # type: ignore[index]
                            ("y1", "Total return, last year", r1[1], big[1][1]), ("y5", "Total return a year, last 5 years", r5[1].removesuffix(" a year"), big[2][1])):          # type: ignore[index]
        held[key] = (_number(a), _number(b))
        unit = " times" if key == "pe" else ""
        rows.append((name.replace("\u20b91 of", "each rupee of"), m.cell(p, f"{key}.small", a + unit, end), m.cell(p, f"{key}.nifty", b + unit, end)))
    dear, wild = held["pe"][0] > held["pe"][1], held["vol"][0] > held["vol"][1]
    if not (dear and wild):                                # the answer's first line rests on both
        raise _Gone("small companies no longer cost more and swing more")
    half = loss.tile("After a 50% loss")
    fall, back = m.cell(loss, "fall", "50%", "arithmetic"), m.cell(loss, "back", half[1].lstrip("+"), "arithmetic")
    points = [{"claim": "They cost more for each rupee of profit.", "meaning": "When a price already counts on growth, a poor quarter can bring a larger fall."},
              {"claim": "They swing more.", "meaning": f"A deep fall is hard to undo: after losing {fall}, it takes a gain of {back} to get back."},
              {"claim": f"Over five years they {'returned more' if held['y5'][0] > held['y5'][1] else 'did not return more'} than the largest ones.", "meaning": "Past returns say nothing certain about the next five."}]
    mix = [r for r in p.rows("mix") if len(r) == 4]
    over = sorted((r for r in mix if _number(r[3]) > 0), key=lambda r: -_number(r[3]))[:2]
    if len(over) == 2:
        a, b = over
        said = [f"{r[0]} {'is' if n == 0 else ''}".strip() + f" {m.cell(p, f'mix{n}.small', r[1], end)} of the index, against {m.cell(p, f'mix{n}.wide', r[2], end)} of the Nifty 500" for n, r in enumerate((a, b))]
        points.append({"claim": "They lean on other kinds of business.", "meaning": f"{said[0]}; {said[1]}."})
    sold = re.search(r"(\d{1,2})\u2013(\d{1,2} \w{3}) FIIs sold a net (\u20b9[\d,]+ Cr); DIIs bought (\u20b9[\d,]+ Cr)", _text((state := _Page(STATE, levels)).body.get("changed", "")))
    if sold:
        week = f"{sold[1]} to {state.when(sold[2])}"
        points.append({"claim": "Foreign investors were selling, across the whole market.", "meaning": f"They sold a net {m.cell(state, 'fii', sold[3], week)} of shares in the week to {state.when(sold[2])}, while Indian institutions bought a net {m.cell(state, 'dii', sold[4], week)}."})
    return m.close("small-cap-risks", "Risks in small companies", [
        {"kind": "verdict", "text": "Two risks stand out in the figures: small companies cost more than large ones, at {pe.small} earnings against {pe.nifty} for the Nifty 50, and their prices swing more, so a fall can be deeper and take longer to undo."},
        {"kind": "scope", "text": f"The Nifty Smallcap 250 against the Nifty 50, to {end}. FinLit describes; it doesn't advise."},
        _table("Small companies beside the largest ones", (("name", "Measure"), ("small", "Nifty Smallcap 250"), ("nifty", "Nifty 50")), rows, "Total return counts dividends. The return a year is the yearly average."),
        {"kind": "points", "title": "What the risks are", "items": points[:5]},
        {"kind": "nothold", "text": "Two risks often named for small companies are not measured here: how easily their shares can be sold on a bad day, and how well each one is run and checked."}],
        ["What is a P/E ratio?", "What is volatility?"])


# ------------------------------------------------------------------------------------------------ a REIT beside a deposit
def _reit(question: str, levels: Sequence[str]) -> Dict[str, Any]:
    m, p, rates = _Made(), _Page(REIT, levels), _Page(RATES, levels)
    p.said("what", r"must pay out most of its distributable cash")          # what line 1 rests on
    m.source(p)
    top = rates.said("faq", r"top of the range for deposits over one year rose to ([\d.]+%) from ([\d.]+%) a year earlier")
    on = rates.when(rates.said("changed", r"(\d{1,2} \w{3}) Repo rate")[1])
    now, then = m.cell(rates, "fd.now", top[1], on), m.cell(rates, "fd.then", top[2], f"a year before {on}")
    one = re.search(r"\b(?:Embassy|Mindspace|Brookfield|Nexus|Knowledge Realty)\b[\w ]{0,30}?(?= REITs?\b)", question)
    deposit = bool(re.search(r"\bdeposits?\b|\bfds?\b", question, re.I))
    who = f"the {one[0]} REIT" if one else "any REIT"
    gap = f" FinLit holds no payout figures for {who}" + (", so it can't set them against a deposit here." if deposit else ".") if one or deposit else ""
    return m.close("reit", "REITs", [
        {"kind": "verdict", "text": f"A REIT owns buildings that earn rent, passes most of that cash to its unit holders, and trades on the exchanges like a share.{gap}"},
        {"kind": "scope", "text": f"What a REIT is, from FinLit's Learn page of {D.day(p.as_of)}; deposit rates as on {on}."},
        _table("A REIT beside a bank fixed deposit", (("name", "Question"), ("reit", "REIT"), ("fd", "Fixed deposit")), [
            ("What you hold", "Units of a trust that owns rented property.", "Money lent to a bank for a set time."),
            ("What you are paid", "A share of the rent left after costs. It can go up or down.", "Interest agreed at the start."),
            ("What you get back", "The market price on the day you sell.", "The money you put in."),
            ("What can go wrong", "Empty offices, lower rents, dearer loans, a lower unit price.", "Rates may rise after you have locked yours."),
            ("Who sets the rules", "SEBI", "RBI")]),
        {"kind": "points", "title": "How to compare the two yourself", "items": [
            {"claim": "Start from the deposit rate.", "meaning": f"The top rate for deposits over one year at major banks was {now} on {on}, against {then} a year earlier."},
            {"claim": "Then work out the REIT's payout.", "meaning": "Add up what it paid for each unit over a year and divide by the unit's price. Its filings on the exchange give both."},
            {"claim": "Add what happened to the unit's price.", "meaning": "A good payout can be undone by a lower price. A deposit has no such swing."},
            {"claim": "Compare them after tax.", "meaning": "A REIT's payout has parts that are taxed in different ways, while interest is added to your income."}]}],
        ["What is dividend yield?", "Where are bank deposit rates now?"])


MAKE: Dict[str, Callable[[str, Sequence[str]], Dict[str, Any]]] = {"crude": _crude, "small": _small, "reit": _reit}


def asked(question: str) -> Optional[str]:
    """The one topic a question is about, or None."""
    q = question or ""
    hit = [k for k, names, wants in _ASKED if names.search(q) and wants.search(q)]
    return hit[0] if len(hit) == 1 and not re.search(r"\b(?:this company|its|my|i hold|i own|should i)\b", q, re.I) else None


def carried(question: str, earlier: Sequence[str]) -> str:
    """"Which listed companies are most exposed?" and "Explain that like I am a beginner" after a question on crude oil are about crude oil."""
    q = " ".join((question or "").split())
    if asked(q) or not _FOLLOWS.search(q):
        return question
    first = next((t for t in earlier if not _FOLLOWS.search(t) or asked(t)), "")          # newest first; the follow-ups between are passed over
    if asked(first) != "crude":
        return question
    return "Explain crude oil prices to me as a beginner." if _SIMPLE.search(q) else "Which listed companies are most exposed to crude oil prices?"


def topic(question: str, levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """The document, or None: no such topic, or its page no longer holds a figure it needs."""
    key = asked(question)
    try:
        return MAKE[key](question, levels) if key else None
    except _Gone:
        return None
