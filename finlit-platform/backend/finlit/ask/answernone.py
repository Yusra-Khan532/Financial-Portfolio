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
_OLD = re.compile(r"didn't find a figure that answers|does not hold a figure that answers this directly|nothing is guessed|hasn't checked that claim: this answer can't check", re.I)


class Subject(NamedTuple):
    asks: "re.Pattern[str]"
    what: str                                              # {x}: the company's name, {xs}: its possessive
    then: str                                              # what follows from it, "" for nothing
    where: str                                             # where it is published
    term: str                                              # the Glossary's entry, "" for none
    reads: str                                             # the reads it stands on: a failure of one of them is "couldn't read"
    page: str                                              # the part of the company's page


def _s(asks: str, what: str, then: str = "", where: str = "", term: str = "", reads: str = "", page: str = "") -> Subject:
    return Subject(re.compile(asks, re.I), what, then, where, term, reads, page)


# the more exact first: "implied volatility of options" before volatility, a fund's holding before the owners
SUBJECTS: Tuple[Subject, ...] = (
    _s(r"\bimplied volatility\b", "the implied volatility of {xs} options", "", "Exchanges and brokers show it beside each option's price.", "implied volatility"),
    _s(r"\bput-?call\b|\bopen interest\b|\boptions? (?:chain|pric\w+|market|premiums?)\b|\bfutures price", "option and futures prices for {x}", "", "The exchange publishes them for every contract."),
    _s(r"\b(?:beat|miss(?:ed)?|met)\b.{0,20}\b(?:estimates?|expectations?|street)\b|\bearnings surprises?\b", "analysts' estimates for {x}",
       "So it can't say whether its results came in above or below them.", "Estimates are gathered by brokers and data firms; a company doesn't file them."),
    _s(r"\bconsensus\b|\bestimates?\b|\btarget prices?\b|\bprice targets?\b|\banalysts?\b", "analysts' estimates or ratings for {x}", "", "Brokers and data firms gather them; a company doesn't file them."),
    _s(r"\b(?:carbon|greenhouse|ghg|co2)\b|\bemissions?\b|\bscope (?:1|2|3|one|two|three)\b", "{xs} carbon emissions", "So it can't say whether they are falling.",
       "Large listed companies print them in the sustainability part of the annual report (the BRSR)."),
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
    _s(r"\b(?:per|a) (?:metric )?ton(?:ne)?s?\b|\breali[sz]ations?\b", "{xs} figures for each tonne sold", "", "Some makers give them in their results presentation."),
    _s(r"\bmarket share\b", "{xs} market share", "", "It needs the whole market's figures, unlisted companies' included."),
    _s(r"\brsi\b|\brelative strength index\b", "{xs} RSI", "", "It is worked out from the share's daily prices.", "RSI", r"/price-1Y", "#price"),
)


def said_so(text: str) -> bool:
    """Whether a FinLit-data reply is one of the old texts that name no subject and may show figures nobody asked for."""
    return bool(_OLD.search(text or ""))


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
            f"FinLit doesn't hold {what}." + (f" {s.then}" if s.then else "") if not s.reads or looked == {"none"} else f"This answer doesn't have {what}. Its page on FinLit shows what is held."
    where = s.where if s and not broke else ""
    blocks: List[Optional[Dict[str, Any]]] = [_means(s.term, doc) if s else None,
                                              {"kind": "nothold", "text": f"{where} {xs} page on FinLit has its results, ratios, owners and filings.".strip(), "source": page}]
    return _finish("figure", sym, name, doc, verdict, f"This is about {name}.", blocks,
                   (f"How were {xs} latest results?", f"How has {name} changed over the last five years?", f"Who owns {name}?"))


# how FinLit's fixed replies open before a list: a card's heading, the intro of a reply made without a writer. Each names FinLit as where it is from,
# or the filing or the quarters it was worked out from
_OPENS = re.compile(r"\A((?:Written answers from FinLit AI [^\n]*\n+)?(?![-|])[^\n]*(?:FinLit|shareholding pattern|over those quarters)[^\n]*?):[ \t]*(?=\n)")


def opened(text: str) -> str:
    """A fixed reply whose first line leads into a list with a colon, that line ended as a sentence: line one is read by itself (the coordinator, 28
    Dec 2026). Any other text as it is."""
    return _OPENS.sub(r"\1.", text or "")
