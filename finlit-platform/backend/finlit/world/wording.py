"""The Global Desk's one wording checker (Part 16, task #645, docs/WORLD.md D105). Every surface of the desk checks text here.

Before Part 16 each part grew its own list: Part 0's advice words (finlit/wording.py), Part 4's desk list for third-party headlines
(world/advice.py), Part 11's opening calls and forecasts (world/brief.py), Parts 14a and 14b's causal words for statistics lines (their tests),
Part 15's causal and forecast words for a model's sentence (world/impact_v2.py) and Part 17's ranking words (its tests). They are all here now,
word for word: the union of every list is the floor, and no rule was loosened when it moved.

The rules (each a named list):

  advice          Part 0: FinLit's own words that read as advice. The two site lists (company_brief.core.ADVICE, ask.service.ADVICE) plus the
                  desk's phrases (EXTRA): a reader-directed "should", "buying opportunity", stop-loss, a target in rupees, "likely to rally",
                  "stocks to buy", "top picks", "best funds"... Central-bank and company language (ALLOW: "inflation target", "held rates",
                  "to avoid a recession", "sell-off", "buyback", "its best quarter") is taken out first, so the same words count anywhere else.
  opening         Part 11: an opening call ("set to open higher", "gap-up", "a positive start") or a directional forecast ("will rise",
                  "expected to fall"). "Not a forecast" and "does not say how" are taken out first (NOT_FORECAST).
  desk_opening    the same list on the desk's other surfaces, where a clause that disclaims a forecast ("they do not say the event will
                  move any price") is also taken out (NOT_SAYING). The brief and alerts keep Part 11's rule exactly.
  forecast        Part 11: the bare forecast words ("forecast", "predicts", "projections", "outlook for today"), for the brief and alerts. Not on
                  every desk string: the economic calendar shows consensus forecasts, which are a published figure, not FinLit's call.
  ranking         Part 16: ranking by impact ("most impacted", "best placed", "winners", "losers", "top sectors"), on every desk string.
  sector_ranking  Part 17's full list (adds "rank", "favour", "outperform", "expected gain"...), for the sector heat surface.
  stats_causal    Parts 14a, 14b and 17: words that turn a past co-movement into a cause ("because", "due to", "drives", "impact"...), for the
                  statistics lines. Matched as substrings, exactly as those parts' tests did.
  model_causal    Part 15: causal and forecast words a model's sentence may not use ("will", "likely", "led to", "rally", "upside", "must"...).
  strict          the frontend's bare-word list for a rendered widget line or impact card (any "buy", "hold", "best", "should" at all).
  alert           Part 19 (alerts, behind the world_alerts switch): a call to act now ("act now", "don't miss", "last chance").
  tip / desk_tip  Parts 0 and 4: a THIRD-PARTY headline that is a tip or a brokerage call (hidden from the desk and counted, never shown).

Profiles say which rules a surface runs (PROFILES): "desk" (every string FinLit writes on the Global Desk: advice, opening, ranking), "brief",
"stats", "sector_heat", "model", "alert". tests/test_world_wording.py walks every Global Desk string in finlit/world/ and the frontend's world
pages, components and libraries and runs the "desk" profile over all of them.

The fixed labels (D5) and the site's fixed disclaimer live here too, so every part prints them from one place.
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Pattern, Sequence, Tuple

from ..ask.service import ADVICE as ASK_ADVICE
from ..company_brief.core import ADVICE as BRIEF_ADVICE

# ------------------------------------------------------------------------------------------------ the fixed labels (D5) and the disclaimer
LABEL_AI_NOT_REVIEWED = "AI-assisted · not reviewed"
LABEL_AI_REVIEWED = "AI-assisted · reviewed"
LABEL_COMPUTED = "Computed by FinLit"
LABEL_BRIEF = "Automated brief"
LABELS = (LABEL_AI_NOT_REVIEWED, LABEL_AI_REVIEWED, LABEL_COMPUTED, LABEL_BRIEF)

# The site's fixed disclaimer: the line every feature page's Disclaimer drop-down leads with (frontend/src/lib/pageDisclaimer.ts,
# FIXED_DISCLAIMER) and every Global Desk answer ends its own disclaimer with. Never reworded here: this is the one copy on the server.
DISCLAIMER = "Information only, not investment advice."

# An AI label written any other way ("AI-assisted · Not reviewed", "AI assisted - not reviewed", "AI-assisted: reviewed").
_AI_LABEL = re.compile(r"\bAI[- ]assisted\s*[·:\-–—|]\s*(?:not\s+reviewed|reviewed)\b", re.I)


def fixed_label(label: Optional[str]) -> Optional[str]:
    """The D5 label for a stored one written another way (rows stored before Part 16 say "AI-assisted · Not reviewed"); others unchanged."""
    if not label:
        return label
    m = _AI_LABEL.fullmatch(label.strip().rstrip("."))
    if not m:
        return label
    return LABEL_AI_NOT_REVIEWED if "not" in m.group(0).lower() else LABEL_AI_REVIEWED


def label_problems(text: str) -> List[str]:
    """An AI label in the text that is not written exactly as D5 fixes it."""
    return [m.group(0) for m in _AI_LABEL.finditer(text or "") if m.group(0) not in (LABEL_AI_NOT_REVIEWED, LABEL_AI_REVIEWED)]


def with_disclaimer(text: str) -> str:
    """A part's own disclaimer, ending with the fixed one verbatim."""
    t = (text or "").strip()
    if DISCLAIMER in t:
        return t
    return f"{t} {DISCLAIMER}".strip()


