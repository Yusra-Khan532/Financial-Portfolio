"""General explanation questions, answered from FinLit's Learn pages and Glossary with no model (OWN-AI, the coordinator's go, 26 Dec 2026).

The 623-question bank, run with ASK_EXPLAIN on (26 Dec 2026), had about 83 questions that ask how something works, why, what the difference is,
what something is or what its risks are, with no company and no figure in them: "How does an ETF keep its price close to its NAV?", "What is
the difference between GDP and GVA?". FinLit's Learn pages explain many of them, but the open search ranked other pages' snippets first, so the
reply only reshaped data lines or said FinLit held nothing. This path answers them from the one Learn page whose topic the question names.

  recognise   kind_of(question): "what" | "how" | "why" | "risks" | "diff" | "choice", or None. None for a question about the member's own money,
              one asking a count or a list of companies, or "what is X now" / "why did it fall today" (a figure or a day's move: the data rungs).
  the page    pick_page(question): the Learn page (not a sector or company page) whose WHOLE name, or one of its listed synonyms, the question
              names. A synonym listed on three or more pages says nothing about which, a short lowercase word ("units") counts only written as an
              acronym ("NAV"), and two pages tied, or none, give no page: the reply stays as it was. A wrong page is worse than a gap. The pages
              and their synonyms come from the Learn index (learn/tree.py), so a new page needs only its name and synonyms there, no code.
  the order   "what": the Glossary meaning first, then the page. "how" / "why" / "risks": the page's own answering part first (the best piece of
              that page for the question, read through /api/learn/pieces, which keeps no question text), the meanings after it as support.
              "diff": both sides from the Glossary, in a table only when both are held; when one is not, the first line says which.
              "choice": the no-advice line first, then both sides; never which to pick.
  never       a Yes or No, a forecast, a view on what to choose, or a figure the page does not print. A claim in the question is not judged here:
              the page's own words are shown, as written.

answer(gw, question, who, until) gives {"text", "pages", "calls", "page"} or None. kind_of, sides_of, pick_page, terms_in and compose are pure:
tested (tests/test_general_explain_own.py). Called at one place, ladder.no_model, behind ASK_EXPLAIN, for a question naming no company.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

log = logging.getLogger(__name__)

SITE = "finlitventures.com"
LEAD_WORDS = 90             # the answering part's words in the first line
MORE_WORDS = 70             # a second part's words
MEANING_WORDS = 45
TERMS = 3                   # Glossary meanings given as support, at most
PIECES = 3
SECONDS = 2.0               # the most this path adds to a reply (one search of one page's pieces, in the website process)
SHARED = 3                  # a synonym listed on this many pages names none of them
# the company and industry tree's pages: a sector's page is not where a general question is explained (its sections are the sector's figures)
_TREE_LEVELS = {"sub", "industry", "sector", "macro", "index"}

NO_ADVICE = ("FinLit AI describes; it does not advise which to choose, as that depends on a person's own needs, taxes and time. "
             "How the two differ, from FinLit's own pages:")
NOT_HELD_SIDE = "FinLit's Glossary holds no entry for {miss}, so the two are not set side by side here; what FinLit holds on {held} follows."
NOT_HELD_NAME = "FinLit does not hold figures for {name}. What FinLit's pages explain on the rest of the question follows."
READ_MORE = "Read more: FinLit Learn, {doc} ({site}{slug})"

# ------------------------------------------------------------------------------------------------ recognising a general question
_HI_WHAT = r"(?:kya (?:hai|hota hai|hoti hai|hote hain|h)|matlab kya|ka matlab|ki paribhasha)"
_HI_HOW = r"(?:kaise (?:kaam kar(?:ta|ti|te)|chal(?:ta|ti|te)|hota|hoti|banta|milta|nikal(?:ta|ti))|kaise (?:hai|h)\b|kis tarah)"
_HI_WHY = r"(?:kyun|kyon|kyu)\b"
_HI_DIFF = r"(?:fark|farak|farq|antar|difference) (?:kya|hai|h)\b|\bmein (?:kya )?(?:fark|farak|farq|antar)\b"
_HI_CHOICE = r"\b(?:kaun ?sa|kaunsa|konsa|kon ?sa)\b[^?]{0,40}\b(?:better|accha|achha|sahi)\b|\b(?:better|accha|achha) (?:hai|h)\b[^?]{0,10}\?? ?$"

_CHOICE = re.compile(r"\b(?:is|are) (?:an? |the )?[^?]{2,60}? (?:better|safer|worse) (?:than|or)\b|\bwhich is (?:better|safer)\b|"
                     r"\b(?:should i|shall i) (?:pick|choose|go for|prefer|take)\b|\bor\b[^?]{2,40}: ?which\b|" + _HI_CHOICE, re.I)
_DIFF = re.compile(r"\bdifferen(?:ce|ces|t) (?:between|from)\b|\bcompared? (?:with|to)\b|\bhow (?:is|are|does|do) [^?]{2,60}? differ\b|\b(?:vs\.?|versus|v/s)\s|"
                   + _HI_DIFF, re.I)
_RISKS = re.compile(r"^ ?(?:what are (?:the )?(?:main |biggest |key )?risks?\b|what (?:is|are) the risks?\b|"
                    r"what can go wrong\b|risks? (?:of|in)\b)|\b(?:risks?|khatre|jokhim) (?:kya|hain|hai)\b", re.I)
_WHY = re.compile(r"^ ?why (?:do|does|is|are|did|would|can|should)\b|^ ?what makes\b|" + _HI_WHY, re.I)
_HOW = re.compile(r"^ ?(?:how (?:does|do|can|is|are) (?:an? |the )?[^?]{2,80}? (?:work|works|affect|affects|move|moves|matter|set|"
                  r"decided|calculated|worked out|taxed|priced|regulated|used|reach|feed|differ|happen|make money|earn)\b|"
                  r"how (?:does|do) (?:an? |the )?[^?]{2,60}? work\b|explain\b|walk me through\b|"
                  r"what happens (?:to|when|if)\b|what does [^?]{2,60}? mean for\b|tell me (?:about|how)\b)|" + _HI_HOW, re.I)
_WHAT = re.compile(r"^ ?(?:what(?:'s|s| is| are) (?:an? |the )?(?!difference|risks? (?:of|for|in|to|with)\b|best|top|price|level|rate\b|yield\b|current|latest|"
                   r"outlook|forecast|probability)[a-z]|what do i (?:own|get) when i buy\b|what does [^?]{2,60}? (?:mean|stand for)\b|define\b|meaning of\b)|" + _HI_WHAT, re.I)

# what makes it NOT general: the member's own money, a count or a list of companies, a forecast; for "what" and "why", a figure or a day's move
_MINE = re.compile(r"\b(?:my|mine|i (?:own|hold|bought|invested)|i have (?:a|an|some|\d|₹|rs|shares?|stocks?|units|money|invested)|our portfolio)\b|\bmera\b|\bmeri\b|\bmere\b", re.I)
_LISTING = re.compile(r"\bhow (?:much|many)\b|\bwhich (?:stocks?|shares?|companies|company|funds?|banks?|sectors?|etfs?|ipos?|countries)\b|"
                      r"\btop \d+\b|\bname (?:the|some)\b|\blist (?:the|of)\b", re.I)
_FORECAST = re.compile(r"\b(?:outlook|forecasts?|will (?:the|it|they|rates?|prices?|markets?)|going to|expected to|next (?:year|month|quarter)|"
                       r"targets?|predictions?|predict|implying|signall?ing|showing)\b", re.I)
_NOW = re.compile(r"\b(?:now|today|right now|this (?:week|month|year|quarter)|latest|current(?:ly)?|at the moment|so far this|aaj|abhi|"
                  r"doing|happening)\b", re.I)
_THIS = re.compile(r"\b(?:the|this|that) (?:company|stock|share|fund|etf|bank|deal|ipo|scheme)(?:'s)?\b(?! (?:markets?|exchanges?)\b)", re.I)
_YESNO = re.compile(r"^ ?(?:is|are|has|have|does|do|did|was|were|can|could|will|would|should|shall)\s", re.I)
# 27 Dec 2026 (the coordinator): any "how does/do/is/are X <verb>" with no company, figure, date or day's move ("How do banks react when the RBI
# changes rates?"); the old closing-verb list above stays as it was
_HOW_WIDE = re.compile(r"^ ?how (?:does|do|can) (?:an? |the )?[a-z][^?]{2,90}? [a-z]{3,}", re.I)
_CAPS_OK = {"India", "Indian", "Indians", "I"}
# a decision asked ("why should I buy ...", "lena chahiye"): the advice gate's, never an explanation
_ADVICE = re.compile(r"\b(?:should|shall) (?:i|we) (?:\w+ ){0,2}?(?:buy|sell|hold|exit|invest|switch|add|book|avoid|accumulate|keep)\b|"
                     r"\bchahiye\b|\bgood time to\b|\bworth (?:buying|it)\b|\bkhareed\w*|\bbech\w*", re.I)
# one day's or one stock's move ("why is TCS falling", "kyun gir raha hai"): data, not a mechanism
_MOVE = re.compile(r"\b(?:falling|rising|trending|positioned|positioning|projected|crashing|surging|slumping|rallying|tanking|fell|rose|jumped|dropped|tanked|crashed|look(?:s|ing)?|"
                   r"perform(?:s|ing)?|gir (?:raha|rahe|rahi)|gira|badh (?:raha|rahe|rahi)|chadh (?:raha|rahe|rahi))\b", re.I)
# a first-person "I"/"my" that is anyone's, not the member's own money: "what do I own when I buy one", "my first share", "my loan rates"
# FinLit's own service: a plan, an account, the site itself is never a general money subject
_SELF = re.compile(r"\bfinlit\b|\b(?:platinum|gold|silver) (?:plan|member(?:ship)?|tier)\b|\bupgrade to\b|\bmy (?:account|plan|subscription)\b|"
                   r"\b(?:subscription|membership)\b|\bto platinum\b", re.I)
_ANYONE = re.compile(r"\bwhat do i (?:own|get) when i buy\b|\bmy first\b|\bmy (?:home )?loans?(?: and (?:fd|deposit)s?)? rates?\b", re.I)
_EVENT = re.compile(r"^ ?why did\b", re.I)          # one event's reason ("why did India restrict rice exports"): not a general mechanism
_ENTITY = re.compile(r"\b[A-Z][\w&.-]*(?:'s|s')(?=\s)|\b(?:of|for) (?:the )?[A-Z][a-z]", 0)


_POLITE = re.compile(r"^ ?(?:(?:hi|hello|hey)[,!]? )?(?:(?:can|could|would) you (?:please )?|please |pls |kindly )+", re.I)


def _plain(question: str) -> str:
    """The question without a polite opening ("Can you explain ...": a request, not a Yes-or-No question)."""
    return _POLITE.sub("", " ".join((question or "").split()))


def kind_of(question: str) -> Optional[str]:
    """The kind of general question, or None. Pure: tested."""
    q = _plain(question)
    if len(q) < 6 or _SELF.search(q) or _MINE.search(_ANYONE.sub(" ", q)) or _ADVICE.search(q) or _LISTING.search(q) or _FORECAST.search(q) or _THIS.search(q) or _EVENT.search(q):
        return None
    if _CHOICE.search(q):
        return "choice"
    if _YESNO.search(q):
        return None                       # a claim to judge: no Yes or No is given here
    if _DIFF.search(q):
        return "diff"
    if _RISKS.search(q):
        return "risks"
    if _WHY.search(q):
        return None if _NOW.search(q) or _MOVE.search(q) else "why"
    if _HOW.search(q):
        earns = re.search(r"\b(?:make|makes|making) money\b|\bearns?\b", q, re.I)
        names = [w for w in re.findall(r"\b[A-Z][a-z][\w&.-]*", q)[1:] if w not in _CAPS_OK]
        return None if earns and names else "how"     # "How does Reliance make money?": one company's business, the company's path
    if _HOW_WIDE.search(q) and not (_NOW.search(q) or _MOVE.search(q)):
        names = [w for w in re.findall(r"\b[A-Z][a-z][\w&.-]*", q)[1:] if w not in _CAPS_OK]
        return None if names else "how"   # a capitalised name (Reliance, Gulf) is a company's or a place's own story
    if _WHAT.search(q):
        subj = " ".join(subjects_of(q, "what"))
        return None if _NOW.search(q) or _ENTITY.search(subj) else "what"
    return None


_SIDES = [re.compile(p, re.I) for p in (
    r"\bdifferen(?:ce|ces) between (?:an? |the )?(?P<a>[^?,]{2,50}?) and (?:an? |the )?(?P<b>[^?,]{2,50}?)(?: ?[,?.]| (?:and|in|for|when|why)\b|$)",
    r"\b(?:is|are) (?:an? |the )?(?P<a>[^?,]{2,50}?) (?:better|safer|worse|different) (?:than|from|or) (?:an? |the )?(?P<b>[^?,]{2,50}?)(?: ?[,?.]| (?:over|for|in|when)\b|$)",
    r"^ ?(?:an? |the )?(?P<a>[^?,]{2,40}?) (?:vs\.?|versus|v/s|or|ya) (?:an? |the )?(?P<b>[^?,:]{2,40}?)(?: ?[,?.:]| (?:mein|me|kaun|which|kya)\b|$)",
    r"\bhow (?:is|are|does|do) (?:an? |the )?(?P<a>[^?,]{2,50}?) differ from (?:an? |the )?(?P<b>[^?,]{2,50}?)(?: ?[,?.]|$)",
    r"\b(?:pick|choose|prefer|take) (?:an? |the )?(?P<a>[^?,]{2,40}?) or (?:an? |the )?(?P<b>[^?,]{2,40}?)(?: ?[,?.]|$)",
)]
_IT = {"it", "they", "this", "that", "them", "ye", "yeh"}


def sides_of(question: str) -> Optional[Tuple[str, str]]:
    """The two things a "difference" or "which is better" question sets side by side, or None. "It" is the thing the question's first clause
    asks about ("What is private equity, and how is it different from venture capital?"); "direct and regular plans" are two plans. Pure: tested."""
    q = " ".join((question or "").split())
    for rx in _SIDES:
        m = rx.search(q)
        if not m:
            continue
        a, b = (re.sub(r"^(?:what is the |is |an? |the )", "", m.group(x).strip(" '\"")) for x in ("a", "b"))
        if a.lower() in _IT:
            first = _WHAT_SUBJ.search(q)
            a = first.group("x").strip() if first else ""
        if b.lower() in _IT:
            first = _WHAT_SUBJ.search(q)
            b = first.group("x").strip() if first else ""
        if a and b and a.lower() != b.lower():
            return a, b
    return None


_WHAT_SUBJ = re.compile(r"^ ?(?:what(?:'s|s| is| are) (?:the meaning of )?|what does |define |meaning of )(?:an? |the )?(?P<x>[^?,;:]{1,80}?)"
                        r"(?: ?[,;:?(]| and (?:how|why|what|when|where|does|do|is|are|which|who)\b| (?:mean|stand for|explained|in plain|"
                        r"in simple|with an?|work|works)\b|$)", re.I)
_HI_SUBJ = re.compile(r"^ ?(?P<x>[^?,]{2,60}?) (?:kya (?:hai|hota|hoti|hote|h)|ka matlab|kaise|kyun|kyon|mein (?:kya )?(?:fark|farak|farq))\b", re.I)
_HOW_SUBJ = re.compile(r"^ ?how (?:does|do|can|is|are) (?:an? |the )?(?P<x>[^?,]{1,80}?) (?:work|works|affect|affects|move|moves|matter|set|"
                       r"decided|calculated|worked out|taxed|regulated|used|reach|feed|differ|happen|make money|earn|change)\b", re.I)
_RISK_SUBJ = re.compile(r"\brisks? (?:of|for|in|to|with) (?:an? |the )?(?P<x>[^?,]{1,80}?)(?: (?:right now|now|today|investors?)\b| ?[,?]|$)", re.I)


def subjects_of(question: str, kind: str) -> List[str]:
    """What the question is about: the sides of a difference, the X of "what is X" / "how does X work" / "the risks of X", else its first clause.
    A page is picked by what these name, never by a word elsewhere in the question. Pure: tested."""
    q = _plain(question)
    if kind in ("diff", "choice"):
        s = sides_of(q)
        if s:
            a, b = s
            if len(a.split()) == 1 and len(b.split()) > 1:
                a = f"{a} {b.split()[-1]}"        # "direct and regular plans": the direct plan
            return [a, b, f"{s[0]} and {s[1]}"]
    for rx in (_HI_SUBJ, _WHAT_SUBJ if kind == "what" else None, _HOW_SUBJ if kind == "how" else None, _RISK_SUBJ if kind == "risks" else None):
        m = rx.search(q) if rx is not None else None
        if m and m.group("x").strip():
            return [m.group("x").strip()]
    return [re.split(r"\?|, and |;\s", q)[0]]


# ------------------------------------------------------------------------------------------------ the Glossary
def _glossary() -> Dict[str, Dict[str, Any]]:
    from .cards import glossary_index
    return glossary_index()


def meaning_of(term: str) -> Optional[Dict[str, Any]]:
    """The Glossary entry named exactly by the term (an article, a plural or 'ratio' around it allowed), or None."""
    try:
        from .cards import term_of
        t = term_of(term)
    except Exception:  # noqa: BLE001  (the Glossary not read: no meanings, the page alone)
        return None
    return t if t and str(t.get("meaning") or "").strip() else None


_GLOSS_RX: Dict[str, Any] = {}


def _gloss_forms() -> List[Tuple["re.Pattern[str]", Dict[str, Any], bool]]:
    if "forms" not in _GLOSS_RX:
        from .pages import glossary_terms
        forms = []
        for t in glossary_terms():
            if not str(t.get("meaning") or "").strip():
                continue
            for name in {t.get("term", ""), *(t.get("aliases") or []), re.sub(r" ?\([^)]*\) ?", " ", t.get("term", "")).strip()}:
                n = " ".join(str(name or "").split())
                if len(n) < 2:
                    continue
                short = " " not in n and len(n) <= 5
                forms.append((re.compile(r"(?<![\w-])" + re.escape(n) + r"s?(?![\w-])", 0 if short else re.I), t, short))
        forms.sort(key=lambda f: -len(f[0].pattern))
        _GLOSS_RX["forms"] = forms
    return _GLOSS_RX["forms"]


def terms_in(question: str, limit: int = TERMS, strict: bool = False) -> List[Dict[str, Any]]:
    """The Glossary entries the question names, in the question's order, each once, never two over the same words (the longest name wins). A
    name of five letters or fewer with no space counts only as written (NAV, REIT, CRR), so 'units' or 'cost' never pulls an entry in; strict,
    a one-word name counts only in capitals ('payouts' is no Glossary term then). Pure over the Glossary: tested."""
    q = " ".join((question or "").split())          # one space between words: the patterns read single spaces (CodeQL, 27 Dec 2026)
    taken: List[Tuple[int, int]] = []
    found: List[Tuple[int, Dict[str, Any]]] = []
    try:
        forms = _gloss_forms()
    except Exception:  # noqa: BLE001
        return []
    for rx, t, short in forms:
        m = rx.search(q)
        if not m or any(m.start() < e and s < m.end() for s, e in taken):
            continue
        one_word = " " not in m.group(0).strip()
        if (short or (strict and one_word)) and not m.group(0).rstrip("s").isupper():
            continue
        if one_word and not m.group(0).rstrip("s").isupper():
            own = exact_entry(m.group(0))
            if own is None or own.get("term") != t.get("term"):
                continue                   # an everyday word another entry only lists ("security" is no Collateral, "investing" no cash flow)
        taken.append((m.start(), m.end()))
        if all(x.get("term") != t.get("term") for _, x in found):
            found.append((m.start(), t))
    return [t for _, t in sorted(found, key=lambda x: x[0])][:limit]


def _meaning_line(t: Dict[str, Any], words: int = MEANING_WORDS, bullet: bool = True) -> str:
    text = _clip(str(t.get("meaning") or ""), words)
    return ("- " if bullet else "") + f"{t.get('term')}: {text} (FinLit Glossary: {t.get('term')}, {SITE}/glossary#{t.get('id')})"


# ------------------------------------------------------------------------------------------------ the page
_PAGES: Dict[str, Any] = {}


def learn_pages() -> List[Dict[str, Any]]:
    """Every Learn page a general question can be explained from, with its name and synonyms: the Learn index's published pages that are not a
    sector's, an industry's or an index's (a page added to the index later, the Knowledge Centre's included, is in this list with no code)."""
    if "rows" not in _PAGES:
        from ..learn import tree
        _PAGES["rows"] = [d for d in tree.phase1() if not d.get("canonical") and str(d.get("level") or "") not in _TREE_LEVELS]
    return _PAGES["rows"]


def _forms_of(doc: Dict[str, Any]) -> List[str]:
    name = " ".join(str(doc.get("name") or "").split())
    parts = [x.strip() for x in re.split(r":|\s[–—-]\s", name) if x.strip()]       # "GDP – Gross Domestic Product": GDP, and its long form
    out = [name, *parts] + [" ".join(str(s or "").split()) for s in doc.get("synonyms") or []]
    return [f for f in dict.fromkeys(out) if len(f) >= 2]


def _form_rx(form: str) -> Tuple["re.Pattern[str]", bool]:
    short = " " not in form and len(form) <= 5
    rx = re.escape(form).replace(r"\ ", r"[\s-]+").replace(r"\-", r"[\s-]?")
    return re.compile(r"(?<![\w-])" + rx + r"s?(?![\w-])", re.I), short      # a short one is checked for capitals where it is matched


_QUALIFIERS = {"us", "american", "japanese", "chinese", "european", "uk", "british", "global", "world", "fed", "ecb", "foreign", "korean",
               "german", "other", "non"}


def _bare(text: str) -> str:
    t = re.sub(r"^(?:an?|the) ", "", " ".join((text or "").lower().split()).strip(" '\"?.!"))
    return re.sub(r"(?<=[a-z])s$", "", t)


def _form_hits(form: Tuple[str, "re.Pattern[str]", bool], subjects: Sequence[str]) -> bool:
    """A page's name or synonym is named by the question's subject: a form of two or more words inside a subject; a one-word form only as the
    whole subject ("What is inflation?"), or written in capitals inside a short one ("What is NAV", "growth and IDCW options")."""
    text, rx, short = form
    for subj in subjects:
        m = rx.search(subj)
        if not m:
            continue
        words = subj[:m.start()].split()
        near = [(i, w.strip(",'\"").lower(), w) for i, w in enumerate(words) if i >= len(words) - 2]
        if any((i > 0 and w[:1].isupper() and lw not in text.lower()) or lw in _QUALIFIERS for i, lw, w in near):
            continue                      # "Japanese government bond yields", "a Fed rate cut": another country's or body's, not the page's
        if " " in text.strip() and not short:
            return True
        if _bare(subj) == _bare(text):
            return True
        if m.group(0).rstrip("s").isupper() and len(m.group(0)) >= 2 and len(subj.split()) <= 4:
            return True
    return False


def _compiled(rows: Sequence[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], List[Tuple[str, "re.Pattern[str]", bool]]]]:
    """Each page with its forms compiled, less any form listed on SHARED or more pages (it names none of them)."""
    forms = [(d, _forms_of(d)) for d in rows]
    shared = Counter(f.lower() for _, fs in forms for f in set(x.lower() for x in fs))
    return [(d, [(f, *_form_rx(f)) for f in fs if shared[f.lower()] < SHARED]) for d, fs in forms]


def pick_page(question: str, pages: Optional[Sequence[Dict[str, Any]]] = None, kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The one Learn page whose whole name or a listed synonym the question's subject names, or None (none, or two pages tied). Scored by the
    longest form matched (its words, then its letters), then how many forms matched. Pure over the pages: tested."""
    if pages is None:
        rows = learn_pages()
        if _PAGES.get("compiled_for") is not rows:      # compiled once for the index's list (a new list, a new table)
            _PAGES["compiled"], _PAGES["compiled_for"] = _compiled(rows), rows
        table = _PAGES["compiled"]
    else:
        table = _compiled(list(pages))
    q = _plain(question)
    k = kind or kind_of(q)
    if not q or not table or not k:
        return None
    subjects = subjects_of(q, k)
    low = " ".join(subjects).lower()
    scored: List[Tuple[Tuple[int, int, int], Dict[str, Any]]] = []
    for d, forms in table:
        best: Tuple[int, int] = (0, 0)
        hits = 0
        for f in forms:
            if f[0].split()[0].lower().rstrip("s")[:4] not in low or not _form_hits(f, subjects):
                continue
            hits += 1
            best = max(best, (len(f[0].split()), len(f[0])))
        if hits:
            scored.append(((best[0], best[1], hits), d))
    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    if len(scored) > 1 and scored[0][0][:2] == scored[1][0][:2]:
        return None                       # two pages name the same topic as well as each other: no page, the reply stays as it was
    return scored[0][1]


