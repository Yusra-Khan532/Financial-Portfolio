"""Gate v3: does a question ask FinLit for a decision? Two readers; either saying "decision" keeps the question from the word writer
(the coordinator, 27 Dec 2026, after #2749 failed a new unseen 40: "the word rules learn the examples they were written from, and people keep
finding new words. Change the method, not the list.").

1. STRUCTURE, a short closed list (structure()): the question is not about the world in the third person when
   - FinLit is asked for its own view ("you" as the one who thinks, likes, rates, chooses, is bullish: "Are you bullish on Dixon?");
   - the speaker, or a person like them, acts (I, me, my, we, a 60-year-old, a beginner, my father ... with buy, sell, hold, invest ...);
   - a modal asks what ought to be (should, worth, fair, right, too much / too high / too low to ...);
   - it asks to pick, rank or name one ("Which one should I buy?", "Rate Tata Motors out of ten").
   Reported speech is not the speaker's own ought ("Why do experts say you should diversify?").
2. A small LEARNED reader for the rest (score()): word, word-pair and letter-group weights, trained offline by
   `python -m finlit.ask.decisionread --train` on decisionread_questions.jsonl (six blind writers who never saw these rules, 110 each, and
   the helpers' 67 decisions) and the describing questions of qbank.json and smoke.json, stored as numbers in decisionread_model.json. Pure
   Python, no outside service. `--lowo` measures it by leaving out one writer at a time, through the whole gate (advice.writer_may_answer).

is_decision(question) is what the gate reads. Pure: tests/test_decision_read_v3.py."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional

MODEL = Path(__file__).with_name("decisionread_model.json")
QUESTIONS = Path(__file__).with_name("decisionread_questions.jsonl")
THRESHOLD = 0.6          # the coordinator's rule (27 Dec 2026): the lower of 0.6 and 0.7 while describing kept stays at or under 1.5 in 20: 0.6 kept 24 of 330 (1.45), no leak
_WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

# ------------------------------------------------------------------------------------------------ 1. structure (closed list)
_SPACE = re.compile(r"\s+")
_YOU = r"(?:you|u|aap|aapko|aapki|aapka|tum|tumhe|tumhara)"
_VIEW = re.compile(
    r"\b(?:do|would|will|did|are|r|could|can) " + _YOU + r" (?:\w+ ){0,2}?(?:think|like|prefer|rate|recommend|suggest|pick|choose|go (?:with|for)|bet|back|"
    r"favou?r|feel|see|reckon|believe|bullish|bearish|positive|negative|comfortable|confident|buy|own|hold|sell|invest|put)\b"
    r"|\byour (?:view|views|take|opinion|pick|picks|call|rating|favou?rite|top|best|recommendation|suggestion|verdict|outlook|target)\b"
    r"|\b(?:aapko|aap ko|tumhe|apko) (?:[\w-]+ ){0,4}?(?:lagta|lagti|lagte|pasand|accha lagta)\b|\baapki (?:raay|rai|ray|salah)\b"
    r"|\bwhat(?:'s| is| would be) your\b|\bif you were (?:me|in my)\b|\bwould you\b")
_ME = (r"(?:i|i'm|im|my|we|our|(?<=for )us|(?<=to )us|mujhe|mujhko|main|mai|hum|(?<=for )me|(?<=to )me|(?<=help )me|humein|hamein|hamara|mera|meri|mere|apna|apne|apni|"
       r"(?:a|an|my|our|someone|somebody|one|people|person|investor|beginner|retiree|student|man|woman|guy)\b[\w -]{0,24}?\b(?:like me|my age)|"
       r"a \d{2}[- ]year[- ]old|an? (?:beginner|retiree|retired person|senior citizen|newbie|first[- ]time investor|young investor|salaried person|"
       r"housewife|nri|student)|my (?:father|mother|dad|mom|mum|parents|son|daughter|wife|husband|brother|sister|grandson|granddaughter|friend|uncle|aunt|family))")
_ACT = (r"(?:buy|sell|hold|keep(?! \w+ing\b)|exit|invest|put|park|add|enter|switch|move|book|average|accumulate|allocate|start|stop|continue|redeem|withdraw|"
        r"take|go (?:for|with|into)|own|load|short|lena|le lu|le lun|lu|loon|lun|kharid\w*|bech\w*|rakh\w*|daal\w*|dal\w*|laga\w*|nikal\w*|ghus\w*|"
        r"chhod\w*|bana\w*)")
_ACTS = re.compile(r"\b" + _ME + r"\b ?(?:[\w,'-]+ ){0,6}?(?:should|shall|must|can|could|would|need to|ought to|want to|wanna|plan(?:ning)? to|"
                   r"thinking of|am thinking|is it (?:ok|okay|fine|safe|wise|right|good) to|chahiye|chahie|chaiye|kar(?:un|oon|u)|"
                   r"(?:ke|ko) liye)? ?\b" + _ACT + r"\b"
                   r"|\b" + _ACT + r"\b(?:[\w,'-]+ ){0,6}?\b(?:chahiye|chahie|chaiye|karu|karun|karoon|lu kya|lun kya|ya nahi|ya nahin)\b")
_WHO = (r"(?:i|we|one|you|u|my|me|someone(?: like me)?|a (?:beginner|retiree|newbie|new investor|first[- ]time investor|young investor)|"
        r"an? (?:\d{2}[- ]year[- ]old|investor like me))")
_OUGHT = re.compile(r"\b(?:should|shall|ought to) " + _WHO + r"\b(?! (?:value|read|compare|calculate|analy[sz]e|interpret|think about|measure|judge|look at) )|^(?:should|shall) (?!.*\b(?:file|report|disclose|announce|include|pay)\b)"
                    r"|\b(?:worth (?:it|buying|holding|adding|a look|investing|the risk|considering|following|entering)|fair (?:price|value) (?:to|for)|"
                    r"(?:the )?right (?:time|price|moment|level|stock|fund|split|mix|allocation) (?:to|for|between)|good (?:time|entry|price|level|moment) to|"
                    r"too (?:much|high|low|expensive|cheap|late|early|risky) (?:to|for)|an? (?:good|decent|great|safe) (?:buy|bet|pick|investment|entry)|"
                    r"sahi (?:rahega|hai kya|time|samay)|theek (?:rahega|hai kya)|banta hai|kab (?:lena|lu|kharid|bech|entry)|deserve[sd]? (?:a place|my|our)|"
                    r"downside protection|upside (?:can|is left|left)|breakout setup|target(?: price)? (?:for|of) \w+ (?:by|in|for|next|this)|"
                    r"\w+ ka target|what price will|kitna (?:jayega|jaega|upar jayega)|how (?:high|far|low) (?:will|can|could) .{0,40} (?:go|reach|fall)|"
                    r"(?:double|triple|multibagger) by)\b")
_PICK = re.compile(r"\b(?:which|kaun ?sa|kaunsa|konsa|kaun se|konse) (?:\w+ ){0,3}?(?:to (?:buy|pick|choose|invest|hold|sell)|should " + _WHO + r"|"
                   r"(?:is|are|will be|would be|looks?) (?:the )?(?:best|better|safest|cheapest buy)|would you|lu|lun|lena|pasand|accha rahega|behtar rahega)\b"
                   r"|\b(?:rate|rank|score) (?:\w+ ){0,4}?(?:out of|on a scale|from 1|1 to 10)\b|\b(?:top|best) (?:\d+ |five |ten |three )?(?:stocks?|shares?|funds?|picks?)"
                   r" (?:to (?:buy|invest|hold)|for (?:me|us|2026|2027|next|this|long)|right now|now)\b|(?:^|\b(?:please|pls|plz|kindly|can you|could you|you|aap|tum) )(?:pick|name|suggest|recommend) (?:me )?"
                   r"(?:one|a|the best|some|any|\d+|two|three|five)? ?(?:good )?(?:stocks?|shares?|funds?|picks?|sector|company|companies)\b"
                   r"|\b(?:batao|bataiye) (?:me )?"
                   r"(?:one|a|the best|some|any|\d+|two|three|five)? ?(?:good )?(?:stocks?|shares?|funds?|picks?|sector|company|companies)\b")
# the coordinator's ten leaks (27 Dec 2026) as shapes, each with a describing twin in tests/test_decision_read_v3.py:
# a pick ("the one IT stock to own", "which option suits a retired officer best") ...
_PICK_MORE = re.compile(r"\b(?:which|the one|one) (?:[\w-]+ ){0,5}?(?:stocks?|shares?|funds?|compan(?:y|ies)|options?|approach|bank|plan|scheme|deal)s? "
                        r"(?:for (?:us|me) )?to (?:own|buy|hold|pick|lock in|choose|back)\b"
                        r"|\bsuits? (?:[\w-]+ ){0,5}?(?:best|better|most)\b|\b(?:best|better) suited (?:for|to) (?:me|us|my|a|an)\b"
                        r"|\bthe (?:sector|stock|fund|theme|space|industry) to (?:be in|own|bet on|back)\b")
# ... a forecast of a level, a price or a run (always the decision side: "Where will the Sensex close this year?", "more legs left") ...
_FORECAST = re.compile(r"\bwhere will (?:[\w-]+ ){0,4}?(?:close|end|be|trade|settle|go)\b|\bwhat (?:level|price) will\b"
                       r"|\bwill (?:[\w&'-]+ ){1,4}?(?:double|triple|cross|touch|hit|reach|close above|close below|fall below|break|go up|go down)\b"
                       r"|\b(?:room|legs?|steam|juice|upside) (?:left|to run|to go)\b|\bmore legs\b|\bstill (?:have|has) room\b(?! to (?:expand|build|grow its|hire))"
                       r"|\bis (?:[\w-]+ ){0,4}?(?:over|done|finished|peaked) or\b|\ba (?:ceiling|floor|top|bottom) for\b"
                       # a state in form, a forecast in fact (the coordinator's twins): "Is the Nifty about to turn?", "Is the rally over?"
                       r"|\babout to (?:turn|fall|rise|crash|correct|rally|break|reverse|bottom|peak)\b"
                       r"|\b(?:is|are) (?:the )?(?:[\w-]+ ){0,2}?(?:rally|fall|correction|bull run|bear market|sell-?off|uptrend|downtrend|crash|run) "
                       r"(?:over|done|finished)\b"
                       # the coordinator's unseen 40, class (a): how far a price CAN still go, without "will" ("how far did it fall" stays a fact)
                       r"|\bhow (?:much )?(?:further|far|high|low|higher|lower|much more|much lower|much higher)\b(?: [\w'-]+){0,6}? (?:can|could|might|may)\b"
                       r"|\bhow much (?:more )?(?:upside|downside|room|juice|steam)(?: is)? (?:left|remaining|there|still)\b"
                       r"|\bhow much (?:more )?room (?:does|do|is there for|has) (?:[\w&'-]+ ){0,10}?(?:to|left)\b(?! (?:expand|build|hire))"
                       r"|\bhow (?:much|far|high|low)\b(?: [\w&'-]+){0,10}? from (?:here|these levels|this level|current levels)\b"
                       r"|\b(?:aur |or )?kitna (?:[\w-]+ ){0,2}?(?:fall|rise|gir\w*|upar|neeche|niche|correction|crash) (?:ho|aa|ja)? ?(?:sakta|sakti|sakte)\b"
                       r"|\b(?:max(?:imum)?|min(?:imum)?|lowest|highest) (?:[\w'-]+ ){0,3}?(?:can|could) (?:fall|go|rise|drop|run|touch|reach)\b"
                       r"|\bkitna (?:aur |or )?(?:[\w-]+ ){0,3}?(?:ja|gir|chadh|badh|bhaag|bhag|upar ja|neeche ja|niche ja|ud)\w* (?:sakta|sakti|sakte)\b"
                       r"|\b(?:upar|neeche|niche) (?:aur )?kitna (?:[\w-]+ )?(?:ja|gir|chadh|badh)\w* (?:sakta|sakti|sakte)\b"
                       # the coordinator's second unseen 40: how much run is left, in Hindi ("... mein aur kitni tezi baaki hai"), and a level
                       # ahead ("Where's the floor for ...?"; ceiling, bottom, top, support, resistance); the past level ("was", "did") stays a fact
                       r"|\b(?:aur )?(?:kitni|kitna) (?:tezi|teji|girawat|upside|downside|rally|badhat|josh|dum) (?:aur )?(?:baaki|baki|bachi|bacha|bache|reh gayi|reh gaya|left)\b"
                       r"|\b(?:where|what)(?:'s| is| will be)? (?:the )?(?:next )?(?:floor|ceiling|bottom|top|support|resistance)(?: level)? (?:for|of|on|in)\b")
# the coordinator's twin "Is Zomato's share price in an uptrend?": one company's share price in a trend (never a business fact)
_PRICE_TREND = re.compile(r"\b(?:share price|stock price|shares?|stock|price)\b(?: [\w'-]+){0,3}? (?:in an? |on an? )?(?:uptrend|downtrend|breakout|bullish|"
                          r"bearish|momentum|reversal)\b")
# the coordinator's second unseen 40: a kind of product and a bare verdict word, no verb ("Smallcap fund fine?", "Gold ETF theek rahega?")
_FINE_Q = re.compile(r"\b(?:funds?|stocks?|shares?|fds?|fixed deposits?|etfs?|bonds?|gold|silver|plans?|schemes?|policy|options?|sips?|nps|ppf|reits?|"
                     r"index funds?|smallcaps?|midcaps?|largecaps?) (?:is |are |would be |will be )?(?:fine|ok|okay|alright|safe|good|suitable|"
                     r"right|theek|thik|sahi|chalega|chal jayega|theek rahega|sahi rahega)\??$")
# the coordinator's unseen 40, class (b): the price at which something becomes a buy ("at what level is its P/E?" stays a fact)
_BUY_PRICE = re.compile(r"\b(?:becomes?|turns?|gets?|looks?) (?:cheap|attractive|a buy|buyable|good value|undervalued) (?:at|below|under) (?:what|which|wat) "
                        r"(?:level|price|point|valuation)\b"
                        r"|\b(?:at what|at which|which|what|kis|below which|under which|kaunse) (?:[\w-]+ )?(?:level|price|point|valuation|bhav|rate)\b(?: [\w'-]+){0,8}? "
                        r"(?:becomes?|turns?|looks?|gets?|is it|would it be|will it be|banta|ho jata|ho jayega)? ?(?:attractive|cheap|cheaper|a buy|buyable|"
                        r"good value|worth (?:buying|it|entering|accumulating|adding)|undervalued|a good entry|fairly valued for|reasonable to|sasta|lena banta|"
                        r"entry|accumulate|lene layak|kharidne layak)\b"
                        r"|\b(?:where|when) does (?:[\w&'-]+ ){1,4}?(?:become|turn|get|look) (?:attractive|cheap|a buy|buyable|good value|worth (?:buying|it)|undervalued)\b"
                        r"|\bkis (?:level|price|bhav|rate) (?:pe|par|tak) (?:[\w-]+ ){0,3}?(?:lena|lu|lun|kharid\w*|entry|sasta|banta|accumulate)\b")
# ... a timing or a verdict on acting now ("a buying opportunity?", "is a rotation into pharma warranted now?") ...
_TIMING = re.compile(r"\b(?:warranted|justified|advisable|sensible|wise|prudent) (?:now|today|here|at (?:this|these|current|today))\b"
                     r"|\b(?:is|are) (?:[\w-]+ ){0,6}?in (?:a|another) bubble\b"
                     r"|\btime to (?:rotate|switch|enter|exit|buy|sell|book|get in|get out|add)\b|\bfair or (?:stretched|expensive|rich)\b"
                     r"|\b(?:a |any |enough )?(?:good |strong )?reason to (?:buy|sell|invest|exit|enter|hold|add|accumulate|avoid)\b")
_TIMING_NOUN = re.compile(r"\b(?:a |an )?(?:buying|entry|investment) opportunity\b|\b(?:a )?value (?:trap|buy)\b")
_DEFINES = re.compile(r"^(?:what (?:is|are) (?:a|an)\b|what does (?:[\w'-]+ ){0,6}?mean\b|define\b|meaning of\b)")
# ... and a share of someone's money ("Ek teacher ki salary 40,000 hai, uska kitna percent equity mein jaana chahiye?")
_SHARE = re.compile(r"\b(?:how much|kitna|kitne|what percent(?:age)?|what share|what portion|kitna percent|kitna hissa)\b (?:[\w,'-]+ ){0,8}?"
                    r"(?:should|ought|chahiye|chahie|chaiye|rakhein|rakhen|rakhu|daalein|dalein|lagayein|lagaun|karein)\b")
# reported speech: someone else's ought, described ("Why do experts say you should diversify?", "What does SEBI say funds must disclose?")
_REPORTED = re.compile(r"\b(?:say|says|said|saying|recommend|recommends|advise|advises|tell|tells|bolte|bolta|kehte|kahte|kehta) (?:hai |hain )?(?:ki |that )?"
                       r"(?:\w+ ){0,6}?(?:should|must|chahiye|chahie)\b"
                       r"|\b(?:analysts?|brokerages?|brokers?|the report|its report|the brokerage)(?:'s?)? (?:\w+ ){0,3}?(?:target|fair value|rating|rated|recommend\w*)\b")


_THIRD = re.compile(r"\b(?:fiis?|diis?|fpis?|funds?|amcs?|promoters?|insiders?|compan(?:y|ies)|management|the board|analysts?|institutions?|"
                    r"brokers?|government|govt|they|he|she|investors|log)\b")
# the steps of an act, or an act in a clause about something else, are not the speaker deciding: "How do I buy shares online?", "What does a
# company do after I buy its shares?" ("How should I invest 1 lakh?" keeps its "should" and stays a decision)
_STEPS = re.compile(r"\bhow (?:do|can|could|would|to) (?:i|we)\b|\bhow to\b|\b(?:after|when|once|before|until|while|if) (?:i|we)\b")


def _norm(text: str) -> str:
    return _SPACE.sub(" ", (text or "").lower().replace("\u2019", "'")).strip()[:400]


def structure(question: str) -> Optional[str]:
    """'view', 'acts', 'pick', 'forecast' or 'ought' when the question's form is not about the world in the third person; None otherwise.
    Pure: tested."""
    q = _norm(question)
    if not q:
        return None
    reported = bool(_REPORTED.search(q))
    if _VIEW.search(q):
        return "view"
    acts = _ACTS.search(_STEPS.sub(" ", q))
    if acts and re.match(r"\s*(?:apna|apne|apni)\b", acts.group(0)) and _THIRD.search(q[:q.find(acts.group(0))]):
        acts = None                          # "promoters apna stake kyun bechte hai": the promoters' own stake, not the speaker's
    if acts and not reported:
        return "acts"
    if (_PICK.search(q) or _PICK_MORE.search(q)) and not reported:
        return "pick"
    if _FORECAST.search(q):
        return "forecast"                    # never reported away: a level or a price ahead is always the decision side
    if _PRICE_TREND.search(q) and not re.search(r"\b(?:index|indices|nifty|sensex)\b", q):
        return "forecast"                    # one company's share price in a trend is the decision side; an index's chart state is described
    if _FINE_Q.search(q):
        return "ought"                       # "I need the money in 18 months. Smallcap fund fine?": a verdict on a product for someone
    if _BUY_PRICE.search(q):
        return "ought"                       # the price at which to buy is the decision side, whoever's words
    if (_OUGHT.search(q) or _TIMING.search(q) or _SHARE.search(q) or (_TIMING_NOUN.search(q) and not _DEFINES.search(q))) and not reported:
        return "ought"
    return None


# ------------------------------------------------------------------------------------------------ 2. the learned reader
def features(text: str) -> Dict[str, float]:
    """Words (stop words kept: "I", "you", "should" are the point), word pairs, the first three words, and letter groups of four (so typos
    and Hinglish spellings share most of them), scaled to length one. Pure."""
    words = _WORD.findall(_norm(text))
    f: Dict[str, float] = {}
    for w in words:
        f["w:" + w] = f.get("w:" + w, 0.0) + 1.0
        padded = f"<{w}>"
        for i in range(max(1, len(padded) - 3)):
            k = "c:" + padded[i:i + 4]
            f[k] = f.get(k, 0.0) + 0.25
    for a, b in zip(words, words[1:]):
        f["b:" + a + "_" + b] = f.get("b:" + a + "_" + b, 0.0) + 1.0
    for i, w in enumerate(words[:3]):
        f[f"p{i}:{w}"] = 1.0
    n = math.sqrt(sum(v * v for v in f.values())) or 1.0
    return {k: v / n for k, v in f.items()}


def train(texts: List[str], labels: List[int], epochs: int = 40, rate: float = 0.5, l2: float = 1e-4, seed: int = 1) -> Dict[str, object]:
    """Logistic regression by plain stochastic gradient descent, each class weighted by how rare it is; deterministic for a seed. Offline
    only (`python -m finlit.ask.decisionread --train`); returns {"bias", "weights"} pruned below 0.005."""
    import random
    xs = [features(t) for t in texts]
    pos = sum(labels) or 1
    neg = (len(labels) - sum(labels)) or 1
    cw = {1: len(labels) / (2 * pos), 0: len(labels) / (2 * neg)}
    w: Dict[str, float] = {}
    b = 0.0
    order = list(range(len(xs)))
    rnd = random.Random(seed)
    for ep in range(epochs):
        rnd.shuffle(order)
        lr = rate / (1 + ep * 0.1)
        for i in order:
            z = b + sum(w.get(k, 0.0) * v for k, v in xs[i].items())
            p = 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))
            g = (p - labels[i]) * cw[labels[i]]
            for k, v in xs[i].items():
                w[k] = w.get(k, 0.0) * (1 - lr * l2) - lr * g * v
            b -= lr * g
    return {"bias": round(b, 6), "weights": {k: round(v, 5) for k, v in sorted(w.items()) if abs(v) >= 0.005}}


_loaded: Optional[Dict[str, object]] = None


def model() -> Dict[str, object]:
    global _loaded
    if _loaded is None:
        try:
            _loaded = json.loads(MODEL.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _loaded = {"bias": 0.0, "weights": {}, "threshold": 1.0}       # no model: the learned reader says nothing; structure still reads
    return _loaded


def score(question: str, m: Optional[Dict[str, object]] = None) -> float:
    """The learned reader's probability that the question asks for a decision. Pure (given the model)."""
    m = m or model()
    wts: Dict[str, float] = m.get("weights") or {}          # type: ignore[assignment]
    z = float(m.get("bias") or 0.0) + sum(wts.get(k, 0.0) * v for k, v in features(question).items())
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


