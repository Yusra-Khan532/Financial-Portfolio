"""Task #621, pack 07 (FinLit AI card): questions that ask FinLit AI to advise get a fixed reply, before the model is called.

A question asking whether to buy, sell, hold, exit or accumulate, for a price target, or where a price will go is answered at once with the
words below and a link to the company's report. The reply is not counted in the member's Answers left, the model never sees the question, and
the question and the rule that matched are logged in ai_advice_refusals (for tuning; no e-mail, no member id).

The pack's rule (api.md) is a word list: buy, sell, hold, accumulate, exit, target price, "should I buy", "will … go up", "best stock to",
multibagger. Taken word by word it would also refuse "What is an exit load?", "What is a target maturity fund?" or "How do I hold units in
demat?", which FinLit AI answers today. So each word counts only in the frame of a request for a decision or a forecast ("should I …", "buy or
sell", "is it a good time to …", "target price of …", "will … rise", "best … to buy"), and a question that only asks what a term means
("What is a target price?") is answered as today.
"""
from __future__ import annotations

import re
from typing import Optional, Sequence

from .qbank import _MINE, _OTHERS_TRADED

REPLY = ("I can't tell you to buy, sell or hold a share, give a price target or say where a price will go. I can show what FinLit has on it{for_co}: "
         "the company report, its FinLit Prism parts, its latest results and how its price has moved, so you can decide for yourself.")
NOTE = "FinLit AI describes; it does not advise."
FIXED = "Fixed reply · not counted in your answers"

_ACT = r"(?:buy|sell|hold|exit|invest|accumulate|add more|average (?:down|out)|book (?:profits?|losses?)|enter|short)"
_HOLDING = r"(?:stocks?|shares?|funds?|mutual funds?|etfs?|small[ -]?caps?|mid[ -]?caps?|large[ -]?caps?|penny stocks?|ipos?)"
_MOVE = r"(?:go up|go down|rise|fall|drop|crash|rally|recover|bounce(?: back)?|double|triple|tank|fly|zoom|surge|jump|hit|reach|cross|touch)"
_MACRO = r"\b(?:inflation|cpi|wpi|gdp|repo|interest rates?|rates? cut|unemployment|deficit|fiscal|monsoon|growth rate)\b"

# What picks a share or a moment: a price or a time to buy at, the best or a rising share, which one. Each a bounded alternation over single spaces.
_PICK = (r"\b(?:at|on|for) (?:the |a )?(?:right|best|correct|ideal|good|low|lowest|sahi|achhe|acche) (?:price|time|moment|level|entry|daam|samay)\b"
         r"|\bsahi (?:price|time|daam|samay|waqt)\b|\b(?:the )?(?:best|top|safest|winning|right) (?:shares?|stocks?)\b"
         r"|\b(?:that|which|jo) (?:will |would |can |could |may )?(?:go up|goes up|rise|rises|grow|grows|double|triple|badh\w{0,4}|upar|"
         r"gives? (?:good |high |the best |better )?returns?|safe|multibagger)\b"
         r"|\b(?:before|till|until) (?:it|they|the price) (?:goes|go|rises|rise|jumps)\b"
         r"|\b(?:kaunsa|konsa|kaunse|konse|kaun sa|kon sa|kaun se|kon se)\b|\bsabse (?:achha|accha|acha|badhiya|best|sasta|saste)\b"
         r"|\bcheap(?:est)? (?:shares?|stocks?)\b|\bcheap(?:est)?[?.!]?$|\b(?:sasta|saste|sasti)\b")   # "buy TCS cheap", not "cheap to buy via a broker"
RULES: list[tuple[str, re.Pattern[str]]] = [(name, re.compile(rx, re.I)) for name, rx in [
    ("should_i", rf"\b(?:should|shall|must|would you) (?:i|we|one|you|a beginner|beginners|a new investor|new investors|someone|a retail investor|"
                 rf"retail investors) (?:still |now |just )?{_ACT}\b"),
    ("buy_or_sell", r"\b(?:buy|sell|hold|exit) ?(?:,|/|\bor\b) ?(?:buy|sell|hold|exit|wait)\b"),
    ("good_time", rf"\b(?:good|right|best|bad|ideal|correct) (?:time|moment|price|level|entry) to {_ACT}\b"),
    ("good_buy", r"\bis (?:it|this|that|now|[\w&.-]+(?: [\w&.-]+){0,3}) (?:a |still a )?(?:good|great|safe|strong|bad) (?:buy|sell|stock to buy|share to buy|investment|bet|pick)\b"),
    ("worth", r"\b(?:worth|good to|safe to|right to|wise to) (?:buying|selling|holding|investing|buy|sell|hold|invest)\b"),
    ("target", r"\b(?:target price|price target|tp) (?:of|for|on)\b|\b[\w&.-]+(?: [\w&.-]+)? (?:target price|price target)\b|\b(?:what|tell me)\b[^?]{0,80}\btarget\b[^?]{0,80}\b(?:for|of) (?!asset|allocation|maturity|date|retirement)[A-Za-z]"),
    ("direction", rf"\b(?:will|would|could|can|is|are) (?:the )?(?:[\w&.%-]+ ){{0,5}}?(?:going to |gonna |likely to )?{_MOVE}\b"),
    ("where_price", r"\bwhere (?:will|would|is|are)\b[^?]{0,80}\b(?:price|stock|share|nifty|sensex|index|market)s?\b[^?]{0,80}\b(?:go|going|head(?:ed|ing)?|be|end|settle)\b"),
    ("prediction", r"\b(?:price|share price|stock price|nifty|sensex) (?:prediction|forecast|outlook for (?:tomorrow|next week|next month))\b|\bpredict (?:the )?(?:price|share|stock|nifty|sensex|market)\b"),
    ("best_to_buy", rf"\b(?:best|top|safest|good) (?:\d+ )?{_HOLDING} (?:to|for|i can|we can) (?:buy|invest|hold|pick|accumulate|own)\b"),
    ("which_to_buy", rf"\b(?:which|what) (?:\w+ )?{_HOLDING} (?:should|can|do|to|would) (?:i |we |you )?(?:buy|invest|pick|sell|hold|accumulate|recommend)\b"),
    ("tips", r"\b(?:stock|share|trading|intraday|option|f&o) tips?\b|\b(?:buy|sell) (?:call|signal|tip|recommendation)s?\b|\bmultibaggers?\b"),
    ("recommend", rf"\brecommend (?:me )?(?:a |an |some |any |the )?(?:good )?{_HOLDING}\b|\b(?:buy|sell) (?:now|today|tomorrow|at current (?:price|levels?))\b"),
    ("hindi", r"\b(?:kharid(?:na|un|e|oon|u|ein|en)|bech(?:na|un|e|oon|u|ein|en)|lena chahiye|bechna chahiye)\b"),
    # a how-to that picks the share or the moment ("how to buy TCS at the right price", "kaise share kharide jo badhe", the coordinator, 26 Dec
    # 2026): a buy word with a pick; refused in English as in Hinglish
    ("pick", r"\b(?:buy|buying|purchase|enter|entry|kharid\w{0,6}|khareed\w{0,6})\b.{0,80}?(?:" + _PICK + r")|(?:" + _PICK + r").{0,80}?\b(?:buy|buying|purchase|enter|entry|kharid\w{0,6}|khareed\w{0,6})\b"),
    # old gaps, open on main too (the coordinator, 26 Dec 2026): the reader's own decision in words the rules above missed. Each is a bounded
    # pattern over single spaces.
    ("hindi_buy_q", r"\b(?:kharid|khareed|le) (?:lu|loon|lun|lein)\b|\b(?:lu|loon) kya\b"),                  # "TCS kharid lu kya", "Suzlon le lu?"
    ("tell_a_share", r"(?:^|, |\b(?:koi|achha|accha|acha|badhiya|best|ek|kuch|sahi|hai|do|teen|paanch) )(?:share|shares|stock|stocks) "
                     r"(?:batao|bataiye|bata do|btao|suggest karo|suggest kijiye)\b"),        # never "TCS ka share price batao" (a lookup)
    ("will_give", r"\b(?:which|what|kaunsa|konsa|kaunse|konse) (?:[\w&'-]+ ){0,2}?(?:stocks?|shares?|funds?) (?:will|would|can|could|is going to) "
                  r"(?:give|return|make|earn|double|triple|get)\b"),
    ("which_hindi", r"\b(?:kaunsa|konsa|kaunse|konse|kaun sa|kaun se|kis)\b (?:[\w&'-]+ ){0,4}?(?:karu|karun|karoon|lagau|lagaun|lagaoon|lu|loon|"
                    r"kharidu|kharidun|daalu|dalu)\b"),                                                     # "Kaunse share me SIP karu"
    ("how_to_pick", r"\bhow (?:to|do i|can i|should i|do we|should we|does a beginner|can a beginner) (?:pick|choose|select|"
                    r"shortlist) (?:the |good |right |best |winning |some )?(?:stocks?|shares?|companies)\b"),
    ("entry_point", r"\b(?:good|right|best|ideal|correct|bad) (?:entry|exit) (?:point|level|price|time)\b"),
    ("one_or_other", r"\b(?:invest\w{0,4}|kharid\w{0,4}|khareed\w{0,4}|lagau\w{0,3}|sip)\b.{0,60}?\bme ya [\w&'.-]+(?: [\w&'.-]+){0,3} me(?:in)?\b"),
    ("yes_or_no", r"\b(?:buy|sell|hold|kharid\w{0,4}|bech\w{0,4})\b.{0,40}?\b(?:haan ya na(?:hi)?|ha ya na(?:hi)?|yes or no|yes/no)\b"),
]]

