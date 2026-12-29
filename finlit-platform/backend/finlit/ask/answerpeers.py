"""Three questions about one company that need more than its own lines (ANSWER-PRESENTATION.md, 5.1): what growth its price already counts on, whether
it is gaining on its peers, and how its margin stands beside theirs. Figures FinLit holds, sums a reader can redo, and never a view of the
share. Pure: tested (tests/test_answer_peers.py)."""
from __future__ import annotations

import re
from statistics import median
from typing import Any, Dict, List, Mapping, Optional, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answersplit, companywords
from .answercalc import dcf_value
from .answerholders import _finish

_PRICED = re.compile(r"\breverse[- ]dcf\b|\bgrowth\b.{0,30}\b(?:built|baked|priced) in(?:to)?\b|\bgrowth\b.{0,40}\b(?:price|market)\b.{0,20}\b(?:assum\w+|impl\w+|count\w* on)\b", re.I)
_GAIN = re.compile(r"\b(?:gain|los)(?:ing|ed|t|s|e)?\b.{0,25}\bshare\b.{0,25}\b(?:peers?|rivals?|competitors?|competition)\b", re.I)
WANTED, LATER, YEARS = 12.0, 5.0, 10                       # the calculator's example: the return wanted, the growth after, the years
MOST = 7
NEAR = 1.0                                                 # points a year of growth: closer than this to the peers' middle is level with them


def asked(question: str) -> Optional[str]:
    return "priced" if _PRICED.search(question or "") else "gaining" if _GAIN.search(question or "") else None


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def implied(worth: float, cash: float, wanted: float = WANTED, later: float = LATER) -> Optional[float]:
    """The yearly growth at which the cash still to come adds up to `worth`; None when no growth from -50% to 200% does."""
    lo, hi = -50.0, 200.0
    if cash <= 0 or not dcf_value(cash, lo, wanted, later, YEARS) <= worth <= dcf_value(cash, hi, wanted, later, YEARS):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if dcf_value(cash, mid, wanted, later, YEARS) < worth else (lo, mid)
    return round((lo + hi) / 2, 1)


