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
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import fmt_unit
from .resultscard import LENDER_OP, MEASURES, _num

WENT = re.compile(r"\bwent (?:well|right)\b|\bwhat (?:did not|didn't|went wrong)\b|\bgood and (?:the )?bad\b|\bpositives?\b|\bnegatives?\b", re.I)
SRC = "FinLit company report, quarterly results"


def asks_well_and_not(question: str) -> bool:
    """The member asked for what went well and what did not (the run's Q2): those become the answer's headings."""
    return bool(WENT.search(question or ""))


def _shown(key: str, v: float) -> str:
    """A figure as shown: "−₹6.00" for a negative EPS (the sign before the rupee, the coordinator, 26 Dec 2026), never "₹−6.00"."""
    if v < 0:
        return "−" + _shown(key, -v)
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


def loss_change(r: Dict[str, Any], then: str = "year") -> Optional[str]:
    """A profit measure's change when either side is a loss, in words (no percentage on a negative base): "net loss widened from ₹15 Cr in the
    Sep 2025 quarter to ₹60 Cr", "net profit swung to a loss of ₹60 Cr, from a profit of ₹15 Cr ...", "net profit turned to ₹35 Cr, from a loss
    of ₹120 Cr ...". `then` is "year" (a year earlier) or "quarter" (the quarter before). None: no loss on either side. Pure: tested."""
    old, per = (r["year_ago"], r["year_period"]) if then == "year" else (r["before"], r["before_period"])
    now, key = r["now"], r["key"]
    if old is None or key not in ("net_profit", "operating_profit") or (now >= 0 and old >= 0):
        return None
    word = "net" if key == "net_profit" else "operating"
    when = f"in the {per} quarter"
    if now < 0 and old < 0:
        how = "widened" if -now > -old else ("narrowed" if -now < -old else "held")
        return (f"{word} loss {how} from {_shown(key, -old)} {when} to {_shown(key, -now)}" if how != "held"
                else f"{word} loss held at {_shown(key, -now)}, as {when}")
    if now < 0:
        return f"{r['short'].lower()} swung to a loss of {_shown(key, -now)}, from a profit of {_shown(key, old)} {when}"
    return f"{r['short'].lower()} turned to {_shown(key, now)}, from a loss of {_shown(key, -old)} {when}"


def verdict(name: str, rows: Sequence[Dict[str, Any]]) -> Optional[str]:
    """The one-line answer for a results question: the quarter, its net profit (or revenue) and the change on a year earlier, restated from the
    held figures only, cited. None: no figure to say."""
    by = {r["key"]: r for r in rows}
    main = by.get("net_profit") or by.get("revenue")
    if not main:
        return None
    lost = loss_change(main)
    line = (f"In the {main['period']} quarter, {name}'s {lost}" if lost else
            f"In the {main['period']} quarter, {name}'s {main['short'].lower()} was {_said(main['key'], main['now'])}")
    if lost:
        pass
    elif main["yoy"] is not None:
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
    line = (line or "").rstrip()                     # CodeQL: no \s* at either end of the cite match (quadratic on a run of spaces)
    m = re.search(r"\((?:FinLit Glossary:[^()]*)\)$", line)
    cite = m.group(0) if m else ""
    body = line[:m.start()] if m else line
    out: List[str] = []
    for sent in re.split(r"(?<=[.!?])\s+", body.strip()):
        if out and len(" ".join(out + [sent]).split()) > most:
            break
        out.append(sent)
    return " ".join(out) + (f" {cite}" if cite else "")


def render(pack_: Dict[str, Any], question: str, lead_kind: Optional[str] = None, short: bool = False) -> Optional[Dict[str, Any]]:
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
    if lead_kind in ("quarter", "why", "measure", "reading"):    # the one-company default (lead_of): the question's shape decides the lead
        results_first = True
    elif lead_kind == "business":
        results_first = False
    # the why, a measure asked (the KPI registry) or a report-reading guide (Learn) leads with its own line and points, built for the question
    special = (by.get("lead") or [None])[0] if lead_kind in ("why", "measure", "reading") else None
    lead = special or (quarter if results_first else about) or quarter or about
    if lead is None:
        return None
    sector = (by.get("sector") or [None])[0]
    if short:                                            # "in a few lines" (the coordinator's (e)): what the company is, the lead, one more
        lines = list(dict.fromkeys(x["text"] for x in (about or sector, lead, quarter) if x is not None))[:3]
        lines += [x["text"] for x in by.get("growth", [])][:1]
        return {"text": "\n".join(lines), "parts": {"meaning": [], "context": [], "watch": [], "missing": {}}, "followups": [],
                "asOf": (pack_ or {}).get("asOf"), "level": "brief"}
    lines: List[str] = [lead["text"]]
    if special is not None and by.get("points"):         # the held figures under the lead (never a reason FinLit does not hold)
        lines += [""] + [f"- {x['text']}" for x in by["points"]]
    if quarter is not None and by.get("table"):            # one table where several figures and periods meet (the owner's habit 5)
        lines += [""] + by["table"][0]["text"].split("\n")
    if by.get("well") or by.get("not"):
        lines += [""] + [f"- What went well: {x['text']}" for x in by.get("well", [])] + [f"- What did not: {x['text']}" for x in by.get("not", [])]
    meaning = [about["text"]] if about is not None and lead is not about else ([sector["text"]] if sector is not None else [])
    from .explain import glossary_meaning                # what the measure the answer leads with means, from FinLit's own Glossary (D2)
    g = None
    if results_first and quarter is not None:
        g = glossary_meaning("What is net profit?" if "net profit" in quarter["text"] else "What is revenue from operations?", "")
    elif by.get("growth"):
        g = glossary_meaning("What is CAGR?", "")
    if by.get("define"):                                 # a measure asked: what it measures, from the registry's own definition, first
        meaning = [x["text"] for x in by["define"]] + meaning
    elif g:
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


