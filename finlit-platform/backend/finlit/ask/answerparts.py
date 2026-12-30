"""Two questions about a part of a company that need more than the reports' own sentences: an order book (what it is worth in years of sales, and what
it says of the years ahead) and US sales (in dollars and in rupees). The facts are read out of FinLit's own industry reports, the statements, the KPI
registry and the rupee's daily rate. When two held reports give different values for one fact, neither is used (`_Facts.one`). None when the facts
that carry the first line are not held: answerreport.company then tells the reports' own sentences. Pure: tests/test_answer_parts.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

AGREE = 0.01                                    # "₹8.54 lakh Cr" and "₹8,53,514 Cr" are one figure told twice
RATE_AGREE = 0.02                               # the rupees a dollar brought, worked out from the two sales figures, against the published rate
FLAT = 1.0                                      # per cent: a change under this is "flat"
NOT_BOOKED = {"LT": "its IT services and its finance company"}          # whose sales hold business that no order book carries
AMOUNT = r"\u20b9[\d,]+(?:\.\d+)?(?: lakh)? Cr"
_GROUP = re.compile(r"(?:Their|They|These|Those|Among|Across|All|Most|Both|Combined|The (?:\d+|group|industry|sector|companies))\b")          # opens with several companies


def crore(printed: str) -> float:
    v = float(re.sub(r"[^\d.]", "", printed.replace("Cr", "").replace("lakh", "")))
    return v * 100000 if "lakh" in printed else v


def number(printed: str) -> float:
    return crore(printed) if "Cr" in printed else float(re.sub(r"[^\d.]", "", printed))


class _Facts:
    """The sentences the member may read that speak of this company, and what they agree on."""

    def __init__(self, words: Dict[str, Any], doc: Any, names: Sequence[str]) -> None:
        self.names = names
        self.doc, self.held, self.beside = doc, [*(words.get("said") or []), *(s for s in words.get("facts") or [] if not _GROUP.match(s["text"]))], [*(words.get("beside") or []), *(s for s in words.get("facts") or [] if _GROUP.match(s["text"]))]

    def one(self, *patterns: str) -> Optional[Tuple[List[str], Dict[str, Any]]]:
        """(the groups a pattern catches, the sentence), the most exactly printed; None when no sentence tells it, or when two tell it differently."""
        hits = [([g for g in m.groups() if g], s) for s in self.held for p in patterns for m in [re.search(p, s["text"])] if m and not self._other(s["text"][:m.start()])]
        # a sentence that names several companies counts only where the figure follows this one's own name: "Larsen & Toubro's infrastructure orders"
        hits += [([g for g in m.groups() if g], s) for s in self.beside for p in patterns for m in [re.search(p, s["text"])] if m and self._mine(s["text"][:m.start()])]
        if not hits or len({len(g) for g, _ in hits}) != 1:
            return None
        for n in range(len(hits[0][0])):
            vals = [number(g[n]) if re.search(r"\d", g[n]) else g[n] for g, _ in hits]
            if any(isinstance(v, str) != isinstance(vals[0], str) or (v != vals[0] if isinstance(v, str) else abs(v - vals[0]) > AGREE * max(abs(vals[0]), 1e-9)) for v in vals):
                return None
        return max(hits, key=lambda h: ("lakh" not in h[0][0], bool(h[1]["quarters"]), len(h[0][0])))

    def _other(self, before: str) -> bool:
        """Whether the words just before a figure give it to another company: "and BHEL's order book stood at"."""
        m = re.search(r"([A-Z][\w&.]*)(?:'s|\u2019s|')\s*$", before)
        return bool(m) and not any(m[1] in n for n in self.names)

    def _mine(self, before: str) -> bool:
        return any(re.search(rf"(?<!\w){re.escape(n)}(?:'s|\u2019s|'|, whose)\s*$", before) for n in self.names)

    def tells(self, pattern: str) -> Optional[Dict[str, Any]]:
        """A sentence in which the pattern follows this company's own name."""
        return next((s for s in [*self.held, *self.beside] for m in re.finditer(pattern, s["text"]) if self._mine(s["text"][:m.start()])), None)

    def put(self, cid: str, value: Any, unit: str, period: str, s: Dict[str, Any], **kw: Any) -> str:
        self.doc.put(cid, D.cell(value, unit, period, W.sourced(self.doc, s), **kw))
        return "{" + cid + "}"


