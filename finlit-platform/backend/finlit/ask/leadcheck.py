"""Does the answer's first sentence answer the question asked? (the coordinator, 27 Dec 2026: the grader passed answers to another question:
the put-call ratio answered with factor ETFs' cost, "is the market open on this holiday" with what a bonus issue is, "what is inflation" with
euro area inflation, an unnamed company's promoter holding with La Opala's.)

A pure rule, not resting on the model grader. It reads an answer led by a FinLit Learn FAQ (the lead line cites "... › Questions people ask ›
<the FAQ's own question> · date") and asks three things of that FAQ against the question asked:
  1. no company the question does not name (a name that only extends one it gives, "Tata Motors" to "Tata Motors Passenger Vehicles", is the
     same company);
  2. no place the question does not name (India is never answered by the euro area or the world);
  3. the same measure: the FAQ's question and its first sentence carry at least 30% of the question's own words, among them one of its three
     rarest (rarity counted over FinLit's question bank, so "put-call" weighs more than "ratio").
A word of the question answered by its opposite ("equity" by "debt", "bought" by "sold") fails first, whatever else is shared.
An FAQ whose words all sit inside the question asked (a narrower restatement), or that carries 80% of them, answers it. Tightens only: it can
turn a pass into a fail, never a fail into a pass. Labelled examples: WRITER's 40 and 20 fresh pairs (tests/test_grader_lead_answers_b3.py)."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Optional, Set, Tuple

from .faqlead import EQUAL_PHRASES, EQUAL_WORDS

_STOP = set("""a an the is are was were be been do does did what which who whom whose when where why how much many and or of in on at to for from
by with it its this that these those there their they them i me my we our you your can could would should will shall may might than then now
today current currently latest last next new year years month months week quarter india indian s tell explain mean means meaning about any some
all more most less least get got has have had not no yes give gives given show shows shown say says said like into over under often""".split())
_GENERIC = set("market markets stock stocks share shares company companies data figure figures number numbers rate rates price prices fund funds "
               "economy economic sector sectors money".split())
_PLACES = re.compile(r"\b(euro area|eurozone|europe|european|united states|america|american|china|chinese|japan|japanese|world|global|germany|"
                     r"uk|britain|us)\b", re.I)
_US_ASKED = re.compile(r"\b(s&p|nasdaq|dow|wall street|fed|federal reserve)\b", re.I)
_MONTHS = set("january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov "
              "dec monday tuesday wednesday thursday friday saturday sunday".split())
_NOT_A_NAME = set("india indian nifty sensex finlit learn rbi sebi fed bse nse us usa gdp cpi wpi ipo sip etf fii fiis dii diis mpc fomc ecb imf "
                  "amfi".split())
_CITE = re.compile(r"› Questions people ask › (.{3,300}?) · ")
_FIRST = re.compile(r"(?<=[.?!]) ")
# A one-word swap is the point of the question (the coordinator, 27 Dec 2026): "equity" answered by "debt", "minimum" by "maximum", "bought" by
# "sold". Where a word of the question is missing from the FAQ and its opposite stands there instead, the FAQ answers another question.
_PAIRS = ("equity debt", "minimum maximum", "min max", "buy sell", "bought sold", "buying selling", "buyer seller", "purchase sale", "rise fall",
          "rose fell", "rising falling", "gain loss", "gainer loser", "profit loss", "high low", "higher lower", "highest lowest", "top bottom",
          "large small", "larger smaller", "largest smallest", "largecap smallcap", "long short", "call put", "inflow outflow", "import export",
          "imports exports", "increase decrease", "up down", "positive negative", "gross net", "nominal real", "standalone consolidated",
          "before after", "monthly annual", "monthly yearly", "quarterly annual", "open closed", "listed unlisted", "direct regular",
          "active passive", "upper lower", "best worst", "fastest slowest", "cheapest costliest", "fixed floating", "private public",
          "rural urban", "retail institutional", "domestic foreign", "fii dii", "fiis diis", "credit debit", "asset liability", "lender borrower",
          "deposit loan", "deposits loans", "upside downside", "bull bear", "bullish bearish", "first last", "oldest newest", "earliest latest",
          "revenue cost", "income expense", "surplus deficit", "inflation deflation", "appreciation depreciation", "strengthen weaken")
_OPPOSITE = {}
for _p in _PAIRS:
    _a, _b = _p.split()
    for _x, _y in ((_a, _b), (_b, _a)):
        _OPPOSITE.setdefault(_x.rstrip("s") if len(_x) > 4 else _x, set()).add(_y.rstrip("s") if len(_y) > 4 else _y)
_df: Optional[Counter] = None


def swapped(question: str, other: str) -> Optional[Tuple[str, str]]:
    """(the question's word, the other's opposite) when the other text answers with the opposite of a word the question asks and lacks it
    itself; None otherwise. Pure: tested."""
    a, o = _stems(question), _stems(other)
    for w in sorted(a - o):
        hit = sorted((_OPPOSITE.get(w) or set()) & (o - a))
        if hit:
            return w, hit[0]
    return None


def _stems(text: str) -> Set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z&'-]{1,40}", (text or "").lower()):
        w = w.strip("'-").replace("'s", "")
        if w in _STOP or len(w) < 3:
            continue
        out.add(w.rstrip("s") if len(w) > 4 else w)
    return out


def _names(text: str) -> Set[str]:
    """Words a company name is made of: capitalised, not opening the sentence, not a month, an index, a regulator or an acronym."""
    out = set()
    for m in re.finditer(r"\b[A-Z][a-z][A-Za-z]{1,30}\b", text or ""):
        before = (text or "")[:m.start()].rstrip()
        if not before or before[-1] in ".?!":
            continue                                       # the sentence's first word
        if m.group(0).lower() not in _MONTHS and m.group(0).lower() not in _NOT_A_NAME:
            out.add(m.group(0))
    return out


def _bank_df() -> Counter:
    global _df
    if _df is None:
        here = Path(__file__).with_name
        qs = [r["question"] for name in ("qbank.json", "smoke.json") for r in json.loads(here(name).read_text(encoding="utf-8"))["questions"]]
        _df = Counter(w for q in qs for w in _stems(q))
    return _df


# An answer document's verdict that is a Learn FAQ's answer, as the graders' text of a document writes it (doc_text): its question in bold, the
# answer, and the badge naming the page's "Questions people ask".
_DOC_FAQ = re.compile(r"^\*\*(.{3,300}?)\*\* (.{1,2000}?) \[FinLit Learn: [^\]\n]{1,160}? › Questions people ask[^\]\n]{0,60}\]$")


def _doc_faq(answer: str) -> Optional[Tuple[str, str]]:
    """(the FAQ's question, its whole answer) when the answer's first line is a document's FAQ verdict; None otherwise. Pure."""
    first = next((x.strip() for x in (answer or "").splitlines() if x.strip()), "")
    m = _DOC_FAQ.match(first)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


def faq_lead(answer: str) -> Optional[Tuple[str, str]]:
    """The FAQ that leads the answer, as (its question, its first sentence), or None when the first line is not an FAQ. Pure."""
    doc = _doc_faq(answer)
    if doc:
        return doc[0], _FIRST.split(doc[1], maxsplit=1)[0]
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = _CITE.search(line)
        if not m:
            return None
        body = line[2:]
        b = re.match(r"\*\*(.{3,300}?)\*\* (.*)", body)
        text = b.group(2) if b else body
        text = text.split(" (FinLit Learn:")[0]
        return m.group(1).strip(), _FIRST.split(text.strip(), maxsplit=1)[0]
    return None


def answers_asked(question: str, lead_question: str, lead_sentence: str = "") -> Tuple[bool, str]:
    """(True, "") when the FAQ answers the question asked; (False, why) when it answers another. Pure: tested on labelled pairs."""
    asked = (question or "").lower()
    sw = swapped(question, lead_question + " " + lead_sentence)
    if sw:
        return False, f"a swapped word: {sw[0]} answered by {sw[1]}"
    a = _stems(question) - _GENERIC
    lq = _stems(lead_question) - _GENERIC
    named = _other_company(question, lead_question)       # by the company finder, before any share of words can pass it
    if named:
        return False, named
    if lq and ((lq <= a and len(lq) >= 2) or (a and len(a & lq) / len(a) >= 0.8)):
        return True, ""
    if named == "":                                       # the finder saw the same companies: the name rule below is not needed
        return _rest(question, lead_question, lead_sentence, a, asked)
    other = [n for n in _names(lead_question) if n.lower() not in asked]
    given = {w for w in re.findall(r"\b[A-Z][\w&]{1,30}\b", question or "")}
    if other and given and re.search(r"\b(?:" + "|".join(map(re.escape, sorted(given))) + r")\b(?: [A-Z][\w&]{1,30}){1,3}", lead_question):
        other = []                                         # the same company under its fuller name
    if other:
        return False, "another company: " + " ".join(sorted(other))
    return _rest(question, lead_question, lead_sentence, a, asked)


def _rest(question: str, lead_question: str, lead_sentence: str, a: Set[str], asked: str) -> Tuple[bool, str]:
    """answers_asked after the company test: another place, then another measure."""
    places = [p.lower() for p in _PLACES.findall(lead_question)]
    if places and not any(p in asked for p in places) and not (_US_ASKED.search(question) and set(places) <= {"us", "america", "american",
                                                                                                                  "united states"}):
        return False, "another place: " + places[0]
    if not a or not asked_not_answered(question, lead_question, lead_sentence):
        return True, ""                                    # every asked word is there, after the equal list ("lowest bad loans" = "smallest gross NPA")
    lead = _stems(lead_question + " " + lead_sentence)
    df = _bank_df()
    rare = sorted(a, key=lambda w: (df[w], w))[:3]
    cover = len(a & lead) / len(a)
    if cover >= 0.3 and any(w in lead for w in rare):
        return True, ""
    return False, f"another measure: {', '.join(rare)} not in it"


def _other_company(question: str, lead_question: str) -> Optional[str]:
    """By FinLit's company finder (ask/companies.find, the site's own name index, as the serve path reads a question; the coordinator, 27 Dec
    2026): "" when the FAQ names exactly the companies the question names, a reason when it names another one (a longer name of another
    company too: Bajaj Finance / Bajaj Finserv, HDFC Bank / HDFC Life; and since a demerger, "Tata Motors" answered by one of its two
    companies), None when no index is loaded or the FAQ names no company (the name rule below reads it then)."""
    from . import companies
    names, symbols = companies._cache.get("names"), companies._cache.get("symbols")
    if not names:
        return None
    lead = set(companies.find(lead_question, names, symbols, limit=4))      # type: ignore[arg-type]
    if not lead:
        return None
    asked = set(companies.find(question, names, symbols, limit=4))          # type: ignore[arg-type]
    if companies.demerger_note(question) and lead:
        return "another company: since the demerger the question's name is two companies, the FAQ one of them (" + ", ".join(sorted(lead)) + ")"
    if lead - asked:
        return "another company: " + ", ".join(sorted(lead - asked))
    return ""


def lead_answers(question: Optional[str], text: Optional[str]) -> Tuple[bool, str]:
    """For the grader: an answer led by an FAQ that answers another question is (False, why); any other answer is (True, ""). Pure."""
    lead = faq_lead(text or "")
    if not lead or not question:
        return True, ""
    return answers_asked(question, *lead)


# ------------------------------------------------------------------------------------------------ not a pass: an asked word not answered
# The coordinator, 27 Dec 2026, after 13 of 15 wrong leads passed the rule above (ROE answered by ROA, gold by silver ETFs, October 2025 by
# 2026, "What is margin?" for margin funding): no list of opposites can be long enough. Every content word of the question has to stand in
# the FAQ's question or its whole answer, or on a short list of equal words; if one is missing the verdict is at best "partial". A real
# paraphrase this holds back is read by a person and pinned (PINS), void as soon as the FAQ's question changes. An answer that opens with
# "The closest question FinLit answers is: ..." says itself that it is not the question asked: at best "partial" too, unless pinned.
_NOT_CONTENT = _STOP - {"not"} | _GENERIC | set("change changed changes come comes came make makes made hold holds held use used uses done go goes "
                                                 "went take takes took put puts work works happen happens happened through according via per across within without".split())
# The equal words are ONE list, kept in faqlead.py beside the answer side's own reading (the coordinator, 27 Dec 2026): no copy here.
_EQUAL, _PHRASES = EQUAL_WORDS, EQUAL_PHRASES
CLOSEST = "The closest question FinLit answers is:"
# A real paraphrase a person read and pinned: (the question asked, the FAQ's own question) -> (the bank id, why it is the same point). The
# FAQ's question is part of the key, so a pin is void as soon as the FAQ's question changes. The first four: the paraphrases the general rule
# failed when it was tried (27 Dec 2026).
PINS = {
    ("How much did foreign investors (FIIs) buy or sell this month?", "Did foreign investors buy or sell in November 2026?"):
        ("MKT-17", "the same flow for the latest month; FIIs are the foreign investors it names"),
    ("What is the Magnificent Seven's share of the S&P 500's return?", "What are the Magnificent Seven, and how much of the index's return came from them?"):
        ("F01", "the index is the S&P 500; its return's share is the point asked"),
    ("Is Nazara a real-money gaming company?", "Does Nazara run real-money games?"):
        ("F02", "running real-money games is being a real-money gaming company"),
    ("Why did refiners' profits rise in Jul–Sep 2026?", "Why did oil company profits jump in Jul–Sep 2026?"):
        ("F18", "the oil companies whose profits jumped are the refiners; a jump is a rise"),
}


def _words(text: str) -> Set[str]:
    """Content words for this check: words with digits, a slash or an ampersand kept whole (P/E, F&O, 2025, 10-year), 'not' kept, phrases of
    the equal list joined, plurals folded, each word mapped to its equal group's first member."""
    t = " " + re.sub(r"[?,!;:()]", " ", re.sub(r"\s+", " ", (text or "").lower().replace("\u2019", "'"))) + " "
    t = re.sub(r" +", " ", t)
    for a, b in _PHRASES:
        t = t.replace(f" {a} ", f" {b} ")
    out = set()
    for w in re.findall(r"[a-z0-9][a-z0-9&/'.-]{0,40}", t):
        w = w.strip("'.-").replace("'s", "")
        if not w or w in _NOT_CONTENT or (len(w) < 3 and not re.search(r"\d", w)):
            continue
        if len(w) > 4 and w.endswith("s") and not re.search(r"[\d/&]", w):
            w = w[:-1]
        out.add(next((sorted(g)[0] for g in _EQUAL if w in g or w + "s" in g), w))
    return out


def asked_not_answered(question: str, faq_question: str, faq_answer: str) -> list:
    """The question's content words that neither the FAQ's question nor its whole answer carries (after the equal list). Pure: tested."""
    return sorted(_words(question) - _words(faq_question + " " + faq_answer))


def faq_whole(answer: str) -> Optional[Tuple[str, str]]:
    """The leading FAQ as (its question, its whole answer as the lead line holds it), or None. Pure."""
    doc = _doc_faq(answer)
    if doc:
        return doc
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = _CITE.search(line)
        if not m:
            return None
        body = line[2:]
        b = re.match(r"\*\*(.{3,300}?)\*\* (.*)", body)
        return m.group(1).strip(), (b.group(2) if b else body).split(" (FinLit Learn:")[0].strip()
    return None


def not_a_pass(question: Optional[str], text: Optional[str]) -> Optional[str]:
    """Why the answer can be at best "partial" (an asked word not answered by the leading FAQ, or the closest-question opener), unless a
    person pinned the pair; None when nothing holds it back. Pure: tested."""
    if not question or not text:
        return None
    if text.lstrip().startswith(CLOSEST):
        said = text.lstrip()[len(CLOSEST):].strip().split("\n")[0].strip()
        faq_q = said.split("?")[0].strip() + "?" if "?" in said else said
        return None if (question.strip(), faq_q) in PINS else "it answers the closest question, not the one asked"
    instead = answered_as(text)
    if instead:                                   # the same question in other words may pass: every asked word in it or in the answer
        if (question.strip(), instead) in PINS:
            return None
        missing = _missing_in_other_words(question, instead + " " + _BADGE.sub(" ", text))
        return f"it answers \"{instead}\": asked word not answered: {', '.join(missing)}" if missing else None
    lead = faq_whole(text)
    if not lead or (question.strip(), lead[0]) in PINS:
        return None
    missing = asked_not_answered(question, *lead)
    return f"asked word not answered: {', '.join(missing)}" if missing else None


# ------------------------------------------------------------------------------------------------ the closest question offered
# The coordinator, 27 Dec 2026, on B7's 107 general documents: "Direct must fail when line one, or the closest question offered, doesn't share the
# question's subject" (XIM-07: India's top 10 exports answered with buffalo meat; ETF-06, CTY-IN-04, XIM-16, CMD-04, CUR-07, COM-30, BNK-05). The
# question offered is read by the same rule as a leading FAQ's question (another measure, company or place is a fail), and an institution the
# question names (the RBI, SEBI, the IMF) must stand in it or on its page: "Are NBFCs' bad loans rising?" on the NBFC page is not the RBI's
# Financial Stability Report, while "What is the repo rate now?" on the RBI monetary policy page is the RBI's repo rate (CBK-01).
_INSTITUTION = re.compile(r"\b(?:rbi|sebi|amfi|imf|nse|bse|mospi|irdai|pfrda|npci|cbdt|cbic|gst council|opec|world bank|ecb|fomc|fed|federal reserve|"
                          r"financial stability report|world economic outlook|mpc)\b", re.I)
_SAME_INSTITUTION = {"federal reserve": "fed", "fomc": "fed", "mpc": "rbi"}


def _institutions(text: str) -> Set[str]:
    return {_SAME_INSTITUTION.get(m.lower(), m.lower()) for m in _INSTITUTION.findall(text or "")}


def closest_offered(text: Optional[str]) -> Optional[str]:
    """The question an answer offers in its place ("The closest question FinLit answers is: \"...\""), or None. Pure."""
    first = next((x.strip() for x in (text or "").splitlines() if x.strip()), "")
    if not first.startswith(CLOSEST):
        return None
    said = _BADGE.sub(" ", first[len(CLOSEST):]).strip()
    if said[:1] in "\"“":                   # quoted: up to its last closing quote (the question may quote a name: "China plus one")
        end = max(said.rfind("\""), said.rfind("”"))
        if end > 0:
            return said[1:end].strip()
    return (said.split("?")[0] + "?").strip()


# The coordinator, 27 Dec 2026: the frame changes. Line one is the answer with its subject, and a document's scope line says "FinLit answers
# this as: '...'" only where the question differs. The cap follows the QUESTION, not the frame: the same question in other words may pass, a
# really different one is at most partial, and another company, country or measure is a fail. A document still opening with the old frame
# ("The closest question FinLit answers is ...") stays at most partial.
_ANSWERS_AS = re.compile(r"\bFinLit answers this as: ([\"“'‘])(.{3,300})")


def answered_as(text: Optional[str]) -> Optional[str]:
    """The question an answer says FinLit answers in its place ("FinLit answers this as: '...'"), or None. Pure: tested."""
    for line in (text or "").splitlines():
        m = _ANSWERS_AS.search(_BADGE.sub(" ", line))
        if m:
            rest = m.group(2)
            end = max(rest.rfind(c) for c in "\"”'’")
            return (rest[:end] if end > 0 else rest).strip()
    return None


def closest_answers(question: Optional[str], text: Optional[str]) -> Tuple[bool, str]:
    """(False, why) when the closest question an answer offers, or the question it says it answers instead, is on another subject; (True, "")
    otherwise, and for an answer offering none, or a pinned pair. Pure: tested."""
    offered = closest_offered(text) or answered_as(text)
    if not offered or not question or (question.strip(), offered) in PINS:
        return True, ""
    ok, why = answers_asked(question, offered, "")
    if not ok:
        return False, "the closest question offered: " + why
    lost = sorted(_institutions(question) - _institutions(offered) - _institutions(text or ""))   # in the question offered or on its page
    return (False, f"the closest question offered: another subject: {lost[0]} not in it") if lost else (True, "")


# ------------------------------------------------------------------------------------------------ denies what it shows
# The coordinator, 27 Dec 2026 (CBK-08, FIS-11, MAC-04, DEEP-autos, M6-9): a first line that says FinLit doesn't hold the answer while a line
# below holds the asked measure with its figures is a fail: the answer tells the reader the opposite of what it shows.
_DENIES = re.compile(r"\bfinlit (?:doesn't|does not|didn't|did not) (?:hold|have|find)\b|\bfinlit holds no\b|\bnot held by finlit\b", re.I)
_FIGURE = re.compile(r"\d(?:[\d,.]{0,20})\s?(?:%|cr\b|crore|lakh|bn\b|billion|tonnes|\$)|[₹$]\s?\d", re.I)
_BADGE = re.compile(r"\[[^\]\n]{0,200}\]|\(FinLit Learn:[^)\n]{0,300}\)")


def denies_what_it_shows(question: Optional[str], text: Optional[str]) -> Optional[str]:
    """Why the answer denies what it shows (its first line says FinLit does not hold it, and a later line carries a figure and at least a third
    of the question's own words, the source badges left out), or None. Pure: tested."""
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    if not question or len(lines) < 2 or not _DENIES.search(lines[0]):
        return None
    asked = _stems(question) - _GENERIC
    if not asked:
        return None
    for line in lines[1:]:
        if re.match(r"^\**sources?\s?:", line, re.I):
            continue
        body = _BADGE.sub(" ", line)
        shared = asked & (_stems(body) - _GENERIC)
        if shared and _FIGURE.search(body) and len(shared) * 3 >= len(asked):
            return "it says FinLit does not hold it, yet shows " + ", ".join(sorted(shared))
    return None


# ------------------------------------------------------------------------------------------------ every part asked
# The coordinator, 27 Dec 2026 (REG-12: FDI caps for insurance, defence and banking, answered for insurance alone): a question that lists its
# parts ("for insurance, defence and banking", "revenue, margins and the leaders") gets full marks only when each part is answered or named as
# not held. A list is two or more short items joined by commas and a last "and", after a preposition or a colon; a WH-word or a clause is no
# item ("how and why", "What is X, and how is Y?"). The answer is read without its source badges and without the FAQ question it restates.
_ITEM = r"(?:(?:the|its|their) )?(?:[a-z0-9][\w&'/-]{0,24} ?){1,3}"
_LIST_HEAD = re.compile(r"(?:\b(?:for|of|on|in|to|across|between|about|like|including)|:) (" + _ITEM + r"(?:, " + _ITEM + r"){0,5},? and " + _ITEM + r")", re.I)
_ITEM_ENDS = set("in on of for to from with at by over since during this last next its their make makes made earn earns do does did is are was were "
                 "has have get gets grow grows give gives".split())
_NOT_ITEM = re.compile(r"^(?:how|why|what|when|where|who|which|whether|is|are|was|were|do|does|did|can|could|would|will|should|may|might|has|have|"
                       r"given|on|in|at|to|for|of|by|with|from|it|its|my|your|our|their|this|that)\b|\b(?:which|what|how|why|when|where|who)\b", re.I)
_UNHELD_PART = re.compile(r"\b(?:not held|holds no|does not hold|doesn't hold|not (?:yet )?(?:published|stated|given|covered))\b", re.I)


def asked_parts(question: Optional[str]) -> list:
    """The parts a question lists ("insurance", "defence", "banking"), or [] when it lists none. Pure: tested."""
    q = re.sub(r"\([^)]{0,60}\)", " ", question or "").rstrip("?. ")
    m = _LIST_HEAD.search(q)
    if not m:
        return []
    items = [x.strip() for x in re.split(r",? and |, ", m.group(1)) if x.strip()]
    items = [re.sub(r"^(?:the|its|their|a|an) ", "", x, flags=re.I) for x in items]
    if items:                                          # the last item ends where the list does ("inflation in its latest policy", "KKR make money")
        words = items[-1].split()
        cut = next((i for i, w in enumerate(words) if i and w.lower() in _ITEM_ENDS), len(words))
        items[-1] = " ".join(words[:cut])
    if len(items) < 2 or any(_NOT_ITEM.match(x) or len(x.split()) > 3 for x in items):
        return []
    return items


def parts_not_answered(question: Optional[str], text: Optional[str]) -> list:
    """The parts a question lists that its answer neither carries nor names as not held. Pure: tested."""
    parts = asked_parts(question)
    if not parts or not text:
        return []
    lead = faq_whole(text)
    body = _BADGE.sub(" ", text)
    if lead:
        body = body.replace(f"**{lead[0]}**", " ")
    body = "\n".join(x for x in body.splitlines() if not re.match(r"^\**sources?\s?:", x.strip(), re.I))
    have = {w[:4] for w in _stems(body) if len(w) >= 4} | {w for w in _stems(body) if len(w) < 4}
    out = []
    for part in parts:                                 # a word of the part, by its first four letters ("banking" = "banks")
        words = {w[:4] if len(w) >= 4 else w for w in (_stems(part) - _GENERIC or _stems(part))}
        if words and not words & have:
            out.append(part)
    if out and _UNHELD_PART.search(body):        # a part named as not held counts as answered
        out = [p for p in out if not re.search(r"\b" + re.escape(p.split()[-1][:5]), body, re.I)]
    return out


# ------------------------------------------------------------------------------------------------ line one holds the asked thing
# The coordinator, 27 Dec 2026: "direct" is full only when line one holds the asked thing. PRT-17 asks what missing the 10 best days does to
# returns; line one gives the index's whole rise, and the answer to "10 best days" comes only below. MKT-17 asks about this month; line one
# gives no month. Read: a figure the question gives (other than an index's name, "Nifty 50") must stand in line one, and a question about the
# present (this month, this week, today, now, the latest quarter) needs a date or a period in line one. Line one is a leading FAQ's answer
# (without its question), else the answer's first line.
_INDEX_NAME = re.compile(r"\b(?:nifty(?: next| midcap| smallcap| bank| it)? \d{2,3}|sensex(?: \d{2})?|s&p \d{3}|nasdaq(?:-| )?\d{3}|bse \d{3}|"
                         r"dow(?: jones)? \d{2}|nikkei \d{3}|ftse \d{3})\b", re.I)
_ASKED_FIGURE = re.compile(r"(?<![\w.,])\$?(\d{1,4})(?!\d)(?! ?(?:%|percent))(?= ?(?:best|worst|biggest|largest|days?|weeks?|months?|years?|stocks?|"
                           r"companies|funds?|lakh|crore|basis points|bps|per ?cent|rise|fall|drop|jump|cut|hike))", re.I)
_NOW_ASK = re.compile(r"\b(?:this|last) (?:month|week|quarter|year)\b|\btoday\b|\bthe latest (?:quarter|month)\b|\bso far this\b|"
                      r"\b(?:what|where|how much|how many|how large|how big|how high|how low) (?:is|are|was|were|does|do)\b[^?,]{0,60}?\b(?:right )?now\b", re.I)
_PERIOD = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]* (?:\d{1,2}, )?20\d{2}\b|\b\d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|"
                     r"sep|sept|oct|nov|dec)[a-z]* 20\d{2}\b|\bfy ?\d{2,4}\b|\bq[1-4]\b|\b20\d{2}(?:-\d{2})?\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[–-]"
                     r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* 20\d{2}\b", re.I)