# ------------------------------------------------------------------------------------------------ Part 0: advice (moved from finlit/wording.py)
_RS = r"(?:rs\.?|₹|inr)\s?\d"

# Phrases that describe what happened, never what a reader should do: removed before the advice check.
ALLOW = re.compile(
    r"\b(?:inflation|fiscal|deficit|capex|growth|revenue|sales|production|output|emissions?|price[- ]stability|disinvestment|divestment|borrowing|"
    r"export|import|tax|gdp|debt|spending|subsidy|policy|climate|carbon|renewable|capacity|delivery|guidance|ebitda|margin)[- ]targets?\b"
    r"|\btarget(?:s|ed)? (?:range|band|rate|level|inflation|corridor)\b"
    r"|\btarget(?:s|ed)? (?:of |at |to |is |was )?(?:about |around |nearly )?[-+]?\d+(?:\.\d+)?\s?(?:%|per ?cent|percent|bps|basis points)"
    r"|\b(?:sell-?offs?|buy-?backs?|buy-?side|sell-?side|sell-?through|holds? (?:a |its )?meeting|on hold)\b"
    r"|\b(?:is |are |it is |this is )?not (?:a |an )?(?:recommendation|recommendations|investment advice|advice)\b|\bno-advice\b|\bnever (?:recommends?|advises?)\b"
    r"|\bbest[- ](?:known|ever|selling|performing quarter|in[- ]class)\b|\b(?:its|their|the) best (?:quarter|month|week|day|year|session|level|run|showing|close|start)\b"
    r"|\bbest (?:since|in \d+|on record)\b"
    r"|\b(?:to|would|could|help(?:s|ed)?|try(?:ing)? to|seeks? to|aims? to|in order to|so as to) avoid (?:a |an |the )?(?:recession|default|shutdown|"
    r"downgrade|crisis|collapse|escalation|war|conflict|tariffs?|sanctions?|penalt(?:y|ies)|strike|outage|delay|disruption|blackout)\b"
    r"|\b(?:reduce[ds]?|reducing|cut(?:s|ting)?|lower(?:s|ed|ing)?) (?:its |the |their |key |policy |benchmark |interest |repo |lending |deposit |tax )*"
    r"(?:rates?|repo|crr|slr|output|production|supply|supplies|imports?|exports?|debt|deficit|borrowing|emissions|costs?|tariffs?|duties|dependence|"
    r"stake|holding|workforce|headcount|prices?|subsid(?:y|ies)|spending)\b",
    re.I)

