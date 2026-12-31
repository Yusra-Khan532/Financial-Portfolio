"""The answer to a question about the market that names no company and that FinLit's own Learn pages answer: crude oil and the businesses it
reaches, the risks of small companies, a REIT beside a bank deposit. Each figure is read from the Learn page when the answer is made, with the
page's own date; a page that no longer holds one of them gives no document, never an old figure. The words that explain are this file's own and
hold no figure. Only sections open to the member's plan are read. Pure: tests/test_answer_topic.py."""
from __future__ import annotations

import html
import re
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F
from . import answermove as M
from . import companywords as W

CRUDE, SMALL, RATES, LOSS, COVER = "B26", "C06", "B04", "B76", "B49"
ON_MCX = (("gold", "Gold"), ("silver", "Silver"), ("crude", "Crude oil"), ("natgas", "Natural gas"), ("copper", "Copper"))
EXCHANGES = "A-B-financial-services--capital-markets--exchange-and-data-platform"
ABROAD = "B47"                                             # sending money abroad: the Liberalised Remittance Scheme
AUTO = "A-I-automobile-and-auto-components--automobiles"
AUTOS = "A-S-automobile-and-auto-components"
BANKS, PRIVATE, STATE_BANKS = "A-I-financial-services--banks", "A-B-financial-services--banks--private-sector-bank", "A-B-financial-services--banks--public-sector-bank"
WHEELERS = "A-B-automobile-and-auto-components--automobiles--2-3-wheelers"
IT = "A-B-information-technology--it-software--computers-software-consulting"
REIT = "A-B-realty--realty--real-estate-investment-trusts"
_FOLLOWS = re.compile(r"^(?:and )?(?:which|what) (?:listed )?(?:companies|stocks)\b.{0,30}\b(?:exposed|affected|hit)\b[^,;]{0,12}\??$|\b(?:explain|simplify|say|tell me) (?:that|this|it)\b.*\b(?:beginner|simple|simply|simpler|new to|easy)\b", re.I)
_SIMPLE = re.compile(r"\b(?:beginner|simple|simply|simpler|new to|easy)\b", re.I)
_COMPANIES = re.compile(r"\b(?:companies|stocks)\b", re.I)
_INVIT = re.compile(r"\bInvITs?\b|\binfrastructure investment trusts?\b", re.I)
_ASKED: Tuple[Tuple[str, "re.Pattern[str]", "re.Pattern[str]"], ...] = (
    ("crude", re.compile(r"\b(?:crude|brent|oil prices?)\b", re.I), re.compile(r"\b(?:happening|affect\w*|sectors?|impact\w*|explain|exposed|mean|matter\w*|hit|benefit\w*)\b", re.I)),
    ("abroad", re.compile(r"\bLRS\b|\bliberali[sz]ed remittance\b|\b(?:send|sending|remit\w*|transfer\w*)\b.{0,25}\b(?:abroad|overseas|outside India)\b", re.I),
     re.compile(r"\bhow much\b|\blimits?\b|\bcap\b|\bmaximum\b|\brules?\b|\bTCS\b|\bwhat is\b|\bexplain\b", re.I)),
    ("mcx", re.compile(r"\bcommodit(?:y|ies)\b.{0,20}\b(?:futures|derivatives|contracts?|trading)\b|\b(?:futures|contracts?)\b.{0,20}\bMCX\b|\bMCX\b.{0,20}\b(?:futures|contracts?)\b", re.I),
     re.compile(r"\bhow (?:do|does|are|is)\b|\bwhat (?:is|are)\b|\bexplain\b|\bmargins?\b", re.I)),
    ("small", re.compile(r"\bsmall[- ]?caps?\b|\bsmall companies\b", re.I), re.compile(r"\brisk\w*\b", re.I)),
    ("it", re.compile(r"\bIT (?:stocks?|shares?|companies|sector|services)\b"), re.compile(r"\bwhy\b.*\b(?:mov\w+|fall\w*|fell|drop\w*|down|lower|slid\w*|weak\w*)\b", re.I)),
    ("gst", re.compile(r"\bGST\b.*\b(?:cars?|two-?\s?wheelers?|bikes?|motorcycles?|vehicles?|autos?|automobiles?)\b", re.I), re.compile(r"\b(?:chang\w*|cuts?|affect\w*|impact\w*|effect)\b", re.I)),
    ("rural", re.compile(r"\brural\b", re.I), re.compile(r"\b(?:fmcg|household[- ]goods|consumer (?:goods )?companies)\b", re.I)),
    ("owners", re.compile(r"\bbanks\b|\bbank (?:stocks|shares)\b", re.I), re.compile(r"\b(?:foreign|fiis?|fpis?|mutual funds?)\b.*\b(?:position\w*|own\w*|hold\w*|stakes?)\b|\b(?:own\w*|hold\w*|stakes?)\b.*\b(?:foreign|fiis?|fpis?|mutual funds?)\b", re.I)),
    ("pledge", re.compile(r"\bpledg\w*", re.I), re.compile(r"\bpromoters?\b.*\b(?:sell\w*|sale|sales|sold)\b|\b(?:recent|latest|examples?|cases?)\b", re.I)),
    ("invit", _INVIT, re.compile(r"\bwhat (?:is|are)\b|\bexplain\b|\bhow do\b", re.I)),
    ("reit", re.compile(r"\bREITs?\b", re.I), re.compile(r"\bwhat (?:is|are)\b|\bexplain\b|\bdeposits?\b|\bfds?\b|\bhow do\b", re.I)),
)


# beside the topic's name, a question its page does not answer: small REITs and shared-ownership platforms, or what crude does to the country's own accounts
_OTHER_PART = re.compile(r"\b(?:small and medium|SM) REITs?\b|\bfractional\b|\b(?:crude|oil)\b.*\b(?:import bill|inflation|fiscal|current account|rupee|GDP)\b", re.I)


class _Gone(Exception):
    """A Learn page no longer holds a figure the answer needs."""


class _Page:
    """A Learn page's tiles, table rows and answered questions, from the sections a member's plan opens."""

    def __init__(self, doc_id: str, levels: Sequence[str], view: str = "quick") -> None:
        d = pack.doc(doc_id, view)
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


def _called(name: str) -> str:
    """A company's name without the register's mark for India: "Berger Paints (I)" is Berger Paints, and a name that ends in a bracket is not found when its link is drawn."""
    return re.sub(r"\s*\((?:I|India)\)$", "", name)


def _number(printed: str) -> float:
    m = re.search(r"[\d,]+(?:\.\d+)?", printed)
    if not m:
        raise _Gone(printed)
    return float(m[0].replace(",", "")) * (-1 if printed.strip()[:1] in ("-", D.MINUS) else 1)


