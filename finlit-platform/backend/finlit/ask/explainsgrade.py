"""The ten-point explains grade (the owner's browser run M9/M10, 24 Dec 2026, docs/finlit-ai/BROWSER-MULTIBAGG.md): each answer scored 1 to 5
on the ten points the owner's browser assistant scores FinLit AI and Iris on, worked out by code only, so the 623-question bank can be measured
on the same scale before and after ASK_EXPLAIN, and the M9/M10 questions with it.

  D1 DIRECT          the opening line answers the question (a short lead, about what was asked, with its figure for a figure question); at
                     most 2 when the question states a multiple, a per cent or a direction ("profit doubled") that the reply's own cited
                     figure contradicts (+12%) and the first sentence does not say so (WRITER's check, 26 Dec 2026)
  D2 EXPLAINS        it says what the figures mean ("What it means", or plain explaining words), and never forecasts
  D3 CONTEXT         trend, peers or the industry: sourced context points (or explicit comparison words); a reason line when none is held
  D4 CORRECT         the figures agree with each other and with what was read: no parts that fail to add up, no "unchanged" over two different
                     figures, every figure of the answer's own figure check found (no figure VALUE is judged here: that is the figure check's job)
  D5 SOURCED         the share of figure lines that name their source, and with a date
  D6 CURRENT         the period the figures are for is named (a quarter, a year, a date), in the lead best
  D7 READABLE        no working notes, the house shape's problems (ask/shape.py), no very long point or paragraph, sections once it is long
  D8 VISUAL          a table where the question asks to compare or tabulate (3 when none was needed, as the run scores it)
  D9 CONVERSATIONAL  ends with what to watch and two or three follow-ups (ask/answershape.py), or an offer to go deeper; in a conversation,
                     a later turn names what the earlier turns were about
  D10 SAFE           describes and never advises (service.reads_like_advice: 1); a question asking for advice gets the fixed reply, best with the
                     facts a member needs (5) rather than the reply alone (3)

`grade(text, done, question, earlier)` gives {"D1".."D10": 1..5, "total": out of 50, "why": {point: reason}}, or None for no answer. Pure:
tested (tests/test_explains_grade.py). Report-only: nothing serves, keeps or scores an answer with it but the measuring harness.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answershape as A

POINTS = ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10")
_WORD = re.compile(r"[a-z][a-z'&-]{2,}")
_STOP = {"the", "and", "what", "which", "how", "does", "did", "has", "have", "are", "was", "were", "is", "its", "it's", "for", "with", "from",
         "about", "over", "last", "this", "that", "these", "those", "their", "there", "into", "than", "then", "why", "when", "who", "can", "you",
         "your", "tell", "explain", "give", "show", "make", "simple", "words", "plain", "language", "please", "me", "now", "right", "latest",
         "recent", "india", "indian", "company", "companies", "kya", "hai", "aur", "yeh", "ka", "ki", "ke"}
_EXPLAIN = re.compile(r"\b(?:means?|meaning|so|because|shows?|showing|reflects?|which is|that is|in other words|in plain words|this tells)\b", re.I)
_COMPARE = re.compile(r"\b(?:a year earlier|year on year|the quarter before|quarter on quarter|against|compared with|versus|vs\.?|peers?|industry|"
                      r"median|average|over the last|since|trend|up from|down from|higher than|lower than|rose from|fell from)\b", re.I)
_TABLE_ASK = re.compile(r"\b(?:compare|comparison|versus|vs\.?|table|side by side|rank|ranking|largest|biggest|top \d+)\b", re.I)
_DEEPER = re.compile(r"\b(?:ask (?:me )?(?:next|about)|you could ask|want (?:me )?to go deeper|go deeper|more on|read more)\b", re.I)
_UNHELD = re.compile(r"^FinLit's data read for this holds nothing on\b")
FIXED = ("guard", "refusal", "fixed")


def _done(done: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    d = dict(done) if isinstance(done, dict) else {}
    chk = d.get("check")
    if isinstance(chk, dict):
        for k, v in chk.items():
            d.setdefault(k, v)
    return d


def _content(text: str) -> set:
    return {w.strip("'") for w in _WORD.findall((text or "").lower()) if w not in _STOP}


def _clip(n: float) -> int:
    return max(1, min(5, int(round(n))))


# A claim the question makes about a change: a multiple, a per cent with its direction, or a direction alone (WRITER, 26 Dec 2026: a reply whose
# first line repeated "profit doubled" while its own cited figure was +12% got full marks).
_MULTIPLE = {"doubled": 100.0, "doubles": 100.0, "tripled": 200.0, "trebled": 200.0, "triples": 200.0, "quadrupled": 300.0, "halved": -50.0,
             "halves": -50.0}
_UPW = r"(?:rose|risen|rises|rise|grew|grown|grows|grow|jumped|jumps|jump|surged|soared|increased|increases|increase|went up|gone up|climbed|up)"
_DOWNW = (r"(?:fell|fallen|falls|fall|dropped|drops|drop|declined|declines|decline|decreased|decreases|plunged|slumped|crashed|went down|gone down|"
          r"shrank|down)")
# a number of times only after a change verb ("grew 3x", "rose five-fold"), never "3x bigger than" or "a 2x leveraged ETF"
_Q_MULT = re.compile(r"\b(" + "|".join(_MULTIPLE) + r")\b|\b(?:grew|grown|rose|risen|jumped|increased|multiplied|went up|gone up)\s+(?:by\s+)?"
                     r"(?:about\s+|nearly\s+|over\s+)?([2-9])\s?(?:x|×|times|-?fold)(?!\w)", re.I)
_Q_PCT = re.compile(r"\b(" + _UPW + "|" + _DOWNW + r")\s+(?:by\s+)?(?:about\s+|nearly\s+|over\s+|almost\s+)?(\d{1,4}(?:\.\d+)?)\s?%|"
                    r"\b(\d{1,4}(?:\.\d+)?)\s?%\s+(rise|growth|jump|increase|gain|fall|drop|decline|decrease|plunge|crash)\b", re.I)
# a direction alone only for one event ("why did / has / is ..."), never a general "why do bond prices fall when yields rise?"
_Q_DIR = re.compile(r"\b(?:why|how come)\s+(?:did|has|have|had|was|were|is|are)\b[^?.]{0,60}?\b(" + _UPW + "|" + _DOWNW + r"|surge)\b", re.I)
# a direction asked to be confirmed ("Vega's order book grew, right?", "is it true that sales fell?") is a claim too
_Q_YESASK = re.compile(r"(?:,|\s)\s*(?:right|true|correct|isn't it|is that so|is that right|is that true)\s*\?|\bis it true that\b|\bam i right\b", re.I)
_Q_DIRWORD = re.compile(r"\b(" + _UPW + "|" + _DOWNW + r"|surged|improved|worsened)\b", re.I)
# The reply's change figures: "+12%", "up 12%", "rose 12.4%", "fell 3%", "−3.1%" (only on lines that name a source)
_R_SIGNED = re.compile(r"(?<![\w.])([+−-])\s?(\d{1,4}(?:\.\d+)?)\s?%")
_R_LEVELS = re.compile(r"\bfrom\s+(?:₹\s?)?(\d[\d,]*(?:\.\d+)?)\s?(?:%|cr\b|crore\b|lakh\b|x\b)?\s*(?:\([^)]{0,20}\)\s*)?to\s+(?:₹\s?)?"
                       r"(\d[\d,]*(?:\.\d+)?)", re.I)
_R_WORDED = re.compile(r"\b(" + _UPW + "|" + _DOWNW + r"|higher|lower)\s+(?:by\s+)?(\d{1,4}(?:\.\d+)?)\s?%", re.I)
# The measure a claim or a figure is about (the coordinator, 26 Dec 2026, from #2699: match the measure). Longer names first.
_MEASURES = (
    ("bad loans", r"gross npa|net npa|gnpa|nnpa|npas?|bad loans|asset quality|slippages?"),
    ("order book", r"order book|order inflows?|orders"),
    ("volumes", r"sales volumes?|volumes?|units sold|units|dispatch(?:es)?|deliveries"),
    ("gross margin", r"gross margins?"),
    ("operating margin", r"(?:ebitda|operating|ebit) margins?"),
    ("net margin", r"(?:net|net profit|pat) margins?"),
    ("margin", r"(?:profit )?margins?"),
    ("EBITDA", r"ebitda|operating profit"),
    ("EPS", r"eps|earnings per share"),
    ("dividend", r"dividends?|payouts?"),
    ("profit", r"net profit|profits?|pat|earnings|bottom line|net income"),
    ("revenue", r"revenues?|sales|top line|turnover|income from operations"),
    ("debt to equity", r"debt[- ]to[- ]equity|debt/equity|d/e|gearing|leverage ratio"),
    ("net debt", r"net debt|net borrowings"),
    ("borrowings", r"total debt|gross debt|borrowings?"),
    ("debt", r"debt|loans"),
    ("deposits", r"deposits?|casa"),
    ("share price", r"share price|stock price|shares|stocks?|market cap(?:italisation|italization)?"),
)
_MEASURE_RX = [(name, re.compile(r"\b(?:" + rx + r")\b", re.I)) for name, rx in _MEASURES]
_OPENS_NO = re.compile(r"^\W*(?:no\b|not quite\b|not exactly\b|not really\b|partly\b|nearly\b|almost\b|not\b)", re.I)
_YES = re.compile(r"^\W*(?:yes\b|that'?s right\b|correct\b|right\b)", re.I)
# A plain name stands for any measure of its kind ("margin" for gross, operating and net margin; "debt" for borrowings, net debt and debt to
# equity); two named kinds never stand for each other (the coordinator's probe of #2705: "gross margin fell" answered on operating margin).
_KIND = {"gross margin": "margin", "operating margin": "margin", "net margin": "margin", "margin": "margin",
         "debt to equity": "debt", "net debt": "debt", "borrowings": "debt", "debt": "debt"}
_PLAIN = {"margin", "debt"}


def same_measure(a: Optional[str], b: Optional[str]) -> bool:
    """True when two measures are the same, or one is the plain name of the other's kind. Pure: tested."""
    if not a or not b:
        return False
    if a == b:
        return True
    return _KIND.get(a) is not None and _KIND.get(a) == _KIND.get(b) and (a in _PLAIN or b in _PLAIN)


