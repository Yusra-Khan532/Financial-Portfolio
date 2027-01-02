"""How a company is valued (ANSWER-PRESENTATION.md, 5.2): what is paid for a year's profit, beside the companies its report compares it with and,
where the member's plan holds them, beside its own past years; then what the higher or lower figure goes with. Every company stands in one table,
the highest P/E first, on the same rows the Screener reads, so all are on one basis. It never says cheap, expensive or fair. Pure: tested
(tests/test_answer_value.py)."""
from __future__ import annotations

import re
from statistics import median
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answersplit

MOST_PEERS = 7
# the other ratios a member may ask for by name: (the ratio, what it is called, how line one leads to it, the words that ask for it, what it is)
OTHERS = (("ev_ebitda", "EV/EBITDA", "an EV/EBITDA of", re.compile(r"\bev\s*(?:/|to|by|-)?\s*ebitda\b", re.I), "The price of the whole business, debt included, over its profit before interest, tax, depreciation and amortisation."),
          ("ps", "Price to sales", "a price-to-sales ratio of", re.compile(r"\bprice[- ]?to[- ]+sales\b|\bp\s*/\s*s\b", re.I), "The market value over a year's sales. It says nothing about profit."),
          ("pb", "Price to book", "a price-to-book ratio of", re.compile(r"\bprice[- ]?to[- ]+book\b|\bp\s*/\s*b\b", re.I), "The market value over the shareholders' own money in the company."))