async def _explain(gw: Any, question: str, sym: str, lead_kind: Optional[str] = None, short: bool = False) -> Optional[Dict[str, Any]]:
    """The explainer for one company already found: its three reads run together (the company summary, the quarterly results, the published
    brief), each failing alone; any figure it says is the reads'. None: nothing held to say."""
    import asyncio
    from . import briefs as BR
    from .cards import _is_lender
    from .profilecards import about_card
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
    if about is None:        # no published brief (all five live briefs "empty, in review", 24 Dec): the sector line, which supports, never leads
        sec = sector_line(name, sym, summary.get("profile") or {}, as_of)
        if sec:
            p["items"].append({"part": "sector", "text": sec, "source": f"FinLit's {sym} company page", "date": as_of})
    if lead_kind == "why":
        w = why_lines(name, quarter_rows(fin, lender), question)
        if w:
            p["items"] = [{"part": "lead", "text": w[0], "source": SRC, "date": p.get("asOf")}] + \
                [{"part": "points", "text": x, "source": SRC, "date": p.get("asOf")} for x in w[1]] + p["items"]
    elif lead_kind in ("measure", "reading"):
        got = await special_items(gw, question, name, sym, summary, lead_kind, fin, lender)
        if got is None:                                  # a measure asked that FinLit can neither give nor place: the default does not open
            return None
        p["items"] = got + p["items"]
    r = render(p, question, lead_kind, short=short)
    if r is None:
        return None
    return {"kind": "company", "text": r["text"], "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_company_card", "get_financials", "get_company_brief"], "shared": False, "subject": {"kind": "company", "id": sym},
            "followups": r["followups"], "parts": r["parts"], "level": r.get("level") or "standard"}     # a full answer, judged as one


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
    from . import answershape, companies as C
    if not answershape.enabled() or not asks_company_explainer(question):
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if len(found) != 1:                          # an ambiguous or missing name is the A1 rule's (B3): never a guess here
        return None
    return await _explain(gw, question, found[0])


# ------------------------------------------------------------------ the one-company default (the coordinator's ruling, 25 Dec 2026)
# A question about exactly one named company that no more specific answer fits gets the explainer where the ladder would give the bare price
# card (the weak reply the owner's run saw 34 times of 35). No phrase list decides it: the specific cards run first, as before, and only the
# must-not rules below keep the price card (or the ladder's other answer) for what it is right for. The question's shape decides the lead only:
# the quarter first, the business first, or the "why" first. Behind the explained-answer switch; off, nothing here runs.
_PRICE = re.compile(r"\b(?:share|stock|market) price\b|\bprice\b|\btrading at\b|\bquote\b|\b52[- ]?week\b|\btarget\b|\bbhav\b|\bkitne (?:ka|ki|ke)\b|"
                    r"\b(?:shares?|stock)\b.{0,25}?\b(?:fell|fall(?:ing)?|rose|rise|rising|up|down|jump\w*|crash\w*|drop\w*|tank\w*|rall\w*|gir\w*)\b", re.I)
_FIGURE = re.compile(r"\bp\s*/\s*e\b|\bpe ratio\b|\bp\s*/\s*b\b|\bprice to (?:book|earnings)\b|\bmarket cap\w*\b|\beps\b|\bdividend\w*\b|\broe\b|"
                     r"\broce\b|\bbook value\b|\bdebt\b|\bface value\b|\bbeta\b|\bpromoter\w*\b|\bshareholding\b|\bpledg\w*\b|\bmargin\w*\b|"
                     r"\bvaluation\b|\bvalued\b|\bratio\b|\byield\b", re.I)
_WHY = re.compile(r"\bwhy\b|\bkyun\b|\bkyon\b|\breasons?\b|\bwhat (?:caused|drove|led to)\b|\bwajah\b", re.I)
_EXPLAIN_VERB = re.compile(r"\bexplain\w*\b|\bwalk me through\b|\bbreak\w* (?:it |this )?down\b|\bsamjha\w*\b|\bbata\w*\b|\btell me\b|"
                           r"\bsummar\w*\b|\boverview\b", re.I)
# a measure asked over time or in context is not a one-figure lookup ("How has X's margin moved over the years?")
_TREND = re.compile(r"\bhow (?:has|have|is|are|did|do)\b|\btrend\w*\b|\bchang\w*\b|\bmov(?:ed|ing)\b|\bover (?:the )?(?:years?|quarters?|time)\b|"
                    r"\bhistory\b|\bagainst\b|\bimprov\w*\b|\bworsen\w*\b|\bgoing (?:up|down)\b|\brising\b|\bfalling\b|\bmatter\w*\b|"
                    r"\bdoing\b|\bhealth\w*\b|\bpressure\b", re.I)
