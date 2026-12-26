"""The held-items rung (OWN-AI, 27 Dec 2026; the coordinator's approval and ten rules): a one-company question about what FinLit already HOLDS
on its credit rating, people, legal matters, meetings, dates, corporate actions, insider trades or news is answered from that held item,
behind ASK_EXPLAIN, with no model and no outside call.

Which questions: ask/owners.held_kind (one table, shared with the explainer's owns()). What is read, through the ladder's own gateway with the
member's own access: the company's exchange filings and news (/api/feed), its corporate actions (/api/stocks/S/events) and its insider
trades (/api/insider/S); for a rating, the filing's own text where FinLit keeps it (/api/filings/<id>/1).

The rules: say only what the held text says (a rating, or its direction, only when the line, summary or filing text gives it); Yes or No
only when the filing states it, and resignation, appointment and retirement are never merged; nothing held is said with the sources read and
their newest date, never "there is none", and a read that failed is said to have failed; the date comes first; a past date is told as past;
a filing is "the company said", a news item "<publisher> reported"; a subsidiary's matter is said to be the subsidiary's; legal and insider
items carry no motive or conclusion, and pledges and gifts keep their own names; no advice, and no link to the price.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .owners import held_kind

log = logging.getLogger("finlit.ask.held")

SECONDS = 6.0                     # the whole rung, every read included
FEED_LIMIT = 200                  # the newest filings and news read at once (the feed's own cap without a date window)
SHOW = 3                          # items shown at most
FILING = "Exchange filing"
CALENDAR = "FinEdge results calendar"

# The held items of each kind: FinLit's own line kind (filing_lines), its topic (feed.TOPICS), and words of the exchange category or title.
ITEM = {
    "rating": (("Credit rating",), ("rating",), r"credit rating|\b(?:crisil|icra|care ratings|india ratings|brickwork|acuite|infomerics)\b"),
    "auditor": (("Auditor change",), (), r"\bauditors?\b"),
    "people": (("Management change", "Auditor change"), ("people",),
               r"resign|appoint|cessation|retire|change in (?:management|director)|chief (?:executive|financial)|managing director|\bkmp\b"),
    "legal": (("Insolvency", "Regulatory action"), ("legal",),
              r"\bnclt\b|\bnclat\b|insolvency|\bcirp\b|court|penalt|show cause|\border passed|\baction taken|litigation|lawsuit|fraud|"
              r"investigation|\bsebi\b.{0,40}\border|tax demand"),
    "agm": (("General meeting",), (), r"\bagm\b|\begm\b|annual general meeting|extra-?ordinary general meeting|postal ballot|e-?voting"),
    "board": (("Board meeting", "Board outcome"), (), r"board meeting"),
    "record_date": (("Record date",), (), r"record date|book closure|ex-?date"),
    "action": (("Dividend", "Bonus or split", "Buyback"), (), r"dividend|\bbonus\b|sub-?division|\bsplit\b|buy-?back|rights issue"),
    "results_date": ((), (), r"(?!)"),             # the results calendar's rows (kind "result", source the calendar)
    "news": ((), (), r"."),
}

# What each kind is called in a reply.
NAME = {"rating": "credit-rating", "auditor": "auditor", "people": "management or board change", "legal": "legal or regulatory",
        "agm": "general meeting", "board": "board meeting", "record_date": "record date", "action": "dividend, bonus, split or buyback",
        "results_date": "results date", "news": ""}

RATING = None                                     # filing_lines.RATING, imported when first needed
_ROLE = re.compile(r"\b(ceo|cfo|coo|managing director|md|chairman|chairperson|whole[- ]time director|independent director|director|"
                   r"company secretary|compliance officer|chief \w{2,20} officer|auditors?|kmp)\b", re.I)
_WHAT = (("resignation", re.compile(r"resign", re.I)), ("retirement", re.compile(r"retire", re.I)),
         ("cessation", re.compile(r"cessation|ceased|removal|removed", re.I)), ("appointment", re.compile(r"appoint|re-?appoint|induct|join", re.I)))
_ASKED_WHAT = (("resignation", re.compile(r"resign|quit|left|leave|leaving|step(?:s|ped)? down|exit|gaya|gayi|chhod", re.I)),
               ("retirement", re.compile(r"retire", re.I)), ("cessation", re.compile(r"removed|cessation|sacked|fired", re.I)),
               ("appointment", re.compile(r"appoint|\bnew\b|join|replac", re.I)))
_REASON = re.compile(r"(?:reason|due to|owing to|on account of|citing|because of)[^.;]{3,160}", re.I)
_SUBSIDIARY = re.compile(r"\b(?:wholly[- ]owned subsidiary|step[- ]down subsidiary|material subsidiary|subsidiary|associate company|"
                         r"joint venture|promoter (?:group )?company)\b", re.I)
_WINDOW = ((re.compile(r"\btoday\b|\baaj\b", re.I), 1, "today"), (re.compile(r"\bthis week\b|\bis hafte\b|\bpast week\b|\blast week\b", re.I), 7,
           "in the last 7 days"), (re.compile(r"\bthis month\b|\bpast month\b|\blast month\b", re.I), 31, "in the last 31 days"),
           (re.compile(r"\brecent(?:ly)?\b|\blately\b", re.I), 31, "in the last 31 days"))
_YESNO = re.compile(r"^(?:has|have|did|does|is|are|was|were|will)\b", re.I)
_WHY = re.compile(r"\bwhy\b|\bkyun\b|\bkyon\b|\breason\b", re.I)
_UPCOMING = re.compile(r"\bwhen\b|\bnext\b|\bupcoming\b|\bkab\b|\bdate\b", re.I)
_AGENCY_DIR = (("downgrade", re.compile(r"downgrad", re.I)), ("upgrade", re.compile(r"upgrad", re.I)), ("reaffirmation", re.compile(r"reaffirm", re.I)),
               ("withdrawal", re.compile(r"withdr[ae]w", re.I)), ("assignment", re.compile(r"\bassign", re.I)))
_ASKED_DIR = (("downgrade", re.compile(r"downgrad|\bcut\b|lower", re.I)), ("upgrade", re.compile(r"upgrad|raise", re.I)))


def _day(s: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def _words(d: Optional[date]) -> str:
    return d.strftime("%d %b %Y").lstrip("0") if d else "an undated day"


def _clean(s: Any) -> str:
    return " ".join(str(s or "").split()).strip(" .;:-")


def _rating_rx():
    global RATING
    if RATING is None:
        from ..filing_lines import RATING as R
        RATING = R
    return RATING


def matches(kind: str, item: Dict[str, Any]) -> bool:
    """Whether a held feed item is of the kind asked. Pure: tested."""
    if kind == "results_date":
        return item.get("kind") == "result" and str(item.get("source") or "") == CALENDAR
    if kind == "news":
        return str(item.get("source") or "") != CALENDAR
    if str(item.get("source") or "") == CALENDAR:
        return False
    kinds, topics, words = ITEM[kind]
    if item.get("lineKind") in kinds:
        return True
    text = " ".join(_clean(item.get(k)) for k in ("category", "title", "line"))
    if kind == "auditor":
        return bool(re.search(words, text, re.I))
    return (bool(topics) and item.get("topic") in topics and bool(re.search(words, text, re.I))) or (
        not topics and bool(re.search(words, text, re.I))) or (bool(topics) and bool(re.search(words, str(item.get("category") or ""), re.I)))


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


def _about_other(item: Dict[str, Any]) -> str:
    """Rule 7: a matter of a subsidiary or promoter company is said to be that one's."""
    m = _SUBSIDIARY.search(" ".join(_clean(item.get(k)) for k in ("title", "line", "summary")))
    return f" (the filing is about {('its ' + m.group(0).lower()) if not m.group(0).lower().startswith('promoter') else 'a ' + m.group(0).lower()}, not the company itself)" if m else ""


