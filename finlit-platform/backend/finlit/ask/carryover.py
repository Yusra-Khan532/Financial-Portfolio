"""OWN-AI (the owner's member run M9/M10, 25 Dec 2026; the coordinator and B7, 24 Dec 2026): a follow-up question in a chat takes the subject of
the member's last question when it has none of its own.

The run's three chats: C1.2 "Why has its profit margin been so low?" after "Tell me about Dixon Technologies." got the honest gap, as did
C2.2 "Which listed companies are most exposed?" after a crude-oil question, and C3.2 / C3.3 ("What would make it more diversified?", "Which
sectors am I missing?") after "I hold HDFC Bank, Infosys and ITC". The history was sent; nothing read it.

The rule (behind ASK_EXPLAIN; only the member's last question, capped, never an assistant turn, never stored):
- borrowed only when the question points back ("it", "its", "that", "these", "the company", "am I", ...) or has fewer than 2 words of its own,
  AND names no subject of its own (no company, industry, economy topic or Glossary term), except "compare that with X", which keeps both;
- what is borrowed is the earlier question's subject only: the companies it names, else its industry, else its own topic words. Never its
  wording about the member ("I hold"), and nothing at all when it was about the member's saved portfolio or watchlist, so a public answer
  never becomes a statement about their holdings;
- "its" / "the company" when the earlier question named two companies to compare: asked back once, never guessed;
- the question answered then carries the subject in brackets, so the member sees what FinLit took it to mean:
  "Why has its profit margin been so low? (about Dixon Technologies)".
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

CAP = 300                 # the same cap as a question: a long pasted turn cannot steer the reads (B7)
TOPIC_WORDS = 4
TURNS = 3                 # the member's own questions read back, newest first, to the first that has a subject (a chat of follow-ups)

_BACK = re.compile(r"\b(?:it|its|it's|they|them|their|theirs|that|this|these|those|same|am i|do i|i'm missing)\b|"
                   r"\bthe (?:company|stock|share|sector|industry|fund|topic|mix)\b", re.I)
_ONE = re.compile(r"\b(?:its|it's|the company|the stock|the share|this company|that company|this stock|that stock)\b", re.I)
_COMPARE = re.compile(r"\b(?:compare[sd]?|comparison|versus|vs\.?|against)\b|\bthan\b", re.I)
_WORD = re.compile(r"[a-z][a-z0-9&'-]{2,}")
# words that carry no subject: question words, pronouns, verbs of asking, sizes and times, the shape of an answer
_FILLER = set("""what which when where why how who whom whose does did do done doing have has had having will would could should can may might
must shall been being were was are is the and for with from that this these those them they their theirs its it's into onto over under than then
there here about also just like very much many more most less least some any each every all both other such only own same well really still
even again ever tell explain show give make makes made making need needs want wants know mean means meaning think look looks looking say says
said get gets got going way ways thing things kind sort lot lots time times year years month months week weeks day days today now recent
recently latest last next past three two four five ten first second new old general terms simple beginner like listed company companies stock
stocks share shares india indian low high higher lower big small large been so too missing exposed table list compare against versus""".split())
_MINE_TALK = re.compile(r"\b(?:i|i'm|i've|me|my|mine|myself)\b", re.I)
_DEFINE = re.compile(r"^\s*(?:what (?:is|are|does)|define|meaning of|what do you mean by)\b", re.I)


def user_turns(history: Sequence[Any]) -> List[str]:
    """The member's own questions in the chat, newest first, TURNS at most, each capped (never an assistant turn). Pure: tested."""
    out: List[str] = []
    for t in reversed(list(history or [])):
        role = getattr(t, "role", None) if not isinstance(t, dict) else t.get("role")
        text = getattr(t, "content", None) if not isinstance(t, dict) else t.get("content")
        if role == "user" and str(text or "").strip():
            out.append(" ".join(str(text).split())[:CAP])
            if len(out) == TURNS:
                break
    return out


def own_words(question: str) -> List[str]:
    """The question's own subject words (no question word, pronoun, verb of asking, time or size). Pure: tested."""
    return [w for w in _WORD.findall((question or "").lower()) if w not in _FILLER]