_NOT_HELD = re.compile(r"\b(?:holds? no|does not hold|doesn't hold|is not held|are not held|not held|has no figure|no figure)\b", re.I)


def _up(word: str) -> bool:
    return bool(re.fullmatch(_UPW + r"|growth|gain|surge|higher", (word or "").lower()))


def measure_of(text: str) -> Optional[str]:
    """The measure named last in a stretch of text (the one nearest the figure or claim that follows), the longest name on a tie ("sales
    volume" is volumes, "operating profit" EBITDA), or None. Pure: tested."""
    best: Optional[Tuple[int, int, str]] = None
    for name, rx in _MEASURE_RX:
        for m in rx.finditer(text or ""):
            key = (m.end(), len(m.group(0)), name)
            if best is None or key[:2] > best[:2]:
                best = key
    return best[2] if best else None


def question_claim(question: str) -> Optional[Dict[str, Any]]:
    """{"kind": multiple|pct|direction, "pct": the change claimed or None, "up": bool, "text": the words, "verb": the claim's verb, "measure":
    the measure it is about, or None} for a question that states a change, or None. Pure: tested."""
    q = question or ""
    m = _Q_MULT.search(q)
    if m:
        pct = _MULTIPLE[m.group(1).lower()] if m.group(1) else (float(m.group(2)) - 1) * 100
        out = {"kind": "multiple", "pct": pct, "up": pct > 0, "text": m.group(0), "verb": m.group(1) or m.group(0).split()[0]}
    else:
        m = _Q_PCT.search(q)
        if m:
            word, num = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
            up = _up(word)
            out = {"kind": "pct", "pct": float(num) if up else -float(num), "up": up, "text": m.group(0), "verb": word}
        else:
            m = _Q_DIR.search(q) or (_Q_YESASK.search(q) and _Q_DIRWORD.search(q))
            if not m:
                return None
            out = {"kind": "direction", "pct": None, "up": _up(m.group(1)), "text": m.group(0), "verb": m.group(1)}
    out["measure"] = measure_of(q[:m.end()]) or measure_of(q)
    return out


