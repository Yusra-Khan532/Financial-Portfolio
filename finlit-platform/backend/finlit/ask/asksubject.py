"""The subject of a question, and whether a piece of text speaks of it (the coordinator, 27 Dec 2026, reading the 107 general documents): a
question's subject is its Glossary term when it names one ("repo rate", "SIP", "put-call ratio"), else its rarest content word among the
questions FinLit's Learn FAQs answer; general words (Nifty, market, India, fund, stock, share, company) are never a subject. A closest question
is offered, a pair chosen and a block shown only when it speaks of that subject. Pure apart from the Glossary and the Learn pack (read once)."""
from __future__ import annotations

import html
import re
from functools import lru_cache
from typing import Dict, List, NamedTuple, Tuple


class Subject(NamedTuple):
    """A question's subject: word stems, and whether every one must stand (a Glossary term, a name) or any one (the rarest words)."""
    words: Tuple[str, ...]
    any: bool = False
    also: Tuple[str, ...] = ()          # another way the same thing is written ("foreign investors" for FII)

    def __bool__(self) -> bool:
        return bool(self.words)


SAME_AS = {"fii": ("foreign investor", "foreign portfolio", "fpi"), "fpi": ("foreign investor", "foreign portfolio", "fii"),
           "dii": ("domestic institution",), "mf": ("mutual fund",), "gdp": ("gross domestic product", "india grow", "india grew", "economy grew", "economy grow"), "cpi": ("consumer price",),
           "sip": ("systematic investment",), "etf": ("exchange-traded fund", "exchange traded fund")}

GENERAL = {"nifty", "sensex", "market", "markets", "india", "indian", "fund", "funds", "stock", "stocks", "share", "shares", "company",
           "companies", "price", "prices", "money", "rate", "rates", "year", "years", "month", "today", "now", "latest", "last", "next", "data",
           "figure", "figures", "investor", "investors", "economy", "much", "many", "change", "changed", "happen", "happened", "show", "shows",
           "week", "point", "points", "five", "little", "help", "open", "charge", "charges", "expected", "grow", "telling", "big",
           "rbi", "sebi", "us", "fed", "imf", "government", "country", "countries", "world", "global", "sector", "industry", "new", "high", "low"}
_GENERIC_TERMS = {"peers", "trend", "account", "return", "returns", "growth", "margin", "debt", "profit", "revenue", "sales", "value", "risk",
                  "capital", "income", "equity", "fund", "funds", "stock", "share", "market", "index", "price", "rate", "yield", "tax", "cost"}
_STOP = set("what which when where does about with from that this have will there their much many most more than into over under the and for "
            "are how why who is it its of to in on a an do did can could would should my me i you your our between explain explained example "
            "simple tell give list compare some top item items way ways kind kinds use uses used or nor according sudden suddenly often usually really "
            "actually currently recently mostly typically generally exactly also still ever just even so affect affects affected work works get gets "
            "getting got make makes mean means matter matters drive drives drove driven driving doing done far hold holds held as".split())
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&'/-]{1,}")


def stem(word: str) -> str:
    w = word.lower().strip("'")
    if len(w) > 4 and w.endswith("ies"):                 # "duties" is "duty", "economies" "economy"
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):     # "slabs" is "slab"
        w = w[:-1]
    if w.startswith("inter") and len(w) > 6:             # "inter" is a prefix, not a stem: "intervene", "interest" and "international" are
        return w[:7]                                      # three words ("interve", "interes", "interna"; the coordinator, 27 Dec 2026)
    return w[:5] if len(w) > 4 else w


def words(text: str) -> List[str]:
    out = (re.sub(r"['’]s$", "", m.group(0)) for m in _WORD.finditer((text or "").replace("’", "'")))       # "RBI's" is "RBI"
    return [w for w in out if len(w) > 1 and w.lower() not in _STOP]


@lru_cache(maxsize=1)
def _frequency() -> Dict[str, int]:
    """How many of the Learn pack's FAQ questions carry each word stem (read once)."""
    out: Dict[str, int] = {}
    try:
        import json
        from ..learn import pack
        docs = [pack.doc(d, v) or {} for d, v in pack.keys()] + [json.loads(p.read_text(encoding="utf-8")) for p in pack.concept_files().values()]
    except Exception:  # noqa: BLE001
        return out
    seen = set()
    for d in docs:
        for s in d.get("sections") or []:
            for q in re.findall(r"<summary>(.{3,300}?)</summary>", str(s.get("body_html") or ""), re.S):
                q = html.unescape(re.sub(r"<[^>]{0,300}>", " ", q))
                if q in seen:
                    continue
                seen.add(q)
                for st in {stem(w) for w in words(q)}:
                    out[st] = out.get(st, 0) + 1
    return out


