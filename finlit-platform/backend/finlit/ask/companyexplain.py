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


def _label_end(label: Any) -> Optional[Tuple[int, int]]:
    """(year, month) of a "Sep 2026" period label, else None. Pure."""
    m = re.match(r"^([A-Za-z]{3})[a-z]* (\d{4})$", str(label or "").strip())
    months = {m_: i for i, m_ in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
    return (int(m.group(2)), months[m.group(1).lower()]) if m and m.group(1).lower() in months else None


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
    if not end:                                          # no period ends served: the "Sep 2026" labels say the same
        lab = _label_end(per[latest])
        if lab:
            year_ago = next((i for i, x in enumerate(per) if _label_end(x) == (lab[0] - 1, lab[1])), None)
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
    if lead_kind in ("quarter", "why", "measure", "reading", "claim", "span", "check"):    # the question's shape decides the lead
        results_first = True
    elif lead_kind == "business":
        results_first = False
    # the why, a measure asked (the KPI registry) or a report-reading guide (Learn) leads with its own line and points, built for the question
    special = (by.get("lead") or [None])[0] if lead_kind in ("why", "measure", "reading", "claim", "span", "check") else None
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
        if not items:                        # the coordinator (sealed set 4, F): an empty section is left out, its reason kept for the graders
            parts["missing"][key] = reason
            continue
        n += 1
        lines += ["", f"{n}. {head}"] + [f"- {x}" for x in items]
    asks = [f"What were {name}'s latest quarterly results?" if not results_first else f"How has {name}'s business changed over five years?",
            f"How is {name} valued against its own history?", f"What are the main risks for {name}'s business?"]
    followups = [q for q in asks if not _JUDGE.search(q)][:3]
    return {"text": "\n".join(lines), "parts": parts, "followups": followups, "asOf": (pack_ or {}).get("asOf")}


def KC_filed(block: Dict[str, Any], kid: str) -> List[Dict[str, Any]]:
    from . import kpicards as KC
    return KC._filed((block or {}).get("company") or {}, kid)


async def _none() -> None:
    return None


async def _explain(gw: Any, question: str, sym: str, lead_kind: Optional[str] = None, short: bool = False) -> Optional[Dict[str, Any]]:
    """The explainer for one company already found: its three reads run together (the company summary, the quarterly results, the published
    brief), each failing alone; any figure it says is the reads'. None: nothing held to say."""
    import asyncio
    from . import briefs as BR
    from .cards import _is_lender
    from .profilecards import about_card
    summary, fin, brief, lender, reg = await asyncio.gather(
        gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}"), gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements"),
        gw.json(BR.ROUTE.format(s=sym), subject=f"The company brief of {sym}"), _is_lender(gw, sym),
        gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry") if lead_kind else _none(), return_exceptions=True)
    reg = reg if isinstance(reg, dict) else {}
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
    built = False                                        # the lead was built for what the question asks (a measure, a claim, a span ...)
    if lead_kind == "why":
        w = why_lines(name, quarter_rows(fin, lender), question)
        if w:
            p["items"] = [{"part": "lead", "text": w[0], "source": SRC, "date": p.get("asOf")}] + \
                [{"part": "points", "text": x, "source": SRC, "date": p.get("asOf")} for x in w[1]] + p["items"]
    elif lead_kind in ("measure", "reading", "claim", "span", "check"):
        got = await special_items(gw, question, name, sym, summary, lead_kind, fin, lender)
        if got is None:                                  # a measure asked that FinLit can neither give nor place: the default does not open
            return None
        p["items"] = got + p["items"]
        built = bool(got)
    if lead_kind in ("quarter", "business", "why", "reading") and not built and reg:
        # B: the question names no measure word, but means one of its industry's measures ("enough capital to absorb losses" is the CRAR):
        # matched by the measures' own names, definitions and Glossary meanings; led with it when it matches
        meant, grade = match_graded(question, reg, name, sym)
        if meant:
            got = measure_items(name, reg, question, bool(_WHY.search(question or "")), lender, meant=meant, grade=grade)
            if got:
                p["items"] = [x for x in p["items"] if x["part"] not in ("lead", "points", "define")]
                p["items"] = got + p["items"]
                lead_kind, built = "measure", True
    r = render(p, question, lead_kind, short=short)
    if r is None:
        return None
    return {"kind": "company", "text": r["text"], "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_company_card", "get_financials", "get_company_brief"], "shared": False, "subject": {"kind": "company", "id": sym},
            "followups": r["followups"], "parts": r["parts"], "level": r.get("level") or "standard",     # a full answer, judged as one
            "name": name, "built": built, **({"registry_line": check_items(name, sym, reg, [])[0]["text"]} if reg and not built
                                               and any(KC_filed(reg, k["id"]) for k in reg.get("kpis") or []) else {})}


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
    return finish(question, await _explain(gw, question, found[0]), found[0], None)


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
                    r"\bhistory\b|\bagainst\b|\bimprov\w*\b|\bworsen\w*\b|\bgoing (?:up|down)\b|\brising\b|\bfalling\b|\bmatter\w*\b|\bhappening\b|"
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
    if _MINE.search(q) or _EXAMPLE.search(q) or is_comparison(q) or advice_intent(q):
        return False
    claim = claim_of(q) is not None          # a claim ("debt doubled", "the share price jumped 20%") is checked, or said uncheckable: no lookup
    if _PRICE.search(q) and not claim:
        return False
    if _FIGURE.search(q) and not (_WHY.search(q) or _EXPLAIN_VERB.search(q) or _TREND.search(q) or claim):
        return False
    if define_term(q):                           # "What is EPS?", "What does ROE mean?": the Glossary answers it
        return False
    return True


# The coordinator (26 Dec 2026): decided by what is ASKED FOR, never by a word that is present. A question asking for a figure, a money
# measure or how the company is doing is the explainer's whatever else it mentions; the ladder's own evidence answers only when the thing
# asked is one the explainer has no line for. today, recently, lately, this week, filed, say, disclosed, in case, index, management and
# board never decide alone. CodeQL care: literal alternations with word edges, bounded gaps ({0,40}) between literals, nothing unbounded.
_MONEY = re.compile(
    r"\b(?:revenues?|sales|turnover|top ?line|profits?|profitab\w*|earn\w*|income|loss(?:es)?|margins?|ebitda|ebit|cash|debt|borrow\w*|"
    r"liabilit\w*|assets?|equity|eps|dividends?|valuations?|valued|pe ratio|roe|roce|roa|nim|npas?|bad loans?|capital|interest|costs?|"
    r"expenses?|spend\w*|growth|grew|grow\w*|perform\w*|results?|numbers|figures?|quarter\w*|balance sheet|working capital|capex|"
    r"inventor\w*|receivables?|payables?|tax|munafa|kamai|kamaai|kamaya|kamayi|kamata|kamati|kamate|bikri|karz|karza|karze|karj|karja|udhaar|"
    r"order book|order inflow|book value|net worth|fcf|ratios?)\b|"
    r"\bp ?/ ?e\b|\bhow (?:has|have|did|is|are|was) .{0,40}?\b(?:done|doing|do|fared|performed|performing)\b", re.I)
# asked for, and never the explainer's whatever else is said: (pattern, what was asked in FinLit's own words)
_ASKED_ALWAYS = (
    (r"\bwhen (?:is|was|will|does|did) .{0,40}?\b(?:agm|egm|annual general meeting|record date|ex-date|ex date|book closure|listed|listing|ipo|"
     r"board meeting|results? date)\b|\b(?:agm|egm|record date|ex-date|book closure) (?:date|kab)\b|\bdividend (?:date|record date|payment date|kab)\b|"
     r"\bex-dividend\b|\bwhen is (?:the |its )?(?:agm|egm)\b|\b(?:agm|egm)\b", "its meeting, record and listing dates"),
    (r"\bwhen (?:are|is|will|do|does) .{0,40}?\bresults?\b|\bresults? (?:date|kab)\b|\bresults? kab\b", "the date of its next results"),
    (r"\brecord date\b|\bex-date\b|\bex date\b|\bbook closure\b", "its meeting, record and listing dates"),
    (r"\b(?:what|how much|which) dividends?\b(?! yield| payout| cover)|\bdividends? (?:paid|declared|history|kitna|per share)\b|"
     r"\b(?:did|has|have|will|when) .{0,40}?\b(?:pay|paid|declare\w*|announce\w*) .{0,20}?\bdividends?\b|\b(?:last|latest|recent|interim|final) dividends?\b|"
     r"\bdividends? (?:diya|diye|di|mila|mile|de\w*)\b",
     "its dividends and their dates"),
    (r"\bwho (?:runs|heads|leads|manages|founded|owns the company)\b|\bwho (?:is|are|was|were) (?:the |its )?(?:ceo|cfo|md|chairman|chairperson|"
     r"founders?|promoters?|independent directors?|directors?|board|management|key managerial)\b|\b(?:name|names) of (?:the|its) (?:ceo|cfo|"
     r"md|chairman|chairperson|directors?|founders?)\b", "who runs it (its management and board)"),
    (r"\b(?:isin|face value|lot size|bse code|nse code|scrip code)\b", "its identifiers (ISIN, codes, face value)"),
    (r"\bcredit ratings?\b|\brating agenc\w*\b|\b(?:its|the) rating\b|\brated by\b", "its credit rating"),
    (r"\b(?:court|nclt|lawsuits?|litigation|legal cases?|cases? against|sebi order|penalt(?:y|ies) (?:on|from|by))\b", "legal cases"),
    (r"\bin (?:the )?(?:nifty|sensex)\b|\bnifty ?50\b|\bindex (?:member\w*|constituent\w*|inclusion)\b", "index membership"),
    (r"\b(?:mutual funds?|which funds|fiis?|diis?|institutions?) (?:hold|own|holding|bought|sold)\b|\bwho (?:holds|owns)\b|"
     r"\bshareholding( pattern)?\b|\bpromoter (?:holding|stake)\b|\bpledg\w*\b", "who holds its shares"),
    (r"\bpromoters? (?:sell|sold|selling|buy|bought|buying)\b|\binsiders? (?:sell|sold|buy|bought)\b", "what its promoters and insiders traded"),
    (r"\bhow many (?:employees|people work|staff|plants|factories)\b", "counts of its employees or plants"),
    (r"\b(?:annual report|presentation|transcript|filing)\b.{0,40}?\b(?:say|said|says|mention\w*|talk\w*)\b", "the text of its reports and presentations"),
    (r"\b(?:management|ceo|cfo|md|chairman|chairperson|promoters?|the call|concall|con-call|earnings call)\b"
     r".{0,40}?\b(?:say|said|says|guided|commented|talk\w*)\b|\banalysts? (?:ask|asked|asking|question\w*)\b|"
     r"\bquestions? (?:on|in|during|at) the (?:call|concall|earnings call)\b", "what its management said in calls or guidance"),
    (r"\b(?:any|latest|recent) news\b|\bnews (?:on|about|of|from)\b|\bpress releases?\b|\bannouncements?\b|\bkhabar\w*\b|\bsamachar\b",
     "its latest news and announcements"),
    (r"\bauditors?\b", "its auditors"),
)
# asked for when the question asks for no figure or money measure at all
_ASKED_IF_NO_MONEY = (
    (r"\b(?:news|announce\w*)\b", "its latest news and announcements"),
    (r"\b(?:annual report|investor presentation|presentation|transcript)\b", "the text of its reports and presentations"),
    (r"\bconcalls?\b|\bcon-calls?\b|\bearnings calls?\b|\bthe call\b|\bguidance\b|\boutlook\b|\bcommentary\b",
     "what its management said in calls or guidance"),
    (r"\b(?:management|board)\b.{0,20}?\b(?:kaisa|kaisi|kaise|good|bad|quality|trustworthy|honest|capable)\b|"
     r"\bhow (?:is|good is) (?:the|its) (?:management|board)\b", "who runs it (its management and board)"),
    (r"\b(?:subsidiar\w*|joint ventures?|associates?)\b", "its subsidiaries and associates"),
    (r"\b(?:who|which) (?:are|is)\b.{0,40}?\b(?:customers|clients|customer|client)\b|\b(?:main|biggest|top|key) (?:customers|clients)\b", "its customers"),
    (r"\b(?:won|win|wins|bagged|secured) .{0,20}?\borders?\b|\border wins?\b|\bnew orders?\b|\bcontracts? (?:won|bagged)\b", "its order wins"),
    (r"\b(?:plants?|factor(?:y|ies)|employees)\b", "its plants and employees"),
    (r"\b(?:bonus|split|buyback|rights issue|merger|demerger)\b", "its corporate actions"),
)


def asked_no_line(question: str) -> Optional[str]:
    """What was asked, in FinLit's own words, when it is something the explainer has no line for; None when the question asks for a figure,
    a money measure or how the company is doing (or makes a claim), or asks for nothing of the kind. Pure: tested."""
    q = " ".join((own_part(question) or "").lower().replace("’", "'").split())
    if not q or len(q) > 300:
        return None
    for rx, said in _ASKED_ALWAYS:
        if re.search(rx, q):
            return said
    if claim_of(q) is not None or _MONEY.search(q):
        return None
    for rx, said in _ASKED_IF_NO_MONEY:
        if re.search(rx, q):
            return said
    return None


def no_line_said(question: str, name: str) -> Optional[str]:
    """The honest first line for a question the explainer has no line for (the same reading as owns(), so it never contradicts the figures
    under it): what was asked, in FinLit's own words, then that what follows is what FinLit's figures show. It says what this answer covers,
    never that FinLit holds nothing (a filing may hold it). None for any other question. Pure: tested."""
    said = asked_no_line(question)
    return f"This answer doesn't include {said} for {name}; what FinLit's figures show follows." if said else None


def face(question: str, sym: str, text: str, intro: str) -> str:
    """The ladder's reply to a one-company question the explainer has no line for, never opened by the lead-in or the bare price card (the
    coordinator, 26 Dec 2026): that opening gives way to no_line_said's line. Any other reply is returned as it is. Pure: tested."""
    m = re.search(r"\*\*([^*\n]{2,80})\*\* \(" + re.escape(sym) + r"\)", text or "")
    said = no_line_said(question, m.group(1) if m else sym)
    if not said or not text:
        return text
    led_in = bool(intro) and text.startswith(intro)
    body = text[len(intro):].lstrip("\n") if led_in else text
    if not led_in and not text.startswith("**"):
        return text
    # the line says what THIS reply covers, so it goes in only when the reply holds nothing but the company card, FinLit Learn or the
    # Glossary; when the ladder found evidence of its own, the lead-in is only taken away
    facts = [x for x in body.split("\n") if x.startswith("- ")]
    bare = all(x.startswith(("- Price:", "- 52-week range:", "- Market cap", "- P/E", "- P/B", "- Dividend yield", "- **")) or
               "FinLit Learn" in x or "FinLit Glossary" in x for x in facts)
    return (said + "\n\n" + body) if bare else body


# The coordinator (26 Dec 2026, 77 questions on b7cc2904): a question is owned only on a POSITIVE sign that it asks about the business or its
# money; a question with no such sign is the ladder's (held filings, events, insider trades: OWN-AI's rung), whatever it is. The signs: a
# money word or measure (_MONEY), a measure of the Industry KPI registry by name or by meaning (meaningmatch, #2718), a claim about the
# business, how the company is doing, or what the business is (what it does, an overview, an explain verb). Literal alternations with word edges and bounded gaps only (CodeQL).
_BUSINESS = re.compile(
    r"\bwhat (?:does|do) .{0,40}?\b(?:do|make|sell|offer|manufacture)\b|\bwhat is .{0,40}?\bbusiness\b|\bhow does .{0,40}?\b(?:make|earn) money\b|"
    r"\bbusiness\w*\b|\bsegments?\b|\bproducts?\b|\boverview\b|\bsummar\w*\b|\bexplain\w*\b|\bwalk me through\b|\btell me about\b|"
    r"\bbreak\w* (?:it |this )?down\b|\bsamjha\w*\b|\bbata\w*\b|\bkya kart[ai] h(?:ai|e|ain)\b|\bkaam kya\b|\bfundamentals?\b|"
    r"\bhealth\w*\b|\bdoing\b|\bkais[aie] (?:hai|raha|rahi|rha|chal\w*)\b|\bstrong\b|\bweak\b|\bstab(?:le|ility)\b|\bpressure\b|\bmoney\b|"
    # what a reader checks first, or the whole company in a few lines
    r"\b(?:look at|watch|track|check|monitor)\b|\bkey things\b|\banalysts?\b|\bin (?:one|two|three|four|five|a few|\d+) (?:lines?|points?|words?|sentences?)\b|"
    r"\bshort please\b|\bbriefly\b|\bin short\b|\bgood (?:company|business|shape)\b|\bin (?:good|bad|poor) shape\b|"
    # the everyday words of the registry's operating measures (volumes, capacity, deposits, loan book, claims, people, occupancy, orders)
    r"\bsell(?:s|ing)?\b|\bsold\b|\bship(?:s|ped|ping|ments?)?\b|\bproduc\w*\b|\bcapacity\b|\butili[sz]\w*\b|\bvolumes?\b|\bdeposits?\b|"
    r"\bloans?\b|\bloan book\b|\blending\b|\bclaims?\b|\bpremiums?\b|\bhir(?:e|es|ed|ing)\b|\bheadcount\b|\battrition\b|\bleaving\b|"
    r"\bfull\b|\boccupancy\b|\bload factor\b|\bsubscribers?\b|\busers\b|\bcustomers? (?:pay\w*|spend\w*)\b|\bpaying more\b|\bin hand\b|"
    r"\border book\b|\bstores?\b|\bbranches\b|\bbookings?\b|\bprices? (?:hike|rise|increase)\w*\b|\braising prices\b", re.I)


