"""The outside writer's answer checked against what it was given, before the member keeps it (WRITER PR 2, the coordinator, 26 Dec 2026: "must
be in before the switch goes on"). Always on for the outside writer's route; no switch.

Each sentence of the answer is checked against the evidence of the same answer (memory.tool_results_of: the cards and blocks read first, the
reads before the writer and its own tool rounds). A sentence is cut, whole, when it states any of these and the evidence does not hold it:

- a figure (figcheck's reading: a number with its unit, in any of the scales a writer uses);
- a date: a day, a month and year, a year, a quarter or financial-year name;
- a rule: a numbered regulation, section, rule or circular, or a regulator said to require, allow, cap or bar something;
- a named person (Mr / Ms / Dr, a role and a name, or a name that "said");
- a forecast about prices, rates or results ("will rise", "is expected to reach", a target price): cut unless the sentence quotes a named,
  dated source that is in the evidence (its date found and its words matched there).

A table row with such a claim is cut; its header stays. When the lead (the answer's first sentence) is cut the answer is not kept at all and
FinLit's own composer answers instead (ask/api.py). A line under the answer says how many sentences were left out and why.

The GENERAL path (no company, nothing from FinLit's data read): a plain explanation passes a deterministic check (no company, date, rule,
person, forecast or advice; figures only inside a worked example) and carries the label GENERAL_LABEL; refused, the Glossary entry or the
honest line answers instead.

Pure functions, no model and no reading (tests/test_writer_safety.py)."""
from __future__ import annotations

import functools
import json
import re
from typing import Any, Dict, FrozenSet, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

from . import figcheck, shape

GENERAL_LABEL = "General explanation, not from a FinLit source."
GLOSSARY_LABEL = "From FinLit's Glossary."              # the coordinator (27 Dec 2026): an answer the Glossary holds names the Glossary
LEARN_LABEL = "From FinLit's Learn pages."
LEFT_OUT = "{n} sentence{s} left out: FinLit could not find {it} in its own data, filings or reports for this answer."
COMPOSED = "FinLit could not confirm the written answer's opening from its own data, so here is what FinLit read for this question:"
HONEST = ("FinLit could not confirm a written answer to this from its own data, filings or reports, so it is not shown. FinLit's Glossary "
          "(finlitventures.com/glossary) explains the common terms.")
MAX_CORPUS = 400_000

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
D_M_Y = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MON})\.?,?\s+((?:19|20)\d{{2}})\b", re.I)
M_D_Y = re.compile(rf"\b({MON})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+((?:19|20)\d{{2}})\b", re.I)
M_Y = re.compile(rf"\b({MON})\.?,?\s+((?:19|20)\d{{2}})\b", re.I)
QFY = re.compile(r"\b([QH][1-4])\s?FY\s?'?(\d{2}|\d{4})\b", re.I)
FY = re.compile(r"\bFY\s?'?(\d{2}|\d{4})(?:\s?[-–/]\s?'?\d{2})?\b", re.I)
YEAR = re.compile(r"(?<![\d.,])((?:19|20)\d{2})(?!\d|[.,]\d|\s?%)")

RULE_NUM = re.compile(r"\b(?:Regulation|Reg\.|Section|Sec\.|Rule|Clause|Circular|Schedule|Article)\s+\d+[A-Z]{0,3}(?:\(\d+\))?", re.I)
REGULATOR = r"(?:SEBI|RBI|IRDAI|PFRDA|MCA|CBDT|NSE|BSE|AMFI|the\s+GST\s+Council|the\s+(?:market\s+)?regulator|the\s+central\s+bank|the\s+government)"
RULE_SAID = re.compile(rf"\b{REGULATOR}\b[^.;]{{0,40}}?\b(?:rules?|requires?|required|mandates?|mandated|allows?|allowed|permits?|permitted|"
                       r"prohibits?|prohibited|bars?|barred|caps?|capped|limits?|limited|norms?|guidelines?|circulars?|regulations?|framework)\b", re.I)
ACTS = re.compile(r"\b(?:Companies Act|Income[- ]tax Act|SEBI \(?LODR\)?|Listing Obligations|Banking Regulation Act|FEMA|SARFAESI|IBC|"
                  r"Insolvency and Bankruptcy Code)\b", re.I)

NAME = r"([A-Z][a-z]+(?:\s+[A-Z]\.)?(?:\s+[A-Z][a-z]+){1,2})"
PERSON = (re.compile(r"\b(?:Mr|Ms|Mrs|Dr|Shri|Smt)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"),
          re.compile(rf"\b(?:CEO|MD|CFO|COO|CTO|[Cc]hairman|[Cc]hairperson|[Ff]ounder|[Cc]o-founder|[Gg]overnor|[Mm]inister|[Pp]romoter|"
                     rf"[Mm]anaging [Dd]irector|[Cc]hief [Ee]xecutive(?: [Oo]fficer)?)\s*,?\s+{NAME}"),
          re.compile(rf"{NAME},\s+(?:the\s+)?(?:company's\s+|bank's\s+|group's\s+)?(?:CEO|MD|CFO|COO|chairman|chairperson|founder|governor|"
                     r"minister|managing director|chief executive)"),
          re.compile(rf"{NAME}\s+(?:said|says|told|noted|stated|added|wrote|explained)\b"))
NOT_PEOPLE = {"finlit", "the", "this", "that", "india", "indian", "nifty", "sensex", "reserve bank", "the company", "management"}

MODAL = (r"(?:will|shall|would|could|may|might|should|is\s+(?:expected|likely|set|poised|projected|forecast|tipped|bound)\s+to|"
         r"are\s+(?:expected|likely|set|poised|projected|forecast|bound)\s+to|expects?\s+(?:\w+\s+){0,2}to|going\s+to|(?:is|are)\s+on\s+track\s+to)")
CHANGE = (r"(?:rise|rises|fall|falls|grow|grows|increase|decrease|improve|decline|recover|reach|touch|hit|cross|double|halve|stay|remain|"
          r"climb|drop|slow|accelerate|expand|contract|cut|hike|raise|ease|soften|firm|rally|crash|correct|outperform|underperform|"
          r"be\s+(?:higher|lower|above|below|stronger|weaker|better|worse))")
TARGET = (r"(?:price|prices|share|shares|stock|stocks|rate|rates|repo|inflation|yield|yields|rupee|profit|profits|revenue|revenues|earnings|"
          r"results|margin|margins|sales|growth|NIM|EBITDA|EPS|dividend|Nifty|Sensex|index|market|markets|valuation|demand|volumes?)")
FORECAST = (re.compile(rf"\b{MODAL}\s+(?:\w+\s+){{0,2}}{CHANGE}\b", re.I),
            re.compile(r"\b(?:target\s+price|price\s+target|forecasts?|projections?|predicts?|predicted|outlook\s+for|will\s+trade\s+at)\b", re.I))
FORECAST_NOUN = re.compile(rf"\b{TARGET}\b", re.I)
GENERIC = re.compile(r"\b(?:if|when|whenever|usually|typically|often|commonly|tends?\s+to|generally|in\s+general|as\s+a\s+rule|in\s+theory)\b", re.I)
SOURCE_WORD = re.compile(r"\b(?:guid\w*|said|says|stated|according\s+to|in\s+its|presentation|call|transcript|results\s+filing|annual\s+report|"
                         r"policy\s+statement|MPC|press\s+release|told|expects|projects|forecast\s+in)\b", re.I)
EXAMPLE = re.compile(r"\b(?:for\s+example|e\.g\.|for\s+instance|say\s+a|suppose|imagine|if\s+a|if\s+you|if\s+the|example|illustrat\w*)\b", re.I)
ADVICE = re.compile(r"\b(?:you\s+should\s+(?:buy|sell|hold|invest|avoid)|(?:a\s+)?good\s+time\s+to\s+(?:buy|sell|invest)|worth\s+buying|"
                    r"we\s+recommend|i\s+recommend|recommend(?:ed)?\s+(?:buying|selling)|buy\s+now|sell\s+now)\b", re.I)

STOP = set("""about above after again against also among another because been before being below between both but came come could does doing
down during each even every from further have having here into itself just like made make many more most much must only other over same
should some such than that their them then there these they this those through under until very were what when where which while will with
would your yours company companies quarter year years last latest month months""".split())
INITIAL = re.compile(r"(?:^|\s)[A-Z]\.$")
ABBREV = re.compile(r"\b(?:Rs|Ltd|Co|No|vs|e\.g|i\.e|Mr|Ms|Mrs|Dr|Inc|approx|Reg|Sec|Smt|St|Jr|Sr|p)\.$", re.I)


# ------------------------------------------------------------------------------------------------ the evidence
class Evidence:
    """What the answer read, once: the numbers (figcheck.Sources) and the plain text, lowercased with spaces closed up, and its sentences."""

    def __init__(self, reads: Sequence[Tuple[str, Dict[str, Any], Any]]):
        self.sources = figcheck.Sources(reads)
        self._periods: Dict[str, List[Tuple[float, FrozenSet[str]]]] = {}
        for name, args, res in reads:
            owner = str((args or {}).get("symbol") or "").upper()
            if not owner:
                continue
            try:
                data = json.loads(res) if isinstance(res, str) else res
            except (TypeError, ValueError):
                data = None
            if isinstance(data, dict) and isinstance(data.get("text"), str):
                try:
                    data = json.loads(data["text"])
                except (TypeError, ValueError):
                    pass
            if isinstance(data, (dict, list)):
                self._periods.setdefault(owner, []).extend(period_map(data))
        parts, n = [], 0
        for _, _, res in reads:
            t = res if isinstance(res, str) else json.dumps(res, default=str, ensure_ascii=False) if res is not None else ""
            t = t.replace("\\n", " ").replace("\\u20b9", "₹")
            parts.append(t[: max(0, MAX_CORPUS - n)])
            n += len(parts[-1])
            if n >= MAX_CORPUS:
                break
        self.text = " ".join(" ".join(parts).split())
        self.low = self.text.lower()
        self._sentences: Optional[List[set]] = None

    def held(self, value: float, decimals: int, unit: str, named: FrozenSet[str] = frozenset()) -> Optional["Held"]:
        """The figure as held: whose (the read's company, else the read) and its periods (those the read gives it, best those the sentence
        names), or None when no read holds it."""
        idx = self.sources.find(value, decimals, figcheck.SCALES[unit])
        if idx is None:
            return None
        name, args = self.sources.reads[idx]
        owner = str(args.get("symbol") or "").upper() or f"#{idx}"
        periods: Set[str] = set()
        for n, nm in self._periods.get(owner, []):
            if any(figcheck._same(n * k, abs(value), decimals) for k in figcheck.SCALES[unit]):
                periods |= nm
        return Held(abs(value), unit, owner, frozenset(periods))

    def has(self, s: str) -> bool:
        return bool(s) and " ".join(s.lower().split()) in self.low

    def sentences(self) -> List[set]:
        if self._sentences is None:
            self._sentences = [w for w in (_content(x) for x in re.split(r"(?<=[.!?;])\s+|\s*\|\s*|\"\s*,\s*\"", self.text)) if len(w) >= 2]
        return self._sentences

    def supports(self, sentence: str, need: float = 0.5) -> bool:
        """A sentence of the evidence holds at least `need` of this sentence's content words."""
        words = _content(sentence)
        if len(words) < 2:
            return False
        return any(len(words & s) >= need * len(words) for s in self.sentences())


def _content(s: str) -> set:
    return {w for w in re.findall(r"[a-z][a-z0-9'-]{3,}", (s or "").lower()) if w not in STOP}