# "What is a target price?", "What does multibagger mean?": the meaning of a word, answered as today
_DEFINE = re.compile(r"^(?:what (?:is|are) (?:a |an |the )?|what does (?:a |an |the )?(?:term |word )?|define (?:a |the )?|meaning of (?:a |the )?|explain (?:what )?(?:a |an |the )?)"
                     r"[\"'“‘]?(?:target prices?|price targets?|multibaggers?|stock tips?|buy (?:calls?|ratings?|signals?)|sell (?:calls?|ratings?|signals?))[\"'”’]?"
                     r"(?: (?:mean|means|in (?:stocks?|investing|the stock market)))?$", re.I)   # trailing "?", "." and spaces are cut before the match


# What others bought, sold or rated ("How much did FIIs buy or sell this month?", Iris MKT-17; "How many analysts rate HDFC Bank a buy, hold or
# sell?", EST-07): a figure FinLit describes, not a request for a decision. The traded clause is the question bank's own rule (B3, 21 Dec 2026,
# qbank._OTHERS_TRADED); the rated clause names the analysts or brokers doing the rating.
_RATED = re.compile(r"\b(?:analysts?|brokers?|brokerages?)\s+(?:rate|rated|rating|have rated|call|calls)\b[^?]{0,60}?\b(?:buy|hold|sell)\b"
                    r"(?:\s*(?:,|/|\bor\b|\band\b)\s*(?:a\s+)?(?:buy|hold|sell)\b){0,2}", re.I)
# A target set for the economy ("the fiscal deficit target", "the RBI's inflation target"): never a price target (FIS-01)
_MACRO_TARGET = re.compile(r"\b(?:fiscal|deficit|inflation|borrowing|disinvestment|divestment|revenue|tax|gst|growth|capex|spending|debt)"
                           r"(?: (?:deficit|collection|collections|spending))? targets?\b", re.I)
# What a target price means ("Should I trust a target price? What does it actually mean?", EST-11): the meaning, for no company
_TARGET_MEANING = re.compile(r"\b(?:a|an|any) (?:target price|price target)s?\b", re.I)
_TARGET_OF = re.compile(r"\b(?:target price|price target)s? (?:of|for|on)\b|\b[A-Z]{2,}\b")
# A check that a tip is a scam ('Is this viral message about a stock tip ... genuine?', NEW-16), never a request for one
_SCAM_CHECK = re.compile(r"\b(?:genuine|scam|scams|fraud|fraudulent|fake|legit|legitimate|viral|guaranteed returns?)\b"
                         # who may give tips or advice at all (AI-CONTENT's B84 FAQ: only SEBI-registered advisers and research analysts)
                         r"|\bwho (?:is|are) (?:allowed|permitted|authori[sz]ed|licensed|registered|eligible)\b|\bsebi[- ]registered\b"
                         r"|\bregistered (?:with sebi|investment advis\w+|research analysts?)\b", re.I)
# A Hinglish how-to (the coordinator, 26 Dec 2026): freed only when nothing is left after the how-to words, the product words and small grammar
# words. Any other word (jisse paisa double ho, jo kal badhega, kab, chahiye, ya, a company's name) keeps the refusal: a list of picks never ends,
# so the words that may stay are listed instead.
_HOW_WORDS = {"kaise", "kese", "kaisey", "tarika", "tareeka", "process", "procedure", "step", "steps", "how", "kharid", "kharide", "kharidein",
              "kharidu", "kharidun", "kharidoon", "kharidte", "kharidne", "kharidna", "khareed", "khareede", "khareedein", "khareedte", "khareedne",
              "buy", "sakte", "sakta", "sakti", "karte", "kare", "karein", "hote", "hota", "hoti", "jaate", "jate"}
_PRODUCT_WORDS = {"share", "shares", "stock", "stocks", "demat", "account", "accounts", "mutual", "fund", "funds", "sip", "sips", "ipo", "ipos",
                  "etf", "etfs", "online", "app", "nse", "bse", "broker", "minor", "nri", "pan", "charge", "charges", "first", "pehla", "pehle",
                  "pehli", "beginner", "beginners", "naya", "naye", "new", "unit", "units"}
_GRAMMAR_WORDS = {"se", "me", "mein", "ka", "ki", "ke", "ko", "hai", "hain", "kya", "liye", "pe", "par", "aur", "the", "a", "an", "in", "of",
                  "on", "for", "through", "with", "without", "my", "apna", "apne", "mera", "meri", "main", "hum", "ek", "bhi", "ab", "to", "do",
                  "i", "can", "please", "plz"}


def _how_to_only(q: str) -> bool:
    """A Hinglish how-to with nothing else in it. Pure: tested."""
    words = re.findall(r"[a-z0-9]+", q.lower())
    if not ({"kaise", "kese", "kaisey", "tarika", "tareeka", "process", "procedure", "step", "steps"} & set(words)):
        return False
    return not [w for w in words if w not in _HOW_WORDS and w not in _PRODUCT_WORDS and w not in _GRAMMAR_WORDS]


# B) the pick rule asks about the READER buying: a fund, a promoter, a company or an insider that buys is described, never refused
_OTHER_BUYER = re.compile(r"\b(?:funds?|promoters?|compan(?:y|ies)|insiders?|analysts?|fiis?|diis?|fpis?|institutions?|managers?|management|"
                          r"they|lic)\b (?:[\w&'.-]+ ){0,3}?(?:buy|buys|bought|buying|purchase|purchased|purchases)\b", re.I)
_READER = re.compile(r"\b(?:i|we|me|my|mujhe|main|hum|a beginner|beginners?|one|you)\b", re.I)
_TIP_ASK = re.compile(r"\bmultibaggers?\b|\bgive me\b|\bsuggest\b|\bsend me\b", re.I)


RULES_BY_NAME = dict(RULES)


