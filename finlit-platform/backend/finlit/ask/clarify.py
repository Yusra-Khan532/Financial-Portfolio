"""Task #775 (FinLit AI plan D16): a clarifying question when the question is ambiguous, answered in one tap.

Until now FinLit AI never asked back: ask/companies.py picks companies conservatively (a wrong company would be worse than none), so "tata results"
named no company and the model searched, and "how did TCS do this year" was read one way without saying so. Now, before anything is counted or
any model runs, two kinds of doubt are asked back, each with one-tap choices that send the question again with the doubt removed:

  company  a business group's word that starts several listed companies' names ("tata results", "adani debt", "bajaj q2 profit") and no company
           named precisely, nor the page's own company meant: "Which Tata company?" with the group's largest companies (by market value) as
           choices. Not when the question is about the group itself ("tata group companies", "all adani stocks").
  period   a figure question with a period that can be read two ways and nothing more precise beside it: "this year" / "last year" (the financial
           year April to March, or the calendar year) and "recently" / "lately" (the latest quarter, the last 12 months, the last 3 years).

Only the member's first question of a chat is asked back (a follow-up has its context), never a test question, never a question the member already
answered a clarification for (`clarified`), and only on a plan with written answers. "Answer without choosing" sends the question as it was. A
clarification uses none of the month's questions and is counted per day as "clarify" (ask:served)."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway, ToolError
from . import companies

MAX_OPTIONS = 6
ACRONYMS = {"icici", "hdfc", "sbi", "lic", "idfc", "jsw", "itc", "l&t"}
SKIP_LABEL = "Answer without choosing"
_ABOUT_GROUP = re.compile(r"\b(?:group|groups|conglomerate|companies|stocks|shares|firms|family|all|every|each|list|listed\s+entities|empire)\b", re.I)

_FIGURES = re.compile(r"\b(?:revenue|sales|income|profit|profits|earnings|eps|margin|margins|ebitda|growth|grew|grow|return|returns|perform(?:ance|ed)?|"
                      r"results?|done|did|do|price|share\s+price|stock|dividend|cash\s*flow|debt|order\s+book|volume|volumes|nav)\b", re.I)
_THIS_YEAR = re.compile(r"\b(?:this|the\s+current|current)\s+year\b|\bso\s+far\s+this\s+year\b|\bytd\b|\byear\s+to\s+date\b", re.I)
_LAST_YEAR = re.compile(r"\b(?:last|previous|past)\s+year\b", re.I)
_RECENT = re.compile(r"\b(?:recently|lately|of\s+late|these\s+days|in\s+recent\s+times|recent\s+(?:months|period|times))\b", re.I)
_EXACT = re.compile(r"\b(?:fy\s?'?\d{2,4}|cy\s?\d{2,4}|(?:19|20)\d{2}|q[1-4]|h[12]|quarter|quarters|month|months|week|weeks|"
                    r"\d+\s*(?:years?|yrs?|months?|days?)|january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|financial\s+year|fiscal|calendar\s+year|decade|ttm|trailing)\b", re.I)


def fy_of(day: date) -> int:
    """The financial year a day is in, by its closing year: 18 Dec 2026 is in FY27 (April 2026 to March 2027)."""
    return day.year + 1 if day.month >= 4 else day.year


def _fy(y: int) -> str:
    return f"FY{y % 100:02d}"


def _swap(question: str, rx: "re.Pattern[str]", words: str) -> str:
    out, n = rx.subn(words, question, count=1)
    return out if n else f"{question.rstrip(' ?.!')} ({words})"


def period(question: str, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The period choices for a figure question whose period reads two ways; None when the period is clear (or there is none)."""
    q = question or ""
    if not _FIGURES.search(q) or _EXACT.search(q):
        return None
    d = today or datetime.now().date()
    fy = fy_of(d)
    month = d.strftime("%B")
    if _THIS_YEAR.search(q):
        opts = [(f"Financial year so far ({_fy(fy)}, April {fy - 1} to {month})", f"in {_fy(fy)} so far (April {fy - 1} to now)"),
                (f"Calendar year so far ({d.year}, January to {month})", f"in calendar year {d.year} so far (January {d.year} to now)"),
                ("The last 12 months", "over the last 12 months")]
        rx = _THIS_YEAR
    elif _LAST_YEAR.search(q):
        opts = [(f"Last financial year ({_fy(fy - 1)}, April {fy - 2} to March {fy - 1})", f"in {_fy(fy - 1)} (April {fy - 2} to March {fy - 1})"),
                (f"Calendar year {d.year - 1}", f"in calendar year {d.year - 1}"),
                ("The last 12 months", "over the last 12 months")]
        rx = _LAST_YEAR
    elif _RECENT.search(q):
        opts = [("The latest quarter", "in the latest quarter, against the same quarter a year earlier"), ("The last 12 months", "over the last 12 months"),
                ("The last 3 years", "over the last 3 years")]
        rx = _RECENT
    else:
        return None
    return {"question": "Which period do you mean?", "kind": "period",
            "options": [{"label": label, "ask": _swap(q, rx, words)[:1000]} for label, words in opts],
            "skip": {"label": SKIP_LABEL, "ask": q}}


