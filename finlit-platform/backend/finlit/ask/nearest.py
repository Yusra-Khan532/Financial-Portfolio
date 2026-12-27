"""The nearest fact FinLit holds, for a reply that has no figure answering the question (OWN-AI; the coordinator, 24 Dec 2026, from the owner's
live test and B7's ten-point score of the 623 bank: 328 of 623 no-key answers were have-replies opening "FinLit does not hold a figure…",
scoring 1-2 on directness).

  glossary_term(question)  the most specific Glossary term the question names (its name or an alias, whole words): a phrase of two or more
                           words, an acronym, or a rare single word; never a common word ("price", "trend", "share")
  have_opener(question)    that term's meaning in the Glossary's own words, cited, as the line a have-reply opens with; None when there is
                           none, or when the line would read as advice
Used only behind ASK_EXPLAIN (explain.on()). Pure: tested."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .service import reads_like_advice

GAP = "FinLit does not hold a figure that answers this directly; nothing is guessed."
OPENER_WORDS = 60

# single Glossary words too common to be what a question is about (they name a term, but a question using them asks about something else)
_COMMON_TERMS = {
    "price", "prices", "trend", "share", "shares", "sales", "revenue", "offer", "strong", "asset", "assets", "equity", "terms", "tax", "rupee",
    "inflation", "reserves", "portfolio", "spread", "lakh", "crore", "promoter", "segment", "derivatives", "unemployment", "vintage", "yield",
    "return", "returns", "growth", "margin", "profit", "income", "debt", "cash", "market", "index", "bond", "bonds", "fund", "funds", "stock",
    "stocks", "risk", "rate", "rates", "value", "volume", "capital", "dividend", "interest", "loan", "loans", "bank", "banks", "company",
    "expiry", "option", "options", "futures", "liquidity", "valuation", "earnings", "exports", "imports", "deficit", "demand", "supply",
}
_VAGUE = {"industry", "sectors", "outlook", "average", "treasury", "category", "announcement", "expenses", "account", "registrar", "basket",
          "depreciation", "materials", "turnover", "quartile", "sovereign", "investments", "inventory", "commodities", "deposit", "credit",
          "auditor", "settlement", "volatility", "momentum", "conglomerate", "coverage"}
_PLAIN = {"the", "and", "for", "per", "share", "price", "closing", "current", "traded", "last", "total", "net", "gross", "annual", "monthly",
          "daily", "new", "old", "high", "low", "average", "rate", "base", "public", "private", "open", "close", "real", "book", "face"}
_terms: Optional[List[Tuple[re.Pattern, Dict[str, Any], int]]] = None


def _specific(name: str) -> bool:
    words = name.split()
    if len(words) >= 2:          # a phrase, unless every word in it is common ("share price", "closing price")
        return any(len(x) >= 3 and x.lower().strip("()/,.") not in _COMMON_TERMS | _PLAIN for x in words)
    w = words[0] if words else ""
    if _ACRONYM.fullmatch(w):                                     # an acronym: FPI, EMI, SIP, F&O, InvIT
        return True
    return len(w) >= 7 and w.lower() not in _COMMON_TERMS | _VAGUE


_ACRONYM = re.compile(r"(?=(?:[^A-Z]*[A-Z]){2})[A-Z][A-Za-z0-9&/+-]{1,9}")     # two capitals or more: FPI, F&O, InvIT, CET1


def _names_of(t: Dict[str, Any]) -> List[Tuple[str, int]]:
    """A term's names that can be found in a question: its own name with and without its brackets, the acronyms in its name ("CPI and WPI":
    CPI, WPI) and in brackets that hold only acronyms ("Implied volatility (IV)": IV); of its aliases, only phrases. A one-word alias
    ("industry", "IRA", "depreciation") or a word in brackets ("(banking)", "(reported)") named other things in the bank's questions."""
    name = " ".join(str(t.get("term") or "").split())
    bare = re.sub(r"\s*\([^)]*\)", "", name).strip()
    own = [(name, 2), (bare, 2)]
    for inner in re.findall(r"\(([^)]*)\)", name):
        whole = inner.strip()
        parts = [whole] if _ACRONYM.fullmatch(whole) else [x.strip() for x in re.split(r"\s*/\s*|,\s*", inner) if x.strip()]   # "(P/E)" whole
        if parts and all(_ACRONYM.fullmatch(x) for x in parts):
            own += [(x, 2) for x in parts]
    own += [(w, 1) for w in re.split(r"[\s,]+", bare) if _ACRONYM.fullmatch(w)]       # weaker: "ROE" in "Normalized profit and normalized ROE"
    aliases = [(" ".join(str(a).split()), 2) for a in (t.get("aliases") or [])]
    out: Dict[str, int] = {}
    for n, rank in own + [a for a in aliases if len(a[0].split()) >= 2]:
        if n:
            out[n] = max(rank, out.get(n, 0))
    return list(out.items())