def _close(who: Dict[str, Any], doc: Any, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
    """The document, with only the cells and the sources it shows."""
    shown = [b for b in blocks if b]
    todo, used = [i for b in shown for i in D._cell_ids(b)], set()
    while todo:
        cid = todo.pop()
        if cid in used or cid not in doc.cells:
            continue
        used.add(cid)
        todo += (doc.cells[cid].get("derived") or {}).get("inputs") or []
    cells = {k: v for k, v in doc.cells.items() if k in used}
    ids = {c["source"] for c in cells.values()} | {i for b in shown for i in D._block_sources(b, {})}
    return {"v": D.VERSION, "type": "report", "subject": {"kind": "company", "id": who["symbol"], "name": who["name"]}, "private": False, "cells": cells,
            "blocks": [*shown, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in ids]}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}


def _sales(who: Dict[str, Any], doc: Any, facts: _Facts) -> Tuple[str, str]:
    """(the cell of the last full year's sales, its year): the yearly statement, else the reports' own figure."""
    year = ((who.get("fin") or {}).get("yearly") or {}).get("pl") or {} if isinstance(who.get("fin"), dict) else {}
    periods, rev = year.get("periods") or [], (year.get("rows") or {}).get("revenue") or []
    if periods and len(rev) == len(periods) and isinstance(rev[-1], (int, float)) and re.fullmatch(r"FY\d\d", str(periods[-1])):
        basis = str(((who["fin"].get("meta") or {}).get("statement")) or "") or None
        doc.put("sales", D.cell(rev[-1], "inr_cr", periods[-1], doc.source(f"FinLit company report, yearly results, {who['name']}", link=f"/stocks/{who['symbol']}#financials"), basis if basis in D.BASES else None))
        return "{sales}", str(periods[-1])
    got = facts.one(rf"\bin (FY\d\d) while its revenue (?:rose|grew) from {AMOUNT} to ({AMOUNT})")
    if got is None:
        return "", ""
    return facts.put("sales", crore(got[0][1]), "inr_cr", got[0][0], got[1]), got[0][0]


def _margin(who: Dict[str, Any], doc: Any, facts: _Facts) -> Optional[Tuple[str, str, bool]]:
    """(the quarter's operating margin, a year earlier's, whether it fell)."""
    q = F.quarter_of(who["fin"], None, who["symbol"]) if isinstance(who.get("fin"), dict) else None
    if q is not None:
        x = F._Lines(doc, q, who.get("lender") or "company", doc.source(f"{F.RESULTS_SRC}, {who['name']}", link=f"/stocks/{who['symbol']}#financials"))
        if x.main == "then" and x.v("opm") is not None and x.v("opm", "then") is not None:
            return x.c("opm"), x.c("opm", "then"), x.v("opm") < x.v("opm", "then")
    got = facts.one(r"margin (?:narrowed|fell|slipped|was|of)? ?(?:to )?(\d+\.\d%) (?:from|against) (\d+\.\d%)", r"at an operating margin of (\d+\.\d%) \((\d+\.\d%) a year earlier\)")
    when = next((s["quarters"][0] for s in facts.held if s["quarters"] and "margin" in s["text"]), "")
    if got is None or not when:
        return None
    a, b = (number(v) for v in got[0])
    return facts.put("margin.now", a, "pct", when, got[1]), facts.put("margin.then", b, "pct", f"a year before {when}", got[1]), a < b


