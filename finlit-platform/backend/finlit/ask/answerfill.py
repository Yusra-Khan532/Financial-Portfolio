"""Fills an answer document's figures from what FinLit read (ANSWER-PRESENTATION.md, 5.3), with a plain line from code in every place for words
(ask/answerwords.py replaces them). First type: the results of a quarter.

Inputs are the company block's own reads (ask/companyblock.ROUTES): the financials and the KPI registry. Nothing is estimated: a figure not
held is left out or says so. Pure: tested on real companies' figures (tests/test_answer_fill.py)."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import companyblock as B
from .answerplan import BLOCKS

RESULTS_SRC = "FinLit company report, quarterly results"
MATERIAL = 0.15                 # a one-off this large against net profit is named on the chart (normalize/statements.MATERIAL_DISCONTINUED)
CHART_QUARTERS = 8
MOST_ROWS = 10
UP_IS_WEAKER = frozenset({"gnpa", "nnpa", "credit_cost", "stage2_pct", "ecl_pct", "expense_ratio", "combined_ratio", "attrition", "churn",
                          "cost_per_tonne", "material_cost_pct", "employee_cost_pct"})
UP_IS_STRONGER = frozenset({"casa", "nim", "pcr", "car", "cet1", "roa", "roe", "solvency", "persistency_13m", "persistency_61m", "vnb", "vnb_margin",
                            "ebitda_margin", "gross_margin", "volume", "volume_growth", "arpu", "subscribers", "order_book", "order_inflow", "presales",
                            "utilisation", "occupancy", "load_factor", "plf", "deal_wins", "cc_growth", "ebitda_per_tonne", "vol_total"})
NUMBERS = ("none", "one", "two", "three", "four", "five", "six", "seven", "eight")


# ------------------------------------------------------------------------------------------------ the quarter and what it is set against
def _at(rows: Dict[str, Any], key: str, i: Optional[int]) -> Optional[float]:
    vals = rows.get(key) or []
    return B._num(vals[i]) if i is not None and 0 <= i < len(vals) else None


_QTR = re.compile(r"\bq([1-4])(?:\s*[-,]?\s*(?:of\s+)?fy\s*'?(\d{4}|\d{2}))?\b", re.I)
_MONTH = re.compile(r"\b(mar(?:ch)?|june?|sept?(?:ember)?|dec(?:ember)?)\b(?:[ -]*(?:quarter\s*)?(?:of\s*)?((?:19|20)\d{2}))?", re.I)
_YEARLY = re.compile(r"\b(?:annual|yearly|full[- ]year|half[- ]year\w*|h[12]\b|nine months|9m\b|fy\s*'?\d{2,4}|last year's|previous quarter|quarter before last)", re.I)
_MONTH_NO = {"mar": 3, "jun": 6, "sep": 9, "dec": 12}


def asked_quarter(question: str) -> Any:
    """The quarter a question names: None (it names none: the newest), (month, year or None), or "other" for a period that is no single
    quarter this filler can answer (a full year, a half year). Pure."""
    q = question or ""
    m = _QTR.search(q)
    if m:
        month = {1: 6, 2: 9, 3: 12, 4: 3}[int(m.group(1))]
        fy = int(m.group(2)) if m.group(2) else None
        fy = fy + 2000 if fy is not None and fy < 100 else fy
        return month, (None if fy is None else fy if month == 3 else fy - 1)
    m = _MONTH.search(q)
    if m and not _YEARLY.search(q):
        return _MONTH_NO[m.group(1)[:3].lower()], int(m.group(2)) if m.group(2) else None
    return "other" if _YEARLY.search(q) else None


def quarter_of(fin: Any, asked: Any = None) -> Optional[Dict[str, Any]]:
    """The newest quarter with a revenue or a net profit, and the quarter it is set against: the same one a year earlier, else the one just
    before, else none. `asked` (asked_quarter) picks the quarter the question names. None when that quarter is not held."""
    q = ((fin or {}).get("quarterly") or {}).get("pl") if isinstance(fin, dict) else None
    if not isinstance(q, dict):
        return None
    periods, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    held = [i for i in range(min(len(periods), len(ends))) if ends[i] and (_at(rows, "revenue", i) is not None or _at(rows, "net_profit", i) is not None)]
    if asked == "other":
        return None
    if asked is not None:
        month, year = asked
        held = held[:next((n + 1 for n in range(len(held) - 1, -1, -1) if int(str(ends[held[n]])[5:7]) == month
                           and year in (None, int(str(ends[held[n]])[:4]))), 0)]
    if not held:
        return None
    i = held[-1]
    gaps = {B._gap(ends[i], ends[k]): k for k in held[:-1]}
    against = "year" if 12 in gaps else "quarter" if 3 in gaps else None
    return {"periods": periods, "ends": ends, "rows": rows, "i": i, "j": gaps[12] if against == "year" else gaps.get(3), "against": against,
            "basis": str((fin.get("meta") or {}).get("statement") or "consolidated")}


class _Doc:
    """The cells and sources of a document as they are gathered; a source is listed once and only when a figure uses it."""

    def __init__(self) -> None:
        self.cells: Dict[str, Any] = {}
        self.sources: List[Dict[str, Any]] = []

    def source(self, name: str, **more: Any) -> str:
        item = {"name": name, **{k: v for k, v in more.items() if v}}
        for s in self.sources:
            if {k: v for k, v in s.items() if k != "id"} == item:
                return s["id"]
        self.sources.append({"id": f"s{len(self.sources) + 1}", **item})
        return self.sources[-1]["id"]

    def put(self, cid: str, c: Optional[Dict[str, Any]]) -> Optional[str]:
        if c is None:
            return None
        self.cells[cid] = c
        return cid


# ------------------------------------------------------------------------------------------------ the rows of a results answer
def _row(key: str, label: str, better: Optional[bool], means: str = "") -> Dict[str, Any]:
    """`better`: the later figure is the stronger one (None: neither, or nothing to set it against)."""
    return {"key": key, "label": label, "better": better, "means": means}


def _moved(label: str, key: str, now: float, then: Optional[float], vs: str) -> str:
    """The plain sentence on a money line's change, its figures named by their cells."""
    if then is None:
        return "FinLit holds no earlier quarter to set this against."
    if now > 0 and then > 0:
        return f"{label} {'rose' if now > then else 'fell' if now < then else 'did not change'}" + ("" if now == then else f" from {{{key}.then}} {vs}") + "."
    if now < 0 and then < 0:
        return f"The loss was {'wider' if now < then else 'narrower' if now > then else 'the same as'} {'than ' if now != then else ''}{vs}."
    return f"A loss, against a profit of {{{key}.then}} {vs}." if now < 0 < then else f"A profit, after a {{{key}.then}} {vs}." if then < 0 < now \
        else f"It was {{{key}.then}} {vs}."


