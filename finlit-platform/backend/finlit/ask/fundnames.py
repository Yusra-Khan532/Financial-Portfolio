"""Is it a fund, or a company of the same group? "HDFC Flexi Cap", "SBI Small Cap Fund" and "Bajaj Finserv ELSS" are mutual funds, never HDFC Bank,
State Bank of India or Bajaj Finserv, and never a reason to ask "which HDFC company?" (the coordinator, 28 Dec 2026). A fund house's name DIRECTLY
followed by a scheme's own words names a fund. Where the words may as well speak of the company, the company stays: "Is HDFC a large cap?", "Did
Kotak fund Paytm?" (a verb), "SBI funds from deposits" (money), "Angel One SIP registrations" (its business), "SBI blue chip status". The one reading
for the company list (companies.py), the question back (clarify.py), the conversation (carryover.py) and the fund documents (answerfund.py).

Read word by word, in one pass: no pattern here can run slow on a long question. A name the words do not settle ("Kotak Emerging Equity", "HDFC
Defence") is looked up in FinLit's own fund list (settle), only where the house's name would otherwise be read as a company; what the list says is
kept for an hour, so every reader of the same question agrees. No list, no change. A company's own measure is never a fund by its words alone:
"HDFC dividend yield" asks for the bank's, though a scheme carries that name; "HDFC Dividend Yield Fund" and "HDFC Dividend Yield returns" are the fund."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Dict, FrozenSet, List, NamedTuple, Sequence, Tuple


def _set(words: str) -> frozenset:
    return frozenset(words.split())


# a fund house as it is written, with the second words that belong to its name; the longest first
HOUSES = tuple(sorted((tuple(h.split()) for h in """icici prudential|icici pru|icici|hdfc|sbi|kotak mahindra|kotak|axis|tata|aditya birla sun life|aditya birla sunlife|
aditya birla|birla sun life|birla sunlife|bajaj finserv|bajaj|mahindra manulife|mahindra|motilal oswal|nippon india|nippon|canara robeco|canara|baroda bnp paribas|
baroda bnp|baroda|uti|lic mf|lic|bandhan|shriram|sundaram|parag parikh|ppfas|mirae asset|mirae|jio blackrock|jioblackrock|jm financial|jm|angel one|union|edelweiss|
360 one""".replace("\n", "").split("|")), key=len, reverse=True))
# the first word of a listed company of these groups: "Tata Power fund", "HDFC Life NAV" speak of that company
_COMPANY = _set("""bank life amc power steel motors motor technologies consumer consultancy elxsi chemicals communications finance auto securities lombard ergo cards card
lifespaces lifespace logistics capital fashion teleservices investment holdings electricals credila insurance asset""")
# a scheme's own kind. The first are said of nothing else; the others are said of a company too ("SBI blue chip status"), so they need a fund's word next
_SURE = tuple(tuple(k.split()) for k in ("flexi cap", "flexicap", "multi cap", "multicap", "large & mid cap", "large and mid cap", "large & midcap", "large and midcap", "elss",
                                         "balanced advantage", "equity savings"))
_EITHER = tuple(tuple(k.split()) for k in ("large cap", "largecap", "mid cap", "midcap", "small cap", "smallcap", "tax saver", "blue chip", "bluechip", "contra", "arbitrage",
                                           "overnight", "multi asset", "top 100", "top 200", "focused", "sensex", "nifty"))
# words of schemes' names, which name a fund only with "Fund" or "ETF" at the end: "Tata Digital India Fund", "HDFC Gold ETF"
_THEME = _set("""flexi treasury digital india psu banking financial services defence infrastructure infra technology pharma healthcare health care consumption business cycle cycles
manufacturing innovation opportunities equity debt hybrid aggressive conservative dynamic asset allocation gilt income bond corporate credit risk short ultra low medium
long term duration money market liquid gold silver index value growth dividend yield midcap children childrens retirement savings magnum emerging energy resources
transportation logistics housing quant momentum quality volatility alpha international global us and & nifty sensex bse crisil ibx sdl next equal weight it bank private
realty frontline ethical pioneer mnc fmcg esg commodities""")
_FUND = _set("fund etf fof etfs fofs")
_LOOSE = _set("funds scheme schemes sip sips")             # a class, a government's or a lender's plan, a broker's business: a fund only where the question speaks of one
_AUX = _set("did does do will can could would should must may might to didn didnt doesnt wont cant")          # "Did Kotak fund Paytm?": a verb
_MONEY = _set("""raise raised raises raising infusion infused flow flows crunch requirement requirements need needs mobilisation mobilization mobilised mobilized its their the
this that these from through via by for of loans loan capex projects project""")
_WORK = _set("""registrations registration book books count counts inflow inflows outflow outflows business arm subsidiary distribution distributor commission commissions
revenue revenues spending spend outlay outlays allocation stake ipo customers accounts volumes volume additions industry share market""")
# what may follow a scheme's name where its last words are said of companies too
_NEXT = _set("""return returns returned returning performance performed perform nav cost costs expense exit holdings portfolio sip sips fund funds direct regular growth
opportunities and or vs versus against compared than is are was has have had been do doing did does done fare fared over for since good safe better best worth risky risk risks fall falls fell
lost drawdown manager managers category overlap beat benchmark rating charge charges charged hold holds ter lumpsum units""")
_LISTED = _set("stock stocks company companies share shares bank banks peer peers member members inclusion constituent constituents")
_IS_IT = _set("is was are were isn isnt call consider")
_ENDS = _set("or now today yet still anymore")
# never inside a scheme's name: a sentence, a verb, or the company's own money ("SBI staff pension fund", "HDFC term loan fund")
_NOT_A_NAME = _set("""a an the its it is are was were has have had does do did doing done against versus vs than with to for on by from how what which or in of at per no any
more most much many result results share shares stock stocks price give gives gave get gets got raise raised raises raising launch launched plan plans planned want wants need needs
use uses used hold holds sold sell sells buy bought manage manages own owns offer offers run runs set sets via through also often fully partly ever still even now new big cost
loan loans deposit deposits capex project projects plant lending borrowing borrowings pension provident gratuity sinking venture relief welfare csr employee employees staff
option options reserve contingency hedge alternate alternative alternatives sovereign trust emergency startup startups incentive margin working surplus rescue mutual""")
# what a company is measured by, which schemes are also called: only a fund's own word beside it makes it the fund (the coordinator, 28 Dec 2026)
_MEASURES = tuple(tuple(k.split()) for k in ("dividend yield", "dividend", "earnings yield", "value", "book value", "market value", "equity value", "equity savings", "equity", "savings", "capital",
                                             "credit risk", "income", "debt", "short term debt", "medium term debt", "long term debt"))
_WHEN = re.compile(r"(?:fy)?\d+|years?|yrs?|months?|one|two|three|four|five|seven|ten|last|past|annual|now|today|currently|this")
_OWN = _set("fund funds scheme schemes etf etfs fof nav navs sip sips return returns returned returning")
_OWN_TWO = frozenset((("expense", "ratio"), ("exit", "load"), ("mutual", "fund"), ("direct", "plan"), ("regular", "plan")))
MOST = 9                                                   # the words a scheme's own name takes ("SBI CRISIL IBX SDL Index - June 2034 Fund")
_PRIVATE = (("private", "equity"),)
_TALK = re.compile(r"\b(?:navs?|expense ratio|exit load|ter|invest(?:ed|ing)? in|sip in|holdings|fund managers?|returns?|returned|lump ?sum)\b", re.I)
_NOT_TALK = re.compile(r"\breturns? (?:on|to|ratio)\b|\bshareholders?\b", re.I)
_WORD = re.compile(r"[A-Za-z0-9&]+")


class _W(NamedTuple):
    low: str
    start: int
    end: int
    joined: bool                                           # only a space or a hyphen stands before it: the phrase goes on
    owned: bool                                            # "'s" follows it


def _words(q: str) -> List[_W]:
    out: List[_W] = []
    at = 0
    for m in _WORD.finditer(q):
        if m.group(0) == "s" and out and q[at:m.start()] in ("'", "’"):
            out[-1] = out[-1]._replace(owned=True)
            at = m.end()
            continue
        gap = q[at:m.start()].strip()
        out.append(_W(m.group(0).lower(), m.start(), m.end(), bool(out) and gap in ("", "-", "–"), False))
        at = m.end()
    return out


def _starts(w: Sequence[_W], i: int, phrases: Sequence[Tuple[str, ...]]) -> int:
    """How many words from i are one of the phrases, unbroken; 0 for none."""
    for p in phrases:
        if i + len(p) <= len(w) and all(w[i + k].low == p[k] and (k == 0 or w[i + k].joined) for k in range(len(p))):
            return len(p)
    return 0


def _after(w: Sequence[_W], i: int, most: int) -> List[str]:
    """The next words of the same phrase, from i."""
    out: List[str] = []
    while i < len(w) and w[i].joined and len(out) < most:
        out.append(w[i].low)
        i += 1
    return out


def _no_name(w: Sequence[_W], p: int) -> bool:
    """A word no scheme's name has inside it; "Nifty IT" and "New Age" are names."""
    if (w[p].low == "it" and w[p - 1].low == "nifty") or (w[p].low == "new" and _after(w, p + 1, 1) == ["age"]):
        return False
    return w[p].low in _NOT_A_NAME or w[p].low.endswith("ly")