_MINE = re.compile(r"\bmy\b.{0,40}?\b(?:holding|holdings|shares?|stake|portfolio|position|positions|investment|investments|stocks?|units)\b|"
                   r"\bi (?:hold|own|bought|have bought|have invested|invested|am holding|sold)\b|\bmere (?:paas|shares|portfolio)\b|\bmaine\b", re.I)
_EXAMPLE = re.compile(r"\bfor (?:example|instance)\b|\be\.g\.|\bsuch as\b|\bas an example\b|\bjaise\b", re.I)
_QUARTERISH = re.compile(r"\bquarter\w*\b|\bresults?\b|\bq[1-4]\b|\bnumbers\b|\bperform\w*\b|\bearnings\b|\blatest\b|\brecent\w*\b|"
                         r"\bkaisa (?:raha|rha)\b|\bprofit\w*\b|\brevenue\b|\bsales\b|\bgrowth\b|\bgrew\b|\bdoing\b", re.I)


def default_opens(question: str) -> bool:
    """Whether a one-company question may get the explainer instead of the bare price card. Never for: the price (or a share move), one figure
    asked alone (P/E, market cap, debt ...; with a "why" or an explain verb it is an explanation, not a lookup), advice (#2615 answers it), a
    comparison, the member's own holding, a definition, or a general topic that names a company only as an example. The company count and
    the strength of its match are checked by the caller. Pure: tested."""
    from .advice import advice_intent
    from .blueprints import is_comparison
    from .cards import define_term
    q = " ".join((question or "").split())
    if not q or len(q) > 300:
        return False
    if _PRICE.search(q) or _MINE.search(q) or _EXAMPLE.search(q) or is_comparison(q) or advice_intent(q):
        return False
    if _FIGURE.search(q) and not (_WHY.search(q) or _EXPLAIN_VERB.search(q) or _TREND.search(q)):
        return False
    if define_term(q):                           # "What is EPS?", "What does ROE mean?": the Glossary answers it
        return False
    return True


# the coordinator's (b), 26 Dec 2026: a measure asked ("bad loans going up or down") is read from the Industry KPI registry's served row for
# the company; "before reading its annual report" gets the sector's reading points from FinLit Learn, tied to the company's held figures
_BAD_LOANS = re.compile(r"\bbad loans?\b|\bnpas?\b|\bnon[- ]performing\b|\basset quality\b|\bstressed (?:loans?|assets?)\b", re.I)
_REPORT = re.compile(r"\bannual report\b|\bbefore (?:reading|i read|looking at)\b", re.I)
_READING = re.compile(r"\bannual report\b|\bbefore (?:reading|i read|looking at)\b|\bwhat should i (?:understand|know|look (?:at|for)|check|read)\b|"
                      r"\bhow (?:do i|to|should i) read\b", re.I)
_SHORT = re.compile(r"\bfew lines\b|\bin short\b|\bbriefly\b|\bin brief\b|\bone line\b|\bin a (?:line|sentence|nutshell)\b|\bquick summary\b|"
                    r"\btl;?dr\b|\bshort summary\b", re.I)


# The coordinator, 26 Dec 2026 (the owner's 35 questions, B3's run: Q3 valuation, Q14 asset quality, Q18 the US business, Q20 the order book
# all got the generic lead): a question that names a measure or a part of the business leads with that measure from held data, or says
# first what is not held and which filing prints it; if neither can be done, the default does not open. The categories, in reading order:
PARTS: Tuple[Tuple[str, Any], ...] = tuple((k, re.compile(v, re.I)) for k, v in (
    ("valuation", r"\bvaluations?\b|\bvalued\b|\bexpensive\b|\bcheap\b|\bp\s*/\s*e\b|\bpe ratio\b|\bmultiples?\b|\bprice to earnings\b"),
    ("debt", r"\bdebt\b|\bborrowings?\b|\bnet debt\b|\binterest coverage\b|\bgearing\b|\bleverage(?:d)?\b"),
    ("margin", r"\bmargins?\b|\bprofitability\b"),
    ("cash_flow", r"\bcash ?flows?\b|\bfree cash\b|\bfcf\b|\bcash generation\b|\bcash from operations\b|\boperating cash\b"),
    ("capex", r"\bcapex\b|\bcapital expenditure\b|\bcapital spending\b"),
    ("working_capital", r"\bworking capital\b|\binventor(?:y|ies)\b|\breceivables?\b|\bdebtor days\b"),
    ("order_book", r"\border ?books?\b|\border (?:inflows?|intake|backlog|pipeline)\b|\bbacklog\b"),
    ("segment", r"\bsegments?\b|\bdivisions?\b|\bverticals?\b|\bbusiness (?:lines?|mix)\b|\brevenue mix\b|\bgeograph\w*\b|\bexports?\b|"
                r"\b(?:us|usa|american|north american|europe(?:an)?|domestic|india|indian|international|overseas|global) (?:business|revenue|sales|market|operations)\b"),
))
# where each part is printed when FinLit holds it for no company page: named in the first line of an answer that cannot give it
WHERE = {"segment": "its annual report's segment note and its investor presentation", "order_book": "its investor presentation and its "
         "quarterly results press release", "margin": "its quarterly results filing and investor presentation", "debt": "its annual report's balance sheet", "cash_flow": "its annual report's cash flow statement",
         "capex": "its annual report's cash flow statement", "working_capital": "its annual report's balance sheet"}