def _money_rows(d: _Doc, q: Dict[str, Any], lender: bool, src: str) -> List[Dict[str, Any]]:
    rows, i, j = q["rows"], q["i"], q["j"]
    now_p, then_p = q["periods"][i], q["periods"][j] if j is not None else ""
    vs = "a year earlier" if q["against"] == "year" else "in the quarter before"
    span = f"{now_p} against {then_p}"
    basis = q["basis"] if q["basis"] in D.BASES else None
    out: List[Dict[str, Any]] = []

    def money(rid: str, field: str, label: str, unit: str = "inr_cr", loss: bool = False, means: Optional[str] = None) -> None:
        a, b = _at(rows, field, i), _at(rows, field, j)
        if a is None:
            return
        d.put(f"{rid}.now", D.cell(a, unit, now_p, src, basis, loss=loss))
        if b is not None:
            d.put(f"{rid}.then", D.cell(b, unit, then_p, src, basis, loss=loss))
            chg = D.change(a, b, span, src, basis)
            if unit != "inr_cr" and chg and chg["unit"] == "text" and "by " in chg["display"]:
                chg = D.cell("loss wider" if a < b else "loss narrower", "text", span, src, basis)      # a change per share is not in crore
            d.put(f"{rid}.chg", chg)
        out.append(_row(rid, label, None if b is None or a == b else a > b, means or _moved(label, rid, a, b, vs)))

    money("rev", "revenue", "Revenue")
    money("op", "operating_profit", "Operating profit (after interest)" if lender else "Operating profit", loss=True)
    # the operating margin of a company that is no lender (a lender's operating profit holds its other income too, so the two do not divide)
    margins = [(_at(rows, "operating_profit", k), _at(rows, "revenue", k)) for k in (i, j)]
    pct = [round(o / r * 100, 1) if o is not None and r and r > 0 and o > 0 else None for o, r in margins]
    if not lender and pct[0] is not None:
        d.put("opm.now", D.cell(pct[0], "pct", now_p, src, basis))
        better = None
        means = "The share of revenue left after running costs."
        if pct[1] is not None:
            d.put("opm.then", D.cell(pct[1], "pct", then_p, src, basis))
            d.put("opm.chg", D.cell(round(pct[0] - pct[1], 1), "pp", span, src, basis, signed=True))
            better = None if pct[0] == pct[1] else pct[0] > pct[1]
            means = "About the same share of revenue was left after running costs." if better is None else \
                f"{'More' if better else 'Less'} of each rupee of revenue was left after running costs."
        out.append(_row("opm", "Operating margin", better, means))
    for rid, field, label in (("exc", "exceptional_items", "Exceptional items, before tax"), ("disc", "discontinued_profit", "Discontinued operations, after tax")):
        a, b = _at(rows, field, i), _at(rows, field, j)
        if not a and not b:
            continue
        d.put(f"{rid}.now", D.cell(a or 0.0, "inr_cr", now_p, src, basis))
        if b is not None:
            d.put(f"{rid}.then", D.cell(b, "inr_cr", then_p, src, basis))
        one = "A one-off {} is inside this quarter's profit." if rid == "exc" else "A {} from a business being sold or closed is inside this quarter's profit."
        out.append(_row(rid, label, None, one.format("gain" if a > 0 else "charge" if rid == "exc" else "loss") if a else
                        f"None this quarter; {vs} there was one, so the two profits are not like for like."))
    money("np", "net_profit", "Net profit", loss=True)
    n, c = [_at(rows, "net_profit", k) for k in (i, j)], [_at(rows, "net_profit_continuing", k) for k in (i, j)]
    if any(x is not None and y is not None and x != y for x, y in zip(n, c)):
        money("npc", "net_profit_continuing", "Net profit without discontinued operations", loss=True)
    money("eps", "eps", "Earnings per share", unit="inr", loss=True, means="The profit or loss for each share.")
    _compare_pace(d, out, lender, vs)
    return out


