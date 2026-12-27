"""The owner's ask (24 Dec 2026): FinLit AI explains, not only states a figure. With no model, a data answer's lines are composed into the
agreed shape (B3's house format of the shape, the cards' and the written answers' one shape):

    <the direct answer: a held line, verbatim, its cite kept>

    1. What it means
    - <a held line written to explain it, verbatim; or a plain-words reading built only from the answer's own figures>

    2. Context
    - <the other held lines, verbatim>

    3. What to watch
    - <a held "what to watch next" line, verbatim>

A part with nothing held behind it is one reason line ("No ..."), never padding; follow-ups go apart (done.followups), never in the text.

Nothing is invented. Every held line is copied whole, cite and all (the on-topic guard, faq_answers and the graders read them as before). A
sentence the composer writes itself carries only figures that a held line carries, with the same sign (figures_not_held), and no cause
("because", "driven by") unless a held line gives it. Any miss, no line that answers (a header or a not-held line first), or a reply of
not-held lines alone: the lines are left as they are. OWN-AI's conditions for the hook (24 Dec 2026): composed from no_model's lines,
before the text is joined, behind ASK_EXPLAIN (off by default, so today's text is unchanged byte for byte)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .figcheck import figures_in

ENV = "ASK_EXPLAIN"
HEADINGS = ("1. What it means", "2. Context", "3. What to watch")
CONTEXT_MAX = 3
WATCH_MAX = 2

# a line that says what was not held or could not be read is never the answer (ladder._NOT_HELD_LINE, and the phrases every such line uses)
_NOT_HELD = re.compile(r"\bnothing is guessed\b|\bcould not read\b|\bholds? no\b|\bdoes not hold\b|\bnot worked out\b", re.I)
_CITE_HEAD = re.compile(r"\((?:FinLit Learn|FinLit)\s*:?\s*([^()]*)\)\s*\.?\s*$")
_EXPLAINS = re.compile(r"›\s*(?:what (?:the |it |this |a |an )?[^›·]{0,60}\b(?:is|are|means?|measures?|shows?)|how to read[^›·]*|"
                       r"why (?:it|this|they) matters?|the terms used here)\s*·", re.I)
_DOC = re.compile(r"\((?:FinLit Learn|FinLit)\s*:?\s*([^›·()]+?)\s*›")
_WATCH = re.compile(r"›\s*what to watch(?: next)?\s*·", re.I)
_WRITTEN_FAQ = re.compile(r"^\*\*[^*]+\?\*\*")
# words that give a reason: allowed in a sentence the composer writes only when a held line has the same word
CAUSE = re.compile(r"\b(?:because|due to|driven by|owing to|thanks to|as a result|on the back of|led by)\b", re.I)
# follow-ups never invite a judgement (the coordinator, 24 Dec 2026: "How is the Nifty 50 valued against its history?", never "expensive?")
JUDGEMENT = re.compile(r"\b(?:expensive|cheap|overvalued|undervalued|good|bad|worth|should|safe|best|worst|buy|sell|hold)\b", re.I)


def on() -> bool:
    """The one switch (ask/explainswitch.py): the release flag as read for this question, or ASK_EXPLAIN=on in tests and bank runs."""
    from . import explainswitch
    return explainswitch.on()


def _facts(lines: Sequence[str]) -> List[str]:
    return [x for x in lines if isinstance(x, str) and x.startswith("- ")]


def answer_line(lines: Sequence[str]) -> Optional[str]:
    """The first fact line that answers (OWN-AI's rule): never a source or scope header ending in ":", never a line saying what was not held,
    and one that carries a figure or is a Learn FAQ written for a question. None: no line answers. Pure: tested."""
    for line in _facts(lines):
        body = line[2:].strip()
        if body.rstrip().endswith(":") or _NOT_HELD.search(body):
            continue
        if figures_in(body) or _WRITTEN_FAQ.match(body):
            return line
    return None


def _key(f: Dict[str, Any]) -> Tuple[float, str]:
    return (round(float(f.get("value") or 0.0), 6), str(f.get("unit") or ""))


def _fall_word_before(text: str, fig: str) -> bool:
    """A fall word just before the figure ("fell 0.4%", "down 2%"): the figure reads as negative."""
    i = (text or "").find(fig)
    return i > 0 and bool(re.search(r"\b(?:fell|down|lost|lower|declined|dropped|shrank|minus)\s*(?:by\s*)?$", text[max(0, i - 14):i], re.I))


def _signed(text: str) -> List[Tuple[Tuple[float, str], bool]]:
    """Each figure as (value, unit) and whether it reads as negative (a minus sign, or a fall word before it)."""
    return [(_key(f), bool(f.get("negative")) or _fall_word_before(text, str(f.get("text") or ""))) for f in figures_in(text or "")]


def figures_not_held(sentence: str, held: Sequence[str]) -> List[str]:
    """The figures a sentence the composer wrote carries that no held line carries, or carries with the other sign (OWN-AI: a "rose" on
    -0.4% must fail). Pure: tested."""
    pool = {x for line in held for x in _signed(line)}
    keys = {k for k, _ in pool}
    bad = []
    for f in figures_in(sentence or ""):
        k, neg = _key(f), bool(f.get("negative")) or _fall_word_before(sentence, str(f.get("text") or ""))
        if k not in keys or (k, neg) not in pool:
            bad.append(str(f.get("text") or "").strip())
    return bad


def _sentences(text: str) -> List[str]:
    """The text's sentences; a how-to step's number ("\n1. Find ...") starts a sentence and is never one of its own."""
    return [s for s in re.split(r"(?<=[.!?])(?<!\n\d\.)(?<!\n\d\d\.)\s+(?=[A-Z0-9₹(\"'])", text or "") if s.strip()]


# plain-words readings built only from the answer's own figures (the composer's templates; each passes figures_not_held)
_CAGR = re.compile(r"compound annual growth \(CAGR\) of (?P<rate>[\d.]+%) a year over (?P<n>\d+) years.*?\(in all (?P<all>[\d.]+%)\)", re.I)
_NET_SOLD = re.compile(r"\b(?:net sellers?|sold a net)\b", re.I)
_NET_BOUGHT = re.compile(r"\b(?:net buyers?|bought a net)\b", re.I)


def _meaning_of(answer: str, others: Sequence[str]) -> Tuple[List[str], Optional[str]]:
    """The "what it means" points and, when none, the reason line. A held line written to explain the subject (its cite's section is "What
    ... is", "How to read ...") is used verbatim; else a plain-words reading of the answer's own figures; else the reason."""
    for line in others:
        if _EXPLAINS.search(line):
            return [line[2:].strip()], None
    # a sentence with no figure from another held piece of the answer's own document, verbatim with that piece's cite ("A count over five
    # years shows what happened in those years only; it says nothing about how often falls will come.")
    doc = _DOC.search(answer)
    if doc:
        for line in others:
            d = _DOC.search(line)
            if not d or d.group(1).strip() != doc.group(1).strip():
                continue
            if _WRITTEN_FAQ.match(line[2:]):
                continue                               # a FAQ answers its own question: context, never the reading of this one
            cite = _CITE_HEAD.search(line)
            body = line[2:cite.start()].strip() if cite else line[2:].strip()
            first = (_sentences(body) or [""])[0].strip()
            # the piece is the reading when it opens on a plain sentence with no figure; it moves whole (verbatim, cite and all), so nothing
            # repeats and nothing is dropped
            if (len(first.split()) >= 8 and not figures_in(first) and not first.endswith(("?", ":", "…")) and not CAUSE.search(first)
                    and not re.match(r"^(?:it|its|they|their|these|those|this|that|and|but|so|also)\b", first, re.I)):
                return [line[2:].strip()], None
    m = _CAGR.search(answer)
    if m:
        return [f"That is {m.group('all')} in all over {m.group('n')} years, about {m.group('rate')} compounded each year."], None
    body = re.sub(r"^\*\*[^*]+\*\*\s*", "", answer[2:])
    last = _sentences(body)
    flow = next((s for s in reversed(last) if _NET_SOLD.search(s) or _NET_BOUGHT.search(s)), "")
    if _NET_SOLD.search(flow):
        return ["Over that period they sold more shares on the exchanges than they bought."], None
    if _NET_BOUGHT.search(flow):
        return ["Over that period they bought more shares on the exchanges than they sold."], None
    return [], "No plain-words reading of this figure is held beside it."


# follow-up questions FinLit answers with no model (pinned no-key tests: OWN-AI's rungs and the Learn FAQ set), keyed by what is asked
FOLLOWUPS: Tuple[Tuple[re.Pattern, Tuple[str, ...]], ...] = (
    (re.compile(r"\b(?:fiis?|fpis?|foreign (?:portfolio )?investors?|diis?|flows?)\b", re.I),
     ("How much did FIIs buy or sell this financial year?", "How much have DIIs bought this year?")),
    (re.compile(r"\b(?:nifty|sensex|index|market (?:fall|correction))\b", re.I),
     ("How far is the Nifty from its all-time high?", "How is the Nifty 50 valued against its history?")),
    (re.compile(r"\b(?:neutral rate|repo|policy rate|central banks?|rbi|fed|ecb)\b", re.I),
     ("Where is the RBI's repo rate now?", "When is the RBI's next policy meeting?")),
)


_FAQ_ASKED = re.compile(r"› Questions people ask › ([^·()\n]{8,140}\?) ·")


def followups_for(question: str, shown: Sequence[str] = (), glossary_term: Optional[str] = None) -> List[str]:
    """Two or three follow-ups a member can tap (the owner's D9; B3's chips, #2584), each one FinLit answers from what it holds:
    the pinned questions for the subject (FOLLOWUPS), then the Learn FAQ questions the answer's own lines cite ("› Questions people ask ›
    <question>", written questions FinLit's FAQ answers word for word), then "What is <term>?" for the Glossary term "What it means" used.
    Never the member's question or one asking the same, never one asking for advice or inviting a judgement (B3's rules). Pure: tested."""
    from .advice import advice_intent
    from .answershape import _JUDGE
    out: List[str] = []
    def add(x: str) -> None:
        x = " ".join((x or "").split())
        if not (x.endswith("?") and 8 <= len(x) <= 120) or JUDGEMENT.search(x) or _JUDGE.search(x) or advice_intent(x):
            return
        if _same_question(x, question) or any(_same_question(x, y) for y in out):
            return
        out.append(x)
    for rx, qs in FOLLOWUPS:
        if rx.search(question or ""):
            for x in qs:
                add(x)
    for line in shown:
        for m in _FAQ_ASKED.finditer(line or ""):
            add(m.group(1))
    if glossary_term:
        add(f"What is {re.sub(r'\s*\([^)]*\)', '', glossary_term).strip()}?")
    return out[:3]


def _same_question(a: str, b: str) -> bool:
    """Two questions asking the same thing: at least 70% of the shorter one's content words are in the other (5-letter word stems)."""
    def words(t: str) -> set:
        return {w.lower()[:5] for w in re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", t or "") if w.lower() not in _STOP}
    x, y = words(a), words(b)
    return bool(x and y) and len(x & y) >= 0.7 * min(len(x), len(y))


# the coordinator's filters (24 Dec 2026): the shape makes whatever is in it look authoritative, so it carries nothing off the question's
# subject, nothing that only says a figure is not stored yet, and no piece cut mid-sentence
_NOT_YET = re.compile(r"\bholds? no (?:current )?[^.;:]{0,60}?figure(?: yet)?\b|\bno figure stored yet\b|\bnot read yet\b", re.I)
_STOP = set("what which when where does about with from that this have will there their much many most more than into over under year years "
            "today latest now last next india indian finlit learn the and for are how why who is it its of to in on a an".split())


# words for time, measure and saying that every report uses ("this quarter", "an estimate", "the data show"): sharing one says nothing about the
# subject (ECO-03: a heavy-electricals company snapshot's "its largest quarter" is not the GDPNow "estimate for this quarter"); compared as
# the same 5-letter stems _topic_words keeps
_GENERIC = {w[:5] for w in "quarter quarterly month monthly week weekly daily estimate estimated estimates figure figures data number numbers "
            "show shows showed shown says said report reports reported period current recent latest value values level levels total "
            "change changes changed compared compares against".split()}


_SYN = {"fiis": "fii", "fpis": "fii", "fii": "fii", "fpi": "fii", "foreign": "fii", "diis": "dii", "domestic": "dii", "sold": "sell",
        "selling": "sell", "sellers": "sell", "seller": "sell", "bought": "buy", "buying": "buy", "buyers": "buy", "buyer": "buy"}


def _topic_words(text: str) -> set:
    """The text's lower-case content words (a capitalised word is a name, judged whole in _names), with one word for each thing named two
    ways ("FIIs", "FPIs" and "foreign investors" are one; "sold" is "sell")."""
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", text or ""):
        low = w.lower()
        if low in _SYN:
            out.add(_SYN[low])
        elif w[0].islower() and len(low) >= 4 and low not in _STOP and low[:5] not in _GENERIC:
            out.add(low[:5])
    return out


def _names(text: str) -> set:
    """Each run of capitalised words, whole, a number in it kept ("Atlanta Fed GDPNow", "Atlanta Electricals", "Nifty 50"), the first word
    of a sentence aside."""
    return {m.group(0).lower() for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][\w&.'-]*(?:\s+(?:[A-Z][\w&.'-]*|\d{1,4}\b))+", text or "")}


def _one_word_names(question: str) -> set:
    """The question's names of one word ("the Nifty", "the Sensex"), lower-case: a capitalised word, not a sentence's first, that is not part
    of a longer name run (a whole run like "Atlanta Fed GDPNow" is judged whole in _names, so "Atlanta" alone never matches)."""
    runs = " ".join(_names(question))
    return {m.group(0).lower() for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][\w&'-]{2,}", question or "")
            if m.group(0).lower() not in _STOP and m.group(0).lower() not in runs.split()}


def off_subject(line: str, question: str, lead_doc: str) -> bool:
    """A Learn piece from another document than the answer's that shares nothing with the question: no topic word (its document's or its
    own) and no whole name ("Atlanta Electricals" is not "Atlanta Fed GDPNow"). Lines read for the question by name (a company card, a
    KPI) carry no Learn cite and are never left out here. Pure: tested."""
    d = _DOC.search(line or "")
    if not d:
        return False
    doc = d.group(1).strip()
    if doc == lead_doc:
        return False
    cite = _CITE_HEAD.search(line)
    body = line[2:cite.start()] if cite else line[2:]
    q = _topic_words(question)
    body_words = {w.lower() for w in re.findall(r"\b[A-Z][\w&'-]{2,}", body)}
    return (not ((_topic_words(doc) | _topic_words(body)) & q) and not (_names(body) & _names(question))
            and not (_one_word_names(question) & body_words))


# a sentence's end: a full stop, "!" or "?" before a space or line break, but never a how-to step's number at the start of a line ("\n3. ")
_SENT_END = re.compile(r"(?<!\n\d)(?<!\n\d\d)[.!?](?=\s)")


def trim_cut(line: str) -> str:
    """A piece cut at "…" by the word limit, ended at its last full sentence or clause ("; ", ", but ", ", while ") instead, its cite kept.
    Unchanged when nothing comes before the cut but the FAQ's own question, or when the ended piece would hold no figure while the cut tail
    held one: a trim never costs the answer its figures. Removes words only (a clause ends with a full stop). Pure: tested."""
    cite = _CITE_HEAD.search(line or "")
    body = line[:cite.start()].rstrip() if cite else (line or "").rstrip()
    if not body.endswith("…"):
        return line
    head = body[:-1]
    stops = [(m.end(), m.end()) for m in _SENT_END.finditer(head)]
    stops += [(m.start(), m.start() + 1) for m in re.finditer(r";\s|,\s(?:but|while|although|though)\s", head)]
    lead = re.match(r"^- \*\*[^*]+\*\*\s*", head)                # the FAQ's own question is never the only sentence kept
    stops = sorted((cut, end) for cut, end in stops if not lead or cut > lead.end())
    if not stops:
        return line
    cut, end = stops[-1]
    kept = head[:cut].rstrip()
    if figures_in(head[cut:]) and not figures_in(kept[lead.end():] if lead else kept):
        return line
    if not kept.endswith((".", "!", "?")):
        kept += "."
    return kept + (" " + cite.group(0).strip() if cite else "")


def strip_glance(line: str, lead: bool = False, shown: Sequence[str] = ()) -> str:
    """An "At a glance" piece (cite anchor #glance) ends at its last full sentence when what follows is the page's figure strip run together
    as text: two or more figures after the last full sentence with no sentence of their own ("10-year G-sec 7.34% 4 Dec · FBIL Repo rate
    6.00% ...", "Registered investment advisers 1,119 SEBI list, as on 23 Dec 2026 ..."), its cite kept. As the lead it is unchanged when
    the sentences before the strip hold no figure (the answer keeps its figure). Elsewhere it is left off when the sentences keep a figure,
    or when every figure of the strip is in `shown` (the lead's lines): a strip never takes away the answer's only figures (CTY-US-03's "7"
    and "30%" were only in its strip). Removes words only. Pure: tested."""
    cite = _CITE_HEAD.search(line or "")
    if not cite or "#glance" not in cite.group(0):
        return line
    body = line[:cite.start()].rstrip()
    stops = [m.end() for m in _SENT_END.finditer(body)]
    if not stops or len(figures_in(body[stops[-1]:])) < 2:
        return line
    kept = body[:stops[-1]]
    if not figures_in(kept[2:]):
        held = {_key(f) for x in shown for f in figures_in(x)}
        if lead or not {_key(f) for f in figures_in(body[stops[-1]:])} <= held:
            return line
    return kept + " " + cite.group(0).strip()


def tidy(line: str, lead: bool = False, shown: Sequence[str] = ()) -> str:
    """A held line as the shape shows it: a cut piece ended at a sentence (trim_cut), a glance strip left off (strip_glance)."""
    return strip_glance(trim_cut(line), lead, shown)


def repeats_lead(line: str, answer: str) -> bool:
    """An "At a glance" piece (cite anchor #glance) whose every figure the lead already gives ("$19.2 bn, 2.0% of GDP" under a lead saying
    the same, for no year the lead lacks): it adds nothing as context. Only a glance piece, with two or more figures: an explainer naming one
    of the same figures reads it and stays, and a glance piece giving a year the lead does not ("since 22 Sep 2025") adds when it holds. Only a piece with two or more figures counts: a reading that names one of the lead's figures ("a deficit near 2% of
GDP has usually been ...") explains it rather than repeating it. Pure: tested."""
    cite = _CITE_HEAD.search(line or "")
    if line is answer or not cite or "#glance" not in cite.group(0):
        return False
    seen = tidy(line, shown=[answer])                   # judged as shown: a strip or a cut tail left off is not in the answer
    cite = _CITE_HEAD.search(seen)
    body = seen[2:cite.start()] if cite else seen[2:]
    a_cite = _CITE_HEAD.search(answer or "")
    a_body = (answer or "")[:a_cite.start()] if a_cite else (answer or "")
    mine = {_key(f) for f in figures_in(body)}
    years = set(re.findall(r"\b(?:19|20)\d{2}\b|\bFY\d{2}\b", body)) - set(re.findall(r"\b(?:19|20)\d{2}\b|\bFY\d{2}\b", a_body))
    return len(mine) >= 2 and mine <= {_key(f) for f in figures_in(a_body)} and not years


def lead_line(line: str, question: str) -> str:
    """The lead's line as shown: tidied as the lead (tidy). A Learn FAQ's bold question stays (OWN-AI's pins quote the FAQ from its first
    words; leaving off a question that only repeats the member's is proposed to OWN-AI for the owner's D1). Removes words only. Pure: tested."""
    return tidy(line, lead=True)


DRIVERS_HEAD = "What moves it (FinLit Learn):"      # OWN-AI's drivers block (ladder.no_model, ASK_EXPLAIN on)
WATCH_HEAD = "What to watch next (FinLit Learn):"   # OWN-AI's watch block
_GLOSS_PHRASES: Dict[str, Any] = {}
# words that may follow a measure's name without making it a longer term ("operating margin of Titan", "P/E for banks", "ROE was")
_AFTER_TERM = set("was were has had have been be fell rose grew stood stands at by from versus vs compared against across between during "
                  "since until per or but so if as with without mean means meaning tell tells say says".split())


# The coordinator (27 Dec 2026): a Glossary acronym that is also a word is sorted by what the word normally means on a finance site.
# FINANCE_FIRST ("sip", "pat", "apr" ...): the term, unless an everyday frame stands beside it ("a sip of tea", "a pat on the back", "apr 2026"
# as the month). EVERYDAY_FIRST ("car", "safe", "arc", "re" ... and the two-letter ones): the term only in capitals, or asked as a term ("what
# is an arc", "X's car", "car of / for a lender", "car ratio"); "safe" only in capitals or as "safe note / agreement". No field test by
# shared words (it read "Are equity funds safe?" as SAFE). An acronym with two finance meanings goes to OWN-AI's senses table first.
FINANCE_FIRST = {"sip": r"\bsips? of\b|\b(?:take|took|takes|have|had) a sip\b|\bsip (?:tea|coffee|water|wine|chai)\b|\bsip money\b",
                 "pat": r"\bpat (?:on|him|her|them|you|me|down)\b|\bpatted\b|\bpat answer\b",
                 "apr": r"\bapr[- ](?:\d|to\b|jun|may|end)|\bin apr\b|\bapr \d{4}\b|\b\d{1,2} apr\b",
                 "mip": r"\bmip\b(?=.{0,20}\b(?:software|map|level)\b)", "sta": r"\bsta(?:y|ff|rt|nd)\b",
                 "tam": r"\btamil\b", "som": r"\bsome\b", "sha": r"\bsha-?(?:1|256)\b", "cas": r"\bcas (?:number|registry)\b",
                 "mvp": r"\bmvp of the (?:match|series|season)\b"}
EVERYDAY_FIRST = frozenset("abs arc car cape ira mad pi re safe sam spa swift sd sr tb dd dp dr gl gp ic im iv lc lp oi pg pp pv ca cd cp cv "
                           "ap".split())
PLAIN_ACRONYMS = frozenset(FINANCE_FIRST) | EVERYDAY_FIRST


_ARC_FIELD = re.compile(r"\bbad loans?\b|\bnpas?\b|\bnon[- ]performing\b|\bstressed\b|\blenders?\b|\bbanks?\b|\bnbfcs?\b|\bdefaults?\b")
# EV before "sales" with a month, a maker or registrations is electric vehicles sold, never EV/sales (the coordinator, 27 Dec 2026); the
# Glossary's "ev sales" alias is two words, so the acronym groups above never see it
_EV_SOLD = re.compile(r"\bevs? sales\b")
_EV_FRAME = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b|\bregistrations?\b|\bmakers?\b|\bmanufacturers?\b|"
                       r"\bautomakers?\b|\boems?\b|\bmotors?\b|\bauto\b|\bautomobiles?\b|\btwo[- ]wheelers?\b|\bscooters?\b|\bcars?\b|"
                       r"\bbuses\b|\bunits\b|\bvolumes?\b")