_MEASURE_NAMES: List[Any] = []


def _measure_named(q: str) -> bool:
    """Whether the question names a measure of the Industry KPI registry (its name without the bracket, or the bracket's abbreviation), as
    whole words. Read once. Pure apart from the registry."""
    if not _MEASURE_NAMES:
        from ..kpireg import registry as R
        names = set()
        for ind in R.INDUSTRIES:
            for k in ind.kpis:
                bare = " ".join(re.sub(r"\([^()]*\)", " ", k.name).lower().split())
                ab = re.search(r"\(([^()]*)\)", k.name)
                names.update(x for x in (bare, ab.group(1).lower().strip() if ab else "") if len(x) >= 3)
        _MEASURE_NAMES.append(re.compile(r"\b(?:" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")\b"))
    return bool(_MEASURE_NAMES[0].search(q.lower()))


def own_sign(question: str) -> bool:
    """The positive sign that a one-company question asks about the business or its money (see _BUSINESS above). Pure: tested."""
    q = " ".join((question or "").replace("’", "'").split())
    if not q:
        return False
    if _MONEY.search(q) or _BUSINESS.search(q) or claim_of(q) is not None or _measure_named(q):
        return True
    from . import meaningmatch as MM                    # a registry measure or results line meant in other words (#2718)
    return any(MM.match(q, ind)["id"] for ind in MM.written())


_OWN_PERIODS = re.compile(r"\b(?:this|last|previous|prior|same|latest) (?:quarter|year)\b|\b(?:quarter|year) (?:and|vs|versus|on|to) (?:the )?"
                          r"(?:last|previous|prior)\b|\bq[1-4]\b.{0,20}?\bq[1-4]\b|\bfy ?\d{2,4}\b.{0,20}?\bfy ?\d{2,4}\b|\byear on year\b|"
                          r"\bquarter on quarter\b|\byoy\b|\bqoq\b|\bpichhl[aei] (?:quarter|saal)\b|\bbefore and after\b|"
                          r"\b(?:19|20)\d{2}\b.{0,20}?\b(?:19|20)\d{2}\b|\bsince (?:19|20)\d{2}\b|\bover (?:the )?(?:years|quarters)\b", re.I)
_OTHERS = re.compile(r"\bpeers?\b|\brivals?\b|\bcompetitors?\b|\bcompetition\b|\bindustry\b|\bsector\b|\bothers\b|\bother (?:companies|banks|firms)\b|"
                     r"\bindex\b|\bnifty\b|\bsensex\b|\bmarket\b", re.I)


def own_periods(question: str) -> bool:
    """A comparison of one company's own periods ("Compare X's profit this quarter and last"): the explainer's, unlike a comparison with
    peers, an index or another company (the comparison path). The company count is the caller's. Pure: tested."""
    q = " ".join((question or "").split())
    return bool(_OWN_PERIODS.search(q)) and not _OTHERS.search(q)


def _held_kind() -> Any:
    """OWN-AI's owners.held_kind (one table both sides import, the coordinator, 26 Dec 2026), or None before #2722 lands."""
    try:
        from .owners import held_kind
    except ImportError:
        return None
    return held_kind


def owns(question: str) -> bool:
    """The hand-off (the coordinator's ruling, 26 Dec 2026): with the switch on, the explainer owns every question that names one company once
    the guard, the advice rule and a card that matched the whole question have had their turn; the ladder's gathering never opens the reply.
    Not owned: the price or a share move (the price card is right for it), the member's own holding, a comparison (the comparison path), a
    definition (the ladder's meaning-first, OWN-AI's), a general topic naming a company only as an example, and advice (answered before).
    Nor a question whose thing ASKED FOR is one the explainer has no line for (asked_no_line: who, what news, what someone said, when an
    event is, who holds, counts of employees or plants, index membership, a rating, a case or an identifier); a question asking for a
    figure, a money measure or how the company is doing stays owned whatever else it mentions. A one-figure lookup IS owned now. And only on
    a positive sign (own_sign): a question with none is the ladder's. The company count is checked by the caller. Pure: tested."""
    from . import answershape
    from .advice import advice_intent
    from .blueprints import is_comparison
    from .cards import define_term
    if not answershape.enabled():
        return False
    q = " ".join((question or "").split())
    if not q or len(q) > 300:
        return False
    term = concept_term(q)                              # "What is EBITDA?" is a definition; "What is the outlook for X's margins?" is not
    if term is not None and re.search(r"\w(?:'s|’s|s')(?:\s|$)", term):
        term = None
    if _MINE.search(q) or _EXAMPLE.search(q) or (is_comparison(q) and not own_periods(q)) or advice_intent(q) or define_term(q) or term:
        return False
    if asked_no_line(q):                                # people, news, what was said, dates, holders...: the ladder's own evidence answers
        return False
    held = _held_kind()
    if held is not None and held(q):                    # OWN-AI's held rung answers it from held filings, events and trades (#2722)
        return False
    if _PRICE.search(q) and claim_of(q) is None:
        return False
    return own_sign(q)                                  # no positive sign: the ladder answers (the coordinator, 26 Dec 2026)


# the coordinator's (b), 26 Dec 2026: a measure asked ("bad loans going up or down") is read from the Industry KPI registry's served row for
# the company; "before reading its annual report" gets the sector's reading points from FinLit Learn, tied to the company's held figures
_BAD_LOANS = re.compile(r"\bbad loans?\b|\bnpas?\b|\bnon[- ]performing\b|\basset quality\b|\bstressed (?:loans?|assets?)\b", re.I)
_REPORT = re.compile(r"\bannual report\b|\bbefore (?:reading|i read|looking at)\b", re.I)
_READING = re.compile(r"\bannual report\b|\bbefore (?:reading|i read|looking at)\b|\bwhat should i (?:understand|know|look (?:at|for)|check|read)\b|"
                      r"\bhow (?:do i|to|should i) read\b", re.I)
_SHORT = re.compile(r"\b(?:\d+|one|two|three|four|five|a few|few)\s+(?:lines?|points?|words?|sentences?|bullets?)\b|\bin short\b|\bbriefly\b|"
                    r"\bin brief\b|\bin a (?:line|sentence|nutshell)\b|\btl;?dr\b|(?<![-\w])short\b(?![- ]term)|\bquick(?:ly)?\b(?!\s+ratio)|"
                    r"\bchhot[aie]\b|\bsankshep\b", re.I)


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


_OUTLOOK = re.compile(r"\boutlook\b|\bguidance\b|\bguided\b|\bnext (?:quarter|year)\b|\bgoing forward\b|\bahead\b|\bwill .{0,30}?\b(?:rise|fall|improve|grow|recover)\b|"
                      r"\baage\b|\bage chal\w*\b", re.I)


def no_outlook() -> str:
    """The line after the held figure when the question asks what comes next (the coordinator, 26 Dec 2026: "What is the outlook for X's
    margins?" opens with the held margin and its direction, then says guidance is not among the figures read). Like no_reason: it says what
    was read, never that FinLit holds nothing. Pure: tested."""
    return "These are filed figures and give no outlook; any guidance from management is in the results press release and the call."


def measure_parts(question: str) -> List[str]:
    """The measures or parts of the business a question names, in PARTS order. Pure: tested."""
    return [k for k, rx in PARTS if rx.search(question or "")]


# ------------------------------------------------------------------ what was asked, and whether the lead answers it (sealed set 4, 26 Dec 2026)
_STOP = set("""a an the of in on for to at by with and or but is are was were be been being do does did has have had it its this that these
those there here what which who whom how why when where whether if then than so as from into about over under very more most less least much
many any some all each every no not only also just still yet ever even really please pls kindly tell me show give explain i my we our you your
can could would should will shall may might must let us get got go goes doing done ke ka ki ko hai hain ya nahi kya kaise kaisa kaisi mein se
par aur bhi raha rahe rahi chal tha thi hua hui ltd limited company everyone anyone someone everybody anybody somebody""".split())
# words any company answer covers (its quarter, its business): never a part "not answered"
_GENERIC = set("""result results quarter quarterly number numbers performance perform performing performed doing business update updates
overview summary summarise summarize story latest recent recently news happening going last now day days year years grow grown growth figure
figures info information detail details quick short line lines point points brief look like think few beginner beginners simple simply
plain easy words word sentence sentences bullet bullets new investor investors understand change changed changes changing since
compare compared one two three four five six seven eight nine ten""".split())
_VIEW = re.compile(r"\b(?:good|bad|great|strong|weak|healthy|achh?[ae]|acch?[ae]|theek|badhiya|worth\w*|safe|risky|real|true|right|"
                   r"worried|worry|concern\w*|shape|fine|okay|ok)\b", re.I)
_IRREG = {"losing": "loss", "lose": "loss", "losses": "loss", "lost": "loss", "sold": "sell", "selling": "sell", "sales": "sell", "sale": "sell",
          "grew": "grow", "grown": "grow", "growth": "grow", "fell": "fall", "rose": "rise", "employees": "employ", "employee": "employ",
          "borrowing": "borrow", "borrowings": "borrow", "loans": "loan", "deposits": "deposit"}


def _stem(w: str) -> str:
    w = w.lower().strip("'’").removesuffix("'s").removesuffix("’s")
    if w in _IRREG:
        return _IRREG[w]
    for suf, keep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not (suf == "s" and w.endswith("ss")):
            return w[: -len(suf)] + keep
    return w


def tokens(text: str) -> List[str]:
    """The content words of a text, stemmed (stop words and words of two letters left out). Pure: tested."""
    return [_stem(w) for w in re.findall(r"[A-Za-z][A-Za-z&'’\-]*", text or "") if w.lower() not in _STOP and len(w) > 2]


def _same(a: str, b: str) -> bool:
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def asked_words(question: str, name: str, sym: str) -> List[str]:
    """What the question asks for: its content words without the company's own words, stop words, politeness and the words any company
    answer covers, in the question's order (the original words, for the reply's first line). Pure: tested."""
    co = set(tokens(f"{name} {sym}"))
    out: List[str] = []
    for w in re.findall(r"[A-Za-z][A-Za-z&'’\-]*", _SHORT.sub(" ", own_part(question) or "")):
        st = _stem(w)
        if w.lower() in _STOP or len(w) <= 2 or st in _GENERIC or w.lower() in _GENERIC or any(_same(st, c) for c in co) or _VIEW.fullmatch(w):
            continue
        out.append(w.lower())
    return list(dict.fromkeys(out))


def honesty_line(question: str, name: str, sym: str, first_line: str, lead_kind: Optional[str], labels: Sequence[str] = ()) -> Optional[str]:
    """The coordinator's A (26 Dec 2026): the last step before an answer leaves. When the lead does not cover what the question asks, the first
    line says so plainly; a question asking for a view gets "FinLit gives no view". None: the lead answers it (or was built for it). Pure: tested."""
    if lead_kind in ("claim", "span", "check") or re.match(r"^(?:FinLit(?:'s)? (?:KPI registry |company report |Learn |Glossary )?(?:holds|doesn't|does not|gives))",
                                                          first_line or ""):
        return None
    asked = asked_words(question, name, sym)
    lead = set(tokens(first_line)) | set(tokens(" ".join(labels or [])))
    covered = [w for w in asked if any(_same(_stem(w), t) for t in lead)]
    if asked and not covered:
        said = no_line_said(question, name)              # what was asked, in FinLit's words: people, news, documents, dates...
        if said:
            return said
        # the coordinator (26 Dec 2026): never quote the member's leftover words back; say plainly that the figure meant is not certain
        return f"FinLit isn't sure which figure you mean for {name}; here is what it holds:"
    if _VIEW.search(own_part(question) or "") and lead_kind not in ("measure",):
        return f"FinLit gives no view on whether {name} is doing well or badly; here is what its figures show:"
    return None


# B: what is asked, matched to the registry's measures by meaning (each measure's name, its definition and its Glossary entry), for every
# industry, from what FinLit holds; the word match (kpicards.WORDS) is tried first
def _measure_text(k: Dict[str, Any]) -> str:
    from .cards import term_of
    name = str(k.get("name") or "")
    t = term_of(re.sub(r" ?\([^()]*\)", "", name)) or term_of(name)
    return f"{name} {k.get('definition') or ''} {(t or {}).get('meaning') or ''}"


def applies(k: Dict[str, Any], block: Dict[str, Any]) -> bool:
    """A registry measure applies to the company's kind (its appliesTo list holds the company's basic industry, or is empty): VNB is a life
    insurer's, the combined ratio a general insurer's. Unknown kind: it applies. Pure: tested."""
    ap = k.get("appliesTo") or []
    bi = (block or {}).get("basicIndustry") or ((block or {}).get("company") or {}).get("basicIndustry")
    return not ap or not bi or bi in ap


def match_measures(question: str, block: Dict[str, Any], name: str = "", sym: str = "") -> List[str]:
    """The ids of match_graded. Pure: tested."""
    return match_graded(question, block, name, sym)[0]


def match_graded(question: str, block: Dict[str, Any], name: str = "", sym: str = "") -> Tuple[List[str], Optional[str]]:
    """The registry measures of the company's industry a question asks for, by meaning: the question's content words against each measure's
    name (counted twice) and its definition and Glossary meaning, each word weighted by how rare it is among the industry's measures. At most
    two, a measure with filed values first among near ties; empty when no measure shares a telling word. With the grade (the coordinator,
    27 Dec 2026): "exact" when the measure's own name, bracketed form or initials is said, "meant" when an industry's meaning file matched it
    by meaning only (the answer then says it is the closest figure held), None otherwise (no meaning file: the label match as before). Pure:
    tested."""
    import math
    from . import kpicards as KC
    from . import meaningmatch as MM
    defs = [k for k in (block or {}).get("kpis") or [] if k.get("id") and applies(k, block)]
    if not defs:
        return [], None
    if MM.entries(str((block or {}).get("industry") or "")):
        # plan B (the coordinator, 26 Dec 2026): an industry with a meaning file is matched by meaning, not by label: the one measure the
        # question means, clearly ahead, or none (the caller's other lead; never a guess). A results line meant is not a registry measure.
        # the measure's own name, bracketed form or initials, said whole, wins first; then the meaning model
        q = " " + " ".join(re.findall(r"[a-z0-9]+", own_part(question).lower())) + " "
        named = []
        for k in defs:
            nm = str(k.get("name") or "").lower()
            bare = " ".join(re.findall(r"[a-z0-9]+", re.sub(r"\([^()]*\)", " ", nm)))
            abbr = " ".join(re.findall(r"[a-z0-9]+", (re.search(r"\(([^()]*)\)", nm) or [None, ""])[1]))
            words = bare.split()
            forms = [f for f in (bare, abbr, "".join(w[0] for w in words) if len(words) >= 2 else "") if f]
            hit = max((len(f) for f in forms if f" {f} " in q or f" {f}s " in q), default=0)
            if hit:
                named.append((hit, k["id"]))
        if named:
            mid = max(named)[1]
            return ([], None) if MM.qualified(question, mid, MM.entries(str(block.get("industry")))) else ([mid], "exact")
        got = MM.match(own_part(question), str(block.get("industry")), drop=tokens(f"{name} {sym}"))
        return ([got["id"]], got.get("grade")) if got["id"] in {k["id"] for k in defs} else ([], None)
    row = (block or {}).get("company") or {}
    co = set(tokens(f"{name} {sym}"))
    q = {t for t in tokens(own_part(question)) if t not in _GENERIC and not any(_same(t, c) for c in co)}
    names = {k["id"]: set(tokens(k.get("name") or "")) for k in defs}
    docs = {k["id"]: set(tokens(_measure_text(k))) for k in defs}
    df: Dict[str, int] = {}
    for d in docs.values():
        for t in d:
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    score: Dict[str, float] = {}
    cover: Dict[str, int] = {}
    for kid, d in docs.items():
        total = 0.0
        cover[kid] = 0
        for t in q:
            hits = [x for x in d if _same(t, x)]
            if not hits:
                continue
            cover[kid] += 1
            idf = 1 + math.log((n + 1) / (min(df[x] for x in hits) + 0.5))
            total += idf * (2 if any(_same(t, x) for x in names[kid]) else 1)
        score[kid] = total
    best = max(score.values()) if score else 0
    if best < 2.0:                                     # a word in a measure's name, or two telling words of its definition
        return [], None
    near = [k for k, v in score.items() if v >= 0.5 * best and v > 0]
    # the measure that covers more of what was asked first; among those covering as much ("both match"), a filed value before a blank one
    return sorted(near, key=lambda k: (-cover[k], not KC._filed(row, k), -score[k]))[:2], None