def no_reason(period: Optional[str]) -> str:
    """The coordinator's point 3 (26 Dec 2026): FinLit keeps results press releases, presentations and call transcripts for many companies, so
    "FinLit holds no reason" may be untrue; the answer says only what was read. Pure: tested."""
    when = f" for {period}" if period else ""
    return f"The figures read here don't give a reason; the results press release and the call{when} may."


def measure_parts(question: str) -> List[str]:
    """The measures or parts of the business a question names, in PARTS order. Pure: tested."""
    return [k for k, rx in PARTS if rx.search(question or "")]


def asks_measure(question: str) -> bool:
    """The question names a company measure: one the KPI registry may hold (kpicards.WORDS, "bad loans"/NPA) or a part of the business
    (PARTS). Pure: tested."""
    from . import kpicards as KC
    return bool(_BAD_LOANS.search(question or "")) or bool(KC.ANY.search(f" {KC.norm(question)} ")) or bool(measure_parts(question))


def _yearly(fin: Dict[str, Any], stmt: str, key: str) -> List[Tuple[str, float]]:
    t = (((fin or {}).get("yearly") or {}).get(stmt)) or {}
    return [(p, float(v)) for p, v in zip(t.get("periods") or [], (t.get("rows") or {}).get(key) or []) if isinstance(v, (int, float))]


def part_items(name: str, sym: str, part: str, fin: Dict[str, Any], ratios: Dict[str, Any], lender: bool, question: str) -> List[Dict[str, Any]]:
    """The lead and points for a part of the business asked, from held data (the quarterly and yearly statements, the ratios and valuation
    history); a part FinLit's company report does not hold says so first and names where it is printed (WHERE). Every figure cited. Empty:
    nothing to say. Pure: tested."""
    from . import valuecards as VC
    from .cards import LENDER_RATIO_WHY, NOT_FOR_LENDERS
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    b = f" · {basis}" if basis else ""
    why = " " + no_reason(None) if _WHY.search(question or "") else ""

    def item(part_, text):
        return {"part": part_, "text": text, "source": "FinLit company report", "date": None}

    def lead_and(lines: List[str], head: str) -> List[Dict[str, Any]]:
        if not lines:
            return []
        first = lines[0][2:] if lines[0].startswith("- ") else lines[0]
        return [item("lead", f"{head}{first}{why}")] + [item("points", x[2:] if x.startswith("- ") else x) for x in lines[1:]]
    not_held = [item("lead", f"FinLit's company report holds no {part.replace('_', ' ')} figures for {name}; {WHERE.get(part, 'its filings')} "
                f"print them. FinLit's own figures for {name} follow.")]
    if part == "valuation":
        return lead_and(VC.pe_lines(ratios, VC.years_asked(question)), f"{name}'s valuation, from FinLit's company report: ") or \
            [item("lead", f"FinLit holds no P/E history for {name} yet. FinLit's own figures for {name} follow.")]
    if part == "debt":
        lines = VC.debt_lines(fin, ratios, bool(re.search(r"\bservic\w*|\bcoverage\b|\binterest\b", question or "", re.I)))
        if lender:
            return [item("lead", f"{name} is a bank or finance company: debt to equity is {LENDER_RATIO_WHY}.")] + [item("points", x[2:]) for x in lines]
        return lead_and(lines, f"{name}'s debt, from FinLit's company report: ") or not_held
    if part == "margin":
        if lender:            # a lender's margin is its net interest margin: the registry's, read first by the caller
            return [item("lead", f"FinLit's KPI registry holds no filed net interest margin for {name}; {WHERE['margin']} print it. FinLit's own "
                         f"figures for {name} follow.")]
        rows = {r["key"]: r for r in quarter_rows(fin, lender)}
        rev, op, np_ = rows.get("revenue"), rows.get("operating_profit"), rows.get("net_profit")
        if not rev or not op or not rev["now"]:
            return not_held
        cite = _cite(list(rows.values()))
        om = op["now"] / rev["now"] * 100
        lead = f"{name}'s operating margin was {om:.1f}% in the {rev['period']} quarter (operating profit {_shown('operating_profit', op['now'])} on revenue {_shown('revenue', rev['now'])})"
        if op["year_ago"] is not None and rev["year_ago"]:
            lead += f", against {op['year_ago'] / rev['year_ago'] * 100:.1f}% in the {rev['year_period']} quarter"
        out = [item("lead", f"{lead} {cite}.{why}")]
        if np_ and rev["now"]:
            out.append(item("points", f"Net margin: {np_['now'] / rev['now'] * 100:.1f}% in the {rev['period']} quarter {cite}"))
        yr = dict(_yearly(fin, "pl", "revenue")); yo = _yearly(fin, "pl", "operating_profit")
        by_year = [f"{p} {v / yr[p] * 100:.1f}%" for p, v in yo if yr.get(p)]
        if len(by_year) >= 2:
            out.append(item("points", f"Operating margin by year: {', '.join(by_year)} [FinLit company report, yearly results{b}]"))
        return out
    if part in ("cash_flow", "capex"):
        keys = (("operating", "Cash from operations"), ("free_cash_flow", "Free cash flow"), ("capex", "Capital expenditure"))
        keys = keys[2:] + keys[:2] if part == "capex" else keys
        src = f"[FinLit company report, cash flow statement{b}]"
        out: List[Dict[str, Any]] = []
        for k, label in keys:
            vals = _yearly(fin, "cf", k)
            if not vals:
                continue
            text = f"{label}: {fmt_unit(vals[-1][1], 'Cr')} in {vals[-1][0]}" + (f", against {fmt_unit(vals[-2][1], 'Cr')} in {vals[-2][0]}" if len(vals) > 1 else "")
            out.append(item("lead" if not out else "points", (f"{name}'s {text[0].lower()}{text[1:]} {src}.{why}") if not out else f"{text} {src}"))
        return out or not_held
    if part == "working_capital":
        if lender:
            return [item("lead", f"Working capital is {NOT_FOR_LENDERS} ({name} is a bank or finance company).")]
        src = f"[FinLit company report, balance sheet{b}]"
        out = []
        for k, label in (("inventories", "Inventories"), ("receivables", "Receivables")):
            vals = _yearly(fin, "bs", k)
            if vals:
                text = f"{label}: {fmt_unit(vals[-1][1], 'Cr')} in {vals[-1][0]}" + (f", against {fmt_unit(vals[-2][1], 'Cr')} in {vals[-2][0]}" if len(vals) > 1 else "")
                out.append(item("lead" if not out else "points", f"{name}'s {text[0].lower()}{text[1:]} {src}.{why}" if not out else f"{text} {src}"))
        return out or not_held
    return not_held             # a segment, a region or the order book: not in the company report's statements


