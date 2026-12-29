"""Fills the answer document for a question that asks for a decision ("should I buy X", "is X a good buy", "X target price"): FinLit describes and
never advises, so the answer gives what a reader would weigh: in one line what the company is best at, what its price counts on and the main point
against it; then both sides in its own figures and its reports' words, what is paid beside its peers, what the decision depends on, and what the
next results will show. That the choice is the reader's is said last (the coordinator's order, 27 Dec 2026).

No line says buy, sell, hold, cheap or expensive, and no price ahead is given. On the base of ask/answerabout.py. Pure: tested
(tests/test_answer_advice.py)."""
from __future__ import annotations

import re
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerabout as A
from . import answerdoc as D
from . import answerfill as F
from . import answerreport as R
from . import companywords as W
from .advice import advice_intent

_AHEAD = frozenset({"target", "direction", "where_price", "prediction"})        # advice.RULES that ask where a price will go
RATIOS = {"pe": ("P/E", "The share price against a year's profit: a higher number means more is paid for each rupee of it."),
          "pb": ("P/B", "The share price against the assets behind each share."),
          "roce": ("Return on capital (ROCE)", "The yearly profit made on the money put into the business."),
          "roe": ("Return on equity (ROE)", "The yearly profit made on the shareholders' money."),
          "debt_to_equity": ("Debt against equity", "What is borrowed for each rupee of the owners' money.")}


def _history(who: Dict[str, Any]) -> Any:
    """(lowest, highest, "FY22 to FY26", middle) of the P/E of the years held, loss years left out; None with fewer than three. The member's own plan has
    decided before this whether the years are in the ratios at all."""
    held = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    vh = held.get("valuationHistory") if isinstance(held.get("valuationHistory"), dict) else {}          # type: ignore[union-attr]
    got = zip(vh.get("periods") or [], (vh.get("rows") or {}).get("pe") or [])                             # type: ignore[union-attr]
    vals = [(str(p), round(float(v), 1)) for p, v in got if p and isinstance(v, (int, float)) and v > 0]
    return (min(v for _, v in vals), max(v for _, v in vals), f"{vals[0][0]} to {vals[-1][0]}", round(median(v for _, v in vals), 1)) if len(vals) >= 3 else None


_GUIDED = re.compile(r"\b(?:cut|lowered|trimmed) its\b.{0,40}\bguidance\b", re.I)          # the company itself now expects less
MOST = 3                            # points on each side
_LEAD = re.compile(r"\b(?:largest|highest|steadiest|biggest)\b", re.I)
_UP = re.compile(r"\b(?:rose|grew|jumped|widened|above the median|won record|moving to trial production|expects)\b", re.I)
_DOWN = re.compile(r"\b(?:fell|slipped|narrowed|lowest|loss(?:es)?|below the median|ended|exposed|thin|moderated|did not repeat|smaller|weaker|lost|hits|cut|owes?|negative|dues|weighs?|went from|declin\w+|dropped)\b", re.I)
_MIXED = re.compile(r"\b(?:before reporting|to a (?:margin|profit)|not exposed|less exposed|while|although|though|but)\b", re.I)          # it speaks for both sides, or for neither
_VAGUE = re.compile(r"\bamong the \w+ (?:largest )?companies\b|\bthis industry|\bthe (?:sector|industry|group)'s\b|\bthe data\b|\bsources?\b|\bthe report\b|\bFinLit\b|\bby value\b|\bin the (?:sector|group|industry)\b|\bof the \d+\b|\bby contrast\b|\bthe other way\b|\bits own ratio\b|\bone of its\b|s' (?:held|stayed|moved|ran|was|were)\b", re.I)


def _against(x: Any, key: str, main: str, ago: str) -> str:
    """"against 21.6% a year earlier", or "the same as a year earlier" when the two show as one figure."""
    return f"the same as {ago}" if D.show(x.v(key), "pct") == D.show(x.v(key, main), "pct") else f"against {x.c(key, main)} {ago}"


