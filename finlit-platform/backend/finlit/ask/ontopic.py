"""Is an answer on the question? The strict test the head-to-head grader uses (22 Dec 2026), shared with the serve path so a member is never
given an answer none of whose lines is on the question's subject and topic (the coordinator: "an off-topic excerpt is worse than an honest
'not held'").

  direct_of(question, first)   0..1, the first line read as the answer's lead: never a source, header, table, FAQ, pronoun-led or fragment line,
                               never a company the question did not name; it must name the question's subject and enough of what it asks.
  on_topic(question, answer)   0..1, the best line of the answer read by its lead the same way (its next clause or sentence too when the
                               two name the question's subject), without the lead's own rules about the first line; below ON_TOPIC the
                               answer says nothing on the question. A company of the asked industry, a stock of the named index or a
                               sector by its name stands for the group (ask/ontopic_groups.py); a subject's abbreviation and a concept's
                               formula count as its name (#873).
  honest_gap(answer)           the answer opens with one of FinLit's honest not-held lines.

All pure, fast (no I/O, no model), and tested against hand-read answers (docs/finlit-ai/H2H-HANDREAD.md)."""
from __future__ import annotations

import html
import re
from functools import lru_cache

from . import ontopic_groups as _groups
from .cards import content
from .ontopic_groups import names_member


def _body(answer: str) -> list:
    """The answer's lines without the fixed no-model intros (ask/ladder DATA_INTRO, DATA_INTRO_NO_MODEL) and list marks."""
    from .ladder import DATA_INTRO, DATA_INTRO_NO_MODEL
    out = []
    for l in (answer or "").split("\n"):
        l = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", l.strip()).strip()
        if l and l not in (DATA_INTRO, DATA_INTRO_NO_MODEL):
            out.append(l)
    return out


def honest_gap(answer: str) -> bool:
    """The coordinator's decision (22 Dec 2026): an answer that opens (after the fixed no-model intro) with one of FinLit's honest not-held
    lines is an honest gap, not an answer: "doesn't hold an answer to this question" or "doesn't hold X" when the Glossary doesn't hold X (ask/ladder.HAVE_INTRO, HAVE_SUBJECT;
    the old "does not hold a figure that answers this directly", HAVE_INTRO_OLD, in stored conversations), "holds nothing on X"
    (ladder.UNHELD) or "does not keep" (ask/nodata). They repeat the question, so they scored as direct, and the head-to-head overstated FinLit's
    own path. Pure: tested."""
    from .ladder import HAVE_INTRO, HAVE_INTRO_OLD, HAVE_LEAD, UNHELD
    leads = (HAVE_INTRO, HAVE_INTRO_OLD, UNHELD.split("{")[0].rstrip(), "FinLit does not keep")
    body = _body(answer)
    if not body:
        return False
    first = body[0]
    if first.lower().startswith(tuple(x.lower() for x in leads)):
        return True
    # the coordinator (27 Dec 2026, 12:33, D): "FinLit doesn't hold <subject>." is the old line's equal, never wider: a subject the Glossary
    # holds said "not held" is no honest gap ("FinLit doesn't hold Inflation." is graded as any other answer, and fails)
    m = re.match(re.escape(HAVE_LEAD) + r" ([^.;:]{2,120})\.", first)
    return bool(m) and not _glossary_holds(m.group(1))


def _glossary_holds(subject: str) -> bool:
    """Whether a subject said not held is a term the Glossary holds ("Inflation", "the put-call ratio (PCR)", "Basel III")."""
    try:
        from .nearest import glossary_term
        t = glossary_term(f"What is {subject}?")
    except Exception:  # noqa: BLE001
        return False
    if not t:
        return False
    name = lambda x: re.sub(r"^(?:the|a|an)\s", "", " ".join(str(x or "").lower().split()))      # noqa: E731
    term, said = name(t.get("term")), name(subject)
    bare = re.sub(r"\s{0,2}\([^)]{0,300}\)", "", term).strip()
    acro = re.findall(r"\(([^)]*)\)", term)
    return said in (term, bare) or said in [a.strip() for x in acro for a in x.split("/")]


ON_TOPIC = 0.1          # below this on every line, an answer says nothing on the question (the hand-read of 22 Dec 2026)


def _lead_of(line: str) -> str:
    """A line's lead: its first two sentences, read whole (a ";" no longer cuts one): the subject and the topic often sit in two clauses or two
    sentences of one answer ("Indian IT companies bill most of their revenue in dollars. The rupee fell from ..." for "How exposed are Indian IT
    companies to the rupee?": A12b's M6-12, BND-10, #873). A paragraph's later sentences are still never read (they match words by chance)."""
    parts = [p for p in _SENTENCE.split(line.strip()) if p.strip()]
    if len(parts) > 1 and len(parts[0].split()) <= 2 and parts[0].rstrip().endswith("."):
        return parts[0] + " " + parts[1]          # a short label ("Profit.", "Fewer traders.") joined to the sentence it heads
    return parts[0] if parts else ""