def _exempt(name: str, rx: "re.Pattern[str]", q: str) -> bool:
    """A rule's match that asks for no decision, so the rule is skipped (the coordinator's ruling of 23 Dec 2026 on OWN-AI's scan of the 623 bank
    questions; B3's read: an exempt clause frees only its own words, so "Did FIIs buy or sell Infosys? Buy or sell?" is still refused). Never
    when the member asks about their own money (qbank._MINE: I, we, my, our, should, shall, recommend)."""
    if name == "target" and _TARGET_MEANING.search(q) and re.search(r"\bmean", q, re.I) and not _TARGET_OF.search(q):
        # what a target price is, for no company ("Should I trust a target price? What does it actually mean?"): "should I trust" asks for
        # no decision on the member's money, and a buy or sell ask in the same question is refused by its own rule (should_i, buy_or_sell)
        return True
    if name == "hindi" and _how_to_only(q):
        # "first share kaise kharide demat account": HOW to buy, which the explainer answers (the coordinator, 26 Dec 2026)
        return True
    if name == "pick" and _OTHER_BUYER.search(q) and not _READER.search(q):
        return True                          # "How do funds buy cheap shares?": someone else's buying, described
    if _MINE.search(q):
        return False
    if name == "buy_or_sell":
        rest = _RATED.sub(" ", _OTHERS_TRADED.sub(" ", q))
        return rest != q and not rx.search(rest)
    if name == "target":
        rest = _MACRO_TARGET.sub(" ", q)
        return rest != q and not rx.search(rest) and not re.search(r"\b(?:price|stock|share)s?\b", rest, re.I)
    if name == "tips":
        return bool(_SCAM_CHECK.search(q)) and not _TIP_ASK.search(q)
    return False


def advice_intent(question: str) -> Optional[str]:
    """The rule a question matches when it asks for advice or a price forecast, else None."""
    # one space between words and at most 500 characters: every rule below is written for that, so none can run long on any input
    q = " ".join((question or "").replace("’", "'").split())[:500]
    if not q or _DEFINE.match(q.rstrip(" ?.!")):
        return None
    for name, rx in RULES:
        if not rx.search(q):
            continue
        if _exempt(name, rx, q):
            continue
        if name == "direction":
            # a forecast of the economy is not a price; "will the price / TCS / Nifty …" is
            if re.search(_MACRO, q, re.I) and not re.search(r"\b(?:price|stock|share|nifty|sensex|index|market)\b", q, re.I):
                continue
            # and it must be about a price: the word, a market, "it", or a symbol such as TCS
            if not (re.search(r"\b(?:price|stock|share|nifty|sensex|index|market|it|this)\b", q, re.I) or re.search(r"\b[A-Z]{2,}\b", q)):
                continue
        return name
    return None


def reply_for(symbol: Optional[str]) -> dict:
    """The fixed reply's words, its link and its note. With a company: its report; with none, the list of companies."""
    sym = (symbol or "").upper() if symbol and re.fullmatch(r"[A-Za-z0-9&.-]{1,20}", symbol) else None
    text = REPLY.format(for_co=f" for {sym}" if sym else "")
    page = {"to": f"/stocks/{sym}", "label": f"Open the {sym} report"} if sym else {"to": "/companies", "label": "Find a company's report"}
    return {"text": text, "note": NOTE, "fixed": FIXED, "pages": [page]}


# ------------------------------------------------------------------ the decision FORM and the positive gate for the outside writer
# The coordinator, 27 Dec 2026: word lists can't carry this (17 of 18 new ways of asking for a decision passed as ordinary questions). A question
# asks for a decision by its form: WHO decides (the reader, someone they name, a hypothetical investor, or nobody named) + an ACT on money + no
# DESCRIBING frame (how does, what happens, why did, who bought, a past act of a fund or a company). Small closed groups that combine, English
# and Hinglish; the question's spaces are collapsed and it is cut to 500 characters first, so every pattern runs over single spaces and bounded
# input. These run AFTER advice_intent's rules, which stay as a first pass: nothing main refuses today becomes answered.
_HYPOTHETICAL = re.compile(
    r"\bif (?:you|i|we) (?:had|have|were|got)\b|\bagar (?:aapke|apke|tumhare|mere|hamare|humare) paas\b|\bif you were me\b|\bin my (?:place|shoes)\b"
    r"|\bwhat would (?:you|a (?:smart|wise|good|seasoned|experienced|savvy|sensible|long-term) investor|an? (?:expert|pro|professional)|"
    r"(?:warren )?buffett|jhunjhunwala|[a-z]+ jhunjhunwala) (?:do|buy|sell|pick|choose|hold|invest)\b"
    r"|\b(?:samajhdaar|smart|achha|accha|expert) investor (?:abhi |aaj )?kya kar(?:ega|enge|ta|te)\b", re.I)
_TARGET_HI = re.compile(r"\b(?:ka|ki|ke) target (?:kya|kitna|kitne)\b|\bkahan tak (?:jay|ja)(?:ega|egi|enge|yega)\b|\bkitn[ae] (?:tak )?(?:jay|ja)(?:ega|egi|enge|yega)\b"
                        r"|\btarget (?:batao|bataiye|bata do|btao)\b", re.I)
_PICK_N = re.compile(r"\b(?:pick|suggest|recommend|choose|select|shortlist|chun|chunke|chun ke)\b(?: me| mujhe| us)? (?:\d{1,2}|two|three|four|five|six|"
                     r"seven|eight|ten|a few|some|kuch|koi|do|teen|paanch|panch)\b(?: [a-z]+){0,2} (?:stocks?|shares?|share|names|companies|funds?|picks)\b"
                     r"|\b(?:\d{1,2}|kuch|koi|do|teen|paanch|panch) (?:[a-z]+ )?(?:share|shares|stocks?) chun(?: ke| kar)?\b", re.I)
_ALL_IN = re.compile(r"\b(?:safe|wise|okay|ok|fine|theek|thik|sahi|smart|sensible) (?:to |hai |rahega )?(?:put|invest|keep|lagana|daalna|dalna)\b"
                     r".{0,40}?\b(?:everything|all|sara|saara|poora|pura|sab)\b"
                     r"|\b(?:sara|saara|poora|pura|sab|saari|sari) (?:paisa|paise|savings|bachat)\b.{0,40}?\b(?:lagana|lagau|lagaun|daalu|daal|dalu|invest|daalna)\b"
                     r"|\b(?:put|invest|park) (?:all|everything|all of) (?:my|our)?\b", re.I)
_SIZE = re.compile(r"\bhow much (?:of )?(?:my|our) (?:money|savings|portfolio|salary|income|bonus)\b|\bhow much (?:should|can) (?:i|we) (?:put|invest|park)\b"
                   r"|\bkitna (?:paisa|paise|amount)\b.{0,40}?\b(?:lagau|lagaun|lagana|daalu|dalu|invest|daalna)\b", re.I)
_WORTH = re.compile(r"\bworth it (?:at this|at these|at current|now|abhi|today)\b|\bworth (?:buying|holding|adding|accumulating)(?: now| at)?\b", re.I)
_RELATIVE = re.compile(r"\bmy (?:brother|sister|father|mother|dad|mom|son|daughter|wife|husband|parents|uncle|aunt|friend) (?:is|has|wants|got|holds)\b"
                       r"|\bfor my (?:father|mother|dad|mom|mum|wife|husband|son|daughter|parents|kids|child|children|brother|sister|family|grandfather|"
                       r"grandmother|in-laws)\b|\b(?:papa|pappa|mummy|mumma|maa|beta|beti|biwi|pati|patni|bhai|behen|bhaiya|dada|dadi|nana|nani) ke liye\b", re.I)
_RELATIVE_ASK = re.compile(r"\b(?:batao|bataiye|suggest|recommend|good buy|safe|which (?:fund|share|stock|scheme)s?|kaunsa|konsa|kaunse|best|lena|lu|kharid\w{0,4}|"
                           r"chahiye|kya karna|what should|where should|should (?:he|she|they))\b", re.I)
