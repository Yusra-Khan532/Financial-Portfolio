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

import json
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import figcheck

GENERAL_LABEL = "General explanation, not from a FinLit source."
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


def conversation(messages: Sequence[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any], Any]]:
    """The members' side of the conversation as one more piece of evidence: the company cards and FinLit figures put with the question, the
    notes (a follow-up's carried figures, with their dates) and the question itself (so a figure the member gave can be named in a correction).
    Tool results are read by memory.tool_results_of. Pure."""
    parts: List[str] = []
    for m in messages or []:
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str):
            parts.append(c)
        elif isinstance(c, (list, tuple)):
            parts += [str(b.get("text") or "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
    text = "\n".join(p for p in parts if p)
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


def worked_out(v: float, decimals: int, inputs: Sequence[float], factor: bool = False) -> bool:
    """Whether v is worked out from `inputs` (figures held and written in the same sentence, so a reader can check it): a sum, a difference,
    a ratio, a % change or share, or a growth rate over 2 to 10 years; with `factor` (the sentence names a split or bonus), one input divided
    or multiplied by 2 to 5. Pure: tested."""
    v = abs(v)
    half = 0.5 * 10 ** (-decimals) + 1e-9 * max(1.0, v)           # rounded as written: 36.33 / 2 = 18.165 is "18.17"
    same = lambda c: abs(abs(c) - v) <= half                       # noqa: E731
    vals = [abs(x) for x in inputs if x]
    if factor and any(same(a * k) or same(a / k) for a in vals for k in SMALL):
        return True
    for i, a in enumerate(vals):
        for b in vals[i + 1:]:
            if a == b:
                continue
            for x, y in ((a, b), (b, a)):
                r = x / y
                if same(x + y) or same(x - y) or same(r) or same((r - 1) * 100) or same(r * 100):
                    return True
                if r > 0 and any(same((r ** (1 / n) - 1) * 100) for n in range(2, 11)):
                    return True
    return False


def faults(sentence: str, ev: Evidence, pool: Optional[List[float]] = None) -> List[str]:
    """What this sentence states that the evidence does not hold: 'figure 12.4%', 'date March 2027', 'rule Regulation 33', 'person X Y',
    'forecast'. Empty: the sentence stands. `pool` holds the figures held so far in the answer (it grows by this sentence's figures when the
    sentence stands): a figure kept earlier may be an input here. Pure: tested."""
    out: List[str] = []
    pool = pool if pool is not None else []
    figs = figcheck.figures_in(sentence)
    found = [ev.sources.find(f["value"], f["decimals"], figcheck.SCALES[figcheck.scale_key(f["unit"], f["money"])]) is not None
             or any(figcheck._same(abs(p), abs(f["value"]), f["decimals"]) for p in pool) for f in figs]
    inputs = [f["value"] for f, ok in zip(figs, found) if ok]
    factor = bool(ADJUSTED.search(sentence))
    for f, ok in zip(figs, found):
        if not ok and not worked_out(f["value"], f["decimals"], [x for x in inputs if x != f["value"]], factor):
            out.append(f"figure {f['text']}")
    held = [f["value"] for f in figs]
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


def check(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Dict[str, Any]:
    """The answer with every sentence that states something the evidence does not hold cut, whole. Returns {text, cut: [{sentence, faults}],
    leadCut, kept}. A table row with a fault is cut, its header and rule rows stay. Headings stay. Pure: tested."""
    ev = Evidence(reads)
    pool: List[float] = []
    out_lines: List[str] = []
    cut: List[Dict[str, Any]] = []
    lead_seen = False
    lead_cut = False
    for raw in (text or "").split("\n"):
        s = raw.strip()
        if not s or s.startswith("#") or figcheck.TABLE_RULE.match(s) or s.lower().startswith(("sources:", "source:")):
            out_lines.append(raw)
            continue
        if s.startswith("|"):
            bad = faults(s, ev, pool)
            if bad:                     # marked; dropped below unless it is the header row (the one the rule row follows)
                out_lines.append("\x00" + raw)
                cut.append({"sentence": s[:200], "faults": bad})
            else:
                out_lines.append(raw)
            continue
        mark, body = _mark(raw)
        kept: List[str] = []
        for i, sen in enumerate(sentences(body)):
            bad = faults(sen, ev, pool)
            if bad:
                cut.append({"sentence": sen[:200], "faults": bad})
                if not lead_seen and i == 0 and not mark:
                    lead_cut = True
            else:
                kept.append(sen)
            if not lead_seen and not mark:
                lead_seen = True
        if not lead_seen and mark:
            lead_seen = True
        if kept:
            out_lines.append(mark + " ".join(kept))
    # a table's header row (followed by its rule row) is never cut
    final: List[str] = []
    for i, ln in enumerate(out_lines):
        if ln.startswith("\x00"):
            nxt = out_lines[i + 1] if i + 1 < len(out_lines) else ""
            if figcheck.TABLE_RULE.match(nxt.strip()):
                final.append(ln[1:])
                cut = [c for c in cut if c["sentence"] != ln[1:].strip()[:200]]
            continue
        final.append(ln)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(final)).strip()
    n = len(cut)
    if n and not lead_cut:
        body = body + "\n\n" + LEFT_OUT.format(n=n, s="" if n == 1 else "s", it="it" if n == 1 else "them")
    return {"text": body, "cut": cut, "leadCut": lead_cut, "kept": not lead_cut}


# ------------------------------------------------------------------------------------------------ the general path
DATA_READS = {"lookup_glossary", "read_finlit_page", "search_learn", "get_learn_doc"}


def is_general(named: Sequence[str], read_names: Iterable[str]) -> bool:
    """No company named and nothing read from FinLit's data (the Glossary and Learn pages are explanations, not data). Pure."""
    return not named and not [n for n in read_names if n not in DATA_READS]


def general(text: str, names_a_company: bool) -> Dict[str, Any]:
    """The general path's deterministic check. Passed: {text with GENERAL_LABEL, ok: True}. Refused: {ok: False, why}. A figure is allowed only
    inside a worked example; no company, date, rule, person, forecast or advice at all. Pure: tested."""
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
    return {"ok": True, "text": t if t.endswith(GENERAL_LABEL) else f"{t}\n\n{GENERAL_LABEL}"}


def refused_reply(term: Optional[Dict[str, Any]]) -> str:
    """The Glossary entry for the term asked, or the honest line. Pure."""
    if term and term.get("meaning"):
        lines = [f"{term.get('term')}: {' '.join(str(term['meaning']).split())}"]
        for k in ("why", "how"):
            if term.get(k):
                lines.append(" ".join(str(term[k]).split()))
        return "\n\n".join(lines + ["Source: FinLit's Glossary (finlitventures.com/glossary)"])
    return HONEST
