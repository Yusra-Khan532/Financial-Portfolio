"""The company's own stated reasons for one quarter's change (ANSWER-FORMAT's request, 27 Dec 2026; OWN-AI): whole sentences, word for word
from the company's own results filing, investor presentation or call transcript, each with its document, filed date, page and link, and on a
transcript the speaker.

`reasons(pool_or_store, sym, quarter_end_iso, topics)` gives at most 4, best first:
[{"text", "kind", "filed", "page", "link", "topic", "scope", "direction"?, "against"?, "speaker"?}] (plain values ANSWER-FORMAT matches on).
Topics: "sales", "costs", "operating profit", "other income", "bad loans".
- scope: "company", or the segment's or subsidiary's name as printed when the sentence is about that part only (never told as the whole
  company's reason); a sentence whose part can't be told is never returned;
- direction: which way the sentence says the measure moved, "up" or "down" (the figures decide when both are given; for costs and bad loans
  "improved" is down);
- against: what it was compared with, "year" or "quarter". A sentence that tells neither one is never returned (the coordinator's fourth
  review: a reason is of use only when its comparison matches the finding);
- before a reason is shown as THE reason, the caller checks it with agrees() against FinLit's own figure: a mismatch is dropped and logged.

It FAILS CLOSED (the coordinator, 27 Dec 2026: this is the "why" of every results answer, so a wrong one is worse than none). A sentence comes
out only when every rule holds:
- the whole sentence, word for word as on that page (only runs of spaces and line breaks are made one space; a heading line never runs on);
- from a document filed within 100 days after the quarter's end, with a link that starts https://; 8 to 45 words; never a question;
- this quarter only: never guidance or a condition (will, expect, may, could, if ...), never a sentence that names another quarter, a half,
  nine months, a full year or an earlier year except as what this quarter is compared with ("over Q2 FY26", "year on year");
- the company's own: never one about the industry, the market, peers or another named company; a segment or subsidiary only with its name;
- a stated reason: the topic and a cause word, the cause not negated ("not due to"); never an accounting-policy or regrouping line;
- on a transcript, management's words only: the speaker label on the page ("Name:", "Mr. Name:", "Name - Designation:") must be one of the
  names the call lists under its management; with no such list, a management designation with no other firm beside it; anyone listed under
  the moderator or the analysts, any other firm's person, and words whose speaker can't be told are left out;
- no trading call.

Reads only doc_passages (and the company's name); nothing is fetched. Never raises: a fault gives []. `pick` is pure: tested
(tests/test_reasons_own.py)."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.reasons")

WINDOW_DAYS = 100
MOST = 4
MIN_WORDS, MAX_WORDS = 8, 45
ROWS = 1500                        # passages read at most for one company's quarter (three documents of 40 pages are about 150)
KINDS = ("Results filing", "Call transcript", "Investor presentation", "Press release")
KIND_RANK = {"Results filing": 0, "Press release": 0, "Investor presentation": 1, "Call transcript": 2}
NOT_TOLD = "not told"

TOPICS: Dict[str, "re.Pattern[str]"] = {
    "sales": re.compile(r"\b(?:revenues?|sales|turnover|top[- ]?line|volumes?|realisations?|realizations?|income from operations)\b", re.I),
    "costs": re.compile(r"\b(?:costs?|expenses?|expenditure|raw material|input prices?|employee benefit|freight|power and fuel|commodity prices)\b", re.I),
    "operating profit": re.compile(r"\b(?:ebitda|operating (?:profit|margins?|income)|ebit|margins?|pbit)\b", re.I),
    "other income": re.compile(r"\b(?:other income|treasury (?:income|gains?)|interest income|dividend income)\b", re.I),
    "bad loans": re.compile(r"\b(?:npas?|gross npa|net npa|non[- ]performing|stage[- ]?(?:3|iii)(?: assets)?|slippages?|provisions?|credit costs?|stressed assets?|write[- ]?offs?)\b",
                            re.I),
}
# never a cause (the coordinator, 27 Dec 2026): "offset by", "despite" and "in spite of" name what worked AGAINST the move; a sentence with
# another cause word and one of them may still come out whole ("driven by higher volumes, partly offset by lower prices")
CAUSE = re.compile(r"\b(?:due to|driven by|on account of|because of|owing to|led by|attributable to|attributed to|as a result of|resulting from"
                   r"|on the back of|supported by|aided by|impacted by|affected by|primarily from|mainly from|largely from|thanks to|reflecting|helped by|because(?! of\b))\b"
                   r"|\bon (?:the back of )?(?:better|higher|lower|softer|stronger|weaker|improved|reduced|increased|favourable|richer|healthier"
                   r"|tighter|leaner)\b"
                   r"|\b(?:quarter[- ]on[- ]quarter|year[- ]on[- ]year|q-?o-?q|y-?o-?y|sequentially) as (?!against\b|of\b|on\b|at\b|per\b|well\b"
                   r"|compared\b|a (?:percentage|share|proportion)\b)(?=\w)"
                   r"|, as (?!against\b|of\b|on\b|at\b|per\b|well\b|compared\b|mentioned\b|reported\b|stated\b|discussed\b|indicated\b|guided\b"
                   r"|expected\b|planned\b|a (?:percentage|share|proportion|result)\b)(?=\w)", re.I)      # ", as <clause>": the cause
NEGATED = re.compile(r"\b(?:not|never|neither|nor|no longer)\b(?: \w+){0,2} (?:due to|driven by|on account of|because of|owing to|led by"
                     r"|attributable to|attributed to|as a result of|resulting from|on the back of|supported by|aided by|impacted by|affected by)\b"
                     r"|\brather than\b|\bnot because\b", re.I)
GUIDANCE = re.compile(r"\b(?:will|would|shall|should|may|might|could|can|expects?|expected|expecting|anticipat\w*|guidance|outlook|going forward"
                      r"|targets?|aims?|plans? to|hopes?|likely|unless|if|whether|assuming|guided|guide)\b", re.I)
POLICY = re.compile(r"\b(?:estimated|estimates?|estimation|draw attention|emphasis of matter|auditors?|recogni[sz]ed|recogni[sz]es|regroup\w*|reclassif\w*|rearrang\w*|accounting polic\w*|in accordance with|ind ?as\b"
                    r"|net of (?:gst|taxes|discounts)|presented as|disclosed as|figures? (?:of|for) the previous)\b", re.I)
CALL = re.compile(r"\b(?:buy|sell|accumulate|book profits?)\b[^.;]{0,60}\b(?:now|target|stop[- ]?loss)\b|\btarget price\b|\bmulti-?bagger\b"
                  r"|\bstrong (?:buy|sell)\b", re.I)
# the industry, the market, peers or another firm as the sentence's subject: never the company's own reason (rule 4)
NOT_OURS = re.compile(r"\b(?:industry(?:'s)?|industries|sector(?:'s)?|peers?|competitors?|competition's|rivals?|the market(?:'s)?|market's"
                      r"|overall market|economy(?:'s)?|system[- ]wide|banking system)\b", re.I)
# out even when the quarter is named (the coordinator's rule B): trailing or pro forma figures, many years, since a month, the whole country
BROAD = re.compile(r"\b(?:trailing|ttm|pro[- ]?forma|(?:last|past|previous|over the last|over the past) (?:\d+|two|three|four|five|six|several|few) "
                   r"(?:years|quarters)|since (?:january|february|march|april|may|june|july|august|september|october|november|december|inception"
                   r"|launch|the start|the beginning)|in the country|across the country|nationwide|all[- ]india"
                   r"|budget(?:ed)?|as planned|(?:against|versus|vs\.?) (?:the )?plan|consensus|street|acquired (?:entity|business|company|companies|unit)|acquisitions?|inorganic"
                   r"|newly (?:acquired|consolidated)|consolidation of|merged entity|months?|monthly|one of our|some of our|certain of our"
                   r"|(?:in|for|during) (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,? 20\d{2}(?! quarter))\b", re.I)
_WHOLE_PRODUCT = re.compile(r"\b(?:demand|consumption|offtake|off-take)\b", re.I)
_FIRM = re.compile(r"\b[A-Z][A-Za-z&.]+(?: [A-Z][A-Za-z&.]+){0,4} (?:Ltd|Limited|Inc|Corp|Corporation|Motors|Industries)\b|\b([A-Z][A-Za-z&]+)'s\b")
_PART = re.compile(r"\b((?:[A-Za-z&-]+ ){1,4}?)(segment|division|business|subsidiary|subsidiaries|vertical|arm|unit)(?:s|es)?\b", re.I)
_PART_STOP = {"our", "the", "its", "this", "that", "of", "in", "from", "and", "a", "an", "for", "to", "by", "with", "at", "on"}
_NAME_DROP = {"revenue", "revenues", "sales", "ebitda", "ebit", "margin", "margins", "volumes", "volume", "income", "profit", "operating", "gross",
              "net", "total", "segmental", "segment", "growth", "costs", "cost", "expenses"}
_WHOLE = {"overall", "entire", "total", "whole", "core", "consolidated", "standalone"}
_SENT = re.compile(r"(?<!\bRs\.)(?<!\bNo\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bvs\.)(?<!\bLtd\.)(?<!\bCo\.)(?<!\be\.g\.)(?<!\bi\.e\.)"
                   r"(?<!\b[A-Z]\.)(?<=[.!?])\s+(?=[A-Z\"'(₹])")

# periods (rule 3): the quarter, half, nine months, year a sentence names, and the phrases that only name what it is compared with
_QTR = re.compile(r"\b(?:q([1-4])|([1-4])q)(?:\s?fy\s?'?(\d{2,4}))?\b|\b(first|second|third|fourth) quarter\b", re.I)
_OTHER = re.compile(r"\b(?:h[12](?:\s?fy\s?'?\d{2,4})?|(?:first|second|1st|2nd) half|half[- ]year(?:ly)?|half year|six months|nine months|9 ?m(?:fy\d*)?"
                    r"|9 months|full[- ]year|for the year|year ended|year to date|ytd|last (?:quarter|year|fiscal)"
                    r"|previous (?:quarter|year|fiscal)|preceding (?:quarter|year)|prior (?:quarter|year)|earlier (?:quarter|year)"
                    r"|a year (?:ago|back)|quarter ago)\b", re.I)
_FY = re.compile(r"\bfy\s?'?(\d{2,4})\b", re.I)
_CAL = re.compile(r"\b(20\d{2})\b")
_VS = re.compile(r"\b(?:over|than|versus|vs\.?|compared (?:to|with)|as against|against|from)\s+(?:(?:in|during)\s+)?(?:the\s+)?(?:same\s+(?:quarter|period)\s+(?:of\s+)?)?"
                 r"(?:(?:last|previous|preceding|prior)\s+(?:year|quarter|fiscal)|a\s+year\s+(?:ago|back)|(?:q[1-4]|[1-4]q)\s(?:of\s)?last\syear|(?:q[1-4]|[1-4]q)\s?fy\s?'?\d{2,4}"
                 r"|(?:q[1-4]|[1-4]q)|fy\s?'?\d{2,4}|20\d{2})\b|\bsame (?:quarter|period) (?:of )?(?:last|previous) year\b|\bquarter ago\b", re.I)
_VS_AMOUNT = re.compile(r"\b(?:as against|against|compared (?:to|with)|versus|vs\.?|over|from) (?:[^.;:]|\.(?=\d)){0,40}? (?:(?:in|of|during|for) )?(?:the )?"
                        r"(?:same (?:quarter|period) (?:of )?(?:the )?(?:last|previous) year|(?:last|previous|preceding|prior) (?:year|quarter)"
                        r"|corresponding (?:quarter|period) (?:of )?(?:the )?(?:last|previous) year|a year (?:ago|back|earlier)|year[- ]ago quarter"
                        r"|(?:q[1-4]|[1-4]q) (?:of )?last year|(?:q[1-4]|[1-4]q) ?fy ?'?\d{2,4})\b", re.I)
_YOY = re.compile(r"\b(?:year[- ]ago quarter|(?:q[1-4]|[1-4]q) (?:of )?last year|year[- ]on[- ]year|y-?o-?y|annually|over (?:the )?same (?:quarter|period)|same (?:quarter|period) (?:of )?(?:last|previous)"
                  r" year|(?:last|previous|prior|preceding) year|a year (?:ago|back))\b", re.I)
_QOQ = re.compile(r"\b(?:quarter[- ]on[- ]quarter|q-?o-?q|sequential(?:ly)?|(?:last|previous|prior|preceding) quarter|quarter ago)\b", re.I)
_CMP = re.compile(r"\b(?:year[- ]on[- ]year|y-?o-?y|quarter[- ]on[- ]quarter|q-?o-?q|sequential(?:ly)?)\b", re.I)   # comparison words only
_UP = re.compile(r"\b(?:uptick|rose|rise|rising|risen|grew|grow|grown|growth|increased?|increasing|up|higher|improved?|improvement|expanded?|expansion"
                 r"|gained?|jumped?|surged?|doubled|climbed|strengthened|stronger|better)\b", re.I)
_DOWN = re.compile(r"\b(?:downtick|fell|fall|falling|fallen|declined?|declining|decreased?|decreasing|dropped|drop|lower|down|contracted|contraction"
                   r"|moderated|slipped|compressed|compression|shrank|shrunk|reduced|reduction|softened|softer|weaker|weakened|dipped|eased)\b", re.I)

# transcripts (rule 2): the management list on the first pages, and the speaker labels on every page
_TITLE = re.compile(r"\b(?:mr|ms|mrs|dr|shri|smt|prof|sri|capt|col)\b\.?\s*", re.I)
_HEAD_MGMT = re.compile(r"^\s*(?:company\s+)?management(?:\s+participants?)?(?:\s+team)?\s*[:\-–]?\s*|^\s*(?:from|on behalf of)\s+the\s+management"
                        r"\s*[:\-–]?\s*|^\s*(?:company|corporate)\s+(?:participants|speakers|representatives|executives)\s*[:\-–]?\s*", re.I)
_HEAD_OUT = re.compile(r"^\s*(?:moderators?|analysts?|participants?|investors?|operator|host|(?:conference )?call (?:host|moderator|participants)"
                       r"|other participants|investor participants"
                       r"|disclaimer|note)\b\s*[:\-–]?\s*", re.I)
_SEP = re.compile(r"\s+[-–—|]\s+|\s*,\s+|\s*[–—|]\s*")
_SPEAKER = re.compile(r"^ {0,8}((?:(?:Mr|Ms|Mrs|Dr|Shri|Smt)\.? ?)?[A-Z][A-Za-z.' ]{1,40}?)(?: {0,3}[-–—,] {0,3}([A-Za-z &,./()'-]{2,80}?))? {0,3}: ")
DESIGNATION = re.compile(r"\b(?:ceo|cfo|coo|cto|md|managing director|whole[- ]time director|executive director|director|chairman|chairperson"
                         r"|chief \w+ officer|president|head|vice president|company secretary|founder|promoter|treasurer|controller)\b", re.I)
_OUTSIDE_FIRM = re.compile(r"\b(?:securities|capital|broking|brokers|research|asset management|amc|mutual fund|fund|funds|investments?|investors?"
                           r"|partners|advisors|advisers|equities|equity|holdings|wealth|insurance|life|markets|global|associates|ventures)\b", re.I)


def norm_name(name: str) -> str:
    """A person's name compared as words: titles (Mr., Ms., Dr. ...), dots and case dropped. Pure: tested."""
    t = _TITLE.sub(" ", " " + str(name or "") + " ")
    t = re.sub(r"[^A-Za-z' ]", " ", t)
    return " ".join(t.lower().split())


