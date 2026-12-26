"""The held-items rung (OWN-AI, 27 Dec 2026; the coordinator's approval and ten rules): a one-company question about what FinLit already HOLDS
on its credit rating, people, legal matters, meetings, dates, corporate actions, insider trades or news is answered from that held item,
behind ASK_EXPLAIN, with no model and no outside call.

Which questions: ask/owners.held_kinds (one table, shared with the explainer's owns()), after the company's own name is taken out. What is
read, through the ladder's own gateway with the member's own access: the company's exchange filings and news (/api/feed, the kind's own
topic where the feed has one, and the newest items), its corporate actions (/api/stocks/S/events) and its insider trades (/api/insider/S);
for a rating, the filing's own text where FinLit keeps it (/api/filings/<id>/1).

The rules: say only what the held text says (a rating, its direction, an event and its role only when one clause of the held text ties
them); Yes or No only when the filing states it, never on another company's matter, and resignation, appointment and retirement are never
merged; nothing held is said with the sources read and how far back they go, never "there is none", and a read cut at its limit never says
"holds no"; a failed read is said to have failed; the date comes first; a past date is told as past; a filing is "the company said", a
news item "<publisher> reported"; a subsidiary's matter is said to be the subsidiary's; legal and insider items carry no motive or
conclusion, and pledges and gifts keep their own names; no advice, and no link to the price.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .owners import held_kinds

log = logging.getLogger("finlit.ask.held")

SECONDS = 6.0                     # the whole rung, every read included
FEED_LIMIT = 200                  # items read at once per feed read (the feed's own cap without a date window)
INSIDER_LIMIT = 50
SHOW = 3                          # items shown at most
FILING = "Exchange filing"
CALENDAR = "FinEdge results calendar"

# The feed topic each kind is read by (feed.TOPICS); None: the newest items only.
TOPIC = {"rating": "rating", "people": "people", "auditor": "people", "legal": "legal", "agm": "meetings", "board": "meetings",
         "record_date": "capital", "action": "capital", "results_date": None, "news": None}

# The held items of each kind: FinLit's own line kind (filing_lines), and words of the item's own text (category, title, line, summary).
ITEM = {
    "rating": (("Credit rating",), r"credit rating|\b(?:crisil|icra|care ratings|care edge|india ratings|brickwork|acuite|infomerics)\b"),
    "auditor": (("Auditor change",), r"\bauditors?\b"),
    "people": (("Management change", "Auditor change"),
               r"resign|appoint|cessation|retire|change in (?:management|director)|chief (?:executive|financial|operating)|managing director|\bkmp\b|"
               r"\bceo\b|\bcfo\b|\bdirector\b"),
    "legal": (("Insolvency", "Regulatory action"),
              r"\bnclt\b|\bnclat\b|insolven|\bcirp\b|\bcourt\b|tribunal|penalt|show cause|\border passed|\baction taken|litigation|lawsuit|"
              r"\bfraud\b|investigation|\bplea\b|petition|\bsebi\b.{0,40}\border|tax demand|\bdismiss"),
    "agm": (("General meeting",), r"\bagm\b|\begm\b|annual general meeting|extra-?ordinary general meeting|postal ballot|e-?voting"),
    "board": (("Board meeting", "Board outcome"), r"board meeting|outcome of (?:the )?board"),
    "record_date": (("Record date",), r"record date|book closure|ex-?date"),
    "action": (("Dividend", "Bonus or split", "Buyback"), r"dividend|\bbonus\b|sub-?division|\bsplit\b|buy-?back|rights issue"),
}

NAME = {"rating": "credit-rating", "auditor": "auditor", "people": "management or board change", "legal": "legal or regulatory",
        "agm": "general meeting", "board": "board meeting", "record_date": "record date", "action": "dividend, bonus, split or buyback",
        "results_date": "results date", "news": ""}
PART = {"rating": "credit rating", "auditor": "auditor", "people": "management change", "legal": "legal matter", "agm": "general meeting",
        "board": "board meeting", "record_date": "record date", "action": "corporate action", "results_date": "results date",
        "insider": "insider trades", "news": "news"}

RATING = None                                     # filing_lines.RATING, imported when first needed
_AGENCY = r"crisil|icra|care ratings|care edge|care|india ratings|ind-?ra|brickwork|acuite|infomerics|fitch|moody'?s|s&p"
_ROLE = re.compile(r"\b(ceo|cfo|coo|managing director|md|chairman|chairperson|whole[- ]time director|independent director|director|"
                   r"company secretary|compliance officer|chief \w{2,20} officer|auditors?|kmp)\b", re.I)
_LONG = {"ceo": r"ceo|chief executive(?: officer)?", "cfo": r"cfo|chief financial officer", "coo": r"coo|chief operating officer",
         "md": r"\bmd\b|managing director", "managing director": r"\bmd\b|managing director", "auditor": r"auditors?", "auditors": r"auditors?",
         "chairman": r"chair(?:man|person)", "chairperson": r"chair(?:man|person)"}
_WHAT = (("resignation", re.compile(r"resign", re.I)), ("retirement", re.compile(r"retire", re.I)),
         ("cessation", re.compile(r"cessation|ceased|removal|removed", re.I)), ("appointment", re.compile(r"appoint|induct|join", re.I)))
_ASKED_WHAT = (("resignation", re.compile(r"resign|quit|left|leave|leaving|step(?:s|ped)? down|stepping down|exit|gaya|gayi|chhod", re.I)),
               ("retirement", re.compile(r"retire", re.I)), ("cessation", re.compile(r"removed|cessation|sacked|fired", re.I)),
               ("appointment", re.compile(r"appoint|\bnew\b|join|replac", re.I)))
_DID = {"resignation": "resigned", "retirement": "retired", "cessation": "ceased to hold office", "appointment": "was appointed"}
_TITLE = r"(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\bMrs)(?<!\bNo)(?<!\bSh)(?<!\bSmt)(?<!\bM/s)\. "   # a sentence's end, not "Mr. Pai"
_CLAUSE = re.compile(r";|(?-i:(?<!\b[A-Z]))" + _TITLE + r"| while |, and |, | and (?=(?:the )?(?:appointment|re-?appointment|resignation|retirement|cessation|change|"
                     r"crisil|icra|care|india ratings|brickwork|acuite|infomerics)\b)", re.I)
_RATING_CLAUSE = re.compile(r";|" + _TITLE + r"| while |,? and (?=(?:" + _AGENCY + r")\b)|, (?=(?:" + _AGENCY + r")\b)", re.I)
_REASON = re.compile(r"(?:reason|due to|owing to|on account of|citing|because of)[^.;]{3,160}", re.I)
_SUBSIDIARY = re.compile(r"\b(?:wholly[- ]owned subsidiary|step[- ]down subsidiary|material subsidiary|subsidiary|associate company|"
                         r"joint venture|promoter (?:group )?company)\b", re.I)
_WINDOW = ((re.compile(r"\btoday\b|\baaj\b", re.I), 1, "today"), (re.compile(r"\bthis week\b|\bis hafte\b|\bpast week\b|\blast week\b", re.I), 7,
           "in the last 7 days"), (re.compile(r"\bthis month\b|\bpast month\b|\blast month\b", re.I), 31, "in the last 31 days"),
           (re.compile(r"\brecent(?:ly)?\b|\blately\b", re.I), 31, "in the last 31 days"))
_YESNO = re.compile(r"^(?:has|have|did|does|is|are|was|were|will)\b", re.I)
_WHY = re.compile(r"\bwhy\b|\bkyun\b|\bkyon\b|\breason\b", re.I)
_UPCOMING = re.compile(r"\bwhen (?:is|are|will)\b|\bnext\b|\bupcoming\b|\bcoming\b|\bkab\b|\bdate\b", re.I)
_PAST = re.compile(r"\blast\b|\bprevious\b|\bwhen (?:did|was|were)\b|\bhas \w{1,20}(?: \w{1,20}){0,3} (?:issued|declared|announced|done)\b|\bbefore\b", re.I)
_DIR = (("downgrade", re.compile(r"downgrad", re.I)), ("upgrade", re.compile(r"upgrad", re.I)), ("reaffirmation", re.compile(r"reaffirm", re.I)),
        ("withdrawal", re.compile(r"withdr[ae]w", re.I)), ("assignment", re.compile(r"\bassign", re.I)))
_ASKED_DIR = (("downgrade", re.compile(r"downgrad|\bcut\b|lower", re.I)), ("upgrade", re.compile(r"upgrad|raise", re.I)))
_EARLIER = re.compile(r"\bearlier\b|\bprevious(?:ly)?\b|\bprior\b|\bwas rated\b|\bhad been\b|\bfrom\b", re.I)
_POSTPONED = re.compile(r"postpon|adjourn|resched|deferred", re.I)
_ACTION_WORDS = {"bonus": r"\bbonus\b", "split": r"\bsplit\b|sub-?division", "buyback": r"buy-?back", "rights": r"rights issue",
                 "dividend": r"dividend"}
_HOW = {"pledge": "a pledge", "pledge_release": "a release of a pledge", "invocation": "an invocation of a pledge", "gift": "a gift",
        "esop": "an ESOP allotment", "conversion": "a conversion of warrants", "allotment": "an allotment", "transfer": "a transfer",
        "purchase": "a purchase", "sale": "a sale"}


# ------------------------------------------------------------------ small pieces

def _day(s: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def _words(d: Optional[date]) -> str:
    return d.strftime("%d %b %Y").lstrip("0") if d else "an undated day"


def _clean(s: Any) -> str:
    return " ".join(str(s or "").split()).strip(" .;:-")


def _text(item: Dict[str, Any], keys: Sequence[str] = ("title", "line", "summary")) -> str:
    return " ".join(_clean(item.get(k)) for k in keys)


def _rating_rx():
    global RATING
    if RATING is None:
        from ..filing_lines import RATING as R
        RATING = R
    return RATING


def _a(word: Optional[str]) -> str:
    return "an" if word and word[0] in "aeiou" else "a"


def _role_name(role: str) -> str:
    return role.upper() if len(role) <= 3 else role


def _names_role(role: str, text: str) -> bool:
    return bool(re.search(r"\b(?:" + _LONG.get(role, re.escape(role)) + r")\b", text, re.I))


def _clauses(text: str) -> List[str]:
    return [c.strip() for c in _CLAUSE.split(" ".join(str(text or "").split())) if c and c.strip()]


def _want_action(q: str) -> Optional[str]:
    for name, rx in _ACTION_WORDS.items():
        if re.search(rx, q, re.I):
            return name
    return None


def matches(kind: str, item: Dict[str, Any]) -> bool:
    """Whether a held feed item is of the kind asked: FinLit's line kind, else the item's own words (a news item counts by its words too:
    "Court dismisses plea seeking insolvency"). Pure: tested."""
    calendar = str(item.get("source") or "") == CALENDAR
    if kind == "results_date":
        return item.get("kind") == "result" and calendar
    if kind == "news":
        return not calendar
    if calendar:
        return False
    kinds, words = ITEM[kind]
    if item.get("lineKind") in kinds and kind != "auditor":
        return True
    return bool(re.search(words, _text(item, ("category", "title", "line", "summary")), re.I))


def _source(item: Dict[str, Any], company: str) -> str:
    """Rule 6: a filing is the company's word, a news item its publisher's."""
    src = _clean(item.get("source"))
    if src == FILING or (not src and str(item.get("category") or "").strip().lower() != "news"):
        return f"{company} said in an exchange filing"
    return f"{src} reported" if src else "a news report said"


def _subject(item: Dict[str, Any]) -> str:
    """The item in plain words: FinLit's line where there is one, else the title (a claim, never more)."""
    line, title = _clean(item.get("line")), _clean(item.get("title"))
    return line if line and len(line) >= 12 else title