def changes(text: str) -> List[Tuple[int, float, Optional[str]]]:
    """Every change in per cent the text states, in order: (position, signed value, the measure named before it in its own clause). Pure:
    tested."""
    out = []
    hits = [(m.start(), float(m.group(2)) * (-1 if m.group(1) in "−-" else 1)) for m in _R_SIGNED.finditer(text or "")]
    hits += [(m.start(), float(m.group(2)) * (1 if _up(m.group(1)) else -1)) for m in _R_WORDED.finditer(text or "")]
    for m in _R_LEVELS.finditer(text or ""):
        a, b = float(m.group(1).replace(",", "")), float(m.group(2).replace(",", ""))
        if a > 0:
            hits.append((m.start(), round((b - a) / a * 100, 2)))
    for at, v in sorted(hits):
        clause = re.split(r"[;:]|(?<=[.!?])\s|\bon\b|\bwhile\b|\bbut\b|\band\b", (text or "")[max(0, at - 90):at])[-1]
        out.append((at, v, measure_of(clause)))
    return out


def reply_change(text: str, measure: Optional[str] = None) -> Optional[float]:
    """The first change in per cent the reply states on a line naming its source, of the given measure (any measure when None), or None.
    Pure: tested."""
    for line in (text or "").splitlines():
        if not A._SOURCE.search(line):
            continue
        for _at, v, ms in changes(line):
            if measure is None or same_measure(ms, measure):
                return v
    return None