# C: "what to check / look at / watch first"
_CHECK = re.compile(r"\b(?:check|look at|look for|watch|track|monitor|focus on)\b.{0,30}\bfirst\b|"
                    r"\bwhat (?:would|should|do|does|must|can) (?:an? |the )?(?:analysts?|investors?|i|one|we|you)\s+(?:check|look at|look for|watch|track|monitor|read)\b|"
                    r"\b(?:key|main|important) (?:things?|measures?|metrics?|numbers?|figures?)\b.{0,30}\b(?:check|track|watch|look|follow)\b|"
                    r"\bwhat to (?:watch|track|check|look at|look for|follow)\b", re.I)


def check_items(name: str, sym: str, block: Dict[str, Any], docs: Sequence[str]) -> List[Dict[str, Any]]:
    """The industry's own measures in the registry's order, each with its newest filed value and filing (or "not filed yet"), then the
    company's Learn guide. Pure: tested."""
    from . import kpicards as KC
    row = (block or {}).get("company") or {}
    defs = [k for k in (block or {}).get("kpis") or [] if k.get("id") and applies(k, block)]

    def item(part, text):
        return {"part": part, "text": text, "source": "FinLit KPI registry", "date": None}
    if not row or not defs:
        out = [item("lead", f"FinLit's KPI registry holds no measures for {name}'s industry yet; FinLit's own figures for {name} follow.")]
    else:
        said, points = [], []
        for k in defs[:12]:                    # every measure in the registry's order; the lead names up to six with a filed value
            cells = KC._filed(row, k["id"])
            if cells:
                if len(said) < 6:
                    said.append(f"{k['name']} {cells[0]['valueText']} ({cells[0]['quarter']})")
                points.append(item("points", f"{k['name']}: {cells[0]['valueText']}, {cells[0]['quarter']} [{KC.cite(cells[0])}]"))
            else:
                points.append(item("points", f"{k['name']}: not filed yet for {name} [FinLit KPI registry]"))
        lead = (f"The measures FinLit's KPI registry reads first for {name}'s industry, with what is filed: " + "; ".join(said) + ". [FinLit KPI registry]"
                if said else f"FinLit's KPI registry lists the measures for {name}'s industry but holds none filed for {name} yet. [FinLit KPI registry]")
        out = [item("lead", lead)] + points
    if docs:
        out.append({"part": "points", "text": f"How to read them: FinLit Learn's guide, finlitventures.com{docs[0]} [FinLit Learn]", "source": "FinLit Learn", "date": None})
    return out


# D: a claim in the question, and a span asked
_WORDNUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20}
_MULT = re.compile(r"\b(doubled|tripled|trebled|quadrupled|halved|double|triple|treble|quadruple|halve)\b(?![-\w])(?! digit)|"
                   r"\b(two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)[- ]?(?:fold|x|times)\b", re.I)
_PCT_CLAIM = re.compile(r"\b(?:up|down|rose|fell|jumped|grew|dropped|declined|surged|increased|decreased|climbed|by)\s+(\d+(?:\.\d+)?)\s*(?:%|per ?cent\b)", re.I)
# "did not fall", "hasn't doubled": a claim with a "not", answered without a Yes or No (the coordinator, 26 Dec 2026)
_NEG = re.compile(r"\b(?:did not|didn't|didnt|has not|hasn't|hasnt|have not|haven't|was not|wasn't|never|not)\s+(fall|fallen|fell|drop|dropped|"
                  r"decline|declined|rise|risen|rose|grow|grown|increase|increased|decrease|decreased|double|doubled|halve|halved|triple|tripled)\b", re.I)
# Hinglish: "double ho gaya", "aadha ho gaya", "gir gaya", "badh gaya", "kam ho gaya"
_HMULT = re.compile(r"\b(double|doguna|duguna|tiguna|aadha|adha)\s+(?:ho\s+)?(?:gaya|gayi|gaye|gya|gyi|hua|hui|hue|kiya|kia|kar diya)\b", re.I)
_HDIR = re.compile(r"\b(gir|ghat|badh|barh)\s+(?:gaya|gayi|gaye|gya|gyi)\b|\b(gira|giri|ghata|ghati|badha|badhi|barha|barhi)\b|"
                   r"\b(kam|zyada|jyada)\s+ho\s+(?:gaya|gayi|gaye|gya|gyi)\b", re.I)
_TURN = re.compile(r"\b(?:turned?|swung|went|slipped|moved)\s+(?:in)?to\s+(?:a\s+)?(loss|profit)\b", re.I)
_RECORD = re.compile(r"\brecord\b|\bbest ever\b|\bhighest ever\b|\ball[- ]time high\b|\blowest ever\b|\bworst ever\b", re.I)
_DIRCLAIM = re.compile(r"\b(fell|dropped|declined|slumped|crashed|plunged|tanked|shrank|rose|jumped|surged|soared|grew|climbed|falling|rising|"
                       r"declining|growing|shrinking|dropping|increased|decreased|improved|improving|worsened|deteriorated)\b(?! short\b)", re.I)
_DOWNW = ("fell", "dropped", "declined", "slumped", "crashed", "plunged", "tanked", "shrank", "falling", "declining", "shrinking", "dropping",
          "decreased", "worsened", "deteriorated")
_SPAN = re.compile(r"\b(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty)[- ]years?\b|\b(\d{1,2}|two|three|four|five|six|seven|"
                   r"eight|nine|ten|fifteen|twenty)\s+years?\b|\bdecade\b", re.I)


def claim_of(question: str) -> Optional[Dict[str, Any]]:
    """A claim the question makes about a figure: a multiple (doubled, halved, three times), a per cent, a turn to a loss or profit, a record,
    or a stated direction ("sales fell"). None: no claim. Pure: tested."""
    q = own_part(question) or ""
    m = _NEG.search(q)
    if m:
        w = m.group(1).lower()
        base = {"fallen": "fall", "fell": "fall", "drop": "fall", "dropped": "fall", "decline": "fall", "declined": "fall", "decrease": "fall",
                "decreased": "fall", "risen": "rise", "rose": "rise", "grow": "rise", "grown": "rise", "increase": "rise", "increased": "rise",
                "doubled": "double", "halved": "halve", "tripled": "triple"}.get(w, w)
        if base in ("double", "halve", "triple"):
            return {"kind": "multiple", "neg": True, "verb": base, "factor": {"double": 2.0, "halve": 0.5, "triple": 3.0}[base], "word": base}
        return {"kind": "direction", "neg": True, "verb": base, "down": base == "fall", "all": m.group(0).lower().startswith("never")}
    m = _HMULT.search(q)
    if m:
        f = {"double": 2.0, "doguna": 2.0, "duguna": 2.0, "tiguna": 3.0, "aadha": 0.5, "adha": 0.5}[m.group(1).lower()]
        return {"kind": "multiple", "factor": f, "word": {2.0: "double", 3.0: "triple", 0.5: "halve"}[f]}
    m = _HDIR.search(q)
    if m and not _WHY.search(re.split(r"[.?!]", q[:m.start()])[-1]):    # "profit kyun gira" stays a why question
        w = (m.group(1) or m.group(2) or m.group(3) or "").lower()
        return {"kind": "direction", "down": w.startswith(("gir", "ghat", "kam"))}
    m = _MULT.search(q)
    if m and (m.group(1) or "").lower() in ("double", "triple", "treble", "quadruple", "halve") and _WHY.search(re.split(r"[.?!]", q[:m.start()])[-1]):
        m = None                                         # "why did profit double" stays a why question
    if m:
        w = (m.group(1) or "").lower().removesuffix("d")
        f = {"double": 2.0, "triple": 3.0, "treble": 3.0, "quadruple": 4.0, "halve": 0.5}.get(w) or float(_WORDNUM.get((m.group(2) or "").lower(), m.group(2) or 2))
        base = w if w in ("double", "triple", "treble", "quadruple", "halve") else None
        return {"kind": "multiple", "factor": f, "word": base or f"grow {m.group(2)} times"}
    m = _TURN.search(q)
    if m:
        return {"kind": "turn", "to": m.group(1).lower()}
    if _RECORD.search(q):
        return {"kind": "record", "low": bool(re.search(r"lowest|worst", q, re.I))}
    m = _PCT_CLAIM.search(q)
    if m:
        down = bool(re.search(r"\b(?:down|fell|dropped|declined|decreased)\b", m.group(0), re.I))
        return {"kind": "pct", "pct": float(m.group(1)) * (-1 if down else 1)}
    m = _DIRCLAIM.search(q)
    # CodeQL care: the direction word is found first, then a helper verb is looked for in the text before it, back to the last . or ?
    # (a pattern restarting at every "did" would be quadratic)
    before = re.split(r"[.?]", q[:m.start()])[-1] if m else ""
    # a question form ("did sales fall", "has profit risen") is asked, not claimed; "profit has been falling" is claimed
    if m and not re.search(r"\b(?:did|does|will)\b", before, re.I) and not re.match(r"(?:has|have|is|are)\b", before.lstrip(), re.I):
        w = m.group(1).lower()
        return {"kind": "direction", "down": w in _DOWNW, "prog": w.endswith("ing") or bool(re.search(r"\bbeen\s*$", before, re.I)),
                "judged": w in ("improved", "improving", "worsened", "deteriorated"), "said": w}
    if _DEBTFREE.search(q):
        return {"kind": "debtfree"}
    if _LOSING.search(q):
        return {"kind": "losing"}
    m = _LEVEL.search(q)
    if m:
        w = m.group(1).lower()
        return {"kind": "level", "cmp": ">=" if w in ("crossed", "exceeded", "topped", "above", "over", "more than", "at least") else
                ("<=" if w in ("below", "under", "less than") else "="), "said": w}
    return None


def span_of(question: str) -> Optional[int]:
    """The span of years a question asks over ("over five years", "a decade", "the last 3 years"), else None. Pure: tested."""
    q = own_part(question) or ""
    if re.search(r"\bdecade\b", q, re.I):
        return 10
    m = _SPAN.search(q)
    if not m:
        return None
    w = (m.group(1) or m.group(2) or "").lower()
    return int(w) if w.isdigit() else _WORDNUM.get(w)


# ------------------------------------------------------------------ claims: a verdict only when it is certain (the coordinator, 26 Dec 2026)
# Yes / Nearly / No / Partly only when all four are certain: the SUBJECT phrase is on an exact list for a figure FinLit holds; the two
# values are for the PERIOD claimed; the claim's per cent and the measure's change are the same kind (UNIT); and the question makes ONE
# claim. Otherwise no verdict word at all: "FinLit hasn't checked that claim: <why>. What it holds: <the nearest figure, named, with its period>."
FIGS: Dict[str, Tuple[str, ...]] = {
    "net_profit": ("net profit", "pat", "profit", "profits", "earnings", "profit after tax", "net income", "bottom line", "loss", "losses", "net loss",
                   "munafa", "munaafa", "kamai", "kamaai", "nafa"),
    "revenue": ("revenue", "revenues", "turnover", "total sales", "net sales", "sales", "top line", "topline", "bikri", "bikree", "aamdani"),
    "operating_profit": ("operating profit",),
    "eps": ("eps", "earnings per share"),
    "borrowings": ("borrowings", "debt", "total debt", "total borrowings", "karz", "karza", "qarz", "qarza", "karj"),
    "operating_margin": ("operating margin",),
}
FIG_NAME = {"net_profit": "net profit", "revenue": "revenue", "operating_profit": "operating profit", "eps": "EPS", "borrowings": "borrowings",
            "operating_margin": "operating margin"}
PRICE_SUBJ = ("share price", "stock price", "share prices", "stock prices", "shares", "share", "stock", "price")
_POINTS = re.compile(r"\b(?:percentage points?|points?|pts|bps|basis points)\b", re.I)
_LEAD_DROP = set("is it's true that did does do has have the its their so and but why how what when really in at of for a an was were said "
                 "heard read i ka ki ke kya ne".split())
_TAIL_DROP = set("hit reached a an the has have had is are was were been saw posted reported just really also be more than almost nearly close to "
                 "about around roughly approximately over well least at under less mein always consistently continuously steadily grew rose jumped "
                 "surged increased climbed fell dropped declined by up down in for during".split())
# a level ("profit was ₹900 crore", "revenue crossed ₹5,000 crore", "margin above 30%"), debt free, losing money (the coordinator, 26 Dec 2026)
_LEVEL = re.compile(r"\b(was|is|were|are|stood at|came in at|reached|hit|crossed|exceeded|topped|above|below|over|under|more than|less than|"
                    r"at least)\s+(?=(?:about |around |nearly |almost |roughly )?(?:₹ ?|rs\.? ?|inr )?\d)", re.I)
_DEBTFREE = re.compile(r"\bdebt[- ]free\b|\bzero[- ]debt\b", re.I)
_LOSING = re.compile(r"\blosing money\b|\bloss[- ]making\b|\bmaking (?:a )?loss(?:es)?\b|\bin (?:the )?red\b|\bin loss\b|\bghaate mein\b", re.I)
_ANCHORS = (_NEG, _HMULT, _HDIR, _MULT, _TURN, _RECORD, _PCT_CLAIM, _DIRCLAIM, _LEVEL, _DEBTFREE, _LOSING)


def _anchors(q: str) -> List[Any]:
    """The claim words of a question, overlapping ones counted once, in order; a direction word followed at once by its own size ("grew
    2x", "rose by 10%") is one claim. Pure."""
    found = sorted((m for rx in _ANCHORS for m in rx.finditer(q)), key=lambda m: (m.start(), -m.end()))
    out: List[Any] = []
    for m in found:
        if not out or m.start() >= out[-1].end():
            if (out and out[-1].re is _DIRCLAIM and m.re in (_MULT, _PCT_CLAIM)
                    and q[out[-1].end():m.start()].strip().lower() in ("", "by")):
                out[-1] = m
                continue
            if out and m.re is _LEVEL and out[-1].re is not _LEVEL and q[out[-1].end():m.start()].strip().lower() in ("", "by", "to"):
                continue                                 # "rose by more than 10%": the size of the claim before, read with its tail
            out.append(m)
    return out


_POSS = ("its", "their", "the", "his", "her", "apna", "apni", "apne")


def _claim_parts(q: str, m: Any, name: str, sym: str) -> Tuple[List[str], str, Optional[Tuple[str, Any]]]:
    """(the subject words, the words after the claim to read as its tail, a period named before the claim word). The subject is the words
    before the claim word after the company's own words, periods and filler taken out ("In FY25 Vega's profit", "Vega ka karz FY24 mein");
    with none there, the words right after the claim word ("Vega doubled its profit", "Did Vega double its debt in FY26?"). Pure."""
    before = re.split(r"[.?!,;]", q[:m.start()])[-1]
    toks = _TOK.findall(before)
    lw = [t.lower().replace("’", "'") for t in toks]
    co = set(tokens(f"{name} {sym}"))
    keep: List[str] = []
    period = None
    i = 0
    while i < len(lw):
        per, k = _period_at(lw, i)
        if per and k > i and per[0] not in ("unheld",):
            period = period or per
            i = k
            continue
        w = lw[i].removesuffix("'s").removesuffix("'")
        i += 1
        if not re.fullmatch(r"[a-z][a-z&'\-]*", w):
            continue
        if co and any(_same(_stem(w), c) for c in co):
            keep = []                                   # the subject is what follows the company's name
            continue
        keep.append(w)
    while keep and keep[0] in _LEAD_DROP and keep[0] != "it":
        keep.pop(0)
    while keep and keep[-1] in _TAIL_DROP:
        keep.pop()
    rest = re.split(r"[?!;]|\.(?!\d)", q[m.end():], maxsplit=1)[0]
    if keep or _RECORD.match(m.group(0)) or m.re is _TURN:
        return keep, rest, period
    found = list(_TOK.finditer(rest))
    al = [f.group(0).lower().replace("’", "'") for f in found]
    words: List[str] = []
    cut = 0
    stop = _T_FILL | _T_CONFIRM | _T_WHY | _T_COMPARE | _T_EVERY | {"to", "by", "from", "since", "with", "than"}
    for j, w in enumerate(al):
        if not words and w in _POSS:
            cut = found[j].end()
            continue
        if not re.fullmatch(r"[a-z][a-z&'\-]*", w) or w in stop or (_period_at(al, j)[0] is not None):
            break
        words.append(w)
        cut = found[j].end()
    return (words, rest[cut:], period) if words else ([], rest, period)