class _Point:
    """One thing that stands for the company, or against it: how much it matters, the sentence, and the same in a clause for the first line."""

    def __init__(self, good: bool, weight: float, about: str, text: str, short: str = "") -> None:
        self.good, self.weight, self.about, self.text, self.short = good, weight, about, text, short


def _years(b: A._Base) -> List[_Point]:
    y, x, out = b.y, b.y.x, []                             # type: ignore[var-annotated]
    top, word = ("rev", "sales") if x.kind == "company" else ("nii", "net interest income" if x.kind == "bank" else "income after interest")
    p = x.pct(top)
    if p is not None and abs(p) >= 5 and not y.split and not y.joined:
        got = [x.line(top, i) for i in range(x.at["then"], x.at["now"] + 1)]
        every = None not in got and len(got) >= 3 and all((v > u) == (p > 0) for u, v in zip(got, got[1:]))
        t, be = y.times(top), "were" if word == "sales" else "was"
        said = f"{word} in {y.last} {be} {t} the {y.first} figure" if t else f"{word} went from {x.c(top, 'then')} in {y.first} to {x.c(top)} in {y.last}"
        out.append(_Point(p > 0, 6 if t else 4, "sales", f"{said[0].upper() + said[1:]}{', and ' + ('grew' if p > 0 else 'fell') + ' every year' if every else ''}.", said))
    if x.kind != "company":
        return out
    held = [(i, F._at(x.q["rows"], "operating_profit", i), F._at(x.q["rows"], "revenue", i)) for i in range(x.at["then"], x.at["now"] + 1)]
    kept = {i: 100 * o / r for i, o, r in held if o is not None and r}
    last = kept.get(x.at["now"])
    if last is not None and len(kept) >= 3 and not y.split and not x.taxed("then"):
        best = max(kept, key=lambda i: kept[i])
        if kept[best] - last >= max(1.5, 0.12 * kept[best]) and x.v("opm") is not None:
            x.at["peak"] = best
            fell = f"{x.c('opm')} in {y.last}, down from {x.c('opm', 'peak')} in {x.q['periods'][best]}"
            out.append(_Point(False, 4, "margin over the years", f"Its operating margin was {fell}.", f"its operating margin: {fell}"))
        elif A._kept(x) > 0:
            said = f"operating margin rose to {x.c('opm')} in {y.last}, from {x.c('opm', 'then')} in {y.first}"
            out.append(_Point(True, 3.8, "margin over the years", f"Its {said}.", said))
    debt, op = x.v("debt"), x.v("op")
    if debt is not None and op and op > 0 and debt >= 3 * op and not A.unsure_debt(b.who):
        said = f"it owed {x.c('debt')} at the end of {y.last}, against an operating profit of {x.c('op')} in the year"
        out.append(_Point(False, 5.5, "debt", said[0].upper() + said[1:] + ".", said))
    if y.owes_faster():
        out.append(_Point(False, 2, "debt", y.unsure_words()) if y.unsure() else
                   _Point(False, 3, "debt", f"Borrowings grew faster than sales: from {x.c('debt', 'then')} to {x.c('debt')}, while sales {y.moved('rev', True)}."))
    if (x.v("np") or 0) < 0:
        out.append(_Point(False, 8, "loss", f"It made a net loss of {x.size('np')} in {y.last}.", f"its net loss of {x.size('np')} in {y.last}"))
    return out