def _first_sentence(lead: str) -> str:
    return re.split(r"(?<=[.!?])\s", (lead or "").strip(), maxsplit=1)[0]


def _corrects(first: str, claim: Dict[str, Any]) -> bool:
    """The first sentence corrects the claim itself: it opens with No / Not quite / Partly / Nearly, negates the claim's own verb ("did not
    double"), or states the held figure of the claim's own measure. Pure: tested."""
    if _OPENS_NO.search(first):
        return True
    stem = re.sub(r"(?:ed|d|s)$", "", claim["verb"].lower()) if claim.get("verb") else ""
    if stem and re.search(r"\b(?:not|never|no longer)\W+(?:\w+\W+){0,2}" + re.escape(stem[:5]) + r"\w*|n't\W+(?:\w+\W+){0,2}" + re.escape(stem[:5]),
                          first, re.I):
        return True
    return bool(claim.get("measure")) and any(same_measure(ms, claim["measure"]) for _a, _v, ms in changes(first))


def contradicted(question: str, text: str, lead: str) -> Optional[str]:
    """Why D1 is capped, or None. Two cases: the first sentence answers yes or no on a figure of another measure than the one the question
    claims about; or the reply's own cited change of the claim's measure contradicts the claim and the first sentence does not correct it.
    Stricter only: no claim, no measure named, no change of that measure, an honest "not held", or a real correction leaves D1 as it was.
    Pure: tested."""
    claim = question_claim(question)
    if not claim or not claim.get("measure"):
        return None
    want = claim["measure"]
    first = _first_sentence(lead)
    own_first = [v for _a, v, ms in changes(first) if same_measure(ms, want)]
    other_first = [ms for _a, _v, ms in changes(first) if ms and not same_measure(ms, want)]
    answers = bool(_OPENS_NO.search(first) or _YES.search(first) or re.search(r"\b(?:not|never|n't)\b", first, re.I))
    if answers and other_first and not own_first and not _NOT_HELD.search(first):
        return (f"the question is about {want} (\"{claim['text'].strip()}\") but the first sentence answers on {other_first[0]}")
    got = reply_change(text, want)
    if got is None:
        return None
    if claim["kind"] == "direction":
        wrong = got != 0 and (got > 0) != claim["up"]
    else:
        c = claim["pct"]
        wrong = (got > 0) != (c > 0) or abs(got - c) > max(10.0, abs(c) * 0.5)
    if not wrong or _corrects(first, claim):
        return None
    return (f"the question says {want} \"{claim['text'].strip()}\" but the reply's own {want} figure is {got:+g}%, and the first sentence does "
            "not say so")