def _company_names(found: Sequence[str], names: Sequence[Tuple[str, str, bool]], text: str) -> List[str]:
    """Each company found, written as the earlier question wrote it (else its name in FinLit's list, in title case)."""
    out = []
    for sym in found:
        keys = sorted({k for k, s, *_ in names if s == sym}, key=len, reverse=True)
        said = next((m.group(0) for k in keys for m in [re.search(r"\b" + re.escape(k) + r"\b", text, re.I)] if m), None)
        out.append(said or (keys[0].title() if keys else sym))
    return list(dict.fromkeys(out))


def points_back_first(text: str) -> bool:
    """Whether the question points back before it says a subject word of its own ("Why has its profit margin ...", "make it more
    diversified"), unlike one whose pointer refers inside itself ("crude oil prices, and which sectors does it affect?"). Pure: tested."""
    m = _BACK.search(text or "")
    if not m:
        return False
    first = next((w for w in _WORD.finditer((text or "").lower()) if w.group(0) not in _FILLER), None)
    return first is None or m.start() < first.start()


def subject_of(earlier: str, names: Sequence[Tuple[str, str, bool]], symbols: set) -> Dict[str, Any]:
    """The earlier question's subject: {"companies": [...], "symbols": [...]} or {"topic": "..."}; {} when it has none to lend or was about the
    member's saved lists. Pure (given FinLit's company list): tested."""
    from . import companies, ladder
    e = " ".join((earlier or "").split())[:CAP]
    if not e or ladder.my_ask(e):
        return {}
    found = companies.find(e, list(names), symbols, 3)
    if not found and points_back_first(e) and not ladder.industry_doc(e):
        return {}                                           # itself a follow-up: the subject is further back
    if found:
        return {"companies": _company_names(found, names, e), "symbols": list(found), "compare": bool(_COMPARE.search(e)) or len(found) == 2}
    doc = ladder.industry_doc(e)
    if doc:
        from ..learn import tree
        d = next((x for x in tree.phase1() if x.get("slug") == doc), None)
        if d and d.get("name"):
            return {"topic": str(d["name"])}
    words = [w for w in own_words(_MINE_TALK.sub(" ", e)) if w not in {"sector", "sectors", "affect", "affects", "happening", "prices", "price"}]
    return {"topic": " ".join(dict.fromkeys(words[:TOPIC_WORDS]))} if words else {}


def names_subject(question: str, names: Sequence[Tuple[str, str, bool]], symbols: set) -> bool:
    """Whether the question names a subject of its own: a company, an industry or an economy topic; or, when it points back to nothing
    ("its profit margin" needs an owner), a Glossary term. Pure: tested."""
    from . import companies, ladder, pages
    q = question or ""
    if companies.find(q, list(names), symbols, 1) or ladder.industry_doc(q) or ladder.economy_docs(q):
        return True
    if _BACK.search(q):
        return False
    low = " " + " ".join(re.findall(r"[a-z0-9/&]+", q.lower())) + " "
    for t in pages.glossary_terms():
        term = " ".join(re.findall(r"[a-z0-9/&]+", str(t.get("term") or "").lower()))
        if len(term) >= 3 and f" {term} " in low:
            return True
    return False


def ladder_mine(text: str) -> bool:
    from . import ladder
    return bool(ladder.my_ask(text))


def carry(question: str, earlier: Sequence[str], names: Sequence[Tuple[str, str, bool]], symbols: set) -> Tuple[str, Optional[str]]:
    """(the question to answer, an ask-back reply or None) for a question after the member's own earlier questions (newest first, from
    user_turns). The question is returned as it is when nothing is borrowed. Pure (given FinLit's company list): tested."""
    q = " ".join((question or "").split())
    turns = [earlier] if isinstance(earlier, str) else list(earlier or [])
    if not q or not any(turns):
        return question, None
    back = bool(_BACK.search(q))
    if not (back or len(own_words(q)) < 2) or (not back and _DEFINE.search(q)):
        return question, None                               # a question that stands alone ("What is a P/E ratio?")
    compare = back and _COMPARE.search(q)
    if names_subject(q, names, symbols) and not compare:
        return question, None                               # a subject of its own: a new question, nothing borrowed
    sub: Dict[str, Any] = {}
    for e in turns:
        if ladder_mine(e):
            return question, None                           # the chat was about the member's saved lists: nothing is lent from it
        sub = subject_of(e, names, symbols)
        if sub:
            break
    if not sub:
        return question, None
    if sub.get("companies"):
        cos = sub["companies"]
        if len(cos) == 2 and sub.get("compare") and _ONE.search(q) and not compare:
            return question, f"Which company do you mean: {cos[0]} or {cos[1]}? Ask again with its name and FinLit answers from its figures."
        said = cos[0] if len(cos) == 1 else ", ".join(cos[:-1]) + " and " + cos[-1]
    else:
        said = sub["topic"]
    return f"{q} (about {said})", None