def _compare_pace(d: _Doc, out: List[Dict[str, Any]], lender: bool, vs: str) -> None:
    """What a line's move means beside the line above it, where both grew or fell in percent: only what the figures themselves show."""
    by = {r["key"]: r for r in out}

    def pct(k: str) -> Optional[float]:
        c = d.cells.get(f"{k}.chg") or {}
        return c["value"] if c.get("unit") == "pct" else None
    rev, op, np_ = pct("rev"), pct("op"), pct("np")
    if "rev" in by and rev is not None and lender:
        by["rev"]["means"] = f"Mostly interest earned on loans; it {'grew' if rev > 0 else 'fell' if rev < 0 else 'held level'}."
    elif "rev" in by and rev is not None:
        by["rev"]["means"] = f"The company sold {'more' if rev > 0 else 'less' if rev < 0 else 'as much'}, in rupees, {'than' if rev else 'as'} {vs}."
    for k, v, base, name in (("op", op, rev, "revenue"), ("np", np_, op, "operating profit")):
        if v is None or base is None or k not in by:
            continue
        if v == base:
            how = f"It moved in step with {name}."
        elif v < 0 <= base:
            how = f"It fell although {name} did not" + (": running costs took a larger share." if k == "op" and not lender else ".")
        elif v >= 0 > base:
            how = f"It held up although {name} fell."
        else:
            faster = abs(v) > abs(base)
            how = f"It {'grew' if v >= 0 else 'fell'} {'faster' if faster else 'more slowly'} than {name}."
        by[k]["means"] = how