def _plan(w: Sequence[_W], i: int) -> int:
    """The end of what belongs to a fund's name after its fund word: "FoF", "Direct Plan", "SIP"."""
    while i < len(w) and w[i].joined:
        if w[i].low in _FUND or w[i].low in _LOOSE:
            i += 1
        elif w[i].low == "passive" and _after(w, i + 1, 1)[:1] in (["fof"], ["fund"]):
            i += 2
        elif w[i].low in ("direct", "regular") and i + 1 < len(w) and w[i + 1].joined and w[i + 1].low in ("plan", "growth"):
            i += 2
        else:
            break
    return i


def _own(w: Sequence[_W], n: int) -> bool:
    """A word only a fund has stands at n; "returns on equity" and "returns to shareholders" are a company's."""
    if not 0 <= n < len(w):
        return False
    nxt = w[n + 1].low if n + 1 < len(w) else ""
    return (w[n].low in _OWN and not (w[n].low.startswith("return") and nxt in ("on", "to", "ratio"))) or (w[n].low, nxt) in _OWN_TWO


def _measure(w: Sequence[_W], i: int, h: int, e: int) -> bool:
    """The house's name is w[i:h] and w[h:e] may be a scheme's: whether those words are only a company's measure ("dividend yield", "dividend yield
    2026"), with no word of a fund's right after them ("... Fund", "... 5 year returns") or right before ("the NAV of ...")."""
    if w[h - 1].low == "mf":                               # "LIC MF" is the fund house, no company
        return False
    said = [x.low for x in w[h:e] if not _WHEN.fullmatch(x.low)]
    if tuple(said) not in _MEASURES:
        return False
    n = e
    while n < len(w) and n < e + 4 and w[n].joined and _WHEN.fullmatch(w[n].low):
        n += 1
    b = i - 1
    while b > 0 and w[b].low in ("the", "of", "in", "for", "from"):
        b -= 1
    before = b < i - 1 and (_own(w, b) or (b > 0 and _own(w, b - 1) and w[b].low in ("ratio", "load", "fund", "plan")))
    return not ((n < len(w) and w[n].joined and _own(w, n)) or before)


