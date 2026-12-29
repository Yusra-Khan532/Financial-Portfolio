"""The asked-as layer (the coordinator, 29 Dec 2026, 12:35 and 12:50 IST, A): a general question asked in other everyday words reaches the
concept FAQ row that answers it, from learn/data/asked_as.json ({"<page id>": {"<the row's question, exact>": ["other wording", ...]}},
AI-CONTENT's file, #2915).

find(question) -> (page id, the row's question) or None. Pure apart from reading the file and the pages once; tested.

- Index: each row's own question and each of its wordings, as content stems under ladder's table of equal words (shares/stocks, FD/fixed
  deposit, taxed/tax, buy/purchase, ...). A rarer stem weighs more (log of the inverse share of index texts holding it).
- Score of a question against one text: the smaller of the two weighted covers (how much of the question the text holds, and how much of
  the text the question holds). A row's score is its best text's.
- A match needs the row's score at ACCEPT or more and at least MARGIN above the next row's (the coordinator's trial: 0.75 and 0.15; the
  held-out measure under ACCEPT sets 0.65); a score of exactly 1.0 is taken at once when no
  other row scores 1.0 too. Two rows close together: no match.
- And nothing left over that changes the meaning: a word of the question that the matched text does not hold, and that is a figure, a
  year or a month, a direction (rise/fall, buy/sell, short/long ...), a "not", a country, another measure (exports, yield, tax ...), or a
  name or measure written in capitals, is no
  match unless the row's own answer says it ("short-term" reaches a long-term row only if that row states the short-term rate). A country,
  a figure or a "not" in the matched text that the question never says is no match either ("the US 10-year yield" for "the 10-year bond
  yield").

The question's words are only compared, never built into a pattern (CodeQL): string operations and fixed word sets.
"""
from __future__ import annotations

import html
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Tuple

DATA = Path(__file__).resolve().parents[1] / "learn" / "data"
ACCEPT = 0.65          # held out, each wording asked of the index without itself (3,890): 1,352 right, 7 wrong (rows that sit close,
MARGIN = 0.15          # ex-date and record date); at 0.75, 774 right and 1 wrong. Every wording in the file meets itself at 1.0.

_STOP = frozenset("""a an the is are was were be been do does did done how what why when where which who whom whose can could would should
will shall may might must i me my mine we our you your it its this that these those there here of in on at to for from by with and or but as into
about than then so very really exactly just too also get got gets happen happens happened need needs want wants take takes now today some any
tell explain meaning mean means define definition simple simply basically please kya hai hain ka ki ke""".split())
_NOT = frozenset(("not", "no", "never", "without", "nor", "cannot", "dont", "doesnt", "isnt", "arent", "wont", "cant", "didnt"))
_MONTHS = frozenset("""jan feb mar apr may jun jul aug sep sept oct nov dec january february march april june july august september october
november december""".split())
_DIRECTION = frozenset("""rise rises rising rose risen fall falls falling fell fallen up down buy buying bought sell selling sold gain gains lose
loss losses high higher low lower short long increase decrease cut cuts hike hikes raise raised inflow inflows outflow outflows positive negative
before after above below more less over under bull bear premium discount""".split())
_MEASURE = frozenset("""export import gdp growth economy inflation yield rate tax price return profit revenue margin debt dividend nav expense
cost fee charge limit lock-in premium spread volume valuation earnings eps salary income pension deficit surplus reserve reserves
currency rupee dollar gold silver oil crude""".split())   # "another measure" (the coordinator): exports are not the economy
_COUNT = frozenset(("many", "much", "number", "count", "total"))        # "How many demat accounts are there?" asks a count
_SECTOR = frozenset("""sector industry bank banking nbfc insurance it pharma auto fmcg metal metals cement steel power energy telecom realty
infra infrastructure chemical chemicals textile media defence psu""".split())   # "another sector": the bank row for the sector weights
_COUNTRY = frozenset("""us usa america american uk britain british england china chinese japan japanese euro europe european eurozone germany
german france french russia russian canada australia singapore dubai uae gulf saudi brazil korea fed world global""".split())


def _norm(text: str) -> str:
    t = html.unescape(str(text or "")).replace("\u2019", "'").replace("\u2013", "-")
    return " ".join(t.split())


def _raw_tokens(text: str) -> List[str]:
    """Lower-case word tokens, a figure kept whole ("10-year" gives "10-year"; "12%" gives "12%"); "'s" dropped; "n't" joined ("doesnt")."""
    t = _norm(text).lower().replace("n't", "nt").replace("'s ", " ").replace("'s?", "?")
    return re.findall(r"[a-z0-9₹$][a-z0-9/&+%.-]{0,30}", t)