def _measure_rows(d: _Doc, registry: Any, question: str, q: Dict[str, Any], room: int) -> List[Dict[str, Any]]:
    """The industry's headline measures filed for this very quarter, at most `room`; a measure of another quarter would sit under a wrong
    column, so it is left out."""
    measures, _ = B.measures_of(registry, question)
    filed = ((registry or {}).get("company") or {}).get("kpis") or {} if isinstance(registry, dict) else {}
    units = {k.get("id"): k.get("unit") for k in (registry or {}).get("kpis") or []} if isinstance(registry, dict) else {}
    end = str(q["ends"][q["i"]])[:10]
    then_end = str(q["ends"][q["j"]])[:10] if q["j"] is not None else None
    vs = "a year earlier" if q["against"] == "year" else "in the quarter before"
    out: List[Dict[str, Any]] = []
    for m in measures:
        mid = m["id"]
        if len(out) >= room or m["latest"]["periodEnd"][:10] != end:
            continue
        held = {str(c.get("periodEnd") or "")[:10]: c for c in reversed(B._filed(filed.get(mid), str(registry.get("symbol") or ""), mid))}
        now, then = held.get(end), held.get(then_end) if then_end else None
        if now is None:
            continue
        unit = "pct2" if str(now["valueText"]).rstrip().endswith("%") else "inr_cr" if units.get(mid) == "cr" else "text"
        now_p, then_p = q["periods"][q["i"]], q["periods"][q["j"]] if q["j"] is not None else ""

        def one(c: Dict[str, Any], period: str) -> Dict[str, Any]:
            doc = c.get("document") or {}
            s = d.source(str(doc.get("title") or doc.get("kind") or "Company filing"), date=str(doc.get("filed") or "")[:10], page=doc.get("page"), link=doc.get("link"))
            return D.cell(c["valueText"] if unit == "text" else float(c["value"]), unit, period, s)
        d.put(f"{mid}.now", one(now, now_p))
        a, b = float(now["value"]), float(then["value"]) if then else None
        if then:
            d.put(f"{mid}.then", one(then, then_p))
            s = d.cells[f"{mid}.now"]["source"]
            span = f"{now_p} against {then_p}"
            d.put(f"{mid}.chg", D.cell(round(a - b, 2), "pp2", span, s, signed=True) if unit == "pct2" else D.change(a, b, span, s))
        up = None if b is None or a == b else a > b
        better = None if up is None else (not up) if mid in UP_IS_WEAKER else up if mid in UP_IS_STRONGER else None
        first = (m.get("definition") or "").split(". ")[0].rstrip(".")
        # the definition is the registry's; the words about its move are code's
        means = first + "." if first and not D.typed_figure(first) and len(first.split()) <= D_MEANS else \
            f"It was {{{mid}.then}} {vs}." if then else f"As filed for the {now_p} quarter."
        out.append(_row(mid, m["name"], better, means))
    return out


D_MEANS = 22


