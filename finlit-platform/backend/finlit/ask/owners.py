"""Who answers a one-company question about what FinLit holds on its people, news and dates: ONE table, as data, imported by the held-items
rung (ask/held.py, OWN-AI) and by the explainer's owns() (ask/companyexplain.py, B7), so each such question has exactly one owner (the
coordinator, 27 Dec 2026, rule 10).

held_kind(question) is the kind of held item asked ("rating", "auditor", "people", "legal", "agm", "board", "results_date", "record_date",
"action", "insider", "news") or None. A question with a kind is the held rung's; the explainer's owns() is false for it. A question
without one is never the held rung's. The text is collapsed to single spaces first, and every pattern reads single spaces with bounded
gaps (CodeQL).
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

# Never the held rung's, whatever else the question says: advice, a price move's cause, an explanation of how news works, yields and payout
# histories (data), holders and pledges (the holders rung), what management said or guided (the document search).
NOT_HELD = re.compile(
    r"\b(?:should|good buy|worth (?:buying|it)|buy or sell|sell or hold|target price|invest(?:ing)? in|lena chahiye|bechna chahiye|kharidna)\b"
    r"|\bhow (?:does|do|will|would|can) .{0,60}\b(?:affect|impact|move|influence)\b"
    r"|\bwhy (?:did|does|is|are|has|was) .{0,60}\b(?:fall|fell|falling|rise|rose|rising|drop|dropped|jump|jumped|crash|crashed|(?<!step )up|(?<!step )down|gir|badh)\w*"
    r"|\bdividend yield\b|\byield\b|\bpayout ratio\b|\bhow much dividend\b|\bdividends? (?:paid|over|history)\b|\btotal dividend"
    r"|\bwhat (?:does|do|would|will) .{0,80}\bmean\b|\bhow (?:does|do|would) .{0,60}\b(?:work|differ)\b|\bwhy do\b|\bwhat is an? (?!new\b)\w"
    r"|\brules?\b|\bmust\b|\bimplying\b|\boptions market\b|\brationale\b|\bmy holding"
    r"|\b(?:finance minister|union budget|the budget|registrar of companies|startups?|government|the us|the rbi|rbi)\b"
    r"|\b(?:what did|has|did) sebi (?:change|announce|say|decide|do)\b|\bsebi'?s? (?:latest |last )?(?:board|meeting)\b"
    r"|\badjust\w* for\b|\bcagr\b|\bsplit by\b|\bsegment\w*|\bpledg\w*|\b(?:biggest|largest|top|major) (?:share)?holders?\b|\bshareholding\b|\bwho owns\b"
    r"|\bmanagement (?:said|say|says|commentary)\b|\bguidance\b|\bconcall\b|\bcon call\b|\bearnings call\b"
    r"|\bwhat (?:is|are|does) (?:a |an |the )?(?:credit rating|record date|agm|insider trading|bonus issue|stock split|buyback)s?(?: mean)?\??$",
    re.I)

ROLE = r"(?:ceo|cfo|coo|cto|md|managing director|chairman|chairperson|director|directors|company secretary|kmp|key managerial|chief \w{2,20} officer|whole[- ]time director|independent director)"
CHANGE = (r"(?:resign\w*|quit|quits|left|leave|leaving|step(?:s|ped)? down|appoint\w*|new|retire\w*|replac\w*|exit\w*|join\w*|cessation|removed|"
          r"gaya|gayi|chhod\w*|change\w*)")

# The kinds, in the order they are tried: the first that matches is the kind.
KINDS: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    ("insider", re.compile(r"\binsiders?\b|\bsast\b|\bpromoters? (?:have |has )?(?:sold|sell|selling|sells|bought|buy|buying|buys|offload\w*|"
                           r"bech\w*|kharid\w*)\b|\bpromoter (?:stake )?sale\b|\bpromoters?\b.{0,30}\b(?:sold|sell|selling|bought|buy|buying|offload\w*) (?:\w{1,12} ){0,2}shares?\b|\bpromoters? (?:ne )?(?:\w{1,12} ){0,3}(?:beche|becha|bechi|kharide|kharida)\b|\b" + ROLE + r" (?:sold|bought|buy|sell)\w*\b", re.I)),
    ("auditor", re.compile(r"\bauditors?\b", re.I)),
    ("rating", re.compile(r"\bcredit ratings?\b|\bratings? (?:agenc\w*|action|outlook)\b|\b(?:crisil|icra|india ratings|ind-ra|brickwork|acuite|"
                          r"infomerics|care ratings)\b|\b(?:its|their|the) ratings?\b|'s ratings?\b|\brating (?:been |was )?(?:cut|downgrad\w*|upgrad\w*|"
                          r"reaffirm\w*)|\b(?:downgrad|upgrad)\w* (?:by|its|the) .{0,20}\bratings?\b|\bagenc(?:y|ies) rates?\b|\bwhich agenc", re.I)),
    ("people", re.compile(r"\b" + ROLE + r"\b.{0,40}\b" + CHANGE + r"\b|\b" + CHANGE + r"\b.{0,25}\b" + ROLE + r"\b", re.I)),
    ("legal", re.compile(r"\b(?:court|nclt|nclat|insolvency|cirp|lawsuit|litigation|penalt\w*|penalis\w*|penaliz\w*|fined|show[- ]cause|fraud|"
                         r"probe|investigation|raid\w*|legal|case against|cases against|sebi (?:order|action|notice|ban)|regulatory action|"
                         r"tax (?:demand|notice))\b", re.I)),
    ("agm", re.compile(r"\bagm\b|\begm\b|\b(?:annual|extra-?ordinary) general meeting\b|\bgeneral meeting\b|\bpostal ballot\b|\be-?voting\b", re.I)),
    ("board", re.compile(r"\bboard meetings?\b|\bboard (?:meet|met)\b|\boutcome of (?:the )?board\b", re.I)),
    ("record_date", re.compile(r"\brecord dates?\b|\bex[- ]dates?\b|\bbook closure\b", re.I)),
    ("results_date", re.compile(r"\bwhen\b.{0,40}\bresults?\b|\bresults? (?:date|day|kab|kab hai|kab aayenge)\b|\bnext (?:quarter(?:ly)? )?results\b|"
                                r"\bdate of (?:the |its )?(?:next )?results\b|\bresults? (?:due|announcement date)\b", re.I)),
    ("action", re.compile(r"\bbonus\b|\b(?:stock|share|shares|equity) split\b|\bsplit (?:its |the |their )?(?:shares|stock|equity|face value)\b|"
                          r"\bsplit\??$|\bsub-?division\b|\bbuy-?backs?\b|\brights issue\b|\b(?:announc|declar)\w* .{0,30}\bdividend|"
                          r"\bdividend\b.{0,30}\b(?:announc|declar)\w*|\bwhen\b.{0,40}\bdividend|\b(?:next|latest|last|interim|final|special) dividend\b",
                          re.I)),
    ("news", re.compile(r"\bnews\b|\bkhabar\b|\b(?:latest|recent|new|last) (?:announcements?|updates?|filings?|disclosures?)\b|\bannouncements?\b|"
                        r"\bfilings?\b|\bwhat did .{0,40}\b(?:file|announce|disclose)\b|\b(?:filed|announced|disclosed) (?:today|this week|recently)\b",
                        re.I)),
)


def _plain(question: str) -> str:
    return " ".join((question or "").split())


def held_kind(question: str) -> Optional[str]:
    """The kind of held item a one-company question asks for, or None (then the held rung never answers it). Pure: tested."""
    q = _plain(question)
    if not q or NOT_HELD.search(q):
        return None
    for kind, rx in KINDS:
        if rx.search(q):
            return kind
    return None


def owner(question: str, companies: int = 1) -> str:
    """"held" when the held-items rung answers the question (it names exactly one company and asks a held kind), else "explainer" (B7's
    owns() and the rest of the ladder). Pure: tested."""
    return "held" if companies == 1 and held_kind(question) else "explainer"