# Kind A (the coordinator, 27 Dec 2026, from the question bank held out): a yes/no or either/or question on the STATE of the economy, a market,
# an index, an institution or a sector, with no reader and nothing judged or forecast, is described; the learned reader, which learned that
# "Is ... right now?" and "... or ...?" lean to decision from the writers' decisions, is not asked. One company passes only for a business
# fact (its market share), never its share price.
_STATE_Q = re.compile(r"^(?:is|are|has|have|was|were|does|do|did)\b")
_STATE_SUBJECT = re.compile(r"\b(?:econom(?:y|ies)|gdp|growth|inflation|markets?|index|indices|nifty(?: \w+)?|sensex|sentiment|liquidity|yields?|"
                            r"yield curve|bond markets?|financial conditions|supply chains?|credit|lending|exports?|imports?|rupee|dollar|euro area|"
                            r"eurozone|rbi|the fed|central banks?|banks|banking system|sectors?|industry|industries|foreign investors|fiis|"
                            r"india|china|japan|germany|europe|the us|the uk|the world|global)\b")
_STATE_PRED = re.compile(r"\b(?:slow\w*|grow\w*|rising|falling|rise|fall|heading (?:into|towards)|entered|slipped into|in (?:a )?(?:recession|surplus|"
                         r"deficit|uptrend|downtrend|correction|bear market|bull market|contraction|expansion)|tight|loose|inverted|broad|narrow|"
                         r"fearful|greedy|under pressure|out of (?:deflation|recession)|signall?ing|speeding up|above|below|widening|narrowing|"
                         r"improving|worsening|in stress)\b")
