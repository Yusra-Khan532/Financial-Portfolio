"""A sector explained (ANSWER-PRESENTATION.md, 4): what its companies do, how the work passes between them, who the listed ones are, what drives it,
its main risks and what to watch, from FinLit's own deep report on it, at the sections the member's plan opens. Every sentence is the report's own
with each figure a cell; a sentence that cannot be carried whole is left out. Pure: tested (tests/test_answer_sector.py)."""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

# how a question names a sector -> the report that covers it; the narrower names first
REPORTS: Tuple[Tuple["re.Pattern[str]", str, str], ...] = tuple((re.compile(rf"\b(?:{rx})\b", re.I), doc, name) for rx, doc, name in (
    (r"defen[cs]e|aerospace", "A-I-capital-goods--aerospace-defense", "aerospace and defence"),
    (r"auto(?:mobile)? (?:components?|parts|ancillar\w+)", "A-I-automobile-and-auto-components--auto-components", "auto components"),
    (r"auto|automobiles?|car makers?|carmakers?|two.wheelers?", "A-I-automobile-and-auto-components--automobiles", "automobiles"),
    (r"nbfcs?", "A-I-financial-services--finance", "finance company"),
    (r"insurance|insurers?", "A-I-financial-services--insurance", "insurance"),
    (r"capital markets?|brokers?|exchanges", "A-I-financial-services--capital-markets", "capital markets"),
    (r"bank(?:s|ing)?", "A-I-financial-services--banks", "banking"),
    (r"pharma\w*", "A-I-healthcare--pharmaceuticals-biotechnology", "pharmaceuticals"),
    (r"hospitals?|healthcare services", "A-I-healthcare--healthcare-services", "healthcare services"),
    (r"healthcare", "A-S-healthcare", "healthcare"),
    (r"cement", "A-I-construction-materials--cement-cement-products", "cement"),
    (r"steel", "A-I-metals-mining--ferrous-metals", "steel"),
    (r"metals?|mining", "A-S-metals-mining", "metals and mining"),
    (r"paints?", "A-B-consumer-durables--consumer-durables--paints", "paints"),
    (r"consumer durables?", "A-S-consumer-durables", "consumer durables"),
    (r"fmcg|consumer goods", "A-S-fast-moving-consumer-goods", "FMCG"),
    (r"fertili[sz]ers?|agrochemicals?", "A-I-chemicals--fertilizers-agrochemicals", "fertilisers and agrochemicals"),
    (r"chemicals?", "A-S-chemicals", "chemicals"),
    (r"textiles?|apparels?|garments?", "A-S-textiles", "textiles"),
    (r"telecom\w*", "A-I-telecommunication--telecom-services", "telecom"),
    (r"power|electricity", "A-S-power", "power"),
    (r"real estate|realty|property", "A-S-realty", "real estate"),
    (r"oil(?: (?:and|&) gas)?", "A-S-oil-gas-consumable-fuels", "oil, gas and fuels"),
    (r"railway wagons?|wagons?", "A-B-capital-goods--industrial-manufacturing--railway-wagons", "railway wagons"),
    (r"capital goods", "A-S-capital-goods", "capital goods"),
    (r"construction|infrastructure", "A-S-construction", "construction"),
    (r"airlines?|aviation", "A-B-services--transport-services--airline", "airlines"),
    (r"hotels?", "A-B-consumer-services--leisure-services--hotels-resorts", "hotels"),
    (r"retail(?:ing|ers?)?", "A-I-consumer-services--retailing", "retailing"),
    (r"software|(?-i:IT)|information technology", "A-I-information-technology--it-software", "IT software")))
_WHOLE = re.compile(r"\b(?:sectors?|industry|industries)\b", re.I)
_EXPLAINS = re.compile(r"\b(?:explain|tell me about|overview|describe|understand|introduc\w+|what (?:is|are|does)|how does|what drives|main risks?|key risks?)\b", re.I)
_OTHER = re.compile(r"\b(?:should|buy|sell|invest(?:ing)? in|best|top|performance|performing|doing|moved?|moving|fell|rose|today|week|month|results?|outlook|forecast|valu\w+|p/?e|compare\w*|versus|vs|"
                    r"my|market share|npas?|quarter|growing|grew|growth|concentrated|exposed|weak|strength|flows?|fiis?|diis?|mutual funds?|etfs?|value chain)\b", re.I)