def asks_short(question: str) -> bool:
    """"In a few lines", "briefly", "in short": the short level (the coordinator's (e)). Pure: tested."""
    return bool(_SHORT.search(question or ""))


def sector_line(name: str, sym: str, profile: Dict[str, Any], as_of: Optional[str]) -> Optional[str]:
    """What the company is when no brief is published: its industry and sector from FinLit's company page. None: neither held. Pure: tested."""
    ind = str(profile.get("subIndustry") or profile.get("industry") or "").strip()
    sec = str(profile.get("sector") or profile.get("macroSector") or "").strip()
    if not ind and not sec:
        return None
    where = ind + (f" ({sec})" if sec and sec.lower() != ind.lower() else "") if ind else sec
    return f"{name} is in {where}. [FinLit's {sym} company page" + (f", {_day(as_of)}" if as_of else "") + "]"


def _q_index(c: Dict[str, Any]) -> Optional[int]:
    """A filed cell's quarter as a running number (its period end's year and month, else its "Q2 FY27" label). Pure."""
    end = str(c.get("periodEnd") or "")[:10]
    try:
        d = date.fromisoformat(end)
        return d.year * 4 + (d.month - 1) // 3
    except ValueError:
        pass
    m = re.match(r"^\s*Q([1-4])\s*FY\s*'?(\d{2,4})\s*$", str(c.get("quarter") or ""), re.I)
    if not m:
        return None
    fy = int(m.group(2)) % 100
    return fy * 4 + int(m.group(1))


def consecutive(cells: Sequence[Dict[str, Any]]) -> bool:
    """The coordinator's point 2: the filed cells (newest first) are quarters that follow each other, with none missing between them (SBI and
    Kotak hold 3 of 5). Pure: tested."""
    ix = [_q_index(c) for c in cells]
    return len(ix) >= 2 and all(x is not None for x in ix) and all(a - b == 1 for a, b in zip(ix, ix[1:]))


