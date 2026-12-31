"""The WHAT MANAGEMENT SAID answer (task #938, the coordinator, 27 Dec 2026; ANSWER-PRESENTATION.md type "management": quote, table, points).

"What did management say about demand on the last earnings call?", "the capex plan and how it is funded", "is growth from volume or price",
"is it gaining or losing share": line one is what was said on the asked subject, by whom (the role) and on which date, with the reason where the
call gives one; then at most two quotes, word for word and whole sentences, each with its speaker, call date and page; a table where figures were
given (guidance: the measure, what was said, by when, and what was reported since); beside it what FinLit's own figures show for the same quarter
(the statement stays the company's, the figure is the filing's; never a judgement of the claim); and what was not said, only after the whole
transcript FinLit holds was searched.

Where the words come from, in order: the checked article of the newest call transcript (pagecards.last_call: each point in management's words with
its quote verified on its page), then the transcript's own pages for the whole sentence and the speaker, then the promise tracker's claims
(promises.for_symbol) for what was reported since. A call FinLit hasn't read gives "FinLit hasn't read ..." with the filing's link and one line of what
FinLit does hold. Nothing here reads a file or asks a model. Pure: tests/test_answer_said.py."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F

# (key, how a question names the subject, the article's sections that speak of it, words a sentence on it holds, heading)
SUBJECTS: Tuple[Tuple[str, "re.Pattern[str]", Tuple[str, ...], "re.Pattern[str]", str], ...] = (
    ("volprice", re.compile(r"\bvolumes?\b.{0,40}\bprices?\b|\bprices?\b.{0,40}\bvolumes?\b|\b(?:organic|inorganic)\b|\bacquisitions?\b.{0,30}\bgrowth\b", re.I),
     ("demand", "margins", "overview", "guidance"), re.compile(r"\bvolumes?\b|\bpric(?:e|es|ing)\b|\bacquisitions?\b|\binorganic\b", re.I), "volume and price"),
    ("share", re.compile(r"\bmarket share\b|\b(?:gain\w*|los\w*|lost) (?:market )?share\b|\bshare (?:gain|loss)\b", re.I),
     ("demand", "segments", "overview"), re.compile(r"\bmarket shares?\b|\bshare of (?:the )?(?:market|industry)\b|\b(?:gain\w*|los\w*|lost) share\b", re.I), "market share"),
    ("capex", re.compile(r"\bcapex\b|\bcapital (?:expenditure|spending|spend)\b|\bexpansion\b|\bnew (?:plant|capacity)\b|\bcapacity\b|\bfund(?:ed|ing)\b", re.I),
     ("capex", "guidance", "overview"), re.compile(r"\bcapex\b|\bcapital expenditure\b|\bcapacit(?:y|ies)\b|\b(?:capacity|plant|brownfield|greenfield) expansion\b|\bexpansion plans?\b|"
               r"\binvest(?:ment|ing)?\b|\bfund(?:ed|ing)\b|\baccruals?\b|\bborrow\w*\b|\bdebt\b|\bnew (?:plant|facility|line)\b", re.I),
     "capex and its funding"),
    ("demand", re.compile(r"\bdemand\b|\brural\b|\burban\b|\bconsumption\b|\border (?:book|inflow|pipeline)s?\b|\bvolumes?\b", re.I),
     ("demand", "overview", "guidance", "segments"), re.compile(r"\bdemand\b|\brural\b|\burban\b|\bconsumption\b|\border (?:book|inflow|pipeline)s?\b|\bvolumes?\b", re.I), "demand"),
    ("credit", re.compile(r"\bcredit costs?\b|\basset quality\b|\bNPAs?\b|\bslippages?\b|\bprovisions?\b", re.I), ("guidance", "risks", "margins", "overview"),
     re.compile(r"\bcredit costs?\b|\basset quality\b|\bNPAs?\b|\bslippages?\b|\bprovision\w*\b|\bstage (?:2|3|two|three)\b", re.I), "credit cost"),
    ("margins", re.compile(r"\bmargins?\b|\bcosts?\b|\binflation\b", re.I), ("margins", "guidance"),
     re.compile(r"\bmargins?\b|\bcosts?\b|\binflation\b|\bebitda\b", re.I), "margins and costs"),
    ("guidance", re.compile(r"\bguidance\b|\boutlook\b|\bexpect\w*\b|\btarget\w*\b", re.I), ("guidance", "overview"),
     re.compile(r"\bguid\w+\b|\boutlook\b|\bexpect\w*\b|\btarget\w*\b", re.I), "outlook"),
)
_SAID = re.compile(r"\b(?:management|ceo|cfo|chairman|md|con-?call|concall|earnings call|the call)\b.*\b(?:say|said|saying|guid\w*|comment\w*|talk\w*|told|spoke)\b|"
                   r"\bwhat did .{1,60} (?:say|tell)\b|\bmanagement (?:commentary|guidance)\b", re.I)
_ON_ITS_OWN = re.compile(r"\bhow (?:is|was|will) .{0,40}\b(?:capex|expansion)\b.{0,30}\bfund\w*\b|\bcapex plan\b|"
                         r"\b(?:volume|price)\b.{0,20}\bor\b.{0,20}\b(?:price|volume|acquisitions?)\b|\b(?:gaining|losing) (?:market )?share\b", re.I)
# the splits a company itself draws (the coordinator: a demand answer keeps the company's own split, urban and rural, India and abroad)
SPLITS = (("rural", re.compile(r"\brural\b", re.I)), ("urban", re.compile(r"\burban\b", re.I)),
          ("abroad", re.compile(r"\b(?:international|overseas|exports?|abroad|global)\b", re.I)), ("India", re.compile(r"\b(?:domestic|India)\b")))
QUOTE_WORDS = 45                 # a quote on Auto: whole sentences, at most about this many words; a longer one goes to the detail
QUOTES = 2
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ROLE_WORDS = (("chief executive", re.compile(r"\bchief executive\b|\bCEO\b", re.I)), ("managing director", re.compile(r"\bmanaging director\b|\bMD\b", re.I)),
               ("chairman", re.compile(r"\bchair(?:man|person)\b", re.I)), ("chief financial officer", re.compile(r"\bchief financial\b|\bCFO\b|\bfinance director\b", re.I)),
               ("chief operating officer", re.compile(r"\bchief operating\b|\bCOO\b", re.I)), ("executive director", re.compile(r"\bexecutive director\b", re.I)))
_TURN = re.compile(r"(?<![@\w.])((?:M[rs]s?\.?\s+|Dr\.?\s+)?[A-Z][a-z]+(?:\s+(?:[A-Z]\.|[A-Z][a-z]+)){0,3}):\s")
_NOT_PEOPLE = {"Moderator", "Operator", "Note", "Disclaimer", "Email", "Sub", "Subject", "Ref", "Encl", "Website", "Symbol"}
# words of a page's furniture that never make a person's name ("Meeting Audio:", "Company Secretary Membership No:")
_FURNITURE = re.compile(r"\b(?:Audio|Meeting|Transcript|Event|Conference|Call|Membership|Secretary|Company|Limited|Ltd|Page|Date|Time|Investor|Relations|Link|"
                        r"Presentation|Scrip|Code|Symbol|Office|Corporate|Registered|Duration|Webcast|Video|Recording|Website|Email|Phone|Fax|"
                        r"Management|Participants?|Moderator|Operator|Analysts?|Q[1-4]|FY\d*)\b")
# a speaker line with its role and no colon ("Soumen Ray \u2013 Group Chief Financial Officer, Bharti Airtel Limited Thank you ...")
_TURN2 = re.compile(r"(?<![\w.])((?:M[rs]s?\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\s+[\u2013\u2014-]\s+((?:Group\s+|Joint\s+|Deputy\s+)?"
                    r"(?:Chief|Managing|Executive|Chairman|Chairperson|Whole[- ]time|President|CEO|CFO|MD)\b[^,.;]{0,80})")
# turns marked by kind ("Company Speaker (Sh Srinivas Tuttagunta)", "Questioner (Probal Sen \u2013 ICICI Securities)"), and a participants list
# ("\u2022 Sh V Srikanth, CFO, Reliance Industries Limited")
_HONOUR = r"(?:Sh(?:ri)?\.?|Smt\.?|Mr\.?|Ms\.?|Mrs\.?|Dr\.?)?\s*"
_TURN3 = re.compile(r"Company Speaker\s*\(\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})\s*\)")
_ASK3 = re.compile(r"Questioner\s*\(\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})\s*[\u2013\u2014\-)]")
_LISTED = re.compile(r"\u2022\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}),\s*([^,\u2022]{2,60})")
_OPEN_ENDS = re.compile(r"\b(?:first question|question[- ]and[- ]answer session|open (?:the floor|it up) for (?:questions|Q&A))\b", re.I)
_ASKER = re.compile(r"(?:question|questions) (?:is |comes )?from (?:the line of )?(?:M[rs]s?\.?\s+|Dr\.?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})")
# a sentence that leans on the one before it ("Corresponding market share for the previous period was 8.3%.") does not stand as a quote alone
_LEANS = re.compile(r"^(?:(?:And|But|So),?\s+(?:similarly|likewise|correspondingly|this|that|these|those|it)\b|Also|Similarly|Likewise|Corresponding|Correspondingly|This|That|These|Those|It|They|Here|There|Which|As a result|Hence|Thus)\b", re.I)
_LABEL = re.compile(r"^(?:Management|(?:M[rs]s?\.?\s+|Dr\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}):\s+")
_SENT = re.compile(r"(?<=[.?!])\s+(?=[A-Z\"“(])")


def asked(question: str) -> Optional[str]:
    """The subject when the question asks what the management said (or asks something only the call can answer: how capex is funded, volume or
    price, gaining or losing share), else None."""
    q = question or ""
    if not (_SAID.search(q) or _ON_ITS_OWN.search(q)):
        return None
    return next((key for key, rx, *_ in SUBJECTS if rx.search(q)), "general")


def _subject(key: str) -> Tuple[Tuple[str, ...], "re.Pattern[str]", str]:
    for k, _, sections, words, heading in SUBJECTS:
        if k == key:
            return sections, words, heading
    return ("overview", "guidance"), re.compile(r"."), "the quarter"


STRONG = {"capex": re.compile(r"\bcapex\b|\bcapital (?:expenditure|spending)\b|\binvestment (?:program\w*|plan)\b|\bfunded\b", re.I),
          "credit": re.compile(r"\bcredit costs?\b", re.I), "share": re.compile(r"\bmarket shares?\b", re.I),
          "volprice": re.compile(r"\bvolume growth\b|\bpric(?:e|ing) (?:growth|increase|hike|cut)s?\b", re.I)}


_ADDS_CAPACITY = re.compile(r"\b(?:add\w*|expan\w+|new|increas\w+|commission\w*|set(?:ting)? up|build\w*|achiev\w+|go(?:ing)? up to)\b.{0,60}\bcapacit|"
                            r"\bcapacit\w+.{0,40}\b(?:addition|expansion|increase|to \d)", re.I)


def on_subject(key: str, sentence: str) -> bool:
    """Whether a sentence answers the subject, not only touches one of its words: for capex, it names capex, funding or an investment in plant,
    capacity or a project ("investing in customer acquisition" is not capex), or speaks of adding capacity (capacity out of service is not a plan)."""
    if key != "capex":
        return True
    money = re.search(r"(?:Rs\.?|INR|\u20b9|\u20ac|\$|USD|EUR)\s?\d|\d[\d,.]*\s?(?:crores?|cr\b|lakh crores?)", sentence, re.I)   # a bare "million" may be barrels
    invests = re.search(r"\binvest\w*\b", sentence, re.I) and re.search(r"\b(?:capacit\w*|plants?|projects?|facilit\w+|infrastructure|expansion|capex|crores?|"
                                                                 r"program\w*|manufactur\w*|units?|lines?|greenfield|brownfield)\b", sentence, re.I)
    return bool(STRONG["capex"].search(sentence) or invests or re.search(r"\bfund(?:ed|ing)\b|\baccruals?\b|\bborrow\w*\b|\bdebt\b", sentence, re.I)
                or _ADDS_CAPACITY.search(sentence) or (money and re.search(r"\bproject\b|\bplant\b|\bfacility\b|\bcapacity\b", sentence, re.I)))


def _strong(key: str) -> Optional["re.Pattern[str]"]:
    """How a question names the subject most squarely: a sentence that names it so comes before one that only touches it."""
    return STRONG.get(key) or next((rx for k, rx, *_ in SUBJECTS if k == key), None)


_HEADER = re.compile(r"[^.?!]{0,140}?\bPage \d+ of \d+\b\s*", re.I)     # a running page header glued into the text ("... Limited Page 3 of 25")
_BOILER = re.compile(r"\bsafe harbo(?:u)?r\b|\bforward[- ]looking\b|\bladies and gentlemen\b|\bwelcome to\b|\bthank you\b|\bnext question\b|"
                     r"\bplease go ahead\b|\bline (?:is|has been) (?:open|unmuted)\b|\bjoin(?:ing)? us\b|\bplease visit\b|\bfor further (?:updates|queries)\b|\bwww\.|@\w+\.\w", re.I)


def _flat(t: Any) -> str:
    return _HEADER.sub(" ", " ".join(str(t or "").split())).strip()


def day(iso: Any) -> str:
    """'28 Oct 2026' from an ISO date; '' when it is not one."""
    s = str(iso or "")[:10]
    try:
        d = date.fromisoformat(s)
    except ValueError:
        return ""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _sentences(page: str) -> List[Tuple[int, str]]:
    """(start, sentence) of a page's flat text."""
    out, at = [], 0
    for part in _SENT.split(page):
        i = page.find(part, at)
        out.append((i, part))
        at = i + len(part)
    return out