def conversation(messages: Sequence[Dict[str, Any]], typed: Sequence[str] = ()) -> List[Tuple[str, Dict[str, Any], Any]]:
    """FinLit's own words on the members' side of the conversation as one more piece of evidence: the company cards and FinLit figures put with
    the question and the notes (a follow-up's carried figures, with their dates). What the member typed (`typed`: the question and the earlier
    questions) is taken out: it is never evidence (writercheck.check takes it as `member`, for "you mentioned" alone). A plain user message
    without the question in it is the member's earlier question or an instruction, not evidence. Tool results are read by memory.tool_results_of.
    Pure."""
    parts: List[str] = []
    typed = [t for t in typed if t and t.strip()]
    for m in messages or []:
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            if typed and not any(t in c for t in typed):
                continue
            parts.append(c)
        elif isinstance(c, (list, tuple)):
            parts += [str(b.get("text") or "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
    text = "\n".join(p for p in parts if p)
    for t in typed:
        text = text.replace(t, " ")
    text = text.strip()
    return [("conversation", {}, text)] if text else []


# ------------------------------------------------------------------------------------------------ the claims of one sentence
def _month_no(m: str) -> int:
    m = m.lower()[:3]
    return next(i for i, x in enumerate(MONTHS) if x.startswith(m)) + 1


def _date_found(ev: Evidence, kind: str, g: Tuple[str, ...]) -> bool:
    if kind == "dmy":
        d, mo, y = int(g[0]), _month_no(g[1]), g[2]
        name = MONTHS[mo - 1]
        variants = [f"{d} {name[:3]} {y}", f"{d} {name} {y}", f"{y}-{mo:02d}-{d:02d}", f"{name[:3]} {d}, {y}", f"{name} {d}, {y}",
                    f"{d:02d} {name[:3]} {y}", f"{d:02d}-{mo:02d}-{y}", f"{d:02d}/{mo:02d}/{y}", f"{name[:4]} {d}, {y}" if name.startswith("sept") else ""]
    elif kind == "my":
        mo, y = _month_no(g[0]), g[1]
        name = MONTHS[mo - 1]
        variants = [f"{name[:3]} {y}", f"{name} {y}", f"{y}-{mo:02d}", f"{name[:3]}-{y}", f"{name[:3]} '{y[2:]}", f"{name[:3]}-{y[2:]}"]
    elif kind == "qfy":                           # Q2 FY27 is the quarter ended September 2026: its own name, or its end month
        q, y = g[0].upper(), g[1][-2:]
        end = {"Q1": (6, -1), "Q2": (9, -1), "Q3": (12, -1), "Q4": (3, 0), "H1": (9, -1), "H2": (3, 0)}.get(q)
        variants = [f"{q} fy{y}", f"{q} fy {y}", f"{q}fy{y}", f"{q} fy20{y}", f"{q} fy'{y}"]
        if end:
            mo, yr = end[0], 2000 + int(y) + end[1]
            variants += [f"{MONTHS[mo - 1][:3]} {yr}", f"{MONTHS[mo - 1]} {yr}", f"{yr}-{mo:02d}"]
    elif kind == "fy":                            # FY26 is the year ended March 2026
        y = g[0][-2:]
        prev = f"{int(y) - 1:02d}"
        variants = [f"fy{y}", f"fy {y}", f"fy20{y}", f"fy'{y}", f"20{prev}-{y}", f"20{prev}–{y}", f"20{prev}-20{y}", f"mar 20{y}",
                    f"march 20{y}", f"20{y}-03"]
    else:                                        # a year alone
        y = g[0]
        variants = [y]
    return any(v and v.lower() in ev.low for v in variants)


def dates_in(sentence: str) -> List[Tuple[str, Tuple[str, ...], str]]:
    """(kind, groups, text) of each date the sentence states; a year inside a fuller date is not counted again. Pure."""
    out: List[Tuple[str, Tuple[str, ...], str]] = []
    taken: List[Tuple[int, int]] = []

    def add(kind: str, rx: re.Pattern, order=None) -> None:
        for m in rx.finditer(sentence):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in taken):
                continue
            g = m.groups()
            out.append((kind, tuple(g[i] for i in order) if order else g, m.group(0)))
            taken.append((m.start(), m.end()))
    add("dmy", D_M_Y)
    add("dmy", M_D_Y, order=(1, 0, 2))
    add("my", M_Y)
    add("qfy", QFY)
    add("fy", FY)
    add("y", YEAR)
    return out


def people_in(sentence: str) -> List[str]:
    out = []
    for rx in PERSON:
        for m in rx.finditer(sentence):
            n = " ".join(m.group(1).split())
            if n.lower() not in NOT_PEOPLE and n not in out:
                out.append(n)
    return out


def is_forecast(sentence: str) -> bool:
    """A forecast about prices, rates or results (a modal and a change of a price, rate or result; a target price; a forecast). A general rule
    with no date and no figure ("when rates rise, bond prices usually fall") is not one. Pure: tested."""
    s = sentence or ""
    if not any(rx.search(s) for rx in FORECAST) or not FORECAST_NOUN.search(s):
        return False
    if GENERIC.search(s) and not dates_in(s) and not figcheck.figures_in(s):
        return False
    return True


SMALL = (2, 3, 4, 5)                             # a split or bonus factor ("adjusted for the 1:1 bonus": half)
ADJUSTED = re.compile(r"\b(?:split|bonus|adjust\w*|sub-?divi\w*|face value)\b", re.I)
YEARS_N = (re.compile(r"\^\s?\(?1\s?/\s?(\d{1,2})\)?"), re.compile(r"\b(\d{1,2})[- ](?:years?|yrs?)\b", re.I))
MONTH3 = {m[:3]: i + 1 for i, m in enumerate(MONTHS)}
PERIOD_KEYS = ("quarter", "period", "periodEnd", "fy", "forFY", "year", "date", "asOf")


class Held(NamedTuple):
    """A figure held for this answer: its value, its unit's SCALES row, whose it is (the read's company, else the read) and its periods."""
    value: float
    unit: str
    owner: str
    periods: FrozenSet[str]


def canon(label: Any) -> Set[str]:
    """A period's names in one spelling: 'FY2026', 'FY 26' -> FY26; 'Q2 FY27' -> Q2FY27; '2026-09-30' and 'Sep 2026' -> Q2FY27 and SEP2026;
    a March end also names its year (FY26). Pure: tested."""
    t = str(label or "")
    out: Set[str] = set()
    for q, y in QFY.findall(t):
        out.add(f"{q.upper()}FY{y[-2:]}")
    for m in FY.finditer(QFY.sub(" ", t)):                  # "Q2 FY27" is the quarter, not the year
        out.add(f"FY{m.group(1)[-2:]}")
    months = [(int(y), int(mo)) for y, mo in re.findall(r"\b((?:19|20)\d{2})-(\d{2})-\d{2}\b", t)]
    months += [(int(y), MONTH3[mo.lower()[:3]]) for mo, y in re.findall(r"\b([A-Za-z]{3,9})\s((?:19|20)\d{2})\b", t) if mo.lower()[:3] in MONTH3]
    for y, mo in months:
        if not 1 <= mo <= 12:
            continue
        fy = y + 1 if mo >= 4 else y
        out.add(f"{MONTHS[mo - 1][:3].upper()}{y}")
        if mo in (3, 6, 9, 12):
            out.add(f"Q{ {6: 1, 9: 2, 12: 3, 3: 4}[mo]}FY{fy % 100:02d}")
        if mo == 3:
            out.add(f"FY{y % 100:02d}")
    return out


def _numbers(o: Any) -> List[float]:
    out: List[float] = []
    for v in (o if isinstance(o, list) else [o]):
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            out.append(abs(float(v)))
        elif isinstance(v, str) and re.fullmatch(r"-?[\d,]+(?:\.\d+)?%?", v.strip()):
            out.append(abs(float(v.strip().rstrip("%").replace(",", ""))))
    return out


def period_map(o: Any, out: Optional[List[Tuple[float, FrozenSet[str]]]] = None) -> List[Tuple[float, FrozenSet[str]]]:
    """(number, its periods) for the numbers a read gives with a period: a table of rows under its "periods" (and "periodEnds"), or a record
    with a quarter, period or date beside its values. Pure: tested."""
    out = [] if out is None else out
    if isinstance(o, dict):
        cols = [o.get(k) for k in ("periods", "periodEnds") if isinstance(o.get(k), list)]
        if cols:
            names = [frozenset(set().union(*(canon(c[i]) for c in cols if i < len(c)))) for i in range(max(len(c) for c in cols))]
            rows = o.get("rows") if isinstance(o.get("rows"), dict) else o
            for v in rows.values():
                if isinstance(v, list) and len(v) == len(names):
                    for x, nm in zip(v, names):
                        out += [(n, nm) for n in _numbers(x)]
        own = frozenset(set().union(*(canon(o[k]) for k in PERIOD_KEYS if k in o and not isinstance(o[k], (dict, list)))))
        if own:
            for v in o.values():
                if not isinstance(v, (dict, list)):
                    out += [(n, own) for n in _numbers(v)]
        for v in o.values():
            if isinstance(v, (dict, list)):
                period_map(v, out)
    elif isinstance(o, list):
        for v in o:
            period_map(v, out)
    return out


def years_named(sentence: str) -> Set[int]:
    """The counts of years a growth rate in this sentence may be over: '^(1/5)', '5-year', '5 years', or the span of two years it names
    (FY21 to FY26: 5). Pure: tested."""
    out = {int(m.group(1)) for rx in YEARS_N for m in rx.finditer(sentence)}
    fys = sorted({int(m.group(1)[-2:]) for m in FY.finditer(sentence)})
    if len(fys) >= 2:
        out.add(fys[-1] - fys[0])
    return {n for n in out if 1 <= n <= 30}


def worked_out(v: float, decimals: int, unit: str, inputs: Sequence["Held"], years: Set[int] = frozenset(), factor: bool = False) -> bool:
    """Whether v (in `unit`, its SCALES row) is worked out again, to the rounding written, from at most two of `inputs` (figures held and written
    in the same sentence) of one company: a sum or difference (in their unit), a ratio (no unit, or x), a % change or share (%), a growth rate
    over a count of years the sentence names (%), or, when the sentence names a split or bonus, one input divided or multiplied by 2 to 5 (in its
    unit). Pure: tested."""
    v = abs(v)
    half = 0.5 * 10 ** (-decimals) + 1e-9 * max(1.0, v)           # rounded as written: 36.33 / 2 = 18.165 is "18.17"
    same = lambda c: abs(abs(c) - v) <= half                       # noqa: E731
    vals = [h for h in inputs if h.value]
    if factor and any(h.unit == unit and (same(h.value * k) or same(h.value / k)) for h in vals for k in SMALL):
        return True
    for i, a in enumerate(vals):
        for b in vals[i + 1:]:
            if a.value == b.value or a.owner != b.owner:
                continue
            for x, y in ((a, b), (b, a)):
                r = x.value / y.value
                if x.unit == y.unit == unit and (same(x.value + y.value) or same(x.value - y.value)):
                    return True
                if unit in ("", "x") and same(r):
                    return True
                if unit == "%" and x.unit == y.unit and (same((r - 1) * 100) or same(r * 100)
                                                         or (r > 0 and any(same((r ** (1 / n) - 1) * 100) for n in years))):
                    return True
    return False


def faults(sentence: str, ev: Evidence, pool: Optional[List["Held"]] = None) -> List[str]:
    """What this sentence states that the evidence does not hold: 'figure 12.4%', 'date March 2027', 'rule Regulation 33', 'person X Y',
    'forecast'. Empty: the sentence stands. `pool` holds the figures held so far in the answer (it grows by this sentence's figures when the
    sentence stands): a figure kept earlier and written again here may be an input. Pure: tested."""
    out: List[str] = []
    pool = pool if pool is not None else []
    named = frozenset(canon(sentence))
    figs = figcheck.figures_in(sentence)
    held: List[Held] = []
    missing = []
    for f in figs:
        unit = figcheck.scale_key(f["unit"], f["money"])
        again = next((p for p in pool if (p.unit == unit or not unit) and figcheck._same(abs(p.value), abs(f["value"]), f["decimals"])), None)
        # a bare number that repeats a figure held earlier ("(59.69 / 18.17)") is that figure, in its unit
        h = (again if not unit and again else None) or ev.held(f["value"], f["decimals"], unit, named) or again
        if h is not None:
            held.append(h)
        else:
            missing.append((f, unit))
    # an input must be of the periods the sentence names (when it names any and the input's are known)
    inputs = [h for h in held if not named or not h.periods or h.periods & named]
    years, factor = years_named(sentence), bool(ADJUSTED.search(sentence))
    for f, unit in missing:
        if worked_out(f["value"], f["decimals"], unit, inputs, years, factor):
            owners = {h.owner for h in inputs}
            held.append(Held(abs(f["value"]), unit, owners.pop() if len(owners) == 1 else "", named))
        else:
            out.append(f"figure {f['text']}")
    dated = []
    for kind, g, txt in dates_in(sentence):
        ok = _date_found(ev, kind, g)
        dated.append(ok)
        if not ok:
            out.append(f"date {txt}")
    for m in RULE_NUM.finditer(sentence):
        if not ev.has(m.group(0)):
            out.append(f"rule {m.group(0)}")
    for m in ACTS.finditer(sentence):
        if not ev.has(m.group(0)):
            out.append(f"rule {m.group(0)}")
    if RULE_SAID.search(sentence) and not RULE_NUM.search(sentence) and not ev.supports(sentence):
        out.append("rule " + RULE_SAID.search(sentence).group(0)[:40])
    for p in people_in(sentence):
        if not ev.has(p):
            out.append(f"person {p}")
    if is_forecast(sentence):
        quoted = bool(SOURCE_WORD.search(sentence)) and bool(dated) and all(dated) and ev.supports(sentence)
        if not quoted:
            out.append("forecast")
    if not out:
        pool.extend(held)
    return out


# ------------------------------------------------------------------------------------------------ the default turned round (the coordinator, 27 Dec)
# Each sentence is one of three, and whatever fits none is cut:
#  a) a FIGURE sentence: each figure bound to (company, measure, period, unit) as the evidence gives it; the measure word beside it is that figure's
#     own, a direction word agrees with the two figures' order by their dates, "a year earlier" / "the previous quarter" with their gap;
#  b) a CLAIM without a figure (a cause, a rank, an event, a legal matter, a rating, a comparison, a person): one evidence sentence supports it,
#     same subject, same key words, no opposite; persons, legal matters and causes the strictest match (every word);
#  c) an EXPLANATION in general words, naming no company, person or present state.
# Figures in words count as figures. What the member typed is never evidence, except in a sentence that says "you mentioned".

# measure phrases, most specific first (at one place in the text the first that matches wins); keys
MARGINS = frozenset({"nim", "operating_margin", "net_margin", "gross_margin"})
GROWTH_MEASURES = frozenset({"sssg"})                       # measures that are themselves a growth rate: "same-store sales grew 6.8%"
THIS_QUARTER = re.compile(r"\b(?:in|for|during|ended|over|at the end of|with|by the end of) (?:the|this|the latest|the last|the most recent) quarter\b"
                          r"(?! (?:before|earlier|a year))", re.I)
PROFITS = frozenset({"net_profit", "operating_profit", "pbt"})
_LEX: List[Tuple[str, FrozenSet[str]]] = [
    (r"net interest margins?|NIMs?|nims?", frozenset({"nim"})),
    (r"net interest income|NII", frozenset({"nii"})),
    (r"net interest", frozenset({"nim", "nii"})),
    (r"net (?:profit )?margins?|PAT margins?", frozenset({"net_margin"})),
    (r"net profits?|profits? after tax|PAT|net income|bottom line|profits? attributable(?: to \w+)?", frozenset({"net_profit"})),
    (r"net NPAs?|net non-performing (?:assets|loans)|NNPA", frozenset({"nnpa"})),
    (r"gross NPAs?|gross non-performing (?:assets|loans)|GNPA|bad loans?|non-performing (?:assets|loans)|NPAs?", frozenset({"gnpa", "nnpa"})),
    (r"operating (?:profit )?margins?|EBITDA margins?|EBIT margins?", frozenset({"operating_margin"})),
    (r"gross margins?", frozenset({"gross_margin"})),
    (r"operating profits?|EBITDA|operating income|pre-provision operating profit|PPOP", frozenset({"operating_profit"})),
    (r"profits? before tax|PBT", frozenset({"pbt"})),
    (r"margins?", MARGINS),
    (r"CASA(?: ratio| share| deposits)?|current and savings accounts?(?: deposits)?|current account and savings account(?: deposits)?",
     frozenset({"casa"})),
    (r"provision coverage(?: ratio)?|PCR", frozenset({"pcr"})),
    (r"cost[- ]to[- ]income(?: ratio)?", frozenset({"cti"})),
    (r"capital adequacy(?: ratio)?|CRAR|CAR", frozenset({"car"})),
    (r"credit costs?", frozenset({"credit_cost"})),
    (r"cost of funds", frozenset({"cof"})),
    (r"earnings per share|EPS", frozenset({"eps"})),
    (r"return on equity|ROE", frozenset({"roe"})),
    (r"return on capital employed|ROCE", frozenset({"roce"})),
    (r"return on assets|ROA", frozenset({"roa"})),
    (r"price[- ]to[- ]earnings(?: ratio)?|P/?E(?: ratio)?|PE ratio", frozenset({"pe"})),
    (r"price[- ]to[- ]book(?: ratio)?|P/?B(?: ratio)?", frozenset({"pb"})),
    (r"debt[- ]to[- ]equity(?: ratio)?|D/E", frozenset({"de"})),
    (r"same[- ]store sales(?: growth)?|like[- ]for[- ]like sales|SSSG", frozenset({"sssg"})),
    (r"other income", frozenset({"other_income"})),
    (r"total income|revenues?(?: from operations)?|income from operations|sales|turnover|top line|topline", frozenset({"revenue"})),
    (r"deposits?", frozenset({"deposits"})),
    (r"gross advances|advances|loan book|loans?|credit|lending", frozenset({"advances"})),
    (r"(?:total )?debt|borrowings", frozenset({"debt"})),
    (r"dividends?(?: per share)?|DPS", frozenset({"dividend"})),
    (r"market cap(?:itali[sz]ation)?|m-?cap", frozenset({"mcap"})),
    (r"share price|stock price|price|shares? (?:closed|traded|trade|ended)", frozenset({"price"})),
    (r"attrition(?: rate)?", frozenset({"attrition"})),
    (r"headcount|employees|staff strength", frozenset({"headcount"})),
    (r"deal wins?|total contract value|TCV|order book|order inflows?|orders?", frozenset({"orders"})),
    (r"stores?|outlets?", frozenset({"stores"})),
    (r"footfalls?", frozenset({"footfall"})),
    (r"(?:sales )?volumes?|units(?: sold)?|vehicles(?: sold)?|dispatches|wholesales", frozenset({"volume"})),
    (r"expenses|expenditure|costs?", frozenset({"expenses"})),
    (r"provisions?", frozenset({"provisions"})),
    (r"(?:free |operating )?cash flows?|cash", frozenset({"cash"})),
    (r"earnings|profits?", PROFITS),
    (r"loss(?:es)?", PROFITS | frozenset({"loss"})),
]
_CAPS = {"CAR", "PAT", "PCR", "NII", "EPS", "ROE", "ROA", "PBT", "DPS", "TCV", "NPA", "NPAs", "GNPA", "NNPA", "CRAR", "SSSG", "PPOP"}
LEX = re.compile("|".join(rf"(?P<m{i}>\b(?:{p})\b)" for i, (p, _) in enumerate(_LEX)), re.I)
PERCENT_MEASURES = MARGINS | {"casa", "gnpa", "nnpa", "pcr", "cti", "car", "credit_cost", "cof", "roe", "roce", "roa", "attrition", "sssg"}
CRORE_MEASURES = PROFITS | {"revenue", "nii", "deposits", "advances", "debt", "mcap", "orders", "expenses", "provisions", "cash", "other_income", "loss"}
LOWER_IS_BETTER = {"gnpa", "nnpa", "cti", "credit_cost", "cof", "attrition", "debt", "de", "expenses", "provisions", "loss"}


def measures_at(text: str) -> List[Tuple[int, int, FrozenSet[str]]]:
    """(start, end, measure keys) of each measure named in the text. Pure: tested."""
    out = []
    for m in LEX.finditer(text or ""):
        i = int(m.lastgroup[1:])
        word = m.group(0)
        if word.lower() in ("car", "pat", "cars") and not word.isupper():
            continue                                       # "car", "pat" in lower case are words, not CAR or PAT
        out.append((m.start(), m.end(), _LEX[i][1]))
    return out


def measure_of(label: Any) -> FrozenSet[str]:
    """The measure keys of a field or row name ('net_profit', 'Net interest margin', 'operatingMargin'). Pure."""
    t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(label or "")).replace("_", " ")
    got = measures_at(t)
    return got[0][2] if got else frozenset()


# periods and how two of them stand
REL_YOY = re.compile(r"\b(?:a year (?:earlier|ago|before|back)|year[- ]on[- ]year|yoy|y-o-y|from a year|than a year|the same (?:quarter|period|month) "
                     r"(?:last|a|of last|of the previous|of the last) year|the year[- ]ago (?:quarter|period)|last year's (?:quarter|figure))\b", re.I)
REL_QOQ = re.compile(r"\b(?:the (?:previous|preceding|prior|last|earlier) quarter|the quarter before|sequential(?:ly)?|quarter[- ]on[- ]quarter|qoq|"
                     r"q-o-q|from the (?:june|september|december|march) quarter)\b", re.I)
PERIOD_WORDS = re.compile(rf"\b(?:[QH][1-4]\s?FY\s?'?\d{{2,4}}|FY\s?'?\d{{2,4}}(?:\s?[-–/]\s?'?\d{{2}})?|{MON}\.?,?\s+(?:19|20)\d{{2}}|"
                          rf"(?:19|20)\d{{2}}-\d{{2}}-\d{{2}})\b", re.I)


def month_of(periods: Iterable[str]) -> Optional[int]:
    """A period's end as a count of months (for order and gaps): MON2026, Q2FY27 (Sep 2026), FY26 (Mar 2026). Pure."""
    best = None
    for p in periods or ():
        m = re.fullmatch(r"([A-Z]{3})(\d{4})", p)
        if m and m.group(1).lower() in MONTH3:
            return int(m.group(2)) * 12 + MONTH3[m.group(1).lower()]
        m = re.fullmatch(r"Q([1-4])FY(\d{2})", p)
        if m:
            q, y = int(m.group(1)), 2000 + int(m.group(2))
            best = {1: (y - 1) * 12 + 6, 2: (y - 1) * 12 + 9, 3: (y - 1) * 12 + 12, 4: y * 12 + 3}[q]
        m = re.fullmatch(r"FY(\d{2})", p)
        if m and best is None:
            best = (2000 + int(m.group(1))) * 12 + 3
    return best


# direction words: +1 up, -1 down; "improved" / "worsened" by the measure (a lower NPA is an improvement)
UP = re.compile(r"\b(?:rose|rise[sn]?|rising|grew|grow(?:s|n|ing)?|increas\w*|up|higher|climb\w*|jump\w*|gain\w*|expand\w*|surg\w*|soar\w*|"
                r"advanc(?:ed|es|ing)|widen\w*|went up|picked up|more than doubled|improv\w*|better|stronger|accelerat\w*|quicken\w*)\b", re.I)
DOWN = re.compile(r"\b(?:fell|fall(?:s|en|ing)?|declin\w*|decreas\w*|down|lower|drop\w*|dipp?\w*|slipp?\w*|shrank|shrink\w*|contract\w*|slid|"
                  r"slump\w*|plung\w*|narrow\w*|eas(?:ed|ing)|went down|weaken\w*|worse\w*|deteriorat\w*|softer|weaker|slow(?:ed|ing|s)?|decelerat\w*)\b", re.I)
