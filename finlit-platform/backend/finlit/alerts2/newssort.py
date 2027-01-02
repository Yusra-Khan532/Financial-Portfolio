"""Which of the 10 kinds of company news a filing is, how large it is, and the plain sentence for it (the pack's alert-rules.md, section 4).

    sort(category, title, text)   the exchange's category first, then the words of the filing. Gives a kind, LEFT_OUT or NOT_SURE, with the reason.
    amount(text, about)           the size in rupees crore, only when the filing names one amount for it
    said(...)                     "won a ₹340 Cr order, 9% of last year's sales": the fact and its size, no view

By rules alone: no outside model is asked, and nothing is made up. What the rules cannot tell goes to the review list (NOT_SURE), never to a member.
Promoter sales and pledges come from the insider trades FinLit already reads (news.py), so their filings are left out here.
"""
from __future__ import annotations

import re
import unicodedata
from typing import List, NamedTuple, Optional, Tuple

from .text import crore, number

LEFT_OUT, NOT_SURE = "left_out", "not_sure"
Rx = re.Pattern


def _rx(p: str) -> Rx:
    return re.compile(p, re.I)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


class Sorted(NamedTuple):
    kind: str
    what: str = ""              # which of the sentences (said) fits
    why: str = ""               # left out, or in the review list, because ...
    read: bool = False          # the filing itself must be read: the exchange's line says too little


# ------------------------------------------------------------------------------------------------------------------ left out, by category or by words

# Whole categories the rules name as left out, or that never hold one of the 10 kinds
ROUTINE = _rx(r"^(trading window|analysts?/institutional|investor presentation|copy of newspaper|newspaper|shareholders? meeting|agm/egm|agm|egm|postal ballot|esop|esos|"
              r"allotment of securities|issue of securities|certificate under|record date|book closure|dividend|board meeting$|committee meeting|monthly business|address change|"
              r"registrar|spurt in volume|price movement|news verification|rumour verification|annual report|business responsibility|trading plan|product launch|demise|"
              r"change in company secretary|options to purchase|corrigendum|amendment to|integrated filing|clarification\W{0,3}financial|reply to clarification|result$|results$|financial results?|"
              r"post buy.?back|public announcement|related party|rights issue|qualified institutional|preferential|loss of share|issue of duplicate|statement of (deviation|investor)|investor complaints|"
              r"shareholding pattern|corporate governance|utilisation|interest (payment|rate)|redemption|payment of interest|change in registrar|appointment$|"
              r"insider trading|disclosure under sebi takeover|sdd|structural digital|stock split|sub.?division|credit rating\W{0,2}new|memorandum of|arrangements? for|"
              r"monitoring agency|giving guarantees|scheme of arrangement - compliance|reg\. ?\d+)")
ROUTINE_WORDS = _rx(r"trading window|newspaper|postal ballot|e-?voting|schedule of (?:analyst|investor|meet|con)|(?:analysts?|investors?)\W.{0,30}\b(?:meet|call|conference|presentation)|transcript|"
                    r"(?:audio|video) recording|investor presentation|press conference|notice of (?:the )?(?:annual|extra|court|nclt)|annual general meeting|extra.?ordinary general|scrutini[sz]er|voting results|"
                    r"esop|esos|employee stock|loss of (?:share|certificate)|duplicate (?:share|certificate)|certificate under|regulation 74|regulation 7\(3\)|regulation 40|structured digital|"
                    r"record date|book closure|dividend|allotment of|sub.?division|stock split|split of (?:equity )?shares|change (?:in|of) (?:the )?(?:name|address|registered office|website|corporate identi)|"
                    r"corporate governance|investor (?:complaint|grievance)|re-?lodge?ment|interest payment|redemption of|"
                    r"regulation (?:29|31|7\s?\(2\)|10\s?\()|insider trading|substantial acquisition of shares|creation of pledge|pledge|encumbrance")
GENERIC = _rx(r"^\s*(?:updates?|general updates?|general|others?|press release|outcome of (?:the )?board meeting.{0,40}|disclosure (?:under|of|pursuant).{0,160}regulation 30.{0,120}|"
              r"intimation (?:under|pursuant).{0,160}regulation 30.{0,120}|announcement under regulation 30.{0,80}|disclosure of material issue|news|company update)\W*$")

# ------------------------------------------------------------------------------------------------------------------ the 10 kinds, in words

_OPEN_CASE = r"(?:section (?:7|9|10|95)\b.{0,60}(?:insolvency|ibc|code)|(?:admi(?:tted|ssion|tting)|commence(?:ment|d)|initiat(?:ion|ed)|order).{0,80}(?:corporate )?insolvency|insolvency (?:petition|application)|"\
             r"(?:petition|application).{0,80}(?:insolvency|\bibc\b)|(?:approv|reject)\w+.{0,40}resolution plan|resolution plan.{0,60}(?:approv|reject)|liquidation (?:order|process|of the company)|"\
             r"(?:dismiss|withdraw|set aside|stay)\w*.{0,80}(?:insolvency|cirp|petition))"