def whole(pages: Sequence[str], quote: str, page: int) -> Optional[str]:
    """The whole sentence(s) of the page that hold a checked quote, cut only at a sentence's end; None when the quote is not on the page."""
    from .articles import _norm
    if not (0 < page <= len(pages)):
        return None
    text = _flat(pages[page - 1])
    q = _norm(_flat(quote).strip(' "\u201c\u201d'))
    if len(q.split()) < 5 or q not in _norm(text):
        return None
    sents = _sentences(text)
    hit = [s for _, s in sents if _norm(s) and (_norm(s) in q or q[:60] in _norm(s) or q[-60:] in _norm(s))]
    if not hit:
        return None
    first = next(i for i, (_, s) in enumerate(sents) if s == hit[0])
    last = max(i for i, (_, s) in enumerate(sents) if s in hit)
    return " ".join(s for _, s in sents[first:last + 1]).strip()


def roles(pages: Sequence[str]) -> Dict[str, str]:
    """The management list on a transcript's first pages: {name: role in plain words} ("Priya Nair - Chief Executive Officer & Managing Director")."""
    head = _flat(" ".join(pages[:3]))
    out: Dict[str, str] = {}
    for m in re.finditer(r"(?:M[rs]s?\.?\s+|Dr\.?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\s*(?:[-\u2013,]|\u2014)\s*([^\u2013\-]{3,90}?)(?=\s+(?:M[rs]s?\.|Dr\.)\s|\s+Moderator|;|\s+and\s+M[rs]|$)", head):
        found = sorted(((mm.start(), word) for word, rx in _ROLE_WORDS for mm in [rx.search(m.group(2))] if mm), key=lambda t: t[0])
        role = " and ".join(dict.fromkeys(w for _, w in found[:2]))             # "Chairman and Managing Director" read whole
        if role and m.group(1) not in out:
            out[m.group(1)] = role
    for m in _LISTED.finditer(_flat(" ".join(pages[:3]))):
        name, raw = m.group(1).strip(), m.group(2).strip()
        found = sorted(((mm.start(), word) for word, rx in _ROLE_WORDS for mm in [rx.search(raw)] if mm), key=lambda t: t[0])
        if name not in out:
            out[name] = " and ".join(dict.fromkeys(w for _, w in found[:2])) or raw.lower()
    for m in _TURN2.finditer(_flat(" ".join(pages))):
        name = re.sub(r"^(?:M[rs]s?\.?)\s+", "", m.group(1))
        found = sorted(((mm.start(), word) for word, rx in _ROLE_WORDS for mm in [rx.search(m.group(2))] if mm), key=lambda t: t[0])
        if found and name not in out:
            out[name] = " and ".join(dict.fromkeys(w for _, w in found[:2]))
    return out


class Speakers:
    """Who speaks where in one transcript, worked out once: the flat text with each page's start, the turns ("Name:" or "Name \u2013 Role")
    that are people, the management list's roles, the analysts the moderator introduces and where the opening remarks end."""

    def __init__(self, pages: Sequence[str]) -> None:
        import bisect
        self._bisect = bisect
        self.starts, parts, at = [], [], 0
        for p in pages:
            self.starts.append(at)
            parts.append(_flat(p))
            at += len(parts[-1]) + 1
        self.text = " ".join(parts)
        self.roles = roles(pages)
        turns = sorted([(m.start(), m.group(1)) for m in _TURN.finditer(self.text)] + [(m.start(), m.group(1)) for m in _TURN2.finditer(self.text)]
                       + [(m.start(), m.group(1)) for m in _TURN3.finditer(self.text)] + [(m.start(), m.group(1)) for m in _ASK3.finditer(self.text)])
        for m in _TURN3.finditer(self.text):                 # a company speaker is the company's, with the participants list's role where it has one
            self.roles.setdefault(m.group(1), "management")
        named = [(i, re.sub(r"^(?:M[rs]s?\.?|Dr\.?)\s+", "", n)) for i, n in turns]
        # a speaker is a person on the management list, or a full name (two words or more) that no page furniture makes; "Time:" is no one
        self.turns = [(i, n) for i, n in named if n in self.roles or (len(n.split()) >= 2 and not _FURNITURE.search(n) and n not in _NOT_PEOPLE)]
        self.at_ = [i for i, _ in self.turns]
        self.askers = {m.group(1) for m in _ASKER.finditer(self.text)} | {m.group(1) for m in _ASK3.finditer(self.text)}
        opening = _OPEN_ENDS.search(self.text) or _ASKER.search(self.text) or _ASK3.search(self.text)
        # the opening remarks end where the first question comes; a marker past the transcript's first half is not trusted (no opening then)
        self.opening_end = opening.start() if opening and opening.start() <= len(self.text) // 2 else 0

    def where(self, page: int, sentence: str) -> int:
        start = self.starts[page - 1] if 0 < page <= len(self.starts) else 0
        return self.text.find(_flat(sentence)[:60], start)

    def at(self, page: int, sentence: str) -> str:
        """The name of the person whose turn holds a sentence: the last turn before it."""
        pos = self.where(page, sentence)
        if pos < 0:
            return ""
        k = self._bisect.bisect_left(self.at_, pos) - 1
        return self.turns[k][1] if k >= 0 else ""