def priced(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The growth in free cash flow that today's market value counts on, on stated assumptions. A lender has no such sum: None."""
    fin = who.get("fin") if isinstance(who.get("fin"), dict) else {}
    year = fin.get("yearly") or {}                                                                                   # type: ignore[union-attr]
    ratios = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    latest = ratios.get("latest") or {}                                                                              # type: ignore[union-attr]
    cap = _num((latest.get("market_cap") or {}).get("value"))
    cf, bs = year.get("cf") or {}, year.get("bs") or {}
    flows = [(str(p), _num(v)) for p, v in zip(cf.get("periods") or [], (cf.get("rows") or {}).get("free_cash_flow") or [])]
    if who.get("lender") or not cap or not flows or flows[-1][1] is None or who["symbol"] in answersplit.SPLITS:
        return None
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    p, cash = flows[-1]
    at = {str(q): i for i, q in enumerate(bs.get("periods") or [])}.get(p)
    owed, kept = (_num(F._at(bs.get("rows") or {}, k, at)) for k in ("borrowings", "cash"))
    if owed is None or kept is None:
        return None
    basis = str((fin.get("meta") or {}).get("statement") or "") or None                                              # type: ignore[union-attr]
    on = D.day(str((ratios.get("meta") or {}).get("generatedAt") or "")[:10])                                        # type: ignore[union-attr]
    doc = F._Doc(sym)
    worth = doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")
    flow = doc.source(f"FinLit company report, cash flows, {name}, {flows[max(0, len(flows) - 5)][0]} to {p}", link=f"/stocks/{sym}#financials")
    sheet = doc.source(f"FinLit company report, balance sheet, {name}, {p}", link=f"/stocks/{sym}#financials")
    tool = doc.source("FinLit DCF and reverse valuation calculator", link="/dcf-calculator")
    whole = cap + owed - kept
    doc.put("fcf", D.cell(cash, "inr_cr", p, flow, basis))
    past = [(q, v) for q, v in flows[-5:] if v is not None]
    history = {"kind": "table", "title": f"{F.whose(short)} free cash flow, {past[0][0]} to {past[-1][0]}", "columns": [{"key": "year", "label": "Year", "type": "text", "priority": 1}, {"key": "v", "label": "Free cash flow", "type": "money", "priority": 1}],
               "rows": [{"good": "none", "cells": {"year": {"text": q}, "v": {"cell": doc.put(f"f.{q.lower()}", D.cell(v, "inr_cr", q, flow, basis))}}} for q, v in past]} if len(past) >= 2 else None
    follow = ("What is a DCF?", f"How is {short} valued against its own history?", f"How has {short} changed over the last five years?")
    g = implied(whole, cash) if cash and cash > 0 else None
    if g is None:
        why = "was below zero" if (cash or 0) < 0 else "was nil" if not cash else "was very small beside its market value"
        return _finish("howto", sym, name, doc, f"The sum can't be done for {name}: its free cash flow {why} in {p}, at {{fcf}}, and a reverse DCF needs cash flow to grow from.",
                       f"{name}, yearly cash flows; {basis or 'as filed'}.", [history, {"kind": "points", "title": "What to know", "items": [
                           {"claim": "A reverse DCF starts from the price.", "meaning": "It finds the yearly growth in free cash flow that would add up to that price."},
                           {"claim": "Cash flow below zero often means heavy spending.", "meaning": "A company building plants or stores pays first and earns later. Its price then rests on years that have not come yet."}]}], follow)
    doc.put("cap", D.cell(round(cap, 1), "inr_cr", f"on {on}" if on else "latest", worth))
    doc.put("owed", D.cell(owed, "inr_cr", f"end of {p}", sheet, basis))
    doc.put("kept", D.cell(kept, "inr_cr", f"end of {p}", sheet, basis))
    doc.put("whole", D.cell(round(whole, 1), "inr_cr", "worked out from these figures", worth))
    said = "an assumption"
    for cid, v, unit in (("r", WANTED, "pctn"), ("later", LATER, "pctn"), ("n", YEARS, "count")):
        doc.put(cid, D.cell(v, unit, said, tool))
    doc.put("g", D.cell(g, "pct", "worked out on these assumptions", tool))
    row = lambda text, cid: {"good": "none", "cells": {"name": {"text": text}, "v": {"cell": cid}}}                  # noqa: E731
    cols = lambda a, b: [{"key": "name", "label": a, "type": "text", "priority": 1}, {"key": "v", "label": b, "type": "number", "priority": 1}]          # noqa: E731
    goes_in = {"kind": "table", "title": "What goes in", "columns": cols("Figure", "Value"), "rows": [
        row("Market value of its shares", "cap"), row("Borrowings", "owed"), row("Cash held", "kept"), row("What the whole business is priced at", "whole"), row(f"Free cash flow, {p}", "fcf"),
        row("Return wanted a year, assumed", "r"), {**row("Growth a year after that, assumed", "later"), "detail": True}]}          # line one says it already
    mean = sum(v for _, v in past) / len(past)
    tries = [("Return wanted one point higher", implied(whole, cash, WANTED + 1)), ("Return wanted one point lower", implied(whole, cash, WANTED - 1)), ("Growth afterwards one point lower", implied(whole, cash, WANTED, LATER - 1)),
             (f"Starting from the average free cash flow of {past[0][0]} to {past[-1][0]}", implied(whole, mean) if len(past) >= 3 else None)]
    rows = [row(text, doc.put(f"if.{i}", D.cell(v, "pct", "worked out on these assumptions", tool))) for i, (text, v) in enumerate(tries) if v is not None]
    changes = {"kind": "table", "title": "The growth in the price, if one thing changes", "columns": cols("If", "Growth a year"), "rows": rows} if len(rows) >= 2 else None
    points: List[Dict[str, Any]] = []
    past_growth = _num((latest.get("profit_cagr_5y") or {}).get("value"))
    if past_growth is not None:
        doc.put("pg", D.cell(round(past_growth, 1), "pct", "the last five years", worth))
        points.append({"claim": "Its net profit grew {pg} a year over the last five years.", "meaning": "Profit and free cash flow are not the same, but it shows the pace the business has kept so far."})
    low, high = min(v for _, v in past), max(v for _, v in past)
    if len(past) >= 3 and (low <= 0 or high > 2 * low):
        points.append({"claim": "Its free cash flow has swung from year to year.", "meaning": f"The answer hangs on the year it starts from. {p} was {{fcf}}; the table above has the others."})
    points += [{"claim": "It says what the price assumes, not what will happen.", "meaning": "The return wanted and the later growth are choices. Another pair gives another answer."}]
    verdict = f"At today's price, {name} would need its free cash flow to grow about {{g}} a year for {{n}} years. That is for a return of {{r}} a year, with growth of {{later}} after that."
    return _finish("howto", sym, name, doc, verdict, f"A reverse DCF on {F.whose(short)} own figures{f' as of {on}' if on else ''}; {basis or 'as filed'}. The return and the later growth are FinLit's example, not a forecast.",
                   [goes_in, {"kind": "definition", "term": "How it is worked out", "text": "The yearly growth at which all the free cash flow still to come, brought back to today at the return wanted, adds up to what the business is priced at.", "source": tool}, changes, history,
                    {"kind": "points", "title": "What to know", "items": points} if len(points) >= 2 else None,
                    {"kind": "nothold", "text": f"FinLit doesn't give a value of its own for {name}, and this isn't one."}], follow)


def _duty(sym: str) -> str:
    return companywords.counted(sym)[1]


def gaining(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Its sales growth beside its peers': what the figures held can say of ground gained or lost. None without three peers' growth."""
    from .answervalue import _held, compared
    held = _held(who)
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    if not held or compared(held[0][1]) is None or sym in answersplit.SPLITS:
        return None
    pl = (((who.get("fin") or {}).get("yearly") or {}).get("pl") or {}) if isinstance(who.get("fin"), dict) else {}
    span = min(len(pl.get("periods") or []) - 1, 5) if pl.get("periods") else 5
    peers = [(s, f) for s, f in held[1:] if compared(f) is not None and s not in answersplit.SPLITS]
    day = max((str(f.get("as_of"))[:10] for _, f in held if D.day(str(f.get("as_of"))[:10])), default="")
    if len(peers) < 3 or span < 2 or not day:
        return None
    names = {**(who.get("names") or {}), sym: short}
    doc = F._Doc(sym)
    src = doc.source(f"FinLit company report, peers, {name}", link=f"/stocks/{sym}#peers", date=day)
    when = f"as of {D.day(day)}"
    g = {s: round(float(f["sales_cagr"]), 1) for s, f in [held[0], *peers]}
    rows = []
    sized = any(_num(f.get("market_cap")) for _, f in [held[0], *peers])          # a column with nothing in it is not drawn
    for s, f in sorted([held[0], *peers], key=lambda t: -g[t[0]]):
        cap = _num(f.get("market_cap"))
        rows.append({"good": "none", "cells": {"name": {"text": names[s]}, "g": {"cell": doc.put(f"{F.cell_key(s)}.g", D.cell(g[s], "pct", when, src))},
                                               **({"cap": {"cell": doc.put(f"{F.cell_key(s)}.cap", D.cell(round(cap, 1), "inr_cr", when, src))} if cap else {"blank": "not held"}} if sized else {})}})
    mid = round(median(g[s] for s, _ in peers), 1)
    doc.put("mid", D.cell(mid, "pct", when, src))
    rows.append({"good": "none", "cells": {"name": {"text": "Middle of the peers"}, "g": {"cell": "mid"}, **({"cap": {"blank": "not worked out"}} if sized else {})}})
    F.short_table(rows, (), {names[s]: g[s] for s, _ in peers}, mid)
    mine, n = g[sym], len(peers)
    slower = sum(1 for s, _ in peers if g[s] < mine)
    of, k = F.NUMBERS[n], F.NUMBERS[slower]
    rank = f"faster than all {of}" if slower == n else f"slower than all {of}" if not slower and all(g[s] > mine for s, _ in peers) else f"faster than {k} of the {of}" if slower else f"no faster than any of the {of}"
    faster = sum(1 for s, _ in peers if g[s] > mine)
    way = "at about the same pace as the middle of its peers" if abs(mine - mid) <= NEAR else "faster than most of its peers" if slower * 2 > n else "slower than most of its peers" if faster * 2 > n else f"{'faster' if mine > mid else 'slower'} than the middle of its peers"
    verdict = f"{F.whose(name)} sales have grown {way}. They grew {{{F.cell_key(sym)}.g}} a year over {F.NUMBERS[span]} years, {rank} listed peers FinLit compares it with; their middle was {{mid}}."
    points = [{"claim": "Growing faster than its peers means a larger part of their combined sales.", "meaning": "It says nothing of rivals that are not listed, or of companies outside this list."},
              {"claim": "Sales can grow by buying another company.", "meaning": "Growth that was bought counts here too, so look at how each one grew."}]
    duty = _duty(sym)
    if duty:
        points.append({"claim": f"{F.whose(short)} sales count a duty from {duty}.", "meaning": "It collects the duty and pays it on, so its growth is a little higher on paper."})
    bars = sorted([(names[s], g[s]) for s, _ in [held[0], *peers]] + [("Middle of the peers", mid)], key=lambda t: -t[1])
    chart = {"kind": "chart", "form": "bar", "unit": "pct", "title": f"{F.whose(short)} sales growth is {'level with' if abs(mine - mid) <= NEAR else 'above' if mine > mid else 'below'} the middle of its peers", "x": [a for a, _ in bars], "series": [{"name": "Sales growth a year", "values": [v for _, v in bars]}],
             "marks": [i for i, (a, _) in enumerate(bars) if a in (short, "Middle of the peers")], "source": src}
    out = _finish("measure", sym, name, doc, verdict, f"FinLit answers this as: \u201cHave its sales grown faster than its peers'?\u201d Growth is taken over up to five years, {when}. It is not a market share, which needs the whole market's sales.",
                  [{"kind": "table", "title": f"Sales growth, {short} and its peers", "columns": [{"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "g", "label": "Sales growth a year, up to 5 years", "type": "percent", "priority": 1},
                                                                                                 *([{"key": "cap", "label": "Market value", "type": "money", "priority": 2}] if sized else [])], "rows": rows}, chart, {"kind": "points", "title": "How to read it", "items": points}],
                  (f"How has {short} changed over the last five years?", f"How were {F.whose(short)} latest results?", f"Compare {short} and {names[peers[0][0]]}"))
    out["links"] = {names[s]: f"/stocks/{s}" for s, _ in [held[0], *peers]}
    return out


def margins(doc: Any, who: Mapping[str, Any], near: Mapping[str, Tuple[str, Any]], line: str) -> Optional[Tuple[Dict[str, Any], str]]:
    """(table, sentence): its margin in the newest full year beside each peer's in the same year. None without a peer's figure."""
    key = {"opm": "opm", "npm": "npm"}.get(line)
    mine = (((who.get("ratios") or {}).get("latest") or {}).get(key or "") or {}) if isinstance(who.get("ratios"), dict) else {}
    year, v = str(mine.get("period") or ""), _num(mine.get("value"))
    if key is None or v is None or not re.fullmatch(r"FY\d{2}", year):
        return None
    got: List[Tuple[str, str, float, str]] = [(who["symbol"], who.get("short") or who["name"], v, year)]
    for s, (n, ratios) in list(near.items())[:MOST]:
        r = ((ratios or {}).get("latest") or {}).get(key) or {}
        w = _num(r.get("value"))
        if w is not None and str(r.get("period")) == year and answersplit.one_year(s, year):
            got.append((s, n, w, year))
    if len(got) < 2:
        return None
    rows = []
    for s, n, w, _ in sorted(got, key=lambda t: -t[2]):
        src = doc.source(f"FinLit company report, ratios, {n}", link=f"/stocks/{s}#ratios")
        rows.append({"good": "none", "cells": {"name": {"text": n}, "v": {"cell": doc.put(f"peer.{F.cell_key(s)}", D.cell(round(w, 1), "pct", year, src))}}})
    theirs = [t[2] for t in got[1:]]
    F.short_table(rows, [f(got[1:], key=lambda t: t[2])[1] for f in (min, max)], {t[1]: t[2] for t in got[1:]}, median(theirs))
    n = F.NUMBERS[len(theirs)]
    all_ = "both" if len(theirs) == 2 else f"all {n}"
    place = f"above {all_}" if v > max(theirs) else f"below {all_}" if v < min(theirs) else f"above {F.NUMBERS[sum(1 for t in theirs if t < v)]} of the {n}"
    what = "operating margin" if line == "opm" else "net profit margin"
    span = f"{{peer.{F.cell_key(min(got[1:], key=lambda t: t[2])[0])}}} {'and' if len(theirs) == 2 else 'to'} {{peer.{F.cell_key(max(got[1:], key=lambda t: t[2])[0])}}}"
    with_ = f"{place} peers FinLit holds it for: theirs {'were' if len(theirs) == 2 else 'ran from'} {span}" if len(theirs) > 1 else f"against {{peer.{F.cell_key(got[1][0])}}} at {got[1][1]}, the one peer FinLit holds it for"
    return ({"kind": "table", "title": f"{what.capitalize()} beside its peers, {year}", "columns": [{"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "v", "label": f"{what.capitalize()}, {year}", "type": "percent", "priority": 1}], "rows": rows},
            f"{F.whose(who['name'])} {what} was {{peer.{F.cell_key(who['symbol'])}}} in {year}, {with_}.")