_SAFE_TAIL = {"inflation", "ratio", "index", "indices", "account", "accounts", "rate", "rates"}   # a last word whose loss keeps the meaning
_SWAP = {"plan": "option", "plans": "options"}                                                  # a fund's growth or dividend plan is its option


def _words_of(text: str) -> List[str]:
    return re.findall(r"[a-z0-9&]+", re.sub(r"\([^)]*\)", " ", (text or "").lower()))


_HEADS: Dict[str, Any] = {}


def _heads() -> Dict[str, Dict[str, Any]]:
    """Each Glossary entry by its own name, the bracket left off and plurals made singular: "stock" is "Stock (share)", "security" is
    "Securities". Built once."""
    if "idx" not in _HEADS:
        from .pages import glossary_terms
        idx: Dict[str, Dict[str, Any]] = {}
        for e in glossary_terms():
            name = re.sub(r" ?\([^)]*\)", " ", str(e.get("term") or ""))
            key = " ".join(re.sub(r"(?<=[a-z]{3})s$", "", re.sub(r"(?<=[a-z]{3})ies$", "y", w)) for w in _words_of(name))
            if key:
                idx.setdefault(key, e)
        parts: Dict[str, Any] = {}
        for e in glossary_terms():
            term = str(e.get("term") or "")
            for piece in [re.sub(r" ?\([^)]*\)", " ", term), *re.findall(r"\(([^)]*)\)", term)]:
                names = [x for x in re.split(r", ?| and ", piece.strip()) if x.strip()]
                if len(names) < 2:
                    continue
                for n in names:
                    k = " ".join(_sing(w) for w in _words_of(n))
                    if k and k not in idx:
                        parts.setdefault(k, []).append(e)
        shorts: Dict[str, Any] = {}
        for e in glossary_terms():
            for inside in re.findall(r"\(([^)]*)\)", str(e.get("term") or "")):
                for n in re.split(r", ?| ?/ ?", inside):
                    k = " ".join(_sing(w) for w in _words_of(n))
                    if k and n.strip().isupper():
                        shorts.setdefault(k, []).append(e)
        # an entry's own short form in its bracket ("FII" of "Foreign institutional investors (FII / FPI)"): before any joint entry's part
        _HEADS["shorts"] = {k: v[0] for k, v in shorts.items() if len({str(x.get("term")) for x in v}) == 1}
        # one listed part of a joint entry: "mid cap" of "Large cap, mid cap, small cap and micro cap", "put" of "Option (call and put)"
        _HEADS["parts"] = {k: v[0] for k, v in parts.items() if len({str(x.get("term")) for x in v}) == 1}
        _HEADS["idx"] = idx
    return _HEADS["idx"]