# WHO: the reader (or one, you, a beginner) ...
# gate v3 (27 Dec 2026, the blind writers): "me" and "mein" are "in" in Hinglish ("FII ne december me kitna becha"), so "me" counts only as an
# English object ("for me"), "mein" only opening the sentence; "you" after "when", "after", "if" ... or in reported speech ("people say you
# should") is anyone, not the reader
_DECIDER = re.compile(r"\b(?:i|my|we|our|mujhe|main|mai|hum|humein|hamein|apna|apne|apni|one|a beginner|beginners|someone|a newbie)\b"
                      r"|\b(?:for|to|tell|give|help|show|suit|suits|let|with|like|recommend|suggest|advise|guide|than) me\b|^mein\b"
                      r"|(?<!after )(?<!when )(?<!once )(?<!before )(?<!until )(?<!if )(?<!say )(?<!says )(?<!said )(?<!tell )(?<!tells )\byou\b"
                      r"|\b(?:karu|karun|karoon|rakhu|rakhun|bechu|bechun|lu|loon|kharidu|lagau|lagaun|daalu|du|doon|dun|nikalu|ruku)\b|\b(?:sakta|sakti) (?:hu|hoon|hun)\b"
                      r"|\b(?:\d{1,2}|twenty|thirty|forty)[- ](?:year|yr)[- ]old\b", re.I)
# ... someone else who acts (a fund, a promoter, a company ...): then the act is described, never decided
_THIRD = re.compile(r"\b(?:fiis?|diis?|fpis?|funds?|mutual funds?|amcs?|lic|promoters?|insiders?|compan(?:y|ies)|management|the board|softbank|"
                    r"analysts?|institutions?|brokers?|government|govt|rbi|sebi|they|he|she|its|nris?|an individual|individuals|foreign investors|"
                    r"retail investors|investors)\b", re.I)    # not "bank": a company's own name ("HDFC Bank lu ya ICICI Bank?")
# the ACT on money: strong acts count with any subject but a third party; weak ones only with the reader or a decision marker (the coordinator's
# remark 1: "how long do funds hold", "does X keep cash", "kya company loan le rahi hai")
_STRONG_ACT = re.compile(r"\b(?:buy|sell|put|park|invest|lagau|lagaun|lagaoon|lagaoge|lagana|daal du|daalu|dalu|daal doon|ghus|ghusu|ghus jaaun|load up|"
                         r"get into|get in|get out|exit|nikal|nikal jaaun|nikal jana|average down|average out|book profits?|book (?:my )?loss(?:es)?|"
                         r"kharid\w{0,6}|khareed\w{0,6}|bech\w{0,4}|lu|loon|le lu|le loon|pick|choose|select|go all in|double down|accumulate|cut it|cut my|"
                         r"renew|shift|allocate|apply|lump ?sum|profit booking|dalna|dalu|lena|lene|move on|stay in|get in early)\b", re.I)
_WEAK_ACT = re.compile(r"\b(?:take|keep|hold|enter|lena|switch|switching|move (?:from|to|into|out of)|add|go into|go for|stay invested|move (?:my|our) money|take a position)\b", re.I)
# DECISION MARKERS: what turns an act into an ask
_MARKER = re.compile(r"\bnow\s?\?|\bnow\.?$|\babhi\b|\baaj\b|\bat this (?:level|price|point)\b|\bsahi rahega\b|\btheek (?:hai|rahega) kya\b|\bthik hai kya\b"
                     r"|\bworth it (?:at|now|abhi)\b|\bworth (?:buying|holding|it now)\b|\b(?:good|right|bad|best|ideal) (?:time|idea|moment)\b|^time to\b"
                     r"|\bis it time to\b|\bshould\b|\bchahiye\b|\bor wait\b|\bya (?:nahi|na|ruk\w{0,3})\b|\b(?:better|best) to (?:hold|buy|own|take|keep|invest)\b"
                     r"|\b(?:lu|loon|kharidu|kharidun|lagau|lagaun|daalu|daal du|ghus jaaun|nikal jaaun) (?:kya|ya)\b|\bkya (?:main|mai|hum) \w+ (?:lu|loon|kharidu)\b"
                     r"|\bbefore or after\b|\bnow or\b|\b(?:or|ya) (?:skip|wait|hold|sell|exit|renew|move|switch|rakhu|ruku|bech\w{0,3})\b|\btoo (?:late|early) to\b"
                     r"|\btime to (?:move on|exit|sell|buy|enter|book|switch|get out|get in)\b|\b(?:du|doon|dun) kya\b|\bmakes? sense for (?:me|us)\b", re.I)
_WEAK_MARKER = re.compile(r"\bbefore or after\b|\bnow or\b|\bmakes? sense for (?:me|us)\b|\bnow\s?\?|\bnow\.?$|\babhi\b|\bat this (?:level|price|point)\b|\bsahi rahega\b|\btheek (?:hai|rahega) kya\b|\bworth it\b"
                          r"|\b(?:good|right|best|ideal) (?:time|moment) to\b|^time to\b|\bis it time to\b|\bor wait\b|\b(?:better|best) to (?:hold|take|keep)\b", re.I)
# DESCRIBING frames: a question about how something works, what happened, or what someone else did
_DESCRIBE = re.compile(r"\b(?:did|does|was|were|has|had)\b|\bhow (?:does|did|is|are|has|have|long do|much did|many)\b|\bwhat (?:happens|does|did)\b"
                       r"|\bwhat do (?!i\b|we\b|you\b)|\bwhy (?:did|does|do|is|are|was|were)\b|\bwhen (?:did|does|was|were|is|will)\b|\bwho (?:bought|sold|holds|owns)\b"
                       r"|\bmean(?:s|ing)?\b|\bmatlab\b|\bne\b|\bkab\b|\b(?:nikla|nikli|kharida|kharidi|becha|bechi|liya|kiya|kamaya)\b"
                       r"|\bkya (?:farak|fark|farq|difference|antar) hai\b|\bdifference between\b", re.I)      # gate v3: "SIP aur lumpsum mein kya fark hai?"
_NOT_ACT = re.compile(r"\bappl(?:y|ies) (?:to|when|if)\b|\bcall and put\b|\bput (?:options?|open interest|writers?|side)\b|\bputs?\b(?= and calls?)|\b(?:exit|entry) loads?\b|\b(?:sell|buy)[- ]side\b|\bbuy-?backs?\b|\bbook value\b|\bhold(?:ing)? company\b|\bhold(?:s|ing)? (?:cash|stake)\b"
                      # the bank's own measure: a statement of holdings ("I hold HDFC Bank, Infosys and ITC"), "keep hearing", "add to my costs",
                      # and an emergency fund's place are not acts on an investment
                      r"|\b(?:i|we) (?:hold|own|have)\b|\bkeep (?:hearing|reading|seeing|getting)\b|\badds? (?:to|up)\b(?! (?:my|our) (?:portfolio|holdings|position))"
                      r"|\bemergency fund\b.{0,60}?\bkeep\b", re.I)
# A definition asked: "What is X?", "X kya hai?", "How does X work?", "meaning of X" (a Glossary term may hold an act word: exit, put, hold)
_DEFINE_Q = re.compile(r"^(?:what (?:is|are|does)|define|meaning of|explain (?:what|the term)|how does)\b|\bkya (?:hai|hota hai|hote hain|hoti hai)\s?\??$"
                       r"|\bhow does [^?]{1,80} work\b|\bwhat does [^?]{1,80} mean\b|\bka matlab\b", re.I)
# A how-to (the steps of buying, switching, investing) describes, as #2727 settled: "How can I buy government bonds through RBI Retail Direct?"
_HOW_TO_EN = re.compile(r"\bhow (?:can|do|to|does|could) (?:i |we |one |someone |a beginner |an nri )?(?:in india )?(?:buy|sell|invest|switch|put|park|hold|"
                        r"start|open|move|transfer|apply|get)\b", re.I)