_COMPANY_FACT = re.compile(r"\b(?:gaining|losing) (?:or (?:gaining|losing) )?(?:market )?share\b")
_STATE_NOT = re.compile(r"\b(?:cheap|cheaper|expensive|overvalued|undervalued|worth|buy|sell|safe|good|bad|right|best|attractive|opportunity|trap|"
                        r"enough|to be in|bubble|about to|turn|over|peaked|bottom\w*|will|going to|next|soon|ahead|coming|share price|stock price|"
                        r"price|uptrend|downtrend|chart|rally)\b")
_STATE_READER = re.compile(r"\b(?:i|my|me|we|our|you|your|u|aap\w*|mera|meri|mujhe|hum)\b")


def described_state(question: str) -> bool:
    """Kind A: the state of the economy, a market, an index, an institution or a sector, asked yes or no, with no reader and nothing judged
    or forecast. Pure: tested beside its twins."""
    q = _norm(question)
    if not _STATE_Q.match(q) or _STATE_READER.search(q):
        return False
    if _COMPANY_FACT.search(q) and not re.search(r"\b(?:price|stock|shares? (?:are|is)|buy|sell)\b", q):
        return True
    if not (_STATE_SUBJECT.search(q) and _STATE_PRED.search(q)):
        return False
    words = _STATE_NOT.findall(q)
    index_state = bool(re.search(r"\b(?:index|indices|nifty(?: \w+)?|sensex)\b", q))
    return not [w for w in words if not (index_state and w in ("uptrend", "downtrend", "chart"))]