def _sing(w: str) -> str:
    return re.sub(r"(?<=[a-z]{3})s$", "", re.sub(r"(?<=[a-z]{3})ies$", "y", w))


def _part_of(asked: List[str]) -> Optional[Dict[str, Any]]:
    _heads()
    return _HEADS["parts"].get(" ".join(_sing(w) for w in asked))


def exact_entry(side: str) -> Optional[Dict[str, Any]]:
    """The Glossary entry that IS this side, or None. An entry found only through a shorter or neighbouring name does not count: "cash flow"
    is not "Cash and cash equivalents", and "profit" is not the profit and loss statement, though "Profit" is one of its aliases (a one-name
    alias that is only part of the entry's own name names a neighbour). Pure over the Glossary: tested."""
    asked = [w for w in _words_of(side) if w not in ("a", "an", "the")]
    asked = [re.sub(r"(?<=[a-z]{3})s$", "", w) for w in asked]
    head = _heads().get(" ".join(re.sub(r"(?<=[a-z]{3})ie$", "y", w) for w in asked)) or _heads().get(" ".join(asked))
    if head:
        return head                        # an entry named so ("Stock (share)") beats one that only lists the word ("Inventory (stock)")
    own = _HEADS["shorts"].get(" ".join(_sing(w) for w in asked)) if side.strip().isupper() else None
    if own:
        return own
    part = _part_of(asked)
    if part and len(asked) > 1 or part and side.strip().isupper():
        return part                        # a joint entry's own listed part, of two words or more, or in capitals (CPI)
    t = meaning_of(side)
    if not t:
        return None
    term = [re.sub(r"(?<=[a-z]{3})s$", "", w) for w in _words_of(str(t.get("term")))]
    if asked == term:
        return t
    short = re.search(r"\(([^)]{2,40})\)", str(t.get("term")))
    if short and asked == [re.sub(r"(?<=[a-z]{3})s$", "", w) for w in _words_of(short.group(1).replace("(", "").replace(")", ""))] or \
            short and " ".join(asked) == short.group(1).lower():
        return t
    for al in t.get("aliases") or []:
        aw = [re.sub(r"(?<=[a-z]{3})s$", "", w) for w in re.findall(r"[a-z0-9&]+", str(al).lower())]
        if aw == asked and len(aw) == 1 and not re.fullmatch(r"[A-Z0-9&/.\-]{2,}s?", str(al).strip()):
            return None                    # a one-word alias that is an everyday word ("investing", "sponsor", "offer"): another entry's corner
        if aw == asked:
            if len(aw) < len(term) and set(aw) <= set(term):
                return None                # the alias is only part of the entry's own name: a neighbour ("Profit" of the P&L statement)
            return t
    return None