FRAUD: List[Tuple[str, Rx]] = [
    ("forensic", _rx(r"forensic audit")),
    ("default", _rx(r"defaults? (?:on|in|of) (?:the )?(?:pay|re-?pay|loan|interest|principal|debt|servic)|default\w* .{0,60}(?:repayment|payment of (?:interest|principal)|loans?\b|debentures?|ncds?\b|bank)|"
                    r"(?:loan|payment|debt)s? defaults?|wil?lful defaulter|classified as (?:an? )?(?:npa|non.?performing)|fraud/default|non.?payment of (?:interest|principal)|delay in (?:re)?payment of (?:interest|principal)")),
    ("arrest", _rx(r"\barrest(?:ed|s)?\b")),
    ("fraud", _rx(r"\bfrauds?\b|\bfraudulent|embezzle|misappropriat|siphon|classified .{0,30}as fraud")),
    ("insolvency", _rx(_OPEN_CASE)),
]
_COC = _rx(r"committee of creditors|\bcoc\b|resolution professional|list of creditors|expression of interest|monitoring committee|claims? received|post.?facto")
NO_FRAUD = _rx(r"fraud(?:s)?/default/arrest.{0,20}(?:nil|not applicable)|no (?:fraud|default)|anti.?fraud|fraud (?:prevention|awareness|alert|detection)|not (?:a |been )?default|fraudulent (?:calls?|messages?|apps?|whatsapp|social|websites?|links?|profiles?)|"
                  r"impersonat|caution|resolved default|nil default|without (?:any )?default|default in (?:the )?payment of (?:fines|penalt)")

_LEAVES = r"(?:resign\w*|remov(?:al|ed)|step(?:s|ped|ping)? down|quit\w*|vacat\w+|cessation|ceas\w+|relinquish\w*|terminat\w+)"
ROLES: List[Tuple[str, Rx]] = [
    ("auditor", _rx(r"statutory auditors?|(?<!internal )(?<!cost )(?<!secretarial )(?<!tax )\bauditors?\b(?! committee)")),
    ("CFO", _rx(r"chief financial officer|\bcfo\b")),
    ("CEO", _rx(r"chief executive officer|\bceo\b")),
    ("managing director", _rx(r"(?<!deputy )(?<!joint )(?<!former )managing director|\bcmd\b|(?<![a-z.])\bmd\b")),
]
NOT_THE_TOP = _rx(r"(?:internal|cost|secretarial|tax|concurrent|branch) auditors?|deputy (?:cfo|ceo|chief|managing)|subsidiar|non.?executive|independent director|senior management|company secretary|compliance officer")
NORMAL_END = _rx(r"retire\w*|superannuat\w+|(?:completion|end|expiry|conclusion) of (?:\w+ ){0,3}(?:term|tenure|contract|office)|(?:term|tenure).{0,30}(?:complet|end|expir|conclu)\w+|rotation|second term|"
                 r"cessation of (?:\w+ )?(?:term|tenure)|re-?designat\w+|re-?appoint\w+|elevat\w+|demise|\bdeath\b|passed away")
LEAVES = _rx(_LEAVES)

ACTION: List[Tuple[str, Rx]] = [
    ("search", _rx(r"search (?:and|&) seizure|\bsearch(?:es)?\b.{0,60}(?:income.?tax|gst|\bed\b|enforcement|premises|customs|cbi|department)|(?:income.?tax|enforcement|gst|customs|dggi).{0,60}\bsearch(?:es)?\b|\braids?\b|survey (?:operation|action|under section 133|by the income)")),
    ("agency", _rx(r"enforcement directorate|\bcbi\b|central bureau of investigation|\bsfio\b|serious fraud|provisional attachment|\bpmla\b")),
    ("sebi", _rx(r"(?:order|penalty|show.?cause|settlement|adjudicat\w+|direction|warning|administrative|ex.?parte|investigation)\b.{0,90}(?:\bby\b|\bfrom\b|\bof\b|issued|passed).{0,25}(?:\bsebi\b|securities and exchange board)(?!.{0,6}\()|"
                 r"(?:\bsebi\b|securities and exchange board of india)(?! ?\()\W{0,12}.{0,40}(?:has )?(?:passed|issued|imposed|levied|initiated|show.?cause|penalty|order\b|adjudicat|warning|administrative)")),
]
TAX = _rx(r"(?:income.?tax|\bgst\b|goods (?:and|&) services tax|customs|excise|service tax|\bvat\b|cgst|sgst|igst|sales tax|commercial tax|entry tax|stamp duty|assessment order|demand (?:notice|order)|tax demand|penalt|\bfines? (?:of|levied|imposed|amount|under)|show.?cause)")
WITH_TAX = _rx(r"\(?\b(?:incl\w*|excl\w*|plus|including|with|without|net)\b\.? ?(?:of )?(?:all )?(?:applicable )?(?:the )?(?:gst|goods (?:and|&) services tax|taxes|tax|duties)\b\)?")
COURT = _rx(r"(?:supreme|high|district|sessions|civil|city|commercial) court|\bnclt\b|\bnclat\b|national company law|tribunal|arbitra\w+|consumer (?:disputes|commission)|competition commission|\bcci\b|\brbi\b|reserve bank")
FAVOUR = _rx(r"in favou?r of (?:the )?(?:company|us|\w+ limited)|refund|quash|set aside|dropp?ed|relief|allowed the appeal|nil demand|deleted|vacated|withdrawn|exempt\w*|no (?:penalty|demand)")
SMALL_FINE = _rx(r"(?:nse|bse|stock exchanges?|national stock exchange|sop)\b.{0,90}\b(?:fine|penalt)|\b(?:fine|penalt)\w*.{0,90}(?:nse|bse|exchanges?)\b|waiver of (?:the )?fine")

