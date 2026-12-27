"""The phrases an outside writer may place in an answer, by slot (the coordinator, 27 Dec 2026: "we change what the writer is ALLOWED to write, so
that a wrong line can't be built"). The writer never names a measure, a period, a direction or a company itself: it writes a slot, "{f:q.np.vs}",
and the code prints the whole phrase from the answer document's cells: "consolidated net profit fell 48.7% to ₹344 crore in the Sep 2026 quarter
from ₹670 crore in the Sep 2025 quarter".

    offers(doc, names)  {slot: Offer} for every phrase the document can print: a figure's level ("now", "then", ...), its change against the
                        earlier figure ("vs", "change"), a share in words ("share"), a multiple ("times"), and, in a comparison, one measure
                        at each company ("pair"). Each phrase carries its period and its basis.
    render(doc, slot)   the phrase as the member reads it (its cells' displays), or None for a slot the document does not offer.

The phrases are made from the cells alone, with the same words as the designed answers (answerfill: "rose"/"fell", a loss that "narrowed" or
"widened", "turned to a loss"); cells a phrase needs and the document lacks (a change, the size of a loss) are worked out with answerdoc.derive,
so validate() checks them like any other. Rulings that travel with the cells: a one-off line (exceptional items, profit without them) is never
paired and never leads; a pair is only of the same measure, period, basis and unit at every company; no phrase says highest, fastest or first.
Pure: tested over every example document (tests/test_answer_slots.py)."""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D

# a line's name when the document's own table does not give one (answerfill._Lines.names, not a lender's)
NAMES = {"rev": "Revenue", "oi": "Other income", "inc": "Total income", "exp": "Total expenses", "op": "Operating profit", "opm": "Operating margin",
         "npm": "Net profit margin", "fin": "Interest paid", "nii": "Net interest income", "dep": "Depreciation", "oth": "All other costs",
         "exc": "Exceptional items, before tax", "pbt": "Profit before tax", "pbx": "Profit before tax, without one-off items", "tax": "Tax",
         "np": "Net profit", "npc": "Net profit without discontinued operations", "eps": "Earnings per share", "debt": "Borrowings",
         "fcf": "Free cash flow", "taxs": "Tax as a share of profit before tax", "ois": "Other income as a share of profit before tax"}
# the shorter everyday name of a line, for the short phrases of line one, used only where the document calls the line by its usual name
SHORT = {"pbt": "pre-tax profit", "npm": "net margin", "exp": "expenses", "inc": "income", "fin": "interest costs", "taxs": "tax rate",
         "pbx": "pre-tax profit without one-offs", "nii": "net interest income"}
PROFITS = frozenset({"op", "nii", "pbt", "pbx", "np", "npc"})            # below zero these read as a loss (answerfill.PROFITS, without eps)
LOSS = {"np": "net loss", "pbt": "loss before tax", "pbx": "loss before tax without one-off items", "op": "operating loss", "npc": "net loss without "
        "discontinued operations", "nii": "loss after interest"}
ONE_OFF = frozenset({"exc", "pbx", "disc", "npc"})                       # never paired, never the lead (the coordinator's rulings)
RATIOS = {"taxs", "ois", "fins", "cov"}                  # a ratio of two lines: never line one
LEVELS = re.compile(r"^(?:now|then|prev|peak|low|high|y\d*)$")
_MON = "|".join(D.MONTHS)


@dataclass
class Offer:
    slot: str
    kind: str                              # level, vs, change, share, times, pair
    text: str                              # the phrase with "{cell}" for each figure
    cells: List[str] = field(default_factory=list)
    measure: str = ""                      # the line it is about ("np")
    company: str = ""                      # "" in a one-company document
    lead: bool = True                      # may stand in line one


# ------------------------------------------------------------------------------------------------ periods
def when(period: str) -> Optional[str]:
    """The period of a cell as words inside a phrase ("in the Sep 2026 quarter", "in FY26", "over the last 12 months"), or None for one the
    phrases do not know: no phrase is offered for it."""
    p = " ".join(str(period or "").split())
    if re.fullmatch(rf"(?:{_MON}) (?:19|20)\d\d(?: quarter)?", p):
        return f"in the quarter ended {p.removesuffix(' quarter')}"          # "the Sep 2026 quarter" reads like a month (B7)
    if re.fullmatch(rf"(?:{_MON})[\u2013-](?:{_MON}) (?:19|20)\d\d", p):
        return f"in the {p} quarter"
    if re.fullmatch(r"FY\d{2}", p):
        return f"in {p}"
    if re.fullmatch(rf"(?:{_MON}) (?:19|20)\d\d to (?:{_MON}) (?:19|20)\d\d|FY\d{{2}} to FY\d{{2}}", p):
        return f"from {p}"
    if re.fullmatch(r"last \d+ months|over \d+ years", p):
        return p if p.startswith("over") else f"over the {p}"
    if re.fullmatch(rf"[Aa]s of \d{{1,2}} (?:{_MON}) (?:19|20)\d\d", p):
        return "a" + p[1:]
    if re.fullmatch(rf"the year to \d{{1,2}} (?:{_MON}) (?:19|20)\d\d", p):
        return f"in {p}"
    if re.fullmatch(rf"\d{{1,2}} (?:{_MON}) (?:19|20)\d\d", p):
        return f"on {p}"
    return None


