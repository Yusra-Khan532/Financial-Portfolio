"""Task #887 (UPGRADE-PLAN.md L1a): the per-company KPI table of a registry industry, the job that reads its filings by rules, and the routes.

The table: every listed company FinLit classifies in the industry (company_classification, at the NSE level asked: the industry or one basic
industry), each KPI of the registry, the last five quarters. A cell is either a value with its document, page, date and the line it was copied
from, or no value with the reason, worked out from what FinLit keeps (never 0.00, never a guess):
- `due`: the quarter's results are not due yet (SEBI allows 45 days after a quarter, 60 after the year's last);
- `no_document`: FinLit keeps no results filing, presentation or call transcript of the company for the quarter;
- `not_kept`: the KPI is printed in another document (a CASA ratio is in the presentation) and FinLit keeps only the results filing;
- `not_read`: the document is kept but not read for its KPIs yet;
- `not_printed`: the documents were read and do not print it (with the registry's reason; for a KPI the regulator's format requires, the reason
  says FinLit could not read the line, so the blank is FinLit's, never the company's).
The coverage (cells filled and not, by reason and by KPI) is measured from the same table, so a pull request states it from the live data.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .. import jsonx
from . import bank_deck as BD
from . import bank_results as BR
from . import deck_more as DM
from . import results_derived as RDV
from . import deck_results as DR
from . import insurance_results as IR
from . import life_deck as LD
from . import nbfc_deck as ND
from . import nbfc_results as NR
from . import registry as R

log = logging.getLogger("finlit.kpireg")

QUARTERS = 5
KINDS = (R.RESULTS, R.DECK, R.CALL, "Investor day")
KIND_RANK = {R.RESULTS: 0, R.DECK: 1, "Investor day": 2, R.CALL: 3}


# ---------------------------------------------------------------------------------------------------- quarters (pure)
def quarter_end_on_or_before(d: date) -> date:
    for m, day in ((12, 31), (9, 30), (6, 30), (3, 31)):
        e = date(d.year, m, day)
        if e <= d:
            return e
    return date(d.year - 1, 12, 31)


def due_by(end: date) -> date:
    """The last day for a quarter's results: 45 days after a quarter, 60 after the year's last (31 March). Pure."""
    return end + timedelta(days=60 if end.month == 3 else 45)


def reports_on(filed: date) -> date:
    """The quarter a results filing, presentation or call of that day reports on: the last quarter ended before it (filed 18 Oct 2026 -> 30 Sep
    2026; filed 20 May 2026 -> 31 Mar 2026). Each document belongs to one quarter only. Pure."""
    return quarter_end_on_or_before(filed - timedelta(days=1))


def quarter_label(end: date) -> str:
    return BR._label_of(end)


def quarters(today: date, newest_seen: Optional[date], n: int = QUARTERS) -> List[date]:
    """The table's quarters, newest first: from the newest quarter any company of the industry has a value or a kept document for (not after
    today's last quarter end), else the newest quarter whose results are due by now. Pure."""
    last = quarter_end_on_or_before(today)
    if newest_seen and newest_seen <= last:
        top = quarter_end_on_or_before(newest_seen)
    else:
        top = last
        while due_by(top) > today:
            top = BR.prev_quarter_end(top)
    out = [top]
    while len(out) < n:
        out.append(BR.prev_quarter_end(out[-1]))
    return out


# ---------------------------------------------------------------------------------------------------- cells (pure)
def _kinds_said(kinds: Sequence[str]) -> str:
    ks = [k.lower() for k in kinds]
    return ks[0] if len(ks) == 1 else ", ".join(ks[:-1]) + " and " + ks[-1]


def _doc(d: Dict[str, Any]) -> Dict[str, Any]:
    return {"kind": d["kind"], "filed": d["filed"].isoformat() if d.get("filed") else None, "link": d["link"],
            **({"title": d["title"]} if d.get("title") else {})}


def _is_read(kpi: R.Kpi, d: Dict[str, Any], read: Dict[str, str]) -> bool:
    """A document is read for a KPI once a reader of that KPI read it: a KPI kept from the segment table (Kpi.segment) counts a results filing as
    read only once the segment reader read it (its reads are in `read` as "seg:<link>", _docs); every other KPI by its own readers. A document
    whose row for the KPI is withdrawn (WITHDRAWN) is not read yet for it, until it is read again."""
    if f"withdrawn:{kpi.id}:{d['link']}" in read:
        return False
    if kpi.segment and d["kind"] == R.RESULTS:
        return ("seg:" + d["link"]) in read
    return d["link"] in read


def reason(kpi: R.Kpi, name: str, end: date, today: date, docs: Sequence[Dict[str, Any]], read: Dict[str, str]) -> Dict[str, Any]:
    """Why a cell has no value, from the documents FinLit keeps for that company and quarter and which of them were read. Pure: tested."""
    q = quarter_label(end)
    if not docs:
        if today <= due_by(end):
            return {"reason": "due", "why": f"{name}'s results for {q} are due by {due_by(end):%d %b %Y}; not filed yet."}
        return {"reason": "no_document", "why": f"FinLit keeps no results filing, investor presentation or call transcript of {name} for {q}."}
    where = [d for d in docs if d["kind"] in kpi.filed]
    if not where:
        kept = sorted({d["kind"] for d in docs}, key=lambda k: KIND_RANK.get(k, 9))
        return {"reason": "not_kept", "why": f"{kpi.name} is printed in the {_kinds_said(kpi.filed)}; FinLit keeps only the {_kinds_said(kept)} of "
                                             f"{name} for {q}. {kpi.not_filed}"}
    done = [d for d in where if _is_read(kpi, d, read)]
    if not done:
        d = min(where, key=lambda x: KIND_RANK.get(x["kind"], 9))
        return {"reason": "not_read", "why": f"The {d['kind'].lower()} of {d['filed']:%d %b %Y} is kept but not read for its KPIs yet.",
                "document": _doc(d)}
    d = min(done, key=lambda x: KIND_RANK.get(x["kind"], 9))
    said = ", ".join(f"the {x['kind'].lower()} of {x['filed']:%d %b %Y}" for x in sorted(done, key=lambda x: KIND_RANK.get(x["kind"], 9)))
    if kpi.required and d["kind"] == R.RESULTS:
        return {"reason": "not_printed", "why": f"Not read from {said}: its format requires {kpi.name}, so FinLit could not read the line by rules; "
                                                f"the figure is in the filing.", "document": _doc(d)}
    return {"reason": "not_printed", "why": f"Not printed in {said}. {kpi.not_filed}", "document": _doc(d)}


