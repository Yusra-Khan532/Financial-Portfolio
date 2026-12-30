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
import functools
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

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


# The coordinator (29 Dec 2026, 16:27 IST): close, shut, wind up, go out of business, go under and fold are one word when a fund house,
# broker, company or lender is the subject ("What happens if my fund house closes?"), never "the market closes" or a closing price.
_SHUT = re.compile(r"\b(fund houses?|amcs?|asset management compan(?:y|ies)|brokers?|stockbrokers?|broking firms?|compan(?:y|ies)|banks?|nbfcs?|"
                   r"insurers?|platforms?|apps?) (?:closes|closed|close|shuts|shut|shut down|winds up|wound up|wind up|goes out of business|"
                   r"go out of business|went out of business|goes under|go under|went under|folds|fold|goes bust|go bust|collapses|collapse)\b")


@lru_cache(maxsize=8192)
def stems(text: str) -> FrozenSet[str]:
    """A text's content stems under the table of equal words. Pure."""
    from .ladder import _row_stem
    phrases, equal_of = _equal()
    t = " " + " ".join(_raw_tokens(text)) + " "
    for said, same in phrases:
        t = t.replace(" " + said + " ", " " + same + " ")              # the table's fixed words: string work
    t = _SHUT.sub(r"\1 shuts down", t)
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
_ATTACHED: set = set()                                # (row, wording lowered) of each wording the file attaches to a Glossary term


def glossary_rows(asked: Dict[str, Any]) -> List[Tuple[str, List[str]]]:
    """The asked-as file's "glossary" key ({"<term as the Glossary spells it, or an alias>": ["wording", ...]}, the coordinator, 30 Dec 2026)
    as [("What is <term>?", wordings)]: each wording is that term's, as a row's are its row's. A name the Glossary does not hold is left out."""
    got = asked.get(GLOSSARY) if isinstance(asked, dict) else None
    if not isinstance(got, dict) or not got:
        return []
    from .cards import _gkey, glossary_index
    terms = glossary_index()
    out = []
    for name, wordings in got.items():
        entry = terms.get(_gkey(str(name or "")))
        term = _norm(entry.get("term")) if entry else ""
        if term and isinstance(wordings, list):
            out.append((f"What is {term}?", [_norm(w) for w in wordings if isinstance(w, str) and _norm(w)]))
    return out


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
        if ((page, row) not in _SECOND or (_norm(row).lower(), _norm(text).lower()) in _ATTACHED) and text != row:
            out.setdefault(_norm(text).lower(), (page, row))
    return out


def _listed(question: str, got: Optional[Tuple[str, str]]) -> bool:
    """Whether the asked-as file lists this very question under the row found: its choice stands over another page's row asking the same
    ("What is the difference between an NBFC and a bank?", listed under B49 and a sector page's own question too)."""
    return bool(got) and _listed_wordings().get(_norm(question).lower()) == tuple(got)


def _qualified_only(term: str) -> bool:
    """Whether the Glossary names this term only by an entry with a qualifier ("Short selling (reported)"): cards.qualified_bare."""
    from .cards import _gkey, glossary_index, qualified_bare
    hit = glossary_index().get(_gkey(term))
    return bool(hit) and qualified_bare(term, hit)


def _whole_rows(question: str) -> List[str]:
    """The asked-as file's rows one of whose texts holds every stem the question has."""
    q = stems(question)
    return sorted({row for page, row, text, st in index()[0] if (page, row) not in _SECOND and q and q <= st})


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


_MEANING_ASKED = re.compile(r"^(?:what(?:'s| is| are)\b|what does\b.{1,80}\bmean\b|meaning of\b|"
                            r"what (?:does|do) (?:an? |the )?[a-z][\w/&-]{0,30}(?: [a-z][\w/&-]{0,30}){0,3} (?:tell (?:you|me|us)|show|indicate|measure|signify)\s{0,3}\??$)",
                            re.I)   # "what does ebitda tell you" asks its meaning (30 Dec 2026, point 6)
_OWN_ITS = re.compile(r"\b(?:an?|any|every|each|some)\s[a-z]{2,30}\b[^?]{0,60}?\b(?:its|their)\b", re.I)   # "a company ... its shares"
_POINTED = re.compile(r"\b(?:my|our|this|these|its|their|now|today|latest|right now|at present)\b|\b(?:the|this|that) [a-z]+'s\b", re.I)


def _meaning_asked(question: str) -> bool:
    """Whether a question asks what a thing is, of nothing pointed at and not as of now: the Glossary source's questions."""
    q = _norm(question)
    pointed = _POINTED.search(_OWN_ITS.sub(" ", q))   # "its" of a thing the question itself names points at nothing (point 7)
    return bool(_MEANING_ASKED.search(q)) and not pointed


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
        if page == GLOSSARY:
            continue                                  # a term's wordings join its Glossary row, after the second source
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
    _ATTACHED.clear()
    for row, wordings in glossary_rows(asked):            # taken as written, exact or by meaning, as a row's wordings are
        for text in wordings:
            st = stems(text)
            if st:
                _ATTACHED.add((_norm(row).lower(), text.lower()))
                entries.append((GLOSSARY, row, text, st))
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
        attached = page == GLOSSARY and (_norm(row).lower(), text.lower()) in _ATTACHED   # a wording the file attaches: a row's wording
        if page == GLOSSARY and not meaning_asked and not attached:
            continue                                  # the Glossary answers what a thing is, asked of nothing pointed at, not now
        second = (page, row) in _SECOND and not attached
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


_TIME_ASKED = re.compile(r"\b(?:last|this|next) (?:week|month|quarter|year)\b|\btoday\b|\byesterday\b|\bright now\b|\bthese days\b", re.I)
_COUNTED = re.compile(r"\bhow many ((?:[a-z][a-z-]{1,30} ){0,2}?[a-z][a-z-]{1,30}?s)\b", re.I)   # the plural thing a count asks of


@functools.lru_cache(maxsize=1)
def _wordings_by_row() -> Dict[Tuple[str, str], Tuple[str, ...]]:
    """(page, row) -> the asked-as file's own wordings of that row."""
    try:
        data = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    out = {(page, _norm(row)): tuple(ws) for page, rows in data.items() if page != GLOSSARY for row, ws in rows.items()}
    for row, ws in glossary_rows(data):
        out[(GLOSSARY, _norm(row))] = tuple(ws)
    return out


def _row_listed(page: str, row: str) -> Tuple[str, ...]:
    return _wordings_by_row().get((page, _norm(row)), ())


# what a question is about when it names a kind of investment: a question on one kind is never a row on another ("can i lose more than i
# invest in options" is not "Can I lose all my money in shares?", whose answer only mentions options; the coordinator, 30 Dec 2026, point 1)
_INSTRUMENTS = (("share", "shares", "stock", "stocks", "equity", "equities"), ("option", "options"), ("future", "futures"),
                ("bond", "bonds", "debenture", "debentures", "g-sec", "g-secs"), ("fund", "funds", "mf", "etf", "etfs"),
                ("gold",), ("silver",), ("crypto", "bitcoin", "cryptocurrency"), ("fd", "fds", "deposit", "deposits"), ("ppf",), ("nps",),
                ("reit", "reits", "invit", "invits"), ("ipo", "ipos"))


def _kinds(text: str) -> FrozenSet[int]:
    words = set(re.findall(r"[a-z][a-z-]*", str(text or "").lower()))
    return frozenset(i for i, names in enumerate(_INSTRUMENTS) if words & set(names))


def other_kind(question: str, row: str) -> bool:
    """Whether the question and the row's own question each name a kind of investment the other does not. Pure: tested."""
    q, r = _kinds(question), _kinds(row)
    return bool(q - r) and bool(r - q)


_SMALL_AMOUNT = re.compile(r"\b(?:small|little|low|tiny|any) (?:amount|sum|money|budget)\b|\bhow much (?:money )?(?:do i need|is needed)\b", re.I)
_MONEY_GIVEN = re.compile(r"(?:\u20b9|\brs\.?|\binr)\s{0,2}\d|\b\d[\d,.]{0,9}\s{0,2}(?:k|rupees?|lakhs?|thousand|hundred|crores?)\b", re.I)
_AMOUNT_WORD = re.compile(r"^(?:\d[\d,.]{0,9}k?|rupee|rupees|rs|inr|lakh|lakhs|thousand|hundred|crore|crores)$")