def _link(item: Dict[str, Any]) -> str:
    link = _clean(item.get("link"))
    return f" Source: {link}" if link.lower().startswith("http") else ""


def _bullet(item: Dict[str, Any], company: str) -> str:
    d = _day(item.get("date"))
    return f"- {_words(d)}: {_source(item, company)}: {_subject(item)}{_about_other(item)}.{_link(item)}"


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


def _absent(company: str, what: str, read: List[str], newest: Optional[date], legal: bool = False) -> str:
    """Rule 3: nothing held is said with the sources read and their newest date; never "there is none"."""
    src = " and ".join(read) if read else "its filings"
    tail = f" (newest item {_words(newest)})" if newest else ""
    text = f"FinLit's copy of {company}'s {src}{tail} holds no {what} item."
    if legal:
        text += " FinLit reads exchange filings and news, not court records."
    return text


def rating_of(text: str) -> Optional[Dict[str, str]]:
    """{"agency", "rating", "action", "sentence"} from a held text, or None: only what the text says (rule 1). Pure: tested."""
    t = " ".join(str(text or "").split())[:20000]
    m = _rating_rx().search(t)
    if not m:
        return None
    start = max(t.rfind(". ", 0, m.start()) + 2, 0)
    end = t.find(". ", m.end())
    sentence = t[start:(end + 1) if end > 0 else min(len(t), m.end() + 160)].strip()
    action = ""
    for name, rx in _AGENCY_DIR:
        if rx.search(sentence):
            action = name
            break
    grade = m.group(2).strip()
    nxt = t[m.end(2):m.end(2) + 1]
    if nxt in "+-" and nxt and not grade.endswith(("+", "-")):
        grade += nxt                       # "A+": the shared pattern's word boundary stops before a closing sign
    return {"agency": m.group(1), "rating": grade, "action": action, "sentence": sentence[:300]}