def orders(who: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An order book: what it is worth beside a year's sales, and what it says of the next two years."""
    words, name, short, sym = who.get("words") or {}, who["name"], who.get("short") or who["name"], who["symbol"]
    doc = F._Doc(sym)
    facts = _Facts(words, doc, (name, short))
    book = facts.one(rf"order book (?:was|of|stood at|reached|at) ({AMOUNT})", rf"({AMOUNT}) order book", rf"order book ({AMOUNT})")
    if book is None:
        return None
    asof = facts.one(r"order book[^;]{0,60}? (?:at|on) (\d{1,2} \w{3} 20\d\d)")
    when = asof[0][0] if asof else f"report of {D.day(book[1]['date'])}"
    value = facts.put("book", crore(book[0][0]), "inr_cr", when, book[1])
    sales, year = _sales(who, doc, facts)
    margin = _margin(who, doc, facts)
    years = doc.cells["book"]["value"] / doc.cells["sales"]["value"] if sales else 0
    if sales:
        doc.put("years", D.derive("times", f"the order book divided by {year} sales", ["book", "sales"], doc.cells, "x", when))
    ahead = "much of the next two years' work is won" if years >= 2 else "about a year of work or more is already won" if years >= 1 else "less than a year of work is in hand"
    first = f"{F.whose(name)} order book stood at {value}, work won and not yet done."
    tiles: List[Dict[str, Any]] = [{"name": "Order book", "cell": "book", "says": f"at {when}" if asof else "as last reported", "good": "none"}]
    new = facts.one(rf"won (?:record orders of )?({AMOUNT})(?: of orders)?", rf"orders? (?:were|of) a record ({AMOUNT})", rf"record orders of ({AMOUNT})", rf"record ({AMOUNT}) of orders")
    grew = facts.one(r"orders\b[^.;]{0,60}?\(\+(\d+(?:\.\d+)?%)\)", r"orders\b[^.;]{0,60}?, up (\d+(?:\.\d+)?%)", r"orders\b[^.;]{0,60}?, (\d+(?:\.\d+)?%) more than a year earlier", r"total orders rose (\d+(?:\.\d+)?%)")
    quarter = next((s["quarters"][0] for s in facts.held if s["quarters"] and re.search(r"\border(?:s\b| book)", s["text"])), "")
    if new and quarter:
        facts.put("new", crore(new[0][0]), "inr_cr", quarter, new[1])
        if grew:
            facts.put("new.by", grew[0][0], "text", f"{quarter} against a year earlier", grew[1])
            facts.put("new.chg", f"+{grew[0][0]}", "text", f"{quarter} against a year earlier", grew[1])          # as printed: "28%" gains no decimal
        tiles.append({"name": f"New orders, {quarter}", "cell": "new", **({"change": "new.chg"} if grew else {}), "good": "up"})
    if sales:                                              # the rise is of the orders won, which is held; never of the book, which is not
        first = f"{F.whose(name)} order book of {value} is {{years}} its {year} sales" + (" and new orders rose {new.by}" if "new.by" in doc.cells else "") + f", so {ahead}."
    if margin:
        now, then, fell = margin
        first += f" Margin decides the profit, and it {'fell' if fell else 'rose'}: {now} in {doc.cells[now[1:-1]]['period']}, against {then} a year earlier."
    away = facts.one(rf"order book (?:was|of|stood at|reached|at) {AMOUNT}(?: (?:at|on) \d{{1,2}} \w{{3}} 20\d\d)?, (\d+(?:\.\d+)?%) (?:of it )?international", rf"(\d+(?:\.\d+)?%) of its (?:{AMOUNT} )?order book is international",
                     rf"{AMOUNT} at \d{{1,2}} \w{{3}} 20\d\d, (\d+(?:\.\d+)?%) of it international")
    if away:
        facts.put("away", away[0][0], "text", when, away[1])
        tiles.append({"name": "Share of the book from abroad", "cell": "away", "good": "none"})
    if margin and len(tiles) < 4:
        tiles.append({"name": f"Operating margin, {doc.cells[margin[0][1:-1]]['period']}", "cell": margin[0][1:-1], "says": f"{margin[1]} a year earlier", "good": "up"})
    items: List[Dict[str, Any]] = []
    if sales:
        items.append({"claim": f"The book is {{years}} the {year} sales of {{sales}}.", "meaning": f"The sales are the whole group's{', ' + NOT_BOOKED[sym] + ' included' if sym in NOT_BOOKED else ''}{'; those have no order book, so the building work alone is covered for longer' if sym in NOT_BOOKED else ''}. An order becomes sales only as the work is done, and it can be delayed or cancelled.", "about": "size"})
    if "new.by" in doc.cells:
        items.insert(0, {"claim": "New orders rose {new.by} on a year earlier.", "meaning": f"It won {{new}} of work in {quarter}.", "about": "new orders"})
    guide = facts.one(r"(?:kept|keeps|raised|cut|gave) its (FY\d\d) guidance of (\d+(?:\.\d+)?\u2013\d+(?:\.\d+)?%) growth in (revenue and orders|revenue|orders)")
    if guide:
        fy, by, what = guide[0]
        items.append({"claim": f"The company itself expects {facts.put('guide', by, 'text', fy, guide[1])} growth in {what} in {fy}.", "meaning": "That is its own guidance, not FinLit's forecast.", "about": "guidance"})
    if margin:
        items.append({"claim": f"Each rupee of sales {'leaves less profit than it did' if margin[2] else 'leaves more profit than it did'}.", "meaning": "A large book helps only if the work is done at a good margin; contracts priced before costs rose earn less.", "about": "margin", "source": doc.cells[margin[0][1:-1]]["source"]})
    parts = facts.one(r"infrastructure orders fell (\d+(?:\.\d+)?%) in")
    if parts and quarter:
        items.append({"claim": f"Not every kind of work grew: infrastructure orders fell {facts.put('infra', parts[0][0], 'text', quarter, parts[1])} in {quarter}.", "about": "mix"})
    if away:
        items.append({"claim": "Part of the work is abroad.", "meaning": "It depends on spending in other countries and on the rupee, for reasons the home business does not have.", "about": "abroad", "source": doc.cells["away"]["source"]})
    follow = [f"What went well and what did not in {F.whose(short)} latest results?", f"What are {F.whose(short)} strengths and risks?", f"How has {short} changed over the last five years?"]
    return _close(who, doc, [
        {"kind": "verdict", "text": first}, {"kind": "scope", "text": f"{name}: its order book at {when}." if asof else f"{name}: its order book as last reported."},
        {"kind": "keyfigures", "items": tiles[:4]} if len(tiles) >= 2 else None,
        {"kind": "points", "title": "What it says about the next two years", "items": items[:5]} if len(items) >= 2 else
        {"kind": "howtoread", "title": "How to read an order book", "text": "It is work already won and not yet done. It turns into sales as the work is carried out and paid for, and an order can be delayed or cancelled."},
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": "New orders in the next quarter, and how much of the book is turned into sales.", **({"date": who["next"]} if D.day(who.get("next")) else {})},
                                                                   *([{"measure": f"Whether the operating margin moves back towards {margin[1]}.", "why": "It decides how much the book is worth in profit."}] if margin and margin[2] else [])]}], follow)