def speaker_at(pages: Sequence[str], page: int, sentence: str) -> str:
    """The name of the person whose turn holds a sentence (Speakers.at, for one sentence)."""
    return Speakers(pages).at(page, sentence)


def askers(pages: Sequence[str]) -> set:
    """The analysts the moderator introduces ("The next question is from the line of Asha Iyer from ..."): their words are never the company's."""
    return {m.group(1) for m in _ASKER.finditer(_flat(" ".join(pages)))}


def _role_of(name: str, role: Dict[str, str]) -> str:
    """The person's role: the name itself, else the one list entry it is the end or the start of; two such entries (two Shahs): none."""
    if not name:
        return ""
    if name in role:
        return role[name]
    near = [v for k, v in role.items() if k.endswith(name) or name.endswith(k)]
    return near[0] if len(near) == 1 else ""


def _who(name: str, role: Dict[str, str], company: str, opening: bool = False) -> Tuple[str, str]:
    """(how line one names the speaker, how the quote's speaker reads)."""
    if not name and opening:
        return f"{F.whose(company)} management", f"{F.whose(company)} management, opening remarks"
    r = _role_of(name, role)
    if name and r == "management":                         # a company speaker with no role on the list
        return f"{F.whose(company)} management", f"{name}, for the company"
    if name and r:
        return f"{F.whose(company)} {r}", f"{name}, {r}"
    return f"{F.whose(company)} management", f"{F.whose(company)} management"


class _Call:
    """The call read: its date, quarter, pages and checked points."""

    def __init__(self, call: Dict[str, Any], cards: Sequence[Dict[str, Any]]) -> None:
        self.link = str(call.get("link") or "")
        self.filed = str(call.get("filed") or "")[:10]
        self.pages = [_flat(p) for p in call.get("pages") or []]
        self.speakers = Speakers(self.pages)
        self.sections = ((call.get("article") or {}).get("sections") or {}) if isinstance(call.get("article"), dict) else {}
        card = next((c for c in cards or [] if (((c.get("transcript") or {}).get("doc") or {}).get("link")) == self.link), None)
        # the quarter and the call's day from the Concall Monitor's card (the results-call rule, #2824), else the filing's day
        self.day = str((card or {}).get("date") or "")[:10]
        self.quarter = str((card or {}).get("quarter") or "") if (card or {}).get("resultsCall", True) else ""
        if not (card or {}).get("quarter") and (card is None or card.get("resultsCall", True)):
            # no card of the Concall Monitor's: the quarter the transcript itself names most ("Q2 FY27"), if it names one
            from collections import Counter
            named = Counter(re.sub(r"\s+", " ", m).replace("'", "") for m in re.findall(r"\bQ[1-4]\s?FY\s?'?\d{2}\b", self.speakers.text))
            self.quarter = re.sub(r"Q(\d)\s?FY\s?", r"Q\1 FY", named.most_common(1)[0][0]) if named else ""
        self.results = bool((card or {}).get("resultsCall"))

    def when(self) -> str:
        if day(self.day):
            return f"the call of {day(self.day)}" + (f" ({self.quarter})" if self.quarter else "")
        return f"the call whose transcript was filed on {day(self.filed)}" + (f" ({self.quarter})" if self.quarter else "")

    def points(self, sections: Sequence[str]) -> List[Dict[str, Any]]:
        """The article's points of these sections whose quote is on its page, in the sections' order."""
        out = []
        for sec in sections:
            for x in self.sections.get(sec) or []:
                if not isinstance(x, dict):
                    continue
                page = int(x["page"]) if str(x.get("page") or "").isdigit() else 0
                full = whole(self.pages, str(x.get("quote") or ""), page)
                full = _LABEL.sub("", full) if full else full    # the turn's own label ("Management:", "Asha Rao:") is not their words
                if full:
                    out.append({"point": _flat(x.get("point")), "quote": full, "page": page, "section": sec})
        return out

    def search(self, words: "re.Pattern[str]", role: Optional[Dict[str, str]] = None, strong: Optional["re.Pattern[str]"] = None) -> List[Dict[str, Any]]:
        """Every sentence of the whole transcript that speaks of the subject (the "doesn't mention" check reads all of it), management's own first:
        a moderator's, an analyst's question and the opening formalities are never the company's words; the sentences that name the subject
        most come first."""
        out = []
        sp = self.speakers
        for n, page in enumerate(self.pages, 1):
            for _, s in _sentences(page):
                if words.search(s) and 6 <= len(s.split()) <= 80 and s.rstrip()[-1:] in (".", "!", "\u201d", '"') and not _BOILER.search(s) and not _LEANS.search(s.strip()):
                    who = sp.at(n, s)
                    pos = sp.where(n, s)
                    if who in sp.askers:
                        continue                          # an analyst the moderator introduced: never the company's words
                    if role is not None and who and not _role_of(who, role):
                        if not 0 <= pos < sp.opening_end:
                            continue                      # a name with no role on any list, past the opening remarks: never taken for the company
                        who = ""                          # in the opening remarks: the management's, told as such, never by a name we can't place
                    opening_part = not who and 0 <= pos < sp.opening_end      # before the first question: the management's opening remarks
                    if role is not None and not who and not opening_part:   # no speaker found: whose words they are is not known
                        continue
                    s = _LABEL.sub("", s.strip())           # the turn's own label ("Management:", "Asha Rao:") is not their words
                    out.append({"point": "", "quote": s.strip(), "page": n, "section": "transcript", "opening": opening_part, "name": who,
                                "hits": len(words.findall(s)) + 3 * (len(strong.findall(s)) if strong else 0)})
        return sorted(out, key=lambda p: -p["hits"])


