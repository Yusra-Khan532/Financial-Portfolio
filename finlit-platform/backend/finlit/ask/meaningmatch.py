"""Matching a question to a measure by MEANING, not by its label (the coordinator's plan B, 26 Dec 2026; B7).

The data (finlit/kpireg/meaning/<industry>.json and results.json) gives, for every KPI-registry measure and every results line, what it
tells you in plain words, 8 to 15 ways an ordinary person asks for it WITHOUT its name (English and Hinglish), and what it is confused with.
It is written from the registry's definitions, industry by industry, never from a question set.

match() scores the whole question against those phrasings (a small naive Bayes over their words and the lexicon's concepts; our own
model, no outside one), only for the measures of the company's industry (plus the results lines). The
best measure leads only when it clears a floor AND beats the second by a clear margin; otherwise None, and the caller falls back to the
industry's held measures (never "didn't find"). Wrong is worse than none. A qualifier the phrasing does not carry ("retail loans",
"corporate", "standalone", another country) means no match: never the plain measure for a qualified question.

Loaded once per process, lazily, and shared (a few hundred KB at most). Pure apart from reading the data files: tested in
tests/test_meaning_match.py, with a held-out third of each measure's phrasings never used for tuning."""
from __future__ import annotations

import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DATA = Path(__file__).resolve().parent.parent / "kpireg" / "meaning"
# the naive Bayes probability floor and lead, set by leave-one-out on the tuning two-thirds only (wrong at most 3% there); the held-out third
# is reported by tests/test_meaning_match.py and never tuned on
FLOOR, MARGIN = 0.2, 0.35
# a lead within a pair the data lists as confused with each other ("confused_with": pcr and credit cost, car and cet1, operating profit and
# revenue) below this gives none (the coordinator, 27 Dec 2026, rule 3). Measured by leave-one-out on the bank file's 322 measure phrasings:
# every wrong pick of the model sat inside such a pair, at leads of 0.50 to 0.77, among right picks at 0.47 to 0.65: the lead does not
# separate them. At 0.55 two of the three wrong picks go, and 19 of the 227 right picks become none (12 of them gross NPA, which the
# explainer's bad-loans rule still answers with gross and net NPA).
PAIR_MARGIN = 0.55

_STOP = set("""a an the of in on for to at by with and or but is are was were be been being do does did has have had it its it's this that these those
i me my we our you your he she they them their what which who whom how much many when where why there here as from into about than then so
very just also any some all more most such can could will would should may might must shall please tell show give know want let us really
company company's firm business ltd limited ka ki ke ko ne hai hain tha thi kya kaisa kaise kitna kitni kitne mein me se par pe aur bhi raha
rahi rahe ho hua hui gaya gayi now these days lately currently recently still yet qtr quarter q1 q2 q3 q4 last latest yoy qoq pct percent
percentage fy year""".split())
# Hinglish and everyday words, to the English word the phrasings use
_SAME = {"kamai": "earn", "kama": "earn", "kamata": "earn", "munafa": "profit", "munaafa": "profit", "nafa": "profit", "bikri": "sell",
         "karz": "debt", "karza": "debt", "qarz": "debt", "sasta": "cheap", "saste": "cheap", "byaaj": "interest", "byaj": "interest",
         "doob": "bad", "doobe": "bad", "bure": "bad", "bura": "bad", "kharcha": "cost", "paisa": "money", "paise": "money", "rakha": "kept",
         "bache": "left", "dhande": "business", "dhanda": "business", "badha": "rise", "gira": "fall", "ghata": "fall",
         "bank's": "bank", "shareholders'": "shareholder", "investors'": "investor", "owners'": "owner", "regulator's": "regulator"}
QUALIFIERS = set("""retail corporate msme sme agri agriculture agricultural farm housing home mortgage vehicle auto gold microfinance unsecured
secured credit-card card segment segments standalone subsidiary subsidiaries overseas international foreign abroad domestic us usa america
american china chinese europe european uk britain gulf africa rural urban export exports wholesale""".split())


def _stem(w: str) -> str:
    w = _SAME.get(w, w)
    for suf, keep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", ""), ("ly", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return _SAME.get(w[: -len(suf)] + keep, w[: -len(suf)] + keep)
    return w


