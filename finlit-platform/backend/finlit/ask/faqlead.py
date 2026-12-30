"""Which FAQ leads an answer, and in which form: one rule for the text answer (B7's data rung) and the answer document (answergeneral)
(the coordinator, 27 Dec 2026; its home ruled the same day). Pure: no reads, no import of the ladder or the document builders.

- faq_lead(question, piece) -> ("straight", pair): a pair's question is the one asked (asks_same, or strict_match, every pair read);
  ("closest_question", pair): line one is CLOSEST_QUESTION, then that pair's answer, words unchanged: true whatever the pair is;
  ("off", None): the FAQ shares no content word with the question in any pair or its page title: the honest reply with the near page;
  ("", None): no FAQ, or no pair.
- An FAQ about a company the member did not name is the caller's to send away first (B7's company_faq_lead, on the gateway's company list).
- Measured on 60 pairs labelled by hand (tests/test_faq_lead.py): straight only where the FAQ asks the same point, off never where it does."""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Tuple


_SENT = re.compile(r"(?<=[.!?])(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)(?<!\bNo\.)(?<!U\.S\.)"           # an abbreviation ends no sentence
                   r"(?<!\b[ap]\.m\.(?=\s(?:Eastern|Pacific|Central|IST|ET|EST|EDT|GMT|UTC|India|Indian|local|Tokyo|London|New York)\b))"
                   r"\s+(?=[A-Z₹0-9\"'(])")


_BOLD_ASK = re.compile(r"^\*\*([^*]{1,300}?)\*\*\s*")


def _plain(piece: Dict[str, Any]) -> str:
    """A piece's words without the page's own question in front of them ("**How does X work?** X is …": the question is the heading)."""
    text = " ".join(str(piece.get("text") or "").split())
    ask = _heading(piece.get("source") or "")
    own = ask.endswith("?") or asked_with_a_stop(piece.get("source") or "")     # BND-18: its own question, asked with a full stop
    m = _BOLD_ASK.match(text)
    if m and (m.group(1).strip().endswith("?") or (own and m.group(1).strip() == ask)):
        text = text[m.end():]
    if own and text.startswith(ask):
        text = text[len(ask):].lstrip()
    return text.replace("**", "")


_CITE_LINE = re.compile(r"^Sources?:|^[A-Z][^.;:]{0,80}(?:, [^.;:,]{1,80}){1,4}, (?:19|20)\d{2}\.?$")


_VERB = re.compile(r"\b(?:is|are|was|were|has|have|had|meets|meet|comes|come|lists|grew|fell|rose|made|says|said|holds|gives|takes|pays)\b")


def _sentences(text: str) -> List[str]:
    """The sentences that say something: a page's citation line ("Sources: …", "US Federal Reserve, FOMC, 2027.") is its source, already
    listed, and no sentence of the answer."""
    out = [s.strip() for s in _SENT.split(" ".join(str(text or "").split())) if s.strip()]
    return [s for s in out if not (_CITE_LINE.search(s) and (s.startswith("Source") or not _VERB.search(s)))]


_ORIGIN = re.compile(r"^\s*FinLit (?:Learn|Glossary|data|pages?)\s*:\s*", re.I)


def _levels(source: str) -> str:
    """A source's path with its levels split by ">": B7's pieces carry " \u203a " (and an escaped one " &gt; " reads the same); the origin
    ("FinLit Learn: ") is taken off by name, never at the first colon, since a page title can hold one ("Investing outside India: the routes")."""
    text = html.unescape(str(source or "")).replace("\u203a", ">")
    return _ORIGIN.sub("", text, count=1) if _ORIGIN.match(text) else text.split(":", 1)[-1]


def _heading(source: str) -> str:
    """"FinLit Learn: Bond arithmetic > Questions people ask > What is YTM?" -> "What is YTM?"; the Glossary's term; "" for none. A source
    carried HTML-escaped (" &gt; ") reads the same."""
    tail = _levels(source)
    return tail.split(">")[-1].strip()


def _page(piece: Dict[str, Any]) -> str:
    """"FinLit Learn: Central bank meetings and the neutral rate > Meeting calendar" -> "Central bank meetings and the neutral rate"."""
    return _levels(piece.get("source") or "").split(">")[0].strip()


_STOP = set("what which when where does about with from that this have will there their much many most more than into over under year years "
            "today latest now last next india indian finlit learn the and for are how why who is it its of to in on a an do did can could would "
            "should my me i you your our".split())


_DIRECTION = [{"rise", "rises", "rising", "rose", "up", "increase", "increases", "gain", "gains", "higher", "hike", "hikes", "strong", "stronger",
               "buy", "buying", "above", "more", "inflow", "inflows"},
              {"fall", "falls", "falling", "fell", "down", "decrease", "decreases", "lose", "loses", "lower", "cut", "cuts", "weak", "weaker",
               "sell", "selling", "below", "less", "outflow", "outflows"}]


