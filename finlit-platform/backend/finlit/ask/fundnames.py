"""Is it a fund, or a company of the same group? "HDFC Flexi Cap", "SBI Small Cap Fund" and "Bajaj Finserv ELSS" are mutual funds, never HDFC Bank,
State Bank of India or Bajaj Finserv, and never a reason to ask "which HDFC company?" (the coordinator, 28 Dec 2026). A fund house's name DIRECTLY
followed by a fund's own words names a fund; anything between them ("Is HDFC a large cap?") leaves the company, and so do the words that make a
fund word speak of the company ("SBI fund raising plan", "SBI large cap stock"). The one reading for the company list (companies.py), the question
back (clarify.py), the conversation (carryover.py) and the fund documents (answerfund.py). Pure: tested."""

from __future__ import annotations

import re
from typing import Any, List, Sequence

# a fund house as it is written, with the second words that belong to its name
HOUSE = (r"(?:icici(?:\s+pru(?:dential)?)?|hdfc|sbi|kotak(?:\s+mahindra)?|axis|tata|aditya\s+birla(?:\s+sun\s*life)?|birla\s+sun\s*life|bajaj(?:\s+finserv)?|"
         r"mahindra(?:\s+manulife)?|motilal\s+oswal|nippon(?:\s+india)?|canara(?:\s+robeco)?|baroda(?:\s+bnp(?:\s+paribas)?)?|uti|lic(?:\s+mf)?|bandhan|"
         r"shriram|sundaram|parag\s+parikh|ppfas|mirae(?:\s+asset)?|jio\s*blackrock|jm(?:\s+financial)?|angel\s+one|union|edelweiss|360\s+one)")
_SIZE = r"(?:large|mid|small)[\s-]?cap"
_PRODUCT = r"(?:mutual\s+funds?|funds?|schemes?|etfs?|fofs?|sips?|(?:direct|regular)\s+(?:plan|growth))"
_KIND = (r"(?:flexi[\s-]?cap|multi[\s-]?cap|large\s+(?:&|and)\s+mid[\s-]?cap|" + _SIZE + r"|elss|tax\s+saver|balanced\s+advantage|blue\s?chip|contra|arbitrage|overnight|"
         r"multi[\s-]asset|equity\s+savings|top\s+[12]00(?!\s+(?:share)?holders)|focused(?!\s+on\b)|nifty(?:\s+(?:next\s+)?\d{1,3})?|sensex)")
# words that name a fund only with one of _PRODUCT after them: "Tata Digital India Fund", "HDFC Gold ETF"; alone they may speak of the business
_THEME = (r"(?:digital|india|psu|banking|financial|services|defence|infrastructure|infra|technology|pharma|healthcare|health|care|consumption|business|cycle|manufacturing|"
          r"innovation|opportunities|equity|debt|hybrid|aggressive|conservative|dynamic|asset|allocation|gilt|income|bond|corporate|credit|risk|short|ultra|low|medium|long|term|"
          r"duration|money|market|liquid|gold|silver|index|value|growth|dividend|yield|midcap|children'?s|retirement|savings|magnum|emerging|energy|resources|transportation|"
          r"logistics|housing|quant|momentum|quality|volatility|alpha|international|global|us|and|&|\d{1,3})")
_FUND = re.compile(rf"\b{HOUSE}\s+(?:(?:magnum\s+)?{_KIND}(?:\s+{_THEME}){{0,4}}(?:\s+{_PRODUCT}\b){{0,2}}|(?:{_THEME}\s+){{0,5}}{_PRODUCT}\b(?:\s+{_PRODUCT}\b)?)(?!\w)", re.I)
# what follows a fund word when the sentence is about the company: money raised, a verb ("how does SBI fund its loans"), its size or its index weight
_RAISED = re.compile(r"^[\s-]*(?:rais\w+|infusion|flows?|crunch|requirements?|needs?|management|mobili[sz]\w+|its|their|the|this|new|loans?|capex|growth|projects?|of\s+(?:arrangement|amalgamation))\b", re.I)
_LISTED = re.compile(r"^\s*(?:stocks?|compan(?:y|ies)|shares?|banks?|peers?|weight\w*|index\s+weight\w*|rank\w*|members?\w*|inclusion|constituents?)\b", re.I)
_IS_IT = re.compile(r"\b(?:is|was|are|were|isn['’]?t|call|consider)\s+$", re.I)
_ENDS = re.compile(r"^\s*(?:$|[?.!,]|or\b|now\b|today\b|yet\b|still\b|anymore\b)", re.I)