def _read(w: Sequence[_W], i: int, h: int, talk: bool) -> int:
    """The house's name is w[i:h]. The end of the fund's name; 0 where the words after it speak of the company; -1 where they say nothing of funds."""
    if h >= len(w) or not w[h].joined or w[h].low in _COMPANY:
        return -1
    union, owned = w[i].low == "union", w[h - 1].owned
    aux = i > 0 and w[i].joined and w[i - 1].low in _AUX
    k = h + 1 if w[h].low == "magnum" else h
    sure, either = _starts(w, k, _SURE), _starts(w, k, _EITHER)
    if sure or either:
        end = k + (sure or either)
        if w[end - 1].low == "nifty":
            nxt = _after(w, end, 2)
            end += 2 if nxt[:1] == ["next"] and nxt[1:] and nxt[1].isdigit() else 1 if nxt and nxt[0].isdigit() else 0
        for p in range(end, min(end + MOST, len(w))):         # "Mid-Cap Opportunities Fund", "Nifty 50 Equal Weight Index Fund"
            if not w[p].joined or _no_name(w, p):
                break
            if w[p].low in _FUND or (w[p].low in _LOOSE and p == end) or (p == end and _plan(w, p) > p):
                return _plan(w, p)
            if w[p].low == "index" and (_after(w, p + 1, 1) or ["nav"])[0] in _NEXT - _FUND:
                return p + 1                               # "HDFC Nifty 50 Index returns"; never "SBI Nifty index weight"
        nxt = _after(w, end, 2)
        if nxt[:1] == ["on"] and nxt[1:] and nxt[1] in _NEXT:
            nxt = nxt[1:]                                  # "HDFC Mid Cap on returns, risk and cost"
        if nxt and nxt[0] in _LISTED:
            return 0                                       # "SBI large cap stock"
        if sure:
            return 0 if _measure(w, i, h, end) else end    # "HDFC equity savings"
        if i > 0 and w[i].joined and w[i - 1].low in _IS_IT and (not nxt or nxt[0] in _ENDS):
            return 0                                       # "Is HDFC large cap or mid cap?"
        return end if not owned and (not nxt or nxt[0] in _NEXT) else 0
    if union:
        return -1                                          # "Union scheme spending": the government's; its schemes are known by their kind
    p = h
    while p < min(h + MOST, len(w)) and w[p].joined and w[p].low not in _FUND and w[p].low not in _LOOSE and not (w[p].low == "mutual" and p == h):
        if w[p].low in ("direct", "regular") and p == h and _plan(w, p) > p:
            return _plan(w, p)                             # "HDFC direct plan"
        if _no_name(w, p) or _starts(w, p, HOUSES) or _starts(w, p, _PRIVATE):
            return -1
        p += 1
    if p >= min(h + MOST, len(w)) or not w[p].joined:
        return -1
    after = _after(w, p + 1, 3)
    if w[p].low == "mutual":
        if after[:1] not in (["fund"], ["funds"]):
            return -1
        return 0 if owned or any(x in _WORK for x in after[1:]) else _plan(w, p + 1)
    if w[p].low in _FUND and w[p].low != "fund":
        return 0 if p == h and any(x in _WORK for x in after) else _plan(w, p)
    mine = talk and not aux and not owned and (not after or after[0] in _NEXT) and not any(x in _WORK for x in after)
    if p == h or w[p].low in _LOOSE:
        return _plan(w, p) if mine else 0                  # "HDFC fund returns"; never "SBI funds from deposits", "Tata scheme of arrangement"
    if after and after[0] in _MONEY and not (after[0] in ("for", "by") and talk):
        return 0                                           # "SBI infrastructure fund raising"
    known = any(x.low in _THEME for x in w[h:p])
    if aux and not (not after or after[0] in _NEXT):
        return 0                                           # "Did Tata digital fund Paytm?"
    return _plan(w, p) if known or mine else 0