RATING = _rx(r"credit rating|\bratings?\b.{0,80}(?:crisil|icra|care\b|india ratings|ind-ra|acuite|brickwork|infomerics|moody|fitch|s ?& ?p|s&p|standard)|(?:crisil|icra|care|india ratings|ind-ra|acuite|brickwork|infomerics|moody\W?s?|fitch)\b.{0,90}\brating")
CUT = _rx(r"downgrad\w*|outlook.{0,60}(?:revised|changed|moved|from).{0,60}negative|(?:stable|positive) to (?:.{0,20})negative|rating watch with negative|issuer not co.?operating|lowered|\b(?:crisil|icra|care|ind|acuite|bwr|ivr)\s?\[?(?:d|c)\b(?![a-z])")
NOT_CUT = _rx(r"re-?affirm\w*|upgrad\w*|assigned|retained|no change|withdrawn|revised upward|improv\w*|(?:negative|stable) to (?:stable|positive)")
GRADES = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-", "C+", "C", "C-", "D"]
_G = r"(?:\[?(?:crisil|icra|care|ind|acuite|bwr|ivr)\]?\s*)?\[?((?:AAA|AA|A|BBB|BB|B|C|D)[+-]?)\b(?![a-z\d])"
FROM_TO = re.compile(r"\bfrom\W{0,4}" + _G + r".{0,60}?\bto\W{0,4}" + _G, re.I)
TO_FROM = re.compile(r"(?:revised|downgraded|lowered|changed)\b.{0,40}?\bto\W{0,4}" + _G + r".{0,60}?\bfrom\W{0,4}" + _G, re.I)

BUYBACK = _rx(r"buy.?back")
BONUS = _rx(r"bonus (?:issue|shares?|equity)|issue of bonus|\bbonus\b")
APPROVED = _rx(r"(?:approv|recommend|declar)\w*")
ONLY_CONSIDER = _rx(r"(?:to|will|shall|proposal to|for) (?:inter.?alia.{0,20})?consider|to be held|(?:proposal|proposed).{0,20}(?:buy.?back|bonus)|intimation of (?:the )?board|board meeting (?:to be|is scheduled|will be)")
LATER_STEP = _rx(r"letter of offer|public announcement|post.?buy.?back|extinguish|tender(?:ing)? period|entitlement|settlement|allot\w+|in.?principle|listing approval|trading approval|shareholders'? approval|extra.?ordinary|\begm\b|draft letter|"
                 r"certified|special resolution|clos(?:ure|ing) of (?:the )?buy.?back|daily report|merchant banker|credit of bonus|fraction|record date|committee|communication|e-?mail|completion")

ORDER = _rx(r"(?:work|purchase|supply|export|service|repeat|new|significant|major|large|domestic|international|epc|first|multiple|various|additional|\bloa?\b|\bloi\b|of|an|the|worth|bag\w*|secur\w*|receiv\w*|win\w*|won) orders?\b|letters? of (?:award|acceptance|intent)|\bloas?\b|\blois?\b|"
            r"notifications? of award|contracts?\b|bagging|order win|work awarded|awarded (?:a|the|an)|purchase orders?|work orders?|\btender\b|emerged as")
WON = _rx(r"\bbag\w*|\bsecur(?:e|es|ed|ing)\b|receiv\w*|receipt|\bw[io]ns?\b|award\w*|obtain\w*|\bgets?\b|\bgot\b|letters? of (?:award|acceptance|intent)|\bloas?\b|inks?\b|sign\w*")
LOST = _rx(r"(?:cancel|terminat|rescind|withdraw|annul|revok|foreclos|short.?clos)\w*.{0,80}(?:\border|contract|letter of (?:award|acceptance)|\bloa\b|agreement|work)|(?:\border|contract|letter of (?:award|acceptance)|\bloa\b).{0,60}(?:cancel|terminat|rescind|annul|revok|foreclos|short.?clos)\w*")
NOT_ORDER = _rx(r"(?:award(?:ing)?|placement|placing|issu\w+)(?: of|/awarding of)? (?:the |a )?(?:purchase |work )?(?:orders?|contracts?)(?:\(s\))? (?:to|by the company to|on)\b|placement\W{0,2}/?\W?award|lowest bidder|\bl-?1\b|corrigendum|order book|orders? (?:passed|of (?:the )?(?:hon|nclt|nclat|court|tribunal|sebi|gst|income|assess|adjudic|commissioner))|(?:court|tribunal|nclt|nclat|gst|tax|sebi|assessment|adjudication|penalty|demand|appellate|appeal) orders?|order.{0,30}(?:under|u/s) section|"
                r"order copy|certified copy|contract notes?|contract labou?r|in order to|bid (?:submission|participat)")