def _harmless(question: str, row: str, left: FrozenSet[str]) -> FrozenSet[str]:
    """The left-over words that change nothing (the coordinator, 30 Dec 2026, 12:09 IST, point 2): an amount of money where the row asks of a
    small amount ("how do i start investing with 500 rupees a month" and "How do I start investing with a small amount?")."""
    if _SMALL_AMOUNT.search(row) and _MONEY_GIVEN.search(question) and _amount_of(question) < SMALL_SUM:
        left = frozenset(w for w in left if not _AMOUNT_WORD.match(w))
    return left


SMALL_SUM = 10_000       # the coordinator (30 Dec 2026, 14:08 IST, 1): only a small sum is "a small amount"; "5 crore rupees" is left over
_SUM = re.compile(r"(?:\u20b9|\brs\.?|\binr)?\s{0,2}(\d[\d,]{0,12}(?:\.\d{1,2})?)\s{0,2}(k|thousand|hundred|lakhs?|l|crores?|cr)?\b", re.I)
_TIMES = {"k": 1e3, "thousand": 1e3, "hundred": 1e2, "lakh": 1e5, "lakhs": 1e5, "l": 1e5, "crore": 1e7, "crores": 1e7, "cr": 1e7}


def big_for_small(question: str, row: str) -> bool:
    """A sum of SMALL_SUM or more asked of a row on a small amount: never that row, on any path (the coordinator, 30 Dec 2026, 16:33 IST, b)."""
    return bool(_SMALL_ONLY.search(row or "") and _MONEY_GIVEN.search(question or "") and SMALL_SUM <= _amount_of(question) < float("inf"))


_SMALL_ONLY = re.compile(r"\b(?:small|little|low|tiny) (?:amount|sum|money|budget)\b", re.I)   # never "how much do I need ... 2 crore"


def _amount_of(question: str) -> float:
    """The largest sum of money the question gives, in rupees; infinity when none can be read. Pure: tested."""
    got = []
    for m in _SUM.finditer(str(question or "")[:300]):
        try:
            v = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        got.append(v * _TIMES.get((m.group(2) or "").lower(), 1))
    return max(got) if got else float("inf")


def _list_mates(question: str, row: str, added: FrozenSet[str]) -> FrozenSet[str]:
    """The words a row adds that are only the other items of its own list, one item of which is asked ("do i have to pay tax on dividends"
    and "How are dividends, interest and F&O profits taxed?": interest and F&O profits are the list's other items): taken away (point 2)."""
    items = [x for x in re.split(r",\s{0,2}(?:and\s|or\s)?|\s(?:and|or)\s", re.sub(r"\?$", "", row)) if x.strip()]
    if len(items) < 3:
        return added
    q = stems(question)
    hit = [i for i, x in enumerate(items) if stems(x) & q - _LIST_FRAME]
    if not hit:
        return added
    mates = frozenset().union(*(stems(x) for i, x in enumerate(items) if i not in hit)) - q
    return frozenset(w for w in added if w not in mates)


_LIST_FRAME = frozenset({"how", "are", "is", "what", "the", "a", "an", "of", "do", "does", "tax", "taxed"})


_IT_ROW = re.compile(r"\bIT\b")
_IT_ASKED = re.compile(r"\bIT\b|\b(?:it|tech) (?:compan\w{0,4}|sector|services|stocks?|shares?|firms?|industry)\b|\binformation technology\b"
                       r"|\bsoftware\b|\binfosys\b|\btcs\b|\bwipro\b", re.I)


def _left_over(question: str, page: str, row: str, text: str) -> bool:
    """Whether a word that changes the meaning is left over on either side (the module's note)."""
    if other_kind(question, row) and other_kind(question, text):
        return True                                   # another kind of investment asked than the row's (point 1)
    q, t = stems(question), stems(text)
    said = stems(_answer_of().get((page, _norm(row)), "")) | stems(row)
    asked_more = _harmless(question, row, _meaning_words(q - t, _caps(question)) - said)
    if asked_more:
        return True
    own = _norm(question).lower().rstrip("?") in {_norm(w).lower().rstrip("?") for w in [row, *_row_listed(page, row)]}
    when = None if own else _TIME_ASKED.search(question)   # a wording the row lists is its own ("IPO GMP today meaning")
    if when and when.group(0).lower() not in (text + " " + row).lower():
        return True                                   # "What did inflation do last month?": a period asked that the row is not about
    counted = _COUNTED.search(question)
    if counted and not own and not stems(counted.group(1).split()[-1]) <= (t | stems(row)):
        return True                                   # "How many fund houses?" is not "How many folios?": the thing counted must be the row's
    if _IT_ROW.search(row) and not _IT_ASKED.search(question):
        return True                                   # "What does a weak rupee do to IT companies?" is not "how does a weak rupee affect me":
                                                      # the sector IT, written in capitals, is never the pronoun the word table drops
    text_more = _list_mates(question, row, _meaning_words(t - q, frozenset()) - _COUNT)   # the wording adding a measure, a sector, a country
    return bool(text_more)                                           # ("fiscal deficit and interest rates" for "What is India's fiscal deficit?")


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
            if len(own) > 1:                              # rows told apart only by what is asked of the same thing: "why do companies skip
                asked = _asks_by(question)                # dividends" is the why row, "Can a company skip a dividend?" the can row (the
                same = [r for r in own if asked and _asks_by(r[3]) == asked]   # coordinator, 30 Dec 2026)
                own = same if len(same) == 1 else own
            if len(own) != 1:
                return None                               # two rows say it word for word: not clear which
            top = own[0]                                  # the asked-as file's own row before a Glossary term or pack row saying the same
    elif top[0] < ACCEPT or top[0] - second < MARGIN:
        return None
    if _left_over(question, top[1], top[2], top[3]):
        return None
    if top[0] < 1.0 - 1e-9 and _carried_elsewhere(question, top, ranked):
        return None
    parts = _parts(question)
    if top[0] < 1.0 - 1e-9 and len(parts) > 1 and any(not scored(p) or scored(p)[0][1:3] != top[1:3] or scored(p)[0][0] < ACCEPT for p in parts):
        return None                                       # two things asked: each must reach this row ("... and where should I keep it?")
    if top[0] < 1.0 - 1e-9 and _opposite(question, top[1], top[2]):
        return None                                       # the row says the other direction ("list below" is never "open far above")
    if big_for_small(question, top[2]):
        return None                                       # "5 crore rupees" is never the small-amount row, word for word or not
    if top[0] < 1.0 - 1e-9 and HEADS_ON and top[1] != GLOSSARY and _head_missing(question, top[1], top[2]) & _products():
        return None                                       # a product asked must be in the row ("loan" is never "IPO"; the coordinator, 14:10 IST:
                                                          # all asked words cost 157 right rows for 5 wrong held out, so products only)
    return top[1], top[2]


NEAR_OFFERED = 0.80                      # the honest reply's follow-ups: held Learn rows this near or nearer (the coordinator, 30 Dec 2026, point 2)


_SHARE_FUND = re.compile(r"\b(?:small|mid|large|multi|flexi)[ -]?caps?\b|\b(?:equity|index|elss|sectoral|thematic) funds?\b", re.I)


def _offer_kinds(text: str) -> FrozenSet[int]:
    """_kinds, with a fund of shares (small-cap, index, ELSS ...) both a fund and shares: "How long should money stay in shares?" is near
    "how long should i stay invested in small cap funds" (the coordinator's own example, point 2)."""
    k = _kinds(text)
    return k | {0} if _SHARE_FUND.search(str(text or "")) else k


def near_offered(question: str, rows: Sequence[Any], served: Any = None, n: int = 3) -> List[str]:
    """The follow-ups of "FinLit doesn't hold an answer to this question.": the two or three nearest held Learn rows of the meaning search at
    NEAR_OFFERED or more, each its own question as printed; never one of the opposite direction, of another kind of investment, or naming a
    company or country the question does not ("How long should money stay in shares?" for "how long should i stay invested in small cap
    funds"). Fewer than two: none. Offered, never presented as the answer. `served(row)` says whether the Learn pack serves the row. Pure."""
    from .ladder import _asked_direction
    q = str(question or "")
    asked = stems(q)
    names = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z&-]{1,30}", _norm(q))}
    out: List[str] = []
    for r in rows or []:
        if len(out) >= n or r[3] < NEAR_OFFERED:
            break
        row = " ".join(str(r[2]).split())
        if r[0] == "glossary" or not row.endswith("?") or row in out or (served is not None and not served(row)):
            continue
        if _offer_kinds(q) - _offer_kinds(row) and _offer_kinds(row) - _offer_kinds(q) or _asked_direction(q, row) is False:
            continue
        words = re.findall(r"[A-Za-z][A-Za-z&-]{1,30}", row)
        named = {w.lower() for i, w in enumerate(words) if i > 0 and w[:1].isupper() and not w.isupper()} - names
        if named or ((stems(row) - asked) & _COUNTRY):
            continue                      # a company or a country the question does not name
        out.append(row)
    return out if len(out) >= 2 else []