def line_one(text: Optional[str]) -> str:
    """The answer's line one: a leading FAQ's answer without its question, else its first line of content (the fixed no-model intro and a
    heading line ending in ":" left out; badges left out)."""
    lead = faq_whole(text or "")
    if lead:
        return _FIRST.split(_BADGE.sub(" ", lead[1]).strip(), maxsplit=1)[0]
    from .ontopic import _body
    first = next((x for x in _body(text or "") if not x.rstrip().endswith(":") and not x.lower().startswith("key highlights:")), "")
    return _BADGE.sub(" ", first).strip()


def line_one_misses(question: Optional[str], text: Optional[str]) -> Optional[str]:
    """Why line one does not hold the asked thing (a figure the question gives, or a date for a question about now), or None. Pure: tested."""
    if not question or not text:
        return None
    one = line_one(text)
    q = _INDEX_NAME.sub(" ", question)
    figures = _ASKED_FIGURE.findall(q)
    for n in figures if len(figures) == 1 and not re.search(r"\d, \d", q) else []:      # one asked figure; a list ("3, 5 and 10 years") is not one
        if not re.search(r"(?<![\d.,])" + re.escape(n) + r"(?![\d,]\d)", _INDEX_NAME.sub(" ", one)):
            return f"line one does not hold the asked thing: {n}"
    if _NOW_ASK.search(question) and not _PERIOD.search(one):
        return "line one does not say when: the question asks about now"
    return None