def quarter_labels(quarter_end: date) -> Tuple[int, int, int]:
    """(fiscal quarter 1-4, fiscal year as in "FY27" -> 2027, calendar year) of an Indian quarter ending on quarter_end. Pure: tested."""
    fq = {6: 1, 9: 2, 12: 3, 3: 4}.get(quarter_end.month, (quarter_end.month - 4) // 3 % 4 + 1)
    fy = quarter_end.year + (1 if quarter_end.month >= 4 else 0)
    return fq, fy, quarter_end.year


def _year(y: str) -> int:
    n = int(y)
    return n + 2000 if n < 100 else n


_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4}


def about_this_quarter(sentence: str, quarter_end: date) -> bool:
    """Whether the sentence is about this quarter only (rule 3). What it is compared with ("over Q2 FY26", "year on year", "than last
    quarter") is taken out first; then it must name no other quarter (a quarter without its year counts as another unless it is this
    quarter's number), no half, nine months, full year, "last"/"previous" period, and no other fiscal or calendar year. A sentence that
    names no period is the document's own quarter. Pure: tested."""
    fq, fy, cy = quarter_labels(quarter_end)
    if any(not this and not after_cmp for this, after_cmp, _ in month_quarters(sentence, quarter_end)):
        return False                        # another quarter named by its month, not as what this one is compared with
    s = _CMP.sub(" ", _VS.sub(" ", _VS_AMOUNT.sub(" ", _MQ.sub(" ", sentence))))
    if _OTHER.search(s):
        return False
    for m in _QTR.finditer(s):
        q = int(m.group(1) or m.group(2) or _ORD.get((m.group(4) or "").lower(), 0))
        if q != fq or (m.group(3) and _year(m.group(3)) != fy):
            return False
    for m in _FY.finditer(s):
        if _year(m.group(1)) != fy:
            return False
    for m in _CAL.finditer(s):
        if int(m.group(1)) not in (cy, fy):
            return False
    return True