_OWN = re.compile(r"\b(?:own|its|their) (?:\d+[- ]year |five[- ]year |ten[- ]year |past |historical )?(?:history|average|past|p/?e)\b|\bhistor\w+", re.I)
_BESIDE = re.compile(r"\b(?:peers?|rivals?|competitors?|sector|industry)\b", re.I)
COLUMNS = (("pe", "x", "P/E, 12 months"), ("sales_cagr", "pct", "Sales growth a year, up to 5 years"), ("roe", "pct", "Return on equity"))
HOW = "P/E is the share price divided by the profit per share of the last 12 months. A higher P/E often goes with growth that people expect; it can also follow a year of weak profit. Companies in one line of work are the fairest to set side by side."


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _held(who: Mapping[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """The company, then its peers, each with its figures; a peer without a name on FinLit's list is left out."""
    body = who.get("peers") if isinstance(who.get("peers"), dict) else {}
    figs = {str(s).upper(): f for s, f in (body.get("figures") or {}).items() if isinstance(f, dict)}                     # type: ignore[union-attr]
    names = who.get("names") or {}
    mine = figs.get(who["symbol"]) or {}
    others = [(s, f) for s, f in figs.items() if s != who["symbol"] and names.get(s)]
    return [(who["symbol"], mine), *others[:MOST_PEERS]] if mine else []


def _past(who: Mapping[str, Any]) -> List[Tuple[str, float]]:
    """The P/E at the end of each past year, loss years left out; [] when the member's plan or the store holds none."""
    ratios = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    vh = ratios.get("valuationHistory") if isinstance(ratios.get("valuationHistory"), dict) else {}                        # type: ignore[union-attr]
    got = zip(vh.get("periods") or [], (vh.get("rows") or {}).get("pe") or [])                                             # type: ignore[union-attr]
    return [(str(p), round(float(v), 1)) for p, v in got if p and _num(v) and v > 0]


def _place(mine: float, theirs: List[float], all_: str) -> str:
    """"above all four peers with a P/E", or against their middle."""
    n = F_NUM.get(len(theirs), str(len(theirs)))
    if mine > max(theirs):
        return f"above all {n} {all_}"
    return f"below all {n} {all_}" if mine < min(theirs) else ""


TINY = 100.0            # sales that doubled every year for years started from next to nothing: no growth to set beside another company's
STEEP = 50.0


def compared(f: Mapping[str, Any]) -> Optional[float]:
    """A company's sales growth where it may stand beside others', None when it is not held or began from a very small base."""
    v = _num(f.get("sales_cagr"))
    return v if v is not None and v < TINY else None


def steep_note(held: Sequence[Tuple[str, Mapping[str, Any]]], names: Mapping[str, str]) -> str:
    """The note under a table whose growth column holds a rate that needs one: a base too small to compare, or growth above half a year. ''."""
    tiny = [names[s] for s, f in held if (_num(f.get("sales_cagr")) or 0) >= TINY]
    steep = [names[s] for s, f in held if STEEP < (compared(f) or 0)]
    said = [f"{F.whose(' and '.join(tiny))} sales grew from a very small base, so {'its growth is' if len(tiny) == 1 else 'their growth is'} not set beside the others' or counted in the middle."] if tiny else []
    if steep:
        said.append(f"Growth as fast as {F.whose(' and '.join(steep))} often starts from a small base, or counts businesses bought; these figures don't say which.")
    return " ".join(said)


F_NUM = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}


def value(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """The valuation of one company, or None: no P/E of its own (a loss), or neither three peers nor three past years to set it beside."""
    held, past = _held(who), _past(who)
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    # closed by the plan, unless the stored report was looked in and has none either: then every plan is told the same
    closed_ = bool(who.get("shut")) and (who.get("kept") or {}).get("pe") is not False
    pe = _num(held[0][1].get("pe")) if held else None
    if pe is None:
        got = ((who.get("ratios") or {}).get("latest") or {}).get("pe") or {}
        pe, held = _num(got.get("value")), []
    if pe is None or pe <= 0:
        return None
    once = ((who.get("ratios") or {}).get("oneOff") or {}).get("pe") or {}
    if once.get("level") in ("most", "unproven"):          # the profit under the P/E is not the business's own: no answer is built on it
        return None
    doc = F._Doc(sym)
    names = {**(who.get("names") or {}), sym: short}
    blocks: Dict[str, Any] = {}
    peers = [(s, f) for s, f in held[1:] if (_num(f.get("pe")) or 0) > 0]
    near = len(peers) >= 3
    if not near and len(past) < 3:
        return None
    points: List[Dict[str, Any]] = []
    second = ""
    if near:
        day = max((str(f.get("as_of"))[:10] for _, f in held if D.day(str(f.get("as_of"))[:10])), default="")
        if not day:
            return None
        src = doc.source(f"FinLit company report, peers, {name}", link=f"/stocks/{sym}#peers", date=day)
        when = f"as of {D.day(day)}"
        rows: List[Dict[str, Any]] = []
        for s, f in sorted(held, key=lambda t: -(_num(t[1].get("pe")) or 0)):
            row: Dict[str, Any] = {"name": {"text": names[s]}}
            for key, unit, _ in COLUMNS:
                v = _num(f.get(key))
                if key == "sales_cagr" and s in answersplit.SPLITS:          # its earlier years hold a business that is not in it now, or are not whole
                    row[key] = {"blank": "not like for like"}
                elif key == "sales_cagr" and v is not None and compared(f) is None:
                    row[key] = {"blank": "not comparable"}
                elif v is None or (key == "pe" and v <= 0):
                    row[key] = {"blank": "none, a loss" if key == "pe" and v is not None else "not held"}
                else:
                    row[key] = {"cell": doc.put(f"{F.cell_key(s)}.{key}", D.cell(round(v, 1), unit, when, src))}
            rows.append({"good": "none", "cells": row})
        middle: Dict[str, Any] = {"name": {"text": "Middle of the peers"}}
        mids: Dict[str, float] = {}
        for key, unit, _ in COLUMNS:
            vals = [round(v, 1) for s, f in held[1:] if key != "sales_cagr" or s not in answersplit.SPLITS for v in [compared(f) if key == "sales_cagr" else _num(f.get(key))] if v is not None and (key != "pe" or v > 0)]
            if len(vals) >= 3:
                mids[key] = round(median(vals), 1)
                middle[key] = {"cell": doc.put(f"mid.{key}", D.cell(mids[key], unit, when, src))}
            else:
                middle[key] = {"blank": "too few held"}
        rows.append({"good": "none", "cells": middle})
        blocks["table"] = {"kind": "table", "title": f"What is paid for each company, {when}", "columns": [{"key": "name", "label": "Company", "type": "text", "priority": 1}, *(
            {"key": k, "label": lab, "type": "number", "priority": 1 if k == "pe" else 2} for k, _, lab in COLUMNS)], "rows": rows}
        note = steep_note([h for h in held if h[0] not in answersplit.SPLITS], names)
        if note:
            blocks["table"]["note"] = note
        theirs = [round(float(f["pe"]), 1) for _, f in peers]
        lo, hi = min(peers, key=lambda t: t[1]["pe"])[0], max(peers, key=lambda t: t[1]["pe"])[0]
        F.short_table(rows, (names[lo], names[hi]), {names[s]: _num(f.get("pe")) if (_num(f.get("pe")) or 0) > 0 else None for s, f in held[1:]}, mids["pe"])
        pe = round(pe, 1)
        where = _place(pe, theirs, "peers with a P/E")
        first = f"{name} trades at {{{F.cell_key(sym)}.pe}} its yearly profit, " + (f"{where} ({{{F.cell_key(lo)}.pe}} to {{{F.cell_key(hi)}.pe}})." if where else
                                                                               f"{'above' if pe > mids['pe'] else 'below' if pe < mids['pe'] else 'level with'} the {{mid.pe}} in the middle of its peers.")
        kept = ((((who.get("fin") or {}).get("yearly") or {}).get("pl") or {}).get("periods") or []) if isinstance(who.get("fin"), dict) else []
        span = len(kept) - 1 if kept else 5                # the years its own growth is taken over: a company listed lately has fewer than five
        for key, what, plain in (("sales_cagr", "sales growth", "Growth is the usual reason for paying more for each rupee of profit."), ("roe", "return on equity", "It is the yearly profit made on the shareholders' own money.")):
            mine = _num(held[0][1].get(key))
            if mine is None or key not in mids or (key == "sales_cagr" and compared(held[0][1]) is None) or (key == "sales_cagr" and (span < 2 or sym in answersplit.SPLITS)):          # one year's change is no growth over the years
                continue
            mine, mid = round(mine, 1), mids[key]
            side = "above" if mine > mid else "below" if mine < mid else "level with"
            rank = 1 + sum(1 for _, f in held[1:] if ((compared(f) if key == "sales_cagr" else _num(f.get(key))) or -1e9) > mine)
            top = " It is the highest of those shown." if rank == 1 and mine > mid else ""
            points.append({"claim": f"Its {what} of {{{F.cell_key(sym)}.{key}}} {'a year ' if key == 'sales_cagr' else ''}is {side} the peers' middle of {{mid.{key}}}.", "meaning": plain + top})
            if key == "sales_cagr":
                second = f"Its sales grew {{{F.cell_key(sym)}.{key}}} a year over {F.NUMBERS[min(span, 5)]} years, against {{mid.{key}}} in the middle of the same companies."
        links = {names[s]: f"/stocks/{s}" for s, _ in held}
        bars = sorted([(names[s], round(float(f["pe"]), 1)) for s, f in [held[0], *peers]] + [("Middle of the peers", mids["pe"])], key=lambda t: -t[1])
        side = where or ("above the middle of its peers" if pe > mids["pe"] else "below the middle of its peers" if pe < mids["pe"] else "level with the middle of its peers")
        blocks["bars"] = {"kind": "chart", "form": "bar", "unit": "x", "title": f"{F.whose(short)} P/E is {side}", "x": [n for n, _ in bars], "series": [{"name": "P/E", "values": [v for _, v in bars]}],
                          "marks": [i for i, (n, _) in enumerate(bars) if n in (short, "Middle of the peers")], "source": src}
    else:
        got = who["ratios"]["latest"]["pe"]
        doc.put(f"{F.cell_key(sym)}.pe", D.cell(round(pe, 1), "x", str(got.get("period") or "").replace("TTM", "last 12 months"), doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")))
        first, links, day = f"{name} trades at {{{F.cell_key(sym)}.pe}} its yearly profit.", {}, ""
    if len(past) >= 3:
        span = f"{past[0][0]} to {past[-1][0]}"
        src = doc.source(f"FinLit company report, ratios by year, {name}, {span}", link=f"/stocks/{sym}#ratios")
        vals = [v for _, v in past]
        for cid, v in (("own.low", min(vals)), ("own.high", max(vals)), ("own.mid", round(median(vals), 1))):
            doc.put(cid, D.cell(v, "x", span, src))
        for cid, (p, v) in (("own.first", past[0]), ("own.last", past[-1])):
            doc.put(cid, D.cell(v, "x", p, src))
        side = "above" if pe > max(vals) else "below" if pe < min(vals) else "inside"
        own = f"That is {side} its own range of {{own.low}} to {{own.high}} at the year ends from {span}."
        second = own
        points.insert(0, {"claim": "In the middle of its own past years it traded at {own.mid} a year's profit.", "meaning": f"The figures are for the year ends from {span}; loss years are left out."})
        blocks["chart"] = {"kind": "chart", "form": "line", "title": F.ran(f"{F.whose(short)} P/E", vals[0], vals[-1], "{own.first}", "{own.last}", f" at the year ends, {past[0][0]} to {past[-1][0]}"), "unit": "x", "x": [p for p, _ in past], "series": [{"name": "P/E", "values": vals}], "source": src}
    points.append({"claim": f"At {{{F.cell_key(sym)}.pe}} a year's profit, the price counts on profit " + ("growing for years." if pe >= 30 else "growing steadily." if pe >= 15 else "growing little."),
                   "meaning": "If profit grows more slowly than that, the P/E can fall even in a year when profit rises."})
    if len(points) >= 2:
        blocks["points"] = {"kind": "points", "title": "What the figure goes with", "items": points[:4]}
    blocks["howtoread"] = {"kind": "howtoread", "title": "How to read a P/E", "text": HOW, "source": doc.source("FinLit Glossary: Price to Earnings Ratio (P/E)", link="/glossary/price-to-earnings-ratio-p-e")}
    note = ""
    if once.get("level") == "some" and _num(once.get("exceptionalCr")):          # the figure stands, with what is inside it said beside it
        cid = doc.put("once", D.cell(float(once["exceptionalCr"]), "inr_cr", str(once.get("period") or "last 12 months"), doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")))
        note = f"The profit under this P/E holds a one-off {'gain' if once.get('kind') == 'gain' else 'charge'} of {{{cid}}}, so without it the P/E would be {'higher' if once.get('kind') == 'gain' else 'lower'}. "
    blocks["nothold"] = {"kind": "nothold", "text": note + "A P/E alone doesn't say whether a price is right."}
    asked, told_first = [o for o in OTHERS if o[3].search(question)], False
    if asked:                                              # the ratios named in the question stand first
        latest = ((who.get("ratios") or {}).get("latest") or {})
        src = doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")
        rows, said, gone = [{"good": "none", "cells": {"name": {"text": "P/E"}, "v": {"cell": f"{F.cell_key(sym)}.pe"}, "means": {"text": "The market value over the profit of the last 12 months."}}}], [f"a P/E of {{{F.cell_key(sym)}.pe}}"], []
        for key, label, lead, _, means in asked:
            held_ = latest.get(key) or {}
            v = _num(held_.get("value"))
            if v is None or v <= 0:
                gone.append(label)
                continue
            doc.put(f"r.{key}", D.cell(round(v, 1 if key == "ev_ebitda" else 2), "x" if key == "ev_ebitda" else "x2", str(held_.get("period") or "").replace("TTM", "last 12 months"), src))
            rows.append({"good": "none", "cells": {"name": {"text": label}, "v": {"cell": f"r.{key}"}, "means": {"text": means}}})
            said.append(f"{lead} {{r.{key}}}")
        if len(rows) >= 2:
            blocks["ratios"] = {"kind": "table", "title": "The ratios asked for", "columns": [{"key": "name", "label": "Ratio", "type": "text", "priority": 1}, {"key": "v", "label": "Now", "type": "multiple", "priority": 1}, {"key": "means", "label": "What it is", "type": "text", "priority": 2}], "rows": rows}
            first = f"{name} trades at {', '.join(said[:-1])} and {said[-1]}." + (f" That P/E is {where.removesuffix(' with a P/E')} that have one." if near and where else "")
            second = ""
        if gone:
            blocks["nothold"]["text"] = f"FinLit doesn't hold {' or '.join(gone)} for {short}. " + blocks["nothold"]["text"]
    elif len(past) >= 3 and _OWN.search(question) and not _BESIDE.search(question):          # asked against its own past: that first, the peers in the table
        first = f"{name} trades at {{{F.cell_key(sym)}.pe}} its yearly profit, against {{own.mid}} in the middle of its past year ends."
    elif len(past) < 3 and near and _OWN.search(question):   # asked against its own past, and too few of its years are here: said first, then its peers
        why = "This answer can't set that beside its own past years." if closed_ else "FinLit doesn't hold its P/E of past years to set that against."
        first = f"{name} trades at {{{F.cell_key(sym)}.pe}} its yearly profit. {why}"
        second = f"That P/E is {where} ({{{F.cell_key(lo)}.pe}} to {{{F.cell_key(hi)}.pe}})." if where else "The middle of its peers is {mid.pe}."
        told_first = True
    verdict = f"{first} {second}".strip()
    if D.words_in(verdict, doc.cells) > F.VERDICT_WORDS:
        verdict = first
    scope = f"P/E on the profit of the last 12 months{', ' + f'as of {D.day(day)}' if day else ''}" + ("; the peers are the ones its FinLit report lists." if near else ".")
    if told_first:
        pass
    elif len(past) < 3 and closed_:                  # the years are in the member's report, closed by the plan: the last line says so
        scope += " This answers for its peers and not for its own history."
    elif len(past) < 3:
        scope += " FinLit doesn't hold its own P/E of past years, so this answers for its peers and not for its own history."
    used = {i for b in blocks.values() for i in D._cell_ids(b)} | set(D.refs(verdict))
    cells = {k: c for k, c in doc.cells.items() if k in used}
    told = {c["source"] for c in cells.values()} | {b["source"] for b in blocks.values() if b.get("source")}
    out = {"v": D.VERSION, "type": "valuation", "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": cells,
           "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *[blocks[k] for k in ("ratios", "table", "chart", "bars", "points", "howtoread", "nothold") if k in blocks],
                      {"kind": "sources", "items": [s for s in doc.sources if s["id"] in told]},
                      {"kind": "followups", "items": [{"text": t} for t in (f"How has {short} changed over the last five years?", f"How were {F.whose(short)} latest results?", *([f"Compare {short} and {names[peers[0][0]]}"] if near else []))]}]}
    if links:
        out["links"] = links
    return D.with_sources(out)