def _before_keep(q: str, m: Any, name: str, sym: str) -> List[str]:
    return _claim_parts(q, m, name, sym)[0]


def subject_phrase(question: str, name: str = "", sym: str = "") -> Optional[str]:
    """The whole subject phrase of the (first) claim: the words before its claim word, after the company's own words, without leading and
    trailing filler ("Is it true that Vega's operating profit doubled" -> "operating profit"), else the words right after it ("Vega doubled
    its profit" -> "profit"); for "record <x>" the words after it. None: no claim. Pure: tested."""
    q = own_part(question) or ""
    an = _anchors(q)
    if not an:
        return None
    m = an[0]
    keep = _before_keep(q, m, name, sym)
    if not keep and _RECORD.match(m.group(0)):
        after = re.split(r"[.?!,;]|\b(?:at|for|in|of|on|by)\b", q[m.end():], maxsplit=1)[0]
        keep = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z&'’\-]*", after) if w.lower() not in _LEAD_DROP]
    return " ".join(keep)


def claim_figure(phrase: str, block: Dict[str, Any]) -> Optional[Tuple[str, Any]]:
    """The figure a subject phrase names EXACTLY: ("fig", key) from FIGS, ("price", None), ("registry", id) by the measure's own name (whole,
    without its bracket, or its bracketed abbreviation). None: any qualifier off the list (operating profit's "before tax", "gross" margin,
    "car" sales, "net" debt) means no verdict. Pure: tested."""
    p = " ".join((phrase or "").lower().split())
    for key, names in FIGS.items():
        if p in names:
            return ("fig", key)
    if p in PRICE_SUBJ:
        return ("price", None)
    for k in (block or {}).get("kpis") or []:
        if not k.get("id") or not applies(k, block):
            continue
        nm = str(k.get("name") or "").lower()
        bare = re.sub(r" ?\([^()]*\)", "", nm).strip()
        abbr = (re.search(r"\(([^()]*)\)", nm) or [None, None])[1]
        words = re.findall(r"[a-z0-9]+", bare)
        initials = "".join(w[0] for w in words) if len(words) >= 2 else ""      # "net interest margin" is "nim"
        if p and p in {nm, bare, (abbr or "").strip(), bare + "s"} | ({initials, initials + "s"} if initials else set()):
            return ("registry", k["id"])
    return None


def claim_period(question: str) -> Tuple[str, Any]:
    """The period a claim names: ("years", n) for "in five years", ("fy", "FY26" or None) for "this year" / "FY26", ("qoq", None) for "on the
    previous quarter" / "sequentially", ("quarter", None) for a quarter, ("none", None) when none is named. Pure: tested."""
    q = own_part(question) or ""
    n = span_of(q)
    if n:
        return ("years", n)
    m = _FY.search(q)
    if m:
        y = m.group(1)
        return ("fy", (f"FY{int(y) % 100:02d}" if y else None))
    if _SEQ.search(q):
        return ("qoq", None)
    if _QTR.search(q):
        return ("quarter", None)
    return ("none", None)


_FY = re.compile(r"\bthis (?:fiscal |financial )?year\b|\bthis fy\b|\bfor the (?:full )?year\b|\bfull[- ]year\b|\bannual(?:ly)?\b|"
                 r"\byear on year\b|\bFY ?'?(\d{2,4})\b", re.I)
_QTR = re.compile(r"\bquarter\w*\b|\bq[1-4]\b", re.I)
_SEQ = re.compile(r"\bsequential\w*\b|\bqoq\b|\bon the (?:previous|last|prior) quarter\b|\bfrom (?:the )?(?:previous|last|prior) quarter\b|"
                  r"\bquarter on quarter\b", re.I)


def _q_series(fin: Dict[str, Any], key: str) -> List[Tuple[str, float, Optional[str]]]:
    """(label, value, period end) of a quarterly measure, oldest first; operating margin worked out from its own two lines. Pure."""
    q = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    per, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    out = []
    for i, p in enumerate(per):
        if key == "operating_margin":
            op, rv = (rows.get("operating_profit") or [None] * len(per))[i:i + 1], (rows.get("revenue") or [None] * len(per))[i:i + 1]
            v = (op[0] / rv[0] * 100) if op and rv and isinstance(op[0], (int, float)) and isinstance(rv[0], (int, float)) and rv[0] else None
        else:
            v = _num(((rows.get(key) or [None] * len(per)) + [None])[i])
        if v is not None:
            out.append((p, float(v), str(ends[i])[:10] if i < len(ends) and ends[i] else None))
    return out


def _y_series(fin: Dict[str, Any], key: str) -> List[Tuple[str, float]]:
    if key == "borrowings":
        return _yearly(fin, "bs", "borrowings")
    if key == "operating_margin":
        rv = dict(_yearly(fin, "pl", "revenue"))
        return [(p, v / rv[p] * 100) for p, v in _yearly(fin, "pl", "operating_profit") if rv.get(p)]
    return _yearly(fin, "pl", key)


def _year_ago(series: Sequence[Tuple[str, float, Optional[str]]]) -> Optional[int]:
    """The index of the same quarter a year before the newest, by its period end or its "Sep 2026" label. Pure."""
    if not series:
        return None
    lab, end = series[-1][0], series[-1][2]
    key = None
    if end:
        try:
            d = date.fromisoformat(end)
            key = (d.year - 1, d.month)
        except ValueError:
            key = None
    if key is None and _label_end(lab):
        y, mth = _label_end(lab)
        key = (y - 1, mth)
    for i, (p, _, e) in enumerate(series[:-1]):
        try:
            k = (date.fromisoformat(e).year, date.fromisoformat(e).month) if e else _label_end(p)
        except ValueError:
            k = _label_end(p)
        if k == key:
            return i
    return None


def _ym(lab: str, end: Optional[str]) -> Optional[Tuple[int, int]]:
    try:
        if end:
            d = date.fromisoformat(end)
            return (d.year, d.month)
    except ValueError:
        pass
    return _label_end(lab)


def _q_named(series: Sequence[Tuple[str, float, Optional[str]]], period: Tuple[str, Any], label: str) -> Dict[str, Any]:
    """{"old": i, "new": j} for a named quarter ("the March quarter", "Q1 FY27") against the same quarter a year earlier, or for "since" a
    quarter to the latest held; {"why": ...} when FinLit does not hold them. Pure."""
    kind, arg = period
    yms = [_ym(p, e) for p, _, e in series]
    if kind == "qspan":
        (a, b) = arg
        if a not in yms or b not in yms or yms.index(a) >= yms.index(b):
            return {"why": f"FinLit holds no {label} for both the {_MONTH_NAME.get(a[1], a[1])} {a[0]} and the {_MONTH_NAME.get(b[1], b[1])} {b[0]} quarters"}
        return {"old": yms.index(a), "new": yms.index(b)}
    if kind == "since":
        spec = arg
        if spec[0] != "qend":
            return {"why": "this answer couldn't place the date after \"since\""}
        y, mth = spec[1]
        if (y, mth) not in yms or yms.index((y, mth)) == len(series) - 1:
            return {"why": f"FinLit holds no {label} for the quarter ending {_MONTH_NAME.get(mth, mth)} {y} and a later one"}
        return {"old": yms.index((y, mth)), "new": len(series) - 1}
    if kind == "namedq":
        idx = max((i for i, ym in enumerate(yms) if ym and ym[1] == arg), default=None)
        if idx is None:
            return {"why": f"FinLit holds no {label} for a quarter ending in {_MONTH_NAME.get(arg, 'that month')}"}
        y, mth = yms[idx]
    else:
        y, mth = arg
        if (y, mth) not in yms:
            return {"why": f"FinLit holds no {label} for the quarter ending {_MONTH_NAME.get(mth, mth)} {y}"}
        idx = yms.index((y, mth))
    if (y - 1, mth) not in yms:
        return {"why": f"FinLit holds no {label} for the quarter ending {_MONTH_NAME.get(mth, mth)} {y - 1}, a year before the "
                       f"{_MONTH_NAME.get(mth, mth)} {y} quarter"}
    return {"old": yms.index((y - 1, mth)), "new": idx}


def _fmt(key: str, v: float, unit: Optional[str] = None) -> str:
    if key == "operating_margin" or unit in ("%", "pct"):
        return f"{v:.1f}%"
    if key == "eps":
        return _shown("eps", v)
    return _shown("net_profit", v) if key != "borrowings" else fmt_unit(v, "Cr")


def _pair(fig: Tuple[str, Any], period: Tuple[str, Any], fin: Dict[str, Any], block: Dict[str, Any], metrics: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """The two values of the figure for the period claimed, or {"why": ..., "both": ...} when they are not held for it. Pure."""
    from . import kpicards as KC
    kind, period_arg = period
    lab0 = (next((k.get("name") for k in (block or {}).get("kpis") or [] if k.get("id") == fig[1]), None) or fig[1]) if fig[0] == "registry" \
        else FIG_NAME[fig[1]]
    if kind == "calendar":
        return {"why": f"{period_arg} is a calendar year, and FinLit holds {lab0} by financial year ({period_arg} falls across FY{period_arg % 100:02d} "
                       f"and FY{(period_arg + 1) % 100:02d})"}
    if kind == "half":
        return {"why": f"FinLit holds {lab0} by quarter and by year, not for \"{period_arg}\""}
    if kind == "unheld":
        return {"why": f"FinLit holds {lab0} by quarter and by year, not by {period_arg.rstrip('s')}"}
    if kind == "today":
        return {"why": f"FinLit holds {lab0} by quarter and by year, not for a day"}
    if kind == "fyspan" and fig[0] == "registry":
        return {"why": f"FinLit's KPI registry holds {lab0} by quarter, not by year"}
    if kind == "fyspan" or (kind == "since" and period_arg and period_arg[0] == "fy" and fig[0] != "registry"):
        a, b = period_arg if kind == "fyspan" else (period_arg[1], None)
        ys = _y_series(fin, fig[1])
        labs = [p_ for p_, _ in ys]
        b = b or (labs[-1] if labs else None)
        if a not in labs or b not in labs or labs.index(a) >= labs.index(b):
            held = f"{labs[0]} to {labs[-1]}" if labs else "no years"
            return {"why": f"FinLit holds {lab0} for {held}, so not " + (f"from {a} to {b}" if kind == "fyspan" else f"since {a}")}
        basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
        return {"label": lab0, "old": (a, ys[labs.index(a)][1], None), "new": (b, ys[labs.index(b)][1], None),
                "cite": f"[FinLit company report, yearly results{' · ' + basis if basis else ''}]"}
    if kind == "since" and (not period_arg or period_arg[0] == "namedq"):
        return {"why": "this answer couldn't place the date after \"since\""}
    if fig[0] == "registry":
        row = (block or {}).get("company") or {}
        d = next((k for k in (block or {}).get("kpis") or [] if k.get("id") == fig[1]), {})
        label, unit = d.get("name") or fig[1], d.get("unit")
        cells = [c for c in KC._filed(row, fig[1]) if isinstance(c.get("value"), (int, float))]
        if not cells:
            return {"why": f"FinLit's KPI registry holds no filed {label} for this company"}
        if kind in ("years", "fy") or (kind == "since" and period_arg[0] == "fy"):
            return {"why": f"FinLit's KPI registry holds {label} by quarter, not by year"}
        series = [(c["quarter"], float(c["value"]), str(c.get("periodEnd") or "")[:10] or None) for c in reversed(cells)]
        texts = {c["quarter"]: str(c.get("valueText") or c["value"]) for c in cells}       # the registry's own wording of each value
        if kind in ("qend", "namedq", "since", "qspan"):
            got = _q_named(series, period, label)
            if "why" in got:
                return got
            return {"label": label, "unit": unit, "old": series[got["old"]], "new": series[got["new"]], "cite": f"[{KC.cite(cells[0])}]",
                    "series": series, "texts": texts}
        if kind == "qoq":
            if len(series) < 2:
                return {"why": f"FinLit holds only {series[-1][0]} for {label}"}
            return {"label": label, "unit": unit, "old": series[-2], "new": series[-1], "cite": f"[{KC.cite(cells[0])}]", "series": series,
                    "texts": texts}
        ya = _year_ago(series) if kind in ("none", "quarter") else None
        if ya is None:
            both = (f"{label} {cells[0]['valueText']} in {cells[0]['quarter']}" + (f", against {cells[1]['valueText']} in {cells[1]['quarter']}"
                    if len(cells) > 1 else "") + f" [{KC.cite(cells[0])}]")
            return {"why": f"FinLit holds no {label} for the same quarter a year earlier", "both": both}
        return {"label": label, "unit": unit, "old": series[ya], "new": series[-1], "cite": f"[{KC.cite(cells[0])}]", "series": series,
                "texts": texts}
    key = fig[1]
    label = FIG_NAME[key]
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    ysrc = f"[FinLit company report, yearly results{' · ' + basis if basis else ''}]"
    if kind == "since" and period_arg[0] == "fy":         # from that financial year to the latest one held
        ys = _y_series(fin, key)
        idx = next((i for i, (p_, _) in enumerate(ys) if p_ == period_arg[1]), None)
        if idx is None or idx == len(ys) - 1:
            held = f"{ys[0][0]} to {ys[-1][0]}" if ys else "no years"
            return {"why": f"FinLit holds {label} for {held}, so not since {period_arg[1]}"}
        return {"label": label, "old": (ys[idx][0], ys[idx][1], None), "new": (ys[-1][0], ys[-1][1], None), "cite": ysrc}
    if key == "borrowings" or kind in ("years", "fy"):
        ys = _y_series(fin, key)
        if key == "borrowings" and kind in ("quarter", "qoq", "qend", "namedq", "since", "qspan"):
            return {"why": "FinLit holds borrowings by year only, not by quarter"}
        if kind == "years":
            n = period_arg
            if len(ys) >= n + 1:
                return {"label": label, "old": (ys[-1 - n][0], ys[-1 - n][1], None), "new": (ys[-1][0], ys[-1][1], None), "cite": ysrc}
            cg = {"net_profit": "profit cagr", "revenue": "sales cagr"}.get(key)
            g = next((m for m in metrics or [] if cg and str(m.get("label") or "").lower() == cg and str(m.get("period") or "").rstrip("Yy") == str(n)), None)
            if g and isinstance(g.get("value"), (int, float)):
                return {"label": label, "growth": float(g["value"]), "years": n, "cite": "[FinLit's company page]"}
            held = f"{ys[0][0]} to {ys[-1][0]}" if ys else "no years"
            return {"why": f"FinLit holds {label} for {held}, not over {n} years"}
        idx = next((i for i, (p_, _) in enumerate(ys) if p_ == period_arg), None) if (kind == "fy" and period_arg) else (len(ys) - 1 if ys else None)
        if idx is None or idx < 1:
            return {"why": f"FinLit holds no {label} for {period_arg or 'the year'} and the year before"}
        return {"label": label, "old": (ys[idx - 1][0], ys[idx - 1][1], None), "new": (ys[idx][0], ys[idx][1], None), "cite": ysrc}
    qs = _q_series(fin, key)
    cite = _cite(quarter_rows(fin, False))
    if not qs:
        return {"why": f"FinLit holds no quarterly {label}"}
    if kind == "qoq":
        if len(qs) < 2:
            return {"why": f"FinLit holds only the {qs[-1][0]} quarter for {label}"}
        return {"label": label, "old": qs[-2], "new": qs[-1], "cite": cite, "series": qs, "quarterly": True}
    if kind in ("qend", "namedq", "since", "qspan"):
        got = _q_named(qs, period, label)
        if "why" in got:
            return got
        return {"label": label, "old": qs[got["old"]], "new": qs[got["new"]], "cite": cite, "series": qs, "quarterly": True}
    ya = _year_ago(qs)
    if ya is None:
        both = f"{label} {_fmt(key, qs[-1][1])} in the {qs[-1][0]} quarter" + (f", against {_fmt(key, qs[-2][1])} in the {qs[-2][0]} quarter" if len(qs) > 1 else "")
        return {"why": f"FinLit holds no {label} for the same quarter a year earlier", "both": f"{both} {cite}"}
    return {"label": label, "old": qs[ya], "new": qs[-1], "cite": cite, "series": qs, "quarterly": True,
            "prev": qs[-2] if len(qs) >= 2 and len(qs) - 2 != ya else None}


def _nearest(phrase: str, name: str, fin: Dict[str, Any], block: Dict[str, Any], summary: Dict[str, Any], sym: str,
             metrics: Sequence[Dict[str, Any]] = ()) -> Optional[str]:
    """What FinLit holds for the subject of a claim it does not check: that subject's own figure, named, with its period (the share price,
    a results line, a registry measure, a company-page figure such as promoter holding or dividend yield), or None when it holds nothing
    for that subject: never net profit for an unrelated subject (the coordinator, 26 Dec 2026). Pure."""
    from . import kpicards as KC
    p = (phrase or "").lower().strip()
    if p in PRICE_SUBJ or re.search(r"\bprice", p):
        q = (summary or {}).get("quote") or {}
        if isinstance(q.get("changePct"), (int, float)):
            return f"{name}'s share price moved {q['changePct']:+.2f}% in the session of {str(q.get('asOf') or '')[:10]} [FinLit's {sym} company page]"
        return None
    key = ("operating_margin" if re.search(r"\bmargins?\b", p) and not re.search(r"interest|gross|net", p) else
           "operating_profit" if re.search(r"operating|ebitda|ebit\b", p) else
           "borrowings" if re.search(r"\bdebt\b|borrow", p) and not re.search(r"equity|net debt", p) else
           "revenue" if re.search(r"sales|revenue|turnover|top ?line", p) else
           "net_profit" if (not p or p in ("it", "this", "that") or re.search(r"profit|earning|\bpat\b|\bloss|bottom ?line|net income", p)) else None)
    if key is None:
        words = [w for w in tokens(p) if w not in _GENERIC]
        for mt in metrics or []:                         # a company-page figure named by the subject's own words
            lab = str(mt.get("label") or "")
            lt = set(tokens(lab))
            if words and lab and isinstance(mt.get("value"), (int, float)) and all(any(_same(w, x) for x in lt) for w in words):
                u = str(mt.get("unit") or "")
                val = f"{float(mt['value']):.2f}%" if u in ("%", "pct") else fmt_unit(float(mt["value"]), u or None)
                per = f" ({mt['period']})" if mt.get("period") else ""
                return f"{name}'s {lab.lower()} is {val}{per} [FinLit's {sym} company page]"
        row = (block or {}).get("company") or {}
        for k in (block or {}).get("kpis") or []:        # a registry measure whose own name holds the subject's words
            nm = " ".join(re.findall(r"[a-z0-9]+", re.sub(r"\([^()]*\)", "", str(k.get("name") or "").lower())))
            if p and re.fullmatch(r"[a-z0-9 ]+", p) and f" {p} " in f" {nm} ":     # the subject's words, in order, inside the measure's name
                cells = KC._filed(row, k["id"])
                if cells:
                    return f"{name}'s {k['name']} was {cells[0]['valueText']} in {cells[0]['quarter']} [{KC.cite(cells[0])}]"
        return None
    if key == "borrowings":
        ys = _y_series(fin, key)
        if ys:
            return f"{name}'s borrowings were {fmt_unit(ys[-1][1], 'Cr')} in {ys[-1][0]}" + (f", against {fmt_unit(ys[-2][1], 'Cr')} in {ys[-2][0]}" if len(ys) > 1 else "")
        return None
    qs = _q_series(fin, key)
    if not qs:
        return None
    ya = _year_ago(qs)
    line = f"{name}'s {FIG_NAME[key]} was {_fmt(key, qs[-1][1]) if qs[-1][1] >= 0 or key == 'operating_margin' else 'a loss of ' + _fmt(key, -qs[-1][1])} in the {qs[-1][0]} quarter"
    if ya is not None:
        v = qs[ya][1]
        line += f", against {_fmt(key, v) if v >= 0 or key == 'operating_margin' else 'a loss of ' + _fmt(key, -v)} in the {qs[ya][0]} quarter"
    return f"{line} {_cite(quarter_rows(fin, False))}"


def _no_verdict_near(why: str, phrase: str, name: str, fin: Dict[str, Any], block: Dict[str, Any], summary: Dict[str, Any], sym: str,
                     metrics: Sequence[Dict[str, Any]] = ()) -> str:
    """No verdict, then the subject's own held figure, or, when FinLit holds none for it, what this answer's figures cover. Pure."""
    near = _nearest(phrase, name, fin, block, summary, sym, metrics)
    if near:
        return _no_verdict(why, near)
    reg = " and its industry's measures in FinLit's KPI registry" if (block or {}).get("kpis") else ""
    subj = f" for {phrase}" if phrase and phrase not in ("it", "this", "that") else ""
    return f"FinLit hasn't checked that claim: {why}. This answer's figures for {name} are its quarterly and yearly results{reg}; it holds none{subj}."


def _no_verdict(why: str, holds: str) -> str:
    return f"FinLit hasn't checked that claim: {why}. What it holds: {holds.rstrip('.')}."


def _session_note(summary: Dict[str, Any]) -> Tuple[Optional[str], bool]:
    """(the date of the last session, whether it is today in India). Pure apart from today's date."""
    from datetime import datetime, timedelta, timezone
    q = (summary or {}).get("quote") or {}
    d = str(q.get("asOf") or "")[:10]
    today = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()
    return (d or None), (d == today)


# ------------------------------------------------------------------ the words after the claim word (the coordinator, 26 Dec 2026)
# After the claim word and its number, every remaining word up to the end of the sentence must be on an exact list: a period FinLit can
# resolve, an amount ("to ₹900 crore", "by ₹60 crore"), a per cent ("by more than 10%"), a confirmation (right, true, correct, really, kya)
# or "why". Anything else (a comparison, "every year", a word off the lists) means no verdict, saying which part wasn't checked.
# CodeQL care: the tail is cut into tokens by one linear pattern and read token by token in Python, never by a pattern over the raw text.
_TOK = re.compile(r"₹|\d+(?:,\d+)*(?:\.\d+)?%?|[A-Za-z][A-Za-z0-9'’\-]*|%")
_MONTH = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6,
          "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
          "december": 12, "dec": 12}