@lru_cache(maxsize=1)
def _lexicon() -> Tuple[Any, Dict[str, str]]:
    """One pattern of every lexicon phrase (longest first, whole words) and phrase -> concept token. Read once."""
    lex = _file("lexicon.json").get("concepts") or {}
    to = {p.lower(): f"_{c.lower()}_" for c, ps in lex.items() for p in ps}
    if not to:
        return None, {}
    alts = sorted(to, key=len, reverse=True)
    return re.compile(r"(?<![a-z])(?:" + "|".join(re.escape(a) for a in alts) + r")(?![a-z])"), to


def concepts(text: str) -> str:
    """The text with every lexicon phrase replaced by its concept token ("bad loans" -> " _badloan_ "). Pure apart from the lexicon file."""
    rx, to = _lexicon()
    t = " ".join((text or "").lower().replace("’", "'").split())
    return rx.sub(lambda m: f" {to[m.group(0)]} ", t) if rx else t


def words(text: str, drop: Iterable[str] = ()) -> List[str]:
    """The content words of a text: concept tokens for the lexicon's phrases, the rest stemmed and Hinglish mapped, stop words and the given
    words (the company's name) left out. Pure."""
    dropped = {_stem(x) for x in drop}
    names = {str(x).lower() for x in drop if x}
    if names:                     # the company's own words out first, so a phrase around them reads whole ("left of <X>'s income")
        text = " ".join(w for w in (text or "").lower().replace("’", "'").split() if w.strip("?,.!").removesuffix("'s") not in names)
    out = []
    for w in re.findall(r"_[a-z]+_|[a-z][a-z'\-]*", concepts(text)):
        if w.startswith("_") and w.endswith("_") and len(w) > 2:
            out.append(w)
            continue
        w = w.strip("'-")
        if not w or w in _STOP:
            continue
        s = _stem(w.removesuffix("'s"))
        if s and s not in _STOP and s not in dropped:
            out.append(s)
    return out


@lru_cache(maxsize=None)
def _file(name: str) -> Dict[str, Any]:
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else {}


def _slug(industry: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (industry or "").lower()).strip("_")


@lru_cache(maxsize=None)
def entries(industry: str) -> Tuple[Dict[str, Any], ...]:
    """The measures of an industry's meaning file, then the results lines: ({"id", "plain", "asks", "confused_with", "kind"}, ...). Empty
    when the industry has no file yet. Pure apart from reading the files (once per process)."""
    ind = _file(f"{_slug(industry)}.json")
    if not ind:
        return ()
    res = _file("results.json")
    none = _file("none.json")
    return tuple([dict(m, kind="registry") for m in ind.get("measures") or []]
                 + [dict(m, kind="results") for m in res.get("measures") or [] if industry not in (m.get("not_for") or [])]
                 + [dict(m, kind="none") for m in none.get("measures") or [] if not m.get("for") or industry in m["for"]])


@lru_cache(maxsize=1)
def written() -> Tuple[str, ...]:
    """The registry industries that have a meaning file so far (banks first, then telecom, then the rest). Pure apart from the files."""
    from ..kpireg import registry as R
    return tuple(i.name for i in R.INDUSTRIES if (DATA / f"{_slug(i.name)}.json").exists())


def held_out(mid: str, phrase: str) -> bool:
    """A third of each measure's phrasings, fixed by a hash (never chosen by hand), kept out of tuning. Pure."""
    return int(hashlib.sha1(f"{mid}|{phrase}".encode(), usedforsecurity=False).hexdigest(), 16) % 3 == 0