def _named_vs(text: str, quarter_end: Optional[date]) -> Optional[str]:
    """What a named quarter compared with is: "year" (this quarter a year before), "quarter" (the quarter just before), else None."""
    m = re.search(r"(?:q([1-4])|([1-4])q)\s?fy\s?'?(\d{2,4})", text, re.I)
    if not m or quarter_end is None:
        return None
    fq, fy, _ = quarter_labels(quarter_end)
    q, y = int(m.group(1) or m.group(2)), _year(m.group(3))
    if q == fq and y == fy - 1:
        return "year"
    if (q, y) == ((fq - 1, fy) if fq > 1 else (4, fy - 1)):
        return "quarter"
    return None


_MONTHS = ["", "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_THIS_Q = re.compile(r"\bthis quarter\b|\b(?:in|during|for|of|over) the (?:current |reported |latest )?quarter\b(?! (?:ago|before|ended))", re.I)
_ENDED = re.compile(r"\bquarter ended (?:on )?([^.;]{4,24})", re.I)


_MQ = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:[ ,'-]{1,3}(20\d{2}|\d{2}))? quarter\b"
                 r"|\bquarter ended (?:on )?(?:(\d{1,2})(?:st|nd|rd|th)?[ ./-]{1,3})?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{1,2})[a-z]*"
                 r"\.?(?:[ ./-]{1,3}(\d{1,2}))?,?[ ./-]{1,3}(20\d{2})\b", re.I)
_CMP_BEFORE = re.compile(r"\b(?:over|against|from|compared (?:to|with)|versus|vs\.?|than) (?:the )?(?:(?:rs\.? ?|₹ ?|inr ?)?\d[\d,]*(?:\.\d+)? ?"
                         r"(?:%|per cent|crore|cr|lakh|bps|tonnes)? )?(?:(?:in|of|during|for|at) )?(?:the )?$", re.I)     # straight after, an amount at most


def month_quarters(sentence: str, quarter_end: date) -> List[Tuple[bool, bool, Optional[str]]]:
    """(this quarter, named straight after a comparison word, "year" | "quarter" | None: this quarter a year back or the quarter just before)
    for every quarter the sentence names by its month ("the June 2026 quarter",
    "quarter ended March 31, 2026", "quarter ended 30.06.2026"). Pure: tested."""
    out = []
    for m in _MQ.finditer(sentence):
        if m.group(1):
            mon, year = _MONTHS.index(m.group(1).lower()[:3]), (_year(m.group(2)) if m.group(2) else quarter_end.year)
        else:
            raw = m.group(4).lower()
            mon = _MONTHS.index(raw[:3]) if raw[:3] in _MONTHS else int(raw)
            year = int(m.group(6))
        prev = (quarter_end.month - 3, quarter_end.year) if quarter_end.month > 3 else (12, quarter_end.year - 1)
        rel = "year" if (mon, year) == (quarter_end.month, quarter_end.year - 1) else "quarter" if (mon, year) == prev else None
        out.append(((mon, year) == (quarter_end.month, quarter_end.year), bool(_CMP_BEFORE.search(sentence[:m.start()])), rel))
    return out


def names_this_quarter(sentence: str, quarter_end: date) -> bool:
    """The positive rule (the coordinator's A): the sentence names this quarter ("this quarter", "in/during/for the quarter", Q2 FY27, "quarter
    ended 30 September 2026") or a comparison of it (year on year, sequentially, over the same quarter last year, over the quarter just
    before). Pure: tested."""
    fq, fy, cy = quarter_labels(quarter_end)
    if _THIS_Q.search(sentence) or _CMP.search(sentence) or any(this or (after and rel) for this, after, rel in month_quarters(sentence, quarter_end)):
        return True
    for m in _QTR.finditer(sentence):
        if m.group(3) and int(m.group(1) or m.group(2) or 0) == fq and _year(m.group(3)) == fy:
            return True
    for m in re.finditer(r"\b(first|second|third|fourth) quarter (?:of )?(?:the )?fy ?'?(\d{2,4})\b", sentence, re.I):
        if _ORD[m.group(1).lower()] == fq and _year(m.group(2)) == fy:
            return True
    for m in re.finditer(r"\b(?:as (?:of|on|at)|at the end of) (?:(\d{1,2}) )?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? ?(\d{1,2})?,? (20\d{2})\b",
                         sentence, re.I):
        if _MONTHS.index(m.group(2).lower()) == quarter_end.month and int(m.group(4)) == cy:
            return True
    for m in _ENDED.finditer(sentence):
        t = m.group(1).lower()
        if str(cy) in t and (_MONTHS[quarter_end.month] in t or "%02d" % quarter_end.month in re.findall(r"\d{2}", t)):
            return True
    for v in [m.group(0) for m in _VS_AMOUNT.finditer(sentence)] + [m.group(0) for m in _VS.finditer(sentence)]:
        if _named_vs(v, quarter_end) or re.search(r"same (?:quarter|period)|corresponding (?:quarter|period)|(?:last|previous|preceding|prior) "
                                                  r"(?:year|quarter)|a year (?:ago|back)", v, re.I):
            return True
    return False


LOWER_BETTER = ("costs", "bad loans")
_QUALITY_UP = re.compile(r"\b(?:improved?|improvement|improving|better|stronger|strengthened)\b", re.I)
_QUALITY_DOWN = re.compile(r"\b(?:worsened|worsening|deteriorat\w*|weaker|weakened)\b", re.I)
_TO_FROM = re.compile(r"\bto (?:rs\.? ?|₹ ?|inr ?)?(\d[\d,]*(?:\.\d+)?)\s?(%|per cent|crore|cr|lakh|bps)?[^.;]{0,50}?\bfrom (?:rs\.? ?|₹ ?|inr ?)?"
                      r"(\d[\d,]*(?:\.\d+)?)|\bfrom (?:rs\.? ?|₹ ?|inr ?)?(\d[\d,]*(?:\.\d+)?)\s?(?:%|per cent|crore|cr|lakh|bps)?[^.;]{0,50}?\bto "
                      r"(?:rs\.? ?|₹ ?|inr ?)?(\d[\d,]*(?:\.\d+)?)", re.I)


def _num(x: str) -> float:
    return float(x.replace(",", ""))


def direction(sentence: str, topic_rx: "re.Pattern[str]", quarter_end: Optional[date] = None, topic: str = "") -> Tuple[str, str]:
    """(which way the measure moved: "up" | "down" | "not told", against what: "year" | "quarter" | "not told"), read from the words between
    the measure and the cause (the words after the cause are the cause's: "higher steel prices" is not the measure going up). Pure: tested."""
    cause = CAUSE.search(sentence)
    head = sentence[:cause.start()] if cause else sentence
    t = topic_rx.search(head)
    span = head[t.start():] if t else head
    fig = _TO_FROM.search(span)
    if fig and (fig.group(1) or fig.group(4)):
        new, old = (_num(fig.group(1)), _num(fig.group(3))) if fig.group(1) else (_num(fig.group(5)), _num(fig.group(4)))
        way = "up" if new > old else "down" if new < old else NOT_TOLD      # the figures decide ("improved to 2.1% from 2.6%": down)
    else:
        quality_up, quality_down = bool(_QUALITY_UP.search(span)), bool(_QUALITY_DOWN.search(span))
        bare = _QUALITY_UP.sub(" ", _QUALITY_DOWN.sub(" ", span))
        up, down = bool(_UP.search(bare)), bool(_DOWN.search(bare))
        if topic in LOWER_BETTER:                   # a cost or bad loans "improved": went down
            quality_up, quality_down = quality_down, quality_up
        up, down = up or quality_up, down or quality_down
        way = "up" if up and not down else "down" if down and not up else NOT_TOLD
    yoy, qoq = bool(_YOY.search(sentence)), bool(_QOQ.search(sentence))
    vs = [m.group(0) for m in _VS_AMOUNT.finditer(sentence)] + [m.group(0) for m in _VS.finditer(_VS_AMOUNT.sub(" ", sentence))]
    for v in vs:
        named = _named_vs(v, quarter_end)
        if named == "year" or re.search(r"same (?:quarter|period)|corresponding (?:quarter|period)|last\syear|year[- ]ago", v, re.I):
            yoy = True
        elif named == "quarter":
            qoq = True
        elif re.search(r"q[1-4]|[1-4]q", v, re.I):
            yoy = qoq = True                # a named quarter that is neither: not told
        elif re.search(r"year|fy|20\d{2}", v, re.I):
            yoy = True
        elif re.search(r"quarter", v, re.I):
            qoq = True
    if quarter_end is not None:
        prev = _MONTHS[quarter_end.month - 3 if quarter_end.month > 3 else 12]
        if re.search(r"\b(?:from|against|versus|vs\.?|over|compared (?:to|with))\b(?:[^.;]|\.(?=\d)){0,30}?\b(?:(?:at )?the end of %s[a-z]*|%s[a-z]*[- ]end)\b"
                     % (prev, prev), sentence, re.I):
            qoq = True                      # "from 3.4% at the end of June": the quarter just before
        for this, after, rel in month_quarters(sentence, quarter_end):
            if after and rel == "year":
                yoy = True
            elif after and rel == "quarter":
                qoq = True
            elif after and not this:
                yoy = qoq = True            # compared with a quarter that is neither: not told
    against = "year" if yoy and not qoq else "quarter" if qoq and not yoy else NOT_TOLD
    return way, against


_NOT_SUBJ = re.compile(r"\b(?:order (?:book|inflows?|intake|backlog)|orders|backlog|tax(?:es)?|deferred|cash|debt|borrowings|share price|dividend"
                       r"|capital expenditure|capex|investment outlay|investments?|capital spending|capital outlay"
                       r"|(?:customers?|clients?|dealers?|distributors?|suppliers?|vendors?|retailers?|partners?)(?:'s?|’s?)?)(?![\w])", re.I)
_MEASURE_CAPS = {"ebitda", "ebit", "pbit", "pbt", "pat", "npa", "npas", "gnpa", "nnpa", "gst", "fy", "q", "our", "the", "its", "consolidated",
                  "standalone", "net", "gross", "total", "operating", "other", "revenue", "sales", "rs", "inr", "crore", "lakh", "mn", "bn", "bps",
                  "yoy", "qoq", "india", "indian", "domestic", "export", "exports", "stage", "blended", "january", "february", "march",
                  "april", "may", "june", "july", "august", "september", "october", "november", "december", "jan", "feb", "mar", "apr", "jun",
                  "jul", "aug", "sep", "sept", "oct", "nov", "dec", "q1", "q2", "q3", "q4", "h1", "h2"} | {
                  f"{q}fy{y}" for q in ("q1", "q2", "q3", "q4", "1q", "2q", "3q", "4q") for y in range(20, 40)}
_LEAD = re.compile(r"^(?:in|for|during|over|on|at) [^,]{2,50}, ?", re.I)


_LEAD_PART = re.compile(r"\b(?:our|the|its)\s+(?:[\w&-]+\s+){0,3}?(?:arm|unit|subsidiary|subsidiaries|plant|plants|factory|brand|brands|region|regions"
                        r"|division|business|segment|vertical|market|markets|geography|state|states|operations|entity|portfolio)\b", re.I)
_LEAD_OK = re.compile(r"^(?:in|for|during|over|on|at) (?:the )?(?:current |reported |september |latest )?(?:quarter|period|second quarter"
                      r"|(?:q[1-4]|[1-4]q) ?(?:fy ?'?\d{2,4})?|(?:jul|july)[- ](?:to[- ])?(?:sep|september)[\w -]*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
                      r"[a-z]* (?:20\d{2} )?quarter|quarter ended [^,]{4,24}|this quarter|the quarter under review|the period under review)\b", re.I)


def lead_in(sentence: str, company_words: Sequence[str]) -> Optional[str]:
    """The sentence's lead-in clause ("In the quarter, ...", "At our overseas arm Kestrel Exports, ..."): "" when there is none or it names only
    this period; the segment's name when it names a segment by its name ("In the Pipes segment, ..."); None when it names any other part or
    place, a plant, a brand, a region, a subsidiary or a capitalised name that isn't the company's (the coordinator's fourth review, 3).
    Pure: tested."""
    if re.match(r"^(?:compared (?:to|with)|versus|vs\.?|against|relative to|unlike|as against) [^,]{2,60},", sentence, re.I):
        return None                         # "Compared with this quarter, revenue in the April to June quarter ...": another period's
    m = _LEAD.match(sentence)
    if not m:
        return ""
    lead = m.group(0).rstrip(", ").strip()
    if _LEAD_OK.match(lead):
        return ""
    seg = re.search(r"\b((?:[A-Z][A-Za-z&-]*\s){1,4})(segment|division|vertical)\b", lead)
    if seg:
        name = [w for w in seg.group(1).split() if w.lower() not in _NAME_DROP]
        rest = set(lead.replace(seg.group(0), " ").lower().split())
        if name and name[0].lower() not in {"in", "at", "for", "during", "within", "across"} and rest <= {"in", "at", "for", "the", "our", "its",
                                                                                                         "during", "within", "across"}:
            return " ".join(name + [seg.group(2).lower()])      # "In the Pipes segment, ...": that segment, by its name
        return None
    caps = [w for w in re.findall(r"(?<!^)\b[A-Z][A-Za-z]+\b", lead) if w.lower() not in _MEASURE_CAPS
            and w.lower() not in {c.lower() for c in company_words}]
    if _LEAD_PART.search(lead) or caps:
        return None
    return None if re.search(r"\b(?:our|its)\b", lead, re.I) else ""


def subject(sentence: str) -> str:
    """The noun phrase before the sentence's first word of change ("Revenue from operations" in "Revenue from operations rose 14% ..."), a
    leading period clause ("In the quarter, ...") left out; "" when the sentence has no word of change. Pure: tested."""
    s = _LEAD.sub("", sentence)
    m = re.search("|".join(x.pattern for x in (_UP, _DOWN, _QUALITY_UP, _QUALITY_DOWN)), s, re.I)
    return s[:m.start()].strip() if m else ""


def whose(sentence: str, company_words: Sequence[str], subj: Optional[str] = None) -> Optional[Tuple[bool, Optional[str]]]:
    """(the company's own, the segment or subsidiary it is about) of a sentence, or None when it is not the company's own (rule 4): its
    subject is the industry, the market, peers or another firm, or it speaks of a segment or subsidiary without naming it. Pure: tested."""
    if NOT_OURS.search(sentence):
        return None
    own = {w.lower() for w in company_words if len(w) > 2}
    for m in _FIRM.finditer(sentence):
        words = {w.lower().strip(".'s") for w in re.findall(r"[A-Za-z&]+", m.group(0))} - {"ltd", "limited", "inc", "corp", "corporation", "s"}
        if not (words & own):
            return None
    scope = None
    part_text = sentence if subj is None else subj        # a segment or subsidiary in the cause is not the sentence's scope
    for m in _PART.finditer(part_text):
        before = part_text[:m.start(2)].split()
        if before and before[-1].lower() in _WHOLE:
            continue                        # "our overall business": the whole company
        name: List[str] = []
        for w in reversed(before):
            if re.fullmatch(r"[A-Z][A-Za-z&-]*|&|and", w):
                name.insert(0, w)
            else:
                break
        while name and (name[0].lower() in _PART_STOP or name[0].lower() in _NAME_DROP or name[0] in ("&", "and")):
            name.pop(0)
        if not name:
            return None                     # "the segment", "our subsidiary", "the acquired business": which one is not cleanly named
        scope = " ".join(name + [m.group(2).lower()])
    return True, scope


def sentences(text: str) -> List[str]:
    """A page's sentences, each with its spaces and line breaks made single spaces (the words as on the page). A short line with no closing
    mark before a line that starts with a capital is a heading, never part of the sentence after it. Pure: tested."""
    lines = [l for l in str(text or "").split("\n")]
    blocks: List[List[str]] = [[]]
    for i, line in enumerate(lines):
        t = line.strip()
        blocks[-1].append(t)
        nxt = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
        if t and len(t.split()) <= 8 and not re.search(r"[.,;:!?\-–]$", t) and nxt[:1].isupper():
            blocks.append([])
    out: List[str] = []
    for b in blocks:
        flat = " ".join(" ".join(b).split())
        out += [s.strip() for s in _SENT.split(flat) if s.strip()]
    return out


def _entry(chunk: str) -> Tuple[str, str]:
    """(name, the rest: designation and firm) of one person's entry, "MR. A B – CHIEF FINANCIAL OFFICER – COMPANY"."""
    c = _TITLE.sub("", chunk.strip(), count=1).strip(" :-–—,|")
    parts = [p for p in _SEP.split(c) if p.strip()]
    return (parts[0].strip(), " ".join(parts[1:]).strip()) if parts else ("", "")


def people(first_pages: str) -> Tuple[List[str], List[str]]:
    """(management, everyone else) a call transcript lists on its first pages, names as norm_name gives them. An entry is a line, or a part
    of a line that starts with a title (Mr., Ms. ...), under a "Management" heading (the heading's own line included) up to the next
    heading; the moderator's and the analysts' entries are everyone else. Pure: tested."""
    mgmt: List[str] = []
    rest: List[str] = []
    where: Optional[List[str]] = None
    for raw in str(first_pages or "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m_in, m_out = _HEAD_MGMT.match(line), _HEAD_OUT.match(line)
        if m_in and (m_in.group(0).strip() or line.lower().startswith("management")):
            where, line = mgmt, line[m_in.end():]
        elif m_out:
            where, line = rest, line[m_out.end():]
        if where is None or not line.strip():
            continue
        pieces = re.split(r"(?=\b(?:Mr|Ms|Mrs|Dr|Shri|Smt|MR|MS|MRS|DR|SHRI|SMT)\.?\s)", line) if _TITLE.search(line) else [line]
        for p in pieces:
            low = p.strip().lower()
            for word in ("moderator", "analyst", "participant", "operator"):
                if low.startswith(word):
                    where = rest
                    p = re.sub(r"^\s*\w+s?\s*[:\-–]\s*", "", p.strip())
            name, _ = _entry(p)
            n = norm_name(name)
            if 2 <= len(n.split()) <= 5 and not DESIGNATION.search(n) and not _OUTSIDE_FIRM.search(n) \
                    and not re.search(r"\b(?:limited|ltd|relations|investor|participants|call|conference)\b", n):
                where.append(n)
    return mgmt, rest


def management(first_pages: str) -> List[str]:
    """The names a call transcript lists under its management. Pure: tested."""
    return people(first_pages)[0]


def turns(page: str) -> List[Tuple[Optional[str], str, str]]:
    """A transcript page as its speakers' turns: (name, designation, words), a label being a line that starts "Name:", "Mr. Name:" or
    "Name - Designation:"; the words before the page's first label have no speaker (None). Pure: tested."""
    out: List[Tuple[Optional[str], str, List[str]]] = [(None, "", [])]
    for line in str(page or "").split("\n"):
        m = _SPEAKER.match(line)
        if m:
            out.append((m.group(1).strip(), (m.group(2) or "").strip(), [line[m.end():]]))
        else:
            out[-1][2].append(line)
    return [(n, d, "\n".join(w)) for n, d, w in out if "".join(w).strip()]


def _same(a: str, b: str) -> bool:
    x, y = a.split(), b.split()
    return bool(x and y) and (x == y or (len(x) >= 2 and set(x) <= set(y)) or (len(y) >= 2 and set(y) <= set(x)))


def is_management(name: str, designation: str, mgmt: Sequence[str], others: Sequence[str], company_words: Sequence[str]) -> bool:
    """Whether a speaker label is the company's management (rule 2). With a management list, only its names count (a first name alone only
    when it is one listed name's and nobody else's); anyone the call lists under the moderator or the analysts never does. With no list,
    a management designation counts only with no other firm beside it (the company's own name is allowed). Pure: tested."""
    n = norm_name(name)
    if not n or re.search(r"\b(?:moderator|operator|analyst|participant|investor|host)\b", n + " " + designation, re.I):
        return False
    if any(_same(n, o) for o in others):
        return False
    if mgmt:
        if any(_same(n, m) for m in mgmt):
            return True
        if len(n.split()) == 1:
            hits = [m for m in mgmt if n in m.split()]
            return len(hits) == 1 and not any(n in o.split() for o in others)
        return False
    if not DESIGNATION.search(designation or ""):
        return False
    firm = DESIGNATION.sub(" ", designation)
    own = {w.lower() for w in company_words if len(w) > 2}
    words = {w.lower() for w in re.findall(r"[A-Za-z]{3,}", firm)} - {"and", "the", "officer", "chief", "group", "limited", "ltd", "india", "of"}
    return not words or (bool(words & own) and not _OUTSIDE_FIRM.search(firm))


def pick(rows: Iterable[Dict[str, Any]], quarter_end: date, topics: Sequence[str], firsts: Optional[Dict[str, str]] = None,
         company: str = "") -> List[Dict[str, Any]]:
    """The best stated reasons among the pages read: rows {"link", "kind", "filed", "page", "text"} (one page each, its parts joined);
    firsts {link: the first two pages' text} for a transcript's management list; company: the company's name. Pure: tested."""
    want = [(t, TOPICS[t]) for t in topics if t in TOPICS]
    if not want:
        return []
    company_words = [w for w in re.findall(r"[A-Za-z]+", company or "") if w.lower() not in {"ltd", "limited", "india", "the", "and", "of", "co"}]
    last = quarter_end + timedelta(days=WINDOW_DAYS)
    found: List[Tuple[Tuple[Any, ...], Dict[str, Any]]] = []
    seen = set()
    for r in rows:
        link, kind, filed = str(r.get("link") or ""), str(r.get("kind") or ""), r.get("filed")
        try:
            filed_d = filed if isinstance(filed, date) else (date.fromisoformat(str(filed)[:10]) if filed else None)
        except ValueError:
            continue
        if not link.startswith("https://") or not filed_d or not (quarter_end < filed_d <= last):
            continue
        page_text = str(r.get("text") or "")
        transcript = kind == "Call transcript"
        mgmt, others = people((firsts or {}).get(link, "")) if transcript else ([], [])
        parts = turns(page_text) if transcript else [(None, "", page_text)]
        for name, desig, words in parts:
            speaker = None
            if transcript:
                if name is None or not is_management(name, desig, mgmt, others, company_words):
                    continue                    # an analyst's or the moderator's words, or a speaker that can't be told: left out
                speaker = _TITLE.sub("", name, count=1).strip() + (f", {desig}" if desig else "")
            for s in sentences(words):
                n = len(s.split())
                if not (MIN_WORDS <= n <= MAX_WORDS) or s.endswith("?") or s in seen:
                    continue
                subj = subject(s)
                at = [(m.start(), t) for t, rx in want for m in [rx.search(subj)] if m]
                topic = min(at)[1] if at else None          # the measure must be the subject (the coordinator's third review, 2)
                if topic and (_NOT_SUBJ.search(subj) or re.search(r"\b(?!our\b)(\w+)(?:'s|’s|s')(?!\w)", subj) and not any(
                        w.lower() in {c.lower() for c in company_words} for w in re.findall(r"(\w+)(?:'s|’s|s')(?!\w)", subj))):
                    topic = None                            # an order book, tax, or someone else's measure ("our customers' sales")
                if topic == "costs" and re.search(r"\b(?:rates?|prices?|index|indices|tariffs?|premiums?)\b", subj, re.I):
                    topic = None                            # "Truck freight rates rose": a price, not the company's own cost (5th review)
                if topic and not _PART.search(subj) and any(w.lower() not in _MEASURE_CAPS and w.lower() not in {c.lower() for c in company_words}
                                                            for w in re.findall(r"(?<!^)\b[A-Z][A-Za-z]+\b", _LEAD.sub("", subj).strip())):
                    topic = None                            # "Rail Components EBIT margin": a segment's measure without the word
                if not topic or not CAUSE.search(s) or NEGATED.search(s) or GUIDANCE.search(s) or POLICY.search(s) or CALL.search(s):
                    continue
                cause = CAUSE.search(s)
                if not about_this_quarter(s, quarter_end) or not names_this_quarter(s, quarter_end) or BROAD.search(s) \
                        or (cause and _WHOLE_PRODUCT.search(s[:cause.start()])):
                    continue
                own = whose(s, company_words, subj)
                lead = lead_in(s, company_words)
                if own is None or lead is None:
                    continue
                if lead:
                    own = (True, lead)              # "In the Pipes segment, ...": that segment's
                way, against = direction(s, dict(want)[topic], quarter_end, topic)
                if way == NOT_TOLD or against == NOT_TOLD:
                    continue                        # the positive rule: only with the way the measure moved and what against (4th review, 1)
                seen.add(s)
                figures = bool(re.search(r"\d", s))
                score = (way == NOT_TOLD, own[1] is not None, -sum(1 for _, rx in want if rx.search(s)), not figures, KIND_RANK.get(kind, 3),
                         -filed_d.toordinal(), int(r.get("page") or 0))
                found.append((score, {"text": s, "kind": kind, "filed": filed_d.isoformat(), "page": int(r.get("page") or 0), "link": link,
                                      "topic": topic, "scope": own[1] or "company",
                                      **({"direction": way} if way != NOT_TOLD else {}), **({"against": against} if against != NOT_TOLD else {}),
                                      **({"speaker": speaker} if speaker else {})}))
    found.sort(key=lambda x: x[0])
    out: List[Dict[str, Any]] = []
    for _, item in found:                   # one per topic first, best first; then the rest
        if all(o["topic"] != item["topic"] for o in out):
            out.append(item)
    for _, item in found:
        if item not in out:
            out.append(item)
    return out[:MOST]


def agrees(item: Dict[str, Any], direction: Optional[str], against: Optional[str], symbol: str = "") -> bool:
    """The caller's rule (the coordinator's fourth review, 5): a stated reason is shown as THE reason only when its direction and its comparison
    are those of FinLit's own figure for that measure, quarter and comparison ("up"/"down", "year"/"quarter"); otherwise it is dropped and the
    drop logged (the symbol, topic and the two directions; never any member's words). Pure apart from the log: tested."""
    ok = bool(direction) and bool(against) and item.get("direction") == direction and item.get("against") == against
    if not ok:
        log.info("ask reasons: a stated reason dropped for %s (%s): it says %s against %s, FinLit's figure %s against %s", symbol or "?",
                 item.get("topic"), item.get("direction"), item.get("against"), direction, against)
    return ok


SQL = ("SELECT link, kind, filed, page, part, text FROM doc_passages WHERE symbol = $1 AND filed > $2 AND filed <= $3 AND kind = ANY($4) "
       "ORDER BY link, page, part LIMIT $5")
NAME_SQL = "SELECT name FROM companies WHERE symbol = $1"


async def reasons(pool_or_store: Any, sym: str, quarter_end_iso: str, topics: Sequence[str]) -> List[Dict[str, Any]]:
    """At most 4 stated reasons for the quarter ending quarter_end_iso, best first (see the module); [] on any fault or when none is held."""
    try:
        qe = date.fromisoformat(str(quarter_end_iso)[:10])
        pool = getattr(pool_or_store, "pool", pool_or_store)
        if pool is None or not sym or not topics:
            return []
        async with pool.acquire() as conn:
            got = await conn.fetch(SQL, str(sym).upper(), qe, qe + timedelta(days=WINDOW_DAYS), list(KINDS), ROWS)
            try:
                company = str(await conn.fetchval(NAME_SQL, str(sym).upper()) or "")
            except Exception:  # noqa: BLE001
                company = ""
        pages: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for r in got:
            key = (r["link"], int(r["page"]))
            p = pages.setdefault(key, {"link": r["link"], "kind": r["kind"], "filed": r["filed"], "page": int(r["page"]), "text": ""})
            p["text"] += ("\n" if p["text"] else "") + str(r["text"] or "")
        firsts: Dict[str, str] = {}
        for (link, page), p in sorted(pages.items()):
            if p["kind"] == "Call transcript" and page <= 2:
                firsts[link] = firsts.get(link, "") + "\n" + p["text"]
        return pick(pages.values(), qe, topics, firsts, company or str(sym))
    except Exception:  # noqa: BLE001
        log.warning("ask reasons: the stated reasons could not be read", exc_info=True)
        return []
