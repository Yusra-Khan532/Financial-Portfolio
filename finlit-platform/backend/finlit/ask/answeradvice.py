"""Fills the answer document for a question that asks for a decision ("should I buy X", "is X a good buy", "X target price"): FinLit describes and
never advises, so the answer says that first, then gives what a reader would weigh: what stands for the company and what against, in its own
figures, what the decision depends on, and what the next results will show.

No line says buy, sell, hold, cheap or expensive, and no price ahead is given. On the base of ask/answerabout.py. Pure: tested
(tests/test_answer_advice.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from . import answerabout as A
from . import answerdoc as D
from . import answerfill as F
from .advice import advice_intent

_AHEAD = frozenset({"target", "direction", "where_price", "prediction"})        # advice.RULES that ask where a price will go
RATIOS = {"pe": ("P/E", "The share price against a year's profit: a higher number means more is paid for each rupee of it."),
          "pb": ("P/B", "The share price against the assets behind each share."),
          "roce": ("Return on capital (ROCE)", "The yearly profit made on the money put into the business."),
          "roe": ("Return on equity (ROE)", "The yearly profit made on the shareholders' money."),
          "debt_to_equity": ("Debt against equity", "What is borrowed for each rupee of the owners' money.")}


def _short(text: str) -> str:
    """The first sentence of a point, for the opening line."""
    head = re.sub(r"^In the .{4,20} quarter: ", "", text).split(". ")[0].rstrip(".")
    plain = re.match(r"(?:Sales|Profit|Net|Operating|It|Its|Income|Interest|Total|Costs|Cash|Tax|More|Less|Before|Lending|Other|The|A|An|Expenses|Bad)\b", head)          # a company's name keeps its capital
    return head[0].lower() + head[1:] if plain else head


def _history(who: Dict[str, Any]) -> Any:
    """(lowest, highest, "FY22 to FY26") of the P/E of the years held, loss years left out; None with fewer than three. The member's own plan has
    decided before this whether the years are in the ratios at all."""
    held = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    vh = held.get("valuationHistory") if isinstance(held.get("valuationHistory"), dict) else {}          # type: ignore[union-attr]
    got = zip(vh.get("periods") or [], (vh.get("rows") or {}).get("pe") or [])                             # type: ignore[union-attr]
    vals = [(str(p), round(float(v), 1)) for p, v in got if p and isinstance(v, (int, float)) and v > 0]
    return (min(v for _, v in vals), max(v for _, v in vals), f"{vals[0][0]} to {vals[-1][0]}") if len(vals) >= 3 else None


def advice(who: Dict[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """The two sides of the question for one company; None when FinLit holds neither its years nor anything on either side."""
    b = A._Base(who)
    y, x = b.y, b.y.x
    if x is None:
        return None
    sides = b.sides(("What stands for it", "What stands against it"), True)
    if sides is None:
        return None
    rows: List[Dict[str, Any]] = []
    if b.s.q is not None:
        for key in ("pe", "roce", "debt_to_equity") if x.kind == "company" else ("pe", "pb", "roe"):
            c = b.s.ratio(key)
            name, means = RATIOS[key]
            span = b.s.own.cells[c["cell"][2:]]["period"] if "cell" in c else ""
            if "cell" in c or c.get("blank") != "not held":
                rows.append({"good": "none", "cells": {"name": {"text": name}, "now": c, "when": {"text": span} if span else {"blank": "not shown"}, "means": {"text": means}}})
    table = {"kind": "table", "title": "What is paid, and for what", "columns": [
        {"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "now", "label": "Now", "type": "number", "priority": 1},
        {"key": "when", "label": "Period", "type": "text", "priority": 3}, {"key": "means", "label": "What it means", "type": "text", "priority": 2}], "rows": rows} if len(rows) >= 2 else None
    ahead = advice_intent(question) in _AHEAD
    lead = "FinLit gives no price target and doesn't say where a price will go." if ahead else "FinLit describes and doesn't advise."
    good, bad = (sides[s]["points"] for s in ("left", "right"))
    room = {**{f"y.{k}": c for k, c in y.own.cells.items()}, **{f"q.{k}": c for k, c in b.s.own.cells.items()}}
    now = b.quarter()
    pe = rows[0]["cells"]["now"] if rows else {}
    price = f"The price is {{{pe['cell']}}} a year's profit" if "cell" in pe else "A price against profit says little here: it made a loss" if pe.get("blank") == "none, a loss" else ""
    held = _history(who)
    if held and price and "cell" in pe:
        doc_src = b.doc.source(f"FinLit company report, ratios by year, {b.name}", link=f"/stocks/{who['symbol']}#ratios")
        for cid, v in (("pe.low", held[0]), ("pe.high", held[1])):
            b.doc.put(cid, D.cell(v, "x", held[2], doc_src))
        price += f" ({{pe.low}} to {{pe.high}} in {held[2]})"
    room |= b.doc.cells
    told = f"{price}. " if price else ""
    quarter = f"{now}. " if now else ""
    brief = re.match(r"In the (.+?) quarter its net profit (rose|fell) (\{[\w.]+\}) on a year earlier", now or "")
    if brief:
        quarter = f"Net profit {brief[2]} {brief[3]} on the year in the {brief[1]} quarter. "
    tries = [f"{lead} {told}{quarter}For it: {_short(g)}. Against it: {_short(w)}." for g in good[:3] for w in bad[:3]] + \
        [f"{lead} {quarter}For it: {_short(g)}. Against it: {_short(w)}." for g in good[:3] for w in bad[:3]] + [f"{lead} {told}{quarter}Against it: {_short(w)}." for w in bad[:3]] + [f"{lead} {told}{quarter}For it: {_short(g)}." for g in good[:3]]
    if not good or not bad:                                # with one side empty the line says so
        tries = []
    tries += [f"{lead} For {b.name}: {_short(g)}. Against it: {_short(w)}." for g in good[:1] for w in bad[:1]] or \
        [f"{lead} For {b.name}: {_short(g)}. Nothing stood out against it in FinLit's figures." for g in good[:1]] or [f"{lead} Against {b.name}: {_short(w)}. Nothing stood out for it in FinLit's figures." for w in bad[:1]]
    verdict = next((t for t in tries if D.words_in(t, room) <= F.VERDICT_WORDS), f"{lead} What stands for {b.name} and what stands against it are below.")
    depends = [{"claim": "How long the money can stay invested.", "meaning": "A share price can stay below what was paid for it for years, even when the company does well."},
               {"claim": "How much of the whole is in one company, or one kind of business.", "meaning": "A bad year for one company matters more when it is a large part of the money."}]
    if rows and "cell" in rows[0]["cells"]["now"]:
        depends.insert(0, {"claim": f"How much growth the price already counts on: it is {{{rows[0]['cells']['now']['cell']}}} a year's profit.", "meaning": "The more is paid for each rupee of profit, the more the profit has to grow to match it."})
    blocks = {"table": table, "twosides": sides, "points": {"kind": "points", "title": "What the decision depends on", "items": depends}, "watch": b.watch(who.get("next")),
              "nothold": {"kind": "nothold", "text": "This is not advice. FinLit doesn't know your goals, your other money or how much of a loss you could take; a SEBI-registered investment adviser can look at those with you."}}
    ended = f"; latest quarter ended {D.day(b.s.q['ends'][b.s.q['i']])}" if b.s.q else ""
    follow = [f"How is {b.name} valued against its own history?", f"What went well and what did not in {F.whose(b.name)} latest results?", f"How has {b.name} changed over the last five years?"]
    return b.finish("advice", verdict, f"{b.name}: years {y.first} to {y.last}{ended}; {x.q['basis']}.", blocks, follow)