# What a news desk adds to the two site lists (FinLit's own voice).
EXTRA = re.compile(
    r"\b(?:you|investors|traders|readers|members|one|people|everyone) (?:should|must|need to|ought to)\b"
    r"|\bshould (?:you |investors |one )?(?:buy|sell|invest|book|exit|add|hold|consider|accumulate|switch|avoid|stay)\b"
    r"|\b(?:buying|investment|investing|entry|trading|wealth[- ]creation) opportunit(?:y|ies)\b"
    r"|\bopportunit(?:y|ies) (?:to|for) (?:buy|invest|enter|accumulate|add|grab)\b"
    r"|\bstop[- ]?loss(?:es)?\b"
    r"|\btargets? (?:price )?(?:of |at |to |is |was )?" + _RS + r"|\btarget price|\bprice target|\btgt\b"
    r"|\b(?:likely|set|poised|expected|bound|due|ready|primed|tipped) to (?:rally|crash|surge|soar|zoom|skyrocket|tank|plunge|double|triple|fly|"
    r"explode|boom|bounce back|rebound sharply)\b"
    r"|\bmulti-?baggers?\b|\btop picks?\b|\b(?:stock|technical|trading|intraday|weekly|monthly|diwali|budget|muhurat) picks?\b"
    r"|\b(?:stocks?|shares?|scrips?|funds?|etfs?|counters?) to (?:buy|sell|watch|bet on|own|hold|accumulate|add|grab|pick)\b"
    r"|\b(?:top|best) \d+ (?:stocks?|shares?|funds?|etfs?|picks?|bets?|ideas?)\b"
    r"|\bbest (?:stocks?|shares?|funds?|etfs?|bets?|picks?|buys?|investments?)\b"
    r"|\btrading ideas?\b|\bbuy or sell\b|\bbuy,\s?sell\b|\bshould you (?:buy|sell|invest|hold|exit)\b|\bworth (?:buying|investing|a buy)\b",
    re.I)

# Third-party headlines: a tip or a brokerage call (hidden from FinLit's feeds and counted).
TIP = re.compile(
    r"^\s*(?:buy|sell|accumulate|reduce|add|hold|neutral|book profits?(?: in)?|short)\b(?! (?:now|back)\b)[^;:|]{1,90}[;:|]"     # "Buy Syrma SGS Technology; target ..."
    r"|\btargets? (?:price )?(?:of |at |to |is |was )?" + _RS + r"|\btarget price\b|\bprice target\b|\btgt\b"
    r"|\bstop[- ]?loss\b|\b(?:buy|sell|hold|accumulate|reduce|add|outperform|underperform|overweight|underweight) (?:rating|call|recommendation)s?\b"
    r"|\b(?:upgrade[sd]?|downgrade[sd]?|initiates?|initiated|maintains?|reiterates?|retains?)\b[^.;:]{0,40}\b(?:(?:to |at |with |as )(?:an? )?(?:strong )?"
    r"(?:buy|sell|accumulate|reduce|add|outperform|underperform|overweight|underweight)|(?:strong )?(?:buy|sell|accumulate|outperform|underperform|"
    r"overweight|underweight))\b"     # "reduce" and "add" only after "to/at/with/as": "upgraded missiles could reduce US bases" is news (task #587)
    r"|\b(?:stocks?|shares?|scrips?|counters?) to (?:buy|sell|watch|bet on|accumulate|add|pick)\b"
    r"|\bmulti-?baggers?\b|\bbuy or sell\b|\bbuy,\s?sell\b|\bstock picks?\b|\btop picks?\b|\btechnical picks?\b|\bshould you (?:buy|sell|invest|hold)\b"
    r"|\btrading ideas?\b|\bintraday (?:picks?|tips?|calls?|stocks?|trades?|trading (?:ideas?|guide|strategy|setup))\b|\btrade setup\b"
    r"|\b(?:nifty|sensex|bank nifty|stock) (?:prediction|forecast) for\b|\b(?:top|best) \d+ (?:stocks?|shares?|picks?|bets?)\b|\bbest stocks?\b",
    re.I)

