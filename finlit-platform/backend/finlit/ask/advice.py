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
from typing import Optional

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


# The coordinator (29 Dec 2026, #2931's B99): "averaging down" is a term FinLit explains, so its meaning is answered; a question about the
# member's own moment or share to do it on is advice. Behind the explained answers (ladder.branch_rules, read by api.py): with them off the
# rules above are main's, word for word. Bounded alternations over single spaces.
_AVG = r"averag(?:e|ing) down"
AVERAGING = re.compile(rf"\b(?:time|moment|point|idea|wise|right|smart|okay|ok|safe|good|better) to {_AVG}\b"
                       rf"|\b(?:should|shall|must|can|could|would|do|will) (?:i|we|you|one) (?:still |now |just |really )?{_AVG}\b"
                       rf"|\bwhen (?:to|should|do|can|is) (?:\w+ ){{0,3}}?{_AVG}\b"
                       rf"|\b{_AVG} (?:on|here|now|today|this|it|my)\b", re.I)


def averaging_intent(question: str) -> Optional[str]:
    """"averaging" for a question that asks whether, when or on what to average down ("Is it time to average down?", "average down on ITC"),
    else None; what averaging down is stays a meaning. Pure: tested."""
    q = " ".join((question or "").replace("’", "'").split())[:500]
    return "averaging" if q and AVERAGING.search(q) else None


_GENERAL_RULES = frozenset({"should_i", "good_time", "worth", "good_buy", "entry_point"})
# The coordinator (30 Dec 2026, A): the other way round. A question passes only when, its rule's own words and the words of a moment taken
# away, nothing is left: never a sector, an index, a house, or selling, exiting, holding or "the dip".
_MOMENT_WORDS = frozenset("""
is it this that now a an the to of at in on for when if while still just right today time moment good great safe wise best ideal correct bad
should shall must would could can i we one you someone beginner beginners new investor investors invest investing investment enter entry
market markets money amount lumpsum lump sum high low highs lows all record level levels fall falls fallen falling rise rises risen rising
up down crash crashed be worth lakh lakhs crore crores thousand rupees rs
""".split())
_NEVER = re.compile(r"\b(?:sell|selling|sold|exit|exiting|hold|holding|book|dip|dips|short|average)\b", re.I)
_AMOUNT = re.compile(r"^(?:\u20b9|rs\.?|inr)?\d[\d,.]{0,12}(?:k|l|cr|lakh|lakhs|crore|crores|thousand)?$", re.I)


def general_moment(question: str, rule: Optional[str]) -> bool:
    """Whether an advice question asks only whether this is a moment to invest, naming nothing to buy: "is now a good time to invest",
    "should i invest 5 lakh now", "is it a good time to enter the market". The nearest Learn row or the honest reply answers, with the
    no-advice line last (the coordinator, 30 Dec 2026, point 6 and A). Anything else left (a sector, Nifty, a house, "my", selling, exiting,
    holding, "the dip") keeps the fixed reply. Pure: tested."""
    q = " ".join((question or "").replace("\u2019", "'").split())[:300]
    if rule not in _GENERAL_RULES or not q or _NEVER.search(q):
        return False
    words = re.findall(r"[\w\u20b9.,']+", q.lower())
    left = [w.strip(".,'") for w in words if w.strip(".,'") and w.strip(".,'") not in _MOMENT_WORDS and not _AMOUNT.match(w.strip(".,'"))]
    return not left


def reply_for(symbol: Optional[str]) -> dict:
    """The fixed reply's words, its link and its note. With a company: its report; with none, the list of companies."""
    sym = (symbol or "").upper() if symbol and re.fullmatch(r"[A-Za-z0-9&.-]{1,20}", symbol) else None
    text = REPLY.format(for_co=f" for {sym}" if sym else "")
    page = {"to": f"/stocks/{sym}", "label": f"Open the {sym} report"} if sym else {"to": "/companies", "label": "Find a company's report"}
    return {"text": text, "note": NOTE, "fixed": FIXED, "pages": [page]}