DEAL = _rx(r"acqui(?:re|red|res|ring|sition)\b|amalgamation|\bmerg(?:er|e|ed|ing)\b|demerg\w+|slump sale|divest\w*|disinvest\w*|sale of (?:.{0,40})?(?:business|undertaking|division|subsidiary|stake|unit|shareholding|equity|plant)|hive.?off|share purchase agreement|business transfer|takeover|"
           r"open offer|sale or disposal|joint venture|buy(?:s|ing)? .{0,30}stake")
IN_HOUSE = _rx(r"\bpromoters?\b|\bwholly\b|warrants?|debentures?|bulk deal|(?:through|on) (?:the )?stock exchange|shares of the company|listed subsidiary of the company|its (?:material |existing )?subsidiary|wholly.?owned|incorporat\w+|step.?down|infus\w+|rights (?:issue|basis)|subscription (?:to|of)|further investment|additional investment|strike.?off|striking off|newly formed|group captive|special purpose|\bspv\b|open market|solar|renewable|captive")
DEAL_STEP = _rx(r"corrigendum|certified (?:true )?copy|hearing|\bnotice\b|meeting of (?:the )?(?:equity|secured|unsecured|creditors|shareholders)|filing of|\bfiled\b|observation letter|no.?objection|effective date|record date|dispens\w+|convened|extension|status|earn.?out|\btranche|faqs?|appointed date|withdraw|\bamend|\bupdates?\b|clarification|recommendations?")

PLANT_WORD = r"(?:plants?|factor(?:y|ies)|units?|facilit(?:y|ies)|mills?|mines?|refiner(?:y|ies)|smelter|furnace|kiln|works|production|manufacturing|operations|lines?|warehouse|premises|project|capacity)"
PLANT: List[Tuple[str, Rx]] = [
    ("fire", _rx(r"\bfire\b.{0,80}(?:incident|broke|accident|at |in )|(?:incident|outbreak|accident) of fire|\bexplosion\b|\bblast\b(?! furnace)")),
    ("strike", _rx(r"(?:workers?|labou?r|employees?|workmen|union|illegal).{0,40}\bstrike\b|\bstrike\b.{0,50}(?:workers?|workmen|plant|factory|unit)|lock.?out")),
    ("shut", _rx(r"(?:shut.?down|clos(?:ure|ing|ed)|suspen(?:sion|ded)|stoppage|halt\w*|disrupt\w*|discontinu\w+|cessation).{0,70}" + PLANT_WORD + "|" + PLANT_WORD + r".{0,50}(?:shut.?down|suspended|closed|stopped|halted)")),
    ("start", _rx(r"(?:commence\w*|start\w*|commission\w*|inaugurat\w*|begins?|began|operationali[sz]\w*).{0,90}" + PLANT_WORD + "|" + PLANT_WORD + r".{0,60}(?:commenced|commissioned|started|operational)")),
]
NOT_PLANT = _rx(r"letters? of (?:award|acceptance|intent)|e-?commerce|season|crushing|insurance|claim|resum\w+|restor\w+|re-?start\w*|update on|expected|propos\w+|planned (?:maintenance|shut)|annual maintenance|maintenance shutdown|strike.?off|striking off|notice of strike|bank\w* .{0,60}(?:unions?|strike|association)|all.india.{0,40}(?:employees|strike)|fire (?:protect|safety|fight|drill|noc)|showroom|branch(?:es)?\b|\bstores?\b|"
                 r"outlets?|clinic|diagnostic cent|restaurant|hotel")

LICENCE_TOPIC = _rx(r"(?:us ?fda|u\.s\. ?f|food and drug|\banda\b|\bnda\b|cdsco|\bdcgi\b|anvisa|mhra|\bedqm\b|\bcep\b|drug controller|marketing authori[sz]ation|(?:banking|telecom|mining|nbfc|manufacturing|insurance|broking|small finance|payment) licen[cs]e|licen[cs]es?\b|"
                    r"certificate of registration|(?:environment\w*|forest) clearance|mining lease|letter of intent for (?:the )?mine|key licen[cs]es|payment aggregator|in.?principle approval.{0,40}(?:rbi|reserve bank))")
