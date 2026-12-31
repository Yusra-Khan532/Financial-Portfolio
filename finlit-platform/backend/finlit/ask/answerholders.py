"""Two answers on what shareholders get and who they are (ANSWER-PRESENTATION.md, 5.2): the dividends a company declared for each financial year,
and who owns it, with the part of the promoters' shares that is pledged. Both from FinLit's company report, as filed. Pure: tested
(tests/test_answer_holders.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answertopic

DIVIDENDS = re.compile(r"\bdividends?\b", re.I)
HOLDERS = re.compile(r"\bpromoters?(?:'s?)? (?:holding|stake|shareholding|share|ownership)\b|\bpledg\w*\b|\bshareholding\b|\bwho owns\b|\bownership\b|"
                     r"\b(?:fii|fpi|dii|foreign|institutional|retail) (?:holding|stake|ownership|investors?)\b", re.I)
_PLEDGE = re.compile(r"\bpledg", re.I)
_OTHER = re.compile(r"\b(?:results?|margins?|profits?|sales|revenue|debt|valu\w+|p/?e|growth|compare\w*|versus|vs|peers?|tax\w*|why|when|date|next|will|forecast|policy|strengths?|risks?|segments?|cash flows?|business)\b", re.I)
YEARS = 6
FEW = 0.05                         # a holding below this shows as zero: the row is left out


def asked(question: str) -> Optional[str]:
    """"dividends" or "holders" when the question is about that and nothing else, or None."""
    q = question or ""
    d, h = bool(DIVIDENDS.search(q)), bool(HOLDERS.search(q))
    return None if d == h or _OTHER.search(q) else "dividends" if d else "holders"


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _finish(kind: str, sym: str, name: str, doc: Any, verdict: str, scope: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
    held = [b for b in blocks if b]
    used = {i for b in held for i in D._cell_ids(b)} | set(D.refs(verdict)) | set(D.refs(scope))
    todo = list(used)
    while todo:                                            # what a figure is worked out from stays with it, all the way down
        new = [i for i in (doc.cells[todo.pop()].get("derived") or {}).get("inputs", []) if i not in used]
        used.update(new)
        todo += new
    cells = {k: c for k, c in doc.cells.items() if k in used}
    told = {c["source"] for c in cells.values()} | {b["source"] for b in held if b.get("source")}
    return D.with_sources({"v": D.VERSION, "type": kind, "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": cells, "blocks": [
        {"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *held, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in told]},
        {"kind": "followups", "items": [{"text": t} for t in follow]}]})


def _checked(paid: Mapping[str, Optional[float]], years: Sequence[Tuple[str, Any]], fin: Any, basis: str) -> Dict[str, Optional[float]]:
    """The parts of the profit that may be shown: only on a named basis, and none that is not the year's own dividend over its own profit a share
    where that is held on the same basis (a part taken from the dividend PAID in a year is the year before's)."""
    if basis not in ("consolidated", "standalone"):
        return {}
    f = fin if isinstance(fin, dict) else {}
    pl = (f.get("yearly") or {}).get("pl") or {}
    eps = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("eps") or [])) if (f.get("meta") or {}).get("statement") == basis else {}
    out = dict(paid)
    for p, dps in years:
        e, part = _num(eps.get(p)), paid.get(p)
        if part is not None and e is not None and (e <= 0 or abs(part - 100 * dps / e) > 0.3):
            out[p] = None
    return out


def _bent(doc: Any, who: Mapping[str, Any], basis: str, shown: Sequence[str], sym: str, name: str) -> str:
    """"FY25's profit held a one-off gain of Rs 15,016 crore from a business sold or separated, so the part paid out looks smaller than usual": for each
    year whose part of the profit is shown and whose profit a large one-off bent."""
    fin = who.get("fin") if isinstance(who.get("fin"), dict) else {}
    pl = (fin.get("yearly") or {}).get("pl") or {}                                                                    # type: ignore[union-attr]
    if (fin.get("meta") or {}).get("statement") != basis:                                                             # type: ignore[union-attr]
        return ""
    periods, out = [str(p) for p in pl.get("periods") or []], []
    for p in shown:
        for key, v in F.large(pl.get("rows") or {}, periods.index(p)) if p in periods else ():
            cid = doc.put(f"once.{p.lower()}", D.cell(abs(v), "inr_cr", p, doc.source(f"FinLit company report, yearly results, {name}", link=f"/stocks/{sym}#financials"), basis))
            what = "from a business sold or separated" if key == "discontinued_profit" else "before tax"
            word = "gain" if v > 0 else "loss" if key == "discontinued_profit" else "charge"
            out.append(f"{F.whose(p)} profit held a one-off {word} of {{{cid}}} {what}, so the part paid out looks {'smaller' if v > 0 else 'larger'} than usual.")
    return " ".join(out)