def _figures(d: F._Doc, who: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One point of what FinLit's own figures show for the newest quarter: revenue and its change on a year earlier (results filing linked)."""
    q = F.quarter_of(who.get("fin"), None)
    if q is None:
        return None
    sym = who["symbol"]
    x = F._Lines(d, q, who.get("lender") or "company", d.source(f"{F.RESULTS_SRC}, {who['name']}", link=f"/stocks/{sym}#financials"))
    if x.v("rev") is None:
        return None
    chg = x.chg("rev", "then") if x.at.get("then") is not None else None
    claim = f"{x.names['rev']} in {x.period('now')}: {x.c('rev')}" + (f", {{{chg}}} on a year earlier." if chg else ".")
    return {"claim": claim, "meaning": "From the quarter's results filing, set beside what the management said; FinLit does not grade what was said.",
            "about": "figures"}


_SAID_FIGURE = re.compile(r"(?:Rs\.?\s*|INR\s*|\u20b9\s*)?(\d[\d,]*(?:\.\d+)?)\s*(%|percent|per cent|(?:lakh\s+)?crores?|cr\b)?", re.I)


def carry(d: F._Doc, text: str, period: str, src: str, key: str) -> str:
    """The management's own figures in a line, each made a cell sourced to its transcript ("Rs 200 crore" -> {key0}), so no figure is typed. Periods
    ("FY27", "Q4 FY27") and years are left as words. Pure but for the cells it adds."""
    n = [0]

    def put(m: "re.Match[str]") -> str:
        raw, unit = m.group(1).replace(",", ""), (m.group(2) or "").lower()
        if D._PERIOD.fullmatch(m.group(0).strip()) or re.fullmatch(r"(?:19|20)\d{2}", raw):
            return m.group(0)
        v = float(raw) * (100000 if unit.startswith("lakh") else 1)
        u = "pct" if unit in ("%", "percent", "per cent") else "inr_cr" if "cr" in unit else "num"
        cid = f"{key}{n[0]}"
        n[0] += 1
        d.put(cid, D.cell(v, u, period, src))
        return "{" + cid + "}" + (" " if m.group(0).endswith(" ") else "")
    left = D._PERIOD.split(text)
    hold = D._PERIOD.findall(text)
    out = "".join(_SAID_FIGURE.sub(put, part) + (hold[i] if i < len(hold) else "") for i, part in enumerate(left))
    return out


_ASKS_TREND = re.compile(r"\btrend\w*\b|\bover (?:the )?(?:last|past)\b|\bby quarter\b|\bquarterly\b", re.I)


def _by_quarter(who: Dict[str, Any], kid: str) -> List[Dict[str, Any]]:
    """The last five quarters of a measure as the company printed them (FinLit's KPI registry), oldest first, each with its filing."""
    filed = (((who.get("registry") or {}).get("company") or {}).get("kpis") or {}) if isinstance(who.get("registry"), dict) else {}
    by_end: Dict[str, Dict[str, Any]] = {}
    for c in filed.get(kid) or []:
        doc = (c or {}).get("document") or {} if isinstance(c, dict) else {}
        if isinstance(c, dict) and c.get("value") is not None and c.get("periodEnd") and str(doc.get("link") or "").startswith("https://"):
            by_end.setdefault(str(c["periodEnd"]), c)
    return [by_end[k] for k in sorted(by_end)][-5:]


def _credit_first(d: F._Doc, who: Dict[str, Any]) -> str:
    """The first half of "what is the credit cost trend, and what is guided" (BNK-10), in one short sentence: the newest quarter held beside the
    oldest of the last five; that no quarter is held; or that it could not be read just now."""
    held, short = _by_quarter(who, "credit_cost"), who.get("short") or who["name"]
    if not held:
        return f"FinLit couldn't read {F.whose(short)} credit cost by quarter just now. " if who.get("registry_broke") else f"FinLit doesn't hold {F.whose(short)} credit cost by quarter. "

    def put(c: Dict[str, Any], cid: str) -> Tuple[str, str]:
        doc = c["document"]
        src = d.source(str(doc.get("title") or doc.get("kind") or "Company filing"), date=str(doc.get("filed") or "")[:10], page=doc.get("page"), link=doc["link"])
        period = str(c.get("quarter") or c.get("period") or c["periodEnd"])
        return "{" + str(d.put(cid, D.cell(float(c["value"]), "pct2", period, src))) + "}", period
    now, when = put(held[-1], "credit.now")
    if len(held) < 2:
        return f"{F.whose(short)} credit cost was {now} in {when}. "
    then, ago = put(held[0], "credit.then")
    return f"{F.whose(short)} credit cost was {now} in {when}, against {then} in {ago}. "


def _trend(d: F._Doc, who: Dict[str, Any], kid: str, label: str) -> Optional[Dict[str, Any]]:
    """A measure by quarter as the company printed it (FinLit's KPI registry: each value with the filing, page and line it was read from), for a
    question that asks its trend ("the bank's credit cost trend"); the last five quarters held, oldest first. None when fewer than two are held."""
    held = _by_quarter(who, kid)
    if len(held) < 2:
        return None
    parts = []
    for n, c in enumerate(held):
        doc = c["document"]
        src = d.source(str(doc.get("title") or doc.get("kind") or "Company filing"), date=str(doc.get("filed") or "")[:10], page=doc.get("page"), link=doc["link"])
        period = str(c.get("quarter") or c.get("period") or c["periodEnd"])
        cid = d.put(f"trend.{kid}{n}", D.cell(float(c["value"]), "pct2", period, src))
        parts.append(f"{period} {{{cid}}}")
    return {"claim": f"{label} by quarter, as the company printed it: " + ", ".join(parts) + ".", "meaning": "From the company's own filings, beside what the management said.",
            "about": "trend"}


VOLUME_KPIS = (("volume_growth", "Volume growth"), ("underlying_volume_growth", "Underlying volume growth"))


def _volume(d: F._Doc, who: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The company's volume growth for its newest quarter as FinLit's KPI registry holds it (the filing, page and line it was read from), to sit
    beside what the management said of volume and price; None when not held."""
    filed = (((who.get("registry") or {}).get("company") or {}).get("kpis") or {}) if isinstance(who.get("registry"), dict) else {}
    for kid, label in VOLUME_KPIS:
        cells = [c for c in filed.get(kid) or [] if isinstance(c, dict) and c.get("value") is not None and c.get("periodEnd")]
        if not cells:
            continue
        c = max(cells, key=lambda c: str(c["periodEnd"]))
        doc = c.get("document") or {}
        if not str(doc.get("link") or "").startswith("https://"):
            continue
        src = d.source(str(doc.get("title") or doc.get("kind") or "Company filing"), date=str(doc.get("filed") or "")[:10], page=doc.get("page"), link=doc["link"])
        period = str(c.get("quarter") or c.get("period") or "")
        cid = d.put(f"{kid}.now", D.cell(float(c["value"]), "pct", period, src, signed=True))
        return {"claim": f"{label} in {period}: {{{cid}}}, as the company filed it.", "meaning": "From the company's own filing, beside what the management said.",
                "about": "figures"}
    return None


def _claims_table(d: F._Doc, claims: Sequence[Dict[str, Any]], link: str, words: "re.Pattern[str]") -> Optional[Dict[str, Any]]:
    """The guidance the call gave on the subject, from the promise tracker: measure, what was said, by when (a period with a year), what was
    reported since. None under two rows."""
    rows = []
    for c in claims or []:
        if c.get("link") != link or not re.search(r"\b(?:FY|H[12] FY|Q[1-4] FY)\s?\d{2}\b", str(c.get("period") or "")):
            continue
        point = _flat(c.get("point"))
        if not words.search(point + " " + _flat(c.get("quote"))):
            continue
        lo, hi = c.get("low"), c.get("high")
        tsrc = d.source(f"{c.get('symbol') or 'The company'}: earnings call transcript", date=str(c.get("filed") or "")[:10], page=c.get("page"), link=link)
        k = f"g{len(rows)}_"
        said = (carry(d, f"{lo:g}% to {hi:g}%", str(c["period"]), tsrc, k) if lo is not None and hi is not None and lo != hi else
                carry(d, f"about {lo:g}%", str(c["period"]), tsrc, k) if lo is not None and hi == lo else
                carry(d, f"at least {lo:g}%", str(c["period"]), tsrc, k) if lo is not None else "as in its words")
        metric = {"revenue_growth": "Revenue growth", "opm": "Operating margin", "profit_growth": "Net profit growth"}.get(str(c.get("metric") or ""), "")
        if not metric:
            phrase = point.split(",")[0].strip()
            metric = carry(d, phrase, str(c["period"]), tsrc, f"m{len(rows)}_") if 0 < len(phrase) <= 70 else "As in its words"
        v = str(c.get("verdict") or "")
        since = (f"reported for {c.get('actualPeriod')}: " + carry(d, f"{c['actual']:g}%", str(c.get("actualPeriod") or ""), d.source(F.RESULTS_SRC, link=f"/stocks/{c.get('symbol') or ''}#financials"), f"a{len(rows)}_") + f", {v}"
                 if v in ("in line", "above", "below") and c.get("actual") is not None else
                 "not reported yet" if v == "not reported yet" else "not measured by FinLit's figures")
        src = d.source("Promise tracker: the call's guidance against what was reported", link=f"/stocks/{c.get('symbol') or ''}#promises") if v in ("in line", "above", "below") else None
        rows.append({"cells": {"measure": {"text": metric}, "said": {"text": said}, "when": {"text": str(c["period"])},
                               "since": {"text": since}}, **({"source": src} if src else {})})
    if len(rows) < 2:
        return None
    return {"kind": "table", "title": "What was said, and what was reported since",
            "columns": [{"key": "measure", "label": "Measure", "type": "text", "priority": 1}, {"key": "said", "label": "What was said", "type": "text", "priority": 1},
                        {"key": "when", "label": "By when", "type": "text", "priority": 1}, {"key": "since", "label": "Since", "type": "text", "priority": 2}],
            "rows": [{"cells": r["cells"]} for r in rows[:6]]}


_FILLER = re.compile(r"^(?:(?:So|And|Well|Now|Also|Actually|Basically)\b,?\s+)+", re.I)


def _lower_first(s: str, text: str = "") -> str:
    """'Domestic demand ...' -> 'domestic demand ...' after "said that"; a name keeps its capital: a word the transcript writes in mid-sentence
    with a capital at least as often as without ("Voltbek", "Airtel"), or one in capitals ("ARPU")."""
    w = re.sub(r"\W+$", "", s.split(" ", 1)[0])
    if not w or (w.isupper() and w != "A"):                # "A price increase was taken" opens on an article, not on a name
        return s
    capital = len(re.findall(r"[a-z,;] " + re.escape(w) + r"\b", text))
    if capital and capital >= len(re.findall(r"\b" + re.escape(w.lower()) + r"\b", text)):
        return s
    return s[0].lower() + s[1:]


def _first_sentence(text: str, most: int) -> str:
    """The first sentence, without a spoken opener ("So, ..."), ending in its stop; '' when it is longer than `most` words."""
    s = _FILLER.sub("", _SENT.split(_flat(text))[0].strip())
    if s and s[-1] not in ".?!":
        s += "."
    return s[0].upper() + s[1:] if len(s.split()) <= most and s else ""


# what a question of each subject asks for, and how line one says the call did not give it (the coordinator: that is said first)
MISSING = {
    "volprice": (lambda seen: any(re.search(r"\bvolumes?\b.{0,40}\d", t, re.I) for t in seen) and any(re.search(r"\bpric(?:e|es|ing)\b", t, re.I) for t in seen),
                 "gave no split between volume and price"),
    "share": (lambda seen: any(re.search(r"\bmarket shares?\b.{0,60}\d|\d[\d.]*\s?%.{0,30}\bmarket shares?\b", t, re.I) for t in seen),
              "gave no figure for its market share"),
    "capex": (lambda seen: any(re.search(r"(?:Rs\.?|INR|\u20b9|\u20ac|\$|USD|EUR)\s?\d|\d[\d,.]*\s?(?:crores?|cr\b|lakh crores?|billion|bn\b|mn\b|million)", t, re.I) and
                               re.search(r"\bcapex\b|\bcapital expenditure\b|\binvest\w*\b|\bprogram\w*\b|\bplant\b|\bproject\b|\bfacility\b|\bcapacity\b", t, re.I) for t in seen),
              "gave no figure for its capex plan"),
    "credit": (lambda seen: any(re.search(r"\bcredit costs?\b.{0,60}\d|\d[\d.]*\s?(?:%|bps|basis points).{0,40}\bcredit costs?\b", t, re.I) for t in seen),
               "gave no credit-cost figure"),
}


def leans(sentence: str) -> bool:
    """A sentence that can't be followed alone: it opens on the one before ("Corresponding ...", "This ...") or points at "these portfolios" it
    never names ("We are seeing better across most of these portfolios on the slippages, so it's not mix")."""
    s = sentence.strip()
    if _LEANS.search(s):
        return True
    return any(m.group(1).lower() not in s[:m.start()].lower() for m in re.finditer(r"\b(?:these|those)\s+([a-z]+)", s, re.I))


def vocabulary(text: str) -> Dict[str, int]:
    """How often each word stands in a transcript (lower case, hyphens kept)."""
    from collections import Counter
    return Counter(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]*[A-Za-z]|[A-Za-z]", text))


def mend(quote: str, vocab: Dict[str, int]) -> str:
    """A quote's whitespace damage from the PDF repaired by moving spaces only, never a letter: a space before a stop or comma goes after it
    ("Overall , the" -> "Overall, the"; "YoY .in" -> "YoY. in"); a split word is joined ("th e" -> "the", "b oth" -> "both") only when the joined word
    stands elsewhere in the same transcript, more often than either piece, and the pieces don't both stand as words (a single letter other than
    "a" and "I" never does). The letters, with spaces removed, are the same before and after."""
    t = re.sub(r"\s+([,.;:!?])(?=[A-Za-z])", r"\1 ", quote)
    t = re.sub(r"\s+([,.;:!?)])(?=\s|$)", r"\1", t)
    t = re.sub(r"\(\s+", "(", t)

    def stands(w: str) -> bool:
        return (len(w) > 1 or w in ("a", "I")) and vocab.get(w.lower(), 0) > 0

    toks, out, i = t.split(" "), [], 0
    while i < len(toks):
        a = toks[i]
        if i + 1 < len(toks):
            b = toks[i + 1]
            core_b = re.match(r"[A-Za-z][A-Za-z'-]*", b)
            if re.fullmatch(r"[A-Za-z][A-Za-z'-]*", a) and core_b:
                joined = (a + core_b.group(0)).lower()
                n = vocab.get(joined, 0)
                if n and n > vocab.get(a.lower(), 0) and n > vocab.get(core_b.group(0).lower(), 0) and not (stands(a) and stands(core_b.group(0)) and len(a) > 1 and len(core_b.group(0)) > 1):
                    out.append(a + b)
                    i += 2
                    continue
        out.append(a)
        i += 1
    return " ".join(out)


_NO_DEAL = "didn't mention acquisitions"


def _notes(subject: str, question: str, seen: Sequence[str], heading: str, whole: str = "") -> str:
    """What the call did not give of what was asked, said first in line one: the figure (MISSING), the second part of a two-part question (how
    the capex plan is funded), and guidance where guidance was asked and the management's words on the subject are of the quarter alone.
    "Didn't say how it's funded" is said only when the whole call (`whole`, every speaker) holds no word of funding at all (debt, cash flow,
    borrowing, equity, accruals, funding): a word of it anywhere may be the answer FinLit did not take, so the clause is then left out."""
    out = []
    no_figure = subject in MISSING and not MISSING[subject][0](seen)
    funded = any(_FUNDS.search(t) and on_subject("capex", t) for t in seen)
    unsaid = not funded and not _ANY_FUNDING.search(whole or " ".join(seen))
    if subject == "capex" and _ASKS_FUNDING.search(question) and unsaid:
        out.append(MISSING["capex"][1] + ", and didn't say how it's funded" if no_figure else "didn't say how its capex plan is funded")
    elif no_figure:
        out.append(MISSING[subject][1])
    if subject == "volprice" and re.search(r"\bacquisitions?\b|\binorganic\b", question, re.I) and not _ACQUIRES.search(whole or " ".join(seen)):
        out.append(_NO_DEAL)                             # only when no one on the whole call did (as for funding)
    horizon = _HORIZON.search(question)
    if subject == "capex" and horizon and not any(_FUTURE_TIME.search(t) and on_subject("capex", t) for t in seen):
        span = re.sub(r"^the next (\w+) years$", r"\1-year", horizon.group(0).lower()).replace("the coming years", "longer-term").replace("the medium term", "medium-term")
        out.insert(0, f"gave no {span} capex plan")          # "gave no three-year capex plan": short, so the rest of line one keeps both parts
    if _ASKS_GUIDANCE.search(question) and subject in ("credit", "margins", "demand", "guidance") and not any(_FORWARD.search(t) for t in seen):
        out.insert(0, "gave no guidance" + ("" if subject == "guidance" else f" on {heading}"))
    return " and ".join(out)


_FUNDS = re.compile(r"\b(?:fund(?:ed|ing|s)?|financ\w+|accruals?|debt|borrow\w*|equity|internal cash|cash flows?|QIP|rais(?:e|ed|ing))\b", re.I)
_ACQUIRES = re.compile(r"\bacqui\w+|\binorganic\b|\bM&A\b|\bbuy-?outs?\b|\btakeovers?\b", re.I)
# a question's time span for a plan ("for the next three years"), and a sentence that names a time ahead
_HORIZON = re.compile(r"\bthe next (?:two|three|four|five|few|\d+) years\b|\bthe coming years\b|\bthe medium term\b", re.I)
_FUTURE_TIME = re.compile(r"\bnext (?:two|three|four|five|few|\d+) years\b|\bcoming years\b|\bmedium term\b|\bover the next\b|\bby FY ?\d{2}\b|\bFY ?2[89]\b|\bFY ?3\d\b|"
                          r"\b20(?:2[89]|3\d)\b", re.I)
_ANY_FUNDING = re.compile(r"\b(?:debt|cash ?flows?|borrow\w*|equity|accruals?|fund(?:ed|ing)|QIP|loans?)\b", re.I)
_ASKS_FUNDING = re.compile(r"\bfund\w*|\bfinanc\w*|\bpa(?:y|id) for\b", re.I)
_ASKS_GUIDANCE = re.compile(r"\bguid\w*|\boutlook\b|\bexpect\w*|\bforecast\w*|\bgoing forward\b", re.I)
_FORWARD = re.compile(r"\b(?:will|expect\w*|guid\w*|target\w*|going forward|outlook|next (?:year|quarter|few)|should|likely|anticipat\w*|aim\w*|"
                      r"coming quarters?|FY ?2[89]|FY ?3\d)\b", re.I)
# a statement about one product's share ("how much of market share we can get is linked with ... clinical outcome") is never the company's
_ONE_PRODUCT = re.compile(r"\b(?:clinical|trials?|approval|launch\w*|molecule|we (?:can|could|will|would) get)\b", re.I)
# the figure a question of each subject asks for, as a quote gives it
_ASKED_FIGURE = {
    "credit": re.compile(r"\d[\d.,]*\s?(?:basis points|bps|%)", re.I),
    "guidance": re.compile(r"\d[\d.]*\s?%\s?(?:to|-|\u2013)\s?\d[\d.]*\s?%|\d[\d.]*\s?%", re.I),
    "capex": re.compile(r"(?:Rs\.?|INR|\u20b9|\u20ac|\$|USD|EUR)\s?\d[\d,.]*\s?(?:lakh crores?|crores?|cr\b|million|billion|mn\b|bn\b)?|\d[\d,.]*\s?(?:lakh crores?|crores?)", re.I),
    "share": re.compile(r"\d[\d.]*\s?%"), "demand": re.compile(r"\d[\d.]*\s?%"), "volprice": re.compile(r"\d[\d.]*\s?%"), "margins": re.compile(r"\d[\d.]*\s?%"),
}
# a figure of the management's in line one, made a cell: an amount in crore is an amount; any other ("44 basis points", "1% to 2%", "about
# \u20ac50 million", "1:1") stands as written, a text cell sourced to its page
_LINE_FIGURE = re.compile(r"\d+:\d+|(?:(?:Rs\.?|INR|\u20b9)\s?)\d[\d,]*(?:\.\d+)?(?:\s?(?:lakh crores?|crores?|cr\b))?|(?:\u20ac|\$|USD\s?|EUR\s?)\d[\d,]*(?:\.\d+)?(?:\s?(?:million|billion|mn\b|bn\b))?|"
                          r"\d[\d,]*(?:\.\d+)?(?:\s?%\s?(?:to|-|\u2013)\s?\d[\d.]*\s?%|\s?%|\s?(?:basis points|bps)\b|\s?(?:lakh crores?|crores?|cr\b)|\s?(?:million|billion|lakh|thousand)(?:\s+[a-z]+)?|\s?times\b)?", re.I)


_JUDGES = re.compile(r"\b(?:strong\w*|weak\w*|robust|healthy|encouraging|steady|stable|soft\w*|subdued|muted|rising|picking up|improv\w*|slow\w*|"
                     r"resilient|firm|buoyant|sluggish|recover\w*|pick(?:ed)? up|good|positive|negative)\b", re.I)
# words that limit what was said ("not ... high growth, but steady"); "however" and "yet" mostly only join two sentences, so they are no sign
_TEMPERS = re.compile(r"\b(?:not|n't|but|although|though|only|slow\w*|weak\w*|soft\w*|muted|subdued|moderat\w*|challeng\w*|pressure|rather than)\b", re.I)
# a second quote on the economy at large adds nothing to what the company said of its own business
_MACRO = re.compile(r"\becono\w*|\bGDP\b|\bmacro\w*|\bgeopolitic\w*|\binterest rates?\b", re.I)


# a price or a volume that moved, in the words of a call ("we took a price increase of 3%", "volumes grew 6%", "growth was led by volume")
_CHANGE = r"(?:increas\w*|rais\w*|rose|risen|grew|grown|growth|hike\w*|cuts?|reduc\w*|declin\w*|fell|down|up|led|driven|higher|lower)"
_MOVED = re.compile(rf"\b(?:pric(?:e|es|ing)|volumes?|realisations?|realizations?)\b[^.;]{{0,40}}\b{_CHANGE}\b|\b{_CHANGE}\b[^.;]{{0,30}}\b(?:pric(?:e|es|ing)|volumes?|realisations?|realizations?)\b", re.I)


_OTHERS_PRICE = re.compile(r"\b(?:crop|farm|food|commodity|input|raw[- ]materials?|metal|steel|gold|silver|fuel|crude|oil|gas|coal|cotton|milk|share|stock)\s+prices?\b", re.I)


def _moved(quote: str) -> bool:
    """Whether a sentence tells of the company's own price or volume moving: not a crop's price, nor its share's."""
    return bool(_MOVED.search(_OTHERS_PRICE.sub("", quote)))


def _asked_word(subject: str, question: str) -> "re.Pattern[str]":
    """The question's own word for its subject ("demand", "outlook", "market share"), to find the sentence that answers it in those words."""
    for k, rx, *_ in SUBJECTS:
        if k == subject:
            m = rx.search(question or "")
            if m:
                if subject == "volprice":
                    return re.compile(r"\bvolumes?\b|\bpric(?:e|es|ing)\b", re.I)
                return re.compile(r"\b" + re.escape(m.group(0).strip()) + r"\b", re.I)
    return re.compile(r"(?!x)x")


def _measure(point: str) -> str:
    """What a guidance point is of ("revenue", "margin"), so that two guidances of one measure are not told as two."""
    m = re.search(r"\b(revenue|margin|growth|volume|ebitda|profit|capex|tax rate|cost)\w*", point or "", re.I)
    return m.group(1).lower() if m else ""


def figures_to_cells(d: F._Doc, text: str, period: str, src: str, key: str) -> str:
    """Every figure of a line made a cell ("\u20b91,112 crore" an amount, "44 basis points" as written), so that no figure is typed; periods and years
    stay words."""
    n = [0]

    def put(m: "re.Match[str]") -> str:
        raw = m.group(0).rstrip()
        if D._PERIOD.fullmatch(raw) or re.fullmatch(r"(?:19|20)\d{2}", raw):
            return m.group(0)
        cid = f"{key}{n[0]}"
        n[0] += 1
        amount = re.fullmatch(r"(?:(?:Rs\.?|INR|\u20b9)\s?)?(\d[\d,]*(?:\.\d+)?)\s?(lakh crores?|crores?|cr)?", raw, re.I)
        if amount and (amount.group(2) or "").lower().startswith(("cr", "lakh")):
            v = float(amount.group(1).replace(",", "")) * (100000 if amount.group(2).lower().startswith("lakh") else 1)
            d.put(cid, D.cell(v, "inr_cr", period, src))
        else:
            d.put(cid, D.cell(re.sub(r"^(?:INR|Rs\.?)\s?", "\u20b9", raw), "text", period, src))
        return "{" + cid + "}" + m.group(0)[len(raw):]
    left, hold = D._PERIOD.split(text), D._PERIOD.findall(text)
    return "".join(_LINE_FIGURE.sub(put, part) + (hold[i] if i < len(hold) else "") for i, part in enumerate(left))


def _digits(t: str) -> str:
    return re.sub(r"[^\d]", "", t)


def _fit(text: str, most: int) -> str:
    """A clause short enough: cut at the last "; ", ", " or " and " that leaves at most `most` words, never inside a clause; '' when none does."""
    t = text.strip().rstrip(".")
    if len(t.split()) <= most:
        return t + "." if t else ""
    cuts = [m.start() for m in re.finditer(r";\s|,\s|\s(?:and|while|with)\s", t)]
    for c in reversed(cuts):
        if len(t[:c].split()) <= most and len(t[:c].split()) >= 5:
            return t[:c].rstrip(" ,;") + "."
    return ""


def _clause_with(quote: str, fig: str) -> str:
    """The clause of a quote that holds a figure, word for word ("our revenue growth guidance is 1% to 2% YoY. in constant currency terms")."""
    parts = re.split(r"(?<=[,;])\s", quote)
    for k, part in enumerate(parts):
        if fig in part:
            clause = part
            while len(clause.split()) < 6 and k + 1 < len(parts):
                k += 1
                clause += " " + parts[k]
            return clause.strip().rstrip(",;")
    return quote


def _line_one(call: "_Call", d: F._Doc, subject: str, said_by: str, top: Dict[str, Any], also: Optional[Dict[str, Any]], notes: str,
              first: Optional[Dict[str, Any]], src: str, mgmt: str = "", temper: Optional[Dict[str, Any]] = None, most: int = 45) -> Tuple[str, bool]:
    """Line one, and whether it quotes the first quote (verdict `quoted`). What the call did not give comes first ("gave no figure for its
    market share", "gave no guidance on credit cost", "didn't say how its capex plan is funded"); then what was said, in the article's point, with
    the figure asked for as a cell; `also`: the point that answers a question's second part (how the capex plan is funded). Where the point would
    say less than the first quote, the figure, or a reason the point gives, stands in the speaker's words between quotation marks. At most 45 words:
    a part too long is shortened at a clause, never dropped while a shorter form fits. "Gave no ..." is said of the whole call, so its subject is
    the management (`mgmt`), and the speaker who said the rest is named after it ("its chief financial officer said that ..."). `temper`: a later
    point of the management's that tempers the first ("steady rather than high growth"), told in the same line. On demand, a call that answers
    with its order book alone is told so ("On demand, X's management pointed to its order book ..."). Volume, price or acquisitions: what was said
    of them is the answer, so it comes first and the one not mentioned after it (COM-10)."""
    if subject == "volprice" and top and notes.endswith(_NO_DEAL):
        told, quoted = _line_one(call, d, subject, said_by, top, also, notes.removesuffix(_NO_DEAL).removesuffix(" and "), first, src, mgmt, temper, most - 5)
        return f"{told} The call {_NO_DEAL}.", quoted
    when, period = call.when(), call.quarter or day(call.day) or day(call.filed)
    mgmt = mgmt or said_by
    whose = mgmt[:-len(" management")] if mgmt.endswith(" management") else ""
    role = said_by[len(whose) + 1:] if whose and said_by.startswith(whose + " ") else ""
    its = "it" if role in ("", "management") else f"its {role}"
    book = (subject == "demand" and top and re.search(r"\border book\b", top["quote"], re.I) and not re.search(r"\bdemand\b", top["quote"], re.I)
            and _ASKED_FIGURE["capex"].search(top.get("point") or ""))
    if book:                                               # the call's answer on demand is its order book: the amount, as its point gives it
        amount = _ASKED_FIGURE["capex"].search(top["point"]).group(0).strip()
        about = "about " if re.search(r"\b(?:about|approximately|around|nearly)\b", top["point"] + " " + top["quote"], re.I) else ""
        line = f"On demand, {mgmt} pointed to its order book on {when}: {about}{amount}."
        head = figures_to_cells(d, line, period or day(call.filed), src, "said.l")
        return head, False
    text = call.speakers.text
    say = _first_sentence(top.get("point") or "", 60) if top else ""
    cause = bool(say and D.CAUSAL.search(say))
    if cause:
        say = ""
    if say and also and also.get("point") and also is not top:
        more = _first_sentence(also["point"], 40)
        if more and not D.CAUSAL.search(more):
            say = say.rstrip(".") + "; " + _lower_first(more, text)
    if say and temper and temper.get("point") and temper is not top:
        t = _first_sentence(temper["point"], 30).rstrip(".")
        m = re.match(r"^.+?\b(?:is|was|are|were|stays|stayed|remains|remained)\s+(.+)$", t)
        if t and not D.CAUSAL.search(t):                 # never "he": the speaker is named in the quote below
            say = say.rstrip(".") + (f", though it was described as {m.group(1)}." if m else f", though it was also said that {_lower_first(t, text)}.")
    fig = ""
    if first:
        m = (_ASKED_FIGURE.get(subject) or re.compile(r"(?!x)x")).search(first["text"])
        fig = m.group(0).strip() if m else ""
    clause = ""
    if first and (cause or (fig and _digits(fig) not in _digits(say))):
        clause = first["text"] if cause or not say else _clause_with(first["text"], fig)
    if first and not say and not clause:                   # no point of FinLit's words: the first quote itself, after "said"
        clause = _FILLER.sub("", first["text"])
    base = f"On {when}, {mgmt} {notes}" if notes else f"On {when}, {said_by}"
    joiner = f"; {its} said that " if notes else " said that "

    def compose(say_part: str, clause_part: str) -> str:
        if say_part and clause_part:
            return f"{base}{joiner}{_lower_first(say_part.rstrip('.'), text)}: in its words, it said \u201c{clause_part}\u201d" + ("" if clause_part[-1:] in ".?!" else ".")
        if say_part:
            return f"{base}{joiner}{_lower_first(say_part, text)}"
        if clause_part:
            return f"{base}{'; ' + its if notes else ''} said \u201c{clause_part}\u201d" + ("" if clause_part[-1:] in ".?!" else ".")
        return f"{base}; what it did say is below." if notes else f"{base} spoke of {_subject(subject)[2]}; the words are below, with the page."
    words = lambda t: D.words_in(figures_to_cells(F._Doc("x"), t, period or "-", "s", "w"), {})       # noqa: E731
    for say_part, clause_part in ((say, clause), (say, ""), ("", clause), ("", "")):
        if clause and not clause_part and say_part and fig and _digits(fig) not in _digits(say_part):
            continue                                        # the point without its figure says less than the quote: not while a form with it fits
        line = compose(say_part, clause_part)
        if words(line) <= most:
            break
        if say_part:                                        # shorten the point at a clause before giving it up
            room = most - words(compose("", clause_part) if clause_part else base + joiner)
            short = _fit(say_part, room - (words(f": in its words, it said \u201c{clause_part}\u201d") if clause_part else 0))
            if short and (not fig or clause_part or _digits(fig) in _digits(short) or not clause):
                line = compose(short, clause_part)
                if words(line) <= most:
                    break
    quoted = "\u201c" in line
    head, _, tail = line.partition("\u201c")
    line = figures_to_cells(d, head, period or day(call.filed), src, "said.l") + ("\u201c" + tail if quoted else "")
    return line, quoted


@D.finished
def company(who: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """The document, or None when the question does not ask what the management said, or nothing at all is held for the company."""
    subject = asked(question)                              # a "management" plan that asked() does not take gives no document (ANSWER-FORMAT)
    if subject is None:
        return None
    sections, words, heading = _subject(subject)
    name, short, sym = who["name"], who.get("short") or who["name"], who["symbol"]
    d = F._Doc(sym)
    credit = _credit_first(d, who) if subject == "credit" and _ASKS_TREND.search(question) else ""       # the question's first half, from the filings
    raw = who.get("call")
    if not raw or len([p for p in raw.get("pages") or [] if _flat(p)]) <= 1:   # a cover letter alone (the transcript on the company's site) is not the call
        return _not_held(d, who, heading, credit)
    call = _Call(raw, who.get("cards") or [])
    src = d.source(f"{name}: earnings call transcript", date=call.filed, link=call.link)
    role = call.speakers.roles

    def usable(p: Dict[str, Any]) -> bool:              # a quote on the subject that stands alone, and never one product's share told as the company's
        q = p["quote"]
        # a sentence on how the capex plan is funded stands even when it opens on the question ("So, that part ... 1:1 debt to equity")
        funding = subject == "capex" and bool(re.search(r"\b(?:debt|equity|accruals?|borrow\w*|internal cash)\b", q, re.I))
        return ((subject == "general" or (bool(words.search(q)) and on_subject(subject, q))) and (funding or not leans(q))
                and not (subject == "share" and _ONE_PRODUCT.search(q)))
    found = [p for p in call.points(sections) if usable(p)]
    if not found:
        found = [p for p in call.search(words, role, _strong(subject)) if usable(p)] if subject != "general" else []
    vocab = vocabulary(call.speakers.text)
    spoken = [p["quote"] for p in call.search(words, role)] if subject != "general" else []
    if not found and spoken:                               # the management spoke of it, but no sentence of theirs answers it on its own
        lead = f"On {call.when()}, {F.whose(short)} management {_notes(subject, question, spoken, _subject(subject)[2], call.speakers.text) or 'gave no answer on ' + heading + ' that stands on its own'}."
        return _close(d, who, "management", [{"kind": "verdict", "text": credit + lead},
                                             {"kind": "scope", "text": f"{name}: {call.when()}, the whole transcript."}], src, short)
    if not found and subject != "general" and call.search(words, None):   # spoken of, but no sentence is surely the management's
        lead = (f"The call of {day(call.day) or day(call.filed)} speaks of {heading}, but FinLit can't tell from the transcript it holds whose words "
                "they are, so it quotes none.")
        return _close(d, who, "management", [{"kind": "verdict", "text": credit + lead},
                                             {"kind": "scope", "text": f"{name}: {call.when()}, the whole transcript."}], src, short)
    if not found:                                         # the whole transcript searched: the subject is not in it
        lead = f"The call of {day(call.day) or day(call.filed)} doesn't mention {heading}: FinLit searched the whole transcript it holds."
        return _close(d, who, "management", [{"kind": "verdict", "text": credit + lead},
                                             {"kind": "scope", "text": f"{name}: {call.when()}, the whole transcript."}], src, short)
    for p in found:
        if "name" not in p:                                 # an article's point: its speaker read here; a search result keeps the one it settled on
            p["name"] = call.speakers.at(p["page"], p["quote"])
    for p in found:                                         # the speaker found first, on the page's own text; then the PDF's spacing repaired
        p["quote"] = mend(p["quote"], vocab)
    lead_by, _ = _who(found[0]["name"], role, short, bool(found[0].get("opening")))
    seen = [p["quote"] for p in found] + [t for t in spoken if usable({"quote": t})]      # what the management said on the subject itself
    notes = _notes(subject, question, seen, heading, call.speakers.text)
    asked_word = _asked_word(subject, question)
    # the question's own word first: a sentence that judges it ("the festive season has been encouraging" on demand) is the answer, and the
    # figures beside it are its evidence
    lead_p = next((p for p in found if asked_word.search(p["quote"]) and _JUDGES.search(p["quote"])), None)
    if lead_p is not None and not asked_word.search(found[0]["quote"]):
        found.remove(lead_p)
        found.insert(0, lead_p)
    ahead = next((p for p in found if _FORWARD.search(p["quote"])), None) if _ASKS_GUIDANCE.search(question) else None
    if ahead is not None and not _FORWARD.search(found[0]["quote"]):   # guidance asked: what the management said of the period ahead leads
        found.remove(ahead)
        found.insert(0, ahead)
    if subject == "volprice":                              # a rise in price or in volume is the answer; demand that picked up is its background
        found.sort(key=lambda p: not _moved(p["quote"]))
    found.sort(key=lambda p: D.words_in(p["quote"], {}) > QUOTE_WORDS)     # what can be quoted whole leads line one; the order kept otherwise
    if _ASKS_GUIDANCE.search(question) and not _FORWARD.search(found[0]["quote"]):
        ahead = next((p for p in found if _FORWARD.search(p["quote"]) and D.words_in(p["quote"], {}) <= QUOTE_WORDS), None)
        if ahead is not None:
            found.remove(ahead)
            found.insert(0, ahead)
    lead_by, _ = _who(found[0]["name"], role, short, bool(found[0].get("opening")))
    # the question's second part (how the capex plan is funded), or the outlook's second guidance (the margin beside revenue growth): the point
    # that answers it, when the first does not
    also = next((p for p in found if _ASKS_FUNDING.search(question) and subject == "capex" and _FUNDS.search(p["quote"]) and not _FUNDS.search(found[0]["quote"])), None)
    if subject == "guidance":
        also = next((p for p in found[1:] if re.search(r"\bguid\w*", p["point"], re.I) and re.search(r"\d", p["point"]) and _measure(p["point"]) != _measure(found[0]["point"])), None)
    # a later sentence of the management's that tempers the first ("I would not say that high growth demand, but we have a steady demand")
    temper = None if _TEMPERS.search(found[0]["quote"]) else next((p for p in found[1:] if p is not also and p.get("point") and _TEMPERS.search(p["quote"])
                                                                           and asked_word.search(p["quote"]) and not _MACRO.search(p["quote"])), None)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": ""},
                                    {"kind": "scope", "text": f"{name}: {call.when()}; the company's own words, with the page."}]
    quotes, rest = [], []
    second = also if also is not None else temper
    if second is not None and second in found:           # the second part's quote, or the one that tempers the first, stands beside the first
        found.remove(second)
        found.insert(1, second)
    for p in found:
        adds = not quotes or p is second or (not _MACRO.search(p["quote"]) and (bool(asked_word.search(p["quote"])) or bool((_ASKED_FIGURE.get(subject) or asked_word).search(p["quote"]))))
        if len(quotes) < QUOTES and adds and D.words_in(p["quote"], {}) <= QUOTE_WORDS and p["quote"] not in {q["text"] for q in quotes}:
            _, by = _who(p["name"], role, short, bool(p.get("opening")))
            quotes.append({"text": p["quote"], "speaker": f"{by}; {call.when()}, page {p['page']}", "source": d.source(f"{name}: earnings call transcript", date=call.filed, page=p["page"], link=call.link)})
        elif p["quote"] not in {q["text"] for q in quotes}:
            rest.append(p)
    if quotes:
        blocks.append({"kind": "quote", "items": quotes})
    first = quotes[0] if quotes and quotes[0]["text"] == found[0]["quote"] else None
    top_src = d.source(f"{name}: earnings call transcript", date=call.filed, page=found[0]["page"], link=call.link)
    line, quoted = _line_one(call, d, subject, lead_by, found[0], also, notes, first, top_src, f"{F.whose(short)} management", temper, 45 - D.words_in(credit, d.cells))
    line = credit + line
    blocks[0] = {"kind": "verdict", "text": line, **({"quoted": {"source": first["source"], "text": first["text"]}} if quoted and first else {})}
    table = _claims_table(d, who.get("claims") or [], call.link, words)
    if table:
        blocks.append(table)
    items: List[Dict[str, Any]] = []
    told = _first_sentence(found[0].get("point") or "", 45)           # line one's own point: not told again as a point below
    if subject == "demand":                                # the company's own split: each market it names in the subject's sections, once
        pool = call.points(sections)
        for label, rx in SPLITS:
            shown = {q["text"] for q in quotes}
            hit = next((p for p in pool if rx.search(p["quote"]) and p["point"] and mend(p["quote"], vocab) not in shown and not leans(p["quote"])
                        and _first_sentence(p["point"], 14) not in {i["claim"] for i in items} | {told}), None)
            if hit and len(items) < 3 and _first_sentence(hit["point"], 14) and not D.typed_figure(_first_sentence(hit["point"], 14)):
                _, by = _who(call.speakers.at(hit["page"], hit["quote"]), role, short)
                words_said = mend(hit["quote"], vocab)       # what the quotes above don't say, with its speaker; never a line that only points at a page
                items.append({"claim": _first_sentence(hit["point"], 14),
                              "meaning": f"\u201c{words_said}\u201d ({by})" if D.words_in(words_said, {}) <= 80 and not D.typed_figure(words_said) else f"Their words, with figures, are on the page given in the source ({by}).",
                              "about": label, "source": d.source(f"{name}: earnings call transcript", date=call.filed, page=hit["page"], link=call.link)})
    for p in rest[:3]:
        if len(items) >= 4:
            break
        claim = _first_sentence(p["point"], 14) if p["point"] else ""
        if also is not None and p is also:
            continue
        if claim and not D.typed_figure(claim) and claim not in {i["claim"] for i in items} | {told}:      # a figure of theirs stays inside a quote
            plain = D.words_in(p["quote"], {}) <= 80 and not D.typed_figure(p["quote"])
            _, by = _who(p["name"], role, short, bool(p.get("opening")))
            items.append({"claim": claim, "meaning": f"\u201c{p['quote']}\u201d ({by})" if plain else f"Their words, with figures, are on the page given in the source ({by}).",
                          "about": "said", "detail": True, "source": d.source(f"{name}: earnings call transcript", date=call.filed, page=p["page"], link=call.link)})
    trend = _trend(d, who, "credit_cost", "Credit cost") if credit else None
    if trend:                                              # the question's other half: the trend, from the filings
        items.insert(0, trend)
    vol = _volume(d, who) if subject in ("demand", "volprice") else None
    if vol:
        items.append(vol)
    fig = _figures(d, who)
    if fig:
        items.append(fig)
    if len(items) >= 2 or trend:
        blocks.append({"kind": "points", "title": "What else the call said, and what the figures show", "items": items[:5]})
    return _close(d, who, "management", blocks, src, short)


def _not_held(d: F._Doc, who: Dict[str, Any], heading: str, credit: str = "") -> Optional[Dict[str, Any]]:
    """No call transcript read: the newest call filed (its link), and one line of what FinLit does hold for the question."""
    name, short = who["name"], who.get("short") or who["name"]
    card = next((c for c in who.get("cards") or [] if ((c.get("transcript") or {}).get("doc") or {}).get("link")), None)
    tr = ((card or {}).get("transcript") or {}).get("doc") or {}
    if tr:
        src = d.source(f"{name}: earnings call transcript (as filed)", date=str(tr.get("filed") or "")[:10], link=tr["link"])
        why = " the filing holds only a cover letter pointing to the company's site" if (tr.get("pages") or 0) <= 1 else " its text isn't held yet"
        lead = f"FinLit hasn't read {F.whose(name)} call of {day(card.get('date')) or day(tr.get('filed'))}:{why}."
    else:
        src = None
        lead = f"FinLit hasn't read a call of {name}: no transcript of one is held."
    fig = _trend(d, who, "credit_cost", "Credit cost") if credit else None
    fig = fig or _figures(d, who)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": credit + lead}]
    if fig:
        blocks.append({"kind": "scope", "text": f"What FinLit does hold for {name}: its credit cost by quarter." if fig["about"] == "trend" else f"What FinLit does hold for {name}: its latest quarterly results."})
        blocks.append({"kind": "points", "title": "What FinLit holds instead", "items": [fig, {"claim": f"The management's words on {heading} are in the call itself.",
                       "meaning": "The exchange filing linked below holds it, or points to where it is published." if src else "Companies file it with the exchange, or say there where it is published.", "about": "where"}]})
    if src is None and not fig:
        return None
    return _close(d, who, "management", blocks, src, short)


def _close(d: F._Doc, who: Dict[str, Any], typ: str, blocks: List[Dict[str, Any]], src: Optional[str], short: str) -> Dict[str, Any]:
    used = {i for b in blocks for i in D._cell_ids(b)} | {i for b in blocks for i in D.refs(b.get("text"))}
    todo = list(used)
    while todo:
        new = [i for i in ((d.cells.get(todo.pop()) or {}).get("derived") or {}).get("inputs", []) if i not in used]
        used.update(new)
        todo += new
    cells = {k: v for k, v in d.cells.items() if k in used}
    told = {c["source"] for c in cells.values()} | {x.get("source") for b in blocks for x in b.get("items") or [] if isinstance(x, dict) and x.get("source")}
    # the transcript without a page only when nothing cites one of its pages (never the same document twice)
    link = next((x.get("link") for x in d.sources if src and x["id"] == src), None)
    if src and not any(x.get("link") == link and x["id"] in told for x in d.sources):
        told.add(src)
    ask = [f"What went well and what did not in {F.whose(short)} latest results?", f"What are {F.whose(short)} strengths and risks?",
           f"How has {short} changed over the last five years?"]
    held = (((who.get("registry") or {}).get("company") or {}).get("kpis") or {}) if isinstance(who.get("registry"), dict) else {}
    if typ == "management" and any(isinstance(c, dict) and c.get("value") is not None for c in held.get("india_revenue") or []):
        ask = [f"How have {F.whose(short)} India sales grown?"] + ask[:2]          # what FinLit does hold, by the company's filing
    return {"v": D.VERSION, "type": typ, "subject": {"kind": "company", "id": who["symbol"], "name": who["name"]}, "private": False, "cells": cells,
            "blocks": [*blocks, {"kind": "sources", "items": [s for s in d.sources if s["id"] in told]}, {"kind": "followups", "items": [{"text": x} for x in ask]}]}


async def build(gw: Any, pool: Any, sym: str, question: str, levels: Sequence[str] = ("free",), read: Any = None) -> Optional[Dict[str, Any]]:
    """The document for one company, read as answersend reads the others: the company's figures, the newest call transcript with its checked
    article (answersend._calls), the Concall Monitor's cards (the results call and its quarter) and the promise tracker's claims; None when the
    question is not one of these or nothing is held. `read`: how answersend.build reads a company (its one(), which notes what the member's plan
    leaves out). Validation and sources are added by answersend.build."""
    from . import answersend as A
    if asked(question) is None:
        return None
    c = await (read or A._company)(gw, sym, pool, levels=levels)       # answersend.build's one(): the plan's gate sees the company read
    c["call"] = (await A._calls(pool, [sym])).get(sym)
    c["cards"] = ((await A._read(gw, f"/api/concalls/company/{sym}", "The earnings calls")) or {}).get("items") or []
    c["claims"] = ((await A._read(gw, f"/api/stocks/{sym}/promises", "The promise tracker")) or {}).get("claims") or []
    return company(c, question)