def _stems(text: str) -> set:
    return {w.lower()[:5] for w in re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", text or "") if w.lower() not in _STOP}


def _ways(text: str) -> Tuple[bool, bool]:
    words = set(re.findall(r"[a-z]+", str(text or "").lower()))
    return bool(words & _DIRECTION[0]), bool(words & _DIRECTION[1])


def asks_same(asked: str, held: str) -> bool:
    """Whether the page's own question is the question asked (the coordinator, 27 Dec 2026: line one answers the question ASKED): the same
    subject (three in four of the larger's content words shared), the same condition (the same figures named) and the same direction."""
    x, y = _stems(asked), _stems(held)
    if not x or not y or len(x & y) < 0.75 * max(len(x), len(y)):
        return False
    if set(re.findall(r"\d[\d.,]*", asked)) != set(re.findall(r"\d[\d.,]*", held)):
        return False
    return _ways(asked) == _ways(held)


_GENERAL = {w[:5] for w in "growth grow grew sector sectors market markets economy economic economies rate rates price prices india indian world "
            "global change changed changes higher lower gain gains most least affect affects effect index data figure figures latest new".split()}


def strict_match(asked: str, held: str, answer: str = "") -> bool:
    """The FAQ's question is the question asked, by words alone (measured on 39 hand-labelled pairs and 20 fresh ones, 27 Dec 2026): three in
    four of the FAQ question's own content words stand in the question, two in five of the question's in the FAQ's; every figure the question
    names is the FAQ's; the same direction; and of the question's words the FAQ's question lacks (an aside in brackets left out), at most one
    is missing from its answer too ("What fees do AIFs charge?" is not "How large are AIFs?" though the words meet)."""
    asked = re.sub(r"\([^)]{0,300}\)", " ", asked or "")
    x, y = _stems(asked) - _GENERAL - _WHEN, _stems(held) - _GENERAL - _WHEN
    if not x or not y:
        return False
    shared = len(x & y)
    figures = set(re.findall(r"\d+(?:\.\d+)?", asked)) <= set(re.findall(r"\d+(?:\.\d+)?", held))
    unsaid = (x - y) - _stems(answer)
    return shared / len(y) >= 0.75 and shared / len(x) >= 0.4 and figures and _ways(asked) == _ways(held) and len(unsaid) <= 1


_WHEN = {"month", "week", "quart", "today"}


def _places(text: str) -> set:
    """India or the world, which the content words leave aside: "How fast is India growing?" is not "How fast is the world growing?"."""
    words = set(re.findall(r"[a-z]+", str(text or "").lower()))
    return {k for k, v in (("india", {"india", "indian", "india's"}), ("world", {"world", "global", "worldwide"})) if words & v}


_ABROAD = (("us", r"\bU\.?S\.?A?\b|\b[Uu]nited [Ss]tates\b|\bAmerica[n]?\b|\bFed\b|\b[Ff]ederal [Rr]eserve\b"), ("japan", r"\bjapan(?:ese)?\b|\bboj\b"),
           ("china", r"\bchin(?:a|ese)\b|\bpboc\b"), ("uk", r"\bU\.?K\.?\b|\bbritain\b|\bbritish\b|\bbank of england\b"),
           ("euro", r"\beuro area\b|\beurozone\b|\beurope(?:an)?\b|\becb\b"), ("germany", r"\bgerman[y]?\b"))


def abroad(text: str) -> set:
    """The places other than India a text names (the US, Japan, China, the UK, the euro area, Germany): "What is the repo rate in Japan?" is
    never answered by the RBI's repo rate, nor the US 10-year yield by India's (the coordinator, 27 Dec 2026)."""
    t = html.unescape(str(text or ""))
    return {k for k, pat in _ABROAD if re.search(pat, t if k in ("us", "uk") else t.lower(), 0 if k in ("us", "uk") else re.I)}


_HOME = re.compile(r"\bIndia(?:'s)?\b|\bRBI\b|\bSEBI\b|\bMPC\b|\bNSE\b|\bBSE\b")


def same_place(question: str, held: str, answer: str = "", page: str = "") -> bool:
    """A closest question about the same place: every place abroad the question names stands in the FAQ (its answer too), and an FAQ about a
    place abroad answers a question naming none only when it is about India as well (CBK-04: the next RBI, FOMC and ECB meetings), never
    the US duties on Indian quartz makers for India's own (XIM-16)."""
    asked, there = abroad(question), abroad(f"{held} {page}")
    if not asked <= abroad(f"{held} {answer} {page}"):
        return False
    return not there - asked or bool(_HOME.search(f"{held} {page}"))


# A word that is true of everything the FAQ's question speaks of, passed over by this short named list only (the coordinator, 27 Dec
# 2026: "India's 10-year government bond yield" is "the 10-year bond yield in India"); "for NRIs" is never on it.
_GOES_WITHOUT_SAYING = {"gover": ("bond yield", "g-sec", "gsec", "gilt")}


def _said(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9&]+", html.unescape(str(text or "")).lower()))


# Short words that carry the whole question (the coordinator, 27 Dec 2026): never dropped for being short. Words in capitals count too.
_SHORT = {"call", "put", "buy", "sell", "sip", "emi", "nri", "etf", "ipo", "gst", "tds", "nav", "pe", "pb", "f&o", "fd", "rd", "ppf", "nps", "elss",
          "huf", "kyc", "ltcg", "stcg", "tax", "fee", "gold", "debt", "loan", "rent", "min", "max", "low", "high", "long", "short"}
# Words that are the same thing, by a short written list (the coordinator, 27 Dec 2026); opposites are never equal. One list for the
# answer side (faqlead) and the grader (leadcheck). A group's first member is its name.
EQUAL_WORDS = [{"lock-in", "locked", "lock", "lockin"}, {"lowest", "smallest", "least"}, {"highest", "largest", "biggest"},
               {"bad-loans", "npa", "npas", "non-performing", "gross-npa"}, {"fii", "fiis", "fpi", "fpis", "foreign-investors", "foreign-investor"},
               {"dii", "diis", "domestic-institutions"}, {"stock", "share", "equity-share"}, {"firm", "company"},
               {"earn", "earns", "earning", "make-money"}, {"tax", "taxed", "taxation", "taxes"},
               {"fee", "fees", "charge", "charges", "charged"}, {"transfer", "transferred", "move", "moved", "moves"},
               {"buy", "bought", "buying", "purchase", "purchased"}, {"sell", "sold", "selling"}, {"pay", "paid", "pays", "payment"}]
# Two-word names joined into one word before reading, so they match the groups above.
EQUAL_PHRASES = (("bad loans", "bad-loans"), ("gross npa", "gross-npa"), ("foreign investors", "foreign-investors"),
                 ("foreign investor", "foreign-investor"), ("domestic institutions", "domestic-institutions"), ("make money", "make-money"),
                 ("equity share", "equity-share"))
_NAME_OF = {w: min(g) for g in EQUAL_WORDS for w in g}
# Words and phrases that ask nothing ("Explain what working capital means" = "What is working capital?"), and word forms read as one stem
_ASKING = {"explain", "mean", "means", "meaning", "tell", "describe", "money"}
_ASKING_PHRASES = re.compile(r"\b(?:do i pay|for me)\b", re.I)
_LOCK_WORDS = re.compile(r"\b(?:lock-?in|locked|lock)\b", re.I)  # "how long" asks a duration, except beside a lock-in word
_FORM = {"investor": "investor", "investors": "investor"}           # "invest", "invested", "investing" share a stem; an investor is not one


_EMPTY = {"come", "comes", "came", "coming", "get", "gets", "got", "go", "goes", "went"}   # verbs that ask nothing ("come close" = "are close")


def _content(text: str) -> set:
    """A question's content words for the swap test: no stop word, every short word in _SHORT or in capitals kept, plurals and the equal
    words of EQUAL_WORDS (and EQUAL_PHRASES) read as one, words that ask nothing left out, the when-words (this month, last week) left out, an aside in brackets left out."""
    out = set()
    text = _ASKING_PHRASES.sub(" ", re.sub(r"\([^)]{0,300}\)", " ", html.unescape(str(text or ""))))
    if _LOCK_WORDS.search(text):
        text = re.sub(r"\bhow long\b", " ", text, flags=re.I)        # "how long is money locked in" = "the lock-in"
    for a, b in EQUAL_PHRASES:
        text = re.sub(r"\b" + re.escape(a) + r"\b", b, text, flags=re.I)
    for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9&/+'-]*", text):
        w = w.strip("'-/+")
        low = w.lower().rstrip("'").removesuffix("'s")
        if not low or re.fullmatch(r"[\d.,]+", low):
            continue                                                # a figure: the figure marks decide those
        if low in _NAME_OF or low.rstrip("s") in _NAME_OF:
            out.add(_NAME_OF.get(low) or _NAME_OF[low.rstrip("s")])  # one of the equal words: its group's name
            continue
        if re.search(r"[\d/+&]", low) or (w.isupper() and len(w) >= 2):
            out.add(low)                                            # a short name kept whole: P/E, 80C, T+1, F&O, Q2, 10-year, IT, US
            continue
        if (low in _STOP or low in _EMPTY or low in _ASKING) and low not in _SHORT:
            continue
        if low in _FORM:
            out.add(_FORM[low])
            continue
        if len(low) < 3 and low not in _SHORT and not (w.isupper() and len(w) >= 2):
            continue
        if len(low) > 3 and low.endswith("s") and not low.endswith("ss"):
            low = low[:-1]
        stem = low if low in _SHORT else low[:5]
        if stem not in _WHEN:
            out.add(stem)
    return out


def swapped(asked: str, held: str) -> bool:
    """One word swapped in a longer question (the coordinator, 27 Dec 2026: "capital gains on equity funds" is not "on debt funds"): the
    question asked has a content word the FAQ's question lacks, and the FAQ's question one the asked lacks. Never straight, however many of
    the other words meet."""
    x, y = _content(asked), _content(held)
    return bool(x - y) and bool(y - x)


_NOT = re.compile(r"\b(?:not|no|never|without|none|nor)\b|n't\b", re.I)


_SHAPES = (("count", re.compile(r"^\s{0,3}how many\b", re.I)), ("when", re.compile(r"^\s{0,3}(?:when\b|how long\b|how soon\b)", re.I)),
           ("who", re.compile(r"^\s{0,3}(?:who|whom|whose)\b", re.I)), ("why", re.compile(r"^\s{0,3}why\b", re.I)))


def asking_shape(text: str) -> str:
    """How a question asks (the coordinator, 28 Dec 2026, #2873): "count", "when", "who" or "why"; "" for any other ("what", "how much",
    "which", "how do"), which all ask the thing itself. Pure: tested."""
    shape = next((name for name, rx in _SHAPES if rx.search(str(text or ""))), "")
    if shape == "when" and re.match(r"^\s{0,3}how long\b", str(text or ""), re.I) and _LOCK_WORDS.search(str(text or "")):
        return ""                                                   # how long a lock-in is asks the lock-in itself
    return shape


def straight(asked: str, held: str, answer: str = "") -> bool:
    """The page's own question is the one asked: word for word (case and punctuation aside: "What is 112?"); else no word swapped (one
    question's content words all stand in the other's), "not" on both sides or neither, every asked word the FAQ's question lacks standing in
    the FAQ's answer ("What is a preference share?" is not "What is a share?" unless its answer speaks of preference shares), and asks_same
    or strict_match, never across India and the world."""
    if _said(asked) and _said(asked) == _said(held):
        return True
    from .ladder import listed_equal
    if listed_equal(asked, held):                                   # a wording listed as the FAQ's equal (#2900: ladder.ASKED_AS)
        return True
    if asking_shape(asked) != asking_shape(held):
        return False                                                # "What is a demat account?" is never "How many demat accounts are there?"
    if bool(_NOT.search(asked)) == bool(_NOT.search(held)) and _places(asked) == _places(held) and _ways(asked) == _ways(held) and \
            set(re.findall(r"\d+(?:\.\d+)?", asked)) <= set(re.findall(r"\d+(?:\.\d+)?", held)):    # a figure asked the FAQ does not name: never
        from .ladder import part_not_held                           # B7 (the coordinator, 27 Dec 2026): the FAQ asks a part of the question
        # (every word of the FAQ's question stands in the one asked, so no word is swapped: "duty" and "duties" are one)
        if part_not_held(asked, {"q": held, "a": answer}) is not None:   # in other words (BND-01, CBK-01): straight, the text and the document
            return True
    if swapped(asked, held) or bool(_NOT.search(asked)) != bool(_NOT.search(held)):
        return False                                                # a word swapped, or "not" on one side only
    x, y = _content(asked), _content(held)
    x = {w for w in x if not any(p in held.lower() for p in _GOES_WITHOUT_SAYING.get(w, ()))}
    if not (x - y) <= _content(answer):
        return False                                                # every asked word the FAQ's question lacks stands in its answer
    if _places(asked) != _places(held) or _ways(asked) != _ways(held) or abroad(asked) != abroad(held):
        return False
    if not set(re.findall(r"\d+(?:\.\d+)?", asked)) <= set(re.findall(r"\d+(?:\.\d+)?", held)):
        return False                                                # a figure asked that the FAQ's question does not name
    # one question's words inside the other's (no swap): three in four of the FAQ question's own words asked, read by the equal words
    return bool(x) and bool(y) and len(x & y) >= 0.75 * len(y) or asks_same(asked, held) or strict_match(asked, held, answer)


ANSWERED_AS = 'FinLit answers this as: "{ask}"'
# The coordinator, 27 Dec 2026 (replacing the old frame): line one is never a frame. It is the FAQ's answer itself, with its subject
# (answer_line); where the question asked differs from the FAQ's, the scope line says which question FinLit answers, in these words.
CLOSEST_QUESTION = ANSWERED_AS             # the old name, kept for its importers: the frame's text lives here only
_FRAMED = re.compile(r'^\s{0,3}(?:The closest question FinLit answers is|FinLit answers this as):\s{0,3}"[^\n]{1,300}?[?.]"\s{0,3}[.:]?\s{0,3}')   # its question may hold quotes


def unframed(text: str) -> str:
    """An FAQ answer with any frame it already carries taken off, so that it is never framed twice (REG-06, XIM-25)."""
    return _FRAMED.sub("", str(text or ""), count=1)


_PRONOUN = re.compile(r"^(They|It|This|These|Both|Its|Their|He|She|His|Her)\b(?!\s(?:depends|varies|turns\son|differs|is\shard\sto\ssay)\b)\s{0,3}",
                      re.I)                                 # "It depends on ..." (PFT-17, B82): no subject stands for that "It"
_AUX = r"(?:did|do|does|has|have|had|is|are|was|were|will|can|could|should|would)"
_VERBS = set("buy buys sell sells rise rises fall falls grow grows do does report reports pay pays cost costs earn earns make makes lose loses "
            "gain gains run runs change changes charge charges apply applies get gets hold holds own owns trade trades move moves cut cuts "
            "raise raises hike hikes mean means work works show shows say says expect expects beat beats miss misses go goes "
            "come comes add adds take takes give gives help helps hurt hurts affect affects allow allows need needs keep keeps stay stays "
            "turn turns become becomes face faces lead leads lag lags drop drops jump jumps slow slows recover recovers pass passes".split())


_DOING = set("growing rising falling slowing doing performing trading moving changing paying selling buying going coming working losing gaining "
             "earning recovering improving shrinking expanding weakening strengthening".split())
_COMPARE = set("cheaper costlier dearer higher lower bigger smaller larger safer riskier better worse faster slower stronger weaker "
               "still finally".split())


def subject_of(held: str) -> str:
    """The subject of an FAQ's own question, by rule ("Did foreign investors buy or sell in November 2026?" -> "foreign investors"; "What
    does the bonus issue or stock split mean for my holding?" -> "the bonus issue or stock split"; "What is India's current account deficit?"
    -> "India's current account deficit"), or "" when no subject of at most eight words can be read."""
    q = html.unescape(str(held or "")).strip().rstrip("?").strip()
    m = re.match(r"^(?:(?:why|how(?:\s+(?:fast|much|many|big|large|high|low|long|often|well))?|what|when|where|which|who)\s+)?" + _AUX
                 + r"\s+(.+)$", q, re.I)
    if not m:
        return ""
    words = m.group(1).split()
    from .ladder import branch_rules
    if branch_rules() and any(w.lower() in ("if", "when", "whether", "once") for w in words[1:]):
        words = words[:next(i for i, w in enumerate(words) if i and w.lower() in ("if", "when", "whether", "once"))]   # #2900 d: "the CAGR"
    out: List[str] = []
    progressive = re.match(r"^(?:is|are|was|were)\s", q, re.I) is not None
    for w in words:
        if progressive and len(out) >= 2 and out[-1].lower() not in ("the", "a", "an") and re.fullmatch(r"[a-z]{3,}ing", w):
            break                                                    # "Is the "China plus one" shift helping ...?" -> the shift
        if (out and (w.lower() in _DOING or w.lower() in _COMPARE)) or w.lower().strip(",") in _VERBS or w.lower() in ("in", "on", "for", "to", "at", "by", "from", "since", "after", "before", "now", "today", "done", "against", "over", "with", "about", "into", "like", "versus", "vs",
                                                          "so", "than", "more", "less", "still", "finally", "really"):
            break
        out.append(w)
    else:
        if re.match(r"^(?:what|which|who|when|where)\s+(?:is|are|was|were)\b", q, re.I):
            out = words                                              # "What is X?": all of it
        else:
            return ""
    text = " ".join(out).strip()
    return text if text and len(out) <= 8 else ""


_BARE_FIGURE = re.compile(r"^[₹$€£−-]?\s?\d")


def _subject_asked(asked: str, held: str) -> str:
    """The subject of the member's question when the FAQ asks a part of it and that subject reads cleanly ("India's 10-year government bond
    yield", "the RBI repo rate", "China's economy"), so line one names what was asked (the coordinator's example, 27 Dec 2026); else ""."""
    if not asked or not held or asked.strip().lower() == held.strip().lower():
        return ""
    from .ladder import part_not_held
    if part_not_held(asked, {"q": held, "a": ""}) is None and part_not_held(asked, {"q": held, "a": held}) is None:
        return ""
    from .asksubject import _FIRST_CLAUSE
    first = _FIRST_CLAUSE.split(asked, maxsplit=1)[0].strip().rstrip("?,") + "?"     # the subject of what was asked first
    s = re.sub(r" (?:now|today|this year)$", "", " ".join(subject_of(first).split()), flags=re.I).strip()   # blanks collapsed first (CodeQL)
    if not s or "," in s or len(s.split()) > 8 or s.split()[-1].lower() in ("of", "and", "or", "to", "the", "a", "an"):
        return ""
    from .asksubject import GENERAL, words
    def whole(text: str) -> set:                      # whole words ("targeting" is not "target"), a plural's s taken off
        return {re.sub(r"(?<=[a-z]{3})s$", "", w.lower()) for w in words(text) if w.lower() not in GENERAL}
    own = subject_of(held)
    mine, theirs = whole(s), whole(own)
    return s if theirs and theirs <= mine else ""     # the FAQ's own subject, said more fully ("the RBI repo rate"), never another thing


_PAIR_ASKED = re.compile(r"^(?:the\s)?(?:difference|gap|choice|comparison)\s(?:between|of)\s(?:an?\s|the\s)?([^,?]{2,40}?)\s(?:and|or|vs\.?|versus)\s"
                         r"(?:an?\s|the\s)?([^,?]{2,40}?)\s?$", re.I)


def answer_line(line: str, held: str, asked: str = "") -> str:
    """Line one with its subject (the coordinator, 27 Dec 2026): a sentence opening with They, It, This, Both, Its or Their takes the FAQ's
    own subject ("They bought a net ₹1,35,912 Cr" -> "Foreign investors bought a net ₹1,35,912 Cr"); "" when that subject cannot be read, for
    such a line never stands alone. Under "What is X?", a line opening with a figure becomes "X is <figure> ..."."""
    what = re.match(r"^\s*(?:what|how much|how many)\s+(is|was|are|were)\b", html.unescape(str(held or "")), re.I)
    if what and _BARE_FIGURE.match(line or ""):                     # "What is X?" answered "6.00%, from 4 Dec 2026" -> "X is 6.00%, ..."
        subject = _subject_asked(asked, held) or subject_of(held)
        if subject and " and " not in subject:
            return subject[:1].upper() + subject[1:] + " " + what.group(1).lower() + " " + line.strip()
        return line
    if _BARE_FIGURE.match(line or ""):                              # "How fast is China growing?" -> "China: 4.5% a year in Jul–Sep 2026."
        subject = _subject_asked(asked, held) or subject_of(held)
        return subject[:1].upper() + subject[1:] + ": " + line.strip() if subject else line
    m = _PRONOUN.match(line or "")
    if not m:
        return line
    subject = _subject_asked(asked, held) or subject_of(held)
    if not subject:
        return ""
    word = m.group(1).lower()
    pair = _PAIR_ASKED.match(subject)               # "the difference between NBFC and bank": the two things, never the difference itself
    if pair:
        if word not in ("both", "they"):
            return line                             # the row's own words (the coordinator, 28 Dec 2026, #2873 point C)
        many = lambda t: t if re.search(r"(?:s|ss|x|[^A-Za-z])$", t) else t + "s"      # noqa: E731  "bank" -> "banks", "NBFC" -> "NBFCs"
        two = f"{many(pair.group(1))} and {many(pair.group(2))}"
        return two[:1].upper() + two[1:] + (" both " if word == "both" else " ") + line[m.end():]
    if word == "both" and " and " not in subject and " or " not in subject:
        return line                                 # "Both" needs two things named: the row's own words
    if re.match(r"(?:the\s)?(?:difference|gap|link|relation(?:ship)?|choice|comparison)\b", subject, re.I):
        return line                                 # a subject that is no thing does not stand for "they" or "it"
    if word in ("its", "their", "his", "her"):
        own = re.match(r"^(.+?(?:'s|s'))\s", subject)               # "Varun Beverages' profit": its owner is Varun Beverages'
        subject = own.group(1) if own else subject + ("'" if subject.endswith("s") else "'s")
    elif word == "both":
        subject = "Both " + re.sub(r"^the\s+", "the ", subject).replace(" or ", " and ")
    subject = subject[:1].upper() + subject[1:]
    return subject + " " + line[m.end():]
# The coordinator, 27 Dec 2026: an FAQ lead whose question is not the one asked opens with this sentence, true whether its answer is the
# point asked in other words or another question: it says which question is answered and claims nothing about what is not held.


def _pairs(piece: Dict[str, Any]) -> List[Dict[str, str]]:
    """An FAQ piece's question-and-answer pairs: B7's "qa" when given; else made as B7 makes them, words unchanged: the first question is the
    page's heading, and each later sentence ending in "?" opens the next pair."""
    given = [x for x in piece.get("qa") or [] if isinstance(x, dict) and str(x.get("q") or "").strip() and str(x.get("a") or "").strip()]
    if given:
        return given
    out: List[Dict[str, str]] = []
    ask, said = _heading(piece.get("source") or ""), []
    for x in _sentences(_plain(piece)):
        if x.endswith("?"):
            if said:
                out.append({"q": ask, "a": " ".join(said)})
            ask, said = x, []
        else:
            said.append(x)
    if said:
        out.append({"q": ask, "a": " ".join(said)})
    own = _heading(piece.get("source") or "") if asked_with_a_stop(piece.get("source") or "") else ""
    return [x for x in out if x["q"].endswith("?") or (own and x["q"] == own)]     # BND-18: the page's own FAQ may ask with a full stop


def asked_with_a_stop(source: str) -> bool:
    """A FAQ's own question written with a full stop ("... › Questions people ask › Compare a bank fixed deposit, a corporate bond and a debt
    fund after tax."): still the question its answer is written for."""
    head = _heading(source)
    return "Questions people ask" in str(source or "").replace("&gt;", ">") and head.endswith(".") and len(head.split()) >= 3


def _marks(text: str) -> set:
    """The acronyms a text names (SIPs, NRI, EMI), the most specific words a question has."""
    return {w.rstrip("s").lower() for w in re.findall(r"\b[A-Z][A-Z&]{1,5}s?\b", html.unescape(str(text or ""))) if w.rstrip("s").isupper()}


# ---- the subject and the names (the coordinator, 27 Dec 2026, after the 107 general documents): a closest question shares the asked
# question's subject, never only Nifty, market, India or fund; a capitalised name in one question that the other lacks is never straight,
# and between two named subjects never closest either (Tata Motors / Tata Motors Passenger Vehicles, Bajaj Finance / Bajaj Finserv).
_BROAD = {w[:5] for w in "nifty sensex market markets stock stocks share shares fund funds investor investors invest investing investment "
          "company companies member members money return returns india indian today year years month week".split()}
_GENERIC = {w[:5] for w in "help helps some use used using one two three four five six seven eight nine ten happen happens happened lose loses "
            "according expected expect had has tell telling tells show shows say says way ways best top big bigger much many often still really "
            "kind kinds type types thing things part parts point points well good work works working mean means right product products".split()}
_RARITY: Dict[str, Any] = {}


def _glossary() -> Tuple[Dict[str, int], List[str]]:
    """How many of FinLit's Glossary terms use each stem (fewer: a more particular word), and the Glossary's names of two words or more,
    longest first. Read once; empty when the Glossary cannot be read, and then the subject rule falls back to the question's words."""
    if "df" not in _RARITY:
        df: Dict[str, int] = {}
        names: List[str] = []
        try:
            from .pages import glossary_terms
            for t in glossary_terms():
                for w in _stems(" ".join(str(t.get(k) or "") for k in ("term", "meaning", "why", "how"))):
                    df[w] = df.get(w, 0) + 1
                for n in [t.get("term", ""), *(t.get("aliases") or [])]:
                    k = " ".join(re.findall(r"[a-z0-9/&-]+", re.sub(r"\([^)]{0,300}\)", " ", str(n)).lower()))
                    if " " in k:
                        names.append(k)
        except Exception:                                           # noqa: BLE001  a Glossary that cannot be read leaves the rule on words
            pass
        _RARITY["df"], _RARITY["names"] = df, sorted(set(names), key=len, reverse=True)
    return _RARITY["df"], _RARITY["names"]


def subject_terms(question: str) -> List[str]:
    """The Glossary names of two words or more that the question uses ("put-call ratio", "repo rate", "tracking error")."""
    low = " " + " ".join(re.findall(r"[a-z0-9/&-]+", html.unescape(str(question or "")).lower())) + " "
    return [k for k in _glossary()[1] if f" {k} " in low]


_COMPARE_ASKED = re.compile(r"\b(?:difference between|differ(?:s|ent)? from|compare[sd]?|comparison|versus|vs\.?|better than)\b", re.I)
_COMPARE_SAID = re.compile(r"\b(?:differ\w*|unlike|whereas|while|versus|vs\.?|compared|than|both|neither|either|same as)\b", re.I)


def shares_subject(question: str, held: str, answer: str = "", page: str = "") -> bool:
    """Whether an FAQ pair speaks of the question's subject (the coordinator, 27 Dec 2026): every word of one of the Glossary names the
    question uses ("What is the put-call ratio telling us?" is not "Do factor ETFs cost more?" though both say "ratio");
    else, on its other words (a near miss such as "call option" / "put option" shares "buyer pay"), the question's most particular word
    (the one fewest Glossary terms use), or half its words, or a pair whose own question asks only words of the question asked. Words any page shares (Nifty, market, India, fund, growth) never count."""
    said_text = f"{held} {answer} {page}"
    said, eq = _stems(said_text), _content(said_text)
    first = [x[0].lower() for x in re.findall(r"[A-Za-z][A-Za-z'-]*", said_text)]
    spelt = {"".join(first[i:i + n]) for n in range(2, 6) for i in range(len(first) - n + 1)}

    def has(w: str) -> bool:
        bare = w[2:] if w.startswith("un") else w[3:] if w.startswith("non") else w
        return (w in said or bool(_content(w) & eq) or (bare != w and any(x.startswith(bare[:4]) for x in said))
                or (2 <= len(w) <= 5 and w.isalpha() and w in spelt))          # AIF: "alternative investment funds"
    terms = [t for t in subject_terms(question) if _stems(t) - _BROAD - _GENERAL]   # "Nifty 50" alone is no subject
    if _COMPARE_ASKED.search(question or "") and not _COMPARE_SAID.search(said_text):
        return False                                                # a difference asked: the pair compares too (REG-06: an adviser and an analyst)
    if {n for n in _names(question) if n[:5] not in _BROAD | _GENERAL} & (_names(said_text) | eq):
        return True                                                 # a name the question gives, in the pair (China, Nazara)
    if any(all(has(w) for w in _stems(t)) for t in terms):
        return True                                                 # a Glossary name the question uses, every word of it
    words = _stems(question) - _GENERAL - _BROAD - _GENERIC - {w for t in terms for w in _stems(t)}
    own = _content(held) - {w for w in _content(held) if w[:5] in _GENERAL | _BROAD | _GENERIC}
    if own and own <= _content(question):
        return True                                                 # the pair asks a part of what was asked ("Who is the larger member?")
    x, y = _content(question), _content(held)
    if min(len(x), len(y)) >= 1 and len(x & y) >= max(1, min(len(x), len(y)) - 1) and len(x ^ y) <= 2:
        return True                                                 # a near miss: the same question with one word swapped (ROE / ROA)
    if not words:
        return False                                                # nothing particular asked, or only a Glossary name the pair lacks
    df = _glossary()[0]
    rare = min(words, key=lambda x: (df.get(x, 0), x))
    shared = sum(map(has, words))
    if len(words) == 2:
        return shared == 2                                          # two words are the subject together: "services exports", not exports
    return has(rare) or (shared >= 2 and 2 * shared >= len(words))


_MONTHS_DAYS = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "mon", "tue", "wed", "thu", "fri", "sat", "sun"}
_CLAUSE = re.compile(r"(?:^|[?.:;!]\s+|,\s+|\s[-–—]\s+|\(\s*)$")


