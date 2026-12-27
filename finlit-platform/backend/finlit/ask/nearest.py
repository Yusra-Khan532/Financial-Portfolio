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
    """The Glossary term the question asks about: the one right after its asking words ("What is a REIT ...") before any other; otherwise the
    most specific it names, the longest name or alias found as whole words (a term's own name or acronym before an acronym inside another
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
    if not got or not _MEANING.search((question or "")[:got[1]]):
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


def _match(question: str) -> Optional[Tuple[Dict[str, Any], int]]:
    """The term the question names and where: the one it asks about ("What is a REIT ..., compared with a bank fixed deposit?": REIT, right
    after the asking words) before any other, however long (the coordinator, 27 Dec 2026, B7's trace); otherwise the longest name, the earliest
    among equals."""
    q = question or ""
    best: Optional[Tuple[int, int, Dict[str, Any]]] = None
    asked: Optional[Tuple[int, int, Dict[str, Any]]] = None
    for pat, t, n in _index():
        for m in pat.finditer(q):
            if _MEANING.search(q[:m.start()]) and (asked is None or n > asked[0] or (n == asked[0] and m.start() < asked[1])):
                asked = (n, m.start(), t)
            if best is None or n > best[0] or (n == best[0] and m.start() < best[1]):
                best = (n, m.start(), t)
            break                                                     # the first place a name is found is where it counts
    got = asked or best
    return (got[2], got[1]) if got else None


def _clip(text: str, n: int = OPENER_WORDS) -> str:
    words = " ".join(str(text or "").split()).split()
    return " ".join(words[:n]) + ("…" if len(words) > n else "")


def have_opener(question: str) -> Optional[str]:
    """The line a have-reply opens with: the Glossary's own meaning of the term the question names, cited. None with no term, no meaning, or
    a line that would read as advice. Pure: tested."""
    t = glossary_term(question)
    if not t or not str(t.get("meaning") or "").strip():
        return None
    line = f"- {t['term']}: {_clip(t['meaning'])} (FinLit Glossary: {t['term']}, finlitventures.com/glossary/{t.get('id')})"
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