def ev_vehicles(question: str) -> bool:
    """"ev sales in october", "EV sales of two-wheeler makers": electric vehicles sold, so no EV term. Pure: tested."""
    low = " ".join((question or "").lower().split())
    return bool(_EV_SOLD.search(low) and _EV_FRAME.search(low))


def _asked_as_term(key: str, low: str) -> bool:
    """The everyday-first word asked as a term: "what is an arc", "what does car mean", "Titan's car", "car of / for a lender", "car ratio"."""
    k = re.escape(key)
    if key == "safe":
        return bool(re.search(r"\bsafe (?:note|notes|agreement|agreements)\b", low))
    asked = r"\b(?:what(?:'s| is| are| does)|define|meaning of|explain)\s(?:an?\s|the\s)?" + k + r"\b"
    if key == "arc":                         # "story arc of", "the arc of growth": asked, or "an arc" beside bad loans or a lender only
        return bool(re.search(asked, low) or (re.search(r"\ban arcs?\b", low) and _ARC_FIELD.search(low)))
    return bool(re.search(asked + r"|\b\w+'s " + k + r"\b|"
                          r"\b" + k + r" (?:of|for) \w|\b" + k + r" ratio\b|\b" + k + r" means?\b", low))


def acronym_ok(key: str, question: str, t: Dict[str, Any]) -> bool:
    """Whether an acronym the question names may be read as that Glossary term (the coordinator's two groups above). Pure: tested."""
    if key not in PLAIN_ACRONYMS:
        return True
    if re.search(r"(?<![A-Za-z0-9])" + re.escape(key.upper()) + r"(?![a-z0-9])", question or ""):
        return True
    low = " ".join((question or "").lower().replace("’", "'").split())
    if key in FINANCE_FIRST:
        return not re.search(FINANCE_FIRST[key], low)
    return _asked_as_term(key, low)


