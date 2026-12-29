"""The answer to one measure of one, two or three companies (ANSWER-PRESENTATION.md, 5.2): "why has its margin been so low?", "how does that
compare with Amber on margin?", "how much debt does Titan have?". Line one is the measure now and a year earlier; then the years and the newest
quarters in one table, one chart, what the measure means, and what FinLit's own report says lies behind it. Pure: tests/test_answer_measure.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerabout as A
from . import answercompare as C
from . import answerdoc as D
from . import answerfill as F
from . import answerpeers
from . import companywords as W
from .answerplan import _ASIDE, _DEBT
from .answerplan import measure_asked as asked

YEARS = 5
_BACK = re.compile(r"\b(?:that|this|it|its|their|theirs|the same)\b", re.I)
_COMPARES = re.compile(r"\b(?:compar\w+|versus|vs|against|than)\b", re.I)
_WHY = re.compile(r"\bwhy\b|\breasons?\b|\bwhat (?:made|makes|drives|drove|explains)\b", re.I)
_LOWHIGH = re.compile(r"\bthin\b|\bvery large volumes\b|\bfor other brands\b|\bincentive\b|\bcompete\b|\bprices?\b|\bcosts?\b|\bcommodit\w+|\bmix\b|\bexcise\b|\bvolumes?\b|\bafter\b|\bbecause\b|\bwhile\b|\bpremium\b", re.I)
_NOT = re.compile(r"^(?:The (?:two|three|four|five|six|others?)\b|Among\b)|\bstayed between\b|\bbarely moved\b", re.I)          # a list of others, or a range the table shows for itself
_KEY = {"margin": re.compile(r"\bmargins?\b", re.I), "debt": re.compile(r"\b(?:debt|borrow\w*)\b", re.I)}
MEANS = {
    "margin": ("Operating margin is what is left of each rupee of sales after running costs.", "Interest, depreciation and tax come out after it; the net profit margin is what is left at the very end."),
    "debt": ("Borrowings are the money a company owes to lenders.", "Set them beside a year's operating profit: the more years of it they come to, the heavier they are."),
}


def carried(question: str, earlier: Sequence[str]) -> str:
    """"How does that compare with Amber Enterprises?" after a question on a margin is about the margin: the measure is added to it."""
    q = question or ""
    if not earlier or not _COMPARES.search(q) or not _BACK.search(_ASIDE.sub("", q)) or C.asked_topics(q) or _DEBT.search(q):
        return q
    key = asked(earlier[0])
    m = _ASIDE.search(q)
    return q if key is None else f"{q[:m.start()] if m else q} on {'debt' if key == 'debt' else 'net profit margin' if key == 'net margin' else 'operating margin'}{m.group(0) if m else ''}"


class _One:
    """One company's measure over its years and at its two quarters."""

    def __init__(self, who: Dict[str, Any], letter: str, key: str, doc: F._Doc, quarter: Any) -> None:
        self.who, self.letter, self.key, self.name, self.short = who, letter, key, who["name"], who.get("short") or who["name"]
        self.side = C._Side(doc, letter + "q", who, quarter)
        self.years: Optional[F._Lines] = None
        self.own = F._Doc(who["symbol"])
        year = ((who.get("fin") or {}).get("yearly") or {}) if isinstance(who.get("fin"), dict) else {}
        pl, bs = year.get("pl") or {}, year.get("bs") or {}
        self.ends, self.periods = [str(e)[:10] for e in pl.get("periodEnds") or []], pl.get("periods") or []
        rows = {k: list(v) for k, v in (pl.get("rows") or {}).items() if isinstance(v, list)}
        at = {str(e)[:10]: i for i, e in enumerate(bs.get("periodEnds") or [])}
        rows["borrowings"] = [F._at(bs.get("rows") or {}, "borrowings", at.get(e)) for e in self.ends]
        if self.ends and len(self.periods) == len(self.ends):
            n = len(self.ends)
            src = self.own.source(f"FinLit company report, yearly results, {self.name}, {self.periods[max(0, n - 1 - YEARS)]} to {self.periods[-1]}", link=f"/stocks/{who['symbol']}#financials")
            basis = str(((who["fin"].get("meta") or {}).get("statement")) or "")
            self.years = F._Lines(self.own, {"i": n - 1, "j": None, "against": "year", "before": None, "rows": rows, "periods": self.periods, "ends": self.ends, "basis": basis}, "company", src)
            self.years.span = "year"

    def year(self, end: str, line: str) -> Dict[str, Any]:
        """The table's cell of a line in the year that ended on a date."""
        x = self.years
        if x is None or end not in self.ends:
            return {"blank": "not held"}
        x.at[end[:4]] = self.ends.index(end)
        if x.v(line, end[:4]) is None:
            loss = {"opm": "op", "npm": "np"}.get(line)
            return {"blank": "none, a loss" if loss and (x.v(loss, end[:4]) or 0) < 0 else "not held"}
        return {"cell": f"{self.letter}y." + x.c(line, end[:4])[1:-1]}

    def quarter(self, when: str, line: str) -> Dict[str, Any]:
        x = self.side.x
        if x.at.get(when) is None:
            return {"blank": "not held"}
        return self.side.cell(line, when, "none, a loss" if (x.v({"opm": "op", "npm": "np"}.get(line, line), when) or 0) < 0 else "not held")

    def close(self, doc: F._Doc) -> None:
        if self.side.x is not None:
            self.side.close()
        ids = {s["id"]: doc.source(s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")}) for s in self.own.sources}
        for cid, c in self.own.cells.items():
            c = {**c, "source": ids.get(c["source"], c["source"])}
            if c.get("derived"):
                c["derived"] = {**c["derived"], "inputs": [f"{self.letter}y.{i}" for i in c["derived"]["inputs"]]}
            doc.cells[f"{self.letter}y.{cid}"] = c


def _cover(o: _One, end: str) -> str:
    """The cell of how many times the year's operating profit is its finance costs; '' where either is missing or nil."""
    op, fin = o.year(end, "op"), o.year(end, "fin")
    if "cell" not in op or "cell" not in fin:
        return ""
    a, b = (c["cell"].split(".", 1)[1] for c in (op, fin))
    if o.own.cells[a]["value"] <= 0 or o.own.cells[b]["value"] < 1:
        return ""
    o.own.put("cover", D.derive("times", "the year's operating profit divided by its finance costs", [a, b], o.own.cells, "x", o.periods[o.ends.index(end)]))
    return f"{o.letter}y.cover"


_LOSS = re.compile(r"\bloss\b", re.I)
_REASON = re.compile(r"([A-Z][^.;:]{10,90}?\b(?:earn|keep|make)s? (?:only )?(?:a few|little|a small|thin)\b[^.;:,]*)")          # "Contract makers earn a few paise in the rupee"


def _fell(one: Any, line: str) -> bool:
    """Whether the measure is lower than a year earlier in the newest quarter."""
    a, b = (one.quarter(w, line) for w in ("now", "then"))
    v = [one.side.own.cells[c["cell"].split(".", 1)[1]]["value"] for c in (a, b) if "cell" in c]
    return len(v) == 2 and v[0] < v[1]


_ONE_OF = re.compile(r"\b(?:such as|including|like|among them|for example|most exposed\b.*:)\s[^;:.]*$", re.I)


def _acts(s: Dict[str, Any], names: Sequence[str], key: str) -> bool:
    """Whether a report's sentence tells of the asked measure at one of these companies: the company opens it, or stands in the very clause that
    speaks of the measure as more than one of a list ("heavy borrowers such as X are exposed to the cost of debt" says nothing of X's borrowings)."""
    t = s["text"]
    if _REASON.match(t) or s["section"] == "cos":          # the company's own part of the report
        return True
    firsts = [re.escape(n.split()[0]) for n in names]
    if any(re.match(rf"{n}\b", t) for n in firsts):
        return True
    if any(re.search(rf"\b{n}\b.*\b(?:their|whose|its)\b[^;:.]{{0,30}}?{_KEY[key].pattern}", t, re.I) for n in firsts):          # "makers such as X ...; their margins are thin"
        return True
    for clause in re.split(r"[;:]\s|, (?=and |but |while |which )", t):
        if _KEY[key].search(clause) and any(not _ONE_OF.search(clause[:m.start()]) for n in firsts for m in re.finditer(rf"\b{n}\b", clause)):
            return True
    return False


def _behind(who: Sequence[Dict[str, Any]], key: str, ends: Sequence[str], why: bool) -> List[Dict[str, Any]]:
    """What the industry reports say of this measure at these companies: sentences that go beyond the figure itself, none of an older quarter."""
    now = {W.quarter_name(e) for e in ends}
    taxed = {t for w in who if W.counted(str(w.get("symbol") or ""))[0] for t in [(w.get("short") or w["name"]).split()[0]]}          # a year's margin is not set beside a quarter's across a duty
    held: List[Dict[str, Any]] = []
    for w in who:
        for s in ((w.get("words") or {}).get("said") or []) + ((w.get("words") or {}).get("beside") or []):
            if _KEY[key].search(s["text"]) and _LOWHIGH.search(s["text"]) and not _NOT.search(s["text"]) and not (key == "margin" and len(re.findall(r"\d%", s["text"])) > 1 and any(t in s["text"] for t in taxed)) and len(re.findall(r"\bFY\d\d\b", s["text"])) < 3 and (not s["quarters"] or s["quarters"][-1] in now) and s["text"] not in {h["text"] for h in held}:
                held.append(s)
    names = [w.get("short") or w["name"] for w in who]
    held = [s for s in held if _acts(s, names, key)]

    def rank(s: Dict[str, Any]) -> Tuple[Any, ...]:
        t = s["text"]
        both = -sum(n.split()[0] in t for n in names)          # a sentence about every company asked of comes first
        return both, not _LOSS.search(t) if len(who) > 1 else False, -len(set(m.group(0).lower() for m in _LOWHIGH.finditer(t))), len(t)
    out: List[Dict[str, Any]] = []
    for s in sorted(held, key=rank):
        mine = set(re.findall(r"\b[A-Za-z]{5,}\b", s["text"].lower()))
        if all(len(mine & set(re.findall(r"\b[A-Za-z]{5,}\b", o["text"].lower()))) * 2 < len(mine) for o in out):
            out.append(s)
    return out[:3 if why else 2]


def _picture(ones: Sequence[_One], line: str, doc: F._Doc) -> Optional[Dict[str, Any]]:
    """The measure each quarter, a line for each company; for borrowings, one company's bars each year."""
    if line == "debt":
        x = ones[0].years
        if len(ones) > 1 or x is None:
            return None
        at = list(range(max(0, len(ones[0].ends) - 1 - YEARS), len(ones[0].ends)))
        vals = [F._at(x.q["rows"], "borrowings", i) for i in at]
        if sum(v is not None for v in vals) < 3:
            return None
        title = f"{F.whose(ones[0].name)} borrowings each year, {ones[0].periods[at[0]]} to {ones[0].periods[-1]}"
        if vals[0] is not None and vals[-1] is not None and vals[0] > 0:
            own = doc.source(ones[0].own.sources[0]["name"], link=ones[0].own.sources[0]["link"])
            for cid, v, p in (("ch.first", vals[0], ones[0].periods[at[0]]), ("ch.last", vals[-1], ones[0].periods[-1])):
                doc.put(cid, D.cell(v, "inr_cr", p, own))
            title = F.ran(f"{F.whose(ones[0].name)} borrowings", vals[0], vals[-1], "{ch.first}", "{ch.last}", f", {ones[0].periods[at[0]]} to {ones[0].periods[-1]}")
        return {"kind": "chart", "form": "bar", "unit": "inr_cr", "title": title, "x": [ones[0].periods[i] for i in at],
                "series": [{"name": "Borrowings", "values": vals}], "source": doc.source(ones[0].own.sources[0]["name"], link=ones[0].own.sources[0]["link"])}
    top = {"opm": "operating_profit", "npm": "net_profit"}[line]
    lines, back = [], []
    for o in ones:
        idx, back, _ = F._series(o.side.q or {}, "net_profit")
        pairs = [(F._at((o.side.q or {})["rows"], top, k), F._at((o.side.q or {})["rows"], "revenue", k)) for k in idx]
        lines.append([round(a / b * 100, 1) if a is not None and b is not None and b > 0 else None for a, b in pairs])
    if len({len(v) for v in lines}) != 1 or any(v[-1] is None or sum(u is not None for u in v) < 3 or F._lonely(v) is not None for v in lines):
        return None
    q = ones[0].side.q or {}
    x_ = [F._back(q["ends"][q["i"]], b) for b in back]
    what = "Operating margin" if line == "opm" else "Net profit margin"
    note = f"Percent of sales left {'after running costs' if line == 'opm' else 'for shareholders'}, each quarter" + ("; below zero is a loss." if any((u or 0) < 0 for v in lines for u in v) else ".")
    src = doc.source("FinLit company report, quarterly results, " + ", ".join(o.short for o in ones), link=f"/stocks/{ones[0].who['symbol']}#financials")
    title = f"{what}, {x_[0]} to {x_[-1]}" + ("" if len(ones) > 1 else f": {ones[0].short}")
    if all(v[0] is not None for v in lines):
        if len(ones) == 1:
            for cid, v, p in (("ch.first", lines[0][0], x_[0]), ("ch.last", lines[0][-1], x_[-1])):
                doc.put(cid, D.cell(v, "pct", p, src))
            title = F.ran(f"{F.whose(ones[0].short)} {what.lower()}", lines[0][0], lines[0][-1], "{ch.first}", "{ch.last}", f", {x_[0]} to {x_[-1]}")
        elif len(ones) == 2:
            title = F.both_ran(f"{F.whose(ones[0].short)} {what.lower()}", lines[0][-1] - lines[0][0], F.whose(ones[1].short), lines[1][-1] - lines[1][0], f"from {x_[0]} to {x_[-1]}")
    paper = C._duty([o.side for o in ones])
    if paper:                                              # a line a duty bends says nothing by its two ends
        title, note = f"{what} each quarter, {x_[0]} to {x_[-1]}", f"{note} {C._on_paper(paper)}"
    return {"kind": "chart", "form": "line", "unit": "pct", "title": title, "x": x_,
            "series": [{"name": o.short, "values": v} for o, v in zip(ones, lines)], "source": src, "note": note}


def _once(ones: Sequence[_One], shared: Sequence[str]) -> str:
    """"FY25's net profit held Rs 15,016 crore from a business sold or separated; without it, the net profit margin was 24.2%": said under a table
    that shows a net margin, for each year a large one-off bent; '' when none did."""
    out = []
    for o in ones:
        x = o.years
        for e in shared if x is not None else ():
            i, tag = o.ends.index(e), e[:4]
            for key, v in F.large(x.q["rows"], i):                                                                # type: ignore[union-attr]
                if (x.v("np", tag) or 0) <= 0 or (x.v("rev", tag) or 0) <= 0:                                    # type: ignore[union-attr]
                    continue
                size = x.size("disc" if key == "discontinued_profit" else "exc", tag)[1:-1]                       # type: ignore[union-attr]
                whose = f"{F.whose(o.short)} {o.periods[i]}" if len(ones) > 1 else F.whose(o.periods[i])
                said = f"{whose} net profit held {'a one-off gain of ' if v > 0 else 'a one-off loss of '}{{{o.letter}y.{size}}} from a business sold or separated" if key == "discontinued_profit" else \
                    f"{whose} result held a one-off {'gain' if v > 0 else 'charge'} of {{{o.letter}y.{size}}} before tax"
                own = x.v("npc", tag)                                                                             # type: ignore[union-attr]
                if key == "discontinued_profit" and own is not None and own > 0:
                    x.c("npc", tag), x.c("rev", tag)                                                              # type: ignore[union-attr]
                    o.own.put(f"npmc.{tag}", D.derive("share", "net profit without discontinued operations as a share of revenue", [f"npc.{tag}", f"rev.{tag}"], o.own.cells, "pct", o.periods[i]))
                    said += f"; without it, the net profit margin was {{{o.letter}y.npmc.{tag}}}"
                out.append(said + ".")
    return " ".join(out)


def _said(o: _One, line: str) -> str:
    """"Dixon Technologies' operating margin was 2.7% in the Sep 2026 quarter, against 3.8% a year earlier"."""
    what = "operating margin" if line == "opm" else "net profit margin"
    now, was = o.quarter("now", line), o.quarter("then", line)
    when = o.side.x.period("now")
    same = "cell" in now and "cell" in was and len({o.side.own.cells[c["cell"].split(".", 1)[1]]["value"] for c in (now, was)}) == 1
    if same:
        return f"{F.whose(o.name)} {what} was {{{now['cell']}}} in the {when} quarter, the same as a year earlier"
    if "cell" not in now:
        return f"{o.name} had no {what} in the {when} quarter: it made {'an operating' if line == 'opm' else 'a net'} loss"
    return f"{F.whose(o.name)} {what} was {{{now['cell']}}} in the {when} quarter" + (f", against {{{was['cell']}}} a year earlier" if "cell" in was else ", after a loss a year earlier" if o.side.x.at["then"] is not None else "")


_WORK = re.compile(r"^.+? (makes) (.+ for (?:other brands|other companies))\.$")
_LEAVES = re.compile(r"\b(?:earn|keep|make)s? ((?:a few|a small|little|thin)\b.*)$")


def _thin(o: _One, line: str, does: Any, reason: str, ended: Any) -> str:
    """"Dixon's operating margin was 2.7% ..., after its phone incentive ended; margins are thin in this work: it makes ... for other brands,
    which leaves a few paise in the rupee": only for a company whose own report says that of its work, whose margin fell, and where it fits."""
    work, left = _WORK.match((does or {}).get("text") or ""), _LEAVES.search(reason)
    if line != "opm" or not ended or not work or not left or not _fell(o, line):
        return ""
    told = f"{_said(o, line)}, after its {ended[1]} ended; margins are thin in this work: it {work[1]} {work[2]}, which leaves {left[1]}."
    told = told.replace(F.whose(o.name), F.whose(o.short.split()[0] if o.short.split()[0] in does["text"] else o.short), 1)
    return told if D.words_in(told, o.side.own.cells) <= F.VERDICT_WORDS else ""


def _range(o: _One, line: str, ends: Sequence[str]) -> str:
    """"It was between 3.8% and 4.4% in every year from FY21 to FY26"; '' unless every year has one."""
    got = [(c, e) for e in ends for c in [o.year(e, line)] if "cell" in c]
    if len(got) < 3 or len(got) != len(ends) or o.years is None:
        return ""
    vals = sorted(got, key=lambda t: o.own.cells[t[0]["cell"].split(".", 1)[1]]["value"])
    low, high = vals[0][0]["cell"], vals[-1][0]["cell"]
    return f"between {{{low}}} and {{{high}}} in every year from {o.periods[o.ends.index(ends[0])]} to {o.periods[-1]}"


def measure(who: Sequence[Dict[str, Any]], question: str) -> Optional[Dict[str, Any]]:
    """The document, or None: a lender (its margin is another measure), no figure held, or years that do not line up."""
    want = asked(question)
    if want is None or not 1 <= len(who) <= C.MOST or len({w["symbol"] for w in who}) != len(who) or any(w.get("lender") for w in who):
        return None
    key, line = ("debt", "debt") if want == "debt" else ("margin", "npm" if want == "net margin" else "opm")
    doc = F._Doc(who[0]["symbol"])
    ones = [_One(w, C.LETTERS[i], key, doc, None) for i, w in enumerate(who)]
    if any(o.side.q is None or o.years is None for o in ones) or (key == "debt" and any(A.unsure_debt(w) for w in who)):
        return None
    ends_q = [str(o.side.q["ends"][o.side.q["i"]])[:10] for o in ones]                       # type: ignore[index]
    if len({e[:7] for e in ends_q}) > 1:                      # one has not filed the newest quarter yet: the newest that all hold
        y, m, _ = min(ends_q).split("-")
        ones = [_One(w, C.LETTERS[i], key, doc, (int(m), int(y))) for i, w in enumerate(who)]
        if any(o.side.q is None or str(o.side.q["ends"][o.side.q["i"]])[:7] != min(ends_q)[:7] for o in ones):
            return None
    for o in ones:
        o.side.open()
    shared = sorted(set(ones[0].ends).intersection(*(o.ends for o in ones)))[-1 - YEARS:]
    if len(shared) < 2:
        return None
    one, x, two = ones[0], ones[0].side.x, len(ones) > 1
    name_of = {e: one.periods[one.ends.index(e)] for e in shared}
    # the table: the years, then the newest quarter and the same one a year earlier
    rows: List[Dict[str, Any]] = []
    lines = ("rev", "opm", "npm") if key == "margin" else ("debt", "op")
    label = {"rev": "Sales", "opm": "Operating margin", "npm": "Net profit margin", "debt": "Borrowings", "op": "Operating profit"}
    if two:
        cols = [{"key": o.letter, "label": o.short, "type": "number" if key == "debt" else "percent", "priority": 1, **({"unit": "\u20b9 crore"} if key == "debt" else {})} for o in ones]
        rows = [{"good": "none", "cells": {"when": {"text": name_of[e]}, **{o.letter: o.year(e, line) for o in ones}}} for e in shared]
        if key == "margin":
            rows += [{"good": "none", "cells": {"when": {"text": f"{x.period(w)} quarter"}, **{o.letter: o.quarter(w, line) for o in ones}}} for w in ("then", "now") if x.at[w] is not None]
    else:
        cols = [{"key": k, "label": label[k], "type": "percent" if k in ("opm", "npm") else "number", "priority": 1 if k == line else 2, **({} if k in ("opm", "npm") else {"unit": "\u20b9 crore"})} for k in lines]
        rows = [{"good": "none", "cells": {"when": {"text": name_of[e]}, **{k: one.year(e, k) for k in lines}}} for e in shared]
        if key == "margin":
            rows += [{"good": "none", "cells": {"when": {"text": f"{x.period(w)} quarter"}, **{k: one.quarter(w, k) for k in lines}}} for w in ("then", "now") if x.at[w] is not None]
    if not any("cell" in r["cells"][one.letter if two else line] for r in rows):
        return None
    what = {"opm": "Operating margin", "npm": "Net profit margin", "debt": "Borrowings"}[line]
    table = {"kind": "table", "title": f"{what}: " + (" and ".join(o.short for o in ones) if len(ones) < 3 else "the three") + (", by year and in the newest quarter" if key == "margin" else ", by year"),
             "columns": [{"key": "when", "label": "Period", "type": "text", "priority": 1}, *cols], "rows": rows}
    bent = _once(ones, shared) if key == "margin" and (not two or line == "npm") else ""
    if bent:                                               # a year with a large one-off in it is marked, as a quarter is
        table["note"] = bent
    # line one
    behind = _behind(who, key, ends_q, bool(_WHY.search(question)))
    points: List[Dict[str, Any]] = []
    if key == "debt":
        parts = []
        for o in ones:
            now, was = o.year(shared[-1], "debt"), o.year(shared[0], "debt")
            if "cell" not in now:
                return None
            parts.append(f"{o.name} owed {{{now['cell']}}} to lenders at the end of {name_of[shared[-1]]}" + (f", against {{{was['cell']}}} at the end of {name_of[shared[0]]}" if "cell" in was else ""))
        lead = "; ".join(parts) + "."
        for o in ones:
            now, op = o.year(shared[-1], "debt"), o.year(shared[-1], "op")
            if "cell" in op and "cell" in now:
                a, b = (o.own.cells[c["cell"].split(".", 1)[1]]["value"] for c in (now, op))
                if b > 0:
                    cover = _cover(o, shared[-1])
                    if cover and not two:                  # "can it service it": what it earns beside what the loans cost it
                        lead += f" Its operating profit that year was {{{cover}}} its interest and other finance costs."
                    points.append({"claim": f"{F.whose(o.short)} borrowings are {'less than' if a < b else 'more than'} one year's operating profit.", "meaning": f"It owed {{{now['cell']}}} and earned an operating profit of {{{op['cell']}}} in {name_of[shared[-1]]}.", "about": "size"})
    elif not two:
        lead = _said(one, line)
        span = _range(one, line, shared)
        lead += f". It was {span}." if span else "."
        paid_on = x.taxed("then")
        if paid_on:                                        # a margin on sales that count a duty is not the measure it was a year earlier
            lead = f"{_said(one, line)}. The two are not like for like: its sales count a duty from {paid_on}, which it collects and pays on."
        does = (one.who.get("words") or {}).get("does")
        if does and not paid_on and _WHY.search(question):                     # "why so low": the kind of business it is comes first
            whole = f"{does['text']} Its{lead[len(F.whose(one.name)):]}"
            if lead.startswith(F.whose(one.name)) and D.words_in(whole, {}) <= F.VERDICT_WORDS - 6:
                lead = whole
    else:
        now = [o.quarter("now", line) for o in ones]
        vals = [(ones[i].side.own.cells[c["cell"].split(".", 1)[1]]["value"], i) for i, c in enumerate(now) if "cell" in c]
        if len(vals) == len(ones):
            (hi, i), (lo, j) = max(vals), min(vals)
            head = f"{ones[i].name} keeps more of each rupee of sales than {ones[j].name}" if hi != lo and not len(ones) > 2 else f"{ones[i].name} keeps the most of each rupee of sales" if hi != lo else "They keep the same share of each rupee of sales"
        else:
            head = "Not all of them earned a profit on their sales"
        each = "; ".join(f"{F.whose(o.short)} {'operating' if line == 'opm' else 'net profit'} margin was " + (f"{{{c['cell']}}}" if "cell" in c else "below zero") + (f", against {{{w['cell']}}} a year earlier" if "cell" in w else "")
                         for o, c in zip(ones, now) for w in [o.quarter("then", line)])
        paper = C._duty([o.side for o in ones])
        if paper:                                          # sales counted in two ways: no word on which one keeps more
            head = f"{' and '.join(F.whose(s.short) for s in paper)} sales count a duty from {paper[0].x.duty[1]}, so {'its margin is' if len(paper) == 1 else 'their margins are'} lower on paper"
        lead = f"{head}. In the {x.period('now')} quarter {each}."
        unsaid = " FinLit's figures don't show why." if any(o.who.get("more") for o in ones) else " FinLit's reports give no reason for the gap."
        if len(vals) == len(ones) and hi != lo and not paper and not any(re.search(rf"{re.escape(ones[i].short.split()[0])}.*\b(?:higher|better|more)\b", s["text"]) for s in behind) and D.words_in(lead + unsaid, {}) <= F.VERDICT_WORDS:
            lead += unsaid
    reason = next((m.group(1) for s in behind for m in [_REASON.match(s["text"])] if m), "") if _WHY.search(question) and not two else ""
    if reason and not D.typed_figure(reason) and does and lead.startswith(does["text"]):          # "why": the reason stands in the first line
        whole = f"{does['text']} {reason}. {lead[len(does['text']) + 1:]}"
        short = f"{does['text']} {reason}. {lead[len(does['text']) + 1:].split('. It was between')[0].rstrip('.')}."
        low = "A thin margin comes with the work. " if line == "opm" and re.search(r"\b(?:low|thin|small|poor)\b", question, re.I) else ""
        behind = [s for s in behind if re.search(r"\d", s["text"])] or behind          # the kind of business is told: only what adds a figure to it stays
        lead = next((t for t in (*((low + whole, low + short) if low else ()), whole, short) if D.words_in(t, {}) <= F.VERDICT_WORDS), lead)
    first = set()                                          # the reports the first line rests on
    if reason and reason in lead:                          # told there: the sentence it came from keeps only what it adds
        for n, s in enumerate(behind):
            if s["text"].startswith(reason) and (m := re.match(r",? so (a [^:]{10,80}: .+)", s["text"][len(reason):])):
                first.add(W.sourced(doc, s))
                behind[n] = {**s, "text": m[1][0].upper() + m[1][1:]}
    ended = next(((s, m[1]) for s in behind for m in [re.search(rf"\b{re.escape(one.short.split()[0])}'s ([a-z][\w -]{{2,30}}\bincentive) has ended\b", s["text"])] if m), None) if not two and key == "margin" else None
    whole_why = _thin(one, line, does, reason, ended) if not two and key == "margin" and reason and not x.taxed("then") else ""
    if whole_why:                                          # the figure and when it fell, then why such margins are thin, in one sentence
        lead = whole_why
        first |= {W.sourced(doc, does), W.sourced(doc, {**ended[0], "text": f"after its {ended[1]} ended"})}                       # type: ignore[index]
        behind = [s for s in behind if s is not ended[0]] or behind                                       # type: ignore[index]
    elif ended and " quarter, against " in lead and _fell(one, line) and not x.taxed("then"):
        told_ = f"after its {ended[1]} ended"              # when it happened, not why the margin fell
        if D.words_in(f"{lead} {told_}", {}) > F.VERDICT_WORDS:
            lead = lead.replace("A thin margin comes with the work.", "Thin margins come with the work.")
        if D.words_in(f"{lead} {told_}", {}) <= F.VERDICT_WORDS:
            lead = lead.replace(" quarter, against ", f" quarter, {told_}, against ", 1)
            first.add(W.sourced(doc, {**ended[0], "text": told_}))
            behind = [s for s in behind if s is not ended[0]] or behind
    if _WHY.search(question) and not behind:
        lead += " FinLit's figures don't show why." if any(o.who.get("more") for o in ones) else " FinLit holds no stated reason for it."
    # what lies in the figures themselves
    if key == "margin":
        for o in ones:
            s, top = o.side, "op" if line == "opm" else "np"
            a, b = s.pct("rev"), s.pct(top)
            if a is not None and b is not None and abs(a - b) >= 1 and not s.x.taxed("then"):
                word = "operating profit" if top == "op" else "net profit"
                points.append({"claim": f"{F.whose(o.short) + ' ' if two else 'Its '}{word} {'grew' if b > 0 else 'fell'} {'faster' if b > a else 'more slowly' if b > 0 else 'while sales ' + ('rose' if a > 0 else 'fell')}{' than sales' if b > 0 else ''}.",
                               "meaning": f"Sales {F._moved(a)} {s.by('rev')} and {word} {F._moved(b)} {s.by(top)} on a year earlier, in the {s.x.period('now')} quarter.", "about": "arithmetic"})
        if two:
            for o in ones:
                span = _range(o, line, shared)
                if span:
                    points.append({"claim": f"{F.whose(o.short)} margin was {span}.", "about": "years"})
    points.append({"claim": MEANS[key][0], "meaning": MEANS[key][1], "about": "meaning"})
    for o in ones:                                             # what each one does stands first: a margin belongs to a kind of business
        does = (o.who.get("words") or {}).get("does")
        if does and key == "margin" and len(points) < 5 and does["text"] not in lead and not whole_why:
            W.sourced(doc, does)
            points.insert(ones.index(o), {**D.claimed(does["text"], {}, f"What {o.short} does"), "about": "business"})
    if len(points) < 2:
        points = []
    near = answerpeers.margins(doc, one.who, one.who["near"], line) if not two and key == "margin" and one.who.get("near") else None
    if near:                                               # asked against its peers: theirs come first, its own quarter after
        both = f"{near[1]} {lead}"
        lead = both if D.words_in(both, {}) <= F.VERDICT_WORDS else near[1]
        year = str(one.who["ratios"]["latest"][line]["period"])
        if x.duty[1] and x.duty[0] <= shared[-1] and D.words_in(lead, {}) <= F.VERDICT_WORDS - 14:
            lead += f" Its {year} sales count a duty from {x.duty[1]}, so its margin is a little lower on paper."
    picture = _picture(ones, line, doc)
    for o in ones:
        o.close(doc)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": lead}, {"kind": "scope", "text": f"{', '.join(o.name for o in ones)}: years {name_of[shared[0]]} to {name_of[shared[-1]]}" + (
        f" and the quarter ended {D.day(ends_q[0] if len({e[:7] for e in ends_q}) == 1 else min(ends_q))}" if key == "margin" else "") + f"; {', '.join(dict.fromkeys(o.side.q['basis'] for o in ones))}." + (" The peers are the ones its FinLit report lists." if near else "")}, *([near[0]] if near else []), table]     # type: ignore[index]
    if picture:
        blocks.append(picture)
    if behind:
        said = W.told(doc, f"What lies behind {'the margin' if key == 'margin' else 'the borrowings'}", [("", s) for s in behind])
        blocks += [said] if said else []
    if points:
        blocks.append({"kind": "points", "title": "What to know", "items": points[:5]})
    used = {i for b in blocks for i in D._cell_ids(b)} | set(D.refs(lead))
    todo = list(used)
    while todo:
        new = [i for i in ((doc.cells.get(todo.pop()) or {}).get("derived") or {}).get("inputs", []) if i not in used]
        used.update(new)
        todo += new
    cells = {k: v for k, v in doc.cells.items() if k in used}
    texts = {s["text"] for s in behind}
    told = {c["source"] for c in cells.values()} | {b.get("source") for b in blocks} | {i.get("source") for b in blocks for i in b.get("items") or [] if isinstance(i, dict)}
    told |= {W.sourced(doc, d) for o in ones for d in [(o.who.get("words") or {}).get("does")] if d and (d["text"] in lead or any(d["text"] in (p["claim"], p.get("meaning")) or d["text"].startswith(p["claim"].rstrip(".")) for p in points)) and d["text"] not in texts} | first
    ask = [f"What went well and what did not in {F.whose(one.name)} latest results?", f"How has {one.name} changed over the last five years?", "What is operating margin?" if key == "margin" else "What is debt to equity?"]
    return {"v": D.VERSION, "type": "measure", "subject": {"kind": "company", "id": one.who["symbol"], "name": one.name}, "private": False, "cells": cells,
            "blocks": [*blocks, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in told]}, {"kind": "followups", "items": [{"text": t} for t in ask]}]}