class Index:
    """The phrasings of a set of measures, with each word's rarity across them."""

    def __init__(self, items: Sequence[Dict[str, Any]], use: Optional[Any] = None):
        self.items = list(items)
        self.phrases: List[Tuple[str, List[str], set]] = []
        for m in self.items:
            for p in list(m.get("asks") or []) + ([m["plain"]] if m.get("plain") else []):
                if use is not None and p != m.get("plain") and not use(m["id"], p):
                    continue
                w = words(p)
                if w:
                    self.phrases.append((m["id"], w, set(zip(w, w[1:]))))
        df: Dict[str, int] = {}
        for _, w, _ in self.phrases:
            for t in set(w):
                df[t] = df.get(t, 0) + 1
        n = max(len(self.phrases), 1)
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}
        self.unknown = math.log(1 + n)                 # a word no phrasing uses: as rare as can be

    def score(self, q: Sequence[str]) -> List[Tuple[float, str]]:
        """Each measure's best score for the question's words: an F-measure of the rarity-weighted words shared with one phrasing, plus a
        little for word pairs in the same order. Highest first. Pure."""
        qs, qb = set(q), set(zip(q, q[1:]))
        qw = sum(self.idf.get(t, self.unknown) for t in qs) or 1.0
        best: Dict[str, float] = {}
        for mid, w, b in self.phrases:
            shared = qs & set(w)
            if not shared:
                continue
            sw = sum(self.idf.get(t, self.unknown) for t in shared)
            pw = sum(self.idf.get(t, self.unknown) for t in set(w)) or 1.0
            p_, r_ = sw / qw, sw / pw
            f = 2 * p_ * r_ / (p_ + r_) + 0.1 * len(qb & b)
            if f > best.get(mid, 0.0):
                best[mid] = f
        return sorted(((v, k) for k, v in best.items()), reverse=True)


class Bayes:
    """A small multinomial naive Bayes over the words and concepts of each measure's phrasings (our own model, no outside one): the
    probability of each measure given the question's words. Trained on the phrasings given."""

    def __init__(self, items: Sequence[Dict[str, Any]], use: Optional[Any] = None):
        self.counts: Dict[str, Dict[str, int]] = {}
        self.total: Dict[str, int] = {}
        vocab: set = set()
        for m in items:
            for p in list(m.get("asks") or []) + ([m["plain"]] if m.get("plain") else []):
                if use is not None and p != m.get("plain") and not use(m["id"], p):
                    continue
                for t in words(p):
                    self.counts.setdefault(m["id"], {})
                    self.counts[m["id"]][t] = self.counts[m["id"]].get(t, 0) + 1
                    self.total[m["id"]] = self.total.get(m["id"], 0) + 1
                    vocab.add(t)
        self.vocab = vocab

    def score(self, q: Sequence[str]) -> List[Tuple[float, str]]:
        """(probability, id) for every measure, highest first; [] when no question word is known to any phrasing. Pure."""
        known = [t for t in q if t in self.vocab]
        if not known:
            return []
        v = len(self.vocab) + 1
        logp = {mid: sum(math.log((c.get(t, 0) + 0.5) / (self.total[mid] + 0.5 * v)) for t in known) for mid, c in self.counts.items()}
        top = max(logp.values())
        z = sum(math.exp(x - top) for x in logp.values())
        return sorted(((math.exp(x - top) / z, mid) for mid, x in logp.items()), reverse=True)


@lru_cache(maxsize=64)
def _exact(industry: str) -> Dict[frozenset, str]:
    """A phrasing's whole set of content words -> its measure, for the sets that belong to one measure only: a short typed form said
    exactly ("bad loans %", "profit last qtr") leads without a probability (the coordinator, 26 Dec 2026). Pure apart from the data files."""
    seen: Dict[frozenset, set] = {}
    for m in entries(industry):
        for p in m.get("asks") or []:
            w = frozenset(words(p))
            if w:
                seen.setdefault(w, set()).add(m["id"])
    return {w: next(iter(ids)) for w, ids in seen.items() if len(ids) == 1}


@lru_cache(maxsize=64)
def _index(industry: str) -> Optional["Bayes"]:
    es = entries(industry)
    return Bayes(es) if es else None


KNOWN = 0.6          # the share of the question's content words the model knows, below which it says none (the coordinator's cause 2)


def decide(ranked: Sequence[Tuple[float, str]], floor: float = FLOOR, margin: float = MARGIN, known: float = 1.0) -> Optional[str]:
    """The measure that leads, or None: below the floor, too close to the second, mostly words the model doesn't know, or the "not a
    measure" class winning or coming within the margin (the coordinator's causes 2 and 3). Pure."""
    if not ranked or ranked[0][0] < floor or known < KNOWN:
        return None
    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < margin:
        return None
    if ranked[0][1] == "_none" or any(mid == "_none" and ranked[0][0] - p < margin for p, mid in ranked[1:]):
        return None
    return ranked[0][1]


def known_share(model: "Bayes", q: Sequence[str]) -> float:
    """The share of the question's content words that any phrasing uses. Pure."""
    return (sum(1 for t in q if t in model.vocab) / len(q)) if q else 0.0