# ------------------------------------------------------------------------------------------------ the words that stand until a writer's do
def _verdict(name: str, d: _Doc, q: Dict[str, Any], rows: Sequence[Dict[str, Any]]) -> str:
    """The result and, in the same breath, the weaker side (or, after a weak quarter, the stronger one)."""
    by = {r["key"]: r for r in rows}
    vs = "a year earlier" if q["against"] == "year" else "in the quarter before"
    period = q["periods"][q["i"]]
    np_, rev = d.cells.get("np.now"), d.cells.get("rev.now")
    if np_ is None:
        return f"{name}'s revenue was {{rev.now}} in the {period} quarter" + (f", against {{rev.then}} {vs}." if "rev.then" in d.cells else ".")
    lead = f"{name} made a {'' if np_['value'] < 0 else 'net profit of '}{{np.now}} in the {period} quarter"
    if np_["value"] == 0:
        lead = f"{name}'s net profit was nil in the {period} quarter"
    if "np.then" not in d.cells:
        return lead + (", on revenue of {rev.now}" if rev else "") + ". FinLit holds no earlier quarter to compare it with."
    then = d.cells["np.then"]["value"]
    lead += f", {{np.chg}} on {'a year earlier' if q['against'] == 'year' else 'the quarter before'}" if np_["value"] > 0 and then > 0 else \
        f", against a {'net profit of ' if then > 0 else ''}{{np.then}} {vs}" if then else ""
    good = by["np"]["better"]
    others = [by[k] for k in ("rev", "op", "opm") if k in by] + [r for r in rows if r["key"] not in ("rev", "op", "opm", "np", "npc", "eps", "exc", "disc")]
    other = next((r for r in others if r["better"] is not None and good is not None and r["better"] != good), None)
    if other:
        noun = other["label"] if other["label"][:2].isupper() else other["label"][0].lower() + other["label"][1:]
        moved = "rose" if d.cells[f"{other['key']}.now"]["value"] > d.cells[f"{other['key']}.then"]["value"] else "fell"
        tail = f" {noun} {moved} to {{{other['key']}.now}}"
        return lead + (", but" if good else ", even though") + tail + "."
    if good is None:
        return lead + "."
    return lead + (". Every main line FinLit holds for the quarter was stronger." if good else ". No main line FinLit holds for the quarter was stronger.")


def _point(r: Dict[str, Any], d: _Doc, vs: str) -> str:
    k, now, then = r["key"], d.cells[f"{r['key']}.now"], d.cells[f"{r['key']}.then"]
    a, b = now["value"], then["value"]
    if isinstance(a, str) or isinstance(b, str):
        return f"{r['label']} was {{{k}.now}}, against {{{k}.then}} {vs}."
    if a > 0 and b > 0:
        return f"{r['label']} {'rose' if a > b else 'fell'} to {{{k}.now}} from {{{k}.then}} {vs}" + (f" ({{{k}.chg}})." if f"{k}.chg" in d.cells else ".")
    if a < 0 and b < 0:
        return f"The {'net' if k != 'op' else 'operating'} result was a {'narrower' if a > b else 'wider'} loss: {{{k}.now}}, against {{{k}.then}} {vs}."
    return f"{r['label']}: {{{k}.now}}, against {{{k}.then}} {vs}."


def _sides(d: _Doc, rows: Sequence[Dict[str, Any]], q: Dict[str, Any], titles: Tuple[str, str]) -> Optional[Dict[str, Any]]:
    vs = "a year earlier" if q["against"] == "year" else "in the quarter before"
    has_npc = any(r["key"] == "npc" for r in rows)
    judged = [r for r in rows if r["better"] is not None and r["key"] != "eps" and not (r["key"] == "np" and has_npc)]
    if not judged:
        return None
    # at most four a side: the profit, then the industry's own measures (a bank's bad loans say more than its operating profit), then the rest
    general = ("np", "npc", "rev", "op", "opm")
    judged = [r for r in judged if r["key"] in ("np", "npc")] + [r for r in judged if r["key"] not in general][:2] \
        + [r for r in judged if r["key"] in ("rev", "op", "opm")] + [r for r in judged if r["key"] not in general][2:]
    out: Dict[str, Any] = {"kind": "twosides"}
    for side, good, title in (("left", True, titles[0]), ("right", False, titles[1])):
        pts = [_point(r, d, vs) for r in judged if r["better"] is good][:4]
        out[side] = {"title": title, "points": pts}
        if len(pts) < 2:
            what = "stronger" if good else "weaker"
            out[side]["emptyWhy"] = f"No {'other ' if pts else ''}line FinLit holds for this quarter was {what} than {vs}."
    return out


def _back(end: Any, months: int) -> str:
    """'Dec 2025' for the quarter `months` before a quarter's end."""
    e = date.fromisoformat(str(end)[:10])
    n = e.year * 12 + e.month - 1 - months
    return f"{D.MONTHS[n % 12]} {n // 12}"