def _quarter(b: A._Base) -> List[_Point]:
    """What the newest quarter shows, in its figures; the reason its report gives where one is held."""
    if b.s.q is None or not b.s.x.main:
        return []
    x, w, out = b.s.x, b.s.words, []                       # type: ignore[var-annotated]
    main, when = x.main, x.period("now")
    ago = "a year earlier" if main == "then" else "the quarter before"
    np = x.pct("np", main) if main != "then" else x.pct("np")
    if x.kind != "company":
        for f in [f for f in b.found if not f.late][:6]:
            head, _, rest = f.text.partition(". ")
            out.append(_Point(f.good, 5, f.about + f.row, w(f"{head}. {rest}"), w((rest if rest.startswith(b.name.split()[0]) else rest[0].lower() + rest[1:]).rstrip(".") if rest and "{" in rest and len(rest.split()) <= 14 and ". " not in rest else f.short)))
        return out
    m, was, op, rev = x.v("opm"), x.v("opm", main), x.pct("op", main), x.pct("rev", main)
    if x.taxed(main):                                      # its sales count a duty they did not count then: the profit is told, the margin is not
        m = was = None
        if op is not None and round(op, 1):
            said = w(f"operating profit {F._moved(op)} {x.by('op', main)} in the {when} quarter")
            out.append(_Point(op > 0, 6.5, "operating profit", f"Its {said} on {'the quarter before' if main == 'prev' else 'a year earlier'}.", said))
    if m is not None and was is not None and was - m >= max(0.5, 0.08 * was):
        said = w(f"operating margin fell to {x.c('opm')} in the {when} quarter, from {x.c('opm', main)} {ago}")
        out.append(_Point(False, 7, "margin", f"Its {said}.", w(f"its operating margin: {x.c('opm')} in the {when} quarter, down from {x.c('opm', main)} {ago}")))
    elif m is not None and was is not None and was - m >= 0.5:          # a smaller fall stands lower, and is still a fall
        out.append(_Point(False, 4.2, "margin", w(f"Its operating margin was {x.c('opm')} in the {when} quarter, against {x.c('opm', main)} {ago}."), w(f"its operating margin: {x.c('opm')} in the {when} quarter, down from {x.c('opm', main)} {ago}")))
    elif op is not None and rev is not None and op >= 10 and m is not None and was is not None:
        out.append(_Point(True, 6.5 if op > rev + 5 else 5, "margin", w(f"Operating profit rose {x.by('op', main)} in the {when} quarter, on sales that {F._moved(rev)} {x.by('rev', main)}. {b.short} kept {x.c('opm')} of its sales, {_against(x, 'opm', main, ago)}."),
                          w(f"operating profit rose {x.by('op', main)} in the latest quarter")))
    share, pbt = x.v("ois"), x.v("pbt")
    if share is not None and pbt and pbt > 0 and share >= 20:
        gain = f", which includes {x.gain('now')}" if x.gain("now") else ""
        said = w(f"{x.c('oi')} of the {when} quarter's profit before tax, {x.c('ois')}, came from other income{gain} and not from what it sells")
        if share > 100:                                    # more than the whole profit: without it there is none
            out.append(_Point(False, 6.2, "other income", w(f"Without other income it would have made a loss before tax in the {when} quarter. That income was {x.c('oi')}, more than the whole {x.c('pbt')} of profit before tax."),
                              "without other income it would have made a loss before tax"))
        else:
            out.append(_Point(False, 6.2, "other income", said.replace("gain and not", "gain, and not") + ".", w(f"{x.c('ois')} of the {when} quarter's profit before tax came from other income{gain}")))
    if np is not None and np <= -10:
        out.append(_Point(False, 6.4, "profit", w(f"Net profit fell {x.by('np', main)} in the {when} quarter on {ago}."), w(f"net profit fell {x.by('np', main)} in the {when} quarter")))
    if (x.v("np") or 0) < 0:
        out.append(_Point(False, 8, "loss", w(f"It made a net loss of {x.size('np')} in the {when} quarter."), w(f"its net loss of {x.size('np')} in the {when} quarter")))
    return out