def side_meanings(names: Optional[Tuple[str, str]]) -> Optional[Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]]:
    """Each side's own Glossary entry: the side as written; with the other side's last word ("direct" and "regular plans": "direct plans");
    a fund's "plan" read as its "option"; less its last word only where that word's loss keeps the meaning (inflation, ratio, index, account,
    rate: never plan, option, fund, bond, flow, market). A side found only as a shorter or neighbouring term is not held. Pure: tested."""
    if not names:
        return None
    a, b = names

    def one(x: str, other: str) -> Optional[Dict[str, Any]]:
        cands = [x]
        if len(x.split()) == 1 and len(other.split()) > 1:
            cands.append(f"{x} {other.split()[-1]}")
        cands += [" ".join(c.split()[:-1] + [_SWAP[c.split()[-1].lower()]]) for c in list(cands) if c.split()[-1].lower() in _SWAP]
        cands += [" ".join(c.split()[:-1]) for c in list(cands) if len(c.split()) > 1 and c.split()[-1].lower() in _SAFE_TAIL]
        for c in cands:
            t = exact_entry(c)
            if t:
                return t
        return None
    return one(a, b), one(b, a)


# ------------------------------------------------------------------------------------------------ composing
def _clip(text: str, words: int) -> str:
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())
    w = t.split()
    if len(w) <= words:
        return t
    cut = " ".join(w[:words])
    end = max(cut.rfind(". "), cut.rfind("; "))
    return cut[:end + 1] if end > len(cut) // 2 else cut + "…"