# ------------------------------------------------------------------------------------------------ Part 4: the desk's tip list (moved from world/advice.py)
_Q = "['\"‘’“”]"
DESK_TIP = re.compile(
    r"\bbroker'?s'?\s+calls?\b|\bbrokerage calls?\b|\banalyst calls?\b"
    r"|^\s*" + _Q + r"(?:buy|sell|accumulate|hold|reduce|add)" + _Q + r"\s"                       # 'Buy' These Six Cement Stocks
    r"|\((?:buy|sell|accumulate|hold|reduce|add|neutral|outperform|underperform)\)"                 # Broker's call: Vijaya Diagnostic (Buy)
    r"|\b(?:maintains?|retains?|reiterates?)\s+(?:an?\s+|its\s+)?" + _Q + r"?(?:reduce|add|hold|neutral)" + _Q + r"?\s+(?:rating\s+|call\s+)?on\s+"
    r"(?!(?:rates?|interest|repo|the\s+repo|policy|tariffs?)\b)"                                   # Nomura retains reduce on HUL (not: holds on rates)
    r"|\b(?:stock|share|trading|technical|brokerage|analysts?'?)\s+recommendations?\b"
    r"|\brecommend(?:s|ed)?\s+(?:\w+\s+){0,2}(?:stocks?|shares?|scrips?|picks?)\b|\brecommend(?:s|ed)?\s+(?:buy|sell|buying|selling)\b"
    r"|\b\d+(?:\.\d+)?\s?(?:%|per ?cent)\s+upside\b|\bupside (?:potential|target)\b"
    r"|\bis (?:bullish|bearish) on\b|\b(?:bullish|bearish) (?:bets?|calls?|picks?)\b"
    r"|\bpenny stocks?\b|\b(?:diwali|muhurat|dhanteras|budget|new year|samvat) (?:stocks?|picks?)\b"
    r"|\bstocks? for (?:today|tomorrow|next week|the week|this week|long[- ]term|the long term)\b|\bstocks? to (?:consider|own|pick|track)\b"
    r"|\b(?:undervalued|overvalued) (?:stocks?|shares?|picks?|bets?)\b|\bbuy (?:the )?dips?\b|\b(?:buy|sell) signals?\b|\bbreakout stocks?\b"
    r"|\b(?:top|best) (?:stocks?|shares?|picks?|bets?) (?:to|for)\b|\bstocks? under (?:rs\.?|₹|inr)\s?\d",
    re.I)

# FinLit's advice phrases that a third party's headline uses to describe what happened: not a call on their own (Part 4).
DESK_DESCRIBE = re.compile(
    r"^(?:buy|sell|hold|reduce|avoid|accumulate|bullish|bearish|undervalued|overvalued|outperform\w*|underperform\w*|overweight|underweight|recommend\w*)$"
    r"|^(?:you|investors|traders|readers|members|one|people|everyone) (?:should|must|need to|ought to)$",
    re.I)

# ------------------------------------------------------------------------------------------------ Part 11: opening calls and forecasts
NOT_FORECAST = re.compile(r"\b(?:not|never|no|nor) (?:a |an )?(?:forecasts?|predictions?)\b|\bdoes not say how\b", re.I)
OPENING = re.compile(
    r"\b(?:set|poised|likely|expected|seen|tipped|headed|heading|indicated|indicating|signall?(?:ing|s)|points?|pointing|looks?|looking) "
    r"(?:for|to) (?:an? )?(?:open|start|opening)\w*\b"
    r"|\bopen(?:s|ing|ed)? (?:higher|lower|flat|strong|weak|positive|negative|up|down|in the (?:green|red))\b"
    r"|\bgap[- ]?(?:up|down)\b"
    r"|\b(?:positive|negative|higher|lower|strong|weak|firm|soft|muted|flat|subdued|cautious|bullish|bearish) (?:open|opening|start)\b"
    r"|\b(?:will|would|could|may|might|shall|is going to|are going to|likely to|expected to|set to) "
    r"(?:rise|fall|gain|drop|climb|slide|slip|rally|decline|surge|plunge|jump|tumble|open|rebound|recover|extend|move|trade|stay|remain)\b",
    re.I)
# On the desk's other surfaces (not the brief, whose rule stays exactly Part 11's): a clause that disclaims a forecast ("they do not say the
# event will move any price") is taken out too, as "not a forecast" is. Those surfaces had no opening rule before Part 16, so nothing is loosened.
NOT_SAYING = re.compile(r"\b(?:do|does|did|can|could) not (?:say|claim|mean|imply|show|tell)\b[^.;:]*", re.I)
FORECAST = re.compile(r"\b(?:forecasts?|forecasting|predicts?|predicted|predictions?|projections?)\b|\boutlook for (?:today|tomorrow|the (?:day|session|week))\b",
                      re.I)