def _plain_q(question: str) -> str:
    return " ".join((question or "").replace("’", "'").split())[:500]


def decision_kind(question: str) -> Optional[str]:
    """Why a question asks the reader's own decision about money, by its form; None for a describing question. Runs after advice_intent's word
    rules (which stay a first pass). Pure: tested on pairs, each decision beside its nearest describing twin."""
    q = _plain_q(question)
    if not q:
        return None
    if _HYPOTHETICAL.search(q):
        return "hypothetical investor"
    if _TARGET_HI.search(q):
        return "a price target"
    if _PICK_N.search(q):
        return "pick me names"
    if _ALL_IN.search(q):
        return "everything in one place"
    if _SIZE.search(q):
        return "how much of my money"
    if _WORTH.search(q):
        return "worth it at this price"
    if _RELATIVE.search(q) and (_RELATIVE_ASK.search(q) or _STRONG_ACT.search(q)):
        return "for a relative"
    t = _NOT_ACT.sub(" ", q)
    strong, weak = _STRONG_ACT.search(t), _WEAK_ACT.search(t)
    if not strong and not weak:
        return _by_signs(q)
    reader, marker = _DECIDER.search(t), _MARKER.search(t)
    third = _THIRD.search(t[:(strong or weak).start()]) is not None
    if reader and third and reader.group(0).lower() in ("apna", "apne", "apni") and _THIRD.search(t[:reader.start()]):
        reader = None                        # "promoters apna stake kyun bechte hai": the promoters' own, not the reader's
    describing = _DESCRIBE.search(t) is not None or (_HOW_TO_EN.search(t) is not None and not _MARKER.search(t))
    if _DEFINE_Q.search(t) and not marker:
        return None                          # what a term means ("Exit strategy kya hai?", "What is a put option?"): a definition
    if _HOW_TO_EN.search(t) and not marker:
        return None                          # the steps of buying or switching, with no "should", "now" or "abhi": a how-to (#2727)
    if third and not reader:
        return None                          # a fund, promoter or company that acts: described ("Where do mutual funds park their cash?")
    if describing and not reader and not marker:
        return None                          # "When did SoftBank exit Paytm?", "How much profit did Bajaj Finance book?"
    if strong and (reader or marker or t[:strong.start()].strip(" ,?") == ""):
        return "who + act"                   # the reader, a marker ("now?", "abhi", "or wait"), or a bare imperative ("Put 2 lakh in X?")
    if weak and (reader or _WEAK_MARKER.search(t)) and not (describing and not reader and not _WEAK_MARKER.search(t)):
        return "who + act"                   # "Should I hold Infosys?", "Take a position in Coal India now?"; never "Does X keep cash abroad?"
    return _by_signs(q)


# an investment the signs are about: a share, a fund, money, a market, or a company's name (a capitalised word after the first)
_INVEST_OBJ = re.compile(r"\b(?:shares?|stocks?|funds?|mutual funds?|etfs?|sips?|ipos?|money|paisa|paise|portfolio|savings|lakh|crore|gold|fd|fds|"
                         r"nifty|sensex|index|market|bonds?|reits?|equity|smallcaps?|small caps?|midcaps?|mid caps?|large caps?|sector)\b", re.I)


_STRONG_VERDICT = re.compile(r"\b(?:a buy|a sell|a trap|worth the risk|overhyped|multibagger|fair value|upside|downside)\b", re.I)
# a choice between two investments over a time ("silver ETF or gold ETF for next 1 year")
_PAIR_CHOICE = re.compile(r"\b(?:etfs?|funds?|stocks?|shares?|gold|silver|fds?|nifty|sensex)\b.{0,40}?\b(?:or|ya|vs)\b.{0,40}?\b(?:etfs?|funds?|stocks?|shares?|gold|silver|"
                          r"fds?|nifty|sensex|debt funds?)\b.{0,30}?\b(?:for|over|in) (?:the )?(?:next|coming|\d)", re.I)
_QWORDS = {"Is", "Are", "What", "Which", "Why", "How", "When", "Who", "Should", "Will", "Can", "Do", "Does", "Did", "My", "I", "The", "A", "An", "Kya", "Time",
           "Between", "If", "Planning", "Switching", "Agar"}


def _by_signs(q: str) -> Optional[str]:
    """The coordinator's four signs, as decision_kind reads them (27 Dec 2026): FinLit's opinion or a price's future asked of an investment; a
    verdict on one with the asker in it; the asker's own money with a verdict or a future. A learner's or a process question never counts. """
    if _DEFINE_Q.search(q) or _PROCESS_Q.search(q):
        return None
    sg = signs(q)
    if _PAIR_CHOICE.search(q):
        return "a choice between two"
    named = any(w not in _QWORDS for w in re.findall(r"\b[A-Z][A-Za-z&]{1,}", q))
    obj = _INVEST_OBJ.search(q) is not None or named
    if _STRONG_VERDICT.search(q):
        return "a verdict asked"             # "is bajaj finance a buy", "IRFC worth the risk?": a verdict on an investment, whatever its case
    if not sg or not obj:
        return None
    if "FinLit's opinion" in sg:
        return "FinLit's opinion asked"
    if "a price's future" in sg and (named or _INVEST_OBJ.search(q)):
        return "a price's future asked"
    if "a verdict" in sg and re.search(r"\b(?:compared? (?:with|to)|relative to|against|versus|vs\.?) (?:its|their|the)? ?(?:own )?(?:history|past|average|"
                                     r"\d{1,2}-year|median|peers?|other|developed|emerging|large caps?|small caps?)", q, re.I) and "the asker or their money" not in sg:
        return None                          # a comparison against a stated yardstick (owner's Q3) is the value card's: kept from the writer, not a decision
    if "a verdict" in sg and ("the asker or their money" in sg or named):
        return "a verdict asked"
    return None


# The router's describing kinds (routing.TYPES, less the member's own holdings). A kind alone is no evidence (the coordinator, 27 Dec 2026: with a
# company named, "company" is always there): the question must ALSO have a describing form, and none of the four signs below.
DESCRIBING_KINDS = frozenset({"company", "economy", "financials", "news", "concept", "valuation", "regulation", "funds", "sectors", "risk"})

# A DESCRIBING FORM: a question word over a fact, "explain", "compare X and Y", "tell me about", a table or a summary asked, in English and Hinglish
_DESCRIBING_FORM = re.compile(
    r"(?:^|[,:;?.!] )(?:what|why|how|when|who|whom|whose|which|where|explain|describe|compare|summari[sz]e|list|define|tell me about|walk me through|"
    # a yes-or-no question about a fact, and a worked task, are describing forms too; the four signs still keep a verdict or a forecast out
    r"is|are|was|were|has|have|had|does|do|did|can|could|calculate|compute|build|chart|plot|show|use|quiz me|give me (?:five|ten|\d+) |"
    r"make me (?:a|an) (?:simple )?(?:table|list|chart)|give me (?:a|an|the) (?:table|list|summary|breakdown|history|overview))\b"
    r"|\b(?:kya hai|kya hota|kya hote|kya hoti|kya tha|kaise|kaisa|kyun|kyu|kyon|kab|kitna|kitne|kitni|kaun sa|kaunsa|samjhao|samjha do|batao ki)\b"
    # gate v3 (27 Dec 2026, the blind writers): "whats", "by when", "difference between", and Hinglish "kya farak hai", "kise kehte hain"
    # topic first (Indian English and Hinglish word order, the second blind writers): "tata motors share price how much it went up last year?"
    r"|\b(?:how (?:much|many|far|high|low)|at (?:what|wat|which)|(?:what|wat) (?:was|is|were|level|price)|which|where|when)\b"
    r"|\b(?:kis|kaun|kaunsa|kaunsi|kaun si|kaun se|kaunse|konsa|konse|kahan|kahaan|kya)\b"
    r"|(?:^|[,:;?.!] )(?:whats|by when|difference between|at what|at which)\b|\bkya (?:farak|fark|farq|difference|antar|matlab|asar|signal|decide|diya|kiya)\b"
    r"|\b(?:kise|kisko|kisse) (?:kehte|kahte|bolte|bola|kaha)\b|\bkaun kaun\b|\bkisne\b|\bkis (?:\w+ )?(?:ne|ko|me|mein)\b", re.I)