GRANT = _rx(r"receiv\w*|grant\w*|approv\w*|obtain\w*|secur\w*|award\w*|issu\w*|accord\w*")
_TAKEN, _PAPER = r"(?:cancel|suspen|revok|revoc|withdraw|surrender|reject|refus|terminat)\w*", r"(?:licen[cs]e|approval|registration|permission|lease|authori[sz]ation)"
LICENCE_GONE = _rx(rf"{_TAKEN}.{{0,60}}{_PAPER}|{_PAPER}.{{0,60}}{_TAKEN}|import alert|complete response")
NOT_LICENCE = _rx(r"trading (?:approval|of)|for (?:the )?trading|listing|\brera\b|consent to|terms of reference|renew\w*|extension|inspection|study may proceed|options|non.?compliance report|establishment inspection|\beir\b|form.?483|observations?|trademark|patent|certificate under|licen[cs]e agreement|leave and licen[cs]e|licen[cs]ing agreement|software|brand|\biso\b|gmp|audit|dumping|amendment")

HEAD_MAX = 320
# "... under Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015": the rule a filing is made under, not an act of SEBI
RULE_NAME = _rx(r"(?:(?:under|pursuant to|as per|in terms of|of)\W{1,3}(?:the )?)?(?:regulations? [\d(), &/a-c]{1,40}(?:of|under) (?:the )?)?[\"'“”(]{0,3}(?:\bsebi\b|securities and exchange board of india)\W{0,5}(?:lis\w*|lodr|prohib|substantial|issue of|deposit|delist|buy|master|sast|pit\b|icdr|regulation)"
                r".{0,70}?(?:regulations?\W{0,3}(?:19|20)\d\d|regulations?\b|\)|”|$)")


def _roles(t: str) -> Optional[str]:
    for name, rx in ROLES:
        if rx.search(t):
            return name
    return None


def graded(t: str) -> Optional[bool]:
    """True when a rating went down a grade ("from A- to BBB+"), False when it did not, None when the words name no two grades."""
    for rx, flip in ((FROM_TO, False), (TO_FROM, True)):
        m = rx.search(t)
        if m and m.group(1).upper() in GRADES and m.group(2).upper() in GRADES:
            a, b = (GRADES.index(m.group(i).upper()) for i in ((2, 1) if flip else (1, 2)))
            return b > a
    return None


def plain(text: Optional[str]) -> str:
    """The words on one line, with the joined letters many of these files use put back: "Regula\u019fon" -> "Regulation", "Le\u01a9er" -> "Letter"."""
    t = unicodedata.normalize("NFKC", (text or "").replace("\ufffd", "ti").replace("\u019f", "ti").replace("\u01a9", "tt").replace("\u01ab", "tti"))
    return re.sub(r"\s+", " ", t).strip()


def _clean(title: str, category: str = "") -> str:
    """The exchange's sentence without its frame: "X Limited has informed the Exchange about Y" -> "Y"."""
    t = re.sub(r"\s+", " ", title or "").strip()
    t = re.sub(r"^.{0,140}?\b(?:has|have) (?:informed|submitted|intimated)(?: to)?(?: the)?(?: stock)? ?(?:exchanges?)?\W{0,4}(?:about|regarding|that|,|a copy of)?\s*", "", t, count=1, flags=re.I) or t
    # the category once more in front says nothing new; a long one is cut in the middle of a word
    a, b = _norm(category), _norm(t)
    if len(b) > 20 and a.startswith(b):
        return ""
    words = [re.escape(w) for w in a.split()]
    return re.sub(r"^\W*" + r"\W+".join(words) + r"\W*", "", t, count=1, flags=re.I) if words else t