def _index() -> List[Tuple[re.Pattern, Dict[str, Any], int]]:
    global _terms
    if _terms is None:
        from .pages import glossary_terms
        out = []
        for t in glossary_terms():
            for n, rank in _names_of(t):
                if len(n) < 2 or not _specific(n):
                    continue
                flags = 0 if _ACRONYM.fullmatch(n) else re.I     # an acronym only as written ("SIP", not "sip")
                out.append((re.compile(r"(?<![A-Za-z0-9])" + re.escape(n) + r"(?![A-Za-z0-9])", flags), t, len(n) * 10 + rank))
        _terms = sorted(out, key=lambda x: -x[2])
    return _terms


def glossary_term(question: str) -> Optional[Dict[str, Any]]:
    """The Glossary term the question asks about, when it asks what one is (_asked: the asked term or none, never a later one in its place);
    otherwise the most specific it names, the longest name or alias found as whole words (a term's own name or acronym before an acronym inside another
    term's name), the earliest in the question among equals. Pure: tested."""
    got = _match(question)
    return got[0] if got else None


# The question asks what the term is or how it works ("What is a reverse DCF?", "How does carried interest work?", "Explain IV"): the term
# comes straight after the asking words, so its Glossary meaning is the answer and leads. Otherwise ("What is Bajaj Finance's ROE?") the
# meaning is context, not the answer: the gap leads, so the reply stays an honest gap (ontopic.honest_gap) and the meaning follows it.
_MEANING = re.compile(r"(?:^|[?.;:,(]\s*|\band\s+|\bso\s+)(?:what(?:'s| is| are| was| were)|what does|what do|how does|how do|how is|how are|"
                      r"explain|define|describe|meaning of|what is meant by|tell me about)\s+(?:an?\s+|the\s+)?$", re.I)


def opener_leads(question: str) -> bool:
    """True when the question asks what the Glossary term it names means: the meaning is then the answer and opens the reply. Pure: tested."""
    got = _match(question)
    if not got:
        return False
    before = (question or "")[:got[1]]
    lead = re.search(r"(?<![A-Za-z0-9])([A-Z][A-Za-z0-9&/+-]{1,9})\s+$", before)
    if lead and _ACRONYM.fullmatch(lead.group(1)) and not _MEANING.search(before):
        before = before[:lead.start()]                            # "What is IPO grey market premium?": the acronym before it qualifies it
    if not _MEANING.search(before):
        return False
    after = (question or "")[got[1]:]
    if _HOW.search((question or "")[:got[1]]) and not _WORKS.search(after[:80]):
        return False                                  # "how does an ETF keep its price...", "how are REIT distributions taxed": a mechanism
    if _MORE.search(after):
        return False                                  # "..., and how big should it be?", "with an investing example": more than the meaning
    return not _OF_NAMED.search(after[:120])          # "the implied volatility of Infosys", "the ratio for India": a figure, not a meaning


# The question asks something besides the meaning (the coordinator, 24 Dec 2026: VCS-12 and EDU-08 went from an honest gap to a half answer
# graded fail): a second clause or an example, a comparison or steps asked for. The meaning is then only part of it, so the gap leads.
_MORE = re.compile(r"(?:,|;|\band\b|\bor\b)\s*(?:then\s+)?(?:how|what|why|which|when|where|who|is|are|was|were|does|do|did|can|could|should|will|"
                   r"would|has|have)\b|\b(?:with an?|give an?|for example|example|step by step|compared? (?:with|to)|versus|vs\.?|different from|"
                   r"difference)\b", re.I)


_HOW = re.compile(r"\bhow (?:does|do|is|are)\s+(?:an?\s+|the\s+)?$", re.I)
_WORKS = re.compile(r"^[^?,;]{0,50}?\s(?:works?|operates?|functions?)\b", re.I)
_OF_NAMED = re.compile(r"^[^?,;]{0,60}?\b(?:of|for|at|in)\s+(?:the\s+)?(?-i:[A-Z])\w", re.I)