def measure_items(name: str, block: Dict[str, Any], question: str, ask_why: bool, lender: bool = True) -> List[Dict[str, Any]]:
    """The lead, points and definition for a measure asked, from the registry's served company block: the direction over the filed quarters
    (newest first, at most five), each quarter with its filing and page; a blank measure says so in the first line and names the filing that
    prints it. Empty: no registry measure of this company's industry is asked. Pure: tested."""
    from . import kpicards as KC
    row = (block or {}).get("company") or {}
    defs = {k["id"]: k for k in (block or {}).get("kpis") or []}
    if (not row or not defs) and lender and _BAD_LOANS.search(question or ""):    # a lender with no registry row: what is not held, and where
        return [{"part": "lead", "text": f"FinLit's KPI registry holds no bad-loan figures (gross and net NPA) for {name}; the company prints "
                 f"them in its quarterly results filing. FinLit's own figures for {name} follow.", "source": "FinLit KPI registry", "date": None}]
    if not row or not defs:
        return []
    kpis = KC.kpis_asked(question, list(defs))
    if not kpis and _BAD_LOANS.search(question or ""):
        kpis = [k for k in ("gnpa", "nnpa") if k in defs]
    if not kpis:
        return []
    out: List[Dict[str, Any]] = []
    heads: List[str] = []
    for k in kpis[:2]:
        label = (defs.get(k) or {}).get("name") or k
        cells = KC._filed(row, k)[:5]
        if not cells:
            gap = KC.blank_line(row, k, label)
            said = gap[2:].removesuffix(" [FinLit KPI registry]").strip() if gap else ""
            doc = next((c for c in (row.get("kpis") or {}).get(k) or [] if (c.get("document") or {}).get("kind")), None)
            if said:                                     # a settled reason (not printed, not applicable ...), as the registry words it
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name} ({said.rstrip('.')}). [FinLit KPI registry]")
            elif doc is not None:                        # the figure is in a filing FinLit has not read the line from: that filing, named
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name}: the {doc['document']['kind'].lower()} for {doc['quarter']} "
                             f"prints it, and FinLit has not read the line from it yet [{KC.cite(doc)}].")
            else:
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name}; the company prints it in its quarterly results filing and "
                             f"investor presentation, which FinLit has not read for it yet. [FinLit KPI registry]")
            continue
        new = cells[0]
        if len(cells) >= 2 and isinstance(new.get("value"), (int, float)) and isinstance(cells[1].get("value"), (int, float)):
            vals = [c["value"] for c in cells if isinstance(c.get("value"), (int, float))]
            down, up = all(a < b for a, b in zip(vals, vals[1:])), all(a > b for a, b in zip(vals, vals[1:]))
            way = "fell" if new["value"] < cells[1]["value"] else ("rose" if new["value"] > cells[1]["value"] else "held")
            run = (f", {'down' if down else 'up'} in each of the last {len(vals) - 1} quarters" if (down or up) and len(vals) >= 3
                   and consecutive([c for c in cells if isinstance(c.get("value"), (int, float))]) else "")
            heads.append(f"{name}'s {label} {way} from {cells[1]['valueText']} in {cells[1]['quarter']} to {new['valueText']} in {new['quarter']}{run} "
                         f"[{KC.cite(new)}].")
        else:
            heads.append(f"{name}'s {label} was {new['valueText']} in {new['quarter']}; FinLit's KPI registry holds no earlier filed quarter to "
                         f"compare [{KC.cite(new)}].")
        out += [{"part": "points", "text": f"{label}, {c['quarter']}: {c['valueText']} [{KC.cite(c)}]", "source": "FinLit KPI registry",
                 "date": (c.get("document") or {}).get("filed")} for c in cells[1:]]
        d = (defs.get(k) or {}).get("definition")
        if d:
            out.append({"part": "define", "text": f"{label}: {d} [FinLit KPI registry: {label}]", "source": "FinLit KPI registry", "date": None})
    newest = next((KC._filed(row, k)[0]["quarter"] for k in kpis[:2] if KC._filed(row, k)), None)
    lead = " ".join(heads) + (" " + no_reason(newest) if ask_why else "")
    return [{"part": "lead", "text": lead, "source": "FinLit KPI registry", "date": None}] + out


async def special_items(gw: Any, question: str, name: str, sym: str, summary: Dict[str, Any], lead_kind: str, fin: Optional[Dict[str, Any]] = None,
                        lender: bool = False) -> Optional[List[Dict[str, Any]]]:
    """The served reads a measure or a report-reading question needs: the KPI registry's company row (/api/kpi-registry/company/<sym>, never
    the table), or the sector's FinLit Learn pieces on what to read (the sector doc of the company's industry). Empty: nothing held, and the
    answer leads as the quarter. Never raises."""
    try:
        if lead_kind == "measure":
            block = await gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry")
            got = measure_items(name, block if isinstance(block, dict) else {}, question, bool(_WHY.search(question or "")), lender)
            if got:
                return got
            parts = measure_parts(question)
            if not parts:            # a registry word of another industry, nothing held for it: the default does not open (None)
                return None
            ratios = await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios") if parts[0] in ("valuation", "debt") else {}
            return part_items(name, sym, parts[0], fin or {}, ratios if isinstance(ratios, dict) else {}, lender, question) or None
        prof = summary.get("profile") or {}
        from .ladder import piece_text
        tax = await gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")
        docs = learn_docs_for(tax if isinstance(tax, dict) else {})
        pieces: List[Dict[str, Any]] = []
        for slug in docs:                           # the sub-industry's doc first, then the industry's
            got = await gw.json("/api/learn/pieces", {"q": "what to read in the annual report key measures", "id": slug, "limit": 3})
            pieces = [p for p in ((got or {}).get("pieces") or []) if isinstance(p, dict) and piece_text(p)][:3]
            if pieces:
                break
        ind = str((tax or {}).get("basic_industry") or (tax or {}).get("industry") or prof.get("industry") or "its industry")
        if not docs:
            return [{"part": "lead", "text": f"FinLit Learn holds no reading guide for {ind} yet. In {name}'s annual report, the Management "
                     f"Discussion and Analysis section sets out the business, its risks and the year's figures; FinLit's figures for {name} follow.",
                     "source": "FinLit Learn", "date": None}]
        if not pieces:            # a guide is held, but none of its pieces came back in time: never "no guide", the page is named
            return [{"part": "lead", "text": f"FinLit Learn's {ind} guide sets out what to read in {name}'s annual report (finlitventures.com"
                     f"{docs[0]}); FinLit's figures for {name} follow.", "source": "FinLit Learn", "date": None}]
        lead = f"Before {name}'s annual report: what FinLit Learn's {ind} guide says to read first, with {name}'s latest held figures below."
        return [{"part": "lead", "text": lead, "source": "FinLit Learn", "date": None}] + \
            [{"part": "points", "text": f"{piece_text(p)} ({p.get('cite') or 'FinLit Learn'})", "source": "FinLit Learn", "date": None} for p in pieces]
    except Exception:
        return None if lead_kind == "measure" else []