def _other(item: Dict[str, Any]) -> Optional[str]:
    m = _SUBSIDIARY.search(_text(item))
    return m.group(0).lower() if m else None


def _about_other(item: Dict[str, Any]) -> str:
    """Rule 7: a matter of a subsidiary or promoter company is said to be that one's."""
    o = _other(item)
    if not o:
        return ""
    return f" (the filing is about {'a ' + o if o.startswith('promoter') else 'its ' + o}, not the company itself)"


def _link(item: Dict[str, Any]) -> str:
    link = _clean(item.get("link"))
    return f" Source: {link}" if link.lower().startswith("http") else ""


def _summary(item: Dict[str, Any]) -> str:
    """The item's own summary, as held, when it says more than its title (still the company's or the publisher's words)."""
    summ, subj = _clean(item.get("summary")), _subject(item)
    if not summ or summ.lower() in subj.lower() or subj.lower() in summ.lower() or len(summ) > 300:
        return ""
    return f" It says: {summ}."


def _lead(company: str, item: Dict[str, Any]) -> str:
    d = _day(item.get("date"))
    return f"On {_words(d)}, {_source(item, company)}: {_subject(item)}{_about_other(item)}.{_summary(item)}{_link(item)}"


def _bullet(item: Dict[str, Any], company: str) -> str:
    d = _day(item.get("date"))
    return f"- {_words(d)}: {_source(item, company)}: {_subject(item)}{_about_other(item)}.{_link(item)}"