def sort(category: Optional[str], title: Optional[str], text: Optional[str] = None) -> Sorted:
    """The kind of one filing. `text` is the filing's own words when they were read; without them a filing whose line says too little asks to be read."""
    cat, head = re.sub(r"\s+", " ", category or "").strip(), _clean(title or "", category or "")
    body = plain(text)
    if body and (not head or GENERIC.match(head)):
        head = body[:HEAD_MAX]                                                          # the exchange's line says nothing: the filing's own opening does
    t = f"{head}. {body}".strip(". ") if body else head
    c = cat.lower()
    bare = not body and (not head or bool(GENERIC.match(head)))

    strong = _rx(r"fraud|default(?!.{0,40}(?:fines|dues))|insolvency|forensic").search(c)
    if ROUTINE.match(cat) and not strong:
        return Sorted(LEFT_OUT, why="category")

    # 1 fraud, loan default, insolvency: looked for first and everywhere, so that none is hidden behind a mild heading
    if not NO_FRAUD.search(t):
        for what, rx in FRAUD:
            if rx.search(head) or (strong and what == "forensic" and "forensic" in c) or (body and (strong or c.startswith(("action", "general", "update", "company update", "outcome", "pendency", "others", "disclosure"))) and rx.search(body)):
                if what in ("default", "insolvency") and _COC.search(head) and not _rx(_OPEN_CASE).search(head):
                    return Sorted(LEFT_OUT, why="a step inside a case that is already open")
                return Sorted("fraud", what)
    if strong:
        if ROUTINE_WORDS.search(head) or _rx(r"financial results|board of dir").search(head):
            return Sorted(LEFT_OUT, why="a routine filing")
        if _COC.search(t):
            return Sorted(LEFT_OUT, why="a step inside a case that is already open")
        return Sorted(NOT_SURE, "fraud", "The filing does not say plainly what happened", read=not body)

    # 2 who left
    people = re.match(r"(?:resignation|cessation|change in (?:management|director|auditor)|retirement|removal)", c)
    if people or LEAVES.search(head) and (_roles(head) or "auditor" in head.lower()):
        where = (head if _roles(head) or not body else t) or cat              # "Resignation of Statutory Auditor" can be all there is
        role = _roles(NOT_THE_TOP.sub(" ", where)) if not _rx(r"subsidiar").search(where) else None
        if NORMAL_END.search(where) and not _rx(r"resign").search(where):
            return Sorted(LEFT_OUT, why="a normal end of the term")
        if role and LEAVES.search(where + " " + c) and not c.startswith("appointment"):
            if _rx(r"resign|remov|step(?:s|ped|ping)? down|quit|terminat|relinquish").search(where + " " + c):
                return Sorted("resignation", role)
            return Sorted(NOT_SURE, "resignation", f"The {role} has left; the filing does not say why", read=not body)
        if people and bare and not c.startswith("change in director") and not NOT_THE_TOP.search(where):
            return Sorted(NOT_SURE, "resignation", "The filing does not say who left", read=True)
        if people:
            return Sorted(LEFT_OUT, why="not the auditor, CEO, MD or CFO")

    # 3 rating
    if _rx(r"\besg\b").search(head):
        return Sorted(LEFT_OUT, why="not a credit rating")
    if c.startswith("credit rating") or RATING.search(head):
        g = graded(t)
        if g or (g is None and CUT.search(t) and not (NOT_CUT.search(t) and not _rx(r"downgrad").search(t))):
            return Sorted("rating_cut", "outlook" if not g and _rx(r"outlook").search(t) and not _rx(r"downgrad").search(t) else "cut")
        if NOT_CUT.search(t) or g is False or c.endswith("new"):
            return Sorted(LEFT_OUT, why="the rating was not cut")
        return Sorted(NOT_SURE, "rating_cut", "The filing does not say which way the rating went", read=not body)

    # 4 buyback and bonus
    for what, rx in (("buyback", BUYBACK), ("bonus", BONUS)):
        if rx.search(head) or (body and c.startswith(("outcome", what)) and rx.search(body)):
            if LATER_STEP.search(head):
                return Sorted(LEFT_OUT, why="a later step of it")
            if APPROVED.search(t) and not (ONLY_CONSIDER.search(head) and (_rx(r"to be held|is scheduled").search(head) or not _rx(r"approv\w+|held on").search(head))):
                if not body and not _rx(r"approv\w*|recommend\w*").search(head):
                    return Sorted(NOT_SURE, "buyback_bonus", "The filing does not say that the board approved it", read=True)
                return Sorted("buyback_bonus", what)
            if ONLY_CONSIDER.search(t) and not _rx(r"held on|outcome").search(t):
                return Sorted(LEFT_OUT, why="only to be considered")
            return Sorted(NOT_SURE, "buyback_bonus", "The filing does not say that the board approved it", read=not body)

    if ROUTINE_WORDS.search(head):
        return Sorted(LEFT_OUT, why="a routine filing")

    # 5 plants
    plant_cat = c.startswith(("disruption", "commencement", "strikes", "closure of oper")) or c.startswith("capacity addition") and bare
    if plant_cat or not c.startswith(("action", "pendency")) and not TAX.search(head) and not _rx(r"letters? of (?:award|acceptance|intent)").search(head) and any(rx.search(head) for _, rx in PLANT):
        if NOT_PLANT.search(head):
            return Sorted(LEFT_OUT, why="no main plant starts or stops")
        for what, rx in PLANT:
            if rx.search(head) or (body and plant_cat and rx.search(body)):
                return Sorted("plant", what)
        if plant_cat:
            return Sorted(NOT_SURE, "plant", "The filing does not say which plant or what happened", read=not body)

    # 6 orders, before actions: "order" is also a word of the courts
    order_cat = c.startswith(("bagging", "awarding"))
    if order_cat or (ORDER.search(head) and not c.startswith(("action", "pendency")) and not TAX.search(WITH_TAX.sub(" ", head)) and not COURT.search(head)):
        if NOT_ORDER.search(head) and not (order_cat and _rx(r"order book").search(head)):
            return Sorted(LEFT_OUT, why="not an order that was won or lost")
        if LOST.search(head) or (body and order_cat and LOST.search(body[:500])):
            return Sorted("order", "lost")
        if _rx(r"orders? (?:worth|valued|aggregating|of|for)\W{0,3}(?:over |about |approx\w* )?(?:rs|inr|₹|us|\d)").search(head) or WON.search(head) and (order_cat or _rx(r"orders?\b|contracts?\b|letters? of|\bloas?\b|award").search(head)) or order_cat:
            return Sorted("order", "won", read=not body)

    # 7 actions
    if c.startswith(("scheme of arr", "amalgamation")) and COURT.search(head):
        return Sorted(LEFT_OUT, why="a step of a scheme that was told before")
    if c.startswith(("action", "pendency", "delay/default")) or any(rx.search(RULE_NAME.sub(" ", head)) for _, rx in ACTION) or (TAX.search(head) and _rx(r"order|demand|notice|penalt|fine").search(head)) or (COURT.search(head) and _rx(r"order|judge?ment|award|petition").search(head)):
        acts = RULE_NAME.sub(" ", t)
        if _rx(r"exemption").search(head):
            return Sorted(LEFT_OUT, why="in the company's favour, or nothing to pay")
        for what, rx in ACTION:
            if rx.search(acts):
                return Sorted("action", what)
        if SMALL_FINE.search(t):
            return Sorted(LEFT_OUT, why="a fine by the exchange")
        if FAVOUR.search(t):
            return Sorted(LEFT_OUT, why="in the company's favour, or nothing to pay")
        if TAX.search(t):
            return Sorted("action", "tax", read=not body)
        if COURT.search(t):
            return Sorted(NOT_SURE, "action", "A court matter: is it an order against the company or its heads?", read=not body)
        return Sorted(NOT_SURE, "action", "The filing does not say who acted", read=not body)

    # 8 deals
    deal_cat = c.startswith(("acquisition", "amalgamation", "sale or disposal", "scheme of arr", "open offer"))
    if deal_cat or DEAL.search(head):
        if DEAL_STEP.search(head) or IN_HOUSE.search(head) or _rx(r"^\W*(?:joint venture)").search(head):
            return Sorted(LEFT_OUT, why="inside the group, or a step of a deal that was told before")
        if body and IN_HOUSE.search(body[:600]) and not _rx(r"share purchase agreement|slump sale|open offer").search(body):
            return Sorted(LEFT_OUT, why="inside the group")
        if deal_cat or _rx(r"acqui|merge|demerg|slump|divest|sale of|takeover|open offer|share purchase").search(head):
            sold = _rx(r"sale|sell|divest|disinvest|hive|slump|disposal").search(head + " " + c)
            return Sorted("deal", "sold" if sold else "merger" if _rx(r"merg|amalgam").search(head + " " + c) else "bought", read=not body)

    # 9 licences
    if c.startswith("granting") or LICENCE_TOPIC.search(head):
        if NOT_LICENCE.search(head) and not LICENCE_GONE.search(head):
            return Sorted(LEFT_OUT, why="a routine renewal, inspection or agreement")
        if _rx(r"(?:environment\w*|forest) clearance").search(head):
            return Sorted(NOT_SURE, "licence", "A clearance: is it a key licence for the company?")
        if LICENCE_GONE.search(head):
            return Sorted("licence", "lost")
        if GRANT.search(head) and LICENCE_TOPIC.search(t):
            return Sorted("licence", "won")
        if c.startswith("granting"):
            return Sorted(NOT_SURE, "licence", "The filing does not say which licence, or what happened to it", read=not body)

    if bare and not c.startswith(("agreements", "change in director", "retirement")):
        return Sorted(NOT_SURE, "", "The heading says nothing", read=True)
    return Sorted(LEFT_OUT, why="none of the 10 kinds")