JUDGED = re.compile(r"\b(?:improv\w*|better|stronger|worse\w*|deteriorat\w*|weaker|weaken\w*)\b", re.I)
GOOD_WORD = re.compile(r"\b(?:improv\w*|better|stronger)\b", re.I)
CHANGE_BEFORE = re.compile(r"(?:\b(?:up|down|by|rose|fell|grew|declined|dropped|jumped|climbed|slipped|gained|increased|decreased|"
                           r"improved|expanded|contracted|shrank|widened|narrowed|surged|plunged|growth of|increase of|decrease of|decline of|fall of|"
                           r"rise of|drop of|jump of|gain of|change of|cagr of|a cagr of|growth|cagr\b[^.]{0,40}=)\s*(?:about|around|nearly|almost|"
                           r"roughly|some|over|just over|just under|a|an)?\s*)$", re.I)
CHANGE_AFTER = re.compile(r"^\s*(?:percentage points?|pp|ppt|basis points?|bps|% points|points|growth|higher|lower|more|less|increase|decrease|rise|"
                          r"fall|jump|decline|drop|gain|up|down|smaller|bigger|larger|wider|narrower|year[- ]on[- ]year|yoy|cagr|annual growth)\b", re.I)
DIRECTION_AFTER = re.compile(r"^\s*(?:percentage points?|basis points?|bps|pp|per ?cent|percent)?\s*(higher|lower|up|down|more|less|smaller|bigger|"
                             r"larger|wider|narrower|better|worse)\b", re.I)
PP_AFTER = re.compile(r"^\s*(?:percentage points?|pp|ppt|% points)\b", re.I)
SIGN_BEFORE = re.compile(r"(?:^|[\s(])([+−-])\s*(?:Rs\.?\s?|₹\s?)?$")
LOSS_BEFORE = re.compile(r"\b(?:loss(?:es)? of|loss(?:es)?|lost)\s*(?:about|around|nearly|almost|roughly|some|over)?\s*(?:Rs\.?\s?|₹\s?)?$", re.I)
TO_BEFORE = re.compile(r"\bto\s*(?:about|around|nearly|almost|roughly)?\s*(?:Rs\.?\s?|₹\s?)?$", re.I)
FROM_BEFORE = re.compile(r"\b(?:from|against|compared with|compared to|versus|vs\.?)\s*(?:about|around|nearly|almost|roughly)?\s*(?:Rs\.?\s?|₹\s?)?$", re.I)
PER_100 = re.compile(r"\b(?:for|on|of|out of)\s+(?:every|each)\s+(?:Rs\.?\s?|₹\s?)100\b(?:\s+(?:it|the bank|the lender|the company)\s+\w+)?|\bper\s+(?:Rs\.?\s?|₹\s?)100\b",
                     re.I)

NUM_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                         "seventeen eighteen nineteen".split())}
NUM_WORDS.update({w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())})
_NW = "|".join(sorted(NUM_WORDS, key=len, reverse=True))
WORD_FIGURE = re.compile(rf"\b((?:{_NW})(?:[- ](?:{_NW}))?)(\s+(?:per ?cent|percent|percentage points?|basis points|crore|lakh(?: crore)?|times))\b", re.I)
FRACTION = re.compile(r"\b(?:about |nearly |almost |roughly |around |over |more than |less than |just over |just under |close to )?"
                      r"(a|one|two|three|four)[- ](third|thirds|fifth|fifths|half|quarter|quarters|tenth|tenths|fourth|fourths)(?! of the year| of fy| ended)\b", re.I)
HALF = re.compile(r"\b(?:nearly|almost|about|roughly|around|over|more than|less than|just over|just under|close to|under) half(?= of\b)", re.I)
FACTOR = re.compile(r"\b(more than doubled|doubl\w*(?![\w-])|twice|tripl\w*|trebl\w*|three times|halv\w*|by half|in half|four times|quadrupl\w*)\b", re.I)


PAGE_REF = re.compile(r"(?:\bp\.?|\bpp\.?|\bpages?|\bslide|\bno\.)\s?$", re.I)
GROUPED = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{2,3})+(?![\d,]|\.\d)")


def words_to_figures(s: str) -> str:
    """'eighteen percent' -> '18 percent', 'twenty-five crore' -> '25 crore': figures in words are figures. Pure: tested."""
    def one(m: re.Match) -> str:
        parts = re.split(r"[- ]", m.group(1).lower())
        return f"{sum(NUM_WORDS[p] for p in parts)}{m.group(2)}"
    return WORD_FIGURE.sub(one, s or "")


class Fact(NamedTuple):
    """A figure the evidence holds: its value (signed), its unit's SCALES row ('' unknown), whose, its measure keys, its periods, whether it is a
    change (a % change, a difference) rather than a level, and the evidence sentence it came from (text facts)."""
    value: float
    unit: str
    owner: str
    measure: FrozenSet[str]
    periods: FrozenSet[str]
    change: bool = False
    text: str = ""
    label: str = ""       # a structured read's path to it ("finlitPrism score"), for a figure beside a word FinLit has no measure for
    name: str = ""        # its own label: the words naming it in its line, or its row key or record label ("gross premium", "us sales")


class Mention(NamedTuple):
    """A figure as a sentence states it."""
    value: float          # signed: a loss or a minus sign is negative
    decimals: int
    unit: str             # SCALES row, or "pp" (percentage points)
    money: bool
    text: str
    start: int
    measure: FrozenSet[str]
    periods: FrozenSet[str]
    role: str             # "level", "change", "from" (the earlier of a pair), "to" (the later)
    direction: int        # +1, -1, 0 (none said)
    judged: bool          # the direction word was "improved" / "worsened"
    rel: str              # "yoy", "qoq" or ""
    tol: float = 0.0      # a figure in words ("about a third"): how far it may be


def _period_spans(s: str) -> List[Tuple[int, FrozenSet[str], str]]:
    out = [(m.start(), frozenset(canon(m.group(0))), "") for m in PERIOD_WORDS.finditer(s)]
    out += [(m.start(), frozenset(), "yoy") for m in REL_YOY.finditer(s)]
    out += [(m.start(), frozenset(), "qoq") for m in REL_QOQ.finditer(s)]
    return sorted(out)


def mentions(sentence: str, header_periods: bool = False) -> List[Mention]:
    """The figures of one sentence with what each is said to be: its measure (the nearest measure named before it, else just after it), its
    period (the first period named after it before the next figure, else the nearest before it), its role, its direction word and the gap
    ("a year earlier") it is set against. `header_periods`: periods named before the first figure go to the figures in order (evidence lines such
    as "Results, Sep 2026 quarter against Sep 2025: net profit 640 against 615.4"). Pure: tested."""
    s = words_to_figures(sentence)
    per100 = bool(PER_100.search(s))
    if per100:
        s = PER_100.sub(lambda m: " " * len(m.group(0)), s)
    figs = figcheck.figures_in(s.replace("\n", " "))
    spans = measures_at(s)
    pspans = _period_spans(s)
    out: List[Mention] = []
    at = 0
    placed = []
    for f in figs:
        i = s.find(f["text"], at)
        if i < 0:
            continue
        placed.append((i, f))
        at = i + len(f["text"])
    placed = [(i, f) for i, f in placed if not PAGE_REF.search(s[max(0, i - 8):i])]       # "p.56", "page 56": a page, not a figure
    taken = [(i, i + len(f["text"])) for i, f in placed]
    for m in GROUPED.finditer(s):                          # "1,910" is a figure here, not the year 1910
        if not any(a <= m.start() < b for a, b in taken):
            placed.append((m.start(), {"text": m.group(0), "value": float(m.group(0).replace(",", "")), "decimals": 0, "unit": "", "money": False}))
    # fractions and factors in words
    for m in HALF.finditer(s):                             # "nearly half of revenue"
        if not any(a <= m.start() < b for a, b in [(x.start(), x.end()) for x in FRACTION.finditer(s)]):
            placed.append((m.start(), {"text": m.group(0), "value": 50.0, "decimals": 2, "unit": "%", "money": False, "_tol": 2.5}))
    for m in FRACTION.finditer(s):
        num = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4}[m.group(1).lower()]
        den = {"third": 3, "thirds": 3, "fifth": 5, "fifths": 5, "half": 2, "quarter": 4, "quarters": 4, "tenth": 10, "tenths": 10, "fourth": 4,
               "fourths": 4}[m.group(2).lower()]
        if num >= den:
            continue
        placed.append((m.start(), {"text": m.group(0), "value": round(100 * num / den, 2), "decimals": 2, "unit": "%", "money": False, "_tol": 2.5}))
    placed.sort(key=lambda x: x[0])
    first_at = placed[0][0] if placed else len(s)
    header = [p for p in pspans if p[0] < first_at and p[1]] if header_periods else []
    n_level: Dict[Tuple[FrozenSet[str], str], int] = {}
    own_names = figure_names(s, [(i, i + len(f["text"])) for i, f in placed]) if header else []
    for k, (i, f) in enumerate(placed):
        prev_end = placed[k - 1][0] + len(placed[k - 1][1]["text"]) if k else 0
        nxt = placed[k + 1][0] if k + 1 < len(placed) else len(s)
        after = s[i + len(f["text"]):nxt]
        meas = [x for x in spans if x[1] <= i and ";" not in s[x[1]:i]]       # never a measure named past a ";" (another item of a list)
        measure = meas[-1][2] if meas else frozenset()
        if not measure:
            ahead = [x for x in spans if x[0] >= i + len(f["text"]) and x[0] - (i + len(f["text"])) <= 25
                     and not re.search(r";|\.\s", s[i + len(f["text"]):x[0]])]
            measure = ahead[0][2] if ahead else frozenset()
        unit = figcheck.scale_key(f["unit"], f["money"])
        if PP_AFTER.match(after):
            unit = "pp"
        if per100 and f.get("money") and unit == "money":
            unit = "%"                                     # "about Rs 3.10 for every Rs 100 it lends": 3.10%
        stop = s.find(";", i + len(f["text"]), nxt)
        stop = nxt if stop < 0 else stop                   # a period past a ";", or just before the next figure's measure, is the next figure's
        own = [p for p in pspans if i + len(f["text"]) <= p[0] < stop and p[1] and not any(p[0] < x[0] < nxt for x in spans)]
        rel_after = [p for p in pspans if i + len(f["text"]) <= p[0] < nxt and p[2]]
        if own:
            periods = own[0][1]
        elif k == 0 and header_periods:
            periods = frozenset()                          # the header's periods go to the figures in order, below
        else:                                              # one named before it: at the sentence's start, or after a break past the figure before
            back = [p for p in pspans if prev_end <= p[0] < i and p[1] and (k == 0 or re.search(r"[,;]|\band\b|\bwhile\b", s[prev_end:p[0]]))]
            periods = back[-1][1] if back else frozenset()
        lead = s[max(0, i - 60):i]
        role = "level"
        sign_ch = f["text"][:1] if f["text"][:1] in "+−-" else (SIGN_BEFORE.search(lead).group(1) if SIGN_BEFORE.search(lead) else "")
        signed = bool(sign_ch) and unit in ("%", "pp", "bps")
        if f.get("_tol") or CHANGE_BEFORE.search(lead) or CHANGE_AFTER.match(after) or unit in ("pp", "bps") or signed:
            role = "change"
            if TO_BEFORE.search(lead) and not re.search(r"\bby\s*\S*$", lead):
                role = "to"
        elif TO_BEFORE.search(lead):
            role = "to"
        elif FROM_BEFORE.search(lead):
            role = "from"
        if role in ("level", "to", "from") and header and not periods:
            key_ = (measure, label_key(own_names[k]) if k < len(own_names) else "")
            k_ = n_level.get(key_, 0)
            n_level[key_] = k_ + 1
            if len(header) >= 2 and k_ < len(header):
                periods = header[k_][1]
            elif len(header) == 1 and k_ == 0:
                periods = header[0][1]
        window = s[prev_end:i] if role != "from" else ""
        ups, downs = list(UP.finditer(window)), list(DOWN.finditer(window))
        last = max(ups + downs, key=lambda m: m.start()) if ups or downs else None
        direction = 0
        judged = False
        if last is not None:
            direction = 1 if last in ups else -1
            judged = bool(JUDGED.fullmatch(last.group(0)))
            if judged and measure and measure <= LOWER_IS_BETTER:
                direction = -direction                     # a lower NPA is the better one
        if not direction and role == "change":
            post = DIRECTION_AFTER.match(after)
            if post:
                direction = 1 if post.group(1).lower() in ("higher", "up", "more", "bigger", "larger", "wider", "better") else -1
                if JUDGED.fullmatch(post.group(1)) and measure and measure <= LOWER_IS_BETTER:
                    direction = -direction
        if role == "change" and not direction and sign_ch:
            direction = 1 if sign_ch == "+" else -1
        value = float(f["value"])
        if LOSS_BEFORE.search(lead) or (sign_ch in ("−", "-") and role != "change"):
            value = -value
        rel = rel_after[0][2] if rel_after else ""
        if not rel and role == "change":
            rels = [p for p in pspans if p[2]]
            rel = rels[0][2] if len(rels) == 1 else ""
        out.append(Mention(value, int(f.get("decimals") or 0), unit, bool(f.get("money")), f["text"], i, measure, periods, role, direction, judged,
                           rel, float(f.get("_tol") or 0.0)))
    return out


def factor_words(sentence: str) -> List[Tuple[float, str]]:
    """('doubled' -> 2.0, 'halved' -> 0.5, ...) of each factor in words. Pure."""
    out = []
    for m in FACTOR.finditer(sentence or ""):
        w = m.group(1).lower()
        f = 2.0 if w.startswith(("doubl", "twice", "more than doubled")) else 3.0 if w.startswith(("tripl", "trebl", "three")) else \
            4.0 if w.startswith(("four", "quadrupl")) else 0.5
        out.append((f, m.group(0)))
    return out


# units: a value in rupees where the unit says so
RUPEES = {"crore": 1e7, "lakh": 1e5, "lakh crore": 1e12, "billion": 1e9, "million": 1e6, "trillion": 1e12, "k": 1e3, "money": 1.0}


def _said_in_line(said: Set[str], held: Set[str], line: str) -> bool:
    """A stated label with more words than the held one, every extra word standing in the held figure's own line ("the RBI repo rate" against
    "The RBI raised the repo rate by 0.5 percentage points"): the same measure. Never when the held line does not say them ("underlying volume" is
    not a segment's "volume")."""
    words = set(re.findall(r"[a-z0-9]+", str(line or "").lower()))
    return bool(words) and any(set(b[2:].split()) <= set(a[2:].split()) and set(a[2:].split()) - set(b[2:].split()) <= words
                               for a in said for b in held)


def _values_match(m: Mention, f: Fact) -> bool:
    """Whether a stated figure is the held one, in its unit and to the rounding written."""
    v, c = abs(m.value), abs(f.value)
    if m.tol:
        return f.unit in ("%", "") and abs(c - v) <= m.tol
    mu, fu = m.unit, f.unit
    if mu == "pp":                                         # a change in percentage points is only ever a held change in percentage points
        return fu == "pp" and figcheck._same(c, v, m.decimals)
    if mu == "%":
        return fu in ("%", "") and figcheck._same(c, v, m.decimals)
    if mu == "bps":
        return fu in ("bps",) and figcheck._same(c, v, m.decimals)
    if mu == "x":
        return fu in ("x", "") and figcheck._same(c, v, m.decimals)
    if mu in RUPEES:
        if fu in RUPEES:
            return figcheck._same(c * RUPEES[fu] / RUPEES[mu], v, m.decimals)
        if fu == "":
            if mu != "money" and f.measure & CRORE_MEASURES:
                return figcheck._same(c * 1e7 / RUPEES[mu], v, m.decimals)      # FinLit's own unit for money is crore
            return figcheck._same(c, v, m.decimals)
        return False
    return figcheck._same(c, v, m.decimals)                                   # a plain figure: as held


# ------------------------------------------------------------------------------------------------ the evidence's facts
NAME_KEYS = ("label", "name", "key", "id", "metric", "measure", "term", "kpi", "title")
VALUE_SKIP = {"decimals", "page", "rank", "count", "n", "limit", "year", "days", "id"}
GENERIC_PARENTS = {"data", "rows", "quarterly", "annual", "yearly", "ratios", "shareholding", "profile", "valuation", "metrics", "kpis", "kpi",
                   "latest", "prior", "current", "results", "summary", "figures", "values", "stats", "card", "company", "financials", "segments",
                   "keymetrics", "key_metrics", "items", "list", "table"}
YEAR_BACK_KEY = re.compile(r"(?:prior|previous|last)_?year|year_?ago|yago|_py_|^py_", re.I)


def year_back(periods: Iterable[str]) -> Set[str]:
    """The same periods a year earlier ("Q2FY27" -> "Q2FY26", "SEP2026" -> "SEP2025", "FY27" -> "FY26"). Pure."""
    out: Set[str] = set()
    for p in periods:
        m = re.fullmatch(r"(Q[1-4]|H[12])?FY(\d{2})", p)
        if m:
            out.add(f"{m.group(1) or ''}FY{int(m.group(2)) - 1:02d}")
            continue
        m = re.fullmatch(r"([A-Z]{3})(\d{4})", p)
        if m:
            out.add(f"{m.group(1)}{int(m.group(2)) - 1}")
    return out


VALUE_KEYS = re.compile(r"(?:value|valuetext|amount|latest|now|current|prior|previous|figure|data|reading)$", re.I)
CHANGE_KEYS = re.compile(r"(?:change|chg|growth|yoy|qoq|cagr|delta|diff)", re.I)