def _glossary_term(question: str) -> Tuple[str, ...]:
    """The Glossary term the question names (a phrase, an acronym, or one word no general word), the rarest among the Learn FAQs' questions
    when several stand; () for none."""
    try:
        from .explain import _gloss_phrases
        phrases = _gloss_phrases()
    except Exception:  # noqa: BLE001
        return ()
    low = " " + " ".join(re.sub(r"[^a-z0-9%&/'-]+", " ", (question or "").lower()).split()) + " "
    freq = _frequency()
    found = []
    for k, _t, acronym in phrases:
        if f" {k} " in low or (acronym and f" {k}s " in low):
            if " " in k:                                    # a phrase is the term whole ("fund of funds"), less its stop words and numbers
                ws = [w for w in k.split() if w not in _STOP and not w.isdigit() and w not in ("rbi", "sebi", "us")]
                if not ws or all(w in GENERAL for w in ws):
                    continue
                ws = [w for w in ws if w not in GENERAL]           # "government bond" speaks of a bond; "repo rate" of the repo
            elif acronym or (k not in _GENERIC_TERMS and k not in GENERAL):
                ws = [k]
            else:
                continue
            found.append(tuple(ws))
    if not found:
        return ()
    return min(found, key=lambda t: (min(freq.get(stem(w), 0) for w in t), len(t)))


def _before(question: str, word: str, term: Tuple[str, ...]) -> bool:
    """Whether a word stands in the question before the term's first word: the thing asked about first ("How does a rise in crude affect
    the fiscal deficit?"), not a detail asked after the term ("What is inflation targeting, and what is the target band?")."""
    low = [stem(w) for w in re.findall(r"[A-Za-z][A-Za-z0-9&'/-]*", (question or "").lower())]
    at = [low.index(stem(t)) for t in term if stem(t) in low]
    return stem(word) in low and (not at or low.index(stem(word)) < min(at))


def subject(question: str) -> Subject:
    """The question's subject: its Glossary term's words (all must stand), else a name it gives, else its three rarest content words that are
    no general word (any one may stand); empty for none. Pure apart from the Glossary and the Learn pack: tested."""
    question = _STRAIT.sub("Taiwan", question or "")      # CTY-TW-04: "cross-strait tensions" are Taiwan's, never the word "cross"
    term = _glossary_term(question)
    freq = _frequency()
    rarest = min((w for w in words(question) if w.lower() not in GENERAL and len(w) > 2 and not w.isdigit()),
                 key=lambda w: (freq.get(stem(w), 0), -len(w)), default=None)
    if term and rarest is not None and stem(rarest) not in {stem(w) for w in term} and freq.get(stem(rarest), 0) < min(
            freq.get(stem(w), 0) for w in term) and _before(question, rarest, term):
        term = ()                                         # the thing asked about first is rarer than the term the sentence carries (CMD-04: crude)
    if term:
        return Subject(tuple(stem(w) for w in term), False, SAME_AS.get(term[0].lower(), ()) if len(term) == 1 else ())
    try:                                                  # a name the question gives (China, Germany, Taiwan) before any other word
        from .ontopic import subject_of
        names = [w for w in subject_of(question) if w.lower() not in GENERAL and len(w) > 2]
    except Exception:  # noqa: BLE001
        names = []
    if names:
        return Subject((stem(min(names, key=lambda w: (freq.get(stem(w), 0), -len(w)))),), False)
    cands = list({stem(w): w for w in reversed([w for w in words(question) if w.lower() not in GENERAL and len(w) > 2 and not w.isdigit()])}.values())
    if not cands:
        return Subject(())
    order = sorted(cands, key=lambda w: (freq.get(stem(w), 0), -len(w)))           # one stem once ("targeting", "target")
    first = {stem(w) for w in words(_FIRST_CLAUSE.split(question or "", maxsplit=1)[0])}
    lead = next((w for w in order if stem(w) in first), order[0])                     # the thing asked first must stand, not a detail asked after
    rare = [lead] + [w for w in order if w != lead][:2]
    return Subject(tuple(stem(w) for w in rare), True)


_FIRST_CLAUSE = re.compile(r",? and (?=what|why|how|which|when|who|where|is|are|do|does|did|can)|[,;:?] (?=what|why|how|which|when|who|where)", re.I)


