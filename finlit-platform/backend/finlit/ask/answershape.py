"""The qualitative answer shape (the owner, 24 Dec 2026: FinLit AI answers that explain, not bare values; agreed by B3 and B7, approved by the
coordinator). One shape for the answer cards (ask/cards.py and its card modules) and the written answers (B7's composer):

  1. the lead line: the direct answer, its figure and "[source]", with the date the figure is for;
  2. "What it means": one or two sentences that describe what the figure says, never what to do;
  3. "Context": one to three points from facts FinLit holds (the company's own history, its industry, the day's market), each with its source;
  4. "What to watch": one or two points, each a measure and a dated event FinLit holds (the next results date, a policy meeting), never a price;
  5. two or three follow-up questions FinLit can answer, sent apart from the text (done.followups) and drawn as tappable chips.

Parts 2 to 4 are written into the text as numbered sections ("1. What it means", the house format of components/AnswerText.tsx and
shape.measure), so the panel, the memory and the graders all read them; a part with nothing held behind it is left out, or stands as one reason
line ("No earlier quarter is held to compare."), never padded. `render` writes the text, `parse` reads it back, `problems` says what is off in
words (empty: the answer explains), and `followup_problems` checks the follow-ups. Pure: tested (tests/test_answer_shape.py).

Nothing here is used by an answer yet: the cards, the composer and the graders' deduction move to it together, after the launch freeze.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

HEADS = (("meaning", "What it means"), ("context", "Context"), ("watch", "What to watch"))


def enabled() -> bool:
    """The one switch for the shape on every answer path (B7's composer and the answer cards): the Console's release flag as read for this
    question (ask/explainswitch.py), or ASK_EXPLAIN=on in tests and bank runs. Outside a question (the nightly precompute) it is off unless
    ASK_EXPLAIN=on, so the night never keeps shaped cards while the flag is off. Off, every answer is as today."""
    from .explainswitch import on
    return on()
MOST = {"meaning": 2, "context": 3, "watch": 2}
FOLLOWUPS_MIN, FOLLOWUPS_MAX = 2, 3

# A part left without facts says why in one line that starts this way ("No earlier quarter is held to compare.", "FinLit holds no ...").
REASON = re.compile(r"^(?:no|none|nothing|not held|finlit (?:holds no|does not hold|doesn't hold|has no))\b", re.I)
_HEAD = re.compile(r"^(?:#{1,4}\s*)?\**\s*\d{1,2}[.)]\s+(what it means|context|what to watch)\s*\**\s*:?\s*$", re.I)
_POINT = re.compile(r"^\s*(?:[-•*·▪–])\s+")
# The answer's close or a table's source line ("Sources: ...", "**Source:** ..."): never a point of a part (the coordinator, 24 Dec 2026)
_SOURCES = re.compile(r"^\**\s*sources?\s*:\s*\**\s*(.*)$", re.I)
_SOURCE = re.compile(r"\[[^\]\n]{3,160}\]")
_FIG = re.compile(r"(?:₹\s?[\d,]+(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:%|×|x\b|crore|cr\b|lakh|bps|pts?\b)|\b\d{1,3}(?:,\d{2,3})+\b)", re.I)
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
DATE = re.compile(r"\b\d{1,2}\s+" + _MONTH + r"\.?\s+\d{4}\b|\b" + _MONTH + r"\.?\s+\d{4}\b|\bQ[1-4]\s?FY\s?'?\d{2,4}\b|\bFY\s?'?\d{2,4}\b|"
                  r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", re.I)
# "What it means" describes: no forecast of where a figure or a price goes
_FORECAST = re.compile(r"\b(?:will|is going to|are going to|is set to|are set to|is likely to|are likely to|is expected to|are expected to)\s+"
                       r"(?:rise|fall|climb|drop|go up|go down|grow|shrink|recover|rebound|improve|worsen|outperform|underperform|double|beat|miss)\b", re.I)
# "What to watch" names a measure and a dated event: never a price level, a trade or a call
_WATCH_NOT = re.compile(r"\b(?:entry|entry points?|exit points?|price levels?|key levels?|levels? to watch|support|resistance|breakouts?|break-?downs?|breaks? (?:above|below|out|through)|"
                        r"stop[- ]?loss|targets?|buy\w*|sell\w*|accumulat\w*|book(?:ing)? profits?|upside|downside|triggers?|tips?|"
                        r"multi-?baggers?|rall(?:y|ies)|crash\w*)\b", re.I)

# A follow-up asks what FinLit can show, never for a verdict (the owner's PDF: "Is the Nifty 50 expensive?" became "How is the Nifty 50 valued
# against its history?")
_JUDGE = re.compile(r"\b(?:expensive|cheap|costly|over-?valued|under-?valued|over-?priced|under-?priced|(?:good|bad) (?:company|stock|share|buy|investment|time|fund|bet|pick|idea)|worth(?: it| buying| holding)?|"
                    r"should|safe|risky|best|worst|attractive|right time)\b", re.I)


@dataclass
class Parts:
    lead: str
    # a list answer (holders, IPOs open, a category's funds): the lead is its header line ("Who owns RELIANCE, from its filing for Jun 2026:") and
    # these are its points, drawn as "- " lines straight under it, before "1. What it means" (B7, 24 Dec 2026)
    lead_points: List[str] = field(default_factory=list)
    # a small table under the lead (a side-by-side of two Glossary entries; B3, 24 Dec 2026): its "| … |" lines, drawn as the house table
    table: List[str] = field(default_factory=list)
    meaning: List[str] = field(default_factory=list)
    context: List[str] = field(default_factory=list)
    watch: List[str] = field(default_factory=list)
    followups: List[str] = field(default_factory=list)
    missing: Dict[str, str] = field(default_factory=dict)      # part -> the reason line written in its place

    def as_dict(self) -> Dict[str, object]:
        """done.parts: the parts as the panel and the graders read them (the follow-ups go apart, as done.followups)."""
        out: Dict[str, object] = {k: list(getattr(self, k)) for k, _ in HEADS}
        if self.missing:
            out["missing"] = dict(self.missing)
        return out


def render(p: Parts) -> str:
    """The answer's text: the lead line, then each part that has points (or a reason line) as a numbered section. Raises ValueError on a part
    over its size, a reason line that does not read as one, or a part given both points and a reason (a writer's slip, caught in its tests)."""
    lead = (p.lead or "").strip()
    if not lead or "\n" in lead:
        raise ValueError("the lead is one line")
    lines, n = [lead] + [f"- {x.strip()}" for x in p.lead_points if x and x.strip()], 0
    if p.table:
        lines += [x.strip() for x in p.table if x and x.strip()]
    for key, head in HEADS:
        items = [x.strip() for x in getattr(p, key) if x and x.strip()]
        reason = (p.missing.get(key) or "").strip()
        if len(items) > MOST[key]:
            raise ValueError(f"{head}: at most {MOST[key]} points")
        if items and reason:
            raise ValueError(f"{head}: points or a reason, not both")
        if reason and not REASON.match(reason):
            raise ValueError(f"{head}: a reason line starts 'No', 'None' or 'FinLit holds no'")
        if not items and not reason:
            continue
        n += 1
        lines += ["", f"{n}. {head}"] + [f"- {x}" for x in (items or [reason])]
    return "\n".join(lines)


def parse(text: str, followups: Optional[Sequence[str]] = None) -> Parts:
    """The parts of an answer's text (the inverse of render, and tolerant of the house heading forms "**1. Context**" and "## 2. Context").
    A part whose one point is a reason line is read as missing, with that reason. A "Source(s):" line (the answer's close, or a table's source) is
    never a point of a part, and a bare "Sources:" heading takes its list of points with it (the coordinator, 24 Dec 2026)."""
    lead, cur = "", None
    lead_points: List[str] = []
    table: List[str] = []
    got: Dict[str, List[str]] = {k: [] for k, _ in HEADS}
    in_sources = False      # under a bare "Sources:" heading: its list of points is the close, never a part's
    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        s = _SOURCES.match(line)
        if s and lead:      # a source line (the close, or under a table) is never filed as a point; the lead itself is never one
            in_sources = not s.group(1).strip()
            continue
        if in_sources and _POINT.match(line):
            continue
        in_sources = False
        h = _HEAD.match(line)
        if h:
            cur = {"what it means": "meaning", "context": "context", "what to watch": "watch"}[h.group(1).lower()]
            continue
        if cur is None:
            if not lead:
                lead = line
            elif _POINT.match(line):
                lead_points.append(_POINT.sub("", line, count=1).strip())
            elif line.startswith("|") and line.endswith("|"):
                table.append(line)
            continue
        if re.match(r"^(?:#{1,4}\s*)?\**\s*\d{1,2}[.)]\s+\S", line) and not _POINT.match(line):
            cur = None                                      # another numbered section: the parts end here
            continue
        got[cur].append(_POINT.sub("", line, count=1).strip())
    p = Parts(lead=lead, lead_points=lead_points, table=table, followups=[str(q).strip() for q in (followups or []) if str(q).strip()])
    for key, _ in HEADS:
        items = got[key]
        if len(items) == 1 and REASON.match(items[0]):
            p.missing[key] = items[0]
        else:
            setattr(p, key, items)
    return p


def _advice(text: str, glossary_term: Optional[str] = None) -> bool:
    from .service import reads_like_advice
    return reads_like_advice(text, glossary_term) if glossary_term else reads_like_advice(text)


def watch_problem(line: str) -> Optional[str]:
    """What is wrong with one "What to watch" point, in words (None: it names a measure and a dated event, and nothing else)."""
    from .service import _PRICE_FIGURE
    if _advice(line):
        return "reads like advice"
    m = _WATCH_NOT.search(line)
    if m:
        return f"trading words ({m.group(0)})"
    if _PRICE_FIGURE.search(line) or re.search(r"₹|\bRs\.?\b", line):
        return "a price figure"
    if not DATE.search(line):
        return "no dated event"
    return None


def followup_problems(question: str, followups: Sequence[str]) -> List[str]:
    """What is off in an answer's follow-up questions (empty: two or three distinct questions, each asked plainly and none asking for advice)."""
    from .advice import advice_intent
    qs = [str(q).strip() for q in (followups or []) if str(q).strip()]
    out: List[str] = []
    if not FOLLOWUPS_MIN <= len(qs) <= FOLLOWUPS_MAX:
        out.append(f"{len(qs)} follow-up questions (2 to 3)")
    key = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()      # noqa: E731
    seen = {key(question or "")}
    for q in qs:
        if not q.endswith("?") or not 8 <= len(q) <= 120:
            out.append(f"not a plain question: {q[:60]}")
        if key(q) in seen:
            out.append(f"repeats a question: {q[:60]}")
        seen.add(key(q))
        if advice_intent(q) or _advice(q):
            out.append(f"asks for advice: {q[:60]}")
        elif _JUDGE.search(q):
            out.append(f"invites a judgement: {q[:60]}")
    return out


# ------------------------------------------------------------------------------------------------ an answer document, read as parts
# An answer may come as a document (ANSWER-FORMAT's typed blocks, docs/finlit-ai/ANSWER-PRESENTATION.md; ask/answerdoc.py), drawn as blocks on
# the page with no headings in its words. The graders read it as the same Parts the text gives, so a document and a text are graded on the same
# points (the coordinator, 27 Dec 2026): a source counts when the block carries one (its badge), wherever it stands; "What it means" and
# "Context" count by what the blocks hold, never by a heading; the follow-ups are the document's own list. What a document really lacks (no
# follow-ups, nothing that says what the figures mean for a reader) still costs the same marks as in a text.
_REF = re.compile(r"\{([a-z][a-z0-9_.]*)\}")
_FAQ_MARK = " › Questions people ask › "                     # a Learn FAQ's source name: "FinLit Learn: <page> › Questions people ask › <question>"
CLOSEST = "The closest question FinLit answers is:"             # the same opener leadcheck reads


def _faq_asked(ids: Sequence[object], listed: Dict[str, Dict[str, object]]) -> str:
    """The question of the Learn FAQ a block's first source is, or "" when it is not one."""
    first = next((listed[str(i)] for i in ids or () if str(i) in listed), None)
    return str(first.get("name") or "").partition(_FAQ_MARK)[2].strip() if first else ""
_MEANING_BLOCKS = ("howtoread", "definition")             # blocks whose words say what a figure or a term means
_CONTEXT_BLOCKS = ("table", "chart", "bridge", "timeline", "quote", "twosides", "points")     # sourced facts beyond the lead


def doc_of(done: Optional[Dict[str, object]]) -> Optional[Dict[str, object]]:
    """The answer document an answer carries (done.doc, or the check's copy of it), or None for a text answer."""
    got = _done(done).get("doc")
    return got if isinstance(got, dict) and isinstance(got.get("blocks"), list) else None


def _filled(text: object, cells: Dict[str, object]) -> str:
    """A document's words with each "{cell id}" written as that cell's display text."""
    def one(m: "re.Match[str]") -> str:
        c = cells.get(m.group(1))
        return str(c.get("display") or "") if isinstance(c, dict) else m.group(0)
    return _REF.sub(one, str(text or "")).strip()


def _badge(ids: Sequence[object], listed: Dict[str, Dict[str, object]], cells: Dict[str, object], text: object = "") -> str:
    """The source badge of a block (or an item) as the text's "[source]" would say it: the first listed source's name and date, then the
    periods of the cells the words name. Empty when the block carries no source the document lists."""
    names = [listed[str(i)] for i in ids or () if str(i) in listed]
    if not names:
        return ""
    first = dict(names[0])
    page, _, asked = str(first.get("name") or "").partition(_FAQ_MARK)
    if asked:
        first["name"] = page[:80] + _FAQ_MARK.rstrip(" ›")
    periods = []
    for cid in _REF.findall(str(text or "")):
        c = cells.get(cid)
        if isinstance(c, dict) and c.get("period") and str(c["period"]) not in periods:
            periods.append(str(c["period"]))
    bits = [str(first.get("name") or "a source")[:105 if asked else 100], str(first.get("date") or ""), *periods[:2]]   # an FAQ's page, kept whole
    return "[" + ", ".join(b for b in bits if b)[:155] + "]"


def parts_of_doc(doc: Dict[str, object], followups: Optional[Sequence[str]] = None) -> "Parts":
    """An answer document as the Parts its text would give: the verdict is the lead (with its badge), the key figures its points, "What it
    means" every meaning a block holds (a point's meaning, a key figure's "says", how to read, a definition), "Context" every sourced fact
    block (table, chart, bridge, timeline, quote, two sides, points), "What to watch" the watch items, and the follow-ups the document's own
    list (done.followups only when the document has none). A "nothold" block that reads as a reason line stands for a missing Context."""
    cells = doc.get("cells") if isinstance(doc.get("cells"), dict) else {}
    blocks = [b for b in doc.get("blocks") or [] if isinstance(b, dict)]
    listed = {str(x.get("id")): x for b in blocks if b.get("kind") == "sources" for x in b.get("items") or [] if isinstance(x, dict)}

    def said(t: object, ids: Sequence[object] = ()) -> str:
        words = _filled(t, cells)
        tag = _badge(ids, listed, cells, t)
        return f"{words} {tag}".strip() if words else ""

    lead, lead_points, meaning, context, watch = "", [], [], [], []
    own_followups: Optional[List[str]] = None
    reason = ""
    for b in blocks:
        k, src = b.get("kind"), list(b.get("sources") or [])
        if k == "verdict" and not lead:
            q = b.get("quoted") if isinstance(b.get("quoted"), dict) else {}
            lead = " ".join(said(b.get("text"), src + ([q["source"]] if q.get("source") else [])).split())
            faq = _faq_asked(src, listed)
            text = _filled(b.get("text"), cells)
            if lead and faq and not text.startswith(CLOSEST) and faq.lower() not in text.lower():
                lead = f"**{faq}** {lead}"      # a Learn FAQ's answer leads as it does in a text answer: its own question in bold, then the answer
        elif k == "keyfigures":
            for x in b.get("items") or []:
                ref = "{" + str(x.get("cell") or "") + "}"
                lead_points.append(said(f"{x.get('name')}: {ref}", src))
                if x.get("says"):
                    meaning.append(_filled(x["says"], cells))
        elif k == "points":
            for x in b.get("items") or []:
                context.append(said(x.get("claim"), [x["source"]] if x.get("source") else src))
                if x.get("meaning"):
                    meaning.append(_filled(x["meaning"], cells))
        elif k in _MEANING_BLOCKS:
            meaning.append(_filled(b.get("text"), cells))
        elif k in ("timeline", "quote"):
            for x in b.get("items") or []:
                words = f"{x.get('date')}: {x.get('what')}" if k == "timeline" else x.get("text")
                context.append(said(words, [x["source"]] if x.get("source") else src))
        elif k == "twosides":
            for side in (b.get("left"), b.get("right")):
                for x in (side or {}).get("points") or []:
                    context.append(said(x, src))
        elif k == "table":      # its title, its columns and its first row, so what it holds is read (the asked measure, its figures)
            cols = [c for c in b.get("columns") or [] if isinstance(c, dict)]
            rows = [r for r in b.get("rows") or [] if isinstance(r, dict)]
            head = str(b.get("title") or b.get("note") or "table")
            if cols:
                head += " (" + ", ".join(str(c.get("label") or "") for c in cols) + ")"
            if cols and rows:
                cells_of = rows[0].get("cells") if isinstance(rows[0].get("cells"), dict) else {}
                vals = [cells_of.get(str(c.get("key"))) or {} for c in cols]
                head += ": " + ", ".join(t for t in (_filled("{" + v["cell"] + "}" if v.get("cell") else v.get("text") or v.get("blank"), cells)
                                                     for v in vals if isinstance(v, dict)) if t)
            context.append(said(head, src))
        elif k in ("chart", "bridge"):
            context.append(said(b.get("title") or b.get("note") or k, src + ([b["source"]] if b.get("source") else [])))
        elif k == "watch":
            for x in b.get("items") or []:
                watch.append(" ".join(t for t in (_filled(x.get("measure"), cells), _filled(x.get("why"), cells),
                                                  f"Next: {x['date']}." if x.get("date") else "") if t))
        elif k == "nothold" and REASON.match(_filled(b.get("text"), cells)):
            reason = reason or _filled(b.get("text"), cells)
        elif k == "followups":
            own_followups = [_filled(x.get("text"), cells) for x in b.get("items") or [] if isinstance(x, dict)]
    fu = own_followups if own_followups is not None else [str(q).strip() for q in (followups or [])]
    p = Parts(lead=lead, lead_points=[x for x in lead_points if x], meaning=[x for x in meaning if x], context=[x for x in context if x],
              watch=[x for x in watch if x], followups=[q for q in fu if q.strip()])
    if not p.context and reason:
        p.missing["context"] = reason
    return p


def doc_text(doc: Dict[str, object], followups: Optional[Sequence[str]] = None) -> str:
    """The document as the graders' text, in the house shape: the lead with its badge, the key figures under it, then "What it means",
    "Context" and "What to watch" as numbered sections (every point the document holds, none capped), and a "Sources:" close naming the
    document's sources. Every text check (the bank's code checks, the code grader, the "explains" check) reads the same points from it as from a
    text answer; the member still sees the document as drawn."""
    p = parts_of_doc(doc, followups)
    lines = [p.lead]
    scope = next((str(b.get("text") or "") for b in doc.get("blocks") or [] if isinstance(b, dict) and b.get("kind") == "scope"), "")
    if "FinLit answers this as:" in scope:      # the question FinLit answers in place of the one asked: the graders read it (leadcheck)
        lines.append(" ".join(scope.split()))
    lines += [f"- {x}" for x in p.lead_points]
    n = 0
    for key, head in HEADS:
        items = getattr(p, key) or ([p.missing[key]] if p.missing.get(key) else [])
        if items:
            n += 1
            lines += ["", f"{n}. {head}"] + [f"- {x}" for x in items]
    names = [str(x.get("name")) for b in doc.get("blocks") or [] if isinstance(b, dict) and b.get("kind") == "sources"
             for x in b.get("items") or [] if isinstance(x, dict) and x.get("name")]
    if names:
        lines += ["", "Sources: " + "; ".join(names)]
    return "\n".join(x for x in lines if x is not None).strip()


def _typed_undated(doc: Dict[str, object]) -> bool:
    """Whether the verdict types a figure (not from a cell) with no date beside it: a document's cells always carry their period."""
    v = next((b for b in doc.get("blocks") or [] if isinstance(b, dict) and b.get("kind") == "verdict"), {})
    raw = _REF.sub(" ", str(v.get("text") or ""))
    return bool(_FIG.search(raw)) and not DATE.search(raw)


def problems(text: str, followups: Optional[Sequence[str]] = None, question: str = "", glossary_term: Optional[str] = None,
             undated: bool = False, doc: Optional[Dict[str, object]] = None) -> List[str]:
    """What keeps an answer from explaining, in words (empty: it explains). The grader's "explains" check (P2) adds these to its notes; it never
    replaces a check that exists. Callers leave out the fixed advice reply, a clarify, a greeting, an error and a "not held" note. An answer
    that carries a document is read from the document (parts_of_doc), on the same points."""
    typed_undated = False
    if doc is not None:     # a cell's figure is dated by its cell; only a figure typed into the verdict is checked for a date beside it
        p, undated, typed_undated = parts_of_doc(doc, followups), True, _typed_undated(doc)
    else:
        p = parse(text, followups)
    out: List[str] = []
    if not p.lead:
        return ["no lead line"]
    if not _SOURCE.search(p.lead):
        out.append("the lead line names no source")
    if typed_undated or (_FIG.search(p.lead) and not DATE.search(p.lead) and not undated):  # undated: a calculation on the member's own figures
        out.append("the lead line's figure has no date")
    for x in p.lead_points:
        if _advice(x, glossary_term):
            out.append(f"a point under the lead reads like advice: {x[:60]}")
    if not p.meaning and "meaning" not in p.missing:
        out.append("no 'What it means'")
    for s in p.meaning:
        if _advice(s, glossary_term):
            out.append("'What it means' reads like advice")
        elif _FORECAST.search(s):
            out.append("'What it means' forecasts")
    if not p.context and "context" not in p.missing:
        out.append("no 'Context' (or its reason line)")
    for c in p.context:
        if not _SOURCE.search(c):
            out.append(f"a context point names no source: {c[:60]}")
        if _advice(c, glossary_term):
            out.append("a context point reads like advice")
    for w in p.watch:
        why = watch_problem(w)
        if why:
            out.append(f"'What to watch' {why}: {w[:60]}")
    out += followup_problems(question, p.followups)
    return out


# ------------------------------------------------------------------------------------------------ P2: the grader's "explains" check
# Report-only until the post-launch train (the coordinator, 24 Dec 2026: no behaviour change after the 12:30Z freeze; the cards, the panel, the
# composer and this deduction move together, so no run is graded on a half-built shape). With DEDUCT on, an answer that does not explain loses
# EXPLAINS_POINTS on the fixed checks; every existing check stands as it is either way (this only adds).
DEDUCT = False
EXPLAINS_POINTS = 20.0
EXEMPT_ENGINES = ("guard", "refusal", "fixed", "clarify", "facts")    # the fixed replies, asking back, the member's own facts
_UNHELD = re.compile(r"^FinLit's data read for this holds nothing on\b")


def _done(done: Optional[Dict[str, object]]) -> Dict[str, object]:
    d = dict(done) if isinstance(done, dict) else {}
    chk = d.get("check")
    if isinstance(chk, dict):
        for k, v in chk.items():
            d.setdefault(k, v)
    return d


def followups_of(done: Optional[Dict[str, object]]) -> List[str]:
    """done.followups (or the check's copy of them), as a list of strings."""
    got = _done(done).get("followups")
    return [str(q) for q in got] if isinstance(got, (list, tuple)) else []


def exempt(text: str, done: Optional[Dict[str, object]] = None) -> Optional[str]:
    """Why an answer is not asked to explain (None: it is): no answer, a fixed reply, a clarify, the member's own facts, a greeting, or a
    "holds nothing on" data reply (its lead is the not-held line, so it names no source)."""
    d = _done(done)
    t = (text or "").strip()
    if not t:
        return "no answer"
    if str(d.get("engine") or "") in EXEMPT_ENGINES or d.get("refusal"):
        return f"a {d.get('engine') or 'fixed'} reply"
    if str(d.get("kind") or "") == "greeting":
        return "a greeting"
    if d.get("fallback") == "have" or _UNHELD.match(t):
        return "a not-held reply"
    return None


def report(text: str, done: Optional[Dict[str, object]] = None, question: str = "") -> Optional[Dict[str, object]]:
    """The "explains" check of one answer: {"ok": bool, "missing": [...]} (what keeps it from explaining), or None when it is exempt."""
    if exempt(text, done):
        return None
    missing = problems(text, followups_of(done), question, doc=doc_of(done))
    return {"ok": not missing, "missing": missing}


def apply(fixed: Dict[str, object], text: str, done: Optional[Dict[str, object]] = None, question: str = "") -> Dict[str, object]:
    """The fixed checks' result with the "explains" check added: always as fixed["explains"]; with DEDUCT on, an answer that does not explain
    also loses EXPLAINS_POINTS and says why in the notes. Never raises a score and never removes a note."""
    rep = report(text, done, question)
    out = dict(fixed)
    out["explains"] = rep
    if DEDUCT and rep is not None and not rep["ok"] and isinstance(out.get("score"), (int, float)):
        out["score"] = max(0.0, float(out["score"]) - EXPLAINS_POINTS)
        out["notes"] = list(out.get("notes") or []) + ["does not explain: " + "; ".join(str(x) for x in rep["missing"][:3])]
    return out


# ------------------------------------------------------------------ the shared figure check (B7, 24 Dec 2026; OWN-AI's rules)
# One function for the composer (any miss: today's lines are kept) and the graders' "explains" check (a miss fails it). A sentence the
# composer or a card writes may carry only figures a held fact carries, with the same sign, only dates a held fact gives, and no cause unless
# a held fact gives one. A comparison worked from two held figures comes from derived(), and figures_held accepts it only when named.
CAUSE = re.compile(r"\b(?:because|due to|driven by|owing to|thanks to|as a result|on the back of|led by)\b", re.I)


def _fall_before(text: str, fig: str) -> bool:
    """A fall word just before the figure ("fell 0.4%") or just after it ("0.4% lower", "4.2% down on a year earlier"): it reads as negative."""
    i = (text or "").find(fig)
    if i < 0:
        return False
    before = i > 0 and bool(re.search(r"\b(?:fell|down|lost|lower|declined|dropped|shrank|minus)\s*(?:by\s*)?$", text[max(0, i - 14):i], re.I))
    j = i + len(fig)
    return before or bool(re.match(r"\s*(?:lower|down|less|smaller|below)\b", text[j:j + 14], re.I))


_BRACKET = re.compile(r"\[[^\]]*\]")         # a source bracket ("[results filing, 16 Oct 2026, p.3]"): its page and date are not claims


def _figs(text: str) -> List[tuple]:
    """Each figure as ((value, unit), negative, as written), read by the figure check every answer already has (ask/figcheck.figures_in)."""
    from .figcheck import figures_in
    out = []
    for f in figures_in(text or ""):
        shown = str(f.get("text") or "").strip()
        out.append(((round(float(f.get("value") or 0.0), 6), str(f.get("unit") or "")), bool(f.get("negative")) or _fall_before(text, shown), shown))
    return out


def figures_held(text: str, facts: Sequence[str], derived: Sequence[str] = ()) -> List[str]:
    """The figures and dates in `text` that no held fact carries (a figure with the other sign counts as not held), as written; empty: every
    one is held. A source bracket [ … ] is read in neither the text nor the facts. `derived`: phrases derived() wrote from held figures ("about 20 times"), whose figures are not looked up. Pure: tested."""
    body = _BRACKET.sub(" ", text or "")
    facts = [_BRACKET.sub(" ", str(x)) for x in facts]
    for phrase in derived:
        body = body.replace(phrase, " ")
    pool = {(k, neg) for line in facts for k, neg, _ in _figs(line)}
    bad = [shown for k, neg, shown in _figs(body) if (k, neg) not in pool]
    held = " ".join(facts).lower()
    bad += [m.group(0) for m in DATE.finditer(body) if m.group(0).lower() not in held]
    return bad


def derived(a: float, b: float, kind: str = "ratio") -> Optional[str]:
    """A comparison of two held figures in plain words, checked here: "about twice", "about half", "about N times" (3 or more; to the
    nearest whole number under 10, to the nearest 5 from 10, a half rounding up);
    None when there is nothing worth saying (b zero, or the two within a third of each other). Pure: tested."""
    if kind != "ratio" or not b or a <= 0 or b <= 0:
        return None
    r = float(a) / float(b)
    if 0.4 <= r <= 0.6:
        return "about half"
    if 1.75 <= r < 2.5:
        return "about twice"
    if r >= 2.5:
        n = int(r + 0.5) if r < 10 else int(r / 5.0 + 0.5) * 5         # half rounds up (2.5 -> 3, 12.5 -> 15); "about 20 times", never "about 21"
        return f"about {n} times"
    return None


def causes_not_held(text: str, facts: Sequence[str]) -> List[str]:
    """The cause words in `text` that no held fact uses (OWN-AI: "yields rose as ..." invents a reason unless a held line gives it). The word, not the claim, is checked: a cause word is accepted if any held line uses it anywhere. Pure."""
    held = " ".join(facts)
    return [m.group(0).lower() for m in CAUSE.finditer(text or "") if not re.search(r"\b" + re.escape(m.group(0)) + r"\b", held, re.I)]