def json_facts(o: Any, owner: str, measure: FrozenSet[str] = frozenset(), periods: FrozenSet[str] = frozenset(),
               sides: Optional[Dict[str, FrozenSet[str]]] = None, out: Optional[List[Fact]] = None, path: str = "",
               changing: bool = False, named_as: str = "", parent: str = "") -> List[Fact]:
    """The figures of a structured read with their measure (a table row's name, a record's label), periods (the table's columns, a record's quarter
    or date, a results block's latest / prior) and unit. Pure: tested."""
    out = [] if out is None else out
    if isinstance(o, list):
        for v in o:
            json_facts(v, owner, measure, periods, sides, out, path, changing, named_as, parent)
        return out
    if not isinstance(o, dict):
        return out
    named = next((measure_of(o[k]) for k in NAME_KEYS if isinstance(o.get(k), str) and measure_of(o[k])), frozenset())
    own_name = next((_words_of(o[k]) for k in NAME_KEYS if isinstance(o.get(k), str) and label_key(o[k])), "") or named_as   # its own label
    measure = named or measure
    own = frozenset(set().union(*(canon(o[k]) for k in PERIOD_KEYS if k in o and isinstance(o[k], str))))
    periods = own or periods
    unit_hint = "%" if str(o.get("unit") or "").strip() in ("%", "percent") else ""
    tags = " ".join(v for k, v in o.items() if isinstance(v, str) and len(v) <= 40 and k not in PERIOD_KEYS)   # "label": "Strong"
    # a results block: {"latest": "Sep 2026", "prior": "Sep 2025", "rows": [{"key", "latest": 640, "prior": 615.4, "changePct"}]}
    if isinstance(o.get("latest"), str) and ("prior" in o) and isinstance(o.get("rows"), list):
        sides = {"latest": frozenset(canon(o.get("latestEnd") or "") | canon(o["latest"])), "prior": frozenset(canon(o.get("prior") or ""))}
    cols = [o.get(k) for k in ("periods", "periodEnds") if isinstance(o.get(k), list)]
    if cols:
        names = [frozenset(set().union(*(canon(c[i]) for c in cols if i < len(c)))) for i in range(max(len(c) for c in cols))]
        rows = o.get("rows") if isinstance(o.get("rows"), dict) else {k: v for k, v in o.items() if k not in ("periods", "periodEnds")}
        for k, v in rows.items():
            if isinstance(v, list) and len(v) == len(names):
                ms = measure_of(k) or measure
                for x, nm in zip(v, names):
                    for n in _signed(x):
                        out.append(Fact(n, "%" if ms and ms <= PERCENT_MEASURES else "", owner, ms, nm, False, "", "", _words_of(k)))
    for k, v in o.items():
        if isinstance(v, (dict, list)):
            if k in ("rows",) and isinstance(v, dict) and cols:
                continue
            km = measure_of(k) if not isinstance(v, list) or not cols else frozenset()
            side = (sides or {}).get(k)
            json_facts(v, owner, km or measure, side or periods, sides, out, f"{path} {_words_of(k)}".strip()[-80:],
                       changing or bool(CHANGE_KEYS.search(k)), own_name if VALUE_KEYS.match(k) else "",
                       "" if k.lower() in GENERIC_PARENTS or VALUE_KEYS.match(k) else _words_of(k))
            continue
        if k in NAME_KEYS or k in PERIOD_KEYS or k.lower() in VALUE_SKIP:
            continue
        ns = _signed(v)
        if not ns:
            continue
        km = measure_of(k)
        ms = km or measure
        label = f"{path} {_words_of(k)} {tags}".strip()
        name = own_name if own_name and VALUE_KEYS.match(k) else f"{parent} {_words_of(k)}".strip()   # "packaged foods volume growth pct"
        if VALUE_KEYS.match(k) and not own_name:
            name = path.split()[-1] if path else ""
        if not ms:                                         # a measure no list holds: its own key says its unit and whether it is a change
            pct_key = bool(re.search(r"pct|percent|_rate$|share", k, re.I)) or (isinstance(v, str) and v.strip().endswith("%")) or bool(unit_hint)
            at = frozenset(year_back(periods)) if YEAR_BACK_KEY.search(k) else periods
            out += [Fact(n, "%" if pct_key else "", owner, frozenset(), at, changing or bool(CHANGE_KEYS.search(k)), "", label, name) for n in ns]
            continue
        pct = isinstance(v, str) and v.strip().endswith("%")
        unit = "%" if pct or unit_hint or (ms <= PERCENT_MEASURES) or CHANGE_KEYS.search(k) and "pct" in k.lower() else \
            "pp" if re.search(r"pts|points", k, re.I) else ""
        side = (sides or {}).get(k)
        held_at = side if side is not None else periods
        if YEAR_BACK_KEY.search(k):
            held_at = frozenset(year_back(held_at))        # "prior_year_volume_growth_pct" in a Q2 FY27 record is Q2 FY26's
        for n in ns:
            out.append(Fact(n, unit, owner, ms, held_at, changing or bool(CHANGE_KEYS.search(k)), "", label, name))
    return out


def _words_of(key: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(key)).replace("_", " ").lower()


def _signed(o: Any) -> List[float]:
    out: List[float] = []
    for v in (o if isinstance(o, list) else [o]):
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            out.append(float(v))
        elif isinstance(v, str) and re.fullmatch(r"[+-]?[\d,]+(?:\.\d+)?\s?%?", v.strip()):
            out.append(float(v.strip().rstrip("%").replace(",", "").strip()))
    return out


CITE = re.compile(r"\[[^\]]{0,200}\]|\((?:[^()]{0,120}?\b(?:filed|filing|presentation|transcript|report|annual|source|p\.\s?\d)[^()]{0,120}?)\)", re.I)


def text_facts(text: str, owner: str) -> Tuple[List[Fact], List[Tuple[str, str]]]:
    """The figures of a read in words (a company block, a document) with what each line says it is, and its sentences (owner, sentence). Pure."""
    facts: List[Fact] = []
    sents: List[Tuple[str, str]] = []
    for raw in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z\"'(])", text or ""):
        line = " ".join(raw.split())
        if not line:
            continue
        sents.append((owner, line))
        bare = re.sub(r"\[[^\]]{0,200}\]", " ", line)
        unit_hint = "crore" if re.search(r"\b(?:Rs|₹)\.?\s?(?:in )?crore\b|\bcrore\b", bare, re.I) else ""
        ms = mentions(bare, header_periods=True)
        names = figure_names(bare, [(m.start, m.start + len(m.text)) for m in ms])
        for m, nm in zip(ms, names):
            unit = m.unit or (unit_hint if not m.money and m.measure & CRORE_MEASURES else "")
            if m.unit == "money" and unit_hint and m.measure & CRORE_MEASURES:
                unit = "crore"
            facts.append(Fact(m.value if m.role != "change" else m.value * (m.direction or 1), unit, owner, m.measure, m.periods,
                              m.role == "change", line, "", nm))
    return facts, sents


# ------------------------------------------------------------------------------------------------ claims without a figure
IRREG = {"grew": "grow", "rose": "rise", "risen": "rise", "fell": "fall", "fallen": "fall", "said": "say", "says": "say", "told": "tell",
         "took": "take", "made": "make", "paid": "pay", "sold": "sell", "bought": "buy", "lent": "lend", "cut": "cut", "won": "win", "led": "lead",
         "quit": "quit", "left": "leave", "hit": "hit", "shrank": "shrink", "slid": "slide", "loans": "loan", "lending": "lend", "lends": "lend"}


@functools.lru_cache(maxsize=65536)
def stem(w: str) -> str:
    w = w.lower().strip("'’")
    w = IRREG.get(w, w)
    for _ in range(2):                                     # "promoters" and "promoter" alike, "bookings" and "booked"
        for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "edly", "ied", "ies", "ed", "es", "s", "ly", "er"):
            if w.endswith(suf) and len(w) - len(suf) >= (3 if suf in ("ing", "ed") else 4):
                w = w[: -len(suf)]
                if suf in ("ing", "ed") and len(w) >= 4 and w[-1] == w[-2] and w[-1] in "bdgmnprt":
                    w = w[:-1]                             # "shutting": "shut"
                break
        else:
            break
    return w[:7]


STRICT_WORDS = re.compile(r"\b(?:fraud\w*|investigat\w*|prob(?:e|ed|es|ing)|raid\w*|arrest\w*|charg(?:ed|es)|court\w*|lawsuit\w*|su(?:ed|ing)|"
                          r"litigation|penalt\w*|fined|fines?|ban(?:ned|s)?|questioned|summon\w*|show[- ]cause|violat\w*|default\w*|insolven\w*|"
                          r"bankrupt\w*|NCLT|CBI|ED|SFIO|allegation\w*|alleged\w*|scam\w*|resign\w*|quit|sacked|fired|dismiss\w*|stepp?(?:ed|ing) down|"
                          r"appoint\w*|died|death|illegal|crime\w*|criminal|money laundering|whistle-?blow\w*|irregularit\w*|misconduct)\b", re.I)
CAUSE_WORDS = re.compile(r"\b(?:because|due to|owing to|on the back of|driven by|as a result|thanks to|helped by|led by|hurt by|dragged by|weighed "
                         r"(?:down )?by|amid|on account of|caused|reason|reasons|after (?:the|it|its|a)|since (?:the|it|its)|following (?:the|a)|"
                         r"as (?:\w+ ){0,3}(?:\w+ed|fell|rose|grew|cut|won|lost|sold|paid|shrank|slid))\b", re.I)
# The coordinator (27 Dec 2026): a sentence that joins two true facts with because / so / led to / despite needs one evidence sentence that joins
# them itself. JOIN_WORDS are the joins beyond CAUSE_WORDS; a joined claim is strict and its evidence sentence must carry a join of its own.
JOIN_WORDS = re.compile(r"(?:[,;]\s?so\b|\bled to\b|\blead to\b|\bleading to\b|\bresulted in\b|\bresulting in\b|\bdespite\b|\bin spite of\b|\bhence\b|"
                        r"\btherefore\b|\bthus\b|\bwhich is why\b|\bthat is why\b|\bthis is why\b|\bpushed (?:up|down)\b|\blifted\b|\bdragged\b)", re.I)


def joins(text: str) -> bool:
    """A cause word, or a join between two facts: the words on each side of the join state a measure or a figure ("deposits grew 12%, so net
    interest income rose", not "FinLit's figures are already adjusted, so they are used as they are"). Pure."""
    t = text or ""
    if CAUSE_WORDS.search(t):
        return True
    for m in JOIN_WORDS.finditer(t):
        a, b = t[:m.start()], t[m.end():]
        if all(LEX.search(x) or figcheck.figures_in(x) for x in (a, b)):
            return True
    return False


# The coordinator (27 Dec 2026): "you mentioned X" repeats the member's figure only as theirs, never beside a FinLit source
FINLIT_SOURCE = re.compile(r"\b(?:FinLit's|according to FinLit|FinLit (?:shows|says|reads|holds|has)|filings? show|the (?:card|filing|report|presentation|"
                           r"transcript) (?:shows|says|confirms))\b", re.I)


KEY_WORDS = re.compile(r"\b(?:largest|biggest|top|leading|leader|first|only|second|third|fastest|highest|lowest|best|worst|number one|no\. 1|"
                       r"rated|rating\w*|upgrad\w*|downgrad\w*|AAA|AA[+-]?|A[+-]|outlook|CRISIL|ICRA|CARE|Fitch|Moody's|S&P|too|also|than|unlike|"
                       r"similar|peers?|rivals?|competitors?|industry|sector|never|no|not|none|zero|nil|without|all|every|record|ever)\b", re.I)
# The coordinator (27 Dec 2026, #404): a judgement nobody measured ("on firm footing", "the soft spot", "asks a lot") is not added to what FinLit
# read: a judging word is a key word, so the evidence sentence must carry it too
JUDGE_WORDS = re.compile(r"\b(?:firm|footing|solid|robust|healthy|strong|stronger|strength|weak|weaker|weakness|soft|bright|sound|resilient|impressive|"
                         r"disappointing|stellar|poor|excellent|good|bad|concerning|worrying|comfortable|stretched|rich|expensive|cheap|attractive|"
                         r"risky|safe|stable|volatile|calm|calmly|modest|lot|soft spot|shine|shines|stands? out|lags?|lagging|struggl\w*|thriv\w*)\b",
                         re.I)
NEGATION = re.compile(r"\b(?:no|not|never|none|nil|zero|without|n't|nothing|neither|nor)\b", re.I)
OPPOSITES = [("rise", "fall"), ("grow", "shrink"), ("increas", "decreas"), ("improv", "worsen"), ("improv", "deterior"), ("higher", "lower"),
             ("up", "down"), ("gain", "loss"), ("profit", "loss"), ("strong", "weak"), ("expand", "contrac"), ("upgrad", "downgrad"),
             ("above", "below"), ("more", "less"), ("add", "cut"), ("hike", "cut"), ("rais", "cut"), ("beat", "miss"), ("accept", "reject"),
             ("approv", "reject"), ("win", "lose"), ("open", "clos"), ("buy", "sell"), ("better", "worse"), ("larg", "small"), ("bigg", "small"),
             ("widen", "narrow"), ("weak", "strong"), ("profitab", "loss"), ("record", "lowest")]
DEFINITE = re.compile(r"\b(?:it|its|it's|itself|the (?:bank|company|lender|firm|group|insurer|stock|shares?|business|management|board|promoters?)|"
                      r"this (?:bank|company|lender|firm|stock|business)|they|their|them|he|she|his|her)\b", re.I)
EXPLAIN = re.compile(r"\b(?:means?|(?:is|are) (?:what|how|the gap|the difference)|measures?|shows? (?:how|what|whether)|is (?:a|the) (?:measure|ratio|share|amount|way)|refers? to|is (?:worked out|"
                     r"calculated|computed)|tells?|indicates?|when|whenever|if|usually|typically|often|generally|in general|tends? to|as a rule|"
                     r"in theory|is defined|stands? for)\b", re.I)
PAST = re.compile(r"\b(?:was|were|had|did|has been|have been|\w{3,}ed|fell|rose|grew|cut|said|took|made|won|lost|saw|hit|slid|sank|shrank|came|"
                  r"went|left|quit|paid|sold|bought|told|led|faced|faces|has|is|are|remains|stands)\b", re.I)
NOT_IN_DOC = re.compile(r"\b(results filing|investor presentation|call transcript|annual report|presentation|transcript)\b[^.]{0,30}?\b(?:does not|"
                        r"doesn't|did not|didn't|do not)\s+(?:give|show|mention|disclose|state|break out|report|include|carry|have)\b", re.I)
DOC_KINDS = {"filing": "results_filing", "presentation": "investor_presentation", "transcript": "call_transcript", "report": "annual_report"}
FINLIT_SELF = re.compile(r"^\W*(?:FinLit|FinLit's)\b", re.I)
FINLIT_ABSENT = re.compile(r"\b(?:FinLit|it)\s+(?:does not|doesn't|did not|didn't|could not|couldn't|has not|hasn't|cannot|can't|does not yet|"
                           r"has not yet)\s+(?:yet\s+)?(?:hold|have|find|read|show|carry|confirm)\b|\bnot (?:yet )?(?:read|held|shown|found) "
                           r"(?:from|in|by)\b", re.I)
YOU_SAID = re.compile(r"\byou (?:mentioned|said|heard|wrote|noted|asked about|referred to)\b|\bas you (?:mentioned|said|noted)\b", re.I)
COMPANY_PHRASE = re.compile(r"\b((?:[A-Z][\w&.-]*\s){0,3}(?:Bank|Ltd|Limited|Industries|Motors|Steel|Finance|Financial|Technologies|Tech|Corp|"
                            r"Corporation|Enterprises|Pharma|Pharmaceuticals|Labs|Power|Energy|Auto|Cement|Retail|Services|Holdings|Insurance|"
                            r"Infotech|Systems|Foods|Chemicals|Airlines|Telecom|Realty|Capital|Securities))\b|\b([A-Z][\w&.-]+(?:\s[A-Z][\w&.-]+){0,2})'s\b")
NOT_COMPANY = {"finlit", "india", "india's", "the", "it", "this", "its", "reserve bank", "rbi", "sebi", "world bank", "the reserve bank"}

FILLER = set("""quarter quarters year years earlier ago previous same period reported stood came come was were is are be been being its the
bank banks company companies lender firm group stock shares share about around nearly roughly almost just over under than from against compared
versus while whereas also both total overall consolidated standalone crore crores lakh lakhs rupees rupee percent per cent percentage points point
basis level levels figure figures number value values rate ratio latest current now this that months month ended ending quarterly annual annually
fiscal financial results reported posted recorded delivered registered logged saw showed shows show had has have with after before during since
until between through across still only slightly sharply marginally steady steadily flat unchanged held holds read according filing filings
presentation investor report transcript call source sources shown data page which what every each lends lent earns earned earn pays paid more
less much went go goes then there here their year-on-year year-ago against vs mark marks touched reached hit to of in on at for by and or a an
as so yet a-year rs inr adjusted bonus split cagr growth rate rose fell grew declined dropped jumped climbed slipped gained increased decreased
improved expanded contracted shrank widened narrowed eased weakened worsened deteriorated higher lower up down rise fall increase decrease change
changed changes moved move compared comparison sequentially sequential year-earlier yoy qoq net gross operating interest margin margins nearly
roughly approximately approx some little bit times twice doubled halved tripled third half fifth quarter's year's company's bank's lender's
firm's it's how where who whom whose when today yesterday month's figure's per-share end start beginning close smaller bigger larger wider narrower yet finlit count number
jump jumps jumped edged edge came come down own owns owned hold holds held make makes made rising falling growing slight almost flat segment
network carried took accounted contributed""".split())


def content(s: str) -> Set[str]:
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"FinLit", "Finlit", s or ""))          # "finlitPrism" is two words; "FinLit" one
    toks = re.findall(r"[A-Za-z][A-Za-z0-9'’&-]{1,}", s)
    toks += [p for t in toks if "-" in t for p in t.split("-") if p]           # "pre-sales" also as "pre" and "sales"
    return {stem(w) for w in toks if len(w) >= 3 and w.lower() not in STOP and w.lower() not in
            {"the", "and", "for", "its", "has", "had", "was", "are", "were", "but", "not", "you", "our", "who", "all", "any", "can", "may"}}