WORDS_EACH = 42                     # one point
MOST_NAMES = 8


def asked(question: str) -> Optional[Tuple[str, str]]:
    """(the report, the sector's plain name) for a question that wants the whole sector explained, or None."""
    q = question or ""
    if not _WHOLE.search(q) or not _EXPLAINS.search(q) or _OTHER.search(q):
        return None
    hits = [(doc, name) for rx, doc, name in REPORTS if rx.search(q)]
    if len(hits) > 1 and hits[1][0] in ("A-I-automobile-and-auto-components--automobiles", "A-S-healthcare", "A-S-chemicals", "A-S-consumer-durables"):
        hits = hits[:1] + hits[2:]                         # "auto components" also reads as "auto"
    return hits[0] if len(hits) == 1 else None             # two sectors in one question: a comparison, not this


def _paras(body: str) -> List[Tuple[str, List[str]]]:
    """(the heading a paragraph stands under or opens with, its sentences)."""
    out: List[Tuple[str, List[str]]] = []
    head = ""
    for tag, inner in re.findall(r"<(h3|p)\b[^>]*>(.*?)</\1>", body, re.S):
        if tag == "h3":
            head = _heading(inner)
            continue
        m = re.match(r"\s*<b>(.*?)</b>\s*(.*)", inner, re.S)
        own, rest = (_heading(m[1]), m[2]) if m else (head, inner)
        sents = W._split(W._flat(rest))
        if sents:
            out.append((own, [s.replace("\u27e6", "").replace("\u27e7", "") for s in sents]))
        head = ""
    return out


def _heading(raw: str) -> str:
    return re.sub(r"^\d+[.)]\s*", "", _text(raw)).rstrip(".:")


def _text(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split()).replace(" ,", ",")


class _Report:
    def __init__(self, doc_id: str, levels: Sequence[str]) -> None:
        d = pack.doc(doc_id, "full") or {}
        self.title, self.path, self.as_of = d.get("title") or "", d.get("path") or "", str(d.get("as_of"))[:10]
        self.open = {s["key"]: s for s in d.get("sections") or [] if s.get("access") in levels}
        self.doc = F._Doc("")
        self.n = 0

    def body(self, key: str) -> str:
        return (self.open.get(key) or {}).get("body_html") or ""

    def source(self, key: str) -> str:
        title = str(self.open[key].get("title") or "")
        return self.doc.source(f"FinLit Learn: {self.title}, {title[:1].lower() + title[1:]}", date=self.as_of, link=f"{self.path}?view=full" if "?" not in self.path else self.path)

    def line(self, key: str, sentence: str) -> str:
        """The sentence with its figures as cells, or '' when it cannot be carried: a cause it gives, or a figure left in the words."""
        if D.CAUSAL.search(sentence) or re.search(r"\bthis report\b|\bFinLit\b|\bthe pack\b|\bclassification\b|\bteam's\b", sentence):
            return ""
        m = D._PERIOD.search(sentence)
        self.n += 1
        return W.as_cells(self.doc, sentence, m.group(0) if m else f"report of {D.day(self.as_of)}", self.source(key), f"t{self.n}.")

    def short(self, key: str, sentences: Sequence[str], most: int) -> str:
        """The first sentences that can be carried, up to a number of words; it stops at the first that cannot, so that none stands without the one before it."""
        out = ""
        for s in sentences:
            told = self.line(key, s)
            if not told or D.words_in(f"{out} {told}", self.doc.cells) > most:
                break
            out = f"{out} {told}".strip()
        return out

    def headed(self, key: str, most: int = 4) -> List[Tuple[str, str]]:
        """The section's own headings with their first sentences: ("Order timing and one buyer", "The ministry buys most of ..."); a section written
        without headings gives its paragraphs' first sentences."""
        out = []
        for head, sents in _paras(self.body(key)):
            told = "" if re.search(r"\b(?:stand out|for each)\b", " ".join(sents[:2])) and not head else self.short(key, sents, WORDS_EACH)
            if told and not D.typed_figure(head) and not re.search(r"\bhistory\b|\bpast cycles?\b|\byearly figures\b", head, re.I):
                out.append((head, told))
        return ([x for x in out if x[0]] or out)[:most]

    def opening(self, sents: Sequence[str]) -> Tuple[str, int]:
        """(what the sector is, in one or two sentences; how many sentences that took). A long list after a colon is left for the next block."""
        clean = [re.sub(r", as FinLit groups it,", "", s).replace("is FinLit's group for", "is the group of") for s in sents[:2]]
        if not clean:
            return "", 0
        one = clean[0]
        if len(one.split()) > 34 and ": " in one:
            one = one.split(": ", 1)[0] + "."
        told = self.line("overview", one)
        if not told or len(told.split()) > 42:
            return "", 0
        if len(told.split()) < 12 and len(clean) > 1:
            more = self.line("overview", clean[1])
            if more and D.words_in(f"{told} {more}", self.doc.cells) <= 42:
                return f"{told} {more}", 2
        return told, 1