class _Made:
    """The document as it is put together."""

    def __init__(self) -> None:
        self.doc = F._Doc()
        self.links: Dict[str, str] = {}                    # a company's name in the answer -> its page

    def named(self, p: _Page, key: str) -> None:
        """The companies a section links, so that their names in the answer can lead to their pages."""
        for sym, name in re.findall(r'<a [^>]*href="/stocks/([A-Z0-9&_-]+)"[^>]*>(.*?)</a>', html.unescape(p.body.get(key, ""))):
            self.links[_called(_text(name))] = f"/stocks/{sym}"

    def source(self, p: _Page) -> str:
        return self.doc.source(f"FinLit Learn: {p.title}", date=p.as_of, link=p.path)

    def cell(self, p: _Page, cid: str, printed: str, period: str) -> str:
        """A figure as the page prints it, "₹1,879 Cr" written out as crore."""
        self.doc.cells[cid] = D.cell(re.sub(r"\bCr\b", "crore", printed), "text", period, self.source(p))
        return "{" + cid + "}"

    def close(self, key: str, name: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
        return D.with_sources({"v": D.VERSION, "type": "report", "subject": {"kind": "market", "id": key, "name": name}, "private": False, "cells": self.doc.cells, **({"links": self.links} if self.links else {}),
                "blocks": [*(b for b in blocks if b), {"kind": "sources", "items": self.doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]})


def _table(title: str, columns: Sequence[Tuple[str, str]], rows: Sequence[Sequence[Any]], note: str = "") -> Dict[str, Any]:
    """Rows of words, and of figures given as "{cell}"."""
    def one(v: Any) -> Dict[str, str]:
        if isinstance(v, dict):                            # an empty cell with its reason
            return v
        m = re.fullmatch(r"\{([a-z0-9_.]+)\}", v)
        return {"cell": m[1]} if m else {"text": v}
    return {"kind": "table", "title": title, **({"note": note} if note else {}),
            "columns": [{"key": k, "label": label, "type": "text", "priority": 1 if i < 2 else 2, **({"changeOf": columns[i - 1][0]} if i and "change in points" in label else {})} for i, (k, label) in enumerate(columns)],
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


def monthly(points: Any, most: int = 13) -> Tuple[List[str], List[float]]:
    """A daily series [[day, value]] as the average of each full month, the newest `most`: the month still running is left out."""
    by: Dict[str, List[float]] = {}
    for d, v in points or []:
        if isinstance(v, (int, float)):
            by.setdefault(str(d)[:7], []).append(float(v))
    keep = [k for k in sorted(by)[1:] if len(by[k]) >= 15][-most:]          # the first month may be cut off by the window
    if keep and keep[-1] == max(by) and max(str(d) for d, _ in points)[8:] < "28":
        keep = keep[:-1]
    return [f"{D.MONTHS[int(k[5:]) - 1]} {k[:4]}" for k in keep], [round(sum(by[k]) / len(by[k]), 2) for k in keep]


def _brent_chart(m: _Made, series: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    x, v = monthly(series.get("brent"))
    if len(x) < 3:
        return None
    src = m.doc.source("FinLit economy page: Brent crude, daily (U.S. EIA), averaged by month", link="/macro")
    for cid, n in (("ch.first", 0), ("ch.last", -1)):
        m.doc.cells[cid] = D.cell(f"${v[n]:.2f}", "text", x[n], src)
    return {"kind": "chart", "form": "line", "unit": "count", "title": F.ran("Brent", v[0], v[-1], "{ch.first}", "{ch.last}", f" a barrel, {x[0]} to {x[-1]}"), "x": x, "series": [{"name": "Brent", "values": v}], "source": src,
            "note": "Each point is the month's average, in dollars. Brent is the price the world follows. The crude India buys is a different mix, so its price is close to this but not the same."}


def _refiners(m: _Made, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """Why refiners' profit rose with crude, from the refineries report; one line that says it is not known when the member's plan does not open it."""
    key = _REACHED[1][1]
    q = _Page(key, levels)
    label, profit, _ = q.tile("Net profit")
    if not re.search(r"\d", profit) or _number(profit) <= 0:
        return None
    quarter = label.partition(", ")[2]
    up = m.cell(q, "refiners.up", profit.lstrip("+"), f"{quarter} against a year earlier")
    try:
        full = _Page(key, levels, "full")
        g = full.said("money", r"BPCL's GRM was (\$[\d.]+) a barrel against (\$[\d.]+) a year earlier")
        why = f"They earned more on each barrel they turned into fuel. Bharat Petroleum's margin was {m.cell(full, 'grm.now', g[1], quarter)} a barrel, against {m.cell(full, 'grm.then', g[2], f'a year before {quarter}')} a year earlier."
        if _number(g[1]) <= _number(g[2]):
            raise _Gone("the refining margin did not rise")
    except _Gone:
        why = "FinLit's data doesn't show how much of that came from the price of crude."
    return {"claim": f"Refiners' profit rose {up} all the same in {quarter}.", "meaning": why}


def _crude(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    m, p = _Made(), _Page(CRUDE, levels)
    now, then, up, month = _crude_price(m, p)
    was = m.doc.cells["basket.then"]["period"]
    label, share, _ = p.tile("Import dependence")
    abroad = m.cell(p, "abroad", share, p.when(label))
    if _COMPANIES.search(question):
        return _crude_companies(m, p, levels, up, series, f"{now} a barrel in {month}, against {then} in {was}")
    if _SIMPLE.search(question):
        return _crude_simply(m, p, up, now, then, month, was, abroad, series)
    day = p.said("changed", r"(\d{1,2} \w{3}) Brent was (\$[\d.]+) a barrel")
    avg = p.said("changed", r"Brent averaged (\$\d+\.\d+)")
    brent, mean = m.cell(p, "brent.day", day[2], p.when(day[1])), m.cell(p, "brent.month", avg[1], month)
    chart = _brent_chart(m, series)
    if chart and chart["x"][-1] == month:                  # one figure for one month: the chart's own average, not a second source's
        m.doc.cells["brent.month"] = D.cell(f"${chart['series'][0]['values'][-1]:.2f}", "text", month, chart["source"])
    lower = _number(day[2]) < _number(m.doc.cells["brent.month"]["value"])
    bill = p.tile("Crude import bill")
    paid, grew = m.cell(p, "bill", bill[1], p.when(bill[0])), m.cell(p, "bill.chg", bill[2].lstrip("+" + D.MINUS), p.when(bill[0]))
    points = [{"claim": f"The daily price has {'come down' if lower else 'gone up'} since.", "meaning": f"Brent, the price the world follows, was {brent} on {p.when(day[1])}, against an average of {mean} in {month}."},
              {"claim": f"India buys {abroad} of the crude it uses from abroad.", "meaning": f"The bill for it was {paid} in {p.when(bill[0])}, {'up' if _number(bill[2]) > 0 else 'down'} {grew} on a year earlier."}]
    why = re.search(r"Why are prices high\? (.{20,200}?), as reported\.", _text(p.body.get("faq", "")))
    if why and up and not D.typed_figure(why[1]):
        points.insert(0, {"claim": "Reports put the high price down to supply.", "meaning": f"They name {why[1][0].lower() + why[1][1:]}."})
    points.append({"claim": "The rupee counts too.", "meaning": "Crude is paid for in dollars, so a weaker rupee makes the same barrel cost more here."})
    pages = [m.source(_Page(page, levels)) for _, page, _ in _REACHED]
    refiners = _refiners(m, levels) if up else None
    points = points[:4] + ([refiners] if refiners else [])
    lead = f"Crude oil is {'much dearer' if _number(m.doc.cells['basket.now']['value']) > 1.25 * _number(m.doc.cells['basket.then']['value']) else 'dearer' if up else 'cheaper'} than a year ago: the crude India buys averaged {now} a barrel in {month}, against {then} in {was}. " + (
        "Oil producers gain; refiners, airlines and makers of paints and tyres face higher costs." if up else "Oil producers earn less a barrel; refiners, airlines and makers of paints and tyres face lower costs.")
    if chart:                                              # line one is the month's average, so the newest day's price stands with the picture
        chart["note"] = f"The newest daily price FinLit's page gives is {brent}, on {p.when(day[1])}. " + chart["note"]
    return m.close("crude-oil", "Crude oil", [
        {"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"Prices in dollars a barrel; FinLit's Learn page of {D.day(p.as_of)}."},
        chart,
        {**_table("Where a dearer barrel is felt", (("who", "Business"), ("how", "What it does there")), [(a, c) for a, _, c in _REACHED]), "sources": pages},
        {"kind": "points", "title": "What is behind it", "items": points, "sources": [m.source(p)]},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "The Indian basket's average for each month.", "why": "It is what refiners here pay."},
                                                                   {"measure": "Whether petrol and diesel prices move with it.", "why": "That decides who bears the cost: the fuel sellers or their customers."}]}],
        ["Which listed companies are most exposed to crude oil prices?", "Explain crude oil prices to me as a beginner."])


def _crude_companies(m: _Made, p: _Page, levels: Sequence[str], up: bool, series: Dict[str, Any], price: str) -> Dict[str, Any]:
    """The largest listed companies of each business crude reaches, with what its profit did; no order of exposure, for none is held."""
    rows, firms, pages = [], [], []
    for who, page, how in _REACHED:
        q = _Page(page, levels)
        only = q.rows("inside")
        names = [_called(n) for r in only[:2] for n in re.split(r", ", r[1])][:4]
        label, profit, _ = q.tile("Net profit")
        quarter = label.partition(", ")[2]
        loss = re.fullmatch(r"Loss (\u20b9[\d,]+ Cr)", only[0][4]) if len(only) == 1 and len(only[0]) > 4 else None
        cell = m.cell(q, f"{who.split()[0].lower()}.np", f"loss of {loss[1]}" if loss else profit, quarter) if loss or re.search(r"\d", profit) else ""
        pages.append(m.source(q))
        m.named(q, "inside")
        if not names or not quarter:
            raise _Gone(page)
        firms.append(names)
        rows.append((who, ", ".join(names), how, cell))
    m.links = {k: v for k, v in m.links.items() if any(k in f for f in firms)}
    quarter = m.doc.cells[next(iter(k for k in m.doc.cells if k.endswith(".np")))]["period"]
    sellers = [n for n in firms[1] if n != "Reliance Industries"][:3]
    refiners = _refiners(m, levels) if up else None

    def listed(names: Sequence[str]) -> str:
        return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]
    return m.close("crude-oil-companies", "Crude oil: listed companies", [
        {"kind": "verdict", "text": f"The most direct links are {listed(firms[0][:2])}, which sell crude; {listed(sellers)}, which buy it and sell fuel; and {firms[2][0]}, the airline IndiGo, which burns it as jet fuel."
         if firms[2][0] == "InterGlobe Aviation" else f"The most direct links are {listed(firms[0][:2])}, which sell crude; {listed(sellers)}, which buy it and sell fuel; and {firms[2][0]}, an airline, which burns it as jet fuel."},
        {"kind": "scope", "text": f"The crude India buys averaged {price}. Profit is each industry's as a whole."},
        {**_table("Listed companies in the businesses crude reaches", (("who", "Business"), ("names", "Largest listed companies"), ("how", "What a dearer barrel does"), ("np", f"Industry's profit, {quarter}, on a year earlier")), rows), "sources": pages},
        _brent_chart(m, series),
        {"kind": "points", "title": "How to read the list", "items": [
            {"claim": "The same price helps one side and hurts the other.", "meaning": "A producer is paid more for each barrel, while a buyer pays more for it."},
            *([refiners] if refiners else []),
            {"claim": "A buyer that can raise its own prices feels it less.", "meaning": "Look at whether its margin held after its costs rose."},
            {"claim": "One quarter's profit has other causes too.", "meaning": "The last column shows what happened in the industry, not how much of it came from crude."}], "sources": pages},
        {"kind": "nothold", "text": "This is a list by business, not a ranking: FinLit doesn't hold how much of each company's cost is crude."}],
        ["What is happening with crude oil prices, and which sectors does it affect?", "Explain crude oil prices to me as a beginner."])


def _crude_simply(m: _Made, p: _Page, up: bool, now: str, then: str, month: str, was: str, abroad: str, series: Dict[str, Any]) -> Dict[str, Any]:
    return m.close("crude-oil-simply", "Crude oil, simply", [
        {"kind": "verdict", "text": f"Crude oil is what petrol, diesel and jet fuel are made from. India buys most of it from abroad, so when the world price {'rises, many companies here pay more' if up else 'falls, many companies here pay less'} and a few that sell oil earn {'more' if up else 'less'}."},
        {"kind": "scope", "text": f"FinLit's Learn page of {D.day(p.as_of)}."}, _brent_chart(m, series),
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
def falls(rows: Any, most: int = 2, least: float = 15.0) -> List[Tuple[float, str, str]]:
    """The deepest falls of a daily series of closes [{d, c}] from a high to the low that followed, each (per cent, the high's month, the low's
    month), deepest first: one fall ends when the old high is passed."""
    out: List[Tuple[float, str, str]] = []
    top = low = None
    for r in [*(rows or []), None]:
        if r is not None and not isinstance(r.get("c"), (int, float)):
            continue
        if r is None or top is None or r["c"] >= top["c"]:
            if top is not None and low is not None:
                out.append(((1 - low["c"] / top["c"]) * 100, *(f"{D.MONTHS[int(str(x['d'])[5:7]) - 1]} {str(x['d'])[:4]}" for x in (top, low))))          # type: ignore[arg-type]
            top, low = r, None
        elif low is None or r["c"] < low["c"]:
            low = r
    return sorted((f for f in out if f[0] >= least), key=lambda f: -f[0])[:most]


def _small(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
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
    deep, wide = falls(series.get("small")), falls(series.get("nifty"), 1, 0)
    if deep:
        src = m.doc.source("FinLit index history, daily closes: Nifty Smallcap 250 and Nifty 50", link="/indices")

        def fell(cid: str, f: Tuple[float, str, str]) -> str:
            m.doc.cells[cid] = D.cell(round(f[0], 1), "pct", f"{f[1]} to {f[2]}", src)
            return f"{{{cid}}} between {f[1]} and {f[2]}"
        points.insert(2, {"claim": "Their falls have been deep.", "meaning": f"The small-company index lost {' and '.join(fell(f'deep{n}', f) for n, f in enumerate(deep))}" + (
            f"; the Nifty 50's deepest fall in the same years was {fell('deep.nifty', wide[0])}." if wide else ".")})
    return m.close("small-cap-risks", "Risks in small companies", [
        {"kind": "verdict", "text": "Two risks stand out in the figures: small companies cost more than large ones, at {pe.small} earnings against {pe.nifty} for the Nifty 50, and their prices swing more, so a fall can be deeper and take longer to undo."},
        {"kind": "scope", "text": f"The Nifty Smallcap 250 against the Nifty 50, to {end}. FinLit describes; it doesn't advise."},
        _table("Small companies beside the largest ones", (("name", "Measure"), ("small", "Nifty Smallcap 250"), ("nifty", "Nifty 50")), rows, "Total return counts dividends. The return a year is the yearly average."),
        {"kind": "points", "title": "What the risks are", "items": points[:5]},
        {"kind": "nothold", "text": "Two risks often named for small companies are not measured here: how easily their shares can be sold on a bad day, and how well each one is run and checked."}],
        ["What is a P/E ratio?", "What is volatility?"])


# ------------------------------------------------------------------------------------------------ a REIT beside a deposit
def _reit(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    if _INVIT.search(question):
        return _trusts(question, levels, series)
    m, p, rates = _Made(), _Page(REIT, levels), _Page(RATES, levels)
    p.said("what", r"must pay out most of its distributable cash")          # what line 1 rests on
    m.source(p)
    top = rates.said("faq", r"top of the range for deposits over one year rose to ([\d.]+%) from ([\d.]+%) a year earlier")
    on = rates.when(rates.said("changed", r"(\d{1,2} \w{3}) Repo rate")[1])
    now, then = m.cell(rates, "fd.now", top[1], on), m.cell(rates, "fd.then", top[2], f"a year before {on}")
    one = re.search(r"\b(?:Embassy|Mindspace|Brookfield|Nexus|Knowledge Realty)\b[\w ]{0,30}?(?= REITs?\b)", question)
    deposit = bool(re.search(r"\bdeposits?\b|\bfds?\b", question, re.I))
    who = f"the {one[0]} REIT" if one else "any REIT"
    safe = _Page(COVER, levels)
    cover = m.cell(safe, "cover", safe.said("faq", r"Up to (\u20b95 lakh) per depositor per bank")[1], f"rule as on {D.day(safe.as_of)}")
    return m.close("reit", "REITs", [
        {"kind": "verdict", "text": "A bank deposit fixes your interest and returns your money. A REIT owns rented buildings and pays you a share of the rent: that share can change, and so does the price of its units."
         if deposit else "A REIT owns buildings that earn rent, passes most of that cash to its unit holders, and trades on the exchanges like a share."},
        {"kind": "scope", "text": f"What a REIT is, from FinLit's Learn page of {D.day(p.as_of)}; deposit rates as on {on}."},
        {**_table("A REIT beside a bank fixed deposit", (("name", "Question"), ("reit", "REIT"), ("fd", "Fixed deposit")), [
            ("What you hold", "Units of a trust that owns rented property.", "Money lent to a bank for a set time."),
            ("What you are paid", "A share of the rent left after costs. It can go up or down.", "Interest agreed at the start."),
            ("What you get back", "The market price on the day you sell.", f"The money you put in. If the bank fails, up to {cover} for each person at each bank is insured, interest included."),
            ("What can go wrong", "Empty offices, lower rents, dearer loans, a lower unit price.", "Rates may rise after you have locked yours."),
            ("Who sets the rules", "SEBI", "RBI")]), "sources": [m.source(p), m.source(safe)]},
        {"kind": "points", "title": "How to compare the two yourself", "items": [
            {"claim": "Start from the deposit rate.", "meaning": f"The top rate for deposits over one year at major banks was {now} on {on}, against {then} a year earlier."},
            {"claim": "Then work out the REIT's payout.", "meaning": "Add up what it paid for each unit over a year, from its filings on the exchange, and divide by the unit's price on the day."},
            {"claim": "Add what happened to the unit's price.", "meaning": "A good payout can be undone by a lower price. A deposit has no such swing."},
            {"claim": "Compare them after tax.", "meaning": "A REIT's payout has parts that are taxed in different ways, while interest is added to your income."}], "sources": [m.source(rates), m.source(p)]},
        {"kind": "nothold", "text": f"FinLit doesn't hold payout figures for {who}, so the two are compared by how they work and not by what they paid."} if one or deposit else None],
        ["What is dividend yield?", "Where are bank deposit rates now?"])


ROADS = "A-B-services--transport-infrastructure--road-assets-toll-annuity-hybrid-annuity"
LINES = "A-B-power--power--power-transmission"


def _trusts(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    """REITs and InvITs side by side: what each owns, what it earns and how that reaches the unit holder."""
    m, p, roads, lines = _Made(), _Page(REIT, levels), _Page(ROADS, levels, "full"), _Page(LINES, levels, "full")
    p.said("what", r"must pay out most of its distributable cash")
    roads.said("gloss", r"A trust that owns infrastructure such as roads, raises money by issuing units and pays out their cash flow")
    lines.said("overview", r"two listed infrastructure trusts, IndiGrid and the Power Grid InvIT, own operating lines")
    held = roads.said("faq", r"NHAI alone had moved ([\d,]+) km into its InvIT, raising \u20b9([\d,]+) Cr, .{0,120}? by (FY\d\d)")
    km, raised = m.cell(roads, "km", held[1], f"till {held[3]}"), m.cell(roads, "raised", f"\u20b9{held[2]} Cr", f"till {held[3]}")
    both = [m.source(p), m.source(roads)]
    return m.close("invit", "REITs and InvITs", [
        {"kind": "verdict", "text": "Both are trusts that own things which earn steady money, and pass most of that cash to the people who hold their units. A REIT owns rented buildings; an InvIT owns roads, power lines and other infrastructure."},
        {"kind": "scope", "text": f"What the two are, from FinLit's Learn pages of {D.day(p.as_of)} and {D.day(roads.as_of)}. FinLit describes; it doesn't advise."},
        {**_table("A REIT beside an InvIT", (("name", "Question"), ("reit", "REIT"), ("invit", "InvIT")), [
            ("What it owns", "Mostly finished offices and malls that are rented out.", "Roads, power lines and similar assets already in use."),
            ("Where the money comes from", "Rent from tenants.", "Tolls, or fixed charges for using the lines."),
            ("What can lower it", "Empty space, lower rents, dearer loans.", "Less traffic, dearer loans, or a contract that ends."),
            ("How long it lasts", "A building can be let again and again.", "Many roads are held for a set number of years, then go back to the government."),
            ("Who sets the rules", "SEBI", "SEBI")]), "sources": both},
        {"kind": "points", "title": "How they pay you", "items": [
            {"claim": "You are paid for each unit you hold.", "meaning": "The trust collects its income, pays its costs and loan interest, and shares out most of what is left, usually every few months."},
            {"claim": "The payment has parts.", "meaning": "It can be interest, dividend and a return of your own money. Each part is taxed in its own way, and the trust says how much of each it paid."},
            {"claim": "Money returned to you is not income earned.", "meaning": "An asset with a set life is worth less as its end comes near, so part of a high payout can be your own money coming back."},
            {"claim": "The unit's price moves too.", "meaning": "Units trade on the exchanges like shares. When interest rates rise, steady payouts look less attractive and prices often slip."}], "sources": both},
        {"kind": "points", "title": "InvITs in India", "items": [
            {"claim": "Most finished toll roads now sit in InvITs.", "meaning": f"The national highways authority (NHAI) alone had moved {km} km of roads into its own trust till {held[3]}, and raised {raised} from it.", "source": m.source(roads)},
            {"claim": "IndiGrid and the Power Grid InvIT own power lines.", "meaning": "Both are listed on the exchanges.", "source": m.source(lines)}]},
        {"kind": "nothold", "text": "FinLit doesn't hold what each trust paid for a unit, so it can't show their payouts side by side."}],
        ["What is a REIT, and how is it different from a bank deposit?", "What is dividend yield?"])


# ------------------------------------------------------------------------------------------------ why IT shares moved
def _it(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    """FinLit's report holds a year's moves, not a quarter's, and gives no reason for either: line 1 says so with what is held; the points are
    what the companies' own results show, never a cause."""
    m, p = _Made(), _Page(IT, levels, "full")
    moved = p.said("key", r"(\d+) of the (\d+) companies worth \u20b9100 Cr or more with a one-year price record rose over the year and (\d+) fell; the median move was ([+\u2212]?[\d.]+) ?%")
    slow = p.said("key", r"In constant currency the four largest grew between ([\d.]+%) \([^)]*\) and ([\d.]+%) \([^)]*\) in (\w{3}\u2013\w{3} \d{4})")
    thin = p.said("key", r"combined operating margin was ([\d.]+%) in (\w{3}\u2013\w{3} \d{4}) against ([\d.]+%) a year earlier")
    grew = p.said("key", r"Cr of revenue in \w{3}\u2013\w{3} \d{4}, up ([\d.]+%) on a year earlier")
    up, whole, down, mid = moved[1], moved[2], moved[3], moved[4]
    fell = mid.startswith(D.MINUS)
    if not fell or int(down) <= int(up):
        raise _Gone("the year's move turned: the words below are for a fall")
    year = f"the year to {D.day(p.as_of)}"
    many, of, by = m.cell(p, "fell", down, year), m.cell(p, "of", whole, year), m.cell(p, "mid", mid.lstrip(D.MINUS) + "%", year)
    lo, hi = m.cell(p, "slow.lo", slow[1], slow[3]), m.cell(p, "slow.hi", slow[2], slow[3])
    now, was = m.cell(p, "opm.now", thin[1], thin[2]), m.cell(p, "opm.then", thin[3], f"a year before {thin[2]}")
    sales = m.cell(p, "sales", grew[1], slow[3])
    points = [{"claim": "The largest companies are growing slowly.", "meaning": f"Without the change in the rupee, the four largest grew between {lo} and {hi} in {slow[3]}."},
              {"claim": "The weaker rupee makes sales look better.", "meaning": f"They are paid mostly in dollars. In rupees the group's sales rose {sales} in the same quarter."},
              {"claim": f"They kept {'less' if _number(thin[1]) < _number(thin[3]) else 'more'} of each rupee of sales.", "meaning": f"The operating margin was {now} in {thin[2]}, against {was} a year earlier."},
              {"claim": "AI cuts both ways.", "meaning": "It brings new projects, and it lets clients ask for routine work at a lower price."}]
    span = re.search(r"\b(?:last|past) (\w+ (?:days?|weeks?|months?|quarters?))\b", question, re.I)
    moved_by, index = "", sorted(M._levels({"rows": series.get("it")}).items())
    kind, n = M.asked_span(question)
    at = M._start(index, kind, n) if span and "year" not in span[1] and len(index) > 2 else None
    if at is not None and abs((date.fromisoformat(str(p.as_of)[:10]) - date.fromisoformat(index[-1][0])).days) <= 31:          # the time asked, on FinLit's own closes: both dates and both levels
        src = m.doc.source("FinLit index page: Nifty IT, daily closes", link="/indices/NIFIT")
        days = f"{D.day(index[at][0])} to {D.day(index[-1][0])}"
        m.doc.put("ix.then", D.cell(index[at][1], "count", D.day(index[at][0]), src))
        m.doc.put("ix.now", D.cell(index[-1][1], "count", D.day(index[-1][0]), src))
        chg = m.doc.cells[m.doc.put("ix.chg", D.derive("growth", "the change in percent", ["ix.now", "ix.then"], m.doc.cells, "pct", days, signed=True))]
        m.doc.put("ix.by", D.derive("size", "the size of the change", ["ix.chg"], m.doc.cells, "pct", days))
        moved_by = f"The Nifty IT index {'rose' if chg['value'] > 0 else 'fell'} {{ix.by}} from {D.day(index[at][0])} to {D.day(index[-1][0])}. "
        ago = M._start(index, "months", 12)
        first = date.fromisoformat(index[ago][0]) if ago is not None else None
        if first and abs((date.fromisoformat(index[-1][0]) - first).days - 365) <= 7:          # a rise of three months inside a year that is still down, or the other way round
            m.doc.put("ix.year", D.cell(index[ago][1], "count", D.day(index[ago][0]), src))
            whole_ = m.doc.cells[m.doc.put("ix.ychg", D.derive("growth", "the change in percent", ["ix.now", "ix.year"], m.doc.cells, "pct", f"{D.day(index[ago][0])} to {D.day(index[-1][0])}", signed=True))]
            m.doc.put("ix.yby", D.derive("size", "the size of the change", ["ix.ychg"], m.doc.cells, "pct", whole_["period"]))
            way = "below" if whole_["value"] < 0 else "above"
            same = (whole_["value"] < 0) == (chg["value"] < 0)
            moved_by = moved_by.rstrip(". ") + (f", and is {{ix.yby}} {way} a year earlier. " if same else f", but is still {{ix.yby}} {way} a year earlier. ")
    gap = "no move for the last " + span[1].lower() if span and "year" not in span[1] else "no move for a shorter time"
    return m.close("it-shares", "IT shares", [
        {"kind": "verdict", "text": f"{moved_by}Over {year}, {many} of {of} Indian IT shares fell. {'Growth at the largest companies was slow; ' if 'a year earlier' not in moved_by else ''}FinLit's reports don't say what moved the shares." if moved_by else
         f"Most Indian IT shares fell over {year}: {many} of {of}, the middle one by {by}. Growth at the largest companies was slow and margins were slightly {'thinner' if _number(thin[1]) < _number(thin[3]) else 'wider'}; FinLit's reports don't say which of these moved the shares."},
        {"kind": "scope", "text": f"Listed software and consulting companies large enough to compare; prices to {D.day(p.as_of)}."},
        *_four_drawn(m, p, year),
        {"kind": "points", "title": "What their results show", "items": points},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "Growth without the rupee's effect, at the largest companies.", "why": "It shows whether clients are buying more work."},
                                                                   {"measure": "What each company says it expects for the year.", "why": "A change there is the company's own view of demand."}]},
        {"kind": "nothold", "text": ("FinLit holds" if moved_by else f"FinLit's report holds {gap}, and") + " no study of what moved the shares. The points above are facts from the same period, not causes."}],
        ["What is operating margin?", "What is constant currency growth?"])


_LARGEST_IT = (("Tata Consultancy Services", "TCS"), ("Infosys", "INFY"), ("HCL Technologies", "HCLTECH"), ("Wipro", "WIPRO"))


def _ways(values: Sequence[float], year: str) -> str:
    down = sum(v < 0 for v in values)
    if down in (0, len(values)):
        return f"The share prices of all {F.NUMBERS[len(values)]} of the largest companies {'fell' if down else 'rose'} over {year}"
    return f"Over {year}, {F.NUMBERS[down]} of the {F.NUMBERS[len(values)]} largest companies' share prices fell"


def _four_drawn(m: _Made, p: _Page, year: str) -> List[Dict[str, Any]]:
    """The four largest companies' share prices over the year as bars, then the table with their results."""
    table = _four(m, p, year)
    if not table:
        return []
    held = [(r["cells"]["name"]["text"], m.doc.cells[r["cells"]["price"]["cell"]]) for r in table["rows"]]
    held.sort(key=lambda h: _number(str(h[1]["value"])) * (-1 if str(h[1]["value"]).startswith(D.MINUS) else 1))
    values = [_number(str(c["value"])) * (-1 if str(c["value"]).startswith(D.MINUS) and _number(str(c["value"])) > 0 else 1) for _, c in held]
    return [{"kind": "chart", "form": "bar", "unit": "pct", "title": _ways(values, year), "x": [n for n, _ in held], "series": [{"name": "Share price, one year", "values": values}],
             "source": held[0][1]["source"]}, table]


def _four(m: _Made, p: _Page, year: str) -> Optional[Dict[str, Any]]:
    """The four largest side by side, from the report's company snapshots; None where the plan doesn't open them or one no longer reads so."""
    text, rows = _text(p.body.get("cos", "")), []
    for name, sym in _LARGEST_IT:
        at = re.search(rf"(?:^|Open the company report ){re.escape(name)}(?: \([^)]*\))? .*?(?=Open the company report|$)", text) or re.search(rf"\b{re.escape(name)} .*?(?=Open the company report|$)", text)
        part = at[0] if at else ""
        cc = re.search(r"[Ii]n constant currency it grew ([\d.]+%)|\bgrew ([\d.]+%) in constant currency", part)
        rupee = re.search(r"In (\w{3}\u2013\w{3} \d{4}) its revenue was \u20b9[\d,]+ Cr \(([+\u2212][\d.]+%) on a year earlier\), its operating margin ([\d.]+%)", part)
        price = re.search(r"its share price moved ([+\u2212][\d.]+) ?% over the year", part)
        if not (cc and rupee and price):
            return None
        k = sym.lower()
        rows.append((name, m.cell(p, f"{k}.price", price[1] + "%", year), m.cell(p, f"{k}.cc", cc[1] or cc[2], rupee[1]), m.cell(p, f"{k}.rev", rupee[2], rupee[1]), m.cell(p, f"{k}.opm", rupee[3], rupee[1])))
        m.links[name] = f"/stocks/{sym}"
    when = m.doc.cells["tcs.cc"]["period"]
    return _table(f"The four largest: the share price over the year, and results for {when}", (("name", "Company"), ("price", "Share price, one year"), ("cc", "Growth without the rupee's effect"), ("rev", "Growth in rupees"), ("opm", "Operating margin")), rows)


# ------------------------------------------------------------------------------------------------ GST on cars and two-wheelers
def _gst(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    m, p, two = _Made(), _Page(AUTO, levels, "full"), _Page(WHEELERS, levels, "full")
    cut = p.said("overview", r"GST on small cars and two-wheelers up to 350cc fell to (\d+%) from (\d{1,2} \w{3} \d{4}), and registrations have since set records")
    sold = p.said("key", r"([\d.]+ lakh) two-wheelers were registered in (\w{3} \d{4}), up ([\d.]+%) and an all-time monthly record; cars and SUVs ([\d.]+ lakh), up ([\d.]+%)")
    part = two.said("key", r"companies with (\w{3}\u2013\w{3} \d{4}) results rose ([\d.]+%) to \u20b9[\d,]+ Cr on a year earlier and net profit attributable to shareholders ([\d.]+%)")
    thin = p.said("key", r"Hyundai Motor India's operating margin was ([\d.]+%) in (\w{3}\u2013\w{3} \d{4}) against ([\d.]+%) a year earlier; Maruti Suzuki's ([\d.]+%) against ([\d.]+%)")
    rate = m.cell(p, "gst.small", cut[1], f"since {cut[2]}")
    big = re.search(r"larger cars and bikes pay (\d+%)", _text(p.body.get("policy", "")))
    bikes, cars = m.cell(p, "bikes", sold[1], sold[2]), m.cell(p, "cars", sold[4], sold[2])
    up2, up4 = m.cell(p, "bikes.chg", sold[3], sold[2]), m.cell(p, "cars.chg", sold[5], sold[2])
    rev2, np2 = m.cell(two, "rev.bikes", part[2], part[1]), m.cell(two, "np.bikes", part[3], part[1])
    ago = f"a year before {thin[2]}"
    hy, hy0, ma, ma0 = m.cell(p, "hyundai.now", thin[1], thin[2]), m.cell(p, "hyundai.then", thin[3], ago), m.cell(p, "maruti.now", thin[4], thin[2]), m.cell(p, "maruti.then", thin[5], ago)
    if _number(thin[1]) >= _number(thin[3]) or _number(thin[4]) >= _number(thin[5]):
        raise _Gone("carmakers' margins no longer fell")
    mm = next((x for x in (W.company_words("M&M", levels).get("said") or []) if x["quarters"] == [thin[2]] and re.search(r"margin of ([\d.]+%).*against ([\d.]+%) a year earlier", x["text"])), None)
    third = re.search(r"margin of ([\d.]+%).*against ([\d.]+%) a year earlier", mm["text"]) if mm else None
    makers = [("Maruti Suzuki", ma, ma0), ("Hyundai Motor India", hy, hy0)]
    if mm and third and _number(third[1]) < _number(third[2]):
        src = W.sourced(m.doc, mm)
        for cid, v, when in (("mahindra.now", third[1], thin[2]), ("mahindra.then", third[2], ago)):
            m.doc.cells[cid] = D.cell(v, "text", when, src)
        makers.append(("Mahindra & Mahindra", "{mahindra.now}", "{mahindra.then}"))
    engine = m.cell(p, "engine", "350cc", f"since {cut[2]}")
    points = [{"claim": "Registrations have set records since.", "meaning": f"{bikes} two-wheelers were registered in {sold[2]}, {up2} more than a year earlier, and {cars} cars and SUVs, {up4} more."},
              {"claim": "Makers of two-wheelers sold and earned more.", "meaning": f"In {part[1]} their sales rose {rev2} and their profit {np2}, with three-wheeler makers counted in."},
              {"claim": "Carmakers kept less of what they sold.", "meaning": f"In {thin[2]} the margin was lower than a year earlier at {" and ".join(", ".join(x[0] for x in makers).rsplit(", ", 1))}."},
              {"claim": "How much of this is the tax cut is not held.", "meaning": "Festive buying and rural incomes helped sales too, and FinLit's reports don't separate them."}]
    if big:
        points.insert(0, {"claim": "Larger models pay a higher rate.", "meaning": f"Bigger cars and bikes pay {m.cell(p, 'gst.big', big[1], f'since {cut[2]}')}, so the cut reaches makers of small cars and commuter bikes most."})
    return m.close("gst-vehicles", "GST on cars and two-wheelers", [
        {"kind": "verdict", "text": f"The last change FinLit holds is the cut of {cut[2]}: GST on small cars, and on two-wheelers with engines up to {engine}, fell to {rate}. Two-wheeler makers earned more, while Maruti Suzuki's and Hyundai's margins narrowed."},
        {"kind": "scope", "text": f"FinLit's reports on automobiles, {D.day(p.as_of)} and {D.day(two.as_of)}."},
        *_rates(m, levels, rate, cut[2], big),
        _table("How much of each rupee of sales these carmakers kept", (("name", "Company"), ("now", f"Operating margin, {thin[2]}"), ("then", "A year earlier")), makers),
        {"kind": "points", "title": "What has happened since", "items": points},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "Monthly registrations against months that already had the lower rate.", "why": "The first year's comparison was with dearer months."},
                                                                   {"measure": "Carmakers' operating margins.", "why": "They show whether higher sales turn into profit."}]}],
        ["How were Maruti Suzuki's latest results?", "What is operating margin?"])


def _rates(m: _Made, levels: Sequence[str], rate: str, day: str, big: Any) -> List[Dict[str, Any]]:
    """The rates before and since, where the sector report, which holds the old one, is open to the member."""
    s = _Page(AUTOS, levels, "full")
    hit = re.search(r"GST of (\d+%), down from (\d+%); larger cars and bikes carry (\d+%)", _text(s.body.get("drivers", "")))
    if not hit or not big or hit[1] != m.doc.cells["gst.small"]["display"] or hit[3] != big[1]:
        return []
    return [_table("GST on vehicles", (("what", "Vehicle"), ("then", f"Before {day}"), ("now", "Since")), [
        ("Small cars, and two-wheelers with smaller engines", m.cell(s, "gst.was", hit[2], f"before {day}"), rate), ("Larger cars and bikes", "", "{gst.big}")])]


# ------------------------------------------------------------------------------------------------ rural demand
RURAL = (("HINDUNILVR", "Hindustan Unilever"), ("ITC", "ITC"), ("NESTLEIND", "Nestle India"), ("BRITANNIA", "Britannia Industries"), ("DABUR", "Dabur India"), ("MARICO", "Marico"),
         ("GODREJCP", "Godrej Consumer Products"), ("COLPAL", "Colgate-Palmolive (India)"))


def rural(calls: Dict[str, Any], levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """What management said of rural demand in the newest call FinLit has read of each company: the transcript's own words, checked on their page
    (the check of pagecards.call_lines). `calls`: {symbol: pagecards.last_call's reply}. None when no call was read; when calls were read and none
    speaks of it, line 1 says so. Never an old call beside a new one: only those filed within a quarter of the newest."""
    from .articles import _norm
    held = {s: c for s, c in calls.items() if c and D.day(str(c.get("filed"))[:10]) and str(c.get("link") or "").startswith("https://")}
    if not held:
        return None
    newest = max(date.fromisoformat(str(c["filed"])[:10]) for c in held.values())
    held = {s: c for s, c in held.items() if (newest - date.fromisoformat(str(c["filed"])[:10])).days <= 92}
    m, items, who, quiet, named = _Made(), [], [], [], dict(RURAL)
    for sym, name in RURAL:
        c = held.get(sym)
        if c is None:
            continue
        pages = [_norm(str(t or "")) for t in c.get("pages") or []]
        found = None
        for x in [x for pts in ((c.get("article") or {}).get("sections") or {}).values() for x in pts or [] if isinstance(x, dict)]:
            quote, page = " ".join(str(x.get("quote") or "").split()).strip(' "\u201c\u201d'), str(x.get("page") or "")
            if re.search(r"\brural\b", quote, re.I) and len(quote.split()) >= 5 and page.isdigit() and 0 < int(page) <= len(pages) and _norm(quote) in pages[int(page) - 1]:
                found = (quote, int(page))
                break
        if found is None:
            quiet.append(name)
        elif len(items) < 3:
            day = str(c["filed"])[:10]
            who.append(name)
            items.append({"text": found[0], "speaker": f"{name}, earnings call; transcript filed {D.day(day)}, page {found[1]}",
                          "source": m.doc.source(f"{name}: call transcript", date=day, page=found[1], link=c["link"])})
    read = [named[s] for s, _ in RURAL if s in held]
    if items:
        lead = f"{', '.join(who[:-1]) + ' and ' + who[-1] if len(who) > 1 else who[0]} spoke of rural demand in the latest call{'s' if len(who) > 1 else ''} FinLit has read. {'Their' if len(who) > 1 else 'Its'} own words are below, with the page."
    else:
        lead = "The latest calls FinLit has read of these companies hold no remark on rural demand that it could check on the page, so there is nothing to quote."
        for s in list(held)[:3]:
            m.doc.source(f"{named[s]}: call transcript", date=str(held[s]["filed"])[:10], link=held[s]["link"])
    return m.close("rural-demand", "Rural demand", [
        {"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"Calls read: {', '.join(read)}."},
        {"kind": "quote", "title": "What they said", "items": items} if items else None,
        {"kind": "howtoread", "title": "How to read a remark on rural demand", "text": "Look for growth in volume, not in sales: prices can lift sales while people buy less. Then see whether villages grew faster than cities, and for how many quarters in a row."},
        {"kind": "nothold", "text": f"The points FinLit has read from {', '.join(quiet)} say nothing on rural demand; the full transcript may." if quiet and items else "FinLit holds no official series for what villages spend."}],
        ["How were Hindustan Unilever's latest results?", "How were ITC's latest results?"])


# ------------------------------------------------------------------------------------------------ who owns the banks
LARGE_BANKS = (("HDFCBANK", "HDFC Bank"), ("ICICIBANK", "ICICI Bank"), ("KOTAKBANK", "Kotak Mahindra Bank"), ("AXISBANK", "Axis Bank"), ("INDUSINDBK", "IndusInd Bank"))
MOVED_HEADS = 5.0                  # points: a kind of holder that leaps this much in one quarter and goes back in the next was filed under another head


def leapt(own: Any) -> Optional[float]:
    """How far a kind of holder moved in the newest quarter alone, in points, when that is so much that a sale can't yet be told from a change of heads."""
    periods, series = (own or {}).get("periods") or [], (own or {}).get("series") or {}
    moves = [abs(b - a) for v in series.values() if isinstance(v, list) and len(v) == len(periods) >= 2 for a, b in [(F.B._num(v[-2]), F.B._num(v[-1]))] if a is not None and b is not None]
    return round(max(moves), 2) if moves and round(max(moves), 2) >= MOVED_HEADS else None


def refiled(own: Any) -> str:
    """The quarter, in the last year, whose filing put holders under another head (they leapt, and went back in the next filing); '' when none did."""
    periods, series = (own or {}).get("periods") or [], (own or {}).get("series") or {}
    for i in range(max(1, len(periods) - 4), len(periods) - 1):
        for v in series.values():
            a, b, c = (F.B._num(x) for x in v[i - 1:i + 2]) if isinstance(v, list) and len(v) == len(periods) else (None, None, None)
            if a is not None and b is not None and c is not None and abs(b - a) >= MOVED_HEADS and abs(c - b) >= MOVED_HEADS and (b - a) * (c - b) < 0:
                return str(periods[i])
    return ""


def _each_bank(m: _Made, held: Any, day: str) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], str]:
    """The large banks one by one from their own shareholding filings of the same quarter: the table, its points and the opening's sentence on the largest fall."""
    now, rows, same, odd = " ".join(day.split()[1:]), [], [], []          # type: ignore[var-annotated]
    for sym, name in LARGE_BANKS:
        own = (held or {}).get(sym) or {}
        periods, series = own.get("periods") or [], own.get("series") or {}
        if len(periods) < 5 or periods[-1] != now or periods[-5] != f"{now[:3]} {int(now[-4:]) - 1}":
            continue
        got = {k: (F.B._num(v[-1]), F.B._num(v[-5])) for k in ("fii", "dii") for v in [series.get(k)] if isinstance(v, list) and len(v) == len(periods)}
        if len(got) < 2 or any(x is None for v in got.values() for x in v):
            continue
        src, k, moved = m.doc.source(f"FinLit company report, ownership, {name}, {now}", link=f"/stocks/{sym}#ownership"), sym.lower(), refiled(own)
        jump = None if moved else leapt(own)
        m.links[name] = f"/stocks/{sym}"
        row = [name]
        for head, (a, b) in got.items():
            m.doc.put(f"{k}.{head}", D.cell(round(float(a), 2), "pct2", day, src))                                  # type: ignore[arg-type]
            row.append(f"{{{k}.{head}}}")
            if moved or jump:
                row.append({"blank": "not like for like"})
            else:
                m.doc.put(f"{k}.{head}.then", D.cell(round(float(b), 2), "pct2", periods[-5], src))                  # type: ignore[arg-type]
                m.doc.put(f"{k}.{head}.chg", D.derive("difference", "the share now less the share a year earlier", [f"{k}.{head}", f"{k}.{head}.then"], m.doc.cells, "pts2", f"the year to {day}", signed=True))
                row.append(f"{{{k}.{head}.chg}}")
        rows.append(row)
        if moved:
            odd.append(f"{F.whose(name)} {moved} filing put some holders under other heads, so its year is not compared.")
        elif jump:
            m.doc.put(f"{k}.leap", D.cell(jump, "pts2", f"the quarter to {day}", src))
            odd.append(f"{F.whose(name)} holders moved by {{{k}.leap}} points in one quarter. FinLit can't yet tell a sale from a change of heads, so its year is not compared.")
        else:
            same.append((name, k, float(got["fii"][0]) - float(got["fii"][1]), float(got["dii"][0]) - float(got["dii"][1])))          # type: ignore[arg-type]
    if len(rows) < 2:
        return None, [], ""
    note = " ".join(odd)
    table = _table("Five large private banks, one by one" if len(rows) == len(LARGE_BANKS) else "Large private banks, one by one",
                   (("name", "Bank"), ("f", "Foreign investors"), ("fc", "Foreign: change in points"), ("d", "Indian institutions"), ("dc", "Indian: change in points")), rows, note)
    points: List[Dict[str, Any]] = []
    if len(same) >= 2 and all(f < 0 < d for _, _, f, d in same):
        count = {2: "both", 3: "all three", 4: "all four", 5: "all five"}[len(same)]
        points.append({"claim": f"Foreign investors hold less and Indian institutions more in {count} {'large banks' if not odd else 'that can be compared'}.",
                       "meaning": f"They are {', '.join(n for n, *_ in same[:-1])} and {same[-1][0]}. The filings show who held the shares, not why."})
    low = min(same, key=lambda s: s[2]) if same else None
    return table, points, f"the largest of those shown at {low[0]}: from {{{low[1]}.fii.then}} to {{{low[1]}.fii}}." if low and low[2] < 0 else ""


def _owners(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    """The stakes stand in the reports' paid part: without it there is no document."""
    m, rows = _Made(), []                                  # type: ignore[var-annotated]
    a, b, c = (_Page(i, levels, "full") for i in (BANKS, PRIVATE, STATE_BANKS))
    one = a.said("val", r"foreign institutions owned ([\d.]+%) of the group on (\d{1,2} \w{3} \d{4}), ([\d.]+) points less than a year earlier; domestic institutions owned ([\d.]+%), up ([\d.]+) points")
    two = b.said("val", r"foreign institutions owned ([\d.]+%) of the group at (\d{1,2} \w{3} \d{4}), down ([\d.]+) points in a year, domestic institutions ([\d.]+%), up ([\d.]+) points")
    six = c.said("val", r"foreign institutions owned ([\d.]+%) of the \d+ banks at (\d{1,2} \w{3} \d{4}), up ([\d.]+) points in a year, domestic institutions ([\d.]+%) \(down ([\d.]+) points\)")
    if len({one[2], two[2], six[2]}) != 1:
        raise _Gone("three dates")
    day = one[2]
    for n, (name, p, hit, f, d) in enumerate((("All listed banks", a, one, D.MINUS, "+"), ("Private banks", b, two, D.MINUS, "+"), ("State-owned banks", c, six, "+", D.MINUS))):
        rows.append((name, m.cell(p, f"f{n}", hit[1], day), m.cell(p, f"f{n}.chg", f + hit[3], f"the year to {day}"), m.cell(p, f"d{n}", hit[4], day), m.cell(p, f"d{n}.chg", d + hit[5], f"the year to {day}")))
    each, more, fell = _each_bank(m, series.get("banks"), day)
    fall = f"The fall was in private banks, {fell}" if fell else "The fall was in private banks; in state-owned banks foreign investors' share rose."
    return m.close("bank-owners", "Who owns the banks", [
        {"kind": "verdict", "text": "Foreign investors' share of India's listed banks slipped to {f0} over the year, while that of Indian institutions, which include mutual funds, rose to {d0}. " + fall},
        {"kind": "scope", "text": f"Shares held at {day}, weighted by each bank's value, against a year earlier."},
        _table("Who holds the banks", (("name", "Banks"), ("f", "Foreign investors"), ("fc", "Foreign: change in points"), ("d", "Indian institutions"), ("dc", "Indian: change in points")), rows),
        each,
        {"kind": "points", "title": "How to read it", "items": [
            *more,
            {"claim": "A share can fall without selling.", "meaning": "These are parts of the whole, so a price move or new shares can shift them too."},
            {"claim": "In state-owned banks the government holds most.", "meaning": "That leaves less for either group, so small changes there matter more than they look."},
            {"claim": "Mutual funds are not shown apart.", "meaning": "They are counted with insurers and other Indian institutions here."}]},
        {"kind": "nothold", "text": "FinLit doesn't hold the money that flowed into or out of bank shares alone: NSDL reports foreign investors' "    # the sweep (28 Dec 2026)
                                    "flows for financial services as a whole each fortnight (finlitventures.com/fii-dii), and mutual funds' flows are not published "
                                    "by sector."}],
        ["Who owns HDFC Bank?", "What is a foreign institutional investor?"])


# ------------------------------------------------------------------------------------------------ promoters pledging and selling
_DEEDS = {"pledge": "Pledged shares for a loan", "invocation": "The lender took pledged shares", "pledge_release": "Got pledged shares back", "sale": "Sold shares"}
CASES = (("invocation", 2), ("pledge", 2), ("pledge_release", 1), ("sale", 3))          # how many of each a table shows, the largest first
RECENT_DAYS = 180


def _cases(rows: Any) -> List[Dict[str, Any]]:
    """The promoters' largest pledges, releases, takings and sales among the newest filings, one a company and kind, newest first."""
    seen: Dict[Tuple[str, str], Dict[str, Any]] = {}
    last = max((str(r.get("filed") or "") for r in rows or [] if isinstance(r, dict)), default="")
    for r in rows or []:
        if not isinstance(r, dict) or not r.get("promoter") or r.get("how") not in _DEEDS or not (r.get("company") and r.get("symbol")) or r["how"] == "sale" and r.get("direction") != "disposed":
            continue
        day = str(r.get("tradeTo") or r.get("tradeFrom") or r.get("filed") or "")[:10]
        before, after = F.B._num(r.get("beforePct")), F.B._num(r.get("afterPct"))
        part = F.B._num(r.get("changePct")) or (abs(before - after) if before is not None and after is not None else None)
        try:
            old = (date.fromisoformat(last[:10]) - date.fromisoformat(day)).days
        except ValueError:
            continue
        if not part or round(part, 2) <= 0 or part > 100 or not 0 <= old <= RECENT_DAYS:
            continue
        one = {"sym": str(r["symbol"]), "name": str(r["company"]), "how": r["how"], "day": day, "part": round(part, 2), "left": after if r["how"] == "sale" else None, "filed": str(r.get("filed") or day)[:10], "link": r.get("link")}
        k = (one["sym"], one["how"])
        if k not in seen or seen[k]["part"] < one["part"]:
            seen[k] = one
    out = [c for how, n in CASES for c in sorted((c for c in seen.values() if c["how"] == how), key=lambda c: -c["part"])[:n]]
    return sorted(out, key=lambda c: c["day"], reverse=True)


def _short_company(name: str) -> str:
    return re.sub(r",? (?:Limited|Ltd\.?)$", "", " ".join(name.split()), flags=re.I)


def _pledge(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    """What each tells an investor, in FinLit's Glossary's sense, and the newest cases from the filings FinLit has read."""
    m, filed = _Made(), series.get("filed")
    m.doc.source("FinLit Glossary: Promoter holding and promoter pledge", link="/glossary#promoter-holding-and-promoter-pledge")
    cases, rows = _cases(filed), []
    for n, c in enumerate(cases):
        name = _short_company(c["name"])
        src = m.doc.source(f"{name}: promoter filing with the exchange", date=c["filed"], link=c["link"] or f"/stocks/{c['sym']}")
        m.links[name] = f"/stocks/{c['sym']}"
        m.doc.put(f"c{n}.part", D.cell(c["part"], "pct2", D.day(c["day"]), src))
        if c["left"] is not None:
            m.doc.put(f"c{n}.left", D.cell(round(c["left"], 2), "pct2", D.day(c["day"]), src))
        rows.append((D.day(c["day"]), name, _DEEDS[c["how"]], f"{{c{n}.part}}", f"{{c{n}.left}}" if c["left"] is not None else "\u2014"))
    table = _table("Recent cases, from the filings", (("day", "Date"), ("name", "Company"), ("what", "What the promoter did"), ("part", "Part of the company"), ("left", "That holder's share after a sale")), rows,
                   "The largest of each kind among the newest insider filings FinLit has read.") if rows else None
    kinds = {c["how"] for c in cases}
    missing = "FinLit could not read the promoters' filings just now, so no recent case is shown." if not isinstance(filed, list) else \
        "FinLit has read no recent promoter pledge or sale whose size the filing gives." if not kinds else \
        "None of the newest filings FinLit has read is a promoter's pledge, so the cases are sales." if kinds == {"sale"} else \
        "FinLit has read no recent promoter sale whose size the filing gives." if "sale" not in kinds else \
        "The filings give who, how much and when. They don't give the reason."
    return m.close("promoter-pledges", "Promoter pledging and selling", [
        {"kind": "verdict", "text": "A pledge tells you the promoters have borrowed against their own shares. A sale tells you they own less of the company than before. Neither tells you the reason: the size, and whether it keeps happening, say more."},
        {"kind": "scope", "text": "The dates and sizes are as the promoters filed them with the exchange."} if rows else None,
        {"kind": "points", "title": "What each one tells you", "items": [
            {"claim": "A pledge adds a risk to the share price.", "meaning": "The promoters still own the shares. If the price falls far, the lender can sell them, which can push it down further."},
            {"claim": "When a lender takes the shares, the loan has gone wrong.", "meaning": "This is called invocation. It usually follows a missed payment, and the promoters' share of the company falls."},
            {"claim": "A sale cuts the promoters' own stake in the business.", "meaning": "A small sale by a promoter who still holds half the company is not the same as one who sells most of it."}]},
        table,
        {"kind": "howtoread", "title": "What to check in a company", "text": "Look at how much of the promoters' own shares is pledged, whether that part is rising or falling over the quarters, and how much of the company they still hold."},
        {"kind": "nothold", "text": missing}],
        ["What is promoter holding?", "What is a block deal?"])


# ------------------------------------------------------------------------------------------------ sending money abroad
def _abroad(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    m, p = _Made(), _Page(ABROAD, levels)
    top = m.cell(p, "limit", p.tile("Yearly limit")[1], f"rule as on {D.day(p.as_of)}")
    back = m.cell(p, "back", p.tile("Unspent money back")[1], f"rule as on {D.day(p.as_of)}")
    p.said("what", r"every resident individual, including a minor")
    rbi = p.said("changed", r"(\d{1,2} [A-Z][a-z]{2} \d{4})\s*RBI updated its Liberalised Remittance Scheme")[1]
    p.said("rules", r"PAN Required for remittances under the scheme")
    p.said("rules", r"Not allowed Margin or margin calls to overseas exchanges")
    p.said("rules", r"Family pooling Allowed if each member complies")
    p.said("tcs", r"collected by the bank when it sends the money and counts towards the remitter's income tax")
    p.said("tcs", r"they are not on this page yet")         # the day the rates are there, this answer steps back until it gives them
    src = m.source(p)
    tax = bool(re.search(r"\bTCS\b|\btax", question, re.I))
    return m.close("sending-money-abroad", "Sending money abroad", [
        {"kind": "verdict", "text": f"FinLit doesn't hold this year's rates of tax collected at source (TCS) on money sent abroad. Under the RBI's Liberalised Remittance Scheme (LRS), a resident individual may send up to {top} abroad in each financial year."
         if tax and not re.search(r"\bhow much can\b|\blimits?\b|\bcap\b|\bmaximum\b", question, re.I) else f"A resident individual may send up to {top} abroad in each financial year, April to March, under the RBI's Liberalised Remittance Scheme (LRS)." +
         (" FinLit doesn't hold this year's rates of tax collected at source (TCS)." if tax else "")},
        {"kind": "scope", "text": f"The scheme's rules, from the RBI's own questions and answers, last updated on {rbi} and read on {D.day(p.as_of)}."},
        {**_table("The rules in short", (("name", "Question"), ("rule", "Rule")), [
            ("Who may send", "Every resident individual, a child included, each with their own limit."),
            ("How much", top), ("What it may be for", "Travel, study, treatment, gifts, looking after relatives; also investing abroad or opening an account there."),
            ("What you need", "A PAN, and a signed form that says what the money is for."),
            ("What is not allowed", "Margin payments to exchanges abroad, trading in currencies there, lotteries."),
            ("Money not used", f"Bring it back within {back} if it is not invested again.")]), "source": src},
        {"kind": "points", "title": "What to know about the tax", "items": [
            {"claim": "TCS is not an extra cost for good.", "meaning": "The bank collects it when it sends the money, and it counts towards your income tax for the year."},
            {"claim": "The rate depends on what the money is for.", "meaning": "Study, treatment, travel and investing are treated differently, and there are amounts below which none is collected."},
            {"claim": "The limit is for each person.", "meaning": "A family may add its limits together if each member meets the rules. For investing or an account abroad, they must own it jointly."}], "source": src},
        {"kind": "nothold", "text": "FinLit hasn't read this year's TCS rates and thresholds from an official source, so none is given here. Your bank can tell you the rate before it sends the money, and the rule itself is on the Income Tax Department's site.", "source": src}],
        ["How can an Indian investor buy US ETFs directly?", "Can family members pool their LRS limits?", "What is the dollar-rupee rate today?"])


# ------------------------------------------------------------------------------------------------ commodity futures
def _mcx(question: str, levels: Sequence[str], series: Dict[str, Any]) -> Dict[str, Any]:
    from .cards import term_of
    from .answerseries import points
    m = _Made()
    terms = {k: term_of(t) for k, t in (("future", "Futures contract"), ("price", "Futures price"), ("mcx", "MCX (Multi Commodity Exchange)"))}
    if not all(terms.values()):
        raise _Gone("glossary")
    src = {k: m.doc.source(f"FinLit Glossary: {t['term']}", link=f"/glossary/{t['id']}") for k, t in terms.items()}                                 # type: ignore[index]
    rows, by = [], ""
    for code, called in ON_MCX:                            # the nearest contract's last close, each with its own day and unit
        got = series.get(code) or {}
        unit = re.fullmatch(r"\u20b9 (per [A-Za-z]+)", str(got.get("unit") or ""))          # the route's own unit; one of another shape is not guessed at
        pts = points([(c.get("day"), str(c.get("close") or "").replace(",", "")) for c in got.get("candles") or []]) if unit else []
        if not pts or unit is None:
            continue
        d, v = pts[-1]
        day = str(D.day(d.isoformat()))
        by = by or m.doc.source("MCX futures, near-month contracts, day's close as stored by FinLit", link="/premium/markets", date=d.isoformat())
        rows.append((called, m.doc.put(f"mcx.{code}", D.cell(v, "inr", day, by)), unit[1], day))
    prices = [{"kind": "table", "title": "Near-month futures prices on MCX", "columns": [{"key": "name", "label": "Commodity", "type": "text", "priority": 1}, {"key": "v", "label": "Last close", "type": "money", "priority": 1},
                                                                                         {"key": "unit", "label": "For", "type": "text", "priority": 1}, {"key": "day", "label": "Day", "type": "text", "priority": 2}],
               "rows": [{"good": "none", "cells": {"name": {"text": n}, "v": {"cell": c}, "unit": {"text": u}, "day": {"text": t}}} for n, c, u, t in rows],
               "note": "The near-month contract is the one that ends soonest.", "source": by}] if len(rows) > 1 else []
    share = None
    try:                                                   # SEBI's yearly turnover, as FinLit's report on the exchanges gives it
        p = _Page(EXCHANGES, levels, "full")
        said = p.said("overview", r"In commodity futures, MCX handled \u20b9([\d,]+) Cr of the \u20b9([\d,]+) Cr total")
        year = p.said("overview", r"In the cash market in (FY\d\d), NSE turned over|cash market in (FY\d\d), NSE turned over")
        fy, by = next(g for g in year.groups() if g), m.source(p)
        for cid, n in (("mcx", 1), ("every", 2)):
            m.doc.put(cid, D.cell(_number(said[n]), "inr_cr", fy, by))
        m.doc.put("share", D.derive("share", "MCX's part of all commodity futures traded", ["mcx", "every"], m.doc.cells, "pct", fy))
        share = {"claim": f"MCX handled {{share}} of the commodity futures traded in India in {fy}.", "meaning": "By value. Futures on gold, silver, crude oil, natural gas and base metals trade there.", "source": by}
    except _Gone:
        pass
    # a sum on made-up figures, and said to be one: what a small move does to the money put up
    made = src["future"]                                   # the entry the sum explains: "small price moves cause large gains or losses relative to the margin"
    for cid, v, unit in (("worth", 100000, "inr0"), ("rate", 10, "pctn"), ("up", 10000, "inr0"), ("move", 2, "pctn"), ("lost", 2000, "inr0"), ("part", 20, "pctn")):
        m.doc.put(cid, D.cell(v, unit, "a made-up example", made))
    return m.close("commodity-futures", "Commodity futures", [
        {"kind": "verdict", "text": "A commodity future is an agreement on MCX to buy or sell a metal or an energy product at a price fixed today, on a set later date. You put up a part of its value, the margin, not the whole."},
        {"kind": "scope", "text": "How these contracts work, from FinLit's Glossary. FinLit doesn't hold MCX's margin rates, so none is given here."},
        {**_table("From the first day to the last", (("name", "Step"), ("what", "What happens")), [
            ("You open a position", "You agree a price for a set date. Nothing is delivered yet."),
            ("You put up margin", "A deposit with your broker, a part of the contract's value. It is there to cover a loss."),
            ("Each day is settled", "The day's gain is added to your account and the day's loss taken from it."),
            ("You may be asked for more", "When losses eat into the deposit you must top it up, or the broker may close the position."),
            ("The contract ends", "The futures price and the market price come together. A position still open then is settled by the contract's own rules.")]), "sources": [src["future"], src["price"]]},
        {"kind": "howtoread", "title": "Why margin cuts both ways, on made-up figures", "text": "Say a contract is worth {worth} and the margin is {rate}, so you put up {up}. If the price falls {move}, the contract loses {lost}. That is {part} of the money you put up. "
         "A rise of the same size would gain as much.", "source": made}, *prices,
        {"kind": "points", "title": "What to know", "items": [{"claim": "A futures price is no forecast.", "meaning": "It carries the cost of holding the goods until the date. It says what people will pay now for delivery later.", "source": src["price"]},
            share or {"claim": "MCX is India's main exchange for this.", "meaning": "Futures on gold, silver, crude oil, natural gas and base metals trade there.", "source": src["mcx"]}]},
        {"kind": "nothold", "text": "MCX sets the margin for each contract and changes it when prices swing more. FinLit doesn't hold those rates or the size of each contract. MCX's site and your broker show them.", "source": src["mcx"]}],
        ["What is the gold price today?", "What is contango?", "How are derivatives different from shares?"])


MAKE: Dict[str, Callable[[str, Sequence[str], Dict[str, Any]], Dict[str, Any]]] = {"crude": _crude, "small": _small, "reit": _reit, "invit": _trusts, "it": _it, "gst": _gst, "owners": _owners, "pledge": _pledge, "abroad": _abroad, "mcx": _mcx}


# a topic's own words in a question it doesn't answer: the rule on sending money abroad is a resident individual's (not a company's, a fund's or a
# foreign investor's, and no sum that was sent); how a contract on MCX works is not the exchange's volume, its results or anything of its own
_NOT_THIS = {
    "abroad": re.compile(r"\b(?:FIIs?|FPIs?|foreign (?:institutional |portfolio )?investors?|compan(?:y|ies)|corporates?|firms?|a business|businesses|start-?ups?|exporters?|importers?|banks|an? (?:\w+ )?bank|mutual funds?|"
                         r"fund houses?|trusts?|HUFs?|NRIs?|non-residents?|government)\b|\bhow much\b(?: \w+){0,2} (?:did|do|does|has|have|had|was|were)\b(?! (?:I|we|you|one|LRS|the LRS|the limit)\b)|"
                         r"\b(?:do|does|did|has|have) (?:India|Indians|residents)\b|\b(?:was|were|been) (?:sent|remitted|transferred)\b|\blast (?:year|quarter|month)\b", re.I),
    "mcx": re.compile(r"\bMCX(?:'s|\u2019s)|\b(?:volumes?|turnover|results?|revenue|profits?|earnings|shares?|stock|market share|growth|open interest)\b", re.I)}


# a market-cap band in everyday words: "small company shares", "smaller companies' stocks", "mid-sized companies" (explained answers on)
_CAP_PLAIN = re.compile(r"\b(small|mid|large)(?:er|-sized| sized)? compan(?:y|ies)(?:'s|')?(?: (?:shares|stocks))?\b", re.I)


def asked(question: str) -> Optional[str]:
    """The one topic a question is about, or None."""
    q = question or ""
    from .ladder import branch_rules
    if branch_rules():
        q = _CAP_PLAIN.sub(lambda m: m.group(1).lower() + " cap stocks", q)   # "small company shares" is small caps (#2923, the coordinator)
    hit = [k for k, names, wants in _ASKED if names.search(q) and wants.search(q) and not (k in _NOT_THIS and _NOT_THIS[k].search(q))]
    if hit == ["invit", "reit"]:                            # both trusts asked: _reit sets one beside the other
        hit = ["reit"]
    if _OTHER_PART.search(q):
        return None
    return hit[0] if len(hit) == 1 and not (hit[0] == "gst" and re.search(r"\b(?:cement|steel|insurance|food|textiles?)\b", q, re.I)) and not re.search(r"\b(?:this company|its|my|i hold|i own|should i)\b", q, re.I) else None


def carried(question: str, earlier: Sequence[str]) -> str:
    """"Which listed companies are most exposed?" and "Explain that like I am a beginner" after a question on crude oil are about crude oil."""
    q = " ".join((question or "").split())
    if asked(q) or not _FOLLOWS.search(q):
        return question
    first = next((t for t in earlier if not _FOLLOWS.search(t) or asked(t)), "")          # newest first; the follow-ups between are passed over
    if asked(first) != "crude":
        return question
    return "Explain crude oil prices to me as a beginner." if _SIMPLE.search(q) else "Which listed companies are most exposed to crude oil prices?"


def topic(question: str, levels: Sequence[str] = ("free",), series: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The document, or None: no such topic, or its page no longer holds a figure it needs."""
    key = asked(question)
    try:
        return MAKE[key](question, levels, series or {}) if key in MAKE else None
    except _Gone:
        return None