def _earlier(shown: List[Dict[str, Any]], company: str) -> str:
    return ("\nEarlier:\n" + "\n".join(_bullet(x, company) for x in shown[1:])) if len(shown) > 1 else ""


def _window(question: str) -> Optional[Tuple[int, str]]:
    for rx, days, words in _WINDOW:
        if rx.search(question):
            return days, words
    return None


def _company(rows: Sequence[Dict[str, Any]], symbol: str) -> str:
    for r in rows:
        if _clean(r.get("company")):
            return _clean(r.get("company"))
    return symbol


class Read:
    """What was read: the items, whether every read answered, and how far back a read cut at its limit goes (rule 3: a cut read never
    says "holds no")."""

    def __init__(self, items: List[Dict[str, Any]], ok: bool, cut: bool, oldest: Optional[date], newest: Optional[date], n: int):
        self.items, self.ok, self.cut, self.oldest, self.newest, self.n = items, ok, cut, oldest, newest, n

    def none_of(self, company: str, what: str, legal: bool = False) -> str:
        if self.cut:
            text = (f"FinLit read {company}'s newest {self.n} filings and news, back to {_words(self.oldest)}; none of them is {_a(what)} {what}, "
                    "and older ones were not read for this answer.")
        else:
            tail = f" (newest item {_words(self.newest)})" if self.newest else ""
            text = f"FinLit's copy of {company}'s exchange filings and news{tail} holds no {what}."
        if legal:
            text += " FinLit reads exchange filings and news, not court records."
        return text


async def _get(gw: Any, path: str, params: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], bool]:
    try:
        return (await gw.json(path, params)) or {}, True
    except Exception:  # noqa: BLE001  (a read that failed is said to have failed: rule 3)
        log.info("ask held: %s could not be read", path, exc_info=True)
        return None, False