def spans(question: str) -> List["re.Match[str]"]:
    """Where the question names a fund by its house and its own words. Pure: tested."""
    q, out = question or "", []
    for m in _FUND.finditer(q):
        before, words, after = q[:m.start()], m.group(0), q[m.end():]
        plain = not re.search(r"\b(?:funds?|schemes?|etfs?|fofs?|sips?|plan)$", words, re.I)
        if not plain and _RAISED.search(after) and re.search(r"\b(?:funds?|schemes?)$", words, re.I) and not re.search(_KIND + r"\s+(?:funds?|schemes?)$", words, re.I):
            continue                                       # "SBI fund raising", "Tata scheme of arrangement"; "HDFC Flexi Cap Fund growth" stays the fund
        if plain and (_LISTED.search(after) or (re.search(_SIZE + "$", words, re.I) and _IS_IT.search(before) and _ENDS.search(after))):
            continue                                       # "SBI large cap stock", "HDFC Nifty weight", "Is HDFC large cap or mid cap?"
        out.append(m)
    return out


def named(question: str) -> List[str]:
    """The fund names as written, each once. Pure: tested."""
    return list(dict.fromkeys(" ".join(m.group(0).split()) for m in spans(question)))


def without(question: str) -> str:
    """The question with its fund names taken out, so that what is left names only companies. Pure: tested."""
    out, at = [], 0
    for m in spans(question):
        out += [(question or "")[at:m.start()], ";"]
        at = m.end()
    return "".join([*out, (question or "")[at:]])


# a fund name never runs over these: "HDFC doing against its large cap" is a sentence about HDFC
_SENTENCE = re.compile(r"\b(?:an?|the|its|it|is|are|was|were|has|have|does|do|did|doing|done|against|versus|vs|than|with|to|for|on|by|from|how|what|which|results?|shares?|stock|price)\b", re.I)


def sentence(name: str) -> bool:
    """A stretch of words that starts with a fund house's name but is a sentence about the company, not a fund's name. Pure: tested."""
    return bool(_SENTENCE.search(name or ""))


def about_company(question: str, start: int, end: int) -> bool:
    """The stretch question[start:end], read loosely as a fund's name, speaks of the company by the words around it. Pure: tested."""
    q = question or ""
    if sentence(q[start:end]):
        return True
    hit = _FUND.match(q, start)
    if hit:
        return all(m.start() != start for m in spans(q))
    return bool(_LISTED.search(q[end:]) or (_RAISED.search(q[end:]) and re.search(r"\b(?:funds?|schemes?)$", q[start:end], re.I)))


_PLAIN = frozenset("""equity value gold silver index debt income credit growth energy infrastructure bank banking power steel motors results profit price share shares
stock group company companies loan loans sales revenue margin margins dividend capital technology insurance finance q1 q2 q3 q4 quarter year and or vs""".split())
_AFTER = re.compile(rf"\b({HOUSE})((?:\s+[\w&-]+){{1,2}})(?!['’\w])", re.I)


def maybe(question: str) -> List[str]:
    """Names FinLit's fund list has to settle: a house's name with the next two words, then the next one, where the rule above says nothing
    ("Kotak Emerging Equity returns"). At most two. Pure: tested."""
    question = without(question)
    m = _AFTER.search(question)
    if not m or _FUND.match(question or "", m.start()):     # the rule has read it already, as the company's
        return []
    words = m.group(2).split()
    tries = [words, words[:1]] if len(words) == 2 else [words]
    return [f"{' '.join(m.group(1).split())} {' '.join(t)}" for t in tries if not sentence(" ".join(t)) and t[0].lower() not in _PLAIN]


def listed(name: str, found: Any) -> bool:
    """Whether the fund search's answer holds a scheme with every word of `name`. Pure: tested."""
    from .answerfund import _tokens, pick
    items: Sequence[Any] = (found or {}).get("items") or [] if isinstance(found, dict) else []
    own = set(_tokens(name))
    return pick(name, [g for g in items if own - set(_tokens(g.get("amc")))])[0] != "none"          # a word of the scheme's own, not the house alone