# ------------------------------------------------------------------------------------------------------------------ the size

_UNIT = {"crore": 1.0, "crores": 1.0, "cr": 1.0, "crs": 1.0, "lakh": 0.01, "lakhs": 0.01, "lac": 0.01, "lacs": 0.01, "million": 0.1, "mn": 0.1, "billion": 100.0, "bn": 100.0, "": 1e-7}
MONEY = re.compile(r"(?:(?<![a-z])(?:rs|inr)\b\.?|₹|rupees)\s*\.?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(crores?|crs?\b|lakhs?|lacs?|million|mn\b|billion|bn\b)?"
                   r"|(?<![\d,.$€£])(\d[\d,]*(?:\.\d+)?)\s*(crores?|crs?\b|lakhs?|lacs?)\b(?! (?:equity|shares|units|tonn))", re.I)
FOREIGN = re.compile(r"(?:us ?\$|usd|eur|€|£|gbp|aed|jpy|\$)\s*[\d,.]+", re.I)
SIZE_ABOUT = {
    "order": _rx(r"order|contract|letter|\bloa\b|\bloi\b|worth|valu|consideration|amount|award|project cost|aggregat"),
    "deal": _rx(r"consideration|purchase price|enterprise value|valu|cost of acquisition|acqui|sale|sold|worth|amount|slump"),
    "action": _rx(r"demand|penalt|fine|tax|interest|amount|aggregat|total"),
    "fraud": _rx(r"default|outstanding|amount|fraud|principal|loan|debt|claim"),
    "buyback_bonus": _rx(r"buy.?back|aggregat|amount|not exceeding"),
}
SIZE_NOT = _rx(r"order book|turnover|net.?worth|market cap|face value|paid.?up|authori[sz]ed|earnest|security deposit|bank guarantee|performance guarantee|revenue (?:of|for|from)|per share|per equity|each\b|cumulative|so far|during the (?:year|quarter|financial)|last year|previous|refund")
TOTAL = _rx(r"total|aggregat|worth|valued? (?:at|of|around|approx)|order value|contract value|consideration (?:of|is|amount)|size of the|amounting to|cumulatively")