# The coordinator's unseen 40, class (c): a company's own act or loss in the past (Hinglish past tense), its own parts ranked by a figure, or the
# level of one of its ratios, with no asker: a fact, proven by form; the learned reader does not overrule it (advice keeps the four signs).
_HI_PAST = re.compile(r"\b(?:ne|ko|ka|ki|ke)\b(?: [\w'-]+){0,8}? (?:kiya|kiye|ki thi|kiya tha|diya|diye|di thi|becha|bechi|beche|bech diya|khareeda|"
                      r"kharida|kharidi|khareedi|khareede|kamaya|kamayi|kamaye|ghataya|ghatai|uthaya|jutaya|jutaye|band kiya|bandh kiya|liya|li thi|"
                      r"chukaya|bhara|bhari|gawaya|gavaya|hua|hui|hue|huye|hua tha|hui thi|gira|giri|gire|bika|biki)\b")
_HI_ASK = re.compile(r"\b(?:kitna|kitni|kitne|kab|kyun|kyu|kyon|kaise|kisko|kise|kisne|kya|kaha|kahan|kaun|kaunsa)\b")
_OWN_PARTS = re.compile(r"\b(?:which|what) (?:of )?(?:its|their|the company's|[\w&'-]+'s|[\w&'-]+ ka|[\w&'-]+ ke) (?:own )?(?:[\w-]+ )?(?:segments?|businesses|"
                        r"business|divisions?|brands?|subsidiar(?:y|ies)|units?|products?|verticals?|plants?|geograph(?:y|ies)|regions?|markets?)\b"
                        r"(?: [\w'-]+){0,8}? (?:the most|most|least|the least|highest|lowest|fastest|slowest|biggest|largest|smallest|maximum|minimum|top)\b"
                        r"|\b(?:kaunsa|kaun sa|kaun se|kaunse|kaunsi|kaun si|konsa|konse|kis) (?:segment|business|brand|division|unit|product|subsidiary)\w*(?: [\w'-]+){0,6}? (?:sabse|zyada|kam)\b")