def _short(t: Dict[str, Any]) -> str:
    """A Glossary term as a reader says it: its bracketed short form when it has one ("REIT"), else the name."""
    m = re.search(r"\(([^)]{2,12})\) ?$", str(t.get("term") or ""))
    return m.group(1) if m and " " not in m.group(1).strip() else str(t.get("term") or "")


def _cite(p: Dict[str, Any]) -> str:
    cite = p.get("cite") or " · ".join(str(x) for x in (p.get("doc"), p.get("heading")) if x)
    link = str(p.get("link") or "")
    return f"({cite}" + (f", {SITE}{link}" if link.startswith("/") else "") + ")"


_FIGURE = re.compile(r"\d+(?:\.\d+)? ?%|[₹$€£¥]\s?\d|\bUS\$|\b(?:rs\.?|inr)\s?\d|\b\d{1,3}(?:,\d{2,3})+\b|\b\d+(?:\.\d+)? ?(?:lakh|crore|cr|billion|"
                     r"trillion|bn|basis points|bps)\b|\b(?:19|20)\d\d\b", re.I)


def _first_sentence(text: str) -> str:
    t = " ".join(html.unescape(text or "").split())
    m = re.search(r"(?<=[.!?]) (?=[A-Z])", t)
    return t[:m.start()] if m else t


_CONCEPT_IDS: Dict[str, Any] = {}


def _unhyphen(text: str) -> str:
    """Hyphens between words read as spaces ("price-return" is "price return"), for the last guard only: the grader itself is untouched."""
    return re.sub(r"(?<=\w)-(?=\w)", " ", text or "")


_DIFF_FRAME = {"difference", "differences", "different", "differ", "between", "compare", "compared", "comparison", "versus", "vs"}