# The asked phrase of a "What is X" question ends at a mark, a joining word or a comparison ("What is beta, and how ...", "What is alpha in
# a mutual fund's expense ratio?", "net interest margin for a bank?").
_WHAT = re.compile(r"(?:^\s*|[?.!]\s+)(?:what(?:'s| is| are| was| were)|explain|define|describe|meaning of|what is meant by)"
                   r"\s+(?:an?\s+|the\s+)?", re.I)
_STOP = re.compile(r"[,;:?.!()]|\s(?:and|or|as|versus|vs\.?|compared|comparing|for|in|with|than|differ\w*|different)\b", re.I)
_asked_terms: Optional[List[Tuple[re.Pattern, Dict[str, Any], int]]] = None


def _asked_index() -> List[Tuple[re.Pattern, Dict[str, Any], int]]:
    """Every name a term has, matched only against a WHOLE short asked phrase ("What is beta?", "What is an index fund?", "What is book value
    per share?", "What is GNPA and ..."): there a short or common name and a one-word acronym alias are what the question asks, so _specific's
    caution, made for a term named in passing, does not apply. A space may stand for a hyphen ("debt to equity ratio")."""
    global _asked_terms
    if _asked_terms is None:
        from .pages import glossary_terms
        out = []
        for t in glossary_terms():
            names = dict(_names_of(t))
            for a in t.get("aliases") or []:
                a = " ".join(str(a).split())
                if _ACRONYM.fullmatch(a):
                    names.setdefault(a, 1)
            for n, rank in names.items():
                if len(n) >= 2:
                    body = r"[\s-]+".join(re.escape(w) for w in re.split(r"[\s-]+", n))
                    out.append((re.compile(body + r"(?:s|es)?", 0 if _ACRONYM.fullmatch(n) else re.I), t, len(n) * 10 + rank))
        _asked_terms = sorted(out, key=lambda x: -x[2])
    return _asked_terms


def _whole_name(phrase: str) -> Optional[Dict[str, Any]]:
    """The term whose name is the whole phrase; a lower-case acronym counts only so ("what is roce")."""
    p = phrase.strip(" '\"")
    for pat, t, _ in _asked_index():
        if pat.fullmatch(p) or (pat.flags & re.I == 0 and re.fullmatch(r"[a-z][a-z0-9&]{1,7}", p) and pat.fullmatch(p.upper())):
            return t
    return None


def _settle(q: str, t: Dict[str, Any], at: int, written: str) -> Optional[Tuple[Dict[str, Any], int]]:
    """An acronym with two meanings is decided by the words beside it (ask/senses): the cued meaning, or nothing when both or neither are
    cued, or when the cued one is not held yet ("What is LTV in a gold loan?": Loan-to-value, never Lifetime value by index order)."""
    from . import senses
    from .pages import glossary_terms
    got = senses.pick(written.strip(" '\""), q) or senses.pick(written.strip(" '\"").upper(), q)
    if got is None:
        return t, at
    if got[0] != "term":
        return None
    named = senses.term_named(got[1], glossary_terms())
    return (named, at) if named else None


# OWN-AI (the coordinator's C3, 27 Dec 2026, ESG-05): a Glossary entry that describes one of FinLit's own features ("Red flags: FinLit screener
# filters for warning signs ...", "Company size", "Stock stages") is not the general idea its plain name also means: "What governance red
# flags matter most for Indian companies?" is not asking about the screener's filters. Such an entry is found in passing only when the
# question names FinLit or its screener, or the entry's own name carries FinLit; asked whole ("What is the Mutual Fund Score?") it stays.
_FINLIT = re.compile(r"\bfinlit\b|\bscreener\b", re.I)


def _feature_elsewhere(t: Dict[str, Any], question: str) -> bool:
    """A FinLit-feature entry (its meaning opens with FinLit) named in a question that does not name FinLit or its screener. Pure: tested."""
    meaning = str(t.get("meaning") or "").lstrip()
    name = str(t.get("term") or "")
    return meaning.startswith("FinLit") and "finlit" not in name.lower() and not _FINLIT.search(question or "")


