"""The writer's lines checked by the ids they cite (the coordinator, 27 Dec 2026: #2724 by id).

The writer names every figure by its cell id ("{tyrex.np.q2fy27}") and rests every claim on the sentence it comes from ("[e3]"), from the small
document of what FinLit read (answerdoc / answerwords: facts(), evidence(), badges()). An id proves which figure was meant, not that the words
around it are right, so a line is checked for the words that CONTRADICT its cited figures:

    1. another held measure's name, another company, another period, group against standalone, the wrong direction, the wrong unit, or a level
       said where the cell is a change (and a change where it is a level). Contradiction only: a word the check does not know is no contradiction.
    2. a worked-out figure in words ("about a third of", "double") is worked out again from the cells it names, at the printed rounding, within
       the band its words give; only ratios of the same unit (and, for a share, the same period).
    3. a cause stands in the one cited sentence as a cause: "X happened, and Y fell" is not "Y fell because of X".
    4. a typed figure: if exactly one held cell fits its value (and the measure, company and period the line names), that id is attached;
       otherwise the line is cut. Never the whole answer.
    7. a definition rests on the Glossary's sentence, cited like any other.

A line with no figure and no cited sentence passes only when it names no company, no person and no event: a general explanation.

Ids never reach a member: member_text() swaps each "{id}" for its display and drops each "[eN]", and gives the line's source ids (badges) first.

Pure: tested (tests/test_cite_check.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import answerdoc as D
from . import answerwords as W

EREF = re.compile(r"\[(e\d+)\]")
NUMBER = re.compile(r"(?<![\w.])(?:\u20b9|Rs\.? ?)?\d{1,3}(?:,\d{2,3})*(?:\.\d+)?(?![\w])|(?<![\w.])\d+(?:\.\d+)?(?![\w])")

# ------------------------------------------------------------------------------------------------ measures by their names
# The standard result lines (answerfill's names) and the words people use for them. A KPI the table does not know is never contradicted by a name.
MEASURE_WORDS: Dict[str, Tuple[str, ...]] = {
    "rev": ("revenue", "revenues", "sales", "turnover", "topline", "top line", "income from operations", "interest earned"),
    "np": ("net profit", "profit after tax", "pat", "net loss", "bottom line", "net income"),
    "op": ("operating profit", "ebitda", "ebit"),
    "opm": ("operating margin", "ebitda margin", "operating profit margin"),
    "npm": ("net profit margin", "net margin", "pat margin"),
    "pbt": ("profit before tax", "pre-tax profit", "pretax profit"),
    "eps": ("earnings per share", "eps"),
    "debt": ("borrowings", "debt", "gross debt"),
    "exp": ("total expenses", "total costs"),
    "oi": ("other income",),
    "inc": ("total income",),
    "nii": ("net interest income", "nii"),
    "fin": ("interest paid", "finance cost", "finance costs", "interest cost", "interest costs"),
    "dep": ("depreciation",),
    "tax": ("tax expense", "tax bill"),
    "fcf": ("free cash flow",),
}
_PHRASES = sorted(((p, k) for k, ps in MEASURE_WORDS.items() for p in ps), key=lambda x: -len(x[0]))
# a measure word followed by one of these names another, finer measure ("sales growth", "same-store sales", "revenue per room"): no contradiction
_FINER_AFTER = re.compile(r"^[ -](?:growth|volume|volumes|mix|per\b|realisation|realization|share|ratio|run-rate|guidance|target|margin|yield|"
                          r"of (?:the )?(?:segment|division|business|unit))", re.I)
_FINER_BEFORE = re.compile(r"(?:days of|months of|weeks of|times|% of|per ?cent of|share of|ratio of|multiple of|same[- ]store|like[- ]for[- ]like|segment|export|exports|domestic|retail|branded|volume|segmental|digital|online|"
                           r"[A-Z][a-z]+ (?:division|segment)|its \w+ business)[ -]$", re.I)

UP = re.compile(r"\b(?:ros[e]|rises?|rising|risen|grew|grow(?:s|ing|n)?|increas\w*|(?<!made )(?<!make )(?<!makes )(?<!making )up(?! to\b)|higher|climb\w*|jump\w*|improv\w*|expand\w*|gain\w*|"
                r"advanc\w*|surg\w*|doubl\w*|tripl\w*|went up|picked up|stronger|better|accelerat\w*)\b", re.I)
DOWN = re.compile(r"\b(?:fell|fall(?:s|ing|en)?|drop\w*|declin\w*|decreas\w*|down|lower|slid\w*|shrank|shrunk|shrink\w*|contract\w*|dipp?\w*|"
                  r"slump\w*|plung\w*|eas(?:ed|ing)|went down|weaken\w*|worse\w*|deteriorat\w*|weaker|slow(?:ed|ing|s)?|decelerat\w*|halv\w*)\b", re.I)
WIDEN, NARROW = re.compile(r"\bwiden\w*\b", re.I), re.compile(r"\bnarrow\w*\b", re.I)
CAUSE_SAID = re.compile(r"\b(?:because|due to|led to|lead to|leads to|led \w+(?: \w+)? to|prompted|forced|caused|the main reason|explains? (?:most|much|all|part|half)|owing to|thanks to|led by|driven by|as a result|caused by|on account of|resulted in|reasons?|"
                        r"credit(?:s|ed)? \w+(?: \w+){0,6} (?:for|with)|attribut\w*|blam\w*|helped by|on the back of|boosted by|hurt by|"
                        r"weighed (?:on|down)|lifted by|pulled down|dragged|hit by|offset by|since)\b", re.I)
_STANDALONE, _GROUP = re.compile(r"\bstand-?alone\b", re.I), re.compile(r"\b(?:consolidated|group|groupwide|group-wide)\b", re.I)
_UNIT_AFTER = re.compile(r"^ ?(?:%|per ?cent\b|percent\b|crore\b|cr\b|lakh\b|percentage points?\b|basis points?\b|bps\b|times\b|x\b|bn\b|billion\b|"
                         r"million\b|mn\b)", re.I)
_UNIT_BEFORE = re.compile(r"(?:\u20b9|\bRs\.?|\bINR) ?$", re.I)
CHANGE_OPS = ("growth", "change", "difference", "size")
HEDGE = re.compile(r"\b(about|around|roughly|approximately|some|close to|nearly|almost|just under|just over|over|more than|above|under|less than|"
                   r"below|at least)\s*$", re.I)
FRACTIONS = {"half": 0.5, "a half": 0.5, "one half": 0.5, "a third": 1 / 3, "one third": 1 / 3, "one-third": 1 / 3, "two-thirds": 2 / 3,
             "two thirds": 2 / 3, "a quarter": 0.25, "one quarter": 0.25, "one-quarter": 0.25, "three-quarters": 0.75, "three quarters": 0.75,
             "a fifth": 0.2, "one fifth": 0.2, "one-fifth": 0.2, "a tenth": 0.1, "one tenth": 0.1, "one-tenth": 0.1, "two-fifths": 0.4}
MULTIPLES = {"double": 2.0, "doubled": 2.0, "twice": 2.0, "two times": 2.0, "triple": 3.0, "tripled": 3.0, "three times": 3.0, "thrice": 3.0,
             "four times": 4.0, "quadrupled": 4.0, "halved": 0.5}
_FRACTION = re.compile(r"(?<!first )(?<!second )(?<!1st )(?<!2nd )(?<!the )\b(" + "|".join(sorted(map(re.escape, FRACTIONS), key=len, reverse=True))
                       + r")\b(?! percentage)(?![- ](?:year|yearly|of (?:the )?(?:year|fy)))", re.I)
_MULTIPLE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, MULTIPLES), key=len, reverse=True)) + r")\b(?![- ](?:stack|digit|decker|edged|check))", re.I)
NEGATION = re.compile(r"\b(?:not|no|never|neither|nor|without|n't|as against|rather than|instead of|unlike|other than|as opposed to)\b", re.I)
# a line that defines a measure or says how to read one (the coordinator, 27 Dec 2026): it must cite its Glossary or Learn sentence
DEFINES = re.compile(r"^(?!(?:here|there|this|that|it|these|those|what|which|who|so|now|below|above)\b)(?:an? |the )?[A-Za-z][\w /&+()'-]{1,60}? (?:is|are|means|measures|refers to|is defined as|is worked out as|"
                     r"is calculated as|is the share|tells|shows how)\b|\b(?:a higher|a lower|a rising|a falling|higher|lower)\b[^.;]{0,60}\b"
                     r"(?:means|signals|suggests|indicates|shows|tells)\b", re.I)
# what a claim's cited sentence must hold, beyond ordinary words (the coordinator, 27 Dec 2026): a plan stays a plan; a rank or comparison
# stands in the sentence
PLAN = re.compile(r"\b(?:expect\w*|aim(?:s|ed|ing)?|plan(?:s|ned|ning)?|intend\w*|target(?:s|ed|ing)?|hop(?:e|es|ed|ing)|propos\w*|will|would|shall|seek\w*|look(?:s|ing)? to|"
                  r"guid\w*|outlook|likely|envisag\w*|anticipat\w*|forecast\w*|subject to|pending|to be)\b", re.I)
RANK = re.compile(r"\b(?:largest|biggest|highest|lowest|smallest|fastest|slowest|strongest|weakest|best|worst|record|leading|top|"
                  r"first(?! (?:half|quarter|nine|six|three)\b)|(?:the )?only (?:company|maker|player|firm|one|listed)|sole|unmatched|unique|"
                  r"second-largest|second-biggest)\b", re.I)
MOVED = re.compile(r"\b(?:rose|rises?|risen|fell|falls?|fallen|grew|grows?|grown|increased|decreased|declined|dropped|jumped|climbed|slipped|"
                   r"shrank|shrunk|expanded|contracted|improved|deteriorated|doubled|halved|surged|plunged|slumped|widened|narrowed)\b", re.I)
TITLES = set("""ceo cfo coo cto md cmd chairman chairperson chair director officer managing chief executive financial operating president founder
promoter head vice whole-time wholetime joint group""".split())
_PROPER = re.compile(r"(?<=[\w,;)%] )([A-Z][A-Za-z&'-]+)")
SAID_BY = re.compile(r"\b(?:said|says|told|added|stated|noted|explained|according to)\b", re.I)
EVENT = re.compile(r"\b(?:announc\w*|approv\w*|acquir\w*|launch\w*|sign\w*|won|commission\w*|appoint\w*|resign\w*|declar\w*|merg\w*|bought|sold|"
                   r"opened|closed|raised|issued|completed|filed|received|awarded|entered|exited|recommend\w*)\b", re.I)
STOP = set("""a an the of in on at to for from by with and or but as is are was were be been being it its it's this that these those their there
than then so such into over under about around up down per each any all both more most less least very also only just which who whom whose what when where
while had has have having do does did will would can could may might should shall our we you your they them his her he she i one""".split())
SOFT = set("""company company's firm business quarter quarters year years period periods earlier later latest last previous prior same figure figures
compared against versus vs number level levels total overall reported reports report said says told added stated noted rose fell grew increased
decreased declined higher lower up down nearly almost about around roughly close some over under more less just million crore lakh percent cent
per points percentage rs inr""".split())


# irregular forms and the plainest synonyms, so a sentence said in other everyday words is still the same sentence
IRREGULAR = {"bought": "buy", "sold": "sell", "sale": "sell", "sales": "sell", "took": "take", "taken": "take", "rose": "rise", "risen": "rise",
             "fell": "fall", "fallen": "fall", "grew": "grow", "grown": "grow", "won": "win", "paid": "pay", "made": "make", "began": "begin",
             "begun": "begin", "kept": "keep", "led": "lead", "met": "meet", "spent": "spend", "built": "build", "held": "hold", "gave": "give",
             "given": "give", "saw": "see", "seen": "see", "cut": "cut", "raise": "increas", "raised": "increas", "raises": "increas", "hike": "increas",
             "hiked": "increas", "again": "further", "purchase": "buy", "purchased": "buy", "firm": "company", "firms": "company"}


def stem(w: str) -> str:
    w = w.lower().strip("'’").removesuffix("'s").removesuffix("’s")
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        w = w[:-1]
    for suf in ("ation", "ment", "ing", "ied", "ed", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)] + ("y" if suf == "ied" else "")
            break
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiouls":       # "slipped" -> "slip"
        w = w[:-1]
    return w[:7]


def words(text: str) -> List[str]:
    return [stem(w) for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", text or "") for w in w.split("-") if w and w.lower() not in STOP]


# ------------------------------------------------------------------------------------------------ periods
_MON = {m.lower(): i + 1 for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))}
_Q = re.compile(r"\bQ([1-4])\s?(?:FY\s?)?'?(\d{2}|\d{4})\b|\b([1-4])Q\s?FY\s?(\d{2}|\d{4})\b", re.I)
_FY = re.compile(r"\b(?:FY|fiscal(?: year)?|financial year)\s?'?(\d{2}|\d{4})(?:[-\u2013](\d{2,4}))?\b", re.I)
_MONTHQ = re.compile(r"\b(?:(?:quarter|three months|six months|half[- ]year|year|nine months)\s+(?:ended|ending|to|through)\s+(?:\d{1,2}\s+)?"
                     r"([A-Z][a-z]{2})[a-z]*,?\s+(\d{4})|([A-Z][a-z]{2})[a-z]*\s+(\d{4})\s+quarter)\b")


def _fy(y: str) -> int:
    n = int(y)
    return n % 100


def periods_in(text: str) -> Set[Tuple[str, int, int]]:
    """The periods a text states, as (kind, fiscal year's last two digits, quarter or 0): "Q2 FY27", "quarter ended September 2026" and
    "September 2026 quarter" are all ("q", 27, 2); "FY27" is ("y", 27, 0)."""
    out: Set[Tuple[str, int, int]] = set()
    t = text or ""
    for m in _Q.finditer(t):
        q, y = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        out.add(("q", _fy(y), int(q)))
    for m in _MONTHQ.finditer(t):
        mon, yr = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        mo = _MON.get(mon.lower()[:3])
        if mo:
            fy = (int(yr) + (1 if mo >= 4 else 0)) % 100
            out.add(("q", fy, ((mo - 4) % 12) // 3 + 1))
    for m in _FY.finditer(_Q.sub(" ", t)):
        y = m.group(2) or m.group(1)
        out.add(("y", _fy(y) if len(y) != 4 or not m.group(2) else _fy(y), 0))
    return out


def _cell_period(f: Dict[str, Any], facts: Optional[Dict[str, Dict[str, Any]]] = None) -> Set[Tuple[str, int, int]]:
    """A cell's period; for a worked-out cell, also the periods of the cells it was worked out from ("4 times the revenue of FY26")."""
    out = periods_in(str(f.get("period") or ""))
    for i in ((f.get("derived") or {}).get("inputs") or []) if facts else []:
        if i in facts:
            out |= _cell_period(facts[i], facts)
    return out


def _period_fits(stated: Set[Tuple[str, int, int]], held: Set[Tuple[str, int, int]]) -> bool:
    """A stated period fits a cell's when they are the same, or one is the year the other quarter falls in."""
    if not stated or not held:
        return True
    for s in stated:
        for h in held:
            if s == h or (s[0] == "y" and h[0] == "q" and s[1] == h[1]) or (h[0] == "y" and s[0] == "q" and s[1] == h[1]):
                return True
    return False


# ------------------------------------------------------------------------------------------------ the cells a line names
# an id's own word for a standard measure ("ebitda", "pat", "sales")
ID_WORDS = {"revenue": "rev", "sales": "rev", "turnover": "rev", "ebitda": "op", "ebit": "op", "pat": "np", "netprofit": "np", "profit": "np",
            "ebitdam": "opm", "ebitdamargin": "opm", "opmargin": "opm", "pbt": "pbt", "borrowings": "debt", "interest": "fin", "finance": "fin",
            "depreciation": "dep"}


def measure_of(cid: str, f: Dict[str, Any], facts: Dict[str, Dict[str, Any]]) -> str:
    """The standard measure a cell is about ("np", "rev", ...), or "" for one the table does not know; a worked-out cell is its first input's
    (a margin, "share", is its own measure only when its id says so)."""
    toks = re.split(r"[._]", cid.lower())
    for t in toks:
        if t in MEASURE_WORDS:
            return t
    for t in toks:
        if t in ID_WORDS:
            return ID_WORDS[t]
    d = f.get("derived") or {}
    if d.get("op") in CHANGE_OPS and d.get("inputs") and d["inputs"][0] in facts and d["inputs"][0] != cid:
        return measure_of(d["inputs"][0], facts[d["inputs"][0]], facts)
    m = str(f.get("measure") or "").lower()
    return next((t for t in re.split(r"[._]", m) if t in MEASURE_WORDS), "")


_RATE_ID = re.compile(r"(?:^|[._])(?:\w*gr|\w*growth|yoy|qoq|chg|change|\w*cagr)(?:$|[._])")


def is_change(f: Dict[str, Any], cid: str = "") -> bool:
    """A change: worked out from two figures, in percentage points, signed, or a percentage whose own id names it a growth rate ("volgr")."""
    d = f.get("derived") or {}
    return (d.get("op") in CHANGE_OPS or f.get("unit") in ("pp", "pp2") or bool(f.get("signed"))
            or (f.get("unit") in ("pct", "pct2") and bool(_RATE_ID.search(cid.lower()))))


def direction_of(cid: str, facts: Dict[str, Dict[str, Any]]) -> Optional[int]:
    """+1 up, -1 down, 0 flat for a cell that compares two figures (a growth, change, difference or its size), from its inputs' values; None
    for a level."""
    f = facts.get(cid) or {}
    d = f.get("derived") or {}
    got = d.get("inputs") or []
    if d.get("op") == "size" and len(got) == 1:
        return direction_of(got[0], facts)
    if d.get("op") in ("growth", "change", "difference") and len(got) == 2:
        a, b = (facts.get(i, {}).get("value") for i in got)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return (a > b) - (a < b)
    v = f.get("value")
    if f.get("signed") and isinstance(v, (int, float)):
        return (v > 0) - (v < 0)
    return None


def _clauses(text: str) -> List[Tuple[int, int]]:
    """Spans of the line's clauses: split at "; ", ", while ", ", but ", ", whereas " and sentence ends."""
    cuts = [0] + [m.end() for m in re.finditer(r"; |, while |, but |, whereas |, against which |(?<=[a-z0-9)%])\. (?=[A-Z])", text)] + [len(text)]
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def _measure_named(span: str) -> List[Tuple[int, int, str]]:
    """(start, end, measure) for each measure the span names by a standard name, longest names first, not one inside another, and not one that
    names a finer measure ("sales growth", "same-store sales")."""
    low = span.lower()
    out: List[Tuple[int, int, str]] = []
    for p, k in _PHRASES:
        for m in re.finditer(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", low):
            if any(s <= m.start() < e or s < m.end() <= e for s, e, _ in out):
                continue
            if _FINER_AFTER.match(span[m.end():]) or _FINER_BEFORE.search(span[:m.start()]):
                out.append((m.start(), m.end(), ""))
                continue
            out.append((m.start(), m.end(), k))
    return sorted(out)


class Line:
    """One line as written, its cited cells and sentences, and its faults."""

    def __init__(self, text: str):
        self.raw = " ".join(str(text or "").split())
        self.cites = EREF.findall(self.raw)
        self.text = EREF.sub("", self.raw).replace(" .", ".").replace(" ,", ",").strip()
        self.refs = D.refs(self.text)
        self.faults: List[str] = []
        self.attached: List[str] = []
        self.tool_figures: List[str] = []         # figures typed from the writer's own tool reads in this answer


class Checker:
    """Checks lines against one document (answerwords.facts and evidence) and the names of the companies FinLit knows."""

    def __init__(self, doc: Dict[str, Any], names: Optional[Dict[str, Sequence[str]]] = None, tool_text: str = ""):
        self.doc = doc
        # what the writer's own tool calls returned in this answer: a figure typed from it is the tools' figure, checked by the figure check
        # (memory.tool_results_of), not one of this document's
        self.tool_text = " ".join(str(tool_text or "").split())
        self.facts = W.facts(doc)
        self.evidence = {e["id"]: e for e in W.evidence(doc)}
        cells = doc.get("cells") or {}
        speakers = {D.said(x.get("text"), cells): str(x.get("speaker") or "") for b in doc.get("blocks") or [] if b.get("kind") == "quote"
                    for x in b.get("items") or [] if isinstance(x, dict) and x.get("speaker")}
        for e in self.evidence.values():           # who said it: their name and title stand in the sentence as its speaker
            if speakers.get(e["text"]):
                e["speaker"] = speakers[e["text"]]
        self.names = {str(s).upper(): [n for n in ns if n] for s, ns in (names or {}).items()}
        subj = (doc.get("subject") or {})
        if subj.get("kind") == "company" and subj.get("id"):
            self.names.setdefault(str(subj["id"]).upper(), [])

    # ---------------------------------------------------------------- whom a span names
    def companies_named(self, span: str) -> Set[str]:
        out = set()
        for sym, ns in self.names.items():
            for n in list(ns) + [sym]:
                n = n.strip()
                if len(n) >= 3 and re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![a-z])", span, re.I if n != sym else 0):
                    out.add(sym)
        return out

    def company_of(self, cid: str) -> str:
        f = self.facts.get(cid) or {}
        c = str(f.get("company") or "").upper()
        if c:
            return c
        subj = self.doc.get("subject") or {}
        return str(subj.get("id") or "").upper() if subj.get("kind") == "company" else ""

    # ---------------------------------------------------------------- typed figures (term 4)
    def attach(self, line: Line) -> None:
        """A figure typed as text: the one held cell whose display it is (and that fits the measure, company and period its clause names) is
        attached by id; with none, or more than one, the line is cut."""
        cited_text = " ".join(self.evidence[e]["text"] for e in line.cites if e in self.evidence)
        out, pos = [], 0
        body = line.text
        blank = D.REF.sub(lambda r: "#" * len(r.group(0)), body)      # never a number inside an id
        for m in NUMBER.finditer(blank):
            tok = m.group(0)
            plain = re.sub(r"^(?:\u20b9|Rs\.? ?)", "", tok)
            if self._is_period_number(body, m) or (plain and re.search(r"(?<![\d.,])" + re.escape(plain) + r"(?![\d])", cited_text)):
                continue
            if plain and self.tool_text and re.search(r"(?<![\d.,])" + re.escape(plain) + r"(?![\d])", self.tool_text):
                line.tool_figures.append(plain)
                continue
            span = self._clause_of(body, m.start())
            fits = [cid for cid, f in self.facts.items() if self._display_number(f) == plain.replace(",", "")
                    and self._fits_span(cid, span)]
            if len(fits) == 1:
                tail = body[m.end():]
                unit = _UNIT_AFTER.match(tail)
                end = m.end() + (unit.end() if unit and self._unit_in_display(fits[0]) else 0)
                start = m.start()
                before = _UNIT_BEFORE.search(body[:start])
                if before and str(self.facts[fits[0]].get("display", "")).startswith(D.RUPEE):
                    start = before.start()
                out.append(body[pos:start] + "{" + fits[0] + "}")
                pos = end
                line.attached.append(fits[0])
            else:
                line.faults.append(f"{tok}: a figure not named by its id, and {'no' if not fits else 'more than one'} held figure fits it")
        if line.attached:
            line.text = "".join(out) + body[pos:]
            line.refs = D.refs(line.text)

    def _is_period_number(self, body: str, m: "re.Match[str]") -> bool:
        around = body[max(0, m.start() - 12):m.end() + 6]
        tok = m.group(0)
        if re.fullmatch(r"(?:19|20)\d\d", tok) or re.search(r"\b(?:Q[1-4]|FY|H[12])\s?'?" + re.escape(tok) + r"\b", around, re.I):
            return True
        return bool(re.match(r"\s?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b", body[m.end():])) and len(tok) <= 2

    def _display_number(self, f: Dict[str, Any]) -> str:
        nums = re.findall(r"\d[\d,]*(?:\.\d+)?", str(f.get("display") or ""))
        return nums[0].replace(",", "") if len(nums) == 1 else ""

    def _unit_in_display(self, cid: str) -> bool:
        return bool(re.search(r"%|crore|times|percentage points|days", str(self.facts[cid].get("display") or "")))

    def _fits_span(self, cid: str, span: str) -> bool:
        f = self.facts[cid]
        named = [k for _, _, k in _measure_named(span) if k]
        mine = measure_of(cid, f, self.facts)
        if named and mine and mine not in named:
            return False
        if self._names_another(cid, span):
            return False
        who = self.companies_named(span)
        if who and self.company_of(cid) and self.company_of(cid) not in who:
            return False
        return _period_fits(periods_in(span), _cell_period(f))

    def _clause_of(self, text: str, at: int) -> str:
        for s, e in _clauses(text):
            if s <= at < e:
                return text[s:e]
        return text

    # ---------------------------------------------------------------- term 1: words that contradict a cited cell
    def contradictions(self, line: Line) -> None:
        text = line.text
        for s, e in _clauses(text):
            clause = text[s:e]
            refs = [(m.start(), m.end(), m.group(1)) for m in D.REF.finditer(clause)]
            prev_end = 0
            for i, (rs, re_, cid) in enumerate(refs):
                f = self.facts.get(cid)
                if f is None:
                    line.faults.append(f"{{{cid}}}: no such figure")
                    prev_end = re_
                    continue
                lead = clause[prev_end:rs]                          # the words that introduce this figure
                nxt = refs[i + 1][0] if i + 1 < len(refs) else len(clause)
                trail = clause[re_:nxt]
                self._measure_check(line, cid, f, lead, clause[:rs])
                other = self._names_another(cid, lead)
                if other:
                    line.faults.append(f"{{{cid}}}: the words name another held figure, {{{other}}}")
                self._company_check(line, cid, lead, clause)
                self._period_check(line, cid, f, clause, [r[2] for r in refs])
                self._basis_check(line, cid, f, clause)
                self._unit_check(line, cid, f, clause[:rs], trail)
                self._level_change_check(line, cid, f, lead)
                prev_end = re_
            self._direction_check(line, clause, [r[2] for r in refs])

    def _measure_check(self, line: Line, cid: str, f: Dict[str, Any], lead: str, before: str) -> None:
        mine = measure_of(cid, f, self.facts)
        named = _measure_named(lead) or _measure_named(before)[-1:]
        if re.search(r"\b(?:an? )?operating\s*$", lead, re.I) and mine in ("np", "rev", "pbt"):
            line.faults.append(f"{{{cid}}}: named as operating profit or loss, but it is {MEASURE_WORDS[mine][0]}")
            return
        loose = self._modifier_not_held(cid, f, lead)
        if loose:
            line.faults.append(f"{{{cid}}}: named as {loose}, which this figure is not")
            return
        if not named:
            return
        k = named[-1][2]                                            # the name nearest before the figure
        if not k:
            span = lead if _measure_named(lead) else before
            a, b = named[-1][0], named[-1][1]
            finer = self._finer_not_held(cid, f, span[:a], span[a:b], span[b:])
            if finer:
                line.faults.append(f"{{{cid}}}: named as {finer}, which this figure is not")
            return
        if not mine or k == mine:
            return
        d = f.get("derived") or {}
        if d.get("op") == "share" and k in {measure_of(i, self.facts.get(i) or {}, self.facts) for i in d.get("inputs") or []}:
            return                                                  # "operating profit was a fifth of revenue ({opm})": its part or its whole
        if {k, mine} <= {"op", "opm"} and f.get("unit") in ("pct", "pct2"):
            return
        if mine in ("opm", "npm") and k in ("op", "np") and re.search(r"margin", lead, re.I):
            return
        line.faults.append(f"{{{cid}}}: named as {MEASURE_WORDS[k][0]}, but it is {MEASURE_WORDS[mine][0]}")

    def _modifier_not_held(self, cid: str, f: Dict[str, Any], lead: str) -> Optional[str]:
        """A word right before a measure's name ("B2C revenue", "container revenue") beside a figure that is the plain measure itself: the
        words name a part of it, a wrong figure under a right number, unless the figure's id or measure carries the word (the coordinator, 27
        Dec 2026: cut by default, not by a list)."""
        m = re.search(r"([A-Za-z][A-Za-z0-9&'\u2019-]*) (revenue|revenues|sales|income|profit|ebitda|turnover|orders?|volumes?)"
                      r"(?: (?!growth|margin|share|mix|per\b)\w+)?\s*"
                      r"(?:was|were|of|at|stood at|came to|came in at|reached|rose to|fell to|grew to|totalled|is|:)?\s*"
                      r"(?:about |around |nearly |almost |some |roughly )?$", lead, re.I)
        if not m:
            return None
        mod, noun = m.group(1), m.group(2).lower()
        lm = re.sub(r"['\u2019]s?$", "", mod.lower())
        plain_words = STOP | SOFT | {"net", "total", "gross", "overall", "reported", "quarterly", "annual", "consolidated", "standalone", "group",
                                     "headline", "core", "operating", "top-line", "topline", "half-yearly", "yearly", "its", "their", "her",
                                     "whose", "combined", "aggregate", "underlying", "adjusted", "comparable", "recurring", "q1", "q2", "q3", "q4",
                                     "quarter-on-quarter", "year-on-year", "yoy", "qoq", "sequential", "y-o-y", "q-o-q", "on-year", "on-quarter"}
        head = lead[:m.end(1)]
        by_name = any(re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?:['\u2019]s?)?$", head, re.I)
                      for sym, ns in self.names.items() for n in list(ns) + [sym] if n)
        if lm in plain_words or by_name or periods_in(mod) or lm[:3] in _MON or re.fullmatch(r"fy\d+|\d+", lm):
            return None
        k = ID_WORDS.get(noun.rstrip("s"), ID_WORDS.get(noun)) or ("rev" if noun.startswith(("revenue", "turnover", "sales")) else
                                                                  "op" if noun == "ebitda" else "np" if noun == "profit" else "")
        if not k or measure_of(cid, f, self.facts) != k:
            return None                                     # the figure is not the plain measure: its own checks read it
        toks = [t for t in re.split(r"[._\s]+", (cid + " " + str(f.get("measure") or "")).lower()) if t]
        if any(t.startswith(lm[:3]) or lm.startswith(t) and len(t) >= 2 and t not in (k, "q2fy27") for t in toks[1:]):
            return None
        return f"{mod} {noun}"

    def _finer_not_held(self, cid: str, f: Dict[str, Any], before: str, name: str, after: str) -> Optional[str]:
        """A finer measure named beside a figure ("same-store sales growth", "export revenue") that the figure's id and measure do not carry: a
        wrong figure under a right number (the coordinator, 27 Dec 2026). None when the figure is that measure, or the words are not a cut."""
        toks = set(re.split(r"[._]", cid.lower())) | set(re.split(r"[\s._]+", str(f.get("measure") or "").lower()))
        has = lambda w: any(t.startswith(w[:3]) for t in toks if t)              # noqa: E731
        d = (f.get("derived") or {}).get("op")
        m = _FINER_BEFORE.search(before)
        if m:
            mod = m.group(0).strip(" -").lower()
            if re.match(r"(?:days|months|weeks) of|times|% of|per ?cent of|share of|ratio of|multiple of", mod):
                return None                                         # "% of revenue": a ratio, checked by its unit and its parts
            keys = {"same-store": ("ss", "same", "sto", "lfl"), "same store": ("ss", "same", "sto", "lfl"), "like-for-like": ("lfl", "lik", "ss"),
                    "like for like": ("lfl", "lik", "ss")}.get(mod, (re.sub(r"[^a-z]", "", mod.split()[0])[:3],))
            if not any(t.startswith(k) for t in toks if t for k in keys):
                return f"{mod} {name.strip()}"
            return None
        m = _FINER_AFTER.match(after)
        if m:
            w = m.group(0).strip(" -").split()[0].lower()
            if w == "growth" and is_change(f, cid) or w == "margin" and f.get("unit") in ("pct", "pct2") or \
                    w == "share" and (d == "share" or f.get("unit") in ("pct", "pct2")) or w in ("of",) or has(w):
                return None
            k = next((x for _, _, x in _measure_named(name) if x), "")
            if w in ("volume", "volumes", "realisation", "realization", "per", "mix", "yield") and k and measure_of(cid, f, self.facts) == k:
                return f"{name.strip()} {w}"
        return None

    def _names_another(self, cid: str, lead: str) -> Optional[str]:
        """Another held figure of the same company and period whose own id the words before this one name ("subscription revenue" is
        "subrev", not "adrev"), when this one's id does not: the words name a different figure. None otherwise."""
        m = re.search(r"([A-Za-z][A-Za-z&-]{2,}) (revenue|revenues|sales|income|profit|cost|costs|volume|volumes|margin|orders?)\b[^{}]{0,25}$", lead, re.I)
        if not m:
            return None
        mod, noun = m.group(1).lower(), m.group(2).lower()
        if mod in STOP or mod in ("net", "total", "operating", "gross", "its", "their", "quarterly", "annual"):
            return None
        short = {"revenue": "rev", "revenues": "rev", "sales": "sales", "income": "inc", "profit": "profit", "cost": "cost", "costs": "cost",
                 "volume": "vol", "volumes": "vol", "margin": "margin", "order": "order", "orders": "order"}[noun]
        keys = {mod[:3] + short, mod[:4] + short, mod + short, mod[:3] + noun[:3]}
        toks = lambda c: set(re.split(r"[._]", c.lower()))                       # noqa: E731
        if keys & toks(cid) or any(t.startswith(mod[:3]) for t in toks(cid)):
            return None
        per, who = _cell_period(self.facts.get(cid) or {}), self.company_of(cid)
        for o, g in self.facts.items():
            if o != cid and keys & toks(o) and self.company_of(o) == who and _period_fits(per, _cell_period(g)):
                return o
        return None

    def _company_check(self, line: Line, cid: str, lead: str, clause: str) -> None:
        mine = self.company_of(cid)
        who = self.companies_named(lead) or self.companies_named(clause[: clause.find("{" + cid + "}")])
        if mine and who and mine not in who:
            line.faults.append(f"{{{cid}}}: said of {', '.join(sorted(who))}, but it is {mine}'s figure")

    def _period_check(self, line: Line, cid: str, f: Dict[str, Any], clause: str, refs: List[str]) -> None:
        held = _cell_period(f, self.facts)
        stated = periods_in(D.REF.sub(" ", clause))
        if not stated or not held:
            return
        others = set().union(*(_cell_period(self.facts.get(r) or {}, self.facts) for r in refs if r != cid)) if len(refs) > 1 else set()
        alone = {p for p in stated if not _period_fits({p}, others)} if others else stated
        if alone and not _period_fits(alone, held):
            line.faults.append(f"{{{cid}}}: said for {self._period_words(alone)}, but it is {f.get('period')}")

    @staticmethod
    def _period_words(ps: Iterable[Tuple[str, int, int]]) -> str:
        return ", ".join(f"Q{q} FY{y:02d}" if k == "q" else f"FY{y:02d}" for k, y, q in sorted(ps))

    def _basis_check(self, line: Line, cid: str, f: Dict[str, Any], clause: str) -> None:
        b = str(f.get("basis") or "")
        if b == "consolidated" and _STANDALONE.search(clause) and not _GROUP.search(clause):
            line.faults.append(f"{{{cid}}}: said as standalone, but it is consolidated")
        elif b == "standalone" and re.search(r"\b(?:consolidated|group-wide|groupwide|for the group)\b", clause, re.I) and not _STANDALONE.search(clause):
            line.faults.append(f"{{{cid}}}: said as consolidated, but it is standalone")

    def _unit_check(self, line: Line, cid: str, f: Dict[str, Any], before: str, trail: str) -> None:
        shown = str(f.get("display") or "")
        unit = _UNIT_AFTER.match(trail)
        if unit and (re.search(r"%|crore|times|percentage points|days|\u20b9", shown) or f.get("unit") in ("count", "pts2")):
            if not (f.get("unit") == "count" and re.match(r" ?(?:million|mn|lakh|crore|thousand)\b", trail, re.I) and
                    not re.search(r"million|lakh|crore|mn\b|thousand", shown, re.I)):
                line.faults.append(f"{{{cid}}}: \"{unit.group(0).strip()}\" written after a figure shown as {shown}")
                return
        if _UNIT_BEFORE.search(before) and shown.startswith(D.RUPEE):
            line.faults.append(f"{{{cid}}}: a rupee sign written before a figure shown as {shown}")
        elif _UNIT_BEFORE.search(before) and not shown.startswith(D.RUPEE) and f.get("unit") != "inr":
            line.faults.append(f"{{{cid}}}: rupees said of a figure shown as {shown}")

    def _level_change_check(self, line: Line, cid: str, f: Dict[str, Any], lead: str) -> None:
        tail = lead[-40:]
        chg = is_change(f, cid)
        if re.search(r"\bby\s*(?:about |around |nearly |almost |some |roughly )?$", tail, re.I) and not chg and f.get("unit") != "days":
            line.faults.append(f"{{{cid}}}: said as a change (\"by\"), but it is a level")
        elif re.search(r"\b(?:to|at|stood at|was|were|of|had|has|have|reached|totalled|totaled|numbered|ended (?:the \w+ )?with)\s*"
                       r"(?:about |around |nearly |almost |some |roughly )?$", tail, re.I) and chg:
            # "a rise of {size}", "growth was {growth}", "up {x} at {y}": the words name the change itself
            if re.search(r"\b(?:growth|rise|increase|fall|decline|drop|change|jump|gain|dip|improvement|expansion|contraction|widening|narrowing)"
                         r"\b[^{}]{0,30}$", tail, re.I) and not re.search(r"\bto\s*(?:about |around |nearly |almost |some |roughly )?$", tail, re.I):
                return
            line.faults.append(f"{{{cid}}}: said as a level (\"{tail.split()[-1] if tail.split() else ''}\"), but it is a change")
        elif not chg and f.get("unit") in ("inr_cr", "inr", "count") and re.search(
                r"\b(?:growth|rise|increase|decline|drop|change|jump)\b(?: (?:was|is|of|stood at|came to|at))+\s*(?:about |around |nearly |almost |some |roughly )?$",
                tail, re.I):
            line.faults.append(f"{{{cid}}}: said as a change (\"{re.search(r'(growth|rise|increase|decline|drop|change|jump)', tail, re.I).group(1)}\"), but it is a level")
        elif chg is False and (f.get("unit") in ("pct", "pct2", "inr_cr")) and re.search(r"\b(?:" + UP.pattern + "|" + DOWN.pattern + r")\s*$", tail, re.I):
            line.faults.append(f"{{{cid}}}: a level said as the size of a change")

    def _direction_check(self, line: Line, clause: str, refs: List[str]) -> None:
        plain = D.REF.sub(" ", clause)
        loss = re.search(r"\bloss", plain, re.I)
        ups = len(UP.findall(plain)) + len(WIDEN.findall(plain))
        downs = len(DOWN.findall(plain)) + len(NARROW.findall(plain))
        if bool(ups) == bool(downs):
            return
        said = 1 if ups else -1
        for cid in refs:
            got = direction_of(cid, self.facts)
            if got is None:
                got = self._level_pair_direction(cid, refs)
            if got is None or got == 0:
                continue
            if loss and self._a_loss(cid):
                got = -got                                  # the loss's size moved the other way from the figure
            if got != said:
                line.faults.append(f"{{{cid}}}: said to {'rise' if said > 0 else 'fall'}, but it {'rose' if got > 0 else 'fell'}")
                return

    def _a_loss(self, cid: str) -> bool:
        """The figure, or the figure a change is worked out from, is a loss now (below zero)."""
        f = self.facts.get(cid) or {}
        d = f.get("derived") or {}
        if d.get("op") == "size" and d.get("inputs"):
            return self._a_loss(d["inputs"][0])
        if d.get("op") in ("growth", "change", "difference") and d.get("inputs"):
            v = (self.facts.get(d["inputs"][0]) or {}).get("value")
            return isinstance(v, (int, float)) and v < 0
        v = f.get("value")
        return isinstance(v, (int, float)) and v < 0

    def _level_pair_direction(self, cid: str, refs: List[str]) -> Optional[int]:
        """Two levels of one measure in one clause ("rose to X from Y"): the newer against the older, by their periods."""
        f = self.facts.get(cid) or {}
        mine = measure_of(cid, f, self.facts)
        pa = sorted(_cell_period(f))
        for o in refs:
            g = self.facts.get(o) or {}
            if o == cid or is_change(g) or measure_of(o, g, self.facts) != mine or g.get("unit") != f.get("unit"):
                continue
            pb = sorted(_cell_period(g))
            if not pa or not pb or pa == pb:
                continue
            a, b = f.get("value"), g.get("value")
            if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                continue
            newer, older = (a, b) if (pa[-1][1], pa[-1][2]) > (pb[-1][1], pb[-1][2]) else (b, a)
            return (newer > older) - (newer < older)
        return None

    # ---------------------------------------------------------------- term 2: worked out in words
    def worked(self, line: Line) -> None:
        text = line.text
        for s, e in _clauses(text):
            clause = text[s:e]
            for rx, table in ((_FRACTION, FRACTIONS), (_MULTIPLE, MULTIPLES)):
                for m in rx.finditer(D.REF.sub(lambda r: "#" * len(r.group(0)), clause)):
                    want = table[m.group(1).lower()]
                    refs = D.refs(clause)
                    got = self._ratio(refs, multiple=rx is _MULTIPLE)
                    if got is None:
                        line.faults.append(f"\"{m.group(1)}\": worked out from figures the line does not name by id, of one unit")
                        continue
                    hedge = HEDGE.search(clause[:m.start()])
                    if not _within(got, want, hedge.group(1).lower() if hedge else ""):
                        line.faults.append(f"\"{(hedge.group(1) + ' ') if hedge else ''}{m.group(1)}\": the figures named give {got:.2f}, not {want:.2f}")

    def _ratio(self, refs: List[str], multiple: bool) -> Optional[float]:
        cells = [(r, self.facts[r]) for r in refs if r in self.facts]
        shares = [f for _, f in cells if (f.get("derived") or {}).get("op") == "share" and isinstance(f.get("value"), (int, float))]
        if len(cells) == 1 and shares and not multiple:
            return float(shares[0]["value"]) / 100
        if len(cells) == 1 and multiple and (cells[0][1].get("derived") or {}).get("op") == "times":
            return float(cells[0][1]["value"])
        if len(cells) == 1 and multiple and (cells[0][1].get("derived") or {}).get("op") == "growth":
            return 1 + float(cells[0][1]["value"]) / 100
        levels = [(r, f) for r, f in cells if not is_change(f) and isinstance(f.get("value"), (int, float))]
        if len(levels) < 2:
            return None
        (_, a), (_, b) = levels[0], levels[1]
        if a.get("unit") != b.get("unit") or not b["value"]:
            return None
        if not multiple and _cell_period(a) and _cell_period(b) and not _period_fits(_cell_period(a), _cell_period(b)):
            return None
        va, vb = D.as_shown(a["value"], a["unit"]), D.as_shown(b["value"], b["unit"])
        return float(va) / float(vb)

    # ---------------------------------------------------------------- terms 3 and 7: claims rest on the sentence they cite
    def claims(self, line: Line) -> None:
        plain = D.REF.sub(" ", line.text)
        cited = [self.evidence[e] for e in line.cites if e in self.evidence]
        for e in line.cites:
            if e not in self.evidence:
                line.faults.append(f"[{e}]: no such sentence")
        if CAUSE_SAID.search(plain):
            if not cited:
                line.faults.append("a cause with no sentence cited that states it")
            elif not any(CAUSE_SAID.search(c["text"]) for c in cited):
                line.faults.append("a cause the cited sentence does not state as a cause")
        if RANK.search(plain) and len(line.refs) < 2 and not any(RANK.search(c["text"]) for c in cited) and \
                (cited or line.refs or self.companies_named(plain)):
            line.faults.append(f"a rank or comparison (\"{RANK.search(plain).group(0)}\") that the source does not give")
        if line.refs or cited:
            self._hard_content(line, plain, cited)
        if cited:
            # ordinary words are free (the coordinator, 27 Dec 2026); the sentence must be about the same thing: two content words in common
            mine = [w for w in dict.fromkeys(words(plain)) if w not in SOFT_STEMS and w not in self._name_stems() and w not in TITLES
                    and not PLAN.fullmatch(w) and not SAID_BY.fullmatch(w)]
            theirs = set(w for c in cited for w in words(c["text"] + " " + c.get("speaker", ""))) | self._cell_word_stems(line.refs)
            shared = [w for w in mine if w in theirs or any(_near_stem(w, t) for t in theirs)]
            if len(shared) < min(2, len(mine)):
                line.faults.append("the cited sentence is about something else")
            # a no or a not is read in the part of the sentence the line says (a line may say one clause of a two-clause sentence)
            parts = [x for c in cited for x in re.split(r"[,;:]| and | but | while ", c["text"]) if x.strip()] or [c["text"] for c in cited]
            best = max(parts, key=lambda x: len(set(mine) & set(words(x))))
            neg = bool(NEGATION.search(plain))
            if (neg and not any(NEGATION.search(c["text"]) for c in cited)) or (not neg and NEGATION.search(best)):
                line.faults.append("says the opposite of the cited sentence (a not, no or never)")
            if PLAN.search(plain) and not any(PLAN.search(c["text"]) for c in cited):
                line.faults.append(f"a plan (\"{PLAN.search(plain).group(0)}\") that the cited sentence does not state")
            done = re.search(r"\b(?:has|have|had)\s+(?:now\s+|already\s+)?\w+(?:ed|en|t|un|up)\b|\b(?:started|completed|commissioned|built|set up|"
                             r"launched|opened|finished|refinanced|listed|bought|acquired|raised|began|begun)\b", plain, re.I)
            if done and not PLAN.search(plain) and not re.search(r"\bapprov", plain, re.I):
                for c in cited:
                    if (PLAN.search(c["text"]) or re.search(r"\bapprov\w*|\bboard\b", c["text"], re.I)) and not re.search(
                            r"\b(?:has|have|had) (?:\w+ed|\w+en)\b|\b(?:completed|commissioned|started|began|launched|opened)\b", c["text"], re.I):
                        line.faults.append(f"a plan or approval said as done (\"{done.group(0)}\")")
                        break
            for c in cited:                                 # a plan, hope or approval stays one: "expects" never becomes "has"
                for clause in re.split(r"[,;:]| and | but ", c["text"]):
                    if PLAN.search(clause) and not PLAN.search(plain):
                        cw = {w for w in words(clause) if w not in SOFT_STEMS and w not in self._name_stems()}
                        if len([w for w in mine if w in cw or any(_near_stem(w, t) for t in cw)]) >= 2:
                            line.faults.append(f"a plan or hope (\"{PLAN.search(clause).group(0)}\") said as done")
                            break
        elif not line.refs and not line.attached and not line.tool_figures and not is_heading(line.raw):
            if DEFINES.search(plain) and not self.companies_named(plain) and not SAID_BY.search(plain):
                own = self.glossary_sentence(plain)
                if own:
                    line.cites.append(own)          # the Glossary's own sentence, or it but for filler words: its badge, not a cut
                else:
                    line.faults.append("a definition with no Glossary or Learn sentence cited")
            elif not self.companies_named(plain) and self._about_glossary(plain):
                line.faults.append("a definition with no Glossary or Learn sentence cited")
            elif self.companies_named(plain) or EVENT.search(plain) or (periods_in(plain) and not is_heading(line.raw, loose=True)) or \
                    re.search(r"\bthe (?:company|firm|group|board|management|promoters?)\b", plain, re.I) and (PLAN.search(plain) or done_verb(plain)) or (
                    SAID_BY.search(plain) and (self._proper_nouns(plain) or NUMBER.search(plain))):
                line.faults.append("a claim with no sentence cited")

    def _proper_nouns(self, plain: str) -> List[str]:
        """Names inside the line (not its first word): of a person, place, product or scheme; not a month, a period, a title or a held company."""
        own = self._name_stems() | {n.lower() for ns in self.names.values() for x in ns for n in x.split()}
        out = []
        for m in _PROPER.finditer(plain):
            w = m.group(1)
            lw = re.sub(r"'s$", "", w.lower())
            if lw in own or stem(lw) in own or lw in TITLES or lw[:3] in _MON or re.fullmatch(r"(?:FY|Q[1-4]|H[12])\w*", w) or \
                    lw in ("finlit", "india", "indian", "rs", "inr", "crore", "lakh") or any(lw == x for p, _ in _PHRASES for x in p.split()):
                continue
            out.append(w)
        return out

    def _hard_content(self, line: Line, plain: str, cited: List[Dict[str, Any]]) -> None:
        """What a line holds beyond ordinary words must stand in what it cites (the coordinator, 27 Dec 2026): a name, a period, a measure, a
        direction. One missing: "not in the source"; one opposed: a contradiction. Numbers are the figure check's (attach)."""
        src = " ".join(c["text"] + " " + c.get("speaker", "") + " " + str(c.get("company") or "") for c in cited)
        src_words = set(words(src)) | self._cell_word_stems(line.refs)
        src_low = src.lower()
        src4 = {w[:4] for w in re.findall(r"[a-z]{4,}", src_low)}
        initials = "".join(w[0] for w in re.findall(r"[a-z]+", src_low) if w not in ("of", "and", "the", "in", "for"))
        cell_toks = {t for r in line.refs + line.attached for t in re.split(r"[._\s]+", (r + " " + str((self.facts.get(r) or {}).get("measure") or "")).lower()) if t}
        all_toks = {t for r in self.facts for t in re.split(r"[._]", r.lower()) if t}
        tokens = plain.split()
        for w in self._proper_nouns(plain):
            for part in [x for x in w.split("-") if x[:1].isupper()]:
                lw = part.lower()
                prev = tokens[tokens.index(w) - 1] if w in tokens and tokens.index(w) > 0 else ""
                run = (prev[:1] + part[:1]).lower() if prev[:1].isupper() else ""
                if stem(lw) in src_words or lw[:4] in src4 or re.search(r"(?<![a-z])" + re.escape(lw) + r"(?![a-z])", src_low) or \
                        (part.isupper() and (lw in initials or any(lw in t for t in all_toks))) or \
                        any(lw[:3] in t or (run and t.startswith(run)) for t in cell_toks):
                    continue
                line.faults.append(f"\"{w}\" is not in the source")
                break
        cells_measures = {measure_of(r, self.facts.get(r) or {}, self.facts) for r in line.refs + line.attached}
        for a, b, k in _measure_named(D.REF.sub(lambda m: " " * len(m.group(0)), plain)):
            if k and cited and k not in cells_measures and not set(words(plain[a:b])) <= src_words:
                line.faults.append(f"\"{plain[a:b]}\" is not in the source")
        if cited:
            said = periods_in(src)
            stated = periods_in(plain)
            held = set().union(*(_cell_period(f, self.facts) for f in self.facts.values())) if self.facts else set()
            if stated and said and not _period_fits(stated, said) and not line.refs:
                line.faults.append(f"said for {self._period_words(stated)}, but the cited sentence is about {self._period_words(said)}")
            elif stated and not said and not _period_fits(stated, held) and not line.refs:
                line.faults.append(f"{self._period_words(stated)} is not in the source")
            if not line.refs:
                up, down = bool(UP.search(plain)), bool(DOWN.search(plain))
                s_up, s_down = bool(UP.search(src)), bool(DOWN.search(src))
                if (up and not down and s_down and not s_up) or (down and not up and s_up and not s_down):
                    line.faults.append("the direction is the opposite of the cited sentence's")
                elif MOVED.search(plain) and not (s_up or s_down):
                    line.faults.append("a direction that is not in the source")

    def _about_glossary(self, plain: str) -> bool:
        """An uncited line with no figure that says what FinLit's Glossary or Learn sentence is about, in other terms (three content words of it)."""
        mine = {w for w in words(plain) if w not in SOFT_STEMS}
        for e in self.evidence.values():
            if e.get("kind") != "finlit":
                continue
            term = re.split(r" (?:is|are|means|measures|refers to)\b", e["text"], maxsplit=1)
            theirs = {w for w in words(e["text"]) if w not in SOFT_STEMS}
            tw = {w for w in words(term[0]) if w not in SOFT_STEMS} if len(term) > 1 else set()
            if tw and tw <= mine and len(mine & theirs) >= 3:
                return True                                 # names the term the sentence defines, and says something of it
            if not tw and len(mine & theirs) >= max(5, len(theirs) // 2):
                return True                                 # a sentence with no "is" or "means": most of it said again
        return False

    def glossary_sentence(self, plain: str) -> Optional[str]:
        """The id of FinLit's own sentence (a Glossary or Learn line) that this uncited line is, but for filler words; None when there is none."""
        mine = [w for w in dict.fromkeys(words(plain)) if w not in SOFT_STEMS]
        for eid, e in self.evidence.items():
            if e.get("kind") != "finlit":
                continue
            theirs = [w for w in dict.fromkeys(words(e["text"])) if w not in SOFT_STEMS]
            if mine and set(mine) <= set(theirs) and len(set(theirs) - set(mine)) <= 1 and \
                    bool(NEGATION.search(plain)) == bool(NEGATION.search(e["text"])):
                return eid
        return None

    def _name_stems(self) -> Set[str]:
        return {w for ns in self.names.values() for n in ns for w in words(n)} | {s.lower()[:7] for s in self.names}

    def _cell_word_stems(self, refs: List[str]) -> Set[str]:
        out: Set[str] = set()
        for r in refs:
            k = measure_of(r, self.facts.get(r) or {}, self.facts)
            for p in MEASURE_WORDS.get(k, ()):
                out.update(words(p))
            out.update(words(re.sub(r"[._]", " ", r)))
        return out

    # ---------------------------------------------------------------- the whole line
    def check(self, text: str) -> Line:
        line = Line(text)
        self.attach(line)
        self.contradictions(line)
        self.worked(line)
        self.claims(line)
        return line


SOFT_STEMS = {stem(w) for w in SOFT}
_HEADING = re.compile(r"^(?:#{1,6} .+|\*\*[^*]{1,80}\*\*:?|[A-Z][^.!?]{0,60}:)$")


def is_heading(text: str, loose: bool = False) -> bool:
    """A heading or a label ("**Sahyadri Bank's quarter**", "## Results", "What changed:"): it names, it claims nothing. `loose`: also a short
    line with no full stop and no verb ("Q2 FY27 at a glance")."""
    t = " ".join(str(text or "").split())
    if bool(_HEADING.match(t)) and len(t.split()) <= 10:
        return True
    return loose and len(t.split()) <= 8 and not re.search(r"[.!?]$", t) and not D.REF.search(t) and not (
        UP.search(t) or DOWN.search(t) or EVENT.search(t) or SAID_BY.search(t) or PLAN.search(t) or done_verb(t) or
        re.search(r"\b(?:is|are|was|were|has|have|had)\b", t, re.I))


def done_verb(text: str) -> bool:
    return bool(re.search(r"\b(?:has|have|had)\s+\w+(?:ed|en)\b|\b(?:started|completed|commissioned|built|set up|launched|opened|refinanced|"
                          r"listed|acquired|raised)\b", text, re.I))


def _near_stem(a: str, b: str) -> bool:
    return len(a) >= 5 and len(b) >= 5 and (a.startswith(b[:5]) or b.startswith(a[:5]))


def _within(got: float, want: float, hedge: str) -> bool:
    if hedge in ("nearly", "almost", "just under", "close to") and hedge != "close to":
        return 0.85 * want <= got <= want * 1.01
    if hedge in ("over", "more than", "above", "just over", "at least"):
        return want * 0.99 <= got <= want * 1.3
    if hedge in ("under", "less than", "below"):
        return want * 0.7 <= got <= want * 1.01
    if hedge:
        return abs(got - want) <= 0.15 * want
    return abs(got - want) <= 0.05 * want


# ------------------------------------------------------------------------------------------------ what reaches the member (term 5)
def member_text(doc: Dict[str, Any], text: str) -> Tuple[str, List[str]]:
    """(the line as the member reads it, its source ids for the badges): each "{id}" becomes its display text and each "[eN]" goes. The ids are
    read before they are replaced. Never shows an id."""
    marks = W.badges(doc, text or "")
    shown = D.said(EREF.sub("", text or ""), doc.get("cells") or {})
    shown = re.sub(r"\s+([.,;:])", r"\1", " ".join(shown.split()))
    return D.REF.sub("", shown), marks


def check_lines(doc: Dict[str, Any], lines: Sequence[str], names: Optional[Dict[str, Sequence[str]]] = None, tool_text: str = "") -> List[Line]:
    """Each line checked alone: a cut line never takes another with it. `tool_text`: what the writer's tool calls returned in this answer."""
    c = Checker(doc, names, tool_text)
    return [c.check(t) for t in lines]


def uncited_share(lines: Sequence[Line]) -> float:
    """Of the lines that carry a figure, the share whose figures were typed and could not be attached (term 6: how often the writer forgets)."""
    with_figures = [ln for ln in lines if ln.refs or ln.attached or any("not named by its id" in f for f in ln.faults)]
    if not with_figures:
        return 0.0
    return sum(1 for ln in with_figures if any("not named by its id" in f for f in ln.faults)) / len(with_figures)