def learn_docs_for(tax: Dict[str, Any]) -> List[str]:
    """The FinLit Learn docs of a company's classification (its company_classification row, as /api/taxonomy/company serves it): the
    sub-industry's doc first, then the industry's, those that are published (phase 1, with a page), as learn_api._sub_id and tree.chain place
    them (filingday.industry_docs does the same). Empty: no published doc in the company's chain. Pure: tested."""
    from ..learn import api as learn_api, tree
    sub = learn_api._sub_id({k: tax.get(k) for k in ("sector", "industry", "basic_industry")})
    if not sub:
        return []
    chain = [d for d in tree.chain(sub) if d.get("level") in ("sub", "industry") and d.get("phase") == 1 and d.get("slug")]
    return [str(d["slug"]) for d in sorted(chain, key=lambda d: d["level"] != "sub")]


def lead_of(question: str) -> str:
    """The lead the question's own shape asks for: "why" (why did profit fall, kyun gira), "quarter" (the quarter, results, numbers, recent
    performance, how is it doing), else "business" (tell me about X, a bare name). Pure: tested."""
    q = question or ""
    if _REPORT.search(q):                    # the annual report or "before reading" named: the sector's reading points
        return "reading"
    if asks_measure(q):                      # a measure wins over "what should I check in X's order book" (the coordinator's point 5)
        return "measure"
    if _READING.search(q):
        return "reading"
    if _WHY.search(q):
        return "why"
    return "quarter" if _QUARTERISH.search(q) else "business"


_DOWN = re.compile(r"\b(?:fell|fall\w*|drop\w*|declin\w*|decreas\w*|slump\w*|slid\w*|shr[iu]nk\w*|lower|weak\w*|down|loss\w*|gir\w*|ghat\w*|kam)\b", re.I)
_UP = re.compile(r"\b(?:rose|rise|rising|grew|grow\w*|jump\w*|surg\w*|increas\w*|higher|strong\w*|up|swung back|turn\w* around|badh\w*|badha\w*)\b", re.I)
_MEASURE_WORDS = (("net_profit", r"\bprofit\w*\b|\bearnings\b|\bpat\b|\bmunafa\b"), ("revenue", r"\brevenue\b|\bsales\b|\bturnover\b|\btop ?line\b"),
                  ("operating_profit", r"\boperating\b|\bebitda\b|\bmargin\w*\b"), ("eps", r"\beps\b"))


def why_lines(name: str, rows: Sequence[Dict[str, Any]], question: str) -> Optional[Tuple[str, List[str]]]:
    """For a "why" question: the lead that states the change asked about from the held figures, says plainly that FinLit holds no reason stated
    by the company, and corrects a premise the figures do not bear out; then what the held figures show beside it (where the change sits
    against revenue). Every figure is a held one, cited; no cause is supplied. None: no measure held. Pure: tested."""
    by = {r["key"]: r for r in rows}
    key = next((k for k, pat in _MEASURE_WORDS if re.search(pat, question or "", re.I) and k in by), None) or \
        ("net_profit" if "net_profit" in by else ("revenue" if "revenue" in by else None))
    if key is None:
        return None
    r = by[key]
    cite = _cite(rows)
    asked = "down" if _DOWN.search(question or "") else ("up" if _UP.search(question or "") else None)
    measure = r["short"].lower()

    def move(pct: float, against: str) -> str:
        return f"{'rose' if pct >= 0 else 'fell'} {abs(pct):.1f}% on {against}"
    if r["yoy"] is None and r["qoq"] is None:          # a loss on either side: the change in words (loss_change), then the no-reason line
        lost = loss_change(r) or loss_change(r, "quarter")
        if not lost:
            return None
        head = f"In the {r['period']} quarter, {name}'s {lost}. {no_reason('the ' + str(r['period']) + ' quarter')} {cite}"
        rev = by.get("revenue")
        shows = []
        if key != "revenue" and rev is not None and rev["yoy"] is not None:
            shows.append(f"What the figures show: Revenue {move(rev['yoy'], 'a year earlier')}, to {_shown('revenue', rev['now'])}. {cite}")
        op = by.get("operating_profit")
        if key == "net_profit" and op is not None and loss_change(op):
            shows.append(f"What the figures show: {loss_change(op)[0].upper()}{loss_change(op)[1:]}. {cite}")
        return head, shows[:2]
    yoy_dir = None if r["yoy"] is None else ("up" if r["yoy"] >= 0 else "down")
    qoq_dir = None if r["qoq"] is None else ("up" if r["qoq"] >= 0 else "down")
    now = _shown(key, r["now"])
    if asked and yoy_dir and asked != yoy_dir and qoq_dir == asked:
        head = (f"In the {r['period']} quarter, {name}'s {measure} {move(r['qoq'], 'the quarter before (' + str(r['before_period']) + ')')}, to "
                f"{now}, though it {move(r['yoy'], 'a year earlier')}.")
    elif asked and yoy_dir and asked != yoy_dir:
        head = f"In the {r['period']} quarter, {name}'s {measure} did not {'fall' if asked == 'down' else 'rise'} on a year earlier: it {move(r['yoy'], 'the ' + str(r['year_period']) + ' quarter')}, to {now}."
    elif yoy_dir:
        head = f"In the {r['period']} quarter, {name}'s {measure} {move(r['yoy'], 'the ' + str(r['year_period']) + ' quarter')}, to {now}."
    else:
        head = f"In the {r['period']} quarter, {name}'s {measure} {move(r['qoq'], 'the quarter before (' + str(r['before_period']) + ')')}, to {now}."
    head += f" {no_reason('the ' + str(r['period']) + ' quarter')} {cite}"
    shows: List[str] = []
    rev = by.get("revenue")
    if key != "revenue" and rev is not None and rev["yoy"] is not None and r["yoy"] is not None:
        if (rev["yoy"] >= 0) != (r["yoy"] >= 0) or abs(rev["yoy"] - r["yoy"]) >= 5:
            shows.append(f"What the figures show: Revenue {move(rev['yoy'], 'a year earlier')} while {measure} {move(r['yoy'], 'a year earlier')}: the difference lies "
                         f"below the revenue line (costs, interest, tax or one-off items), which the results filing sets out line by line. {cite}")
        else:
            shows.append(f"What the figures show: Revenue {move(rev['yoy'], 'a year earlier')}, close to the change in {measure}: the change moved with revenue. {cite}")
    op = by.get("operating_profit")
    if key == "net_profit" and op is not None and op["yoy"] is not None and r["yoy"] is not None and (op["yoy"] >= 0) != (r["yoy"] >= 0):
        shows.append(f"What the figures show: {op['short']} {move(op['yoy'], 'a year earlier')}, the other way from {measure}: the change came after operating "
                     f"profit (interest, depreciation, tax or one-off items). {cite}")
    return head, shows[:2]