def _match(question: str) -> Optional[Tuple[Dict[str, Any], int]]:
    """The term the question names and where (the coordinator, 27 Dec 2026):
    - the term straight after its asking words wins over a longer one later ("What is a REIT ..., compared with a bank fixed deposit?"), but
      it must END its phrase: a held name carrying 's, or followed straight by another held name, hands the question on to the later one
      ("What is IPO grey market premium?": Grey market premium; "What are SEBI's fund categories: large cap, ...": Large cap);
    - when nothing held follows the asking words, the asked phrase (up to a mark, a joining word or a comparison) is taken whole: a held name
      ("What is beta?", "What is net interest margin for a bank?"), or one ending it ("Bajaj Finance's ROE"); failing both, a term from the
      question's second half is never defined in the asked one's place ("What is a dead cat bounce, and how does it compare to a fixed
      deposit?" gives none), while one from its first half stays (the coordinator, 27 Dec 2026);
    - otherwise the longest name, the earliest among equals."""
    q = question or ""
    found: List[Tuple[int, int, Dict[str, Any], int]] = []            # (start, rank, term, end): each name where first found, none overlapping
    for pat, t, n in _index():
        m = pat.search(q)
        if m and _feature_elsewhere(t, q):
            continue
        if m and not any(m.start() < f[3] and f[0] < m.end() for f in found):
            found.append((m.start(), n, t, m.end()))
    found.sort(key=lambda f: f[0])
    w = _WHAT.search(q)
    if w:
        stop = _STOP.search(q, w.end())
        phrase = q[w.end():stop.start() if stop else len(q)]
        whole = _whole_name(phrase) if 0 < len(phrase.split()) <= 4 else None
        if whole is not None:
            return _settle(q, whole, w.end(), phrase)                 # the whole asked phrase is a held name ("debt to equity ratio")
    for i in range(len(found)):
        if not _MEANING.search(q[:found[i][0]]):
            continue
        while True:                                                   # the asked term must end its phrase
            e = found[i][3]
            owner = re.match(r"['\u2019]s\b", q[e:])
            if i + 1 < len(found) and (owner or not q[e:found[i + 1][0]].strip()):
                i += 1
            elif owner:
                return None                                           # "SEBI's ..." with nothing held after it
            else:
                return _settle(q, found[i][2], found[i][0], q[found[i][0]:found[i][3]])
    w = _WHAT.search(q)
    if w and not re.match(r"differences?\b", q[w.end():], re.I):
        stop = _STOP.search(q, w.end())
        end = stop.start() if stop else len(q)
        phrase = q[w.end():end]
        inside = [f for f in found if w.end() <= f[0] and f[3] <= end]
        if not inside:
            from . import senses
            for pat, t, _ in _asked_index():
                m = pat.search(phrase)
                if m and m.group(0) in senses.SENSES:
                    return _settle(q, t, w.end() + m.start(), m.group(0))   # "What is an ATM option?": an alias only the table may decide
        if inside:
            last = [f for f in inside if not q[f[3]:end].strip(" '\"")]
            if last:
                return _settle(q, last[0][2], last[0][0], q[last[0][0]:last[0][3]])   # "What is Bajaj Finance's ROE, ...": the phrase ends with it
        elif re.search(r"[A-Za-z]{2}", phrase):
            head = _x_of(phrase)
            named = _whole_name(head) if head is not None and len(head.split()) <= 4 else None
            if named is not None:
                return _settle(q, named, w.end(), head)               # "What is the beta of a portfolio of ...": X of Y asks about X
            later = max(found, key=lambda f: (f[1], -f[0]), default=None)
            if later is not None and later[0] >= len(q) / 2:
                return None                                           # what it asks about is not held, and the term the search would give
                                                                      # comes from the question's second half ("What is a dead cat bounce,
                                                                      # and how does it compare to a fixed deposit?"); one from its first
                                                                      # half stays ("What is the minimum public shareholding rule, ...")
    best = max(found, key=lambda f: (f[1], -f[0]), default=None)
    return _settle(q, best[2], best[0], q[best[0]:best[3]]) if best else None


def _x_of(phrase: str) -> Optional[str]:
    """X of "X of Y" (words before the first "of" with words on both sides), else None. Read word by word, with no pattern over the
    member's text (CodeQL, train 40). Pure: tested."""
    ws = phrase.split()
    cut = next((k for k, x in enumerate(ws) if x == "of" and 0 < k < len(ws) - 1), None)
    return " ".join(ws[:cut]) if cut else None


_ASKING_ON = frozenset({"how", "what", "why", "which", "is", "are", "does", "do"})