def _caps(text: str) -> FrozenSet[str]:
    """Names and measures written in capitals inside the text (not its first word): "Hindustan", "CAGR", "XIRR", "SEBI"; lower-cased."""
    words = re.findall(r"[A-Za-z][A-Za-z0-9&/-]{0,30}", _norm(text))
    return frozenset(w.lower() for i, w in enumerate(words) if (w[:1].isupper() and i > 0 or w[:2].isupper())   # the first word: an acronym only
                     and w.lower() not in _STOP and w.lower() != "i")


@lru_cache(maxsize=1)
def _equal() -> Tuple[Tuple[Tuple[str, str], ...], Dict[str, str]]:
    from .ladder import _EQUAL_OF, _EQUAL_PHRASES
    return tuple(_EQUAL_PHRASES), dict(_EQUAL_OF)


@lru_cache(maxsize=8192)
def stems(text: str) -> FrozenSet[str]:
    """A text's content stems under the table of equal words. Pure."""
    from .ladder import _row_stem
    phrases, equal_of = _equal()
    t = " " + " ".join(_raw_tokens(text)) + " "
    for said, same in phrases:
        t = t.replace(" " + said + " ", " " + same + " ")              # the table's fixed words: string work
    out = set()
    for w in t.split():
        w = w.strip(".-")
        if not w or w in _STOP:
            continue
        s = _row_stem(w) if not any(c.isdigit() for c in w) else w
        out.add(equal_of.get(s, s))
    return frozenset(out)


def _meaning_words(tokens: FrozenSet[str], caps: FrozenSet[str]) -> FrozenSet[str]:
    """The stems among `tokens` that change what is asked: a figure, a year or month, a direction, a "not", a country, a capitalised name."""
    return frozenset(w for w in tokens if any(c.isdigit() for c in w) or w in _MONTHS or w in _DIRECTION or w in _NOT or w in _COUNTRY
                     or w in caps or w in _MEASURE or w in _COUNT or w in _SECTOR)