def _registry(who: Dict[str, Any], doc: Any, kpi: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """(the newest filed value, the same quarter a year earlier) of one measure in rupees crore."""
    from . import companyblock as B
    company = (who.get("registry") or {}).get("company") if isinstance(who.get("registry"), dict) else None
    held = sorted(B._filed(((company or {}).get("kpis") or {}).get(kpi), who["symbol"], kpi), key=lambda c: str(c.get("periodEnd")), reverse=True)
    if not held:
        return None, None
    then, kind = B._year_before(held, held[0])
    return held[0], then if kind == "year" else None


def rate(rows: Sequence[Dict[str, Any]], end: str) -> Optional[float]:
    """The average of a daily rate over the quarter that ends on `end`; None with fewer than 40 days of it."""
    y, m = int(end[:4]), int(end[5:7])
    got = [float(r["c"]) for r in rows or [] if r.get("c") is not None and str(r.get("d"))[:4] == str(y) and m - 2 <= int(str(r["d"])[5:7]) <= m]
    return sum(got) / len(got) if len(got) >= 40 else None


def us(who: Dict[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """A drugmaker's US sales: in dollars from the reports, in rupees from its own presentation, and what the two together show."""
    words, name, short = who.get("words") or {}, who["name"], who.get("short") or who["name"]
    called = str((words.get("does") or {}).get("name") or name)
    called = re.sub(r" (?:Pharmaceutical Industries|Pharmaceuticals|Laboratories)$", lambda m: " Pharma" if "Pharma" in m[0] else "", called)
    doc = F._Doc(who["symbol"])
    facts = _Facts(words, doc, (name, short, called))
    usd = facts.one(r"\bUS formulations (fell|rose|grew) (\d+(?:\.\d+)?%) to (\$[\d,.]+ million)")
    quarter = next((s["quarters"][0] for s in facts.held if s["quarters"] and "US formulations" in s["text"]), "")
    if usd is None or not quarter:
        return None
    way, by, dollars = usd[0]
    down = way == "fell"
    d_now, d_by = facts.put("usd", dollars, "text", quarter, usd[1]), facts.put("usd.by", number(by), "pct", f"{quarter} against a year earlier", usd[1])
    facts.put("usd.chg", -number(by) if down else number(by), "pct", f"{quarter} against a year earlier", usd[1], signed=True)
    rows: List[Dict[str, Any]] = [{"cells": {"name": {"text": "US sales, in dollars"}, "now": {"cell": "usd"}, "chg": {"cell": "usd.chg"}}}]
    # ---- the same sales in rupees, as the company prints them
    now, then = _registry(who, doc, "us_revenue")
    if now and W.quarter_name(now["periodEnd"]) != quarter:
        now = then = None
    yearly = bool(re.search(r"\byear\b|\bFY ?\d\d\b|\bannual", question, re.I))
    first = f"{F.whose(called)} US sales {'fell' if down else 'rose'} {d_by} in dollars, to {d_now}, in {quarter}"
    if yearly:                                             # the year was asked: that it isn't held comes first, then the newest quarter
        first = f"FinLit doesn't hold {F.whose(called)} US sales for the full year. In {quarter} they {'fell' if down else 'rose'} {d_by} in dollars, to {d_now}"
    items: List[Dict[str, Any]] = []
    if now and then:
        def put(cid: str, c: Dict[str, Any], period: str) -> None:
            f = c.get("document") or {}
            doc.put(cid, D.cell(float(c["value"]), "inr_cr", period, doc.source(f"{name}: {str(f.get('kind') or 'company filing').lower()}", date=str(f.get("filed") or "")[:10], page=f.get("page"), link=f.get("link") or f"/stocks/{who['symbol']}#financials")))
        put("inr", now, quarter)
        put("inr.then", then, W.quarter_name(then["periodEnd"]))
        doc.put("inr.chg", D.derive("growth", "change on the year", ["inr", "inr.then"], doc.cells, "pct", f"{quarter} against a year earlier", signed=True))
        rows.append({"cells": {"name": {"text": "US sales, in rupees"}, "now": {"cell": "inr"}, "chg": {"cell": "inr.chg"}}})
        move = doc.cells["inr.chg"]["value"]
        first += f", {'but' if down != (move < -FLAT) or abs(move) < FLAT else 'and'} {'were flat' if abs(move) < FLAT else 'rose' if move > 0 else 'fell'} in rupees, at {{inr}} against {{inr.then}}"
        before = number(dollars) / (1 + (-1 if down else 1) * number(by) / 100)
        made = (float(now["value"]) * 10 / number(dollars), float(then["value"]) * 10 / before)
        held = [rate(who.get("fx") or [], str(c["periodEnd"])[:10]) for c in (now, then)]
        if all(h and abs(m / h - 1) <= RATE_AGREE for m, h in zip(made, held, strict=True)):
            src = doc.source("FinLit economy page: rupees for a dollar, the published reference rate, average of each quarter", link="/macro")
            doc.put("fx", D.cell(round(held[0], 1), "inr", quarter, src))                                 # type: ignore[arg-type]
            doc.put("fx.then", D.cell(round(held[1], 1), "inr", W.quarter_name(then["periodEnd"]), src))          # type: ignore[arg-type]
            first += f". Each dollar brought {'more' if held[0] > held[1] else 'fewer'} rupees than a year earlier"                                              # type: ignore[operator]
            items.append({"claim": "The rupee made the difference.", "meaning": "A dollar brought {fx} on average in the quarter, against {fx.then} a year earlier. The dollar figure shows the business; the rupee figure shows what reaches the accounts.", "about": "rupee"})
    total = facts.one(rf"revenue (?:was|of) ({AMOUNT}) \(\+(\d+(?:\.\d+)?%)")
    if total:
        facts.put("total", crore(total[0][0]), "inr_cr", quarter, total[1])
        facts.put("total.chg", number(total[0][1]), "pct", f"{quarter} against a year earlier", total[1], signed=True)
        if "inr" in doc.cells:
            doc.put("part", D.derive("share", "US sales divided by all sales", ["inr", "total"], doc.cells, "pct", quarter))
            items.insert(0, {"claim": "The US brought in {part} of all sales.", "meaning": "That is why a weak quarter there shows in the whole company's figures.", "about": "size"})
    india = facts.one(rf"India formulations (rose|fell) (\d+(?:\.\d+)?%) to ({AMOUNT})")
    if india:
        up = india[0][0] == "rose"
        facts.put("india", crore(india[0][2]), "inr_cr", quarter, india[1])
        facts.put("india.chg", number(india[0][1]) * (1 if up else -1), "pct", f"{quarter} against a year earlier", india[1], signed=True)
        rows.append({"cells": {"name": {"text": "Medicines sold in India"}, "now": {"cell": "india"}, "chg": {"cell": "india.chg"}}})
        if up and down:
            items.append({"claim": "India grew while the US shrank in dollars.", "meaning": "What it sells at home is the larger business in rupees." if "inr" in doc.cells and doc.cells["india"]["value"] > doc.cells["inr"]["value"] else "The two businesses can move apart, as they did here.", "about": "india", "source": doc.cells["india"]["source"]})
    if total:
        rows.append({"cells": {"name": {"text": "All sales"}, "now": {"cell": "total"}, "chg": {"cell": "total.chg"}}})
    brands = facts.tells(r"US specialty brands earn more than")
    if brands:
        items.append({"claim": "Its US specialty brands earn more than its plain generics.", "meaning": "So what it sells there matters as much as how much.", "about": "mix", "source": W.sourced(doc, brands)})
    fine = facts.one(rf"({AMOUNT}) of one-time charges, including a US antitrust settlement")
    if fine:
        items.append({"claim": "US law can cost it too.", "meaning": f"A US antitrust settlement was part of {facts.put('once', crore(fine[0][0]), 'inr_cr', quarter, fine[1])} of one-time charges in the quarter.", "about": "law"})
    if "inr" not in doc.cells:                             # what stands beside it, and that no reason is held, belong in line one
        first += (f"; its sales of medicines in India {india[0][0]} {facts.put('india.by', number(india[0][1]), 'pct', f'{quarter} against a year earlier', india[1])}" if india else "") + (". FinLit holds no reason for the fall" if down else "")
    if brands and re.search(r"\bmatters?\b|\bimportan", question, re.I):          # why it matters, asked in the same question
        why = f"{first}. The US matters: its specialty brands there earn more than plain generics"
        first = why if D.words_in(why, doc.cells) < F.VERDICT_WORDS else first
    return _close(who, doc, [
        {"kind": "verdict", "text": first + "."}, {"kind": "scope", "text": f"{name}, {quarter} against the same quarter a year earlier."},
        {"kind": "table", "title": "The US beside the rest", "columns": [{"key": "name", "label": "Sales", "type": "text", "priority": 1}, {"key": "now", "label": quarter, "type": "money", "priority": 1},
                                                                         {"key": "chg", "label": "Change on the year", "type": "percent", "priority": 1}], "rows": rows} if len(rows) >= 2 else None,
        {"kind": "points", "title": "Why the US business matters", "items": items[:5]} if len(items) >= 2 else None,
        {"kind": "watch", "title": "What to watch next", "items": [{"measure": f"Next quarter's US sales in dollars, against {d_now}, and the part that comes from specialty brands if it is reported.", **({"date": who["next"]} if D.day(who.get("next")) else {})}]},
        None],
        [f"What went well and what did not in {F.whose(short)} latest results?", f"What are {F.whose(short)} strengths and risks?", f"How has {short} changed over the last five years?"])