def _names(text: str) -> set:
    """The capitalised names and acronyms of a question (OWN-AI's rule, 27 Dec 2026): a word that opens the question or a clause of it is no
    name, "'s" is taken off, India is left out; each as its equal-word name where it has one (NPA = bad loans)."""
    text = html.unescape(str(text or ""))
    out = set()
    for m in re.finditer(r"[A-Z][A-Za-z0-9&'-]*", text):
        if _CLAUSE.search(text[:m.start()]):
            continue
        w = m.group(0).removesuffix("'s").removesuffix("’s").strip("'-")
        if re.fullmatch(r"[A-Z][A-Z&]+s", w):
            w = w[:-1]                                              # NBFCs: the acronym NBFC
        # a letter standing alone is no name (CTY-JP-03's typo "carry F trade"; "I" was the one case before); one closing "80C" or "80D" is
        lone = len(w) < 2 and not (m.start() and text[m.start() - 1].isalnum())
        if not w or lone or w.lower() in ("india", "indian") or (w.lower() in _STOP and not w.isupper()) or w.lower()[:3] in _MONTHS_DAYS:
            continue
        low = w.lower()
        out.add(_NAME_OF.get(low) or _NAME_OF.get(low.rstrip("s")) or low.rstrip("s") if w.isupper() else _NAME_OF.get(low) or low)
    return out