_GOOD = re.compile(r"\b(?:good|great|safe|reliable|best|worth|achh?[aie]|accha|sahi|badhiya)\b", re.I)


def _worked(paid: Mapping[str, Optional[float]], years: Sequence[Tuple[str, Any]], fin: Any, basis: str) -> Dict[str, float]:
    """{year: profit a share} for the years whose part of the profit is not held but can be worked out: the same basis, one year where the held
    part agrees with the working, and about the same number of shares as in that year (a split or a bonus would bend it)."""
    f = fin if isinstance(fin, dict) else {}
    pl = (f.get("yearly") or {}).get("pl") or {}
    rows, periods = pl.get("rows") or {}, [str(p) for p in pl.get("periods") or []]
    if basis not in ("consolidated", "standalone") or (f.get("meta") or {}).get("statement") != basis:
        return {}
    eps, np = dict(zip(periods, rows.get("eps") or [])), dict(zip(periods, rows.get("net_profit") or []))

    def shares(p: str) -> Optional[float]:
        e, n = _num(eps.get(p)), _num(np.get(p))
        return n / e if e and n and e > 0 and n > 0 else None
    dps = dict(years)
    sure = [p for p, _ in years if (paid.get(p) or 0) > 0 and shares(p) and abs((paid[p] or 0) - 100 * dps[p] / eps[p]) <= 0.3]
    if not sure:
        return {}
    base = shares(sure[-1]) or 0
    return {p: float(eps[p]) for p, _ in years if not (paid.get(p) or 0) > 0 and shares(p) and abs((shares(p) or 0) / base - 1) <= 0.1}


def _about(part: float) -> str:
    """"about a tenth": a part of a hundred in words, the nearest plain fraction."""
    if part > 100:
        return "more than all"
    if part < 4:
        return "very little"
    names = ((5, "about a twentieth"), (10, "about a tenth"), (20, "about a fifth"), (25, "about a quarter"), (33.3, "about a third"), (40, "about two fifths"), (50, "about half"), (60, "about three fifths"),
             (66.7, "about two thirds"), (75, "about three quarters"), (80, "about four fifths"), (90, "about nine tenths"), (100, "nearly all"))
    return min(names, key=lambda n: abs(n[0] - part))[1]


def _blank(who: Mapping[str, Any], year: str, newest: str) -> str:
    """What stands for a year's part of the profit that isn't here: another plan's only where the stored report has that year (who["paid_years"],
    answersend._kept); "not shown" where that could not be found out."""
    if not who.get("shut") or year == newest:
        return "not held"
    if "paid_years" not in who:
        return "Gold plan"
    years = who["paid_years"]
    return "not shown" if years is None else "Gold plan" if year in years else "not held"