def _all(question: str) -> List[Tuple[int, int, int]]:
    """Every fund house in the question: (start, end of the fund's name or of the house's, what it is: 1 a fund, 0 the company, -1 not said)."""
    q = question or ""
    w = _words(q)
    talk = bool(_TALK.search(q)) and not _NOT_TALK.search(q)
    out, i = [], 0
    while i < len(w):
        n = _starts(w, i, HOUSES)
        if not n:
            i += 1
            continue
        end = _read(w, i, i + n, talk)
        out.append((w[i].start, w[(end if end > 0 else i + n) - 1].end, 1 if end > 0 else end))
        i = end if end > 0 else i + n
    return out


def _tries(q: str) -> List[Tuple[int, List[Tuple[int, str]]]]:
    """[(start, [(end, name), ...])]: each house's name that the words do not make a fund, with what may be the rest of a scheme's name, worth
    looking up: up to a fund's own last word; the exact name, right before a word only a fund has or as the whole question; and, where the words say
    nothing at all, its next two words, then the next one."""
    w, out = _words(q), []
    at = {x.start: n for n, x in enumerate(w)}
    for start, end, what in _all(q):
        i = at[start]
        h = next(n for n in range(i, len(w)) if w[n].end == end) + 1 if what != 1 else 0
        if what == 1 or w[h - 1].owned or (h < len(w) and w[h].low in _COMPANY):         # "HDFC Bank fund cost": that company's
            continue
        low = _after(w, h, MOST)
        tries: List[Tuple[int, str]] = []

        def add(n: int, mark: str = "") -> None:
            if _measure(w, i, h, h + n):                   # "LIC dividend yield 2026": the company's
                return
            tries.append((w[h + n - 1].end, mark + " ".join(q[start:w[h + n - 1].end].split())))
        to_fund = next((n + 1 for n, x in enumerate(low) if n and x in _FUND), 0)
        if to_fund:
            add(to_fund)
        whole = next((n for n, x in enumerate(low) if n and (x in _NAV or tuple(low[n:n + 2]) in _NAV_TWO)), 0)
        if not whole and i == 0 and low and h + len(low) == len(w) and len(low) < MOST and not any(x in _SAID for x in low):
            whole = len(low)
        if whole:
            add(whole, EXACT)
        for n in (2, 1) if what == -1 else ():
            if len(low) < n or any(x in _SAID for x in low[:n]) or all(x in _GENERIC for x in low[:n]) or (n == 1 and len(low) > 1 and low[1] not in _NEXT):
                continue
            add(n)
        if tries:
            out.append((start, tries))
    return out