def _grader_blind(question: str, names: Any) -> bool:
    """The grader keeps no word of its own from a difference question: its own words (neither generic nor how a question asks) are only the
    frame of the difference and the words of the two sides as asked (MKT-27: "price-return and total-return indices": price, return and total
    are generic to it, so its 0 judges nothing). Then it cannot judge, and the two sides decide."""
    from . import ontopic as O
    q = _unhyphen(question)
    own = {w for w in O._words(q) - O.subject_of(q) - O._NOT_SUBJECT - O._GENERIC - O._FRAME if not w.isdigit()}
    side_words = O._words(_unhyphen(" ".join(names or ())))
    return not (own - _DIFF_FRAME - side_words)


def _both_sides_stand(question: str, kind: Optional[str], names: Any, sides: Any, text: str) -> bool:
    """A difference reply the grader cannot judge stands when both sides' Glossary names stand in it; any other reply the grader rejects goes."""
    if kind not in ("diff", "choice") or not names or not sides or len(sides) != 2 or not all(sides) or not _grader_blind(question, names):
        return False
    low = text.lower()
    return all(_unhyphen(str(m.get("term") or "")).lower() in low for m in sides)


def _concept_ids() -> frozenset:
    """The concept docs (data/concept_docs.csv: B42 onwards, written to explain); B01-B41 are the economy's data pages. Read once."""
    if "ids" not in _CONCEPT_IDS:
        try:
            import csv
            from ..learn import tree
            with open(tree.DATA / "concept_docs.csv", newline="", encoding="utf-8") as f:
                _CONCEPT_IDS["ids"] = frozenset(r["doc_id"] for r in csv.DictReader(f) if r.get("doc_id"))
        except Exception:  # noqa: BLE001  (unread: no page counts as an explainer, the strict rule holds)
            _CONCEPT_IDS["ids"] = frozenset()
    return _CONCEPT_IDS["ids"]


def _explainer_page(p: Dict[str, Any]) -> bool:
    """A Knowledge Centre document (family K) or a concept doc: pages written to explain, whose rates, limits and dates are the explanation
    itself ("Listed-share gains above ₹1.25 lakh a year are taxed at 12.5%"). Not the economy's data pages (B01-B41) nor the company tree."""
    d = str(p.get("doc_id") or "")
    return bool(re.match(r"K\d", d)) or d in _concept_ids()


def _opens_with_figure(sentence: str) -> bool:
    """The sentence's first word is a figure ("12.5% is ...", "₹1.25 lakh ...", "2024 saw ..."): not "SEBI's 2026 Regulations define ..." nor
    "The Russell 2000 takes ...", whose figures come later (KC-PLAN's 688 first sentences, 27 Dec 2026)."""
    first = (sentence.split() or [""])[0]
    return bool(re.match(r"[₹$€£¥]|\d|US\$|(?:rs\.?|inr)\d", first, re.I))


def _usable(pieces: Any) -> List[Dict[str, Any]]:
    """The pieces a general answer may show. A part whose first sentence carries a figure is the page's data, dropped; on an explainer page
    (K, B) only a part that OPENS with a figure is dropped, and one that carries a figure is kept only with its page's as-of date, which its
    cite shows beside the source."""
    out = []
    for p in pieces if isinstance(pieces, list) else []:
        if not isinstance(p, dict) or not str(p.get("text") or "").strip():
            continue
        if re.search(r"#src\b", str(p.get("link") or "")) or str(p.get("section") or "").lower().startswith("sources"):
            continue                      # the page's list of sources explains nothing
        first = _first_sentence(str(p["text"]))
        if _explainer_page(p):
            if _opens_with_figure(first) or _FIGURE.search(first) and not p.get("as_of"):
                continue                  # an explainer page's figure is shown only dated, and never as the part's opening words
        elif _FIGURE.search(first):
            continue                      # a general question asks no figure: a part that opens with this period's figure is the page's data
        out.append(p)
    return out