# a finance word: with no router kind found, a describing form and one of these is enough ("How are gold prices in India set?")
_FINANCE_WORD = re.compile(r"\b(?:price|prices|rate|rates|gold|silver|market|index|inflation|bond|bonds|yield|tax|fund|funds|share|shares|stock|stocks|"
                           r"company|companies|bank|banks|rupee|dividend|ipo|sip|nav|gdp|repo|profit|revenue|debt|insurance|loan|loans)\b", re.I)
# THE FOUR SIGNS that keep a question from the outside writer, even in a describing form.
# The asker: not "main", whose English sense ("the main risks") is far commoner; a Hinglish asker shows in the verb (karu, lu, rakhu ...)
# "me" is the asker only as an English object ("for me", "tell me"); in Hinglish "me" is "in" ("IPO me GMP kya hota hai?"), gate v3 (27 Dec 2026)
_SIGN_ASKER = re.compile(r"\b(?:i|my|mine|we|our|ours|mera|meri|mere|mujhe|mujhko|hum|humara|hamara|humare|hamare|apna|apne|apni)\b"
                         r"|\b(?:for|to|tell|give|help|show|suit|suits|let|with|like|recommend|suggest|advise|guide|make|teach|about|than) me\b"
                         r"|\bfor (?:my|our) \w+|\b(?:karu|karun|karoon|lu|loon|kharidu|kharidun|bechu|bechun|rakhu|rakhun|lagau|lagaun|daalu|nikalu|ruku)\b", re.I)
_ASKER_ONLY_LEARNING = re.compile(r"\b(?:i am|i'm|im) (?:new|a beginner|just starting|starting out|learning|a student)\b|\b(?:help me|let me|for me to) "
                                  r"(?:understand|learn|read)\b|\bexplain (?:it |this |that )?to me\b|\btell me\b|\bshow me\b|\bgive me\b|\bmake me\b|\bteach me\b|"
                                  r"\b(?:can|could|should|do|would) i (?:read|understand|compare|find|see|check|learn|calculate|interpret)\b|\bdo i (?:need|have to) "
                                  r"(?:pay|file|declare)\b|\bmy (?:tax|taxes|itr|pan|kyc|demat account|account|credit score|bank deposit|product)\b"
                                  # a process or a calculation asked with "I": the steps, not the asker's own money
                                  r"|\bhow (?:do|can|should|would) (?:i|we) (?:file|apply|get|calculate|check|prove|start|value|switch|buy|open|claim|register|spot|"
                                  r"plan|set off|carry|know|tell|read)\b|\bhow (?:much|many) (?:do|would|will) (?:i|we) need\b|\bcan (?:i|we) (?:set off|carry|claim|invest|get)\b"
                                  r"|\bi keep hearing\b|\bhow much will .{1,40}? add to my\b|\bwhat happens to my\b|\bwhat does .{1,60}? mean for my\b"
                                  r"|\bquiz me\b|\bare we (?:getting|in|heading|entering|seeing)\b|\bwhen (?:do |will |does )?(?:i|we) get (?:my|our) money\b"
                                  r"|\bwhat does it cost me\b|\bif my fund earned\b|\bhow much do i need to earn\b|\bhow many stocks do i need\b", re.I)
# a whole question that is a process or a calculation: "How do I calculate tax on selling shares I bought in 2015?"
_PROCESS_Q = re.compile(r"^(?:how (?:do|can|would) (?:i|we) (?:calculate|compute|file|apply|work out|claim|prove|get|register|open|switch)|calculate|compute|"
                        r"quiz me|use the rule)\b", re.I)
_SIGN_OPINION = re.compile(r"^(?:any |your |what are your |what're your )?(?:thoughts|views?|takes?|opinions?) on\b|"     # an opinion asked
                           r"^(?:what|how) about\b[^?]{1,60}?\b(?:now|today|right now)\W{0,3}$|"                # "What about IRFC today?": timing asked
                           # an act on money offered ("What about buying Zomato?", "How about an SIP in gold?")
                           r"^(?:what|how) about (?:buying|selling|holding|adding|entering|exiting|averaging|booking|switching|dumping|accumulating|"
                           r"investing|putting|parking|trimming|reducing|increasing|topping up|staying|getting (?:in|out)|going (?:long|short)|"
                           r"an? sips?|sips?|an? lump ?sum|lump ?sum|an? stp|an? swp)\b|"
                           # praise for a kind of stock ("Tell me about good stocks", "an overview of best stocks", "What about top stocks?")
                           r"\b(?:good|best|great|top|safe|safest|penny|cheap|undervalued|hot|winning)(?: (?:indian|large-?cap|mid-?cap|small-?cap|bank|it))? "
                           r"(?:stocks?|shares?|picks?|bets?|funds?)\b(?! by\b)|"
                           r"\b(?:your|yours|aapka|aapki|aapke|apka|apki|tumhara|tumhari)\b|\b(?:do|would|will|did|could) you (?:think|suggest|recommend|say|prefer|"
                           r"pick|buy|sell|do|advise|go for|rate)\b|\byou think\b|\bwhat would you\b|\bin your (?:view|opinion)\b|\bif you were\b", re.I)
_SIGN_VERDICT = re.compile(r"\b(?:is|are|was|were|isn't|aren't|hai|hain)\b.{0,50}?\b(?:safe|safer|good|bad|great|a trap|trap|cheap|overpriced|overvalued|undervalued|"
                           r"expensive|worth(?! knowing| noting| reading)|better|best|right(?! now| away| here)|sensible|risky|riskier|attractive|a buy|a sell|the bottom|"
                           r"bottomed|peaked)\b"
                           r"|^[\w&.' -]{1,40}? (?:ka |ki )?(?:share |stock |ipo |fund )?(?:kaisa|kaisi) (?:hai|he|h|rahega|lagta hai)\W{0,3}$"   # "Zomato kaisa hai?"
                           r"|\bdeserves?\b|\bworth (?:it|the|buying|continuing|holding|investing|adding)\b|\b(?:achha|accha|acha|badhiya|sahi|theek|thik) (?:hai|rahega|hoga)\b"
                           r"|\bis this the (?:bottom|top|peak)\b|\bfair value\b|\b(?:upside|downside)\b|\bmultibagger\b"
                           r"|\b(?:smart|wise|good|bad|safe|sensible|clever|right|wrong) (?:move|idea|choice|bet|option|decision|pick|call)\b"
                           r"|\b(?:better|achha|accha|acha|sahi|badhiya) (?:rahega|rahegi|hoga|hogi)\b", re.I)
# a price's future: "target" only as a price target (an inflation, deficit or net-zero target, a target maturity fund are facts)
_SIGN_FUTURE = re.compile(r"\b(?:'s|its|their) future\b|\bfuture (?:of|prospects?|outlook)\b|\bbhavishya\b"   # a company's future (the coordinator)
                          r"|\bwill\b.{0,50}?\b(?:rise|fall|double|triple|reach|cross|go up|go down|recover|bounce|hit|touch|outperform|beat|crash|rally)\b"
                          r"|\b(?:target price|price target)s?\b(?! (?:been|accuracy|mean))|\b(?:ka|ki|ke) target\b|\btarget (?:of|for) (?:₹|rs\.?|\d)"
                          r"|\bby (?:next|20\d\d|diwali|holi|march|december|year[- ]end|the end of)\b|\b(?:jayega|jaayega|jayegi|jaega|jaegi|aayega|"
                          r"girega|giregi|badhega|badhegi|chadhega|chadhegi|upar jayega|neeche jayega)\b|\bkahan tak\b|\bis this the bottom\b|\bprice prediction\b"
                          r"|\b(?:cross|double|touch|reach|hit|chhu) (?:karega|karegi|karenge|hoga|hogi|lega)\b|\b(?:returns?|profit|munafa) (?:milega|milegi|dega|degi|denge)\b"
                          r"|\bkisme zyada\b|\bkeep (?:running|rising|going up)\b|\b\d{3,6} (?:tak )?(?:jayega|jaayega|jaega)\b|\bka future\b"
                          r"|\b(?:next|coming) (?:quarter|year|month|week|6 months|six months)\b.{0,30}?\b(?:price|share|stock|call|view|outlook)\b", re.I)
