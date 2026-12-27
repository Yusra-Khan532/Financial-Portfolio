from __future__ import annotations

import asyncio, json, os, re
from collections import Counter
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

import asyncpg
import redis.asyncio as aioredis

from finlit.jobs.deploy_gate import LONG_CLASSES
from finlit.jobs.registry import build_jobs
from finlit.jobs.signals import BEAT_KEY

# PR #2847 (task #938), the coordinator's point 5: of the newest call transcript of each of the 200 largest companies (by listing_quotes.market_cap),
# how many fall in "FinLit can't tell from the transcript it holds whose words they are" for a subject: the subject is spoken of, but no checked
# article point and no sentence that is surely the management's speaks of it. (A subject the management spoke of, with no sentence of theirs that
# answers it on its own, is counted apart as no_answer.) The speaker logic is answersaid.py's at 19f353e0b (branch
# claude/a12b-answer-said), copied below unchanged, since the server does not have it yet. Read only, from stored transcripts; no site is asked.
# Prints counts and symbols only, never a transcript's words; a progress line every 50 companies, and END last. Nothing is written.
# About 0.35 s a call (0.59 s at most) on ten stored transcripts, so some 70 s for the 200 besides the reads.
TOP = 200

# ---- copied unchanged from finlit/ask/answersaid.py ----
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


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


_ROLE_WORDS = (("chief executive", re.compile(r"\bchief executive\b|\bCEO\b", re.I)), ("managing director", re.compile(r"\bmanaging director\b|\bMD\b", re.I)),
               ("chairman", re.compile(r"\bchair(?:man|person)\b", re.I)), ("chief financial officer", re.compile(r"\bchief financial\b|\bCFO\b|\bfinance director\b", re.I)),
               ("chief operating officer", re.compile(r"\bchief operating\b|\bCOO\b", re.I)), ("executive director", re.compile(r"\bexecutive director\b", re.I)))


_TURN = re.compile(r"(?<![@\w.])((?:M[rs]s?\.?\s+|Dr\.?\s+)?[A-Z][a-z]+(?:\s+(?:[A-Z]\.|[A-Z][a-z]+)){0,3}):\s")


_NOT_PEOPLE = {"Moderator", "Operator", "Note", "Disclaimer", "Email", "Sub", "Subject", "Ref", "Encl", "Website", "Symbol"}


_FURNITURE = re.compile(r"\b(?:Audio|Meeting|Transcript|Event|Conference|Call|Membership|Secretary|Company|Limited|Ltd|Page|Date|Time|Investor|Relations|Link|"
                        r"Presentation|Scrip|Code|Symbol|Office|Corporate|Registered|Duration|Webcast|Video|Recording|Website|Email|Phone|Fax|"
                        r"Management|Participants?|Moderator|Operator|Analysts?|Q[1-4]|FY\d*)\b")


_TURN2 = re.compile(r"(?<![\w.])((?:M[rs]s?\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\s+[\u2013\u2014-]\s+((?:Group\s+|Joint\s+|Deputy\s+)?"
                    r"(?:Chief|Managing|Executive|Chairman|Chairperson|Whole[- ]time|President|CEO|CFO|MD)\b[^,.;]{0,80})")


_HONOUR = r"(?:Sh(?:ri)?\.?|Smt\.?|Mr\.?|Ms\.?|Mrs\.?|Dr\.?)?\s*"


_TURN3 = re.compile(r"Company Speaker\s*\(\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})\s*\)")


_ASK3 = re.compile(r"Questioner\s*\(\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})\s*[\u2013\u2014\-)]")


_LISTED = re.compile(r"\u2022\s*" + _HONOUR + r"([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}),\s*([^,\u2022]{2,60})")


_OPEN_ENDS = re.compile(r"\b(?:first question|question[- ]and[- ]answer session|open (?:the floor|it up) for (?:questions|Q&A))\b", re.I)


_ASKER = re.compile(r"(?:question|questions) (?:is |comes )?from (?:the line of )?(?:M[rs]s?\.?\s+|Dr\.?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})")


_LEANS = re.compile(r"^(?:(?:And|But|So),?\s+(?:similarly|likewise|correspondingly|this|that|these|those|it)\b|Also|Similarly|Likewise|Corresponding|Correspondingly|This|That|These|Those|It|They|Here|There|Which|As a result|Hence|Thus)\b", re.I)


_LABEL = re.compile(r"^(?:Management|(?:M[rs]s?\.?\s+|Dr\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}):\s+")


_SENT = re.compile(r"(?<=[.?!])\s+(?=[A-Z\"“(])")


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


_HEADER = re.compile(r"[^.?!]{0,140}?\bPage \d+ of \d+\b\s*", re.I)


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
    from finlit.ask.articles import _norm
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


def _role_of(name: str, role: Dict[str, str]) -> str:
    """The person's role: the name itself, else the one list entry it is the end or the start of; two such entries (two Shahs): none."""
    if not name:
        return ""
    if name in role:
        return role[name]
    near = [v for k, v in role.items() if k.endswith(name) or name.endswith(k)]
    return near[0] if len(near) == 1 else ""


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