def _filing_id(link: str) -> Optional[str]:
    return hashlib.md5(link.encode(), usedforsecurity=False).hexdigest()[:16] if link else None   # the id document_pages is read by


async def _filing_text(gw: Any, item: Dict[str, Any], until: float) -> str:
    fid = _filing_id(_clean(item.get("link")))
    if not fid or time.monotonic() > until - 1:
        return ""
    try:
        got = await gw.json(f"/api/filings/{fid}/1", {})
        return str((got or {}).get("text") or "")
    except Exception:  # noqa: BLE001  (a filing FinLit does not keep: the line and title stand alone)
        return ""


async def _read(gw: Any, path: str, params: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], bool]:
    try:
        return (await gw.json(path, params)) or {}, True
    except Exception:  # noqa: BLE001  (a read that failed is said to have failed: rule 3)
        log.info("ask held: %s could not be read", path, exc_info=True)
        return None, False


async def answer(gw: Any, question: str, symbol: str, until: Optional[float] = None, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The reply from what FinLit holds, or None (not a held question: the ladder goes on as before). Never raises."""
    try:
        kind = held_kind(question)
        if not kind or not symbol:
            return None
        until = until or (time.monotonic() + SECONDS)
        today = today or date.today()
        q = " ".join((question or "").split())
        if kind == "insider":
            return await _insider(gw, q, symbol, today, await _name(gw, symbol))
        if kind == "action":
            got = await _action(gw, q, symbol, today, await _name(gw, symbol))
            if got:
                return got
        return await _filings(gw, q, kind, symbol, until, today, actions_read=kind == "action")
    except Exception:  # noqa: BLE001  (never the reason a reply fails: the ladder goes on as before)
        log.warning("ask held: the reply could not be made", exc_info=True)
        return None


def _reply(text: str, calls: List[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
    return {"rung": "data", "text": text, "calls": calls, "tools": [n for n, _ in calls], "pages": [], "held": True}


async def _filings(gw: Any, q: str, kind: str, symbol: str, until: float, today: date, actions_read: bool = False) -> Dict[str, Any]:
    params = {"symbol": symbol, "kind": "news,result,document", "limit": FEED_LIMIT}
    calls = [("get_news_and_filings", {"symbol": symbol, "kind": kind})]
    data, ok = await _read(gw, "/api/feed", params)
    if not ok:
        return _reply(f"FinLit couldn't read {symbol}'s exchange filings and news just now, so this can't be answered from them; please ask again "
                      "in a minute.", calls)
    items = [x for x in (data or {}).get("items") or [] if isinstance(x, dict)]
    company = _company(items, symbol)
    dated = [x for x in items if _day(x.get("date"))]
    held = sorted((x for x in dated if matches(kind, x)), key=lambda x: _day(x.get("date")) or date.min, reverse=True)
    past = [x for x in dated if (_day(x.get("date")) or date.max) <= today]
    newest = max((_day(x.get("date")) for x in past), default=None)
    read = ["corporate actions", "exchange filings and news"] if actions_read else ["exchange filings and news"]
    if kind == "action":
        want = _want_action(q)
        if want:
            held = [x for x in held if re.search(_ACTION_WORDS[want], " ".join(_clean(x.get(k)) for k in ("category", "title", "line")), re.I)]
    if kind == "results_date":
        return _reply(_results_date(company, held, today, newest, read), calls)
    if kind in ("agm", "board", "record_date") and _UPCOMING.search(q):
        return _reply(_meeting(kind, company, held, today, newest, read), calls)
    if kind == "news":
        held = [x for x in held if (_day(x.get("date")) or date.max) <= today]
    win = _window(q)
    if win:
        inside = [x for x in held if (today - (_day(x.get("date")) or date.min)).days < win[0]]
        if not inside:
            what = NAME[kind] + " " if NAME[kind] else ""
            head = f"FinLit holds no {what}filing or news item from {company} {win[1]} (newest item read {_words(newest)})."
            if not held:
                return _reply(head, calls)
            return _reply(head + " The newest one before that:\n" + _bullet(held[0], company), calls)
        held = inside
    if not held:
        what = (_want_action(q) or NAME[kind]) if kind == "action" else (NAME[kind] or "filing or news")
        return _reply(_absent(company, what, read, newest, legal=kind == "legal"), calls)
    shown = held[:SHOW]
    if kind == "rating":
        return _reply(await _rating(gw, q, company, shown, until), calls)
    if kind in ("people", "auditor"):
        return _reply(_people(q, kind, company, shown), calls)
    if kind == "legal":
        return _reply(_legal(q, company, shown, held, newest), calls)
    return _reply(_lead(company, shown[0]) + _earlier(shown, company), calls)


def _earlier(shown: List[Dict[str, Any]], company: str) -> str:
    return ("\nEarlier:\n" + "\n".join(_bullet(x, company) for x in shown[1:])) if len(shown) > 1 else ""


_LEGAL_ASKED = ((re.compile(r"\bsebi\b", re.I), r"\bsebi\b", "SEBI"), (re.compile(r"penal|fine", re.I), r"penalt|fine", "penalty"),
                (re.compile(r"\bnclt\b|\bnclat\b|insolven|\bcirp\b", re.I), r"\bnclt\b|\bnclat\b|insolven|\bcirp\b", "NCLT or insolvency"),
                (re.compile(r"\bfraud\b", re.I), r"\bfraud\b", "fraud"), (re.compile(r"\btax\b", re.I), r"\btax\b", "tax"))


def _legal(q: str, company: str, shown: List[Dict[str, Any]], held: List[Dict[str, Any]], newest: Optional[date]) -> str:
    """Rule 8 and rule 3: a legal matter only as filed; the matter asked (SEBI, a penalty, NCLT) is looked for among them, and when none is
    held that is said, with the newest legal filing after it and the court-records note."""
    asked = [(words, name) for rx, words, name in _LEGAL_ASKED if rx.search(q)]
    if asked:
        fit = [x for x in held if all(re.search(w, " ".join(_clean(x.get(k)) for k in ("title", "line", "summary", "category")), re.I) for w, _ in asked)]
        if not fit:
            what = " ".join(n for _, n in asked)
            x = held[0]
            return (f"FinLit's copy of {company}'s exchange filings and news (newest item {_words(newest)}) holds no {what} filing. FinLit reads "
                    f"exchange filings and news, not court records. Its newest legal or regulatory filing, of {_words(_day(x.get('date')))}: "
                    f"{_subject(x)}{_about_other(x)}.{_link(x)}")
        shown = fit[:SHOW]
    return _lead(company, shown[0]) + _earlier(shown, company)


def _lead(company: str, item: Dict[str, Any]) -> str:
    d = _day(item.get("date"))
    return f"On {_words(d)}, {_source(item, company)}: {_subject(item)}{_about_other(item)}.{_summary(item)}{_link(item)}"


def _summary(item: Dict[str, Any]) -> str:
    """The item's own summary, as held, when it says more than its title (still the company's or the publisher's words)."""
    summ, subj = _clean(item.get("summary")), _subject(item)
    if not summ or summ.lower() in subj.lower() or subj.lower() in summ.lower() or len(summ) > 300:
        return ""
    return f" It says: {summ}."


async def _rating(gw: Any, q: str, company: str, shown: List[Dict[str, Any]], until: float) -> str:
    """Rule 1: the rating and its direction only as the held text gives them; Yes only when the filing states what was asked (rule 2)."""
    top = shown[0]
    d = _words(_day(top.get("date")))
    held_text = " ".join(_clean(top.get(k)) for k in ("line", "title", "summary"))
    got = rating_of(held_text)
    quoted = ""
    if not got:
        body = await _filing_text(gw, top, until)
        got = rating_of(body)
        quoted = got["sentence"] if got else ""
    asked = next((name for name, rx in _ASKED_DIR if rx.search(q)), None)
    rest = _link(top).lstrip() + _earlier(shown, company)
    if not got:
        return (f"{company} filed a credit-rating update on {d}; the text FinLit holds doesn't give the rating or say whether it changed. " + rest)
    grade = got["rating"] if got["rating"].upper().startswith(got["agency"].upper()) else f"{got['agency']} {got['rating']}"
    said = grade + (f", a {got['action']}" if got["action"] else "")
    if asked and got["action"] == asked:
        head = f"Yes: on {d}, {company} said in an exchange filing that {got['agency']} {'downgraded' if asked == 'downgrade' else 'upgraded'} its rating, to {got['rating']}."
    elif asked:
        head = f"On {d}, {company} said in an exchange filing: {said}. The filing FinLit holds doesn't say the rating was {'downgraded' if asked == 'downgrade' else 'upgraded'}."
    else:
        head = f"On {d}, {company} said in an exchange filing: {said}."
    if quoted:
        head += f' The filing reads: "{quoted}"'
    return head + " " + rest


_LONG = {"ceo": r"ceo|chief executive(?: officer)?", "cfo": r"cfo|chief financial officer", "coo": r"coo|chief operating officer",
         "md": r"\bmd\b|managing director", "managing director": r"\bmd\b|managing director", "auditor": r"auditors?", "auditors": r"auditors?",
         "chairman": r"chair(?:man|person)", "chairperson": r"chair(?:man|person)"}


def _names_role(role: str, text: str) -> bool:
    return bool(re.search(r"\b(?:" + _LONG.get(role, re.escape(role)) + r")\b", text, re.I))


def _people(q: str, kind: str, company: str, shown: List[Dict[str, Any]]) -> str:
    """Rule 2: a resignation, an appointment and a retirement are three things; Yes only when the filing names the one asked. Rule: a why
    gets the reason only when the filing gives it."""
    asked_role = _ROLE.search(q)
    role = (asked_role.group(1).lower() if asked_role else ("auditor" if kind == "auditor" else ""))
    asked_what = next((name for name, rx in _ASKED_WHAT if rx.search(q)), None)
    if role:
        fit = [x for x in shown if _names_role(role, " ".join(_clean(x.get(k)) for k in ("title", "line", "summary")))]
        if not fit:
            shown_role = role.upper() if len(role) <= 3 else role
            return (f"FinLit's copy of {company}'s exchange filings holds no filing naming the {shown_role}. Its newest management or board "
                    f"filing, of {_words(_day(shown[0].get('date')))}: {_subject(shown[0])}{_about_other(shown[0])}.{_link(shown[0])}")
        shown = fit
    top = shown[0]
    text = " ".join(_clean(top.get(k)) for k in ("title", "line", "summary"))
    what = next((name for name, rx in _WHAT if rx.search(text)), None)
    d = _words(_day(top.get("date")))
    rest = _link(top).lstrip() + _earlier(shown, company)
    named_role = bool(role) and _names_role(role, text)
    if _YESNO.match(q) and asked_what and what == asked_what and (named_role or not role):
        head = f"Yes: on {d}, {company} filed {_a(what)} {what}: {_subject(top)}{_about_other(top)}."
    else:
        head = f"On {d}, {company} filed {_a(what) + ' ' + what if what else 'a management or board update'}: {_subject(top)}{_about_other(top)}."
        if asked_what and what and what != asked_what:
            head += f" That filing is {_a(what)} {what}, not {_a(asked_what)} {asked_what}."
        if role and not named_role:
            head += f" It doesn't name the {role.upper() if len(role) <= 3 else role}."
    if _WHY.search(q):
        r = _REASON.search(text)
        head += f' The reason, as filed: "{r.group(0).strip()}".' if r else " The filing FinLit holds doesn't give a reason."
    return head + " " + rest


def _a(word: Optional[str]) -> str:
    return "an" if word and word[0] in "aeiou" else "a"


def _results_date(company: str, held: List[Dict[str, Any]], today: date, newest: Optional[date], read: List[str]) -> str:
    ahead = sorted((x for x in held if (_day(x.get("date")) or date.min) >= today), key=lambda x: _day(x.get("date")) or date.max)
    if ahead:
        x = ahead[0]
        return f"{company}'s next results are listed for {_words(_day(x.get('date')))}, by the results calendar FinLit reads: {_clean(x.get('title'))}.{_link(x)}"
    if held:
        x = held[0]
        return (f"FinLit's results calendar holds no coming results date for {company}. The last one listed was {_words(_day(x.get('date')))} "
                f"(past): {_clean(x.get('title'))}.")
    return _absent(company, "results date", ["results calendar", *read], newest)


def _meeting(kind: str, company: str, held: List[Dict[str, Any]], today: date, newest: Optional[date], read: List[str]) -> str:
    """Rule 5: a date already past is told as past; no next date held is said. A meeting's own date is read from FinLit's line ("Board
    meeting on 12 Feb 2027"); else the filing's date is given as the day it was filed."""
    if not held:
        return _absent(company, NAME[kind], read, newest)
    x = held[0]
    line = _subject(x)
    m = re.search(r"\bon (\d{1,2} [A-Z][a-z]{2} \d{4})\b", line)
    when = None
    if m:
        try:
            when = datetime.strptime(m.group(1), "%d %b %Y").date()
        except ValueError:
            when = None
    filed = _words(_day(x.get("date")))
    if when and when >= today:
        return f"{company}'s {NAME[kind]} is on {_words(when)}, by its filing of {filed}: {line}.{_link(x)}"
    if when:
        return (f"FinLit holds no coming {NAME[kind]} date for {company}. The last one was {_words(when)} (past), by its filing of {filed}: "
                f"{line}.{_link(x)}")
    return (f"FinLit holds no {NAME[kind]} date it can read for {company}. Its newest {NAME[kind]} filing, of {filed}: {line}.{_link(x)}")


async def _name(gw: Any, symbol: str) -> str:
    """The company's name, from its newest held feed item (the feed's answer is cached); the symbol when none is held."""
    data, ok = await _read(gw, "/api/feed", {"symbol": symbol, "kind": "news,result,document", "limit": 1})
    return _company([x for x in (data or {}).get("items") or [] if isinstance(x, dict)], symbol) if ok else symbol


async def _action(gw: Any, q: str, symbol: str, today: date, company: str = "") -> Optional[Dict[str, Any]]:
    """Corporate actions (bonus, split, buyback, rights, dividends) from the company's held list; None when it holds none of the kind asked
    (the filings are read next)."""
    calls = [("get_company_section", {"symbol": symbol, "section": "events"})]
    data, ok = await _read(gw, f"/api/stocks/{symbol}/events", {})
    if not ok:
        return None
    want = _want_action(q)
    acts = [a for a in (data or {}).get("actions") or [] if isinstance(a, dict) and _day(a.get("date"))]
    fit = [a for a in acts if want and want in str(a.get("type") or "").lower()]
    if not fit:
        return None
    fit.sort(key=lambda a: _day(a.get("date")) or date.min, reverse=True)
    company = company or symbol
    lines = []
    for a in fit[:SHOW]:
        d = _day(a.get("date"))
        tense = "is" if d and d >= today else "was"
        what = _clean(a.get("title")) or _clean(a.get("detail")) or str(a.get("type") or "").replace("_", " ")
        extra = f", ratio {a['ratio']}" if a.get("ratio") else (f", ₹{a['amount']} a share" if a.get("amount") else "")
        lines.append(f"- {what}{extra}: ex-date {_words(d)} ({'coming' if tense == 'is' else 'past'}).")
    top = fit[0]
    d = _day(top.get("date"))
    head = (f"{company}'s latest {want} in FinLit's list of its corporate actions has its ex-date on {_words(d)}"
            f"{' (coming)' if d and d >= today else ' (past)'}.")
    return _reply(head + "\n" + "\n".join(lines), calls)


_ACTION_WORDS = {"bonus": r"\bbonus\b", "split": r"\bsplit\b|sub-?division", "buyback": r"buy-?back", "rights": r"rights issue",
                 "dividend": r"dividend"}


def _want_action(q: str) -> Optional[str]:
    for name, rx in _ACTION_WORDS.items():
        if re.search(rx, q, re.I):
            return name
    return None


_HOW = {"pledge": "a pledge", "pledge_release": "a release of a pledge", "invocation": "an invocation of a pledge", "gift": "a gift",
        "esop": "an ESOP allotment", "conversion": "a conversion of warrants", "allotment": "an allotment", "transfer": "a transfer",
        "purchase": "a purchase", "sale": "a sale"}


async def _insider(gw: Any, q: str, symbol: str, today: date, name: str = "") -> Dict[str, Any]:
    """Rule 8: person, category, buy or sell, value and date; pledges and gifts by their own names; no motive, no conclusion."""
    calls = [("get_insider_trades", {"symbol": symbol})]
    data, ok = await _read(gw, f"/api/insider/{symbol}", {"limit": 20})
    if not ok:
        return _reply(f"FinLit couldn't read {symbol}'s insider-trade filings just now; please ask again in a minute.", calls)
    rows = [r for r in (data or {}).get("rows") or [] if isinstance(r, dict)]
    company = _company(rows, name or symbol) if not name or name == symbol else name
    if re.search(r"\bpromoters?\b", q, re.I):
        rows = [r for r in rows if r.get("promoter") or "promoter" in str(r.get("category") or "").lower()] or []
    want = "sale" if re.search(r"\b(?:sold|sell\w*|offload\w*|bech\w*)\b", q, re.I) else "purchase" if re.search(r"\b(?:bought|buy\w*|kharid\w*)\b", q, re.I) else None
    since = _day((data or {}).get("since"))
    win = _window(q)
    if win:
        rows_in = [r for r in rows if (today - (_day(r.get("filed")) or date.min)).days < win[0]]
    else:
        rows_in = rows
    if not rows_in:
        scope = "promoter " if re.search(r"\bpromoters?\b", q, re.I) else ""
        head = (f"FinLit's copy of {company}'s insider-trade filings (Form C and SAST, read from {_words(since)}) holds no {scope}trade"
                f"{(' ' + win[1]) if win else ''}.")
        if win and rows:
            head += " The newest before that:\n" + _trade(rows[0])
        return _reply(head, calls)
    by = " by a promoter" if re.search(r"\bpromoters?\b", q, re.I) else ""
    if want:
        fit = [r for r in rows_in if _how(r) == want]
        if not fit:
            top = rows_in[0]
            head = (f"FinLit's copy of {company}'s insider-trade filings (read from {_words(since)}) holds no {want}{by}"
                    f"{(' ' + win[1]) if win else ''}. The newest insider filing{by}, of {_words(_day(top.get('filed')))}, is "
                    f"{_HOW.get(_how(top), 'a change in holding')}.")
            return _reply(head + "\n" + _trade(top), calls)
        top = fit[0]
        head = (f"{'Yes: ' if _YESNO.match(q) else ''}{company}'s newest {want}{by} in FinLit's copy of its insider-trade filings was filed on "
                f"{_words(_day(top.get('filed')))}.")
        newer = [r for r in rows_in if (_day(r.get("filed")) or date.min) > (_day(top.get("filed")) or date.min)]
        if newer:
            head += (f" A newer filing, of {_words(_day(newer[0].get('filed')))}, is {_HOW.get(_how(newer[0]), 'a change in holding')}"
                     f", not {_HOW[want]}.")
        return _reply(head + "\n" + "\n".join(_trade(r) for r in fit[:SHOW]), calls)
    shown = rows_in[:SHOW]
    top = shown[0]
    head = (f"{company}'s newest insider filing{by} in FinLit's copy, of {_words(_day(top.get('filed')))}, is "
            f"{_HOW.get(_how(top), 'a change in holding')}.")
    return _reply(head + "\n" + "\n".join(_trade(r) for r in shown), calls)


def _how(r: Dict[str, Any]) -> str:
    """The trade's own kind; a row without one is read from its direction (a sale or a purchase), never more."""
    how = str(r.get("how") or "")
    if how:
        return how
    d = str(r.get("direction") or "").lower()
    return "sale" if d in ("sell", "sold", "disposed", "sale") else "purchase" if d in ("buy", "bought", "acquired", "purchase") else ""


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