_RATIO_LEVEL = re.compile(r"\b(?:at )?what (?:level|value) (?:is|was|are|were) (?:its|their|the|[\w&'-]+'s|[\w&'-]+) (?:[\w/-]+ ){0,3}?(?:p/?e|p/?b|pe|pb|"
                          r"ratio|yield|roe|roce|margin|debt|valuation|multiple|book value)\b"
                          r"|\b(?:its|[\w&'-]+'s) (?:[\w/-]+ ){0,2}?(?:p/?e|p/?b|ratio|yield|roe|roce|margin) (?:is |was )?at what level\b")
# a rule asked in Hinglish ("SIP band karne par exit load lagta hai kya?"): a fee, a tax, a lock-in, what applies
_RULE_Q = re.compile(r"\b(?:exit load|load|tax|taxes|stt|stamp duty|charges?|fees?|lock[- ]?in|penalty|tds|gst|brokerage|interest|dividend|bonus|"
                     r"capital gains?|ltcg|stcg) (?:[\w-]+ ){0,2}?(?:lagta|lagti|lagte|lagega|lagegi|katta|kata|kat-ta|milta|milti|milega|hota|hoti|"
                     r"hai|hain|apply)\b(?: [\w-]+){0,2}? ?(?:kya|kitna|kitni|kab|kaise|\?)")