@lru_cache(maxsize=1)
def _answers() -> Dict[Tuple[str, str], str]:
    """{(page id, the row's question): its answer, plain}, from the concept pages' FAQ sections."""
    out: Dict[Tuple[str, str], str] = {}
    for p in sorted((DATA / "concepts").glob("B*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        faq = next((s for s in d.get("sections") or [] if s.get("key") == "faq"), None)
        if not faq:
            continue
        for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", str(faq.get("body_html") or ""), re.S):
            out[(p.stem, _norm(re.sub(r"<[^>]+>", "", q)))] = _norm(re.sub(r"<[^>]+>", " ", a))
    return out


GLOSSARY = "glossary"
_SECOND: set = set()                                  # (page, row) of the second source, filled with the index


@lru_cache(maxsize=1)
def _second_source() -> Tuple[Tuple[str, str, Tuple[str, ...], str], ...]:
    """((page, row question, its texts, its answer), ...): the Learn pack's own FAQ rows, each by its question; and every Glossary term and
    alias as "What is <term>?" and "What does <term> mean?", whose row is "What is <term>?" (the Glossary's meaning answers it)."""
    out = []
    try:
        from .ladder import _pack_faqs
        for f in _pack_faqs():
            if f[3] and _stands_alone(_norm(f[3])) and stems(_norm(f[3])) & stems(str(f[0])):    # it names its page's subject
                out.append((str(f[0]), _norm(f[3]), (_norm(f[3]),), _norm(f[4])))
    except Exception:
        pass
    try:
        from .cards import glossary_index
        done = set()
        for t in glossary_index().values():
            term = _norm(t.get("term"))
            if not term or term.lower() in done:
                continue
            done.add(term.lower())
            names = [n for n in [term, *(_norm(a) for a in t.get("aliases") or [] if _alias_kept(_norm(a)))] if _whole(n)]
            texts = tuple(x for n in names for x in (f"What is {n}?", f"What does {n} mean?"))
            answer = " ".join(_norm(t.get(k)) for k in ("meaning", "why", "how"))
            out.append((GLOSSARY, f"What is {term}?", texts, answer))
    except Exception:
        pass
    return tuple(out)


_PAGE_WORDS = re.compile(r"\b(?:here|these|those|them|they|it|its|this|that|there|so|such|their|he|she|his|her|you|your|we|our)\b", re.I)


def _stands_alone(question: str) -> bool:
    """Whether a pack row's question is whole without its page: four words or more, none pointing back at the page ("Why so high?",
    "Which companies are here?", "What P/E do these companies trade at?")."""
    return len(question.split()) >= 4 and not _PAGE_WORDS.search(question)


@lru_cache(maxsize=1)
def _listed_wordings() -> Dict[str, Tuple[str, str]]:
    """Each wording the asked-as file lists, word for word, with its (page, row)."""
    out: Dict[str, Tuple[str, str]] = {}
    for page, row, text, _ in index()[0]:
        if (page, row) not in _SECOND and text != row:
            out.setdefault(_norm(text).lower(), (page, row))
    return out


def _listed(question: str, got: Optional[Tuple[str, str]]) -> bool:
    """Whether the asked-as file lists this very question under the row found: its choice stands over another page's row asking the same
    ("What is the difference between an NBFC and a bank?", listed under B49 and a sector page's own question too)."""
    return bool(got) and _listed_wordings().get(_norm(question).lower()) == tuple(got)


def _alias_kept(alias: str) -> bool:
    """An alias of two words or more, or an acronym in capitals; one everyday word ("tax", "offer", "delisting") names too much."""
    words = alias.split()
    return len(words) > 1 or (len(alias) > 1 and alias.isupper())


def _whole(name: str) -> bool:
    """Whether a name keeps a stem for each of its first two words ("Simple interest", "Nifty IT" lose one to the common words, and would
    be met by "interest" or "Nifty" alone)."""
    return len(stems(name)) >= min(2, len(re.findall(r"[A-Za-z0-9]+", name.split("(")[0])))


@lru_cache(maxsize=1)
def _answer_of() -> Dict[Tuple[str, str], str]:
    return {**{(p, _norm(r)): a for p, r, _, a in _second_source()}, **_answers()}


_MEANING_ASKED = re.compile(r"^(?:what(?:'s| is| are)\b|what does\b.{1,80}\bmean\b|meaning of\b)", re.I)
_POINTED = re.compile(r"\b(?:my|our|this|these|its|their|now|today|latest|right now|at present)\b|\b(?:the|this|that) [a-z]+'s\b", re.I)


def _meaning_asked(question: str) -> bool:
    """Whether a question asks what a thing is, of nothing pointed at and not as of now: the Glossary source's questions."""
    q = _norm(question)
    return bool(_MEANING_ASKED.search(q)) and not _POINTED.search(q)


@lru_cache(maxsize=1)
def index() -> Tuple[Tuple[Tuple[str, str, str, FrozenSet[str]], ...], Dict[str, float]]:
    """((page, row question, text, stems), ...) for each row's question and wordings, and each stem's weight. Empty without the file."""
    try:
        asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return (), {}
    entries = []
    seen = set()
    for page, rows in sorted(asked.items()):
        for row, wordings in rows.items():
            seen.add(_norm(row).lower())
            for text in [row, *wordings]:
                st = stems(text)
                if st:
                    entries.append((page, row, text, st))
    for page, row, texts, _ in _second_source():          # the second, equal source (the coordinator, 29 Dec 2026, 16:16 IST)
        if _norm(row).lower() in seen:
            continue
        seen.add(_norm(row).lower())
        _SECOND.add((page, row))
        for text in texts:
            st = stems(text)
            if st:
                entries.append((page, row, text, st))
    n = len(entries) or 1
    df: Dict[str, int] = {}
    for *_, st in entries:
        for w in st:
            df[w] = df.get(w, 0) + 1
    weight = {w: math.log(1 + n / c) for w, c in df.items()}
    return tuple(entries), weight


@lru_cache(maxsize=1)
def _unseen() -> float:
    """A stem the index never holds weighs as the rarest one does."""
    return max(index()[1].values(), default=1.0)


def _cover(part: FrozenSet[str], whole: FrozenSet[str], weight: Dict[str, float]) -> float:
    unseen = _unseen()
    total = sum(weight.get(w, unseen) for w in whole)
    return sum(weight.get(w, unseen) for w in part & whole) / total if total else 0.0


def scored(question: str) -> List[Tuple[float, str, str, str]]:
    """[(score, page, row question, the text it met), ...], one per row, best first. Pure apart from the index."""
    entries, weight = index()
    q = stems(question)
    if not q or not entries:
        return []
    best: Dict[Tuple[str, str], Tuple[float, str]] = {}
    meaning_asked = _meaning_asked(question)
    pointed = bool(_PAGE_WORDS.search(_norm(question)))
    for page, row, text, st in entries:
        if page == GLOSSARY and not meaning_asked:
            continue                                  # the Glossary answers what a thing is, asked of nothing pointed at, not now
        second = (page, row) in _SECOND
        if second and pointed:
            continue                                  # "Does it pay a dividend?": a page's own question, not a pack row's
        both = q & st
        if not both:
            continue
        s = min(_cover(both, q, weight), _cover(both, st, weight))
        if second and s < 1.0:
            continue                                  # the second source is met only word for word in stems: a pack row's answer speaks of its
                                                      # page, a Glossary alias of its term (held out, near ones there went wrong)
        if s > best.get((page, row), (-1.0, ""))[0]:
            best[(page, row)] = (s, text)
    return sorted(((s, p, r, t) for (p, r), (s, t) in best.items()), key=lambda x: (-x[0], x[1], x[2]))


def _left_over(question: str, page: str, row: str, text: str) -> bool:
    """Whether a word that changes the meaning is left over on either side (the module's note)."""
    q, t = stems(question), stems(text)
    said = stems(_answer_of().get((page, _norm(row)), "")) | stems(row)
    asked_more = _meaning_words(q - t, _caps(question)) - said
    if asked_more:
        return True
    text_more = _meaning_words(t - q, frozenset()) - _COUNT        # the wording adding a measure, a sector, a country ("fiscal deficit and
    return bool(text_more)                                           # interest rates" for "What is India's fiscal deficit?")


def find(question: str) -> Optional[Tuple[str, str]]:
    """(page id, the row's question) for a question asked in other words, or None. Pure apart from the index: tested."""
    ranked = scored(question)
    if not ranked:
        return None
    top = ranked[0]
    second = ranked[1][0] if len(ranked) > 1 else 0.0
    if top[0] >= 1.0 - 1e-9:
        if second >= 1.0 - 1e-9:
            own = [r for r in ranked if r[0] >= 1.0 - 1e-9 and (r[1], r[2]) not in _SECOND]
            if len(own) != 1:
                return None                               # two rows say it word for word: not clear which
            top = own[0]                                  # the asked-as file's own row before a Glossary term or pack row saying the same
    elif top[0] < ACCEPT or top[0] - second < MARGIN:
        return None
    if _left_over(question, top[1], top[2], top[3]):
        return None
    parts = _parts(question)
    if top[0] < 1.0 - 1e-9 and len(parts) > 1 and any(not scored(p) or scored(p)[0][1:3] != top[1:3] or scored(p)[0][0] < ACCEPT for p in parts):
        return None                                       # two things asked: each must reach this row ("... and where should I keep it?")
    return top[1], top[2]


def _parts(question: str) -> List[str]:
    """The parts of a question asking two things (", and why ...", "? How ..."); one part for any other. String work only."""
    q = _norm(question)
    for sep in ("? ", ", and ", ", but ", " and where ", " and how ", " and what ", " and why ", " and when ", " and which "):
        if sep in q:
            head, tail = q.split(sep, 1)
            return [head.rstrip("?") + "?", tail.lstrip(" ,") if sep in ("? ", ", and ", ", but ") else sep.strip()[4:] + " " + tail]
    return [q]


_ADVICE = re.compile(r"\bshould (?:i|we|you)\b|\bis (?:it|now) (?:a )?(?:good|right|wise|the right) time\b|\bworth (?:buying|investing)\b|"
                     r"\b(?:which|what) (?:stock|share|fund|ipo|mf)s? (?:to|should)\b|\b(?:best|top) (?:stocks?|shares?|funds?)\b|\btarget price\b", re.I)
_POINTS = re.compile(r"\b(?:this|these|here|its|their)\b", re.I)          # a question pointing at a page: that page answers it


_TERM_ALONE = re.compile(r"^what (?:is|are|does) (?:a |an |the )?([a-z0-9][a-z0-9 /&'-]{1,60}?)(?: in (?:banking|india|stocks|shares|finance|"
                         r"investing|the stock market|mutual funds))?(?: mean)?\?$", re.I)


def asked_as(question: str) -> str:
    """The row's own question for a general question asked in other words, so it goes out exactly as that question does; a term asked
    alone ("What is a demat account?") keeps the Glossary's meaning as today, and any other question is as it is. Never raises."""
    q = str(question or "")
    try:
        from .cards import define_term, term_of
        from .ladder import _NEXT_ASKED, row_answer
        alone = _TERM_ALONE.match(" ".join(q.split()))
        if define_term(q) is not None or (alone and term_of(alone.group(1)) is not None):
            return q                                  # a term asked alone ("What is NPA in banking?"): the Glossary's meaning, as today
        if _NEXT_ASKED.search(q) or _ADVICE.search(q) or _POINTS.search(q):
            return q                                  # a next date (#2900 o), advice (the advice guard's) or a page pointed at: as today
        got = find(q)
        held = row_answer(q)
        from .ladder import faq_question_of
        if held and (not got or faq_question_of(next((x for x in held if x.startswith("- ")), "")) != got[1]) and not _listed(q, got):
            return q                                  # #2900's own rules reach another held row for this wording: it stands
        if got and any(_norm(x).lower().rstrip("?") == _norm(q).lower().rstrip("?") for x in _parts(got[1])):
            return q                                  # the question is one part of the row, word for word: the part rules answer it
        if got and got[0] != GLOSSARY:
            from .ladder import _faq_rows
            if not _faq_rows(lambda x, r=" ".join(got[1].split()).lower(): " ".join(x.split()).lower() == r):
                return q                              # the row must be one the pack serves
    except Exception:
        return q
    return got[1] if got else q