async def _ranked(pool, symbols: List[str]) -> List[Tuple[str, str]]:
    """(symbol, name) largest market value first, the legal ending dropped; the order of `symbols` when the values cannot be read."""
    from .actions import short_name
    rows: List[Any] = []
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT c.symbol, c.name, (SELECT s.market_cap FROM scores s WHERE s.symbol = c.symbol ORDER BY s.updated_at DESC LIMIT 1) AS mc "
                                    "FROM companies c WHERE c.symbol = ANY($1::text[])", symbols)
    except Exception:
        rows = []
    by = {r["symbol"]: (short_name(r["name"] or r["symbol"]), float(r["mc"]) if r["mc"] is not None else -1.0) for r in rows}
    ordered = sorted(symbols, key=lambda s: (-(by.get(s, ("", -1.0))[1]), symbols.index(s)))
    return [(s, by.get(s, (s, 0))[0]) for s in ordered]


async def company_options(gw: Gateway, pool, text: str, question: str, skip_symbol: Optional[str] = None,
                          with_skip: bool = False) -> Optional[Dict[str, Any]]:
    """"Which Tata company?" when `text` names a business group and no company; None otherwise."""
    try:
        names, _ = await companies.load(gw)
    except ToolError:
        return None
    word = companies.group_word(text, names, skip=skip_symbol)
    if not word or _ABOUT_GROUP.search(question or ""):
        return None
    syms: List[str] = []
    for key, sym, loose in names:
        if not loose and key.split()[:1] == [word] and sym not in syms:
            syms.append(sym)
    if len(syms) < 2:
        return None
    picks = (await _ranked(pool, syms))[:MAX_OPTIONS]
    from .actions import _options_for
    title = word.upper() if word in ACRONYMS else word.title()
    return {"question": f"Which {title} company do you mean?", "kind": "company", "text": f"Several listed companies are called {title}. Which one do you mean?",
            "options": _options_for(question, word, [(s, n) for s, n in picks]),
            "skip": {"label": SKIP_LABEL, "ask": question} if with_skip else None}


def worth_a_look(question: str, today: Optional[date] = None) -> bool:
    """Without any lookup: could the question need asking back at all (a business group's word, or a period that reads two ways)? Every other
    question goes on at once, with no wait (most questions)."""
    words = set(companies.norm(question).split())
    return bool(words & companies.GROUPS) or period(question, today) is not None