async def _feed(gw: Any, symbol: str, kind: str, today: date) -> Read:
    """The company's newest items, and the kind's own topic where the feed has one, merged (rule 3: what is read is what is said)."""
    base = {"symbol": symbol, "kind": "news,result,document", "limit": FEED_LIMIT}
    jobs = [_get(gw, "/api/feed", base)]
    topic = TOPIC.get(kind)
    if topic:
        jobs.append(_get(gw, "/api/feed", {**base, "kind": "news,document", "topic": topic}))
    got = await asyncio.gather(*jobs)
    if not all(ok for _, ok in got):
        return Read([], False, False, None, None, 0)
    seen, items = set(), []
    for data, _ in got:
        for x in (data or {}).get("items") or []:
            if isinstance(x, dict):
                key = x.get("id") or (x.get("link"), x.get("date"), x.get("title"))
                if key not in seen:
                    seen.add(key)
                    items.append(x)
    lens = [len((data or {}).get("items") or []) for data, _ in got]
    # cut: the kind's own topic read (or, with no topic, the newest read) came back full, so older items of the kind may exist
    cut = (lens[1] >= FEED_LIMIT) if topic else (lens[0] >= FEED_LIMIT)
    past = [d for d in (_day(x.get("date")) for x in items) if d and d <= today]
    general = [d for d in (_day(x.get("date")) for x in (got[0][0] or {}).get("items") or [] if isinstance(x, dict)) if d]
    return Read(items, True, cut, min(general) if general else None, max(past) if past else None, lens[0])


async def company_names(gw: Any, symbol: str) -> List[str]:
    """The company's own names in FinLit's index (taken out of the question before it is read: "CRISIL's revenue"); the symbol when unread."""
    try:
        from . import companies
        names, _ = await companies.load(gw)
        return [k for k, s, _ in names if s == symbol] + [symbol]
    except Exception:  # noqa: BLE001
        return [symbol]


# ------------------------------------------------------------------ the rung

async def answer(gw: Any, question: str, symbol: str, until: Optional[float] = None, today: Optional[date] = None,
                 names: Optional[Sequence[str]] = None) -> Optional[Dict[str, Any]]:
    """The reply from what FinLit holds, or None (not a held question: the ladder goes on as before). Never raises."""
    try:
        if not symbol:
            return None
        q = " ".join((question or "").split())
        if names is None:
            names = await company_names(gw, symbol)
        kinds = held_kinds(q, names)
        if not kinds:
            return None
        kind = kinds[0]
        until = until or (time.monotonic() + SECONDS)
        today = today or date.today()
        if kind == "insider":
            got = await _insider(gw, q, symbol, today, await _name(gw, symbol))
        elif kind == "action":
            got = await _action(gw, q, symbol, today)
        else:
            got = await _filings(gw, q, kind, symbol, until, today)
        rest = [k for k in kinds[1:] if PART[k] != PART[kind]]
        if rest and got:
            # rule C: a two-part question is answered on its first part, and says what it did not answer
            got = {**got, "text": got["text"] + f"\nThis answers the {PART[kind]} part; the {PART[rest[0]]} part is answered when asked on its own."}
        return got
    except Exception:  # noqa: BLE001  (never the reason a reply fails: the ladder goes on as before)
        log.warning("ask held: the reply could not be made", exc_info=True)
        return None


