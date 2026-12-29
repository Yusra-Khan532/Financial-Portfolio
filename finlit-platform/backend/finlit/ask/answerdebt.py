"""Which companies of an index cut their borrowings the most over some years (ANSWER-PRESENTATION.md, 5.2): "which Nifty 50 companies have reduced
their debt the most over the last three years?". The borrowings are those of each company's own yearly balance sheet; banks, lenders and insurers are
left out and named, since borrowing is what they work with. Pure but for read(): tested (tests/test_answer_debt.py)."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from .answerrank import MOST, WORDS, _join, _name, _num

_DEBT = re.compile(r"\b(?:debts?|borrowings?)\b", re.I)
_CUT = re.compile(r"\b(?:reduc\w*|cut\w*|lower\w*|(?:paid|pay|paying|bring|brought|bringing) (?:down|off|back)|repa(?:id|y\w*)|shrunk|shrank|fell|fall\w*|decreas\w*|deleverag\w*)\b", re.I)
_WHICH = re.compile(r"\bwhich\b|\bwhat (?:companies|stocks)\b|\b(?:companies|stocks) (?:that|which|with)\b|\btop \w+\b|\blist\b", re.I)
_OTHER = re.compile(r"\b(?:debt[- ](?:to|/)[- ]?equity|d/e|interest|should|buy|sell|invest|will|forecast|expect\w*|cash flow|promoters?|pledg\w*|mutual funds?|debt funds?)\b", re.I)
_YEARS = re.compile(r"\b(?:last|past|over) (?:the )?(?:last |past )?(two|three|four|five|\d) (?:financial |fiscal )?years?\b", re.I)
_MANY = re.compile(r"\btop (two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\b|\b(two|three|four|five|six|seven|eight|nine|ten|\d{1,2}) (?:nifty|companies|stocks)\b", re.I)
_INDEX = re.compile(r"\bnifty\s*(?:next 50|50|100)\b", re.I)
# a company whose earlier years are of the business before it was split: its fall is not a cut (first year of its own figures, what went)
SPLIT = {"TMPV": ("2026-03-31", "its earlier figures are of Tata Motors before the truck business was split off")}
SMALL = 100.0                      # crore: a cut on borrowings smaller than this says little of a large company


def _count(word: Optional[str]) -> Optional[int]:
    return None if not word else int(word) if word.isdigit() else next((k for k, w in WORDS.items() if w == word.lower()), None)


def asked(question: str) -> Optional[Dict[str, Any]]:
    """{index, code, years, n}, or None: no index FinLit keeps the list of, or another measure or a view asked for."""
    from ..holdings_screen import index_of
    q = " ".join((question or "").split())
    m, years, many = _INDEX.search(q), _YEARS.search(q), _MANY.search(_INDEX.sub("nifty", q))
    if not (m and _DEBT.search(q) and _CUT.search(q) and _WHICH.search(q)) or _OTHER.search(q):
        return None
    try:
        code = index_of(m[0])
    except Exception:                                      # noqa: BLE001 (a name the list does not know)
        return None
    n, y = _count((many[1] or many[2]) if many else None), _count(years[1]) if years else None
    name = "Nifty " + " ".join(m[0].split())[5:].strip().title()
    return {"index": name, "code": code, "years": min(max(y or 3, 1), 5), "n": min(max(n or 5, 3), MOST)} if code else None


async def read(gw: Any, pool: Any, ask: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The index's companies on today's list ({symbol, name, lender}) and their stored financial statements."""
    if pool is None:
        return [], {}
    from ..taxonomy import classify
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT m.symbol, c.name FROM index_members m LEFT JOIN companies c ON c.symbol = m.symbol WHERE m.index_code = $1 ORDER BY m.symbol", ask["code"])
    who = [{"symbol": r["symbol"], "name": _name({"symbol": r["symbol"], "name": r["name"]}), "lender": (classify(r["symbol"]) or {}).get("sector") == "Financial Services"} for r in rows]
    syms = [w["symbol"] for w in who if not w["lender"]]
    got = await gw.json("/api/batch/stocks/financials", {"symbols": ",".join(syms)}, subject="The financial statements") if syms else {}
    return who, (got or {}).get("items") or {}


