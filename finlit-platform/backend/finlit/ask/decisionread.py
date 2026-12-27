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
                        r"|\bsuits? (?:[\w-]+ ){0,5}?(?:best|better|most)\b|\b(?:best|better) suited (?:for|to) (?:me|us|my|a|an)\b")
# ... a forecast of a level, a price or a run (always the decision side: "Where will the Sensex close this year?", "more legs left") ...
_FORECAST = re.compile(r"\bwhere will (?:[\w-]+ ){0,4}?(?:close|end|be|trade|settle|go)\b|\bwhat (?:level|price) will\b"
                       r"|\bwill (?:[\w&'-]+ ){1,4}?(?:double|triple|cross|touch|hit|reach|close above|close below|fall below|break|go up|go down)\b"
                       r"|\b(?:room|legs?|steam|juice|upside) (?:left|to run|to go)\b|\bmore legs\b|\bstill (?:have|has) room\b(?! to (?:expand|build|grow its|hire))"
                       r"|\bis (?:[\w-]+ ){0,4}?(?:over|done|finished|peaked) or\b|\ba (?:ceiling|floor|top|bottom) for\b")
# ... a timing or a verdict on acting now ("a buying opportunity?", "is a rotation into pharma warranted now?") ...
_TIMING = re.compile(r"\b(?:warranted|justified|advisable|sensible|wise|prudent) (?:now|today|here|at (?:this|these|current|today))\b"
                     r"|\btime to (?:rotate|switch|enter|exit|buy|sell|book|get in|get out|add)\b|\bfair or (?:stretched|expensive|rich)\b")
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
    only (tools/train_decision_reader.py); returns {"bias", "weights"} pruned below 0.005."""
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


def is_decision(question: str, m: Optional[Dict[str, object]] = None) -> bool:
    """Either reader says decision: then the question never reaches the word writer. Pure (given the model)."""
    m = m or model()
    return structure(question) is not None or score(question, m) >= float(m.get("threshold") or 0.5)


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