def _low(head: str) -> str:
    """A heading inside a sentence: "US price erosion" and "GST" keep their capitals."""
    first = head.split()[0]
    return head if len(first) > 1 and first.isupper() or re.match(r"[A-Z]+[a-z]*[A-Z]", first) else head[0].lower() + head[1:]


def _point(head: str, told: str) -> str:
    return f"{head.replace(': ', ', ')}: {told}" if head else told


def _bare(text: str, name: str) -> str:
    """What a company does, without its name again: the row starts with it."""
    left = text.removeprefix(name).lstrip(" ,")
    left = re.sub(r"^is (?=an? |the |one )", "", left)
    return left[:1].upper() + left[1:] if left != text and left else text


def _kept(does: Any) -> Optional[Dict[str, Any]]:
    return {"quarters": [], "title": "company snapshots", **does} if does else None


def _companies(r: _Report, levels: Sequence[str]) -> Tuple[List[Tuple[str, str, Optional[Dict[str, Any]]]], Dict[str, str]]:
    """The listed companies the open parts of the report name, in its order, each with what it does where a report says it."""
    seen: Dict[str, str] = {}
    snaps = W._snapshots(r.body("cos"))                    # the report's own snapshots, which it sets in order of value; else the companies its open parts name
    for sym, name, _ in snaps if len(snaps) >= 5 else ():
        seen.setdefault(sym, name)
    for key in ("key", "overview", "cos"):
        for sym, name in re.findall(r'<a [^>]*href="/stocks/([A-Z0-9&_-]+)"[^>]*>(.*?)</a>', html.unescape(r.body(key))):
            said = re.sub(r"^Open the (.+) company report$", r"\1", _text(name))
            if not re.search(r"\b(?:open|report)\b", said, re.I):          # a link's own words ("Open the company report") are no company's name
                seen.setdefault(sym, said)
    out: List[Tuple[str, str, Optional[Dict[str, Any]]]] = []
    for sym, name in list(seen.items())[:MOST_NAMES]:
        try:
            out.append((sym, name, _kept(W.company_words(sym, levels).get("does"))))
        except Exception:                                  # noqa: BLE001 (one report that cannot be read leaves that company's line out)
            out.append((sym, name, None))
    return out, {name: f"/stocks/{sym}" for sym, name in list(seen.items())[:MOST_NAMES]}