def names_lacking(question: str, heading: str) -> set:
    """The names of an FAQ's question that the question asked does not carry, case aside and read by the equal words (OWN-AI's
    ladder._heading_names, made the shared rule): non-empty means the FAQ is about something the member did not name."""
    asked = _content(question) | {w.lower().strip("'\u2019-") for w in re.findall(r"[A-Za-z0-9&'\u2019-]+", html.unescape(str(question or "")))}
    asked |= {w.rstrip("s") for w in asked} | {w.removesuffix("'s") for w in asked}
    return {n for n in _names(heading) if n not in asked and n.rstrip("s") not in asked}


def _family(question: str, heading: str) -> bool:
    """A question in small letters naming another member of a family the FAQ's question names: "how did bajaj finserv do?" beside "How did
    Bajaj Finance do?", "what does siemens energy make?" beside "What does Siemens make?". The word after the shared name is a name word the
    FAQ's question lacks (no stop word, verb or general word, and few Glossary terms use it: "Nazara's revenue" is no other company)."""
    names = [n for n in _names(heading) if not re.search(r"\b" + re.escape(n.upper()) + r"s?\b", heading)]
    if not names:
        return False
    words = [w.lower().strip("'\u2019,.?") for w in html.unescape(str(question or "")).split()]
    words = [w.removesuffix("'s") for w in words]
    held = {w.lower().strip("'\u2019,.?").removesuffix("'s") for w in html.unescape(str(heading or "")).split()}
    raw = html.unescape(str(question or "")).split()
    stems = _stems(heading)
    for i, w in enumerate(words[:-1]):
        if w in names and raw[i][:1].islower():                     # written in small letters: capitals are two_named's to read
            nxt = words[i + 1]
            if (nxt not in held and not (_stems(nxt) & stems) and nxt not in _STOP and nxt not in _VERBS and nxt[:5] not in _GENERAL | _BROAD | _GENERIC
                    and nxt not in _DOING and nxt not in _ASKING and nxt.isalpha() and len(nxt) > 2 and not nxt.endswith("ed")
                    and _glossary()[0].get(nxt[:5], 0) <= 25):          # a name word, rare in the Glossary: not "revenue" or "margin"
                return True
    return False