def dividends(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """The dividend a share of each financial year, its change and the part of the profit it came to. None without two finished years."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    ev = who.get("events") if isinstance(who.get("events"), dict) else {}
    by = ev.get("dividendsByFY") if isinstance(ev.get("dividendsByFY"), dict) else {}                                 # type: ignore[union-attr]
    open_ = set(by.get("partial") or [])                                                                              # type: ignore[union-attr]
    got = [(str(p), _num(v)) for p, v in zip(by.get("periods") or [], by.get("dps") or [])]                          # type: ignore[union-attr]
    years = [(p, v) for p, v in got if v is not None and v > 0 and p not in open_ and re.fullmatch(r"FY\d{2}", p)][-YEARS:]
    if len(years) < 2:
        return None
    doc = F._Doc(sym)
    src = doc.source(f"FinLit company report, dividends, {name}, {years[0][0]} to {years[-1][0]}", link=f"/stocks/{sym}#dividends")
    ratios = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    latest, hist = (ratios.get("latest") or {}), (ratios.get("history") or {})                                       # type: ignore[union-attr]
    paid = {str(p): _num(v) for p, v in zip(hist.get("periods") or [], (hist.get("rows") or {}).get("dividend_payout") or [])}
    pay = latest.get("dividend_payout") or {}
    if pay.get("period") and _num(pay.get("value")) is not None:
        paid[str(pay["period"])] = _num(pay["value"])                                                                # the newest figure is the restated one
    basis = str((ratios.get("meta") or {}).get("statement") or "")                                                   # type: ignore[union-attr]
    paid = _checked(paid, years, who.get("fin"), basis)
    worked = _worked(paid, years, who.get("fin"), basis)
    rat = lambda: doc.source(f"FinLit company report, ratios, {name}", link=f"/stocks/{sym}#ratios")                 # noqa: E731
    for p, v in years:
        doc.put(f"d.{p.lower()}", D.cell(v, "inr", p, src))
    told = [p for p, _ in years if (paid.get(p) or 0) > 0 or p in worked]
    any_paid = len(told) * 2 >= len(years)                 # a column mostly empty says nothing: what is held then stands in the first line
    rows: List[Dict[str, Any]] = []
    newest_ = years[-1][0]
    for i, (p, v) in enumerate(years):
        before = years[i - 1] if i and int(years[i - 1][0][2:]) + 1 == int(p[2:]) else None                          # a year with no dividend on record is no base
        change: Dict[str, Any] = {"blank": "first year shown" if not i else "none declared the year before"}
        if before:
            change = {"cell": doc.put(f"g.{p.lower()}", D.derive("change", "this year's dividend against the year before's", [f"d.{p.lower()}", f"d.{before[0].lower()}"], doc.cells, "pct", p, signed=True))}
        row = {"year": {"text": p}, "dps": {"cell": f"d.{p.lower()}"}, "change": change}
        if any_paid:
            part = paid.get(p)
            if p in worked:
                e = f"e.{p.lower()}"
                doc.put(e, D.cell(worked[p], "inr", p, doc.source(f"FinLit company report, yearly results, {name}", link=f"/stocks/{sym}#financials"), basis))
                doc.put(f"p.{p.lower()}", D.derive("share", "the year's dividend divided by its profit a share", [f"d.{p.lower()}", e], doc.cells, "pct", p))
            row["payout"] = {"cell": f"p.{p.lower()}"} if p in worked else {"cell": doc.put(f"p.{p.lower()}", D.cell(round(part, 1), "pct", p, rat(), basis))} if part is not None and part > 0 else {"blank": _blank(who, p, newest_)}
        rows.append({"good": "none", "cells": row})
    newest = years[-1][0]
    if not any_paid and (paid.get(newest) or 0) > 0:
        doc.put(f"p.{newest.lower()}", D.cell(round(paid[newest], 1), "pct", newest, rat(), basis))                  # type: ignore[arg-type]
    columns = [{"key": "year", "label": "Year", "type": "text", "priority": 1}, {"key": "dps", "label": "Dividend a share", "type": "money", "priority": 1},
               {"key": "change", "label": "Change", "type": "percent", "priority": 1, "changeOf": "dps"}, *([{"key": "payout", "label": "Part of the profit", "type": "percent", "priority": 2}] if any_paid else [])]
    table = {"kind": "table", "title": f"Dividends declared, {years[0][0]} to {years[-1][0]}", "columns": columns, "rows": rows}
    bent = _bent(doc, who, basis, [p for p, _ in years if f"p.{p.lower()}" in doc.cells], sym, name) if any_paid else ""
    if bent:
        table["note"] = bent
    last, was = years[-1], years[-2]
    end = last[0].lower()
    gap = f"g.{end}" in doc.cells
    way = "the same as" if last[1] == was[1] else "up from" if last[1] > was[1] else "down from"                     # type: ignore[operator]
    verdict = f"{name} declared dividends of {{d.{end}}} a share for {last[0]}, {way} {{d.{was[0].lower()}}} for {was[0]}."
    if f"p.{end}" in doc.cells:
        verdict += f" That was {{p.{end}}} of its profit for the year."
    points: List[Dict[str, Any]] = []
    if f"p.{end}" in doc.cells:
        part = float(doc.cells[f"p.{end}"]["value"])
        points.append({"claim": f"It pays out {_about(part)} of its profit" + (" and keeps the rest." if part < 95 else "."), "meaning": "What a company keeps can go into the business or repay debt; what it pays out goes to its shareholders."
                       if part <= 100 else "The part above its profit comes from what it had kept in earlier years."})
    whole = all(int(b[0][2:]) - int(a[0][2:]) == 1 for a, b in zip(years, years[1:]))
    if whole and len(years) >= 3:
        ups = sum(1 for a, b in zip(years, years[1:]) if b[1] > a[1])                                                # type: ignore[operator]
        downs = sum(1 for a, b in zip(years, years[1:]) if b[1] < a[1])                                              # type: ignore[operator]
        n = len(years) - 1
        points.append({"claim": "The dividend rose every year shown." if ups == n else "The dividend fell every year shown." if downs == n else
                       f"The dividend rose in {F_N[ups]} of the {F_N[n]} years after {years[0][0]} and fell in {F_N[downs]}.",
                       "meaning": f"It went from {{d.{years[0][0].lower()}}} a share for {years[0][0]} to {{d.{end}}} for {last[0]}."})
    special = [a for a in ev.get("actions") or [] if isinstance(a, dict) and a.get("type") == "special_dividend" and a.get("forFY") in dict(years) and _num(a.get("adjustedAmount"))]          # type: ignore[union-attr]
    if special:
        a = special[0]
        cid = doc.put("special", D.cell(_num(a["adjustedAmount"]), "inr", str(a["forFY"]), src))
        points.append({"claim": f"The figure for {a['forFY']} includes a special dividend of {{{cid}}} a share.", "meaning": "A special dividend is a one-time payment, so a lower figure the year after need not mean the usual dividend was cut."})
    y = latest.get("dividend_yield") or {}
    if _num(y.get("value")) and y.get("period"):
        stock = who.get("stock") or {}
        same = (stock.get("meta") or {}).get("generatedAt") == (ratios.get("meta") or {}).get("generatedAt")         # type: ignore[union-attr]
        on = D.day(str((stock.get("quote") or {}).get("asOf") or "")[:10]) if same else ""
        at = f"At the share price of {on}," if on else "At its latest share price,"
        doc.put("yield", D.cell(round(float(y["value"]), 2), "pct2", "last 12 months" if y["period"] == "TTM" else str(y["period"]), rat()))
        points.append({"claim": f"{at} the last 12 months' dividends come to {{yield}} of the price.", "meaning": "This is the dividend yield. It falls when the share price rises, even if the dividend stays the same."})
        if re.search(r"\byield\b", question or "", re.I):     # asked for: the figure stands in the first line, and is not told again below
            points.pop()
            verdict = f"{F.whose(name)} dividend yield is {{yield}}: the last 12 months' dividends against {f'the share price of {on}' if on else 'its latest share price'}. For {last[0]} it declared {{d.{end}}} a share, {way} {{d.{was[0].lower()}}} for {was[0]}" + (f", {{p.{end}}} of its profit." if f"p.{end}" in doc.cells else ".")
    if _GOOD.search(question or ""):                       # "is it a good dividend share?": what that rests on, from what is held; never a yes or a no
        facts = [f"it declared one for every year from {years[0][0]} to {last[0]}" if whole else f"it declared one for {F_N.get(len(years), str(len(years)))} of the years held",
                 "the last 12 months' came to {yield} of the price" if "yield" in doc.cells else "", f"{last[0]}'s took {{p.{end}}} of the year's profit" if f"p.{end}" in doc.cells else ""]
        cuts = sum(1 for a, b in zip(years, years[1:]) if b[1] < a[1])                                                # type: ignore[operator]
        facts.append(("it was never cut" if not cuts else f"it was cut {({1: 'once', 2: 'twice'}).get(cuts, F_N.get(cuts, str(cuts)) + ' times')}") if whole else "")
        held_ = [f for f in facts if f]
        verdict = f"What decides it for {short}'s dividend: {', '.join(held_[:-1])}, and {held_[-1]}."
        if whole and re.search(r"\bhistory\b|\brecord\b|\bitihas\b", question or "", re.I):          # the history was asked first, and is told first
            a, b = years[0], last
            cut = [y[0] for x, y in zip(years, years[1:]) if y[1] < x[1]]                                         # type: ignore[operator]
            how = "never cut" if not cut else f"cut once, for {cut[0]}" if len(cut) == 1 else f"cut {({2: 'twice'}).get(len(cut), F_N.get(len(cut), str(len(cut))) + ' times')}"
            went_ = "the same as" if a[1] == b[1] else "up from" if b[1] > a[1] else "down from"                      # type: ignore[operator]
            took = f"{F.whose(b[0])} took {{p.{end}}} of the year's profit" if f"p.{end}" in doc.cells else ""
            came = "the last 12 months' come to {yield} of the price" if "yield" in doc.cells else ""
            tail = f"{took}, and {came}" if took and came else took or came
            verdict = f"{name} declared a dividend for every year from {a[0]} to {b[0]}: {{d.{end}}} a share for {b[0]}, {went_} {{d.{a[0].lower()}}} for {a[0]}, {how}." + (f" {tail[0].upper()}{tail[1:]}." if tail else "")
            for p in points:                               # both ends are in line one: not told again below
                if str(p.get("meaning")).startswith("It went from "):
                    p.pop("meaning")
    now = next(((p, v) for p, v in got if p in open_ and v), None)
    if now:
        doc.put("d.open", D.cell(now[1], "inr", f"{now[0]}, so far", src))
        points.append({"claim": f"For {now[0]}, which has not ended, it has declared {{d.open}} a share so far.", "meaning": "More may follow, so it is not set beside the finished years."})
    chart = {"kind": "chart", "form": "bar", "title": F.ran(f"{F.whose(short)} dividend a share", years[0][1], years[-1][1], f"{{d.{years[0][0].lower()}}}", f"{{d.{years[-1][0].lower()}}}", f", {years[0][0]} to {years[-1][0]}"), "unit": "inr", "x": [p for p, _ in years], "series": [{"name": "Dividend a share", "values": [v for _, v in years]}], "source": src} if whole and len(years) >= 3 else None
    whose = {"consolidated": " The part of the profit is of the whole group's (consolidated).", "standalone": " The part of the profit is of the company's own, without its subsidiaries (standalone)."}
    scope = "Dividends are counted for the year they were declared for, adjusted for later splits and bonuses" + ("." if gap or whole else "; a year not shown has no dividend on record.") + (whose[basis] if f"p.{end}" in doc.cells else "")
    return _finish("measure", sym, name, doc, verdict, scope, [table, chart, {"kind": "points", "title": "What stands out", "items": points[:5]} if len(points) >= 2 else None,
                   {"kind": "nothold", "text": ("This is not advice, and FinLit doesn't call a share good or bad. " if _GOOD.search(question or "") else "") + "Past dividends don't promise the next one: the board decides each time, from that year's profit and plans."}],
                   (f"How were {F.whose(short)} latest results?", f"How has {short} changed over the last five years?", "What is dividend yield?"))


F_N = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
NAMED = {"promoters": "Promoters", "fii": "Foreign institutions", "dii": "Indian institutions", "public": "Retail and others", "government": "Government", "others": "Other holders"}


def from_series(own: Any, broke: bool = False) -> Optional[Dict[str, Any]]:
    """The ownership record's table made from the shareholding pattern itself (/ownership), where the record (/ownership-insights) isn't there:
    each holder's part in the newest quarter and its change on the same quarter a year before. What is pledged isn't in that pattern; `broke`: the
    record could not be read, so nothing is said of it being held or not. None without a newest quarter."""
    d = own if isinstance(own, dict) else {}
    periods, series = [str(p) for p in d.get("periods") or []], d.get("series") if isinstance(d.get("series"), dict) else {}
    if not periods or not series:
        return None
    now = periods[-1]
    ago = f"{now[:3]} {int(now[-4:]) - 1}" if re.fullmatch(r"[A-Z][a-z]{2} \d{4}", now) else ""
    at = periods.index(ago) if ago in periods else None
    table = []
    for k in NAMED:
        vals = series.get(k) or []                                                                                   # type: ignore[union-attr]
        v = _num(vals[-1]) if len(vals) == len(periods) else None
        if v is not None:
            was = _num(vals[at]) if at is not None else None
            table.append({"key": k, "now": v, "change_1y": round(v - was, 2) if was is not None else None})
    return {"as_of": now, "facts": {"as_of": now, "compared_with": ago if at is not None else "", **({"pledge_unread": True} if broke else {})}, "table": table} if table else None


def holders(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """Who owns the company now and a year ago, and what part of the promoters' shares is pledged. A pledge that is not held is said."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    data = who.get("insights") if isinstance(who.get("insights"), dict) else {}
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}                                         # type: ignore[union-attr]
    now, ago = str(data.get("as_of") or ""), str(facts.get("compared_with") or "")                                   # type: ignore[union-attr]
    held = [r for r in data.get("table") or [] if isinstance(r, dict) and r.get("key") in NAMED and _num(r.get("now")) is not None]          # type: ignore[union-attr]
    if not re.fullmatch(r"[A-Z][a-z]{2} \d{4}", now) or not any(r["key"] == "promoters" for r in held) and len(held) < 2:
        return None
    year = ago[:3] == now[:3] and ago[-4:].isdigit() and int(now[-4:]) - int(ago[-4:]) == 1                          # the same quarter a year before
    doc = F._Doc(sym)
    src = doc.source(f"FinLit company report, ownership, {name}, {now}", link=f"/stocks/{sym}#ownership")
    rows: List[Dict[str, Any]] = []
    big: List[Any] = []
    for r in sorted(held, key=lambda r: -float(r["now"])):
        k, v, c = r["key"], round(float(r["now"]), 2), _num(r.get("change_1y")) if year else None
        if v < FEW:
            continue
        doc.put(f"{k}.now", D.cell(v, "pct2", now, src))
        row = {"who": {"text": NAMED[k]}, "now": {"cell": f"{k}.now"}}
        if year:
            row["then"] = {"cell": doc.put(f"{k}.then", D.cell(round(v - c, 2), "pct2", ago, src))} if c is not None else {"blank": "not held"}
            row["change"] = {"cell": doc.put(f"{k}.chg", D.derive("difference", "the holding now less the holding a year earlier", [f"{k}.now", f"{k}.then"], doc.cells, "pts2", now, signed=True))} if c is not None else {"blank": "not held"}
            if c is not None:
                big.append((abs(c), k, c))
        rows.append({"good": "none", "cells": row})
    if len(rows) < 2:
        return None
    table = {"kind": "table", "title": f"Who owns {short}, {now}", "columns": [{"key": "who", "label": "Holder", "type": "text", "priority": 1}, {"key": "now", "label": now, "type": "percent", "priority": 1}, *(
        [{"key": "then", "label": ago, "type": "percent", "priority": 2}, {"key": "change", "label": "Change, points", "type": "percent", "priority": 1, "changeOf": "now"}] if year else [])], "rows": rows}
    pl = _num(facts.get("promoter_pledged_pct"))                                                                     # type: ignore[union-attr]
    pledge, own = bool(_PLEDGE.search(question)), "promoters.now" in doc.cells
    points: List[Dict[str, Any]] = []
    if not own:
        first = f"{name} has no promoters: its largest group of holders is {rows[0]['cells']['who']['text'].lower()}, with {{{rows[0]['cells']['now']['cell']}}} of the shares."
        pl = None
    else:
        moved = f", {'up' if doc.cells['promoters.chg']['value'] > 0 else 'down'} from {{promoters.then}} a year earlier" if doc.cells.get("promoters.chg", {}).get("value") else ", the same as a year earlier" if "promoters.chg" in doc.cells else ""
        stake = f"{F.whose(name)} promoters hold {{promoters.now}} of its shares{moved}."
        if pl is None:
            said = "FinLit couldn't read how much of that is pledged just now." if facts.get("pledge_unread") else "FinLit doesn't hold how much of that is pledged."          # type: ignore[union-attr]
        elif pl == 0:
            said = "None of those shares are pledged for loans."
        else:
            doc.put("pledged", D.cell(round(pl, 2), "pct2", now, src))
            said = "They have pledged {pledged} of those shares for loans."
        first = f"{stake} {said}"
        if pl:
            points.append({"claim": "Of the promoters' own shares, {pledged} stand as security for loans.", "meaning": "If the share price falls a long way, the lender can ask for more security or sell those shares."})
        if pledge and pl is not None and not pl:
            points.append({"claim": "No promoter share is pledged as security for a loan.", "meaning": "Where shares are pledged, a lender may sell them if the price falls a long way."})
    said_of = {"fii": "Foreign institutions", "dii": "Indian institutions", "public": "Retail and other holders"}
    for size, k, c in sorted(big, reverse=True):
        if k in said_of and size >= 0.5 and len(points) < 4:
            points.append({"claim": f"{said_of[k]} hold {'more' if c > 0 else 'less'} than a year ago: {{{k}.now}} of the shares, against {{{k}.then}}.", **({} if any("not why it changed" in p.get("meaning", "") for p in points) else {"meaning": "The filing shows the holding at the quarter's end, not why it changed."})})
    scope = f"From its shareholding filing for the quarter to {now}" + (f", beside {ago}." if year else ".")
    moved = answertopic.refiled(who.get("ownership")) if year else ""
    if moved:
        scope += f" The {moved} filing put some holders under other heads, so the changes are not fully like for like."
    return _finish("measure", sym, name, doc, first, scope, [table, {"kind": "points", "title": "What stands out", "items": points} if len(points) >= 2 else None],
                   (f"What dividends has {short} paid?", f"How were {F.whose(short)} latest results?", f"What are {F.whose(short)} strengths and risks?"))