# OWN-AI's carry-over (#2640, ask/carryover.carry) answers a follow-up with no subject of its own as "<question> (about <company>)": the
# bracket is borrowed, not asked, so it never counts as the question naming the company itself (no full explainer for "and its margin?").
# CodeQL (train 35, 26 Dec 2026): no \s* at either end, which made the match quadratic on a long run of spaces; the text is stripped instead
_CARRIED = re.compile(r"\(about [^()]+\)$")


def own_part(question: str) -> str:
    """The member's own words of a question the carry-over completed (its trailing "(about ...)" taken off). Pure: tested."""
    q = (question or "").rstrip()
    m = _CARRIED.search(q)
    return (q[:m.start()] if m else q).rstrip()


# the coordinator's (a), 26 Dec 2026: a definition question that names a company only as where the member met the term ("What does operating
# leverage mean? I saw it in X's report") is a concept question, for any term, in the glossary or not
# CodeQL care (26 Dec 2026): matched on the question with its whitespace collapsed to single spaces, so the pattern uses single literal spaces
# and no part of it can match the same run of spaces as the next (no \s+ beside a lazy group: linear)
_DEFINE_FORM = re.compile(r"^(?:what (?:does|do) (?P<a>[^?]+?) (?:mean|stand for)\b|what is meant by (?P<b>[^?.!,;]+)|"
                          r"(?:define|meaning of|explain the (?:term|concept|idea)(?: of)?) (?P<c>[^?.!,;]+)|"
                          r"what (?:is|are) (?:an? |the )?(?P<d>[^?.!]+?) ?\?)", re.I)


def concept_term(question: str) -> Optional[str]:
    """The term of a definition-shaped first sentence ("What does X mean", "What is meant by X", "Define X", "What is X?"), else None. The
    caller decides whether the term itself names the company. Pure: tested."""
    m = _DEFINE_FORM.match(" ".join((question or "").split()))
    if not m:
        return None
    return next((g for g in m.groups() if g), None)


def asks_about_company(question: str, names: Any, symbols: Any) -> Optional[str]:
    """Does the question itself ask about a company? The symbol of the one company it names by itself (companies.find, with #2621's weak-match
    rule inside it), when no must-not rule holds (default_opens); else None. For OWN-AI's carry-over (#2640): a follow-up whose subject is
    borrowed from an earlier turn ("and its margin?") names no company itself, so it never gets the full explainer. Pure: tested."""
    from . import companies as C
    question = own_part(question)
    if not default_opens(question):
        return None
    term = concept_term(question)
    if term is not None and not C.find(term, names, symbols, limit=1):     # "What does operating leverage mean? I saw it in X's report"
        return None
    found = C.find(question, names, symbols, limit=2)
    return found[0] if len(found) == 1 else None


async def default_card(gw: Any, question: str, sym: str) -> Optional[Dict[str, Any]]:
    """The one-company default (the ladder calls it where it would give the bare price card for `sym`): None when the switch is off (no read at
    all), when a must-not rule holds (default_opens), or when the question does not name exactly this one company; else the explainer, led as
    the question's shape asks (lead_of)."""
    from . import answershape, companies as C
    if not answershape.enabled() or not default_opens(question):
        return None
    names, symbols = await C.load(gw)
    if asks_about_company(question, names, symbols) != sym:   # two companies, another one, or none named: never a guess (A1, #2621)
        return None
    card = await _explain(gw, question, sym, lead_of(question), short=asks_short(question))
    from .cards import passes_guard
    if passes_guard(card) is None:           # the same advice guard as every card (OWN-AI's review: the ladder returns before its own guards)
        return None
    calls = [("get_company_card", {"symbol": sym}), ("get_financials", {"symbol": sym}), ("get_company_brief", {"symbol": sym})]
    kind = lead_of(question)
    if kind == "measure":
        calls.append(("get_kpis", {"symbol": sym}))
    elif kind == "reading":
        calls.append(("search_documents", {"query": "what to read in the annual report", "symbol": sym}))
    return dict(card, calls=calls)