_MONTH_NAME = {3: "March", 6: "June", 9: "September", 12: "December"}
_QEND = {1: 6, 2: 9, 3: 12, 4: 3}                        # an Indian financial year's quarter -> the month it ends
_T_FILL = set("a an the its their it has have had is was been so and also just in on for during of over at across this last past between".split())
_T_CONFIRM = set("right true correct really na naa hai kya yes no isn't isnt didn't didnt hasn't hasnt wasn't wasnt is that so sach mein ok "
                 "okay am i wrong did does has was".split())
_T_WHY = set("why kyun kyon kyu".split())
_T_COMPARE = set("than faster slower more less peers peer rivals competitors industry sector versus vs outpaced outperformed beat others "
                 "market nifty sensex index".split())
_T_EVERY = set("every each consecutive straight successive annually yearly".split())
_T_QUAL = {("more", "than"): "atleast", ("over",): "atleast", ("well", "over"): "atleast", ("at", "least"): "atleast",
           ("almost",): "nearly", ("nearly",): "nearly", ("close", "to"): "nearly", ("just", "under"): "nearly", ("just", "short", "of"): "nearly",
           ("about",): "about", ("around",): "about", ("roughly",): "about", ("approximately",): "about",
           ("less", "than"): "below", ("under",): "below"}
_FYTOK = re.compile(r"fy'?(\d{2}|\d{4})(?:-(\d{2}))?$")
_QTOK = re.compile(r"q([1-4])(?:fy'?(\d{2}|\d{4}))?$")


def _qual_at(lw: Sequence[str], i: int) -> Tuple[Optional[str], int]:
    for words, q in sorted(_T_QUAL.items(), key=lambda kv: -len(kv[0])):
        if tuple(lw[i:i + len(words)]) == words:
            return q, i + len(words)
    return None, i


def _fy_at(lw: Sequence[str], i: int) -> Tuple[Optional[str], int]:
    """FY25 / FY 25 / FY2025 / FY2024-25 / fiscal 2025 / financial year 2025 at i: ("FY25", next index). Pure."""
    w = lw[i] if i < len(lw) else ""
    m = _FYTOK.match(w)
    if m:
        y = m.group(2) or m.group(1)
        return f"FY{int(y) % 100:02d}", i + 1
    j = i + 1 if w in ("fy", "fiscal") else (i + 2 if w == "financial" and lw[i + 1:i + 2] == ["year"] else None)
    if j is not None and j < len(lw) and re.fullmatch(r"\d{2}|\d{4}", lw[j]):
        return f"FY{int(lw[j]) % 100:02d}", j + 1
    return None, i


def _period_at(lw: Sequence[str], i: int) -> Tuple[Optional[Tuple[str, Any]], int]:
    """A period the tail names at token i: ("qend", (year, month)), ("namedq", month), ("quarter", None), ("qoq", None), ("fy", "FY25"|None),
    ("calendar", 2024), ("years", n), ("half", words), ("today", None), ("since", spec), ("unheld", word). (None, i): no period here. Pure."""
    n = len(lw)
    w = lw[i]
    nx = lw[i + 1] if i + 1 < n else ""
    if w == "since":
        j = i + 1 + (lw[i + 1:i + 2] == ["the"])
        spec, k = _period_at(lw, j) if j < n else (None, j)
        if spec and spec[0] in ("fy", "calendar", "qend", "namedq"):
            return ("since", spec), k
        return ("since", None), (k if spec else min(j + 1, n))
    m = _QTOK.match(w)
    if m:
        qn = int(m.group(1))
        fy = m.group(2)
        k = i + 1
        if not fy:
            fyl, k2 = _fy_at(lw, k)
            fy, k = (fyl[2:], k2) if fyl else (None, k)
        mth = _QEND[qn]
        if fy:
            fyy = 2000 + int(fy) % 100
            return ("qend", (fyy if mth == 3 else fyy - 1, mth)), k
        return ("namedq", mth), k
    if w in _MONTH:
        mth, k = _MONTH[w], i + 1
        yr = int(lw[k]) if k < n and re.fullmatch(r"\d{4}", lw[k]) else None
        k += 1 if yr else 0
        if k < n and lw[k] in ("quarter", "qtr"):
            return (("qend", (yr, mth)) if yr else ("namedq", mth)), k + 1
        if yr:
            return ("qend", (yr, mth)), k
        return None, i
    if w in ("quarter", "qtr") and nx in ("ended", "ending", "to"):
        spec, k = _period_at(lw, i + 2) if i + 2 < n else (None, i + 2)
        if spec and spec[0] in ("qend",):
            return spec, k
        if i + 2 < n and lw[i + 2] in _MONTH:
            return ("namedq", _MONTH[lw[i + 2]]), i + 3
        return ("quarter", None), i + 1
    if w in ("sequentially", "qoq", "q-o-q", "quarter-on-quarter"):
        return ("qoq", None), i + 1
    if w == "quarter" and nx == "on" and lw[i + 2:i + 3] == ["quarter"]:
        return ("qoq", None), i + 3
    if w in ("previous", "prior", "preceding", "last") and nx in ("quarter", "qtr") and w != "last":
        return ("qoq", None), i + 2
    if w in ("quarter", "qtr", "quarterly"):
        return ("quarter", None), i + 1
    if w in ("latest", "recent", "current", "last") and nx in ("quarter", "qtr"):
        return ("quarter", None), i + 2
    if w in ("yoy", "y-o-y", "year-on-year") or (w == "year" and nx == "on" and lw[i + 2:i + 3] == ["year"]):
        return ("quarter", None), i + (1 if w != "year" else 3)
    if w in ("on", "over") and lw[i + 1:i + 3] == ["the", "year"]:
        return ("quarter", None), i + 3
    if w == "a" and nx == "year" and lw[i + 2:i + 3] in (["ago"], ["earlier"], ["back"]):
        return ("quarter", None), i + 3
    fy, k = _fy_at(lw, i)
    if fy:
        return ("fy", fy), k
    if w in ("last", "past", "previous", "this", "current", "full", "full-year") and nx in ("year", "fiscal", "fy", "financial"):
        k = i + 2 + (nx == "financial" and lw[i + 2:i + 3] == ["year"])
        return ("fy", None), k
    if w == "full-year":
        return ("fy", None), i + 1
    if w in ("calendar", "cy") and i + 1 < n and re.fullmatch(r"\d{4}", nx):
        return ("calendar", int(nx)), i + 2
    if re.fullmatch(r"(?:19|20)\d{2}", w) and nx not in ("crore", "crores", "cr", "lakh", "%", "percent", "per"):
        return ("calendar", int(w)), i + 1
    if w == "decade" or (w in ("a", "one") and nx == "decade"):
        return ("years", 10), i + (2 if w != "decade" else 1)
    if (w.isdigit() or w in _WORDNUM) and nx in ("years", "year", "yrs", "yr", "years'"):
        return ("years", int(w) if w.isdigit() else _WORDNUM[w]), i + 2
    if re.fullmatch(r"\d{1,2}-years?|(?:two|three|four|five|six|seven|eight|nine|ten)-years?", w):
        num = w.split("-")[0]
        return ("years", int(num) if num.isdigit() else _WORDNUM[num]), i + 1
    if (w in ("six", "6", "nine", "9") and nx in ("months", "month")) or w in ("h1", "h2", "half", "half-year", "half-yearly", "halfyear", "9m", "6m"):
        return ("half", " ".join(lw[i:i + 2]) if nx in ("months", "month") else w), i + (2 if nx in ("months", "month") else 1)
    if w in ("first", "second") and nx in ("half", "half-year"):
        return ("half", f"{w} half"), i + 2
    if w in ("today", "aaj"):
        return ("today", None), i + 1
    if w in ("month", "months", "week", "weeks", "day", "days", "yesterday"):
        return ("unheld", w), i + 1
    return None, i


def _value_at(lw: Sequence[str], toks: Sequence[str], i: int) -> Tuple[Optional[Dict[str, Any]], int]:
    """An amount or a per cent at token i: {"how": "to"|"by"|"from"|None, "qual", "num", "unit": "%"|"cr"|"rs"|None}. Pure."""
    n = len(lw)
    how = lw[i] if lw[i] in ("to", "by", "from") else None
    j = i + (1 if how else 0)
    qual, j = _qual_at(lw, j) if j < n else (None, j)
    rupee = False
    if j < n and lw[j] in ("₹", "rs", "rs.", "inr", "rupees"):
        rupee, j = True, j + 1
    if j >= n or not re.fullmatch(r"\d+(?:,\d+)*(?:\.\d+)?%?", lw[j]):
        return None, i
    raw = lw[j]
    if j + 1 < n and lw[j + 1] in ("years", "year", "yrs", "yr", "months", "month", "quarters", "quarter", "weeks", "days"):
        return None, i
    pct = raw.endswith("%")
    try:
        num = float(raw.rstrip("%").replace(",", ""))
    except ValueError:
        return None, i
    j += 1
    unit: Optional[str] = "%" if pct else None
    if j < n and lw[j] in ("points", "point", "pts", "bps", "percentage", "basis"):
        bps = lw[j] in ("bps", "basis")
        j += 1 + (j + 1 < n and lw[j + 1] in ("points", "point"))
        unit, num = "pts", (num / 100 if bps else num)
    elif not pct and j < n and lw[j] in ("%", "percent", "pc"):
        unit, j = "%", j + 1
    elif not pct and j + 1 < n and lw[j] == "per" and lw[j + 1] == "cent":
        unit, j = "%", j + 2
    elif not pct and j < n and lw[j] in ("crore", "crores", "cr"):
        unit, j = "cr", j + 1
    elif not pct and j + 1 < n and lw[j] in ("lakh", "lac") and lw[j + 1] in ("crore", "crores", "cr"):
        unit, num, j = "cr", num * 100000, j + 2
    elif not pct and j < n and lw[j] in ("lakh", "lakhs", "lac"):
        unit, num, j = "cr", num / 100, j + 1
    elif not pct and rupee:
        unit = "rs"
    if unit in ("%", "pts") and rupee:
        return None, i
    return {"how": how, "qual": qual, "num": num, "unit": unit, "words": " ".join(toks[i:j])}, j


