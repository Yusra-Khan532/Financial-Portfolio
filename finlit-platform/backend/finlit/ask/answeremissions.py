"""One company's carbon emissions (ESG-01): Scope 1 and 2, two years side by side, from the sustainability part (the BRSR) of its own annual
report as FinLit's rules read it (kpireg/esg.py, reader brsr-1), each figure with its page. Scope 3 is not read, and is said so. Two years are set
beside each other only when one report prints both, so that both are counted the same way. The figures are open to every plan, as on
/api/industry-facts/esg. Pure but for read(): tests/test_answer_emissions.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from .answerholders import _finish

SCOPES = (("scope1_t", "Scope 1", "From what it burns and runs itself: furnaces, boilers, vehicles."),
          ("scope2_t", "Scope 2", "From making the electricity and heat it buys."))
FAR = 50.0                                                 # percent: above it the two years are given and not compared, as nothing read says why
LEVEL = 1.0                                                # percent: a smaller change is "about the same"
_ASKS = re.compile(r"\b(?:carbon|greenhouse gas|ghg|co2)\b.{0,30}\b(?:emissions?|footprint|output)\b|\bscope (?:1|2|3|one|two|three)\b|\bemissions\b|"
                   r"\b(?:carbon|greenhouse gas(?:es)?|ghgs?|co2)\b.{0,60}\bemit(?:s|ted|ting)?\b|\bemit(?:s|ted|ting)?\b.{0,60}\b(?:carbon|greenhouse gas(?:es)?|ghgs?|co2)\b", re.I)
_ELSE = re.compile(r"\b(?:norms?|standards?|bs[- ]?(?:6|vi)|cafe|credits?|tax|trading|cbam|border|market|price|rules?|regulations?|targets?|net[- ]?zero|pledge|why|should i|intensity|per (?:tonne|ton|unit|rupee|crore|employee)|peers?|rivals?|industry|sector)\b", re.I)


def asked(question: str) -> bool:
    """Whether a question is about how much a company emits: not the rules on emissions, a price of carbon, its goals or its reasons. Pure."""
    return bool(_ASKS.search(question or "")) and not _ELSE.search(question or "")


async def read(pool: Any, sym: str) -> List[Dict[str, Any]]:
    """The company's Scope 1 and 2 rows, the newest report first."""
    from ..kpireg import brsr
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT kpi, period, period_end, value, basis, link, filed, page FROM kpi_rule_values WHERE symbol = $1 AND reader = $2 "
                                "AND kpi = ANY($3::text[]) ORDER BY filed DESC NULLS LAST, link, period_end DESC", sym, brsr.READER, [k for k, _, _ in SCOPES])
    return [dict(r) for r in rows]


def _report(rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], str]:
    """(the rows of the newest report, its own newest year). Two different values for one scope and year in it: neither is taken."""
    for link in dict.fromkeys(r["link"] for r in rows):
        mine = [r for r in rows if r["link"] == link]
        said: Dict[Tuple[str, str], set] = {}
        for r in mine:
            said.setdefault((r["kpi"], r["period"]), set()).add(float(r["value"]))
        return [r for r in mine if len(said[r["kpi"], r["period"]]) == 1], max(mine, key=lambda r: r["period_end"])["period"]
    return [], ""


def _sized(v: float) -> Tuple[float, str]:
    """A weight as a sentence says it: (28.5, "million tonnes"), (75200, "tonnes")."""
    return (round(v / 1e6, 1), "million tonnes") if v >= 1e6 else (round(v), "tonnes")