def _chart(d: _Doc, q: Dict[str, Any], src: str) -> Optional[Dict[str, Any]]:
    """Net profit over the last 8 quarters, with a gap where a quarter is not held, and the one-offs inside it named."""
    at = {B._gap(q["ends"][q["i"]], q["ends"][k]): k for k in range(q["i"] + 1) if q["ends"][k]}
    back = [n for n in range(3 * (CHART_QUARTERS - 1), -1, -3) if n <= max(at)]
    idx = [at.get(n) for n in back]
    np_ = [_at(q["rows"], "net_profit", k) for k in idx]
    held = [v for v in np_ if v is not None]
    if len(held) < 3 or np_[-1] is None:
        return None
    n, last, losses = len(idx), np_[-1], sum(v < 0 for v in held)
    if losses:
        title = f"A loss in {NUMBERS[losses]} of the {NUMBERS[len(held)]} quarters shown"
    elif last == max(held) or last == min(held):
        title = f"Net profit was the {'highest' if last == max(held) else 'lowest'} of the {NUMBERS[len(held)]} quarters shown"
    else:
        above = sum(v > last for v in held)
        title = f"Net profit was higher in {NUMBERS[above]} of the {NUMBERS[len(held)]} quarters shown than in the latest"
    ones: Dict[str, List[str]] = {}
    for k, v in zip(idx, np_):
        for f, word in (("exceptional_items", "one-off"), ("discontinued_profit", "discontinued-operations")):
            o = _at(q["rows"], f, k) if k is not None else None
            if o and v is not None and abs(o) >= MATERIAL * abs(v):
                ones.setdefault(f"{word} {'gain' if o > 0 else 'charge' if f == 'exceptional_items' else 'loss'}", []).append(q["periods"][k])
    out = {"kind": "chart", "title": title, "form": "bar", "unit": "inr_cr", "x": [q["periods"][k] if k is not None else _back(q["ends"][q["i"]], n) for k, n in zip(idx, back)],
           "series": [{"name": "Net profit", "values": np_, "loss": True}], "source": src}
    if ones:
        out["note"] = "Not like for like: " + "; ".join(f"a large {what} is inside {' and '.join(', '.join(ps).rsplit(', ', 1))}" for what, ps in ones.items()) + "."
    return out if n >= 3 else None


def _method(d: _Doc, lender: bool, one_off: bool) -> Optional[Dict[str, Any]]:
    """How to read a quarter, from the Glossary's own words."""
    from .pages import glossary_terms
    by = {t.get("term"): t for t in glossary_terms()}
    want = ["Net interest income and NIM" if lender else "Operating profit"] + (["Exceptional items"] if one_off else [])
    said: List[str] = []
    for w in want:
        t = by.get(w) or {}
        meaning, why = (" ".join(str(t.get(f) or "").split()) for f in ("meaning", "why"))
        if meaning and w.split()[0].lower() != meaning.split()[0].lower():
            meaning = f"{w}: {meaning[0].lower()}{meaning[1:]}"
        said += [meaning, why]
    said = [s for s in said if s and not D.typed_figure(s)]
    if len(said) < 2:
        return None
    return {"kind": "howtoread", "title": "How to read it", "text": " ".join(said),
            "source": d.source("FinLit Glossary: " + " and ".join(w[0].lower() + w[1:] if n else w for n, w in enumerate(want)), link="/glossary")}