def _settled(q: str) -> List[Tuple[int, int]]:
    """The names only the fund list has settled."""
    if not _said:
        return []
    out = []
    for start, tries in _tries(q):
        for end, name in tries:
            words = _kept(name)
            if words:
                w = _words(q[end:])
                n = 0
                while n < len(w) and w[n].low in words and not q[end:][(w[n - 1].end if n else 0):w[n].start].strip(" -"):
                    n += 1                                 # the rest of the scheme's own name: "Kotak Emerging Equity" + "Fund"
                out.append((start, end + w[n - 1].end if n else end))
                break
    return out


def spans(question: str) -> List[Tuple[int, int]]:
    """Where the question names a fund, as (start, end): by a fund's own words, or by a name the fund list has settled."""
    q = question or ""
    return sorted([(a, b) for a, b, what in _all(q) if what == 1] + _settled(q))


def from_list(question: str) -> List[str]:
    """The names only the fund list settled, as written."""
    return [" ".join((question or "")[a:b].split()) for a, b in _settled(question or "")]


def named(question: str) -> List[str]:
    """The fund names as written, each once."""
    return list(dict.fromkeys(" ".join((question or "")[a:b].split()) for a, b in spans(question)))


def without(question: str) -> str:
    """The question with its fund names taken out, so that what is left names only companies."""
    out, at = [], 0
    for a, b in spans(question):
        out += [(question or "")[at:a], ";"]
        at = b
    return "".join([*out, (question or "")[at:]])


def about_company(question: str, start: int, end: int) -> bool:
    """The stretch question[start:end], read loosely as a fund's name, speaks of the company by the words in it or around it."""
    q = question or ""
    if any(a == start for a, _ in _settled(q)):
        return False
    here = [what for a, _, what in _all(q) if a == start]
    if here and here[0] >= 0:
        return here[0] == 0
    w = _words(q)
    i = next((n for n, x in enumerate(w) if x.start == start), -1)
    h = i + _starts(w, i, HOUSES) if here and i >= 0 else 0
    if h and _measure(w, i, h, sum(1 for x in w if x.start < end)):
        return True                                        # "HDFC dividend yield"
    name = _words(q[start:end])
    if here and (name[0].low == "union" or any((x.low in _NOT_A_NAME and x.low not in ("of", "mutual")) or _starts(name, n, _PRIVATE) for n, x in enumerate(name))):
        return True                                        # "SBI staff provident fund", "HDFC or ICICI large cap", "Union healthcare scheme"
    if here and name[-1].low not in _FUND | _LOOSE and re.match(r"\s?[A-Za-z]", q[end:end + 2]) and _words(q[end:end + 60])[0].low not in _NEXT | {"on"}:
        return True                                        # "HDFC liquid assets ratio", "HDFC PSU loans"; "HDFC Liquid returns" stays the fund
    inside, after = [x.low for x in name], [x.low for x in _words(q[end:end + 60])]
    return any(x in _SAID for x in inside) or (bool(after) and (
        after[0] in _LISTED or after[0].startswith("weight") or (after[0] in _MONEY and inside[-1:] in (["fund"], ["funds"]))))


# "HDFC doing against its large cap" is a sentence about HDFC
_SAID = _set("a an the its it is are was were has have does do did doing done against versus vs than with to for on by from how what which result results share shares stock price")
# words a company's question uses as readily as a scheme's name: a name of these alone is never looked up ("SBI long term borrowings")
_GENERIC = _set("""equity value gold silver index debt income credit growth energy infrastructure bank banking power steel motors results profit price share shares
stock group company companies loan loans sales revenue margin margins dividend capital technology insurance finance financial services housing business long short medium term
low high corporate bond bonds risk savings money market international global india digital quality liquid securities life general prudential mutual q1 q2 q3 q4 quarter year
and or vs new assets asset deposits branches ceo chairman management pharma consumer""")
_NAV = _set("nav return returns sip")                      # words only a fund has, right after its name ("HDFC Liquid returns")
_NAV_TWO = frozenset((("expense", "ratio"), ("exit", "load")))
EXACT = "="                                                # before a name that must be a scheme's whole name
KEEP, MOST_KEPT, SECONDS = 3600.0, 2000, 0.6               # what the list said, for an hour; a lookup is a help, never a wait
UNREAD, REST = 60.0, 5.0                                   # a name whose lookup failed or came late is not asked again for a minute; no name for five seconds
_unread: Dict[str, float] = {}                             # such a name -> when ("" for the list itself): read as before meanwhile, never waited for again
_said: Dict[str, Tuple[float, FrozenSet[str]]] = {}        # a name as asked -> when, and the words of the schemes that hold it (none: no scheme)