def fy_quarter(period: str) -> Optional[str]:
    """"Q2 FY27" for a quarter held as "Sep 2026" or "Jul–Sep 2026" (India's year ends in March); "FY26" as it is; None otherwise. For the short
    phrases of line one."""
    p = " ".join(str(period or "").split())
    if re.fullmatch(r"FY\d{2}", p):
        return p
    m = re.fullmatch(rf"(?:(?:{_MON})[\u2013-])?({_MON}) ((?:19|20)\d\d)(?: quarter)?", p)
    if not m:
        return None
    month = D.MONTHS.index(m.group(1)) + 1
    if month % 3:
        return None                                      # not a quarter's last month
    year = int(m.group(2))
    return f"Q{(month - 4) % 12 // 3 + 1} FY{(year + 1 if month >= 4 else year) % 100:02d}"


def _gap(now: str, then: str) -> Optional[str]:
    """"the year" when the earlier figure is a year before the later, "the quarter" when a quarter before; None otherwise."""
    a, b = fy_quarter(now), fy_quarter(then)
    if not a or not b:
        return None
    if a.startswith("FY") and b.startswith("FY"):
        return "the year" if int(a[2:]) - int(b[2:]) == 1 else None
    if a.startswith("Q") and b.startswith("Q"):
        qa, ya = int(a[1]), int(a[-2:])
        qb, yb = int(b[1]), int(b[-2:])
        n = (ya * 4 + qa) - (yb * 4 + qb)
        return "the year" if n == 4 else "the quarter" if n == 1 else None
    return None


def _against(now: str, then: str) -> Optional[str]:
    a, b = when(now), when(then)
    if not a or not b:
        return None
    return f"{a}, against {b.removeprefix('in ').removeprefix('on ')}" if a != b else None


# ------------------------------------------------------------------------------------------------ names
def _base(cid: str) -> Tuple[str, str]:
    """("q.np", "now") of "q.np.now"; ("rev", "now") of "rev.now"."""
    base, _, w = cid.rpartition(".")
    return base, w


def _measure(base: str) -> str:
    return re.sub(r"^(?:[a-cqy]|own)\.", "", base)


def _company_key(base: str) -> str:
    m = re.match(r"^([a-c])\.", base)
    return m.group(1) if m else ""