# ------------------------------------------------------------------------------------------------ ranking
# Every desk string: ranking sectors or companies by how a world event reaches them. "Ranked by importance" (the desk's story order) is not
# a ranking of who gains or loses, so the bare word "rank" is only in the sector heat list below.
RANKING = re.compile(
    r"\b(?:most|least) (?:impacted|affected|hit|exposed to gain|exposed to lose)\b|\b(?:best|worst)[- ]placed\b|\bwinners?\b|\blosers?\b"
    r"|\btop (?:sectors?|gainers? from|beneficiar(?:y|ies))\b|\bbiggest (?:gain|winners?|losers?|beneficiar(?:y|ies))\b|\bexpected (?:gain|return)s?\b"
    r"|\bbeneficiar(?:y|ies) of\b",
    re.I)
# Part 17's own list (tests/test_world_sector_heat.py, prefix match), word for word.
SECTOR_RANKING: Tuple[str, ...] = (
    "most impacted", "most affected", "best placed", "best-placed", "worst placed", "winners", "losers", "top sectors", "biggest gain",
    "expected gain", "expected return", "outperform", "underperform", "rank", "favour", "favor")

# ------------------------------------------------------------------------------------------------ causal words
# Parts 14a, 14b and 17 (their tests' CAUSAL tuples, word for word): substrings a statistics line may not hold.
STATS_CAUSAL: Tuple[str, ...] = (
    "because", "caused", "causes", "due to", "drives", "driven", "driver of", "impact", "effect", "leads to", "results in", "sensitiv",
    "responds", "response", "reacts", "explains", "will move", "forecast of", "predict")
# Part 15 (D100): causal and forecast words a model's sentence may not use (moved from world/impact_v2.py, word for word).
MODEL_CAUSAL = re.compile(
    r"\b(will|would|shall|going to|likely|unlikely|expected to|expects?|set to|poised|bound to|certain(ly)?|definitely|surely|caused?|causes|"
    r"causing|led to|leads? to|result(s|ed)? in|forecasts?|predicts?|predicted|projected|projections?|rall(y|ies|ied)|crash(es|ed)?|surg(e|es|ed)|"
    r"plung(e|es|ed)|soar(s|ed)?|skyrocket\w*|boom\w*|bullish|bearish|upside|downside|opportunit(y|ies)|attractive|undervalued|overvalued|"
    r"cheap|expensive|multibagger|top pick|must|guarantee\w*)\b", re.I)

# ------------------------------------------------------------------------------------------------ the frontend's strict word list
# Parts 25 and 15's frontend tests (liveWidget571.test.tsx, impactCard643.test.tsx) held a stricter bare-word list for the text of a widget's
# lines and an impact card as rendered: any of these words at all. It is mirrored, character for character, in frontend/src/lib/worldWording.ts
# (STRICT_SOURCE), which those tests now import; tests/test_world_wording.py holds the two copies equal.
STRICT_SOURCE = (r"\b(buy|buying|sell|selling|hold|holding on|reduce|avoid|accumulate|target|best|multibagger|top pick|exit|switch|add more|"
                 r"book profit|recommend\w*|should)\b")
STRICT = re.compile(STRICT_SOURCE, re.I)

# ------------------------------------------------------------------------------------------------ Part 19: alerts
ALERT = re.compile(r"\bact (?:now|fast|today)\b|\bdon'?t miss\b|\blast chance\b|\bbefore it'?s too late\b|\bhurry\b|\bmust[- ]see\b|\bnow or never\b",
                   re.I)

# ------------------------------------------------------------------------------------------------ the checker
RULES = ("advice", "opening", "desk_opening", "forecast", "ranking", "sector_ranking", "stats_causal", "model_causal", "strict", "alert")
PROFILES: Dict[str, Tuple[str, ...]] = {
    "desk": ("advice", "desk_opening", "ranking"),                                  # every string FinLit writes on the Global Desk
    "brief": ("advice", "opening", "forecast", "ranking"),                          # Part 11's pre-open brief and evening wrap (its rule exactly)
    "stats": ("advice", "desk_opening", "ranking", "stats_causal"),                 # Parts 14a and 14b's lines
    "sector_heat": ("advice", "desk_opening", "ranking", "sector_ranking", "stats_causal"),   # Part 17
    "model": ("advice", "desk_opening", "ranking", "model_causal"),                 # Part 15's model sentences (the card's text)
    "alert": ("advice", "opening", "forecast", "ranking", "alert"),                 # Part 19 (behind world_alerts)
    "strict": ("advice", "desk_opening", "ranking", "strict"),                      # a rendered widget line or impact card (the frontend's list)
}


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def _found(rx: Pattern[str], text: str) -> List[Tuple[int, str]]:
    return [(m.start(), _norm(m.group(0))) for m in rx.finditer(text)]