def _watch(r: _Report) -> List[Dict[str, Any]]:
    """The first rows of the report's own list: what to watch, why, and when it comes."""
    table = re.search(r"<tbody>(.*?)</tbody>", r.body("watch"), re.S)
    out: List[Dict[str, Any]] = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table[1], re.S) if table else []:
        c = [_text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(c) < 3:
            continue
        said = r.line("watch", f"{c[0]}: {c[1][:1].lower() + c[1][1:]}, {c[2][:1].lower() + c[2][1:] if not re.match(r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', c[2]) else c[2]}.")
        if said:
            out.append({"measure": said, "source": r.source("watch")})
        if len(out) == 3:
            break
    return out


@D.finished
def sector(question: str, levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """The document, or None: no sector is asked for as a whole, or its report's opening can't be told."""
    hit = asked(question)
    if hit is None:
        return None
    r, name = _Report(hit[0], levels), hit[1]
    paras = _paras(r.body("overview"))
    if not paras:
        return None
    first, taken = r.opening(paras[0][1])
    if not first:
        return None
    risks, drivers = r.headed("risk"), r.headed("drivers")
    heads = [_low(h) for h, _ in risks if h and ": " not in h and " and " not in h and not re.match(r"(?:One|Two)\b", h)] or [_low(h) for h, _ in risks if h]
    tries = [f"{first} Among its main risks are {heads[0]} and {heads[1]}."] if len(heads) > 1 else []
    tries += [f"{first} One of its main risks is {heads[0]}."] if heads else []
    verdict = next((t for t in tries if D.words_in(t, r.doc.cells) <= F.VERDICT_WORDS), first)
    rest = r.short("overview", paras[0][1][taken:], 110)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": verdict, "source": r.source("overview")}, {"kind": "scope", "text": f"From FinLit's report on {name}, {D.day(r.as_of)}."}]
    if rest:
        blocks.append({"kind": "definition", "term": "What these companies do", "text": rest, "source": r.source("overview")})
    chain = next(((h, s) for h, s in paras[1:] if re.search(r"\bchain\b|\bhow (?:it|the)\b|\bwho\b|\bparts?\b|\bkinds?\b", h, re.I)), None)
    if chain:
        told = r.short("overview", chain[1], 105)
        if told:
            blocks.append({"kind": "howtoread", "title": chain[0], "text": told, "source": r.source("overview")})
    companies, links = _companies(r, levels)
    rows = []
    for sym, who, does in companies:
        text = W.carried(r.doc, does, f"c{re.sub(r'[^a-z0-9]', '', sym.lower())}.") if does else ""
        if text and "{" not in text:
            rows.append({"cells": {"name": {"text": who}, "does": {"text": _bare(text, does["name"])}}, "good": "none"})
            W.sourced(r.doc, does)
    if len(rows) >= 3:
        blocks.append({"kind": "table", "title": "The listed companies its report names first", "columns": [{"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "does", "label": "What it does", "type": "text", "priority": 1}],
                       "rows": rows, "source": r.source("overview")})
    if len(drivers) >= 2 and len(risks) >= 2:
        blocks.append({"kind": "twosides", "left": {"title": "What drives it", "points": [_point(*d) for d in drivers]}, "right": {"title": "The main risks", "points": [_point(*x) for x in risks]}, "source": r.source("risk")})
    watch = _watch(r)
    if watch:
        blocks.append({"kind": "watch", "items": watch})
    if not {"drivers", "risk"} & set(r.open):
        blocks.append({"kind": "nothold", "text": "What drives these companies and their main risks are in the full report, in sections your plan doesn't open."})
    used = {i for b in blocks for i in D._cell_ids(b)}
    cells = {k: c for k, c in r.doc.cells.items() if k in used}
    told_by = {c["source"] for c in cells.values()} | {b["source"] for b in blocks if b.get("source")} | {i["source"] for i in watch} | {W.sourced(r.doc, d) for _, w, d in companies if d and any(x["cells"]["name"]["text"] == w for x in rows)}
    if drivers:
        told_by.add(r.source("drivers"))
    shown = str(blocks)
    blocks += [{"kind": "sources", "items": [s for s in r.doc.sources if s["id"] in told_by]},
               {"kind": "followups", "items": [{"text": f"How were {F.whose(w)} latest results?"} for _, w, _ in companies[:2]] + [{"text": f"Compare {companies[0][1]} and {companies[1][1]}"}] if len(companies) > 1 else [{"text": "What is a P/E ratio?"}, {"text": "What is market value?"}]}]
    links = {n: to for n, to in links.items() if n in shown}
    return D.with_sources({"v": D.VERSION, "type": "sector", "subject": {"kind": "market", "id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "name": name[0].upper() + name[1:]}, "private": False, "cells": cells, "blocks": blocks, **({"links": links} if links else {})})