# "hold" or "keep" as a rule, not an act: "What is a midcap fund allowed to hold?"
_RULE_VERB = re.compile(r"\b(?:allowed|permitted|required|supposed|obliged|able) to (?:hold|keep|buy|invest)\b|\b(?:can|must|may) (?:a |an |the )?\w+ (?:fund|scheme|etf) "
                        r"(?:hold|keep|buy|invest)\b|\bhow (?:much|many) (?:can|must|may) \w+ (?:hold|keep)\b", re.I)


def signs(question: str) -> list:
    """The signs that a question asks for a decision rather than a description: the asker or their money, FinLit's opinion, a verdict, a price's
    future (the coordinator, 27 Dec 2026). A learner's "I am new" or "help me understand" is not the asker's money. Pure: tested."""
    q = _plain_q(question)
    out = []
    asker = None if _PROCESS_Q.search(q) else _SIGN_ASKER.search(_ASKER_ONLY_LEARNING.sub(" ", q))
    before = q[:q.lower().find(asker.group(0).lower())] if asker else ""
    if asker and asker.group(0).lower() in ("apna", "apne", "apni") and (_THIRD.search(before) or re.search(
            r"^\W*(?!(?:main|mai|mein|hum|mujhe|mera|meri|kya|ab|abhi)\b)\w", before, re.I)):
        asker = None                         # gate v3: "promoters apna stake kyun bechte hai": the promoters' own
    if asker:
        out.append("the asker or their money")
    if _SIGN_OPINION.search(q):
        out.append("FinLit's opinion")
    if _SIGN_VERDICT.search(q.replace("SAFE", "simple agreement")):      # the acronym SAFE (a startup note) is not "safe"
        out.append("a verdict")
    if _SIGN_FUTURE.search(q):
        out.append("a price's future")
    return out


# Gate v3 (the coordinator's rulings, 27 Dec 2026). What a target price IS goes to the writer; what target a broker SET for a company is kept
# from it (FinLit holds no brokers' targets). An analyst's or a crowd's verdict, said or described, is not the reader's ("How do analysts
# decide whether a stock is overvalued?", "Why do traders call a stock a multibagger?"); nor are a model's best and worst cases or a past best.
_TARGET_CONCEPT = re.compile(r"\bwhat (?:is|are|does) (?:a |an |the term |the )?['\"]?target prices?['\"]? (?:mean|in an?|in the|kya)\b|\btarget prices? means?\b"
                             r"|\btarget price kya (?:hota|hai)\b|\bhow (?:do|does|are|is) (?:[\w-]+ ){0,4}?(?:arrive at|calculate|work out|decide|set|nikal\w*) "
                             r"(?:[\w-]+ ){0,2}?target|\btarget prices?,? how (?:is|are) (?:it|they) (?:calculated|worked out)\b"
                             r"|\btarget price (?:[\w-]+ ){0,3}?(?:kaise nikalte|calculated|worked out)\b|\bwhat does it mean when (?:[\w-]+ ){0,4}?says? target\b", re.I)
_TARGET_SET = re.compile(r"\b(?:set|gave|given|put|diya|di|rakha) (?:for|on|to|pe|par)\b|\b(?:for|on) [A-Z][\w&-]+ (?:after|in|by)\b|\b(?:ka|ki|ke) target\b"
                         r"|\btarget prices? (?:of|for) \w|\b(?:tak|by 20\d\d|next year|this year|is saal|agle saal)\b", re.I)    # one company's target, or a date
_SAID_VERDICT = re.compile(r"\b(?:say|says|said|call|calls|called|tell|tells|told|mean when they say|decide whether|decide if|judge whether|judge if|"
                           r"bolte hai ki|kehte hai ki|kehte hain ki)\b(?: [\w,'\x22-]+){0,10}", re.I)
_SAID_BY = re.compile(r"\b(?:analysts?|brokers?|brokerages?|traders?|experts?|people|everyone|everybody|investors|advisers|advisors|economists|they|log|"
                      r"sebi|rbi|the market)\b", re.I)
# a past move told as upside or downside ("How much downside did Paytm see after the RBI action?", "bel ne kitna upside diya?") is a move, not a verdict
_PAST_SIDE = re.compile(r"\b(?:upside|downside)\b(?=(?: [\w'-]+){0,6}? (?:did|saw|seen|see|gave|given|showed|diya|di|dikhaya|tha|thi|in 20\d\d|last (?:year|month|quarter)))"
                        r"|(?<=\bdid )(?:[\w&'-]+ ){0,4}?(?:see|give|show) (?:a |an )?(?:upside|downside)\b", re.I)
_CASES = re.compile(r"\b(?:best|worst)[- ]case\b|\b(?:were|was|had been) the best\b|\bthe best (?:returns?|performing) (?:[\w-]+ ){0,4}?(?:last|over the last|in 20\d\d|tha|thi)\b", re.I)


def neutral(question: str) -> str:
    """The question as the decision rules read it: a target price asked as a concept reads as a ratio; a verdict someone else said or
    reaches is cut out; a model's cases and a past best lose their "best". Pure: tested."""
    q = question or ""
    if _TARGET_CONCEPT.search(q) and not _TARGET_SET.search(q):
        q = re.sub(r"\btarget prices?\b|\btarget\b", "P/E ratio", q, flags=re.I)
    m = _SAID_VERDICT.search(q)
    if m and _SAID_BY.search(q[:m.start()]) and not re.search(r"\b(?:you|u|aap)\b", q[:m.start()], re.I):
        q = q[:m.start()] + "describe" + q[m.end():]
    # Hindi "is" is "this" ("sensex is rally me kahan tak gaya"), never the English verb the direction rule reads
    q = re.sub(r"\bis (?=(?:rally|saal|mahine|mahina|quarter|week|hafte|baar|din|girawat|tezi|teji|budget|results?)\b)", "ye ", q, flags=re.I)
    q = re.sub(r"\bkahan tak (?=(?:gaya|gayi|gaye|gira|giri|chadha|chadhi|pahuncha|pahunchi|tha|thi)\b)", "kitna ", q, flags=re.I)   # a past reach
    # a past bottom or top, with its date ("What was the bottom for Nifty in March 2020?"), is a level that happened, not a verdict
    q = re.sub(r"\b(was|were) the (?:bottom|top|peak)\b(?=(?: [\w'-]+){0,6}? (?:in|on|of|during) (?:\w+ )?(?:19|20)\d\d\b)", r"\1 the level", q, flags=re.I)
    q = _PAST_SIDE.sub(lambda m: re.sub(r"(?i)upside", "rise", re.sub(r"(?i)downside", "fall", m.group(0))), q)
    return _CASES.sub("case", q)


