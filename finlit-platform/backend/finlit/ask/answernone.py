"""What a company question gets when FinLit does not hold its answer (ANSWER-PRESENTATION.md; the company run of 28 Dec 2026): "FinLit doesn't hold
X.", with X named, what that measure means from FinLit's Glossary, where companies publish it, and the company's own page. "Couldn't read X just
now" only when a read of that very thing failed. No other figure of the company stands in for the one asked, and the reader's question is never
quoted back. It takes the place of a FinLit-data reply only (answersend.with_doc), never of a written answer. Pure: tests/test_answer_none.py."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Tuple

from . import answerconcept
from . import answerdoc as D
from . import answerfill as F
from .answerholders import _finish

# the old texts this replaces: they quote the question's words back, or show figures nobody asked for
_OLD = re.compile(r"didn't find a figure that answers|does not hold a figure that answers this directly|nothing is guessed|\A(?:Written answers from FinLit AI [^\n]*\n+)?FinLit doesn't hold an answer to this question\.|hasn't checked that claim: this answer can't check", re.I)


class Subject(NamedTuple):
    asks: "re.Pattern[str]"
    what: str                                              # {x}: the company's name, {xs}: its possessive
    then: str                                              # what follows from it, "" for nothing
    where: str                                             # where it is published
    term: str                                              # the Glossary's entry, "" for none
    reads: str                                             # the reads it stands on: a failure of one of them is "couldn't read"; "" only for what FinLit holds nowhere
    page: str                                              # the part of the company's page
    shown: bool                                            # whether the company's page shows it where it is held


def _s(asks: str, what: str, then: str = "", where: str = "", term: str = "", reads: str = "", page: str = "", shown: bool = True) -> Subject:
    return Subject(re.compile(asks, re.I), what, then, where, term, reads, page, shown)


# `reads` of a name an answer may not read (options, which no answer shows; emissions; share): FinLit holds the thing for some companies (the option chain of the F&O stocks;
# kpireg/esg.py's Scope 1 and 2; a share its Learn reports or a call state), so "doesn't hold" is never said of it before it is looked for
# the more exact first: "implied volatility of options" before volatility, a fund's holding before the owners
SUBJECTS: Tuple[Subject, ...] = (
    _s(r"\bimplied volatility\b", "the implied volatility of {xs} options", "", "Exchanges and brokers show it beside each option's price.", "implied volatility", r"^options$", shown=False),
    _s(r"\bput-?call\b|\bopen interest\b|\boptions? (?:chain|pric\w+|market|premiums?)\b|\bfutures price", "option and futures prices for {x}", "", "The exchange publishes them for every contract.", "", r"^options$", shown=False),
    _s(r"\b(?:beat|miss(?:ed)?|met)\b.{0,20}\b(?:estimates?|expectations?|street)\b|\bearnings surprises?\b", "analysts' estimates for {x}",
       "So it can't say whether its results came in above or below them.", "Estimates are gathered by brokers and data firms; a company doesn't file them."),
    _s(r"\bconsensus\b|\bestimates?\b|\btarget prices?\b|\bprice targets?\b|\banalysts?\b", "analysts' estimates or ratings for {x}", "", "Brokers and data firms gather them; a company doesn't file them."),
    _s(r"\b(?:carbon|greenhouse|ghg|co2)\b|\bemissions?\b|\bscope (?:1|2|3|one|two|three)\b", "{xs} carbon emissions", "So it can't say whether they are falling.",
       "Large listed companies print them in the sustainability part of the annual report (the BRSR).", "", r"^emissions$", shown=False),
    _s(r"\bpledg\w+\b.*|\bpromoters?\b.{0,20}\b(?:hold\w*|stake|share\w*)\b", "{xs} promoter holding and pledge", "", "The company files both with the exchange each quarter, in its shareholding pattern.", "promoter pledge", r"/ownership", "#ownership"),
    _s(r"\bwhich (?:mutual )?funds\b|\bfunds? (?:that )?(?:hold|own)s?\b", "which mutual funds hold {x}", "", "Each fund house lists what its schemes hold every month.", "", r"^funds$", "#ownership"),
    _s(r"\b(?:fiis?|fpis?|diis?|foreign (?:investors?|institutions?)|mutual funds?|institutions?)\b", "what foreign investors and mutual funds have done with {xs} shares", "",
       "The company's shareholding pattern, filed each quarter, gives what each group holds.", "", r"/ownership", "#ownership"),
    _s(r"\bbeta\b|\bvolatil\w+\b|\b52[- ]week\b", "{xs} beta and 52-week range", "", "Both are worked out from the share's daily prices.", "beta", r"/stats|prism", "#price"),
    _s(r"\bcasa\b", "{xs} CASA ratio", "", "A bank prints it in its results presentation each quarter.", "CASA ratio", r"^kpi(?::casa)?$", ""),
    _s(r"\bcrar\b|\bcet ?1\b|\bcapital adequacy\b|\btier (?:1|one)\b", "{xs} capital ratios (CRAR and CET1)", "So it can't say how far they stand above the minimum.", "A bank prints them in its quarterly results, under the Basel III notes.",
       "CET1", r"^kpi(?::(?:crar|cet1))?$", ""),
    _s(r"\bcredit costs?\b", "{xs} credit cost", "", "A bank gives it in its results presentation or on its results call.", "", r"^kpi(?::credit_cost)?$", ""),
    _s(r"\brecord date\b|\bnext results\b|\bresults date\b", "{xs} next results date or record date", "", "The company files both with the exchange before the day.", "record date", r"documents|filings|/events", "#filings"),
    _s(r"\binsiders?\b", "trades by {xs} insiders", "", "Insiders report their trades to the exchange, which publishes them.", "", r"/insider", "#ownership"),
    _s(r"\bcontingent liabilit\w*\b|\blitigation\b", "{xs} contingent liabilities", "", "They are in a note to the accounts in the annual report.", "contingent liabilities", r"documents", "#filings"),
    _s(r"\brelated[- ]part(?:y|ies)\b", "{xs} related-party transactions", "", "They are in a note to the accounts in the annual report.", "", r"documents", "#filings"),
    _s(r"\bauditors?\b|\baudit (?:opinion|report)\b", "the auditor's report on {x}", "", "It is printed in the annual report, before the accounts.", "", r"documents", "#filings"),
    _s(r"\b(?:per|a) (?:metric )?ton(?:ne)?s?\b|\breali[sz]ations?\b", "{xs} figures for each tonne sold", "", "Some makers give them in their results presentation.", "", r"^kpi(?::(?:realisation|cost_per_tonne|ebitda_per_tonne))?$"),
    _s(r"\bmarket share\b", "{xs} market share", "", "It needs the whole market's figures, unlisted companies' included.", "", r"^share$", shown=False),
    _s(r"\brsi\b|\brelative strength index\b", "{xs} RSI", "", "It is worked out from the share's daily prices.", "RSI", r"/price-1Y", "#price"),
)


def said_so(text: str) -> bool:
    """Whether a FinLit-data reply is one of the old texts that name no subject and may show figures nobody asked for, or says only that one thing is
    not held (what the word means and FinLit's pages may follow): the document then says it, with where it is published. A reply with any figure or
    line of its own is never replaced."""
    return bool(_OLD.search(text or "")) or _only_not_held(text or "")


_LACKS = re.compile(r"FinLit doesn't hold [^.\n]{3,120}\.(?: The nearest figures FinLit has are on these pages\.)?")
_AROUND = re.compile(r"Written answers from FinLit AI |\d\. What it means$|- [^\n]*\(FinLit Glossary: [^\n]*\)$|The nearest figures FinLit has are on these pages[:.]$|- [^\n:]{1,80}: finlitventures\.com/\S+$|"
                     r"Ask about one company, one figure or one period, and FinLit answers from the figures it holds\.$")


def _only_not_held(text: str) -> bool:
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    rest = [x for x in lines if not _AROUND.match(x)]
    return len(rest) == 1 and bool(_LACKS.fullmatch(rest[0]))


def subject(question: str) -> Optional[Subject]:
    return next((s for s in SUBJECTS if s.asks.search(question or "")), None)


def _means(term: str, doc: Any) -> Optional[Dict[str, Any]]:
    """The Glossary's meaning of the measure and why it is read, in its own words."""
    made = answerconcept.about(f"What is {term}?") if term else None
    if not made:
        return None
    b = {x["kind"]: x for x in made["blocks"]}
    src = b["sources"]["items"][0]
    text = " ".join(D.said(b[k].get("text"), made["cells"]) for k in ("verdict", "definition") if k in b)
    return {"kind": "howtoread", "title": "What it means", "text": text, "source": doc.source(src["name"], link=src["link"])} if text and not re.search(r"\d(?!0?[-–]week)", re.sub(r"\b(?:CET|[Tt]ier) ?1\b", "", text)) else None


def nothing(sym: str, name: str, question: str, reads: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """The document. `reads`: what became of each read while the answer was made (answersend.READS). "Doesn't hold" stands where FinLit has no
    such figure at all, or looked and found none; "couldn't read" where the read of it broke; else only that this answer doesn't have it."""
    from ..calendars import today_ist
    s, doc = subject(question), F._Doc(sym)
    xs = F.whose(name)
    page = doc.source(f"FinLit company page, {name}", link=f"/stocks/{sym}{s.page if s else ''}")
    looked = {v for k, v in (reads or {}).items() if s and s.reads and re.search(s.reads, k)}
    broke = "broke" in looked
    if s is None:
        verdict = f"FinLit's data on {name} doesn't answer this question."
    else:
        what = s.what.replace("{xs}", xs).replace("{x}", name)
        verdict = f"FinLit couldn't read {what} just now. Please ask again in a few minutes." if broke else \
            f"FinLit doesn't hold {what}." + (f" {s.then}" if s.then else "") if not s.reads or looked == {"none"} else f"This answer doesn't have {what}." + (" Its page on FinLit shows what is held." if s.shown else "")
    where = s.where if s and not broke else ""
    blocks: List[Optional[Dict[str, Any]]] = [_means(s.term, doc) if s else None,
                                              {"kind": "nothold", "text": f"{where} {xs} page on FinLit has its results, ratios, owners and filings.".strip(), "source": page}]
    return _finish("figure", sym, name, doc, verdict, f"As FinLit's data on {name} stood on {D.day(today_ist().isoformat())}.", blocks,
                   (f"How were {xs} latest results?", f"How has {name} changed over the last five years?", f"Who owns {name}?"))


BEAT = SUBJECTS[2].asks                                    # "did it beat or miss estimates"
_GUIDED = re.compile(r"\bguid(?:ance|ed|es)\b", re.I)


def asks_estimates(question: str) -> bool:
    """A question on analysts' estimates or ratings of a company: the fixed reply's own rule (ask/nodata.py), or whether results beat them. Pure."""
    from .nodata import MACRO, asks_estimates as asked
    return asked(question) or bool(BEAT.search(question or "") and not MACRO.search(question or ""))


def estimates(who: Mapping[str, Any], question: str) -> Optional[Dict[str, Any]]:
    """Analysts' estimates are not held, in one line; then what is: the newest quarter against a year earlier, and the company's own guidance where a
    FinLit report the member may read gives it. None without the quarter, so the plain reply answers."""
    from . import companywords as W
    from .answercompare import _Side
    name, short, doc = who["name"], who.get("short") or who["name"], F._Doc(who["symbol"])
    side = _Side(doc, "q", dict(who), None)
    if side.q is None:
        return None
    side.open()
    x = side.x
    top, label = ("rev", "Sales") if x.kind == "company" else ("nii", "Income from lending")
    if x.v("np") is None or x.v(top) is None:
        return None
    rows = [{"good": "none", "cells": {"name": {"text": t}, "now": side.cell(k), "chg": side.chg(k)}} for k, t in ((top, label), ("np", "Net profit"))]
    beat = bool(BEAT.search(question or ""))
    p = side.pct("np")
    made = f"net profit {F._moved(p)} {side.by('np')} to {side.ref('np')}" if p is not None and p else f"it {'made a net profit' if (x.v('np') or 0) > 0 else 'made a net loss'} of {side.words(x.size('np'))}"
    verdict = f"FinLit doesn't hold analysts' estimates for {name}, so it can't say whether its results beat them." if beat else f"FinLit doesn't hold analysts' estimates or ratings for {name}."
    if beat:
        verdict += f" {'Against a year earlier' if p is not None and p else 'For the quarter'}, {made} in the {x.period('now')} quarter."
    side.close()
    words = who.get("words") or {}
    told = next((line for n, s in enumerate(s for s in words.get("said") or [] if _GUIDED.search(s["text"])) for line in [W.carried(doc, s, f"g{n}.")] if line), "")
    items = [{**D.claimed(told, doc.cells, f"What {short} itself expects"), "about": "report"}] if told else []
    items.append({"claim": "Estimates come from brokers and data firms.", "meaning": "A company doesn't file them, so FinLit has none to show."})
    if who.get("claims"):                                  # only where the promise tracker holds this company's (GET /api/stocks/<symbol>/promises)
        items.append({"claim": "What management promised on its calls is on its page.", "meaning": "The promise tracker sets each promise FinLit has read beside what the company reported next."})
    instead = {"kind": "points", "title": "What to use in their place", "items": items} if len(items) > 1 else \
        {"kind": "howtoread", "title": "Where estimates come from", "text": "Brokers and data firms make them. A company doesn't file them, so FinLit has none to show."}
    return _finish("figure", who["symbol"], name, doc, verdict, f"{name}, quarter ended {D.day(side.q['ends'][side.q['i']])}, against a year earlier; {x.basis or side.q['basis']}.",
                   [{"kind": "table", "title": "What FinLit holds: the newest quarter", "columns": [{"key": "name", "label": "Line", "type": "text", "priority": 1}, {"key": "now", "label": x.period("now"), "type": "money", "priority": 1},
                                                                                                    {"key": "chg", "label": "Change on the year", "type": "percent", "priority": 1}], "rows": rows},
                    instead],
                   (f"What went well and what did not in {F.whose(short)} latest results?", f"What did {F.whose(short)} management say about the coming quarters?", f"How has {short} changed over the last five years?"))


# how FinLit's fixed replies open before a list: a card's heading, the intro of a reply made without a writer. Each names FinLit as where it is from,
# or the filing or the quarters it was worked out from
_OPENS = re.compile(r"\A((?:Written answers from FinLit AI [^\n]*\n+)?(?![-|])[^\n]*(?:FinLit|shareholding pattern|over those quarters)[^\n]*?):[ \t]*(?=\n)")


_WHY_MOVED = re.compile(r"\bwhy (?:did|is|has|are|were|was)\b.{0,60}\b(?:stock|shares?|share price)\b.{0,40}?\b(?:fall\w*|fell|drop\w*|crash\w*|down|slip\w*|rise|rising|rose|jump\w*|up|surg\w*|gain\w*|mov\w*)\b", re.I)
_CARD = "Here is what FinLit's own data shows on this"


def unexplained(text: str, question: str) -> str:
    """The data card shown for "why did the stock fall today?" says first that the reason for the move is not held; any other text as it is."""
    if not (text or "").startswith(_CARD) or not _WHY_MOVED.search(question or ""):
        return text
    return "FinLit doesn't hold a reason for this move in the share price. " + text


def opened(text: str) -> str:
    """A fixed reply whose first line leads into a list with a colon, that line ended as a sentence: line one is read by itself (the coordinator, 28
    Dec 2026). Any other text as it is."""
    return _OPENS.sub(r"\1.", text or "")