def amount(text: Optional[str], kind: str) -> Optional[float]:
    """The size in rupees crore when the words name one amount for it. Two amounts that differ and no word for the total: not readable (None)."""
    about = SIZE_ABOUT.get(kind)
    if not text or not about:
        return None
    t = re.sub(r"\s+", " ", text)
    near, total = [], []
    for m in MONEY.finditer(t):
        raw, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        digits = raw.replace(",", "")
        v = float(digits) * _UNIT[(unit or "").lower()] if digits.replace(".", "", 1).isdigit() else 0
        before, after = t[max(0, m.start() - 90):m.start()], t[m.end():m.end() + 50]
        before, after = re.split(r"(?<=[a-z)])[.;] (?=[A-Z])", before)[-1], re.split(r"(?<=[a-z)])[.;] (?=[A-Z])", after)[0]
        if v <= 0 or not unit and v < 0.001 or SIZE_NOT.search(before[-45:]) or SIZE_NOT.search(after[:25]) or not about.search(before + " " + after):
            continue
        near.append(v)
        if TOTAL.search(before[-45:]):
            total.append(v)
    for group in (total, near):
        kept = sorted(set(round(v, 4) for v in group))
        if kept and kept[-1] <= kept[0] * 1.02:
            return kept[-1]
    return None


BONUS_RATIO = re.compile(r"(?:ratio of|in the proportion of)?\s*\(?\b(\d{1,2})\s*(?::|for(?: every)?)\s*(\d{1,2})\b", re.I)


# ------------------------------------------------------------------------------------------------------------------ the sentence

BASIS = {"sales": "last year's sales", "profit": "last year's profit", "market_value": "its market value", "company": "the company"}


def share(pct: Optional[float], basis: Optional[str]) -> str:
    """", 9% of last year's sales"."""
    if pct is None or basis not in BASIS:
        return ""
    p = f"{pct:.0f}" if pct >= 10 else number(round(pct, 1))
    return f", {p}% of {BASIS[basis]}"


def said(kind: str, what: str, size: Optional[float] = None, pct: Optional[float] = None, basis: Optional[str] = None, text: str = "") -> str:
    """The sentence that follows the company's name. Each one is a fact of the filing; a reviewer can make it more exact before it is sent."""
    c, tail = crore(size) if size else "", share(pct, basis)
    a = f"a {c}" if c else "an"
    if kind == "fraud":
        return {"forensic": "reported on a forensic audit of its accounts", "default": f"reported a default{' of ' + c if c else ''} on its loans", "arrest": "reported an arrest named in its filing",
                "fraud": f"reported a fraud{' of ' + c if c else ''}", "insolvency": "reported a step in an insolvency case"}[what]
    if kind == "resignation":
        return "said that its statutory auditor has resigned" if what == "auditor" else f"said that its {what} has resigned"
    if kind == "action":
        return {"search": "reported a search by the authorities", "agency": "reported an action by an investigating agency", "sebi": "reported an order or notice from SEBI",
                "tax": f"received {a if c else 'a'} tax demand or penalty{tail}"}.get(what, "reported an order against it")
    if kind == "rating_cut":
        return "had the outlook on its credit rating changed to negative" if what == "outlook" else "had its credit rating cut"
    if kind == "buyback_bonus":
        if what == "buyback":
            return f"said that its board approved a buyback{' of up to ' + c if c else ''}"
        m = BONUS_RATIO.search(text or "")
        return "said that its board approved bonus shares" + (f" ({m.group(1)} for every {m.group(2)})" if m else "")
    if kind == "order":
        return f"{'lost' if what == 'lost' else 'won'} {a} order{tail}"
    if kind == "deal":
        verb = {"sold": "agreed a sale", "merger": "agreed a merger", "bought": "agreed a takeover"}[what]
        return f"{verb}{' worth ' + c if c else ''}{tail}"
    if kind == "promoter":
        p = f"{number(round(pct, 2))}% of the company" if pct is not None else "shares"
        return f"had {p} {'pledged' if what == 'pledge' else 'sold'} by its promoters"
    if kind == "plant":
        return {"start": "started production at a new plant", "shut": "stopped work at a plant", "fire": "reported a fire at one of its sites", "strike": "reported a strike or lockout at a plant"}[what]
    if kind == "licence":
        return "lost a licence or approval" if what == "lost" else "received a licence or approval"
    return ""