def _reply(text: str, calls: List[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
    return {"rung": "data", "text": text, "calls": calls, "tools": [n for n, _ in calls], "pages": [], "held": True}


def _failed(symbol: str, what: str, calls: List[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
    return _reply(f"FinLit couldn't read {symbol}'s {what} just now, so this can't be answered from them; please ask again in a minute.", calls)


async def _name(gw: Any, symbol: str) -> str:
    """The company's name, from its newest held feed item (the feed's answer is cached); the symbol when none is held."""
    data, ok = await _get(gw, "/api/feed", {"symbol": symbol, "kind": "news,result,document", "limit": 1})
    return _company([x for x in (data or {}).get("items") or [] if isinstance(x, dict)], symbol) if ok else symbol


async def _filings(gw: Any, q: str, kind: str, symbol: str, until: float, today: date) -> Dict[str, Any]:
    calls = [("get_news_and_filings", {"symbol": symbol, "kind": kind})]
    read = await _feed(gw, symbol, kind, today)
    if not read.ok:
        return _failed(symbol, "exchange filings and news", calls)
    company = _company(read.items, symbol)
    held = sorted((x for x in read.items if _day(x.get("date")) and matches(kind, x)), key=lambda x: _day(x.get("date")) or date.min, reverse=True)
    if kind == "results_date":
        return _reply(_results_date(q, company, held, today, read), calls)
    if kind in ("agm", "board", "record_date"):
        return _reply(_meeting(q, kind, company, held, today, read), calls)
    if kind == "news":
        held = [x for x in held if (_day(x.get("date")) or date.max) <= today]
    win = _window(q)
    if win:
        inside = [x for x in held if (today - (_day(x.get("date")) or date.min)).days < win[0]]
        if not inside:
            what = NAME[kind] + " " if NAME[kind] else ""
            head = f"FinLit holds no {what}filing or news item from {company} {win[1]} (newest item read {_words(read.newest)})."
            if not held:
                return _reply(head, calls)
            return _reply(head + " The newest one before that:\n" + _bullet(held[0], company), calls)
        held = inside
    if kind in ("people", "auditor"):
        return _reply(_people(q, kind, company, held, read), calls)
    if not held:
        return _reply(read.none_of(company, (NAME[kind] + " item") if NAME[kind] else "filing or news item", legal=kind == "legal"), calls)
    if kind == "rating":
        return _reply(await _rating(gw, q, company, held[:SHOW], until), calls)
    if kind == "legal":
        return _reply(_legal(q, company, held, read), calls)
    shown = held[:SHOW]
    return _reply(_lead(company, shown[0]) + _earlier(shown, company), calls)


# ------------------------------------------------------------------ ratings

def rating_of(text: str) -> Optional[Dict[str, str]]:
    """{"agency", "rating", "action", "sentence"} from the first rating a held text gives, or None. Pure: tested."""
    got = ratings_in(text)
    return got[0] if got else None


def ratings_in(text: str) -> List[Dict[str, str]]:
    """Every rating a held text gives, clause by clause: the agency, the grade and the action of ONE clause together, an earlier grade
    marked as earlier, a withdrawal with or without a grade (rule 1: "CARE reaffirmed CARE AA; ICRA downgraded ICRA A" is two). Pure: tested."""
    t = " ".join(str(text or "").split())[:20000]
    out: List[Dict[str, str]] = []
    for c in [x.strip() for x in _RATING_CLAUSE.split(t) if x and x.strip()]:
        m = _rating_rx().search(c)
        action = next((name for name, rx in _DIR if rx.search(c)), "")
        if m:
            grade = m.group(2).strip()
            nxt = c[m.end(2):m.end(2) + 1]
            if nxt and nxt in "+-" and not grade.endswith(("+", "-")):
                grade += nxt                    # "A+": the shared pattern's word boundary stops before a closing sign
            out.append({"agency": m.group(1), "rating": grade, "action": action,
                        "earlier": "yes" if _EARLIER.search(c) and action != "withdrawal" else "", "sentence": c[:300]})
        elif action == "withdrawal":
            a = re.search(r"\b(" + _AGENCY + r")\b", c, re.I)
            if a:
                out.append({"agency": a.group(1), "rating": "", "action": "withdrawal", "earlier": "", "sentence": c[:300]})
    for i, r in enumerate(out):            # a withdrawal, then a grade with no action: the grade is the earlier one
        if r["action"] == "withdrawal" and i + 1 < len(out) and not out[i + 1]["action"]:
            out[i + 1]["earlier"] = "yes"
    return out


def _filing_id(link: str) -> Optional[str]:
    return hashlib.md5(link.encode(), usedforsecurity=False).hexdigest()[:16] if link else None   # the id document_pages is read by


async def _filing_text(gw: Any, item: Dict[str, Any], until: float) -> str:
    fid = _filing_id(_clean(item.get("link")))
    if not fid or time.monotonic() > until - 1:
        return ""
    data, ok = await _get(gw, f"/api/filings/{fid}/1", {})
    return str((data or {}).get("text") or "") if ok else ""


def _grade(r: Dict[str, str]) -> str:
    g = r["rating"]
    return g if g.upper().startswith(r["agency"].upper()) else f"{r['agency']} {g}"


def _said(r: Dict[str, str]) -> str:
    if r["action"] == "withdrawal":
        return f"{r['agency']} withdrew its rating"
    if r["earlier"]:
        return f"{_grade(r)} (named as the earlier rating)"
    verb = {"downgrade": "downgraded", "upgrade": "upgraded", "reaffirmation": "reaffirmed", "assignment": "assigned"}.get(r["action"])
    prep = "to" if r["action"] in ("downgrade", "upgrade") else "at"
    return f"{r['agency']} {verb} it {prep} {_grade(r)}" if verb else _grade(r)


async def _rating(gw: Any, q: str, company: str, shown: List[Dict[str, Any]], until: float) -> str:
    """Rule 1: each rating as filed, clause by clause; Yes only when one clause states what was asked (rule 2)."""
    top = shown[0]
    d = _words(_day(top.get("date")))
    found = ratings_in(_text(top, ("line", "title", "summary")))
    quoted = ""
    if not found:
        found = ratings_in(await _filing_text(gw, top, until))
        quoted = "; ".join(r["sentence"] for r in found[:2])
    asked = next((name for name, rx in _ASKED_DIR if rx.search(q)), None)
    rest = _link(top).lstrip() + _earlier(shown, company)
    if not found:
        return f"{company} filed a credit-rating update on {d}; the text FinLit holds doesn't give the rating or say whether it changed. " + rest
    hit = next((r for r in found if asked and r["action"] == asked), None)
    if hit:
        verb = "downgraded" if asked == "downgrade" else "upgraded"
        head = f"Yes: on {d}, {company} said in an exchange filing that {hit['agency']} {verb} its rating" + (f", to {_grade(hit)}." if hit["rating"] else ".")
        others = [r for r in found if r is not hit]
        if others:
            head += " The same filing says: " + "; ".join(_said(r) for r in others) + "."
    elif asked:
        head = (f"On {d}, {company} said in an exchange filing: {'; '.join(_said(r) for r in found)}. The filing FinLit holds doesn't say the rating was "
                f"{'downgraded' if asked == 'downgrade' else 'upgraded'}.")
    else:
        head = f"On {d}, {company} said in an exchange filing: {'; '.join(_said(r) for r in found)}."
    if quoted:
        head += f' The filing reads: "{quoted}."'
    return head + " " + rest


# ------------------------------------------------------------------ people

def _ties(item: Dict[str, Any], role: str) -> Tuple[bool, Optional[str]]:
    """(names the role, the event of the clause naming it): rule 2, the role and the event must belong to the same clause."""
    for c in _clauses(_text(item)):
        if not role or _names_role(role, c):
            return True, next((name for name, rx in _WHAT if rx.search(c)), None)
    return (not role), None


def _people(q: str, kind: str, company: str, held: List[Dict[str, Any]], read: Read) -> str:
    """Rule 2: a resignation, an appointment and a retirement are three things; Yes only when one clause names both the role and the event
    asked, about the company itself (rule 7). The role is looked for in every held item, then cut to three. A why gets the reason only as
    filed."""
    asked_role = _ROLE.search(q)
    role = (asked_role.group(1).lower() if asked_role else ("auditor" if kind == "auditor" else ""))
    if role.startswith("auditor"):
        role = "auditor"
    asked_what = next((name for name, rx in _ASKED_WHAT if rx.search(q)), None)
    R = _role_name(role) if role else ""
    if not held:
        return read.none_of(company, f"filing naming the {R}" if role else "management or board filing")
    fit = [x for x in held if _ties(x, role)[0]] if role else held
    if not fit:
        x = held[0]
        return (read.none_of(company, f"filing naming the {R}") + f" Its newest management or board filing, of {_words(_day(x.get('date')))}: "
                f"{_subject(x)}{_about_other(x)}.{_link(x)}")
    own = [x for x in fit if not _other(x)]
    if not own:
        x = fit[0]
        return (f"FinLit holds no such filing about {company} itself; its newest one, of {_words(_day(x.get('date')))}, is about its {_other(x)}: "
                f"{_subject(x)}.{_link(x)}")
    shown = own[:SHOW]
    top = shown[0]
    _, what = _ties(top, role)
    d = _words(_day(top.get("date")))
    rest = _link(top).lstrip() + _earlier(shown, company)
    whole = next((name for name, rx in _WHAT if rx.search(_text(top))), None)
    if _YESNO.match(q) and asked_what and what == asked_what:
        head = f"Yes: on {d}, {company} filed {_a(what)} {what}: {_subject(top)}."
    else:
        label = f"{_a(what)} {what}" if what else (f"{_a(whole)} {whole}" if whole else "a management or board update")
        head = f"On {d}, {company} filed {label}: {_subject(top)}."
        if asked_what and role and what and what != asked_what:
            head += f" For the {R}, that filing names {_a(what)} {what}, not {_a(asked_what)} {asked_what}."
        elif asked_what and role and not what:
            head += f" It doesn't say the {R} {_DID[asked_what]}."
        elif asked_what and not role and whole and whole != asked_what:
            head += f" That filing is {_a(whole)} {whole}, not {_a(asked_what)} {asked_what}."
    if _WHY.search(q):
        r = _REASON.search(_text(top))
        head += f' The reason, as filed: "{r.group(0).strip()}".' if r else " The filing FinLit holds doesn't give a reason."
    return head + " " + rest


# ------------------------------------------------------------------ legal

_LEGAL_ASKED = ((re.compile(r"\bsebi\b", re.I), r"\bsebi\b", "SEBI"), (re.compile(r"penal|fine", re.I), r"penalt|fine", "penalty"),
                (re.compile(r"\bnclt\b|\bnclat\b|insolven|\bcirp\b", re.I), r"\bnclt\b|\bnclat\b|insolven|\bcirp\b", "NCLT or insolvency"),
                (re.compile(r"\bfraud\b", re.I), r"\bfraud\b", "fraud"), (re.compile(r"\btax\b", re.I), r"\btax\b", "tax"))


def _legal(q: str, company: str, held: List[Dict[str, Any]], read: Read) -> str:
    """Rule 8 and rule 3: a legal matter only as filed or reported, in its own words ("Court dismisses plea …"); the matter asked (SEBI, a
    penalty, NCLT) is looked for among them, and when none is held that is said, with the newest legal item after it."""
    asked = [(words, name) for rx, words, name in _LEGAL_ASKED if rx.search(q)]
    shown = held[:SHOW]
    if asked:
        fit = [x for x in held if all(re.search(w, _text(x, ("title", "line", "summary", "category")), re.I) for w, _ in asked)]
        if not fit:
            what = " ".join(n for _, n in asked)
            x = held[0]
            return (read.none_of(company, what + " filing", legal=True)
                    + f" Its newest legal or regulatory item, of {_words(_day(x.get('date')))}: {_source(x, company)}: {_subject(x)}{_about_other(x)}.{_link(x)}")
        shown = fit[:SHOW]
    return _lead(company, shown[0]) + _earlier(shown, company)


# ------------------------------------------------------------------ dates

def _results_date(q: str, company: str, held: List[Dict[str, Any]], today: date, read: Read) -> str:
    """Rule 5 and A9: "when did … last announce results" is the last one, told as past; else the next one, or that none is held."""
    ahead = sorted((x for x in held if (_day(x.get("date")) or date.min) >= today), key=lambda x: _day(x.get("date")) or date.max)
    behind = [x for x in held if (_day(x.get("date")) or date.max) < today]
    if _PAST.search(q):
        if behind:
            x = behind[0]
            return (f"{company}'s last results in the results calendar FinLit reads were on {_words(_day(x.get('date')))} (past): "
                    f"{_clean(x.get('title'))}.{_link(x)}")
        return read.none_of(company, "past results date in the results calendar")
    if ahead:
        x = ahead[0]
        return f"{company}'s next results are listed for {_words(_day(x.get('date')))}, by the results calendar FinLit reads: {_clean(x.get('title'))}.{_link(x)}"
    if behind:
        x = behind[0]
        return (f"FinLit's results calendar holds no coming results date for {company}. The last one listed was {_words(_day(x.get('date')))} "
                f"(past): {_clean(x.get('title'))}.")
    return read.none_of(company, "results date")


def _when(item: Dict[str, Any]) -> Optional[date]:
    """A meeting's own date, from FinLit's line, the title or the summary ("General meeting on 14 Aug 2026", "AGM on 18 Jan 2027")."""
    for t in (_clean(item.get("line")), _clean(item.get("title")), _clean(item.get("summary"))):
        m = re.search(r"\bon (\d{1,2}) ([A-Z][a-z]{2,8}),? (\d{4})\b", t)
        if m:
            for fmt in ("%d %b %Y", "%d %B %Y"):
                try:
                    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", fmt).date()
                except ValueError:
                    continue
    return None


def _meeting(q: str, kind: str, company: str, held: List[Dict[str, Any]], today: date, read: Read) -> str:
    """Rule 5: a date already past is told as past; no next date held is said. A postponement names the earlier notice too (A11). A
    meeting's own date is read from the item's words; else the filing's date is given as the day it was filed."""
    if not held:
        return read.none_of(company, NAME[kind] + " item")
    x = held[0]
    line, filed, when = _subject(x), _words(_day(x.get("date"))), _when(x)
    postponed = bool(_POSTPONED.search(_text(x)))
    if postponed:
        text = f"On {filed}, {_source(x, company)}: {line}.{_summary(x)}{_link(x)}"
    elif when and when >= today:
        text = f"{company}'s {NAME[kind]} is on {_words(when)}, by its filing of {filed}: {line}.{_link(x)}"
    elif when:
        text = (f"FinLit holds no coming {NAME[kind]} date for {company}. The last one was {_words(when)} (past), by its filing of {filed}: "
                f"{line}.{_link(x)}")
    else:
        text = f"FinLit holds no {NAME[kind]} date it can read for {company}. Its newest {NAME[kind]} filing, of {filed}: {line}.{_link(x)}"
    if postponed and len(held) > 1:
        e = held[1]
        ew = _when(e)
        text += (f" The earlier notice, of {_words(_day(e.get('date')))}, gave {_words(ew)}." if ew else
                 f" The earlier notice was filed on {_words(_day(e.get('date')))}: {_subject(e)}.")
    return text


# ------------------------------------------------------------------ corporate actions

async def _action(gw: Any, q: str, symbol: str, today: date) -> Dict[str, Any]:
    """A7, A8: the corporate actions list AND the filings, the newest leading; a coming date asked and none held is said first."""
    calls = [("get_company_section", {"symbol": symbol, "section": "events"}), ("get_news_and_filings", {"symbol": symbol, "kind": "action"})]
    (ev, ok_ev), read = await asyncio.gather(_get(gw, f"/api/stocks/{symbol}/events", {}), _feed(gw, symbol, "action", today))
    if not ok_ev and not read.ok:
        return _failed(symbol, "corporate actions and filings", calls)
    company = _company(read.items, symbol)
    want = _want_action(q)
    rows: List[Tuple[date, str, str, str]] = []          # (date, what, link, source)
    for a in (ev or {}).get("actions") or []:
        d = _day(a.get("date")) if isinstance(a, dict) else None
        if not d or (want and want not in str(a.get("type") or "").lower()):
            continue
        what = _clean(a.get("title")) or _clean(a.get("detail")) or str(a.get("type") or "").replace("_", " ")
        extra = f", ratio {a['ratio']}" if a.get("ratio") else (f", ₹{a['amount']} a share" if a.get("amount") else "")
        rows.append((d, f"{what}{extra}, ex-date {_words(d)}", "", "actions"))
    for x in read.items:
        d = _day(x.get("date"))
        if not d or not matches("action", x) or (want and not re.search(_ACTION_WORDS[want], _text(x, ("category", "title", "line")), re.I)):
            continue
        rows.append((d, f"{_subject(x)}{_about_other(x)}", _clean(x.get("link")), "filing"))
    rows.sort(key=lambda r: r[0], reverse=True)
    what = want or "corporate action"
    sources = (["corporate actions"] if ok_ev else []) + (["exchange filings"] if read.ok else [])
    if not rows:
        if read.cut:
            return _reply(f"FinLit's list of {company}'s corporate actions and its newest {read.n} filings (back to {_words(read.oldest)}) hold no {what}; "
                          "older filings were not read for this answer.", calls)
        return _reply(f"FinLit's copy of {company}'s {' and '.join(sources)} holds no {what}.", calls)

    def line(r: Tuple[date, str, str, str]) -> str:
        tense = "coming" if r[0] >= today else "past"
        src = "in FinLit's list of corporate actions" if r[3] == "actions" else f"{company} said in an exchange filing on {_words(r[0])}"
        link = f" Source: {r[2]}" if r[2].lower().startswith("http") else ""
        return f"- {r[1]} ({src}; {tense}).{link}"

    ahead = [r for r in rows if r[0] >= today]
    top = rows[0]
    if _UPCOMING.search(q) and not _PAST.search(q) and not ahead:
        head = f"FinLit holds no coming {what} date for {company}. The last one, told as past:"
    elif top[3] == "filing":
        head = f"On {_words(top[0])}, {company} said in an exchange filing: {top[1]}."
    else:
        head = f"{company}'s latest {what} in FinLit's list of its corporate actions: {top[1]} ({'coming' if top[0] >= today else 'past'})."
    return _reply(head + "\n" + "\n".join(line(r) for r in rows[:SHOW]), calls)


# ------------------------------------------------------------------ insider trades

def _how(r: Dict[str, Any]) -> str:
    """The trade's own kind; a row without one is read from its direction (a sale or a purchase), never more."""
    how = str(r.get("how") or "")
    if how:
        return how
    d = str(r.get("direction") or "").lower()
    return "sale" if d in ("sell", "sold", "disposed", "sale") else "purchase" if d in ("buy", "bought", "acquired", "purchase") else ""


async def _insider(gw: Any, q: str, symbol: str, today: date, name: str = "") -> Dict[str, Any]:
    """Rule 8: person, category, buy or sell, value and date; pledges and gifts by their own names; no motive, no conclusion."""
    calls = [("get_insider_trades", {"symbol": symbol})]
    data, ok = await _get(gw, f"/api/insider/{symbol}", {"limit": INSIDER_LIMIT})
    if not ok:
        return _failed(symbol, "insider-trade filings", calls)
    every = [r for r in (data or {}).get("rows") or [] if isinstance(r, dict)]
    rows = every
    cut = len(every) >= INSIDER_LIMIT
    company = name if name and name != symbol else _company(every, symbol)
    by = ""
    if re.search(r"\bpromoters?\b", q, re.I):
        rows, by = [r for r in every if r.get("promoter") or "promoter" in str(r.get("category") or "").lower()], " by a promoter"
    elif re.search(r"\bdirectors?\b", q, re.I):
        rows, by = [r for r in every if "director" in str(r.get("category") or "").lower()], " by a director"
    want = ("sale" if re.search(r"\b(?:sold|sell\w*|offload\w*|bech\w*)\b", q, re.I) else
            "purchase" if re.search(r"\b(?:bought|buy\w*|kharid\w*)\b", q, re.I) else None)
    since = _day((data or {}).get("since"))
    oldest = min((d for d in (_day(r.get("filed")) for r in every) if d), default=None)
    scope = (f"newest {INSIDER_LIMIT} insider-trade filings, back to {_words(oldest)}" if cut else
             f"insider-trade filings (read from {_words(since)})")
    win = _window(q)
    rows_in = [r for r in rows if (today - (_day(r.get("filed")) or date.min)).days < win[0]] if win else rows
    noun = want or "trade"
    if want:
        fit = [r for r in rows_in if _how(r) == want]
        if not fit:
            head = f"FinLit's copy of {company}'s {scope} holds no {noun}{by}{(' ' + win[1]) if win else ''}."
            if rows_in:
                top = rows_in[0]
                return _reply(head + f" The newest insider filing{by}, of {_words(_day(top.get('filed')))}, is {_HOW.get(_how(top), 'a change in holding')}.\n"
                              + _trade(top), calls)
            return _reply(head, calls)
        top = fit[0]
        head = (f"{'Yes: ' if _YESNO.match(q) else ''}{company}'s newest {want}{by} in FinLit's copy of its insider-trade filings was filed on "
                f"{_words(_day(top.get('filed')))}.")
        newer = [r for r in rows_in if (_day(r.get("filed")) or date.min) > (_day(top.get("filed")) or date.min)]
        if newer:
            head += f" A newer filing, of {_words(_day(newer[0].get('filed')))}, is {_HOW.get(_how(newer[0]), 'a change in holding')}, not {_HOW[want]}."
        return _reply(head + "\n" + "\n".join(_trade(r) for r in fit[:SHOW]), calls)
    if not rows_in:
        head = f"FinLit's copy of {company}'s {scope} holds no {noun}{by}{(' ' + win[1]) if win else ''}."
        if win and rows:
            head += " The newest before that:\n" + _trade(rows[0])
        return _reply(head, calls)
    shown = rows_in[:SHOW]
    top = shown[0]
    head = f"{company}'s newest insider filing{by} in FinLit's copy, of {_words(_day(top.get('filed')))}, is {_HOW.get(_how(top), 'a change in holding')}."
    return _reply(head + "\n" + "\n".join(_trade(r) for r in shown), calls)


def _trade(r: Dict[str, Any]) -> str:
    how = _HOW.get(_how(r), "a change in holding")
    who = _clean(r.get("person")) or "an insider"
    cat = _clean(r.get("category"))
    val = r.get("valueRs")
    shares = r.get("shares")
    when = _day(r.get("tradeTo")) or _day(r.get("tradeFrom"))
    amt = f", {int(shares):,} shares" if isinstance(shares, (int, float)) else ""
    amt += f", worth ₹{val / 1e7:,.2f} crore" if isinstance(val, (int, float)) and val >= 1e6 else (f", worth ₹{val:,.0f}" if isinstance(val, (int, float)) else "")
    after = r.get("afterPct")
    tail = f"; holding after: {after:.2f}%" if isinstance(after, (int, float)) else ""
    link = _clean(r.get("link"))
    return (f"- filed {_words(_day(r.get('filed')))}: {who}{' (' + cat + ')' if cat else ''}, {how}{amt}"
            f"{', traded ' + _words(when) if when else ''}{tail}.{(' Source: ' + link) if link.lower().startswith('http') else ''}")
