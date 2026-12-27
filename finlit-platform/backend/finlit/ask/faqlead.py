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


_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z₹0-9\"'(])")


_BOLD_ASK = re.compile(r"^\*\*([^*]{1,300}?)\*\*\s*")


def _plain(piece: Dict[str, Any]) -> str:
    """A piece's words without the page's own question in front of them ("**How does X work?** X is …": the question is the heading)."""
    text = " ".join(str(piece.get("text") or "").split())
    m = _BOLD_ASK.match(text)
    if m and m.group(1).strip().endswith("?"):
        text = text[m.end():]
    ask = _heading(piece.get("source") or "")
    if ask.endswith("?") and text.startswith(ask):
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
    asked = re.sub(r"\([^)]*\)", " ", asked or "")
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
    text = _ASKING_PHRASES.sub(" ", re.sub(r"\([^)]*\)", " ", html.unescape(str(text or ""))))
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


def straight(asked: str, held: str, answer: str = "") -> bool:
    """The page's own question is the one asked: word for word (case and punctuation aside: "What is 112?"); else no word swapped (one
    question's content words all stand in the other's), "not" on both sides or neither, every asked word the FAQ's question lacks standing in
    the FAQ's answer ("What is a preference share?" is not "What is a share?" unless its answer speaks of preference shares), and asks_same
    or strict_match, never across India and the world."""
    if _said(asked) and _said(asked) == _said(held):
        return True
    if swapped(asked, held) or bool(_NOT.search(asked)) != bool(_NOT.search(held)):
        return False                                                # a word swapped, or "not" on one side only
    x, y = _content(asked), _content(held)
    if not (x - y) <= _content(answer):
        return False                                                # every asked word the FAQ's question lacks stands in its answer
    if _places(asked) != _places(held) or _ways(asked) != _ways(held):
        return False
    if not set(re.findall(r"\d+(?:\.\d+)?", asked)) <= set(re.findall(r"\d+(?:\.\d+)?", held)):
        return False                                                # a figure asked that the FAQ's question does not name
    # one question's words inside the other's (no swap): three in four of the FAQ question's own words asked, read by the equal words
    return bool(x) and bool(y) and len(x & y) >= 0.75 * len(y) or asks_same(asked, held) or strict_match(asked, held, answer)


CLOSEST_QUESTION = 'The closest question FinLit answers is: "{ask}"'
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
    return [x for x in out if x["q"].endswith("?")]


def _marks(text: str) -> set:
    """The acronyms a text names (SIPs, NRI, EMI), the most specific words a question has."""
    return {w.rstrip("s").lower() for w in re.findall(r"\b[A-Z][A-Z&]{1,5}s?\b", html.unescape(str(text or ""))) if w.rstrip("s").isupper()}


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
    hit = next((x for x in pairs if straight(question, x["q"], x["a"])), None)
    if hit is not None:
        return "straight", hit
    want = _stems(question) - _GENERAL                              # the pair nearest the question, the first on a tie; a pair that names
    marks = _marks(question)                                        # the question's own acronym (SIP, NRI, EMI) before any other (MKT-19)
    near = max(pairs, key=lambda x: (len(marks & _marks(x["q"] + " " + x["a"])), len(want & _stems(x["q"] + " " + x["a"])), -pairs.index(x)))
    said = " ".join(x["q"] + " " + x["a"] for x in pairs) + " " + _page(piece)
    if not near["q"].endswith("?") or not (want & _stems(said)):
        return "off", None                                          # not one word of the question in it
    return "closest_question", near