def _thin(b: A._Base, kind: str, doc: Any) -> List[_Point]:
    """What the company's return on capital adds where a side has fewer than two points: high, or low, in every year held. Little debt is told in the
    table only: owing is never a strength."""
    held = b.who.get("ratios") if isinstance(b.who.get("ratios"), dict) else {}
    past = held.get("history") if isinstance(held.get("history"), dict) else {}          # type: ignore[union-attr]
    c = b.s.ratio("roce") if b.s.q is not None and kind == "company" else {}
    got = [(str(p), float(v)) for p, v in zip(past.get("periods") or [], (past.get("rows") or {}).get("roce") or []) if p and isinstance(v, (int, float))]          # type: ignore[union-attr]
    if "cell" not in c or len(got) < 3:
        return []
    now, low, high = float(b.s.own.cells[c["cell"][2:]]["value"]), min(v for _, v in got), max(v for _, v in got)
    good = min(now, low) >= 15
    if not good and not max(now, high) < 10:
        return []
    span, src = f"{got[0][0]} to {got[-1][0]}", doc.source(f"FinLit company report, ratios by year, {b.name}", link=f"/stocks/{b.who['symbol']}#ratios")
    doc.put("roce.edge", D.cell(low if good else high, "pct", span, src))
    return [_Point(good, 2, "roce", f"In every year held from {span} it earned {'at least' if good else 'at most'} {{roce.edge}} on the money put into the business (ROCE).")]


def _reports(b: A._Base, name: str) -> List[_Point]:
    """What FinLit's own reports say on either side, whole sentences: where it leads, what grew and why; what they name as its risk."""
    out: List[_Point] = []
    said = list(b.words.get("said") or [])
    reason = b.behind[0] if b.behind else None
    risks = W.risks(b.words, 4)
    for s in [*([reason] if reason else []), *risks, *said]:
        text = re.sub(r", FinLit's report of \d+ \w+ \d+ (?:notes|says)\.$", ".", s["text"])
        if _VAGUE.search(text) or len(text.split()) > 36 or s["section"] == "watch" or D.CAUSAL.search(text) or (s is not reason and s not in risks and re.match(r"In (?:Jan|Apr|Jul|Oct)", text)):
            continue
        good, bad = bool(_LEAD.search(text) or _UP.search(text)), bool(_DOWN.search(text)) or s in risks
        if _MIXED.search(text) and s is not reason:
            continue
        if s is reason:
            x = b.s.x
            good = (x.pct("np", x.main) or 0) > 0 if x.main else good
            bad = not good
        if good == bad:
            continue
        lead = bool(_LEAD.search(text)) and s["section"] in ("cos", "drivers", "quarter")
        weight = 7.05 if bad and _GUIDED.search(text) else 6.45 if s is reason else (7.2 if lead else 4.5 + bool(R._numbers(text))) if good else 7.1 if "has ended" in text else 6.3 if s in risks and R._numbers(text) else 5.2 if s in risks else 4.4
        told = R._named(text, name)
        told = re.sub(r"\b(above|below) the median of ([\d.]+ ?%)", rf"\1 {{2}}, the median of the companies in FinLit's {s['report']} report".replace("{2}", r"\2"), told or "")
        if s["section"] == "cos" and good and not _UP.search(text) and not re.search(r"\b(?:highest|steadiest)\b", text):
            continue                                       # what it is and how large it is describes the business; it counts for nobody's decision
        if told:
            out.append(_Point(good, weight, "report", told, ""))
            out[-1].held = s                               # type: ignore[attr-defined]
    return out


def _peers(who: Dict[str, Any], key: str) -> Any:
    """(the middle figure of the companies its report compares it with, how many, their date), or None with fewer than three held."""
    body = who.get("peers") if isinstance(who.get("peers"), dict) else {}
    figs = [v for s, v in ((body.get("figures") or {}).items()) if s != who["symbol"] and isinstance(v, dict)]        # type: ignore[union-attr]
    vals = [float(v[key]) for v in figs if isinstance(v.get(key), (int, float)) and (v[key] > 0 or key == "debt_to_equity")]
    days = [str(v.get("as_of"))[:10] for v in figs if v.get("as_of")]
    return (round(median(vals), 1), len(vals), max(days)) if len(vals) >= 3 and days else None