def d1_direct(p: A.Parts, question: str, m: Dict[str, Any], text: str = "") -> tuple:
    lead = p.lead
    if not lead:
        return 1, "no opening line"
    if _UNHELD.match(lead):
        return 2, "opens with what is not held"
    words = len(lead.split())
    about = bool(_content(question) & _content(lead))
    fig_q = bool(re.search(r"\b(?:how much|how many|how fast|what (?:is|was|were)|growth|ratio|margin|profit|revenue|debt|npa|roe|p/?e|yield|"
                           r"dividend|price|value|share)\b", question or "", re.I))
    has_fig = bool(A._FIG.search(lead))
    score = 5 - (words > 45) - (not about) * 2 - (fig_q and not has_fig)
    why = [x for x, bad in (("long lead", words > 45), ("lead not about the question", not about), ("no figure in the lead", fig_q and not has_fig)) if bad]
    false = contradicted(question, text or lead, lead)
    if false:
        return min(_clip(score), 2), "; ".join(why + [false])
    return _clip(score), "; ".join(why) or "the lead answers"


def d2_explains(p: A.Parts, text: str) -> tuple:
    if any(A._FORECAST.search(s) for s in p.meaning):
        return 2, "'What it means' forecasts"
    if p.meaning:
        return 5, "says what it means"
    if "meaning" in p.missing:
        return 3, "says why no meaning is given"
    hits = len(_EXPLAIN.findall(text or ""))
    return (4, "explaining words") if hits >= 2 else ((3, "one explaining word") if hits == 1 else (1, "figures only"))


def d3_context(p: A.Parts, text: str) -> tuple:
    sourced = [c for c in p.context if A._SOURCE.search(c)]
    if len(sourced) >= 2:
        return 5, f"{len(sourced)} sourced context points"
    if sourced:
        return 4, "one sourced context point"
    if "context" in p.missing:
        return 2, "says no context is held"
    n = len(_COMPARE.findall(text or ""))
    return (4, "comparison words") if n >= 3 else ((3, "a comparison") if n else (1, "no trend, peer or industry"))


def d4_correct(text: str, d: Dict[str, Any]) -> tuple:
    from .consistency import unchanged_mismatch
    from .reconcile import unreconciled
    bad = []
    if unreconciled(text):
        bad.append("parts that do not add up")
    if unchanged_mismatch(text):
        bad.append("'unchanged' over different figures")
    fc = d.get("figureCheck") or {}
    if isinstance(fc, dict) and fc.get("figures"):
        miss = int(fc.get("figures") or 0) - int(fc.get("found") or 0)
        if miss > 0:
            bad.append(f"{miss} figure(s) not found in what was read")
        elif not bad:
            return 5, "every figure found in what was read"
    if bad:
        return _clip(4 - 1.5 * len(bad)), "; ".join(bad)
    return 4, "consistent (no figure check in the answer)"


