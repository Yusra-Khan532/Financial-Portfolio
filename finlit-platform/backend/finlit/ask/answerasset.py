"""A lender's bad loans over the last quarters, from the ratios it filed (the KPI registry's cells, already cut to those read by eye against their
line: answerlenders.checked). One basis for every quarter, named; a figure the registry left blank is shown as blank, with what happened to it. A
quarter whose figure was printed in a later filing, beside the newer quarter's, says so. Pure: tested."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

QUARTERS, LEAST = 5, 3
SHOWN = (("gnpa", "Gross bad loans"), ("nnpa", "Net bad loans"), ("car", "Capital ratio"))
NOT_FOUND = "not found in the filing by FinLit"
BLANK = {"not_found": NOT_FOUND, "not_printed": NOT_FOUND, "not_read": "not read by FinLit"}          # "not_printed" is the registry's older word for it
NPA_PAGE = "/glossary#non-performing-asset-npa"
_LOANS = re.compile(r"\b(?:NPAs?|bad loans?|asset quality|stage (?:3|three)|slippages?)\b", re.I)
_WHY = re.compile(r"\b(?:after|because|due to|owing to|as (?:it|the|its|a|new|more|fewer)|on account of|write-?offs?|wrote off|written off|led by|driven by|rule change|new rules?)\b", re.I)


def _basis(cell: Mapping[str, Any]) -> Optional[str]:
    return next((b for b in D.BASES if str(cell.get("basis") or "").lower().startswith(b)), None)


def _filed(cell: Any) -> bool:
    return isinstance(cell, dict) and cell.get("status") == "filed" and isinstance(cell.get("value"), (int, float)) and not isinstance(cell.get("value"), bool) and bool(D.day(str(cell.get("periodEnd"))[:10]))


def _month(end: str) -> str:
    return " ".join(D.day(end).split()[1:])


_ROSE = re.compile(r"\b(?:rose|rise|risen|higher|increased?|went up|climbed|worsened|up)\b", re.I)
_FELL = re.compile(r"\b(?:fell|fall|fallen|lower|eased?|declined?|dropped|went down|improved|down)\b", re.I)


def _points(text: str, verb: str) -> bool:
    """Whether a sentence tells of bad loans going the way shown: a reason for a rise is no reason for a fall."""
    said = text[: m.start()] if (m := _WHY.search(text)) else text          # the move stands before its reason
    said = said if _ROSE.search(said) or _FELL.search(said) else text
    return bool((_ROSE if verb == "rose" else _FELL).search(said)) and not (_FELL if verb == "rose" else _ROSE).search(said) if verb != "stayed" else False


def _reason(who: Mapping[str, Any], end: str, verb: str) -> Optional[Dict[str, Any]]:
    """The sentence of FinLit's own reports that says why this lender's bad loans moved, the way they did, in the newest quarter, or None: most
    name the figure only."""
    words = who.get("words") or {}
    return next((w for w in words.get("said") or [] if _LOANS.search(w["text"]) and _points(w["text"], verb) and _WHY.search(w["text"]) and W.quarter_name(end) in (w.get("quarters") or [])), None)


def _way(now: float, then: float) -> str:
    return "rose" if now > then else "fell" if now < then else "stayed"


@D.finished
def loans(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The document, or None: not a lender, or fewer than three quarters of gross bad loans on one basis, the newest among them."""
    registry = who.get("registry")
    kpis = ((registry or {}).get("company") or {}).get("kpis") if isinstance(registry, dict) else None
    if who.get("lender") not in ("bank", "nbfc") or not isinstance(kpis, dict):
        return None
    gross = sorted((c for c in kpis.get("gnpa") or [] if _filed(c)), key=lambda c: str(c["periodEnd"]))
    if not gross:
        return None
    basis = _basis(gross[-1])
    ends = [str(c["periodEnd"])[:10] for c in gross if _basis(c) == basis][-QUARTERS:]
    if len(ends) < LEAST:
        return None
    q = F.quarter_of(who.get("fin"), None, who["symbol"]) if isinstance(who.get("fin"), dict) else None
    if q and str(q["ends"][q["i"]])[:10] > ends[-1]:       # the newest results are out and this ratio of theirs is not held: an older one is not passed off as the latest
        return None
    doc, sym, name, whose = F._Doc(who["symbol"]), who["symbol"], who["name"], F.whose(who["name"])
    of = f"the {name} group" if basis == "consolidated" else f"{name} itself, without its subsidiaries" if basis else name
    at: Dict[str, Dict[str, Dict[str, Any]]] = {k: {str(c.get("periodEnd"))[:10]: c for c in reversed(kpis.get(k) or []) if isinstance(c, dict) and (not _filed(c) or _basis(c) == basis)} for k, _ in SHOWN}
    keys = [(k, w) for k, w in SHOWN if k == "gnpa" or sum(_filed(at[k].get(e)) for e in ends) >= 2]
    rows: List[Dict[str, Any]] = []
    missing: Dict[str, List[str]] = {}
    later: Dict[str, str] = {}
    lost: List[str] = []
    own_filing = {e: str((at["gnpa"][e].get("document") or {}).get("filed") or "")[:10] for e in ends}
    for n, e in enumerate(ends):
        row: Dict[str, Any] = {"when": {"text": _month(e)}}
        for k, what in keys:
            c = at[k].get(e)
            paper = (c or {}).get("document") or {}
            if not _filed(c):
                why = BLANK.get(str((c or {}).get("reason")), "not held")
                row[k] = {"blank": why.split(" by ")[0].replace(" in the filing", "")}
                missing.setdefault(why, []).append(f"{D.said(what, {}).lower()} for {_month(e)}")
                if paper.get("link") and why != "not held":
                    lost.append(doc.source(str(paper.get("title") or paper.get("kind") or "Company filing"), date=str(paper.get("filed") or "")[:10], page=paper.get("page"), link=paper["link"]))
                continue
            src = doc.source(str(paper.get("title") or paper.get("kind") or "Company filing"), date=str(paper.get("filed") or "")[:10], page=paper.get("page"), link=paper.get("link") or f"/stocks/{sym}#financials")
            row[k] = {"cell": doc.put(f"{k}.n{n}", D.cell(float(c["value"]), "pct2", _month(e), src, basis))}          # type: ignore[index]
        rows.append({"cells": row})
        after = next((x for x in ends[n + 1:] if own_filing[e] and own_filing[x] == own_filing[e]), "")
        if after:
            later[_month(e)] = f"as printed beside {_month(after)} in the filing of {D.day(own_filing[e])}"
    last = len(ends) - 1
    val = lambda k, n: float(at[k][ends[n]]["value"]) if 0 <= n <= last and _filed(at[k].get(ends[n])) else None          # noqa: E731
    now, before = val("gnpa", last), val("gnpa", last - 1)
    year = next((n for n, e in enumerate(ends) if e[4:7] == ends[-1][4:7] and int(ends[-1][:4]) - int(e[:4]) == 1), None)
    then = val("gnpa", year) if year is not None else None
    if now is None or before is None:
        return None
    verb = _way(now, then) if then is not None else _way(now, before)
    if then is not None and year is not None:
        turn = _way(now, before)
        same = turn == verb
        lead = f"{whose} gross bad loans {verb} " + (f"at {{gnpa.n{last}}} of its loans" if verb == "stayed" else f"to {{gnpa.n{last}}} of its loans in {_month(ends[-1])}, from {{gnpa.n{year}}} a year earlier")
        if verb == "stayed":
            lead += f" in {_month(ends[-1])}, the same as a year earlier"
        lead += "." if same else f", {'though they' if turn != 'stayed' else 'and they'} {turn} from {{gnpa.n{last - 1}}} in {_month(ends[-2])}." if turn != "stayed" else f", and were level with {_month(ends[-2])}."
    else:
        lead = f"{whose} gross bad loans were {{gnpa.n{last}}} of its loans in {_month(ends[-1])}, against {{gnpa.n{last - 1}}} in {_month(ends[-2])}."
    net, net_then = val("nnpa", last), val("nnpa", year) if year is not None else None
    if net is not None:
        more = f" Net bad loans, after the money already set aside, were {{nnpa.n{last}}}" + (f", against {{nnpa.n{year}}}." if net_then is not None else ".")
        if D.words_in(lead + more, doc.cells) <= F.VERDICT_WORDS:
            lead += more
    npa = doc.source("FinLit Glossary: Non-performing asset (NPA)", link=NPA_PAGE)
    points: List[Dict[str, Any]] = [{"claim": "A loan counts as bad once interest or principal is more than 90 days overdue.", "source": npa,
                                     "meaning": "That is the central bank's rule for a non-performing asset (NPA); finance companies call these stage three loans. Gross bad loans are all of them, as a share of all loans. A lower share is better."},
                                    {"claim": "Net bad loans leave out what has already been set aside.", "meaning": "What remains is the part that could still cost the lender profit."}]
    figures = [val("gnpa", n) for n in range(len(ends))]
    if None not in figures:
        low, high = min(range(len(ends)), key=lambda n: figures[n]), max(range(len(ends)), key=lambda n: figures[n])          # type: ignore[arg-type,return-value]
        if low != high and low not in (last,) and high not in (last,):
            points.insert(0, {"claim": f"The highest of these quarters was {_month(ends[high])}, at {{gnpa.n{high}}}, and the lowest {_month(ends[low])}, at {{gnpa.n{low}}}.", "meaning": "One quarter's rise or fall is not yet a direction."})
    why_said = _reason(who, ends[-1], verb)
    told = W.carried(doc, why_said, "why.") if why_said else ""
    if why_said and told:
        lost.append(W.sourced(doc, why_said))
        points.insert(0, {**D.claimed(told, doc.cells, "What lies behind it"), "source": lost[-1]})
    if any(k == "car" for k, _ in keys):
        points.append({"claim": "The capital ratio is the lender's own money against the risk it carries.", "meaning": "It is the cushion that takes a loss before depositors and other lenders do."})
    notes = [f"{m}'s figures are {t}." for m, t in later.items()]
    notes += [f"FinLit {"couldn't read" if 'not read' in why else "didn't find"} these in the filing: {', '.join(what)}." if why != "not held" else f"FinLit doesn't hold {', '.join(what)}." for why, what in missing.items()]
    table = {"kind": "table", "title": f"Bad loans and capital, {_month(ends[0])} to {_month(ends[-1])}", "columns": [{"key": "when", "label": "Quarter ended", "type": "text", "priority": 1}, *(
        {"key": k, "label": w, "type": "percent", "priority": 1 if k != "car" else 2} for k, w in keys)], "rows": rows, **({"note": " ".join(notes)} if notes else {})}
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"{name}, last {F.NUMBERS[len(ends)]} quarters held, to {_month(ends[-1])}; figures for {of}." + ("" if told else " No report FinLit holds says why they moved.")}, table]
    series = [{"name": w, "values": [val(k, n) for n in range(len(ends))]} for k, w in keys if k != "car" and all(val(k, n) is not None for n in range(len(ends)))]
    if len(ends) >= 4 and series:
        blocks.append({"kind": "chart", "form": "line", "unit": "pct2", "title": F.ran("Gross bad loans", val("gnpa", 0), val("gnpa", last), "{gnpa.n0}", f"{{gnpa.n{last}}}", f" of all loans, {_month(ends[0])} to {_month(ends[-1])}") if any(k == "gnpa" and val(k, 0) is not None for k, _ in keys) else "Bad loans as a share of all loans, each quarter", "x": [_month(e) for e in ends], "series": series, "source": doc.cells[f"gnpa.n{last}"]["source"]})
    blocks.append({"kind": "points", "title": "How to read it", "items": points[:5]})
    blocks.append({"kind": "watch", "title": "What to watch next", "items": [{"measure": "Gross and net bad loans in the next results filing.", "why": "Another move the same way would say more than one quarter does.", **({"date": who["next"]} if D.day(who.get("next")) else {})}]})
    ids = {c["source"] for c in doc.cells.values()} | set(lost) | {npa}
    blocks += [{"kind": "sources", "items": [s for s in doc.sources if s["id"] in ids]},
               {"kind": "followups", "items": [{"text": "What is gross NPA?"}, {"text": f"What went well and what did not in {whose} latest results?"}]}]
    return {"v": D.VERSION, "type": "report", "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": doc.cells, "blocks": blocks}