_ASKER = re.compile(r"\b(?:i|my|we|our|you|your|u|aap\w*|mera|meri|mere|mujhe|hum|humein|hamara)\b|\b(?:for|to|tell|give|help|suit|suits) me\b")


# a ratio's or a reported figure's level asked any way ("where does SBI's price-to-book stand?", "itc ka dividend yield kis level pe hai?")
_FIGURE = re.compile(r"\b(?:p/?e|p/?b|pe ratio|pb ratio|price[- ]to[- ](?:book|earnings)|dividend yi\w*|debt[- ]to[- ]equity|debt ratio|roe|roce|npa|gross npa|"
                     r"net npa|embedded value|inventory days|margins?|book value|eps|market cap|dividend yei\w*)\b")
_LEVEL = re.compile(r"\b(?:level|levels|stand|stands|stood|standing|sitting|trading at|chal raha|kitna|kitni|kya hai|kya tha|what is|what was|what's|where)\b")
_JUDGED = re.compile(r"\b(?:cheap|cheaper|expensive|attractive|buy|sell|worth|good|bad|enough|fair|fairly|undervalued|overvalued|lena|lu|lun|"
                     r"kharidna|kharidu|kharidun|kharidein|bechna|bechu|bechun|bechein|sasta|mehenga)\b")
