"""The companies of one industry in order (ANSWER-PRESENTATION.md, 5.2): "the five largest private banks by market value and how their latest results
compare", "which IT companies grew sales fastest in the latest quarter". The rows are FinLit's results page, read as the member; a company whose
quarter is not in yet stands in the list with its figures blank, and nothing is claimed over it. Pure: tested (tests/test_answer_rank.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import companyblock as B
from . import kpitable

AMONG = 20                        # a ranking by growth or margin is made among the largest: a tiny company's jump says little
MOST = 10
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 20: "twenty"}
_SIZE = re.compile(r"\b(?:(?:top|largest|biggest) (?:(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\b)?|(two|three|four|five|six|seven|eight|nine|ten|\d{1,2}) (?:largest|biggest)\b)", re.I)
_RESULTS = re.compile(r"\bresults?\b|\bprofits?\b|\bearnings?\b|\bquarter\b|\bperform\w*\b", re.I)
_MOST = re.compile(r"\b(?:fastest|highest|most|best|strongest|largest|biggest)\b", re.I)
_BY = (("profitYoY", re.compile(r"\b(?:profits?|earnings?)\b[^?]{0,20}\b(?:grow\w*|grew|rose|rise)|\b(?:grew|growth|grow)\b[^?]{0,20}\b(?:profits?|earnings?)\b", re.I)),
       ("revenueYoY", re.compile(r"\b(?:sales|revenues?)\b[^?]{0,20}\b(?:grow\w*|grew|rose|rise)|\b(?:grew|growth|grow)\b[^?]{0,20}\b(?:sales|revenues?)\b", re.I)),
       ("opm", re.compile(r"\boperating margins?\b", re.I)))
_OTHER = re.compile(r"\b(?:why|should|buy|sell|invest|will|would|next|forecast|predict\w*|expect\w*|outlook|target|npas?|asset quality|dividends?|debt|years?|annual|"
                    r"valu(?:ed|ation)s?|p/?e|roe|roce|deposits?|loans?|market share|shares? (?:price|return))\b", re.I)
LENDERS = ("Private Sector Bank", "Public Sector Bank", "Banks", "Housing Finance Company", "Non Banking Financial Company (NBFC)")
INSURERS = ("Life Insurance", "General Insurance")
# a ratio each company's own page holds, asked beside the results: (key, how a question names it, only for lenders (True), only for others (False), for all (None))
ALSO = (("roe", re.compile(r"\broe\b|\breturn on equity\b", re.I), None), ("gnpa", re.compile(r"\bgross npas?\b|\bgnpa\b", re.I), True), ("roce", re.compile(r"\broce\b", re.I), False))
_ANY_ALSO = re.compile("|".join(rx.pattern for _, rx, _ in ALSO), re.I)
ALSO_NAMES = {"roe": "Return on equity (ROE)", "roce": "Return on capital (ROCE)", "gnpa": "Gross NPA"}


def asked(question: str) -> Optional[Dict[str, Any]]:
    """{level, nse, label, n, by} for a list this can make, or None: another measure, a reason, a view, or no group FinLit classifies."""
    q = " ".join((question or "").split())
    group = kpitable.group_of(q)
    if group is None:
        return None
    level, nse, label = group[:3]
    also = [k for k, rx, who in ALSO if rx.search(q) and (who is None or who == (nse in LENDERS))]
    if any(rx.search(q) for k, rx, _ in ALSO if k not in also) or _OTHER.search(_ANY_ALSO.sub(" ", q) if also else q):
        return None
    if also:                                               # "the five largest private banks with their net profit, ROE and gross NPA": by size, never by the ratio
        m = _SIZE.search(q)
        said = next((g for g in m.groups() if g), "") if m else ""
        many = int(said) if said.isdigit() else next((k for k, w in WORDS.items() if w == said.lower()), 5)
        return {"level": level, "nse": nse, "label": label, "n": min(max(many, 2), MOST), "by": "marketCap", "also": also[:2]} if m and not re.search(r"\b(?:highest|lowest|best|rank)\b", q, re.I) else None
    by = next((k for k, rx in _BY if rx.search(q)), None)
    m = _SIZE.search(q)
    said = next((g for g in m.groups() if g), "") if m else ""
    n = int(said) if said.isdigit() else next((k for k, w in WORDS.items() if w == said.lower()), 5)
    if by is not None and _MOST.search(q) and not (m and re.search(r"\bby (?:market|size)", q, re.I)):
        if by == "opm" and nse in LENDERS + INSURERS:
            return None
        return {"level": level, "nse": nse, "label": label, "n": min(max(n, 2), MOST), "by": by}
    return {"level": level, "nse": nse, "label": label, "n": min(max(n, 2), MOST), "by": "marketCap"} if m and _RESULTS.search(q) else None


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _name(r: Mapping[str, Any]) -> str:
    name = " ".join(str(r.get("name") or r["symbol"]).split())
    for end in (" Limited", " Ltd.", " Ltd", " (India)"):
        name = name.removesuffix(end)
    return name


def _filed(registry: Any, end: str) -> Optional[Dict[str, Any]]:
    """The lender's gross NPA as filed for this quarter, or None."""
    held = (((registry or {}).get("company") or {}).get("kpis") or {}).get("gnpa") if isinstance(registry, dict) else None
    return next((c for c in B._filed(held, str((registry or {}).get("symbol") or ""), "gnpa") if str(c.get("periodEnd"))[:10] == end), None)