def _sense_of(key: str, question: str, t: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """OWN-AI's senses table (#2779, ask/senses.py) for an acronym with two finance meanings: the term the words beside it choose, None for
    none; `t` itself when the acronym is not in the table (or the table is not installed yet)."""
    try:
        from . import senses
    except ImportError:
        return t
    got = senses.pick(key.upper(), question or "")
    if got is None:
        return t
    if got[0] != "term":
        return None
    from .pages import glossary_terms
    return senses.term_named(got[1], glossary_terms())


def _gloss_phrases() -> List[Tuple[str, Dict[str, Any]]]:
    """FinLit's Glossary names and aliases as lower-case phrases of two words or more, or acronyms ("ROE", "P/E"), longest first, each with
    whether it is an acronym."""
    if "list" not in _GLOSS_PHRASES:
        from .pages import glossary_terms
        seen: Dict[str, Dict[str, Any]] = {}
        for t in glossary_terms():
            if not t.get("meaning"):
                continue
            for name in [t.get("term", ""), *(t.get("aliases") or [])]:
                for form in (name, re.sub(r"\s*\([^)]*\)\s*", " ", name)):
                    k = " ".join(str(form).lower().split())
                    acronym = bool(re.fullmatch(r"[A-Z][A-Z0-9&/-]{1,7}", str(form).strip())) or bool(re.fullmatch(r"[a-z]{1,4}/[a-z]{1,4}", k))
                    if k and (" " in k or acronym):         # a measure of two words or more, or an acronym ("ROE", "NPA", "P/E")
                        seen.setdefault(k, (t, acronym))
        _GLOSS_PHRASES["list"] = sorted(((k, t, a) for k, (t, a) in seen.items()), key=lambda x: -len(x[0]))
    return _GLOSS_PHRASES["list"]


def glossary_meaning(question: str, answer: str) -> Optional[str]:
    """What it means, from FinLit's own Glossary (the owner's D2, EXPLAINS): the entry for the measure the question names (two words or
    more, or an acronym; measured on the 623 bank, a measure only the answer mentions, or one generic word, read off-point), its meaning and
    why it matters, cited. Only text that describes: no figure (none
    could be checked against the lines), no cause word, nothing the advice judge flags, never a term the guard holds by name (target price).
    None: no such entry. Pure over the data file: tested."""
    from .service import DEFINE_ONLY, reads_like_advice
    cite = _CITE_HEAD.search(answer or "")
    body = (answer or "")[:cite.start()] if cite else (answer or "")
    def find(text: str) -> Optional[Dict[str, Any]]:
        """The term the question names first (a longer name wins at the same place: "fiscal deficit" before "fiscal")."""
        low = " " + " ".join(re.sub(r"[^a-z0-9%&/'-]+", " ", (text or "").lower()).split()) + " "
        best: Optional[Tuple[int, int, Dict[str, Any]]] = None
        for k, t, acronym in _gloss_phrases():
            if " " not in k and not acronym:            # one generic word ("peers", "trend", "account") is no measure named
                continue
            if acronym and not acronym_ok(k, text, t):  # "car" is not CAR, "sip" of tea is not a SIP (the coordinator's two groups)
                continue
            if re.match(r"evs?\b", k) and ev_vehicles(text):  # electric vehicles sold, not an EV measure
                continue
            if acronym:                                 # two finance meanings (LTV, PCR, EV ...): the words beside it decide, or none
                t = _sense_of(k, text, t)
                if t is None:
                    continue
            i = low.find(f" {k} ")
            while i >= 0:
                nxt = low[i + len(k) + 2:].split(" ", 1)[0]
                denominator = low[:i].endswith((" share of", " percent of", " per cent of", " % of", " proportion of"))   # "... as a share of GDP"
                if not denominator and (not nxt or nxt in _STOP or nxt in _AFTER_TERM or nxt.endswith("ed")):   # the whole term, not the front of a longer one
                    if best is None or (i, -len(k)) < (best[0], best[1]):
                        best = (i, -len(k), t)
                    break
                i = low.find(f" {k} ", i + 1)
        return best[2] if best else None
    t = find(question)               # the question's own measure only: one the answer merely mentions read off-point on the bank
    if not t or str(t.get("term") or "").lower() in DEFINE_ONLY:
        return None
    text = " ".join(f"{t.get('meaning') or ''} {t.get('why') or ''}".split())
    if not text or figures_in(text) or CAUSE.search(text) or reads_like_advice(text):
        return None
    return f"{t.get('term')}: {text} (FinLit Glossary: {t.get('term')}, finlitventures.com/glossary#{t.get('id')})"


def compose(question: str, lines: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The lines in the explained shape: {"lines", "parts", "followups"}; None when off, when no line answers, or when a sentence the
    composer wrote fails the figure or cause check (the caller then keeps its lines as they are). Pure apart from the switch: tested."""
    if not on():
        return None
    facts = _facts(lines)
    answer = answer_line(lines)
    if answer is None or all(_NOT_HELD.search(x) for x in facts):
        return None
    # the lines come in blocks (a header, then its points; a blank line between): the block holding the answer stays whole and in order, as
    # the direct answer (a list's header and every point of it: "Who owns RELIANCE ...:" then each holder); the other blocks are the context
    blocks: List[List[str]] = []
    for x in lines:
        if not str(x).strip():
            if blocks and blocks[-1]:
                blocks.append([])
            continue
        if not blocks:
            blocks.append([])
        blocks[-1].append(x)
    blocks = [b for b in blocks if b]
    block = next(b for b in blocks if any(y is answer for y in b))
    first = next((y for y in block if y.startswith("- ")), "")
    if first.rstrip().endswith(":"):
        lead_block = block                             # a list under its header: the answer is the whole list, in order
    else:                                              # independent pieces, each with its own cite (a Learn block): the answer alone leads
        lead_block = [y for y in block[:block.index(answer)] if not y.startswith("- ")] + [answer]
    rest = [y for b in blocks for y in b if not any(y is z for z in lead_block)]
    lead_doc = (_DOC.search(answer).group(1).strip() if _DOC.search(answer) else "")
    dropped = {y for y in rest if y.startswith("- ") and (_NOT_YET.search(y) or off_subject(y, question, lead_doc)
                                                        or repeats_lead(y, answer))}
    # a block whose every point is in the lead or left out keeps no header of its own ("Where it stands, from FinLit's world market
    # screen ...:" over a dropped not-yet line must not stand over the next block's Learn piece)
    for b in blocks:
        points = [y for y in b if y.startswith("- ") and not y.rstrip().endswith(":")]
        if points and all(y in dropped or any(y is z for z in lead_block) for y in points):
            dropped |= {y for y in b if y.rstrip().endswith(":") and not any(y is z for z in lead_block)}
    rest = [y for y in rest if y not in dropped]
    others = [y for y in rest if y.startswith("- ")]
    # OWN-AI's blocks (24 Dec 2026): the points under "What moves it (FinLit Learn):" are Context, never a meaning or a watch line; the points
    # under "What to watch next (FinLit Learn):" are What to watch; neither header is drawn inside a part
    drivers = [y for b in blocks if b and b[0].strip() == DRIVERS_HEAD for y in b[1:] if y.startswith("- ") and y in rest]
    watch_block = [y for b in blocks if b and b[0].strip() == WATCH_HEAD for y in b[1:] if y.startswith("- ") and y in rest]
    rest = [y for y in rest if y.strip() not in (DRIVERS_HEAD, WATCH_HEAD)]
    meaning, why_none = _meaning_of(answer, [y for y in others if y not in drivers and y not in watch_block])
    gloss_term = None
    if not meaning:                                    # the owner's D2: the Glossary's plain meaning of the measure asked, when no line reads it
        g = glossary_meaning(question, answer)
        if g:
            meaning = [g]
            gloss_term = g.split(":", 1)[0].strip()
    taken = {y for y in others if y[2:].strip() in meaning}
    watch_lines = (watch_block + [y for y in others if _WATCH.search(y) and y not in taken and y not in drivers
                                  and y not in watch_block])[:WATCH_MAX]
    taken |= set(watch_lines)
    context_lines = [y for y in rest if y not in taken]
    # a block header left with no point of its own under it ("From FinLit Learn:") is dropped from the context
    def orphan(k: int, y: str) -> bool:                # a header ending in ":" with no point of its own after it
        nxt = context_lines[k + 1:k + 2]
        return y.rstrip().endswith(":") and not (nxt and nxt[0].startswith("- ") and not nxt[0].rstrip().endswith(":"))
    while True:
        keep = [y for k, y in enumerate(context_lines) if not orphan(k, y)]
        dropped |= set(context_lines) - set(keep)
        if keep == context_lines:
            break
        context_lines = keep
    held = list(lines)
    held_text = "\n".join(held)
    for s_ in meaning:
        if s_ in held_text:
            continue                                   # a held line, copied whole
        if figures_not_held(s_, held):
            return None
        if CAUSE.search(s_) and not CAUSE.search(held_text):
            return None
    watch = [y[2:].strip() for y in watch_lines]
    context = [y[2:].strip() for y in context_lines if y.startswith("- ")]
    missing: Dict[str, str] = {}
    if not meaning:
        missing["meaning"] = why_none or "No plain-words reading of this figure is held beside it."
    if not context:
        missing["context"] = "No earlier period, peer or driver is held beside this figure."         # said once, never per dropped line
    # the owner's ten points (24 Dec 2026, BROWSER-MULTIBAGG M9/M10): the answer comes first (D1), so the lead carries no "From FinLit Learn:"
    # header; "What to watch" is drawn only when a dated thing to watch is held
    # (it is optional in the shape, and a reason line there read as filler, D7/D9)
    lead_out = [lead_line(y, question) for y in lead_block if y.strip() != "From FinLit Learn:"]
    out: List[str] = lead_out + [""]
    out += [HEADINGS[0]] + ([tidy(f"- {p}", shown=lead_block) for p in meaning] if meaning else [missing["meaning"]]) + [""]
    out += [HEADINGS[1]] + ([tidy(y, shown=lead_block) for y in context_lines] if context else [missing["context"]])
    if watch:
        out += ["", HEADINGS[2]] + [tidy(y, shown=lead_block) for y in watch_lines]
    # every held line is in the text word for word (or tidied: ended at its last full sentence where the word limit cut it, or a glance strip
    # left off), unless a named filter left it out: a line off the question's subject, a "not stored yet" line, a line repeating only the
    # lead's figures, or a header with nothing left under it
    kept = set(out)
    if any(x.strip() and x not in kept and tidy(x, shown=lead_block) not in kept and lead_line(x, question) not in kept and x not in dropped
           and x not in lead_block
           and not (not x.startswith("- ") and x.rstrip().endswith(":")) for x in lines):
        return None
    return {"lines": out, "parts": {"lead": answer[2:].strip(), "meaning": meaning, "context": context, "watch": watch, "missing": missing},
            "followups": followups_for(question, [y for y in lead_block + context_lines + watch_lines if y not in dropped],
                                       glossary_term=gloss_term)}