def claim_tail(text: str, skip: Any = (), co: Any = ()) -> Dict[str, Any]:
    """The words after a claim word read against the exact lists: {"period", "values": [...], "unknown": [...], "unknown_text" (the
    member's own words from the first word not read to the last), "compare", "every", "all" ("quarter"/"year"/"period" for "every
    quarter"), "why", "confirm"}. Pure: tested."""
    text = text or ""
    found = list(_TOK.finditer(text))
    toks = [m.group(0) for m in found]
    lw = [t.lower().replace("’", "'") for t in toks]
    out: Dict[str, Any] = {"period": None, "values": [], "unknown": [], "unknown_text": "", "compare": False, "every": False, "all": None,
                           "why": False, "confirm": False, "words": lw}
    bad: List[int] = []

    def unread(i0: int, i1: int) -> None:
        bad.extend(range(i0, i1))
        out["unknown"].append(" ".join(toks[i0:i1]))
    cmp_open = False
    i, n = 0, len(lw)
    while i < n:
        w = lw[i]
        nx = lw[i + 1] if i + 1 < n else ""
        if w in ("compared", "comparing", "versus", "vs", "against", "relative"):
            cmp_open, i = True, i + 1 + (lw[i + 1:i + 2] in (["to"], ["with"]))
            continue
        if w in ("every", "each", "all") and nx in ("quarter", "quarters", "year", "years", "period", "periods", "time"):
            out["all"] = "year" if nx.startswith("year") else ("quarter" if nx.startswith("quarter") else "period")
            i += 2
            continue
        per, k = _period_at(lw, i)
        if per and k > i:
            old = out["period"]
            if old and old != per:
                if old[0] == "fy" and per[0] == "fy" and old[1] and per[1]:
                    out["period"] = ("fyspan", (old[1], per[1]))         # "from FY23 to FY26", "between FY24 and FY26"
                elif old[0] == "qend" and per[0] == "qend":
                    out["period"] = ("qspan", (old[1], per[1]))
                else:
                    unread(i, k)
            out["period"] = out["period"] or per
            cmp_open, i = False, k
            continue
        val, k = _value_at(lw, toks, i)
        if val and k > i:
            out["values"].append(val)
            i = k
            continue
        if w in _T_EVERY:
            out["every"], i = True, i + 1
            continue
        if w in _T_COMPARE:
            out["compare"] = True
            unread(i, i + 1)
            i += 1
            continue
        if w in _T_WHY or (w == "what" and nx in ("happened", "caused", "drove", "led", "went", "explains")) or (w, nx) in (
                ("how", "come"), ("kya", "hua"), ("kaise", "hua"), ("the", "reason"), ("reason", "")):
            out["why"] = True                            # "why" and the words of its own question ("why did it fall?", "what happened?")
            break
        if w in _T_CONFIRM:
            out["confirm"], i = True, i + 1
            continue
        if w in _T_FILL or w in ("to", "by", "from", "with") or w in skip or (co and any(_same(_stem(w.removesuffix("'s")), x) for x in co)):
            i += 1
            continue
        unread(i, i + 1)
        i += 1
    if cmp_open:
        out["compare"] = True
    if bad:                                              # the member's own words, as written, from the first word not read to the last
        out["unknown_text"] = text[found[min(bad)].start():found[max(bad)].end()]
    return out


def _every_period(c: Dict[str, Any], fig: Tuple[str, Any], period: Tuple[str, Any], every: Any, name: str, fin: Dict[str, Any],
                  block: Dict[str, Any], metrics: Sequence[Dict[str, Any]], nv: Any) -> str:
    """"Never fell", "always rose", "rose every quarter", "is falling", "has been falling since FY24": every period FinLit holds in the range
    is checked, one to the next, and the line says how many it holds; never judged from one pair (the coordinator, 26 Dec 2026). Pure."""
    from . import kpicards as KC
    kind, arg = period
    yearly = every == "year" or kind in ("fy", "years", "fyspan") or (kind == "since" and arg and arg[0] == "fy")
    texts: Dict[str, str] = {}
    if fig[0] == "registry":
        if yearly:
            return nv("FinLit's KPI registry holds that measure by quarter, not by year")[0]["text"]
        d = next((k for k in (block or {}).get("kpis") or [] if k.get("id") == fig[1]), {})
        label, unit = d.get("name") or fig[1], d.get("unit")
        cells = [x for x in KC._filed((block or {}).get("company") or {}, fig[1]) if isinstance(x.get("value"), (int, float))]
        series = [(x["quarter"], float(x["value"])) for x in reversed(cells)]
        texts = {x["quarter"]: str(x.get("valueText") or x["value"]) for x in cells}
        cite = f"[{KC.cite(cells[0])}]" if cells else ""
        qtr, pct_m = False, unit in ("%", "pct")
    else:
        key = fig[1]
        label, pct_m = FIG_NAME[key], key == "operating_margin"
        if yearly or key == "borrowings":
            series = _y_series(fin, key)
            basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
            cite, qtr = f"[FinLit company report, yearly results{' · ' + basis if basis else ''}]", False
            if kind == "since" and arg and arg[0] == "fy":
                labs = [p for p, _ in series]
                series = series[labs.index(arg[1]):] if arg[1] in labs else []
            elif kind == "years" and len(series) > arg:
                series = series[-arg - 1:]
            elif kind == "fyspan":
                labs = [p for p, _ in series]
                series = series[labs.index(arg[0]):labs.index(arg[1]) + 1] if arg[0] in labs and arg[1] in labs else []
        else:
            qs = _q_series(fin, key)
            series, cite, qtr = [(p, v) for p, v, _ in qs], _cite(quarter_rows(fin, False)), True
            if kind == "since" and arg and arg[0] == "qend":
                yms = [_ym(p, e) for p, _, e in qs]
                series = series[yms.index(arg[1]):] if arg[1] in yms else []
    if len(series) < 2:
        return nv(f"FinLit doesn't hold two or more periods of {label} for that range")[0]["text"]

    def said(lab: str, v: float) -> str:
        if lab in texts:
            return texts[lab]
        if pct_m:
            return f"{v:.1f}%"
        return _fmt(fig[1], v) if v >= 0 or fig[1] not in ("net_profit", "operating_profit") else f"a loss of {_fmt(fig[1], -v)}"

    def at(lab: str) -> str:
        return f"the {lab} quarter" if qtr else lab
    unit = "quarters" if qtr or fig[0] == "registry" else "years"
    step = "quarter" if unit == "quarters" else "year"
    down = c["down"]
    moves = list(zip(series, series[1:]))
    if c.get("neg"):                                     # "never fell": the moves that did fall
        against = [(a, b) for a, b in moves if (b[1] < a[1] if down else b[1] > a[1])]
    else:                                                # "always rose": the moves that did not rise
        against = [(a, b) for a, b in moves if not (b[1] < a[1] if down else b[1] > a[1])]
    held = f"in the {len(series)} {unit} FinLit holds ({series[0][0]} to {series[-1][0]}), {name}'s {label}"
    listed = "; ".join(f"from {said(*a)} in {at(a[0])} to {said(*b)} in {at(b[0])}" for a, b in against[:3]) + ("; and more" if len(against) > 3 else "")
    times = {1: "once", 2: "twice"}.get(len(against), f"{len(against)} times")
    if c.get("neg"):
        verb, past = c["verb"], _PAST.get(c["verb"], c["verb"])
        if against:
            return f"It did {verb}: {held} {past} {times} from one {step} to the next: {listed}. {cite}"
        return f"It did not {verb}: {held} never {past} from one {step} to the next, going from {said(*series[0])} to {said(*series[-1])}. {cite}"
    word = "fell" if down else "rose"
    if not against:
        return f"Yes, within what FinLit holds: {held} {word} every {step}, from {said(*series[0])} to {said(*series[-1])}. {cite}"
    other = [("rose" if b[1] > a[1] else "fell" if b[1] < a[1] else "stayed level") for a, b in against]
    return (f"No: {held} did not {'fall' if down else 'rise'} every {step}; it {other[0] if len(set(other)) == 1 else 'moved the other way'} "
            f"{times}: {listed}. {cite}")


def _level_line(c: Dict[str, Any], fig: Tuple[str, Any], t: Dict[str, Any], period: Tuple[str, Any], name: str, fin: Dict[str, Any],
                block: Dict[str, Any], nv: Any) -> str:
    """A level claim checked against the figure for its period (the latest quarter, or year for borrowings, when none is named): "was ₹X"
    within the bands, "crossed / above ₹X" at or above, "below ₹X" at or below; "debt free" (borrowings nil) and "losing money" (a net loss
    in the latest quarter). Pure."""
    from . import kpicards as KC
    kind, arg = period
    texts: Dict[str, str] = {}
    if fig[0] == "registry":
        d = next((k for k in (block or {}).get("kpis") or [] if k.get("id") == fig[1]), {})
        label, unit = d.get("name") or fig[1], d.get("unit")
        cells = [x for x in KC._filed((block or {}).get("company") or {}, fig[1]) if isinstance(x.get("value"), (int, float))]
        if not cells or kind not in ("none", "quarter"):
            return nv(f"FinLit holds no filed {label} for that period" if not cells else f"FinLit's KPI registry holds {label} by quarter")[0]["text"]
        at, v, texts, cite, key = cells[0]["quarter"], float(cells[0]["value"]), {cells[0]["quarter"]: str(cells[0].get("valueText"))}, f"[{KC.cite(cells[0])}]", None
        pct_m, qtr = unit in ("%", "pct"), False
    else:
        key = fig[1]
        label, pct_m = FIG_NAME[key], key == "operating_margin"
        basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
        ysrc = f"[FinLit company report, yearly results{' · ' + basis if basis else ''}]"
        if key == "borrowings" or kind in ("fy", "years"):
            if kind in ("quarter", "qoq", "qend", "namedq") and key == "borrowings":
                return nv("FinLit holds borrowings by year only, not by quarter")[0]["text"]
            ys = _y_series(fin, key)
            hit = [y for y in ys if y[0] == arg] if (kind == "fy" and arg) else ys[-1:]
            if not hit:
                return nv(f"FinLit holds no {label} for {arg or 'the year'}")[0]["text"]
            (at, v), cite, qtr = hit[-1], ysrc, False
        elif kind in ("none", "quarter", "qend", "namedq"):
            qs = _q_series(fin, key)
            if kind in ("qend", "namedq"):
                yms = [_ym(p, e) for p, _, e in qs]
                idx = (yms.index(arg) if arg in yms else None) if kind == "qend" else max((i for i, ym in enumerate(yms) if ym and ym[1] == arg), default=None)
            else:
                idx = len(qs) - 1 if qs else None
            if idx is None:
                return nv(f"FinLit holds no {label} for that quarter")[0]["text"]
            at, v, _ = qs[idx]
            cite, qtr = _cite(quarter_rows(fin, False)), True
        else:
            return nv("this answer checks a level for one quarter or one financial year")[0]["text"]

    def said(x: float, lab: Optional[str] = None) -> str:
        if lab in texts:
            return texts[lab]
        if pct_m:
            return f"{x:.1f}%"
        return _fmt(key or "net_profit", x) if x >= 0 or key not in ("net_profit", "operating_profit") else f"a loss of {_fmt(key, -x)}"
    when = f"the {at} quarter" if qtr else at
    if c["kind"] == "debtfree":
        return (f"Yes: {name}'s borrowings were nil in {when}. {cite}" if v == 0 else
                f"No: {name}'s borrowings were {fmt_unit(v, 'Cr')} in {when}. {cite}")
    if c["kind"] == "losing":
        return (f"Yes: {name} made a net loss of {_fmt('net_profit', -v)} in {when}. {cite}" if v < 0 else
                f"No: {name}'s net profit was {_fmt('net_profit', v)} in {when}. {cite}")
    vals = [x for x in t["values"] if x["how"] in (None, "at", "to")]
    if len(vals) != 1 or len(t["values"]) != 1:
        return nv("this answer checks one level at a time")[0]["text"]
    a = vals[0]
    ok_unit = "%" if pct_m else ("rs" if key == "eps" else ("cr" if key in ("net_profit", "revenue", "operating_profit", "borrowings") else None))
    u = a["unit"] or ("rs" if key == "eps" else None)
    if u is None:
        return nv(f"the amount \"{a['words']}\" has no unit")[0]["text"]
    if u != ok_unit or (fig[0] == "registry" and not pct_m):
        return nv(f"this answer doesn't check \"{a['words']}\" for {label}")[0]["text"]
    x = a["num"]
    shown = f"{x:g}%" if pct_m else said(x)
    if c["cmp"] == "=":
        word = _band(v, x, a["qual"], False)
        if word is None:
            return nv("\"less than\" is a claim this answer doesn't check")[0]["text"]
        tail = ("." if said(v, at) == shown else f", near the {shown} said.") if word == "Yes" else f", not the {shown} said."
    else:
        above = v >= x if c["cmp"] == ">=" else v <= x
        word = "Yes" if above else "No"
        tail = f", {'above' if v > x else 'below' if v < x else 'at'} {shown}."
    return f"{word}: {name}'s {label} was {said(v, at)} in {when}{tail} {cite}"


def _band(actual: float, claimed: float, qual: Optional[str], down: bool) -> Optional[str]:
    """Yes / Nearly / No for a measured value against a claimed one: "about" or none, within 5% then 15%; "more than" (at least), at or
    beyond the claim in its direction; "almost" / "nearly", within 15%; "less than": None (no verdict). Pure."""
    if qual == "below":
        return None
    dd = abs(actual - claimed) / max(abs(claimed), 1e-9)
    if qual == "atleast":
        return "Yes" if ((actual <= claimed + 1e-9) if down else (actual >= claimed - 1e-9)) else "No"
    if qual == "nearly":
        return "Yes" if dd <= 0.15 + 1e-9 else "No"
    return "Yes" if dd <= 0.05 + 1e-9 else ("Nearly" if dd <= 0.15 + 1e-9 else "No")


def _worst(words: Sequence[str]) -> str:
    return "No" if "No" in words else ("Nearly" if "Nearly" in words else "Yes")


def _before_qual(q: str, m: Any) -> Optional[str]:
    """"more than" / "almost" / "about" / "less than" said just before the claim word ("profit more than doubled"). Pure."""
    lw = [w.lower() for w in re.findall(r"[A-Za-z]+", re.split(r"[.?!,;]", q[:m.start()])[-1])][-3:]
    for words, qual in sorted(_T_QUAL.items(), key=lambda kv: -len(kv[0])):
        if tuple(lw[-len(words):]) == words:
            return qual
    return None


def _tail_text(q: str, m: Any, record_after: bool) -> str:
    """The words after the claim word to the end of its sentence (a full stop inside a number is not an end); for "record <x>" with no
    subject before it, after the subject words. Pure."""
    rest = q[m.end():]
    if record_after:
        cut = re.search(r"[.?!,;]|\b(?:at|for|in|of|on|by)\b", rest)
        rest = rest[cut.start():] if cut else ""
    return re.split(r"[?!;]|\.(?!\d)", rest, maxsplit=1)[0]


_NOT_WORDS = {"not", "nahi", "nahin", "nhi", "never", "didn't", "didnt", "hasn't", "hasnt", "wasn't", "wasnt", "isn't", "isnt", "no"}
_PAST = {"fall": "fell", "rise": "rose", "double": "doubled", "halve": "halved", "triple": "tripled"}