def emissions(sym: str, name: str, rows: Sequence[Dict[str, Any]], question: str = "") -> Optional[Dict[str, Any]]:
    """The document, or None without a scope for the newest report's newest year."""
    mine, year = _report([r for r in rows if isinstance(r.get("value"), (int, float)) and r["value"] >= 0])
    held = {(r["kpi"], r["period"]): r for r in mine}
    now = [k for k, _, _ in SCOPES if (k, year) in held]
    if not now:
        return None
    before = max((p for _, p in held if p != year), default="", key=lambda p: next(r["period_end"] for r in mine if r["period"] == p))
    doc = F._Doc(sym)
    filed = str(mine[0].get("filed") or "")[:10]
    src = doc.source(f"{name}, annual report, sustainability section (BRSR)", link=mine[0]["link"], **({"date": filed} if D.day(filed) else {}))
    for k, p in held:
        doc.put(f"{k[:6]}.{p.lower()}", D.cell(round(held[k, p]["value"]), "count", p, src))
    both, pair = len(now) == 2, before and all((k, before) in held for k in now)
    ids = {p: [f"{k[:6]}.{p.lower()}" for k in now] for p in (year, before) if p == year or pair}
    if both:
        for p, inputs in ids.items():
            doc.put(f"both.{p.lower()}", D.derive("sum", "Scope 1 and Scope 2 added up", inputs, doc.cells, "count", p))
    line = "both" if both else now[0][:6]
    total = doc.cells[f"{line}.{year.lower()}"]["value"]
    size, unit = _sized(total)
    doc.put("size", D.cell(size, "num", year, src))
    what = "Scope 1 and Scope 2 together" if both else dict((k, t) for k, t, _ in SCOPES)[now[0]] + " alone"
    way = ""
    past = doc.cells[f"{line}.{before.lower()}"]["value"] if pair else 0
    apart = bool(pair) and (past <= 0 or abs(total / past - 1) * 100 > FAR)
    if apart:
        then, of = _sized(past)
        doc.put("then", D.cell(then, "num", before, src))
    elif pair:
        doc.put("chg", D.derive("growth", "the change on the year before", [f"{line}.{year.lower()}", f"{line}.{before.lower()}"], doc.cells, "pct", f"{before} to {year}", signed=True))
        c = doc.cells["chg"]["value"]
        doc.put("by", D.cell(round(abs(c), 1), "pct", f"{before} to {year}", src))
        way = f"about the same as in {before}" if abs(c) < LEVEL else f"{{by}} {'less' if c < 0 else 'more'} than in {before}"
    first = f"{name} emitted {{size}} {unit} of CO2 equivalent in {year}, {what}" + (
        f", and {{then}} {of} in {before}. The report may count more or fewer sites in one of the years, so the two aren't compared." if apart else f": {way}." if way else ". FinLit holds no earlier year from the same report, so it can't say whether they are falling.")
    third = bool(re.search(r"\bscope (?:3|three)\b|\b3\b", question, re.I))
    first += " FinLit doesn't hold its Scope 3." if third else ""
    cols = [{"key": "name", "label": "Tonnes of CO2 equivalent", "type": "text", "priority": 1}, *([{"key": "then", "label": before, "type": "number", "priority": 2}] if pair else []),
            {"key": "now", "label": year, "type": "number", "priority": 1}, {"key": "means", "label": "What it counts", "type": "text", "priority": 2}]
    table = [{"good": "none", "cells": {"name": {"text": t}, **({"then": {"cell": f"{k[:6]}.{before.lower()}"}} if pair else {}), "now": {"cell": f"{k[:6]}.{year.lower()}"}, "means": {"text": m}}}
             if k in now else {"good": "none", "cells": {"name": {"text": t}, **({"then": {"blank": "not read"}} if pair else {}), "now": {"blank": "not read"}, "means": {"text": m}}} for k, t, m in SCOPES]
    if both:
        table.append({"good": "none", "cells": {"name": {"text": "Both together"}, **({"then": {"cell": f"both.{before.lower()}"}} if pair else {}), "now": {"cell": f"both.{year.lower()}"}, "means": {"text": "The two added up."}}})
    pages = sorted({int(held[k, year]["page"]) for k in now if held[k, year].get("page")})
    for n, pg in enumerate(pages):
        doc.put(f"page{n}", D.cell(pg, "count", f"annual report for {year}", src))
    points = [{"claim": "Emissions move with output.", "meaning": "A plant that makes more emits more. Set them beside what the company produced before calling a fall an improvement."},
              {"claim": "Companies draw the line around their business differently.", "meaning": "Some count only the listed company, others the whole group. The report says which, so check it before you compare two companies."}]
    lacks = [t for k, t, _ in SCOPES if k not in now]
    missing = ("Scope 3 is what its suppliers and customers emit. FinLit's reading of these reports doesn't take it." +
               (f" It found no clear {' or '.join(lacks)} figure in this report either." if lacks else "") + " The report itself, linked below, may give it.")
    return _finish("figure", sym, name, doc, first, f"From its annual report{f' of {D.day(filed)}' if D.day(filed) else ''}, the part every large listed company fills in for SEBI"
                   + (f", page {' and '.join(f'{{page{n}}}' for n in range(len(pages)))} of the file." if pages else "."),
                   [{"kind": "table", "title": f"{F.whose(name)} emissions" + (f", {before} and {year}" if pair else f", {year}"), "columns": cols, "rows": table, "source": src},
                    {"kind": "points", "title": "How to read them", "items": points}, {"kind": "nothold", "text": missing, "source": src}],
                   (f"What are the main risks to {F.whose(name)} business?", f"How were {F.whose(name)} latest results?", f"What does {name} do?"))