def _key(name: str) -> str:
    return re.sub(r"['’]s$", "", name.lower())


def _kept(name: str) -> Any:
    got = _said.get(_key(name))
    return got[1] if got and time.monotonic() - got[0] < KEEP else None


def _late(name: str) -> bool:
    """The list did not answer for this name within the last minute, or for any name within the last seconds."""
    now = time.monotonic()
    return now - _unread.get(_key(name).lstrip(EXACT), -UNREAD) < UNREAD or now - _unread.get("", -REST) < REST


def _whole(name: Any) -> List[str]:
    """A scheme's name word by word, but for "fund" or "scheme" at its end; "Pru" as the house writes it in full."""
    w = re.findall(r"[a-z0-9]+", str(name or "").lower().replace("&", " and ").replace("’", "").replace("'", ""))
    while w and w[-1] in ("fund", "scheme", "plan"):
        w.pop()
    return ["prudential" if x == "pru" else x for x in w]


def _schemes(name: str, found: Any) -> FrozenSet[str]:
    """The words of the schemes in the fund search's answer that hold every word of `name`, at least one of them not the house's. Pure: tested."""
    from .answerfund import _tokens
    exact, name = name.startswith(EXACT), name.lstrip(EXACT)
    full = lambda x: ["prudential" if t == "pru" else t for t in _tokens(x)]             # noqa: E731
    asked, out = full(name), set()
    want = set(asked)
    for g in (found or {}).get("items") or [] if isinstance(found, dict) else []:
        house, theirs = set(full(g.get("amc"))), full(g.get("name"))
        own, rest = set(theirs), iter(theirs)
        if not asked or theirs[:1] != asked[:1] or asked[0] not in house:
            continue                                       # another house's scheme
        in_order = all(w in rest for w in asked if w not in house)      # "SBI index weight" is not "SBI Nifty50 Equal Weight Index"
        if exact:
            holds = _whole(name) == _whole(g.get("name")) and bool(set(_whole(name)) - set(_whole(g.get("amc"))))
        else:
            holds = bool(want - house) and want <= own | house and in_order
        if holds:
            out |= {w.lower() for w in str(g.get("name") or "").split()} | own | {"fund"}
    return frozenset(out)


LIMIT = 50                                                 # the most the fund search gives; the exact name may stand behind larger funds


async def settle(gw: Any, question: str) -> None:
    """Looks the names the words leave open up in FinLit's fund list and keeps what it says; at most three names. A list that cannot be read, or
    not in time, settles nothing: the question is then read as before, and its names are not looked up again for a minute, so the readers of one
    answer wait for a slow list once."""
    asked = _tries(question or "")[:3]
    names = [name for _, tries in asked for _, name in tries if _kept(name) is None]
    if not names or all(_late(name) for name in names):
        return

    async def look() -> None:
        for _, tries in asked:
            for _, name in tries:
                bare = _key(name).lstrip(EXACT)
                if _kept(name) is None and not _late(name):
                    found = await gw.json("/api/mf/search", {"q": bare[:80], "limit": LIMIT}, subject="Fund search")
                    if len(_said) >= MOST_KEPT:
                        _said.clear()
                    for as_asked in (bare, EXACT + bare):
                        _said[as_asked] = (time.monotonic(), _schemes(as_asked, found))
                if _kept(name):
                    break
    try:
        await asyncio.wait_for(look(), SECONDS)
    except BaseException as e:                             # not read, or not in time: as before (a caller's own time running out too)
        if len(_unread) >= MOST_KEPT:
            _unread.clear()
        _unread.update({k: time.monotonic() for k in ("", *(_key(name).lstrip(EXACT) for name in names if _kept(name) is None))})
        if not isinstance(e, Exception):
            raise