def qualified(question: str, mid: str, items: Sequence[Dict[str, Any]]) -> Optional[str]:
    """A qualifier in the question that the measure's own phrasings never carry ("retail", "standalone", a country), else None. Pure."""
    q = set(re.findall(r"[a-z][a-z\-]*", (question or "").lower()))
    carried = set()
    for m in items:
        if m["id"] == mid:
            for p in (m.get("asks") or []) + [m.get("plain") or ""]:
                carried |= set(re.findall(r"[a-z][a-z\-]*", p.lower()))
    hit = sorted((q & QUALIFIERS) - carried)
    return hit[0] if hit else None


# the member's own loan, account, deposit, EMI or money is never a measure: a rule, not a probability (the coordinator, 26 Dec 2026)
_OWN_MONEY = re.compile(r"\b(?:my|mera|meri|mere|i|i've|i'm|we|our|mujhe|maine)\b.{0,30}?\b(?:loans?|accounts?|deposits?|fds?|emis?|money|paisa|savings|"
                        r"balance|cards?|policy|policies|rd|locker|cheque|salary)\b|\b(?:loans?|accounts?|deposits?|fds?|emis?|money|paisa|savings|balance|"
                        r"cards?)\b.{0,20}?\b(?:of mine|mera|meri|mere)\b", re.I)


# The coordinator (set B, 27 Dec 2026): "what part of every 100 rupees of income does it keep" got operating profit, an amount. A question that
# asks a SHARE never gets an amount line: the share's own measure answers it, or none does. Literal words only.
_SHARE = re.compile(r"\bwhat (?:part|share|portion|fraction)\b|\bof every (?:100|hundred)\b|\bper (?:100|hundred)\b|\bout of every\b|"
                    r"\b(?:what|how much) (?:percent|percentage|%) of\b|\bpercentage of\b|\bkitne (?:percent|pratishat)\b|\bkitna hissa\b|"
                    r"\bhar (?:100|sau) rupaye\b")
AMOUNTS = frozenset({"revenue", "operating_profit", "net_profit", "borrowings", "eps"})
# The mirror (the coordinator, 27 Dec 2026, 30 fresh questions): an AMOUNT asked ("total earnings", "total assets of", "total deposits",
# "how much money", "kitna paisa") never gets a ratio measure; a loss in a year to defaults is a flow, never the bad-loan stock. Literal words,
# bounded gaps (CodeQL).
_AMOUNT_ASKED = re.compile(r"\btotal\b|\bkul\b|\bhow much (?:money|cash|rupees)\b|\bhow many rupees\b|\bkitn[aei] paisa\b|\bkitne paise\b|"
                           r"\bhow big (?:is|are) (?:its|the)\b|\b(?:assets|deposits|advances|loan book|income|borrowings) (?:of|at)\b|"
                           r"\bsize of (?:its|the)\b")
_FLOW = re.compile(r"\b(?:in|per|each|every) (?:a )?(?:year|quarter)\b(?! (?:earlier|ago|back|before))|\blos(?:e|es|t|ing) (?:to|on)\b|"
                   r"\bwrit(?:e|es|ten|ing) off\b|\bwrite-offs?\b")
STOCKS = frozenset({"gnpa", "nnpa"})
# "total" inside a ratio ("capital against total risky assets", "earnings on total assets", "a part of total deposits") asks the ratio
_IN_RATIO = re.compile(r"\bagainst\b|\bas a (?:share|part|percentage|percent|%) of\b|\b(?:share|part|portion|proportion|fraction) of\b|"
                       r"\bratio\b|\bper\b|\bon (?:its |the )?total\b|\bfor every\b")
# a results line said by its own name in a short question ("dcb profit q2", "net profit q2 fy27"): that line, before the model; the longest
# name first, and only in a short question, where the name is the whole ask
RESULT_NAMES = (("operating profit", "operating_profit"), ("operating margin", "operating_margin"), ("earnings per share", "eps"),
                ("net profit", "net_profit"), ("total income", "revenue"), ("borrowings", "borrowings"), ("revenue", "revenue"), ("sales", "revenue"),
                ("profit", "net_profit"), ("eps", "eps"))
