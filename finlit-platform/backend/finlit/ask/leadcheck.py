"""Does the answer's first sentence answer the question asked? (the coordinator, 27 Dec 2026: the grader passed answers to another question:
the put-call ratio answered with factor ETFs' cost, "is the market open on this holiday" with what a bonus issue is, "what is inflation" with
euro area inflation, an unnamed company's promoter holding with La Opala's.)

A pure rule, not resting on the model grader. It reads an answer led by a FinLit Learn FAQ (the lead line cites "... › Questions people ask ›
<the FAQ's own question> · date") and asks three things of that FAQ against the question asked:
  1. no company the question does not name (a name that only extends one it gives, "Tata Motors" to "Tata Motors Passenger Vehicles", is the
     same company);
  2. no place the question does not name (India is never answered by the euro area or the world);
  3. the same measure: the FAQ's question and its first sentence carry at least 30% of the question's own words, among them one of its three
     rarest (rarity counted over FinLit's question bank, so "put-call" weighs more than "ratio").
A word of the question answered by its opposite ("equity" by "debt", "bought" by "sold") fails first, whatever else is shared.
An FAQ whose words all sit inside the question asked (a narrower restatement), or that carries 80% of them, answers it. Tightens only: it can
turn a pass into a fail, never a fail into a pass. Labelled examples: WRITER's 40 and 20 fresh pairs (tests/test_grader_lead_answers_b3.py)."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Optional, Set, Tuple

_STOP = set("""a an the is are was were be been do does did what which who whom whose when where why how much many and or of in on at to for from
by with it its this that these those there their they them i me my we our you your can could would should will shall may might than then now
today current currently latest last next new year years month months week quarter india indian s tell explain mean means meaning about any some
all more most less least get got has have had not no yes give gives given show shows shown say says said like into over under often""".split())
_GENERIC = set("market markets stock stocks share shares company companies data figure figures number numbers rate rates price prices fund funds "
               "economy economic sector sectors money".split())
_PLACES = re.compile(r"\b(euro area|eurozone|europe|european|united states|america|american|china|chinese|japan|japanese|world|global|germany|"
                     r"uk|britain|us)\b", re.I)
_US_ASKED = re.compile(r"\b(s&p|nasdaq|dow|wall street|fed|federal reserve)\b", re.I)
_MONTHS = set("january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct nov "
              "dec monday tuesday wednesday thursday friday saturday sunday".split())
_NOT_A_NAME = set("india indian nifty sensex finlit learn rbi sebi fed bse nse us usa gdp cpi wpi ipo sip etf fii fiis dii diis mpc fomc ecb imf "
                  "amfi".split())
_CITE = re.compile(r"› Questions people ask › (.{3,300}?) · ")
_FIRST = re.compile(r"(?<=[.?!]) ")
# A one-word swap is the point of the question (the coordinator, 27 Dec 2026): "equity" answered by "debt", "minimum" by "maximum", "bought" by
# "sold". Where a word of the question is missing from the FAQ and its opposite stands there instead, the FAQ answers another question.
_PAIRS = ("equity debt", "minimum maximum", "min max", "buy sell", "bought sold", "buying selling", "buyer seller", "purchase sale", "rise fall",
          "rose fell", "rising falling", "gain loss", "gainer loser", "profit loss", "high low", "higher lower", "highest lowest", "top bottom",
          "large small", "larger smaller", "largest smallest", "largecap smallcap", "long short", "call put", "inflow outflow", "import export",
          "imports exports", "increase decrease", "up down", "positive negative", "gross net", "nominal real", "standalone consolidated",
          "before after", "monthly annual", "monthly yearly", "quarterly annual", "open closed", "listed unlisted", "direct regular",
          "active passive", "upper lower", "best worst", "fastest slowest", "cheapest costliest", "fixed floating", "private public",
          "rural urban", "retail institutional", "domestic foreign", "fii dii", "fiis diis", "credit debit", "asset liability", "lender borrower",
          "deposit loan", "deposits loans", "upside downside", "bull bear", "bullish bearish", "first last", "oldest newest", "earliest latest",
          "revenue cost", "income expense", "surplus deficit", "inflation deflation", "appreciation depreciation", "strengthen weaken")
_OPPOSITE = {}
for _p in _PAIRS:
    _a, _b = _p.split()
    for _x, _y in ((_a, _b), (_b, _a)):
        _OPPOSITE.setdefault(_x.rstrip("s") if len(_x) > 4 else _x, set()).add(_y.rstrip("s") if len(_y) > 4 else _y)
_df: Optional[Counter] = None


def swapped(question: str, other: str) -> Optional[Tuple[str, str]]:
    """(the question's word, the other's opposite) when the other text answers with the opposite of a word the question asks and lacks it
    itself; None otherwise. Pure: tested."""
    a, o = _stems(question), _stems(other)
    for w in sorted(a - o):
        hit = sorted((_OPPOSITE.get(w) or set()) & (o - a))
        if hit:
            return w, hit[0]
    return None


def _stems(text: str) -> Set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z&'-]{1,40}", (text or "").lower()):
        w = w.strip("'-").replace("'s", "")
        if w in _STOP or len(w) < 3:
            continue
        out.add(w.rstrip("s") if len(w) > 4 else w)
    return out


def _names(text: str) -> Set[str]:
    """Words a company name is made of: capitalised, not opening the sentence, not a month, an index, a regulator or an acronym."""
    out = set()
    for m in re.finditer(r"\b[A-Z][a-z][A-Za-z]{1,30}\b", text or ""):
        before = (text or "")[:m.start()].rstrip()
        if not before or before[-1] in ".?!":
            continue                                       # the sentence's first word
        if m.group(0).lower() not in _MONTHS and m.group(0).lower() not in _NOT_A_NAME:
            out.add(m.group(0))
    return out


def _bank_df() -> Counter:
    global _df
    if _df is None:
        here = Path(__file__).with_name
        qs = [r["question"] for name in ("qbank.json", "smoke.json") for r in json.loads(here(name).read_text(encoding="utf-8"))["questions"]]
        _df = Counter(w for q in qs for w in _stems(q))
    return _df


def faq_lead(answer: str) -> Optional[Tuple[str, str]]:
    """The FAQ that leads the answer, as (its question, its first sentence), or None when the first line is not an FAQ. Pure."""
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        m = _CITE.search(line)
        if not m:
            return None
        body = line[2:]
        b = re.match(r"\*\*(.{3,300}?)\*\* (.*)", body)
        text = b.group(2) if b else body
        text = text.split(" (FinLit Learn:")[0]
        return m.group(1).strip(), _FIRST.split(text.strip(), maxsplit=1)[0]
    return None


def answers_asked(question: str, lead_question: str, lead_sentence: str = "") -> Tuple[bool, str]:
    """(True, "") when the FAQ answers the question asked; (False, why) when it answers another. Pure: tested on labelled pairs."""
    asked = (question or "").lower()
    sw = swapped(question, lead_question + " " + lead_sentence)
    if sw:
        return False, f"a swapped word: {sw[0]} answered by {sw[1]}"
    a = _stems(question) - _GENERIC
    lq = _stems(lead_question) - _GENERIC
    if lq and ((lq <= a and len(lq) >= 2) or (a and len(a & lq) / len(a) >= 0.8)):
        return True, ""
    other = [n for n in _names(lead_question) if n.lower() not in asked]
    given = {w for w in re.findall(r"\b[A-Z][\w&]{1,30}\b", question or "")}
    if other and given and re.search(r"\b(?:" + "|".join(map(re.escape, sorted(given))) + r")\b(?: [A-Z][\w&]{1,30}){1,3}", lead_question):
        other = []                                         # the same company under its fuller name
    if other:
        return False, "another company: " + " ".join(sorted(other))
    places = [p.lower() for p in _PLACES.findall(lead_question)]
    if places and not any(p in asked for p in places) and not (_US_ASKED.search(question) and set(places) <= {"us", "america", "american",
                                                                                                                  "united states"}):
        return False, "another place: " + places[0]
    if not a:
        return True, ""
    lead = _stems(lead_question + " " + lead_sentence)
    df = _bank_df()
    rare = sorted(a, key=lambda w: (df[w], w))[:3]
    cover = len(a & lead) / len(a)
    if cover >= 0.3 and any(w in lead for w in rare):
        return True, ""
    return False, f"another measure: {', '.join(rare)} not in it"


def lead_answers(question: Optional[str], text: Optional[str]) -> Tuple[bool, str]:
    """For the grader: an answer led by an FAQ that answers another question is (False, why); any other answer is (True, ""). Pure."""
    lead = faq_lead(text or "")
    if not lead or not question:
        return True, ""
    return answers_asked(question, *lead)