def _names(doc: Dict[str, Any]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """(measure base -> its name, company key -> its name), from the document's own tables, else the usual names."""
    lines: Dict[str, str] = {}
    who: Dict[str, str] = {}
    for b in doc.get("blocks") or []:
        if b.get("kind") != "table":
            continue
        for col in b.get("columns") or []:
            if col.get("key") in ("a", "b", "c") and col.get("label"):
                who[col["key"]] = str(col["label"])
        for r in b.get("rows") or []:
            cells = r.get("cells") or {}
            name = str((cells.get("name") or {}).get("text") or "")
            if not name or D.REF.search(name):
                continue
            name = re.sub(r",\s*[^,]*(?:\d|months|years|quarter)[^,]*$", "", name).strip()
            for k, v in cells.items():
                if isinstance(v, dict) and v.get("cell"):
                    base = _base(v["cell"])[0]
                    lines.setdefault(_measure(base), name)
    return lines, who


def _low(name: str) -> str:
    """A name inside a sentence: "Net profit" -> "net profit"; "EBITDA" and "ROCE" stay."""
    return name[0].lower() + name[1:] if len(name) > 1 and name[1].islower() else name


def whose(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


# ------------------------------------------------------------------------------------------------ the phrases
class _Maker:
    def __init__(self, doc: Dict[str, Any], names: Optional[Dict[str, str]] = None):
        self.doc = doc
        self.cells: Dict[str, Any] = doc["cells"]
        self.lines, self.who = _names(doc)
        if names:
            self.who.update({k: v for k, v in names.items() if v})
        subj = doc.get("subject") or {}
        self.one = subj.get("kind") == "company"
        self.out: Dict[str, Offer] = {}
        # the basis is said once, in the scope line, when every figure has the same one (B7: "consolidated" in every phrase is noise); in
        # each phrase otherwise
        bases = {c.get("basis") for c in self.cells.values() if isinstance(c, dict)} - {None}
        scope = " ".join(str(b.get("text") or "") for b in doc.get("blocks") or [] if b.get("kind") == "scope")
        self.say_basis = not (len(bases) == 1 and next(iter(bases)) in scope)

    def name(self, base: str) -> Optional[str]:
        m = _measure(base)
        n = self.lines.get(m) or NAMES.get(m)
        return _low(n) if n else None

    def subject(self, base: str, loss: bool = False, short: bool = False) -> Optional[str]:
        """"consolidated net profit" / "Maruti Suzuki's standalone revenue" for a line's cells."""
        m = _measure(base)
        n = LOSS.get(m) if loss else self.name(base)
        if short and not loss and n and m in SHORT and n == _low(NAMES.get(m, "")):
            n = SHORT[m]
        if not n:
            return None
        c = next((self.cells[f"{base}.{w}"] for w in ("now", "y", "then") if f"{base}.{w}" in self.cells), None)
        basis = (c or {}).get("basis")
        n = f"{basis} {n}" if basis in D.BASES and self.say_basis else n
        k = _company_key(base)
        if k:
            co = self.who.get(k)
            if not co:
                return None
            n = f"{whose(co)} {n}"
        return n

    def add(self, slot: str, kind: str, text: str, cells: Sequence[str], base: str, lead: bool = True) -> None:
        m = _measure(base)
        if kind == "short" and (m in ONE_OFF or m in RATIOS):     # a ratio of two lines does not lead
            return                                               # a short phrase is for line one, which a one-off line never leads
        self.out[slot] = Offer(slot, kind, text, list(cells), m, self.who.get(_company_key(base), ""), lead and m not in ONE_OFF)

    def derive(self, cid: str, op: str, formula: str, inputs: Sequence[str], unit: str, period: str, **kw: Any) -> str:
        if cid not in self.cells:
            self.cells[cid] = D.derive(op, formula, list(inputs), self.cells, unit, period, **kw)
        return cid

    def level(self, cid: str) -> None:
        base, w = _base(cid)
        c = self.cells[cid]
        if (c.get("derived") or {}).get("op") not in (None, "sum", "share") or c.get("unit") == "text" or not isinstance(c.get("value"), (int, float)):
            return
        at, who = when(c.get("period")), self.subject(base)
        if not at or not who:
            return
        v = c["value"]
        if _measure(base) in PROFITS and v < 0 and c["unit"] == "inr_cr":
            size = self.derive(f"{base}.size{w}", "size", "the size of the loss", [cid], "inr_cr", c["period"])
            lw = self.subject(base, loss=True)
            if lw:
                self.add(f"f:{base}.{w}", "level", f"{lw} {_be(lw)} {{{size}}} {at}", [size], base)
                q = fy_quarter(c.get("period"))
                if q and w == "now":
                    self.add(f"f:{base}.short", "short", f"{lw} {_be(lw)} {{{size}}} in {q}", [size], base)
            return
        self.add(f"f:{base}.{w}", "level", f"{who} {_be(who)} {{{cid}}} {at}", [cid], base)
        q = fy_quarter(c.get("period"))
        if q and w == "now":
            sw = self.subject(base, short=True) or who
            self.add(f"f:{base}.short", "short", f"{sw} {_be(sw)} {{{cid}}} in {q}", [cid], base)

    def versus(self, base: str, early: str) -> None:
        now, then = f"{base}.now", f"{base}.{early}"
        a, b = self.cells.get(now), self.cells.get(then)
        level = lambda c: (c.get("derived") or {}).get("op") in (None, "share")          # noqa: E731  (a margin is a level too)
        if not a or not b or not level(a) or not level(b) or a.get("unit") != b.get("unit") or a.get("basis") != b.get("basis"):
            return
        x, y = a.get("value"), b.get("value")
        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            return
        span = _against(a["period"], b["period"])
        who = self.subject(base)
        if not span or not who:
            return
        unit, m = a["unit"], _measure(base)
        q = "" if early == "then" else "q"
        tag = "vs" if early == "then" else "vsprev"
        period = f"{a['period']} against {b['period']}"
        a_at, b_at = when(a["period"]), when(b["period"])
        if m in PROFITS and unit == "inr_cr" and (x < 0 or y < 0):
            sx = self.derive(f"{base}.sizenow", "size", "the size of the amount", [now], "inr_cr", a["period"])
            sy = self.derive(f"{base}.size{early}", "size", "the size of the amount", [then], "inr_cr", b["period"])
            lw = self.subject(base, loss=True)
            if not lw:
                return
            if x < 0 and y < 0:
                verb = "narrowed" if x > y else "widened" if x < y else "was unchanged"
                text = f"{lw} {verb} to {{{sx}}} {a_at} from {{{sy}}} {b_at}" if x != y else f"{lw} {_be(lw)} unchanged at {{{sx}}} {a_at}"
            elif x < 0:
                text = f"{who} turned to a loss of {{{sx}}} {a_at} from a profit of {{{sy}}} {b_at}"
            else:
                text = f"{who} turned to a profit of {{{sx}}} {a_at} from a loss of {{{sy}}} {b_at}"
            self.add(f"f:{base}.{tag}", "vs", text, [sx, sy], base)
            gap, qa = _gap(a["period"], b["period"]), fy_quarter(a["period"])
            if gap and qa:
                short = (f"{lw} {verb} on {gap} to {{{sx}}} in {qa}" if x < 0 and y < 0 and x != y else
                         f"{who} turned to a loss of {{{sx}}} in {qa}" if x < 0 <= y else
                         f"{who} turned to a profit of {{{sx}}} in {qa}" if y < 0 <= x else "")
                if short:
                    self.add(f"f:{base}.short{'' if early == 'then' else 'prev'}", "short", short, [sx], base)
            return
        if x == y:
            self.add(f"f:{base}.{tag}", "vs", f"{who} {_be(who)} unchanged at {{{now}}} {a_at} against {b_at.removeprefix('in ').removeprefix('on ')}", [now], base)
            return
        verb = "rose" if x > y else "fell"
        if unit in ("pct", "pct2"):
            chg = self.derive(f"{base}.{q}chg", "difference", "the later share less the earlier one", [now, then], "pp2" if unit == "pct2" else "pp",
                              period, signed=True)
        elif unit in ("inr_cr", "inr", "count", "x", "days") and x > 0 and y > 0:
            chg = self.derive(f"{base}.{q}chg", "growth", "the change in percent", [now, then], "pct", period, signed=True)
        else:
            return
        if (self.cells[chg].get("derived") or {}).get("inputs") != [now, then]:
            return                                               # the document's own cell of that name compares something else
        by = self.derive(f"{base}.{q}by", "size", "the size of the change", [chg], self.cells[chg]["unit"], period)
        self.add(f"f:{base}.{tag}", "vs", f"{who} {verb} {{{by}}} to {{{now}}} {a_at} from {{{then}}} {b_at}", [by, now, then], base)
        self.add(f"f:{base}.change{'' if early == 'then' else 'prev'}", "change", f"{who} {verb} {{{by}}} {span}", [by], base)
        gap, qa = _gap(a["period"], b["period"]), fy_quarter(a["period"])
        if gap and qa:
            sw = self.subject(base, short=True) or who
            self.add(f"f:{base}.short{'' if early == 'then' else 'prev'}", "short", f"{sw} {verb} {{{by}}} on {gap} to {{{now}}} in {qa}", [by, now], base)

    def share(self, cid: str) -> None:
        base, w = _base(cid)
        c = self.cells[cid]
        d = c.get("derived") or {}
        if d.get("op") != "share" or len(d.get("inputs") or []) != 2:
            return
        top, bottom = (_base(i)[0] for i in d["inputs"])
        tn, bn, at = self.subject(top), self.name(bottom), when(c.get("period"))
        tv = (self.cells.get(d["inputs"][0]) or {}).get("value")
        if not tn or not bn or not at or not isinstance(tv, (int, float)) or tv < 0:
            return
        self.add(f"f:{base}.{w}.share", "share", f"{tn} {_be(tn)} {{{cid}}} of {bn} {at}", [cid], base)

    def times(self, cid: str) -> None:
        base, w = _base(cid)
        c = self.cells[cid]
        d = c.get("derived") or {}
        got = d.get("inputs") or []
        if d.get("op") != "times" or len(got) != 2 or _base(got[0])[0] != base or _base(got[1])[0] != base:
            return
        a, b = (self.cells.get(i) or {} for i in got)
        if not all(isinstance(x.get("value"), (int, float)) and x["value"] > 0 for x in (a, b)):
            return
        who, a_at, b_at = self.subject(base), when(a.get("period")), when(b.get("period"))
        if not who or not a_at or not b_at:
            return
        self.add(f"f:{base}.{w}", "times", f"{who} {a_at} {_be(who)} {{{cid}}} its level {b_at}", [cid], base)

    def pairs(self) -> None:
        """One measure at every company of a comparison: same measure, period, basis and unit, every side held."""
        groups: Dict[Tuple[str, str], Dict[str, str]] = {}
        for cid in self.cells:
            base, w = _base(cid)
            k = _company_key(base)
            if k:
                groups.setdefault((_measure(base), w), {})[k] = cid
        keys = sorted(self.who)
        for (m, w), side in groups.items():
            if m in ONE_OFF or len(keys) < 2 or set(side) != set(keys):
                continue
            cs = [self.cells[side[k]] for k in keys]
            if len({(c.get("period"), c.get("basis"), c.get("unit")) for c in cs}) != 1 or cs[0].get("unit") == "text":
                continue
            if any(not isinstance(c.get("value"), (int, float)) for c in cs):
                continue
            if m in PROFITS and any(c["value"] < 0 for c in cs):
                self.loss_pair(m, w, keys, side, cs)
                continue
            n = self.name(m)
            op = (cs[0].get("derived") or {}).get("op")
            at = when(cs[0]["period"]) if op != "growth" else _against(*cs[0]["period"].split(" against ")) if " against " in cs[0]["period"] else None
            if not n or not at or op in ("difference", "change", "rest", "sum", "times") and not LEVELS.match(w):
                continue
            basis = cs[0].get("basis")
            n = f"{basis} {n}" if basis in D.BASES and self.say_basis else n
            if op == "growth" or (op == "size" and False):
                parts = []
                for k in keys:
                    c = self.cells[side[k]]
                    size = self.derive(f"{k}.{m}.{w}.size", "size", "the size of the change", [side[k]], c["unit"], c["period"])
                    parts.append((f"{'rose' if c['value'] > 0 else 'fell' if c['value'] < 0 else 'was unchanged'}"
                                  + (f" {{{size}}}" if c["value"] else ""), self.who[k], size))
                text = f"{n} " + _join([f"{p} at {co}" for p, co, _ in parts]) + f" {at}"
                self.add(f"f:pair.{m}.{w}", "pair", text, [s for _, _, s in parts], m)
                now, _, then = cs[0]["period"].partition(" against ")
                gap, fq = _gap(now, then), fy_quarter(now)
                if gap and fq and m not in RATIOS:            # line one of a comparison: the period said once for both companies
                    short = SHORT.get(m) or self.name(m)
                    short = f"{basis} {short}" if basis in D.BASES and self.say_basis else short
                    said = [p if i == 0 or p.split()[0] != parts[i - 1][0].split()[0] else p.split(" ", 1)[-1] for i, (p, _, _) in enumerate(parts)]
                    text = f"{short} " + _join([f"{p} at {co}" for p, (_, co, _) in zip(said, parts)]) + f" on {gap} in {fq}"
                    self.add(f"f:pair.{m}.{w}.short", "pairshort", text, [s for _, _, s in parts], m)
                continue
            if op == "size" or not LEVELS.match(w) and op not in (None, "share"):
                continue
            text = f"{n} {_be(n)} " + _join([f"{{{side[k]}}} at {self.who[k]}" for k in keys]) + f" {at}"
            self.add(f"f:pair.{m}.{w}", "pair", text, [side[k] for k in keys], m)

    def loss_pair(self, m: str, w: str, keys: Sequence[str], side: Dict[str, str], cs: Sequence[Dict[str, Any]]) -> None:
        """A comparison where a side made a loss: each company's profit or loss as its size, no percentage between them (the coordinator, 27 Dec
        2026): "Reliance Industries made a net profit of ₹X; Vodafone Idea made a net loss of ₹Z in Q2 FY27". The quarter's level only."""
        fq = fy_quarter(cs[0].get("period") or "")
        if w != "now" or (cs[0].get("derived") or {}).get("op") is not None or not fq or m not in LOSS:
            return
        basis = cs[0].get("basis")
        gain, loss = self.name(m), LOSS[m]
        if not gain:
            return
        pre = f"{basis} " if basis in D.BASES and self.say_basis else ""
        parts, used = [], []
        for k, c in zip(keys, cs):
            v = c["value"]
            if v < 0:
                size = self.derive(f"{k}.{m}.{w}.size", "size", "the size of the amount", [side[k]], c["unit"], c["period"])
                parts.append(f"{self.who[k]} made a {pre}{loss} of {{{size}}}")
                used.append(size)
            elif v > 0:
                parts.append(f"{self.who[k]} made a {pre}{gain} of {{{side[k]}}}")
                used.append(side[k])
            else:
                return
        self.add(f"f:pair.{m}.{w}.short", "pairshort", "; ".join(parts) + f" in {fq}", used, m)


def _be(subject: str) -> str:
    """"was", or "were" after a plural name ("sales", "total expenses", "borrowings")."""
    return "were" if re.search(r"(?:sales|expenses|borrowings|costs|items|earnings|holdings|deposits|advances|assets|liabilities)$", subject) else "was"


def _join(parts: Sequence[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def offers(doc: Dict[str, Any], names: Optional[Dict[str, str]] = None) -> Tuple[Dict[str, Any], Dict[str, Offer]]:
    """(the document with any cells the phrases need added, {slot: Offer}). Nothing for a private document."""
    if D.is_private(doc):
        return doc, {}
    doc = copy.deepcopy(doc)
    mk = _Maker(doc, names)
    for cid in list(mk.cells):
        base, w = _base(cid)
        if not base:
            continue
        if LEVELS.match(w):
            mk.level(cid)
        mk.share(cid)
        mk.times(cid)
    for base in sorted({_base(c)[0] for c in list(mk.cells) if _base(c)[1] == "now"}):
        mk.versus(base, "then")
        mk.versus(base, "prev")
    mk.pairs()
    return doc, mk.out


def render(doc: Dict[str, Any], offer: Offer) -> str:
    """The phrase as the member reads it."""
    return D.said(offer.text, doc["cells"])


# ------------------------------------------------------------------------------------------------ the writer's own words (default-deny)
SLOT = re.compile(r"\{([fegnb]):([a-z0-9][a-z0-9_.-]*)\}")
# the only words a writer's own words may use around slots (the coordinator, 27 Dec 2026): joining language, nothing that holds a fact. No number,
# name, date, place, product, measure, direction, cause, count ("two things stand out") or weighing word ("strong", "only", "despite")
ALLOWED = set("""
a an the and or but nor so yet also too as well then here there this that these those it its it's they their them which who whose what when where
while whereas meanwhile however though although even against set by contrast comparison compared same time other hand turn put way short sum words
of in on at to for from with within over across between into onto about after before since during per than like unlike both either neither each
is are was were be been being has have had do does did can could would should may might must shall will not
same period figures figure picture side sides view look looking reads read shows show showed shown says said sees see seen
first second next last finally further furthermore moreover addition additionally besides still rest left right below above following
""".split())
WEIGHING = re.compile(r"\b(?:strong|stronger|strongest|weak|weaker|healthy|unhealthy|worrying|worried|impressive|robust|solid|poor|good|bad|"
                      r"great|only|just|despite|merely|mere|sharp|sharply|steep|steeply|modest|modestly|huge|massive|tiny|slight|slightly|"
                      r"significant|significantly|notably|remarkable|disappointing|encouraging|concerning|alarming)\b", re.I)
COUNTING = re.compile(r"\b(?:one|two|three|four|five|six|several|many|few|couple|pair|both|dozen|half|twice|double|triple)\b", re.I)
CAUSE_WORDS = re.compile(r"\b(?:because|due to|owing to|thanks to|driven by|led by|as a result|caused by|on account of|resulted in|the main reason|"
                         r"the reason|which explains|explains|so that|hence|therefore|thus|since)\b", re.I)
JOINS = re.compile(r"\b(?:while|whereas|even as|set against|against this|by contrast|in contrast|compared with|compared to|unlike)\b", re.I)
HEADINGS = ("The quarter", "What changed", "What management said", "The filings", "How the two compare", "How they compare", "What the terms mean")
# what a cause sentence must name to explain a figure: the figure's own outcome
OUTCOME = {"np": r"profit|earnings|loss", "pbt": r"profit|loss", "op": r"operating profit|ebitda|margin", "opm": r"margin", "npm": r"margin",
           "rev": r"revenue|sales|turnover|income", "exp": r"cost|expense", "fin": r"interest|finance cost|borrowing", "oi": r"other income",
           "debt": r"debt|borrowing", "nii": r"interest income|margin", "inc": r"income"}


def own_words(sentence: str, offered: Dict[str, Offer], evidence: Optional[Dict[str, Dict[str, Any]]] = None) -> List[str]:
    """Why a sentence's own words cannot stand (empty: they can). The sentence may hold slots; outside them only ALLOWED words, and a cause word
    only where an {e} slot in the sentence states a cause of the same outcome as the figure beside it, and "while"/"set against" only between
    slots of one company or one measure."""
    evidence = evidence or {}
    t = " ".join(str(sentence or "").split())
    if t in HEADINGS or t.lstrip("# ").strip() in HEADINGS:
        return []
    slots = SLOT.findall(t)
    faults: List[str] = []
    for k, v in slots:
        if k in ("f",) and f"f:{v}" not in offered:
            faults.append(f"{{f:{v}}}: no such figure phrase")
        if k == "e" and f"e{v}" not in evidence and v not in evidence:
            faults.append(f"{{e:{v}}}: no such sentence")
    words_only = SLOT.sub(" ", t)
    cause = CAUSE_WORDS.search(words_only)
    if cause:
        if not _cause_stands(slots, offered, evidence):
            faults.append(f"\"{cause.group(0)}\": a cause no cited sentence gives for this figure")
        words_only = words_only[:cause.start()] + " " + words_only[cause.end():]
    if re.search(r"\d", words_only):
        faults.append("a number outside a slot")
    for m in WEIGHING.finditer(words_only):
        faults.append(f"\"{m.group(0)}\": a weighing word")
    for m in COUNTING.finditer(words_only):
        faults.append(f"\"{m.group(0)}\": a counting word")
    toks = re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", words_only)
    for i, w in enumerate(toks):
        lw = w.lower().replace("\u2019", "'")
        if lw in ALLOWED and not (w[0].isupper() and i > 0 and not re.search(r"(?:^|[.!?:]\s*)" + re.escape(w) + r"\b", words_only)):
            continue
        if WEIGHING.fullmatch(w) or COUNTING.fullmatch(w):
            continue
        faults.append(f"\"{w}\": not a joining word (a name, measure, period, direction or fact goes in a slot)")
    if JOINS.search(SLOT.sub(" ", t)):
        figs = [offered[f"f:{v}"] for k, v in slots if k == "f" and f"f:{v}" in offered]
        if len(figs) >= 2 and len({o.company for o in figs}) > 1 and len({o.measure for o in figs}) > 1:
            faults.append(f"\"{JOINS.search(SLOT.sub(' ', t)).group(0)}\" joins figures of different companies and different measures")
    return list(dict.fromkeys(faults))


def _cause_stands(slots: Sequence[Tuple[str, str]], offered: Dict[str, Offer], evidence: Dict[str, Dict[str, Any]]) -> bool:
    """A cause word may join a figure to a cited sentence only when that sentence states a cause and names the figure's own outcome (the
    coordinator: "the cause slot's sentence must name the same outcome and give its reason; otherwise the two stand side by side")."""
    from .citecheck import CAUSE_SAID
    figs = [offered[f"f:{v}"] for k, v in slots if k == "f" and f"f:{v}" in offered]
    sents = [evidence.get(f"e{v}") or evidence.get(v) for k, v in slots if k == "e"]
    sents = [s for s in sents if s]
    if not figs or not sents:
        return False
    for o in figs:
        rx = OUTCOME.get(o.measure)
        if not rx:
            return False
        if not any(CAUSE_SAID.search(s["text"]) and re.search(r"\b(?:" + rx + r")", s["text"], re.I) for s in sents):
            return False
    return True


# ------------------------------------------------------------------------------------------------ the answer: line one, why, one thing, the rest
KEPT = ("scope", "nothold", "sources", "followups")                  # code's own blocks: always kept, in their place
NO_REASON = "FinLit holds no stated reason."
MATERIAL = 0.15                                                       # as answerfill: a move larger or smaller by more than this tells another story
WHY_ASKED = re.compile(r"\bwhy\b|\breasons?\b|\bwhat (?:made|makes|drove|drives|explains|caused|lies behind)\b|\bhow (?:did|was|were|has|have)\b[^?]{0,60}"
                       r"\b(?:do|did|done|doing|go|went|gone|fare|fared|quarter|results?|perform\w*)\b|\bresults\b", re.I)


def _largest_part(doc: Dict[str, Any], first: "Offer") -> str:
    """The bridge's largest part in the direction the profit moved, as arithmetic: "Higher interest cost took away the most from the profit
    before tax: {fin.effby}." Only for line one's own company (a single-company document) and a profit line; "" without a bridge."""
    if first.measure not in PROFITS or first.company and first.slot.startswith(("f:a.", "f:b.", "f:c.")):
        return ""
    cells = doc.get("cells") or {}
    for b in doc.get("blocks") or []:
        if b.get("kind") != "bridge" or not isinstance((b.get("total") or {}).get("cell"), str):
            continue
        total = cells.get(b["total"]["cell"]) or {}
        t = total.get("value")
        items = [(cells.get(x.get("cell")) or {}, x) for x in b.get("items") or [] if isinstance(x.get("cell"), str)]
        items = [(c, x) for c, x in items if isinstance(c.get("value"), (int, float)) and isinstance(t, (int, float)) and t and c["value"] * t > 0]
        if not items:
            return ""
        c, x = max(items, key=lambda cx: abs(cx[0]["value"]))
        size = x["cell"] + "by" if x["cell"] + "by" in cells else None
        name = D.said(str(x.get("name") or ""), cells)
        what = D.said(str(b.get("title") or ""), cells).lower().replace("what moved ", "")
        if not size or not name or not what.startswith("the "):
            return ""
        return f"{name} {'added' if t > 0 else 'took away'} the most {'to' if t > 0 else 'from'} {what}: {{{size}}}."
    return ""


def _without_one_offs(cells: Dict[str, Any], first: "Offer") -> str:
    """What the line led by looks like without the one-off items, when the document holds it (pbx: profit before tax less the exceptional
    items) and it tells a different story: the other direction, a loss that narrowed where it widened, or a move larger or smaller by more
    than MATERIAL. Said in the document's own cells, for the same company, quarters and basis as line one. "" otherwise."""
    if first.kind != "short" or first.measure not in ("np", "pbt") or not first.slot.endswith(".short"):
        return ""
    pre = first.slot[2:-len(".short")].rsplit(".", 1)[0] if first.slot.count(".") > 2 else ""
    pre = (pre + ".") if pre and not pre.endswith(".") else pre
    led = f"{pre}{first.measure}"
    now, then, exc = cells.get(f"{pre}pbx.now"), cells.get(f"{pre}pbx.then"), cells.get(f"{pre}exc.now")
    a, b = cells.get(f"{led}.now"), cells.get(f"{led}.then")
    if not (now and then and exc and a and b) or not all(isinstance(c.get("value"), (int, float)) for c in (now, then, exc, a, b)) or not exc["value"]:
        return ""
    if now.get("period") != a.get("period") or then.get("period") != b.get("period") or now.get("basis") != a.get("basis"):
        return ""
    x0, x1, y0, y1 = b["value"], a["value"], then["value"], now["value"]
    better_led, better_core = x1 > x0, y1 > y0
    if y0 > 0 and y1 > 0 and x0 > 0 and x1 > 0:
        g_led, g_core = (x1 - x0) / x0, (y1 - y0) / y0
        if better_led == better_core and abs(g_led - g_core) <= MATERIAL:
            return ""
        verb = "rose" if better_core else "fell"
        by = f"{pre}pbx.by" if f"{pre}pbx.by" in cells else None
        return (f"Without one-off items, profit before tax {verb} {{{by}}} to {{{pre}pbx.now}}." if by else
                f"Without one-off items, profit before tax was {{{pre}pbx.now}}, against {{{pre}pbx.then}}.")
    if y0 < 0 and y1 < 0 and better_led != better_core:
        verb = "narrowed" if better_core else "widened"
        if f"{pre}pbx.sizenow" in cells and f"{pre}pbx.sizethen" in cells:
            return f"Without one-off items, the loss before tax {verb} to {{{pre}pbx.sizenow}} from {{{pre}pbx.sizethen}}."
    return ""
_WHY = re.compile(r"^(?:What lies behind|What is behind)", re.I)


def blocks_offered(doc: Dict[str, Any]) -> Dict[str, int]:
    """{"table": 2, "chart": 3, "chart2": 5, "why": 4, ...}: the document's blocks a writer may choose, by name, to their place in the document. The
    "why" block is the one that says what lies behind the result (FinLit's report, told()), else the company's own words (the quote block)."""
    out: Dict[str, int] = {}
    seen: Dict[str, int] = {}
    for i, b in enumerate(doc.get("blocks") or []):
        k = b.get("kind")
        if k in ("verdict",) + KEPT:
            continue
        seen[k] = seen.get(k, 0) + 1
        out[k if seen[k] == 1 else f"{k}{seen[k]}"] = i
        if "why" not in out and k in ("howtoread", "points") and _WHY.match(str(b.get("title") or "")):
            out["why"] = i
    if "why" not in out:
        q = next((i for i, b in enumerate(doc.get("blocks") or []) if b.get("kind") == "quote"), None)
        if q is not None:
            out["why"] = q
    return out


def _block_cells(b: Dict[str, Any]) -> List[str]:
    return [c for c in D._cell_ids(b)]


def _own(cells: Dict[str, Any], ids: Sequence[str]) -> set:
    return D._own_figures(list(ids), cells)


def compose(doc: Dict[str, Any], written: str, asked: Sequence[str] = (), names: Optional[Dict[str, str]] = None, question: str = "") -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """The writer's choice made into an answer document (the coordinator's frame B, 27 Dec 2026): line one is the short phrase of the figure the
    writer names first, with the reason FinLit holds for it (doc["reason"], kept by answerfill from companywords.cause) or "FinLit holds no
    stated reason."; then the why block; then the first block the writer names (the one thing to look at); then the others it names, in its
    order; then scope, what is not held, sources and follow-ups, as the document has them. The writer's own words go nowhere else.

    (None, {"why": ...}) when the answer cannot be built: a slot that does not exist, no figure for line one, a line one that is not of what
    was asked (`asked`: the lines the question asks about, "np", ...), a part asked with nothing that answers it, or fewer than two slots left.
    A fact told twice is cut where it repeats (a table excepted). The caller then sends the composed answer."""
    if D.is_private(doc):
        return None, {"why": "a private document"}
    full, offered = offers(doc, names)
    menu = blocks_offered(full)
    cells = full["cells"]
    slots = SLOT.findall(str(written or ""))
    bad = [f"{k}:{v}" for k, v in slots if (k == "f" and f"f:{v}" not in offered) or (k == "b" and v not in menu) or k not in ("f", "b")]
    if bad:
        return None, {"why": "unknown slot", "slots": bad}
    figs = [offered[f"f:{v}"] for k, v in slots if k == "f"]
    first = next((o for o in figs if o.kind in ("short", "pairshort") and o.lead), None) or next((o for o in figs if o.lead), None)
    if first is None:
        return None, {"why": "no figure for line one"}
    if asked and first.measure not in asked:
        return None, {"why": "line one is not of what was asked", "asked": list(asked), "led": first.measure}
    reason = full.get("reason") if isinstance(full.get("reason"), dict) else None
    line = render_slot(first)
    held = bool(reason and reason.get("text"))
    if held and first.measure in ("np", "pbt", "op") and reason.get("measure", "np") == first.measure:
        text = f"{line}, {reason['text']}"
    else:
        text = line
    text = text[0].upper() + text[1:]
    text = text if text.endswith(".") else text + "."
    beside = _without_one_offs(cells, first)
    if beside:
        text = f"{text} {beside}"
    if not held and WHY_ASKED.search(str(question or "")):          # said only where the question asks why, or how the quarter went
        most = _largest_part(full, first)                            # the bridge's arithmetic, never a cause; the no-reason line only without it
        text = f"{text} {most or NO_REASON}"
    if D.words_in(text, cells) > 45:
        return None, {"why": "line one longer than 45 words"}
    blocks = full["blocks"]
    picked = list(dict.fromkeys(v for k, v in slots if k == "b" and v != "why"))
    order = ([menu["why"]] if "why" in menu else []) + [menu[v] for v in picked if menu[v] != menu.get("why")]
    told = _own(cells, first.cells)
    out_blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": text}]
    cut: List[str] = []
    for kind in ("scope",):
        out_blocks += [copy.deepcopy(b) for b in blocks if b.get("kind") == kind]
    for i in order:
        b = copy.deepcopy(blocks[i])
        if b["kind"] not in ("table", "chart", "bridge"):           # one point per fact: what line one said is not said again
            b = _without(b, told, cells)
            if b is None:
                cut.append(f"block {i}: only repeats line one")
                continue
            told |= _own(cells, _block_cells(b))
        out_blocks.append(b)
    out_blocks += [copy.deepcopy(b) for b in blocks if b.get("kind") in KEPT and b.get("kind") != "scope"]
    if len(out_blocks) - sum(1 for b in out_blocks if b["kind"] in KEPT) < 2:
        return None, {"why": "fewer than two slots left"}
    shown = {_measure(_base(c)[0]) for b in out_blocks for c in _block_cells(b)} | {first.measure}
    blank = " ".join(str(b.get("text") or "") for b in out_blocks if b["kind"] == "nothold").lower()
    missing = [m for m in asked if m not in shown and (NAMES.get(m) or m).lower() not in blank]
    if missing:
        return None, {"why": "a part asked has nothing that answers it", "missing": missing}
    result = {**{k: v for k, v in full.items() if k not in ("blocks", "reason")}, "blocks": out_blocks}
    faults = D.validate(result)
    if faults:
        return None, {"why": "the document check", "faults": faults[:5]}
    return result, {"led": first.slot, "blocks": [b["kind"] for b in out_blocks], "cut": cut, "reason": bool(reason and reason.get("text"))}


def render_slot(o: Offer) -> str:
    """A slot's phrase with its cells still as marks: the document keeps "{cell}", so the page and validate() read it like any designed answer."""
    return o.text


def _repeats(item: Dict[str, Any], told: set, cells: Dict[str, Any]) -> bool:
    """An item whose figures were all told already (an item with no figure repeats nothing)."""
    ids = [c for v in item.values() if isinstance(v, str) for c in D.refs(v)] + ([item["cell"]] if item.get("cell") else [])
    own = _own(cells, ids)
    return bool(own) and own <= told


def _without(b: Dict[str, Any], told: set, cells: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A block without the items that only repeat facts already told; None when nothing of its own is left."""
    if b["kind"] in ("keyfigures", "points") and isinstance(b.get("items"), list):
        keep = [x for x in b["items"] if not _repeats(x, told, cells)]
        least = 2
        if len(keep) < least:
            return None if len(keep) < len(b["items"]) else b
        b["items"] = keep
        return b
    ids = _own(cells, _block_cells(b))
    return None if ids and ids <= told else b


def listing(doc: Dict[str, Any], names: Optional[Dict[str, str]] = None) -> Tuple[List[str], List[str]]:
    """What the writer is shown to choose from: (each figure that may lead, as "{f:slot}  the phrase as printed", each block it may place, as
    "{b:name}  its kind and heading"). Nothing for a private document: nothing of a member's goes to an outside writer."""
    if D.is_private(doc):
        return [], []
    full, offered = offers(doc, names)
    figs = [f"{{{o.slot}}}  {render(full, o)}" for o in offered.values() if o.kind in ("short", "pairshort") and o.lead]
    menu = []
    for name, i in blocks_offered(full).items():
        b = full["blocks"][i]
        title = D.said(str(b.get("title") or ""), full["cells"]) or {"table": "a table of the figures", "keyfigures": "the key figures",
                                                                      "bridge": "what moved the result", "quote": "the company's own words",
                                                                      "timeline": "what happened when", "definition": "a definition"}.get(b["kind"], b["kind"])
        menu.append(f"{{b:{name}}}  {b['kind']}: {title}")
    return figs, menu


# what a question asks about, as the lines a document names (line one must be of one of them; every one must be answered)
_ASKS = (("npm", r"\bnet (?:profit )?margins?\b"), ("opm", r"\b(?:operating |ebitda )?margins?\b"), ("np", r"\b(?:net )?profits?\b|\bearnings\b|\bpat\b"),
         ("op", r"\boperating profit\b|\bebitda\b"), ("rev", r"\brevenues?\b|\bsales\b|\bturnover\b|\btop ?line\b"),
         ("debt", r"\bdebt\b|\bborrow\w*\b"), ("oi", r"\bother income\b"), ("fin", r"\binterest (?:cost|paid|expense)s?\b"),
         ("exp", r"\b(?:expenses|costs)\b"), ("tax", r"\btax\b"), ("eps", r"\beps\b|\bearnings per share\b"))


def asked_lines(question: str) -> List[str]:
    """The lines a question names ("why did Dixon's profit fall?" -> ["np"]); [] when it names none ("how did Titan do?"), and then any line may
    lead. A margin named with "net" is the net margin, not also the operating one."""
    q = " ".join(str(question or "").lower().split())
    out: List[str] = []
    for key, rx in _ASKS:
        m = re.search(rx, q)
        if not m:
            continue
        if key == "opm" and "npm" in out and not re.search(r"\b(?:operating|ebitda) margin", q):
            continue
        if key == "np" and re.search(r"\b(?:operating|gross) profit\b", q) and not re.search(r"\bnet profit\b|\bprofits? (?:rose|fell|grew)", q):
            continue
        out.append(key)
    return out