LOAD_SECONDS = 2.0


async def carry_in(gw: Any, question: str, history: Sequence[Any]) -> Tuple[str, Optional[str]]:
    """carry() for the ask routes' two no-model calls (the engine-failure fallback and the no-key answer), behind ASK_EXPLAIN: switch off, or
    no history, or FinLit's company list not read within LOAD_SECONDS, the question as it is (nothing borrowed, never an error)."""
    import asyncio
    from . import companies, explain
    if not explain.on() or not history:
        return question, None
    turns = user_turns(history)
    if not turns:
        return question, None
    try:
        names, symbols = await asyncio.wait_for(companies.load(gw), LOAD_SECONDS)
        return carry(question, turns, names, symbols)
    except Exception:
        return question, None


# The coordinator's decision (24 Dec 2026, from #2640's C1.3 point): every question after the first in a chat skipped the answer cards
# (`not body.history`). Behind ASK_EXPLAIN, a follow-up is now looked up like a first question, with its subject carried; these keep it honest.



def _norm(text: Any) -> str:
    return " ".join(str(text or "").split()).lower()


def last_answer(history: Sequence[Any]) -> str:
    """The previous assistant turn's text: used only to compare a card with, never as a source. Pure: tested."""
    for t in reversed(list(history or [])):
        role = getattr(t, "role", None) if not isinstance(t, dict) else t.get("role")
        if role == "assistant":
            return str((getattr(t, "content", None) if not isinstance(t, dict) else t.get("content")) or "")
    return ""


def earlier_answers(history: Sequence[Any], n: int = 6) -> List[Tuple[str, str]]:
    """The assistant turns, newest first, at most n, each with the member's question it replied to: (question, answer). Used only to compare
    a reply with (present.repeats), never as a source; the question tells a re-ask, which is answered again, from a new one. Pure: tested."""
    turns = list(history or [])
    def part(t: Any, key: str) -> Any:
        return t.get(key) if isinstance(t, dict) else getattr(t, key, None)
    out: List[Tuple[str, str]] = []
    for i in range(len(turns) - 1, -1, -1):
        if part(turns[i], "role") == "assistant":
            asked = next((str(part(turns[j], "content") or "") for j in range(i - 1, -1, -1) if part(turns[j], "role") == "user"), "")
            out.append((asked, str(part(turns[i], "content") or "")))
            if len(out) >= n:
                break
    return out


def card_fits(card: Optional[Dict[str, Any]], question: str, asked: str, history: Sequence[Any]) -> Optional[Dict[str, Any]]:
    """The answer card for a follow-up, or None when it must not be served: the same card as the previous answer ("Go deeper" asks the same
    question again; the ladder answers instead), or the full company explainer opened only by a borrowed subject for a narrow question ("Why
    has its profit margin been so low? (about Dixon Technologies)", or "Tell me more about it."): the explainer comes only when the question itself
    names the company, as in B7's one-company default (companyexplain.asks_about_company, #2681), so the two never disagree.
    Pure: tested."""
    if not card or not str(card.get("text") or "").strip():
        return None
    prev = _norm(last_answer(history))
    text = _norm(card.get("text"))
    if prev and (text == prev or text in prev or text.split(" ")[:24] == prev.split(" ")[:24]):
        return None
    if card.get("kind") == "company" and asked != question:
        return None     # one rule with B7's companyexplain.asks_about_company (#2681): a borrowed subject never opens the explainer
    return card