def rank(ask: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], end: str, more: Optional[Mapping[str, Mapping[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The document from the group's rows of one quarter (`end`, its last day); None with fewer than two results in."""
    by, label, nse = ask["by"], ask["label"], ask["nse"]
    held = sorted((r for r in rows if (_num(r.get("marketCap")) or 0) > 0 and str(r.get("periodEnd"))[:10] == end), key=lambda r: -float(r["marketCap"]))
    group = f"the {WORDS[AMONG]} largest {label}" if len(held) > AMONG else f"the {label} in FinLit"
    if by != "marketCap":
        held = sorted((r for r in held[:AMONG] if _num(r.get(by)) is not None), key=lambda r: -float(r[by]))
    held = held[:ask["n"]]
    names = {r["symbol"]: _name(r) for r in held}
    known = [r for r in held if _num(r.get("netProfit")) is not None]
    if len(known) < 2 or len(set(names.values())) != len(names) or not D.day(end):
        return None
    when = f"{D.MONTHS[int(end[5:7]) - 1]} {end[:4]} quarter"
    doc = F._Doc("")
    src = doc.source(f"FinLit results page, {when}", link="/results/quarter")
    lender = nse in LENDERS + INSURERS
    fields = [("netProfit", "np", "inr_cr", "Net profit"), ("profitYoY", "npg", "pct", "Change on a year earlier")]
    fields += [] if lender else [("revenueYoY", "revg", "pct", "Sales, change"), ("opm", "opm", "pct", "Operating margin")]
    if by == "marketCap" or lender:
        fields = [("marketCap", "cap", "inr_cr", "Market value"), *fields][:4]
    also = list(ask.get("also") or [])
    if also:
        fields = [("netProfit", "np", "inr_cr", "Net profit"), ("profitYoY", "npg", "pct", "Change on a year earlier")]
    table_rows = []
    for r in held:
        cells: Dict[str, Any] = {"name": {"text": names[r["symbol"]]}}
        sid = re.sub(r"[^a-z0-9]", "", r["symbol"].lower())
        sid = sid if sid[:1].isalpha() else "s" + sid
        for f, k, unit, _ in fields:
            v = _num(r.get(f))
            if v is None:
                cells[k] = {"blank": "not read yet" if r not in known else "no fair change: a loss or no figure a year earlier" if f.endswith("YoY") else "not held"}
            else:
                cells[k] = {"cell": doc.put(f"{sid}.{k}", D.cell(v, unit, "latest on FinLit" if k == "cap" else when, src, signed=k in ("npg", "revg"), loss=k == "np"))}
        for k in also:
            cells[k] = _ratio(doc, k, sid, r["symbol"], names[r["symbol"]], (more or {}).get(r["symbol"]) or {}, when, end)
        table_rows.append({"good": "none", "cells": cells})

    def ref(r: Mapping[str, Any], k: str) -> str:
        i = re.sub(r"[^a-z0-9]", "", r["symbol"].lower())
        cid = f"{i if i[:1].isalpha() else 's' + i}.{k}"
        if k in ("npg", "revg"):                           # a change is told by its size, with its direction in the words
            return f"{{{doc.put(cid + 's', D.derive('size', 'the size of the change', [cid], doc.cells, 'pct', when))}}}"
        return f"{{{cid}}}"
    many = WORDS.get(len(held), str(len(held)))
    rest = [names[r["symbol"]] for r in held if r not in known]
    some = f" That is over the {WORDS.get(len(known), str(len(known)))} whose {when} FinLit has read; {_join([F.whose(n) for n in rest])} {'is' if len(rest) == 1 else 'are'} not in yet." if rest else ""
    top = max(known, key=lambda r: float(r["netProfit"]))
    grew = [r for r in known if _num(r.get("profitYoY")) is not None]
    fast = max(grew, key=lambda r: float(r["profitYoY"])) if grew else None
    if by != "marketCap":
        lead, k, what = held[0], {"profitYoY": "npg", "revenueYoY": "revg", "opm": "opm"}[by], {"profitYoY": "net profit", "revenueYoY": "sales", "opm": "operating margin"}[by]
        verb = f"had the highest operating margin, {ref(lead, k)}" if by == "opm" else (f"grew {what} the most, by" if float(lead[by]) > 0 else f"had the smallest fall in {what},") + f" {ref(lead, k)}"
        verdict = f"{names[lead['symbol']]} {verb}, in the {when}" + (f"; {names[held[1]['symbol']]} came next with {ref(held[1], k)}." if len(held) > 1 and (by == "opm" or float(held[1][by]) > 0) else ".")
        verdict = f"Among {group}, {verdict}"
    elif fast is not None and float(fast["profitYoY"]) > 0 and fast is not top:
        verdict = f"{names[top['symbol']]} earned the most of the {many} largest {label}, {ref(top, 'np')}, and {F.whose(names[fast['symbol']])} profit grew the fastest, by {ref(fast, 'npg')}.{some}"
    else:
        verdict = f"{names[top['symbol']]} earned the most of the {many} largest {label}, {ref(top, 'np')}" + (f", and its profit also grew the fastest, by {ref(top, 'npg')}." if fast is top and float(top["profitYoY"]) > 0 else ".") + some
    fell = [r for r in grew if float(r["profitYoY"]) < 0]
    rose = [r for r in grew if float(r["profitYoY"]) > 0]
    points: List[Dict[str, Any]] = []
    if by == "marketCap" and top is not known[0]:
        points.append({"claim": f"{names[known[0]['symbol']]} is the largest by market value, but {names[top['symbol']]} earns more.", "meaning": f"Net profit was {ref(known[0], 'np')} at {names[known[0]['symbol']]}. A market value also holds what buyers expect of later years."})
    if len(grew) >= 2 and (fell or by != "marketCap"):
        points.append({"claim": f"Net profit rose at {_join([names[r['symbol']] for r in rose])}." if rose and not fell else f"Net profit fell at {_join([names[r['symbol']] for r in fell])}." if fell else "Net profit was the same as a year earlier at each.",
                       "meaning": "Each change is against the same quarter a year earlier." + (f" It rose at {_join([names[r['symbol']] for r in rose])}." if rose and fell else "")})
    for k in also:
        got = [(names[r["symbol"]], t["cells"][k]["cell"]) for r, t in zip(held, table_rows, strict=True) if t["cells"][k].get("cell")]
        if len(got) >= 2:
            top_, low_ = max(got, key=lambda g: doc.cells[g[1]]["value"]), min(got, key=lambda g: doc.cells[g[1]]["value"])
            if doc.cells[top_[1]]["value"] == doc.cells[low_[1]]["value"]:
                continue
            points.append({"claim": f"{low_[0]} has the lowest share of bad loans, {{{low_[1]}}}.", "meaning": f"The highest is {F.whose(top_[0])}, {{{top_[1]}}}. Gross NPA is the part of all loans on which payments have stopped."} if k == "gnpa" else
                          {"claim": f"{top_[0]} earned the most on its shareholders' money: {{{top_[1]}}}." if k == "roe" else f"{top_[0]} earned the most on its capital: {{{top_[1]}}}.", "meaning": f"{low_[0]} earned the least, {{{low_[1]}}}, over the same 12 months."})
    losses = [r for r in known if float(r["netProfit"]) < 0]
    if losses:
        points.append({"claim": f"{_join([names[r['symbol']] for r in losses])} made a net loss.", "meaning": "A loss stands in the table with its size; no change in percent is worked out from it."})
    if by == "marketCap" and len(known) >= 2 and len(points) < 4:
        points.append({"claim": "The order is by market value.", "meaning": "That is what all of a company's shares are worth at the present price. It says how large each company is on the stock market, not how good its results were."})
    elif by != "marketCap":
        points.append({"claim": f"The order is among {group}{' by market value' if len(rows) > AMONG else ''}.", "meaning": "One with no figure yet, or with a loss a year earlier, is left out. A very small company can jump or fall by a large percentage from a small base."})
    chart_of, unit, title = ("np", "inr_cr", f"Net profit, {when}") if by in ("marketCap", "opm") else ({"profitYoY": "npg", "revenueYoY": "revg"}[by], "pct", f"Change in {'net profit' if by == 'profitYoY' else 'sales'} on a year earlier, {when}")
    field = {"np": "netProfit", "npg": "profitYoY", "revg": "revenueYoY"}[chart_of]
    drawn = [r for r in known if _num(r.get(field)) is not None]
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": f"{label[0].upper() + label[1:]} as the NSE classifies them; results for the {when}, as filed."},
                                    {"kind": "table", "title": f"The {many} largest {label}" if by == "marketCap" else f"{label[0].upper() + label[1:]}, highest first", "columns": [
                                        {"key": "name", "label": "Company", "type": "text", "priority": 1}, *({"key": k, "label": lab, "type": "money" if u == "inr_cr" else "percent", "priority": 1 if k in ("np", "npg") else 2} for _, k, u, lab in fields), *({"key": k, "label": ALSO_NAMES[k], "type": "percent", "priority": 1} for k in also)], "rows": table_rows}]
    if len(drawn) >= 3:
        best = max(drawn, key=lambda r: float(r[field]))
        finding = f"{names[best['symbol']]} had the highest net profit, {when}" if chart_of == "np" else \
            f"{F.whose(names[best['symbol']])} {'net profit' if chart_of == 'npg' else 'sales'} {'grew the most' if float(best[field]) > 0 else 'fell the least'} on a year earlier, {when}"
        blocks.append({"kind": "chart", "form": "bar", "title": finding, "unit": unit, "x": [names[r["symbol"]] for r in drawn], "series": [{"name": title.split(",")[0], "values": [float(r[field]) for r in drawn]}], "source": src})
    if len(points) >= 2:
        blocks.append({"kind": "points", "title": "What stands out", "items": points[:4]})
    if rest:
        blocks.append({"kind": "nothold", "text": f"FinLit hasn't read {_join([F.whose(n) for n in rest])} figures for this quarter yet, so the lines above leave {'it' if len(rest) == 1 else 'them'} out. The results filing on the exchange has them once declared."})
    used = {i for b in blocks for i in D._cell_ids(b)}
    used |= {i for u in used for i in (doc.cells[u].get("derived") or {}).get("inputs", [])}
    blocks += [{"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": f"How were {F.whose(names[r['symbol']])} latest results?"} for r in known[:2]] + [{"text": f"Compare {names[known[0]['symbol']]} and {names[known[1]['symbol']]}"}]}]
    return D.with_sources({"v": D.VERSION, "type": "ranking", "subject": {"kind": "market", "id": re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-"), "name": label[0].upper() + label[1:]}, "private": False,
                           "cells": {k: c for k, c in doc.cells.items() if k in used}, "blocks": blocks, "links": {names[r["symbol"]]: f"/stocks/{r['symbol']}" for r in held}})


def _ratio(doc: Any, k: str, sid: str, sym: str, name: str, held: Mapping[str, Any], when: str, end: str) -> Dict[str, Any]:
    """One company's ratio as a table cell: its return over the last 12 months, or its gross NPA as filed for the quarter."""
    if k == "gnpa":
        c = _filed(held.get("registry"), end)
        if c is None or not str(c["valueText"]).rstrip().endswith("%"):
            return {"blank": "not read by FinLit yet"}
        d = c.get("document") or {}
        s = doc.source(f"{name}: {d.get('title') or d.get('kind') or 'company filing'}", date=str(d.get("filed") or "")[:10], page=d.get("page"), link=d.get("link") or f"/stocks/{sym}#financials")
        return {"cell": doc.put(f"{sid}.{k}", D.cell(float(c["value"]), "pct2", when, s))}
    r = held.get("ratios") if isinstance(held.get("ratios"), dict) else {}
    v = (r.get("latest") or {}).get(k) or {}                                                                         # type: ignore[union-attr]
    if _num(v.get("value")) is None or v.get("period") != "TTM":
        return {"blank": "not held"}
    s = doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")
    basis = (r.get("meta") or {}).get("statement")                                                                   # type: ignore[union-attr]
    return {"cell": doc.put(f"{sid}.{k}", D.cell(round(float(v["value"]), 1), "pct", "last 12 months", s, basis if basis in D.BASES else None))}


def _join(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else ""


async def read(gw: Any, pool: Any, ask: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], str]:
    """The group's rows of the newest quarter, largest first, and that quarter's last day; ([], "") when the plan does not open them or a read failed."""
    col = {"industry": "industry", "basic_industry": "basic_industry", "sector": "sector"}.get(ask["level"])
    if pool is None or col is None:
        return [], ""
    async with pool.acquire() as conn:
        got = await conn.fetch(f"SELECT symbol, macro_sector FROM company_classification WHERE {col} = $1", ask["nse"])          # nosec B608 - col is one of three fixed names
    members, macros = {str(r["symbol"]).upper() for r in got}, {r["macro_sector"] for r in got if r["macro_sector"]}
    if not members or len(macros) != 1:
        return [], ""
    want, rows = max(ask["n"], AMONG if ask["by"] != "marketCap" else 0), []                                                    # type: ignore[var-annotated]
    end = ""
    for page in range(5):
        body = await gw.json("/api/results/quarter", {"sector": next(iter(macros)), "sort": "marketCap", "dir": "desc", "limit": 100, "offset": page * 100}, subject="The results this quarter")
        if not isinstance(body, dict) or body.get("locked"):
            return [], ""
        got_rows = body.get("rows") or []
        rows += [r for r in got_rows if str(r.get("symbol") or "").upper() in members]
        end = end or next((str(r.get("periodEnd"))[:10] for r in got_rows if r.get("periodEnd")), "")
        if len(got_rows) < 100 or len(rows) >= want:
            break
    return rows, end