def _asks_on(rest: str) -> bool:
    """True when the text after the asked phrase goes on to ask something (", and how does it ...", " what is ..."). Read word by word, with
    no pattern over the member's text (CodeQL, train 39: an alternation of space runs was polynomial). Pure: tested."""
    words = rest.replace(",", " ").split()
    if words and words[0].lower() == "and":
        words = words[1:]
    return bool(words) and words[0].lower().rstrip("?.!;:'\")") in _ASKING_ON


def _clip(text: str, n: int = OPENER_WORDS) -> str:
    words = " ".join(str(text or "").split()).split()
    return " ".join(words[:n]) + ("…" if len(words) > n else "")


# OWN-AI (the coordinator's C3, 27 Dec 2026, PEQ-12): "What are IRR, TVPI, DPI and PME, and why can IRR mislead?" asks for several terms;
# each held one is given in the question's order, up to LIST_TERMS, and those the Glossary does not hold are named.
LIST_TERMS = 4
_LIST_END = re.compile(r"[?;:]|,\s*(?:and\s+|but\s+)?(?=(?:how|what|why|which|when|where|who|is|are|does|do|can|should)\b)|"
                       r"\s(?:and|or)\s+(?=(?:how|what|why|which|when|where|who|is|are|does|do|can|should)\b)", re.I)


def asked_list(question: str) -> List[str]:
    """The items of a list the question asks about ("What are IRR, TVPI, DPI and PME, ..." -> IRR, TVPI, DPI, PME); [] for one item. Pure:
    tested."""
    q = question or ""
    w = _WHAT.search(q)
    if not w:
        return []
    end = _LIST_END.search(q, w.end())
    part = q[w.end():end.start() if end else len(q)]
    items = [x.strip(" '\"") for x in re.split(r",\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+", part)]
    items = [re.sub(r"^(?:an?|the)\s+", "", x, flags=re.I) for x in items if x]
    # names, never a phrase: no possessive ("Zomato's P/E" is a company's figure), no joining or time word ("difference between ...", "in this
    # sector", "with an investing example", "valuations in India now"); three or more with commas, or two that are both held entries (a shared
    # noun makes "gross and net NPAs", "seed and Series A round sizes" one thing)
    if len(items) < 2 or any(not 0 < len(x.split()) <= 4 or _NOT_A_NAME.search(x) for x in items):
        return []
    if len(items) == 2 or "," not in part:
        return items if all(_listed(x) for x in items) else []
    return items


_NOT_A_NAME = re.compile(r"['\u2019]s\b|\b(?:in|on|of|for|with|this|that|these|those|between|now|today|current|currently|typical|latest|"
                         r"difference|my|our|your|their|its)\b", re.I)


def _listed(item: str) -> Optional[Dict[str, Any]]:
    """The Glossary entry an item of a list names: its whole name, or its name without a noun the list shares ("small cap funds")."""
    return _whole_name(item) or (_whole_name(item.rsplit(" ", 1)[0]) if " " in item else None)


def _meaning_line(t: Dict[str, Any]) -> str:
    return f"- {t['term']}: {_clip(t['meaning'])} (FinLit Glossary: {t['term']}, finlitventures.com/glossary/{t.get('id')})"


def have_opener(question: str) -> Optional[str]:
    """The line a have-reply opens with: the Glossary's own meaning of the term the question names, cited; for a list of terms, each held one
    in the question's order (up to LIST_TERMS) and a line naming those not held. None with no term, no meaning, or a line that would read as
    advice. Pure: tested."""
    items = asked_list(question)
    if items:
        held, missing = [], []
        for x in items[:LIST_TERMS]:
            t = _listed(x)
            if t and str(t.get("meaning") or "").strip() and not _feature_elsewhere(t, question) and t not in held:
                held.append(t)
            elif not t:
                missing.append(x)
        if held:
            lines = [_meaning_line(t) for t in held]
            if missing:
                lines.append(f"- FinLit's Glossary holds no entry for {', '.join(missing[:-1]) + ' or ' if len(missing) > 1 else ''}{missing[-1]} yet.")
            lines = [x for x in lines if not reads_like_advice(x)]
            return "\n".join(lines) if lines else None
    t = glossary_term(question)
    if not t or not str(t.get("meaning") or "").strip():
        return None
    line = _meaning_line(t)
    return None if reads_like_advice(line) else line