def speaks_of(text: str, subj: "Subject") -> bool:
    """Whether a text speaks of a subject: every word of it (or any one, for the rarest words), or one of its other spellings. An empty
    subject is spoken of by any text."""
    if not subj:
        return True
    have = {stem(w) for w in words(text)} | {stem(w.rstrip("s")) for w in words(text)}
    if subj.any:                                          # two of the three rarest words stand; with fewer, the rarest (the thing asked about)
        hit = sum(s in have for s in subj.words) >= 2 if len(subj.words) >= 3 else subj.words[0] in have
    else:
        hit = all(s in have for s in subj.words)
    low = " ".join((text or "").lower().split())
    return hit or any(a in low for a in subj.also)


PLACES = {"india": "india", "indian": "india", "us": "us", "usa": "us", "america": "us", "american": "us", "china": "china",
          "chinese": "china", "japan": "japan", "japanese": "japan", "euro": "euro area", "europe": "euro area", "european": "euro area",
          "uk": "uk", "britain": "uk", "british": "uk", "germany": "germany", "german": "germany", "taiwan": "taiwan", "korea": "korea",
          "world": "world", "global": "world", "worldwide": "world"}


def clause_subjects(question: str) -> List["Subject"]:
    """The subject of each clause after the first ("..., and what drove food inflation?"), none empty: a line answering a later part speaks of
    what was asked too."""
    parts = _FIRST_CLAUSE.split(question or "")
    return [x for x in (subject(c) for c in parts[1:] if c.strip()) if x]


def speaks_of_question(text: str, question: str, subj: "Subject") -> bool:
    """Whether a text speaks of the question's subject, or of the subject of one of its later clauses."""
    return speaks_of(text, subj) or any(speaks_of(text, x) for x in clause_subjects(question))


def places(text: str) -> set:
    """The countries (or the world) a text names."""
    toks = re.findall(r"[A-Za-z]+", (text or "").replace("’", "'"))
    got = {PLACES[t.lower()] for t in toks if t.lower() in PLACES and (t.lower() != "us" or t == "US")}
    return got | ({"taiwan", "china"} if _STRAIT.search(text or "") else set())   # CTY-TW-04: "cross-strait" names Taiwan and China


_STRAIT = re.compile(r"\bcross[- ]strait\b|\btaiwan strait\b", re.I)


def place_clash(question: str, text: str) -> bool:
    """Whether a text speaks of another country (or the world) than the one the question names (the coordinator: a line on world reserves is
    not India's): the question names places, the text names some, and none is the question's."""
    q, t = places(question), places(text)
    return bool(q) and bool(t) and not (q & t)


def a_part_for_the_whole(question: str, asked: str) -> bool:
    """Whether a pair's question asks of a part where the member asked of the whole ("Are India's IT exports growing?" for "How did India's
    services exports grow?"): the word before the question's head noun differs, the head noun the same."""
    qraw = re.findall(r"[A-Za-z]+", question or "")
    qw = [w.lower() for w in qraw]
    raw = re.findall(r"[A-Za-z]+", asked or "")
    aw = [w if (w.isupper() and len(w) > 1) else w.lower() for w in raw]           # "IT" is a word, not "it"
    for k in range(1, len(qw)):
        head, mod = qw[k], qw[k - 1]
        if not qraw[k - 1].islower():                     # a name or acronym before the noun ("VCB policy rate") is no part of it
            continue
        # a stop word ("affect") is no head noun (CTY-TW-04: "tensions affect" is no part of "Taiwan affect")
        if len(head) > 4 and head not in GENERAL and head not in _STOP and mod not in _STOP and mod not in GENERAL and len(mod) > 2 and head in aw:
            j = aw.index(head)
            if j and aw[j - 1].lower() != mod and aw[j - 1] not in _STOP and mod not in [x.lower() for x in aw]:
                return True
    return False


# The head noun asked (the coordinator, 28 Dec 2026, run 7 B: "a one- or two-word overlap still passes when the asked head noun (yield,
# switch, category, KYC, stimulus, exit) isn't in the piece's own question or first sentence"). Weak heads ("rules", "rate", "difference")
# give way to the word before them ("the RBI's KYC rules": KYC).
_WEAK_HEADS = frozenset("rule rules norm norms data figure figures number numbers level levels rate rates thing things way ways kind kinds type "
                        "types step steps detail details list lists amount amounts value values share shares size sizes term terms part parts "
                        "trend trends change changes impact effect effects role model models difference differences made over trending doing "
                        "going moving changing implying happening performing working faring moved changed positioned fared shifted "
                        "evolved behaved done gone report reports release releases reading readings print outlook outlooks forecast forecasts "
                        "prospects picture status situation".split())
