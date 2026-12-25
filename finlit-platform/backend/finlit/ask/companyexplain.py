"""A written company answer from FinLit's own data (B7, 25 Dec 2026; the owner's member run M9/M10: company questions got the price card, "never
says what Titan does", "HDFC Bank's Sep 2026 quarter is on its page and was never used"). The pieces a company explainer is built from, each
from FinLit's own figures and each cited, in the shape of the question:

  - the latest quarter against the same quarter a year earlier (and the quarter before), as a small table, with a one-line verdict that only
    restates the held figures ("net profit was ₹17,000 Cr, up 6.2% on a year earlier");
  - "what went well" and "what did not", when the member asks it that way: the measures that rose and the measures that fell, each said with
    its figure; a sign is a fact, never a judgement of the company;
  - the five-year growth of sales and profit from the company card, each with what it means in plain words.

Pure: tested in tests/test_company_explainer.py. Describes; never advises.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from ..report_format import fmt_unit
from .resultscard import LENDER_OP, MEASURES, _num

WENT = re.compile(r"\bwent (?:well|right)\b|\bwhat (?:did not|didn't|went wrong)\b|\bgood and (?:the )?bad\b|\bpositives?\b|\bnegatives?\b", re.I)
SRC = "FinLit company report, quarterly results"


def asks_well_and_not(question: str) -> bool:
    """The member asked for what went well and what did not (the run's Q2): those become the answer's headings."""
    return bool(WENT.search(question or ""))


def _shown(key: str, v: float) -> str:
    return "₹" + fmt_unit(v) if key == "eps" else fmt_unit(v, "Cr")


def _said(key: str, v: float) -> str:
    """A figure as a sentence says it: a negative profit is "a loss of ₹120 Cr", never "₹−120 Cr"."""
    if v < 0 and key in ("net_profit", "operating_profit"):
        return "a loss of " + _shown(key, -v)
    return _shown(key, v)


def _day(iso: Optional[str]) -> str:
    """'24 Dec 2026' from an ISO date; empty when there is none."""
    try:
        d = date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return ""
    return f"{d.day} {d.strftime('%b %Y')}"


def _pct(now: Optional[float], then: Optional[float]) -> Optional[float]:
    """The change in per cent, only when both figures are positive (a loss gives no percentage, as in the results card)."""
    if now is None or then is None or now <= 0 or then <= 0:
        return None
    return (now / then - 1) * 100


def quarter_rows(fin: Dict[str, Any], lender: bool) -> List[Dict[str, Any]]:
    """The latest quarter's measures beside the same quarter a year earlier and the quarter before, from the company report's quarterly results.
    Empty: no quarter with a revenue or a net profit."""
    q = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    per, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    if not per:
        return []
    latest = next((i for i in range(len(per) - 1, -1, -1) if _num((rows.get("revenue") or [None] * len(per))[i]) is not None
                   or _num((rows.get("net_profit") or [None] * len(per))[i]) is not None), None)
    if latest is None:
        return []
    year_ago = None
    end = ends[latest] if latest < len(ends) else None
    if end:
        try:
            e = date.fromisoformat(str(end)[:10])
            year_ago = next((i for i, x in enumerate(ends) if x and (date.fromisoformat(str(x)[:10]).year, date.fromisoformat(str(x)[:10]).month)
                             == (e.year - 1, e.month)), None)
        except ValueError:
            year_ago = None
    before = latest - 1 if latest > 0 else None
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    out: List[Dict[str, Any]] = []
    for key, label in MEASURES:
        vals = rows.get(key) or []
        now = _num(vals[latest]) if latest < len(vals) else None
        if now is None:
            continue
        ya = _num(vals[year_ago]) if year_ago is not None and year_ago < len(vals) else None
        qb = _num(vals[before]) if before is not None and before < len(vals) else None
        out.append({"key": key, "label": (LENDER_OP if key == "operating_profit" and lender else label), "short": label,
                    "now": now, "year_ago": ya, "before": qb, "yoy": _pct(now, ya), "qoq": _pct(now, qb),
                    "period": per[latest], "year_period": per[year_ago] if year_ago is not None else None,
                    "before_period": per[before] if before is not None else None, "basis": basis,
                    "end": str(end)[:10] if end else None})
    return out


def _cite(rows: Sequence[Dict[str, Any]]) -> str:
    """The quarter's source, with its basis and the quarter's end date, so every figure line carries a source with a date (the graders'
    SOURCED point reads it line by line)."""
    basis = rows[0].get("basis") if rows else ""
    end = rows[0].get("end") if rows else None
    when = ""
    if end:
        try:
            when = f", quarter ended {date.fromisoformat(end).day} {date.fromisoformat(end).strftime('%b %Y')}"
        except ValueError:
            when = ""
    return f"[{SRC}" + (f" · {basis}" if basis else "") + when + "]"


def verdict(name: str, rows: Sequence[Dict[str, Any]]) -> Optional[str]:
    """The one-line answer for a results question: the quarter, its net profit (or revenue) and the change on a year earlier, restated from the
    held figures only, cited. None: no figure to say."""
    by = {r["key"]: r for r in rows}
    main = by.get("net_profit") or by.get("revenue")
    if not main:
        return None
    line = f"In the {main['period']} quarter, {name}'s {main['short'].lower()} was {_said(main['key'], main['now'])}"
    if main["yoy"] is not None:
        line += f", {'up' if main['yoy'] >= 0 else 'down'} {abs(main['yoy']):.1f}% on the {main['year_period']} quarter"
    elif main["year_ago"] is not None:
        line += f", against {_said(main['key'], main['year_ago'])} in the {main['year_period']} quarter"
    rev = by.get("revenue")
    if main is not rev and rev and rev["yoy"] is not None:
        line += f", on revenue {'up' if rev['yoy'] >= 0 else 'down'} {abs(rev['yoy']):.1f}%"
    return line + f". {_cite(rows)}"


def table(rows: Sequence[Dict[str, Any]]) -> List[str]:
    """The quarter as a small Markdown table (the panel draws it): measure | latest | a year earlier | change, then its "Source:" line (the source
    and the quarter's date) directly under the last row, the one place a table's rows count as sourced (B3, 25 Dec 2026, D5). Empty: fewer than
    two measures."""
    if len(rows) < 2:
        return []
    head = rows[0]
    out = [f"| {head['period']} quarter | {head['period']} | {head['year_period'] or 'A year earlier'} | Change |", "|---|---|---|---|"]
    for r in rows:
        then = _said(r["key"], r["year_ago"]).replace("a loss of ", "loss ") if r["year_ago"] is not None else "—"
        chg = f"{r['yoy']:+.1f}%" if r["yoy"] is not None else "—"
        out.append(f"| {r['short']} | {_said(r['key'], r['now']).replace('a loss of ', 'loss ')} | {then} | {chg} |")
    return out + [f"Source: {_cite(rows)[1:-1]}"]


def well_and_not(rows: Sequence[Dict[str, Any]]) -> Dict[str, List[str]]:
    """What rose and what fell, each with its figure, on a year earlier first and then on the quarter before (the run's Q2 headings). A sign is
    a fact about the figure; nothing here judges the company. Pure: tested."""
    up: List[str] = []
    down: List[str] = []
    for r in rows:
        if r["yoy"] is not None:
            (up if r["yoy"] >= 0 else down).append(
                f"{r['short']} {'rose' if r['yoy'] >= 0 else 'fell'} {abs(r['yoy']):.1f}% on a year earlier, to {_shown(r['key'], r['now'])}. "
                f"{_cite(rows)}")
        if r["qoq"] is not None and (r["yoy"] is None or (r["qoq"] >= 0) != (r["yoy"] >= 0)):
            (up if r["qoq"] >= 0 else down).append(
                f"{r['short']} {'rose' if r['qoq'] >= 0 else 'fell'} {abs(r['qoq']):.1f}% on the quarter before ({r['before_period']}). "
                f"{_cite(rows)}")
    return {"well": up, "not": down}


GROWTH_LABELS = (("sales cagr", "Sales"), ("profit cagr", "Profit"))


def growth_lines(metrics: Sequence[Dict[str, Any]], sym: str, as_of: Optional[str] = None) -> List[str]:
    """The five-year growth of sales and profit from the company card's key figures ("Sales CAGR", "Profit CAGR"), said as a yearly compounded
    rate over its span, cited in square brackets (the house source form the graders read) to the company page with its date. Pure: tested."""
    out: List[str] = []
    for m in metrics or []:
        label = str(m.get("label") or m.get("key") or "").lower()
        v = _num(m.get("value"))
        for key, word in GROWTH_LABELS:
            if key in label and v is not None:
                period = str(m.get("period") or "5Y")
                years = re.search(r"(\d+)\s*y", period.lower())
                span = f"{years.group(1)} years" if years else period
                out.append(f"{word} grew {v:.1f}% a year, compounded, over the last {span}. [FinLit's {sym} company page"
                           + (f", {_day(as_of)}" if _day(as_of) else "") + "]")
    return out


def pack(question: str, name: str, sym: str, fin: Dict[str, Any], lender: bool, metrics: Sequence[Dict[str, Any]] = (),
         about: Optional[str] = None, risk: Optional[str] = None, watch: Optional[str] = None, as_of: Optional[str] = None) -> Dict[str, Any]:
    """The company evidence pack (ANSWER-PIPELINE.md S2): the same items for the composer and for the writer's note, each {part, text, source,
    date}, in the order an answer uses them, and one as-of date for the whole answer (the company page's, else the quarter's end). Parts:
    about, quarter (the verdict), table (Markdown rows), well / not (only when the question asks it that way), growth, risk, watch. A part with
    nothing held is left out; the pack never holds a figure the inputs do not. Pure: tested."""
    rows = quarter_rows(fin, lender)
    items: List[Dict[str, Any]] = []
    page = f"FinLit's {sym} company page"
    if about:
        items.append({"part": "about", "text": about, "source": page, "date": as_of})
    end = None
    q = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    if rows:
        per, ends = q.get("periods") or [], q.get("periodEnds") or []
        i = per.index(rows[0]["period"]) if rows[0]["period"] in per else -1
        end = str(ends[i])[:10] if 0 <= i < len(ends) and ends[i] else None
        v = verdict(name, rows)
        if v:
            items.append({"part": "quarter", "text": v, "source": SRC, "date": end})
        t = table(rows)
        if t:
            items.append({"part": "table", "text": "\n".join(t), "source": SRC, "date": end})
        if asks_well_and_not(question):
            split = well_and_not(rows)
            items += [{"part": "well", "text": x, "source": SRC, "date": end} for x in split["well"]]
            items += [{"part": "not", "text": x, "source": SRC, "date": end} for x in split["not"]]
    items += [{"part": "growth", "text": x, "source": page, "date": as_of} for x in growth_lines(metrics, sym, as_of)]
    if risk:
        items.append({"part": "risk", "text": risk, "source": "FinLit Learn", "date": None})
    if watch:
        items.append({"part": "watch", "text": watch, "source": page, "date": as_of})
    return {"company": name, "symbol": sym, "asOf": as_of or end, "items": items}


def _fit(line: str, most: int = 40) -> str:
    """A Glossary meaning kept to its sentences that fit in `most` words (a point over 45 words reads as a wall, D7), its cite kept; the first
    sentence always stays. Removes words only. Pure: tested."""
    m = re.search(r"\s*\((?:FinLit Glossary:[^()]*)\)\s*$", line or "")
    cite = m.group(0).strip() if m else ""
    body = (line or "")[:m.start()] if m else (line or "")
    out: List[str] = []
    for sent in re.split(r"(?<=[.!?])\s+", body.strip()):
        if out and len(" ".join(out + [sent]).split()) > most:
            break
        out.append(sent)
    return " ".join(out) + (f" {cite}" if cite else "")


def render(pack_: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """The pack in the house shape (answershape's parts, so the panel and the graders read it as every shaped answer): the direct answer first
    (the quarter's verdict for a results question, else what the company does), the quarter's table under it, "What went well" and "What did
    not" as points under the lead when asked, then "What it means", "Context" and "What to watch" (each only when held; a missing meaning or
    context is one reason line), and the follow-ups apart. None: nothing to say. Pure: tested."""
    from .resultscard import asks_results
    from .answershape import _JUDGE
    by: Dict[str, List[Dict[str, Any]]] = {}
    for it in (pack_ or {}).get("items") or []:
        by.setdefault(it["part"], []).append(it)
    name = (pack_ or {}).get("company") or ""
    quarter = (by.get("quarter") or [None])[0]
    about = (by.get("about") or [None])[0]
    results_first = asks_results(question) or asks_well_and_not(question)
    lead = (quarter if results_first else about) or quarter or about
    if lead is None:
        return None
    lines: List[str] = [lead["text"]]
    if quarter is not None and by.get("table"):            # one table where several figures and periods meet (the owner's habit 5)
        lines += [""] + by["table"][0]["text"].split("\n")
    if by.get("well") or by.get("not"):
        lines += [""] + [f"- What went well: {x['text']}" for x in by.get("well", [])] + [f"- What did not: {x['text']}" for x in by.get("not", [])]
    meaning = [about["text"]] if about is not None and lead is not about else []
    from .explain import glossary_meaning                # what the measure the answer leads with means, from FinLit's own Glossary (D2)
    g = None
    if results_first and quarter is not None:
        g = glossary_meaning("What is net profit?" if "net profit" in quarter["text"] else "What is revenue from operations?", "")
    elif by.get("growth"):
        g = glossary_meaning("What is CAGR?", "")
    if g:
        meaning = [_fit(g)] + meaning
    context = ([quarter["text"]] if quarter is not None and lead is not quarter else []) + [x["text"] for x in by.get("growth", [])]
    context += [x["text"] for x in by.get("risk", [])]
    watch = [x["text"] for x in by.get("watch", [])][:2]
    parts = {"meaning": meaning[:2], "context": context[:3], "watch": watch, "missing": {}}
    n = 0
    for key, head, reason in (("meaning", "What it means", f"No plain-words reading of {name}'s figures is held beside them."),
                              ("context", "Context", f"No earlier period, peer or driver is held beside {name}'s figures."),
                              ("watch", "What to watch", None)):
        items = parts[key]
        if not items and reason is None:
            continue
        n += 1
        lines += ["", f"{n}. {head}"]
        if items:
            lines += [f"- {x}" for x in items]
        else:
            parts["missing"][key] = reason
            lines.append(reason)
    asks = [f"What were {name}'s latest quarterly results?" if not results_first else f"How has {name}'s business changed over five years?",
            f"How is {name} valued against its own history?", f"What are the main risks for {name}'s business?"]
    followups = [q for q in asks if not _JUDGE.search(q)][:3]
    return {"text": "\n".join(lines), "parts": parts, "followups": followups, "asOf": (pack_ or {}).get("asOf")}


# ------------------------------------------------------------------ the company explainer card (A2; the coordinator's placement, 25 Dec 2026)
# A broad question about one company: "Tell me about Zomato", "What does Titan do, and how has its business changed", "What happened with
# Reliance in the last month", "Explain HDFC Bank's latest results in simple words". A plain "What does TCS do?" stays with B3's profile card
# (the company's own About lines and its revenue mix), which answers it. It sits in the card chain before the results card, behind
# the explained-answer switch; a narrower ask (one figure, valuation alone, a comparison, advice) goes on to the card that answers it.
BROAD = re.compile(
    r"\btell me about\b|\bwhat(?:'s| is) happening (?:with|at)\b|\bwhat happened (?:with|to|at)\b|\boverview of\b|"
    r"\bhow has\b.{1,60}?\b(?:business|company)\b.{0,30}?\b(?:changed|grown|evolved|done)\b|"
    # a quarter asked without the word "results" (the coordinator, 25 Dec 2026): "how did the quarter go", "how was Q2", "how did X do in the
    # latest quarter"; a bare "last quarter" inside a one-figure question is never enough
    r"\bhow (?:did|was|were|has)\b.{0,60}?\b(?:quarter|q[1-4](?:\s?fy\s?'?\d{2})?)\b|\bhow did\b.{1,60}?\bdo\b.{0,30}?\bquarter\b|"
    r"\bin simple (?:words|terms|language)\b|\bexplain(?:ed)?\b.{0,80}?\bsimply\b|\bsimply explained\b|\bexplain\b.{1,60}?\b(?:results?|quarter)\b|"
    # Hinglish (the run's habit 8): "kaisa raha quarter", "simple bhasha mein batao / samjhao"
    r"\bkaisa (?:raha|rha|tha)\b|\bkaise (?:rahe|rhe)\b|\bsimple (?:bhasha|bhasa|shabdon)\b|\b(?:asaan|aasan) (?:bhasha|shabdon)\b",
    re.I)


def asks_company_explainer(question: str) -> bool:
    """A broad ask about a company (BROAD), never a comparison or an advice question (those have their own answers). Pure: tested."""
    from .advice import advice_intent
    from .blueprints import is_comparison
    from .blueprints import kind_of
    q = question or ""
    if kind_of(q) == "lookup":                   # one figure asked ("What is TCS's P/E?"): its short answer stays
        return False
    return bool(BROAD.search(q)) and not is_comparison(q) and not advice_intent(q)


async def company_card(gw: Any, store: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The company explainer card, or None (the switch off, not a broad ask, not exactly one company, or nothing held to say). Its three reads
    run together (the company summary, the quarterly results, the published brief), each failing alone; any figure it says is the reads'."""
    import asyncio
    from . import answershape, briefs as BR, companies as C
    from .cards import _is_lender
    from .profilecards import about_card
    if not answershape.enabled() or not asks_company_explainer(question):
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if len(found) != 1:                          # an ambiguous or missing name is the A1 rule's (B3): never a guess here
        return None
    sym = found[0]
    summary, fin, brief, lender = await asyncio.gather(
        gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}"), gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements"),
        gw.json(BR.ROUTE.format(s=sym), subject=f"The company brief of {sym}"), _is_lender(gw, sym), return_exceptions=True)
    summary = summary if isinstance(summary, dict) else {}
    fin = fin if isinstance(fin, dict) else {}
    lender = lender if isinstance(lender, bool) else False
    name = ((summary.get("profile") or {}).get("name")) or sym
    about = None
    if isinstance(brief, dict):
        a = about_card(sym, BR.compact(brief), None)
        first = next((x for x in (a or {}).get("text", "").split("\n") if x.startswith("- ")), None)
        about = first[2:] if first else None
    as_of = str(((summary.get("quote") or {}).get("asOf")) or "")[:10] or None
    p = pack(question, name, sym, fin, lender, metrics=summary.get("keyMetrics") or [], about=about, as_of=as_of)
    r = render(p, question)
    if r is None:
        return None
    return {"kind": "company", "text": r["text"], "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_company_card", "get_financials", "get_company_brief"], "shared": False, "subject": {"kind": "company", "id": sym},
            "followups": r["followups"], "parts": r["parts"], "level": "standard"}     # a full answer, judged as one (not a brief card)