def on_topic(question: str, answer: str, named: str = "") -> float:
    """0..1: the best line of the answer, each read by its first sentence as a lead is (a later sentence of a pasted paragraph matches words by
    chance: measured on the hand-read, 22 Dec 2026), without the first line's rules about pronouns and fragments. `named`: the company or
    scheme the page is about, for a question that says "the company" or "this fund" (the serve path knows it; the head-to-head asks without a
    page). Pure: tested."""
    question, answer, named = _plain(question), _plain(answer), _plain(named)
    if comparison_unanswered(question, answer):
        return 0.0            # a reply about one side of a comparison does not answer it (the comparisons follow-up)
    best = 0.0
    both = both_stand(question, answer)
    for line in _body(answer):
        tail = ""
        src = _SOURCE_LINE.search(line)
        if src:          # "... Source: SEBI circular, 26 Feb 2026.": the text before it is read; its source names the subject, never the topic
            line, tail = line[:src.start()].strip(), line[src.end():]
        lead = _lead_of(line)
        if lead and not _NOT_LEAD.search(lead) and len(_TABLE_RUN.findall(lead)) < 2:
            cite = _CITE.search(line + " " + tail)
            ctx = ((cite.group(1) if cite else "") + " " + tail).strip()
            got = _score(question, lead, named, ctx, both)
            rest = line[len(lead):].lstrip(" ;") if line.startswith(lead) else ""
            if got < ON_TOPIC and rest:
                # the subject in one clause or sentence, what is asked in the next ("Indian IT companies bill in dollars. The rupee fell from
                # ..."; "SDLs are bonds states issue; they yield more than G-secs"): the two are read together when they name the question's
                # subject or a member of its group (A12b's M6-12, BND-10, #873); a question with neither never reads past its lead
                nxt = _lead_of(rest)
                pair = lead + " " + nxt
                # never a flattened table, a ticker, a source or a question (a pronoun is fine here: "they yield more" points back at the lead)
                clean = not _TABLE_RUN.search(nxt) and "·" not in nxt and not re.search(r"\bsources?\s*:|[?:]\s*$", nxt, re.I)
                if clean and _names_subject(question, pair, named, whole=True):
                    got = _score(question, pair, named, ctx, both)
                elif clean and compared_stand(question, pair):
                    got = max(got, _score(question, pair, named, ctx, both))    # one thing per clause ("ROE divides ...; ROCE divides ..."): read together
            best = max(best, got)
    return best


def _names_subject(question: str, lead: str, named: str = "", whole: bool = False) -> bool:
    """The lead names the question's subject (a distinctive capitalised word of it; with `whole`, every one: "RBI Retail Direct", never
    "RBI" alone) or a member of the group it asks about."""
    subject = subject_of(question) | (_words(named) if named and _DEICTIC.search(question) else set())
    distinct = (subject - _GENERIC_SUBJECT) or subject
    said = _words(lead)
    if distinct and (distinct <= said if whole else distinct & said):
        return True
    return any(names_member(lead, names, syms) for _, names, syms in _groups.asked_groups(question))


# A pasted Learn piece's subject is its doc ("(FinLit Learn: RBI monetary policy › ..."): CBK-03's "the next meeting on 3–5 Feb 2027" names RBI
# only there. The doc name counts for the subject, never for the topic (taken as topic words it let off-topic excerpts through).
_CITE = re.compile(r"\((?:FinLit Learn|FinLit)\s*:?\s*([^›·)]+)")


_SOURCE_LINE = re.compile(r"\bsources?\s*:", re.I)
# A regulator or agency asked about (OWN-AI's measure, 22 Dec 2026: MFD-03 "SEBI's fund categories" hid a line that named the categories): a soft
# subject, not needed when the line carries at least half of what is asked, three words at least.
_AGENCIES = {"sebi", "rbi", "amfi", "imf", "nse", "bse", "mospi", "cbic", "irdai", "pfrda", "fbil", "nsdl", "cdsl", "gstn", "dgft", "nasscom", "siam",
             "fada"}