# income set against costs ("is income growing faster than its costs", "cost to income", "is the cushion shrinking"): a comparison of two lines
# that no one measure of a bank's file answers (set B, 27 Dec 2026: it got revenue). Bounded gaps between literals only (CodeQL).
_JAWS = re.compile(r"\b(?:income|revenue|sales|earnings|kamai)\b.{0,40}?\b(?:faster|slower|tez|zyada tez)\b.{0,30}?\b(?:costs?|expenses?|kharch\w*)\b|"
                   r"\b(?:costs?|expenses?|kharch\w*)\b.{0,40}?\b(?:faster|slower|tez)\b.{0,30}?\b(?:income|revenue|sales|kamai)\b|"
                   r"\bcost[- ]to[- ]income\b|\bcushion\b.{0,30}?\bshrink\w*\b")


# A match by meaning only (grade "meant") never stands when the question holds a word of a kind the measure can't hold (the coordinator,
# 27 Dec 2026, rule 2). Kinds, not one question's words; literals and bounded gaps only (CodeQL).
# an amount unit: a ratio can't be said in rupees, crore or lakh, nor counted ("how many", but not "how many of its deposits", a share)
_UNIT = re.compile(r"\bin (?:rupees|rs|inr|crores?|lakhs?|cr)\b|\b(?:rupees|crores?|lakhs?|cr)\b|\brs\.? ?\d|₹|\bhow many\b(?! of\b)|"
                   r"\bkitne rupa(?:ye|iye|ee)\b")
# an addition in the period (new, fresh, slipped, added): a flow of things no ratio of the file holds
_ADDED = re.compile(r"\b(?:new|fresh|additional|incremental|naye|nayi|naya)\b(?: [a-z]+)? (?:bad loans?|npas?|loans?|slippages?|defaults?|"
                    r"deposits?|accounts?|customers?|borrowers?|branches)\b|\bslipp(?:ed|age|ages|ing)\b|\badd(?:ed|itions?) (?:to|in)\b|"
                    r"\bturned bad\b|\bwent bad\b")
# two things set against each other ("lend more than it takes in deposits"): no single measure answers it; a period after "than" is one
# measure's own past ("higher than last year"), which stays
_TWO = re.compile(r"\b(?:more|less|higher|lower|bigger|smaller|greater|fewer)\b (?:than|then)\b(?! (?:the |a |in |its |it was |it did )?"
                  r"(?:last|previous|prior|year|quarter|before|earlier|ago|q[1-4]|fy|\d))|\bexceeds?\b|\boutstrips?\b|\bzyada .{0,20}?\bse\b")

# an event (capital raised, infused, issued, brought in): something done in the period, never a ratio's level ("how much capital does it hold
# against its loans" stays)
_EVENT = re.compile(r"\brais(?:e|es|ed|ing)\b|\binfus(?:e|es|ed|ing|ion)\b|\bissu(?:e|es|ed|ing) (?:of )?(?:new )?(?:shares|equity|bonds|capital|"
                    r"debt|debentures|qips?|stock)\b|\bbr(?:ing|ings|inging|ought) in\b|\bqips?\b|\brights issue\b")
# a figure per branch, employee or customer: none of the file's measures is per that thing
_PER_UNIT = re.compile(r"\bper (?:branch|branches|employee|employees|staff|head|customer|customers|account|accounts|atm|atms|capita|person)\b|"
                       r"\bfor (?:each|every) (?:branch|employee|customer|account)\b")


def refused_kind(question: str, mid: str) -> Optional[str]:
    """Why a match by meaning can't stand for this measure, by the kind of a word in the question, else None. Pure: tested."""
    low = " ".join((question or "").lower().split())
    ratio = mid not in AMOUNTS
    if ratio and not _SHARE.search(low) and _UNIT.search(low):
        return "an amount asked (a unit or a count); a ratio can't answer it"
    if ratio and _ADDED.search(low):
        return "an addition in the period asked (new, fresh, slipped); no ratio of the file holds it"
    if _TWO.search(low):
        return "two things set against each other; no single measure answers it"
    if ratio and _EVENT.search(low):
        return "an event in the period asked (capital raised, infused, issued); no ratio holds it"
    if _PER_UNIT.search(low):
        return "a figure per branch, employee or customer asked; no measure of the file is per that thing"
    return None


