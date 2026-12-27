"""Who answers a one-company question about what FinLit holds on its people, news and dates: ONE table, as data, imported by the held-items
rung (ask/held.py, OWN-AI) and by the explainer's owns() (ask/companyexplain.py, B7), so each such question has exactly one owner (the
coordinator, 27 Dec 2026, rule 10).

held_kind(question, names) is the kind of held item asked ("rating", "auditor", "people", "legal", "agm", "board", "results_date",
"record_date", "action", "insider", "news") or None. A question is taken ONLY on a positive shape: an event asked of the company (has / did /
any / when / latest / who + the thing), never on one word. The company's own name is taken out first ("What is CRISIL's revenue?", "NDTV's
news business", "Quick Heal's threat investigation business" name the company, not a rating, news or a probe). The default is None.
The text is collapsed to single spaces first, and every pattern reads single spaces with bounded gaps (CodeQL).
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

# Never the held rung's, whatever shape it has: advice and verdicts, a price move's cause, explanations and rules, figures and comparisons
# (a yield, a payout, "higher than", "covered by profit"), holders and pledges (the holders rung), what management said or guided (the
# document search), pay and products, employees' bonus, and other bodies' news (SEBI's own board, the Budget, RBI, the US).
NOT_HELD = re.compile(
    r"\b(?:should|good buy|good stock|worth (?:buying|it)|buy or sell|sell or hold|target price|invest(?:ing)? in|lena chahiye|bechna chahiye|kharidna)\b"
    r"|\bis .{0,40}\bgood\b|\bgood after\b|\bsafe to\b"
    r"|\bhow (?:does|do|will|would|can|did) .{0,60}\b(?:affect|impact|move|influence|detect|prevent|handle|manage|work|differ)\b"
    r"|\bwhy (?:did|does|is|are|has|was) .{0,60}\b(?:fall|fell|falling|rise|rose|rising|drop|dropped|jump|jumped|crash|crashed|(?<!step )up|(?<!step )down|gir|badh)\w*"
    r"|\bwhat (?:does|do|would|will) .{0,80}\bmean\b|\bmeaning\b|\bhow (?:do|can|should|to) (?:i |we |you |one )?(?:read|understand|interpret|use|check)\b|\bwhat (?:is|are) (?:insider trading|record dates?|ex[- ]dates?|book closure|credit ratings?|an? (?:agm|egm))\b|\bwhy do\b|\bwhat is an? (?!new\b)\w|\brules?\b|\bmust\b|\bimplying\b|\boptions market\b"
    r"|\brationale\b|\bmy holding|\badjust\w* for\b|\bcagr\b|\bsplit by\b|\bsegment\w*|\bpledg\w*"
    r"|\bdividend yield\b|\byield\b|\bpayout\b|\bhow much dividend\b|\bdividends? (?:paid|over|history)\b|\btotal dividend|\bcovered\b|\bcoverage\b"
    r"|\b(?:higher|lower|more|less|bigger|smaller) than\b|\bcompared?\b|\bversus\b|\bvs\.?\b"
    r"|\b(?:biggest|largest|top|major) (?:share)?holders?\b|\bshareholding\b|\bwho owns\b"
    r"|\bmanagement (?:said|say|says|commentary)\b|\bguidance\b|\bconcall\b|\bcon call\b|\bearnings call\b|\bmention\w*|\bsaid about\b"
    r"|\b(?:pay|salary|salaries|remuneration|compensation|perks|products?|employees?|staff|workers?)\b"
    r"|\b(?:finance minister|union budget|the budget|registrar of companies|startups?|government|the us)\b|(?<!from the )(?<!by the )(?<!from )(?<!by )\b(?:the rbi|rbi)\b(?! (?:penalt|fine|order|action|notice))"
    r"|\b(?:what did|has|did) sebi (?:change|announce|say|decide|do)\b|\bsebi'?s? (?:latest |last )?(?:board|meeting)\b"
    r"|\b(?:ceo|cfo|coo|cto|md|chairman|chairperson|director|chief executive|chief \w{2,20} officer)'s\b"
    r"|\blose\b|\blost\b|\bloss(?:es)? (?:to|from)\b|\bpatents?\b|\blegal name\b|\bcomplex(?:es)?\b|\bstart(?:ed)? improving\b|\bshow in\b",
    re.I)

ROLE = (r"(?:ceo|cfo|coo|cto|md|managing director|chairman|chairperson|director|directors|company secretary|kmp|key managerial personnel|"
        r"chief \w{2,20} officer|chief executive|chief financial|whole[- ]time director|independent director|top management|top boss)")
EVENT = (r"(?:resign\w*|quit|quits|left|leave|leaving|step(?:s|ped)? down|stepping down|appointed|appoints|retire\w*|replaced|exit\w*|joined|"
         r"ceased|cessation|removed|sacked|fired|gaya|gayi|chhod\w*|badl\w*|changed)")
_CO = r"(?:\w{1,20}(?: \w{1,20}){0,3}'s |the |its |their |)"
_SAYS = r"(?:announc|declar|approv|issu|recommend|plan|do|doing|did)\w*"
_ACT = r"(?:bonus(?: issue| shares)?|stock split|share split|split|sub-?division|buy-?back|rights issue|dividend)"

# The kinds and their positive shapes, in the order they are tried: the first that matches is the kind.
KINDS: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    ("insider", re.compile(
        r"\binsiders? (?:\w{1,12} ){0,2}(?:sold|sell|selling|bought|buy|buying|trad\w*|dealt)\b|\binsider (?:trad\w*|buy\w*|sell\w*|deals?|transactions?)\b"
        r"(?! rules)|\bsast\b|\b(?:anyone|someone|somebody|any insider)\b.{0,40}\b(?:bought|sold|buy|sell|kharid\w*|bech\w*) (?:any )?shares\b|\b(?:bought|sold)\b.{0,40}\binsiders?\b|\b(?:promoters?|directors?|ceo|cfo|md|chairman|management|insiders?)\b(?: of \w{1,20}(?: \w{1,20}){0,2})?"
        r" (?:\w{1,12} ){0,3}(?:sold|sell|selling|bought|buy|buying|offload\w*|beche|becha|bechi|kharide|kharida)\b", re.I)),
    ("auditor", re.compile(
        r"\bwho (?:audits|is (?:the |its |their )?(?:statutory )?auditor|are (?:the |its )?auditors)\b|\b(?:statutory )?auditors? (?:\w{1,12} ){0,2}"
        r"(?:resign\w*|quit|left|chang\w*|appoint\w*|replac\w*|removed|kyun|gaya|chhod\w*)\b|\b(?:has|have|did|was|were|why did|any) .{0,40}\bauditors?\b"
        r"|\bchange (?:in|of) (?:the )?auditors?\b|\bauditors?'?s? (?:name|resignation|appointment)\b|\bauditor kaun\b|'s auditors?\??$", re.I)),
    ("rating", re.compile(
        r"\bcredit ratings?\b(?! agenc)|\b(?:has|have|was|were|did|is) .{0,40}\bratings? (?:been |was |were |got |get |gets )?(?:cut|downgraded|upgraded|reaffirmed|revised|"
        r"changed|withdrawn|placed|lowered|raised)\b|\bdid (?:crisil|icra|care|care ratings|india ratings|any (?:rating )?agency) (?:downgrade|upgrade|cut|"
        r"reaffirm|rate|revise|withdraw)\b|\b(?:downgrad|upgrad)(?:e|ed|es) .{0,30}\b(?:by|from) (?:crisil|icra|care|india ratings|an? (?:rating )?agency)\b"
        r"|\bwhich (?:rating )?agenc(?:y|ies)\b|\bagenc(?:y|ies) rates?\b|'s ratings?(?: now| today| outlook)?\??$|\brating kya\b", re.I)),
    ("people", re.compile(
        r"\b" + ROLE + r"\b(?: of \w{1,20}(?: \w{1,20}){0,2})? (?:\w{1,12} ){0,3}" + EVENT + r"\b|\b" + EVENT + r" (?:as |the |its |their )?(?:\w{1,12} ){0,2}" + ROLE
        + r"\b|\b(?:new|naya|nayi|interim|current) " + ROLE + r"\b|\bwho (?:is|'s) (?:the |its |their |\w{1,20}(?: \w{1,20}){0,2}'s )?(?:new |interim |current |present )?"
        + ROLE + r"\b(?!s)|\bwho (?:quit|resigned|left|joined|exited|was appointed|retired)\b|\b" + ROLE + r" (?:kaun|ka naam)\b|\bchang\w* (?:of |in )?(?:the |its )?" + ROLE + r"(?!'s)\b(?! pay| salary)|\b" + ROLE + r" (?:change|exit|resignation|"
        r"appointment|retirement)s?\b", re.I)),
    ("legal", re.compile(
        r"\b(?:any|koi) (?:\w{1,12} )?(?:court |legal |nclt |criminal |insolvency |pending )?(?:case|cases|lawsuit|litigation|dispute|petition|plea)s?\b"
        r"|\b(?:any|koi) (?:\w{1,12} )?(?:penalt(?:y|ies)|fines?|regulatory (?:action|order)s?)\b"
        r"|\b(?:a|an) (?:court|legal|nclt|criminal|insolvency) (?:case|matter|dispute|petition)\b"
        r"|\b(?:case|cases|lawsuit|litigation|petition|plea|complaint)s? (?:against|on|involving|filed against)\b|\bkhilaf\b"
        r"|\bin (?:any |a )?(?:court )?(?:case|cases|litigation)\b|\b(?:sebi|nclt|nclat|court|tribunal|regulator|ed|cbi)(?:'s)? (?:order|orders|penalt\w*|fine|"
        r"action|notice|ban|case|petition|probe|raid)\b|\b(?:penalised|penalized|fined|penalty (?:on|against|imposed|levied))\b|\bshow[- ]cause\b"
        r"|\b(?:insolvency|nclt|cirp) (?:case|petition|proceeding\w*|plea|order|application)s?\b|\bfraud (?:case|allegation|charge|probe|investigation)s?\b"
        r"|\b(?:raid|raided|probe|investigation) (?:on|into|against|at)\b|\btax (?:demand|notice)s?\b|\bunder (?:investigation|probe)\b", re.I)),
    ("agm", re.compile(
        r"\b(?:when|next|upcoming|latest|last|coming) .{0,30}\b(?:agm|egm|annual general meeting|extra-?ordinary general meeting|general meeting|postal ballot)\b"
        r"|\b(?:agm|egm|annual general meeting|general meeting|postal ballot) (?:date|kab|hai|on|held|notice|postpon\w*|resched\w*|adjourn\w*|outcome|"
        r"results?|resolutions?|voting|called)\b|\b(?:happened|decided|approved|passed|voted) at .{0,30}\b(?:agm|egm|general meeting)\b"
        r"|\b(?:has|did|was|is) .{0,40}\b(?:agm|egm|general meeting) (?:been )?(?:postponed|called|held|scheduled)\b", re.I)),
    ("board", re.compile(
        r"\b(?:when|next|upcoming|latest|last) .{0,30}\bboard meetings?\b|\bboard meetings? (?:date|kab|on|held|outcome|result)\b|\boutcome of .{0,20}"
        r"\bboard\b|\bwhat (?:happened|was decided) at .{0,30}\bboard\b|\bboard (?:approv|decid|recommend)\w*\b", re.I)),
    ("record_date", re.compile(r"\brecord dates?\b|\bex[- ]dates?\b|\bbook closure\b", re.I)),
    ("results_date", re.compile(
        r"\bwhen (?:is|are|will|do|does|did|was|were) " + _CO + r"(?:next |coming |last |latest |q[1-4] |quarterly |annual |fy\d{2} )*(?:results?|earnings)\b"
        r"|\bwhen (?:did|will|does|do|is|would) .{0,40}\b(?:announce|declare|report|publish|release)\w* (?:its |their |the )?(?:last |latest |next )?(?:q[1-4] |quarterly |annual |fy\d{2} )?"
        r"(?:results?|earnings|numbers)\b"
        r"|\b(?:results?|earnings) (?:date|day|kab)\b|\bnext (?:quarter(?:ly)? )?(?:results|earnings)\b|\bdate of (?:the |its )?(?:next )?results\b"
        r"|\bresults? (?:announcement date|due when)\b", re.I)),
    ("action", re.compile(
        r"\b(?:did|has|have|will|is|was|are) .{0,40}\b" + _SAYS + r" (?:a |an |any |the |its |another )?(?:\w{1,12} )?" + _ACT + r"\b"
        r"|\b" + _ACT + r" (?:\w{1,12} )?(?:announced|declared|approved|ratio|date|kab|when)\b|\bwhen (?:is|was|did|will) .{0,40}\b(?:" + _ACT
        + r"|split its shares)\b|\b(?:next|upcoming|coming|latest|last|recent|new|interim|final|special) (?:bonus|dividend|split|buy-?back|rights issue)\b"
        r"|\bany (?:bonus|split|buy-?back|rights issue|dividend)\b|\bdid .{0,30}\bsplit (?:its |the )?(?:shares|stock)\b|\bdid \w{1,20}(?: \w{1,20}){0,2} split\?$", re.I)),
    ("news", re.compile(
        r"\b(?:any|latest|recent|new|kya|koi|today's|this week's) (?:\w{1,12} )?(?:news|khabar|announcements?|updates?|filings?|disclosures?)\b"
        r"|\bnews (?:on|about|for|regarding|from|today|this week)\b|\bwhat (?:did|has|have) .{0,40}\b(?:file|filed|announce|announced|disclose|disclosed|told|tell) the exchanges?\b"
        r"|\bwhat did .{0,40}\b(?:file|announce|disclose)\b"
        r"|\b(?:filed|announced|disclosed) (?:today|this week|recently|lately)\b|\bwhat (?:is|are) the (?:latest|recent) (?:news|announcements?|filings?)\b"
        r"|\bin the (?:exchange )?filings\b|\bfiled (?:with|to) the exchanges?\b|\bnews\??$|\bkhabar\b", re.I)),
)


def _plain(question: str) -> str:
    return " ".join((question or "").split())


def without_names(question: str, names: Sequence[str] = ()) -> str:
    """The question with the company's own name taken out (each name, longest first, as written or with "Ltd"/"Limited" off): "CRISIL's
    revenue" is a question about CRISIL, not about a rating. Pure: tested."""
    q = _plain(question)
    forms: List[str] = []
    for n in names:
        n = _plain(n)
        if not n:
            continue
        forms += [n, re.sub(r" (?:ltd|limited|ltd\.)$", "", n, flags=re.I)]
    for f in sorted({f for f in forms if len(f) >= 2}, key=len, reverse=True):
        q = re.sub(r"(?<!\w)" + re.escape(f) + r"(?='s|s'|\b)", "the company", q, flags=re.I)
    return q


def held_kinds(question: str, names: Sequence[str] = ()) -> List[str]:
    """Every held kind the question asks, in the table's order; [] when it is not a held question. Pure: tested."""
    q = without_names(question, names)
    if not q or NOT_HELD.search(q):
        return []
    return [kind for kind, rx in KINDS if rx.search(q)]


def held_kind(question: str, names: Sequence[str] = ()) -> Optional[str]:
    """The kind of held item a one-company question asks for, or None (then the held rung never answers it). Pure: tested."""
    kinds = held_kinds(question, names)
    return kinds[0] if kinds else None


def owner(question: str, companies: int = 1, names: Sequence[str] = ()) -> str:
    """"held" when the held-items rung answers the question (it names exactly one company and asks a held kind), else "explainer" (B7's
    owns() and the rest of the ladder). Pure: tested."""
    return "held" if companies == 1 and held_kind(question, names) else "explainer"