def two_named(question: str, heading: str, answer: str = "") -> bool:
    """The question names a subject and the FAQ's question another: both give a name in capitals and small letters, and one has such a name
    the other lacks (Bajaj Finserv, HDFC Life, Tata Motors Passenger Vehicles, either way round; a name the member gives may stand in the
    FAQ's answer instead: "the AWL Agri stake"). Never closest. An acronym alone (SIP or EMI, ROE or ROA) is a near miss, still the
    closest question."""
    def proper(names: set, text: str) -> set:
        return {n for n in names if re.search(r"\b" + re.escape(n) + r"\b", text, re.I) and not re.search(r"\b" + re.escape(n.upper()) + r"s?\b", text)}
    if _family(question, heading):
        return True
    mine, theirs = proper(_names(question), question), proper(_names(heading), heading)
    return bool(mine) and bool(theirs) and bool(proper(names_lacking(question, heading), heading)
                                                | proper(names_lacking(f"{heading} {answer}", question), question))


def _opposite_way(question: str, pair: Dict[str, str]) -> bool:
    """With the explained answers on: a pair whose question and first sentence say only the opposite of a direction asked ("open far above"
    for "list below"; the coordinator, 30 Dec 2026: on every path that takes a row). Never for a pair asked word for word."""
    from .ladder import _asked_direction, branch_rules
    if not branch_rules():
        return False
    first = re.split(r"(?<=[.!?]) ", str(pair.get("a") or "") + " ", maxsplit=1)[0]
    return _asked_direction(question, f"{pair.get('q') or ''} {first}") is False