def _pick(points: List[_Point], good: bool, doc: Any) -> List[Tuple[_Point, str]]:
    """The points of one side, the weightiest first: no two on one thing, no two on the same figures."""
    out: List[Tuple[_Point, str]] = []
    plain: List[str] = []
    for n, p in enumerate(sorted((p for p in points if p.good is good), key=lambda p: -p.weight)):
        held = getattr(p, "held", None)
        text = W.carried(doc, {**held, "text": p.text}, f"r{int(good)}{n}.") if held else p.text
        said = p.text if held else D.said(p.text, doc.cells)
        twin = next((o for (o, _), told in zip(out, plain) if R._same(said, told) or R._same(told, said)), None)
        if twin is not None and not twin.short:            # the report's sentence stands in the box; its figures lead the first line
            twin.short, twin.about = p.short, p.about if not held else twin.about
        again = held and re.search(r"\b(?:revenue|sales)\b", p.text) and any(o.about == "sales" for o, _ in out)          # sales over the years are told once
        if not text or twin is not None or again or (not held and p.about in {o.about for o, _ in out}):
            continue
        out.append((p, text))
        plain.append(said)
        if len(out) == MOST:
            break
    return out


def _opening(b: A._Base, doc: Any, pe: Optional[float], own: str = "") -> List[str]:
    """What it earned in the newest quarter and what is paid for it, longest first: "Infosys earned ₹7,364 crore in the Sep 2026 quarter, up 8.2%
    on the year. Its price is 14.3 times a year's profit, against a middle of 21.0 times for its peers."."""
    x, w = b.s.x, b.s.words
    if b.s.q is None or x.v("np") is None:
        return []
    now, when, p = x.v("np") or 0, x.period("now"), x.pct("np") if x.main == "then" else None
    if now < 0:
        return [w(f"{b.name} made a net loss of {x.size('np')} in the {when} quarter.")]
    earned = f"{b.name} earned {x.c('np')} in the {when} quarter"
    if p is not None and round(p, 1):
        earned += f", {'up' if p > 0 else 'down'} {x.by('np')} on the year"
    price = "" if pe is None else f"Its price is {{q.pe.now}} a year's profit{', against a middle of {peer.pe} for its peers' if 'peer.pe' in doc.cells else ''}."
    if own and "peer.pe" not in doc.cells:                 # with no peers held, its own past stands beside the price
        price = own
    why = _why(b) if p is not None and round(p, 1) else ""          # what lies behind the move stands in the same sentence, as in the quarter's own answer
    return [" ".join(t for t in (w(earned) + r + ".", p) if t) for r in dict.fromkeys((why, "")) for p in dict.fromkeys((price, price.partition(",")[0].rstrip(".") + "." if price else ""))]


def _brief(against: Sequence[str]) -> List[str]:
    """The point against it in its fewest words, where the reason for the result has taken the room."""
    out = []
    for a in against:
        m = re.match(r"(?:The main point against it is|Against it:) its operating margin: (\{[\w.]+\}) in .*?, down from (\{[\w.]+\})", a)
        if m:
            out.append(f"Against it: operating margin {m[1]}, down from {m[2]}.")
        m = re.match(r"Against it: its (ROCE|ROE) was (\{[\w.]+\}), below (\{[\w.]+\}), the median", a)
        if m:
            out.append(f"Against it: {m[1]} {m[2]}, below its industry's median.")
    return out


def _why(b: A._Base) -> str:
    """The reason a report holds, else the part of the change that moved it most, as line one of the other answers gives it."""
    told = b.cause()
    part = None if told else re.match(r"(.+?) (?:the most: )?(\{q\.\w+\.effby\})", b.most())
    return told or (f", and {A._low(part[1], b.name)} {part[2]}" if part else "")


def _asks(pe: float) -> str:
    """What a price asks of the profit, without a judgement on it."""
    return "which counts on profit growing for years" if pe >= 30 else "which counts on steady growth" if pe >= 15 else "which counts on little growth"


