"""Fills the answer document for a comparison (ANSWER-PRESENTATION.md, section 4): two or three companies on the same quarter, one column each
and what each row means between them, from the same held figures and the same lines as a results answer (ask/answerfill.py).

Only like is set beside like: the same quarter for every company, one basis said in `scope`, a ratio only on the same basis; a loss is said as a
loss and never given a percent, a one-off is named and taken out before tax, and a company with a discontinued business says so. It says what
the figures show, never which company is better to own.

Pure: tested (tests/test_answer_compare.py)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from .answerplan import BLOCKS

MOST = 3                                       # a name, three companies and what it means: five columns, the most a table holds
LETTERS = "abc"
RATIOS = {"company": (("pe", "P/E", "x"), ("roce", "ROCE", "pct"), ("debt_to_equity", "Debt to equity", "x")),
          "lender": (("pe", "P/E", "x"), ("pb", "P/B", "x"), ("roe", "ROE", "pct"))}
RATIO_MEANS = {"pe": "What people pay for each rupee of a year's profit.", "roce": "The yearly profit made on the money put into the business.",
               "debt_to_equity": "What is borrowed for each rupee of the owners' money.", "pb": "The price against the value of the assets behind each share.",
               "roe": "The yearly profit made on the owners' money."}
METHOD = {
    "bank": ("How to compare two banks", "net-interest-income-and-nim", "Net interest income",
             "Size says little about strength. Compare how fast net interest income grows, then bad loans, and only then the profit: a bank can grow "
             "quickly by lending to weaker borrowers, and that shows later."),
    "nbfc": ("How to compare two lenders", "net-interest-income-and-nim", "Net interest income",
             "Compare what each keeps after paying interest, then bad loans, and only then the profit. Fast lending can look good for a year or two "
             "before bad loans show."),
    "company": ("How to compare two companies", "operating-profit", "Operating profit",
                "Sales show size, not strength. Compare the operating margin first, then check whether a one-off item has bent the profit, in either "
                "direction. Margins compare well only between businesses of the same kind."),
    "mixed": ("How to compare a lender with another company", "net-profit", "Net profit",
              "A lender's interest is its raw material, so its sales, margin and debt do not mean what they mean elsewhere. Only the profit, how it "
              "moved and what is paid for it can be set side by side."),
}


class _Side:
    """One company's lines, with its cells under its own letter in the shared document."""

    def __init__(self, doc: F._Doc, letter: str, who: Dict[str, Any], asked: Any) -> None:
        self.sym, self.name, self.kind = who["symbol"], who["name"], who.get("lender") or "company"
        self.short = who.get("short") or self.name
        self.letter, self.doc, self.own = letter, doc, F._Doc(who["symbol"])
        self.ratios = ((who.get("ratios") or {}).get("latest") or {}) if isinstance(who.get("ratios"), dict) else {}
        self.registry, self.industry = who.get("registry"), who.get("industry")
        self.q = F.quarter_of(who.get("fin"), asked)
        self.x: F._Lines = None                                                  # type: ignore[assignment]

    def open(self) -> None:
        q = self.q or {}
        src = self.own.source(f"{F.RESULTS_SRC}, {self.name}, quarter ended {D.day(q['ends'][q['i']])}", link=f"/stocks/{self.sym}#financials")
        self.x = F._Lines(self.own, q, self.kind, src)                                                               # type: ignore[arg-type]

    def words(self, text: str) -> str:
        return D.REF.sub(lambda m: "{" + f"{self.letter}.{m.group(1)}" + "}", text)

    def ref(self, key: str, when: str = "now") -> str:
        return self.words(self.x.c(key, when))

    def cell(self, key: str, when: str = "now", none: str = "not held") -> Dict[str, Any]:
        return {"cell": self.ref(key, when)[1:-1]} if self.x.v(key, when) is not None else {"blank": none}

    def chg(self, key: str) -> Dict[str, Any]:
        """The change on the year: a percent, or what happened in words where there is a loss."""
        cid = self.x.chg(key, "then") if self.x.at["then"] is not None else None
        return {"cell": f"{self.letter}.{cid}"} if cid else {"blank": "not held"}

    def by(self, key: str) -> str:
        return self.words(self.x.by(key, "then"))

    def pct(self, key: str) -> Optional[float]:
        return self.x.pct(key, "then") if self.x.at["then"] is not None else None

    def close(self) -> None:
        """This company's cells and sources into the shared document, renamed."""
        ids = {s["id"]: self.doc.source(s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")}) for s in self.own.sources}
        for cid, c in self.own.cells.items():
            c = {**c, "source": ids[c["source"]]}
            if c.get("derived"):
                c["derived"] = {**c["derived"], "inputs": [f"{self.letter}.{i}" for i in c["derived"]["inputs"]]}
            self.doc.cells[f"{self.letter}.{cid}"] = c


def _far(sides: Sequence[_Side], values: Sequence[Optional[float]]) -> Optional[Tuple[_Side, _Side]]:
    """(the side with the highest value, the one with the lowest) when every value is held and they differ, else None."""
    if any(v is None for v in values):
        return None
    order = sorted(zip(values, sides), key=lambda t: -(t[0] or 0))                                                    # type: ignore[arg-type]
    return (order[0][1], order[-1][1]) if order[0][0] != order[-1][0] else None


def _alike(sides: Sequence[_Side]) -> bool:
    """Whether the companies are of one industry: only then does a margin, or a loan book, say which one keeps more."""
    return len({s.industry for s in sides}) == 1


def _row(label: str, cells: List[Dict[str, Any]], means: str, good: str = "none") -> Optional[Dict[str, Any]]:
    """A table row, or None when no company holds the figure."""
    return {"label": label, "cells": cells, "means": means, "good": good} if any("cell" in c for c in cells) else None


def _size(sides: Sequence[_Side], key: str, what: str, doc: F._Doc) -> str:
    """How many times the largest is the smallest: "Tata Motors PV's sales were 1.8 times Maruti Suzuki's"."""
    hit = _far(sides, [s.x.v(key) for s in sides])
    if hit is None or (hit[1].x.v(key) or 0) <= 0:
        return ""
    top, low = hit
    top.ref(key), low.ref(key)
    doc.cells[f"{top.letter}.{key}.times"] = {"_times": (f"{top.letter}.{key}.now", f"{low.letter}.{key}.now"), "period": top.x.period("now")}
    return f"{F.whose(top.short)} {what} {'were' if what.endswith('s') else 'was'} {{{top.letter}.{key}.times}} {F.whose(low.short)}."


def _table(sides: Sequence[_Side], kind: str, doc: F._Doc) -> List[Dict[str, Any]]:
    rows: List[Optional[Dict[str, Any]]] = []

    def line(key: str, label: str, means: str, good: str = "none", none: str = "not held") -> None:
        rows.append(_row(label, [s.cell(key, none=none) for s in sides], means, good))

    def growth(key: str, label: str, what: str, good: str) -> None:
        hit = _far(sides, [s.pct(key) for s in sides])
        both_down = hit is not None and all((s.pct(key) or 0) < 0 for s in sides)
        means = f"{F.whose(hit[1].short)} {what} fell the most." if hit and both_down else f"{F.whose(hit[0].short)} {what} {'grew faster' if len(sides) == 2 else 'grew fastest'}." \
            if hit and (hit[0].pct(key) or 0) > 0 and (hit[1].pct(key) or 0) > 0 else f"{F.whose(hit[0].short)} {what} grew while {F.whose(hit[1].short)} fell." \
            if hit and (hit[0].pct(key) or 0) > 0 > (hit[1].pct(key) or 0) else "Against the same quarter a year earlier."
        was = next((s for s in sides if key == "np" and s.x.v("disc", "then")), None)
        if was:                                        # a year-earlier profit that is not like for like is said where it is compared
            means = f"{F.whose(was.short)} year-earlier result held {was.ref('disc', 'then')} from discontinued operations."
        rows.append(_row(label, [s.chg(key) for s in sides], means, good))
    if kind in ("bank", "nbfc"):
        what = sides[0].x.names["nii"]
        line("nii", what, _size(sides, "nii", what[0].lower() + what[1:], doc) or F.MEANS[kind]["nii"], "up")
        growth("nii", f"{what}, change on the year", what[0].lower() + what[1:], "up")
    elif kind == "company":
        line("rev", "Sales", _size(sides, "rev", "sales", doc) or F.MEANS["company"]["rev"])
        growth("rev", "Sales, change on the year", "sales", "none")
        hit = _far(sides, [s.x.v("opm") for s in sides])
        line("opm", "Operating margin", f"{hit[0].short} kept more of each rupee of sales, before interest, depreciation and tax." if hit and len(sides) == 2 and _alike(sides) else
             "How much of each rupee of sales is left after running costs; it compares well only between businesses of the same kind." if not _alike(sides) else F.MEANS["company"]["opm"], "up", "none, a loss")
        if any(s.x.at["then"] is not None for s in sides):
            now_then = [(s, s.x.v("opm"), s.x.v("opm", "then"), s.x.v("op", "then")) for s in sides]
            moves = [f"{F.whose(s.short)} {'recovered from a loss' if b is None and (o or 0) < 0 and a is not None else 'rose' if a is not None and b is not None and a > b else 'fell' if a is not None and b is not None and a < b else 'held steady'}"
                     for s, a, b, o in now_then if a is not None and (b is not None or (o or 0) < 0)]
            rows.append(_row("Operating margin a year earlier", [s.cell("opm", "then", "none, a loss" if (s.x.v("op", "then") or 0) < 0 else "not held") for s in sides],
                             "; ".join(moves) + "." if moves else "The same measure a year before.", "up"))
    if any(abs(s.x.v("exc") or 0) >= F.MATERIAL * abs(s.x.v("pbt") or 1) for s in sides):
        line("exc", "One-off (exceptional) items", "Gains or charges not expected to repeat; they bend the profit below.", none="none")
        line("pbx", "Profit before tax, without one-offs", "The result before tax with those items left out, so the two can be compared.", "up")
    losers = [s for s in sides if (s.x.v("np") or 0) < 0]
    bent = [s for s in losers if (s.x.v("exc") or 0) < 0 and (s.x.v("pbx") or 0) > 0]
    line("np", "Net profit", f"{bent[0].short} would have made a profit before tax without its one-off charge." if bent else f"{losers[0].short} made a loss." if len(losers) == 1 else
         _size(sides, "np", "net profit", doc) or "What was left for shareholders.", "up")
    growth("np", "Net profit, change on the year", "net profit", "up")
    return [r for r in rows if r]


def _ratio_rows(sides: Sequence[_Side], kind: str) -> List[Dict[str, Any]]:
    """The company report's own ratios, each with its period; a loss has no P/E, and a ratio the report leaves out for a lender is left out."""
    out = []
    for key, label, unit in RATIOS["lender" if kind in ("bank", "nbfc") else "company"]:
        if kind == "mixed" and key != "pe":
            continue
        cells = []
        for s in sides:
            r = s.ratios.get(key)
            v = r.get("value") if isinstance(r, dict) else None
            if not isinstance(v, (int, float)) or isinstance(v, bool) or (key == "pe" and v <= 0) or not (r or {}).get("period"):
                cells.append({"blank": "none, a loss" if key == "pe" and ((s.x.v("np") or 0) < 0 or (isinstance(v, (int, float)) and v <= 0)) else "not held"})
                continue
            src = s.own.source(f"FinLit company report, ratios, {s.name}", link=f"/stocks/{s.sym}#ratios")
            s.own.put(f"{key}.now", D.cell(round(float(v), 1), unit, str(r["period"]), src))                          # type: ignore[index]
            cells.append({"cell": f"{s.letter}.{key}.now"})
        periods = {s.own.cells[f"{key}.now"]["period"] for s in sides if f"{key}.now" in s.own.cells}
        if len(periods) != 1:                          # two different years are not set side by side
            continue
        row = _row(label + f" ({next(iter(periods))})", cells, RATIO_MEANS[key], "none")
        if row and sum("cell" in c for c in cells) >= 2:
            out.append(row)
    return out


def _bad_loans(sides: Sequence[_Side]) -> List[Dict[str, Any]]:
    """Filed lender ratios of this quarter that at least two of the companies hold, on one basis."""
    held: List[Dict[str, Dict[str, Any]]] = []
    for s in sides:
        rows = {r["key"]: r for r in F._measure_rows(s.x, s.registry, "", 4)}
        held.append(rows)
    out = []
    for key in F.LENDER_FIRST:
        got = [h.get(key) for h in held]
        cells = [{"cell": f"{s.letter}.{key}.now"} if g else {"blank": "not held"} for s, g in zip(sides, got)]
        bases = {s.own.cells[f"{key}.now"]["basis"] for s, g in zip(sides, got) if g}
        if sum(g is not None for g in got) < 2 or len(bases) > 1:
            continue
        hit = _far(sides, [s.own.cells[f"{key}.now"]["value"] if g else None for s, g in zip(sides, got)])
        first = next(g for g in got if g)
        means = f"{hit[1 if key in F.UP_IS_WEAKER else 0].short} has the {'lower' if key in F.UP_IS_WEAKER else 'higher'} figure." if hit and len(sides) == 2 else first["cells"]["means"]["text"]
        out.append({"label": first["label"], "cells": cells, "means": means, "good": F._good(key)})
    return out


def _points(sides: Sequence[_Side], kind: str) -> List[Dict[str, Any]]:
    """What stands out: each company's own strongest finding, one-offs first, each naming its company; never a row of the table said again."""
    picked: List[Tuple[float, Dict[str, Any]]] = []
    for s in sides:
        if s.x.main is None:
            continue
        found = F.findings(s.x, s.x.main)
        found.sort(key=lambda f: (f.about != "one-off", -f.effect))
        moved = F.bridge(s.x)
        if moved and s.x.main == "then":
            picked.append((1.0, {"claim": f"{s.short}: {s.words(_low(moved[1]))}."}))
        base = abs(s.x.v("pbt") or 0) or 1.0
        for f in found[:2]:
            head, _, body = f.text.partition(". ")
            picked.append((2.0 + min(f.effect / base, 9) if f.about == "one-off" and f.first else min(f.effect / base, 0.9),
                           {"claim": f"{s.short}: {s.words(_low(head))}.", "meaning": s.words(body)}))
    picked.sort(key=lambda t: -t[0])
    out: List[Dict[str, Any]] = []
    for s in sides:                                    # each company is heard at least once, then the strongest
        out += [p for _, p in picked if p["claim"].startswith(f"{s.short}: ")][:1]
    for _, p in picked:                                # at most two about any one company
        if p not in out and sum(o["claim"].split(": ")[0] == p["claim"].split(": ")[0] for o in out) < 2:
            out.append(p)
    return out[:4]


def _low(text: str) -> str:
    return text if text[:2].isupper() else text[0].lower() + text[1:]


def _verdict(sides: Sequence[_Side], kind: str, cells: Dict[str, Any]) -> str:
    """Both sides of the comparison in one or two sentences: how each one's profit moved, then what sets them apart. Names and cells only."""
    def one(s: _Side, brief: bool) -> str:
        now, was = s.x.v("np"), s.x.v("np", "then")
        if now is None:
            return f"{F.whose(s.short)} net profit is not held"
        if now < 0:
            return f"{s.short} made a {s.ref('np')}" + (s.words(s.x.held("now")) if not brief else ", after a one-off charge" if (s.x.v("exc") or 0) < 0 and s.x.held("now") else "")
        if was is not None and was > 0 and s.pct("np") is not None:
            return f"{F.whose(s.short)} net profit {F._moved(s.pct('np') or 0)} {s.by('np')} to {s.ref('np')}"
        return f"{s.short} made a net profit of {s.ref('np')}" + (", after a loss a year earlier" if was is not None and was < 0 else "")
    period = sides[0].x.period("now")
    two = len(sides) == 2
    if kind == "company":
        hit, more = _far(sides, [s.x.v("opm") for s in sides]) if _alike(sides) else None, f"kept {'more' if two else 'the most'} of each rupee of sales"
    else:
        hit, more = _far(sides, [s.pct("nii") for s in sides]) if kind != "mixed" else None, f"grew its lending income {'faster' if two else 'the fastest'}"
        hit = hit if hit and (hit[0].pct("nii") or 0) > 0 else None
    lines = []
    for brief in (False, True):
        parts = [one(s, brief) for s in sides]
        body = f"In the {period} quarter, " + (", while ".join(parts) if len(parts) == 2 else ", ".join(parts[:-1]) + " and " + parts[-1])
        lines += [body + (f". {hit[0].short} {more}." if hit else "."), body + "."]
    for s in sides:
        s.close()
    return next((t for t in lines if D.words_in(t, cells) <= F.VERDICT_WORDS), lines[-1])


def compare(who: Sequence[Dict[str, Any]], question: str = "", next_dates: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """The document for two or three companies side by side. `who`: [{symbol, name, short?, fin, registry?, ratios?, lender}] in the question's
    order. None when they do not share a held quarter (the answer then takes another road)."""
    if not 2 <= len(who) <= MOST or len({w["symbol"] for w in who}) != len(who):
        return None
    asked = F.asked_quarter(question)
    doc = F._Doc()
    sides = [_Side(doc, LETTERS[i], w, asked) for i, w in enumerate(who)]
    if any(s.q is None for s in sides):
        return None
    ends = [str(s.q["ends"][s.q["i"]])[:7] for s in sides]                                                            # type: ignore[index]
    if len(set(ends)) > 1:                             # one has not filed the newest quarter yet: the newest that all hold
        y, m = min(ends).split("-")
        sides = [_Side(doc, LETTERS[i], w, (int(m), int(y))) for i, w in enumerate(who)]
        if any(s.q is None or str(s.q["ends"][s.q["i"]])[:7] != min(ends) for s in sides):
            return None
    for s in sides:
        s.open()
    kinds = {s.kind for s in sides}
    kind = kinds.pop() if len(kinds) == 1 else "nbfc" if kinds == {"bank", "nbfc"} else "mixed"
    if kind == "nbfc":                                 # a bank beside a finance company: one name for what both keep after interest
        for s in sides:
            s.x.names["nii"] = "Income after interest paid"
    rows = _table(sides, kind, doc)
    if kind in ("bank", "nbfc"):
        rows += _bad_loans(sides)
    rows += _ratio_rows(sides, kind)
    if len(rows) > F.MOST_ROWS:                        # the margin's earlier quarter goes first: its move is in the points
        rows = [r for r in rows if r["label"] != "Operating margin a year earlier"][:F.MOST_ROWS]
    if len(rows) < 2:
        return None
    points = _points(sides, kind)
    watch: List[Dict[str, Any]] = []
    for s in sides:
        found = sorted(F.findings(s.x, s.x.main), key=lambda f: (f.good, -f.effect)) if s.x.main else []
        w = next((f.watch for f in found if f.watch and not f.watch.startswith("The results filing")), "")
        if w:
            when = (next_dates or {}).get(s.sym)
            watch.append({"measure": f"{s.short}: {_low(w)}", **({"date": when} if D.day(when) else {})})
    verdict = _verdict(sides, kind, doc.cells)         # closes each side: its cells are in the shared document from here on
    for cid, c in list(doc.cells.items()):
        if "_times" in c:
            doc.cells[cid] = D.derive("times", "the larger figure divided by the smaller", list(c["_times"]), doc.cells, "x", c["period"])
    basis = {s.x.basis or s.q["basis"] for s in sides}                                                                # type: ignore[index]
    period = sides[0].x.period("now")
    scope = f"Quarter ended {D.day(sides[0].q['ends'][sides[0].q['i']])}, changes against the same quarter a year earlier; " + \
        (next(iter(basis)) if len(basis) == 1 else ", ".join(f"{s.name} {s.q['basis']}" for s in sides)) + "."        # type: ignore[index]
    title, term, term_name, text = METHOD[kind]
    if len(sides) > 2:
        title = title.replace("two ", "")
    how = {"kind": "howtoread", "title": title, "text": text, "source": doc.source(f"FinLit Glossary: {term_name}", link=f"/glossary/{term}")}
    unit = {"unit": "\u20b9 crore"}
    columns = [{"key": "name", "label": "Measure", "type": "text", "priority": 1}] + \
        [{"key": s.letter, "label": s.short, "type": "number", "priority": 1 if i < 2 else 2, **unit} for i, s in enumerate(sides)] + \
        [{"key": "means", "label": "What it means", "type": "text", "priority": 3}]
    blocks: Dict[str, Any] = {
        "table": {"kind": "table", "title": f"The {period} quarter side by side", "columns": columns,
                  "rows": [{"good": r["good"], "cells": {"name": {"text": r["label"]}, **{s.letter: c for s, c in zip(sides, r["cells"])}, "means": {"text": r["means"]}}} for r in rows]},
        "howtoread": how}
    if len(points) >= 2:
        blocks["points"] = {"kind": "points", "title": "What stands out", "items": points}
    if watch:
        blocks["watch"] = {"kind": "watch", "title": "What to watch next", "items": watch[:3]}
    names = " and ".join(s.name for s in sides[:2])
    follow = [f"What went well and what did not in {F.whose(s.name)} latest results?" for s in sides[:2]] + [f"How have the net profits of {names} changed over five years?"]
    return {"v": D.VERSION, "type": "comparison", "private": False, "subject": {"kind": "companies", "id": ",".join(s.sym for s in sides), "name": names if len(sides) == 2 else
                                                                               ", ".join(s.name for s in sides)}, "cells": doc.cells,
            "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *[blocks[k] for k in BLOCKS["comparison"] if k in blocks],
                       {"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}