def faq_lead(question: str, piece: Optional[Dict[str, Any]]) -> Tuple[str, Optional[Dict[str, str]]]:
    """How an FAQ leads the answer to a question, one rule for the text answer and the document (the coordinator, 27 Dec 2026):
    ("straight", pair) when a pair's question is the one asked (asks_same or strict_match);
    ("off", None) for an FAQ sharing no content word with the question in any pair or its page title (the coordinator's floor: on the 60 labelled
    pairs it loses no SAME); else ("closest_question", pair): CLOSEST_QUESTION, then that pair's answer. ("", None) for a piece that is no FAQ or has no pair."""
    if piece is None or piece.get("kind") != "faq":
        return "", None
    pairs = [{"q": str(x["q"]).strip(), "a": str(x["a"]).strip()} for x in _pairs(piece)]
    if not pairs:
        return "", None
    said_q = " ".join(str(question or "").lower().split())
    hit = next((x for x in pairs if " ".join(x["q"].lower().split()) == said_q), None)   # the pair asked word for word first, before another
    hit = hit or next((x for x in pairs if straight(question, x["q"], x["a"]) and not names_lacking(question, x["q"])   # that asks the
                       and not names_lacking(x["q"], question)), None)                                                  # same ("Are bonds
                                                                                      # safer than shares?" is not "... government bonds ...")
    if hit is not None:
        return "straight", hit                                      # a name on one side only is never straight (COM-07)
    want = _stems(question) - _GENERAL                              # the pair nearest the question, the first on a tie; a pair that names
    marks = _marks(question)                                        # the question's own acronym (SIP, NRI, EMI) before any other (MKT-19)
    said = " ".join(x["q"] + " " + x["a"] for x in pairs) + " " + _page(piece)
    if not (want & _stems(said)):
        return "off", None                                          # not one word of the question in it
    page = _page(piece)
    able = [x for x in pairs if x["q"].endswith("?") and not two_named(question, x["q"], x["a"]) and same_place(question, x["q"], x["a"], page)
            and shares_subject(question, x["q"], x["a"], page) and not _opposite_way(question, x)]
    if not able:
        return "off", None                                          # no pair on the question's subject, or each about another named subject
    near = max(able, key=lambda x: (len(marks & _marks(x["q"] + " " + x["a"])), len(want & _stems(x["q"] + " " + x["a"])), -pairs.index(x)))
    return "closest_question", near