def _opposite(question: str, page: str, row: str) -> bool:
    """With the explained answers on: the row's question and its answer's first sentence say only the opposite of a direction the question
    asks (above/below, rise/fall, gain/lose, high/low, buy/sell, up/down; the coordinator, 30 Dec 2026, on every path that takes a row)."""
    from .ladder import _asked_direction, branch_rules
    if not branch_rules():
        return False
    answer = (_answer_of().get((page, _norm(row))) or "") if page != GLOSSARY and not page.startswith(GLOSSARY + ":") else ""
    first = re.split(r"(?<=[.!?]) ", str(answer) + " ", maxsplit=1)[0]
    return _asked_direction(question, f"{row} {first}") is False


_TRADE_SIDE = re.compile(r"\b(?:options?|calls?|puts?|futures?|f&o|derivatives?|short|position|premium|covered)\b", re.I)


def _side_other(question: str, page: str, row: str) -> bool:
    """The row's question and its answer's first sentence are of the other side of a trade only (ladder.side_opposite)."""
    from .ladder import branch_rules, side_opposite
    if not branch_rules() or not _TRADE_SIDE.search(question):
        return False                                  # the side of a position: an option, a future or a short (never an order not filled)
    answer = (_answer_of().get((page, _norm(row))) or "") if page != GLOSSARY and not page.startswith(GLOSSARY + ":") else ""
    return side_opposite(question, f"{row} {re.split(r'(?<=[.!?]) ', str(answer) + ' ', maxsplit=1)[0]}")


_ASKS_BY = re.compile(r"^\s{0,3}(why|how|what|when|where|which|who|can|could|is|are|does|do|should|will)\b", re.I)


def _asks_by(text: str) -> str:
    """The word a question asks by ("why", "can", "how" ...), or ""; "does" and "do" are one. String work only."""
    m = _ASKS_BY.match(_norm(text))
    return {"does": "do", "are": "is", "could": "can"}.get(m.group(1).lower(), m.group(1).lower()) if m else ""


RARE_ROWS = 5          # a stem held by at most this many rows' own questions names a thing asked ("monsoon": 3 of about 2,500 rows)


@lru_cache(maxsize=1)
def _rows_naming() -> Dict[str, int]:
    """{stem: how many rows' own questions hold it}, over the words index's rows."""
    out: Dict[str, int] = {}
    for page, row in {(p, r) for p, r, _t, _st in index()[0]}:
        for w in stems(row):
            out[w] = out.get(w, 0) + 1
    return out


def _carried_elsewhere(question: str, top: Tuple[float, str, str, str], ranked: Sequence[Tuple[float, str, str, str]]) -> bool:
    """Whether a word of the question that the top row leaves unsaid (its question, the wording matched and its answer) is the very word
    another ranked row carries in its own question or wording: a row that doesn't carry the asked thing ("monsoon") never leads over one
    that does (the coordinator, 30 Dec 2026: "which sector depends most on the monsoon"). Pure apart from the index: tested."""
    left = stems(question) - _row_said(top[1], top[2]) - stems(top[3]) - stems(" ".join(_GENERIC))
    left = frozenset(w for w in left if _rows_naming().get(w, 0) <= RARE_ROWS)    # a word few rows' questions hold names a thing; "good",
    if not left:                                                                     # "invest" are said by many rows and name none
        return False
    return any(left & stems(r[2] + " " + r[3]) for r in ranked[1:] if (r[1], r[2]) != (top[1], top[2]))


_ROW_NOT_FIRST = re.compile(r"\d|\b(?:how much|how many|now|today|currently|current|latest|right now|at present|this (?:week|month|quarter|year))\b|^(?:which|should)\b", re.I)


def row_first(question: str) -> bool:
    """The coordinator (30 Dec 2026): a held row's own question, or a wording the asked-as file lists under it, is answered by that row before
    the Glossary's designed answer, two meanings side by side or a calculator's made-up example. Not when a figure, a date or "now" is asked,
    nor for "which ...?" and "should ...?", nor for advice; and a plain "What is X?" with a Glossary term keeps the term's meaning unless the
    row's own question is that very question. A cost, a rate or a return of one's own ("my portfolio's XIRR, given these dated cash flows",
    "the true interest rate on a no-cost EMI") keeps the calculator's worked result first; two things compared keep both meanings unless the
    row's first sentence, or its first two within 45 words, names both. Pure apart from the index and the pack: tested."""
    from . import advice
    q = " ".join(str(question or "").split())
    if not q or _ROW_NOT_FIRST.search(q) or _CALC_ASKED.search(q) or advice.advice_intent(q):   # a calculation of one's own: the worked result
        return False
    got = find(q)
    if not got or got[0] == GLOSSARY or got[0].startswith(GLOSSARY + ":"):
        return False
    own = _norm(got[1]).lower().rstrip("?") == _norm(q).lower().rstrip("?")
    m = _TERM_ALONE.match(re.sub(r"\s+of (?:a|an|the) [a-z]{2,20}\?$", "?", q))
    if m and not own:
        from .cards import term_of
        if term_of(m.group(1)) is not None:
            return False
    if not own and not _listed(q, got):
        return False
    from .ladder import _faq_rows
    rows = _faq_rows(lambda x, r=" ".join(got[1].split()).lower(): " ".join(x.split()).lower() == r)
    return bool(rows) and _says_both(q, rows[0][4])


_CALC_ASKED = re.compile(r"\b(?:true|actual|effective|real) (?:interest |yearly |annual )?(?:rate|cost|return|yield)\b|"
                         r"\b(?:my|our) (?:[a-z']{2,20} ){0,3}(?:xirr|cagr|irr|returns?|rate|cost|emi|yield)\b|\bgiven (?:these|this|my|the)\b", re.I)


def _says_both(question: str, answer: str) -> bool:
    """For two things compared ("X, and how is it different from Y?"), whether the row's first sentence, the line one its reply shows, names
    both, by a term's name or a name in its brackets (the coordinator, 30 Dec 2026: else the two meanings stay). Anything else: True."""
    from . import cards
    from .answergeneral import _sentences
    pair = cards.two_terms(question) or ()
    if len(pair) < 2:
        return True
    first = " ".join((_sentences(str(answer or "")) or [""])[0].lower().split())

    def names(term: str) -> List[str]:
        head, _, inside = term.lower().partition(" (")
        return [head.strip()] + [n.strip() for n in inside.rstrip(")").split(",") if n.strip()]
    return all(any(n and n in first for n in names(str(t.get("term") or ""))) for t in pair)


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
_ROW_ASKS_SHOULD = re.compile(r"\b(?:should|worth|good time|right time)\b", re.I)
_POINTS = re.compile(r"\b(?:this|these|here)\b", re.I)
_POINTS_ITS = re.compile(r"\b(?:its|their)\b", re.I)             # words keep "its"/"their" as pointing; the meaning search's row does not:
                                                                    # "Why do companies split their shares?" names its own subject          # a question pointing at a page: that page answers it


_TERM_ALONE = re.compile(r"^what (?:is|are|does) (?:a |an |the )?([a-z0-9][a-z0-9 /&'-]{1,60}?)(?: in (?:banking|india|stocks|shares|finance|"
                         r"investing|the stock market|mutual funds))?(?: mean)?\?$", re.I)