def claim_items(name: str, fin: Dict[str, Any], lender: bool, question: str, metrics: Sequence[Dict[str, Any]] = (), sym: str = "",
                block: Optional[Dict[str, Any]] = None, summary: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The first line answers a claim only when its subject, period, unit, number and every word after it are certain (the coordinator,
    26 Dec 2026), else says plainly that FinLit hasn't checked it, which part, and what it holds for that subject. Pure apart from today's
    date (for "today"): tested."""
    c = claim_of(question)
    if not c:
        return []
    block, summary = block or {}, summary or {}

    def lead(text):
        return [{"part": "lead", "text": text, "source": SRC, "date": None}]
    phrase = subject_phrase(question, name, sym) or ""
    q = own_part(question) or ""
    an = _anchors(q)

    def nv(why: str, p: Optional[str] = None, holds: Optional[str] = None) -> List[Dict[str, Any]]:
        return lead(_no_verdict(why, holds) if holds else _no_verdict_near(why, p if p is not None else phrase, name, fin, block, summary, sym, metrics))
    if len(an) > 1:
        return nv("the question makes more than one claim")
    m0 = an[0]
    words_b, tail_text, before_period = _claim_parts(q, m0, name, sym)
    if c["kind"] == "record":
        tail_text = _tail_text(q, m0, not words_b)
    co = set(tokens(f"{name} {sym}"))
    rec_words = {"high", "low", "highs", "lows", "level", "levels"} if c["kind"] == "record" else set()
    t = claim_tail(tail_text, rec_words, co)
    if c["kind"] == "record" and ({"low", "lows"} & set(t["words"])):
        c["low"] = True
    said_part = t["unknown_text"] or " ".join(t["unknown"])
    before_words = [w.lower() for w in re.findall(r"[A-Za-z]+", re.split(r"[.?!,;]", q[:m0.start()])[-1])]
    every = c.get("all") or t["all"] or c.get("prog") or any(w in ("always", "consistently", "continuously", "steadily") for w in before_words)
    qual = _before_qual(q, m0)
    if any(w in _NOT_WORDS for w in phrase.split()):
        return nv("the question says \"not\" in a way this answer doesn't read", phrase.split()[0] if phrase else "")
    if phrase in ("", "it", "this", "that"):
        other = [w for w in asked_words(q, name, sym) if w not in _CLAIM_WORDS and w not in t["words"]]
        if phrase and other:                             # "it" with another subject in the question: whose "it" is not certain
            return nv(f"it is not certain what \"{phrase}\" refers to", " ".join(other))
        fig: Optional[Tuple[str, Any]] = ("fig", "net_profit")
    else:
        fig = claim_figure(phrase, block)
    if c["kind"] in ("debtfree", "losing"):
        fig = ("fig", "borrowings" if c["kind"] == "debtfree" else "net_profit")
    if fig is None and c["kind"] == "level":
        return []                                        # a level of a figure this answer doesn't hold: the usual answer, not a claim line
    if fig is None:
        return nv(f"this answer can't check {phrase}")
    if c["kind"] in ("level", "debtfree", "losing"):
        if t["unknown"] or t["compare"] or t["every"] or every:
            return nv(f"this answer didn't check the part \"{said_part}\"" if said_part else "this answer checks one level in one period")
        subj = {"debtfree": "debt", "losing": "profit"}.get(c["kind"], phrase)
        return lead(_level_line(c, fig, t, t["period"] or before_period or claim_period(q[:m0.start()]), name, fin, block,
                                lambda why: nv(why, subj)))
    if c.get("judged") and not (fig[0] == "fig" and fig[1] in ("net_profit", "revenue", "operating_profit", "eps", "operating_margin")):
        return nv(f"\"{c['said']}\" depends on which way is better for {phrase}, which this answer doesn't decide")
    # every word after the claim word must be read
    if t["every"] or (every and c["kind"] != "direction"):
        return nv("it claims a change in every period, which this answer checks only for a rise or a fall")
    if t["compare"]:
        return nv(f"it compares {phrase or 'it'} with something else (\"{said_part}\"), which this answer doesn't check")
    if t["unknown"]:
        return nv(f"this answer didn't check the part \"{said_part}\"")
    if every and (t["values"] or fig[0] == "price"):
        return nv("it claims a change in every period together with a size, which this answer doesn't check")
    if qual == "below":
        return nv("\"less than\" is a claim this answer doesn't check")
    vals = list(t["values"])
    amounts = []
    for v_ in vals:
        if v_["unit"] in ("%", "pts") and v_["how"] in (None, "by"):
            if c["kind"] == "direction" and not c.get("neg"):
                c = {"kind": "pct", "pct": v_["num"] * (-1 if c["down"] else 1), "points": v_["unit"] == "pts"}
                qual = v_["qual"] or qual
                continue
            if c["kind"] == "pct" and v_["unit"] == "pts" and abs(v_["num"]) == abs(c["pct"]) and v_["how"] is None:
                continue
            return nv(f"this answer didn't check \"{v_['words']}\" beside the rest of the claim")
        amounts.append(v_)
    if amounts and (c["kind"] not in ("direction", "pct", "multiple") or c.get("neg") or len(amounts) > 2):
        return nv(f"this answer didn't check \"{' '.join(a['words'] for a in amounts)}\" with this claim")
    if fig[0] == "price":
        d, is_today = _session_note(summary)
        qt = summary.get("quote") or {}
        ch = qt.get("changePct")
        said_today = bool(re.search(r"\btoday\b|\baaj\b", q, re.I))
        if (not said_today or not isinstance(ch, (int, float)) or c["kind"] not in ("direction", "pct") or amounts or c.get("neg")
                or (t["period"] or ("today", None))[0] != "today"):
            return nv("FinLit checks a share-price claim only for the day's session", "price")
        if not is_today:
            return nv(f"there has been no session today; the last was {d}", "price")
        ch = float(ch)
        v = ("Yes" if (ch < 0) == c["down"] and ch != 0 else "No") if c["kind"] == "direction" else _band((100.0 + ch) / 100.0, 1 + c["pct"] / 100, qual, c["pct"] < 0)
        if v is None:
            return nv("\"less than\" is a claim this answer doesn't check", "price")
        return lead(f"{v}: {name}'s share price {'rose' if ch >= 0 else 'fell'} {abs(ch):.2f}% today, {d}. [FinLit's {sym} company page]")
    period = t["period"] or before_period or claim_period(q[:m0.start()])
    if every:
        return lead(_every_period(c, fig, period, every, name, fin, block, metrics, nv))
    if period[0] == "since" and period[1] and period[1][0] == "calendar":
        return nv(f"\"since {period[1][1]}\" names a calendar year, and FinLit holds yearly figures by financial year")
    # a record is read over every period held, not against the same quarter a year earlier
    pr = _pair(fig, ("qoq", None) if c["kind"] == "record" and period[0] in ("none", "quarter") else period, fin, block, metrics)
    if "why" in pr:
        return nv(pr["why"], phrase or "profit", pr.get("both"))
    label = pr["label"]
    key = fig[1] if fig[0] == "fig" else None
    unit = pr.get("unit")
    pct_measure = key == "operating_margin" or unit in ("%", "pct")
    took = f" FinLit took {pr['new'][0]}, the latest financial year it holds." if period[0] == "fy" and not period[1] and "new" in pr else ""
    if "growth" in pr:                                   # the page's compounded rate over exactly the span claimed
        g, n = pr["growth"], pr["years"]
        if c["kind"] not in ("multiple", "pct") or amounts or c.get("neg"):
            return nv("the company page gives a compounded rate, not two values", holds=f"{name}'s {label} grew {g:.1f}% a year over {n} years {pr['cite']}")
        actual = (1 + g / 100) ** n
        claimed = c["factor"] if c["kind"] == "multiple" else 1 + c["pct"] / 100
        v = _band(actual, claimed, qual, claimed < 1)
        return lead(f"{v}: {name}'s {label} grew {g:.1f}% a year, compounded, over the last {n} years, about {actual:.1f} times in all. {pr['cite']}")
    (ol, ov, _), (nl, nv_, _) = pr["old"], pr["new"]
    qtr = pr.get("quarterly")
    oname, nname = (f"the {ol} quarter", f"the {nl} quarter") if qtr else (ol, nl)
    texts = pr.get("texts") or {}

    def said(v, at=None):
        if texts and at in texts:                        # a registry value: its own wording, never a unit guessed
            return texts[at]
        if pct_measure:
            return f"{v:.2f}%" if unit in ("%", "pct") else f"{v:.1f}%"
        return _fmt(key or "net_profit", v) if v >= 0 or key not in ("net_profit", "operating_profit") else f"a loss of {_fmt(key, -v)}"
    span = f"from {said(ov, ol)} in {oname} to {said(nv_, nl)} in {nname}"
    cite = pr["cite"]
    notes: List[str] = []
    a_words: List[str] = []
    for a in amounts:                                    # "to ₹900 crore" checks the new level, "by ₹60 crore" the difference
        ok_unit = ("%" if pct_measure else "rs" if key == "eps" else "cr" if key in ("net_profit", "revenue", "operating_profit", "borrowings") else None)
        if fig[0] == "registry" and not pct_measure:
            ok_unit = None
        u = a["unit"] or ("rs" if key == "eps" else None)
        if u is None:
            return nv(f"the amount \"{a['words']}\" has no unit")
        if u != ok_unit:
            return nv(f"this answer doesn't check \"{a['words']}\" for {label}")
        shown = said(a["num"]) if not texts else (f"{a['num']:g}%" if pct_measure else f"{a['num']:g}")
        if a["how"] in ("to", None):
            w = _band(nv_, a["num"], a["qual"], False)
            notes.append(f"it ended at {said(nv_, nl)}" + ("" if w == "Yes" else f", not the {shown} said"))
        elif a["how"] == "from":
            w = _band(ov, a["num"], a["qual"], False)
            notes.append(f"it started at {said(ov, ol)}" + ("" if w == "Yes" else f", not the {shown} said"))
        else:
            diff = nv_ - ov
            claim_down = (c["kind"] == "direction" and c["down"]) or (c["kind"] == "pct" and c["pct"] < 0) or (c["kind"] == "multiple" and c["factor"] < 1)
            if (diff < 0) != claim_down or diff == 0:
                w = "No"
            else:
                w = _band(abs(diff), a["num"], a["qual"], False)
            dtext = _fmt(key, abs(diff)) if key and not pct_measure else (f"{abs(diff):.2f} percentage points" if pct_measure else f"{abs(diff):g}")
            notes.append(f"the change was {dtext}" + ("" if w == "Yes" else f", not the {shown} said"))
        if w is None:
            return nv("\"less than\" is a claim this answer doesn't check")
        a_words.append(w)

    def out(word: str, rest: str) -> List[Dict[str, Any]]:
        """The line: the verdict word (the worst of the claim's and its amounts'), the figures, the amounts' notes, then the cite."""
        if a_words:
            word = _worst([word] + a_words)
            rest = rest.rstrip(".") + "; " + "; ".join(notes) + "."
        return lead(f"{word}: {rest}{took} {cite}")
    if c["kind"] == "turn":
        if key not in ("net_profit", "operating_profit"):
            return nv(f"a turn to a {c['to']} applies to profit, not {label}", holds=f"{name}'s {label} went {span} {cite}")
        if c["to"] == "loss":
            if nv_ < 0 and ov < 0:
                return lead(f"It was already at a loss: {name}'s {label} went {span}.{took} {cite}")
            return out("Yes" if nv_ < 0 else "No", f"{name}'s {label} went {span}" + ("." if nv_ < 0 else "; it did not turn to a loss."))
        if nv_ >= 0 and ov >= 0:
            return lead(f"It was already in profit: {name}'s {label} went {span}.{took} {cite}")
        return out("Yes" if nv_ >= 0 else "No", f"{name}'s {label} went {span}" + ("." if nv_ >= 0 else "; it did not turn to a profit."))
    if c["kind"] == "record":
        series = pr.get("series") or []
        if len(series) < 2:
            return nv(f"FinLit holds one period of {label}", holds=f"{name}'s {label} {said(nv_, nl)} in {nname} {cite}")
        top = (min if c["low"] else max)(series[:-1], key=lambda x: x[1])
        beats = series[-1][1] <= top[1] if c["low"] else series[-1][1] >= top[1]
        word = "lowest" if c["low"] else "highest"
        tl = f"the {top[0]} quarter" if qtr else top[0]
        if beats:
            return lead(f"Yes, within what FinLit holds: {name}'s {label} of {said(series[-1][1], series[-1][0])} in {nname} is the {word} of the {len(series)} "
                        f"periods FinLit holds ({series[0][0]} to {series[-1][0]}); it holds no earlier ones. {cite}")
        return out("No", f"{name}'s {label} of {said(series[-1][1], series[-1][0])} in {nname} is {'above' if c['low'] else 'below'} {tl}'s {said(top[1], top[0])}, "
                   f"the {word} of the {len(series)} periods FinLit holds.")
    diff = nv_ - ov
    pts = f"{'rose' if diff >= 0 else 'fell'} {abs(diff):.2f} percentage points, {span}"
    if c["kind"] == "pct" and pct_measure:                # a per cent on a measure in per cent: points, or no verdict
        if not (c.get("points") or _POINTS.search(q)):
            return nv(f"\"{abs(c['pct']):g}%\" could mean percentage points or per cent of {label}", holds=f"{name}'s {label} went {span} {cite}")
        p_ = c["pct"]
        v = "No" if (diff >= 0) != (p_ >= 0) else _band(abs(diff), abs(p_), qual, False)
        return out(v, f"{name}'s {label} {pts}.")
    if c["kind"] == "pct" and c.get("points"):
        return nv(f"points apply to a measure in per cent, and {label} is not one", holds=f"{name}'s {label} went {span} {cite}")
    if ov < 0 and nv_ < 0 and c["kind"] == "multiple" and key in ("net_profit", "operating_profit") and not c.get("neg"):
        actual = (-nv_) / (-ov)
        v = _band(actual, c["factor"], qual, c["factor"] < 1)
        how = "widened" if -nv_ > -ov else "narrowed"
        return out(v, f"{name}'s net loss {how} from {_fmt(key, -ov)} in {oname} to {_fmt(key, -nv_)} in {nname}" + ("." if v != "No" else f"; it did not {c['word']}."))
    if (ov <= 0 or nv_ <= 0) and not (pct_measure and c["kind"] == "direction"):
        return nv("a change in per cent or times has no meaning across a loss", holds=f"{name}'s {label} went {span} {cite}")
    pct = (nv_ / ov - 1) * 100 if ov > 0 and nv_ > 0 else 0.0
    how = pts if pct_measure else f"{'rose' if pct >= 0 else 'fell'} {abs(pct):.1f}% {span}"
    if c.get("neg"):                                     # "did not fall": never a Yes or No that could be read against the "not"
        verb = c["verb"]
        if c["kind"] == "direction":
            happened = (nv_ < ov) if c["down"] else (nv_ > ov)
            head = f"It did {verb}" if happened else f"It did not {verb}"
        else:
            b = _band(nv_ / ov, c["factor"], None, c["factor"] < 1)
            head = f"It did {verb}" if b == "Yes" else (f"It nearly {_PAST.get(verb, verb + 'd')}, {nv_ / ov:.2f} times" if b == "Nearly" else f"It did not {verb}")
        return lead(f"{head}: {name}'s {label} {how}.{took} {cite}")
    if c["kind"] == "direction":
        down = nv_ < ov
        prev = pr.get("prev")
        if period[0] == "none" and prev and (prev[1] > 0 or pct_measure) and ((nv_ < prev[1]) != down) and nv_ != prev[1] and not amounts:
            if pct_measure:
                d2 = nv_ - prev[1]
                return lead(f"Partly: {name}'s {label} {how}, but {'rose' if d2 >= 0 else 'fell'} {abs(d2):.2f} percentage points on the {prev[0]} quarter. {cite}")
            op_ = (nv_ / prev[1] - 1) * 100
            return lead(f"Partly: {name}'s {label} {how}, but {'rose' if op_ >= 0 else 'fell'} {abs(op_):.1f}% on the {prev[0]} quarter. {cite}")
        ok = down == c["down"] and nv_ != ov
        return out("Yes" if ok else "No", f"{name}'s {label} {how}" + ("." if ok else f"; it did not {'fall' if c['down'] else 'rise'}.")
                   + (" " + no_reason(None) if _WHY.search(q) and not a_words else ""))
    if c["kind"] == "multiple":
        actual = nv_ / ov
        v = _band(actual, c["factor"], qual, c["factor"] < 1)
        if v is None:
            return nv("\"less than\" is a claim this answer doesn't check")
        target = {"double": "double", "triple": "triple", "treble": "treble", "quadruple": "four times", "halve": "half"}.get(c["word"], c["word"])
        said_q = {"atleast": "more than ", "nearly": "nearly "}.get(qual or "", "")
        if pct_measure:
            how = f"{'rose' if pct >= 0 else 'fell'} {abs(pct):.1f}% {span}"
        tail = {"Yes": f", about {actual:.2f} times.", "Nearly": f", {actual:.2f} times: near, but not, {target}.",
                "No": f", {actual:.2f} times; that is not {said_q}{target}." if said_q else f"; it did not {c['word']}."}[v]
        return out(v, f"{name}'s {label} {how}{tail}")
    if pct_measure:
        how = f"{'rose' if pct >= 0 else 'fell'} {abs(pct):.1f}% {span}"
    p_ = c["pct"]
    v = "No" if (pct >= 0) != (p_ >= 0) else _band(pct, p_, qual, p_ < 0)
    said_q = {"atleast": "more than ", "nearly": "nearly ", "about": "about "}.get(qual or "", "")
    return out(v, f"{name}'s {label} {how}" + ("." if v == "Yes" else (f", near the {abs(p_):g}% said." if v == "Nearly" else f", not {said_q}{abs(p_):g}%.")))


def _verdict(c: Dict[str, Any], old: float, new: float) -> Optional[str]:
    """Yes / Nearly / No for a multiple or a per cent between two positive values (within 5% of the claim, within 15%, else). Pure."""
    if old is None or new is None or old <= 0 or new <= 0:
        return None
    if c["kind"] == "multiple":
        d = abs(new / old - c["factor"]) / c["factor"]
    elif c["kind"] == "pct":
        p_, pct = c["pct"], (new / old - 1) * 100
        if (pct >= 0) != (p_ >= 0):
            return "No"
        d = abs(pct - p_) / max(abs(p_), 1e-9)
    else:
        return None
    return "Yes" if d <= 0.05 + 1e-9 else ("Nearly" if d <= 0.15 + 1e-9 else "No")


_CLAIM_WORDS = set("""doubled tripled trebled quadrupled halved double triple half twice times fold percent per cent fell rose dropped declined slumped
crashed plunged tanked shrank jumped surged soared grew climbed up down turned swung went slipped moved into loss profit record best ever highest
lowest worst all-time high low hit true right real really correct wrong happened happen is was were that this year quarter last years today""".split())


def span_items(name: str, sym: str, fin: Dict[str, Any], metrics: Sequence[Dict[str, Any]], as_of: Optional[str], question: str) -> List[Dict[str, Any]]:
    """A span asked over years: the yearly figures when FinLit holds that many years, the company page's growth rate when it covers the span;
    otherwise the first line says what is held ("FinLit holds two quarters for X, not five years") and gives that. Pure: tested."""
    n = span_of(question)
    if not n:
        return []
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    src = f"[FinLit company report, yearly results{' · ' + basis if basis else ''}]"
    npy = _yearly(fin, "pl", "net_profit"); rvy = _yearly(fin, "pl", "revenue")
    cagr = [m for m in metrics or [] if "cagr" in str(m.get("label") or "").lower() and str(m.get("period") or "").rstrip("Yy").isdigit()]
    cagr_years = max((int(str(m["period"]).rstrip("Yy")) for m in cagr), default=0)
    q_ = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    quarters = q_.get("periods") or []

    def item(part, text):
        return {"part": part, "text": text, "source": "FinLit company report", "date": None}

    def by_year(vals, label):
        return f"{label} by year: " + ", ".join(f"{p} {fmt_unit(v, 'Cr')}" for p, v in vals) + f" {src}"
    years = max(len(npy), len(rvy))
    if years >= n:
        lead = f"{name}'s {by_year(npy or rvy, 'net profit' if npy else 'revenue')}"
        return [item("lead", lead)] + ([item("points", by_year(rvy, "Revenue"))] if npy and rvy else [])
    if cagr_years >= n:
        lines = growth_lines(metrics, sym, as_of)
        if lines:
            return [item("lead", f"{name}: {lines[0]}")] + [item("points", x) for x in lines[1:]]
    held = []
    if years:
        held.append(f"{years} years of yearly results ({(npy or rvy)[0][0]} to {(npy or rvy)[-1][0]})")
    if cagr_years:
        held.append(f"{cagr_years}-year growth rates")
    words = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 10: "ten"}
    if not held and quarters:
        held.append(f"{words.get(len(quarters), len(quarters))} quarters ({quarters[0]} to {quarters[-1]})" if len(quarters) > 1 else f"one quarter ({quarters[0]})")
    head = f"FinLit holds {' and '.join(held) or 'no figures'} for {name}, not {words.get(n, n)} years."
    out = [item("lead", head)]
    if years:
        out.append(item("points", by_year(npy or rvy, "Net profit" if npy else "Revenue")))
    out += [item("points", x) for x in growth_lines(metrics, sym, as_of)]
    return out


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
    why += " " + no_outlook() if _OUTLOOK.search(question or "") else ""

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