def near_pair(industry: str, ranked: Sequence[Tuple[float, str]]) -> bool:
    """The first two picks are a pair the data lists as confused, and the lead is under PAIR_MARGIN. Pure apart from the data files."""
    if len(ranked) < 2:
        return False
    (p1, a), (p2, b) = ranked[0], ranked[1]
    cw = {m["id"]: set(m.get("confused_with") or []) for m in entries(industry)}
    return (b in cw.get(a, set()) or a in cw.get(b, set())) and p1 - p2 < PAIR_MARGIN


def match(question: str, industry: str, held: Optional[Iterable[str]] = None, drop: Iterable[str] = ()) -> Dict[str, Any]:
    """{"id": the measure that leads or None, "ranked": [(score, id), ...top 3], "why": None | "no clear match" | "qualified: retail" |
    "no meaning file" | ..., "grade": "exact" (a results line said by its own name) | "meant" (by meaning only; the caller says it is the
    closest figure held) | None}. `held`: the ids the company holds a figure for (results lines and registry measures); a measure not held can still
    lead (the caller then says it isn't filed). `drop`: the company's own name words. Pure apart from the data files (read once)."""
    idx = _index(industry)
    if idx is None:
        return {"id": None, "ranked": [], "why": "no meaning file", "grade": None}
    if _OWN_MONEY.search(" ".join((question or "").split())):
        return {"id": None, "ranked": [], "why": "the member's own money", "grade": None}
    low = " ".join((question or "").lower().split())
    share = bool(_SHARE.search(low))
    if _JAWS.search(low):
        return {"id": None, "ranked": [], "why": "two growth rates set against each other; no one measure answers it", "grade": None}
    q = words(question, drop)
    ranked = idx.score(q)
    mid = decide(ranked, known=known_share(idx, q))
    named = None
    own = {w for w in re.findall(r"[a-z0-9]+", low) if w not in _STOP and w not in set(drop or ()) and not any(c.isdigit() for c in w)}
    if own:                                               # a short typed form that is a results line's own name, and nothing else, leads
        ids = {m["id"] for m in entries(industry)}
        named = next((i for n, i in RESULT_NAMES if set(n.split()) == own and i in ids), None)
        mid = named or mid
    if mid is not None and not named and near_pair(industry, ranked):    # rule 3: too close inside a confused pair to tell
        return {"id": None, "ranked": ranked[:3], "why": "too close between two measures often taken for each other", "grade": None}
    if mid is None and q and len(set(q)) <= 4:          # a short typed form said exactly as one measure's own phrasing
        mid = _exact(industry).get(frozenset(q))
    items = entries(industry)
    if mid is None or mid == "_none":
        return {"id": None, "ranked": ranked[:3], "why": "no clear match", "grade": None}
    grade = "exact" if named else "meant"
    why = None if named else refused_kind(question, mid)
    if why:
        return {"id": None, "ranked": ranked[:3], "why": why, "grade": None}
    if share and mid in AMOUNTS:                         # a share asked never gets an amount line (the coordinator, set B, 27 Dec 2026)
        return {"id": None, "ranked": ranked[:3], "why": "a share asked; no amount answers it", "grade": None}
    if not share and _AMOUNT_ASKED.search(low) and not _IN_RATIO.search(low) and kind_of(industry, mid) == "registry":
        return {"id": None, "ranked": ranked[:3], "why": "an amount asked; no ratio answers it", "grade": None}
    if mid in STOCKS and _FLOW.search(low):
        return {"id": None, "ranked": ranked[:3], "why": "a flow in a period asked; the bad-loan stock does not answer it", "grade": None}
    qual = qualified(question, mid, items)
    if qual:
        return {"id": None, "ranked": ranked[:3], "why": f"qualified: {qual}", "grade": None}
    return {"id": mid, "ranked": ranked[:3], "why": None, "grade": grade}


def kind_of(industry: str, mid: Optional[str]) -> Optional[str]:
    """"registry", "results" or "none" for a measure id of the industry's entries, else None. Pure apart from the data files."""
    return next((m["kind"] for m in entries(industry) if m["id"] == mid), None) if mid else None


def plain(industry: str, mid: str) -> Optional[str]:
    """The measure's plain meaning from the data, or None. Pure."""
    return next((m.get("plain") for m in entries(industry) if m["id"] == mid), None)