def asked_as(question: str, found: Optional[Tuple[str, str]] = None, rows: Sequence[Tuple[str, str, str, float]] = (),
             last_try: bool = False) -> str:
    """The row's own question for a general question asked in other words, so it goes out exactly as that question does; a term asked
    alone ("What is a demat account?") keeps the Glossary's meaning as today, and any other question is as it is. Never raises."""
    q = str(question or "")
    try:
        from .cards import define_term, term_of
        from .ladder import _NEXT_ASKED, row_answer
        bare_q = _MEANING_TAIL.sub("", _norm(q)).strip()
        if bare_q and bare_q != _norm(q) and not bare_q.endswith("?"):
            bare_q += "?"
        asked_term = _TERM_ALONE.match(" ".join(q.split()))
        alone = asked_term if asked_term and term_of(asked_term.group(1)) is not None else None
        if bare_q != _norm(q) and find(q) is None and (define_term(bare_q) is not None or (
                _TERM_ALONE.match(bare_q) and term_of(_TERM_ALONE.match(bare_q).group(1)) is not None)):
            return bare_q                             # "What is a rights issue in simple words?": the term's meaning (the coordinator, 19:35)
        if define_term(q) is not None or alone:
            more = None if alone else (found if found is not None else find(q))   # more than the term asked ("What is GMP in an IPO?", "How is the P/E ratio calculated?"):
            if more and not more[0].startswith(GLOSSARY) and more not in _SECOND:   # a Learn row of its own words answers it (19:35 IST)
                return more[1]
            return q                                  # a term asked alone ("What is NPA in banking?"): the Glossary's meaning, as today
        if asked_term and _qualified_only(asked_term.group(1)):
            whole = _whole_rows(q)
            return whole[0] if len(whole) == 1 else q  # "What is short selling?": the one row that holds the term (the coordinator, 16:27)
        from .ladder import economy_docs
        sure = (found is not None and bool(rows) and rows[0][3] >= MEANING_SURE and _norm(rows[0][2]) == _norm(found[1])
                and not _asked_left(q, found[0], found[1]))
        listed = found is None and _listed(q, find(q))  # the asked-as file lists this very wording under its row: that choice stands over an
                                                        # economy page, "its" and the advice guard (the coordinator, 30 Dec 2026: BHB-028,
                                                        # BHB-031, BCO-042); "Should I buy X?" is listed under no row and keeps the advice line
        if economy_docs(q) and not last_try and not sure and not listed:
            return q                                  # an economy page answers it (MFD-23, the income tax page's rates): as today; a row the
                                                      # meaning search is sure of, with nothing asked left over, is served (30 Dec 2026, point 2:
                                                      # "do i pay tax if my shares are in loss" is "Is tax due on shares sold at a loss?")
        if _NEXT_ASKED.search(q) or _POINTS.search(q) or (found is None and _POINTS_ITS.search(q) and not listed):
            return q                                  # a next date (#2900 o) or a page pointed at: as today
        got = found if found is not None else find(q)   # found: the meaning search's row (meaning_pick), held to the same gates
        if got and big_for_small(q, got[1]):
            return q                                  # a big sum is never the small-amount row (b)
        asks = " ".join(p for p in _parts(q) if not _why_it_matters(p))   # "why should I care" asks the entry's own why, not advice
        compared = bool(got and compare_sides(q) and _COMPARES.search(got[1]))   # "is X better than Y": the comparison, never which (point 3)
        if _ADVICE.search(asks) and not (got and _ROW_ASKS_SHOULD.search(got[1])) and not _HOW_COUNT.match(" ".join(q.split())) \
                and not listed and not compared:
            return q                                  # advice (the advice guard's), unless the row itself asks it ("How long should money
                                                      # stay in shares?": its answer describes, batch 20 BHA-004)
        if (got and _MEANING_NOW.search(q) and not _MEANING_NOW.search(got[1]) and not _listed(q, got) and not _meaning_asked(q)
                and _norm(_MEANING_NOW.sub(" ", q)).lower().rstrip("?") != _norm(got[1]).lower().rstrip("?")):
            return q                                  # "What is inflation now?": the held level first, never a general row (19:35 IST)
        held = row_answer(q)
        from .ladder import faq_question_of
        held_q = faq_question_of(next((x for x in held if x.startswith("- ")), "")) if held else None
        if held and found is not None and rows and _meaning_clear_of(held_q, rows):
            held = []                                 # the meaning search's row is clearly nearer than the row #2900's rules reach ("Why do
                                                      # share prices fall after a dividend?": not "... on bad news", the coordinator, 19:35)
        if held and got and held_q and held_q != got[1] and HEADS_ON and not _question_lacks(q, got[1]) and _question_lacks(q, held_q):
            held = []                                 # the found row's question holds every word asked and the held row's does not: "why do
                                                      # share prices fall after good results" is not "... on bad news" (the coordinator, B1)
        if held and (not got or held_q != got[1]) and not _listed(q, got) and not last_try:
            return q                                  # #2900's own rules reach another held row for this wording: it stands
        if got and any(_norm(x).lower().rstrip("?") == _norm(q).lower().rstrip("?") for x in _parts(got[1])):
            return q                                  # the question is one part of the row, word for word: the part rules answer it
        if got and got[0] != GLOSSARY and not got[0].startswith(GLOSSARY + ":"):
            from .ladder import _asked_direction, _faq_rows, branch_rules
            served = _faq_rows(lambda x, r=" ".join(got[1].split()).lower(): " ".join(x.split()).lower() == r)
            if not served:
                return q                              # the row must be one the pack serves
            if branch_rules() and _asked_direction(q, got[1] + " " + re.split(r"(?<=[.!?])\s", served[0][4] + " ", maxsplit=1)[0]) is False:
                return q                              # the row's answer says the other direction ("helps" for "hurt"; 30 Dec 2026, point 4)
        if got and (got[0] == GLOSSARY or got[0].startswith(GLOSSARY + ":")):
            from .cards import term_of as _term
            from .ladder import _asked_direction, branch_rules
            row_q = got[1]
            entry = _term(row_q[8:-1] if row_q.startswith("What is ") and row_q.endswith("?") else row_q)
            if branch_rules() and entry and _asked_direction(q, got[1] + " " + str(entry.get("meaning") or "")) is False:
                return q                              # an attached wording, too: the meaning says the other direction (point 4)
            from .cards import listed_inside
            word = re.match(r"^\s{0,3}what (?:is|are) (?:an? |the )?([a-z][a-z0-9 &.-]{0,40}?)\s{0,3}\??$", q, re.I)
            if entry and word and listed_inside(word.group(1), entry):
                from .cards import _row_asking
                return _row_asking(word.group(1)) or q     # "STT" is listed inside Trading charges: the Learn row on STT leads (point C)
    except Exception:
        return q
    return got[1] if got else q


# The coordinator (29 Dec 2026, 17:01 IST): a nearest row whose own question has another verb or event ("locked in" for an IPO refund,
# "missed" for a SIP when the market falls) is not the answer: every word the question asks must be in the row's question, its wordings or
# its first sentence; and a row asking under a condition the question does not ("... fall after good results") is not it either.
_GENERIC = frozenset("""long much many take takes taking happen happens happened mean means work works way thing things get make need know
people india indian time often usually really actually exactly""".split())
_CONDITION = re.compile(r"\b(?:after|if|before|during|once|while)\b([^?,]{1,80})", re.I)


@lru_cache(maxsize=4096)
def _row_wordings(row: str) -> FrozenSet[str]:
    out: set = set()
    for page, r, text, st in index()[0]:
        if _norm(r).lower() == _norm(row).lower():
            out |= st
    return frozenset(out)


LEAD_FLOOR = 0.84      # the coordinator (29 Dec 2026, A): set on the 405 spent questions and the 32 after them: under it, of the leads the older
                       # rules took from a row the meaning index holds, 21 were wrong and one right (T+1 at 0.79); above it right leads begin