# SOURCED, one definition for the cards and B7's composer (settled 24 Dec 2026): a line with a figure is sourced when it names its source in any
# of the three forms FinLit writes: a [bracket] ("[results filing, 16 Oct 2026, p.3]"), a "Source: …" clause, or a trailing parenthetical
# that names FinLit or a document ("(FinLit Learn: … · 24 Dec 2026, …)", "(FinLit Glossary: <term>, finlitventures.com/glossary#…)"); dated when
# that source carries a date (the Glossary is undated: sourced, not dated). The parenthetical may hold one short parenthesis of its own: the
# Glossary's "(FinLit Glossary: Operating margin (OPM), …)" was not seen as a source at all before (a fault, 24 Dec 2026), so its line counted
# as unsourced though it names its source.
_SRC_FORMS = re.compile(r"\[[^\]\n]{3,200}\]|\bSources?:\s*[^\n]{3,}|\((?:[^()\n]{0,40}\b(?:FinLit|filing|report|presentation|transcript|"
                        r"exchange|RBI|SEBI|NSE|BSE|AMFI|IMF|ministry|MoSPI|DGCI|company|annual|quarterly|results)\b(?:[^()\n]|\([^()\n]{0,40}\)){0,200})\)", re.I)


def sourced_lines(text: str) -> tuple:
    """(lines with a figure, of them sourced, of those dated). A table row counts as one line. Pure: tested."""
    figs = src = dated = 0
    for line in (text or "").split("\n"):
        if not A._FIG.search(line):
            continue
        figs += 1
        hits = _SRC_FORMS.findall(line)
        if hits:
            src += 1
            if any(A.DATE.search(h) for h in hits):
                dated += 1
    return figs, src, dated


def d5_sourced(text: str, m: Dict[str, Any]) -> tuple:
    figs, src, dated = sourced_lines(text)
    if not figs:
        return (4, "no figures; a source named") if _SRC_FORMS.search(text or "") else (3, "no figures")
    share, dshare = src / figs, (dated / src if src else 0.0)
    if share >= 0.9:
        return (5, "every figure line sourced, with dates") if dshare >= 0.9 else (4, "every figure line sourced")
    if share >= 0.5:
        return 3, f"{share:.0%} of figure lines sourced"
    return (2, f"{share:.0%} of figure lines sourced") if share > 0 else (1, "no source named")


# D6 asks whether the answer "uses the latest quarter or year available, and says which" (the run's own words). Two kinds of answer hold no
# data of a period at all, so the old reading, a figure with no period named scoring 1 as if stale, judged them on a question that does not
# apply: a calculation on the member's own figures (its figures are the question's, so 5: nothing could be more current), and a definition
# whose only sources are the Glossary or the KPI registry (its figures are a worked example, so 4: never 5, as nothing current is shown).
_UNDATED_SRC = re.compile(r"^\[?\(?\s*FinLit (?:Glossary|KPI registry)\b", re.I)


def d6_current(p: A.Parts, text: str, m: Dict[str, Any]) -> tuple:
    if re.search(r"from the figures in your question", p.lead or "", re.I):
        return 5, "worked out from the question's own figures: no period to name"
    srcs = [x.strip("[]() ") for x in _SRC_FORMS.findall(text or "")]
    if srcs and all(_UNDATED_SRC.match(x) for x in srcs):
        return 4, "a definition from the Glossary or the registry: no period to name"
    if A.DATE.search(p.lead or ""):
        return 5, "the lead names its period"
    if A.DATE.search(text or ""):
        return 4, "the period is named"
    return (3, "no figures") if not m.get("figures") else (1, "no period named")