def advice(who: Dict[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """The two sides of the question for one company; None when FinLit holds neither its years nor anything on either side."""
    b = A._Base(who)
    y, x, doc = b.y, b.y.x, b.doc
    if x is None:
        return None
    name = b.name
    rows: List[Dict[str, Any]] = []
    pe: Optional[float] = None
    kind = x.kind
    held = _history(who)
    points = [*[_Point(p.good, p.weight, p.about, y.words(p.text), y.words(p.short)) for p in _years(b)], *_quarter(b), *_reports(b, name)]
    if b.s.q is not None:
        spans = set()
        for key in ("pe", "roce", "debt_to_equity") if kind == "company" else ("pe", "pb", "roe"):
            c = b.s.ratio(key)
            label, means = RATIOS[key]
            if "cell" not in c and c.get("blank") == "not held":
                continue
            beside: Dict[str, Any] = {"blank": "not held"}
            mid = _peers(who, key)
            if mid:
                doc.put(f"peer.{key}", D.cell("almost no debt", "text", f"as of {D.day(mid[2])}", doc.source(f"FinLit company report, peers, {name}", link=f"/stocks/{who['symbol']}#peers")) if key == "debt_to_equity" and abs(mid[0]) < 0.05 else D.cell(mid[0], "pct" if key == "roe" else "x", f"as of {D.day(mid[2])}", doc.source(f"FinLit company report, peers, {name}", link=f"/stocks/{who['symbol']}#peers")))
                beside = {"cell": f"peer.{key}"}
            if "cell" in c:
                spans.add(b.s.own.cells[c["cell"][2:]]["period"])
                v = float(b.s.own.cells[c["cell"][2:]]["value"])
                if key == "pe":
                    pe = v
                A.in_words(b, c["cell"])
            rows.append({"good": "none", "cells": {"name": {"text": label}, "now": c, "peers": beside, "means": {"text": means}}})
            if key == "pe" and held:
                doc.put("pe.mid", D.cell(held[3], "x", held[2], doc.source(f"FinLit company report, ratios by year, {name}", link=f"/stocks/{who['symbol']}#ratios")))
                rows.append({"good": "none", "cells": {"name": {"text": f"P/E in the middle of its own years, {held[2]}"}, "now": {"cell": "pe.mid"}, "peers": {"blank": "not held"}, "means": {"text": "What was usually paid for it at the year ends."}}})
        if any("cell" in r["cells"]["peers"] for r in rows):
            peers = {"key": "peers", "label": "Peers' middle figure", "type": "number", "priority": 2}
        else:
            peers = {}
            for r in rows:
                r["cells"].pop("peers")
        table = {"kind": "table", "title": "What is paid, and for what" + (f", {next(iter(spans))}" if len(spans) == 1 and next(iter(spans)) else ""), "columns": [
            {"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "now", "label": "Now", "type": "number", "priority": 1}, *([peers] if peers else []),
            {"key": "means", "label": "What it means", "type": "text", "priority": 2}], "rows": rows} if len(rows) >= 2 else None
    else:
        table = None
    room = {**{f"y.{k}": c for k, c in y.own.cells.items()}, **{f"q.{k}": c for k, c in b.s.own.cells.items()}, **doc.cells}
    seen = F._Doc(who["symbol"])
    seen.cells = room
    more = _thin(b, kind, doc)
    seen.cells = room = {**room, **doc.cells}
    left, right = _pick(points, True, seen), _pick(points, False, seen)
    if len(left) < 2:
        left = _pick(points + more, True, seen)
    if len(right) < 2:
        right = _pick(points + more, False, seen)
    if not left and not right:
        return None
    if not any(p in more for p, _ in left + right):
        doc.cells.pop("roce.edge", None)
    for p, _ in left + right:                              # the reports' sentences that are shown bring their figures and their source
        if getattr(p, "held", None):
            W.sourced(doc, p.held)                         # type: ignore[attr-defined]
    ids = {s["id"]: s for s in seen.sources}
    for cid, c in seen.cells.items():
        if cid.startswith(("r0", "r1")):
            s = ids[c["source"]]
            doc.put(cid, {**c, "source": doc.source(s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")})})
    price = ""
    if pe is not None:
        price = f"Its price is {{q.pe.now}} a year's profit, {_asks(pe)}."
        if held:
            src = doc.source(f"FinLit company report, ratios by year, {name}", link=f"/stocks/{who['symbol']}#ratios")
            for cid, v in (("pe.low", held[0]), ("pe.high", held[1])):
                doc.put(cid, D.cell(v, "x", held[2], src))
            where = "above" if pe > held[1] else "below" if pe < held[0] else "inside"
            price = f"Its price is {{q.pe.now}} a year's profit, {where} its range since {held[2].split()[0]}."
    elif rows and rows[0]["cells"]["now"].get("blank") == "none, a loss":
        price = "With no profit over the last 12 months, there is no P/E to read."
    room |= doc.cells
    ahead = advice_intent(question) in _AHEAD
    lead, last = "FinLit gives no price target and doesn't say where a price will go. " if ahead else "", ""          # what FinLit can't do is said once, in the last block
    named = W._whose(name)
    does = re.split(r", |; ", b.does.rstrip("."))[0] if b.does else ""
    does = does if _LEAD.search(does) and 4 <= len(does.split()) <= 12 else ""
    fors = [f"{does}."] if does else []
    fors += [f"{named} {re.sub('^its ', '', p.short)}." for p, _ in left if p.short]
    against = [f"The main point against it is {p.short}." if p.short.startswith("its ") else f"Against it: {p.short}." for p, _ in right if p.short]
    against += [f"Against it: {re.sub('^its ', '', p.short).replace(': ', ' at ', 1)}." for p, _ in right if p.short.startswith("its ")]
    if b.s.q is not None and (b.s.x.v("np") or 0) < 0:     # the first sentence is the loss itself
        against = [a for a in against if "net loss" not in a]
    told = [f"Against it: {re.sub('^' + re.escape(named) + ' ', 'its ', t)}" for p, t in right[:2] if getattr(p, "held", None)]
    if right and getattr(right[0][0], "held", None):       # the weightiest point is the report's own sentence: it leads
        against = told + against
    against = against or told
    opening = _opening(b, doc, pe, price if held else "")
    short_price = re.sub(r", which .*$", ".", price)
    tries = [" ".join(t for t in (f, p, a) if t) for p in dict.fromkeys((price, short_price)) for a in (against or [""]) for f in (fors or [""])]
    tries += [" ".join(t for t in (p, a) if t) for p in dict.fromkeys((price, short_price)) for a in (against or [""])] + fors + against
    why = _why(b) if opening and opening[0].find(" on the year, ") > 0 else ""
    gain = "one-time gain" in why
    brief = [re.sub(r" of the \w{3} \d{4} quarter's profit before tax", " of profit before tax", a).replace("of profit before tax came", "of profit before tax came" if gain else "of the profit before tax came") for a in against]          # the line has just named the quarter
    if gain:                                               # the line has just told of that gain
        brief = [re.sub(r", which includes an? [\w -]*gain", ", that gain included", a) for a in brief]
        brief += [a.replace("tax came from other income, that gain included", "tax is other income") for a in brief[:1]]
    room |= {**doc.cells, **{f"q.{k}": c for k, c in b.s.own.cells.items()}}
    joined = [f"{o} {a}".strip() for o in opening for a in dict.fromkeys(against[:1] + brief[:1] + brief[len(against):] + [re.sub(r"^The main point against it is (its [^:]+):", r"Against it: \1,", a) for a in brief[:1]] + _brief(brief[:1]))] if why else []
    joined = [t for t in joined if why in t] + [o for o in opening if why and why in o]          # the point against it stands below; the move is never told without what lies behind it
    tries = joined + [f"{o} {a}".strip() for o in opening for a in (against or [""])] + tries
    verdict = next((f"{lead}{t}{last}" for t in tries if t and D.words_in(f"{lead}{t}{last}", room) <= F.VERDICT_WORDS), f"{lead}What stands for {name} and what stands against it are below.{last}")
    sides = {"kind": "twosides", **{side: {"title": title, "points": [t for _, t in got], **({} if got else {"emptyWhy": A.NOTHING})}
                                    for side, title, got in (("left", "What stands for it", left), ("right", "What stands against it", right))}}
    depends = _depends(b, [p for p, _ in right], pe, held)
    blocks = {"table": table, "twosides": sides, "points": {"kind": "points", "title": "What the decision depends on", "items": depends}, "watch": b.watch(who.get("next")),
              "nothold": {"kind": "nothold", "text": "This is not advice. FinLit doesn't know your goals, your other money or how much of a loss you could take; a SEBI-registered investment adviser can look at those with you."}}
    ended = f"; latest quarter ended {D.day(b.s.q['ends'][b.s.q['i']])}" if b.s.q else ""
    follow = [f"How is {name} valued against its own history?", f"What went well and what did not in {F.whose(name)} latest results?", f"How has {name} changed over the last five years?"]
    out = b.finish("advice", verdict, f"{name}: years {y.first} to {y.last}{ended}; {x.q['basis']}.", blocks, follow)
    if not does:                                           # the line on what it does is not told here, so its source is not listed for it
        used = {c["source"] for c in out["cells"].values()} | {s for p, _ in left + right if getattr(p, "held", None) for s in [W.sourced(doc, p.held)]}      # type: ignore[attr-defined]
        for bl in out["blocks"]:
            if bl["kind"] == "sources":
                bl["items"] = [s for s in bl["items"] if s["id"] in used]
    return out


def _depends(b: A._Base, right: List[_Point], pe: Optional[float], held: Any = None) -> List[Dict[str, Any]]:
    """What would have to go right, this company's own first; then the price; then the two things only the reader knows."""
    out: List[Dict[str, Any]] = []
    x, w = b.s.x if b.s.q is not None else None, b.s.words
    about = next((p.about for p in right if p.about in ("margin", "other income", "loss", "debt", "margin over the years")), "")
    if x is not None and x.main and about == "margin":
        out.append({"claim": w(f"Whether its operating margin gets back to {x.c('opm', x.main)}."), "meaning": w(f"It was {x.c('opm')} in the {x.period('now')} quarter: each further point of margin is one more rupee kept from every hundred of sales.")})
    elif x is not None and about == "other income":
        out.append({"claim": "Whether profit holds up without other income of this size.", "meaning": w(f"It brought {x.c('oi')} in the {x.period('now')} quarter, {x.c('ois')} of profit before tax. {'Gains of that kind need not come again.' if x.gain('now') else "FinLit's figures don't show what it is made of."}")})
    elif about == "loss":
        out.append({"claim": "Whether, and when, it makes a profit.", "meaning": "Until then it needs money from lenders or shareholders, or from what it already has."})
    elif about == "debt" and not A.unsure_debt(b.who):
        out.append({"claim": "Whether profit stays large enough to carry its borrowings.", "meaning": "Interest is paid first, so a weak year is felt more by the shareholders of a company that owes a lot."})
    elif about:
        out.append({"claim": "Whether it keeps more of each rupee of sales again.", "meaning": "Sales that grow while the margin falls bring less profit than they seem to."})
    if pe is not None:
        out.append({"claim": "How much growth the price already counts on: it is {q.pe.now} a year's profit.", "meaning": "The more is paid for each rupee of profit, the more the profit has to grow to match it." + (f" At the year ends from {held[2]} it was between {{pe.low}} and {{pe.high}}." if held else "")})
    out.append({"claim": "How long the money can stay invested, and how much of the whole is in one company.", "meaning": "A share price can stay below what was paid for it for years, and a bad year matters more when one company is a large part of the money."})
    if len(out) < 2:
        out.insert(0, {"claim": "Whether the next results go the way the last ones did.", "meaning": "One quarter is a short time; several in a row say more about the business."})
    return out