@functools.lru_cache(maxsize=1)
def _concept_pages() -> Dict[str, str]:
    """The Learn page's last path part -> its concept id (the meaning index's page)."""
    out: Dict[str, str] = {}
    for f in sorted((DATA / "concepts").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        slug = str(d.get("path") or "").rstrip("/").split("/")[-1]
        if slug and d.get("doc_id"):
            out[slug] = str(d["doc_id"])
    return out


_DATED_FIGURE = re.compile(r"\d[\d.,]*\s?(?:%|per\scent|crore|lakh|billion|million|bps?)(?!\w).{0,80}?\b(?:(?:January|February|March|April|May|June|July|"
                           r"August|September|October|November|December)\s20\d\d|20\d\d-\d\d)\b")


def lead_judged(lead: Dict[str, Any], indexed: Set[str]) -> Optional[Tuple[str, str]]:
    """What the meaning search judges a lead by: ("row", its question) for a Learn FAQ the index holds, ("page", the concept id) for a line of a
    concept page; None for anything else (a data card, an economy or sector page, a held figure, a Glossary meaning, a tool page). Pure."""
    kind, source, doc = str(lead.get("kind") or ""), str(lead.get("source") or ""), str(lead.get("doc") or "")
    if not source.startswith("FinLit Learn:"):
        return None
    said = str(lead.get("text") or "")
    if _DATED_FIGURE.search(said):
        return None                                   # a held figure ("India's CPI inflation was 6.17% ...", "Silver fell about 17% in November 2026")
    parts = [x.strip() for x in source.split("›")]
    if kind == "faq" and len(parts) > 2 and parts[-1].endswith("?"):
        if _norm(parts[-1]).lower() in indexed:
            return ("row", parts[-1])
        return ("text", parts[-1])                    # an industry or economy page's FAQ: its own question, scored by the same model
    if kind in ("fact", "formula") and doc in _concept_pages():
        return ("page", _concept_pages()[doc])
    return None


def own_page_asked(question: str, lead: Dict[str, Any]) -> bool:
    """The question names the lead's own page ("How is the auto sector doing?" and the Automobile page): that page's answer, never judged."""
    title = str(lead.get("source") or "")[len("FinLit Learn:"):].split("›")[0]
    own = stems(title) - stems(_GENERIC_TITLE)
    return bool(own & stems(question))


_GENERIC_TITLE = "india indian and the of in what how why companies company industry sector sectors market markets"


def lead_score(judged: Tuple[str, str], rows: Sequence[Tuple[str, str, str, float]]) -> float:
    """The lead's score by meaning: its row's, or the best of its page's rows; under the last row's when it is not among them. Pure: tested."""
    how, what = judged
    hit = [r[3] for r in rows if (how == "row" and _norm(r[2]).lower() == _norm(what).lower()) or (how == "page" and r[1] == what)]
    return max(hit) if hit else (rows[-1][3] - 0.001 if rows else 1.0)


def event_unasked(question: str, row: str, lead_text: str) -> bool:
    """Whether a nearest row leaves a word the question asks unsaid, or asks under a condition the question does not. Pure apart from the
    index: tested."""
    question = _parts(question)[0]                    # two things asked: the row answers the first; the second-part rules take the rest
    q = stems(question) - stems(" ".join(_GENERIC))
    first = re.split(r"(?<=[.!?])\s+", re.sub(r"^\*\*[^*]{1,300}\*\*\s*", "", str(lead_text or "")).strip(), maxsplit=1)[0]
    held = stems(row) | _row_wordings(row) | stems(first)
    return bool(q - held) or condition_unasked(question, row)


def condition_unasked(question: str, row: str) -> bool:
    """Whether a row asks under a condition ("after good results", "if the broker shuts down") whose words the question never says."""
    m = _CONDITION.search(_norm(row))
    return bool(m and stems(m.group(1)) - stems(question))



# ------------------------------------------------------------------------------------------------ the meaning search (#2925), after the words
# The coordinator (29 Dec 2026, 16:51 and 17:01 IST, point 1): when word matching takes no row, meaning.nearest's best row is taken at a score of
# MEANING_SCORE or more and MEANING_GAP above the next row of another meaning, and only if the left-over check passes both ways. A Glossary row
# ("What is <term>?") counts only for a question of meaning, and only when what the question has beyond the term is a setting the entry's own
# meaning, aliases or category carry ("in an IPO", "on a balance sheet"); a company, year or number left over refuses. Measured on the
# asked-as file's wordings, each without itself, and on the test files' questions (see the PR).
MEANING_SCORE = 0.86
MEANING_SURE = 0.90                                # at or above: only a country, figure, "not", name or now refuses (19:35 IST)
MEANING_GAP = 0.04                                # 0.02 took 29 wrong rows of 1,571 held-out wordings; 0.04 takes 12 of 1,501


def _entry_said(row: str) -> Tuple[FrozenSet[str], Optional[Dict[str, Any]]]:
    from .cards import term_of
    term = re.sub(r"^What is (.+)\?$", r"\1", _norm(row))
    entry = term_of(term)
    if not entry:
        return frozenset(), None
    words = " ".join([str(entry.get(k) or "") for k in ("term", "topic", "meaning", "why", "how")] + [str(a) for a in entry.get("aliases") or []])
    return stems(words), entry


_HINGLISH = re.compile(r"\b(?:kya|hai|hain|hota|hoti|hote|kaise|kitna|kitni|kaun|kab|kyun|kyon|mein|matlab|batao|samjhao)\b", re.I)


@functools.lru_cache(maxsize=1)
def _known_words() -> FrozenSet[str]:
    """Every word of FinLit's own questions (the asked-as file, the pack's FAQ, the Glossary): the words the meaning search was built on."""
    from . import meaning
    words: Set[str] = set()
    for _kind, _page, _row, text in meaning.index_texts():
        words.update(re.findall(r"[a-z]{2,40}", text.lower()))
    return frozenset(words)


def _meaning_unseen(question: str) -> bool:
    """A word FinLit's questions never use ("stablecoin kya hota hai": kya, hota, hai): the nearest meaning is then a guess; words stand."""
    if _HINGLISH.search(str(question or "")):
        return True                                   # asked in Hinglish: the model reads English only; the file's own wordings match by words
    known = _known_words()
    return bool(known) and any(w not in known for w in re.findall(r"[a-z]{2,40}", str(question or "").lower()))


_MEANING_NOW = re.compile(r"\b(?:now|today|currently|current|latest|this (?:week|month|year|quarter)|last (?:week|month|quarter)|at)\s*\??$|"
                          r"\b(?:now|today|currently|latest|last month|this month)\b", re.I)
_MEANING_MINE = re.compile(r"\bmy (?:\w+ ){0,3}(?:doing|performing|worth|value|returns?|holdings?|portfolio)\b|\bhow (?:are|is) my\b", re.I)
_MEANING_JUDGE = re.compile(r"\bshould (?:i|we|you|beginners?)\b|\bworth (?:buying|investing)\b|\bbest\b|\bgood time\b", re.I)
_MEANING_TAIL = re.compile(r",?\s*(?:with an? (?:worked |simple )?example|in (?:simple|plain|easy) (?:words|terms|language)|explained simply|simply)\s*(?=\?|$)", re.I)   # a judgement asked: never a general row's answer


_STOP_NAME = frozenset("a an the of and or in on to for".split())


def meaning_pick(question: str, rows: Sequence[Tuple[str, str, str, float]], same=None) -> Optional[Tuple[str, str]]:
    """(page, row question) from the meaning search's rows [(kind, page, row question, score)], best first, or None. `same(a, b)`: whether
    two rows are one question in two kinds (meaning.same_meaning). Pure apart from the indexes: tested."""
    return meaning_why(question, rows, same)[0]


BOTH_FIT, BOTH_BELOW = 0.93, 0.06        # two rows of one page at 0.93 or more, the next could-answer row at least 0.06 below the second (the coordinator,
                                         # 30 Dec 2026: "why does gold go up when the market falls", 0.952 and 0.939 on B58, then 0.818)


def _both_fit(q: str, top: Any, nxt: Any, rows: Sequence[Any], same: Any = None) -> bool:
    if top[0] == "glossary" or nxt[0] == "glossary" or top[1] != nxt[1] or nxt[3] < BOTH_FIT:
        return False
    if not _asks_by(q) or _asks_by(q) != _asks_by(top[2]):
        return False                      # the nearer row asks as the question does (a why row for a why); measured: without it wrong rows grow
    third = next((r for r in rows if r is not top and r is not nxt and not (same and same(top, r)) and not (same and same(nxt, r))
                  and _could_answer(q, r)), None)
    return third is None or nxt[3] - third[3] >= BOTH_BELOW


LOW_FLOOR = 0.78         # under MEANING_SCORE, a row is taken only when part A holds for it and the next other row is well behind (measured)
LOW_GAP = 0.03


def _low_ok(q: str, rows: Sequence[Tuple[str, str, str, float]], same=None) -> bool:
    """A top row under MEANING_SCORE that may still be taken (the coordinator, 30 Dec 2026, 15:41 IST, 5): every content word asked is in its
    question, wordings or first sentence (a Glossary term: its own name or an alias stands in the question), and the next other row is
    LOW_GAP or more behind or fails the same test; every later refusal still applies. Pure apart from the indexes."""
    top = rows[0]
    if top[0] == "glossary":
        from .cards import term_of
        entry = term_of(top[2][8:-1] if top[2].startswith("What is ") and top[2].endswith("?") else top[2])
        names = [str((entry or {}).get("term") or "")] + [str(a) for a in (entry or {}).get("aliases") or []]
        ql = " " + " ".join(re.findall(r"[a-z0-9]+", q.lower())) + " "
        if not entry or not any(n and " " + " ".join(re.findall(r"[a-z0-9]+", re.sub(r"\s*\([^()]*\)", "", n).lower())) + " " in ql
                                for n in names):
            return False
    elif _head_missing(q, top[1], top[2]):
        return False
    nxt = next((r for r in rows[1:] if not (same and same(top, r)) and r[2] != top[2]), None)
    if nxt is None or top[3] - nxt[3] >= LOW_GAP:
        return True
    return nxt[0] != "glossary" and bool(_head_missing(q, nxt[1], nxt[2]))


MEANING_WIDE = 0.08    # a row this far ahead of the next is clearly the nearest (the coordinator, 29 Dec 2026: B82, B80, B93 at 0.85 to 0.88)


def _asked_left(question: str, page: str, row: str) -> bool:
    """The asking half of _left_over: a word that changes the meaning asked and never said by the row or its answer, or a period or a count
    the row is not about."""
    q, t = stems(question), stems(row)
    said = stems(_answer_of().get((page, _norm(row)), "")) | t
    if _harmless(question, row, _meaning_words(q - t, _caps(question)) - said):
        return True
    when = _TIME_ASKED.search(question)
    if when and when.group(0).lower() not in row.lower():
        return True
    counted = _COUNTED.search(question)
    return bool(counted and not stems(counted.group(1).split()[-1]) <= t)


def meaning_why(question: str, rows: Sequence[Tuple[str, str, str, float]], same=None) -> Tuple[Optional[Tuple[str, str]], str]:
    """meaning_pick's row and why (a word for each refusal), for measuring. The coordinator (29 Dec 2026, 19:35 IST): a Learn row at
    MEANING_SURE or more is refused only for a country, a figure, year or month, a "not" that turns the question round, a name in capitals the
    row never says, or now/latest the row does not have; below it, the left-over check. An everyday word the index lacks never refuses;
    Hinglish does. A two-part question is taken only when one row at MEANING_SURE carries both parts."""
    q = _MEANING_TAIL.sub("", _norm(str(question or ""))).strip() or _norm(str(question or ""))
    if _HINGLISH.search(q):
        return None, "hinglish"
    two = len(_parts(q)) > 1 or bool(re.search(r"\?\s*\S|\b(?:and|but) (?:why|how|what|when|where|which|who|is|are|does|do|can|should)\b", q, re.I))
    why_part = two and len(_parts(q)) > 1 and bool(_WHY_IT_MATTERS.match(_parts(q)[1])) and _meaning_asked(_parts(q)[0])
    glossary_ok = (why_part or not two) and _meaning_asked(q) and not re.search(r"\b(?:how)\b|^\s*why\b", q, re.I)
    rows = [r for r in rows or [] if r[0] != "glossary" or glossary_ok]
    while rows and not _is_glossary(rows[0]) and (other_kind(q, rows[0][2]) or _side_other(q, rows[0][1], rows[0][2])):
        rows = rows[1:]                               # a nearest row on another kind of investment is never it (point 1), nor one saying only
                                                      # the opposite direction ("selling" a call, the "buyer"'s row); rows below stay
    low = bool(rows) and LOW_FLOOR < MEANING_SCORE and LOW_FLOOR <= rows[0][3] < MEANING_SCORE and _low_ok(q, rows, same)
    if not rows or rows[0][3] < MEANING_SCORE - 0.01 and not low:
        return None, "score"
    top = rows[0]
    if top[3] < MEANING_SCORE and not low and not (top[0] != "glossary" and (len(rows) < 2 or top[3] - rows[1][3] >= MEANING_WIDE)
                                                   and not _left_over(q, top[1], top[2], top[2]) and not _sure_refused(q, top[1], top[2])):
        return None, "score"                          # 0.85: only a row far ahead of the next with nothing left over ("bonus share ... richer")
    both = two and top[0] != "glossary" and _carries_all(q, top[1], top[2])
    nxt = next((r for r in rows[1:] if not (same and same(top, r)) and _could_answer(q, r) and not (both and r[0] == "glossary")), None)
    served = [r for r in rows if _is_glossary(r) or _pack_serves(r[2])]   # a comparison only the concept page holds cannot be answered
    near_rows = [r for r in served if r[3] >= top[3] - MEANING_GAP]
    cmp_row = compare_row(q, near_rows, whole=True) \
        or compare_row(q, [r for r in served if r[3] >= LOW_FLOOR and _two_sides(q, r)], floor=LOW_FLOOR, whole=True) \
        or compare_row(q, near_rows)                  # a row naming both sides first, then one naming one (better: the other not compared)
    if cmp_row is not None:
        return (cmp_row[1], cmp_row[2]), "compare"        # "why is X different from Y", "is X better than Y": the row that compares them
    if nxt is not None and top[3] - nxt[3] < MEANING_GAP:
        pair = _same_subject(top, nxt) if nxt[3] >= MEANING_SCORE - 0.01 else None
        if pair is None and _both_fit(q, top, nxt, rows, same):
            pair = ()                                 # two rows of one page that both fit, far above the rest: the nearer is taken, judged below
        lacks = _question_lacks(q, nxt[2]) if HEADS_ON else frozenset()
        if pair is None and lacks and lacks != _head_words(q) and not _question_lacks(q, top[2]):
            pair = ()                                 # the top row's question holds every word asked and the next one's does not: no gap (B1)
        if pair is None:
            return None, "gap"                        # two rows that could each answer it, too close to choose
        # both good, one subject (a Glossary term and the Learn row about it): the meaning when a meaning is asked, the Learn row otherwise,
        # and the Learn row when the meaning's own checks refuse it ("What is a stock split ratio?" asks more than Stock split); each row is
        # then judged alone by every rule below (the coordinator, 30 Dec 2026)
        for one in ([pair[0], pair[1]] if glossary_ok else [pair[1]]) if pair else []:
            one = tuple(one[:3]) + (max(one[3], top[3]),)   # the subject is as sure as the nearer of the two (point 7: the pledge row at 0.856
            got = meaning_why(question, [one], same)        # beside the Glossary entry at 0.885)
            if got[0] is not None:
                return got[0], got[1] + ", one subject"
        if pair:
            return None, "gap"
    kind, page, row = top[0], top[1], top[2]
    if HEADS_ON and kind != "glossary" and _than_unsaid(q, page, row):
        return None, "than"                           # "are government bonds safer than fixed deposits": both sides must be in the row (B2)
    if _MEANING_EVENT.search(q) and not _MEANING_EVENT.search(row) and _MARKET_SUBJECT.search(q) and not _CONDITION_ASKED.search(q):
        return None, "event"                          # "Why did the rupee fall?" asks of an event; a general row is not its answer
    if ((stems(row) & _DIRECTION) | (stems(row) & _ROW_MOVES)) - stems(q) - _ROW_DIRECTION_OK and not _CONDITION_ASKED.search(q):
        return None, "direction"                      # the row adds a direction the question does not ask ("a rise in rupees per dollar")
    for name, words in (("now", _MEANING_NOW), ("mine", _MEANING_MINE), ("judge", _MEANING_JUDGE)):
        if name == "judge" and re.match(r"\s*how (?:many|much|long)\b", q, re.I):
            continue                                  # "How many shares should I own to be diversified?" asks a number, not advice
        if words.search(_parts(q)[0] if why_part else q) and not words.search(row):
            return None, name                         # a level now, the member's own holdings' state, or advice; the row is general
    if kind == "glossary":
        if why_part:
            q = _parts(q)[0]                          # "What is expense ratio, and why should I care?": the entry carries its why
        said, entry = _entry_said(row)
        if entry is None:
            return None, "entry"
        from .cards import qualified_bare
        bare = re.sub(r"\s*\([^()]*\)\s*$", "", str(entry.get("term") or ""))
        if bare != entry.get("term") and qualified_bare(bare, entry):
            return None, "qualified"                  # "Short selling (reported)" is never the bare term's meaning (16:27)
        qs = stems(q)
        names = [str(entry.get("term") or ""), bare] + [str(a) for a in entry.get("aliases") or [] if _alias_kept(str(a))]
        ql = set(re.findall(r"[a-z0-9]+", q.lower()))
        if not any(stems(n) and stems(n) <= qs and _whole(n) and not (qs - stems(n) - said)
                   and set(re.findall(r"[a-z0-9]+", n.lower())) <= ql | _STOP_NAME for n in names):
            return None, "unnamed"                    # the question names neither the term nor an alias ("What is a PSU bank?": not Debt fund)
        left = qs - stems(row)
        if left - said or _meaning_words(left, _caps(q)) - said:
            return None, "left"
        if qs & _COUNTRY or re.search(r"\bindia(?:'s|n)?\b", q, re.I):
            return None, "country"                    # "What is India's unemployment rate?" asks a level, not the meaning
        return (GLOSSARY + ":" + page, row), "glossary"
    fail = _FAILED_ASKED.search(q)
    if fail and not any(w.startswith(f[:5]) for f in stems(fail.group(1)) for w in stems(row)):
        return None, "form"                           # "why was my ipo application rejected": a row on why it is rejected, else honest (point 5)
    if two:
        if top[3] < MEANING_SURE or not _carries_all(q, page, row):
            return None, "two"                        # two things asked: one row must carry both, else the part rules answer each
    if big_for_small(q, row):
        return None, "figure"                         # "5 crore rupees" is never the small-amount row
    head = HEADS_ON and (bool(_head_missing(q, page, row))  # the thing asked or its happening is not in the row's question or first sentence,
                         or bool(_IT_ROW.search(row) and not _IT_ASKED.search(q)))   # or the row is on the IT sector the question never names
    if top[3] >= MEANING_SURE:
        why = _sure_refused(q, page, row) or ("head" if head else "")
        return (None, why) if why else ((page, row), "sure")
    if _asked_left(q, page, row) or _sure_refused(q, page, row):
        return None, "left"                           # a word asked that the row and its answer never say; a country, figure, "not" or name
    if re.match(r"\s*why\b", q, re.I) and not re.search(r"\b(?:why|how|what)\b", row, re.I):
        return None, "form"                           # "Why do IPO shares jump ...?" is never "Can allotted IPO shares be sold ...?"
    added = _list_mates(q, row, _meaning_words(stems(row) - stems(q), frozenset()) - _COUNT)
    if _left_over(q, page, row, row) and (len(added) > 1 or (nxt is not None and top[3] - nxt[3] < MEANING_WIDE)):
        return None, "left"                           # the row adds more than one word, or one with another row near: not clearly its question
    if head:
        return None, "head"                           # the coordinator (30 Dec 2026, 13:30 IST, A): honest, the row offered
    return (page, row), "near"


_DIFF_ASKED = re.compile(r"^\s{0,3}(?:why (?:is|are|does|do) (?P<a>.{2,60}?) (?:different|differ) from (?P<b>.{2,60}?)"
                         r"|(?:what is the )?difference between (?P<c>.{2,60}?) and (?P<d>.{2,60}?)"
                         r"|(?:is|are) (?P<e>.{2,60}?) better than (?P<f>.{2,60}?))\s{0,2}\??$", re.I)
_COMPARES = re.compile(r"^\s{0,3}(?:compare\b|what is the difference between\b|how (?:is|are|does|do) .{2,60} (?:differ|compare)\b)"
                       r"|\b(?:vs\.?|versus|or)\b.{2,60}\?$|\b(?:different|differs?) from\b", re.I)


def compare_sides(question: str) -> Optional[Tuple[str, str, bool]]:
    """(one side, the other, whether "better" is asked) for "why is X different from Y", "difference between X and Y", "is X better than Y";
    None otherwise. Pure: tested."""
    m = _DIFF_ASKED.match(_norm(str(question or "")))
    if not m:
        return None
    a, b = next((m.group(x), m.group(y)) for x, y in (("a", "b"), ("c", "d"), ("e", "f")) if m.group(x))
    return a.strip(), b.strip(), bool(m.group("e"))


def _pack_serves(row: str) -> bool:
    from .ladder import _faq_rows
    r = " ".join(str(row).split()).lower()
    return bool(_faq_rows(lambda x: " ".join(x.split()).lower() == r))


def _two_sides(question: str, r: Tuple[str, str, str, float]) -> bool:
    """Whether the row's question names both sides compared ("What is a fixed deposit, and how is it different from a debt fund?")."""
    sides = compare_sides(question)
    if not sides:
        return False
    said = stems(r[2]) | frozenset(re.findall(r"[a-z]{2,30}", r[2].lower()))
    return all(bool(stems(x) - _SIDE_STOP) and all(_said_has(w, said) for w in stems(x) - _SIDE_STOP) for x in sides[:2])


def compare_row(question: str, rows: Sequence[Tuple[str, str, str, float]], floor: float = 0.0,
                whole: bool = False) -> Optional[Tuple[str, str, str, float]]:
    """The Learn row among the near rows that compares the two sides asked (the coordinator, 30 Dec 2026, 12:09 IST, point 3): a difference
    asked takes a row naming both; "better" takes a comparison row naming one side at least (what it does not compare is named in the
    reply). None when no such row, or for any other question. Pure apart from the indexes: tested."""
    sides = compare_sides(question)
    if not sides:
        return None
    a, b, better = sides
    for r in rows:
        if _is_glossary(r) or r[3] < (floor or MEANING_SCORE - 0.01) or not _COMPARES.search(r[2]):
            continue
        t = stems(r[2])
        said = t | stems(_row_text(r[1], r[2]))           # the row's own text must compare both sides (the coordinator, 30 Dec 2026, 13:20 IST)
        if not all(bool(stems(x) - _SIDE_STOP) and (stems(x) - _SIDE_STOP) <= said for x in (a, b) if not better):
            continue
        has = [bool(stems(x) - _SIDE_STOP) and (stems(x) - _SIDE_STOP) <= t for x in (a, b)]
        some = [bool((stems(x) - _SIDE_STOP) & t) for x in (a, b)]
        if all(has) or (better and not whole and any(has) and all(some)):   # "better": one side the row names, the other shares its subject
            return r
    return None


def _row_text(page: str, row: str) -> str:
    """A row's answer: the concept page's FAQ, or the pack's."""
    got = _answer_of().get((page, _norm(row)))
    if got:
        return got
    from .wholeanswer import held_answer
    found = held_answer(row)
    return found[4] if found else ""


_SIDE_STOP = frozenset({"a", "an", "the", "my", "physic", "physical", "real", "normal", "regular", "simpl", "simple", "plain", "ordinar", "ordinary"})


_FAILED_ASKED = re.compile(r"^\s{0,3}why (?:was|were|is|are|did|does|do|has|have)\b.{0,80}?\b(rejected|refused|failed|declined|cancelled|"
                           r"canceled|bounced|denied|blocked|frozen|stuck)\b", re.I)

def _is_glossary(r: Tuple[str, str, str, float]) -> bool:
    """A Glossary row of the meaning search: a term's own names, or a wording asked_as.json attaches to the term."""
    return r[0] == "glossary" or r[1] == GLOSSARY


def _words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", str(text or "").lower())


def _stands_in(name: str, text: str) -> bool:
    """Whether a name stands in a text as whole words, in order (word lists compared, no pattern built from either)."""
    n, t = _words(name), _words(text)
    return bool(n) and any(t[i:i + len(n)] == n for i in range(len(t) - len(n) + 1))


def _same_subject(a: Tuple[str, str, str, float], b: Tuple[str, str, str, float]
                  ) -> Optional[Tuple[Tuple[str, str, str, float], Tuple[str, str, str, float]]]:
    """(the Glossary row, the Learn row) when two rows are one subject: one is a Glossary term and the other a Learn row whose own question
    names that term or one of its aliases ("What is a stock split ratio?" and Stock split); None for any other pair. Pure apart from the
    Glossary: tested."""
    if _is_glossary(a) == _is_glossary(b):
        return None
    g, learn = (a, b) if _is_glossary(a) else (b, a)
    _, entry = _entry_said(g[2])
    if entry is None:
        return None
    term = str(entry.get("term") or "")
    names = [term, re.sub(r" ?\([^()]{0,120}\)$", "", " ".join(term.split()))] + [str(x) for x in entry.get("aliases") or [] if _alias_kept(str(x))]
    return (g, learn) if any(_whole(n) and _stands_in(n, learn[2]) for n in names if n.strip()) else None


def _meaning_clear_of(held_q: Optional[str], rows: Sequence[Tuple[str, str, str, float]]) -> bool:
    """Whether the meaning search's top row stands MEANING_GAP or more above the row #2900's rules reach (absent from the rows: clear)."""
    if not rows:
        return False
    top = rows[0][3]
    if not held_q:
        return top >= MEANING_SURE
    n = _norm(held_q).lower()
    held_score = next((r[3] for r in rows if _norm(r[2]).lower() == n), 0.0)
    return top - held_score >= MEANING_GAP


_MEANING_EVENT = re.compile(r"\bwhy (?:did|has|have)\b|\bwhat (?:caused|made)\b", re.I)
_ROW_MOVES = stems("reduce reduces reduced reducing cut trims trim raise raises")   # a move the row adds ("promoters reduce their stake")
_WHY_IT_MATTERS = re.compile(r"\s*(?:and\s+)?why (?:should (?:i|we|you) care|does it matter|is it important|it matters|do (?:people|investors) "
                             r"(?:look at|watch|use|track) it)\b", re.I)   # the Glossary entry's own "why"; "why does the RBI change it" is not
_WHY_JOINED = re.compile(r"(?:and )?why (?:should (?:i|we|you) care|does it matter|is it important|it matters|do (?:people|investors) "
                         r"(?:look at|watch|use|track) it)\b", re.I)   # _WHY_IT_MATTERS on words joined by one space: no run of spaces to walk
_HOW_COUNT = re.compile(r"how (?:many|much)\b", re.I)                    # on words joined by one space


def _why_it_matters(part: str) -> bool:
    """_WHY_IT_MATTERS, read on the part's words joined by single spaces (linear on any run of spaces or tabs)."""
    return bool(_WHY_JOINED.match(" ".join(str(part or "").split())))


_MARKET_SUBJECT = re.compile(r"\b(?:rupee|crude|oil|gold|silver|copper|market|markets|nifty|sensex|yields?|inflation|dollar)\b", re.I)
_CONDITION_ASKED = re.compile(r"\b(?:when|if|after|before|during|while)\b", re.I)
_ROW_DIRECTION_OK = frozenset(("buy", "buying", "sell", "selling", "bought", "sold", "long", "short", "high", "low", "more", "less", "over", "under", "before", "after", "premium", "discount"))


def _could_answer(question: str, r: Tuple[str, str, str, float]) -> bool:
    """Whether the next row could itself answer: a Learn row with no country, figure or name refusing it; a Glossary row always counts."""
    if r[0] == "glossary":
        return True
    return not _sure_refused(question, r[1], r[2])


HEADS_ON = True
_HEAD_SKIP = frozenset("""ok okay good bad best right fine safe start stop way know idea worth matter matters affect affects effect impact
have has had pay pays paid paying need invest investing""".split())
_AMOUNT_SKIP = frozenset("rupee rupees rs inr lakh lakhs crore crores thousand month monthly".split())   # only beside an amount given


def _skip_stems(amount: bool = False) -> FrozenSet[str]:
    words = _HEAD_SKIP | (_AMOUNT_SKIP if amount else frozenset())
    return frozenset(stems(" ".join(words))) | words


_A_ONLY_SKIP = frozenset(("company", "companies", "compani"))   # part A only: "a company pledges its shares" is the promoter pledge row


def _head_words(question: str) -> FrozenSet[str]:
    amount = bool(re.search(r"\d|\u20b9", question or ""))
    return frozenset(w for w in stems(question) - _GENERIC - _skip_stems(amount) if len(w) > 2 and not any(c.isdigit() for c in w))


def _head_missing(question: str, page: str, row: str) -> FrozenSet[str]:
    """The question's content words that neither the row's question, its listed wordings nor its answer's first sentence say (the
    coordinator, 30 Dec 2026, 13:30 IST, A): the thing asked and its happening must both be there. Pure apart from the indexes."""
    answer = _row_text(page, row)
    first = re.split(r"(?<=[.!?]) ", str(answer) + " ", maxsplit=1)[0]
    said = stems(row) | stems(first) | _row_wordings(row) | frozenset(re.findall(r"[a-z]{3,30}", (row + " " + first).lower()))
    from .ladder import _ATTRIBUTES
    for asked, cue in _ATTRIBUTES:                    # an attribute asked of the row's subject that its answer states ("sovereign gold bond
        if asked.search(question or "") and cue.search(str(answer)):   # maturity period": "a bond ran eight years") is the row's, too
            question = re.sub(r"\b(?:period|rate|amount)\b", " ", asked.sub(" ", question))
    return frozenset(w for w in _head_words(question) - _A_ONLY_SKIP - stems("company") if not _said_has(w, said))


_PRODUCT_WORDS = "loan loans bond bonds fund funds deposit deposits card cards ipo ipos policy policies gold"   # "share" is every stock word


@lru_cache(maxsize=1)
def _products() -> FrozenSet[str]:
    return frozenset(stems(_PRODUCT_WORDS)) | frozenset(_PRODUCT_WORDS.split())


def _said_has(word: str, said: FrozenSet[str]) -> bool:
    """Whether a stem is said: the same stem, or for longer ones the same first five letters either way."""
    return word in said or len(word) > 2 and any(len(x) > 2 and (x.startswith(word[:5]) or word.startswith(x[:5])) for x in said)


def _question_lacks(question: str, row: str) -> FrozenSet[str]:
    """The content words asked that the row's own question and listed wordings never say. Pure apart from the indexes."""
    said = stems(row) | _row_wordings(row)
    return frozenset(w for w in _head_words(question) if not _said_has(w, said))


_THAN = re.compile(r"^\s{0,3}(?:is|are|was|were|does|do) (?P<a>.{2,60}?) (?:\w{2,20}er|more \w{2,20}|less \w{2,20}) than (?P<b>.{2,60}?)"
                   r"\s{0,2}\??$", re.I)


def _than_unsaid(question: str, page: str, row: str) -> bool:
    """"Is X -er than Y": X and Y must both be in the row's question or its answer's first sentence, else not this row (the coordinator,
    30 Dec 2026, B2). False for any other question. Pure apart from the indexes."""
    m = _THAN.match(" ".join(str(question or "").split())[:300])
    if not m:
        return False
    answer = _row_text(page, row)
    first = re.split(r"(?<=[.!?]) ", str(answer) + " ", maxsplit=1)[0]
    said = stems(row) | stems(first) | _row_wordings(row)
    for side in (m.group("a"), m.group("b")):
        words = stems(side) - _SIDE_STOP
        if words and not all(_said_has(w, said) for w in words):
            return True
    return False


def _row_said(page: str, row: str) -> FrozenSet[str]:
    return stems(_answer_of().get((page, _norm(row)), "")) | stems(row) | _row_wordings(row)


def _carries_all(question: str, page: str, row: str) -> bool:
    """Whether the row (its question, wordings or answer) holds every part asked: each part's own words beyond the common ones."""
    said = _row_said(page, row)
    generic = stems(" ".join(_GENERIC)) | stems("different difference differ compare compared versus vs")
    parts = _parts(question) if len(_parts(question)) > 1 else re.split(r"\?\s+|\s+(?:and|but)\s+(?=(?:why|how|what|when|where|which|who|is|are|does|do|can|should)\b)", question, maxsplit=1, flags=re.I)
    return all(stems(p) - generic <= said for p in parts if p.strip())


def _sure_refused(question: str, page: str, row: str) -> str:
    """At MEANING_SURE: a word for the one thing that still refuses the row, or "" (the coordinator's list, 19:35 IST)."""
    q, r = stems(question), stems(row)
    said = _row_said(page, row)
    if (q & _COUNTRY) - said or (r & _COUNTRY) - q:
        return "country"
    if any(any(c.isdigit() for c in w) or w in _MONTHS for w in _harmless(question, row, frozenset(q - said))):
        return "figure"
    if bool(q & _NOT) != bool(r & _NOT):
        return "not"
    if (_caps(question) & q) - said - stems(" ".join(_GENERIC)):
        return "name"
    return ""