_PRONOUN_LEAD = re.compile(r"^(?:they|it|its|their|these|those|this|that|he|she)\b", re.I)


def no_subject_no_period(question: Optional[str], text: Optional[str]) -> bool:
    """A line one with no subject (it opens on a pronoun) and no period, on a question about now: a fail (the coordinator, 27 Dec 2026: MKT-17,
    "They bought a net ..." for this month). Pure: tested."""
    why = line_one_misses(question, text)
    return bool(why and why.startswith("line one does not say when") and _PRONOUN_LEAD.match(line_one(text)))


_IRREGULAR = {"grew": "grow", "grown": "grow", "rose": "rise", "risen": "rise", "fell": "fall", "fallen": "fall", "bought": "buy", "sold": "sell",
              "paid": "pay", "spent": "spend", "lent": "lend", "held": "hold", "won": "win", "lost": "lose", "made": "make", "cut": "cut"}


def _missing_in_other_words(question: str, said: str) -> list:
    """The question's content words that the answer says in no form (the same word by its first four letters, "reliable" = "reliability",
    or its irregular form, "grew" = "grow"): for the question FinLit says it answers in other words. Pure: tested."""
    def forms(words: Set[str]) -> Set[str]:
        return {(_IRREGULAR.get(w, w))[:4] for w in words}
    have = forms(_words(said) | {w for w in re.findall(r"[a-z]+", said.lower())})
    return sorted(w for w in _words(question) if (_IRREGULAR.get(w, w))[:4] not in have)