# The coordinator's decision (22 Dec 2026, 04:10Z): "direct" is not fooled by a lead on another subject, a source or header line, or a figure alone
# (the lead-sentence v1's off-topic leads each scored 4 of 5 for their digit).
_NOT_LEAD = re.compile(r"^(?:#|\||>|q\s*[:.]\s|\(finlit learn)|\bsources?\s*:|:\s*$|\?\s*$|^\*\*[^*]+\*\*[.:]?\s*$|"
                       r"^[\w ,&']{0,40}\b(?:are|is|come|comes) (?:all )?(?:taken )?from\b|^\d*\s*short answers\b|"
                       r"^[\w ,&']{0,40}\b(?:are|is) [\w ]{0,30}'s (?:circulars?|notifications?|releases?|data|reports?)\b|"
                       # a lead that opens on a pronoun points at something the answer never named ("Its net profit rose 5.6%...")
                       # (in its own case: "IT - Software, the latest quarter ..." names the IT industry, never the pronoun "it": M6-10, dry run 2)
                       r"^(?-i:(?:[Ii]ts|[Ii]t|[Tt]hey|[Tt]heir|[Tt]hese|[Tt]hose|[Tt]his(?! (?:month|week|year|quarter|financial|fiscal|calendar)\b)))\b|"
                       # a fragment of a longer text: an enumeration or a continuation ("Third, rates rose:", "SEBI also cut..."), or a list's intro
                       r"^(?:first|second|third|fourth|fifth|finally|also|and|but|so|then|moreover|besides)\b|^\S+ also\b|^\d+ (?:short )?answers\b|"
                       r"^(?:plain |short )?definitions? of\b", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s{1,8}(?=[A-Z0-9₹(\"'])|\s{0,8};\s{1,8}")
_FULL_STOP = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9₹(\"'])")       # sentence ends only: a lead's ";" clauses stay together
_PAST = {"sold": "sell", "bought": "buy", "grew": "grow", "rose": "rise", "fell": "fall", "paid": "pay", "won": "win", "spent": "spend",
         "held": "hold", "cut": "cut", "raised": "rais", "lost": "los", "growth": "grow", "growing": "grow", "risen": "rise", "rising": "rise",
         "returned": "return", "returning": "return", "earned": "earn", "earning": "earn", "earnings": "earn", "taxed": "tax", "banking": "bank", "highest": "high", "lowest": "low",
         "higher": "high", "lower": "low", "yielded": "yield", "flowing": "flow", "monthly": "month", "yields": "yield", "closed": "close", "traded": "trade",
         "taxes": "tax"}
# Measures written in capitals (P/E, GDP, FIIs) are what is asked, not who it is about: they count as topic words, never as the subject.
_MEASURES = {"pe", "gdp", "cpi", "wpi", "eps", "roe", "roce", "nim", "npa", "casa", "ipo", "fii", "fpi", "dii", "sip", "nav", "aum", "ebitda",
             "pat", "iip", "etf", "gst", "tds", "tcs-tax", "repo", "crr", "slr", "forex", "msci", "nps", "ppf", "elss", "reit", "invit", "f&o",
             "ltcg", "stcg", "xirr", "cagr", "pb", "ev"}
# Words only a finance question uses (never "share", "interest", "bank", "market", "price", "value", "capital", "rate", "return" or "trade": the
# probe's general questions use those too, "share a meal", "bank of the river", "the price of a mango"). A question with one of them is a finance
# question, and its generic words count as its topic.
_FINANCE = {"equity", "trade", "equitie", "stock", "nifty", "sensex", "fund", "mutual", "sip", "etf", "bond", "yield", "dividend", "profit", "revenue",
            "earn", "sector", "industry", "ipo", "repo", "inflation", "gdp", "rbi", "sebi", "fii", "dii", "fpi", "portfolio", "investor", "invest",
            "investment", "valuation", "margin", "debt", "loan", "deposit", "credit", "npa", "tax", "gst", "fiscal", "rupee", "currency",
            "forex", "commodity", "crude", "insurer", "insurance", "premium", "promoter", "shareholding", "result", "quarter", "crore", "lakh",
            "brokerage", "trading", "demat", "nse", "bse", "listed", "listing", "economy", "economic", "recession", "export", "import", "cagr",
            "capex", "ebitda", "eps", "pe", "pb", "nav", "aum", "xirr", "reit", "invit", "lme", "steel", "cement", "banking", "lender", "nbfc",
            "watchlist", "alert", "screener", "prism", "finlit", "dashboard", "smallcap", "midcap", "largecap", "cap", "turnover", "liquidity",
            "volatility", "derivative", "hedge", "treasury", "coupon", "maturity", "pension", "annuity", "nps", "ppf", "elss",
            "ltcg", "stcg", "capitalisation", "capitalization", "shareholder", "consolidated", "standalone", "subsidiary", "merger",
            "acquisition", "buyback", "qip", "fpo", "sme", "mainboard", "subscription", "allotment", "pledge",
            "guidance", "utilisation", "realisation", "infrastructure", "msme", "fintech", "business"}
# The off-topic probe (22 Dec 2026, 207 general questions against every Learn line FinLit's own path served): with no named subject, these words
# matched finance lines by chance ("the world's largest ocean", "the capital of India", "the value of pi", "players in a football team"). Alone they
# are no evidence that a line is on the question; a line needs one other shared word.
_GENERIC = {"world", "largest", "biggest", "smallest", "most", "best", "highest", "lowest", "longest", "tallest", "deepest", "oldest",
            "fastest", "richest", "many", "much", "record", "value", "price", "rate", "grow", "share", "company", "market", "year", "change",
            "time", "today", "current", "new", "high", "low", "first", "last", "number", "way", "make", "made", "work", "use", "good", "top",
            "big", "small", "long", "old", "total", "average", "level", "part", "capital", "interest", "bank", "money", "point", "line",
            "table", "order", "start", "end", "set", "run", "data", "list", "cost", "pay", "buy", "sell", "rise", "fall", "win", "hold",
            "earn", "return", "doing", "learn", "plan", "free", "day", "month", "week", "hour", "real", "true", "type", "unit", "size",
            "trade", "develop", "has", "have", "had", "does", "did", "get", "got", "give", "take", "show", "tell", "know", "need", "want",
            "go", "come", "see", "look", "find", "keep", "calculate", "calculation", "compute", "mean", "define", "explain", "balance"}
# Two words that are finance together though neither is alone (CBK-10, dry run 2, 23 Dec 2026: "What is the neutral interest rate, and where do
# central banks think it is?" scored its own Learn FAQ answer 0: "interest", "rate" and "bank" are kept out of _FINANCE for "bank of the river",
# so "central" had to be in the line too). The question stays a general one (its own other words must all be in the line), the pair only stops
# asking for its own words. Only pairs no general question uses, and only those that say how a question asks, never what it is about ("term
# life cover", "capital gains", "balance of payments" are the subject: PFT-10's glossary line on premiums stays hidden).
_FINANCE_PHRASE = re.compile(r"\b(?:interest rates?|central banks?|policy rates?|rate (?:cuts?|hikes?))\b", re.I)

# MKT-27 (the coordinator, 26 Dec 2026): "the difference between price return and total return indices" kept no word of its own, as "price",
# "return" and "total" are generic, and every reply scored 0. A generic word that is part of one of the two things compared is the question's
# own. Bounded spans and literal words only (CodeQL).
_COMPARED = re.compile(r"\bdifference between (?P<a>[^?.,;]{1,60}?) and (?P<b>[^?.,;]{1,60})|\bcompare (?P<c>[^?.,;]{1,60}?) (?:and|with|to) "
                       r"(?P<d>[^?.,;]{1,60})|(?P<e>[^?.,;]{1,40}) (?:vs\.?|versus) (?P<f>[^?.,;]{1,40})", re.I)


def compared(question: str) -> list:
    """The content words of each of the two things a question compares ([{price, return}, {total, return, indice}]); empty when it compares
    nothing. Pure: tested."""
    q = " ".join((question or "").split())
    m = _COMPARED.search(q) if len(q) <= 300 else None
    if not m:
        return []
    out = []
    for span in (g for g in m.groups() if g):
        words = set()
        for w in _words(span):
            words |= set(w.split("-")) if "-" in w else {w}
        if words:
            out.append(words)
    return out


def _tokens(text: str) -> list:
    """The text's words in order, each read the way _words reads it (singular, past forms mapped), compounds split."""
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower().replace("'s", "")):
        w = _PAST.get(w, w)
        out.append(w[:-3] + "y" if len(w) > 4 and w.endswith("ies") else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def compared_seqs(question: str) -> list:
    """Each compared thing's content words in the question's order (["market", "order"], ["limit", "order"]). Pure."""
    q = " ".join((question or "").split())
    m = _COMPARED.search(q) if len(q) <= 300 else None
    if not m:
        return []
    out = []
    for span in (g for g in m.groups() if g):
        keep = set().union(*(set(w.split("-")) for w in _words(span))) if _words(span) else set()
        seq = [t for t in _tokens(span) if t in keep and t not in ("indice", "index")]
        if seq:
            out.append(seq)
    return out


def stands_together(seq: list, text: str) -> bool:
    """The words of one compared thing side by side in the text, in the question's order, at most one word between each two. Pure: tested."""
    toks = _tokens(text)
    for i, t in enumerate(toks):
        if t != seq[0]:
            continue
        at, ok = i, True
        for w in seq[1:]:
            nxt = next((j for j in range(at + 1, min(at + 3, len(toks))) if toks[j] == w), None)
            if nxt is None:
                ok = False
                break
            at = nxt
        if ok:
            return True
    return False


def compared_generic(question: str) -> set:
    """The generic words (_GENERIC) inside the two things a question compares ("price return and total return": price, return, total). Pure."""
    return set().union(*compared(question)) & _GENERIC if compared(question) else set()


_NOT_SUBJECT = {"india", "indian", "i", "nse", "bse"}       # the exchange is where, never what: "NSE sectors" (T1)
_GENERIC_SUBJECT = {"bank", "banks", "life", "insurance", "financ", "finance", "fund", "funds", "group", "ltd", "limited", "industri", "industries",
                    "motor", "motors", "company", "corporation", "corp", "services", "servic",
                    # capitalised words that name no one on their own ("the President of the United States" is not "states" in a line)
                    "state", "united", "national", "president", "prime", "minister", "world", "new", "south", "north", "east", "west",
                    "great", "republic", "kingdom", "city", "union", "central", "general", "international", "global"}


# A flattened table read as a sentence ("Nil tax up to ₹12 lakh New regime, after rebate Top slab 30% Above ₹24 lakh"): a figure then a capitalised
# word with no punctuation between, more than once.
_TABLE_RUN = re.compile(r"(?:\d%?|lakh|crore|Cr|bn)\s+(?!(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b|(?:Cr|Crore|Lakh|Bn|Mn)\b)[A-Z][a-z]")
# a date is not a cell, nor the unit of an amount ("sold ₹61,084.83 Cr": S0213, 22 Dec 2026)
# "the company's", "this stock", "this fund": the question is about the page's company or scheme; a lead that names one the question never named
# has assumed it (COM-10 answered as Hindustan Unilever).
_DEICTIC = re.compile(r"\b(?:the|this|that)\s+(?:company|stock|bank|fund|scheme|merger|ipo|insurer|share)(?:'s)?\b", re.I)
# "this label", "these companies", "here": a question about the page it is asked on; its own word in a line is enough (S0257, 22 Dec 2026)
_PAGE = re.compile(r"\b(?:this|these|here)\b", re.I)
_NAME = re.compile(r"\b[A-Z][A-Za-z&.'-]*")
_NOT_NAME = {w.lower() for w in """Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec January February March April June July August September October
November December FY Q1 Q2 Q3 Q4 Cr L Rs India Indian RBI SEBI GST GDP NSE BSE US IST TTM The A An It In On At From For Of By To And Or But""".split()}


def _assumes_a_name(question: str, lead: str) -> bool:
    if not _DEICTIC.search(question) or subject_of(question):
        return False
    asked = {w.lower() for w in re.findall(r"[A-Za-z]+", question)}
    names = _NAME.findall(lead)
    for i, w in enumerate(names):
        base = re.sub(r"(?:'s|[.'&-])+$", "", w).lower()
        if not base or base in _NOT_NAME or base in asked or base.rstrip("s") in asked:
            continue
        if lead.startswith(w) and not (w.isupper() and len(w) > 1) and not re.match(re.escape(w) + r"\s+(?:&\s+)?[A-Z]", lead):
            continue                       # a sentence's first word, alone: an ordinary word written with a capital
        return True
    return False


# Words a finance question asks with that are neither common nor finance's own nouns: how it asks (compare, affect, expect, latest, quickly)
# and the economy's plain words (government, spending, outlook, peer, trend). With _GENERIC and _FINANCE they leave a question's "own" words,
# the ones only an off-topic question has ("football", "cactus", "mango"): measured on OWN-AI's real answers and the off-topic probe, 22 Dec 2026.
_FRAME = {"compare", "affect", "expect", "expected", "reach", "changed", "help", "add", "apply", "say", "receive", "measure", "collect", "open",
          "done", "jump", "cut", "buying", "selling", "linked", "placed", "rated", "quickly", "fast", "far", "actually", "not", "latest", "next",
          "little", "lot", "global", "monthly", "weekly", "yearly", "annual", "active", "provisional", "due", "reliable", "government",
          "spending", "spend", "expenditure", "outlook", "release", "trend", "management", "guiding", "guidance", "peer", "flow", "account",
          "theme", "group", "chain", "leader", "council", "meeting", "band", "figure", "holding", "own", "fallen", "us", "mid-size", "textile",
          "home-loan", "sym", "w", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "affected", "impact",
          "guide", "read", "understand", "think", "check", "doing", "happened", "future", "risk", "safe", "cheap", "expensive",
          "worth", "main", "behind", "ahead", "against", "versus", "since", "ago", "recent", "recently", "now", "still", "yet", "again", "back"}

_SAME = [(re.compile(r"\bforeign (?:portfolio |institutional )?(?:investors?|institutions?)\b|\bforeign institutional\b"), " fii "),
         (re.compile(r"\bdomestic (?:institutional )?(?:investors?|institutions?)\b|\bdomestic institutional\b"), " dii "),
         (re.compile(r"\bforeign exchange\b"), " forex "), (re.compile(r"\bcrude oil\b"), " crude "),
         (re.compile(r"\bmoney plants?\b"), " moneyplant "),      # a houseplant, not money
         # a subject's own abbreviation ("SDLs" for state development loans: BND-10, #873) and the long forms of measures written short
         (re.compile(r"\bstate development loans?\b"), " sdl "), (re.compile(r"\bgovernment securit(?:y|ies)\b"), " g-sec "),
         (re.compile(r"\btreasury bills?\b"), " t-bill "), (re.compile(r"\bcommercial papers?\b"), " cp "),
         (re.compile(r"\bcertificates? of deposits?\b"), " cd "), (re.compile(r"\bnon[- ]convertible debentures?\b"), " ncd "),
         (re.compile(r"\breturn on equity\b"), " roe "), (re.compile(r"\breturn on capital employed\b"), " roce "),
         (re.compile(r"\bearnings per share\b"), " eps "), (re.compile(r"\bnet asset value\b"), " nav "),
         (re.compile(r"\bassets under management\b"), " aum "), (re.compile(r"\bnet interest margin\b"), " nim "),
         (re.compile(r"\bnon[- ]performing assets?\b"), " npa "), (re.compile(r"\bcompound annual growth rate\b"), " cagr "),
         # a concept's formula names the concept (EDU-10: "ROE = net profit margin x asset turnover x equity multiplier" is the DuPont breakdown)
         (re.compile(r"\bmargin\b.{0,60}\bturnover\b.{0,60}\b(?:equity multiplier|leverage)\b"), "\\g<0> dupont ")]


def _plain(text: str) -> str:
    """HTML entities undone, twice-escaped ones too: the Learn pieces are stored escaped, so a served answer can read "F&amp;amp;O" (OWN-AI,
    22 Dec 2026: TRD-20 and REG-01 hidden because "f&amp;amp;o" never matched the question's F&O)."""
    for _ in range(3):
        if "&" not in text:
            break
        text = html.unescape(text)
    return text


def _words(text: str) -> set:
    """The text's content words as written (singular, past forms of common verbs mapped), not stemmed: a stem joins words that mean different
    things ("funded" and "Mutual Fund" both stem to "fund")."""
    keep = content(text)
    out = set()
    low = re.sub(r"\bp\s*/\s*e\b", "pe", re.sub(r"\bp\s*/\s*b\b", "pb", (text or "").lower()))
    for long_, short in _SAME:          # one thing, two names: "foreign institutions" is FIIs, "foreign exchange" is forex
        low = long_.sub(short, low)
    keep = keep | content(low)
    for w in re.findall(r"[a-z0-9]+(?:[&.-][a-z0-9]+)*", low.replace("'s", "")):
        if keep & content(w):
            w = _PAST.get(w, w)
            out.add(w[:-3] + "y" if len(w) > 4 and w.endswith("ies") else w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


# a period is when, never what: "the October 2024 bonus", "FY21", "Q2" are no subject a line must name (Q5, dry run 2: "October" made the
# answer that worked Reliance's EPS CAGR read as off its subject)
_PERIOD = re.compile(r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
                     r"dec(?:ember)?|fy'?\d{2,4}|cy\d{2,4}|q[1-4]|h[12])", re.I)


_LED = re.compile(r"-(?:led|based|linked|backed|owned|focused)$", re.I)


def subject_of(question: str) -> set:
    """The question's subject words: the ones written with a capital (a company, index, scheme, agency or named concept), not the sentence's
    first word and not "India". Pure: tested."""
    out = set()
    question = re.sub(r"\b[Pp]\s*/\s*([EeBb])\b", lambda m: "P" + m.group(1).upper(), question or "")   # "P/E" is one measure, not "P" and "E"
    for i, w in enumerate(re.findall(r"[A-Za-z][\w'&.-]*", question)):
        if i and (w[0].isupper() or any(c.isupper() for c in w[1:])) and not _PERIOD.fullmatch(w):
            out |= _words(_LED.sub("", w))      # "DII-led" names the DIIs (T1)
    return {w for w in out if len(w) > 1} - _NOT_SUBJECT - _MEASURES


def direct_of(question: str, first: str) -> float:
    """0..1: how far the first line's first sentence answers the question. Never a source, header, table or FAQ line; it must name the question's subject (its
    distinctive capitalised words, any one of them) and enough of what is asked (at least a quarter of the other content words, and one at
    least); a figure then lifts it to 0.8. Never a flattened table, and never a company the question did not name when it asks about "the company". A line that names the subject but little of the topic gets half its share. Pure: tested."""
    question, first = _plain(question), _plain(first)
    lead = _SENTENCE.split(first.strip(), maxsplit=1)[0]          # the lead is the first sentence: a paragraph matches words by chance
    if _NOT_LEAD.search(lead) or _NOT_LEAD.search(first.strip()) or len(_TABLE_RUN.findall(lead)) >= 2 or _assumes_a_name(question, lead):
        return 0.0
    if comparison_unanswered(question, first):
        return 0.0
    return _score(question, lead, both_compared=both_stand(question, first))


def both_stand(question: str, reply: str) -> bool:
    """Whether the reply names both things the question compares, each standing together (stands_together) somewhere in it. Pure: tested."""
    seqs = compared_seqs(question)
    return len(seqs) >= 2 and all(stands_together(seq, reply) for seq in seqs[:2])


# The comparisons follow-up (the coordinator, 27 Dec 2026): a comparison is answered only by a reply where BOTH things stand, on every
# comparison, not only on generic words ("bond and debenture" against a line on bond yields; "promoter holding and public holding" against one
# company's promoter holding). A side that is a period ("this year and last year") or the peer group ("with its peers") is no second thing a
# reply names; neither is checked.
_PERIOD_SIDE = {"last", "previous", "prior", "earlier", "year", "quarter", "month", "week", "ago", "before", "today", "now", "then", "fy", "q1",
                "q2", "q3", "q4", "h1", "h2"}
_PEER_SIDE = {"peer", "rival", "competitor", "industry", "sector", "market", "index", "nifty", "sensex", "other", "average", "benchmark"}


# One thing under its other name (the coordinator, 27 Dec 2026): SIP and systematic investment plan, ROE and return on equity, TCS and Tata
# Consultancy Services. From lists FinLit already holds only: the Glossary's own names and aliases, and the company list's names and symbols
# (companies.ALIASES always; the loaded company list when this process holds it). Both directions. A short form (one word: an acronym or a
# symbol) counts only as written in capitals ("idea" is no Vodafone Idea, "sip" of tea no SIP); a longer name in any case. No threshold moves.
def _form(text: str) -> Optional[Tuple[Tuple[str, ...], bool]]:
    """(tokens, needs capitals) for one name, or None: no digits, one to six words, a one-word form of two letters or more (read in capitals
    only: "FD", "SBI")."""
    toks = tuple(_tokens(text))
    if not toks or len(toks) > 6 or any(any(c.isdigit() for c in t) for t in toks):
        return None
    if len(toks) == 1 and len(toks[0]) < 2:
        return None
    return toks, len(toks) == 1


@lru_cache(maxsize=1)
def _glossary_groups() -> Tuple[Tuple[Tuple[Tuple[str, ...], bool], ...], ...]:
    try:
        from .pages import glossary_terms
        terms = glossary_terms()
    except Exception:
        return ()
    out = []
    for t in terms:
        name = str(t.get("term") or "")
        names = [re.sub(r"\s*\([^()]*\)\s*", " ", name)] + re.findall(r"\(([^()]*)\)", name) + [str(a) for a in t.get("aliases") or []]
        forms = {f for f in (_form(n) for n in names) if f}
        # a one-word form must be an acronym as the Glossary writes it (in capitals), never a plain word ("Step-up")
        forms = {f for f in forms if not f[1] or any(n.strip().isupper() and tuple(_tokens(n)) == f[0] for n in names)}
        # two different acronyms under one entry ("NSE", "BSE" under the stock exchange) name a kind, not one thing: never a synonym
        if len({f[0] for f in forms}) >= 2 and sum(1 for f in forms if f[1]) <= 1:
            out.append(tuple(sorted(forms)))
    return tuple(out)


_COMPANY_GROUPS: Dict[str, Any] = {"at": None, "groups": ()}


def _company_groups() -> Tuple[Tuple[Tuple[Tuple[str, ...], bool], ...], ...]:
    try:
        from . import companies as C
    except Exception:
        return ()
    at = C._cache.get("at")
    if _COMPANY_GROUPS["at"] == at and _COMPANY_GROUPS["groups"]:
        return _COMPANY_GROUPS["groups"]
    by: Dict[str, set] = {}
    for code, (sym, name) in (C._cache.get("codes") or {}).items():
        if code != sym:
            continue                                   # a BSE code is no name a reply writes
        forms = by.setdefault(sym, set())
        for f in (_form(sym), _form(C.name_key(name))):
            if f:
                forms.add(f)
    for alias, val in C.ALIASES.items():
        for sym in C.alias_symbols(val):
            f, g = _form(alias), _form(sym)
            forms = by.setdefault(sym, set())
            forms |= {x for x in (f, g) if x}
    groups = tuple(tuple(sorted(v)) for v in by.values() if len({f[0] for f in v}) >= 2)
    _COMPANY_GROUPS.update(at=at, groups=groups)
    return groups


_INDEX: Dict[str, Any] = {"key": None, "by": {}}


def _groups_with(tokens: set) -> list:
    """The name groups any of whose names starts with one of these tokens (an index over both lists, rebuilt when the company list changes)."""
    gl, co = _glossary_groups(), _company_groups()
    key = (id(gl), id(co))
    if _INDEX["key"] != key:
        by: Dict[str, list] = {}
        for g in gl + co:
            for f in g:
                by.setdefault(f[0][0], []).append(g)
        _INDEX.update(key=key, by=by)
    seen, out = set(), []
    for t in tokens:
        for g in _INDEX["by"].get(t, ()):
            if id(g) not in seen:
                seen.add(id(g))
                out.append(g)
    return out


def _stands_form(form: Tuple[Tuple[str, ...], bool], text: str) -> bool:
    toks, caps = form
    if caps:
        return bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(toks[0].upper()) + r"s?(?![A-Za-z0-9])", text or ""))
    return stands_together(list(toks), text)


def other_names(question: str, text: str) -> set:
    """The question's own words for each thing it names that the text names under another of its names (a Glossary term or a company,
    both directions): only what the question asked, never every alias of what the text says. Pure apart from the Glossary and the loaded
    company list: tested."""
    out: set = set()
    have, asked = set(_tokens(text)), set(_tokens(question))
    for group in _groups_with(asked):
        if not any(f[0][0] in have for f in group):
            continue
        in_q = [f for f in group if _stands_form(f, question)]
        if in_q and any(_stands_form(f, text) for f in group if f not in in_q):
            for f in in_q:
                out |= _words(" ".join(f[0]))
    return out


def _as_other_name(seq: list, reply: str) -> bool:
    """One compared thing standing in the reply under another of its names."""
    t = tuple(seq)
    content = lambda toks: tuple(x for x in toks if _words(x))     # noqa: E731  (a side keeps content words only: "state bank india")
    for group in _groups_with({t[0]} if t else set()):
        if any(f[0] == t or content(f[0]) == t for f in group):
            if any(_stands_form(f, reply) for f in group if f[0] != t and content(f[0]) != t):
                return True
    return False


def _side_core(seq: list, left: bool) -> list:
    """The words of one compared thing that a reply must name together: its last two for the first thing ("choose a fixed rate" → fixed rate),
    its first two for the second ("floating rate loan" → floating rate; "Tata Motors on growth" → tata motor)."""
    return seq[-2:] if left else seq[:2]


def _side_stands(question: str, seq: list, reply: str, left: bool) -> bool:
    core = _side_core(seq, left)
    if stands_together(core, reply) or _as_other_name(core, reply) or _as_other_name(seq, reply):
        return True
    names = {w.lower() for w in _NAME.findall(question or "")} - _NOT_NAME
    named = [w for w in core if w in names and w not in _GENERIC_SUBJECT]
    return bool(named) and any(w in _tokens(reply) for w in named)     # a company named by one of its words ("Maruti" for Maruti Suzuki)


_COMPARING = {"compare", "compared", "comparison", "comparing", "difference", "different", "differ", "between", "versus", "vs", "against"}
_CRITERION = re.compile(r" (?:on|in terms of|by|across|over|for|when it comes to) ", re.I)


def compared_sides(question: str) -> list:
    """compared_seqs, with the criterion cut from each thing ("Compare TCS and Infosys on margins": tcs, infosys; never "infosys margin"). Pure."""
    q = " ".join((question or "").split())
    m = _COMPARED.search(q) if len(q) <= 300 else None
    if not m:
        return []
    out = []
    for span in (g for g in m.groups() if g):
        span = _CRITERION.split(f" {span} ", maxsplit=1)[0]
        keep = set().union(*(set(w.split("-")) for w in _words(span))) if _words(span) else set()
        seq = [t for t in _tokens(span) if t in keep and t not in ("indice", "index")]
        if seq:
            out.append(seq)
    return out


def comparison_unanswered(question: str, reply: str) -> bool:
    """True when the question compares two things and the reply does not name both, each standing together (a company by a word of its
    name); False when it compares nothing, or one side is a period or the peer group. Pure: tested."""
    return compared_stand(question, reply) is False


def compared_stand(question: str, reply: str) -> Optional[bool]:
    """None when the question compares no two things the reply must name (nothing compared, or a period or peer side); else whether both
    stand in the reply. Pure: tested."""
    seqs = compared_sides(question)
    if len(seqs) < 2:
        return None
    a, b = seqs[0], seqs[1]
    if any(set(x) <= _PERIOD_SIDE | {w for w in x if w.isdigit()} or set(x) <= _PEER_SIDE for x in (a, b)):
        return None
    return _side_stands(question, a, reply, True) and _side_stands(question, b, reply, False)


def _score(question: str, text: str, named: str = "", context: str = "", both_compared: bool = False) -> float:
    """The core of the test: the text names the question's subject (any distinctive capitalised word of it; a word the text starts the same way
    counts, "Fed" for "Federal") and enough of what it asks (a quarter of the other content words, one at least); a figure lifts it to 0.8."""
    said = _words(text)
    said = said | other_names(question, text)  # a thing under its other name (SIP / systematic investment plan, TCS / Tata Consultancy Services)
    subject = subject_of(question) | (_words(named) if named and _DEICTIC.search(question) else set())
    distinct = subject - _GENERIC_SUBJECT
    if subject and not distinct and not subject <= _words(text) | _words(context):
        return 0.0            # a name of common words only ("the United States", "State Bank"): all of them, never one ("states" in a line)
    distinct = distinct or subject
    for span, names, syms in _groups.asked_groups(question):
        if names_member(text, names, syms):
            said = said | span      # a member of the asked group stands for the group's words (Persistent for "IT services companies": #873)
    around = said | _words(context)
    topic = _words(question) - subject - _NOT_SUBJECT
    # a compound asked is asked part by part ("the rupee-dollar rate": the rupee and the dollar, M6-12, #873); a line's compounds stay whole
    topic = {p for w in topic for p in ((w,) if not ("-" in w and all(len(x) >= 4 and x.isalpha() for x in w.split("-"))) else w.split("-"))}
    if compared_stand(question, text):
        topic -= _COMPARING       # "Compare SBI and HDFC Bank" asks the two things, not "compare" (both stand: the names decide, as for a name alone)
    hits = len(topic & said)
    share = hits / len(topic) if topic else 1.0
    soft = bool(distinct) and distinct <= _AGENCIES and share >= 0.5 and hits >= 3      # "SEBI's fund categories": a line naming the categories need not name SEBI
    # a short name matches its long form ("Fed" for "Federal"); a longer word must match whole ("states" is not "statements")
    if distinct and not soft and not any(w in around or (3 <= len(w) <= 4 and any(x.startswith(w) for x in said)) for w in distinct):
        return 0.0
    if not topic:         # the question is a name and nothing else ("What was the Industrial Revolution?"): every word of it, never one;
        # of three or more, all but one ("Sector Rotation and Sector Pulse" answered on Sector Rotation: S0214, 22 Dec 2026)
        if len(distinct - around) > (1 if len(distinct) >= 3 else 0):
            return 0.0
        return 0.8 if re.search(r"\d", text) else 0.6
    asked = topic & _MEASURES
    if asked and not asked & around:
        return 0.0            # a measure asked (P/E, GDP): a line without it is about something else, whatever words it shares ("ratio")
    if not subject and not _words(question) & _FINANCE:
        # nothing named and no word of finance: the question's own words, those neither common nor how a finance question asks ("football",
        # "cactus", "state", "music"), decide: every one of them in the text, or two (the off-topic probe and OWN-AI's real answers, 22 Dec 2026)
        # a pair that is finance together ("central bank", "interest rate") is how the question asks, not what it is about: its words leave
        # the question's own, so the rest ("neutral") decides
        how = {w for m in _FINANCE_PHRASE.finditer(question) for w in _words(m.group(0))}
        # MKT-27 (the coordinator, 27 Dec 2026): a generic word inside a compared thing counts only when the reply names BOTH things
        # compared, each standing together (both_compared); a reply about one side reads as main reads it
        kept = compared_generic(question) if both_compared else set()
        own = {w for w in topic - (_GENERIC - kept) - _FRAME if not w.isdigit()}
        own = (own - how) or own        # never all of them: "What is the policy rate?" still asks its own words
        if own and not (own <= said or len(own & said) >= 2):
            return 0.0
        page = bool(_PAGE.search(question)) and bool(own) and own <= said
        if len(topic) == 1 and not page:
            return 0.0        # one word asked and nothing of finance ("the capital of India", "how many states"): too little to tell
        if own and len(topic) > 1 and hits < 2 and not page:
            return 0.0        # its own word alone in a line ("states" for "the largest state by area"), nothing else of it: chance
    elif not subject:
        # a finance question that names no company ("how does the repo rate reach banks?"): its rate, market, share and price ARE the topic,
        # so they count; one shared word alone is still chance (OWN-AI's measure of real answers, 22 Dec 2026: a stricter rule hid ~52)
        if hits < max(1, -(-len(topic) // 4)) and hits < 2 and not topic & said & (_FINANCE | _MEASURES):
            return 0.0        # one shared word is chance unless it is the question's finance word ("margin" for "how have margins changed")
    if hits < max(1, -(-len(topic) // 4)):
        return 0.5 * share
    return max(share, 0.8 if re.search(r"\d", text) else 0.0)