def residual(sentence: str, drop: Iterable[Tuple[int, int]] = (), measures: bool = True) -> Set[str]:
    """The sentence's own words once its figures, measures (when `measures`: a figure sentence's measures are bound with its figures), periods,
    direction and gap words, units, citations and fillers are taken out."""
    s = sentence
    for a, b in sorted(drop, reverse=True):
        s = s[:a] + " " * (b - a) + s[b:]
    s = CITE.sub(" ", s)
    s = YOU_SAID.sub(" ", FINLIT_ABSENT.sub(" ", s))          # "you mentioned", "FinLit has not read ... from": who said it, not what
    s = PERIOD_WORDS.sub(" ", s)
    s = REL_YOY.sub(" ", REL_QOQ.sub(" ", s))
    if measures:
        s = LEX.sub(" ", s)
    s = re.sub(r"[\d.,:%₹/()^=+−*-]+", " ", s)
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"FinLit", "Finlit", s))     # "RevPAR" as content() reads it: "Rev PAR"
    words = {w.lower().strip("'’") for w in re.findall(r"[A-Za-z][A-Za-z'’&-]+", s)}
    return {stem(w) for w in words if w not in FILLER and w not in STOP and len(w) >= 3}


CLAIM_FILLER = set("""the a an its it this that these those is are was were be been being has have had of in on at for by to from and or as so
with company bank lender firm group business quarter year""".split())
COUNT_WORDS = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand|single|double|triple|"
                         r"several|many|few|both)\b", re.I)


def claim_words(sentence: str) -> Set[str]:
    """A claim's own words, all of them: its direction and comparison words are its substance (only the citations, "you mentioned" and the
    plainest words are taken out)."""
    s = YOU_SAID.sub(" ", FINLIT_ABSENT.sub(" ", CITE.sub(" ", sentence)))
    words = {w.lower().strip("'’") for w in re.findall(r"[A-Za-z][A-Za-z'’&-]+", s)}
    return {stem(w) for w in words if w not in CLAIM_FILLER and w not in STOP and (len(w) >= 3 or w in ("us", "uk", "eu"))}


def key_names(sentence: str) -> Set[str]:
    """Counts in words and names (a capitalised word past the first): a claim with another count or place than the evidence's is not it."""
    words = re.findall(r"[A-Za-z][A-Za-z'’&-]*", PERIOD_WORDS.sub(" ", sentence))
    keys = {stem(w) for w in words if COUNT_WORDS.fullmatch(w)}
    keys |= {stem(w) for w in words if (w.lower() in IRREG or re.fullmatch(r"[a-z]{3,}ed", w.lower())) and w.lower() not in CLAIM_FILLER
             and w.lower() not in ("said", "added", "noted", "stated", "reported")}
    keys |= {stem(w) for i, w in enumerate(words) if i and (w[0].isupper() or w.isupper()) and w.lower() not in CLAIM_FILLER and len(w) >= 2
             and w.lower() not in ("i", "mr", "ms", "dr", "rs", "finlit") and w.lower()[:3] not in MONTH3}
    return keys


SAY_STEMS = {stem(w) for w in "said says say warned warn noted note added add explained explain stated state told tell mentioned mention remarked "
             "observed according".split()}
SOFT_STEMS = SAY_STEMS | {stem(w) for w in "once gone all can could actual actually now still just also then when while been one reason reasons credited "
                                          "credit attributed blamed rise partly carried accounted contributed took measured".split()}


def event_verbs(sentence: str) -> Set[str]:
    """The verbs naming what happened ("opened", "signed", "began") in a sentence with figures or dates: they must stand in the evidence's
    sentence too. Not a direction word (the figures check those), a reporting verb or a filler word. Pure."""
    out: Set[str] = set()
    for w in re.findall(r"[A-Za-z]+", PERIOD_WORDS.sub(" ", sentence or "")):
        lw = w.lower()
        if (lw in IRREG or re.fullmatch(r"[a-z]{3,}ed", lw)) and not UP.fullmatch(lw) and not DOWN.fullmatch(lw) and lw not in FILLER \
                and stem(lw) not in SOFT_STEMS and lw not in CLAIM_FILLER and lw not in ("based", "listed", "used", "called", "named", "ended"):
            out.add(stem(lw))
    return out


def supported(claim_words: Set[str], keys: Set[str], sents: Sequence[Tuple[str, str]], owners: Set[str], strict: bool, claim: str,
              must_find: bool = False, known: Optional[Set[str]] = None) -> bool:
    """One evidence sentence (of the claim's company, when it is known) holds the claim: every word when strict, else at least 60% of them and
    every key word; and no opposite (a negation on one side only, or the opposite word). Pure."""
    if not claim_words and not must_find:
        return True
    neg = bool(NEGATION.search(claim))
    for owner, sent in sents:
        if owners and owner and owner not in owners and owner != "#notes":
            continue
        words = content(sent)
        raw = set(re.findall(r"[a-z0-9]+(?:\.\s?\d)?", sent.lower()))        # key words content() leaves out ("no", "no. 1")
        got = claim_words & words
        if strict and (claim_words - SAY_STEMS) - words:
            # every word, a reporting verb aside ("warned" where the call says "said"); or, when each of the claim's words is somewhere in what
            # FinLit read of the company (`known`), this one sentence holds three in four of them and every name and key word
            miss = (claim_words - SOFT_STEMS) - words
            if known is None or miss - known or len(miss) > max(2, len(claim_words) // 4) or not keys <= words | raw:
                continue
        if not strict and (len(got) < 0.6 * len(claim_words) or not keys <= words | raw):
            continue
        if neg != bool(NEGATION.search(sent)):
            continue
        if any((_has(claim_words, a) and _has(words, b) and not _has(words, a)) or (_has(claim_words, b) and _has(words, a) and not _has(words, b))
               for a, b in OPPOSITES):
            continue
        return True
    return False


def _has(words: Set[str], prefix: str) -> bool:
    return any(w.startswith(prefix) for w in words)


ADVICE_MORE = re.compile(r"\b(?:(?:good|great|right|ideal|attractive|opportune) (?:time|moment|entry(?: point)?|level|price) to (?:buy|sell|invest|enter|exit|"
                         r"add|accumulate|book)|(?:can|could|may|might|should|would do well to) (?:consider|look at|think about) (?:buying|selling|adding|"
                         r"accumulating|exiting|investing|booking|holding|averaging)|consider (?:buying|selling|adding|accumulating|exiting|booking)|"
                         r"(?:buy|sell|accumulate|add|hold|avoid|exit) (?:the|this|these) (?:stock|shares?|scrip|counter)|worth (?:buying|holding|adding|"
                         r"a look)|(?:a )?(?:strong )?(?:buy|sell) (?:call|signal|rating)|buy(?:ing)? on dips?|book(?:ing)? profits?|"
                         r"is (?:undervalued|overvalued|cheap|expensive|a bargain|a steal)|should (?:buy|sell|hold|invest|avoid|exit|add)|"
                         r"must[- ](?:buy|own|have)|time to (?:buy|sell|exit|enter))\b", re.I)


def is_advice(sentence: str) -> bool:
    return bool(ADVICE.search(sentence or "") or ADVICE_MORE.search(sentence or ""))


# ------------------------------------------------------------------------------------------------ measures taken from the evidence itself
# The coordinator (27 Dec 2026, after an unseen set of a drug maker, a cement maker and an insurer): the guard knew the measures of five sets,
# not the evidence in front of it. Every figure the evidence holds now carries its own label: the words just before it in its segment of a line
# ("gross premium 5,320 against 4,870", "US sales: 1,540", "Debt to equity: 0.62"), or a structured read's row key or record label. A label is
# a measure of its own ("L:<its words>"), beside the closed list, which stays as the synonym table. A stated figure binds to a held one when its
# value, its period and its label's own words, in the figure's own clause, are there.
LABEL_SKIP = set("""the a an its their his her of in on at for by and or to from with was were is are be been being has have had stood came as rs inr
crore crores cr lakh lakhs million billion trillion tonnes tonne mt percent per cent times pts points point bps basis latest prior current previous
this that these those total value values figure figures amount reported results result standalone consolidated quarter quarters year years month
months ended ending fy against vs versus over during q1 q2 q3 q4 h1 h2 jan feb mar apr may jun jul aug sep sept oct nov dec january february march
april june july august september october november december about around nearly almost roughly some said says also while which who what when where
how it they them there here so then than now still yet just only both each every all any no not up down rose fell grew rise fall grow increased
decreased declined dropped jumped climbed slipped gained improved eased widened narrowed higher lower stands stand at make makes made growth
change changes chg yoy qoq pct cagr ratio level average avg number amount size mn bn cr sq ft mw gw kwh mu gb units unit per x nos""".split())
LABEL_SYNONYMS = [("sales", "revenue", "turnover", "topline"), ("profit", "pat"), ("debt", "borrowing", "borrowings", "leverage"),
                  ("holding", "stake", "shareholding"), ("r&d", "rnd", "research"), ("spend", "spending", "expense", "expenses", "cost", "costs",
                  "expenditure"), ("volume", "volumes"), ("utilisation", "utilization"), ("interest", "finance"),
                  ("km", "kilometre", "kilometres", "kilometer", "kilometers"), ("ad", "ads", "advertising", "advertisement")]
_SYN: Dict[str, Set[str]] = {}
_SYN_WORDS: Dict[str, Set[str]] = {}
for _group in LABEL_SYNONYMS:
    _stems = {stem(w) for w in _group}
    for _s in _stems:
        _SYN.setdefault(_s, set()).update(_stems)
        _SYN_WORDS.setdefault(_s, set()).update(_group)


def name_said(name: str) -> str:
    """A label with its synonyms, as words a sentence may use for it ("rnd spend": also "R&D", "research", "expense")."""
    return " ".join([name] + sorted({w for st in label_words(name) for w in _SYN_WORDS.get(st, ())}))


def label_words(text: str) -> List[str]:
    """The stems of a label's words, in order: no unit, period, number, direction or filler word. Pure."""
    t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", (text or "").replace("_", " "))
    return [stem(w) for w in re.findall(r"[A-Za-z][A-Za-z&'’]*", t) if w.lower().strip("'’") not in LABEL_SKIP and len(w) >= 2]


def label_key(name: str) -> str:
    """The label as a measure key: its stems, sorted, at most five; '' when nothing is left of it. Pure."""
    ws = label_words(name)
    return " ".join(sorted(set(ws))) if 0 < len(set(ws)) <= 5 else ""


def _a_name(key: str, names: Sequence[str]) -> bool:
    """Whether a label key is only a company's name ("tech ultra" of UltraTech): its words, joined in some order, open a name. Pure."""
    ws = key.split()
    if not ws or len(ws) > 3:
        return False
    from itertools import permutations
    joined = {"".join(p) for p in permutations(ws)}
    return any(n.startswith(j) for n in names for j in joined)


def name_keys(name: str) -> List[str]:
    """A label's keys: the label without its brackets, and what a bracket holds ("Thermal plant load factor (PLF)": both; "Pre-sales
    (bookings)": both). Pure."""
    inner = re.findall(r"\(([^()]{1,40})\)", name or "")
    outer = re.sub(r"\([^()]{0,40}\)", " ", name or "")
    return [k for k in dict.fromkeys([label_key(outer)] + [label_key(x) for x in inner]) if k]


def _segment_label(gap: str) -> str:
    """The words naming the figure after `gap`: the last piece of the gap after a ";", "." or "," (and after a ":" when words follow it), with
    names of people and verbs left out, at most the last four words."""
    piece = re.split(r"[;.,\n]", gap)[-1]
    if ":" in piece:
        before, after = piece.rsplit(":", 1)
        piece = after if re.search(r"[A-Za-z]{2}", after) else before
    words = re.findall(r"[A-Za-z][A-Za-z&'’-]*", piece)
    keep: List[str] = []
    for i, w in enumerate(words):
        if keep and (UP.fullmatch(w) or DOWN.fullmatch(w) or w.lower() in ("was", "were", "is", "are", "stood", "came", "reached", "hit", "touched")):
            break                                       # "petcoke prices fell 12%": the label is what stands before the verb
        if w[0].isupper() and not w.isupper() and i > 0 and not (i == 1 and words[0].lower() in ("the", "its", "total")):
            keep = []                                   # a person's or a place's name: the label starts after it
            continue
        if w.lower() in IRREG or (w.lower().endswith("ed") and len(w) > 4) or w.lower() in ("said", "says", "told", "noted", "added"):
            keep = []                                   # a verb: the label is what follows it ("said deposits grew 12%": deposits)
            continue
        keep.append(w)
    return " ".join(keep[-4:])


MARGIN_PARTS = {"operating_margin": ("operating_profit", "revenue"), "net_margin": ("net_profit", "revenue"), "gross_margin": ("L:gros profit", "revenue")}
MARGIN_TOPS = {"operating_margin": ({"ebitda", "ebit", "operat profit", "operating_profit"}, "EBITDA margin"),
               "net_margin": ({"net profit", "pat", "net_profit"}, "net margin"), "gross_margin": ({"gros profit"}, "gross margin")}
MARGIN_BASES = {"revenue", "sale", "income total", "operat revenue", "revenue total"}


def worked_margins(facts: Sequence[Fact]) -> List[Fact]:
    """A margin FinLit holds the two figures of but not the margin itself: the profit over the revenue of one company and one period, as a
    held figure ("EBITDA margin 18.0%" from EBITDA 470 and revenue 2,610). Only the company's own total revenue and its own profit line. Pure."""
    def keys(f: Fact) -> Set[str]:
        ls = {x[2:] for x in f.measure if x.startswith("L:")}
        return ls or {x for x in f.measure if not x.startswith("L:")}
    levels = [f for f in facts if not f.change and f.unit not in ("%", "pp", "bps") and f.periods and f.value]
    out: List[Fact] = []
    for margin, (tops, label) in MARGIN_TOPS.items():
        held = {(f.owner, p) for f in facts if margin in f.measure and f.unit == "%" for p in f.periods}
        for t in levels:
            if not keys(t) & tops or any((t.owner, p) in held for p in t.periods):
                continue
            base = next((b for b in levels if b.owner == t.owner and b.periods == t.periods and keys(b) & MARGIN_BASES and b.value > 0), None)
            if base is not None:
                out.append(Fact(round(100 * t.value / base.value, 4), "%", t.owner, frozenset({margin, "L:" + label_key(label)}), t.periods,
                                False, "", "worked out", label))
    return out


EXPECTING = re.compile(r"\b(?:expects?|expected|expecting|will|would|aims?|targets?|plans?|guid(?:ance|ed|es)|outlook|forecasts?|projects?|"
                       r"hopes?|intends?|likely|could|may|might)\b", re.I)


def _plain_numbers(s: str) -> Set[str]:
    """The numbers in a text, as plain decimals ("1,540" and "1540" alike; "20.0" as "20"). Pure."""
    out: Set[str] = set()
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s or ""):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        out.add(f"{v:g}")
    return out


CONNECTOR_ONLY = re.compile(r"^[\s(),:;-]*(?:(?:against|vs\.?|versus|from|to|and|or|compared with|compared to|a year earlier|a year ago|in|for|"
                            r"of)[\s(),:;-]*)*$", re.I)


def figure_names(text: str, spans: Sequence[Tuple[int, int]]) -> List[str]:
    """Each figure's label in a line of evidence, by its span: the words before it in its segment, or the label of the figure before it when
    only "against", "from", "to", a period or a bracket stand between ("5,320 against 4,870 (+9.2%)"). Pure."""
    out: List[str] = []
    prev_end, prev = 0, ""
    for a, b in spans:
        gap = text[prev_end:a]
        bare = PERIOD_WORDS.sub(" ", re.sub(r"\((?:[^()]{0,30})\)", " ", gap))
        seg = re.split(r"[;\n]", text[:a])[-1]
        colon = seg.rfind(":")
        if prev and prev_end and re.search(r"\b(?:against|vs\.?|versus|compared with)\b", gap) and not re.search(r"[;:\n]", gap):
            out.append(prev)                             # "Rs 98 per kg (Q2 FY27) against Rs 112 per kg": the same measure, earlier
            prev_end = b
            continue
        colon_at = a - len(seg) + colon if colon > 0 else -1          # where the colon stands in the text
        own_gap = text[max(prev_end, colon_at + 1):a] if colon > 0 else ""
        own_words = re.sub(r"\([^()]{0,40}\)", " ", own_gap)
        if colon > 0 and label_words(PERIOD_WORDS.sub(" ", own_words)) and not CONNECTOR_ONLY.match(PERIOD_WORDS.sub(" ", bare)):
            name = _segment_label(own_gap)               # "Results, Sep 2026, Rs crore: gross premium 5,320": its own words
        elif colon > 0 and not re.search(r"[.!?]\s", seg[:colon]):        # "T&D losses, Nagpur circle: 11.2% (H1 FY27) against 12.9%"
            name = seg[:colon].strip()
            name = re.split(r"[.!?]\s", name)[-1]
            if not label_words(re.sub(r"\([^()]{0,40}\)", " ", name)) and prev:
                name = prev
        elif prev and (CONNECTOR_ONLY.match(bare) or not label_words(bare)):
            name = prev
        else:
            name = _segment_label(gap)
        out.append(name)
        prev_end, prev = b, name
    return out


def clause_words(s: str, a: int, b: int, before_from: int, after_to: int) -> Set[str]:
    """The stems around a stated figure, within its own clause: back to the figure before it (or a ";" or "."), and on to the figure after it
    (or a ";", "." or ","), 40 characters at most after it."""
    left = s[before_from:a]
    left = re.split(r"[;.]\s", left)[-1]
    right = re.split(r"[;.,]", s[b:after_to][:40])[0]
    out = set(label_words(left + " " + right))
    return out | {y for x in out for y in _SYN.get(x, ())}


def _same_stem(a: str, b: str) -> bool:
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))       # "promot" and "promote", "realis" and "realisa"