def leans(sentence: str) -> bool:
    """A sentence that can't be followed alone: it opens on the one before ("Corresponding ...", "This ...") or points at "these portfolios" it
    never names ("We are seeing better across most of these portfolios on the slippages, so it's not mix")."""
    s = sentence.strip()
    if _LEANS.search(s):
        return True
    return any(m.group(1).lower() not in s[:m.start()].lower() for m in re.finditer(r"\b(?:these|those)\s+([a-z]+)", s, re.I))


_ONE_PRODUCT = re.compile(r"\b(?:clinical|trials?|approval|launch\w*|molecule|we (?:can|could|will|would) get)\b", re.I)
# ---- end of the copy ----

LAST_CALL = ("SELECT a.link, a.filed, a.article, d.pages FROM doc_articles a JOIN document_pages d ON d.link = a.link "
             "WHERE a.symbol = $1 AND a.kind = 'Call transcript' AND a.status = 'ok' AND a.filed IS NOT NULL ORDER BY a.filed DESC LIMIT 1")


def js(v: Any, empty: Any) -> Any:
    return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))


def outcome(call: "_Call", key: str) -> str:
    """As answersaid.company decides it: quoted; no_answer (the management spoke of it, but no sentence of theirs answers it on its own);
    cant_tell (spoken of, but no sentence is surely the management's); not_mentioned."""
    sections, words, _ = _subject(key)

    def usable(q: str) -> bool:
        funding = key == "capex" and bool(re.search(r"\b(?:debt|equity|accruals?|borrow\w*|internal cash)\b", q, re.I))
        return bool(words.search(q)) and on_subject(key, q) and (funding or not leans(q)) and not (key == "share" and _ONE_PRODUCT.search(q))
    if [p for p in call.points(sections) if usable(p["quote"])] or [p for p in call.search(words, call.speakers.roles, _strong(key)) if usable(p["quote"])]:
        return "quoted"
    if call.search(words, call.speakers.roles):
        return "no_answer"
    return "cant_tell" if call.search(words, None) else "not_mentioned"


async def long_jobs():
    r = aioredis.from_url(os.environ["REDIS_URL"])
    try:
        raw = await r.get(BEAT_KEY)
    finally:
        await r.aclose()
    if not raw:
        return None
    beat = json.loads(raw)
    cls = {j.name: j.cls for j in build_jobs(os.environ)}
    return [n for n in list(beat.get("running") or []) if cls.get(n) in LONG_CLASSES or n in (beat.get("alone") or [])]


async def m():
    busy = await long_jobs()
    if busy:
        print("not started: a long job is running:", ", ".join(busy))
        return
    c = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "300000"})
    keys = [k for k, *_ in SUBJECTS]
    by_key, kinds = {k: Counter() for k in keys}, Counter()
    cant_any, no_speaker, no_call, thin = [], [], [], []
    try:
        syms = [r["symbol"] for r in await c.fetch("SELECT symbol FROM listing_quotes WHERE market_cap > 0 ORDER BY market_cap DESC, symbol LIMIT $1", TOP)]
        for n, sym in enumerate(syms, 1):
            if n % 50 == 0:
                print(f"progress: {n} of {len(syms)} companies", flush=True)
            r = await c.fetchrow(LAST_CALL, sym)
            if not r:
                no_call.append(sym)
                continue
            raw = {"link": r["link"], "filed": str(r["filed"]), "article": js(r["article"], {}), "pages": js(r["pages"], [])}
            if len([p for p in raw["pages"] if _flat(p)]) <= 1:
                thin.append(sym)                   # a cover letter alone: answered as "not held", not counted below
                continue
            call = _Call(raw, [])
            sp = call.speakers
            if not [n for _, n in sp.turns if _role_of(n, sp.roles)] and not sp.opening_end:
                no_speaker.append(sym)             # no turn of a person with a role, and no opening remarks found
            seen = []
            for k in keys:
                o = outcome(call, k)
                by_key[k][o] += 1
                if o == "cant_tell":
                    seen.append(k)
            kinds[bool(seen)] += 1
            if seen:
                cant_any.append(f"{sym} ({', '.join(seen)})")
    finally:
        await c.close()
    read = kinds[True] + kinds[False]
    print(f"date {date.today()}; the {len(syms)} largest companies by market value")
    print(f"no call transcript with a checked article: {len(no_call)}; transcript of one page or less (a cover letter): {len(thin)}; calls read: {read}")
    print(f"THE NUMBER: calls with at least one subject in \"can't tell whose words\": {len(cant_any)} of {read}")
    print(f"calls where no speaker with a role and no opening remarks are found at all: {len(no_speaker)} of {read}")
    for k in keys:
        print(f"  {k}: " + ", ".join(f"{o} {by_key[k][o]}" for o in ("quoted", "no_answer", "cant_tell", "not_mentioned")))
    print("can't tell, by company (subjects):", "; ".join(cant_any) or "none")
    print("no speaker found:", ", ".join(no_speaker) or "none")
    print("END")


asyncio.run(m())