def closest_line(label: str, definition: Optional[str], filed: bool) -> Optional[str]:
    """"The closest figure FinLit holds is net interest margin (NIM): what the bank earns ... ." from the registry's own definition; None
    without one. Pure: tested."""
    d = " ".join(str(definition or "").split()).rstrip(".")
    if not d:
        return None
    lab = label[0].lower() + label[1:] if len(label) > 1 and label[1].islower() else label
    d = d[0].lower() + d[1:] if len(d) > 1 and d[1].islower() and not d.split()[0].isupper() else d
    return f"The closest {'figure FinLit holds' if filed else 'measure FinLit tracks'} is {lab}: {d}. [FinLit KPI registry: {label}]"


def measure_items(name: str, block: Dict[str, Any], question: str, ask_why: bool, lender: bool = True,
                  meant: Optional[Sequence[str]] = None, grade: Optional[str] = None) -> List[Dict[str, Any]]:
    """The lead, points and definition for a measure asked, from the registry's served company block: the direction over the filed quarters
    (newest first, at most five), each quarter with its filing and page; a blank measure says so in the first line and names the filing that
    prints it. grade "meant" (matched by meaning only, the coordinator, 27 Dec 2026): the first line says first what the measure is, in the
    registry's own definition, as the closest figure FinLit holds, and the definition is not said again. Empty: no registry measure of this
    company's industry is asked. Pure: tested."""
    from . import kpicards as KC
    row = (block or {}).get("company") or {}
    defs = {k["id"]: k for k in (block or {}).get("kpis") or []}
    if (not row or not defs) and lender and _BAD_LOANS.search(question or ""):    # a lender with no registry row: what is not held, and where
        return [{"part": "lead", "text": f"FinLit's KPI registry holds no bad-loan figures (gross and net NPA) for {name}; the company prints "
                 f"them in its quarterly results filing. FinLit's own figures for {name} follow.", "source": "FinLit KPI registry", "date": None}]
    if not row or not defs:
        return []
    kpis = [k for k in (meant or []) if k in defs] or KC.kpis_asked(question, list(defs))
    if meant:                                # a blank near-match ranked after a filed one is left out; one ranked first (it covers more) stays
        kpis = [k for i, k in enumerate(kpis) if KC._filed(row, k) or not any(KC._filed(row, x) for x in kpis[:i])]
    if not kpis and _BAD_LOANS.search(question or ""):
        kpis = [k for k in ("gnpa", "nnpa") if k in defs]
    if not kpis:
        return []
    out: List[Dict[str, Any]] = []
    heads: List[str] = []
    for i, k in enumerate(kpis[:2]):
        label = (defs.get(k) or {}).get("name") or k
        cells = KC._filed(row, k)[:5]
        said_what = False
        if grade == "meant" and i == 0:          # what the nearest measure is, before any figure, so a near miss reads as one
            what = closest_line(label, (defs.get(k) or {}).get("definition"), bool(cells))
            if what:
                heads.append(what)
                said_what = True
        if not cells:
            gap = KC.blank_line(row, k, label)
            said = gap[2:].removesuffix(" [FinLit KPI registry]").strip() if gap else ""
            doc = next((c for c in (row.get("kpis") or {}).get(k) or [] if (c.get("document") or {}).get("kind")), None)
            if said:                                     # a settled reason (not printed, not applicable ...), as the registry words it
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name} ({said.rstrip('.')}). [FinLit KPI registry]")
            elif doc is not None:                        # the figure is in a filing FinLit has not read the line from: that filing, named
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name}: the {doc['document']['kind'].lower()} for {doc['quarter']} "
                             f"prints it, and FinLit has not read the line from it yet [{KC.cite(doc)}].")
            else:                                # no cell at all: where it is printed, in the registry's own words, or nothing claimed
                d = defs.get(k) or {}
                where = str(d.get("whenNotFiled") or "").strip() or (f"it is printed in the {' or the '.join(x.lower() for x in d['filedIn'])}"
                                                                     if d.get("filedIn") else "")
                heads.append(f"FinLit's KPI registry holds no filed {label} for {name} yet" + (f"; {where[0].lower() + where[1:].rstrip('.')}" if where else "")
                             + ". [FinLit KPI registry]")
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
        if d and not said_what:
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
        if lead_kind == "claim":
            block = await gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry")
            return claim_items(name, fin or {}, lender, question, summary.get("keyMetrics") or [], sym,
                               block if isinstance(block, dict) else {}, summary) or None
        if lead_kind == "span":
            return span_items(name, sym, fin or {}, summary.get("keyMetrics") or [], str(((summary.get("quote") or {}).get("asOf")) or "")[:10] or None,
                              question) or None
        if lead_kind == "check":
            import asyncio
            block, tax = await asyncio.gather(gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry"),
                                              gw.json(f"/api/taxonomy/company/{sym}", subject="The classification"), return_exceptions=True)
            return check_items(name, sym, block if isinstance(block, dict) else {}, learn_docs_for(tax if isinstance(tax, dict) else {}))
        if lead_kind == "measure":
            block = await gw.json(f"/api/kpi-registry/company/{sym}", subject="The KPI registry")
            block = block if isinstance(block, dict) else {}
            got = measure_items(name, block, question, bool(_WHY.search(question or "")), lender)
            if not got:                       # B: no measure word matched: the measures the question means, from their definitions
                meant, grade = match_graded(question, block, name, sym)
                if meant:
                    got = measure_items(name, block, question, bool(_WHY.search(question or "")), lender, meant=meant, grade=grade)
            if got:
                return got
            from . import meaningmatch as MM               # the coordinator's cause 5: a results line meant leads with the quarter's results
            ind = str(block.get("industry") or "")
            if MM.entries(ind):
                meant_line = MM.match(own_part(question), ind, drop=tokens(f"{name} {sym}"))["id"]
                if MM.kind_of(ind, meant_line) == "results":
                    return []                            # no special lead: the quarter's results lead, as for a results question
            parts = measure_parts(question)
            if not parts:            # a registry word of another industry, nothing held for it: the default does not open (None)
                return None
            if lender and parts[0] == "margin" and any(k.get("id") == "nim" for k in block.get("kpis") or []):
                from . import kpicards as KC                 # the stated lender rule: a lender's margin is its NIM, read from the registry first
                if KC._filed(block.get("company") or {}, "nim"):
                    got = measure_items(name, block, question, bool(_WHY.search(question or "")), lender, meant=["nim"])
                    if got:
                        return got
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
        if not docs and not all((tax or {}).get(k) for k in ("sector", "industry", "basic_industry")):
            return [{"part": "lead", "text": f"FinLit's figures for {name} follow; FinLit Learn's guide for its industry is on FinLit Learn.",
                     "source": "FinLit Learn", "date": None}]           # the classification is not known in full: no claim either way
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
    if claim_of(q):                          # a claim in the question is checked first (the coordinator's D)
        return "claim"
    if span_of(q):                           # a span asked: what is held for it, never stretched
        return "span"
    if _REPORT.search(q):                    # the annual report or "before reading" named: the sector's reading points
        return "reading"
    if asks_measure(q):                      # a measure wins over "what should I check in X's order book" (the coordinator's point 5)
        return "measure"
    if _CHECK.search(q):                     # "what to check first": the industry's own measures (the coordinator's C)
        return "check"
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
                          r"what (?:is|are) (?:an? |the )?(?P<d>[^?.!,;]+?) ?(?:[?,;]|$))", re.I)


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


def finish(question: str, card: Optional[Dict[str, Any]], sym: str, kind_: Optional[str]) -> Optional[Dict[str, Any]]:
    """The last step before an explainer card leaves, on both paths (the card chain and the ladder): the cards' advice guard, then the
    coordinator's A: a lead that does not answer what was asked gets a first line saying so plainly."""
    from .cards import passes_guard
    if card is None or passes_guard(card) is None:   # the same advice guard as every card (OWN-AI's review)
        return None
    card = dict(card)
    built, name = card.pop("built", False), card.pop("name", None)
    if built:
        card.pop("registry_line", None)
    first = next((x for x in card["text"].split("\n") if x.strip()), "")
    labels = [m.group(1) for m in re.finditer(r"^- ([^:\n]{2,40}):", card["text"], re.M)]       # "- What went well: ..." answers its part
    pre = None if built else honesty_line(question, name or _name_in(card, sym), sym, first, kind_, labels)
    held = card.pop("registry_line", None)
    if pre:
        card["text"] = pre + ("\n\n" + held if held and not pre.startswith("FinLit gives no view") else "") + "\n\n" + card["text"]
    return _unfiled_never_opens(question, card, measure_led=kind_ == "measure")


_UNFILED = "FinLit's KPI registry holds no filed "


def _definition_shares(name: str, question: str) -> bool:
    """Whether the registry definition of the measure called `name` shares a content word with the question ("cheap deposits" and the CASA
    ratio's "...savings account deposits as a share of total deposits"). Pure apart from the registry module."""
    from ..kpireg import registry as R
    want = " ".join(re.sub(r"\([^()]*\)", " ", name or "").split()).lower()      # CodeQL care: no \s* before the bracket
    defs = [k.definition for v in vars(R).values() if type(v).__name__ == "Industry" for k in v.kpis
            if " ".join(re.sub(r"\([^()]*\)", " ", k.name).split()).lower() == want]
    def content(text: str) -> set:
        return {w for w in tokens(text) if w not in _GENERIC and w not in _STOP and len(w) > 3}
    ask = content(question)
    # the definition's own words only: "Worked out by FinLit from the results filing's own lines (...):" says how, not what
    defs = [df.split("):", 1)[1] if df.startswith("Worked out by FinLit") and "):" in df else df for df in defs]
    return any(any(_same(w, d) for w in ask for d in content(df)) for df in defs)


def _unfiled_never_opens(question: str, card: Dict[str, Any], measure_led: bool = False) -> Optional[Dict[str, Any]]:
    """The coordinator's ruling (26 Dec 2026): a line saying a registry measure is not filed never opens a reply, unless it is the measure the
    question asks for: its name's words, or its bracketed form, in the question; or, when the explainer led with the measure it judged meant,
    that one when its registry definition shares a word with the question ("cheap deposits": the CASA ratio) or by the stated lender rule (a
    lender's margin or profitability is its net interest margin). Every other such sentence is taken out of
    the first line; when nothing is left of it, the next line leads; when nothing is left at all, None (the caller's other answer). Pure:
    tested."""
    rows = card["text"].split("\n")
    i = next((k for k, x in enumerate(rows) if x.strip()), None)
    if i is None or "FinLit's KPI registry holds no filed" not in rows[i]:
        return card
    asked = set(tokens(question))

    def wanted(name: str) -> bool:
        bare = " ".join(re.sub(r"\([^()]*\)", " ", name).split())      # CodeQL care: no \s* before it, no "(" inside it
        inner = (re.search(r"\(([^()]*)\)", name) or [None, ""])[1]
        return any(ws and all(any(_same(w, a) for a in asked) for w in ws) for ws in (tokens(bare), tokens(inner)))
    # CodeQL care: cut into sentences at "] " (each registry sentence ends with its source in brackets), no pattern over the line
    parts = re.split(r"(?<=\]) ", rows[i])
    keep = [not p.startswith(_UNFILED) or wanted(p[len(_UNFILED):].split(" for ", 1)[0]) for p in parts]
    unfiled = [k for k, p in enumerate(parts) if p.startswith(_UNFILED)]
    if measure_led and unfiled and not any(keep[k] for k in unfiled):
        first_name = parts[unfiled[0]][len(_UNFILED):].split(" for ", 1)[0]
        lender_rule = "margin" in measure_parts(question) and first_name == "net interest margin"
        if lender_rule or _definition_shares(first_name, question):
            keep[unfiled[0]] = True                      # the measure the explainer judged meant, by its definition or the lender rule
    kept = " ".join(p for p, k in zip(parts, keep) if k)
    rows[i] = kept
    rows = [r for r in "\n".join(rows).split("\n")]
    while rows and not rows[0].strip():
        rows.pop(0)
    if rows and re.match(r"^(?:\d+\. |- |\|)", rows[0]):  # a section header, a point or a table would open it: the quarter's line leads
        k = next((j for j, r in enumerate(rows) if r.startswith("- In the ") and " quarter" in r), None)
        if k is None:
            return None
        lead = rows.pop(k)[2:]
        rows = [lead, ""] + rows
    text = "\n".join(rows).strip()
    return dict(card, text=text) if text else None


def _name_in(card: Dict[str, Any], sym: str) -> str:
    """The company's name as the card says it (its first "<Name>'s" or "<Name> is"), else the symbol. Pure."""
    m = re.search(r"(?:^|, |quarter, )([A-Z][\w&.\- ]{0,80}?(?: Ltd| Limited)?)(?:'s| is )", (card.get("text") or "")[:400])   # bounded
    return m.group(1).strip() if m else sym


async def default_card(gw: Any, question: str, sym: str, own: bool = False) -> Optional[Dict[str, Any]]:
    """The one-company default (the ladder calls it where it would give the bare price card for `sym`): None when the switch is off (no read at
    all), when a must-not rule holds (default_opens), or when the question does not name exactly this one company; else the explainer, led as
    the question's shape asks (lead_of)."""
    from . import answershape, companies as C
    if not answershape.enabled():
        return None
    if not (owns(question) if own else default_opens(question)):     # own: the ladder hands the question over before it gathers (the ruling)
        return None
    names, symbols = await C.load(gw)
    if own:                                      # the ladder named this one company; the question must not name another, or two
        found = C.find(own_part(question), names, symbols, limit=2)
        if len(found) > 1 or (found and found[0] != sym):
            return None
    elif asks_about_company(question, names, symbols) != sym:   # two companies, another one, or none named: never a guess (A1, #2621)
        return None
    kind_ = lead_of(question)
    card = await _explain(gw, question, sym, kind_, short=asks_short(question))
    card = finish(question, card, sym, kind_)
    if card is None:
        return None
    calls = [("get_company_card", {"symbol": sym}), ("get_financials", {"symbol": sym}), ("get_company_brief", {"symbol": sym})]
    kind = lead_of(question)
    if kind == "measure":
        calls.append(("get_kpis", {"symbol": sym}))
    elif kind == "reading":
        calls.append(("search_documents", {"query": "what to read in the annual report", "symbol": sym}))
    return dict(card, calls=calls)