def on_topic(question: str, pieces: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The pieces the on-topic guard (ask/ontopic.py, the one the data rung uses) finds about the question, each judged as the reply shows it
    (its text and cite, never its heading: a heading that repeats the question would let a part through that does not answer it); a guard
    that cannot run keeps none."""
    try:
        from .ontopic import ON_TOPIC, on_topic as score
    except Exception:  # noqa: BLE001
        return []
    out = []
    for p in pieces:
        if score(question, f"- {_shown(p, LEAD_WORDS, head=False)} {_cite(p)}") >= ON_TOPIC:              # as it is shown
            out.append(p)
            continue
        head = _head_of(p) if _explainer_page(p) else ""          # the heading counts on a page written to explain (K, concept docs) only
        if head and score(question, f"- {_shown({**p, '_head': head}, LEAD_WORDS)} {_cite(p)}") >= ON_TOPIC:
            out.append({**p, "_head": head})          # its heading or FAQ question names the topic: then it is shown with the part, as judged
    return out


def _head_of(p: Dict[str, Any]) -> str:
    """The piece's own heading (an FAQ item's question) or else its section's, when it is more than the page's title."""
    for h in (p.get("heading"), p.get("section")):
        h = " ".join(str(h or "").split()).rstrip(":")
        if h and h.lower() != str(p.get("doc") or "").strip().lower() and len(h) <= 120:
            return h
    return ""


def _shown(p: Dict[str, Any], words: int, head: bool = True) -> str:
    """A piece as the reply shows it: its text, led by its heading when the on-topic check needed the heading to find it about the question."""
    h = str(p.get("_head") or "").rstrip(" ?") if head else ""
    lead = f"{h}: " if h else ""          # an FAQ item's question as a lead-in, its "?" left off: a line led by a question reads as no answer
    return lead + _clip(str(p.get("text") or ""), words)


_NAMED = re.compile(r"\b((?:[A-Z][\w&.]* ){1,5}(?:REIT|InvIT|Fund|Trust|Ltd|Limited|Bank|ETF|[A-Z][\w&.]*))'s\b")


def unheld_name(question: str) -> Optional[str]:
    """A name the question asks figures of ("Embassy Office Parks REIT's payouts") that is no Glossary term: with no listed company named, FinLit
    does not hold its figures, and the first line says so. Pure: tested."""
    m = _NAMED.search(question or "")
    if not m:
        return None
    name = m.group(1).strip()
    first = name.split()[0].lower()
    if first in {"what", "how", "why", "is", "are", "the", "india", "india's", "sebi", "rbi"} or meaning_of(name):
        return None
    return name


def compose(question: str, kind: str, page: Optional[Dict[str, Any]], pieces: Sequence[Dict[str, Any]],
            terms: Sequence[Dict[str, Any]], sides: Optional[Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]] = None,
            side_names: Optional[Tuple[str, str]] = None) -> Optional[Dict[str, Any]]:
    """The reply's lines in the order the question asks for, or None when nothing on its topic is held. Pure: tested."""
    lines: List[str] = []
    pieces = list(pieces)[:PIECES]
    used_terms: List[str] = []
    name = unheld_name(question)
    if name:
        lines.append(NOT_HELD_NAME.format(name=name))
    if kind in ("diff", "choice"):
        a, b = sides or (None, None)
        na, nb = side_names or ("", "")
        if kind == "choice":
            lines.append(NO_ADVICE)
        if a and b and a.get("term") != b.get("term"):
            lines.append(f"{_short(a)}: {_clip(str(a['meaning']), MEANING_WORDS)} {_short(b)}: {_clip(str(b['meaning']), MEANING_WORDS)} "
                         f"(FinLit Glossary: {a['term']}; FinLit Glossary: {b['term']}, {SITE}/glossary)")
            lines += ["", f"| | {a['term']} | {b['term']} |", "|---|---|---|",
                      f"| What it is | {_clip(str(a['meaning']), MEANING_WORDS)} | {_clip(str(b['meaning']), MEANING_WORDS)} |",
                      f"(FinLit Glossary: {a['term']}, {SITE}/glossary#{a.get('id')}; FinLit Glossary: {b['term']}, {SITE}/glossary#{b.get('id')})"]
            used_terms += [a["term"], b["term"]]
        elif a and b:                     # one entry defines both ("CPI and WPI"): its meaning, once
            lines.append(_meaning_line(a, bullet=False))
            used_terms.append(a["term"])
        elif (a or b) and pieces:
            held, miss = (a, nb) if a else (b, na)
            lines.append(NOT_HELD_SIDE.format(miss=miss, held=held["term"]))
            lines.append(_meaning_line(held))
            used_terms.append(held["term"])
        elif not pieces:
            return None                   # one side or neither held, and nothing from the page: both sides or neither
        if pieces:
            lines += [""] + [f"- {_shown(p, MORE_WORDS)} {_cite(p)}" for p in pieces[:2]]
    elif kind == "what":
        main = next(iter(terms), None)
        if main is None and not pieces:
            return None
        if main is not None:
            lines.append(_meaning_line(main, bullet=False))
            used_terms.append(main["term"])
        if pieces:
            lines.append(("" if main is None else "- ") + f"{_clip(str(pieces[0]['text']), LEAD_WORDS)} {_cite(pieces[0])}")
            lines += [f"- {_shown(p, MORE_WORDS)} {_cite(p)}" for p in pieces[1:2]]
    else:                                  # how / why / risks: the page's answering part first, the meanings as support
        if not pieces:
            return None
        lines.append(f"{_clip(str(pieces[0]['text']), LEAD_WORDS)} {_cite(pieces[0])}")
        lines += [f"- {_shown(p, MORE_WORDS)} {_cite(p)}" for p in pieces[1:2]]
    support = [t for t in terms if t.get("term") not in used_terms][:TERMS]
    if support:
        lines += ["", "What the terms mean"] + [_meaning_line(t) for t in support]
    if page:
        lines += ["", READ_MORE.format(doc=page.get("name"), site=SITE, slug=page.get("slug"))]
    pages = ([{"to": page["slug"], "label": f"Learn: {str(page.get('name'))[:48]}"}] if page else []) + \
        [{"to": f"/glossary#{t.get('id')}", "label": f"Glossary: {str(t.get('term'))[:48]}"} for t in terms if t.get("term") in used_terms
         or t in support]
    return {"text": "\n".join(lines).strip(), "pages": pages}


def shaped(question: str, kind: str, page: Optional[Dict[str, Any]], pieces: Sequence[Dict[str, Any]], terms: Sequence[Dict[str, Any]],
           out: Dict[str, Any], sides: Optional[Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]] = None) -> Dict[str, Any]:
    """An explanation in the house's explained shape (ask/explain.py: the answer, What it means, Context, what to ask next), as every other
    no-model answer is shown with ASK_EXPLAIN on. The page's parts are Learn lines; "what" has the meaning first; a difference or a choice leads
    with both meanings in one sourced line and keeps its table under it (the choice's no-advice line above all). The page is in the reply's
    links, so no "Read more" line is added. A shape that cannot be made keeps the lines as composed."""
    a, b = sides or (None, None)
    both = kind in ("diff", "choice") and a is not None and b is not None and a.get("term") != b.get("term")
    if kind == "what" or (kind in ("diff", "choice") and not both):
        return out                        # the meaning leads a "what": the house shape would put the page's part first
    try:
        from . import explain
        if both:
            head = [f"- {_short(a)}: {_clip(str(a['meaning']), MEANING_WORDS)} {_short(b)}: {_clip(str(b['meaning']), MEANING_WORDS)} "
                    f"(FinLit Glossary: {a['term']}; FinLit Glossary: {b['term']}, {SITE}/glossary#{a.get('id')})"]
        elif kind == "what" and terms:
            head = [_meaning_line(terms[0])]
        else:
            head = []
        lines = head + [f"- {_shown(p, LEAD_WORDS if i == 0 and not head else MORE_WORDS)} {_cite(p)}" for i, p in enumerate(list(pieces)[:2])]
        got = explain.compose(question, lines) if lines else None
    except Exception:  # noqa: BLE001
        got = None
    if not got:
        return out
    body = list(got["lines"])
    if both:
        table = [x for x in out["text"].split("\n") if x.startswith("|")]
        body = body[:1] + [""] + table + body[1:]
    first = out["text"].split("\n")[0]
    pre = [first] if first.startswith("FinLit does not hold figures for") else []
    pre += [NO_ADVICE] if kind == "choice" else []
    return {**out, "text": "\n".join(pre + ([""] if pre else []) + body).strip(), "parts": got.get("parts"), "followups": got.get("followups")}


def _lead_from(text: str, page: Dict[str, Any]) -> bool:
    """Whether a reply's first cited line is already from this page (then it already reads the right page: it is kept)."""
    first = next((x for x in (text or "").split("\n") if "(FinLit " in x or "[FinLit " in x), "")
    name = str(page.get("name") or "")
    return bool(name) and name.split(":")[0].lower() in first.lower()


def replaceable(res: Dict[str, Any], page: Optional[Dict[str, Any]]) -> bool:
    """Whether a reply from the rungs leaves the question unanswered, so an explanation may take its place: the honest "FinLit has" reply, or a
    data reply made only of the open search's Learn lines whose first line is from another page than the one the question names. A card, a
    kept answer, a company's or an industry's figures, a written FAQ answer from the page itself are kept. Pure: tested."""
    rung = res.get("rung")
    if rung == "have":
        return True
    if rung != "data" or page is None:
        return False
    calls = list(res.get("calls") or [])
    learn_only = bool(calls) and all(isinstance(c, (list, tuple)) and c and c[0] == "search_documents" and not (c[1] or {}).get("industry_doc")
                                     for c in calls)
    return learn_only and not _lead_from(str(res.get("text") or ""), page) and not leads_with_its_faq(str(res.get("question") or ""),
                                                                                                   str(res.get("text") or ""))