async def ask_back(gw: Gateway, pool, question: str, page_symbol: Optional[str], today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The one clarification a first question needs, or None (answered exactly as before). The company comes first: with it settled, the
    period is asked on the next question only if it is still unclear."""
    if not worth_a_look(question, today):
        return None
    try:
        named = await companies.named_in(gw, question, 1)
    except Exception:
        named = []
    if not named and not (page_symbol and companies.points_at_page(question, strong_only=True)):
        c = await company_options(gw, pool, question, question, skip_symbol=page_symbol, with_skip=True)
        if c:
            return c
    from . import explainswitch
    if explainswitch.on() and not explainswitch.company_question():   # #2900 B5: "How has the cement sector performed lately?" is "How
        from .ladder import doing_plain                             # is the cement sector doing?": no period is asked back
        if doing_plain(question) != question:
            return None
    p = period(question, today)
    if p and explainswitch.on() and (_THIS_YEAR.search(question or "") or _LAST_YEAR.search(question or "")):
        return None                                                 # the coordinator (27 Dec 2026): "this year" / "last year" name the period
    if p:
        p["text"] = "Which period do you mean? " + ("The financial year runs April to March." if "year" in question.lower() else
                                                    "Pick one and FinLit AI answers for it.")
    return p


# COM-31 (h2h run 6, the coordinator 23 Dec 2026): "Have FIIs or mutual funds been buying or selling this stock?" asked with no company named and
# from no company's page points at a company it never names; FinLit's own path answered with Learn lines about flows in general (a guess). It now
# asks which one, in one short line, without a model and without counting a question: the member names it or asks from the company's page.
_UNANCHORED = re.compile(r"\b(?:this|that|these|those)\s+(?:(?:two|three|four|both)\s+)?(company|companies|stock|stocks|share|shares|scheme|schemes|fund|funds|bank|insurer|ipo)\b",
                         re.I)
_UNANCHORED_MAIN = re.compile(r"\b(?:this|that|these|those)\s+(company|companies|stock|stocks|share|shares|scheme|schemes|fund|funds|bank|insurer|ipo)\b",
                              re.I)       # main's rule, as members have it with the explained answers off
_WHICH = {"company": "company", "companies": "companies", "stock": "company", "stocks": "companies", "share": "company", "shares": "companies",
          "scheme": "fund", "schemes": "funds", "fund": "fund", "funds": "funds", "bank": "bank", "insurer": "insurer", "ipo": "IPO"}
_WHERE = {"ETF": ("the ETF's page", "/etfs"), "fund": ("the fund's page", "/funds"), "funds": ("the funds' pages", "/funds"), "IPO": ("the IPO's page", "/ipo")}


# MFD-17 (the coordinator, 27 Dec 2026): "Is there an exit load, and when does it end?" asks of one fund it never names; a fund's own terms are
# set fund by fund, so it is asked back which fund, with what the term means from the Glossary.
_FUND_TERM = re.compile(r"\b(?:is there|does it (?:have|charge)|do they charge|what is the|how much is the)\s{1,3}(?:an?\s{1,3}|the\s{1,3})?"
                        r"(exit load|entry load|lock-in(?: period)?|expense ratio|minimum (?:sip|investment))\b(?!\s{1,3}(?:on|for|of|in)\s)", re.I)


# The coordinator's A1 (27 Dec 2026, 12:33): "the company's", "the bank's", "the fund's", "the stock", "the IPO", "the deal" point at one the
# question never names just as "this company" does (COM-10, BNK-08, MFD-11, DEA-08 ...): asked which one, never "not held". "A company's",
# "a listed company", "a bank" are general (DEA-19, REG-07, BNK-11) and never match; nor do "the stock market", "the share of", "the central bank".
_THE_ONE = re.compile(r"(?<!\bif\s)(?<!\bwhen\s)(?<!\bonce\s)\b(?:the|this|that)\s(company|bank|fund|stock|ETF|IPO|deal|merger|buyback|scheme|insurer)(?:'s|\u2019s)?\b"
                      r"(?!\s(?:market|markets|exchange|exchanges|industry|industries|sector|rate|index|indices|house|houses|universe)\b)")
_THIS_KIND = re.compile(r"\bthis\s(?:[a-z]{3,12}\s(?:or\s)?){1,3}(ETF|fund)\b")     # ETF-12: "this sector or thematic ETF"
# One company's own items asked with no company named and no name at all in the question (COM-19, 26, 27, 28, 29, 32, 37, 38, 44)
_ONE_ITEM = re.compile(r"\bthe\s(CEO|auditor|contingent liabilities|dividend yield|next results|record date|latest annual report|last earnings call)\b"
                       r"(?!\s(?:of\s(?:a|an|any|every)|season|seasons)\b)"
                       r"|^\s{0,3}(?:have|did)\s(insiders|promoters)\b|^\s{0,3}are there (?:any\s)?(related-party transactions)\b"
                       r"|\bwhat (?:did|does|do) (?:the\s)?(management) say\b", re.I)
_NAME = re.compile(r"(?<!^)(?<![.?!]\s)\b[A-Z][a-z]{2,}")      # a capitalised word past the first: a name the question gives
_DEFINES = re.compile(r"^\s{0,3}(?:what is|what are|how does|how do)\s(?!the\b)|\bwhy (?:does|do) (?:it|this|they) matter\b|"
                      r"^\s{0,3}how does the \w+ work\b", re.I)
_WHICH_OF = {"company": "company", "bank": "bank", "fund": "fund", "stock": "stock", "etf": "ETF", "ipo": "IPO", "deal": "deal",
             "merger": "deal", "buyback": "buyback", "scheme": "fund", "insurer": "insurer"}


# The coordinator (28 Dec 2026, #2873 review, point 1): a pointed word asks back only when it is the HEAD of its phrase: the end, a mark, a
# verb, or 's and that one's own measure follow it ("the company's ROCE", "this stock?", "the IPO priced high"). A noun of its own after it
# makes it a modifier of a general thing ("the IPO process", "the stock split ratio", "the fund manager", "the scheme of arrangement", "the
# bank nifty"), never asked back; nor a role, rule or definition question, nor a "my/I" situation, nor "the deal with/between", nor "the
# merger of <names>".
_VERB = (r"is|are|was|were|has|have|had|does|do|did|will|would|can|could|should|may|might|must|shall|be|been|being|"
         r"pays|paid|works?|worked|reports?|trades?|gets?|got|makes?|made|raises?|plans?|says?|said|stands?|holds?|held|earns?|owns?|lists?|offers?|"
         r"rose|rise|rises|fell|fall|falls|grew|grow|grows|goes|go|went|charges?|invests?|buys?|bought|sells?|sold|gives?|gave|compares?|"
         r"looks?|performs?|delivers?|needs?|stacks?|beat|beats|won|wins?|lost|loses?|did|doing|done|gone|seen|given|taken|risen|fallen|grown|now|today|currently|recently|so|this|last|over|since|versus|vs")
_JUDGED = r"good|bad|worth|safe|risky|right|better|best|worse|worst|ok|okay|reliable|cheap|expensive|overvalued|undervalued|strong|weak"   # #2900 k
_HEAD_AFTER = re.compile(rf"(?:\s{{0,3}}(?:$|[?.!,;:()\u2014-])|(?:'s|\u2019s)\b|\s(?:{_VERB}|{_JUDGED})\b|\s[a-z]{{2,20}}(?:ed|ing)\b)", re.I)
_GENERAL_ASK = re.compile(r"\brole\b|\brules?\b|\bwho regulates\b|\bwhat does the \w+ \w+ do\b|\b(?:my|I|me|mine)\b(?!\.)|"
                          r"\bthe deal (?:with|between)\b|\bthe merger of [A-Z]|\bthe fund that suits\b")


_PREP = re.compile(r"\s(?:in|on|at|for|from|to|with|over|during|against|than|since|after|before|by|across)\b", re.I)


def _is_head(question: str, end: int, this: bool = False) -> bool:
    """Whether the pointed word ending at `end` is the head of its phrase (see above); after "this/that" a place or time may follow too
    ("this stock in the past"), never "of". Pure: tested."""
    if this and _PREP.match(question, end):
        return True
    if re.search(r"(?:'s|\u2019s|s'|s\u2019)$", question[:end + 1] if question[end:end + 1] in ("'", "\u2019") else question[:end]):
        return True                                   # a possessive: the one's own measure follows
    return bool(_HEAD_AFTER.match(question, end))


def unanchored(question: str, named: List[str], symbol: Optional[str]) -> Optional[str]:
    """The words that point at a company, fund or IPO ("this stock") when the question names none and was asked from no company's page, else None.
    A follow-up is not asked (its chat names the company). Pure: tested."""
    if named or symbol:
        return None
    q = question or ""
    from . import explainswitch
    if not explainswitch.on():
        # the coordinator's ruling (28 Dec 2026): with the explained answers off, main's question back stands as it is; the new pointed words
        # ask back only where main asked nothing (kind 1, the clarify)
        old = _UNANCHORED_MAIN.search(q)
        if old:
            return old.group(0)
    if _GENERAL_ASK.search(q):                        # a role, rule or definition, a "my/I" situation, "the deal with", "the merger of <names>"
        return None
    m = next((x for x in _UNANCHORED.finditer(q) if _is_head(q, x.end(), this=True)), None)
    if m:
        return m.group(0)
    t = next((x for rx in (_THE_ONE, _THIS_KIND) for x in rx.finditer(q) if _is_head(q, x.end())), None)
    if t:
        return t.group(0)
    i = next((x for x in _ONE_ITEM.finditer(q) if not x.group(0).lower().startswith("the ") or _is_head(q, x.end())), None)
    if i and not _NAME.search(q):
        g = next(x for x in i.groups() if x)
        return f"the {g}" if i.group(0).lower().startswith("the ") else g     # whose CEO, auditor, results: one company's, never named
    f = _FUND_TERM.search(question or "")
    if f and re.match(r"^\s{0,3}(?:is there|does it|do they)\b", question or "", re.I):
        return f.group(1).lower()                         # a fund's own term asked of a fund the question never names
    return None


def _words(text: str) -> str:
    import html
    return " ".join(re.findall(r"[a-z0-9]+", html.unescape(str(text or "")).lower()))


async def a_page_asks_it(pool: Any, question: str) -> bool:
    """Whether a Learn page's FAQ asks this very question, word for word (case and punctuation aside). Run 7 (COM-39): "How does the buyback
    work, and what is the acceptance ratio likely to be?" was asked "Which buyback do you mean?", while B93's FAQ answers that question as
    asked. A question a page answers as asked is never asked back. Never raises."""
    asked = _words(question)
    if not asked or pool is None:
        return False
    try:
        from .ladder import branch_rules, equal_row
        if branch_rules() and equal_row(question):
            return True                    # explained answers on: a row asked under everyday equal words (#2900, 29 Dec, 12:15 IST)
        from .cards import library
        async with pool.acquire() as conn:
            lib = await library(conn)
        return any(_words(p.question) == asked for p in lib.pairs)
    except Exception:  # noqa: BLE001
        return False


def which_one(phrase: str, question: str = "") -> Dict[str, Any]:
    """The short question back for an unanchored question, with the page to ask from. With a definition part asked ("What is merger arbitrage,
    and ...", "..., and why does it matter?"), the Glossary's meaning leads (the coordinator, 27 Dec 2026: DEA-14, BNK-08). Pure: tested."""
    from . import explainswitch
    if not explainswitch.on():
        return _which_one(phrase)                  # main's question back, with the explained answers off
    meaning = None
    first = re.split(r",\s{0,2}(?:and|but)\s", question or "", maxsplit=1)[0]
    own = bool(phrase) and phrase.lower() in first.lower() and not re.search(r"\bwhy (?:does|do) (?:it|this|they) matter\b", question or "", re.I)
    if question and _DEFINES.search(question) and not own:      # MFD-16: "What is this fund's expense ratio": a figure of the fund, not a meaning
        try:
            from .nearest import have_opener
            meaning = have_opener(question)
        except Exception:  # noqa: BLE001
            meaning = None
    got = _which_one(phrase)
    if meaning:
        got = {**got, "text": meaning + "\n\n" + got["text"]}
    elif own and question and _DEFINES.search(question):       # the definition rule: the question back leads, the meaning follows it
        try:
            from .nearest import have_opener
            after = have_opener(question)
        except Exception:  # noqa: BLE001
            after = None
        if after:
            got = {**got, "text": got["text"] + "\n\n" + after}
    return got


def _which_one(phrase: str) -> Dict[str, Any]:
    if _FUND_TERM.search(f"is there an {phrase}"):     # a fund's own term: which fund, then what the term means (the Glossary's words)
        text = (f"Which fund do you mean? Each fund sets its own {phrase}, and the question names none. Name the fund, or ask it from the fund's "
                f"page on FinLit, and FinLit AI will answer from its data.")
        try:
            from .nearest import have_opener
            meaning = have_opener(f"What is an {phrase}?")
        except Exception:  # noqa: BLE001
            meaning = None
        return {"text": text + ("\n\n" + meaning if meaning else ""), "pages": [{"to": "/funds", "label": "Find it on FinLit"}]}
    last = re.sub(r"(?:'s|\u2019s)$", "", phrase.split()[-1]).lower()
    noun = _WHICH.get(last) or _WHICH_OF.get(last, "company")
    where, to = _WHERE.get(noun, ("the company's page" if not noun.endswith("s") else "the companies' pages", "/screener"))
    text = (f"Which {noun} do you mean? The question says \"{phrase}\" but names none, and it was not asked from {where}. Name the {noun} in the question, or ask it "
            f"from {where} on FinLit, and FinLit AI will answer from its data.")
    return {"text": text, "pages": [{"to": to, "label": "Find it on FinLit"}]}