_HEAD_CUT = re.compile(r"\s(?:of|for|in|on|to|by|from|since|at|with|against|under|over|between|among|across|per|vs|versus|now|today|this|"
                       r"that|so|as|when|if|right|made|mean|means|work|(?:set|[a-z]{3,20}ed)(?=\sby\b))\b", re.I)   # "the cap set by SEBI": the cap
_AFFECT = r"(?:affect|hit|change|impact|shape|move|drive|reach|influence|help|hurt)"
_HEAD_SHAPES = (
    # the coordinator's read of run 8: "What share of Indian pharma companies' revenue comes from US generics" asks the generics (M6-13);
    # "Why is deposit growth lagging loan growth" asks about deposits (BNK-03)
    (re.compile(r"^(?:what|how much)\s(?:share|part|portion|proportion|percentage|fraction)\sof\s.{2,120}?\s(?:comes?|came)\sfrom\s(.{2,120})$", re.I),
     "np"),
    (re.compile(r"^why\s(?:is|are|was|were|has|have|had)\s(.{2,60}?)\s[a-z]{3,30}ing\b", re.I), "np"),
    # point 3 (XIM-02): "How did India's services exports grow this year" asks the services exports
    (_GREW_SHAPE := re.compile(r"^how\s(?:did|do|does)\s((?:(?!,|\sand\s|\sor\s).){2,80}?)\s(?:grow|grown|rise|risen|fall|fallen|change|changed|move|moved|perform|performed|"
                r"trend|trended|fare|fared)\b", re.I), "np"),
    (re.compile(r"^(?:what|which)\s(?:is|are|was|were)\s(.{2,200})$", re.I), "np"),          # "What is the US 10-year Treasury yield"
    (re.compile(r"^(?:what|which)\s(?:does|do|did)\s(.{2,120}?)\s(?:mean|show|measure|tell|say|cover)\b", re.I), "np"),   # "What does CBAM mean"
    (re.compile(r"^(?:compare|chart|list|show|plot|rank)\s(.{2,200})$", re.I), "np"),        # "Compare the distribution yields of ..."
    (re.compile(r"^how\s(?:will|would|does|do|did|could|can|might|may)\s(.{2,80}?)\s" + _AFFECT + r"\b", re.I), "np"),   # "How will the monsoon affect"
    (re.compile(r"^(?:what|which)\s([a-z][a-z-]{2,30})\s(?:has|have|had|did|do|does|is|are|was|were|will|can)\b", re.I), "word"),   # "What stimulus has"
    (re.compile(r"^how\s(?:do|does|can|should|could|would)\s(?:i|we|you|one|an\sindividual|a\sperson|investors?)\s([a-z]{3,30})\b", re.I), "word"),
    (re.compile(r"^how\s(?:are|is|were|was|have|has)\s(.{2,60}?)\s([a-z]{3,30}(?:ing|ed))\b(?:\s(?:in|into|with|through)\s(.{2,120}))?", re.I),
     "verb"),   # "How are PE funds exiting"; past a weak verb, its object: "How are FIIs positioned in index futures" (run 8, TRD-12)
)


def _np_head_main(np: str) -> str:
    """The head as read before #2900, with the explained answers off: no pair, no judgement word taken off."""
    ws = [w for w in _WORD.findall(_HEAD_CUT.split(" " + np + " ", maxsplit=1)[0]) if w.lower() not in _STOP]
    passed = False
    while ws and (ws[-1].lower() in _WEAK_HEADS or ws[-1].lower() in GENERAL or ws[-1].isdigit()):
        passed = passed or ws[-1].lower() in _WEAK_HEADS
        ws.pop()
    if not ws:
        return ""
    before = ws[-2] if (passed or _COMPOUND.match(ws[-2] if len(ws) > 1 else "")) and len(ws) > 1 and ws[-2].lower() not in GENERAL \
        and ws[-2].lower() not in _WEAK_HEADS and not ws[-2].isdigit() and not re.search(r"['’]s$", ws[-2]) and ws[-2][:1].islower() else ""
    return f"{before} {ws[-1]}" if before else ws[-1]