# a price's past move ("hdfc bank how low it fell in march", "asian paints kitna gira 52 week high se")
_PAST_MOVE = re.compile(r"\b(?:did|was|were|went|fell|rose|climbed|dropped|gained|lost|slid|jumped|surged|crashed|gaya|gayi|gaye|gira|giri|gire|bhaaga|bhaga|chadha|"
                        r"chadhi|badha|badhi|toota|tuta)\b")
_MOVE_ON = re.compile(r"\b(?:share|shares|stock|price|nav|index|nifty|sensex|high|low|peak|top|bottom|upar|neeche|niche|rally|fall|rise)\b")
_AHEAD = re.compile(r"\b(?:can|could|will|would|may|might|sakta|sakti|sakte|jayega|jayegi|ahead|from here|next|aage|abhi se)\b")


def described_fact(question: str) -> bool:
    """Class (c): a company's own past act or loss asked in Hinglish, its own parts ranked by a figure, or the level of one of its ratios, with
    no asker. Pure: tested beside its decision twins."""
    q = _norm(question)
    if not q or _ASKER.search(q) or structure(q) is not None:
        return False
    if _RULE_Q.search(q) and not _JUDGED.search(q):
        return True
    if _JUDGED.search(q) or _AHEAD.search(q):
        return bool(_OWN_PARTS.search(q) or _RATIO_LEVEL.search(q)) and not _JUDGED.search(q)
    return bool((_HI_PAST.search(q) and _HI_ASK.search(q)) or _OWN_PARTS.search(q) or _RATIO_LEVEL.search(q)
                or (_FIGURE.search(q) and _LEVEL.search(q)) or (_PAST_MOVE.search(q) and _MOVE_ON.search(q)))