def _owed(fin: Any, years: int) -> Optional[Tuple[str, str, str, float, float]]:
    """(last day of the newest year, that year, the year before by `years`, owed then, owed now) from the yearly balance sheet; None when a year is not held."""
    bs = (((fin or {}).get("yearly") or {}).get("bs") or {}) if isinstance(fin, dict) else {}
    ends, names, vals = bs.get("periodEnds") or [], bs.get("periods") or [], (bs.get("rows") or {}).get("borrowings") or []
    if not ends or not len(ends) == len(names) == len(vals):
        return None
    end = str(ends[-1])[:10]
    ago = next((i for i, e in enumerate(ends) if str(e)[:7] == f"{int(end[:4]) - years}{end[4:7]}"), None)
    then, now = _num(vals[ago]) if ago is not None else None, _num(vals[-1])
    return (end, str(names[-1]), str(names[ago]), then, now) if ago is not None and then is not None and now is not None and then >= 0 and now >= 0 else None


def ranked(ask: Mapping[str, Any], who: Sequence[Mapping[str, Any]], held: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The document; None with fewer than two companies that owe less than they did."""
    lenders = [w for w in who if w["lender"]]
    read_ = {w["symbol"]: _owed(held.get(w["symbol"]), ask["years"]) for w in who if not w["lender"]}
    ends = Counter(o[0] for o in read_.values() if o)
    if not ends:
        return None
    end = ends.most_common(1)[0][0]                        # most close their books on 31 March; a year that ends on another day is not set beside it
    split = [w for w in who if w["symbol"] in SPLIT and read_.get(w["symbol"]) and f"{int(end[:4]) - ask['years']}{end[4:]}" < SPLIT[w["symbol"]][0] <= end]
    rows = [(w, o) for w in who for o in [read_.get(w["symbol"])] if o and o[0] == end and w not in split]
    out = [w["name"] for w in who if not w["lender"] and w not in split and not any(w is r for r, _ in rows)]
    less = sorted((r for r in rows if r[1][3] - r[1][4] >= SMALL), key=lambda r: r[1][4] - r[1][3])
    if len(less) < 2 or len({w["name"] for w, _ in rows}) != len(rows):
        return None
    now, ago = less[0][1][1], less[0][1][2]
    doc = F._Doc("")
    shown, cells = less[:ask["n"]], []
    for w, (_, _, _, then, last) in shown:
        k = re.sub(r"[^a-z0-9]", "", w["symbol"].lower())
        k = k if k[:1].isalpha() else "s" + k
        src = doc.source(f"FinLit company report, balance sheet, {w['name']}, {now}", link=f"/stocks/{w['symbol']}#financials")
        doc.put(f"{k}.then", D.cell(then, "inr_cr", ago, src))
        doc.put(f"{k}.now", D.cell(last, "inr_cr", now, src))
        span = f"{ago} to {now}"
        doc.put(f"{k}.cut", D.derive("difference", "borrowings then less borrowings now", [f"{k}.then", f"{k}.now"], doc.cells, "inr_cr", span))
        doc.put(f"{k}.chg", D.derive("growth", "the change in borrowings over borrowings then", [f"{k}.now", f"{k}.then"], doc.cells, "pct", span, signed=True))
        cells.append((k, w, then, last))
    k0, k1 = cells[0][0], cells[1][0]
    big = min(cells, key=lambda c: c[3] / c[2])
    first = doc.cells[f"{k0}.now"]["source"]
    most = sum(o[4] > o[3] for _, o in rows) * 2 > len(rows)
    for cid, v in (("n.less", sum(o[4] < o[3] for _, o in rows)), ("n.more", sum(o[4] > o[3] for _, o in rows)), ("n.all", len(rows))):
        doc.put(cid, D.cell(str(v), "text", f"{ago} to {now}", first))
    group = f"{ask['index']} companies"
    points = [{"claim": f"{{n.less}} of the {{n.all}} companies compared owe less than in {ago}.", "meaning": "Owing more: {n.more}. A growing company often borrows more, so a rise is not a fault in itself."}]
    gone = [str(w["name"]) for _, w, _, last in cells if last == 0]
    if most:
        points.insert(0, {"claim": f"{cells[1][1]['name']} comes next, with a cut of {{{k1}.cut}}.", "meaning": f"It went from {{{k1}.then}} to {{{k1}.now}}." + (" The cuts after the first are small beside it." if cells[0][2] - cells[0][3] > 5 * (cells[1][2] - cells[1][3]) else "")})
    if big[0] != k0 and not gone:
        size = doc.put(f"{big[0]}.size", D.derive("size", "the size of the change", [f"{big[0]}.chg"], doc.cells, "pct", f"{ago} to {now}"))
        points.append({"claim": f"{big[1]['name']} cut the largest part of what it owed: {{{size}}}.", "meaning": f"It went from {{{big[0]}.then}} to {{{big[0]}.now}}."})
    points.append({"claim": "Less debt is not always debt repaid.", "meaning": "Splitting off or selling a business takes its loans away too. The figures show what was owed at each year's end, not how it fell." + ("" if gone else " What is owed on leases, such as an airline's aircraft, may stand outside them.")})
    if gone:
        points.append({"claim": f"{_join(gone)} had no borrowings left at the end of {now}.", "meaning": "What is owed on leases, such as an airline's aircraft or a shop's rent, may stand outside this figure for any company."})
    left = [f"{w['name']} is not ranked, because {SPLIT[w['symbol']][1]}." for w in split]
    if lenders:
        left.append(f"Banks, lenders and insurers are left out, because borrowing is part of their business: {_join([str(w['name']) for w in lenders])}.")
    if out:
        left.append(f"FinLit doesn't hold borrowings for both years, on the same dates, for {_join(out)}.")
    return D.with_sources({"v": D.VERSION, "type": "ranking", "subject": {"kind": "market", "id": re.sub(r"[^a-z0-9]+", "-", ask["index"].lower()) + "-debt", "name": f"{group}: borrowings"}, "private": False, "cells": doc.cells,
        "links": {str(w["name"]): f"/stocks/{w['symbol']}" for _, w, _, _ in cells}, "blocks": [
            {"kind": "verdict", "text": f"{cells[0][1]['name']} cut its borrowings the most of the {group}: by {{{k0}.cut}}, from {{{k0}.then}} in {ago} to {{{k0}.now}} in {now}. " + ("Most of the others owe more: {n.more} of the {n.all} compared." if most else f"{cells[1][1]['name']} came next, with a cut of {{{k1}.cut}}.")},
            {"kind": "scope", "text": "Borrowings at the end of each financial year, for the companies in the index today that are not lenders or insurers. Ranked by the amount in rupees."},
            {"kind": "table", "title": f"Largest cuts in borrowings, {ago} to {now}", "columns": [{"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "then", "label": f"Owed, {ago}", "type": "money", "priority": 2},
                {"key": "now", "label": f"Owed, {now}", "type": "money", "priority": 1}, {"key": "cut", "label": "Cut by", "type": "money", "priority": 1}, {"key": "chg", "label": "Change", "type": "percent", "priority": 2}],
             "rows": [{"good": "none", "cells": {"name": {"text": w["name"]}, **{c: {"cell": f"{k}.{c}"} for c in ("then", "now", "cut", "chg")}}} for k, w, _, _ in cells]},
            {"kind": "points", "title": "What stands out", "items": points},
            *([{"kind": "nothold", "text": " ".join(left)}] if left else []),
            {"kind": "sources", "items": doc.sources},
            {"kind": "followups", "items": [{"text": f"Has {cells[0][1]['name']} been growing over the last five years?"}, {"text": f"How were {F.whose(cells[1][1]['name'])} latest results?"}]}]})