def _np_head(np: str) -> str:
    """The noun phrase's head; past a weak head ("the electric vehicle share"), the word before it too ("electric vehicle": either stands)."""
    from .ladder import branch_rules
    if not branch_rules():
        return _np_head_main(np)
    pair = re.search(r"\b([a-z]{2,20})(?:\sto\s([a-z]{2,20})\s(?:ratio|ratios)\b|-to-([a-z]{2,20})\b)", np, re.I)
    if pair and not re.match(r"(?:how|what|when|where|why|go|come|move|fall|rise)$", pair.group(1), re.I):
        return f"{pair.group(1)}-to-{pair.group(2) or pair.group(3)}"           # "a good debt to equity ratio": debt-to-equity, one thing
    np = re.sub(r"^\s{0,3}(?:an?\s|the\s)?(?:good|healthy|ideal|right|safe|normal|bad|reasonable|acceptable)\s", " ", np, flags=re.I)  # a judgement
    ws = [w for w in _WORD.findall(_HEAD_CUT.split(" " + np + " ", maxsplit=1)[0]) if w.lower() not in _STOP]
    passed = False
    while ws and (ws[-1].lower() in _WEAK_HEADS or ws[-1].lower() in GENERAL or ws[-1].isdigit()):
        passed = passed or ws[-1].lower() in _WEAK_HEADS
        ws.pop()
    if not ws:
        return ""
    before = ws[-2] if (passed or _COMPOUND.match(ws[-2] if len(ws) > 1 else "")) and len(ws) > 1 and ws[-2].lower() not in GENERAL \
        and ws[-2].lower() not in _WEAK_HEADS and not ws[-2].isdigit() and not re.search(r"['’]s$", ws[-2]) and ws[-2][:1].islower() else ""
    return f"{before} {ws[-1]}" if before else ws[-1]


# run 8 (XIM-06): "Taiwan's export orders" read "orders" alone, and the three Taiwan export lines went for want of it; a noun before the
# head names it with it ("export orders", "bond yields", "tax rules"), never an adjective ("biggest risks", "new rules", "global growth")
_COMPOUND = re.compile(r"^(?!(?:new|old|big|top|low|high|main|key|recent|latest|current|major|minor|other|such|own|same|real|net|gross|two|three|four|five|six|seven|eight|nine|ten|few|many|several|some|all|each|every|both)$)"
                       r"(?![a-z]{0,20}(?:est|er|ly|al|ive|ous|ic|ful|less|able|ible|ary|ish)$)[a-z]{3,20}(?:-[a-z]{2,10})?$")   # "lock-in period"


def head_noun(question: str) -> str:
    """The thing the question's first clause asks about, one word as written ("yield", "switch", "categories", "KYC", "stimulus", "exiting");
    "" when the clause has none of the shapes read here, or its head is a general word. Pure: tested."""
    first = _FIRST_CLAUSE.split(" ".join((question or "").split()), maxsplit=1)[0].rstrip("?. ")
    first = " ".join(re.sub(r"\([^)]{0,120}\)", " ", first).split())
    from .ladder import branch_rules
    rules = branch_rules()
    for rx, kind in _HEAD_SHAPES:
        if rx is _GREW_SHAPE and not rules:
            continue                                           # #2900's shape: with the explained answers on only
        m = rx.match(first)
        if not m:
            continue
        if kind == "np":
            return _np_head(m.group(1))
        if kind == "word":
            w = m.group(1)
            return "" if w.lower() in GENERAL or w.lower() in _WEAK_HEADS else w
        if m.group(2).lower() in _WEAK_HEADS:
            obj = _np_head(m.group(3)) if m.lastindex and m.lastindex >= 3 and m.group(3) else ""
            return obj or _np_head(m.group(1))
        return m.group(2)
    return ""


def holds_head(text: str, head: str) -> bool:
    """Whether a text holds the head noun asked, as a 5-letter stem ("exiting" and "exits", "categories" and "category")."""
    if not head:
        return True
    def st(w: str) -> str:
        w = w.lower()
        return stem(re.sub(r"(?:ing|ed)$", "", w) if len(w) > 6 else w)
    ws = words(text)
    have = {stem(w) for w in ws} | {st(w) for w in ws}
    if any(st(h) in have for h in head.split()):
        return True
    # a short head with its own endings ("cap": "capped"; "lock-in": "locked in"), the coordinator's #2873 review, point 2
    low = {w.lower() for w in ws}
    from .ladder import branch_rules
    branch_rules_on = branch_rules()
    for h in head.split():
        parts = h.lower().split("-")
        if branch_rules_on and (len(parts) > 2 or (len(parts) == 2 and len(parts[1]) > 3)):
            continue                                           # "debt-to-equity" is never held by "debt" alone; "lock-in" by "locked"
        base = parts[0]
        if len(base) >= 3 and any(re.fullmatch(rf"{re.escape(base)}{re.escape(base[-1])}?(?:s|es|ed|ing)?", w) for w in low):
            return True
    return False