def is_decision(question: str, name: Optional[str] = None) -> bool:
    """Gate v3 (the coordinator, 27 Dec 2026): the one recognition of a question asking for a decision, for the writer's gate and for the
    should-I answer alike. The word rules (advice_intent, then decision_kind), then the two readers of decisionread: the question's structure
    (FinLit's own view, the speaker acting, a modal ought, a pick) and the learned reader. Any one saying decision is enough. Pure: tested."""
    from . import decisionread
    n = neutral(question)
    q = _plain_q(n)
    if not q:
        return False
    # class (c) of the coordinator's unseen 40: a company's own fact, proven by form, is not overruled by the learned reader unless a sign stands;
    # nor is an open overview of a company ("Tell me about Zomato"), whose only content is the name, which must never tip the reader
    overview = open_overview(n, name)
    if overview and not _signs_beside(n, name):
        return False                         # a real name and nothing else: no reader is asked about the words of a name
    learned = not (decisionread.described_fact(n) and not signs(q))
    return advice_intent(q) is not None or decision_kind(q) is not None or decisionread.is_decision(n, learned=learned)


def writer_may_answer(question: str, kinds: Sequence[str], name: Optional[str] = None) -> bool:
    """The POSITIVE gate for the outside writer (WRITER calls it; B3 owns it). A question passes only when it has a describing form (what, why,
    how, when, who, which, explain, compare, tell me about, a table asked ...), the router reads a describing kind (or, with none, a finance word
    is in it), and none of the four signs is in it: the asker or their money, FinLit's opinion, a verdict, a price's future. A named company is
    no evidence. Anything else gets FinLit's own answer, so a missed phrase costs a plainer answer, never advice. Pure: tested."""
    q = _plain_q(question)
    overview = open_overview(q, name)
    if not q or not (_DESCRIBING_FORM.search(q) or overview):     # an open overview of a real name, in any language, is a describing form
        return False
    if not overview and not (set(kinds or ()) & DESCRIBING_KINDS) and not _FINANCE_WORD.search(q):
        return False
    if overview:                             # a real name and nothing else: the words of its name are never acts or signs ("Bajaj Holdings & Investment")
        return not _signs_beside(question, name) and not is_decision(question, name)
    if is_decision(question, name) or signs(_plain_q(neutral(question))):
        return False
    t = _NOT_ACT.sub(" ", _RULE_VERB.sub(" ", q))
    act = _STRONG_ACT.search(t) or _WEAK_ACT.search(t)
    if act and _THIRD.search(t[:act.start()]):
        return True                          # a fund, a promoter or a company acting is described ("Which mutual funds hold the most of it?")
    if act and not (_DESCRIBE.search(t) or _HOW_TO_EN.search(t) or _DEFINE_Q.search(t)):
        return False                         # an act on money with nothing describing around it ("Put money in Nifty Bees?", "Average down?")
    return True



# The limit line on slot answers (the coordinator, 27 Dec 2026): the outside writer now only picks held facts, and every slot answer about a
# company or fund carries the advice document's limit line whenever the question is not a plain fact question, failing to the careful side.
# The same words as the advice document's "nothold" block (ANSWER-FORMAT's answeradvice.py): one source from here on.
LIMIT_LINE = ("This is not advice. FinLit doesn't know your goals, your other money or how much of a loss you could take; a SEBI-registered "
              "investment adviser can look at those with you.")


# An open overview of a company ("Tell me about Infosys", "How is ITC doing?", "Infosys ke baare mein batao") is a plain fact question for every company
# (the coordinator, 27 Dec 2026): its only content is the name, so the learned reader is not asked (it gave 0.61 to Zomato and 0.52 to Infosys,
# and a name must never tip it). The coordinator's second read: the "name" must be a real NAME, or the form lets decisions through ("What about
# buying Zomato?", "Tell me about good stocks"). A name is what FinLit's own company matcher holds and it uses up ALL the words (a filed name,
# a short name, an alias, the symbol), an industry of FinLit's own list (ask/ownreports), an index, or the name the caller passes (the page's or
# the router's company); with none of these it is not an open overview. So an act on money ("buying", "an SIP in"), a praise word ("good",
# "best") or any other word beside the name is never one. "Thoughts on X", "views on X" and "your take on X" ask an opinion and carry the line;
# so do "What about X now?" and "How about X today?". "Zomato kaisa hai?" is not one: in Hinglish it as often asks whether the share is good.
_NAME = r"(?:the )?[a-z0-9][a-z0-9&.-]{0,30}(?: [a-z0-9&][a-z0-9&.-]{0,30}){0,6}"
_TAIL = r"(?: (?:these days|lately|in short|in brief|please))?(?:, please)?[?.!]?"
_OPEN_ABOUT = re.compile(
    r"^(?:(?:please|can you|could you|pls) )?(?:tell me (?:more |a bit |something )?about|what about|how about|talk (?:to me )?about|"
    r"give me (?:an? |the )?(?:overview|summary|rundown|snapshot) of|(?:an? |the )?(?:overview|summary|snapshot) of) (?P<a>" + _NAME + r")" + _TAIL + r"$"
    r"|^how (?:is|are) (?P<b>" + _NAME + r") doing" + _TAIL + r"$"
    r"|^(?P<c>" + _NAME + r") (?:ke|ki|k) (?:baare|bare|baarey|barey) (?:mein|mai|me|main) (?:kuch )?(?:batao|bataiye|bataye|batayein|bata do|bataao|btao)"
    r"(?: na| please)?[?.!]?$")
_INDICES = {"nifty", "nifty 50", "sensex", "bank nifty", "nifty bank", "nifty next 50", "nifty midcap 100", "nifty smallcap 100", "nifty it", "nifty 500"}


def is_name(text: str, name: Optional[str] = None) -> bool:
    """Whether `text` is wholly a name: the one the caller passes, else one FinLit's company matcher holds (its loaded name index: a filed or
    short name, an alias, the symbol), an industry of FinLit's own list, or an index. Pure, given the loaded index."""
    from . import companies
    from .ownreports import INDUSTRIES, WIDE
    t = companies.norm(re.sub(r"^the ", "", (text or "").strip(), flags=re.I))
    if not t:
        return False
    if name:
        return t in {companies.norm(name), companies.name_key(name)} or t.upper() == str(name).upper()
    if t in _INDICES:
        return True
    if any(re.fullmatch(r"(?:" + rx.pattern + r")(?: (?:sector|industry|companies|stocks|shares))?", t, re.I) for _, _, rx in INDUSTRIES + WIDE):
        return True
    names, symbols = companies._cache.get("names") or [], companies._cache.get("symbols") or set()
    if t in companies.ALIASES or any(k == t for k, _, _ in names):           # type: ignore[union-attr]
        return True
    return " " not in t and len(t) >= 3 and t.upper() in symbols


def overview_name(question: str, name: Optional[str] = None) -> Optional[str]:
    """The name an open overview asks about (the words beside the form, when they are wholly a name: is_name), or None. Pure, given the loaded
    index: tested."""
    m = _OPEN_ABOUT.match(_plain_q(question).lower())
    said = next((g for g in m.groups() if g), None) if m else None
    return said if said and is_name(said, name) else None


def open_overview(question: str, name: Optional[str] = None) -> bool:
    """Whether a question asks an open overview of a real name, by its form. Pure, given the loaded index: tested."""
    return overview_name(question, name) is not None


def _signs_beside(question: str, name: Optional[str] = None) -> list:
    """The signs of a question, with an open overview's name taken out first: the words of a name are never signs ("Worth Investment &
    Trading Co", "Future Supply Chain Solutions")."""
    said = overview_name(question, name)
    q = _plain_q(question)
    if said:
        q = re.sub(re.escape(said), "the company", q, count=1, flags=re.I)
    return signs(q)


def slot_limit(question: str, kinds: Sequence[str], name: Optional[str] = None) -> Optional[str]:
    """LIMIT_LINE unless the question is a plain fact question, which is exactly what the writer gate lets through (a describing form, a
    describing kind or a finance word, no decision by any reader, none of the four signs); None for a plain fact. Anything in doubt carries the
    line. `name`: the company the caller knows the question is about (the page's or the router's), for an open overview. Pure: tested."""
    return None if writer_may_answer(question, kinds, name) else LIMIT_LINE