def results(sym: str, name: str, fin: Any, registry: Any = None, question: str = "", lender: bool = False,
            sides: Tuple[str, str] = ("What went well", "What did not"), next_results: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The document for a quarter's results, whole and checked; None when no quarter is held (the answer then takes another road)."""
    q = quarter_of(fin, asked_quarter(question))
    if q is None:
        return None
    d = _Doc()
    ended = D.day(q["ends"][q["i"]])
    src = d.source(RESULTS_SRC, link=f"/stocks/{sym}")
    rows = _money_rows(d, q, lender, src)
    keep = [r for r in rows if r["key"] != "eps"]
    measures = _measure_rows(d, registry, question, q, MOST_ROWS - len(keep))
    rows = keep + measures + ([r for r in rows if r["key"] == "eps"] if len(keep) + len(measures) < MOST_ROWS else [])
    now_p = q["periods"][q["i"]]
    vs_name = {"year": "a year earlier", "quarter": "the quarter before", None: ""}[q["against"]]
    scope = f"{name}, quarter ended {ended}" + (f", against the quarter ended {D.day(q['ends'][q['j']])} ({vs_name})" if q["against"] else "") + f"; {q['basis']}"
    if q["against"] == "quarter":
        scope += ". FinLit does not hold the same quarter a year earlier"
    blocks: Dict[str, Optional[Dict[str, Any]]] = {}
    tiles = [r for k in ("rev", "op", "np") for r in rows if r["key"] == k] + measures[:1]
    if len(tiles) >= 2:
        blocks["keyfigures"] = {"kind": "keyfigures", "items": [
            {"name": f"{r['label']}, {now_p}", "cell": f"{r['key']}.now", **({"change": f"{r['key']}.chg"} if f"{r['key']}.chg" in d.cells else {}),
             "says": (f"against {'a ' if d.cells.get(r['key'] + '.then', {}).get('display', '').startswith('loss') else ''}{{{r['key']}.then}} {'a year earlier' if q['against'] == 'year' else 'in the quarter before'}" if f"{r['key']}.then" in d.cells
                      else "no earlier quarter held")} for r in tiles]}
    if len(rows) >= 2:
        columns = [{"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "now", "label": now_p, "type": "number", "priority": 1}]
        if q["against"]:
            columns += [{"key": "then", "label": q["periods"][q["j"]], "type": "number", "priority": 3},
                        {"key": "chg", "label": "Change", "type": "number", "priority": 2}]
        columns.append({"key": "means", "label": "What it means", "type": "text", "priority": 4})

        def one(r: Dict[str, Any], c: str) -> Dict[str, str]:
            if c in ("name", "means"):
                return {"text": r["label"] if c == "name" else r["means"]}
            cid = f"{r['key']}.{c}"
            return {"cell": cid} if cid in d.cells else {"blank": "one-off" if c == "chg" and r["key"] in ("exc", "disc") else "not held"}
        blocks["table"] = {"kind": "table", "title": f"The {now_p} quarter" + (f" against {vs_name}" if vs_name else ""), "columns": columns,
                           "rows": [{"cells": {c["key"]: one(r, c["key"]) for c in columns}} for r in rows]}
    blocks["twosides"] = _sides(d, rows, q, sides)
    blocks["chart"] = _chart(d, q, src)
    blocks["howtoread"] = _method(d, lender, any(r["key"] == "exc" for r in rows))
    weak = [r for r in rows if r["better"] is False and r["key"] not in ("eps", "npc")]
    look = (weak + [r for r in rows if r["key"] == "np"] + rows)[0:1]
    if look:
        r = look[0]
        blocks["watch"] = {"kind": "watch", "title": "What to watch", "items": [
            {"measure": f"{r['label']} in the next quarterly results; this quarter: {{{r['key']}.now}}.",
             "why": f"It was weaker than {vs_name}, so the next figure shows whether that goes on." if weak else "It shows whether this quarter's result lasts.",
             **({"date": next_results} if D.day(next_results) else {})}]}
    body = [blocks[k] for k in BLOCKS["results"] if blocks.get(k)]
    doc = {"v": D.VERSION, "type": "results", "subject": {"kind": "company", "id": sym, "name": name}, "cells": d.cells,
           "blocks": [{"kind": "verdict", "text": _verdict(name, d, q, rows)}, {"kind": "scope", "text": scope + "."}, *body,
                      {"kind": "sources", "items": d.sources},
                      {"kind": "followups", "items": [{"text": f"How has {name}'s net profit changed over five years?"},
                                                      {"text": f"How is {name} valued against its own history?"}]}]}
    return doc


def sound(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The document if it may be sent, else None: a document with a fault is never shown."""
    return doc if doc is not None and not D.validate(doc) else None