def derive_cost(values: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Cost per tonne where the company does not print it (the coordinator, 23 Dec 2026, M6-04): its realisation per tonne less its EBITDA per
    tonne, only when one reader read both from ONE document for ONE quarter, in one unit and on one basis, each read once, and the difference is
    above zero; never when that document's own cost per tonne was read. The basis says how it was made and the quote holds both lines, so the
    figure is checked from the page like any other. Pure."""
    groups: Dict[Tuple[Any, ...], Dict[str, List[Dict[str, Any]]]] = {}
    for v in values:
        if v.get("kpi") in ("realisation", "ebitda_per_tonne", "cost_per_tonne"):
            key = (v["symbol"], v["link"], v["period_end"], v["source"])
            groups.setdefault(key, {}).setdefault(v["kpi"], []).append(v)
    printed = {(v["symbol"], v["link"], v["period_end"]) for v in values if v.get("kpi") == "cost_per_tonne"}
    out: List[Dict[str, Any]] = []
    for (sym, link, end, _src), g in groups.items():
        rs, es = g.get("realisation", []), g.get("ebitda_per_tonne", [])
        if (sym, link, end) in printed or len(rs) != 1 or len(es) != 1:
            continue
        r, e = rs[0], es[0]
        if r["unit"] != "rs_t" or e["unit"] != "rs_t" or (r.get("basis") or "") != (e.get("basis") or ""):
            continue
        cost = float(r["value"]) - float(e["value"])
        if cost <= 0:
            continue
        basis = "realisation less EBITDA per tonne, both as printed in this document" + (f"; {r['basis']}" if r.get("basis") else "")
        out.append({"id": r.get("id"), "symbol": sym, "kpi": "cost_per_tonne", "period": r["period"], "period_end": end, "value": round(cost, 2),
                    "unit": "rs_t", "basis": basis, "link": link, "kind": r["kind"], "filed": r["filed"], "page": r["page"],
                    "quote": f"{r.get('quote') or ''} (p.{r['page']}); {e.get('quote') or ''} (p.{e['page']})", "made_at": r.get("made_at"),
                    "source": "derived"})
    return out


def segment_values(ind: R.Industry, rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The registry values kept from the segment table (company_segment_values, #889) for the industry's KPIs that have a Kpi.segment: the
    quarterly row of that kind whose whole printed name matches, as its share of the segments' total. Two rows of one filing and quarter that
    could each be it give none (no guess between them). Pure."""
    kpis = [k for k in ind.kpis if k.segment]
    out: List[Dict[str, Any]] = []
    for k in kpis:
        kind, pat = k.segment
        rx = re.compile(pat, re.I)
        hits: Dict[Tuple[str, str, date], List[Dict[str, Any]]] = {}
        for r in rows:
            if r["kind"] == kind and not r.get("annual") and rx.fullmatch(" ".join(r["segment"].split())):
                hits.setdefault((r["symbol"], r["link"], r["period_end"]), []).append(r)
        for (_sym, _link, _end), lst in hits.items():
            if len(lst) != 1:
                continue
            r = lst[0]
            out.append({"id": f"seg-{r['id']}", "symbol": r["symbol"], "kpi": k.id, "period": r["period"], "period_end": r["period_end"],
                        "value": round(float(r["share"]), 2), "unit": "%",
                        "basis": f"{r['basis']}; the share of the segments' total of the segment printed as \"{' '.join(r['segment'].split())}\"",
                        "link": r["link"], "kind": r["kind_doc"], "filed": r["filed"], "page": r["page"], "quote": r["quote"],
                        "made_at": r.get("made_at"), "source": "rules"})
    return out


def pick(values: Sequence[Dict[str, Any]]) -> Dict[Tuple[str, str, date], Dict[str, Any]]:
    """One value per company, KPI and quarter: a printed figure before a worked-out one; a results filing before a presentation before a call;
    the rule reader before the model on the same document kind; then the newest filing. Pure."""
    out: Dict[Tuple[str, str, date], Dict[str, Any]] = {}

    def rank(v: Dict[str, Any]) -> Tuple[int, int, int, int]:
        # a figure the company prints always before one FinLit works out (derive_cost, results_derived), whatever the document
        return (1 if v["source"] == "derived" else 0, KIND_RANK.get(v.get("kind") or "", 9), 0 if v["source"] == "rules" else 1,
                -(v["filed"].toordinal() if v.get("filed") else 0))

    for v in values:
        k = (v["symbol"], v["kpi"], v["period_end"])
        if k not in out or rank(v) < rank(out[k]):
            out[k] = v
    return out


def _indian(n: float, dec: int = 0) -> str:
    """Indian grouping: 2,60,876; 1,23,45,678.5. Pure."""
    neg = n < 0
    whole, _, frac = f"{abs(n):.{dec}f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    body = (head + "," + tail if head else tail) + ("." + frac.rstrip("0") if frac and frac.rstrip("0") else "")
    return ("-" if neg else "") + body


def value_text(value: float, unit: str) -> str:
    """The figure in the house format, so a card never formats it again: "1.24%", "₹2,60,876 Cr", "US$ 1,520 mn", "3,42,000", "₹5,320/t". Pure."""
    v = float(value)
    if unit == "%":
        return f"{v:.2f}".rstrip("0").rstrip(".") + "%"
    if unit == "cr":
        return ("-₹" if v < 0 else "₹") + _indian(abs(v)) + " Cr"
    if unit == "usd_mn":
        return f"US$ {_indian(v, 1)} mn"
    if unit in ("count", "units"):
        return _indian(v)
    if unit in ("mt", "mtpa"):
        return f"{v:.2f}".rstrip("0").rstrip(".") + (" MTPA" if unit == "mtpa" else " mn t")
    if unit == "rs_t":
        return f"₹{_indian(v)}/t"
    if unit == "rs":
        return f"₹{_indian(v)}"
    if unit == "x":
        return f"{v:.2f}".rstrip("0").rstrip(".") + "x"
    if unit == "usd_bbl":
        return f"US$ {v:.2f}".rstrip("0").rstrip(".") + "/bbl"
    if unit in ("mmscmd", "bcm"):
        return f"{v:.2f}".rstrip("0").rstrip(".") + f" {unit}"
    return f"{v:g} {unit}".strip()


# A14's figure-source contract (docs/finlit-ai/SOURCES.md, learn/sources.py, task #890 step c): every filed cell carries `src`
SRC_KIND = {R.RESULTS: "results", R.DECK: "presentation", "Investor day": "presentation", R.CALL: "call"}
SRC_WORD = {"results": "results", "presentation": "investor presentation", "call": "earnings call"}
_QWORDS = {3: "Jan–Mar", 6: "Apr–Jun", 9: "Jul–Sep", 12: "Oct–Dec"}


def src_of(v: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    """The figure's source in A14's shape: {doc, url, page, date, kind}, e.g. "ABC Bank, results for Jul–Sep 2026", the filing's link, its page
    and filed day; checked by learn/sources.check when it is there (None when it would mislead: the cell then has no src). Pure: tested."""
    end, filed = v.get("period_end"), v.get("filed")
    if not v.get("link") or not filed or not hasattr(end, "month"):
        return None
    kind = SRC_KIND.get(v.get("kind") or "", "filing")
    word = SRC_WORD.get(kind, "exchange filing")
    raw = {"doc": f"{name}, {word} for {_QWORDS.get(end.month, end.strftime('%b'))} {end.year}"[:160], "url": v["link"],
           "page": v.get("page") if isinstance(v.get("page"), int) and v["page"] >= 1 else None,
           "date": filed.isoformat() if hasattr(filed, "isoformat") else str(filed)[:10], "kind": kind}
    try:
        from ..learn import sources as SRC   # A14's helper (#1913); until it is on main the shape is kept as built here
    except ImportError:
        return raw if raw["url"].startswith("https://") else None
    return SRC.check(raw)


def quote_has_label(quote: Optional[str]) -> bool:
    """Whether a quote says what its figure is: at least two words of three or more letters (a table row copied without its heading, "50.58
    50.39 47.90 44.65", does not, so a card or a page never shows it as the evidence and cites the document and page instead). Pure: tested."""
    return len(re.findall(r"[A-Za-z]{3,}", quote or "")) >= 2


def cell(v: Dict[str, Any], titles: Dict[str, str], label: str = "", name: str = "") -> Dict[str, Any]:
    """One filled cell. Every value kept is checked (a rule value is the line copied from its page; a model value passed task #763's check:
    its quote and figure are on the cited page), so `checked` is always true here; the fields B3's answer cards and A14's charts read."""
    return {"id": f"{v['source']}:{v['id']}" if v.get("id") is not None else None, "kpi": v["kpi"], "label": label, "value": v["value"],
            "valueText": value_text(v["value"], v["unit"]), "unit": v["unit"], "period": v["period"], "periodKind": "quarter",
            "basis": v.get("basis"), "source": v["source"], "status": "filed", "checked": True,
            "updatedAt": v["made_at"].isoformat() if hasattr(v.get("made_at"), "isoformat") else v.get("made_at"),
            "document": {"kind": v["kind"], "filed": v["filed"].isoformat() if v.get("filed") else None, "page": v["page"], "link": v["link"],
                         **({"title": titles[v["link"]]} if titles.get(v["link"]) else {})},
            "quote": v.get("quote"), "quoteHasLabel": quote_has_label(v.get("quote")), "src": src_of(v, name or v.get("symbol") or "")}


def table(ind: R.Industry, companies: Sequence[Dict[str, Any]], values: Sequence[Dict[str, Any]], docs: Sequence[Dict[str, Any]],
          read: Dict[str, str], today: date, titles: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The per-company KPI table and its coverage. `values` is each company's whole series (_values), so the quarter-move hold is decided here
    for the table and the answers built on it alike. In order (the coordinator, 27 Dec 2026): one basis per company and measure (one_basis),
    then two documents that disagree, then the quarter-move hold (move_holds); a held quarter says so, with its filing. Pure: tested."""
    titles = titles or {}
    rbi_at = {(v["symbol"], _basis_kind(v), v["period_end"], v.get("link")): v["value"] for v in values if v.get("kpi") == NR.RBI_GNPA}
    seen = [v["period_end"] for v in values] + [reports_on(d["filed"]) for d in docs if d.get("filed")]
    qs = quarters(today, max(seen) if seen else None)
    kept, held = move_holds(one_basis(values, qs))
    chosen = pick(kept)
    held_at: Dict[Tuple[str, str, date], Tuple[Dict[str, Any], str, float]] = {}
    for h in held:
        qa, qb = h["quarters"]
        held_at.setdefault((h["symbol"], h["kpi"], date.fromisoformat(qa["periodEnd"])), (qa, "after", h["points"]))
        held_at.setdefault((h["symbol"], h["kpi"], date.fromisoformat(qb["periodEnd"])), (qb, "before", h["points"]))
    by_doc: Dict[str, List[Dict[str, Any]]] = {}
    for d in docs:
        by_doc.setdefault(d["symbol"], []).append(d)
    rows, filled, total, by_reason = [], 0, 0, {}
    per_kpi = {k.id: {"filled": 0, "cells": 0} for k in ind.kpis}
    for c in companies:
        sym, name = c["symbol"], c.get("name") or c["symbol"]
        cells: Dict[str, List[Dict[str, Any]]] = {}
        for k in ind.kpis:
            lst = []
            for end in qs:
                total += 1
                per_kpi[k.id]["cells"] += 1
                if k.applies and c.get("basic_industry") not in k.applies:
                    by_reason["not_applicable"] = by_reason.get("not_applicable", 0) + 1
                    lst.append({"quarter": quarter_label(end), "periodEnd": end.isoformat(), "kpi": k.id, "label": k.name, "value": None,
                                "status": "not_applicable", "reason": "not_applicable",
                                "why": f"{k.name} is reported by {' and '.join(a.lower() + ' companies' for a in k.applies)}; "
                                       f"{name} is {('a ' + c['basic_industry'].lower() + ' company') if c.get('basic_industry') else 'not one of them'}."})
                    continue
                v = chosen.get((sym, k.id, end))
                if v is not None:
                    filled += 1
                    per_kpi[k.id]["filled"] += 1
                    note = basis_note(v, rbi_at.get((sym, _basis_kind(v), end, v.get("link")))) if k.id in BASIS_KPIS else None
                    lst.append({"quarter": quarter_label(end), "periodEnd": end.isoformat(), **cell(v, titles, k.name, name),
                                **({"basisNote": note} if note else {})})
                    continue
                if (sym, k.id, end) in held_at:
                    q, side, points = held_at[(sym, k.id, end)]
                    by_reason["held"] = by_reason.get("held", 0) + 1
                    lst.append({"quarter": quarter_label(end), "periodEnd": end.isoformat(), "kpi": k.id, "label": k.name, "value": None,
                                "status": "held", "reason": "held", "why": HELD_WHY.format(points=points, side=side),
                                **({"document": {"kind": q.get("kind"), "filed": q.get("filed"), "link": q["link"],
                                                 **({"page": q["page"]} if q.get("page") else {})}} if q.get("link") else {})})
                    continue
                window = [d for d in by_doc.get(sym, []) if d.get("filed") and reports_on(d["filed"]) == end]
                r = reason(k, name, end, today, window, read)
                by_reason[r["reason"]] = by_reason.get(r["reason"], 0) + 1
                lst.append({"quarter": quarter_label(end), "periodEnd": end.isoformat(), "kpi": k.id, "label": k.name, "value": None, "status": "not_filed", **r})
            cells[k.id] = lst
        rows.append({"symbol": sym, "name": name, "basicIndustry": c.get("basic_industry"),
                     "filled": sum(1 for lst in cells.values() for x in lst if x["value"] is not None), "kpis": cells})
    return {"quarters": [{"quarter": quarter_label(e), "periodEnd": e.isoformat()} for e in qs], "companies": rows, **({"held": held} if held else {}),
            "coverage": {"companies": len(companies), "kpis": len(ind.kpis), "quarters": len(qs), "cells": total, "filled": filled,
                         "notFilled": total - filled, "applicable": total - by_reason.get("not_applicable", 0), "byReason": dict(sorted(by_reason.items())),
                         "companiesWithAValue": sum(1 for r in rows if r["filled"]),
                         "byKpi": {k: {**v, "share": round(v["filled"] / v["cells"], 3) if v["cells"] else 0.0} for k, v in per_kpi.items()}}}


# ---------------------------------------------------------------------------------------------------- the database
async def _companies(conn: Any, level: str, nse: str, symbols: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    col = {"basic_industry": "basic_industry", "sector": "sector"}.get(level, "industry")
    sql = (f"SELECT c.symbol, coalesce(co.name, c.symbol) AS name, c.basic_industry FROM company_classification c "   # nosec B608 - col is one of three constants
           f"LEFT JOIN companies co ON co.symbol = c.symbol WHERE c.{col} = $1 ORDER BY c.symbol")
    rows = [dict(r) for r in await conn.fetch(sql, nse)]
    return [r for r in rows if symbols is None or r["symbol"] in symbols]


# (KPI, reader version) whose stored rows are never shown: a reader that kept them under the wrong label. A read-time rule only, nothing is
# deleted; the rows go out of use by themselves once the fixed version reads the document again and rewrites them (kpi_rule_values per link).
# 26 Dec 2026: bank-deck-1/-2's RoE label `roae?` matched "ROA", so an ROA line was shown as RoE (SBIN's Q2 FY27 "RoE 1.19%").
WITHDRAWN = {("roe", "bank-deck-1"), ("roe", "bank-deck-2")}
# single figures found wrong in the live audit of 26 Dec 2026 (every value shown from a presentation or a call, its quote read by hand; the
# coordinator's check): (symbol, kpi, quarter end, value) -> why. Withdrawn at read time like the RoE rows, nothing deleted; the document reads
# as not read yet for that KPI. Keyed by the value, so the same wrong figure stays withdrawn if a reader keeps it again.
WITHDRAWN_FIGURES: Dict[Tuple[str, str, str, float], str] = {
    ("BANKBARODA", "casa", "2026-09-30", 36.37): "domestic CASA, not the whole bank's",
    ("BANKBARODA", "casa", "2026-06-30", 37.72): "domestic CASA, not the whole bank's",
    ("BANKBARODA", "casa", "2025-09-30", 38.42): "domestic CASA, not the whole bank's",
    ("UCOBANK", "casa", "2026-09-30", 8.9): "a three-year growth rate of domestic CASA deposits, not the CASA ratio",
    ("SBIN", "credit_cost", "2025-09-30", 0.22): "the later column's figure put on the earlier quarter (a bps change column followed)",
    ("TECHM", "deal_wins", "2026-09-30", 1.0): "\"deal wins above $1B\" over four quarters, read as US$ 1 mn for the quarter",
    ("SUNPHARMA", "rnd_spend", "2026-09-30", 35500.0): "cumulative R&D spend to date, not the quarter's",
    ("TMPV", "vol_pv", "2026-09-30", 67000.0): "the average monthly offtake, not the quarter's volume",
    ("BEML", "order_inflow", "2026-09-30", 20000.0): "the year's guided order inflow quoted in an analyst's question, not the quarter's",
    ("FLYSBS", "fleet", "2026-09-30", 3.5): "from \"3.5x own-permit fleet\", not a fleet count",
    ("INDIGO", "fleet", "2026-03-31", 300.0): "\"300+ fleet\": a bound, not the fleet count",
    ("J&KBANK", "pcr", "2026-09-30", 90.0): "\"above 90%\": a bound, not the bank's PCR",
    ("AKUMS", "rnd_spend", "2026-09-30", 5.0): "the 5 of \"the last 5 years\", not an R&D spend",
    ("PIRAMALFIN", "gnpa", "2025-09-30", 29.4): "a \"Stage 3\" row of about 30% (not the lender's gross NPA), and its third column put on Q2 FY26",
    ("INDIGO", "passengers", "2026-06-30", 10000000.0): "\"over 10 million domestic passengers\": domestic only and not an exact figure",
}


_UNPROVEN = "the quote does not show which measure or quarter it is"
# figures whose quote does not prove them (a chart's bare numbers, more figures than quarters, a head that gives no figure for the document's
# own quarter): withheld the same way, not deleted; each comes back when its page proves it (the coordinator, 26 Dec 2026)
WITHHELD_FIGURES: Dict[Tuple[str, str, str, float], str] = {
    **{("CAPITALSFB", "casa", e, v): _UNPROVEN + " (\"O/s CASA(%): 34.5/33.9/36.7\": no Q2 FY27 figure in a Q2 FY27 deck)"
       for e, v in (("2026-06-30", 36.7), ("2025-09-30", 33.9))},
    **{("BANDHANBNK", "credit_cost", e, v): _UNPROVEN + " (seven figures put on five quarters)"
       for e, v in (("2026-09-30", 1.8), ("2026-06-30", 1.8), ("2026-03-31", 2.0), ("2025-12-31", 3.3), ("2025-09-30", 3.4))},
    ("CENTRALBK", "casa", "2026-09-30", 44.65): _UNPROVEN + " (a chart's numbers without a label)",
    ("CENTRALBK", "pcr", "2026-09-30", 97.16): _UNPROVEN + " (a chart's numbers without a label)",
    ("ALLETEC", "geo_north_america", "2026-09-30", 53.6): _UNPROVEN + " (a chart's numbers without a label)",
    ("ALLETEC", "geo_europe", "2026-09-30", 4.3): _UNPROVEN + " (a chart's numbers without a label)",
    ("ALLETEC", "geo_india", "2026-09-30", 25.0): _UNPROVEN + " (a chart's numbers without a label)",
    ("AKUMS", "india_revenue", "2026-09-30", 132.0): _UNPROVEN + " (a chart's numbers without a label)",
    **{("WANBURY", "india_revenue", e, v): _UNPROVEN + " (a chart's numbers without a label)"
       for e, v in (("2026-09-30", 22.0), ("2026-06-30", 17.0), ("2025-09-30", 21.0))},
    ("SUNPHARMA", "rnd_pct", "2026-09-30", 4.8): _UNPROVEN + " (four figures, none named as the quarter's)",
    ("UFO", "screens", "2026-09-30", 3946.0): _UNPROVEN + " (the advertising footprint, which may include partners' screens)",
}
# a model row (company_kpis) names its measure; the registry's KPI id it feeds (Kpi.sources) is what the lists above are keyed by
_KPI_OF_MEASURE: Dict[str, str] = {}
for _ind in R.INDUSTRIES:
    for _k in _ind.kpis:
        for _src in _k.sources:
            _KPI_OF_MEASURE.setdefault(_src, _k.id)


def _figure_withdrawn(r: Dict[str, Any]) -> bool:
    """Whether a row (a rule reader's, keyed by KPI id; or the model's, by measure name) is a figure withdrawn or withheld above. Pure."""
    end = r.get("period_end")
    v = r.get("value")
    if end is None or v is None:
        return False
    day = end.isoformat() if hasattr(end, "isoformat") else str(end)
    kpis = {r.get("kpi"), _KPI_OF_MEASURE.get(r.get("kpi") or "")}
    # a quarter's cell whose own label names another period (LTM, 9M, H1, YTD, trailing twelve months) is never shown (kpireg/periods.py)
    if re.match(r"Q[1-4] FY\d{2}$", str(r.get("period") or "")) and r.get("quote"):
        from .periods import label_of, other_period
        kid = _KPI_OF_MEASURE.get(r.get("kpi") or "", r.get("kpi") or "")
        if other_period(label_of(str(r["quote"])), kid):
            return True
    return any(k[0] == r.get("symbol") and k[1] in kpis and k[2] == day and abs(float(v) - k[3]) <= 1e-6 * max(1.0, abs(k[3]))
               for k in (*WITHDRAWN_FIGURES, *WITHHELD_FIGURES, *OTHER_READERS_FIGURES))


# the second withdrawal (27 Dec 2026, the audits of the paths that read kpi_rule_values directly): a reader none of whose values may be shown
# until it is rebuilt and 60 random values read by eye find none wrong; its rows stay stored and its job keeps running
WITHHELD_READERS: Dict[str, str] = {
    "ops-generic-1": "not yet checked against its line: the reader's audit of 27 Dec 2026 found 8 of its 10 live values wrong",
    "nbfc-results-4": "the Regulation 52(4) table read by its own shape (27 Dec 2026): withheld until 60 random values pass by eye",
}
# figures of the BRSR reader (brsr-1, annual reports) found wrong or unproven in the same audit: (symbol, kpi, year end, value) -> why
OTHER_READERS_FIGURES: Dict[Tuple[str, str, str, float], str] = {
    ("NTPCGREEN", "water_withdrawal_kl", "2026-03-31", 650.139): "the line prints 6,50,139 kilolitres (\"in Kilo-Litre\"): shown 1,000 times too small",
    ("NTPCGREEN", "water_consumption_kl", "2026-03-31", 650.139): "the line prints 6,50,139 kilolitres (\"in Kilo-Litre\"): shown 1,000 times too small",
    ("NATIONALUM", "fatalities_employees", "2026-03-31", 0.0): "the quote does not show which measure or quarter it is (\"Employees 0 0\", the "
                                                            "same line as its LTIFR, with no fatalities label)",
}


# ---------------------------------------------------------------- the lenders' bases and the quarter-move hold (the coordinator, 27 Dec 2026)
BASIS_KPIS = ("gnpa", "nnpa", "car", "pcr", "lcr", "debt_equity")     # printed on both bases in a lender's results
STANDALONE_ONLY = ("car",)                                            # the capital ratio is the regulated entity's own: always standalone
MOVE_KPIS = ("gnpa", "nnpa", "car")                                   # a move of more than MOVE_POINTS in one quarter is held for the eye
MOVE_POINTS = 2.0
CAR_SHARE = 0.10             # the capital ratio's line: MOVE_POINTS or this share of the earlier figure, whichever is larger (move_line)
WORTH_MOVE = 0.15             # the capital ratio's move passes when the same filing's net worth moves the same way by this share (the coordinator)
HELD_WHY = ("FinLit isn't showing this figure: it is more than {points:g} points apart from the quarter {side}, and FinLit couldn't confirm "
            "the reason in the filing.")
# figures read right by eye against their document: (symbol, kpi, quarter end, value) -> the document, its page and the day it was read. One
# list for every measure (the coordinator, 27 Dec 2026): it releases a figure held by the quarter-move hold and a "two documents disagree"
# blank alike, through checked(); so the eye list is worked off, not grown.
CHECKED: Dict[Tuple[str, str, str, float], Dict[str, Any]] = {
    ("ESAFSFB", "gnpa", "2026-06-30", 5.40): {"document": "results filing of 29 Oct 2026", "page": 5, "read": "2026-12-27"},
    ("ESAFSFB", "gnpa", "2026-09-30", 2.84): {"document": "results filing of 29 Oct 2026", "page": 5, "read": "2026-12-27"},
}


def checked(symbol: Any, kpi: Any, end: Any, value: Any) -> Optional[Dict[str, Any]]:
    """The eye check of one figure, (document, page, day read), or None: the one test both the quarter-move hold and the disagreement blank
    use to release a figure. Pure: tested."""
    day = end.isoformat() if hasattr(end, "isoformat") else str(end)
    for (s_, k_, e_, v_), seen in CHECKED.items():
        if s_ == symbol and k_ == kpi and e_ == day and isinstance(value, (int, float)) and abs(float(value) - v_) <= 1e-6 * max(1.0, abs(v_)):
            return seen
    return None


def _checked(r: Dict[str, Any]) -> bool:
    return checked(r.get("symbol"), r.get("kpi"), r.get("period_end"), r.get("value")) is not None


def move_line(kpi: str, earlier: float) -> float:
    """How far one quarter may move before it is held: MOVE_POINTS; for the capital ratio, MOVE_POINTS or CAR_SHARE of the earlier figure,
    whichever is larger (the coordinator, 27 Dec 2026: 17% gives 2 points, 80% gives 8). Pure."""
    return max(MOVE_POINTS, CAR_SHARE * abs(earlier)) if kpi == "car" else MOVE_POINTS


def _basis_kind(v: Dict[str, Any]) -> Optional[str]:
    b = str(v.get("basis") or "").lower()
    return "consolidated" if b.startswith("consolidated") else "standalone" if b.startswith("standalone") else None


def _qindex(d: date) -> int:
    return d.year * 4 + (d.month - 1) // 3


def one_basis(values: Sequence[Dict[str, Any]], qs: Sequence[date]) -> List[Dict[str, Any]]:
    """One basis for each company and measure across the quarters shown. Consolidated only when every quarter shown has a consolidated value;
    otherwise standalone (or the one basis there is). The capital ratio is always standalone. A kept value whose quarter also has the other
    basis carries it in `otherBasis`, for the cell's note. Values of other measures, or with no named basis, pass as they are.
    The basis is chosen per company AND measure: since the capital ratio is standalone by design, one company may show its capital ratio
    standalone and its Stage 3 ratios consolidated. That is intended. What this forbids is mixing bases within one measure's quarters.
    Pure: tested."""
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    out: List[Dict[str, Any]] = []
    for v in values:
        if v.get("kpi") in BASIS_KPIS and _basis_kind(v):
            groups.setdefault((v["symbol"], v["kpi"]), []).append(v)
        else:
            out.append(v)
    for (_, kpi), vs in groups.items():
        kinds = {_basis_kind(v) for v in vs}
        cons_ends = {v["period_end"] for v in vs if _basis_kind(v) == "consolidated"}
        if kpi in STANDALONE_ONLY:
            keep = "standalone" if "standalone" in kinds else "consolidated"
        elif qs and all(q in cons_ends for q in qs):
            keep = "consolidated"
        else:
            keep = "standalone" if "standalone" in kinds else "consolidated"
        other = {v["period_end"]: v for v in vs if _basis_kind(v) != keep}
        for v in vs:
            if _basis_kind(v) != keep:
                continue
            o = other.get(v["period_end"])
            out.append({**v, "otherBasis": {"basis": _basis_kind(o), "value": o["value"], "unit": o["unit"]}} if o else dict(v))
    return out


def basis_note(v: Dict[str, Any], rbi: Optional[float] = None) -> Optional[str]:
    """The cell's note on its basis: "Standalone. Consolidated: 1.06%." For gross Stage 3, the gross NPA the same filing prints on RBI's
    norms at the same date and basis, as a sentence: "The company also prints 4.36% on RBI's norms." Pure."""
    kind = _basis_kind(v)
    if not kind:
        return None
    note = kind.capitalize() + (" (the capital ratio is the company's own)" if v.get("kpi") in STANDALONE_ONLY else "") + "."
    o = v.get("otherBasis")
    note += f" {o['basis'].capitalize()}: {value_text(o['value'], o['unit'])}." if o else ""
    return note + (f" The company also prints {rbi:.2f}% on RBI's norms." if rbi is not None and v.get("kpi") == "gnpa" else "")


def _worth_passes(rows: Sequence[Dict[str, Any]], sym: str, basis: str, a: date, b: date, up: bool) -> bool:
    """Whether a filing printing net worth at both dates, on this basis, shows it moving the capital ratio's way by WORTH_MOVE or more, and
    no such filing shows otherwise (the coordinator, 27 Dec 2026: Shriram Finance's capital raise, 65,244 to 108,297 crore). Pure."""
    by_link: Dict[str, Dict[date, float]] = {}
    for r in rows:
        if r.get("kpi") == NR.NET_WORTH and r.get("symbol") == sym and _basis_kind(r) == basis and isinstance(r.get("value"), (int, float)):
            by_link.setdefault(r.get("link") or "", {})[r["period_end"]] = float(r["value"])
    moves = [(w[b] - w[a]) / w[a] for w in by_link.values() if a in w and b in w and w[a] > 0]
    return bool(moves) and all((m >= WORTH_MOVE) if up else (m <= -WORTH_MOVE) for m in moves)


def move_holds(rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(rows kept, holds): within one company, measure and basis, two adjacent quarters more than MOVE_POINTS apart, both in %, are both
    held for the eye (move_line: for the capital ratio the larger of MOVE_POINTS and CAR_SHARE of the earlier figure), each hold listing both
    quarters' values and quotes. A capital ratio's move passes when the same filing's net worth
    moves the same way by WORTH_MOVE or more (_worth_passes). Each quarter is compared by the row pick() would show. A figure read right
    by eye (CHECKED) is never held; its unchecked neighbour still is. `rows` must be the company's whole series (table(), from _values):
    decided from one quarter's rows, a hold would go unseen. Known limit: the model's reads (company_kpis) carry no basis, so they are never
    paired with the rule readers' rows; a rules quarter beside a model quarter is not compared. Pure: tested."""
    series: Dict[Tuple[str, str, str], Dict[date, List[Dict[str, Any]]]] = {}
    for r in rows:
        if (r.get("kpi") in MOVE_KPIS and _basis_kind(r) and hasattr(r.get("period_end"), "year") and isinstance(r.get("value"), (int, float))
                and r.get("unit") == "%"):
            series.setdefault((r["symbol"], r["kpi"], _basis_kind(r)), {}).setdefault(r["period_end"], []).append(r)
    held_ids: set = set()
    holds: List[Dict[str, Any]] = []
    for (sym, kpi, basis), by_end in series.items():
        ends = sorted(by_end)
        for a, b in zip(ends, ends[1:]):
            if _qindex(b) - _qindex(a) != 1:
                continue
            va, vb = next(iter(pick(by_end[a]).values())), next(iter(pick(by_end[b]).values()))
            line = move_line(kpi, va["value"])
            if abs(vb["value"] - va["value"]) > line:
                if kpi == "car" and _worth_passes(rows, sym, basis, a, b, vb["value"] > va["value"]):
                    continue
                if _checked(va) and _checked(vb):
                    continue
                held_ids |= {id(r) for r in by_end[a] + by_end[b] if not _checked(r)}
                holds.append({"symbol": sym, "kpi": kpi, "basis": basis, "points": round(line, 1),
                              "why": f"a move of more than {round(line, 1):g} points in one quarter",
                              "quarters": [{"period": x["period"], "periodEnd": x["period_end"].isoformat(), "value": x["value"],
                                            "quote": x.get("quote"), "link": x.get("link"), "page": x.get("page"), "kind": x.get("kind"),
                                            "filed": x["filed"].isoformat() if hasattr(x.get("filed"), "year") else x.get("filed")}
                                           for x in (va, vb)]})
    return [r for r in rows if id(r) not in held_ids], holds


def shown(rows: Sequence[Dict[str, Any]], reader: Optional[str] = None) -> List[Dict[str, Any]]:
    """The one door every read of kpi_rule_values goes through before a member sees it (the registry's tables, the ops table, the ESG block):
    a row of a withheld reader (WITHHELD_READERS), or a figure withdrawn or withheld (WITHDRAWN, WITHDRAWN_FIGURES, WITHHELD_FIGURES,
    OTHER_READERS_FIGURES), is left out. `reader`: the rows' reader when the rows do not carry it. Pure: tested."""
    out = []
    for r in rows:
        rid = r.get("reader") or reader
        if rid in WITHHELD_READERS or (r.get("kpi"), rid) in WITHDRAWN or _figure_withdrawn(r):
            continue
        out.append(r)
    # the quarter-move hold is not decided here: a caller may pass one quarter's rows, and a hold needs the company's whole series. It is
    # decided in table() over the whole series _values reads, which every path to a lender's ratio takes (the company and industry tables
    # and the answers built on them).
    return out


def withdraw(rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Tuple[str, str]]]:
    """The rows that may be shown, and (kpi, link) of each row withdrawn, so its document reads as not read yet for that KPI. Pure: tested."""
    keep, gone = [], []
    for r in rows:
        if (r.get("kpi"), r.get("reader")) in WITHDRAWN or r.get("reader") in WITHHELD_READERS or _figure_withdrawn(r):
            gone.append((r["kpi"], r["link"]))
        else:
            keep.append(r)
    return keep, gone


async def _values(conn: Any, ind: R.Industry, symbols: Sequence[str], since: date,
                  withdrawn: Optional[List[Tuple[str, str]]] = None) -> List[Dict[str, Any]]:
    to_kpi = {s: k.id for k in ind.kpis for s in k.sources}
    rows = [dict(r, source="rules") for r in await conn.fetch(
        "SELECT id, symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, made_at, reader FROM kpi_rule_values "
        "WHERE symbol = ANY($1::text[]) AND period_end >= $2", list(symbols), since)]
    out, gone = withdraw(rows)
    if withdrawn is not None:
        withdrawn.extend(gone)
    for r in await conn.fetch(
            "SELECT id, symbol, measure, period, period_end, value_std AS value, unit_std AS unit, link, kind, filed, page, quote, made_at FROM company_kpis "
            "WHERE source = 'filing' AND symbol = ANY($1::text[]) AND measure = ANY($2::text[]) AND period_end >= $3 AND period ~ '^Q[1-4] FY[0-9]{2}$'",
            list(symbols), list(to_kpi), since):
        d = dict(r)
        d["kpi"] = to_kpi[d.pop("measure")]
        d["source"], d["basis"] = "filing", None
        if _figure_withdrawn(d):                  # the model's reads go through the same withdrawal (WITHDRAWN_FIGURES)
            if withdrawn is not None:
                withdrawn.append((d["kpi"], d["link"]))
            continue
        out.append(d)
    if any(k.segment for k in ind.kpis):
        out += segment_values(ind, [dict(r) for r in await conn.fetch(
            "SELECT id, symbol, kind, segment, period, period_end, annual, share, basis, link, kind_doc, filed, page, quote, made_at "
            "FROM company_segment_values WHERE symbol = ANY($1::text[]) AND period_end >= $2 AND NOT annual", list(symbols), since)])
    return out


async def _docs(conn: Any, symbols: Sequence[str], since: date) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    docs = [dict(r) for r in await conn.fetch(
        "SELECT link, symbol, kind, title, filed FROM document_pages WHERE symbol = ANY($1::text[]) AND kind = ANY($2::text[]) AND filed > $3",
        list(symbols), list(KINDS), since)]
    links = [d["link"] for d in docs]
    read = {r["link"]: "rules" for r in await conn.fetch("SELECT link FROM kpi_rule_reads WHERE link = ANY($1::text[]) AND status <> 'failed'", links)}
    for r in await conn.fetch("SELECT link FROM doc_kpi_reads WHERE link = ANY($1::text[]) AND status IN ('ok', 'none')", links):
        read.setdefault(r["link"], "model")
    for r in await conn.fetch("SELECT link FROM company_segment_reads WHERE link = ANY($1::text[]) AND status <> 'failed'", links):
        read["seg:" + r["link"]] = "segments"      # the segment reader's reads count only for the KPIs kept from the segment table (_is_read)
    return docs, read


async def industry_table(conn: Any, ind: R.Industry, level: str, nse: str, today: Optional[date] = None,
                         symbols: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    today = today or date.today()
    derived_count: Optional[Dict[str, Any]] = None
    companies = await _companies(conn, level, nse, symbols)
    syms = [c["symbol"] for c in companies]
    since = today - timedelta(days=QUARTERS * 92 + 200)
    withdrawn: List[Tuple[str, str]] = []
    values = await _values(conn, ind, syms, since, withdrawn) if syms else []
    if "cost_per_tonne" in ind.kpi_ids:
        values += derive_cost(values)
    if ind.key in RDV.KEYS and syms:                # worked out from the results filing's own lines (#887, 24 Dec 2026)
        derived, gaps = RDV.derive(ind.key, [dict(r) for r in await conn.fetch(
            "SELECT symbol, basis, statement, period_end, row, role, source_link, filed, page, reader, read_at FROM filing_statement_rows "
            "WHERE symbol = ANY($1::text[]) AND statement = 'pl_quarterly' AND superseded_at IS NULL AND period_end >= $2", syms, since)])
        values += derived
        derived_count = {"values": len(derived), "gaps": gaps}     # what the formulas gave and why the rest did not, counted (the coordinator)
    docs, read = await _docs(conn, syms, since) if syms else ([], {})
    for kpi_id, link in withdrawn:               # a withdrawn row's document is not read yet for that KPI (WITHDRAWN), until it is read again
        read[f"withdrawn:{kpi_id}:{link}"] = "withdrawn"
    titles = {d["link"]: d["title"] for d in docs if d.get("title")}
    body = table(ind, companies, values, docs, read, today, titles)
    return {"industry": ind.name, "key": ind.key, "level": level, "nseName": nse, "asOf": today.isoformat(),
            "kpis": R.public(ind)["kpis"], "note": ind.note, **body, **({"derived": derived_count} if derived_count is not None else {}),
            "rule": ("Each figure is the company's own, copied from the document, page and line given with it; a figure marked derived is worked "
                     "out by FinLit from that document's own lines, with its formula in the basis, and only where the company prints none. A blank "
                     "gives its reason. Describes the companies' filings; not a recommendation.")}


async def company_table(conn: Any, symbol: str, today: Optional[date] = None) -> Dict[str, Any]:
    c = await conn.fetchrow("SELECT sector, industry, basic_industry FROM company_classification WHERE symbol = $1", symbol)
    ind = R.for_classification(c["industry"], c["basic_industry"], c["sector"]) if c else None
    if ind is None:
        return {"symbol": symbol, "industry": None,
                "why": "FinLit's KPI registry does not cover this company's industry yet (the industries follow one by one, "
                       "UPGRADE-PLAN.md L1a)."}
    level, nse = ind.levels[0]
    body = await industry_table(conn, ind, level, nse, today, symbols=[symbol])
    row = (body["companies"] or [None])[0]
    return {"symbol": symbol, "industry": ind.name, "basicIndustry": c["basic_industry"], "asOf": body["asOf"], "quarters": body["quarters"],
            "kpis": body["kpis"], "company": row, "rule": body["rule"], **({"held": body["held"]} if body.get("held") else {})}


# ANSWER-FORMAT's bank results answers (session ANSWER-FORMAT, PR #2732, docs/finlit-ai/answer-doc/schema.json "cells"; the coordinator, 27 Dec
# 2026): a lender's registry measures as that contract's cells. Only filled cells; a withdrawn or withheld figure never comes (company_table
# leaves it blank); a figure whose line does not hold its label is left out too.
LENDER_KPIS = {"banks": ("gnpa", "nnpa", "nim", "casa", "pcr", "credit_cost", "car", "cet1", "roa", "roe"),
               "nbfc": ("gnpa", "nnpa", "car", "pcr", "lcr", "stage1_pct", "stage2_pct", "ecl_pct", "debt_equity")}


def answer_cell(c: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One registry cell as an answer-doc cell (value, unit, period, basis, source, display), or None when it is not a filled, labelled figure
    with its document. Pure: tested."""
    doc = c.get("document") or {}
    if c.get("status") != "filed" or c.get("value") is None or not doc.get("link") or c.get("quoteHasLabel") is False:
        return None
    basis = str(c.get("basis") or "").lower()
    unit = {"%": "pct2", "x": "x", "times": "x"}.get(str(c.get("unit") or ""), None)
    if unit is None:
        return None
    return {"value": c["value"], "unit": unit, "period": c.get("period") or c.get("quarter"),
            "basis": "consolidated" if basis.startswith("consolidated") else "standalone" if basis.startswith("standalone") else None,
            "source": doc["link"] + (f"#page={doc['page']}" if doc.get("page") else ""),
            "display": c.get("valueText") or f"{c['value']}{'%' if unit == 'pct2' else 'x'}"}


def lender_answer_cells(block: Dict[str, Any]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """{kpi_id: {quarter: cell}} for a lender's company_table block (banks or NBFCs; {} for any other company). Pure: tested."""
    key = {"Banks": "banks"}.get(block.get("industry") or "", "nbfc" if str(block.get("industry") or "").startswith("Finance") else "")
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for kpi in LENDER_KPIS.get(key, ()):
        for c in ((block.get("company") or {}).get("kpis") or {}).get(kpi) or []:
            cell = answer_cell(c)
            if cell:
                out.setdefault(kpi, {})[cell["period"]] = cell
    return out


def lender_sources(block: Dict[str, Any], name: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """The answer doc's sources entries ({id, name, date, page, link, kind}) for a lender's cells, keyed by each cell's `source`, so a cell's
    source can be replaced by its entry's id. Pure: tested."""
    who = name or ((block.get("company") or {}).get("name")) or block.get("symbol") or ""
    out: Dict[str, Dict[str, Any]] = {}
    for kpi, by_q in lender_answer_cells(block).items():
        for cell in by_q.values():
            if cell["source"] in out:
                continue
            doc = next((c.get("document") or {} for c in ((block.get("company") or {}).get("kpis") or {}).get(kpi) or []
                        if (c.get("period") or c.get("quarter")) == cell["period"]), {})
            out[cell["source"]] = {"id": f"s{len(out) + 1}", "name": f"{who}, {(doc.get('kind') or 'filing').lower()}".strip(", "),
                                   "date": doc.get("filed"), "page": doc.get("page"), "link": doc.get("link"), "kind": doc.get("kind")}
    return out


async def lender_cells(conn: Any, symbol: str, today: Optional[date] = None) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """A lender's registry measures as answer-doc cells, by KPI and quarter (the read is company_table's, withdrawals applied)."""
    block = await company_table(conn, symbol, today)
    return lender_answer_cells(block) if block else {}


# ---------------------------------------------------------------------------------------------------- the job (rules, no model)
# (NSE industry, reader id, reader, document kinds): each rule reader reads the kept documents of those kinds of the companies NSE classifies in
# its industry. The banks', insurers' and NBFCs' ratios are in the results filing; IT, pharma and cement print their KPIs in the investor
# presentation, the results press release (filed as the results) or the call (deck_results.py, task #887, A14). Each company is in one
# industry, so each document is read by one reader (kpi_rule_reads is keyed by the document's link).
DECK_KINDS = (R.RESULTS, R.DECK, "Investor day", R.CALL)
# A13's readers (kpireg/deck_more.py): each registry industry's NSE name at the level it is matched (its first level)
_NSE_OF = {i.key: (i.levels[0][1] if i.levels[0][0] == "industry" else f"{i.levels[0][0]}:{i.levels[0][1]}") for i in R.INDUSTRIES}
READERS: Tuple[Tuple[str, str, Any, Tuple[str, ...]], ...] = (
    ("Banks", BR.READER, BR.read, (R.RESULTS,)),
    # a bank's CASA, NIM, PCR, credit cost and RoE are in its presentation, not in SEBI's ratios (the coordinator, 23 Dec; #873 M6-05)
    ("Banks", BD.READER, BD.read, (R.DECK, "Investor day")),
    ("Insurance", IR.READER, IR.read, (R.RESULTS,)), ("Finance", NR.READER, NR.read, (R.RESULTS,)),
    # a lender's Stage 1 and 2 loans and its ECL are in its presentation (the coordinator, 23 Dec; the run 6 gap S10)
    ("Finance", ND.READER, ND.read, (R.DECK, "Investor day")),
    # a life insurer's APE, VNB and VNB margin are in its presentation (the coordinator, 23 Dec; the run 6 gap S3)
    ("Insurance", LD.READER, LD.read, (R.DECK, "Investor day")),
    ("IT - Software", DR.IT_READER, DR.read_it, DECK_KINDS), ("Pharmaceuticals & Biotechnology", DR.PHARMA_READER, DR.read_pharma, DECK_KINDS),
    ("Cement & Cement Products", DR.CEMENT_READER, DR.read_cement, DECK_KINDS),
    *((_NSE_OF[key], DM.READER[key], DM.reader_for(key), DECK_KINDS) for key, _, _ in DM.SETS))


async def _symbols(conn: Any, industry: str) -> List[str]:
    """The companies a reader reads: an NSE industry name, or "sector:<name>" / "basic_industry:<name>" for the registry industries matched at
    those levels (FMCG and Capital goods by sector; Airline and Hotels & Resorts by basic industry)."""
    level, _, name = industry.rpartition(":")
    col = {"sector": "sector", "basic_industry": "basic_industry"}.get(level, "industry")
    return [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM company_classification WHERE {col} = $1", name)]   # nosec B608 - col is one of three constants


# a filing of the latest season (filed in the last SEASON_DAYS) before an older one; within the season the largest company first (market value,
# listing_quotes), so the banks members ask about are read in the first run, not after every smaller bank's later filing (#887, 26 Dec 2026)
SEASON_DAYS = 120
ORDER = (f"ORDER BY (d.filed >= current_date - {SEASON_DAYS}) DESC NULLS LAST, "
         f"(CASE WHEN d.filed >= current_date - {SEASON_DAYS} THEN q.market_cap END) DESC NULLS LAST, (d.kind = '{R.RESULTS}') DESC, "
         "d.filed DESC NULLS LAST, d.link")
PENDING = ("FROM document_pages d LEFT JOIN kpi_rule_reads r ON r.link = d.link LEFT JOIN listing_quotes q ON q.symbol = d.symbol "
           "WHERE d.kind = ANY($1::text[]) AND d.symbol = ANY($2::text[]) AND (r.link IS NULL OR r.reader IS DISTINCT FROM $3)")


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        for industry, reader, _, kinds in READERS:
            syms = await _symbols(conn, industry)
            if syms and await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", list(kinds), syms, reader):   # nosec B608 - a constant fragment
                return True
    return False


def _key(t: Any, since: date) -> Tuple[bool, bool, float, int]:
    filed = t["filed"]
    season = bool(filed and filed >= since)
    cap = _get(t, "market_cap") if season else None
    return (not season, -(float(cap) if cap is not None else -1.0), t["kind"] != R.RESULTS, -(filed or date.min).toordinal())


def _get(t: Any, k: str) -> Any:
    try:
        return t[k]
    except (KeyError, IndexError):
        return None


def order(todo: Sequence[Tuple[Any, str, Any]], today: Optional[date] = None) -> List[Tuple[Any, str, Any]]:
    """The run's reading order. Each reader's own documents: the latest season (filed in the last SEASON_DAYS) first, largest company first
    (market value; a company without one after those with one); a company's results filing before its presentation and call (the ratios a
    regulator's format requires), then newest; an older filing after the season's, results first, newest first; no filing date last. So the
    largest company's presentation is read before a small company's results filing (26 Dec: UltraTech's presentation waited behind every
    cement results filing). The readers then take turns, one document each, in
    READERS' order (the banks', insurers' and lenders' formats first; a reader not listed after them), so one industry's newer filings never
    fill a run and leave another reader's older ones unread (23 Dec 2026: the banks' October results filings were not reached in two runs).
    Pure: tested."""
    since = (today or date.today()) - timedelta(days=SEASON_DAYS)
    rank = {rid: i for i, (_, rid, _, _) in enumerate(READERS)}
    groups: Dict[str, List[Tuple[Any, str, Any]]] = {}
    for t in todo:
        groups.setdefault(t[1], []).append(t)
    for g in groups.values():
        g.sort(key=lambda x: _key(x[0], since))
    turns = sorted(groups, key=lambda rid: (rank.get(rid, len(rank)), rid))
    out: List[Tuple[Any, str, Any]] = []
    for i in range(max((len(g) for g in groups.values()), default=0)):
        out += [groups[rid][i] for rid in turns if i < len(groups[rid])]
    return out


async def run(store: Any, max_minutes: float = 10.0, limit: int = 200) -> Dict[str, Any]:
    """Read the kept results filings of each rule reader's industry not read yet by that reader's version, newest first: their ratios kept with
    their page and line, every read recorded (with what was dropped and why). Database only; no network; no model."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "readers": [r for _, r, _, _ in READERS], "read": 0, "withValues": 0, "values": 0, "dropped": {},
                           "byIndustry": {}}
    todo: List[Tuple[Any, str, Any]] = []
    async with store.pool.acquire() as conn:
        for industry, reader, fn, kinds in READERS:
            syms = await _symbols(conn, industry)
            if not syms:
                res["byIndustry"][industry] = "no companies classified"
                continue
            rows = await conn.fetch(f"SELECT d.link, d.symbol, d.filed, d.kind, q.market_cap {PENDING} {ORDER} LIMIT $4",   # nosec B608
                                    list(kinds), syms, reader, limit)
            todo += [(t, reader, fn) for t in rows]
            res["byIndustry"][industry] = len(rows)
    for t, reader, fn in order(todo)[:limit]:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", t["link"])
            if isinstance(pages, str):
                pages = json.loads(pages)
            try:
                vals, checks = fn(pages or [], t["filed"])
                status = "ok" if vals else "none"
            except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                vals, checks, status = [], {"error": f"{type(exc).__name__}"}, "failed"
            async with conn.transaction():
                await conn.execute("DELETE FROM kpi_rule_values WHERE link = $1", t["link"])
                for v in vals:
                    await conn.execute(
                        "INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)",
                        t["symbol"], v["kpi"], v["period"], v["period_end"], v["value"], v["unit"], v["basis"], t["link"], t["kind"] or R.RESULTS,
                        t["filed"],
                        v["page"], v["quote"], reader)
                await conn.execute(
                    "INSERT INTO kpi_rule_reads (link, symbol, reader, status, checks, made_at) VALUES ($1, $2, $3, $4, $5::jsonb, now()) "
                    "ON CONFLICT (link) DO UPDATE SET reader = $3, status = $4, checks = $5::jsonb, made_at = now()",
                    t["link"], t["symbol"], reader, status, json.dumps(checks))
        res["read"] += 1
        res["withValues"] += 1 if vals else 0
        res["values"] += len(vals)
        for k, n in checks.items():
            if isinstance(n, int):
                res["dropped"][k] = res["dropped"].get(k, 0) + n
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- routes (public: the companies' own filings, the same for everyone)
router = APIRouter(prefix="/api/kpi-registry")
PUBLIC = {"Cache-Control": "public, max-age=600"}
SYMBOL = re.compile(r"^[A-Z0-9&\-]{1,20}$")


def _resp(body: Any, status: int = 200) -> Response:
    return Response(jsonx.dumps(body, default=str), status_code=status, media_type="application/json", headers=PUBLIC)


@router.get("")
async def registry_list() -> Response:
    """The registry: every industry covered, its NSE levels and its KPIs (definition, unit, where filed, how read, reason when not filed)."""
    return _resp({"industries": R.every(), "planned": list(R.PLANNED)})


@router.get("/readers")
async def registry_readers(request: Request) -> Response:
    """What the rule readers have read (task #887): per reader, the filings read by outcome, the values kept, the newest filing read, and the
    most common reasons values were dropped; plus the kpi-registry job's last run. Counts only, no company's figures; the same for everyone."""
    async with request.app.state.store.pool.acquire() as conn:
        reads = await conn.fetch("SELECT reader, status, count(*) AS n, max(made_at) AS at FROM kpi_rule_reads GROUP BY reader, status")
        vals = await conn.fetch("SELECT reader, count(*) AS n, count(DISTINCT symbol) AS companies, max(period_end) AS newest FROM kpi_rule_values GROUP BY reader")
        drops = await conn.fetch("SELECT reader, key, sum(value::text::int) AS n FROM kpi_rule_reads, jsonb_each(checks) "
                                 "WHERE jsonb_typeof(value) = 'number' GROUP BY reader, key ORDER BY n DESC LIMIT 40")
    out: Dict[str, Any] = {}
    for _, rid, _, _ in READERS:
        out[rid] = {"files": {r["status"]: r["n"] for r in reads if r["reader"] == rid},
                    "lastRead": max((r["at"] for r in reads if r["reader"] == rid), default=None),
                    "values": next(({"rows": r["n"], "companies": r["companies"], "newestPeriod": r["newest"]} for r in vals if r["reader"] == rid),
                                   {"rows": 0, "companies": 0, "newestPeriod": None}),
                    "dropped": {r["key"]: int(r["n"]) for r in drops if r["reader"] == rid}}
    return _resp({"readers": out, "note": "Each filing read once per reader version; a value is kept only when its line holds one figure per "
                                         "column of the table and the figure is a plausible ratio; what is dropped is counted here."})


@router.get("/industry/{name}")
async def registry_industry(request: Request, name: str) -> Response:
    """The per-company KPI table of an industry or basic industry (banks, private-sector-bank, public-sector-bank, other-bank): every listed
    company, five quarters, each cell with its document, page and date or the reason it is blank; and its coverage."""
    hit = R.find(name)
    if hit is None:
        return _resp({"industry": None, "why": "Not in FinLit's KPI registry yet.", "covered": [i.name for i in R.INDUSTRIES]}, 404)
    ind, level, nse = hit
    async with request.app.state.store.pool.acquire() as conn:
        body = await industry_table(conn, ind, level, nse)
    return _resp(body)


@router.get("/ops/industry/{name}")
async def registry_ops_industry(request: Request, name: str) -> Response:
    """The operating figures (installed capacity, production, sales volume, capacity utilisation) of an industry or basic industry's companies
    that no registry reader covers (kpireg/ops_results.py, task #887): per company, each figure's newest period with its document, page and line."""
    from . import ops_results as OPS
    async with request.app.state.store.pool.acquire() as conn:
        level, nse, syms = await OPS.group_symbols(conn, name)
        if nse is None:
            return _resp({"industry": None, "why": "Not an NSE industry or basic industry FinLit classifies."}, 404)
        skip = await OPS.covered(conn)
        rest = [s for s in syms if s not in skip]
        names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, coalesce(name, symbol) AS name FROM companies WHERE symbol = ANY($1::text[])", rest)}
        body = await OPS.table(conn, rest, names)
    return _resp({"nseName": nse, "level": level, "companies_in_group": len(syms), "coveredByRegistry": len(syms) - len(rest), **body})


@router.get("/company/{symbol}")
async def registry_company(request: Request, symbol: str) -> Response:
    """One company's KPI block (a bank's NIM, CASA, GNPA...): five quarters, each with its document, page and date or the reason it is blank."""
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        return _resp({"symbol": None, "why": "Not a company symbol."}, 400)
    async with request.app.state.store.pool.acquire() as conn:
        body = await company_table(conn, sym)
    return _resp(body)


SAMPLE_LABELS = {BR.READER: BR.LABELS, BD.READER: BD.LABELS, IR.READER: IR.LABELS, NR.READER: NR.LABELS, ND.READER: ND.LABELS, LD.READER: LD.LABELS, DR.IT_READER: DR.IT_LABELS,
                 DR.PHARMA_READER: DR.PHARMA_LABELS, DR.CEMENT_READER: DR.CEMENT_LABELS,
                 **{DM.READER[k]: DM.LABELS[k] for k in DM.SPECS}}


@router.get("/readers/sample")
async def registry_reader_sample(request: Request, reason: str = "no column dates", reader: str = BR.READER, n: int = 1) -> Response:
    """For fixing a rule reader (task #887): up to three filings a reader read where a value was dropped for `reason` ("no column dates",
    "car: 0 figures for 5 columns"...), each with its link and, from the page holding a ratio label, that page's text and the head of the page
    before it. The exchanges' own public filing text, as FinLit stores it; no other data."""
    n = max(1, min(int(n), 3))
    labels = SAMPLE_LABELS.get(reader)
    if reader == "ops-generic-1":
        from . import ops_results as OPS
        labels = OPS.LABELS
    if labels is None:
        return _resp({"detail": "unknown reader", "readers": [r for _, r, _, _ in READERS]}, 400)
    async with request.app.state.store.pool.acquire() as conn:
        reads = "ops_reads" if reader == "ops-generic-1" else "kpi_rule_reads"      # the generic reader keeps its own read log (task #887)
        rows = await conn.fetch(f"SELECT r.link, r.symbol, r.checks, d.filed, d.pages FROM {reads} r JOIN document_pages d ON d.link = r.link "   # nosec B608
                                "WHERE r.reader = $1 AND r.checks ? $2 ORDER BY d.filed DESC NULLS LAST LIMIT $3", reader, reason[:120], n)
    out = []
    for r in rows:
        pages = r["pages"] if isinstance(r["pages"], list) else json.loads(r["pages"] or "[]")
        hit = next((i for i, t in enumerate(pages) if any(p.search(str(t or "")) for _, p, _, _ in labels)), None)
        out.append({"symbol": r["symbol"], "link": r["link"], "filed": r["filed"], "checks": r["checks"] if isinstance(r["checks"], dict) else json.loads(r["checks"]),
                    "page": (hit + 1) if hit is not None else None, "pageText": str(pages[hit])[:6000] if hit is not None else None,
                    "pageBeforeHead": str(pages[hit - 1])[:2500] if hit else None, "pages": len(pages)})
    return _resp({"reader": reader, "reason": reason, "samples": out})