# ------------------------------------------------------------------------------------------------ Context and Watch from the answer's doc
# OWN-AI (the coordinator and B7, 24 Dec 2026): the explained answer's Context ("2. Context") and Watch ("3. What to watch") were rarely
# filled (Watch in 2 of 190 shaped answers): the deep report behind the answer holds both, in its "drivers" section (what moves the group:
# deals, the world, technology) and its "watch" section (the indicators and dates ahead, never a forecast). One read of that doc gives each
# section's lead line, under a header the composer maps to its part. Behind ASK_EXPLAIN; a failed or slow read adds nothing.
from .explain import DRIVERS_HEAD as MOVES_HEAD, WATCH_HEAD  # noqa: E402  (B7's composer reads each block by its header)
BLOCKS = (("drivers", MOVES_HEAD), ("watch", WATCH_HEAD))
DOC_READ_SECONDS = 2.0
_LEARN_LINK = re.compile(r"finlitventures\.com(/learn/(?:sectors|economy)/[A-Za-z0-9/_-]+)")


def doc_of(lines: Any) -> Optional[str]:
    """The Learn doc behind the answer: the address of the first FinLit Learn line's link (an industry or economy doc), without its anchor or
    view. None when no shown line is from a Learn doc. Pure: tested."""
    for x in lines or []:
        if isinstance(x, str) and x.startswith("- ") and "FinLit Learn:" in x:
            m = _LEARN_LINK.search(x)
            if m:
                return m.group(1).rstrip("/")
    return None


def doc_blocks(doc: Any, question: str, shown: Any = ()) -> List[str]:
    """The doc's "drivers" and "watch" section leads as two blocks, each under its header, cited as every Learn line is; a lead already shown,
    a section the doc lacks, or a line that would read as advice is left out. Pure: tested."""
    from .ladder import piece_lines, section_pieces
    seen = " ".join(str(x) for x in shown or [])
    out: List[str] = []
    for key, head in BLOCKS:
        got = [p for p in section_pieces([doc], [key], question) if not p.get("by_word")][:1]
        lines = [x for x in piece_lines(got) if x[2:60] not in seen and not reads_like_advice(x)]
        if lines:
            out += ["", head] + lines             # each header opens its own block
    return out


async def read_blocks(gw: Any, lines: Any, question: str, until: float) -> List[str]:
    """One read of the answer's doc (the question is never sent: the doc's question log would keep it), its two blocks; nothing on a failed,
    missing or slow read, and never past `until`."""
    import asyncio
    import time
    doc = doc_of(lines)
    left = min(DOC_READ_SECONDS, until - time.monotonic())
    if not doc or left <= 0.05 or not hasattr(gw, "json"):
        return []
    try:
        got = await asyncio.wait_for(gw.json("/api/learn/ai", {"id": doc, "q": ""}), timeout=left)
    except Exception:
        return []
    return doc_blocks(got, question, lines) if isinstance(got, dict) else []


# ------------------------------------------------------------------------------------------------ an advice question, answered with facts
# The coordinator's decision (24 Dec 2026, from the owner's live test): behind ASK_EXPLAIN, a question asking FinLit AI to advise on a company
# ("Should I buy Infosys now?") gets the facts a member weighs (its latest results, valuation against its own history and its peers, the risks
# and what to watch) with one line saying it is not advice, instead of the fixed refusal. The serve-time gate asks it again in these words, so
# every figure comes from the same reads as any answer, and the output advice guard and its graders run on it exactly as on any answer. With
# no company named, or the switch off, the refusal stays.
NOT_ADVICE = "FinLit AI describes {sym}; it does not advise."


def advice_facts_question(symbol: str) -> str:
    """The describing question an advice question on one company is answered as. Pure: tested."""
    return f"{symbol}: the latest quarterly results, valuation against its own history and its peers, the main risks, and what to watch next"


def not_advice_line(symbol: str) -> str:
    """The one line above the facts. Pure: tested (it never reads as advice itself)."""
    return NOT_ADVICE.format(sym=symbol)


_FIGURE_LINE = re.compile(r"^- .*\d")


def with_not_advice(text: str, symbol: str) -> str:
    """The facts answer with the one not-advice line placed after its first figure (the coordinator, 24 Dec 2026: it must not read as a
    refusal), or first when no line holds a figure. Idempotent (B7's review of #2615): a text that already carries the line is returned as it
    is, so a replace built from a text that has it never shows it twice. Pure: tested."""
    line = not_advice_line(symbol)
    if line in (text or "").split("\n"):
        return text
    rows = (text or "").split("\n")
    for i, r in enumerate(rows):
        if _FIGURE_LINE.match(r):
            return "\n".join(rows[:i + 1] + [line] + rows[i + 1:])
    return line + "\n\n" + (text or "")