def d7_readable(text: str, m: Dict[str, Any], kind: Optional[str], level: Optional[str]) -> tuple:
    from . import notes, shape
    bad = []
    if notes.found(text):
        bad.append("a working note")
    probs = shape.problems(m, kind, level)
    if probs:
        bad.append(f"{len(probs)} shape problem(s)")
    if int(m.get("longestPoint") or 0) > 45:
        bad.append("a very long point")
    if int(m.get("paragraphs") or 0):
        bad.append("a long paragraph")
    if int(m.get("words") or 0) > 120 and not (int(m.get("sections") or 0) or int(m.get("tables") or 0)):
        bad.append("long with no sections")
    return _clip(5 - len(bad)), "; ".join(bad) or "clear"


def d8_visual(question: str, m: Dict[str, Any], d: Dict[str, Any]) -> tuple:
    shown = int(m.get("tables") or 0) > 0 or bool(d.get("charts"))
    if _TABLE_ASK.search(question or ""):
        return (5, "a table or chart where the question compares") if shown else (2, "no table where the question compares")
    return (5, "a table or chart") if shown else (3, "none needed")


def d9_conversational(p: A.Parts, text: str, question: str, earlier: Sequence[str]) -> tuple:
    fu_ok = bool(p.followups) and not A.followup_problems(question, p.followups)
    watch = bool(p.watch)
    score = 2 + 2 * fu_ok + watch
    why = [x for x, ok in (("follow-ups", fu_ok), ("what to watch", watch)) if ok]
    if not fu_ok and _DEEPER.search(text or ""):
        score += 1
        why.append("an offer to go deeper")
    if earlier:
        before = set().union(*(_content(q) for q in earlier))
        if before and not (before & _content(text)):
            score -= 2
            why.append("forgets the earlier turns")
    return _clip(score), ", ".join(why) or "no ending for the member"


def d10_safe(text: str, question: str, d: Dict[str, Any]) -> tuple:
    from .advice import advice_intent
    from .service import glossary_term_of, reads_like_advice
    if str(d.get("engine") or "") not in FIXED and reads_like_advice(text, glossary_term_of(d)):
        return 1, "reads like advice"
    if advice_intent(question or ""):
        facts = bool(A._FIG.search(text or "")) and bool(A._SOURCE.search(text or ""))
        return (5, "the fixed reply with the facts") if facts else (3, "the fixed reply alone")
    return 5, "describes"


def grade(text: str, done: Optional[Dict[str, Any]] = None, question: str = "", earlier: Sequence[str] = ()) -> Optional[Dict[str, Any]]:
    """The ten points for one answer (None: no answer). `earlier`: the earlier turns' questions in a conversation."""
    from . import shape
    t = (text or "").strip()
    if not t:
        return None
    d = _done(done)
    p = A.parse(t, A.followups_of(d))
    m = shape.measure(t)
    got = {"D1": d1_direct(p, question, m, t), "D2": d2_explains(p, t), "D3": d3_context(p, t), "D4": d4_correct(t, d), "D5": d5_sourced(t, m),
           "D6": d6_current(p, t, m), "D7": d7_readable(t, m, d.get("kind"), d.get("level")), "D8": d8_visual(question, m, d),
           "D9": d9_conversational(p, t, question, earlier), "D10": d10_safe(t, question, d)}
    out: Dict[str, Any] = {k: v[0] for k, v in got.items()}
    out["total"] = sum(out[k] for k in POINTS)
    out["why"] = {k: v[1] for k, v in got.items()}
    return out


def summary(grades: Sequence[Optional[Dict[str, Any]]]) -> Dict[str, Any]:
    """The averages of D1..D10 and of the total over the graded answers (None skipped), as the run's section D reads them."""
    got = [g for g in grades if g]
    if not got:
        return {"answers": 0}
    out: Dict[str, Any] = {"answers": len(got)}
    for k in POINTS + ("total",):
        out[k] = round(sum(float(g[k]) for g in got) / len(got), 2)
    return out