def _rule_hits(rule: str, text: str) -> List[Tuple[int, str]]:
    if rule == "advice":
        t = ALLOW.sub(" ", text)
        return [h for rx in (BRIEF_ADVICE, ASK_ADVICE, EXTRA) for h in _found(rx, t)]
    if rule in ("opening", "forecast"):
        return _found(OPENING if rule == "opening" else FORECAST, NOT_FORECAST.sub(" ", text))
    if rule == "desk_opening":
        return _found(OPENING, NOT_SAYING.sub(" ", NOT_FORECAST.sub(" ", text)))
    if rule == "ranking":
        return _found(RANKING, text)
    if rule == "sector_ranking":
        low = text.lower()
        return [(m.start(), w) for w in SECTOR_RANKING for m in re.finditer(rf"\b{re.escape(w)}", low)]
    if rule == "stats_causal":
        low = text.lower()
        return [(low.find(w), w) for w in STATS_CAUSAL if w in low]
    if rule == "model_causal":
        return _found(MODEL_CAUSAL, text)
    if rule == "alert":
        return _found(ALERT, text)
    if rule == "strict":
        return _found(STRICT, text)
    raise ValueError(f"no such wording rule: {rule}")


def hits(text: str, profile: str = "desk", rules: Optional[Sequence[str]] = None) -> List[Tuple[str, str]]:
    """(rule, phrase) for every phrase that breaks a rule of the profile, in order of appearance, each phrase once."""
    text = text or ""
    found: List[Tuple[int, str, str]] = []
    for rule in (rules if rules is not None else PROFILES[profile]):
        found += [(pos, rule, phrase) for pos, phrase in _rule_hits(rule, text)]
    out: List[Tuple[str, str]] = []
    seen = set()
    for _, rule, phrase in sorted(found):
        if phrase not in seen:
            seen.add(phrase)
            out.append((rule, phrase))
    return out


def check(text: str, profile: str = "desk") -> List[str]:
    """The phrases of the text that break the profile's rules ([] when it only describes)."""
    return [p for _, p in hits(text, profile)]


def ok(text: str, profile: str = "desk") -> bool:
    return not hits(text, profile)


def check_all(texts: Iterable[str], profile: str = "desk") -> List[Tuple[str, List[str]]]:
    """Every text that breaks a rule, with its phrases."""
    return [(t, p) for t in texts if (p := check(t, profile))]


# ------------------------------------------------------------------------------------------------ Part 0's functions (finlit/wording.py re-exports them)
def problems(text: str) -> List[str]:
    """Part 0: the phrases in FinLit's own text that read as advice, lower-cased and de-duplicated in order of appearance; [] when it only describes."""
    return [p for _, p in hits(text, rules=("advice",))]


def reads_like_advice(text: str) -> bool:
    return bool(problems(text))


def tip_reason(headline: str) -> Optional[str]:
    """Part 0: the phrase that makes a third-party headline a tip or a brokerage call, or None for news."""
    m = TIP.search(headline or "")
    return " ".join(m.group(0).lower().split()).rstrip(";:| ") if m else None


def is_tip(headline: str) -> bool:
    return tip_reason(headline) is not None


def stats_causal(text: str) -> List[str]:
    """Parts 14a, 14b and 17: the causal words in a statistics line (substrings, as their tests matched them)."""
    low = (text or "").lower()
    return [w for w in STATS_CAUSAL if w in low]


def sector_ranking(text: str) -> List[str]:
    """Part 17: its ranking words in a sector heat line (prefix match, as its test matched them)."""
    low = (text or "").lower()
    return [w for w in SECTOR_RANKING if re.search(rf"\b{re.escape(w)}", low)]