def _q_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", html.unescape(str(text or "")).lower()))


def leads_with_its_faq(question: str, text: str) -> bool:
    """Whether a reply's first line is a Learn FAQ that asks this very question, word for word (case and punctuation aside), from any page: its
    bold question ("- **Q?** ...") or the question its cite names. Run 7 (CUR-18): the rupee page's own FAQ "What is the carry trade, and why
    does it unwind suddenly?" led, and the Japan page, picked as the page the question names, put its yen-carry FAQ in its place. Pure: tested."""
    asked = _q_words(question)
    first = next((x for x in str(text or "").split("\n") if x.strip()), "")
    if not asked or not first:
        return False
    from .ladder import faq_question_of
    bold = re.match(r"-? ?\*\*([^*\n]{3,300}?)\*\*", first)
    held = [bold.group(1)] if bold else []
    cited = faq_question_of(first if first.startswith("- ") else "- " + first)
    if cited:
        held.append(cited)
    return any(_q_words(h) == asked for h in held)


def _term_fits_context(question: str, t: Dict[str, Any]) -> bool:
    """With the explained answers on: for "What is X on/in Y?" a Glossary meaning of X is given only when it speaks of Y (ladder's
    _term_in_context rule); any other term, question, or the switch off, passes as before. Pure apart from the switch: tested."""
    from .ladder import _CONTEXT_WORDS, asked_x_on_y, branch_rules
    if not branch_rules():
        return True
    got = asked_x_on_y(question)
    if not got:
        return True
    x, y = got
    term = str(t.get("term") or "").lower()
    if not all(w[:5] in term for w in re.findall(r"[a-z/&]{2,}", x.lower())):
        return True                                                    # a term that is not X itself
    stems = _CONTEXT_WORDS.get(y.lower()) or tuple(w[:5] for w in re.findall(r"[a-z]{3,}", y.lower()))
    said = (term + " " + str(t.get("meaning") or "")).lower()
    return any(s_ in said for s_ in stems)


def _page_holds_context(question: str, page: Dict[str, Any]) -> bool:
    """With the explained answers on: for "What is X on/in Y?" (ladder.asked_x_on_y) the page picked must name Y in its name or forms ("GST on
    gold": the GST collections page does not); any other question, or the switch off, passes as before. Pure apart from the switch: tested."""
    from .ladder import _CONTEXT_WORDS, asked_x_on_y, branch_rules
    if not branch_rules():
        return True
    got = asked_x_on_y(question)
    if not got:
        return True
    y = got[1].lower()
    stems = _CONTEXT_WORDS.get(y) or tuple(w[:5] for w in re.findall(r"[a-z]{3,}", y))
    said = " ".join([str(page.get("name") or ""), *_forms_of(page)]).lower()
    xs = [w[:5] for w in re.findall(r"[a-z/&]{2,}", got[0].lower())]
    return any(x in said for x in stems) and all(x in said for x in xs)     # the page names both: "lot size" and futures


async def instead(gw: Any, question: str, res: Dict[str, Any], until: Optional[float] = None) -> Dict[str, Any]:
    """The rungs' reply, or the explanation in its place when that reply leaves a general question unanswered. Never raises."""
    try:
        kind = kind_of(question)
        if kind is None or res.get("rung") not in ("have", "data"):
            return res
        page = pick_page(question, kind=kind)
        if not replaceable({**res, "question": question}, page):
            return res
        if page is not None and not _page_holds_context(question, page):
            return res                     # #2900 i (with the explained answers on): "GST on gold" is never the GST collections page
        gen = await answer(gw, question, (), until)
        if gen is None:
            return res
        return {"rung": "data", "text": gen["text"], "calls": gen["calls"], "tools": [n for n, _ in gen["calls"]], "pages": gen["pages"],
                "general": gen["kind"], **({"parts": gen["parts"], "followups": gen["followups"]} if gen.get("parts") else {})}
    except Exception:  # noqa: BLE001
        log.warning("ask general: the reply was kept as the rungs gave it", exc_info=True)
        return res


# ------------------------------------------------------------------------------------------------ the one call
async def answer(gw: Any, question: str, who: Sequence[str] = (), until: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """The explanation of a general question from its Learn page and the Glossary, or None (not a general question, a company named, no page and
    no Glossary side: the reply stays as it was). Never raises."""
    try:
        if who:
            return None
        kind = kind_of(question)
        if kind is None:
            return None
        page = pick_page(question, kind=kind)
        subj = " ; ".join(subjects_of(question, kind))
        terms = terms_in(subj)            # the meanings of what the question is about, never of a word elsewhere in it
        terms = [t for t in terms if _term_fits_context(question, t)]       # #2900 i: "lot size in futures" is never the IPO's lot
        names = sides_of(question) if kind in ("diff", "choice") else None
        sides = side_meanings(names)
        if page is None and not (sides and all(sides)):
            pair = terms_in(question, strict=True)
            if kind in ("diff", "choice") and len(pair) >= 2:
                terms, kind, sides, names = pair, "choice" if kind == "choice" else "diff", (pair[0], pair[1]), (pair[0]["term"], pair[1]["term"])
            else:
                return None               # no page names the topic (and no two Glossary terms): today's reply stays; a wrong page is worse than a gap
        pieces: List[Dict[str, Any]] = []
        if page is not None and gw is not None and hasattr(gw, "json"):
            left = max(0.5, (until - time.monotonic()) if until else 3.0)
            got = await asyncio.wait_for(gw.json("/api/learn/pieces", {"q": question[:200], "id": page["slug"], "limit": PIECES + 1}), timeout=left)
            pieces = on_topic(question, _usable((got or {}).get("pieces")))
            if not pieces and kind not in ("diff", "choice"):
                return None               # the page holds no part on this question: today's reply stays
        out = compose(question, kind, page, pieces, terms, sides, names)
        if out is None:
            return None
        out = shaped(question, kind, page, pieces, terms, out, sides)
        from .ontopic import ON_TOPIC, on_topic as topic
        text = _unhyphen(str(out.get("text") or ""))
        if topic(_unhyphen(question), text) < ON_TOPIC and not _both_sides_stand(question, kind, names, sides, text):
            return None                   # the reply as shown is not about the question (a heading the house shape left off): today's reply stays
        return {**out, "kind": kind, "page": (page or {}).get("doc_id"),
                "calls": [("search_documents", {"query": question[:200], "page": (page or {}).get("slug")})] if pieces else []}
    except Exception:  # noqa: BLE001  (never the reason a reply fails: the ladder goes on as before)
        log.warning("ask general: the explanation could not be made", exc_info=True)
        return None