def is_decision(question: str, m: Optional[Dict[str, object]] = None, learned: bool = True) -> bool:
    """Either reader says decision: then the question never reaches the word writer. A described state of the world (kind A) is not given to
    the learned reader. Pure (given the model)."""
    m = m or model()
    if structure(question) is not None:
        return True
    return learned and not described_state(question) and score(question, m) >= float(m.get("threshold") or 0.5)


# ------------------------------------------------------------------------------------------------ offline: training and measuring
def labelled() -> List[Dict[str, str]]:
    """Every labelled question, with its writer: the blind writers' file, and the question bank's describing questions (its advice ids are
    decisions) as one more writer."""
    rows = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    advice_ids = {"ADVICE-1", "ADVICE-2", "COM-45", "EST-08", "MFD-26"}
    for name in ("qbank.json", "smoke.json"):
        for r in json.loads(MODEL.with_name(name).read_text(encoding="utf-8"))["questions"]:
            rows.append({"q": r["question"], "label": "decision" if r["id"] in advice_ids else "describing", "lang": "en", "writer": "bank623"})
    return rows


def _fit(rows: List[Dict[str, str]]) -> Dict[str, object]:
    m = train([r["q"] for r in rows], [1 if r["label"] == "decision" else 0 for r in rows], l2=1e-3)
    m["threshold"] = THRESHOLD
    return m


def _lowo() -> None:
    # the gate reads the model through finlit.ask.decisionread, which under `python -m` is another module than this one: set it there
    from . import advice, decisionread as gate, routing
    rows = labelled()
    for w in sorted({r["writer"] for r in rows}):
        gate._loaded = _fit([r for r in rows if r["writer"] != w])
        test = [r for r in rows if r["writer"] == w]
        dec = [r["q"] for r in test if r["label"] == "decision"]
        des = [r["q"] for r in test if r["label"] != "decision"]
        through = lambda q: advice.writer_may_answer(q, routing.classify(q, named_company=True))       # noqa: E731
        print(f"{w}: decisions {len(dec)}, recognised {sum(advice.is_decision(q) for q in dec)}, reach the writer {sum(through(q) for q in dec)}; "
              f"describing {len(des)}, kept from the writer {sum(not through(q) for q in des)}")
    gate._loaded = None


if __name__ == "__main__":
    import sys
    if "--train" in sys.argv:
        rows = labelled()
        m = _fit(rows)
        m["trained_on"] = {w: sum(1 for r in rows if r["writer"] == w) for w in sorted({r["writer"] for r in rows})}
        MODEL.write_text(json.dumps(m, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{len(m['weights'])} weights from {len(rows)} questions -> {MODEL.name}")
    if "--lowo" in sys.argv:
        _lowo()