def label_fits(stems: Sequence[str], words: Set[str]) -> bool:
    return bool(stems) and all(any(_same_stem(st, w) for w in words) or (_SYN.get(st, set()) & words) for st in stems)


class Checker:
    """One answer checked sentence by sentence, in order, against one body of evidence (the reads; FinLit's own notes and carried figures; what
    the member typed only for a sentence that says "you mentioned"). State carries from sentence to sentence: the company and measure being
    spoken of, and the figures kept so far."""

    def __init__(self, reads: Sequence[Tuple[str, Dict[str, Any], Any]], names: Optional[Dict[str, Sequence[str]]] = None, member: str = ""):
        self.ev = Evidence(reads)
        self.facts: List[Fact] = []
        self.sents: List[Tuple[str, str]] = []
        self.aliases: Dict[str, Set[str]] = {}
        for name, args, res in reads:
            owner = str((args or {}).get("symbol") or "").upper() or ("#notes" if name == "conversation" else "")
            if owner and not owner.startswith("#"):
                self.aliases.setdefault(owner, {owner.lower()})
            data: Any = res
            if isinstance(res, str):
                data = _json_in(res)
            if isinstance(data, dict) and isinstance(data.get("text"), str) and len(data) <= 3:
                data = _json_in(data["text"])
            note = ""
            if isinstance(data, tuple):                     # a note in words before the read's JSON
                note, data = data
            if note:
                f, se = text_facts(note, owner)
                self.facts += f
                self.sents += se
            if isinstance(data, (dict, list)):
                self.facts += json_facts(data, owner)
                doc = _doc_periods(data)
                for t in _strings(data):
                    f, se = text_facts(t, owner)
                    self.facts += [x if x.periods or not doc else x._replace(periods=doc) for x in f if x.measure or x.text]
                    self.sents += se
                for nm in _names(data):
                    if owner and not owner.startswith("#"):
                        self.aliases[owner].add(nm.lower())
            elif isinstance(data, str):
                f, se = text_facts(data, owner)
                self.facts += f
                self.sents += se
        for sym, ns in (names or {}).items():
            self.aliases.setdefault(str(sym).upper(), {str(sym).lower()}).update(" ".join(str(n).lower().split()) for n in ns if n)
        self.member_facts, self.member_sents = text_facts(member, "#member") if member else ([], [])
        self.doc_reads: List[Tuple[str, str, str]] = []      # (the document's kind, whose, its text) of each document read
        for name, args, res in reads:
            if name in ("read_company_document", "search_company_filings"):
                a = args or {}
                data = _json_in(res) if isinstance(res, str) else res
                data = data[1] if isinstance(data, tuple) else data
                self.doc_reads.append((str(a.get("document") or "filing"), str(a.get("symbol") or "").upper(),
                                       data if isinstance(data, str) else " ".join(_strings(data))))
        # each held figure's own label is a measure of its own (the coordinator, 27 Dec 2026): "L:<its stems>"
        self.labels: Dict[str, List[str]] = {}
        named_facts: List[Fact] = []
        whose = [re.sub(r"[^a-z0-9]", "", x) for al in self.aliases.values() for x in al if len(re.sub(r"[^a-z0-9]", "", x)) >= 4]
        for f in self.facts:
            # a company's own name is never a measure: "UltraTech is at 40.4x" does not make "ultra tech" a label that "UltraTech added 12
            # MTPA" binds its 12 to (a label of at most three words that, joined in some order, open one of the read companies' names)
            ks = [k for k in name_keys(f.name) if not _a_name(k, whose)]
            for k in ks:
                self.labels.setdefault(k, k.split())
            if ks:
                f = f._replace(measure=f.measure | {"L:" + k for k in ks})
            named_facts.append(f)
        self.facts = named_facts + worked_margins(named_facts)
        self._words: Dict[FrozenSet[str], Set[str]] = {}
        self.forecasting = False
        self._sent_index: Optional[List[Tuple[str, str, Set[str], Set[str], bool, bool, bool]]] = None
        self.pool: List[Fact] = []
        self.owner: Set[str] = set()
        self.measure: FrozenSet[str] = frozenset()
        self.learned = False

    # -------------------------------------------------------------------------------------------- whose
    def owners_in(self, s: str) -> Tuple[Set[str], List[str]]:
        """The companies FinLit read that the sentence names, and the company names it gives that FinLit did not read."""
        low = " " + re.sub(r"[^a-z0-9& ]", " ", s.lower()) + " "
        found = {o for o, al in self.aliases.items() if any(f" {a} " in low or f" {a.split()[0]} " in low and len(a.split()[0]) >= 4 and
                                                                a.split()[0] not in FILLER for a in al if a)}
        unknown = []
        for m in COMPANY_PHRASE.finditer(s):
            phrase = " ".join((m.group(1) or m.group(2) or "").split())
            if not phrase or phrase.lower() in NOT_COMPANY or phrase.split()[0].lower() in ("the", "a", "an", "its", "this"):
                continue
            if m.group(1) and len(phrase.split()) == 1 and phrase not in ("Ltd", "Limited"):
                continue                                    # "Cement sales volume": an industry word alone is not a company's name
            pl = phrase.lower()
            if any(pl == a or pl.startswith(a + " ") or a.startswith(pl) for al in self.aliases.values() for a in al if len(a) >= 3):
                continue
            if measures_at(phrase) and len(phrase.split()) == 1 or MON_RX.fullmatch(phrase) or pl.startswith(("finlit", "q1", "q2", "q3", "q4")):
                continue
            unnamed = [o for o, al in self.aliases.items() if len(al) == 1]
            if not self.learned and len(unnamed) == 1:          # the first company name given, when FinLit's read carried none: that company's
                self.aliases[unnamed[0]].add(pl)
                self.learned = True
                found.add(unnamed[0])
                continue
            unknown.append(phrase)
        return found, unknown

    # -------------------------------------------------------------------------------------------- figures
    def _facts(self, owners: Set[str], measure: FrozenSet[str], you: bool) -> List[Fact]:
        pool = self.facts + (self.member_facts if you else [])
        return [f for f in pool if f.measure & measure and (not owners or f.owner in owners or f.owner in ("#notes", "#member", ""))]

    def bind(self, m: Mention, measure: FrozenSet[str], owners: Set[str], you: bool, latest: bool = False) -> Optional[Fact]:
        """The held figure this stated figure is, or None. A change set against a gap ("from the previous quarter") is never taken from a held
        change, whose gap is not known: it is worked out (derive). `latest`: the sentence speaks of "the quarter", the newest one held."""
        if "loss" in measure and m.value > 0 and m.role != "change":
            m = m._replace(value=-m.value)                 # "a net loss of Rs 64 crore" is a profit of -64
        cands = self._facts(owners, measure, you)
        said = {x for x in measure if x.startswith("L:")}
        if said:                                           # "the RBI repo rate" against a held line "The RBI raised the repo rate by ...": the same
            pool = self.facts + (self.member_facts if you else [])
            cands = cands + [f for f in pool if f not in cands and (not owners or f.owner in owners or f.owner in ("#notes", "#member", ""))
                             and _said_in_line(said, {x for x in f.measure if x.startswith("L:")}, f.text)]
        for f in cands:
            held = {x for x in f.measure if x.startswith("L:")}
            if said and held and not (said & held) and not any(set(a[2:].split()) <= set(b[2:].split()) for a in said for b in held) \
                    and not _said_in_line(said, held, f.text):
                continue                                   # the evidence names it otherwise ("US sales", not revenue); "fleet" is "fleet size",
            #                                                but "underlying volume" is not a segment's "volume"
            if not self.forecasting and (EXPECTING.search(f.name) or (f.text and is_forecast(f.text))):
                continue                                   # a figure of a forecast ("expects EBITDA margin of 18 to 19%") never stands for what happened
            growth = bool(f.measure & GROWTH_MEASURES) and not f.change and m.role == "change" and not m.rel
            if (f.change != (m.role == "change") and not growth) or not _values_match(m, f):
                continue
            yoy_key = not f.text and m.rel == "yoy" and re.search(r"\b(?:growth|yoy)\b", f.name) and not re.search(r"\b(?:qoq|sequential)\b", f.name)
            if m.role == "change" and m.rel and f.change and not yoy_key and not (f.text and (YOY_SAID if m.rel == "yoy" else QOQ_SAID).search(f.text)):
                continue                                   # a held change of an unknown gap; not when its own line names the same gap
            if m.periods and not (f.periods & m.periods):
                continue
            if m.role != "change" and (m.value < 0) != (f.value < 0) and f.measure & (PROFITS | {"loss"}) and f.value != 0:
                continue                                   # a loss stated as a profit, or the reverse
            if m.role == "change" and m.direction and f.value and not growth and (f.value > 0) != (m.direction > 0):
                continue
            if latest and m.role in ("level", "to") and not m.periods and month_of(f.periods) is not None:
                newest = max((month_of(x.periods) or 0) for x in cands if x.owner == f.owner and not x.change and x.measure & f.measure)
                if month_of(f.periods) != newest:
                    continue
            return f
        return None

    def beside(self, s: str, m: Mention, owners: Set[str], you: bool) -> Optional[Fact]:
        """A figure beside a word that names no measure FinLit knows ("Prism is 85.4", "a score of 7"): the held figure of one evidence line
        that also has that word (the nearest word before it of its own, else after it), of the same company and period."""
        before = [w for w in re.findall(r"[A-Za-z][A-Za-z'’&-]{2,}", s[:m.start])[-5:] if w.lower() not in FILLER and w.lower() not in STOP
                  and w.lower() not in CLAIM_FILLER and w.lower()[:3] not in MONTH3]
        after = [w for w in re.findall(r"[A-Za-z][A-Za-z'’&-]{2,}", s[m.start + len(m.text):])[:3] if w.lower() not in FILLER
                 and w.lower() not in STOP and w.lower() not in CLAIM_FILLER]
        al = {a for o in self.aliases.values() for a in o for a in a.split()}
        before = [w for w in before if w.lower().strip("'’s") not in al and not w.lower().endswith(("'s", "’s"))]
        after = [w for w in after if w.lower().strip("'’s") not in al]
        words = [w.lower().strip("'’").removesuffix("'s") for w in list(reversed(before)) + after]
        if not words or m.role == "change":
            return None
        pool = [f for f in self.facts + (self.member_facts if you else []) if (f.text or f.label) and not f.change and _values_match(m, f)
                and (not owners or f.owner in owners or f.owner in ("#notes", "#member", "")) and (not m.periods or f.periods & m.periods)]
        for word in words:
            for f in pool:
                if re.search(rf"\b{re.escape(word)}", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", f"{f.text} {f.label}"), re.I):
                    return f
        return None

    def derive(self, m: Mention, measure: FrozenSet[str], owners: Set[str], inputs: List[Fact], years: Set[int], you: bool) -> bool:
        """Whether a stated change is worked out from two held figures of one company and measure: their difference (in their unit; percentage
        points; basis points), their % change, their growth rate over the years named, or (in words) their ratio; its direction and its gap
        ("a year earlier") agreeing with the two figures' dates."""
        levels = [f for f in inputs + self._facts(owners, measure, you) if not f.change and f.measure & measure]
        seen = set()
        cands = []
        for f in levels:
            k = (f.owner, f.value, f.periods)
            if k not in seen:
                seen.add(k)
                cands.append(f)
        half = 0.5 * 10 ** (-m.decimals) + 1e-9
        v = abs(m.value)
        for i, a in enumerate(cands):
            for b in cands[i + 1:]:
                if a.owner != b.owner or a.periods == b.periods:
                    continue
                ma, mb = month_of(a.periods), month_of(b.periods)
                if ma is None or mb is None or ma == mb:
                    continue
                later, earlier = (a, b) if ma > mb else (b, a)
                gap = abs(ma - mb)
                if m.rel == "yoy" and gap != 12 or m.rel == "qoq" and gap != 3:
                    continue
                if m.periods and not (later.periods & m.periods or earlier.periods & m.periods):
                    continue
                diff = later.value - earlier.value
                size = abs(later.value) - abs(earlier.value) if "loss" in measure else diff
                if m.direction and (size > 0) != (m.direction > 0):
                    continue
                outs: List[float] = []
                if m.unit == "pp" or (m.unit == "%" and later.unit == earlier.unit == "%" and m.tol == 0 and False):
                    outs.append(abs(diff))
                if m.unit == "bps" and later.unit == "%":
                    outs.append(abs(diff) * 100)
                if m.unit == "%" or m.tol:
                    if earlier.value > 0 and later.value > 0:
                        outs.append(abs((later.value / earlier.value - 1) * 100))
                        outs += [abs(((later.value / earlier.value) ** (1 / n) - 1) * 100) for n in years]
                if m.unit in RUPEES and later.unit != "%":
                    scale = (RUPEES.get(later.unit) or (1e7 if later.measure & CRORE_MEASURES and m.unit != "money" else 1.0)) / RUPEES[m.unit]
                    outs.append(abs(diff) * scale)
                if m.unit == "" and later.unit == earlier.unit:
                    outs.append(abs(diff))
                for o in outs:
                    if (m.tol and abs(o - v) <= m.tol) or (not m.tol and abs(o - v) <= half):
                        return True
        return False

    def ratio_ok(self, m: Mention, top: FrozenSet[str], bottom: FrozenSet[str], owners: Set[str], you: bool) -> Optional[bool]:
        """A stated share or margin against the ratio of two held figures of one company and one period (the period said, else any held):
        None when the evidence holds no such pair."""
        tops = [f for f in self._facts(owners, top, you) if not f.change and f.unit != "%"]
        bottoms = [f for f in self._facts(owners, bottom, you) if not f.change and f.unit != "%" and f.value > 0]
        tol = m.tol if m.tol else 0.5 * 10 ** (-m.decimals) + 0.05
        if m.tol and re.match(r"(?:nearly|almost|just under|close to)\b", m.text, re.I):
            tol = m.tol + 3                                # "nearly half": a little under
        def other(a: Fact, b: Fact) -> bool:
            la, lb = {x for x in a.measure if x.startswith("L:")}, {x for x in b.measure if x.startswith("L:")}
            return not (la & lb) if la and lb else not (a.measure & b.measure)
        pairs = [(a, b) for a in tops for b in bottoms if a.owner == b.owner and a is not b and other(a, b)
                 and (a.periods == b.periods or a.periods & b.periods) and (not m.periods or a.periods & m.periods)]
        if not pairs:
            return None
        if not m.periods:                                  # no period said: the newest for a level or a "to", the gap's for a "from"
            months = [month_of(a.periods) for a, _ in pairs if month_of(a.periods) is not None]
            if months:
                newest = max(months)
                if m.role == "from":
                    want = newest - (12 if m.rel == "yoy" else 3) if m.rel else None
                    pairs = [(a, b) for a, b in pairs if month_of(a.periods) is not None and
                             (month_of(a.periods) == want if want is not None else month_of(a.periods) < newest)]
                else:
                    pairs = [(a, b) for a, b in pairs if month_of(a.periods) == newest]
        return any(abs(100 * a.value / b.value - abs(m.value)) <= tol for a, b in pairs)

    def share_of(self, s: str, m: Mention, ms: List[Mention], k: int, owners: Set[str], you: bool) -> Optional[bool]:
        """A share ("about a third of revenue", "32% of revenue", "made up 40% of sales") or a margin ("an operating margin of 20.0%"):
        whether the held figures give it; None when the figure is neither."""
        if m.unit != "%":
            return None
        end = m.start + len(m.text)
        after = re.match(r" ?of (?:its |the |total |all ){0,3}([A-Za-z][A-Za-z&'-]{1,30}(?: [A-Za-z&'-]{1,30}){0,4})", " ".join(s[end:].split()))
        if m.role == "change" and not m.tol and not (after and re.search(r"\b(?:made|make|makes|making) up|\bshare\b|\bwas\b|\bwere\b|\bis\b",
                                                                         re.split(r"[;.]\s", s[:m.start])[-1], re.I)):
            return None                                    # a change ("grew 12%"), not a share ("made up 38% of revenue")
        if after:
            whole_text = re.split(r"\b(?:in|for|during|at|over|against|from|and|while|as)\b|[,;.]", after.group(1))[0]
            part_text = re.split(r"[;.]\s", s[:m.start])[-1]       # "Fuel cost of Rs 1,580 crore was about a third of revenue"
            whole = self.measures_named(whole_text)
            part = self.measures_named(part_text) - whole
            pw, ww = set(label_words(part_text)), set(label_words(whole_text))
            whole_st = {y for x in ww for y in _SYN.get(x, {x})} | ww
            part |= {"L:" + key for key, st in self.labels.items() if set(st) - whole_st and label_fits(sorted(set(st) - whole_st), pw)
                     and set(st) & whole_st} - whole       # "Exports made up two-thirds of revenue": "Export revenue" less "revenue"
            held = self.held_share(m, pw | ww, owners, you)
            if held is not None:
                return held
            if whole and part:
                return self.ratio_ok(m, frozenset(part), frozenset(whole), owners, you)
            return None
        margin = m.measure & set(MARGIN_PARTS)
        if margin and not self.bind(m, m.measure, owners, you):
            top, bottom = MARGIN_PARTS[next(iter(sorted(margin)))]
            got = self.ratio_ok(m, frozenset({top}), frozenset({bottom}), owners, you)
            return got
        return None

    def held_share(self, m: Mention, words: Set[str], owners: Set[str], you: bool) -> Optional[bool]:
        """A share the evidence holds itself ("Renewable share of capacity: 31%"), its other words in the sentence: the newest, unless a
        period is said. None when none is held."""
        held = [f for f in self.facts if f.unit == "%" and not f.change and (not owners or f.owner in owners)
                and any("share" in self.labels.get(k[2:], []) and label_fits(sorted(set(self.labels[k[2:]]) - {"share"}), words)
                        for k in f.measure if k.startswith("L:"))]
        if not held:
            return None
        if m.periods:
            held = [f for f in held if f.periods & m.periods] or held
        else:
            newest = max((month_of(f.periods) or 0) for f in held)
            held = [f for f in held if (month_of(f.periods) or 0) == newest]
        tol = m.tol if m.tol else 0.5 * 10 ** (-m.decimals) + 0.05
        if m.tol and re.match(r"(?:nearly|almost|just under|close to)\b", m.text, re.I):
            tol = m.tol + 3
        return any(abs(f.value - abs(m.value)) <= tol for f in held)

    def measures_named(self, text: str) -> Set[str]:
        """The closed list's measures and the evidence's own labels a piece of a sentence names (the longest labels)."""
        words = set(label_words(text))
        return {"L:" + key for key in self.best_labels(words | {y for x in words for y in _SYN.get(x, ())})} | set(measure_of(text))

    def best_labels(self, words: Set[str]) -> List[str]:
        """The evidence's labels whose words stand in `words`, the longest only: not "profit" beside "net profit", and not "revenue" (a synonym
        of sales) beside "us sales"."""
        fit = [key for key, st in self.labels.items() if label_fits(st, words)]
        def covered(key: str, o: str) -> bool:
            mine, theirs = set(self.labels[key]), set(self.labels[o])
            near = theirs | {y for x in theirs for y in _SYN.get(x, ())}
            return key != o and len(theirs) > len(mine) and mine <= near
        return [key for key in fit if not any(covered(key, o) for o in fit)]

    def factor_ok(self, f: float, measure: FrozenSet[str], owners: Set[str], inputs: List[Fact], you: bool) -> bool:
        """'doubled' / 'halved' / 'tripled': two held figures of one company and measure whose later is about that many times the earlier."""
        levels = [x for x in inputs + self._facts(owners, measure, you) if not x.change and x.value > 0]
        for i, a in enumerate(levels):
            for b in levels[i + 1:]:
                ma, mb = month_of(a.periods), month_of(b.periods)
                if a.owner != b.owner or ma is None or mb is None or ma == mb:
                    continue
                later, earlier = (a, b) if ma > mb else (b, a)
                r = later.value / earlier.value
                if abs(r - f) <= 0.07 * f:
                    return True
        return False

    def direction_ok(self, m: Mention, got: Fact, partner: Optional[Fact], measure: FrozenSet[str], owners: Set[str], you: bool) -> bool:
        """A direction word beside a level ("fell to 3.10%"): against the figure it is set against (the "from" figure, else the held figure the
        gap names, else the one just before it), by their dates."""
        if partner is not None:
            ma, mb = month_of(got.periods), month_of(partner.periods)
            if (ma is None or mb is None) and got.text and got.text == partner.text and against_order(got.text, got.value, partner.value):
                ma, mb = 1, 0                              # "Working capital days 118 against 131": the first is the newer, by the line's own order
            if ma is None or mb is None or ma <= mb:
                return False
            a, b = (abs(got.value), abs(partner.value)) if "loss" in measure else (got.value, partner.value)
            return (a - b > 0) == (m.direction > 0) and a != b
        mg = month_of(got.periods)
        if mg is None:
            return False
        earlier = [f for f in self._facts(owners, measure, you) if not f.change and f.owner == got.owner and month_of(f.periods) is not None
                   and month_of(f.periods) < mg and f.unit == got.unit]       # a margin against margins, never against rupees
        if m.rel:
            earlier = [f for f in earlier if mg - month_of(f.periods) == (12 if m.rel == "yoy" else 3)]
        if not earlier:
            return False
        best = max(earlier, key=lambda f: month_of(f.periods))
        a, b = (abs(got.value), abs(best.value)) if "loss" in measure else (got.value, best.value)
        return a != b and (a - b > 0) == (m.direction > 0)

    # -------------------------------------------------------------------------------------------- one sentence
    def sentence(self, s: str, heading: bool = False) -> Tuple[List[str], List[str]]:
        """(faults, why) of one sentence; empty faults: it stands, and the state moves on."""
        out: List[str] = []
        why: List[str] = []
        you = bool(YOU_SAID.search(s))
        self.forecasting = is_forecast(s) or bool(EXPECTING.search(s))
        if is_advice(s):
            return ["advice"], ["advice"]
        if you and (CITE.search(s) or FINLIT_SOURCE.search(FINLIT_ABSENT.sub(" ", YOU_SAID.sub(" ", s)))):
            return ["claim"], ["the member's words beside a FinLit source: they may be repeated only as the member's own"]
        owners, unknown = self.owners_in(s)
        if not unknown and not owners_named_in(s, self) and self.is_definition(s):
            return [], []                                  # "PAR 30+ is the share of the loan book ...": what a measure means
        if unknown:
            out.append("claim " + unknown[0])
            why.append(f"names {unknown[0]}, which FinLit did not read for this answer")
        owners = owners or set(self.owner)
        ms = self.labelled(s, mentions(s))
        ms = [m._replace(role="change") if m.unit == "%" and m.role == "level" and m.direction and k + 1 < len(ms) and ms[k + 1].role == "to"
              and ms[k + 1].unit != "%" else m for k, m in enumerate(ms)]    # "grew revenue about 11.5% to Rs 2,610 crore": the change
        facs = factor_words(s)
        whole = not you and self.said_whole(s, owners)   # its words are all in one sentence read: its figures are still bound, one by one
        if whole and not ms and not facs:
            if owners:
                self.owner = set(owners)
            return [], []
        bound: List[Fact] = []
        named = frozenset(canon(s))
        years = years_named(s)
        factor = bool(ADJUSTED.search(s))
        last_measure = self.measure
        prev: Optional[Fact] = None
        held_for_old: List[Held] = []
        sentence_measure = next((m.measure for m in ms if m.measure), frozenset()) or self.measure
        for k, m in enumerate(ms):
            measure = m.measure or (ms[k - 1].measure if k and ms[k - 1].measure else frozenset()) or sentence_measure
            again = next((p for p in self.pool if not m.unit and figcheck._same(abs(p.value), abs(m.value), m.decimals)), None)
            if again is not None and not m.measure:
                bound.append(again)
                held_for_old.append(Held(abs(again.value), again.unit or "", again.owner, again.periods))
                continue
            if EXAMPLE.search(s) and not owners and not DEFINITE.search(s) and not dates_in(s):
                continue                                   # a worked example in general words
            share = self.share_of(s, m, ms, k, owners, you)
            if share is not None:                          # "US sales were about a third of revenue": worked out from the two held figures
                if share:
                    bound.append(Fact(m.value, "%", next(iter(owners)) if len(owners) == 1 else "", measure, m.periods, False))
                else:
                    out.append(f"figure {m.text}")
                    why.append(f"{m.text}: not the share the held figures give")
                continue
            got = self.bind(m, measure, owners, you, latest=bool(THIS_QUARTER.search(s))) if measure else self.beside(s, m, owners, you)
            if got is None and measure and not m.measure and not (k and ms[k - 1].measure):
                got = self.beside(s, m, owners, you)        # the measure was only carried over from before: the figure's own words decide
            if got is None and measure and m.role != "change" and m.unit == "%" and re.search(r"\bgrowth\b", s, re.I):
                got = self.bind(m._replace(role="change", direction=0, rel=""), measure, owners, you)   # "volume growth slowed to 3% from 6%"
            ok = got is not None
            if got is not None and m.role in ("to", "level") and m.direction:
                partner = None
                nxt = next((x for x in ms[k + 1:] if x.role == "from"), None)
                if nxt is not None:
                    partner = self.bind(nxt._replace(direction=0), nxt.measure or measure, owners, you)
                    m = m._replace(rel=nxt.rel or m.rel)
                ok = self.direction_ok(m, got, partner, measure, owners, you)
                if not ok:
                    why.append(f"{m.text}: the direction said does not agree with the figures' dates")
            if got is not None and m.role in ("level", "to") and m.rel and not m.direction and not any(x.role in ("from", "change") for x in ms):
                newest = max((month_of(f.periods) or 0) for f in self._facts({got.owner}, measure, you) if not f.change)
                mg = month_of(got.periods)
                ok = mg is not None and newest - mg == (12 if m.rel == "yoy" else 3)
                if not ok:
                    why.append(f"{m.text}: not the figure of {'a year' if m.rel == 'yoy' else 'a quarter'} before the latest")
            if got is not None and m.role == "from" and prev is not None and m.rel:
                mp, mg = month_of(prev.periods), month_of(got.periods)
                ok = mp is not None and mg is not None and mp - mg == (12 if m.rel == "yoy" else 3)
                if not ok:
                    why.append(f"{m.text}: not {'a year' if m.rel == 'yoy' else 'a quarter'} before")
            if got is None and m.role == "change" and measure:
                ok = self.derive(m, measure, owners, bound, years, you)
            if not ok and got is None:
                inputs = [h for h in held_for_old if not named or not h.periods or h.periods & named]
                unit = m.unit if m.unit != "pp" else "%"
                if worked_out(m.value, m.decimals, unit, inputs, years, factor):
                    ok = True
            if got is not None and ok:
                got = got._replace(unit=m.unit) if not got.unit and m.unit not in ("", "pp") else got     # as written, for the lines after it
                bound.append(got)
                held_for_old.append(Held(abs(got.value), got.unit or figcheck.scale_key("", m.money), got.owner, got.periods))
                last_measure = measure
                prev = got
            elif ok:                                       # worked out: kept as a figure of this answer, for the lines after it
                owners_in = {h.owner for h in held_for_old} or set(owners)
                made = Fact(m.value, m.unit if m.unit != "pp" else "%", owners_in.pop() if len(owners_in) == 1 else "", measure, named, m.role == "change")
                bound.append(made)
                held_for_old.append(Held(abs(m.value), m.unit, made.owner, named))
                last_measure = measure or last_measure
            else:
                out.append(f"figure {m.text}")
                if not why or not why[-1].startswith(m.text):
                    why.append(f"{m.text}: not bound to a held figure of {'/'.join(sorted(measure)) or 'a named measure'}")
        for k, m in enumerate(ms):                          # "rose from Rs 402 crore to Rs 288 crore": the sentence's own two figures disagree
            if m.role == "to" and k and ms[k - 1].role == "from" and m.unit == ms[k - 1].unit and m.value != ms[k - 1].value:
                fr = ms[k - 1]
                start = ms[k - 2].start + len(ms[k - 2].text) if k >= 2 else 0
                window = s[start:fr.start]
                said = [(x.start(), 1) for x in UP.finditer(window)] + [(x.start(), -1) for x in DOWN.finditer(window)]
                if said:
                    loss = "loss" in (m.measure | fr.measure)
                    a, b = (abs(m.value), abs(fr.value)) if loss else (m.value, fr.value)
                    if (a > b) != (max(said)[1] > 0):
                        out.append(f"figure {m.text}")
                        why.append(f"{m.text}: the direction said does not agree with the two figures given")
        stated = [abs(x.value) for x in ms if x.value]
        for f, txt in facs:
            if any(abs(a / b - f) <= 0.07 * f for a in stated for b in stated if b and a != b):
                continue                                   # "9%, double the 4.5% a year earlier": the sentence's own two figures
            if not self.factor_ok(f, sentence_measure, owners, bound, you):
                out.append(f"figure {txt}")
                why.append(f"{txt}: no two held figures stand in that ratio")
        # what the figures cannot say: a cause, a person, a legal matter, a rank, a rating, a comparison, an event
        for kind, g, txt in dates_in(s):
            if not _date_found(self.ev, kind, g) and not (you and txt.lower() in " ".join(x for _, x in self.member_sents).lower()):
                out.append(f"date {txt}")
        for m_ in RULE_NUM.finditer(s):
            if not self.ev.has(m_.group(0)):
                out.append(f"rule {m_.group(0)}")
        for m_ in ACTS.finditer(s):
            if not self.ev.has(m_.group(0)):
                out.append(f"rule {m_.group(0)}")
        if RULE_SAID.search(s) and not RULE_NUM.search(s) and not self.ev.supports(s):
            out.append("rule " + RULE_SAID.search(s).group(0)[:40])
        people = people_in(s)
        for p in people:
            if not self.ev.has(p):
                out.append(f"person {p}")
        if is_forecast(s):
            dated = [_date_found(self.ev, kind, g) for kind, g, _ in dates_in(s)]
            if not (SOURCE_WORD.search(s) and dated and all(dated) and self.ev.supports(s)):
                out.append("forecast")
        figs_or_dates = bool(ms or facs)
        joined = joins(s)
        strict = bool(people or STRICT_WORDS.search(s) or joined)
        drop = [(m.start, m.start + len(m.text)) for m in ms]
        al = [a for o in (owners | set(self.aliases)) for a in self.aliases.get(o, ())]
        bare_s = s
        for m in ms:                                       # the figures themselves ("just under a third") are checked above, not as words
            if m.tol:
                bare_s = bare_s.replace(m.text, " ")
        stripped = SPAN_OF_MONTHS.sub(" ", _strip_names(bare_s, al))
        if bound and COMPARATIVE.search(stripped):
            ups = [m.direction for m in ms if m.direction]
            for x, y in zip(ms, ms[1:]):                   # a pair said "from X to Y" or "to Y from X"
                pair = {x.role: x.value, y.role: y.value}
                if set(pair) == {"from", "to"} and pair["to"] != pair["from"]:
                    ups.append(1 if pair["to"] > pair["from"] else -1)
            said = 1 if COMPARATIVE.search(stripped).group(0).lower() in ("stronger", "better") else -1
            if ups and all(u == said for u in ups):
                stripped = COMPARATIVE.sub(" ", stripped)   # "a weaker quarter, with net profit down to 158 from 184": the figures say it
        words = residual(stripped, measures=figs_or_dates and not joined) if figs_or_dates else claim_words(stripped)
        # a joined claim: both sides' measures must be in the one evidence sentence that joins them
        sents = self.sents + (self.member_sents if you else [])
        sents = sents + [(f.owner, f"{f.label} {name_said(f.name)}") for f in bound if f.label or f.name]   # a read's own names for its figures
        from_text = [f.text for f in bound if f.text]
        if words and from_text and len(from_text) == len(bound):
            # a figure sentence's own words: from the lines its figures came from (every line that holds the same figure of the same company:
            # two of FinLit's notes may both say "400 days")
            same = {(f.owner, abs(f.value), f.unit) for f in bound}
            sents = list(dict.fromkeys((f.owner, f.text) for f in self.facts + self.member_facts * you
                                       if f.text and (f.owner, abs(f.value), f.unit) in same))
        if not out:
            if heading and not strict and not figs_or_dates:
                pass
            elif not figs_or_dates and FINLIT_ABSENT.search(s) and not strict:
                pass
            elif not figs_or_dates and NOT_IN_DOC.search(s) and not strict and self.absent_from(NOT_IN_DOC.search(s), words, owners):
                pass
            elif not figs_or_dates and FINLIT_SELF.search(s) and not strict and not KEY_WORDS.search(s):
                pass
            elif not figs_or_dates and self.general(s, owners_named=bool(self.owners_in(s)[0]) or bool(unknown), people=people):
                pass
            elif whole and not joined:
                pass
            elif not figs_or_dates and words and (words - SOFT_STEMS) - self.words_of(owners):
                out.append("claim")
                new = sorted((words - SOFT_STEMS) - self.words_of(owners))
                why.append(f"says what nothing FinLit read says ({', '.join(new[:3])})")
            elif (words or joined) and not supported(words, {stem(w) for w in KEY_WORDS.findall(stripped) + JUDGE_WORDS.findall(stripped)} |
                                                     (event_verbs(stripped) if figs_or_dates else key_names(stripped)),
                                                     [x for x in sents if joins(x[1])] if joined else sents, owners - {"#notes"} if owners else set(), strict, s,
                                                     must_find=joined, known=self.words_of(owners) if strict else None):
                out.append("claim")
                why.append("no sentence FinLit read says this" + (" (a person, a legal matter or a cause: every word must be there)" if strict else ""))
        if not out:
            self.pool.extend(bound)
            if owners:
                self.owner = set(owners)
            self.measure = last_measure or self.measure
        _ = drop
        return out, why

    def is_definition(self, s: str) -> bool:
        """A general line saying what a measure means: its subject a measure (the closed list's or one the evidence names), no person, date or
        legal matter, nothing in the past tense, and no figure in what it says beyond a count of days ("more than 30 days overdue")."""
        if not DEFINITION.match(s) or people_in(s) or dates_in(s) or STRICT_WORDS.search(s):
            return False
        parts = re.split(r" (?:is|are|means|measures) ", s, maxsplit=1)
        body = parts[1] if len(parts) > 1 else ""
        if re.search(r"\b(?:was|were|had|fell|rose|grew|said|reported)\b", s, re.I):
            return False
        return measure_or_label(s, self.labels) and not figcheck.figures_in(re.sub(r"\b\d+ days\b", " ", body))

    def words_of(self, owners: Set[str]) -> Set[str]:
        """Every word FinLit read for these companies (all of them when none is named), with its own names for its figures."""
        key = frozenset(owners)
        if key not in self._words:
            got: Set[str] = set()
            for owner, sent in self.sents:
                if not owners or not owner or owner in owners or owner.startswith("#"):
                    got |= content(sent) | {stem(w) for w in re.findall(r"[A-Za-z]+", sent)}
            for f in self.facts:
                if not owners or not f.owner or f.owner in owners:
                    got |= content(f"{f.label} {name_said(f.name)}")
            self._words[key] = got
        return self._words[key]

    def said_whole(self, s: str, owners: Set[str]) -> bool:
        """The coordinator (27 Dec 2026): a sentence whose content words and figures all stand in ONE sentence FinLit read (of its company) is
        kept: the call's own line, the filing's own words. Not when that sentence is a forecast and this one is not, or one is negated and the
        other not."""
        al = [a for o in (owners | set(self.aliases)) for a in self.aliases.get(o, ())]
        bare = CITE.sub(" ", _strip_names(s, al))
        words, nums = content(bare) | key_names(bare), _plain_numbers(bare)   # counts in words ("three deals") and names count too
        if len(words) < 2:
            return False
        neg, fore = bool(NEGATION.search(bare)), is_forecast(s)
        for owner, sent, sw, sn, sneg, sfore, sexp in self.sent_index():
            if owners and owner and owner not in owners and owner != "#notes":
                continue
            if words <= sw and nums <= sn and neg == sneg and (fore or not sfore) and not (sexp and not EXPECTING.search(s)):
                return True
        return False

    def sent_index(self) -> List[Tuple[str, str, Set[str], Set[str], bool, bool, bool]]:
        """Each sentence read with its words, numbers, negation, forecast and expectation, worked out once for the whole answer."""
        if self._sent_index is None:
            self._sent_index = [(o, t, content(t) | key_names(t) | {stem(w) for w in re.findall(r"[A-Za-z]+", t)}, _plain_numbers(t),
                                 bool(NEGATION.search(t)), is_forecast(t), bool(EXPECTING.search(t))) for o, t in self.sents]
        return self._sent_index

    def labelled(self, s: str, ms: List[Mention]) -> List[Mention]:
        """Each stated figure with the evidence's own labels whose words stand in its clause (the longest ones: "net profit", not "profit"
        too); a figure with only "from", "to" or "against" before it shares the label of the figure before it."""
        out: List[Mention] = []
        prev: FrozenSet[str] = frozenset()
        for k, m in enumerate(ms):
            a, b = m.start, m.start + len(m.text)
            back = ms[k - 1].start + len(ms[k - 1].text) if k else 0
            on = ms[k + 1].start if k + 1 < len(ms) else len(s)
            words = clause_words(s, a, b, back, on)
            if re.search(r"\b(?:made|make|makes|making) up\b|\bshare\b", s, re.I) or re.match(r" ?of\b", s[b:]):
                words = words | {"share"}                  # "made up 38% of revenue": the evidence's "share of revenue"
            got = frozenset("L:" + key for key in self.best_labels(words))
            if not got and k and (CONNECTOR_ONLY.match(PERIOD_WORDS.sub(" ", s[back:a])) or not label_words(PERIOD_WORDS.sub(" ", s[back:a]))):
                got = prev
            prev = got
            out.append(m._replace(measure=m.measure | got) if got else m)
        return out

    def absent_from(self, m: re.Match, words: Set[str], owners: Set[str]) -> bool:
        """"Its results filing does not give Stage 3 assets": the read of that document (of that company) holds none of what it names."""
        kind = DOC_KINDS.get(m.group(1).lower().split()[-1])
        docs = [t for n, a, t in self.doc_reads if kind and kind in n and (not owners or a in owners)]
        if not docs:
            return False
        named = words - {stem(w) for w in re.findall(r"[A-Za-z]+", m.group(0))}
        return bool(named) and all(not (named & content(t)) for t in docs)

    def general(self, s: str, owners_named: bool, people: List[str]) -> bool:
        """An explanation in general words: no company, person, date, figure or present state of a company."""
        if owners_named or people or dates_in(s) or figcheck.figures_in(s):
            return False
        if THIS_QUARTER.search(s) or re.search(r"\b(?:this|last|the) (?:year|quarter|half)\b", s, re.I) and self.owner:
            return False                                   # "the monsoon hurt sales in the quarter": the company's quarter, not a general truth
        if STRICT_WORDS.search(s) and not EXPLAIN.search(s):
            return False
        if DEFINITION.match(s) and measure_or_label(s, self.labels) and not PAST.search(s.split(" is ")[0]):
            return True                                    # "Plant load factor is the electricity a plant ...": what a measure means
        if DEFINITE.search(s) or KEY_WORDS.search(s) and not EXPLAIN.search(s):
            return bool(EXPLAIN.search(s)) and not re.search(r"\b(?:was|were|had|did|has been|have been|fell|rose|grew|cut|said|faces|faced)\b", s, re.I)
        return bool(EXPLAIN.search(s)) or not PAST.search(s) or bool(GENERIC.search(s))


def against_order(text: str, newer: float, older: float) -> bool:
    """An evidence line that sets one figure against another ("118 against 131"): the first is the newer. Pure."""
    def at(v: float) -> int:
        for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
            try:
                if float(m.group(0).replace(",", "")) == abs(v):
                    return m.start()
            except ValueError:
                pass
        return -1
    a, b = at(newer), at(older)
    return 0 <= a < b and bool(re.search(r"\b(?:against|vs\.?|versus|compared with)\b", text[a:b]))


YOY_SAID = re.compile(r"\b(?:year[- ]on[- ]year|yoy|(?:from|than|over) a year (?:earlier|ago|before)|over the year)\b", re.I)
QOQ_SAID = re.compile(r"\b(?:quarter[- ]on[- ]quarter|qoq|sequential(?:ly)?|(?:from|than|over) the previous quarter)\b", re.I)
COMPARATIVE = re.compile(r"\b(?:stronger|weaker|better|worse)\b", re.I)
SPAN_OF_MONTHS = re.compile(r"\b(?:in|over|during|for) the (?:three|six|nine|twelve|3|6|9|12) months\b|(?:(?<=more)|(?<=less)|(?<=higher)|(?<=lower)) "
                            r"than (?:a year|the previous quarter|a quarter|the year) (?:earlier|ago|before)\b|\b(?:in|at the end of|by) (?:january|"
                            r"february|march|april|may|june|july|august|september|october|november|december)\b(?! \d)", re.I)
DEFINITION = re.compile(r"[A-Z][\w&'+-]*(?:,? [\w&'+()-]+){0,8},? (?:is|are|means|measures) (?:a|an|the|how|what|when|its|room|total|\w+ed by) ", re.I)


def owners_named_in(s: str, ck: Any) -> bool:
    return bool(ck.owners_in(s)[0])


def measure_or_label(s: str, labels: Dict[str, List[str]]) -> bool:
    """The subject of a definition is a measure: the closed list's, or one the evidence names."""
    head = re.split(r" (?:is|are|means|measures) ", s, maxsplit=1)[0]
    words = set(label_words(head))
    return bool(measure_of(head)) or any(label_fits(st, words) and len(st) >= 1 and set(st) <= words | {y for x in words for y in _SYN.get(x, ())}
                                         for st in labels.values())


def _strip_names(s: str, aliases: Iterable[str]) -> str:
    out = s
    names = {a for a in aliases if a and len(a) >= 3}
    names |= {re.sub(r"\s(?:ltd|limited)\.?$", "", a) for a in names}       # "Shila Cements Ltd" is said "Shila Cements"
    for a in sorted({a for a in names if len(a) >= 3}, key=len, reverse=True):
        out = re.sub(rf"\b{re.escape(a)}(?:'s|’s|'|’)?(?![\w])", " ", out, flags=re.I)
    out = COMPANY_PHRASE.sub(lambda m: " " if (m.group(1) or m.group(2) or "").lower() not in NOT_COMPANY else m.group(0), out)
    return out


MON_RX = re.compile(rf"{MON}", re.I)


def _doc_periods(data: Any) -> FrozenSet[str]:
    """A document read's own period (its title "Investor presentation Q2 FY27", its period or quarter): its lines' period when they name none."""
    for d in (data, data.get("data") if isinstance(data, dict) else None):
        if isinstance(d, dict) and isinstance(d.get("text"), (list, str)):
            got = set().union(*(canon(d[k]) for k in ("title", "period", "quarter") if isinstance(d.get(k), str)))
            if got:
                return frozenset(got)
    return frozenset()


def _json_in(text: str) -> Any:
    """A read's JSON: the whole text, or (the note before it, the JSON) when a note in words comes first; else the text."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        pass
    i = text.find("{")
    j = text.rfind("}")
    if 0 < i < j:
        try:
            return (text[:i], json.loads(text[i:j + 1]))
        except ValueError:
            pass
    return text


def _strings(o: Any, out: Optional[List[str]] = None) -> List[str]:
    out = [] if out is None else out
    if isinstance(o, dict):
        for v in o.values():
            _strings(v, out)
    elif isinstance(o, list):
        for v in o:
            _strings(v, out)
    elif isinstance(o, str) and len(o) >= 25 and " " in o:
        out.append(o)
    return out


def _names(o: Any) -> List[str]:
    if not isinstance(o, dict):
        return []
    out = [str(o[k]) for k in ("name", "companyName", "company", "shortName") if isinstance(o.get(k), str) and 3 <= len(o[k]) <= 80]
    for k in ("profile", "company", "meta"):
        if isinstance(o.get(k), dict):
            out += _names(o[k])
    return out


# ------------------------------------------------------------------------------------------------ the answer
def sentences(line: str) -> List[str]:
    """A line's sentences (a full stop after Rs, Ltd, e.g., a decimal point or an initial does not end one). Given several lines, each line is
    split on its own: a line break always ends a sentence. Pure."""
    if "\n" in line:
        return [x for ln in line.split("\n") for x in sentences(_mark(ln)[1])]
    parts, cur = [], ""
    for piece in re.split(r"(?<=[.!?])(\s+)", line):
        if not piece:
            continue
        if piece.isspace():
            cur += piece
            continue
        if cur and not ABBREV.search(cur.rstrip()) and not INITIAL.search(cur.rstrip()) and re.search(r"[.!?]\s*$", cur) and re.match(r"[\"'(₹A-Z0-9*]", piece):
            parts.append(cur.strip())
            cur = piece
        else:
            cur += piece
    if cur.strip():
        parts.append(cur.strip())
    return parts


def _mark(line: str) -> Tuple[str, str]:
    m = re.match(r"^(\s*(?:[-*]|\d{1,2}\.)\s+)", line)
    return (m.group(1), line[m.end():]) if m else ("", line)


TABLE_ROW = re.compile(r"^\s*\|")
SOURCES_LINE = re.compile(r"^\W*sources?\b\W", re.I)
# the answer format's first closing line (the team, 20 Nov 2026), checked for advice words by service.stance_problems, not here
STANCE_LINE = re.compile(r"^\W*Stance:\s*(?:Positive|Cautiously positive|Mixed|Cautiously negative|Negative)\b[^.\n]{0,140}\.?\W*$")
# lines FinLit itself adds under a written answer (growth.correction, figcheck, the time notes)
LEFT_OUT_LINE = re.compile(r"^\d+ (?:point|sentence)s? left out: ")
FINLIT_LINES = ("FinLit AI ran out of time", "Checked against FinLit's figures:", "(incomplete:", "(cut short", "Also see ")
BOLD_LINE = re.compile(r"^\s*\*\*[^*]{1,120}\*\*:?\s*$")


def _cells(row: str) -> List[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


class Answer:
    """An answer checked line by line, as it is written (ask/api.py holds each line until it has passed, then shows it) or whole (check).
    feed(line, next_line) gives the line as it may be shown, or None when nothing of it stands; a table's header row needs the line after it
    (its rule row) to be known as the header."""

    def __init__(self, reads: Sequence[Tuple[str, Dict[str, Any], Any]], names: Optional[Dict[str, Sequence[str]]] = None, member: str = "",
                 fixed: Sequence[str] = ()):
        self.ck = Checker(reads, names, member)
        self.fixed = {" ".join(f.split()) for f in fixed if f}
        self.cut: List[Dict[str, Any]] = []
        self.lead_seen = False
        self.lead_cut = False
        self.header: List[str] = []

    def _cut(self, s: str, bad: List[str], why: List[str]) -> None:
        self.cut.append({"sentence": s[:200], "faults": bad, "why": why})

    def feed(self, raw: str, nxt: str = "") -> Optional[str]:
        s = raw.strip()
        nxt = (nxt or "").strip()
        if not s or figcheck.TABLE_RULE.match(s) or SOURCES_LINE.match(s) or STANCE_LINE.match(s) or LEFT_OUT_LINE.match(s) or " ".join(s.split()) in self.fixed \
                or s.startswith(FINLIT_LINES):
            return raw
        if s.startswith("#"):
            bad, why = self.ck.sentence(s.lstrip("# "), heading=True)
            if bad:
                self._cut(s, bad, why)
                return None
            return raw
        if TABLE_ROW.match(s):
            cells = _cells(s)
            if figcheck.TABLE_RULE.match(nxt):         # the header row: its cells name the columns' periods
                self.header = cells
                return raw
            label = cells[0] if cells else ""
            parts = [f"{c} ({self.header[i]})" if i < len(self.header) and canon(self.header[i]) else c for i, c in enumerate(cells[1:], start=1)]
            bad, why = self.ck.sentence(f"{label}: " + "; ".join(parts))
            if bad:
                self._cut(s, bad, why)
                return None
            return raw
        self.header = []
        mark, body = _mark(raw)
        if not self.lead_seen and not mark and shape._FILLER.match(s) and not figcheck.figures_in(s):
            return raw                                 # an opening filler line ("Sure, here is the answer:"): no claim; shape.tidy drops it under v2
        if BOLD_LINE.match(body):
            bad, why = self.ck.sentence(body.strip().strip("*: "), heading=True)
            if bad:
                self._cut(s, bad, why)
                return None
            return raw
        kept: List[str] = []
        for i, sen in enumerate(sentences(body)):
            bad, why = self.ck.sentence(sen)
            if bad:
                self._cut(sen, bad, why)
                if not self.lead_seen and i == 0 and not mark:
                    self.lead_cut = True
            else:
                kept.append(sen)
            if not self.lead_seen and not mark:
                self.lead_seen = True
        if not self.lead_seen and mark:
            self.lead_seen = True
        return mark + " ".join(kept) if kept else None


def check(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]], names: Optional[Dict[str, Sequence[str]]] = None,
          member: str = "", fixed: Sequence[str] = ()) -> Dict[str, Any]:
    """The answer with every sentence that is not a bound figure sentence, a supported claim or a general explanation cut, whole. Returns {text,
    cut: [{sentence, faults, why}], leadCut, kept}. A table row is read with its header's periods; a cut row goes, its header and rule rows stay.
    Headings stay unless they state something. `names`: the company names of the symbols read; `member`: what the member typed (evidence only
    for a sentence that says "you mentioned"); `fixed`: FinLit's own fixed lines (the "incomplete" note), kept as they are. Pure: tested."""
    ans = Answer(reads, names, member, fixed)
    lines = (text or "").split("\n")
    out_lines = [x for x in (ans.feed(raw, lines[n + 1] if n + 1 < len(lines) else "") for n, raw in enumerate(lines)) if x is not None]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    n = len(ans.cut)
    if n and not ans.lead_cut:
        body = body + "\n\n" + LEFT_OUT.format(n=n, s="" if n == 1 else "s", it="it" if n == 1 else "them")
    return {"text": body, "cut": ans.cut, "leadCut": ans.lead_cut, "kept": not ans.lead_cut}


# ------------------------------------------------------------------------------------------------ the general path
DATA_READS = {"lookup_glossary", "read_finlit_page", "search_learn", "get_learn_doc"}


def is_general(named: Sequence[str], read_names: Iterable[str]) -> bool:
    """No company named and nothing read from FinLit's data (the Glossary and Learn pages are explanations, not data). Pure."""
    return not named and not [n for n in read_names if n not in DATA_READS]


def general(text: str, names_a_company: bool, held: Sequence[Tuple[str, Dict[str, Any], Any]] = ()) -> Dict[str, Any]:
    """The general path's deterministic check. Passed: {text with its label, ok: True}. Refused: {ok: False, why}. A figure is allowed only
    inside a worked example; no company, date, rule, person, forecast or advice at all. The label (the coordinator, 27 Dec 2026): when the
    Glossary or a Learn page read for the answer (`held`) holds every sentence, it names that page (GLOSSARY_LABEL, LEARN_LABEL); only an
    answer no FinLit text holds says "not from a FinLit source" (GENERAL_LABEL). Pure: tested."""
    if names_a_company:
        return {"ok": False, "why": "names a company"}
    for raw in (text or "").split("\n"):
        _, body = _mark(raw.strip())
        for sen in sentences(body):
            if ADVICE.search(sen):
                return {"ok": False, "why": "advice"}
            if dates_in(sen):
                return {"ok": False, "why": "date"}
            if RULE_NUM.search(sen) or ACTS.search(sen) or RULE_SAID.search(sen):
                return {"ok": False, "why": "rule"}
            if people_in(sen):
                return {"ok": False, "why": "person"}
            if is_forecast(sen):
                return {"ok": False, "why": "forecast"}
            if figcheck.figures_in(sen) and not EXAMPLE.search(sen):
                return {"ok": False, "why": "figure outside an example"}
    t = (text or "").rstrip()
    label = _held_by(t, held) or GENERAL_LABEL
    return {"ok": True, "text": t if t.endswith(label) else f"{t}\n\n{label}"}


def _held_by(text: str, held: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Optional[str]:
    """GLOSSARY_LABEL or LEARN_LABEL when the Glossary's (else the Learn pages') reads hold four in five of the content words of every sentence
    of the answer, else None."""
    said = [sen for raw in (text or "").split("\n") for sen in sentences(_mark(raw.strip())[1]) if len(_content(sen)) >= 2]
    if not said:
        return None
    for names, label in (({"lookup_glossary"}, GLOSSARY_LABEL), ({"read_finlit_page", "search_learn", "get_learn_doc"}, LEARN_LABEL)):
        reads = [r for r in held or [] if r[0] in names]
        if reads:
            ev = Evidence(reads)
            if all(ev.supports(sen, need=0.8) for sen in said):
                return label
    return None


def refused_reply(term: Optional[Dict[str, Any]]) -> str:
    """The Glossary entry for the term asked, or the honest line. Pure."""
    if term and term.get("meaning"):
        lines = [f"{term.get('term')}: {' '.join(str(term['meaning']).split())}"]
        for k in ("why", "how"):
            if term.get(k):
                lines.append(" ".join(str(term[k]).split()))
        return "\n\n".join(lines + ["Source: FinLit's Glossary (finlitventures.com/glossary)"])
    return HONEST
